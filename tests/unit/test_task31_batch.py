import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from marketsrecon import ingest
from scripts import run_task31_batch as batch


def test_round_packing_and_final_inputs_cover_every_frozen_position(tmp_path, monkeypatch):
    groups = [[1, 5], [2, 3, 50], [4, 105], *([i] for i in range(6, 105) if i != 50)]
    geometry = {i: {"chunks": [None], "selected_physical_pages": []} for i in range(1, 106)}
    slots = batch.pack(groups, geometry)
    assert tuple(len(slots[name]) for name in slots) == (12, 12, 11) * 3
    assert sorted(i for positions in slots.values() for i in positions) == list(geometry)
    assert all(any(set(group) <= set(positions) for positions in slots.values()) for group in groups)

    root = tmp_path / "runs"
    plan = {"shards": slots}
    seen = []
    missing_shard = None

    def checkpoint(path, expected_sha, positions, sources):
        seen.append(path)
        assert expected_sha == batch.plan_sha(plan)
        selected = positions[1:] if path.parent.name == missing_shard else positions
        return {"sources": {str(i): {"path": str(path.parent / str(i))} for i in reversed(selected)}}

    monkeypatch.setattr(batch, "ROOT", tmp_path)
    monkeypatch.setattr(batch, "checkpoint", checkpoint)
    assert batch.final_inputs(plan, {}) == [
        root / next(name for name, positions in slots.items() if i in positions) / str(i) / "output.csv"
        for i in geometry
    ]
    assert seen == [root / name / "output.json" for name in slots]
    missing_shard = "r3s3"
    with pytest.raises(batch.prior.ComparisonError, match="every shard must account"):
        batch.final_inputs(plan, {})


def test_round_workers_share_lock_and_concurrency_check(tmp_path, monkeypatch):
    root = tmp_path.resolve() / "batch"
    root.mkdir(mode=0o700)
    plan = {"pins": {}, "shards": batch.SHARDS}
    current = batch.plan_sha(plan)
    approval = root / "authorization.json"
    approval.write_text(json.dumps({"plan_sha256": current, "owner_approved": True, "incremental_spend_usd": 0}))
    approval.chmod(0o600)
    monkeypatch.setattr(batch, "ROOT", root)
    monkeypatch.setattr(batch.prior, "Path", lambda value: tmp_path if value == "/tmp" else Path(value))
    monkeypatch.setattr(batch.task22, "provider_environment", dict)
    names = batch.ROUNDS[1]
    preflighted, parent_checks = [], []
    parent_pid = os.getpid()
    together = batch.multiprocessing.get_context("fork").Barrier(len(names))

    def preflight(billing_root, reported_plan, sha, approval_sha, env):
        assert reported_plan is plan and sha == current and approval_sha == batch.digest(approval)
        preflighted.append(billing_root.parent.name)
        return {}, billing_root.parent.name

    def check_concurrency(_binary, *, approved_parents=()):
        if os.getpid() == parent_pid:
            assert approved_parents == ()
            parent_checks.append(True)
        return approved_parents

    def fake_process(_plan, sources, name, shard_root, verify, env):
        assert preflighted == list(names) and len(parent_checks) == len(names)
        assert shard_root == root / "runs" / name
        together.wait(timeout=15)
        with pytest.raises(batch.prior.RecordingError, match="another comparison dispatch"):
            with batch.prior.dispatch_lock(root):
                pass
        verify()
        peers = batch.prior.checker_control.check_concurrency(Path("/fake/cli"))
        return {"pid": str(os.getpid()), "peers": peers, "launches": 0}

    monkeypatch.setattr(batch.task22, "preflight", preflight)
    monkeypatch.setattr(batch.prior.checker_control, "check_concurrency", check_concurrency)
    monkeypatch.setattr(batch.task22, "local_provider_check", lambda *_: batch.prior.checker_control.check_concurrency(None))
    monkeypatch.setattr(batch, "process_shard", fake_process)
    result = batch.live(plan, {}, None, current, round_id=1)
    assert result["round"] == 1 and tuple(result["shards"]) == names and result["launches"] == 0
    reports = result["shards"].values()
    pids = tuple(row["pid"] for row in reports)
    assert len(set(pids)) == 3 and all(row["peers"] == pids for row in reports)
    assert preflighted == list(names) and len(parent_checks) == len(names)
    with batch.prior.dispatch_lock(root):
        pass


