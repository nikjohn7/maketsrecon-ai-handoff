"""The control replay accepts processing drift and checks semantic inputs."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from marketsrecon.csvio import write_csv_and_xlsx
from marketsrecon.recording import RecordingError
from scripts import check_authoritative_replay as replay


def write_record(root: Path, *, processing: str) -> Path:
    directory = root / "model-records"
    directory.mkdir(parents=True)
    upstream = root / "source.txt"
    upstream.write_text("Synthetic source text", encoding="utf-8")
    record = {key: None for key in replay.SEMANTIC_FIELDS}
    record.update(inputs={"source": str(upstream)}, parsed_payload={"view": "O"},
                  implementation_hash=processing, code_commit=processing,
                  input_file_hashes={str(upstream): hashlib.sha256(upstream.read_bytes()).hexdigest()})
    path = directory / "attempt.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    (directory / "index.json").write_text(json.dumps({"attempts": [{"file": path.name}]}), encoding="utf-8")
    return path


def test_processing_identity_can_change_without_changing_the_request(tmp_path):
    before, after = tmp_path / "before", tmp_path / "after"
    write_record(before, processing="old")
    write_record(after, processing="new")
    with patch_attempt_count():
        assert replay.compare_attempts(before, after) == 1


@pytest.mark.parametrize("tamper", ["inputs", "parsed_payload", "input_bytes", "input_hash"])
def test_recorded_judgment_and_named_input_drift_are_rejected(tmp_path, tamper):
    before, after = tmp_path / "before", tmp_path / "after"
    write_record(before, processing="old")
    path = write_record(after, processing="new")
    record = json.loads(path.read_text(encoding="utf-8"))
    if tamper in {"inputs", "parsed_payload"}:
        record[tamper] = {"changed": True}
    else:
        source = after / "source.txt"
        source.write_text("Different source text", encoding="utf-8")
        if tamper == "input_bytes":
            record["input_file_hashes"][str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
    path.write_text(json.dumps(record), encoding="utf-8")
    with patch_attempt_count(), pytest.raises(RecordingError):
        replay.compare_attempts(before, after)


def test_only_the_two_expected_new_record_files_are_allowed(tmp_path, monkeypatch):
    old = {name: "same" for name in replay.EXPECTED_LEGACY_FILES}
    new = {**old, **{name: {} for name in replay.NEW_FILES}}
    monkeypatch.setattr(replay, "comparison_files", lambda root, directories: old if root.name == "old" else new)
    assert replay.compare_outputs(tmp_path / "old", tmp_path / "new") == 19
    new["deliverables/unexpected.csv"] = "new content"
    with pytest.raises(RecordingError, match="file set"):
        replay.compare_outputs(tmp_path / "old", tmp_path / "new")


def test_any_legacy_output_delta_fails(tmp_path, monkeypatch):
    old = {name: "saved" for name in replay.EXPECTED_LEGACY_FILES}
    new = {**old, "control/failures.csv": "changed", **{name: {} for name in replay.NEW_FILES}}
    monkeypatch.setattr(replay, "comparison_files", lambda root, directories: old if root.name == "old" else new)
    with pytest.raises(RecordingError, match="legacy output mismatch"):
        replay.compare_outputs(tmp_path / "old", tmp_path / "new")


def test_client_replay_preserves_legacy_workbook_cell_types(tmp_path):
    live, replayed = tmp_path / "old", tmp_path / "new"
    path = "control/output-client.csv"
    names = ("confidence", "Locator", "Reviewer Notes")
    old = {"confidence": "75", "Locator": "", "Reviewer Notes": "Old note"}
    new = {"confidence": "75", "Locator": "p.12", "Reviewer Notes": "New note"}
    write_csv_and_xlsx(live / path, names, [old])
    write_csv_and_xlsx(replayed / path, names, [new])
    before = replay.comparison_files(live, ("control",))["control/output-client.xlsx"]
    after = replay.comparison_files(replayed, ("control",))["control/output-client.xlsx"]
    replay.compare_client_twins(live, replayed, "control", [new], before, after)
    after["Sheet1"][1][0] = ("n", 75)
    with pytest.raises(RecordingError, match="client workbook cells differ"):
        replay.compare_client_twins(live, replayed, "control", [new], before, after)


def patch_attempt_count():
    from unittest.mock import patch
    return patch.multiple(replay, EXPECTED_ATTEMPTS=1, EXPECTED_SUMMARY_ATTEMPTS=0)


def test_equally_incomplete_attempt_sets_are_rejected(tmp_path):
    before, after = tmp_path / "before", tmp_path / "after"
    write_record(before, processing="old")
    write_record(after, processing="new")
    with pytest.raises(RecordingError, match="attempt count"):
        replay.compare_attempts(before, after)


def test_equally_incomplete_output_sets_are_rejected(tmp_path, monkeypatch):
    files = {"control/output.csv": "same"}
    monkeypatch.setattr(replay, "comparison_files", lambda root, directories: files if root.name == "old"
                        else {**files, **{name: {} for name in replay.NEW_FILES}})
    with pytest.raises(RecordingError, match="file set"):
        replay.compare_outputs(tmp_path / "old", tmp_path / "new")


@pytest.mark.parametrize(("write_time_offset", "diagnostic"), [
    (0.5, "corrected control contract counts"),
    (60, "generated_at does not match the file write time"),
    (-60, "generated_at does not match the file write time"),
])
def test_results_timestamp_must_match_write_time(tmp_path, write_time_offset, diagnostic):
    from tests.results_support import synthetic_results
    from marketsrecon.results import dumps

    output = tmp_path / "reconciled"
    output.mkdir()
    path = output / "results.json"
    data = synthetic_results()
    path.write_text(dumps(data), encoding="utf-8")
    write_time = datetime.fromisoformat(data.batch.generated_at).timestamp() + write_time_offset
    os.utime(path, (write_time, write_time))
    with pytest.raises(RecordingError, match=diagnostic):
        replay.check_results(tmp_path)


@pytest.mark.parametrize("tamper", [None, "stage", "source", "identity", "missing"])
def test_model_references_must_resolve_to_the_right_stage_and_source(tmp_path, tamper):
    from dataclasses import replace
    from tests.results_support import synthetic_results

    data = synthetic_results()
    candidate = data.candidates[0]
    reference = candidate.model_record
    source = next(d.source_id for d in data.documents if d.document_version_id == candidate.document_version_id)
    record = {"call_id": reference.call_id, "attempt": reference.attempt,
              "stage": "analyze", "source_id": source}
    if tamper == "stage":
        record["stage"] = "checker"
    if tamper == "source":
        record["source_id"] = "other-source"
    if tamper == "identity":
        record["call_id"] = "other-call"
    if tamper == "missing":
        candidate = replace(candidate, model_record=None)
    data = replace(data, candidates=(candidate,), passages=(), validated_calls=(), decisions=())
    directory = tmp_path / "model-records"
    directory.mkdir()
    (directory / "attempt.json").write_text(json.dumps(record), encoding="utf-8")
    (directory / "index.json").write_text(json.dumps({"attempts": [{"file": "attempt.json"}]}), encoding="utf-8")
    if tamper:
        with pytest.raises(RecordingError, match="model attempt reference"):
            replay.check_model_references(data, tmp_path)
    else:
        replay.check_model_references(data, tmp_path)


@pytest.mark.parametrize("recorded_source", [None, "same", "other"])
def test_shared_evidence_reference_can_have_one_source_or_a_batch(tmp_path, recorded_source):
    from dataclasses import replace
    from tests.results_support import SyntheticBuilder
    from marketsrecon import results as rc

    builder = SyntheticBuilder()
    document = builder.document("s", "Synthetic")
    call = builder.call(document, "Duration", "O", "A sufficiently long synthetic evidence quote.")
    candidate = builder.candidates[0]
    builder.result(document.firm, "Duration", "O", [call])
    data = builder.finish()
    decision = builder.decision("shared_evidence", "assembly_shared_evidence", [builder.member(call, "kept")])
    decision = replace(decision, model_record=rc.ModelRecordRef("shared", 1))
    data = replace(data, decisions=(decision,), passages=())
    directory = tmp_path / "model-records"
    directory.mkdir()
    entries = []
    for name, record in (("analyze", {"call_id": candidate.model_record.call_id,
            "attempt": candidate.model_record.attempt, "stage": "analyze", "source_id": document.source_id}),
            ("shared", {"call_id": "shared", "attempt": 1, "stage": "shared_evidence",
                        "source_id": document.source_id if recorded_source == "same" else recorded_source})):
        filename = name + ".json"
        (directory / filename).write_text(json.dumps(record), encoding="utf-8")
        entries.append({"file": filename})
    (directory / "index.json").write_text(json.dumps({"attempts": entries}), encoding="utf-8")
    if recorded_source == "other":
        with pytest.raises(RecordingError, match="wrong stage or source"):
            replay.check_model_references(data, tmp_path)
    else:
        replay.check_model_references(data, tmp_path)


@pytest.mark.parametrize("source_choice", ["primary", "retained"])
def test_retained_companion_does_not_supply_shared_gate_identity(tmp_path, source_choice):
    from dataclasses import replace
    from tests.results_support import SyntheticBuilder
    from marketsrecon import results as rc

    builder = SyntheticBuilder()
    primary_doc = builder.document("primary", "Synthetic", group="group")
    retained_doc = builder.document("retained", "Synthetic", group="group")
    primary = builder.call(primary_doc, "Duration", "O", "A sufficiently long primary quote.")
    retained = builder.call(retained_doc, "Duration", "O", "A sufficiently long retained quote.")
    builder.candidates[1] = replace(builder.candidates[1], model_record=rc.ModelRecordRef("retained-analyze", 1))
    builder.result(primary_doc.firm, "Duration", "O", [primary, retained])
    data = builder.finish()
    decision = builder.decision("shared_evidence", "assembly_shared_evidence",
                                [builder.member(primary, "kept", extra=(retained,))])
    decision = replace(decision, model_record=rc.ModelRecordRef("shared", 1))
    data = replace(data, decisions=(decision,), passages=())
    directory = tmp_path / "model-records"
    directory.mkdir()
    entries = []
    for ordinal, (reference, stage, source) in enumerate((
        (builder.candidates[0].model_record, "analyze", primary_doc.source_id),
        (builder.candidates[1].model_record, "analyze", retained_doc.source_id),
        (decision.model_record, "shared_evidence", primary_doc.source_id if source_choice == "primary" else retained_doc.source_id),
    )):
        filename = f"attempt-{ordinal}.json"
        (directory / filename).write_text(json.dumps({"call_id": reference.call_id, "attempt": reference.attempt,
                                                       "stage": stage, "source_id": source}), encoding="utf-8")
        entries.append({"file": filename})
    (directory / "index.json").write_text(json.dumps({"attempts": entries}), encoding="utf-8")
    if source_choice == "retained":
        with pytest.raises(RecordingError, match="wrong stage or source"):
            replay.check_model_references(data, tmp_path)
    else:
        replay.check_model_references(data, tmp_path)
