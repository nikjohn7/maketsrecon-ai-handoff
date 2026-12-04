import json
import subprocess

import pytest

from marketsrecon import ingest, run
from marketsrecon.source_records import parse_source_records
from scripts import task22_analyze_prompt as prompt


def test_render_adds_one_block_without_changing_the_baseline(tmp_path):
    baseline = run.ANALYZE_PROMPT.read_bytes()
    rule = prompt.EVIDENCE_RULE.read_bytes()
    path = prompt.materialize_analyze_prompt(tmp_path)
    treatment = path.read_bytes()
    assert path.name == run.ANALYZE_PROMPT.name
    assert treatment.count(rule) == 1
    assert prompt.EVIDENCE_ANCHOR + rule in treatment
    assert treatment.replace(rule, b"", 1) == baseline
    assert run.ANALYZE_PROMPT.read_bytes() == baseline
    assert prompt.verify_analyze_prompt(path) == prompt.TREATMENT_SHA256
    with pytest.raises(FileExistsError):
        prompt.materialize_analyze_prompt(tmp_path)
    assert path.read_bytes() == treatment


@pytest.mark.parametrize(("asset", "message"), [
    ("BASELINE_PROMPT", "baseline analyze prompt differs"),
    ("EVIDENCE_RULE", "evidence rule differs"),
])
def test_rejects_drift_in_either_input_pin(tmp_path, monkeypatch, asset, message):
    altered = tmp_path / "altered.md"
    altered.write_bytes(getattr(prompt, asset).read_bytes() + b"\n")
    monkeypatch.setattr(prompt, asset, altered)
    with pytest.raises(ValueError, match=message):
        prompt.render_analyze_prompt()


def test_rejects_drift_outside_the_insert_in_the_frozen_treatment(tmp_path):
    path = prompt.materialize_analyze_prompt(tmp_path)
    path.write_bytes(path.read_bytes().replace(b"**Locator.**", b"**Changed locator.**", 1))
    with pytest.raises(ValueError, match="frozen analyze prompt differs"):
        prompt.verify_analyze_prompt(path)


def test_only_extraction_uses_the_opt_in_template_and_its_digest(tmp_path, monkeypatch):
    monkeypatch.setattr(ingest, "WHOLE_DOCUMENT_TARGET_CHARS", 180)
    monkeypatch.setattr(ingest, "WHOLE_DOCUMENT_MAX_CHARS", 210)
    heading = "Japan equities"
    quote = "We are overweight through year-end."
    document = tmp_path / "source.md"
    preceding = "Background only. " * 8
    trailing = "Portfolio context. " * 4
    document.write_text(f"# {heading}\n\n{preceding}\n\n{quote} {trailing}\n", encoding="utf-8")
    source = ingest.SourceRecord("s", "Fixture firm", "", "Outlook", "", "", "md", document)
    treatment = prompt.materialize_analyze_prompt(tmp_path)
    requests = []

    def fake_runner(command, rendered):
        inputs = json.loads(rendered.rsplit("## Machine-readable inputs\n", 1)[1])
        requests.append(rendered)
        if "candidates" in inputs:
            assert [candidate["evidence_quote"] for candidate in inputs["candidates"]] == [quote]
            response = {"verdicts": [dict(index=0, supports_view="pass", forward_looking="pass",
                                          asset_match="pass", evidence_strength="decisive")]}
        elif "### Current chunk (new evidence)\n" in rendered:
            assert f"### Governing headings (context only)\n{heading}" in rendered
            current = rendered.split("### Current chunk (new evidence)\n", 1)[1].split("\n-----", 1)[0]
            assert quote in current and heading not in current
            response = {"summary": "Allocation outlook.", "candidates": [dict(
                source_id="s", chunk_id=inputs["chunk_id"], sub_asset_raw=heading,
                sub_asset_class="Japan Equities", taxonomy_match="semantic", view="O",
                call_language="explicit_stance", evidence_kind="prose", evidence_quote=quote,
                locator=inputs["chunk_id"], reasoning=f"The overweight applies to {heading}.", basis="stated",
            )]}
        else:
            response = {"summary": "Sector background.", "candidates": []}
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps(response), stderr="")

    processing = []
    for name, options in (("control", {}), ("treatment", {"analyze_prompt": treatment})):
        result, failures, run_dir = run.run_pipeline(
            sources=[source], run_id=name, engine="claude", model="sonnet", runner=fake_runner,
            out_root=tmp_path / "runs", text_layout="whole_document", **options,
        )
        assert not failures
        assert [call.candidate.evidence_quote for call in result.scored_calls] == [quote]
        records = parse_source_records((run_dir / "source_records.json").read_text(encoding="utf-8"))
        processing.append({ref.stage: ref for ref in records.processing})

    control_first, control_analyze, control_checker, treatment_first, treatment_analyze, treatment_checker = requests
    rule = prompt.EVIDENCE_RULE.read_text(encoding="utf-8")
    assert "scope from a context-only heading in `reasoning`" in treatment_analyze
    assert treatment_first.replace(rule, "", 1) == control_first
    assert treatment_analyze.replace(rule, "", 1) == control_analyze
    assert rule not in control_checker and rule not in treatment_checker
    control, treated = processing
    control_prompts = control.pop("extraction").prompt_sha256
    treatment_prompts = treated.pop("extraction").prompt_sha256
    assert control_prompts["analyze_chunk.md"] == prompt.BASELINE_SHA256
    assert treatment_prompts == {**control_prompts, "analyze_chunk.md": prompt.TREATMENT_SHA256}
    assert control == treated
