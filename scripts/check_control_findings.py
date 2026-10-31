"""Task 05 source reassembly from saved responses, stopping before reconciliation.

Every replayed request, configuration and input file must match. Generated
private content lives in a temporary directory and is removed on exit. No
downstream verdict is applied to the changed assembled results.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import export, llm, sharedevidence
from marketsrecon.recording import RecordingError, content_hash
from scripts.check_qv3_acceptance import listing
from scripts.check_recorded_control import normalized, verify_record_integrity
from scripts.continue_recorded_control import PrefixReplay
from scripts.recorded_control import (
    digest, forbidden_runner, pipeline, read_json, verify_inputs, verify_records,
)
from scripts.replay_recorded_control import SharedEvidenceReplay
from tests.qv3_support import safe_scratch_base, verify_reference


class DownstreamBoundary(BaseException):
    """Stop outside provider-repair and fail-closed judgment handlers."""


class SourceReplay(PrefixReplay):
    def __init__(self, journal, old_root, new_root, links, boundary_record):
        super().__init__(journal, old_root, new_root, links)
        self.boundary_record = boundary_record
        self.boundary = None

    def __call__(self, command, prompt):
        if self.position < len(self.entries):
            return super().__call__(command, prompt)
        record = self.boundary_record
        changed = []
        for name, expected in record["input_file_hashes"].items():
            original = Path(name)
            relocated = self.new_root / original.relative_to(self.old_root) if original.is_relative_to(self.old_root) else original
            if digest(relocated) != expected:
                changed.append(str(original))
        current_prompt = prompt.replace(str(self.new_root), str(self.old_root))
        self.boundary = {
            "stage": record["stage"],
            "invocation": self.position + 1,
            "request_matches": current_prompt == record["full_prompt"],
            "recorded_request_sha256": content_hash(record["full_prompt"]),
            "current_request_sha256": content_hash(current_prompt),
            "changed_input_files": changed,
            "verdict_reused": False,
        }
        raise DownstreamBoundary()


def compare_source_rows(old_path, new_path, finding):
    from marketsrecon.csvio import read_csv

    _, old = read_csv(old_path)
    _, new = read_csv(new_path)
    if len(old) != len(new):
        raise RecordingError("source row count changed")
    changed = []
    allowed = {"Full Commentary", "Reviewer Notes", "review_flag"}
    for before, after in zip(old, new):
        fields = {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}
        if fields - allowed:
            raise RecordingError("source calls, evidence or confidence changed")
        if fields:
            changed.append({"firm": after["Firm"], "leaf": after["Sub-Asset Class"], "fields": sorted(fields)})
    identity = ("Firm", "Source", "Sub-Asset Class", "View")
    matches = [row for row in new if all(row[key] == finding["row"][key] for key in identity)]
    if len(matches) != 1:
        raise RecordingError("qualified source row is not unique")
    row = matches[0]
    note = finding["checker_verdict"]["note"]
    unclear_fields = [field for field in ("supports_view", "forward_looking", "asset_match")
                      if finding["checker_verdict"].get(field) == "unclear"]
    if (row["review_flag"] not in {"review", "strong_review"}
            or not note or note not in row["Reviewer Notes"]
            or not unclear_fields
            or any(f"{field}=unclear" not in row["Reviewer Notes"] for field in unclear_fields)
            or "Retained evidence from" not in row["Reviewer Notes"]):
        raise RecordingError("retained checker qualification missing")
    client, failures, _ = export.client_rows([row])
    if failures or client[0]["review_flag"] != row["review_flag"] or note not in client[0]["Reviewer Notes"]:
        raise RecordingError("client export lost qualification")
    return {"rows": len(new), "changed_rows": changed, "qualification_preserved": True,
            "client_projection_preserved": True}


def check(root: Path, poc: Path):
    root, poc = root.resolve(strict=True), poc.resolve(strict=True)
    verify_reference(str(poc))
    verify_inputs(root)
    live = root / "live"
    verify_records(live)
    verify_record_integrity(live)
    before = {path: listing(path) for path in (poc, root)}
    findings = read_json(root / "source-review-findings.json")
    if digest(root / "source-review-findings.json") != read_json(root / "control-outcome.json")["source_review_sha256"]:
        raise RecordingError("source findings differ from the recorded control outcome")
    finding = next(f for f in findings["findings"] if f["id"] == "global-ig-review-loss")
    if digest(finding["checker_artifact"]) != finding["checker_sha256"]:
        raise RecordingError("reviewed checker artifact changed")
    index = read_json(live / "model-records/index.json")["attempts"]
    records = [read_json(live / "model-records" / row["file"]) for row in index]
    boundary = next(i for i, r in enumerate(records) if r["stage"] == "reconcile_scope")
    journal = read_json(live / "runner-journal.json")
    links = [{"path": str(live / "model-records" / row["file"]),
              "sha256": digest(live / "model-records" / row["file"])} for row in index[:boundary]]
    with tempfile.TemporaryDirectory(prefix="mr-task05-", dir=safe_scratch_base(poc)) as name:
        target = Path(name)
        runner = SourceReplay(journal[:boundary], live, target, links, records[boundary])
        adapter = SharedEvidenceReplay(runner, target / "shared-evidence-id-map.json")
        try:
            with patch.object(llm, "_default_runner", forbidden_runner), patch.object(sharedevidence, "judge_groups", adapter):
                pipeline(target, root / "sources.csv", runner)
        except DownstreamBoundary:
            pass
        if runner.boundary is None:
            raise RecordingError("expected reconciliation boundary not reached")
        runner.finish()
        replay_index = read_json(target / "model-records/index.json")["attempts"]
        successful = [read_json(target / "model-records" / row["file"])
                      for row in replay_index if row["status"] == "success"]
        if len(successful) != boundary:
            raise RecordingError("source parser replay count differs")
        for old, new in zip(records[:boundary], successful):
            for key in ("stage", "inputs", "configuration", "parsed_payload", "response_text", "prompt_file_hash"):
                if normalized(old[key], live) != normalized(new[key], target):
                    raise RecordingError(f"source replay differs: {key}")
        report = compare_source_rows(live / "control/output.csv", target / "control/output.csv", finding)
        report.update(saved_responses_reused=runner.position, model_launches=0,
                      downstream_boundary=runner.boundary,
                      shared_evidence_id_mappings=len(adapter.audit),
                      implementation="changed; requests/configuration and input hashes verified per source call",
                      task04_status="INCOMPLETE: Tikehau reviewed merge/locator unresolved")
    for path in (poc, root):
        if listing(path) != before[path]:
            raise RecordingError("read-only reference/control metadata changed")
    verify_reference(str(poc))
    verify_inputs(root)
    report.update(poc_changed_entries=0, control_changed_entries=0, scratch_removed=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--poc-root", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.root, args.poc_root), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
