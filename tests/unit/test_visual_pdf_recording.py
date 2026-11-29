"""Visual request auditing with synthetic sources and injected runners."""

import hashlib
import json
import subprocess
from collections import Counter
from dataclasses import replace

import pytest

from marketsrecon import run
from marketsrecon.ingest import _flagged_pdf_chunks
from marketsrecon.pagecheck import cited_pages
from marketsrecon.recording import RecordingContext
from marketsrecon.schemas import CandidateCall, SourceInfo
from tests.unit.test_run import (
    _echoed_candidate,
    _ingested_md,
    _ingested_pdf,
    _md_source,
    _passing_verdicts,
)


QUOTE = "We are overweight US Equities in the portfolio over the next year."


def _attempts(context):
    index = json.loads((context.record_dir / "index.json").read_text())
    return [json.loads((context.record_dir / entry["file"]).read_text()) for entry in index["attempts"]]


def _expected_pdf(path, pages, *, complete=True):
    return {
        "pdf_path": str(path.resolve()),
        "pdf_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "transport": "pdf_path",
        "requested_pages": pages,
        "page_scope_complete": complete,
        "attached_pages": [],
        "opened_pages": None,
    }


def _empty_analyze(command, prompt):
    return subprocess.CompletedProcess(command, 0, '{"summary": "", "candidates": []}', "")


def _analyze(ingested, work, context, runner=_empty_analyze):
    return run.analyze_source(ingested, work, taxonomy_block="", brain_text="", engine="claude",
                              runner=runner, context=context)


def test_paired_analyze_records_only_selected_pages_per_source(tmp_path):
    work = tmp_path / "work"
    context = RecordingContext("visual", work / "records", "run")
    for source_id, selected in [("first", (2, 4, 5, 6, 7, 8, 9, 12)), ("second", (1, 3))]:
        source = _md_source(source_id, "Synthetic", "Synthetic outlook")
        ingested = _ingested_md(source, work, QUOTE, "Page text")
        pdf = ingested.pdf_native_path
        pdf.write_bytes(f"%PDF synthetic {source_id}".encode())
        ingested = replace(
            ingested,
            flagged_pages=selected,
            pdf_page_count=12,
            chunks=[ingested.chunks[0], *_flagged_pdf_chunks(pdf, selected)],
        )
        assert _analyze(ingested, work, context) == ([], [])
        records = [r for r in _attempts(context) if r["source_id"] == source_id]
        records_by_chunk = {r["chunk_id"]: r for r in records}
        assert len(records) == len(records_by_chunk) == len(ingested.chunks)
        assert "visual_pdf" not in records_by_chunk[ingested.chunks[0].chunk_id]
        observed = Counter()
        for chunk in ingested.chunks[1:]:
            record = records_by_chunk[chunk.chunk_id]
            audit = record["visual_pdf"]
            content = record["template_variables"]["chunk_content"]
            page_instruction, pdf_instruction, *_ = content.splitlines()
            assert pdf_instruction == f"`{pdf}`"
            assert page_instruction in record["full_prompt"]
            requested = list(cited_pages(page_instruction))
            assert requested == list(chunk.pages)
            assert audit == _expected_pdf(pdf, requested)
            assert record["input_file_hashes"][audit["pdf_path"]] == audit["pdf_sha256"]
            assert record["inputs"] == {"source_id": source_id, "chunk_id": chunk.chunk_id}
            assert "visual_pdf" not in record["full_prompt"]
            observed.update(audit["requested_pages"])
        assert observed == Counter(ingested.flagged_pages)