def test_shard_continues_after_failed_provider_and_resumes_after_stop(tmp_path, monkeypatch):
    source_list = tmp_path / "list.csv"
    source_list.write_text("firm,source,url,local_file\n" + "".join(
        f"Firm {i},Outlook,,{tmp_path / f'source-{i}.md'}\n" for i in (1, 2, 3)))
    for i in (1, 2, 3):
        (tmp_path / f"source-{i}.md").write_text("An invented investment outlook.\n")
    sources = dict(enumerate(ingest.load_sources(source_list), 1))
    descriptions = {i: {"chunks": [None], "selected_physical_pages": []} for i in sources}
    binaries = {engine: Path(f"/fake/{engine}") for engine in ("codex", "claude")}
    prompt = batch.run.QUALIFIER_TASK28_ANALYZE_PROMPT
    stages = batch.mixed.stage_settings()
    stages["analyze"]["prompt_sha256"] = batch.digest(prompt)
    plan = {"shards": {"test": list(sources)}, "geometry": descriptions, "source_pins": dict.fromkeys(sources, {}),
            "budgets": {"test": {"codex": 8, "claude": 3, "total": 11}}, "prompt": str(prompt), "stages": stages,
            "transport": batch.canary.transport.transport_profile(binaries, batch.mixed.STAGES),
            "tool_paths": {engine: str(path) for engine, path in binaries.items()}}

    def materialize(_plan, source, _position, work):
        frame = ingest.create_snapshot(source, work, text_layout=batch.LAYOUT)
        [chunk] = frame.chunks
        description = {"source_id": source.source_id, "chunks": [{
            "chunk_id": chunk.chunk_id, "physical_pages": [], "input_sha256": batch.digest(chunk.source_path),
            "chunk_content_sha256": batch.mixed.sizing.sha_text(batch.run._chunk_content(frame, chunk)),
        }]}
        return frame, description, {}, 1

    monkeypatch.setattr(batch, "materialize", materialize)
    seen, delays = [], []
    monkeypatch.setattr(batch.time, "sleep", delays.append)
    statuses = iter(["429", "success", "failed", "interrupted", "success"])

    def fake_cli(command, *, on_start, stdin_prompt, **kwargs):
        status = next(statuses)
        seen.append(json.loads(stdin_prompt.rsplit("## Machine-readable inputs\n", 1)[1])["source_id"])
        on_start(123)
        if status == "interrupted":
            raise KeyboardInterrupt
        if status == "429":
            events = [{"type": "error", "message": "429 rate limit", "retry_after": 2}]
        elif status == "failed":
            events = [{"type": "error", "message": "provider unavailable"}]
        else:
            payload = json.dumps({"summary": "No calls", "candidates": [], "qualifier_only": []})
            events = [{"type": "thread.started"}, {"type": "turn.started"},
                      {"type": "item.completed", "item": {"type": "agent_message", "text": payload}},
                      {"type": "turn.completed"}]
        return subprocess.CompletedProcess(command, int(status != "success"), "\n".join(map(json.dumps, events)), "")

    monkeypatch.setattr(batch.llm, "run_cli", fake_cli)
    arguments = (plan, sources, "test", tmp_path, lambda: None, {"codex": {}, "claude": {}})
    with pytest.raises(KeyboardInterrupt):
        batch.process_shard(*arguments)
    assert set(json.loads((tmp_path / "output.json").read_text())["sources"]) == {"1", "2"}
    assert batch.process_shard(*arguments) == {"shard": "test", "sources": 3, "launches": 5, "failed_sources": 1}
    assert seen == [sources[i].source_id for i in (1, 1, 2, 3, 3)]
    assert delays == [2]
    entries = json.loads((tmp_path / "launches.json").read_text())
    assert [entry["status"] for entry in entries] == ["stopped", "returned", "stopped", "stopped", "returned"]
    assert entries[0]["rate_limit_wait_seconds"] == 2

    completed = json.loads((tmp_path / "output.json").read_text())["sources"]
    paths = [Path(completed[str(i)]["path"]) / "output.csv" for i in sources]
    monkeypatch.setattr(batch, "final_inputs", lambda *_: paths)
    final = tmp_path / "final"
    first = batch.finish_batch(plan, sources, final, lambda: None, {})
    assert first["launches"] == 0
    assert batch.finish_batch(plan, sources, final, lambda: None, {}) == {"results_sha256": first["results_sha256"]}
    receipt_path = final / "reconciled/completion-receipt.json"
    receipt = receipt_path.read_text()
    receipt_path.unlink()
    with pytest.raises(RuntimeError, match="receipt or results missing"):
        batch.finish_batch(plan, sources, final, lambda: None, {})
    receipt_path.write_text(receipt)
    with pytest.raises(RuntimeError, match="receipt does not match"):
        batch.finish_batch({**plan, "changed": True}, sources, final, lambda: None, {})
    receipt_path.unlink()
    target = final / "receipt-copy.json"
    target.write_text(receipt)
    receipt_path.symlink_to(target)
    with pytest.raises(RuntimeError, match="symlinks"):
        batch.finish_batch(plan, sources, final, lambda: None, {})
    receipt_path.unlink()
    receipt_path.write_text(receipt)
    result_path = final / "reconciled/results.json"
    result_path.write_text(result_path.read_text() + " ")
    with pytest.raises(RuntimeError, match="receipt does not match"):
        batch.finish_batch(plan, sources, final, lambda: None, {})


