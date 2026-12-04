"""Check the Task 28 launch boundaries without contacting providers."""

from contextlib import closing
from functools import partial
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pypdfium2
import pytest

from scripts import run_task28_qualifier_trial as trial


def test_archive_publisher_aliases_share_exclusions():
    assert {trial.publishing_firm(name) for name in ("BlackRock", "iShares", "HPS Investment Partners")} == {"blackrock"}
    assert trial.publishing_firm("MetLife IM") == trial.publishing_firm("MetLife Investment Management")


def test_budget_preserves_inherited_stage_provider_and_attempt_guards():
    selected = [
        {"archived_analyze_geometry": {"chunks": [None] * count}}
        for count in (4, 5, 4, 5, 5, 6)
    ]
    provider_limits = {"codex": 52, "claude": 20}
    inherited = {"budget": {"arms": {
        arm: {"attempts_by_provider": provider_limits} for arm in trial.ARMS
    }}}
    budget = trial.budget(selected, inherited)
    assert budget["combined_launch_limit"] == 240
    assert budget["max_repairs_per_request"] == 2
    assert budget["feasibility_screen"]["provider_initials"] == {"codex": 35, "claude": 12}
    for arm in budget["arms"].values():
        assert arm["initial_analyze_plus_max_checker"] == 35
        assert arm["attempts_by_provider"] == provider_limits
        assert arm["attempts_by_stage"]["analyze"] == 87
        assert arm["attempts_by_stage"]["checker"] == 18
        assert arm["launch_limit"] == 60

    selected[0]["archived_analyze_geometry"]["chunks"].extend([None] * 12)
    with pytest.raises(trial.prior.ComparisonError, match="exceeds its launch authorization"):
        trial.budget(selected, inherited)


def test_provider_overage_stops_even_when_total_fits(monkeypatch):
    selected = [{"archived_analyze_geometry": {"chunks": [None] * 5}}] * 6
    provider_limits = {"codex": 52, "claude": 20}
    inherited = {"budget": {"arms": {
        arm: {"attempts_by_provider": provider_limits} for arm in trial.ARMS
    }}}
    monkeypatch.setattr(trial, "provider_initial_screen", lambda _: {"codex": 20, "claude": 21})
    with pytest.raises(trial.prior.ComparisonError, match="exceeds its launch authorization"):
        trial.budget(selected, inherited)


@pytest.mark.parametrize("arm", trial.ARMS)
def test_qualifier_carry_is_applied_only_for_the_two_q_arms(arm, monkeypatch):
    qualifier = arm.startswith("Q")
    prompt = Path("qualifier.md" if qualifier else "revised.md")
    plan = {"qualifier_reconcile_by_arm": {arm: qualifier},
            "analyze_prompt_files": {arm: {"path": str(prompt)}}}
    options = []

    def reconcile(*, qualifier_experiment):
        options.append(qualifier_experiment)
        return SimpleNamespace(results_tracker=SimpleNamespace(qualifier_experiment=qualifier_experiment))

    def publish(_, sources, frames, path, dispatcher):
        assert path == prompt
        trial.mixed.reconcile.run_reconcile()
        return {"launches": 0}

    monkeypatch.setattr(trial.mixed.reconcile, "run_reconcile", reconcile)
    monkeypatch.setattr(trial.task22, "publish_arm", publish)
    assert trial.publish_arm(plan, [], {}, prompt, None, arm) == {"launches": 0}
    assert options == [qualifier]
    assert trial.mixed.reconcile.run_reconcile is reconcile

    with pytest.raises(trial.prior.ComparisonError, match="differs from the frozen arm"):
        trial.publish_arm(plan, [], {}, Path("other.md"), None, arm)
    assert options == [qualifier]


def test_task_24_approval_cannot_unlock_this_trial(tmp_path):
    with pytest.raises(trial.prior.ComparisonError, match="current exact Task 28 approval"):
        trial.record_approval(tmp_path, "scope", "launcher", trial.task24.USER_APPROVAL)
    assert not (tmp_path / trial.APPROVAL).exists()


