from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

import pytest
from docx import Document

from marketsrecon import results as rc, summarize
from marketsrecon.recording import RecordingContext
from marketsrecon.summarize import (
    RES_SAME_CALL,
    RES_SAME_VIEW,
    RES_SINGLE,
    RES_SUPERSEDED,
    RES_UNRESOLVED,
    bind_pages,
    parse_firm_page,
    reconcile_firm_calls,
)
from tests.results_support import synthetic_results


_OUTPUT_COLUMNS = (
    "Firm", "Date", "Source", "URL", "Sub-Asset Class", "Asset Class Category",
    "Canva Groupings", "Asset Class", "View", "Full Commentary", "confidence",
    "band", "review_flag", "basis", "checker_strength", "call_language",
)
_CC_COLUMNS = (
    "Firm", "Sub-Asset Class", "views", "run_files", "source_titles", "dates",
    "confidence_bands", "bucket", "agent_verdict", "note", "needs_human",
)


def _orow(firm: str, leaf: str, view: str, **extra: str) -> dict[str, str]:
    base = {
        "Firm": firm,
        "Date": extra.get("Date", "1/1/2026"),
        "Source": extra.get("Source", f"{firm} Outlook"),
        "URL": extra.get("URL", "http://example.com"),
        "Sub-Asset Class": leaf,
        "View": view,
        "Full Commentary": extra.get("Full Commentary", f"{firm} on {leaf}."),
        "confidence": extra.get("confidence", "80"),
        "band": extra.get("band", "High"),
    }
    return base


