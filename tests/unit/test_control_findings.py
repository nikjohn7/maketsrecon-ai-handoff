import json
import pytest

from marketsrecon.recording import RecordingError, content_hash
from scripts.check_control_findings import DownstreamBoundary, SourceReplay, compare_source_rows
from scripts.recorded_control import digest


@pytest.mark.parametrize("change", ["input", "prompt", "configuration"])
def test_source_response_reuse_rejects_changed_inputs_before_consumption(tmp_path, change):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    (old / "snapshot.txt").write_text("original synthetic source")
    (new / "snapshot.txt").write_text("changed source" if change == "input" else "original synthetic source")
    record = old / "attempt.json"
    record.write_text(json.dumps({"input_file_hashes": {
        str(old / "snapshot.txt"): digest(old / "snapshot.txt"),
    }}))
    prompt = f"Read {old}/snapshot.txt"
    command = ["codex", "--model", "synthetic", prompt]
    journal = [{"command": command, "status": "finished", "stdout": "saved", "stderr": "", "returncode": 0}]
    replay = SourceReplay(journal, old, new, [{"path": str(record), "sha256": digest(record)}], {})
    current = f"Read {new}/snapshot.txt"
    if change == "prompt":
        current += " and make a different decision"
    current_command = ["codex", "--model", "different" if change == "configuration" else "synthetic", current]
    with pytest.raises(RecordingError):
        replay(current_command, current)
    assert replay.position == 0


@pytest.mark.parametrize("prompt_changed", [True, False])
def test_downstream_boundary_never_reuses_verdict_for_changed_artifact(tmp_path, prompt_changed):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    (old / "output.csv").write_text("original rows")
    (new / "output.csv").write_text("corrected review qualifications")
    record = {"stage": "reconcile_scope", "full_prompt": "original request", "input_file_hashes": {
        str(old / "output.csv"): digest(old / "output.csv"),
    }}
    replay = SourceReplay([], old, new, [], record)
    prompt = "changed request" if prompt_changed else record["full_prompt"]
    with pytest.raises(DownstreamBoundary):
        replay(["codex", prompt], prompt)
    assert not issubclass(DownstreamBoundary, Exception)  # Cannot become a failed/repairable model call.
    assert replay.position == 0
    assert replay.boundary["verdict_reused"] is False
    assert replay.boundary["request_matches"] is not prompt_changed
    assert replay.boundary["changed_input_files"] == [str(old / "output.csv")]
    assert replay.boundary["current_request_sha256"] == content_hash(prompt)


def test_source_comparison_rejects_evidence_drift_even_when_review_is_fixed(tmp_path):
    from marketsrecon.csvio import write_csv

    before = {"Firm": "Synthetic", "Source": "Outlook", "Sub-Asset Class": "Duration", "View": "U",
              "Verbatim Evidence": "Original evidence", "Full Commentary": "Original", "Reviewer Notes": "",
              "review_flag": "none"}
    after = dict(before, **{"Verbatim Evidence": "Changed evidence", "review_flag": "review",
                           "Reviewer Notes": "Retained evidence from Outlook: Checker: unconfirmed (Broader sleeve)."})
    old, new = tmp_path / "old.csv", tmp_path / "new.csv"
    write_csv(old, tuple(before), [before])
    write_csv(new, tuple(after), [after])
    finding = {"row": before, "checker_verdict": {"note": "Broader sleeve"}}
    with pytest.raises(RecordingError, match="evidence or confidence changed"):
        compare_source_rows(old, new, finding)
