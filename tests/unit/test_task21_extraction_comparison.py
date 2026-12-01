from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts import compare_task21_extraction as task


def audit_row(size, chunks):
    return {"rendered_chars": size, "arms": {
        arm: {"analyze": {"chunks": [{"current_range": [chunk.char_start, chunk.char_end]} for chunk in values]}}
        for arm, values in chunks.items()
    }}


@pytest.mark.parametrize(("size", "parts"), [(30_000, 1), (30_001, 1), (40_000, 1), (40_001, 2),
                                               (60_000, 2), (60_001, 3), (120_001, 5)])
def test_experiment_profile_preserves_offsets_and_control(tmp_path, size, parts):
    ingest = task.ingest
    snapshot = tmp_path / "snapshot.txt"
    text = "é" * size
    original = (ingest.WHOLE_DOCUMENT_TARGET_CHARS, ingest.WHOLE_DOCUMENT_MAX_CHARS, ingest.DEFAULT_TEXT_LAYOUT)
    original_control = ingest._text_chunks(snapshot, text, [], task.FIXED)

    with task.experiment_profile():
        chunks = {arm: ingest._text_chunks(snapshot, text, [], arm) for arm in task.task20.ARMS}
        assert chunks[task.FIXED] == original_control
        assert len(chunks[task.TREATMENT]) == parts
        assert all(chunk.requires_current_text for values in chunks.values() for chunk in values)
        assert sum(len(text[chunk.char_start:chunk.char_end].encode("utf-8"))
                   for chunk in chunks[task.TREATMENT]) == 2 * size
        task.verify_ranges([audit_row(size, chunks)])

    assert (ingest.WHOLE_DOCUMENT_TARGET_CHARS, ingest.WHOLE_DOCUMENT_MAX_CHARS, ingest.DEFAULT_TEXT_LAYOUT) == original


@pytest.mark.parametrize(("heading_start", "expected_cut"), [(33_000, 33_000), (33_001, 30_000)])
def test_treatment_retains_heading_preference_and_prose_fallback(tmp_path, heading_start, expected_cut):
    heading = "Regional view"
    text = "a" * 29_998 + "\n\n" + "b" * (heading_start - 30_002) + "\n\n" + heading + "\n\n"
    text += "c" * (60_000 - len(text))
    blocks = [task.ingest._TextBlock(heading_start, heading_start + len(heading), 2)]

    with task.experiment_profile():
        chunks = task.ingest._text_chunks(tmp_path / "snapshot.txt", text, blocks, task.TREATMENT)

    assert [(chunk.char_start, chunk.char_end) for chunk in chunks] == [(0, expected_cut), (expected_cut, 60_000)]


def test_range_guard_rejects_old_layout_and_profile_drift(tmp_path, monkeypatch):
    text = "x" * 65_000
    chunks = {arm: task.ingest._text_chunks(tmp_path / "snapshot.txt", text, [], arm) for arm in task.task20.ARMS}
    with task.experiment_profile():
        with pytest.raises(task.prior.ComparisonError, match="treatment ranges"):
            task.verify_ranges([audit_row(len(text), chunks)])
        with monkeypatch.context() as drift:
            drift.setattr(task.ingest, "WHOLE_DOCUMENT_TARGET_CHARS", 60_000)
            with pytest.raises(task.prior.ComparisonError, match="text profile is not active"):
                task.verify_profile()


def test_selection_uses_exact_reference_order():
    sources = [SimpleNamespace(source_id=str(i)) for i in range(11)]
    order = [source.source_id for source in reversed(sources[1:])]
    reference = {"selected_sources": [{"source_id": key} for key in order]}
    frames = {source.source_id: {} for source in sources}

    selected, notes = task.reference_selection(reference, sources, frames)

    assert [source.source_id for source in selected] == order == notes["selected_source_ids"]
    frames.pop(order[0])
    with pytest.raises(task.prior.ComparisonError, match="frozen cohort is missing"):
        task.reference_selection(reference, sources, frames)