def _write_output(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=_OUTPUT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _write_crosscheck(path: Path, entries: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=_CC_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(entries)


def _cc(firm: str, leaf: str, verdict: str, *, needs_human: str = "false", note: str = "") -> dict[str, str]:
    return {
        "Firm": firm,
        "Sub-Asset Class": leaf,
        "bucket": "conflicting_views",
        "agent_verdict": verdict,
        "note": note,
        "needs_human": needs_human,
    }


class ReconcileTests(unittest.TestCase):
    """One test per Task 2 bucket, including unresolved-keeps-both."""

    def _finals(self, tmp: Path, files: list[list[dict[str, str]]], cc: list[dict[str, str]] | None):
        paths = []
        for i, rows in enumerate(files):
            p = tmp / f"out{i}.csv"
            _write_output(p, rows)
            paths.append(p)
        cc_path = None
        if cc is not None:
            cc_path = tmp / "crosscheck.csv"
            _write_crosscheck(cc_path, cc)
        return {(f.firm_key, f.leaf): f for f in reconcile_firm_calls(paths, cc_path)}

    def test_single_key_is_final(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            finals = self._finals(Path(tmp), [[_orow("Acme", "US Equities", "O")]], None)
            call = finals[("acme", "US Equities")]
            self.assertEqual(RES_SINGLE, call.resolution)
            self.assertFalse(call.unresolved)
            self.assertEqual("O", call.view)

    def test_duplicate_same_view_keeps_highest_confidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            finals = self._finals(
                Path(tmp),
                [
                    [_orow("Acme", "US Equities", "O", confidence="80", **{"Full Commentary": "LOW"})],
                    [_orow("Acme", "US Equities", "O", confidence="90", **{"Full Commentary": "HIGH"})],
                ],
                None,
            )
            call = finals[("acme", "US Equities")]
            self.assertEqual(RES_SAME_VIEW, call.resolution)
            self.assertFalse(call.unresolved)
            self.assertEqual("HIGH", call.commentary)
            self.assertEqual(2, len(call.provenance))

    def test_conflicting_superseded_keeps_most_recent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            finals = self._finals(
                Path(tmp),
                [
                    [_orow("Acme", "US Equities", "O", Date="1/1/2026")],
                    [_orow("Acme", "US Equities", "U", Date="6/1/2026")],
                ],
                [_cc("Acme", "US Equities", "superseded", note="June reading supersedes January")],
            )
            call = finals[("acme", "US Equities")]
            self.assertEqual(RES_SUPERSEDED, call.resolution)
            self.assertFalse(call.unresolved)
            self.assertEqual("U", call.view)  # the June (more recent) row wins

    def test_conflicting_same_call_keeps_one_highest_confidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            finals = self._finals(
                Path(tmp),
                [
                    [_orow("Acme", "US Equities", "O", confidence="70")],
                    [_orow("Acme", "US Equities", "N", confidence="85")],
                ],
                [_cc("Acme", "US Equities", "same_call", note="same substance")],
            )
            call = finals[("acme", "US Equities")]
            self.assertEqual(RES_SAME_CALL, call.resolution)
            self.assertFalse(call.unresolved)
            self.assertEqual("N", call.view)  # highest-confidence row kept

    def test_conflicting_needs_human_keeps_both_unresolved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            finals = self._finals(
                Path(tmp),
                [
                    [_orow("Acme", "US Equities", "O")],
                    [_orow("Acme", "US Equities", "U")],
                ],
                [_cc("Acme", "US Equities", "needs_human", needs_human="true")],
            )
            call = finals[("acme", "US Equities")]
            self.assertEqual(RES_UNRESOLVED, call.resolution)
            self.assertTrue(call.unresolved)
            self.assertEqual(("O", "U"), call.views)
            self.assertEqual("", call.view)
            self.assertEqual(2, len(call.provenance))

    def test_conflicting_without_crosscheck_is_unresolved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            finals = self._finals(
                Path(tmp),
                [
                    [_orow("Acme", "US Equities", "O")],
                    [_orow("Acme", "US Equities", "U")],
                ],
                None,
            )
            call = finals[("acme", "US Equities")]
            self.assertEqual(RES_UNRESOLVED, call.resolution)
            self.assertTrue(call.unresolved)
            self.assertEqual(("O", "U"), call.views)


def test_summaries_preserve_authoritative_calls_and_document_lineage(tmp_path):
    data = synthetic_results()
    results_path = tmp_path / "results.json"
    results_path.write_text(rc.dumps(data), encoding="utf-8")
    run = tmp_path / "run"
    by_document = rc.results_by_document(data)
    passages = {p.passage_id: p for p in data.passages}
    documents = {d.source_id: d for d in data.documents}
    firms = {d.firm for d in data.documents}
    seen = set()
    for doc in data.documents:
        directory = tmp_path / "work" / "run" / doc.source_id
        directory.mkdir(parents=True)
        key = doc.source_id.removesuffix("-source")
        (directory / "native.md").write_text(f"{key} source")
        if doc.pdf_sha256 is not None and doc.pdf_sha256 != doc.source_sha256:
            (directory / "paired.pdf").write_text(f"{key} pdf")
        (directory / "chunks.json").write_text('[{"source_path": "native.md"}]')
        (directory / "memory.md").write_text("Synthetic narrative context")

    def runner(command, prompt):
        inputs = json.loads(prompt.split("## Machine-readable inputs\n", 1)[1])
        if "native_source_path" in inputs:
            doc = documents[inputs["source_id"]]
            seen.add(doc.source_id)
            assert inputs["date"] == doc.date_iso
            assert "Synthetic narrative context" in prompt
            if doc.source_type == "md":
                assert Path(inputs["native_source_path"]).name == "native.md"
            expected = by_document[doc.document_version_id]
            assert [(c["sub_asset_leaf"], c["view"], c["review_status"]) for c in inputs["kept_calls"]] == [
                (r.sub_asset_class, r.view, r.review_status) for r in expected
            ]
            for call, result in zip(inputs["kept_calls"], expected, strict=True):
                assert call["passages"]
                expected_spans = [
                    list(passages[key].spans) for key in result.passage_ids
                    if passages[key].document_version_id == doc.document_version_id
                ]
                assert [p["evidence"] for p in call["passages"]] == expected_spans
            payload = {"firm": "Model copy", "document_title": "Model copy",
                       "themes": [], "stances": [{"asset_class": "Invented", "stance": "mixed"}]}
            stdout = json.dumps(payload)
        else:
            firm = inputs["firm"]
            seen.add(firm)
            expected = [r for r in rc.results_by_firm(data) if r.firm_key == summarize.normalize_firm(firm)]
            actual = inputs["final_calls"]
            assert [(c["sub_asset_leaf"], c["view"], c["resolution"], c["review_status"]) for c in actual] == [
                (r.sub_asset_class, r.view, rc.to_plain(r.resolution), r.review_status) for r in expected
            ]
            assert all("stances" not in digest for digest in inputs["digests"])
            stdout = f"# {firm}\n\n## Sources\n- Synthetic\n"
        return subprocess.CompletedProcess(command, 0, stdout, "")

    digests = tmp_path / "digests"
    for path in summarize.run_digests(run, results_path, digests, runner=runner):
        digest = json.loads(path.read_text())
        doc = documents[path.stem]
        assert digest["firm"] == doc.firm
        assert [s["stance"] for s in digest["stances"]] == [
            rc.VIEW_WORDS[r.view].lower() for r in by_document[doc.document_version_id]
        ]
    pages = tmp_path / "pages"
    written = summarize.run_firmpages(digests, results_path, pages, runner=runner)
    assert len(written) == len(firms)
    assert seen == firms | documents.keys()
    for page in written:
        metadata = json.loads(page.with_suffix(".results.json").read_text())
        text = page.read_text()
        firm = text.splitlines()[0][2:]
        for result in data.results:
            if result.firm_key == summarize.normalize_firm(firm) and result.resolution.status == "unresolved":
                assert "## Unresolved allocation calls" in text
                assert f"- {result.sub_asset_class}: {rc.VIEW_WORDS[result.view]}" in text
        assert metadata == {"results_content_sha256": data.content_sha256,
                            "page_sha256": hashlib.sha256(page.read_bytes()).hexdigest()}

    doc = data.documents[0]
    native = tmp_path / "work" / "run" / doc.source_id / "native.md"
    native.write_text("A later document version with the same source ID")
    with pytest.raises(summarize.SummarizeError, match="native document version does not match"):
        summarize.run_digests(run, results_path, digests, runner=lambda *_: pytest.fail("dispatched"))

    path = next(digests.glob("*.json"))
    stale = json.loads(path.read_text())
    stale["results_content_sha256"] = "different"
    path.write_text(json.dumps(stale))
    with pytest.raises(summarize.SummarizeError, match="different results"):
        summarize.run_firmpages(digests, results_path, pages, runner=lambda *_: pytest.fail("dispatched"))


def test_firm_page_parser_requires_heading_and_sources():
    with pytest.raises(ValueError):
        parse_firm_page("no heading and no sources")
    with pytest.raises(ValueError):
        parse_firm_page("# Acme\n\nbody but no sources section")
    assert parse_firm_page("# Acme\n\n## Sources\n- Acme\n").startswith("# Acme")


def test_firm_page_repair_requests_markdown(tmp_path):
    from scripts.check_summary_control import request

    attempts = []

    def runner(command, prompt):
        attempts.append((command, prompt))
        stdout = "missing heading" if len(attempts) == 1 else "# Synthetic\n\n## Sources\n"
        return subprocess.CompletedProcess(command, 0, stdout, "")

    context = RecordingContext("summary", tmp_path / "records", "firm_page")
    summarize.write_firm_page("Synthetic", [], [], [], engine="claude", model="claude-sonnet-5-5",
                              effort="high", runner=runner, context=context)
    first, repair = attempts
    assert "Return only corrected Markdown." in repair[1]
    original_key, original_is_repair, _ = request(*first)
    repair_key, repair_is_repair, _ = request(*repair)
    assert original_key == repair_key
    assert not original_is_repair and repair_is_repair


class BinderTests(unittest.TestCase):
    def _pages(self, tmp: Path) -> Path:
        pages = tmp / "pages"
        pages.mkdir()
        (pages / "acme.md").write_text(
            "# Acme\n\nFraming paragraph.\n\n## Macro: shift\n- named specific\n\n"
            "## Sources\n- [Acme A](http://a)\n- [Acme B](http://b)\n",
            encoding="utf-8",
        )
        (pages / "beta.md").write_text(
            "# Beta\n\nBeta framing.\n\n## Equities\nProse line.\n\n## Sources\n- [Beta X](http://x)\n",
            encoding="utf-8",
        )
        return pages

    def _document_xml(self, path: Path) -> bytes:
        with zipfile.ZipFile(path) as archive:
            return archive.read("word/document.xml")

    def test_docx_has_expected_headings_and_pagebreaks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            out = bind_pages(self._pages(tmp), tmp / "sample.docx", title="2026 Summaries")
            document = Document(str(out))
            h1 = [p.text for p in document.paragraphs if p.style.name == "Heading 1"]
            self.assertEqual(["Acme", "Beta"], h1)
            # One break after the title and one between firms.
            self.assertEqual(2, self._document_xml(out).count(b"w:type=\"page\""))

    def test_content_stable_across_two_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pages = self._pages(tmp)
            a = bind_pages(pages, tmp / "a.docx")
            b = bind_pages(pages, tmp / "b.docx")
            self.assertEqual(self._document_xml(a), self._document_xml(b))


if __name__ == "__main__":
    unittest.main()
