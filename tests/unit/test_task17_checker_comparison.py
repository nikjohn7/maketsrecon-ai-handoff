import json
import os
from pathlib import Path
import time
from types import SimpleNamespace

import pytest

from marketsrecon import llm
from marketsrecon.ingest import SourceRecord
from marketsrecon.recording import RecordingError, atomic_json, content_hash
from marketsrecon.schemas import CandidateCall
from scripts import compare_task17_checkers as comparison


def test_fake_request_requires_only_the_cited_physical_page_for_unreadable_visual(tmp_path):
    native_pdf = tmp_path / "visual.pdf"
    native_pdf.write_bytes(b"synthetic file, fake runner never opens it")
    snapshot_path = tmp_path / "snapshot.txt"
    snapshot_path.write_text("Synthetic prose without the chart.")
    source = SourceRecord(source_id="source", firm="Synthetic", source="Example", date="", url="",
                          resolved_url="", source_type="md")
    candidate = CandidateCall(
        source_id="source", chunk_id="pdf:p2-3", sub_asset_raw="Emerging equity",
        sub_asset_class="Emerging Markets Equities", taxonomy_match="semantic", view="O",
        call_language="explicit_stance", evidence_kind="visual", evidence_spans=("Synthetic chart",),
        locator="p. 3 - Positioning Grid", reasoning="Extraction explanation",
        chunk_kind="paired_pdf_pages", chunk_pages=(2, 3),
    )
    rows = [{"checker_index": 0}]
    frame = comparison.SourceFrame(
        source, {"candidates": rows}, [candidate], native_pdf, snapshot_path, snapshot_path.read_text(),
        {2: "Adjacent page has text."}, {0},
    )
    captured = comparison.fake_request(frame, tmp_path, "Synthetic conventions")
    visual = comparison.verify_new_input(frame, captured)
    assert rows[0]["new_input"]["text_unverifiable_visual"] is True
    assert rows[0]["new_input"]["source_passages"] == []
    assert rows[0]["new_input"]["source_pdf_pages"] == [3]
    assert visual["requested_pages"] == [3]
    assert visual["opened_pages"] is None
    assert not (tmp_path / "model-records").exists()


def test_duplicate_and_out_of_scope_checker_answers_fail():
    verdict = {"index": 0, "supports_view": "pass", "forward_looking": "pass", "asset_match": "pass"}
    with pytest.raises(RecordingError, match="invalid or duplicate"):
        comparison.verdict_index([verdict, verdict], 2)
    with pytest.raises(RecordingError, match="invalid or duplicate"):
        comparison.verdict_index([{**verdict, "index": 2}], 2)
    assert list(comparison.verdict_index([verdict], 2)) == [0]


def test_auth_preflight_failure_leaves_comparison_retryable(tmp_path, monkeypatch):
    root = tmp_path / "control"
    root.mkdir()
    binary = tmp_path / "claude"
    binary.touch()
    plan = {
        "original_plan_sha256": "original",
        "new_cli_binary": str(binary),
        "pinned_files": {str(binary): comparison.digest(binary)},
    }
    monkeypatch.setattr(comparison, "load_plan", lambda *_: plan)
    monkeypatch.setattr(comparison, "verify_authorization", lambda *_: None)
    monkeypatch.setattr(comparison, "verify_amendment", lambda *_: ({}, plan, []))
    monkeypatch.setattr(comparison, "process_env", dict)
    monkeypatch.setattr(comparison, "check_concurrency", lambda _: {})
    monkeypatch.setattr(comparison, "check_managed_settings", lambda _: None)
    monkeypatch.setattr(comparison, "billing_account", lambda _: "account")

    auth_results = iter([False, True])

    def fake_auth(command, *, cwd, **kwargs):
        assert command == [str(binary), "auth", "status", "--json"]
        assert Path(cwd).is_dir() and not any(Path(cwd).iterdir())
        return SimpleNamespace(stdout=json.dumps({
            "loggedIn": next(auth_results), "authMethod": "claude.ai", "apiProvider": "firstParty",
        }))

    dispatched = []
    monkeypatch.setattr(comparison.subprocess, "run", fake_auth)
    monkeypatch.setattr(comparison, "compare_sources", lambda *args: dispatched.append(args[1]))
    args = (root, "original", "amended", "approval")

    with pytest.raises(RecordingError, match="authentication could not be verified"):
        comparison.run_comparison(*args)
    assert list(root.iterdir()) == []
    assert dispatched == []

    comparison.run_comparison(*args)
    assert dispatched == [root / "live"]
    assert comparison.read_json(root / "live/runner-journal.json") == []
    assert sorted(path.name for path in (root / "empty-cli-cwd").iterdir()) == ["new", "old"]
    with pytest.raises(RecordingError, match="comparison has already started"):
        comparison.run_comparison(*args)


