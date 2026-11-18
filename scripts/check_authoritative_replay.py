"""Task 08 acceptance: regenerate a recorded control without any model launch.

Historical controls and the POC are read in place. Regenerated client material
lives only in an external TemporaryDirectory and is removed, including on error.
Only counts and field names are printed. Processing identities may change;
requests, configuration, parsed judgments and all named input bytes must match.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import llm, results as rc, sharedevidence
from marketsrecon.recording import RecordingError
from scripts.check_recorded_control import comparison_files, normalized
from scripts.recorded_control import ReplayRunner, forbidden_runner, pipeline, read_json, verify_inputs, verify_records
from scripts.replay_recorded_control import SharedEvidenceReplay
from scripts.check_qv3_acceptance import listing
from tests.qv3_support import safe_scratch_base, verify_reference
from tests.results_support import json_schema_errors


NEW_FILES = frozenset({"control/source_records.json", "reconciled/results.json",
                      "reconciled/failures.csv", "reconciled/pagecheck-audit.csv",
                      "reconciled/failures-client.csv", "reconciled/failures-client.xlsx"})
EXPECTED_ATTEMPTS = 49
EXPECTED_LEGACY_FILES = frozenset({
    "control/failures.csv", "control/output-client.xlsx", "control/failures-client.csv",
    "control/pagecheck-audit.csv", "control/output.csv", "control/failures-client.xlsx",
    "control/output-client.csv", "reconciled/output-client.xlsx",
    "reconciled/taxonomy-coverage-review.csv", "reconciled/all-failures.csv",
    "reconciled/reconcile-audit.csv", "reconciled/reconcile-failures-client.csv",
    "reconciled/output.csv", "reconciled/output-client.csv", "reconciled/reconcile-nearleaf-audit.csv",
    "deliverables/output-client.xlsx", "deliverables/failures-client.csv",
    "deliverables/failures-client.xlsx", "deliverables/firm-summaries.docx", "deliverables/output-client.csv",
    "digests/tikehau-capital-cio-outlook-2027-start-middle-or-end-of-the-cycle.json",
    "digests/state-street-investment-management-sector-market-perspectives-q4-2026.json",
    "digests/neuberger-berman-equity-outlook-4q-2026-rising-rates-shift-the-balance-of-risks.json",
    "digests/neuberger-berman-asset-allocation-outlook-4q-2026-repricing-risk-recalibrating-exposure.json",
    "firm-pages/tikehau-capital.md", "firm-pages/neuberger-berman.md",
    "firm-pages/state-street-investment-management.md",
})
SEMANTIC_FIELDS = (
    "stage", "source_id", "chunk_id", "attempt", "engine", "model", "effort",
    "configuration", "inputs", "upstream_lineage", "template_variables", "status",
    "parsed_payload", "response_text", "parse_error", "parser", "prompt_file_hash",
    "configuration_hash", "schema_version",
)


def compare_outputs(live: Path, replay: Path) -> int:
    old, new = comparison_files(live), comparison_files(replay)
    if set(old) != EXPECTED_LEGACY_FILES or set(new) != EXPECTED_LEGACY_FILES | NEW_FILES:
        raise RecordingError("legacy comparison file set changed")
    differences = sorted(name for name in old if old[name] != new[name])
    if differences:
        raise RecordingError("legacy output mismatch: " + ", ".join(differences))
    return len(old)


def compare_attempts(live: Path, replay: Path) -> int:
    old = read_json(live / "model-records/index.json")["attempts"]
    new = read_json(replay / "model-records/index.json")["attempts"]
    if len(old) != EXPECTED_ATTEMPTS or len(new) != EXPECTED_ATTEMPTS:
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
        if hashed_inputs[0] != hashed_inputs[1]:
            raise RecordingError(f"attempt {ordinal}: named input content changed")
    return len(old)


def check_results(replay: Path) -> dict[str, int]:
    from marketsrecon import csvio, export, result_projection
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
    client_failures, reconcile_failures = result_projection.failure_client_rows(data)
    projections = (
        ("reconciled/output.csv", projected_output, False),
        ("deliverables/output-client.csv", [{key: row[key] for key in export.CLIENT_COLUMNS}
                                            for row in projected_output], True),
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
        runner = ReplayRunner(read_json(root / "live/runner-journal.json"), root / "live", replay)
        adapter = SharedEvidenceReplay(runner, replay / "shared-evidence-id-map.json")
        with patch.object(llm, "_default_runner", forbidden_runner), patch.object(sharedevidence, "judge_groups", adapter):
            pipeline(replay, root / "sources.csv", runner)
        runner.finish()
        files = compare_outputs(root / "live", replay)
        attempts = compare_attempts(root / "live", replay)
        counts = check_results(replay)
        print(f"PASS: {files} legacy files and {attempts} recorded attempts equal; zero model calls")
        print("PASS: results validate; " + ", ".join(f"{key}={value}" for key, value in counts.items()))
    if any(listing(folder) != before for folder, before in protected.items()):
        raise RecordingError("protected reference directory changed")
    verify_reference(poc)
    print("PASS: temporary replay removed; control and POC unchanged; 199 qv3 artifacts and 32 intake documents verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
