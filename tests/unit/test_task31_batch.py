import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from marketsrecon import ingest
from scripts import run_task31_batch as batch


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
