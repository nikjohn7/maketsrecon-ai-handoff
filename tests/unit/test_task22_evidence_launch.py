"""Synthetic Task 22 launch and stop-path checks without any provider access."""

import json
from pathlib import Path
import shutil
import subprocess

import pypdfium2
import pytest

from scripts import run_task22_evidence as runner


frozen = runner.frozen
QUOTE = "We are overweight Japan equities through year-end."


def private_json(path, value):
    runner.atomic_json(path, value)
    return runner.digest(path)


@pytest.fixture
def trial(tmp_path, monkeypatch):
    root = tmp_path / "sealed"
    root.mkdir(mode=0o700)
    md = tmp_path / "source.md"
    md.write_text(QUOTE + "\n", encoding="utf-8")
    pdf = tmp_path / "source.pdf"
    document = pypdfium2.PdfDocument.new()
    for _ in range(2):
        document.new_page(100, 100).close()
    document.save(pdf)
    document.close()
    source_list = root / frozen.SELECTED
    source_list.write_text(f"firm,source,url,local_file,pdf_file\nFixture firm,Fixture outlook,https://example.test/input,{md},{pdf}\n")
    source, = runner.mixed.ingest.load_sources(source_list)
    src = source.source_id
    ingest = runner.mixed.ingest

    def capture(record, work, *, text_layout):
        assert text_layout == frozen.LAYOUT
        directory = work / src
        directory.mkdir(mode=0o700, parents=True)
        snapshot = directory / "snapshot.txt"
        snapshot.write_text(QUOTE + "\n", encoding="utf-8")
        local_md = directory / md.name
        shutil.copyfile(md, local_md)
        local_pdf = directory / pdf.name
        shutil.copyfile(pdf, local_pdf)
        pdf_snapshot = directory / "pdf-snapshot.txt"
        pdf_snapshot.write_text("Synthetic PDF page text\n", encoding="utf-8")
        text_chunk = ingest.Chunk(f"char:0-{len(QUOTE)}", f"char:0-{len(QUOTE)}", snapshot, kind="text_chars",
                                  char_start=0, char_end=len(QUOTE), current_text_only=True)
        pdf_chunk = ingest.Chunk("pdf:2", "p.2", local_pdf, kind="paired_pdf_pages", pages=(2,))
        return ingest.IngestedSource(record, snapshot, local_md, [text_chunk, pdf_chunk],
                                     pdf_native_path=local_pdf, pdf_snapshot_text_path=pdf_snapshot,
                                     pdf_page_count=2, flagged_pages=(2,))

    monkeypatch.setattr(ingest, "create_snapshot", capture)
    frame = frozen.describe_inputs(frozen.shared_pdf_input(capture(source, tmp_path / "fixture", text_layout=frozen.LAYOUT)))
    routing_path = root / frozen.ROUTING
    routing_path.parent.mkdir(mode=0o700)
    routing = frozen.runtime_routing(root)
    routing_sha = private_json(routing_path, routing)
    prompt_dir = routing_path.parent / "prompt"
    prompt_dir.mkdir(mode=0o700)
    prompt = frozen.evidence.materialize_analyze_prompt(prompt_dir)
    images = runner.transport.render_pages(pdf, [2], root / "images")
    stages = {arm: runner.mixed.stage_settings() for arm in frozen.ARMS}
    stages["treatment"]["analyze"]["prompt_sha256"] = runner.digest(prompt)
    tools = {"claude": "/synthetic/claude", "codex": "/synthetic/codex"}
    inputs = {kind: {"path": str(path), "sha256": runner.digest(path)} for kind, path in (("markdown", md), ("pdf", pdf))}
    packet = root / frozen.APPROVAL
    packet.write_text("Synthetic packet", encoding="utf-8")
    rubric = root / frozen.RUBRIC
    rubric.write_text(frozen.RUBRIC_TEXT, encoding="utf-8")
    monkeypatch.setattr(runner, "PACKET_SHA", runner.digest(packet))
    monkeypatch.setattr(runner, "SOURCES_SHA", runner.digest(source_list))
    arms = {arm: [frame] for arm in frozen.ARMS}
    plan = {
        "budget": frozen.budget(arms), "arm_sources": arms, "stage_settings": stages,
        "tool_paths": tools, "tool_sha256": {}, "billing": runner.mixed.BILLING,
        "selected_sources": [{"source_id": src, **inputs}],
        "treatment_prompt": str(prompt), "baseline_prompt": str(frozen.evidence.BASELINE_PROMPT),
        "artifacts": {str(routing_path): routing_sha, str(rubric): runner.digest(rubric), str(prompt): runner.digest(prompt)},
        "comparison_files": {},
        "product_files": {"prompts/analyze_chunk.md": runner.digest(frozen.evidence.BASELINE_PROMPT)},
        "image_pins": {src: images},
        "transport": runner.transport.transport_profile({engine: Path(p) for engine, p in tools.items()}, runner.mixed.STAGES),
    }
    plan_sha = private_json(root / frozen.PLAN, plan)
    monkeypatch.setattr(runner, "PLAN_SHA", plan_sha)

    def verify_plan(expected_root, expected_sha):
        assert expected_root == root and expected_sha == plan_sha
        return plan

    monkeypatch.setattr(frozen, "verify_plan", verify_plan)
    brief = tmp_path / "task.md"
    monkeypatch.setattr(runner, "BRIEF", brief)
    launcher_sha = runner.digest(runner.__file__)
    approval_sha = private_json(root / runner.APPROVAL, runner.approval_scope(root, plan, launcher_sha))
    brief.write_text(f"Task 22 live approval SHA-256 `{approval_sha}`\n", encoding="utf-8")
    ref = root / runner.REFERENCE
    ref.parent.mkdir(mode=0o700)
    core = {"plan_sha256": plan_sha, "sources_csv_sha256": runner.SOURCES_SHA,
            "rubric_sha256": runner.digest(rubric), "outputs_observed": False}
    reader_sources = {src: {"snapshot_sha256": frame["text_snapshot_sha256"], "examined_pages": [2],
                            "coverage_note": "Reviewed fixture.", "anchors": []}}
    readers = []
    for index in range(2):
        reader_id, filename = f"reader-{index}", f"reader-{index}.json"
        sha = private_json(ref.parent / filename, {**core, "reader_id": reader_id, "sources": reader_sources})
        readers.append({"reader_id": reader_id, "file": filename, "sha256": sha})
    closed_sha = private_json(ref.parent / "closed.json", {**core, "sources": reader_sources})
    seal = {**core, "schema_version": 1, "status": "closed", "scope": runner.REFERENCE_SCOPE,
            "reader_receipts": readers, "resolver_receipt": None,
            "closed_reference": {"file": "closed.json", "sha256": closed_sha}}
    reference_sha = private_json(ref, seal)
    launch = (root, plan_sha, approval_sha, launcher_sha, reference_sha)
    preflight_events, requests = [], []
    monkeypatch.setattr(runner, "provider_environment", lambda: {"codex": {}, "claude": {}})
    monkeypatch.setattr(runner, "local_provider_check", lambda *args: None)

    def fake_preflight(*args):
        assert not (root / "live").exists()
        preflight_events.append("checked")
        return {}, {}

    monkeypatch.setattr(runner, "preflight", fake_preflight)

    def fake_cli(command, *, engine, cwd, env, launch, on_start, stdin_prompt):
        inputs = json.loads(stdin_prompt.rsplit("## Machine-readable inputs\n", 1)[1])
        request = (engine, stdin_prompt)
        requests.append(request)
        on_start(15)
        if engine == "codex":
            candidates = []
            if "Physical PDF page numbers" in stdin_prompt:
                image_flags = [i for i, part in enumerate(command) if part == "--image"]
                assert len(image_flags) == 1 and command[image_flags[0] + 1] == "physical-page-0002.png"
                assert (cwd / command[image_flags[0] + 1]).is_file()
            else:
                candidates.append({"source_id": src, "chunk_id": inputs["chunk_id"], "sub_asset_raw": "Japan equities",
                                   "sub_asset_class": "Japan Equities", "taxonomy_match": "semantic", "view": "O",
                                   "call_language": "explicit_stance", "evidence_kind": "prose", "evidence_quote": QUOTE,
                                   "locator": inputs["chunk_id"], "reasoning": QUOTE, "basis": "stated"})
            result = json.dumps({"summary": "Japan allocation.", "candidates": candidates})
            events = [{"type": "thread.started"}, {"type": "turn.started"},
                      {"type": "item.completed", "item": {"type": "agent_message", "text": result}},
                      {"type": "turn.completed", "usage": {"input_tokens": 50, "output_tokens": 40}}]
        else:
            assert inputs["native_source_path"] == str(pdf)
            assert [item["evidence_quote"] for item in inputs["candidates"]] == [QUOTE]
            result = json.dumps({"verdicts": [{"index": 0, "supports_view": "pass", "forward_looking": "pass",
                                               "asset_match": "pass", "evidence_strength": "decisive"}]})
            events = [{"type": "assistant", "message": {"stop_reason": "end_turn"}},
                      {"type": "result", "num_turns": 1, "is_error": False, "result": result,
                       "modelUsage": {runner.mixed.MODELS["checker"][1]: {}}, "usage": {"output_tokens": 30}}]
        return subprocess.CompletedProcess(command, 0, "\n".join(map(json.dumps, events)), "")

    monkeypatch.setattr(runner.mixed.llm, "run_cli", fake_cli)
    return root, plan, routing, launch, preflight_events, requests