def test_live_dispatch_matches_exact_initial_and_repair_before_enforcing_cap(tmp_path, monkeypatch):
    calls = []

    def launch(command, **kwargs):
        calls.append((command, kwargs))
        envelope = json.dumps({"type": "result", "is_error": False, "modelUsage": {comparison.SETTINGS["model"]: {}}})
        return SimpleNamespace(pid=1234, communicate=lambda **_: (envelope, ""), returncode=0)

    monkeypatch.setattr(comparison, "process_env", lambda: {})
    monkeypatch.setattr(comparison, "billing_account", lambda _: "account")
    monkeypatch.setattr(comparison, "check_concurrency", lambda _: None)
    monkeypatch.setattr(comparison, "check_managed_settings", lambda _: None)
    monkeypatch.setattr(comparison.provenance, "file_hashes", dict)
    monkeypatch.setattr(comparison, "MAX_PROMPT_BYTES", 1024)
    inputs = {"source_id": "s", "candidates": [{"index": 0}]}
    template = "Test"
    prompt = llm._compose_prompt(template, inputs)
    base = comparison.command_for(prompt)
    binary = tmp_path / "claude"
    plan = {
        "private_root": str(tmp_path), "settings": comparison.SETTINGS, "conventions_sha256": "conventions",
        "new_cli_binary": str(binary), "billing": comparison.APPROVAL_BASIS,
        "caps": {"source": 1}, "pinned_files": {}, "new_code_files": {},
        "requests": [{"source_id": "s", "arm": "new", "child_working_directory": str(tmp_path / "empty-cli-cwd/new"),
            "full_prompt_sha256": comparison.sha_text(prompt), "configuration_sha256": content_hash(comparison.SETTINGS),
            "input_file_hashes": {}, "read_pdf": "", "command_prefix": comparison.live_command(binary, base, "")[:-1],
        }],
    }
    (tmp_path / "empty-cli-cwd/new").mkdir(parents=True)
    atomic_json(tmp_path / "plan.json", plan)
    plan_sha256 = comparison.digest(tmp_path / "plan.json")
    plan["original_plan_sha256"] = plan_sha256
    atomic_json(tmp_path / comparison.AMENDED_PLAN_NAME, plan)
    amended_sha256 = comparison.digest(tmp_path / comparison.AMENDED_PLAN_NAME)
    comparison.record_authorization(tmp_path, plan_sha256, amended_sha256, "Synthetic approval", "Synthetic process check")
    approval_sha256 = comparison.digest(tmp_path / "user-authorization.json")
    atomic_json(tmp_path / "billing-preflight.json", {"firstParty": True})
    billing_sha256 = comparison.digest(tmp_path / "billing-preflight.json")
    runner = comparison.LiveRunner(tmp_path, plan, amended_sha256, approval_sha256, billing_sha256, "account", {}, launch)
    runner.start_request("s", "new")
    with pytest.raises(RecordingError, match="differs from frozen manifest"):
        runner.run_recorded(comparison.command_for(prompt + "drift"), prompt + "drift", {})
    assert calls == []
    result = runner.run_recorded(base, prompt, {})
    assert result.returncode == 0 and len(calls) == 1

    huge = llm._repair_prompt(template, inputs, "x" * 1024, "invalid JSON")
    with pytest.raises(RecordingError, match="exceeds the frozen size"):
        runner.run_recorded(comparison.command_for(huge), huge, {})
    assert len(calls) == 1
    repair = llm._repair_prompt(template, inputs, "invalid JSON", "invalid JSON")
    for _ in range(comparison.MAX_REPAIRS):
        runner.run_recorded(comparison.command_for(repair), repair, {})
    assert len(calls) == 3
    with pytest.raises(RecordingError, match="dispatch cap"):
        runner.run_recorded(comparison.command_for(repair), repair, {})
    assert len(calls) == 3
    assert all(command[command.index("--tools") + 1] == "" for command, _ in calls)
    assert all(kwargs["cwd"] == tmp_path / "empty-cli-cwd/new" for _, kwargs in calls)


