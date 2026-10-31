"""Dispatch safeguards with synthetic runners and no provider calls."""
from types import SimpleNamespace
import subprocess

import pytest

from marketsrecon.recording import RecordingError
from scripts import recorded_control as control
from tests.unit.test_recorded_control import QUOTE


@pytest.mark.parametrize("key", ["ANTHROPIC_API_KEY", "OPENAI_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK",
                                 "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY", "OPENAI_BASE_URL"])
def test_auth_override_added_after_runner_creation_blocks_launch(tmp_path, monkeypatch, key):
    calls = []
    runner = control.BoundedRunner(tmp_path, launch=lambda *a, **kw: calls.append(kw))
    monkeypatch.setenv(key, "synthetic")
    with pytest.raises(RecordingError, match="runner stopped"):
        runner(["claude", "-p", "prompt"], "prompt")
    assert not calls
    entry = control.read_json(runner.journal)[0]
    assert entry["status"] == "runner_error" and entry["returncode"] is None
    assert "synthetic" not in str(entry)


def test_checked_environment_snapshot_is_passed_to_child(tmp_path, monkeypatch):
    seen = []
    def launch(command, **kwargs):
        seen.append(kwargs["env"])
        monkeypatch.setenv("ANTHROPIC_API_KEY", "after snapshot")
        return SimpleNamespace(pid=1, returncode=0, communicate=lambda: ("{}", ""))
    control.BoundedRunner(tmp_path, launch=launch)(["claude", "-p", "prompt"], "prompt")
    assert "ANTHROPIC_API_KEY" not in seen[0]


@pytest.mark.parametrize("failure", ["spawn", "communication", "auth"])
def test_runner_failure_records_streams_for_incomplete_audit(tmp_path, monkeypatch, failure):
    source = tmp_path / "source.md"
    source.write_text(QUOTE)
    sources = tmp_path / "sources.csv"
    sources.write_text(f"firm,source,url,local_file\nSynthetic,First,,{source}\n")
    live = tmp_path / "live"
    live.mkdir()
    calls = []
    def launch(*args, **kwargs):
        calls.append(True)
        if failure == "spawn":
            raise OSError("synthetic spawn failure")
        def communicate(**kwargs):
            if not kwargs:
                raise OSError("synthetic communication failure")
            return "partial output", "partial error"
        return SimpleNamespace(pid=1, returncode=-15, communicate=communicate, terminate=lambda: None)
    runner = control.BoundedRunner(live, launch=launch)
    if failure == "auth":
        monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic")
    monkeypatch.setattr(control.llm, "_default_runner", control.forbidden_runner)
    with pytest.raises(RecordingError, match="runner stopped"):
        control.pipeline(live, sources, runner)
    report = control.verify_records(live, allow_incomplete=True)
    assert report["attempts"] == 1 and len(report["terminal_failures"]) == 1
    assert report["actual_runner_invocations"] == (failure == "communication")
    assert bool(calls) is (failure != "auth")
    entry = control.read_json(runner.journal)[0]
    assert entry["stdout"] == ("partial output" if failure == "communication" else "")
    assert entry["stderr"] == ("partial error" if failure == "communication" else "")
    with pytest.raises(RecordingError, match="incomplete baseline"):
        control.verify_records(live)


def test_cleanup_failures_still_record_partial_output_and_match_attempt(tmp_path, monkeypatch):
    source = tmp_path / "source.md"
    source.write_text(QUOTE)
    sources = tmp_path / "sources.csv"
    sources.write_text(f"firm,source,url,local_file\nSynthetic,First,,{source}\n")
    live = tmp_path / "live"
    live.mkdir()
    events = []
    def communicate(**kwargs):
        events.append("communicate")
        if len([x for x in events if x == "communicate"]) == 1:
            raise subprocess.TimeoutExpired("synthetic", 1, output=b"partial", stderr=b"warning")
        raise OSError("synthetic cleanup failure")
    def terminate():
        events.append("terminate")
        raise OSError("synthetic terminate failure")
    def kill():
        events.append("kill")
    process = SimpleNamespace(pid=1, returncode=None, communicate=communicate, terminate=terminate, kill=kill)
    runner = control.BoundedRunner(live, launch=lambda *a, **kw: process)
    monkeypatch.setattr(control.llm, "_default_runner", control.forbidden_runner)
    with pytest.raises(RecordingError, match="runner stopped"):
        control.pipeline(live, sources, runner)
    entry = control.read_json(runner.journal)[0]
    assert entry["status"] == "runner_error"
    assert entry["stdout"] == "partial" and entry["stderr"] == "warning"
    assert entry["cleanup_errors"] == ["terminate:OSError", "communicate:OSError", "communicate_after_kill:OSError"]
    assert events == ["communicate", "terminate", "kill", "communicate", "kill", "communicate"]
    assert control.verify_records(live, allow_incomplete=True)["attempts"] == 1