def test_qualifier_visual_fallback_uses_frozen_pdf_and_scoped_transport(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    (root / "live" / "empty-cli-cwd").mkdir(parents=True)
    original = root / "original.pdf"
    fixture = Path(__file__).parents[1] / "fixtures" / "printed_page.pdf"
    with pypdfium2.PdfDocument(fixture) as source, pypdfium2.PdfDocument.new() as three_pages:
        for _ in range(3):
            three_pages.import_pages(source, [0])
        three_pages.save(original)
    original_sha = trial.digest(original)

    run = trial.mixed.run
    stage, chunk_id, source_id = "visual_verifier", "pdf:p3", "synthetic-source"
    engine, model, effort, _ = trial.mixed.STAGES[stage]
    prompt = Path("qualifier.md")
    arm = "Q1"
    frame = {
        "source_id": source_id, "pdf_work_path": str(original), "pdf_sha256": original_sha,
        "selected_physical_pages": [2, 3], "chunks": [{"chunk_id": chunk_id, "physical_pages": [3]}],
    }
    tools = {"claude": Path("/synthetic/claude"), "codex": Path("/synthetic/codex")}
    plan = {
        "qualifier_reconcile_by_arm": {arm: True},
        "analyze_prompt_files": {arm: {"path": str(prompt)}},
        "cli_binary": str(tools["claude"]), "tool_paths": tools,
        "arm_sources": {trial.LAYOUT: [frame]},
        "stage_settings": trial.mixed.stage_settings(),
        "transport": trial.transport.transport_profile(tools, trial.mixed.STAGES),
        "budget": {
            "combined_launch_limit": 60, "attempts_by_provider": {engine: 20}, "max_repairs_per_request": 2,
            "arms": {trial.LAYOUT: {"logical_requests": {stage: 2}, "attempts_by_stage": {stage: 6}}},
        },
    }
    verified = []
    dispatcher = trial.mixed.Dispatcher(root, plan, lambda: verified.append(True), {engine: {}})
    record_dir = root / "model-records"
    context = trial.mixed.task20.RecordingContext(trial.LAYOUT, record_dir, "run")
    source = run.SourceInfo(source_id, "Synthetic firm", "", "Synthetic outlook", "")
    source_projection = run._project_qualifier_page
    seen_prompts = []

    def fake_cli(command, *, engine, cwd, env, launch, on_start, stdin_prompt):
        [reservation] = trial.mixed.read_json(dispatcher.journal)
        assert reservation["status"] == "reserved"
        scoped = Path(reservation["scoped_pdf"])
        assert str(scoped) in stdin_prompt and str(original) not in stdin_prompt
        assert '"locator": "p.3"' in stdin_prompt
        assert any(str(scoped) in arg for arg in command)
        assert all(str(original) not in arg for arg in command)
        assert trial.digest(scoped) == reservation["scoped_pdf_sha256"]
        with pypdfium2.PdfDocument(original) as full, pypdfium2.PdfDocument(scoped) as delivered:
            assert len(delivered) == len(full) == 3
            with closing(full[2]) as before, closing(delivered[2]) as after:
                assert list(after.get_objects())
                assert trial.prior.visible_page(before) == trial.prior.visible_page(after)
            for index in (0, 1):
                with closing(delivered[index]) as page:
                    assert not list(page.get_objects())
        seen_prompts.append(stdin_prompt)
        on_start(1)
        reply = {"type": "result", "is_error": False, "modelUsage": {model: {}}, "num_turns": 1,
                 "stop_reason": "end_turn", "result": '{"judgment":"present_verbatim"}'}
        return subprocess.CompletedProcess(command, 0, json.dumps(reply), "")

    def publish(_plan, _sources, _frames, _prompt, guarded):
        monkeypatch.setattr(run, "call_parsed", partial(guarded.call_parsed, trial.LAYOUT))
        verifier = run._make_quote_visual_verifier(engine=engine, model=model, effort=effort,
                                                   runner=guarded, context=context)
        quote = run._PdfQualifierQuote(chunk_id, "US Equities", "O", "Existing holdings only.", 3)
        assert verifier(quote, source, original) == "present_verbatim"
        # Even a page selected for the source is unavailable outside this exact chunk.
        outside_chunk = run._PdfQualifierQuote(chunk_id, "US Equities", "O", quote.evidence_quote, 2)
        with pytest.raises(trial.prior.ComparisonError, match="exceeds the analyzed chunk's frozen pages"):
            verifier(outside_chunk, source, original)
        return {"launches": len(guarded.entries)}

    monkeypatch.setattr(trial.mixed.llm, "run_cli", fake_cli)
    monkeypatch.setattr(trial.task22, "publish_arm", publish)
    assert trial.publish_arm(plan, [source], {}, prompt, dispatcher, arm) == {"launches": 1}
    assert run._project_qualifier_page is source_projection
    assert verified == [True]
    [real_prompt] = seen_prompts
    [reservation] = dispatcher.entries
    assert reservation["provider_prompt_sha256"] == trial.sizing.sha_text(real_prompt)
    assert reservation["requested_physical_pages"] == [3]
    records = [trial.mixed.read_json(path) for path in record_dir.glob("attempt-*.json")]
    [record] = [item for item in records if item["status"] == "success"]
    assert (record["stage"], record["source_id"], record["chunk_id"]) == (stage, source_id, chunk_id)
    assert record["input_file_hashes"] == {str(original): original_sha}
    assert record["visual_pdf"]["pdf_path"] == str(original)
    assert record["visual_pdf"]["requested_pages"] == [3]
    assert record["inputs"]["native_source_path"] == str(original)
    assert reservation["prompt_sha256"] == trial.sizing.sha_text(record["full_prompt"])
    assert not (record_dir / "qualifier-pages").exists()
