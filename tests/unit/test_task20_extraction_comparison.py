from contextlib import nullcontext
from pathlib import Path
import json
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts import compare_task20_extraction as task
from scripts import task20_adjudication as review
from scripts import task20_sizing as sizing
from scripts.recorded_control import digest
from marketsrecon import results as rc


def test_argv_has_no_prompt_and_preserves_scoped_read():
    model = task.prior.OPUS
    secret = "synthetic prompt that belongs on stdin"
    base = task.prior.base_command(secret, model, "high")
    scope = Path("/private/tmp/task20/example.pdf")

    argv = sizing.transport_command(Path("/bin/claude"), base, scope, model)

    assert secret not in argv
    assert argv[argv.index("--output-format") + 1] == "stream-json"
    assert argv[argv.index("--input-format") + 1] == "text"
    assert argv[argv.index("--allowedTools") + 1] == f"Read(/{scope})"


def test_repair_cap_counts_serialized_control_characters():
    value = "\n" * (sizing.REPAIR_RESPONSE_JSON_BYTES // 2)
    accepted = task.llm._repair_prompt("template", {}, value, "bad JSON")
    sizing.check_repair(accepted)

    oversized = task.llm._repair_prompt("template", {}, value + "\n", "bad JSON")
    with pytest.raises(task.prior.ComparisonError, match="serialized.*repair"):
        sizing.check_repair(oversized)


def test_dispatch_caps_stop_before_provider_start(tmp_path):
    arm = sizing.ARMS[0]
    limits = {
        "max_repairs_per_request": 2, "combined_launch_limit": 20,
        "arms": {arm: {"launch_limit": 10, "attempts_by_stage": {"analyze": 1}}},
    }
    launch = Mock()
    verify = Mock()
    dispatcher = task.Dispatcher(tmp_path, {"cli_binary": "/bin/claude", "budget": limits}, verify, {}, launch)
    dispatcher.entries.append({"arm": arm, "stage": "analyze"})

    with pytest.raises(task.prior.ComparisonError, match="reservation cap"):
        dispatcher.run_attempt(arm, SimpleNamespace(stage="analyze"), None, None, None, 1, 2, [], "", {})

    launch.assert_not_called()
    verify.assert_not_called()


def test_failed_billing_preflight_remains_retryable(tmp_path, monkeypatch):
    monkeypatch.setattr(task, "load_plan", lambda *_: {})
    monkeypatch.setattr(task, "verify_plan", lambda *_: {})
    monkeypatch.setattr(task, "verify_approval", lambda *_: None)
    monkeypatch.setattr(task, "dispatch_env", lambda: {})
    monkeypatch.setattr(task.prior, "dispatch_lock", lambda _: nullcontext())
    preflight = Mock(side_effect=task.prior.ComparisonError("unverified subscription"))
    monkeypatch.setattr(task.prior, "billing_preflight", preflight)

    for _ in range(2):
        with pytest.raises(task.prior.ComparisonError, match="unverified subscription"):
            task.run_comparison(tmp_path, "plan-hash", "approval-hash")
        assert not (tmp_path / "live").exists()

    assert preflight.call_count == 2


def test_wrong_approval_receipt_is_rejected(tmp_path):
    receipt = tmp_path / task.APPROVAL
    receipt.write_text("{}", encoding="utf-8")
    with pytest.raises(task.prior.ComparisonError, match="explicit approval"):
        task.verify_approval(tmp_path, {}, "plan-sha", "approval-sha")


def test_plan_drift_is_rejected_before_dispatch(tmp_path):
    plan = tmp_path / task.PLAN
    plan.write_text("{}", encoding="utf-8")
    original = digest(plan)
    plan.write_text("{\"different\": true}", encoding="utf-8")
    with pytest.raises(task.prior.ComparisonError, match="plan digest mismatch"):
        task.load_plan(tmp_path, original)


@pytest.mark.parametrize("full", [True, False])
def test_pdf_library_version_drift_is_rejected(tmp_path, monkeypatch, full):
    monkeypatch.setattr(task, "load_plan", lambda *_: {"policy": {"pdf_implementation_version": "1.0"}})
    monkeypatch.setattr(task, "version", lambda _: "2.0")
    with pytest.raises(task.prior.ComparisonError, match="pypdfium2 version"):
        task.verify_plan(tmp_path, "plan-sha", full=full)


def test_dispatch_lock_contends_across_task_roots(tmp_path, monkeypatch):
    real_path = Path
    monkeypatch.setattr(task.prior, "Path", lambda value: tmp_path if value == "/tmp" else real_path(value))
    with task.prior.dispatch_lock(tmp_path / "task18" / "run"):
        with pytest.raises(task.prior.RecordingError, match="another comparison"):
            with task.prior.dispatch_lock(tmp_path / "elsewhere" / "task20" / "run"):
                pass
    with task.prior.dispatch_lock(tmp_path / "elsewhere" / "task20" / "run"):
        pass


def test_legacy_processing_reference_keeps_its_id_and_wire_shape():
    args = ("extraction", "unknown", None, "a" * 64, "b" * 64, {}, ())
    legacy = rc.ProcessingRef(rc.processing_id(*args), *args)
    wire = rc.to_plain(legacy)
    assert "text_layout" not in wire
    decoded = rc.decode(rc.ProcessingRef, wire)
    assert decoded == legacy
    assert decoded.processing_id == rc.processing_id(*args, decoded.text_layout)


def streamed_result(reason, *, compacted=False):
    model = task.prior.OPUS
    rows = [
        {"type": "assistant", "message": {"content": "valid Unicode separator \u2028 in the content"}},
        {"type": "stream_event", "event": {"type": "message_delta", "delta": {"stop_reason": reason}}},
        {"type": "result", "is_error": False, "modelUsage": {model: {}}, "num_turns": 1, "usage": {"output_tokens": 70}},
    ]
    if compacted:
        rows.insert(0, {"type": "system", "subtype": "compact_boundary"})
    return subprocess.CompletedProcess([], 0, "\n".join(json.dumps(row, ensure_ascii=False) for row in rows), "")


def test_stream_truncation_and_compaction_are_fatal():
    assert task.attest_provider(streamed_result("end_turn"), task.prior.OPUS, 1, 100) == (1, ["end_turn"], 70)
    with pytest.raises(task.prior.ComparisonError, match="generation was truncated"):
        task.attest_provider(streamed_result("max_tokens"), task.prior.OPUS, 1, 100)
    with pytest.raises(task.prior.ComparisonError, match="compacted comparison evidence"):
        task.attest_provider(streamed_result("end_turn", compacted=True), task.prior.OPUS, 1, 100)


def final_rows(*, arm, short_reason="The separate short source supports a scoped current stance."):
    def passage(name, reasoning):
        return SimpleNamespace(
            passage_id=name + "-pdf", call_id=name + "-call", document_version_id=name,
            evidence_origin="pdf", evidence_kind="visual", spans=("Synthetic retained evidence",),
            reasoning=reasoning,
            locator=SimpleNamespace(char_span=None, pages=(2,), cited_pages=(2,), found_pages=(2,), region_label="Table"),
        )

    docs = [SimpleNamespace(source_id=name, document_version_id=name) for name in ("short", "long")]
    passages = (passage("short", short_reason), passage("long", "Earlier period supports a different view."))
    row = SimpleNamespace(
        firm_key="example house", sub_asset_class="Developed Markets IG", view="O", basis="stated",
        call_language="explicit_stance", passage_ids=tuple(p.passage_id for p in passages),
        lineage=SimpleNamespace(contributing_call_ids=tuple(p.call_id for p in passages)),
        result_id=arm + "-result", result_version=arm + "-version",
        review_status="strong_review" if arm == "fixed_width" else "none",
    )
    return SimpleNamespace(documents=docs, passages=passages, results=(row,))


def test_blind_union_covers_all_outputs_and_requires_support_from_long_evidence():
    fixed, whole = sizing.ARMS
    results = {arm: final_rows(arm=arm) for arm in sizing.ARMS}
    blind, mapping = review.final_frame(results, ("short", "long"))
    task_row, = blind
    key = task_row["blind_id"]
    by_doc = {item["source_id"]: item["evidence_id"] for item in task_row["retained_evidence"]}

    assert key == mapping[fixed][0]["blind_id"] == mapping[whole][0]["blind_id"]
    assert "review_flag" not in repr(blind)
    assert "result_id" not in repr(blind)
    assert all(arm not in repr(blind) for arm in sizing.ARMS)

    labels = {key: {"verdict": "supported", "supporting_evidence_ids": [by_doc["short"]]}}
    score = review.score_rows(mapping, {key: task_row}, labels, {"short": 500, "long": 140_000})
    assert score["counts"][fixed]["supported"] == 1
    assert score["counts"][whole]["supported"] == 1
    assert score["counts"][fixed]["supported_above_60000_chars"] == 0
    assert score["whole_minus_fixed"]["flagged"] == -1
    assert score["passed"] is True

    labels[key]["supporting_evidence_ids"].append(by_doc["long"])
    score = review.score_rows(mapping, {key: task_row}, labels, {"short": 500, "long": 140_000})
    assert score["counts"][fixed]["supported_above_60000_chars"] == 1
    assert score["counts"][whole]["supported_above_60000_chars"] == 1


def test_blind_union_keeps_materially_different_interpretations():
    fixed, whole = sizing.ARMS
    results = {fixed: final_rows(arm=fixed), whole: final_rows(arm=whole, short_reason="Only if liquidity improves.")}
    blind, mapping = review.final_frame(results, ("short", "long"))
    assert len(blind) == 2
    assert mapping[fixed][0]["blind_id"] != mapping[whole][0]["blind_id"]


def test_reader_receipt_rejects_missing_rows(tmp_path):
    path = tmp_path / "review.json"
    path.write_text(json.dumps({"blind_frame_sha256": "frame", "rubric_sha256": "rubric",
                                "reader": "independent-reader", "judgments": {}}), encoding="utf-8")
    with pytest.raises(task.prior.ComparisonError, match="receipt or coverage mismatch"):
        review.judgments(path, "frame", "rubric", {"missing-task": {}})