def test_pdf_permissions_are_bound_to_one_file(tmp_path):
    prompt = "Test"
    path = tmp_path / "only (1).pdf"
    command = comparison.live_command(tmp_path / "claude", comparison.command_for(prompt), str(path))
    assert command[command.index("--allowedTools") + 1] == f"Read(/{path})"
    assert "--add-dir" not in command
    assert "--fallback-model" not in command


@pytest.mark.parametrize("gate_failure", [True, False])
def test_dual_arm_keeps_parse_exhaustion_local_and_stops_on_gate_failure(tmp_path, monkeypatch, gate_failure):
    frame = SimpleNamespace(
        source=SimpleNamespace(source_id="source"),
        source_manifest={"candidates": [{"candidate_id": "source:0", "checker_index": 0}]},
    )
    requests = [{"source_id": "source", "arm": arm} for arm in ("old", "new")]
    amended = {"original_plan_sha256": "original", "requests": requests}
    starts = []
    runner = SimpleNamespace(start_request=lambda source_id, arm: starts.append(arm), entries=[])
    answer = {"index": 0, "supports_view": "pass", "forward_looking": "pass", "asset_match": "pass"}

    def responses(root, live, original, frame, request, runner):
        if request["arm"] == "old":
            if gate_failure:
                raise RecordingError("provider gate")
            raise llm.LLMParseError("repairs exhausted")
        return [answer]

    monkeypatch.setattr(comparison, "get_verdicts", responses)
    if gate_failure:
        with pytest.raises(RecordingError, match="provider gate"):
            comparison.compare_sources(tmp_path, tmp_path / "live", {}, amended, [frame], "amended", runner)
    else:
        comparison.compare_sources(tmp_path, tmp_path / "live", {}, amended, [frame], "amended", runner)
    output = comparison.read_json(tmp_path / "comparison.json")
    assert output["outcomes"]["source:0"]["old_today_status"] == "checker_failed"
    assert output["status"] == ("stopped" if gate_failure else "complete")
    assert starts == (["old"] if gate_failure else ["old", "new"])
    assert output["outcomes"]["source:0"]["status"] == ("not_run" if gate_failure else "judged")


def test_concurrency_distinguishes_registered_idle_sdk_from_live_or_ambiguous_worker(tmp_path, monkeypatch):
    binary = tmp_path / "claude.exe"
    suffix = "0123456789abcdefghijklmn"
    sid = f"cse_{suffix}"
    command = (f"123 {os.getuid()} 00:31 {binary} --print --sdk-url https://api.anthropic.com/session/{sid} "
               f"--input-format stream-json --output-format stream-json --session-id {sid}\n")
    monkeypatch.setattr(comparison.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(comparison.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(stdout=command))
    status_path = tmp_path / ".claude/sessions/123.json"
    started = int((time.time() - 31) * 1000)
    status = {"pid": 123, "startedAt": started, "bridgeSessionId": f"session_{suffix}",
              "kind": "interactive", "entrypoint": "sdk-cli", "status": "idle"}
    atomic_json(status_path, status)
    assert comparison.check_concurrency(binary)["idle_interactive_sdk_sessions"] == 1
    for drift in ({"status": "active"}, {"pid": 321}, {"startedAt": started - 10000},
                  {"kind": "headless"}, {"bridgeSessionId": "unrelated"}):
        atomic_json(status_path, {**status, **drift})
        with pytest.raises(RecordingError, match="another headless model CLI"):
            comparison.check_concurrency(binary)