@pytest.mark.parametrize("route", ["native", "printed", "paired"])
@pytest.mark.parametrize("structured", [True, False])
def test_analyze_records_pdf_routes_and_legacy_page_locators(tmp_path, route, structured):
    work = tmp_path / "work"
    context = RecordingContext("visual", work / "records", "run")
    ingested = _ingested_pdf(work)
    kind = "native_pdf_pages"
    chunk = ingested.chunks[1]
    if route == "printed":
        ingested = replace(ingested, source=replace(ingested.source, source_type="html"), printed_pdf=True)
    elif route == "paired":
        ingested = replace(ingested, source=replace(ingested.source, source_type="md"))
        chunk = replace(chunk, chunk_id=f"pdf:{chunk.chunk_id}")
        kind = "paired_pdf_pages"
    if structured:
        chunk = replace(chunk, kind=kind, pages=(6, 7, 8, 9, 10))
    assert _analyze(replace(ingested, chunks=[chunk]), work, context) == ([], [])
    [record] = _attempts(context)
    assert record["visual_pdf"] == _expected_pdf(chunk.source_path, [6, 7, 8, 9, 10])


@pytest.mark.parametrize("completed", [True, False])
def test_visual_analyze_carries_page_instructions_into_every_repair_attempt(tmp_path, completed):
    work = tmp_path / "work"
    context = RecordingContext("repair", work / "records", "run")
    ingested = _ingested_pdf(work)
    chunk = ingested.chunks[0]
    prompts = []

    def runner(command, prompt):
        prompts.append(prompt)
        if len(prompts) == 1:
            return subprocess.CompletedProcess(command, 0, "malformed response", "")
        if completed:
            return _empty_analyze(command, prompt)
        return subprocess.CompletedProcess(command, 1, "", "rendering tool error")

    _, failures = _analyze(replace(ingested, chunks=[chunk]), work, context, runner)
    assert bool(failures) is (not completed)
    first, repair = _attempts(context)
    assert first["call_id"] == repair["call_id"]
    assert [first["status"], repair["status"]] == ["parse_error", "success" if completed else "engine_error"]
    for record in (first, repair):
        assert record["visual_pdf"] == _expected_pdf(chunk.source_path, [1, 2, 3, 4, 5])
        assert "This chunk is pages 1-5" in record["full_prompt"]
        assert f"`{chunk.source_path}`" in record["full_prompt"]


def test_successful_render_tool_event_does_not_confirm_opened_pages(tmp_path):
    work = tmp_path / "work"
    context = RecordingContext("render", work / "records", "run")
    ingested = _ingested_pdf(work)
    chunk = ingested.chunks[0]
    events = [
        {"type": "item.completed", "item": {"type": "command_execution", "command": "pdftoppm -f 1 -l 1 native.pdf", "exit_code": 0}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": '{"summary": "", "candidates": []}'}},
    ]
    stdout = "\n".join(json.dumps(event) for event in events)

    def runner(command, prompt):
        return subprocess.CompletedProcess(command, 0, stdout, "")

    assert run.analyze_source(
        replace(ingested, chunks=[chunk]), work, taxonomy_block="", brain_text="", engine="codex",
        runner=runner, context=context,
    ) == ([], [])
    [record] = _attempts(context)
    assert record["status"] == "success"
    assert record["raw_stdout"] == stdout
    assert record["visual_pdf"] == _expected_pdf(chunk.source_path, [1, 2, 3, 4, 5])


def _candidate(locator):
    return CandidateCall.from_mapping(_echoed_candidate("sample", "p1-10", "US Equities", QUOTE, locator))


def test_checker_records_only_instructed_visual_candidates_and_unresolved_scope(tmp_path):
    source = _md_source("sample", "Synthetic", "Synthetic outlook")
    context = RecordingContext("checker", tmp_path / "records", "run")
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"%PDF synthetic")
    candidates = [_candidate(locator) for locator in ("p.2-3", "p.5", "Allocation grid 'p.11'", "p.9")]

    def runner(command, prompt):
        return subprocess.CompletedProcess(command, 0, _passing_verdicts(len(candidates)), "")

    _, failure = run._check_candidates(
        source, candidates, engine="claude", model=None, effort=None, runner=runner,
        context=context, native_source_path=pdf, visual_unverified={0, 2},
        pdf_page_texts={9: QUOTE},
    )
    assert failure is None
    [record] = _attempts(context)
    fields = record["inputs"]["candidates"]
    assert [f["index"] for f in fields if f["text_unverifiable_visual"]] == [0, 2]
    assert [f["index"] for f in fields if f.get("context_unreliable")] == [0, 1, 2]
    assert [f["source_pdf_pages"] for f in fields] == [[2, 3], [5], [], []]
    assert record["visual_pdf"] == _expected_pdf(pdf, [2, 3, 5], complete=False)
    assert record["source_id"] == source.source_id