def test_two_frozen_arms_run_and_publish_strict_terminal_hashes(trial):
    root, plan, routing, launch, preflight_events, requests = trial
    outcome = runner.live(*launch)
    assert outcome["status"] == "complete"
    assert outcome["launch_reservations"] == 6
    assert preflight_events == ["checked"]
    assert [engine for engine, _ in requests] == ["codex", "codex", "claude"] * 2
    rule = frozen.evidence.EVIDENCE_RULE.read_text()
    for control, treatment in zip(requests[:2], requests[3:5], strict=True):
        assert treatment[1].replace(rule, "", 1) == control[1]
    assert requests[2] == requests[5]
    for arm, receipt in outcome["arms"].items():
        arm_root = Path(routing["root_by_arm"][arm])
        assert receipt["launches_by_provider"] == {"codex": 2, "claude": 1}
        assert runner.digest(arm_root / "live" / "launches.json") == receipt["journal_sha256"]
        output = arm_root / "live" / frozen.LAYOUT / "reconciled" / "results.json"
        assert runner.digest(output) == receipt["results_sha256"]
        results = runner.mixed.rc.load_results(output.read_text())
        assert [row.sub_asset_class for row in results.results] == ["Japan Equities"]
        assert runner.digest(root / "live" / "outcome.json") == outcome["outcome_sha256"]
    with pytest.raises(runner.prior.ComparisonError, match="already started"):
        runner.live(*launch)
    assert len(requests) == 6
    verified = runner.verify_completed(*launch, outcome["outcome_sha256"])
    assert verified["arms"] == outcome["arms"]
    journal = Path(routing["root_by_arm"]["control"]) / "live" / "launches.json"
    with journal.open("a") as handle:
        handle.write("\n")
    with pytest.raises(runner.prior.ComparisonError, match="frozen file"):
        runner.verify_completed(*launch, outcome["outcome_sha256"])