def synthetic_plan():
    def frames(count):
        return [{"chunks": [None] * (count // 10 + (position < count % 10))} for position in range(10)]

    arms = {task.FIXED: frames(130), task.TREATMENT: frames(70)}
    return {"schema_version": 1, "arm_order": list(task.task20.ARMS), "model_launches_in_plan": 0,
            "text_chunking": task.PROFILE, "arm_sources": arms, "budget": task.task20.budget(arms),
            "billing": task.prior.BILLING, "cli_binary": "/bin/claude",
            "input_files": {str(task.REFERENCE_PLAN): task.REFERENCE_SHA256},
            "comparison_files": {task.__file__: "comparison-hash"}}


def test_plan_rejects_changed_launch_caps(tmp_path, monkeypatch):
    plan = synthetic_plan()
    freeze = Mock(return_value=plan)
    monkeypatch.setattr(task, "task20_verify_plan", freeze)

    with task.experiment_profile():
        assert task.verify_plan(tmp_path, "task21") == plan
        plan["budget"]["combined_launch_limit"] += 1
        with pytest.raises(task.prior.ComparisonError, match="launch caps differ"):
            task.verify_plan(tmp_path, "task21", full=False)


def test_historical_approval_and_brief_marker_cannot_enable_dispatch(tmp_path, monkeypatch):
    plan = synthetic_plan() | {"private_root": str(tmp_path)}
    path = tmp_path / task.task20.PLAN
    task.atomic_json(path, plan)
    plan_sha = task.digest(path)
    receipt = tmp_path / task.task20.APPROVAL
    brief = tmp_path / "brief.md"
    monkeypatch.setattr(task, "BRIEF", brief)
    monkeypatch.setattr(task, "task20_verify_plan", lambda *_args, **_kwargs: plan)
    monkeypatch.setattr(task.task20, "dispatch_env", lambda: {})
    monkeypatch.setattr(task.prior, "dispatch_lock", lambda _: nullcontext())
    preflight = Mock(side_effect=task.prior.ComparisonError("unverified subscription"))
    monkeypatch.setattr(task.prior, "billing_preflight", preflight)
    text = {"user_authorization": "synthetic approval", "credits_disabled_confirmation": "confirmed"}
    task.atomic_json(receipt, task.task20_approval_scope(tmp_path, plan, "task20") | text)
    old_sha = task.digest(receipt)
    brief.write_text(f"Task 20 live approval SHA-256 `{old_sha}`", encoding="utf-8")

    with task.experiment_profile():
        with pytest.raises(task.prior.ComparisonError, match="recorded Task 21 user approval differs"):
            task.run_comparison(tmp_path, plan_sha, old_sha)
        preflight.assert_not_called()
        receipt.unlink()
        new_sha = task.record_approval(tmp_path, plan_sha, *text.values())
        brief.write_text(f"Task 20 live approval SHA-256 `{new_sha}`", encoding="utf-8")
        with pytest.raises(task.prior.ComparisonError, match="task-brief receipt"):
            task.run_comparison(tmp_path, plan_sha, new_sha)
        preflight.assert_not_called()
        brief.write_text(f"Task 21 live approval SHA-256 `{new_sha}`", encoding="utf-8")
        with pytest.raises(task.prior.ComparisonError, match="unverified subscription"):
            task.run_comparison(tmp_path, plan_sha, new_sha)
    preflight.assert_called_once()
    assert not (tmp_path / "live").exists()


@pytest.mark.parametrize("cap", ["repair", "stage", "arm", "combined"])
def test_all_dispatch_caps_stop_before_any_provider_start(tmp_path, cap):
    plan = synthetic_plan()
    limits = plan["budget"]
    arm = task.TREATMENT
    other = task.FIXED
    arm_caps = limits["arms"][arm]
    assert [limits["arms"][key]["launch_limit"] for key in (other, arm)] == [618, 438]
    assert limits["combined_launch_limit"] == 1056
    verify, launch = Mock(), Mock()
    dispatcher = task.task20.Dispatcher(tmp_path, plan, verify, {}, launch)
    if cap == "stage":
        dispatcher.entries.extend([{"arm": arm, "stage": "analyze"}] * arm_caps["attempts_by_stage"]["analyze"])
    elif cap == "arm":
        dispatcher.entries.extend([{"arm": arm, "stage": "checker"}] * arm_caps["launch_limit"])
    elif cap == "combined":
        dispatcher.entries.extend([{"arm": other, "stage": "checker"}] * limits["combined_launch_limit"])
    with pytest.raises(task.prior.ComparisonError, match="approved launch reservation cap exhausted"):
        dispatcher.run_attempt(arm, SimpleNamespace(stage="analyze"), None, None, None, 1,
                               4 if cap == "repair" else 1, [], "", {})
    verify.assert_not_called()
    launch.assert_not_called()