def test_checker_omits_audit_when_pdf_path_present_without_visual_instruction(tmp_path):
    source = _md_source("sample", "Synthetic", "Synthetic outlook")
    context = RecordingContext("checker", tmp_path / "records", "run")
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"%PDF synthetic")

    def runner(command, prompt):
        return subprocess.CompletedProcess(command, 0, _passing_verdicts(1), "")

    _, failure = run._check_candidates(
        source, [_candidate("p.7")], engine="claude", model=None, effort=None,
        runner=runner, context=context, native_source_path=pdf, pdf_page_texts={7: QUOTE},
    )
    assert failure is None
    [record] = _attempts(context)
    assert record["inputs"]["native_source_path"] == ""
    assert record["inputs"]["candidates"][0]["source_passages"] == [
        {"locator": "p. 7", "role": "primary", "text": QUOTE},
    ]
    assert "visual_pdf" not in record


def test_checker_includes_same_page_contradiction_outside_clipped_primary(tmp_path):
    source = _md_source("sample", "Synthetic", "Synthetic outlook")
    context = RecordingContext("checker", tmp_path / "records", "run")
    contradiction = "We subsequently reduced US Equities to underweight."
    page = QUOTE + "\n" + "Unrelated market background.\n" * 80 + contradiction

    def runner(command, prompt):
        return subprocess.CompletedProcess(command, 0, _passing_verdicts(1), "")

    run._check_candidates(
        source, [_candidate("p.7")], engine="claude", model=None, effort=None, runner=runner,
        context=context, pdf_page_texts={7: page},
    )
    [record] = _attempts(context)
    [fields] = record["inputs"]["candidates"]
    primary, related = fields["source_passages"]
    assert fields["source_quote_located"]
    assert primary["role"] == "primary" and primary["text"].startswith(QUOTE)
    assert related["role"] == "related" and related["text"].endswith(contradiction)
    assert all(passage["locator"] == "p. 7" and passage["text"] in page for passage in (primary, related))


@pytest.mark.parametrize("chunk_id", ["p1-2", "pdf:p1-2"])
def test_checker_refuses_partially_out_of_scope_pdf_citation(tmp_path, chunk_id):
    source = _md_source("sample", "Synthetic", "Synthetic outlook")
    context = RecordingContext("checker", tmp_path / "records", "run")
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"%PDF synthetic")
    candidate = replace(_candidate("p.2-3"), chunk_id=chunk_id)

    def runner(command, prompt):
        return subprocess.CompletedProcess(command, 0, _passing_verdicts(1), "")

    _, failure = run._check_candidates(
        source, [candidate], engine="claude", model=None, effort=None, runner=runner,
        context=context, native_source_path=pdf, pdf_page_texts={2: QUOTE, 3: QUOTE},
    )
    assert failure is None
    [record] = _attempts(context)
    assert record["inputs"]["native_source_path"] == ""
    [fields] = record["inputs"]["candidates"]
    assert fields["source_quote_located"] is False
    assert fields["source_pdf_pages"] == []
    assert fields["source_passages"] == []
    assert record["visual_pdf"] == _expected_pdf(pdf, [], complete=False)