def test_tampered_authorization_blocks_before_preflight(trial):
    root, _, _, launch, events, requests = trial
    with (root / runner.APPROVAL).open("a") as handle:
        handle.write("\n")
    with pytest.raises(runner.prior.ComparisonError, match="frozen file"):
        runner.live(*launch)
    assert not events and not requests and not (root / "live").exists()


def test_resealed_wrong_source_coverage_still_blocks(trial):
    root, _, _, launch, events, requests = trial
    seal_path = root / runner.REFERENCE
    seal = runner.read_json(seal_path)
    record = seal["reader_receipts"][0]
    path = seal_path.parent / record["file"]
    reader = runner.read_json(path)
    reader["sources"] = {}
    record["sha256"] = private_json(path, reader)
    wrong_sha = private_json(seal_path, seal)
    with pytest.raises(runner.prior.ComparisonError, match="exact frozen input scope"):
        runner.live(*launch[:-1], wrong_sha)
    assert not events and not requests and not (root / "live").exists()


def test_billing_failure_does_not_create_one_use_marker(trial, monkeypatch):
    root, _, _, launch, _, requests = trial

    def stop(*args):
        raise runner.prior.ComparisonError("synthetic first-party preflight rejection")

    monkeypatch.setattr(runner, "preflight", stop)
    with pytest.raises(runner.prior.ComparisonError, match="preflight rejection"):
        runner.live(*launch)
    assert not requests and not (root / "live").exists()


def test_preflight_resolves_and_verifies_package_relative_production_pins(trial):
    root, plan, _, launch, events, requests = trial
    _, _, fixed = runner.verified_inputs(*launch)
    assert fixed[str(frozen.evidence.BASELINE_PROMPT)] == frozen.evidence.BASELINE_SHA256
    plan["product_files"]["prompts/analyze_chunk.md"] = "0" * 64
    with pytest.raises(runner.prior.RecordingError, match="input hash mismatch"):
        runner.live(*launch)
    assert not events and not requests and not (root / "live").exists()


def test_stage_cap_stops_before_second_launch_and_blocks_new_arm(trial, monkeypatch):
    root, plan, _, launch, _, requests = trial
    # Exercise the inherited stage cap without creating dozens of fake launches.
    published_inputs = runner.verified_inputs

    def low_stage_cap(*args):
        outcome = published_inputs(*args)
        outcome[0]["budget"]["arms"]["control"]["attempts_by_stage"]["analyze"] = 1
        return outcome

    monkeypatch.setattr(runner, "verified_inputs", low_stage_cap)
    with pytest.raises(runner.prior.ComparisonError, match="cap exhausted"):
        runner.live(*launch)
    outcome = runner.read_json(root / "live" / "outcome.json")
    assert outcome["status"] == "stopped" and outcome["launch_reservations"] == 1
    assert len(requests) == 1 and not outcome["arms"]
    assert plan["budget"]["arms"]["control"]["attempts_by_stage"]["analyze"] == 1


def test_per_attempt_guard_catches_changed_input_before_next_launch(trial, monkeypatch):
    root, plan, _, launch, _, requests = trial
    fake_cli = runner.mixed.llm.run_cli

    def alter_after_first(*args, **kwargs):
        completion = fake_cli(*args, **kwargs)
        path = Path(plan["selected_sources"][0]["markdown"]["path"])
        path.write_text("Changed synthetic Markdown.\n")
        return completion

    monkeypatch.setattr(runner.mixed.llm, "run_cli", alter_after_first)
    with pytest.raises(runner.prior.RecordingError, match="input hash mismatch"):
        runner.live(*launch)
    outcome = runner.read_json(root / "live" / "outcome.json")
    assert outcome["status"] == "stopped" and outcome["launch_reservations"] == len(requests) == 1
