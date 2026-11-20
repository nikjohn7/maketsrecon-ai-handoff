from __future__ import annotations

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
from marketsrecon.summarize import bind_pages, parse_firm_page
from tests.results_support import synthetic_results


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
