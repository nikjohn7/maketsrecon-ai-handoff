"""No-model tests for the Task 21 continuation and its exact startup diagnostics."""

import json
from pathlib import Path
import subprocess

import pytest

from scripts import compare_task21_mixed as mixed, continue_task21_mixed as continuation


def error(message):
    return {"type": "item.completed", "item": {"type": "error", "message": message}}


@pytest.fixture
def notices(monkeypatch):
    messages = ["Known notice A", "Known notice B"]
    monkeypatch.setattr(continuation, "STARTUP_NOTICES", {mixed.sizing.sha_text(item) for item in messages})
    return messages


def process(before=(), during=()):
    rows = [{"type": "thread.started"}, *before, {"type": "turn.started"}, *during,
            {"type": "item.completed", "item": {"type": "agent_message", "text": "{}"}},
            {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 5}}]
    return subprocess.CompletedProcess([], 0, "\n".join(map(json.dumps, rows)), "")


def test_accepts_only_pinned_diagnostics_at_startup_without_altering_record(notices):
    result = process(before=[error(item) for item in notices])
    assert continuation.codex_with_startup_notices(result, mixed.SOL) == (
        (1, None, 5), [mixed.sizing.sha_text(item) for item in notices],
    )
    assert all(item in result.stdout for item in notices)


@pytest.mark.parametrize("case", ["new", "repeat", "late", "reroute", "tool"])
def test_rejects_other_events_even_when_exact_diagnostics_pass(notices, case):
    before = [error(notices[0])]
    during = []
    if case == "new":
        before.append(error("different startup message"))
    elif case == "repeat":
        before.append(error(notices[0]))
    elif case == "late":
        during.append(error(notices[1]))
    elif case == "reroute":
        during.append(error("model rerouted"))
    else:
        during.append({"type": "item.completed", "item": {"type": "command_execution"}})
    with pytest.raises(mixed.prior.ComparisonError):
        continuation.codex_with_startup_notices(process(before, during), mixed.SOL)


def test_replay_consumes_original_reservation_and_does_not_launch(tmp_path, monkeypatch):
    stage, source, chunk = "analyze", "test-source", "test-chunk"
    context = mixed.task20.RecordingContext(mixed.TREATMENT, tmp_path, stage, source_id=source, chunk_id=chunk)
    plan = {"cli_binary": "/nowhere", "budget": {"combined_launch_limit": 1, "max_repairs_per_request": 2,
            "attempts_by_provider": {"codex": 1}, "arms": {mixed.TREATMENT: {"attempts_by_stage": {stage: 1}}}}}
    file = tmp_path / "input.txt"
    file.write_text("synthetic data")
    pins = {str(file): mixed.digest(file)}
    original = {"command": ["test"], "full_prompt": "synthetic prompt", "input_file_hashes": pins}
    first = {"arm": mixed.TREATMENT, "engine": "codex", "stage": stage, "source_id": source, "chunk_id": chunk}
    saved = process()

    def forbidden(*args, **kwargs):
        pytest.fail("the first completion executed a second CLI process")

    monkeypatch.setattr(mixed.llm, "run_cli", forbidden)
    dispatcher = continuation.ContinuationDispatcher(tmp_path, plan, lambda: None, {}, tmp_path,
                                                     (original, first, saved, {}))
    arguments = (mixed.TREATMENT, context, {"input_sha256": pins[str(file)]}, None, None, 1, 1,
                 original["command"], original["full_prompt"], pins)
    with pytest.raises(mixed.prior.ComparisonError, match="does not match"):
        dispatcher.run_attempt(*arguments[:8], "modified prompt", pins)
    assert dispatcher.run_attempt(*arguments) is saved
    assert len(dispatcher.entries) == 1
    assert mixed.read_json(Path(tmp_path) / "launches.json") == [first]
    with pytest.raises(mixed.prior.ComparisonError, match="cap exhausted"):
        dispatcher.run_attempt(*arguments)