def test_transitive_script_pins_include_live_dependencies(tmp_path, monkeypatch):
    paths = batch.script_dependencies()
    names = {path.name for path in paths}
    assert {"run_task28_qualifier_trial.py", "run_task29_qualifier_layout.py",
            "compare_task21_extraction.py", "audit_task31_canary_flags.py"} <= names
    roots = {batch, batch.audit, batch.canary, batch.canary.trial, batch.canary.task29,
             batch.frozen.task21}
    assert {Path(module.__file__).resolve() for module in roots} <= {Path(p) for p in batch.script_pins()}
    entry = tmp_path / "entry.py"
    entry.write_text("from scripts import middle\n")
    (tmp_path / "middle.py").write_text("def use():\n    from scripts import leaf\n")
    leaf = tmp_path / "leaf.py"
    leaf.write_text("VALUE = 1\n")
    monkeypatch.setattr(batch, "__file__", str(entry))
    pins = batch.script_pins()
    assert {str(entry), str(tmp_path / "middle.py"), str(leaf)} <= set(pins)
    assert pins[str(leaf)] == batch.digest(leaf)


def test_qualifier_cannot_spend_the_checker_reserve(tmp_path, monkeypatch):
    journal = batch.Journal(tmp_path / "launches.json", {"total": 2, "codex": 1, "claude": 1})
    dispatcher = batch.Dispatcher(tmp_path, {"tool_paths": {"claude": "/fake/claude"}, "stages": {}},
                                  lambda: None, {}, journal, [], {}, {"codex": 0, "claude": 1})
    context = SimpleNamespace(source_id="doc", stage="visual_verifier", chunk_id="qualifiers:p1")
    monkeypatch.setattr(batch.canary.CanaryDispatcher, "call_parsed", lambda self, *args, **kwargs: self.run_attempt(
        batch.LAYOUT, context, None, None, None, 1, 1, [], "", {}))
    with pytest.raises(RuntimeError, match="launch budget exhausted"):
        dispatcher.call_parsed(batch.LAYOUT, batch.run.QUALIFIER_VISUAL_PROMPT, {}, context=context)
    assert journal.rows == []
