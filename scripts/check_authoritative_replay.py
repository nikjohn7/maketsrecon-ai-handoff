"""Regenerate the recorded corrected-control extraction, reconciliation and export.

Historical controls and the POC are read in place. Regenerated client material
lives only in an external TemporaryDirectory and is removed, including on error.
Only counts and field names are printed. Requests, configuration and parsed
judgments must match. The corrected control declares the audited cited-page
changes and a single review-flag change, including on named reconciliation input.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass, replace
from datetime import datetime
from functools import partial
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import csvio, export, llm, pagecheck, reconcile, results as rc, run, sharedevidence
from marketsrecon.commentary import commentary_from_row, row_columns
from marketsrecon.recording import RecordingError, content_hash
from scripts.check_recorded_control import comparison_files, normalized
from scripts.recorded_control import ReplayRunner, forbidden_runner, read_json, run_control_reconciliation, verify_inputs, verify_records
from scripts.replay_recorded_control import SharedEvidenceReplay, replay_legacy_checker
from scripts.check_qv3_acceptance import listing
from tests.qv3_support import assert_twins, csv_table, safe_scratch_base, verify_reference
from tests.results_support import json_schema_errors


NEW_FILES = frozenset({"control/source_records.json", "reconciled/results.json",
                      "reconciled/failures.csv", "reconciled/pagecheck-audit.csv",
                      "reconciled/failures-client.csv", "reconciled/failures-client.xlsx"})
EXPECTED_ATTEMPTS = 42
EXPECTED_SUMMARY_ATTEMPTS = 7
UPSTREAM_DIRS = ("control", "reconciled", "deliverables")
EXPECTED_LEGACY_FILES = frozenset({
    "control/failures.csv", "control/output-client.xlsx", "control/failures-client.csv",
    "control/pagecheck-audit.csv", "control/output.csv", "control/failures-client.xlsx",
    "control/output-client.csv", "reconciled/output-client.xlsx",
    "reconciled/taxonomy-coverage-review.csv", "reconciled/all-failures.csv",
    "reconciled/reconcile-audit.csv", "reconciled/reconcile-failures-client.csv",
    "reconciled/output.csv", "reconciled/output-client.csv", "reconciled/reconcile-nearleaf-audit.csv",
    "deliverables/output-client.xlsx", "deliverables/failures-client.csv",
    "deliverables/failures-client.xlsx", "deliverables/output-client.csv",
})
SEMANTIC_FIELDS = (
    "stage", "source_id", "chunk_id", "attempt", "engine", "model", "effort",
    "configuration", "inputs", "upstream_lineage", "template_variables", "status",
    "parsed_payload", "response_text", "parse_error", "parser", "prompt_file_name",
    "prompt_file_hash", "prompt_template", "full_prompt",
    "configuration_hash", "schema_version",
)
LEGACY_NOT_FOUND_NOTE = (
    "page removed: the quote was not found word for word in the PDF text "
    "(often a table or chart read in summary form)"
)
PAGE_AUDIT = "control/pagecheck-audit.csv"
SOURCE_OUTPUT = "control/output.csv"
RESULT_OUTPUT = "reconciled/output.csv"
CLIENT_DIRS = ("control", "reconciled", "deliverables")
DISPLAY_FIELDS = ("Full Commentary", "Locator", "Reviewer Notes")
PROMPT_TARGETS = {
    "analyze": (run, "ANALYZE_PROMPT"),
    "checker": (run, "CHECK_PROMPT"),
    "arbiter": (run, "ARBITER_PROMPT"),
    "visual_verifier": (run, "QUOTE_VISUAL_PROMPT"),
    "shared_evidence": (sharedevidence, "SELECT_EVIDENCE_PROMPT"),
    "reconcile_scope": (reconcile, "RECONCILE_SCOPE_PROMPT"),
    "reconcile_nearleaf": (reconcile, "RECONCILE_NEARLEAF_PROMPT"),
}


@dataclass(frozen=True)
class ReviewFlagDelta:
    ordinal: int
    view: str
    before: str
    after: str


# Task 14 completion evidence pins these one-based data ordinals. The client
# CSV and workbook twins must follow the same change on each projection.
CORRECTED_CONTROL_REVIEW_FLAGS = {
    SOURCE_OUTPUT: ReviewFlagDelta(89, "UNCERTAIN", "review", "none"),
    RESULT_OUTPUT: ReviewFlagDelta(77, "UNCERTAIN", "review", "none"),
}


def recorded_prompts(live: Path, scratch: Path) -> tuple[dict[str, Path], dict[str, str]]:
    directory = live / "model-records"
    attempts = read_json(directory / "index.json")["attempts"]
    templates: dict[str, bytes] = {}
    inserts: dict[str, str] = {}
    for ordinal, entry in enumerate(attempts[:EXPECTED_ATTEMPTS], 1):
        record = read_json(directory / entry["file"])
        stage = record.get("stage")
        if stage not in PROMPT_TARGETS:
            raise RecordingError(f"attempt {ordinal}: unsupported upstream prompt stage")
        module, attribute = PROMPT_TARGETS[stage]
        name = getattr(module, attribute).name
        template = record.get("prompt_template")
        if record.get("prompt_file_name") != name or not isinstance(template, str):
            raise RecordingError(f"attempt {ordinal}: recorded prompt template is missing or misattributed")
        raw = template.encode("utf-8")
        if hashlib.sha256(raw).hexdigest() != record.get("prompt_file_hash"):
            raise RecordingError(f"attempt {ordinal}: recorded prompt template hash mismatch")
        if templates.setdefault(stage, raw) != raw:
            raise RecordingError(f"attempt {ordinal}: recorded prompt template changed within the stage")
        variables = record.get("template_variables")
        if not isinstance(variables, dict) or content_hash(variables) != record.get("template_variables_hash"):
            raise RecordingError(f"attempt {ordinal}: recorded template variables hash mismatch")
        for key in ("brain_examples", "conventions"):
            if key in variables:
                value = variables[key]
                if not isinstance(value, str) or inserts.setdefault(key, value) != value:
                    raise RecordingError(f"attempt {ordinal}: recorded {key} changed within the run")
    if "analyze" not in templates or inserts.keys() != {"brain_examples", "conventions"}:
        raise RecordingError("recording is missing extraction prompt inputs")
    paths = {}
    for stage, raw in templates.items():
        module, attribute = PROMPT_TARGETS[stage]
        path = scratch / getattr(module, attribute).name
        path.write_bytes(raw)
        paths[stage] = path
    return paths, inserts


def replay_upstream(live: Path, replay: Path, sources: Path) -> None:
    journal = read_json(live / "runner-journal.json")
    runner = ReplayRunner(journal[:EXPECTED_ATTEMPTS], live, replay)
    adapter = SharedEvidenceReplay(runner, replay / "shared-evidence-id-map.json")
    scratch = replay / "recorded-prompts"
    scratch.mkdir()
    paths, inserts = recorded_prompts(live, scratch)
    with ExitStack() as patches:
        pipeline = partial(run.run_pipeline, analyze_prompt=paths["analyze"],
                           brain_text=inserts["brain_examples"], conventions_text=inserts["conventions"])
        patches.enter_context(patch.object(run, "run_pipeline", pipeline))
        snapshot = partial(run.create_snapshot, legacy_fixed_width=True)
        patches.enter_context(patch.object(run, "create_snapshot", snapshot))
        for stage, path in paths.items():
            if stage != "analyze":
                module, attribute = PROMPT_TARGETS[stage]
                patches.enter_context(patch.object(module, attribute, path))
        if "checker" in paths and "{{memory}}" in paths["checker"].read_text(encoding="utf-8"):
            patches.enter_context(patch.object(run, "_check_candidates", replay_legacy_checker))
        patches.enter_context(patch.object(llm, "_default_runner", forbidden_runner))
        patches.enter_context(patch.object(sharedevidence, "judge_groups", adapter))
        run_control_reconciliation(replay, sources, runner)
    runner.finish()


def retained_page_checks(live: Path, replay: Path) -> dict[tuple[str, str, str], pagecheck.SegmentCheck]:
    old_columns, old = csv_table(live / PAGE_AUDIT, spreadsheet_escaped=True)
    new_columns, new = csv_table(replay / PAGE_AUDIT, spreadsheet_escaped=True)
    if old_columns != new_columns or len(old) != len(new):
        raise RecordingError("page audit shape changed")
    retained = {}
    for before, after in zip(old, new):
        if before == after:
            continue
        locator = before["locator_before"]
        cited = pagecheck.cited_pages(locator)
        if (before["outcome"] != pagecheck.NOT_FOUND or not cited or before["found_pages"]
                or pagecheck.strip_page(locator) != before["locator_after"]
                or after != {**before, "locator_after": locator}):
            raise RecordingError("page audit differs beyond cited-page retention")
        key = (before["Source"], before["evidence"], locator)
        retained[key] = pagecheck.SegmentCheck(pagecheck.NOT_FOUND, cited, (), locator)
    if len(retained) != 3:
        raise RecordingError("expected three distinct retained citations in the corrected control")
    return retained


def compare_page_rows(live: Path, replay: Path, name: str, retained: dict,
                      review_flag: ReviewFlagDelta | None = None) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    old_columns, old = csvio.read_csv(live / name)
    new_columns, new = csvio.read_csv(replay / name)
    if old_columns != new_columns or len(old) != len(new):
        raise RecordingError(f"output shape changed: {name}")
    if review_flag is not None:
        if not 1 <= review_flag.ordinal <= len(old):
            raise RecordingError(f"declared review-flag row is missing: {name}")
        before, after = old[review_flag.ordinal - 1], new[review_flag.ordinal - 1]
        if ((before.get("View"), before.get("review_flag")) != (review_flag.view, review_flag.before)
                or (after.get("View"), after.get("review_flag")) != (review_flag.view, review_flag.after)):
            raise RecordingError(f"declared review-flag change did not match: {name}")
    seen = Counter()
    for ordinal, (before, after) in enumerate(zip(old, new), 1):
        restored = after
        if review_flag is not None and ordinal == review_flag.ordinal:
            restored = {**after, "review_flag": review_flag.before}
        if before == restored:
            continue
        commentary = commentary_from_row(after)
        rendered = csvio.clean_row(row_columns(commentary))
        if any(rendered[field] != after[field] for field in DISPLAY_FIELDS):
            raise RecordingError(f"output commentary is inconsistent: {name}")
        segments = []
        notes = commentary.notes
        for segment in commentary.segments:
            key = (segment.title, segment.evidence, segment.locator)
            if check := retained.get(key):
                fragment = pagecheck.segment_note(check, "", False)
                if notes.count(fragment) != 1:
                    raise RecordingError(f"retained citation has an unexpected note: {name}")
                notes = notes.replace(fragment, LEGACY_NOT_FOUND_NOTE, 1)
                segment = replace(segment, locator=pagecheck.strip_page(segment.locator))
                seen[key] += 1
            segments.append(segment)
        original = csvio.clean_row(row_columns(replace(commentary, segments=tuple(segments), notes=notes)))
        if {**restored, **{field: original[field] for field in DISPLAY_FIELDS}} != before:
            raise RecordingError(f"output differs beyond declared changes: {name}")
    if seen != Counter(retained.keys()):
        raise RecordingError(f"retained citation coverage changed: {name}")
    return old, new


def compare_client_twins(live, replay, directory, output_rows, before_book, after_book):
    path = Path(directory) / "output-client.csv"
    before, after = live / path, replay / path
    old_columns, old = csvio.read_csv(before)
    new_columns, new = csvio.read_csv(after)
    source_before, source_after = output_rows
    added = ("Basis", "Checker doubt") if directory != "control" else ()
    if new_columns != [*old_columns, *added] or len(old) != len(new) or len(new) != len(source_after):
        raise RecordingError(f"client columns or row count changed: {directory}")
    fields = (*DISPLAY_FIELDS[1:], "review_flag")
    changes = [
        {field: (old_row[field], new_row[field]) for field in fields
         if old_row[field] != new_row[field]}
        for old_row, new_row in zip(source_before, source_after)
    ]
    for old_row, new_row, changed in zip(old, new, changes):
        expected = dict(old_row)
        for field, (old_value, new_value) in changed.items():
            if old_row[field] != csvio.spreadsheet_cell(old_value):
                raise RecordingError(f"historical client cell differs from its output row: {directory}")
            expected[field] = csvio.spreadsheet_cell(new_value)
        if expected != {field: new_row[field] for field in old_columns}:
            raise RecordingError(f"client cells differ beyond declared changes: {directory}")
    if before_book.keys() != after_book.keys():
        raise RecordingError(f"client workbook sheets changed: {directory}")
    for sheet, cells in before_book.items():
        new_cells = after_book[sheet]
        if len(cells) != len(new_cells) or cells[0] != new_cells[0][:len(old_columns)]:
            raise RecordingError(f"client workbook shape changed: {directory}")
        for old_row, new_row, changed in zip(cells[1:], new_cells[1:], changes):
            expected = list(old_row)
            for field, (old_value, new_value) in changed.items():
                index = old_columns.index(field)
                old_cell = ("s", old_value) if old_value else ("inlineStr", None)
                if old_row[index] != old_cell:
                    raise RecordingError(f"historical workbook cell differs from its output row: {directory}")
                expected[index] = ("s", new_value) if new_value else ("inlineStr", None)
            if expected != new_row[:len(old_columns)]:
                raise RecordingError(f"client workbook cells differ beyond declared changes: {directory}")
    for path in (before, after):
        assert_twins(path, path.with_suffix(".xlsx"), spreadsheet_escaped=True)


def compare_outputs(live: Path, replay: Path, *, review_flags: dict[str, ReviewFlagDelta] | None = None) -> int:
    review_flags = review_flags or {}
    if review_flags.keys() - {SOURCE_OUTPUT, RESULT_OUTPUT}:
        raise RecordingError("declared review-flag change names an unsupported output")
    old = comparison_files(live, UPSTREAM_DIRS)
    new = comparison_files(replay, UPSTREAM_DIRS)
    old.pop("deliverables/firm-summaries.docx", None)
    if set(old) != EXPECTED_LEGACY_FILES or set(new) != EXPECTED_LEGACY_FILES | NEW_FILES:
        raise RecordingError("legacy upstream comparison file set changed")
    locator_files = {PAGE_AUDIT, SOURCE_OUTPUT, RESULT_OUTPUT} | {
        f"{directory}/output-client.{extension}" for directory in CLIENT_DIRS for extension in ("csv", "xlsx")
    }
    differences = sorted(name for name in old if old[name] != new[name] and name not in locator_files)
    if differences:
        raise RecordingError("legacy output mismatch: " + ", ".join(differences))
    if review_flags or any(old[name] != new[name] for name in locator_files):
        retained = retained_page_checks(live, replay)
        source_rows = compare_page_rows(live, replay, SOURCE_OUTPUT, retained, review_flags.get(SOURCE_OUTPUT))
        result_rows = compare_page_rows(live, replay, RESULT_OUTPUT, retained, review_flags.get(RESULT_OUTPUT))
        for directory in CLIENT_DIRS:
            workbook = f"{directory}/output-client.xlsx"
            compare_client_twins(live, replay, directory, source_rows if directory == "control" else result_rows,
                                 old[workbook], new[workbook])
        if new["reconciled/output-client.csv"] != new["deliverables/output-client.csv"]:
            raise RecordingError("authoritative client exports differ")
    return len(old)


def compare_attempts(live: Path, replay: Path, *, source_review_flag: ReviewFlagDelta | None = None) -> int:
    old = read_json(live / "model-records/index.json")["attempts"]
    new = read_json(replay / "model-records/index.json")["attempts"]
    if len(old) != EXPECTED_ATTEMPTS + EXPECTED_SUMMARY_ATTEMPTS or len(new) != EXPECTED_ATTEMPTS:
        raise RecordingError("replay attempt count changed")
    for ordinal, (before, after) in enumerate(zip(old, new), 1):
        records = [read_json(root / "model-records" / entry["file"])
                   for root, entry in ((live, before), (replay, after))]
        for field in SEMANTIC_FIELDS:
            if normalized(records[0][field], live) != normalized(records[1][field], replay):
                raise RecordingError(f"attempt {ordinal}: {field} changed")
        hashed_inputs = []
        for root, record in zip((live, replay), records):
            contents = {}
            for name, expected in record["input_file_hashes"].items():
                path = Path(name)
                raw = path.read_bytes()
                if hashlib.sha256(raw).hexdigest() != expected:
                    raise RecordingError(f"attempt {ordinal}: input file hash mismatch")
                if path.suffix in {".csv", ".txt", ".md", ".json"} and path.is_relative_to(root):
                    raw = normalized(raw.decode("utf-8"), root).encode("utf-8")
                contents[normalized(name, root)] = raw
            hashed_inputs.append(contents)
        before, after = hashed_inputs
        if before != after:
            source = "<CONTROL>/" + SOURCE_OUTPUT
            if (records[0]["stage"] not in {"reconcile_scope", "reconcile_nearleaf"}
                    or source not in before or source not in after
                    or {k: v for k, v in before.items() if k != source} !=
                       {k: v for k, v in after.items() if k != source}):
                raise RecordingError(f"attempt {ordinal}: named input content changed")
            compare_page_rows(live, replay, SOURCE_OUTPUT, retained_page_checks(live, replay), source_review_flag)
    return len(new)


def check_results(replay: Path) -> dict[str, int]:
    from marketsrecon import result_projection
    from marketsrecon.taxonomy import load_taxonomy

    path = replay / "reconciled/results.json"
    data = rc.load_results(path.read_text(encoding="utf-8"))
    generated_at = datetime.fromisoformat(data.batch.generated_at).timestamp()
    # The writer stamps before serialization, at whole-second precision.
    if not 0 <= path.stat().st_mtime - generated_at <= 5:
        raise RecordingError("results generated_at does not match the file write time")
    schema = json.loads((Path(__file__).resolve().parents[1] / "src/marketsrecon/results_schema.json").read_text(encoding="utf-8"))
    errors = json_schema_errors(schema, rc.to_plain(data))
    if errors:
        raise RecordingError("results JSON schema validation failed")
    kinds = Counter(d.kind for d in data.decisions)
    source_failures = [f for f in data.failures if f.reason_code not in rc._RECONCILE_FAILURES]
    client, _ = result_projection.failure_client_rows(data)
    counts = {"results": len(data.results), "failures": len(data.failures),
              "source_failures": len(source_failures), "client_failures": len(client),
              "exact_merges": kinds["reconcile_exact_merge"],
              "near_leaf_merges": kinds["reconcile_near_leaf_merge"]}
    expected = {"results": 101, "failures": 99, "source_failures": 87,
                "client_failures": 30, "exact_merges": 11, "near_leaf_merges": 1}
    if counts != expected:
        raise RecordingError("corrected control contract counts changed")
    check_model_references(data, replay)
    for decision in data.decisions:
        if decision.kind not in {"reconcile_exact_merge", "reconcile_near_leaf_merge"}:
            continue
        member_calls = {cid for m in decision.members for cid in m.call_ids}
        linked = [r for r in data.results if decision.decision_id in r.lineage.decision_ids]
        if len(linked) != 1 or not member_calls <= set(linked[0].lineage.contributing_call_ids):
            raise RecordingError("merge lineage lost contributing calls")
        if decision.kind == "reconcile_near_leaf_merge":
            result = linked[0]
            passages = {p.passage_id: p for p in data.passages}
            if (result.firm_key != "tikehau capital" or result.view != "U"
                    or result.review_status not in {"review", "strong_review"}
                    or result.sub_asset_class != "Duration"
                    or len(result.passage_ids) != 2
                    or any(passages[pid].locator.pages != (5,) for pid in result.passage_ids)):
                raise RecordingError("Tikehau near-leaf acceptance case changed")
    projected_output = result_projection.output_rows(data)
    client_rows, _ = export.client_rows_from_results(data)
    if csvio.read_csv(replay / "deliverables/output-client.csv")[0] != list(export.CLIENT_COLUMNS):
        raise RecordingError("authoritative client columns changed")
    client_failures, reconcile_failures = result_projection.failure_client_rows(data)
    projections = (
        ("reconciled/output.csv", projected_output, False),
        ("deliverables/output-client.csv", client_rows, True),
        ("control/failures.csv", result_projection.source_failure_rows(data), True),
        ("deliverables/failures-client.csv", client_failures, True),
        ("reconciled/reconcile-failures-client.csv", reconcile_failures, True),
        ("control/pagecheck-audit.csv", result_projection.pagecheck_rows(data), True),
        ("reconciled/reconcile-audit.csv", result_projection.exact_audit_rows(data), False),
        ("reconciled/reconcile-nearleaf-audit.csv", result_projection.near_leaf_audit_rows(data), False),
        ("reconciled/taxonomy-coverage-review.csv", result_projection.coverage_rows(data, load_taxonomy()), True),
    )
    for name, rows, escaped in projections:
        columns, expected_rows = csvio.read_csv(replay / name, spreadsheet_escaped=escaped)
        actual = [{key: csvio.clean_cell(row.get(key, "")) for key in columns} for row in rows]
        if actual != expected_rows:
            raise RecordingError("contract projection mismatch: " + name)
    counts["projections"] = len(projections)
    return counts


def check_model_references(data: rc.ResultsFile, replay: Path) -> None:
    """Every attempt pointer resolves to the stage and source that made it."""
    index = read_json(replay / "model-records/index.json")["attempts"]
    attempts = {}
    for entry in index:
        record = read_json(replay / "model-records" / entry["file"])
        key = (record["call_id"], record["attempt"])
        if key in attempts:
            raise RecordingError("duplicate model attempt identity")
        attempts[key] = record
    documents = {document.document_version_id: document for document in data.documents}
    candidates = {candidate.candidate_id: candidate for candidate in data.candidates}
    calls = {call.call_id: call for call in data.validated_calls}

    def resolve(reference, stage, source=None, required=True):
        if reference is None:
            if required:
                raise RecordingError("missing model attempt reference: " + stage)
            return
        record = attempts.get((reference.call_id, reference.attempt))
        if record is None or record["stage"] != stage:
            raise RecordingError("model attempt reference has wrong stage or source: " + stage)
        source_matches = record["source_id"] in source if isinstance(source, set) else record["source_id"] == source
        if not source_matches:
            raise RecordingError("model attempt reference has wrong stage or source: " + stage)

    for candidate in data.candidates:
        source = documents[candidate.document_version_id].source_id
        resolve(candidate.model_record, "analyze", source)
        resolve(candidate.visual_verifier_record, "visual_verifier", source, required=False)
    for passage in data.passages:
        candidate = candidates[calls[passage.call_id].candidate_id]
        resolve(passage.checker.model_record, "checker", documents[candidate.document_version_id].source_id,
                required=passage.checker.status != "off")
    model_stages = {"assembly_arbiter": "arbiter", "assembly_unresolved": "arbiter",
                    "assembly_shared_evidence": "shared_evidence",
                    "assembly_shared_evidence_failed": "shared_evidence"}
    for decision in data.decisions:
        stage = model_stages.get(decision.kind)
        if decision.kind.startswith("reconcile_exact"):
            stage = "reconcile_scope"
        elif decision.kind.startswith("reconcile_near_leaf"):
            stage = "reconcile_nearleaf"
        if stage:
            sources = None
            if stage == "shared_evidence":
                sources = {None, *(documents[candidates[calls[member.primary_call_id].candidate_id].document_version_id].source_id
                                  for member in decision.members)}
            resolve(decision.model_record, stage, sources)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--poc-root", type=Path, required=True)
    args = parser.parse_args(argv)
    root = args.root.resolve(strict=True)
    poc = verify_reference(args.poc_root)
    verify_inputs(root)
    verify_records(root / "live")
    protected = {folder: listing(folder) for folder in (root, poc)}
    with tempfile.TemporaryDirectory(prefix="mr-task08-replay-", dir=safe_scratch_base(poc)) as name:
        replay = Path(name)
        live = root / "live"
        replay_upstream(live, replay, root / "sources.csv")
        files = compare_outputs(live, replay, review_flags=CORRECTED_CONTROL_REVIEW_FLAGS)
        attempts = compare_attempts(live, replay, source_review_flag=CORRECTED_CONTROL_REVIEW_FLAGS[SOURCE_OUTPUT])
        counts = check_results(replay)
        print(f"PASS: {files} legacy upstream files checked, including three retained citations and two client columns")
        print("PASS: one declared UNCERTAIN review flag changed from review to none in five CSV and three XLSX cells")
        print(f"PASS: {attempts} recorded requests, configurations and judgments equal; zero model calls")
        print("PASS: results validate; " + ", ".join(f"{key}={value}" for key, value in counts.items()))
    if any(listing(folder) != before for folder, before in protected.items()):
        raise RecordingError("protected reference directory changed")
    verify_reference(poc)
    print("PASS: temporary replay removed; control and POC unchanged; 199 qv3 artifacts and 32 intake documents verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
