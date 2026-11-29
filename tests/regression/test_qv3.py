"""Bounded deterministic checks; this is not extraction/assembly replay."""
from collections import Counter
from dataclasses import asdict
import json
import re

import pytest

from marketsrecon.run import call_parsed as imported_call_parsed
from tests.qv3_support import (
    COMBINED, RUNS, SPLITS, assert_csv, assert_rows, assert_twins, assert_xlsx,
    csv_table, docx_text, normalize_work_paths, sources, text,
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_d1_integrity(qv3):
    # The autouse session fixture hashes the complete manifest before any test.
    assert qv3.is_dir()


def test_available_qv3_contract_records(qv3):
    # The Task 07 measurement builds only records whose inputs were saved.
    # Missing candidates/checker verdicts still prohibit a full results file.
    from scripts.results_feasibility import build_qv3

    data = build_qv3(qv3)
    assert (data.results, data.passages, data.audit_rows) == (225, 403, 403)
    assert len(data.saved_result_records) == 225
    assert [row.output_ordinal for row in data.saved_result_records] == list(range(225))
    assert sum(row.review_status != "none" for row in data.saved_result_records) == 45
    assert data.measured_ids_unique == 225
    assert data.band_mismatches == data.origin_mismatches == 0
    assert data.page_rule_mismatches == data.flagged_page_violations == 0
    assert not data.locator_problems
    assert data.gate_disagreements == 0


def test_model_guard_blocks_preimported_alias(scratch, monkeypatch):
    import subprocess
    from marketsrecon.recording import RecordingContext
    from marketsrecon import llm

    # Capturing call provenance uses Git, also through subprocess.run. Keep this
    # guard focused on provider dispatch, with an explicit recording context.
    monkeypatch.setattr(llm.provenance, "collect", lambda: {"implementation": "synthetic", "commit": "synthetic"})

    def unexpected_subprocess(*args, **kwargs):
        raise AssertionError("model subprocess must not start")

    monkeypatch.setattr(subprocess, "run", unexpected_subprocess)
    prompt = scratch / "synthetic-prompt.md"
    prompt.write_text("synthetic prompt", encoding="utf-8")
    with pytest.raises(pytest.fail.Exception, match="must not call models or the network"):
        imported_call_parsed(prompt, {}, engine="claude", parser=lambda value: value,
                             context=RecordingContext("guard", scratch / "model-records", "guard"))


@pytest.mark.parametrize("source_name,target,count", [
    ("output.csv", "output.pre-reconcile.csv", 238),
    ("failures.csv", "failures.csv", 269),
    ("failures-client.csv", "failures-client.splits.csv", 75),
])
def test_d2_combine(qv3, source_name, target, count):
    combined = []
    columns, expected = csv_table(qv3 / COMBINED / target)
    for split in SPLITS:
        names, rows = csv_table(qv3 / RUNS / split / source_name)
        assert set(names) == set(columns)
        combined.extend(rows)
    assert len(combined) == len(expected) == count
    assert_rows(combined, expected, context="D2 " + target)


def test_d3_failure_folding(qv3):
    from marketsrecon.export import merge_failure_rows
    base = qv3 / COMBINED
    actual = merge_failure_rows(csv_table(base / "failures-client.splits.csv")[1],
                                csv_table(base / "reconcile-failures-client.csv")[1])
    expected = csv_table(base / "failures-client.csv")[1]
    assert len(actual) == len(expected) == 88
    assert_rows(actual, expected, context="D3 canonical failure order", ordered=True)


def test_d4_export(qv3, scratch):
    from marketsrecon.export import export_saved_csv
    base = qv3 / COMBINED
    report = export_saved_csv(base / "output.csv", scratch, failures_csv=base / "failures-client.csv")
    assert (report["rows_out"], report["review_rows"], report["failure_rows"]) == (225, 45, 88)
    differences = []
    for stem in ("output-client", "failures-client"):
        for compare, suffix in ((assert_csv, ".csv"), (assert_xlsx, ".xlsx")):
            try:
                # Only regenerated CSVs use the product's protected encoding.
                # Validate that encoding, then compare logical cells to qv3.
                options = {"spreadsheet_escaped": True} if suffix == ".csv" else {}
                compare(scratch / (stem + suffix), base / "client-package" / (stem + suffix), **options)
            except AssertionError as exc:
                differences.append(str(exc))
        # XLSX holds native text; CSV's transport escape must decode to it.
        try:
            assert_twins(scratch / (stem + ".csv"), scratch / (stem + ".xlsx"),
                         spreadsheet_escaped=True)
        except AssertionError as exc:
            differences.append(stem + ": " + str(exc))
    assert not differences, "D4: " + "; ".join(differences)


@pytest.mark.parametrize("split", (1, 2, 3))
def test_d5_pdf_inventory(qv3, split):
    from marketsrecon.pdfinventory import page_reports
    inventory = csv_table(qv3 / RUNS / "pdf-inventory/pdf-inventory.csv")[1]
    for source in sources(qv3, split):
        reports = page_reports(source.local_path, source.pdf_path)
        expected = [row for row in inventory if row["document"] == source.source and row["firm"] == source.firm]
        assert expected, "D5 source missing from inventory"
        # Paths are checked independently; only generated absolute prefixes differ.
        for row in expected:
            assert (qv3 / row["md_path"]).resolve() == source.local_path
            assert (qv3 / row["pdf_path"]).resolve() == source.pdf_path
        keys = tuple(asdict(reports[0]))
        assert_rows([{k: str(v) for k, v in asdict(r).items()} for r in reports],
                    [{k: row[k] for k in keys} for row in expected], context="D5 page measures")
        meta = read_json(qv3 / RUNS / "work" / SPLITS[split-1] / source.source_id / "ingest_meta.json")
        assert [r.page for r in reports if r.flagged] == meta["flagged_pages"]


@pytest.mark.parametrize("split", (1, 2, 3))
def test_d6_ingest(qv3, scratch, split):
    from marketsrecon.ingest import create_snapshot
    differences = []
    for source in sources(qv3, split):
        create_snapshot(source, scratch, legacy_fixed_width=True)
        relative = RUNS / "work" / SPLITS[split-1] / source.source_id
        expected, actual = qv3 / relative, scratch / source.source_id
        for name in ("snapshot.txt", "pdf_snapshot.txt"):
            if text((actual / name).read_text()) != text((expected / name).read_text()):
                differences.append(source.source_id + ": " + name)
        for name in ("chunks.json", "ingest_meta.json"):
            a = normalize_work_paths(read_json(actual / name), actual)
            e = normalize_work_paths(read_json(expected / name), relative)
            if a != e:
                fields = sorted(k for k in a if a[k] != e[k]) if isinstance(a, dict) else ["chunks"]
                differences.append(source.source_id + ": " + name + " fields=" + ",".join(fields))
    assert not differences, "D6 differences: " + "; ".join(differences)


# Task 06's reviewed column-ordered fallback (tasks/06-tikehau-control-decision.md)
# changes exactly these saved not_found audits: (cited page confirmed, page
# added). Every confirmation equals the model's own cited page; no page is
# corrected to a different one and none is ambiguous. Rows re-checked after
# saving change only through those segments.
D7_COLUMN_DELTA = {1: (7, 25), 2: (3, 0), 3: (10, 17)}
D7_COLUMN_CHANGED_ROWS = {1: 30, 2: 3, 3: 21}

# Task 12 retains model citations on saved not_found audits. Indices are
# one-based data rows in each split's pagecheck-audit.csv, excluding headers.
D7_KEPT_CITED = {
    1: {
        3: 15, 32: 21, 42: 21, 45: 21, 47: 21, 48: 21, 50: 21, 56: 21,
        170: 12, 172: 6, 175: 12, 178: 12, 179: 3, 184: 7, 187: 12, 188: 3,
        192: 12, 194: 12, 195: 12, 197: 12, 199: 12, 201: 12,
    },
    2: {37: 8, 64: 1, 65: 4, 66: 1, 67: 1, 68: 4, 69: 4},
    3: {
        1: 8, 38: 16, 44: 14, 48: 18, 57: 11, 62: 20, 63: 21, 65: 20,
        66: 20, 67: 20, 68: 20, 69: 21, 70: 3, 71: 6, 72: 11, 73: 3,
        74: 7, 75: 3, 76: 7, 77: 11, 78: 7, 79: 11, 80: 7, 81: 7,
        82: 7, 83: 7, 84: 8, 85: 9, 86: 10, 87: 11, 88: 11, 89: 11,
    },
}
D7_COLUMN_VERIFIED_CITED = {
    1: {3, 32, 42, 45, 47, 48, 50},
    2: {65, 68, 69},
    3: {38, 48, 57, 62, 63, 65, 66, 67, 68, 85},
}

@pytest.mark.parametrize("split", (1, 2, 3))
def test_d7_pagecheck(qv3, split):
    from marketsrecon.commentary import Segment
    from marketsrecon.pagecheck import (ADDED, CONFIRMED, NOT_FOUND, check_segment,
                                        load_pdf_column_pages, load_pdf_pages, page_check,
                                        segment_note, with_page)
    from marketsrecon.csvio import clean_row
    base = qv3 / RUNS / SPLITS[split-1]
    mapping = {s.source.lower(): s.pdf_path for s in sources(qv3, split)}
    pages = {key: load_pdf_pages(path) for key, path in mapping.items()}
    columns = {key: load_pdf_column_pages(path) for key, path in mapping.items()}
    rows = csv_table(base / "output.csv")[1]
    whole_page, audit = page_check(rows, mapping, column_fallback=False)
    # Already checked rows may retain not_found/ambiguous unpaged quotes. They
    # must stay unchanged, rather than being falsely classified as confirmed.
    differences = []
    try:
        # pagecheck.main writes with csvio.clean_row; compare that observable
        # serialization, not in-memory separator spacing against saved CSV.
        assert_rows([clean_row(row) for row in whole_page], rows,
                    context="D7 post-check idempotence", ordered=True)
    except AssertionError as exc:
        differences.append(str(exc))
    assert len(audit) >= len(rows)
    checked, column_audit = page_check(rows, mapping)
    assert len(column_audit) == len(audit)
    changed = [(before, clean_row(after)) for before, after in zip(rows, checked) if clean_row(after) != before]
    if len(changed) != D7_COLUMN_CHANGED_ROWS[split]:
        differences.append(f"column fallback changed {len(changed)} saved rows")
    for before, after in changed:
        fields = {key for key in before if before[key] != after[key]}
        if not fields <= {"Full Commentary", "Locator", "Reviewer Notes"} or (
                "reading its columns in order" not in after["Reviewer Notes"]):
            differences.append(f"column fallback changed fields {sorted(fields)}")
    saved = csv_table(base / "pagecheck-audit.csv")[1]
    audit_differences = []
    delta = Counter()
    kept = {False: {}, True: {}}
    for index, row in enumerate(saved, 1):
        segment = Segment(row["Source"], row["locator_before"], "", row["evidence"])
        expected = (row["outcome"], text(row["locator_after"]), row["cited_pages"], row["found_pages"])
        for source_columns in (None, lambda key=row["Source"].lower(): columns[key]):
            replay = check_segment(segment, pages[row["Source"].lower()], source_columns)
            actual = (replay.outcome, text(replay.locator), ", ".join(f"p.{p}" for p in replay.cited), ", ".join(f"p.{p}" for p in replay.found))
            if actual == expected:
                continue
            reviewed = (source_columns is not None and replay.by_columns and len(replay.found) == 1
                        and row["outcome"] == NOT_FOUND and row["found_pages"] == ""
                        and ((replay.outcome == CONFIRMED and replay.cited == replay.found
                              and replay.locator == row["locator_before"])
                             or (replay.outcome == ADDED and not replay.cited
                                 and replay.locator == with_page(row["locator_before"], replay.found[0]))))
            if reviewed:
                delta[replay.outcome] += 1
            elif (row["outcome"] == replay.outcome == NOT_FOUND
                  and len(replay.cited) == 1 and actual[2:] == expected[2:]
                  and replay.locator == row["locator_before"]
                  and segment_note(replay, "", False) ==
                  f"{row['cited_pages']} not text-verified (quote not found word for word in the PDF text)"):
                kept[source_columns is not None][index] = replay.cited[0]
            else:
                audit_differences.append(index)
    if audit_differences:
        differences.append(f"saved before-locator audit mismatches: {audit_differences}")
    if (delta[CONFIRMED], delta[ADDED]) != D7_COLUMN_DELTA[split]:
        differences.append(f"column fallback delta {dict(delta)} differs from the reviewed delta")
    expected_kept = D7_KEPT_CITED[split]
    assert kept[False] == expected_kept
    assert kept[True] == {
        index: page for index, page in expected_kept.items()
        if index not in D7_COLUMN_VERIFIED_CITED[split]
    }
    assert not differences, "D7: " + "; ".join(differences)


def structure_issues(rows, taxonomy, metadata, flagged):
    """Apply the same evidence/source/taxonomy audit to split and merged rows."""
    from marketsrecon.commentary import PDF_READ_MARKER, commentary_from_row
    from marketsrecon.ingest import slugify
    issues = Counter()
    for row in rows:
        for key in ("Firm", "Source", "Sub-Asset Class", "View", "Full Commentary", "Verbatim Evidence", "Reasoning"):
            if not row[key].strip(): issues["missing " + key] += 1
        for key, value in taxonomy.output_fields_for(row["Sub-Asset Class"]).items():
            if row[key] != value: issues["taxonomy " + key] += 1
        if row["URL"]: issues["unexpected URL"] += 1
        segments = commentary_from_row(row).segments
        origins = {"pdf" if PDF_READ_MARKER in s.locator else "markdown" for s in segments}
        origin = next(iter(origins)) if len(origins) == 1 else "both"
        if origin != row["evidence_origin"]: issues["evidence origin"] += 1
        ids = [slugify(f"{row['Firm']} {title.strip()}") for title in row["Source"].split("|") if title.strip()]
        assert ids and all(sid in metadata for sid in ids)
        if row["Date"] and row["Date"] not in {metadata[sid]["date"] for sid in ids}:
            issues["date not found by ingest"] += 1
        for segment in segments:
            if PDF_READ_MARKER in segment.locator:
                match = re.search(r"p\.\s*(\d+)", segment.locator)
                own = slugify(f"{row['Firm']} {segment.title}") if segment.title else ids[0]
                if not match or int(match[1]) not in flagged[own]:
                    issues["PDF page outside own source flagged chunks"] += 1
    return issues


@pytest.mark.parametrize("split", (1, 2, 3))
def test_d8_structure(qv3, split):
    from marketsrecon.taxonomy import Taxonomy
    base = qv3 / RUNS / SPLITS[split-1]
    manifest = (base / "manifest.md").read_text()
    def count(name):
        return int(re.search(r"^- " + re.escape(name) + r": (\d+)", manifest, re.M)[1])
    rows = csv_table(base / "output.csv")[1]
    failures = csv_table(base / "failures.csv")[1]
    assert count("candidates") == count("kept") + count("failed")
    assert count("kept") == len(rows)
    assert count("failed") + count("chunk failures (no candidate)") == len(failures)
    assert count("chunk failures (no candidate)") == 0
    taxonomy = Taxonomy.from_csv()
    work = qv3 / RUNS / "work" / SPLITS[split-1]
    metadata, flagged = {}, {}
    for source in sources(qv3, split):
        folder = work / source.source_id
        chunks = read_json(folder / "chunks.json")
        headings = re.findall(r"^## Chunk (.+)$", (folder / "memory.md").read_text(), re.M)
        assert headings == [c["chunk_id"] for c in chunks]
        pages = set()
        for chunk in chunks:
            match = re.fullmatch(r"pdf:p(\d+)-(\d+)", chunk["chunk_id"])
            if match:
                pages.update(range(int(match[1]), int(match[2])+1))
        meta = read_json(folder / "ingest_meta.json")
        assert pages == set(meta["flagged_pages"])
        metadata[source.source_id], flagged[source.source_id] = meta, pages
    issues = structure_issues(rows, taxonomy, metadata, flagged)
    for stem in ("output-client", "failures-client"):
        assert_twins(base / (stem + ".csv"), base / (stem + ".xlsx"))
    assert not issues, f"D8 structure differences: {dict(issues)}"


def test_d8_combined_structure(qv3):
    from marketsrecon.taxonomy import Taxonomy
    rows = csv_table(qv3 / COMBINED / "output.csv")[1]
    assert len(rows) == 225
    assert sum(row["review_flag"] in {"review", "strong_review"} for row in rows) == 45
    taxonomy = Taxonomy.from_csv()
    metadata, flagged = {}, {}
    for split in (1, 2, 3):
        for source in sources(qv3, split):
            folder = qv3 / RUNS / "work" / SPLITS[split-1] / source.source_id
            meta = read_json(folder / "ingest_meta.json")
            metadata[source.source_id], flagged[source.source_id] = meta, set(meta["flagged_pages"])
    differences = structure_issues(rows, taxonomy, metadata, flagged)
    failures = csv_table(qv3 / COMBINED / "failures.csv")[1]
    assert len(failures) == 269
    assert all(row["reason_code"] for row in failures)
    for stem in ("output-client", "failures-client"):
        assert_twins(qv3 / COMBINED / "client-package" / (stem + ".csv"),
                     qv3 / COMBINED / "client-package" / (stem + ".xlsx"))
    assert not differences, f"D8 combined structure differences: {dict(differences)}"


def test_d11_binder(qv3, scratch):
    from marketsrecon.summarize import bind_pages
    actual = bind_pages(qv3 / RUNS / "firmpages-qv3", scratch / "binder.docx")
    expected = qv3 / COMBINED / "client-package/firm-summaries.docx"
    if docx_text(actual) != docx_text(expected):
        raise AssertionError("D11 binder paragraph/section text differs")


def test_d9_unavailable_inputs(qv3):
    # A boundary check, NOT a rescoring pass. Columns/metadata cannot establish
    # the original candidate taxonomy match/conflict or categorical verdict.
    missing = {"taxonomy_match", "conflict", "evidence_kind", "evidence_spans",
               "supports_view", "forward_looking", "asset_match"}
    for i, split in enumerate(SPLITS, 1):
        columns, rows = csv_table(qv3 / RUNS / split / "output.csv")
        assert rows and missing.isdisjoint(columns)
        for source in sources(qv3, i):
            assert missing.isdisjoint(read_json(qv3 / RUNS / "work" / split / source.source_id / "ingest_meta.json"))
    columns, rows = csv_table(qv3 / COMBINED / "output.csv")
    assert len(rows) == 225 and missing.isdisjoint(columns)


def test_d10_reconcile_recorded_decisions(qv3, monkeypatch):
    from marketsrecon import reconcile as r
    from marketsrecon.taxonomy import Taxonomy
    from marketsrecon.csvio import clean_row
    from tests.qv3_reconcile import nearleaf_replayer, scope_replayer
    base = qv3 / COMBINED
    scope = csv_table(base / "reconcile-audit.csv")[1]
    near = csv_table(base / "reconcile-nearleaf-audit.csv")[1]
    assert len(scope) == 24 and len(near) == 35
    monkeypatch.setattr(r, "scope_verdicts", scope_replayer(scope))
    exact = r.run_reconcile([base / "output.pre-reconcile.csv"], use_llm=False)
    assert len(exact.output_rows) == 226
    assert_rows(exact.audit_rows, scope, context="D10 scope/merge audit actions")
    taxonomy = Taxonomy.from_csv()
    monkeypatch.setattr(r, "nearleaf_verdicts", nearleaf_replayer(near, taxonomy))
    result = r.run_near_leaf(exact.output_rows, taxonomy=taxonomy,
                            engine="unused", model=None, effort=None, use_llm=False)
    assert len(result.output_rows) == 225
    assert_rows(result.audit_rows, near, context="D10 near-leaf audit actions")
    # write_outputs serializes internal rows through clean_row. Exercise its
    # exact semantics in memory; the strict comparator stays unchanged.
    assert_rows([clean_row(row) for row in result.output_rows],
                csv_table(base / "output.csv")[1], context="D10 final rows")
    saved_failures = csv_table(base / "reconcile-failures-client.csv")[1]
    assert len(saved_failures) == 13
    assert_rows([clean_row(f.client_row()) for f in exact.failures + result.failures],
                saved_failures, context="D10 reconcile failures", ordered=True)