def test_pipeline_checker_keeps_markdown_and_selected_pdf_evidence_separate(tmp_path, monkeypatch):
    source = _md_source("paired", "Synthetic", "Synthetic outlook")
    context = RecordingContext("paired", tmp_path / "records", "run")
    md_quote = "We prefer US Equities on a long horizon."
    related = "US Equities were reduced to neutral in a later review."
    page_texts = [QUOTE, "US Equities are an underweight on an unselected page.", related]

    def fake_snapshot(source, work_dir):
        ingested = _ingested_md(source, work_dir, md_quote, QUOTE)
        ingested.pdf_snapshot_text_path.write_text("\n\n".join(page_texts), encoding="utf-8")
        return replace(
            ingested, flagged_pages=(1, 3), pdf_scrambled_pages=(1,),
            chunks=[ingested.chunks[0], *_flagged_pdf_chunks(ingested.pdf_native_path, (1, 3))],
        )

    def runner(command, prompt):
        inputs = json.loads(prompt.rsplit("## Machine-readable inputs\n", 1)[1])
        if "candidates" in inputs:
            response = _passing_verdicts(len(inputs["candidates"]))
        else:
            chunk = inputs["chunk_id"]
            candidates = []
            if chunk.startswith("char:"):
                candidates.append(_echoed_candidate(source.source_id, chunk, "US Equities", md_quote, chunk))
            elif chunk == "pdf:p1-1":
                candidates.append(_echoed_candidate(source.source_id, chunk, "US Equities", QUOTE, "p.1"))
            response = json.dumps({"summary": "not checker input", "candidates": candidates})
        return subprocess.CompletedProcess(command, 0, response, "")

    monkeypatch.setattr(run, "create_snapshot", fake_snapshot)
    monkeypatch.setattr(run, "_pdf_page_texts", lambda path: page_texts)
    run.run_pipeline(
        sources=[source], run_id="paired", engine="claude", context=context, runner=runner,
        out_root=tmp_path / "out", evidence_gate=False,
    )
    [record] = [record for record in _attempts(context) if record["stage"] == "checker"]
    markdown, pdf = record["inputs"]["candidates"]
    assert markdown["source_passages"][0]["role"] == "primary"
    assert md_quote in markdown["source_passages"][0]["text"]
    assert markdown["source_pdf_pages"] == []
    assert pdf["source_chunk_id"] == "pdf:p1-1"
    assert pdf["source_pdf_pages"] == [1]
    assert pdf["source_passages"] == [{"locator": "p. 3", "role": "related", "text": related}]
    assert [1] == record["visual_pdf"]["requested_pages"]
    assert record["visual_pdf"]["page_scope_complete"]
    assert "unselected page" not in record["full_prompt"]
    assert "not checker input" not in record["full_prompt"]
    assert set(record["template_variables"]) == {"conventions"}
    assert all("memory.md" not in path for path in record["input_file_hashes"])


@pytest.mark.parametrize(("locator", "pages"), [("p.8-9 - 'Allocation p.11'", [8, 9]), ("Untitled grid", [])])
def test_visual_verifier_uses_supplied_locator_scope_even_if_verbatim(tmp_path, locator, pages):
    context = RecordingContext("verifier", tmp_path / "records", "run")
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"%PDF synthetic")

    def runner(command, prompt):
        return subprocess.CompletedProcess(command, 0, '{"judgment": "present_verbatim"}', "")

    verifier = run._make_quote_visual_verifier(engine="claude", model=None, effort=None,
                                               runner=runner, context=context)
    candidate = _candidate(locator)
    source = SourceInfo("sample", "Synthetic", "", "Synthetic outlook", "")
    assert verifier(candidate, source, pdf) == "present_verbatim"
    [record] = _attempts(context)
    assert record["inputs"]["locator"] == locator
    assert record["visual_pdf"] == _expected_pdf(pdf, pages, complete=bool(pages))
    assert record["source_id"] == source.source_id
    assert record["chunk_id"] == candidate.chunk_id
