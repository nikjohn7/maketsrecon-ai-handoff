"""Task 06 corrected-control reuse rules with synthetic sources and runners."""
import json

import pytest

from marketsrecon import llm, summarize
from marketsrecon.commentary import Commentary, Segment, row_columns
from marketsrecon.recording import RecordingError, atomic_json
from scripts import recorded_control as control
from scripts.check_recorded_control import ai_scopes_preserved, global_ig_qualified
from scripts.correct_recorded_control import (DOWNSTREAM_BASIS, LIMIT, SOURCE_BASIS, CorrectionRunner, LiveBoundary,
                                              named_input_check, request_validity, verify_correction)
from tests.unit.test_recorded_control import QUOTE, launch


def make_prior(tmp_path, monkeypatch):
    sources = tmp_path / "sources.csv"
    sources.write_text("firm,source,url,local_file\nSynthetic,First,,first.md\nSynthetic,Second,,second.md\n")
    for name in ("first.md", "second.md"):
        (tmp_path / name).write_text(QUOTE)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(control.llm, "_default_runner", control.forbidden_runner)
    prior = tmp_path / "prior/live"
    prior.mkdir(parents=True)
    runner = control.BoundedRunner(prior, launch=launch)
    control.pipeline(prior, sources, runner)
    index = control.read_json(prior / "model-records/index.json")["attempts"]
    records = [control.read_json(prior / "model-records" / e["file"]) for e in index]
    links = [{"path": str(prior / "model-records" / e["file"]),
              "sha256": control.digest(prior / "model-records" / e["file"])} for e in index]
    boundary = next(i for i, r in enumerate(records) if r["stage"] == "reconcile_scope")
    return sources, prior, runner.entries, records, links, boundary


def correct(tmp_path, sources, prior, journal, records, links, boundary, *, limit=LIMIT):
    new = tmp_path / "new/live"
    new.mkdir(parents=True)
    calls = []

    def counted(command, **kwargs):
        calls.append(list(command))
        return launch(command, **kwargs)

    runner = CorrectionRunner(new, prior, journal, records, links, boundary, launch=counted, limit=limit)
    atomic_json(tmp_path / "new/correction.json", {"prior_root": str(prior.parent), "source_responses": boundary,
                                                    "launch_limit": LIMIT, "prior_links": links})
    return new, runner, calls


def change_digest_requests(monkeypatch):
    original = llm.call_parsed

    def changed(prompt, inputs, **kwargs):
        if prompt == summarize.DIGEST_PROMPT:
            inputs = dict(inputs, synthetic_change="corrected kept calls")
        return original(prompt, inputs, **kwargs)

    monkeypatch.setattr(llm, "call_parsed", changed)


@pytest.mark.parametrize("drift", ["none", "prompt", "model", "provider", "effort", "early", "late"])
def test_planned_first_live_dispatch_and_reuse_boundary_are_enforced(tmp_path, drift):
    prior = tmp_path / "prior"
    planned = tmp_path / "planned"
    actual = tmp_path / "actual"
    for path in (prior, planned, actual):
        path.mkdir()
    command = ["claude", "--model", "approved", "--effort", "medium", "request"]
    planner = CorrectionRunner(planned, prior, [], [], [], 0, plan_only=True)
    with pytest.raises(LiveBoundary):
        planner(command[:], "request")
    plan = {"reused_before_first_live": 0, "first_live": planner.first_live}
    if drift == "early":
        plan = {"reused_before_first_live": 1, "first_live": dict(plan["first_live"], invocation=2)}
    journal, records, links = [], [], []
    if drift == "late":
        original = prior / "attempt.json"
        original.write_text("{}")
        journal = [{"command": command[:], "status": "finished", "returncode": 0, "stdout": "{}", "stderr": ""}]
        records = [{"full_prompt": "request", "input_file_hashes": {}}]
        links = [{"path": str(original), "sha256": control.digest(original)}]
    calls = []
    def fake(command, **kwargs):
        calls.append(command[:])
        from types import SimpleNamespace
        return SimpleNamespace(pid=1, returncode=0, communicate=lambda: ("{}", ""))
    runner = CorrectionRunner(actual, prior, journal, records, links, 0, launch=fake, approved_plan=plan)
    actual_command = command[:]
    if drift == "prompt": actual_command[-1] = "changed request"
    if drift == "model": actual_command[2] = "changed-model"
    if drift == "provider": actual_command[0] = "codex"
    if drift == "effort": actual_command[4] = "high"
    if drift == "none":
        runner(actual_command, actual_command[-1])
        assert len(calls) == 1
    else:
        with pytest.raises(RecordingError, match="correction plan"):
            runner(actual_command, actual_command[-1])
        assert calls == []


def test_pipeline_dispatch_matches_fresh_synthetic_plan(tmp_path, monkeypatch):
    sources, prior, journal, records, links, boundary = make_prior(tmp_path, monkeypatch)
    change_digest_requests(monkeypatch)
    planned = tmp_path / "planned/live"
    planned.mkdir(parents=True)
    planner = CorrectionRunner(planned, prior, journal, records, links, boundary, plan_only=True)
    with pytest.raises(LiveBoundary):
        control.pipeline(planned, sources, planner)
    plan = {"reused_before_first_live": len(planner.logical), "first_live": planner.first_live}
    actual = tmp_path / "actual/live"
    actual.mkdir(parents=True)
    calls = []
    def counted(command, **kwargs):
        calls.append(command[:])
        return launch(command, **kwargs)
    runner = CorrectionRunner(actual, prior, journal, records, links, boundary,
                              launch=counted, approved_plan=plan)
    control.pipeline(actual, sources, runner)
    assert runner.first_live == plan["first_live"]
    assert len(calls) == 2
    control.verify_records(actual)


@pytest.mark.parametrize("blocked", ["plan", "named_file"])
def test_blocked_pipeline_attempt_is_auditable_without_launch(tmp_path, monkeypatch, blocked):
    sources, prior, journal, records, links, boundary = make_prior(tmp_path, monkeypatch)
    change_digest_requests(monkeypatch)
    planned = tmp_path / "planned/live"
    planned.mkdir(parents=True)
    planner = CorrectionRunner(planned, prior, journal, records, links, boundary, plan_only=True)
    with pytest.raises(LiveBoundary):
        control.pipeline(planned, sources, planner)
    plan = {"reused_before_first_live": len(planner.logical), "first_live": planner.first_live}
    if blocked == "plan":
        plan["first_live"] = dict(plan["first_live"], request_sha256="changed")
    actual = tmp_path / "actual/live"
    actual.mkdir(parents=True)
    calls = []
    class DriftRunner(CorrectionRunner):
        def run_recorded(self, command, prompt, input_file_hashes):
            if blocked == "named_file" and len(self.logical) == plan["reused_before_first_live"]:
                from pathlib import Path
                named = next(name for name in input_file_hashes if name in prompt)
                Path(named).write_text("changed after recording capture")
            return super().run_recorded(command, prompt, input_file_hashes)
    def counted(command, **kwargs):
        calls.append(command[:])
        return launch(command, **kwargs)
    runner = DriftRunner(actual, prior, journal, records, links, boundary, launch=counted, approved_plan=plan)
    with pytest.raises(RecordingError, match="(correction plan|changed after recording capture)"):
        control.pipeline(actual, sources, runner)
    report = control.verify_records(actual, allow_incomplete=True)
    assert calls == [] and report["actual_runner_invocations"] == 0
    assert report["terminal_failures"][-1]["status"] == "runner_error"
    assert runner.logical[-1]["execution_kind"] == "blocked"


@pytest.mark.parametrize("drift", ["none", "between_runs", "after_capture"])
def test_first_live_binds_prompt_named_file_contents_across_roots(tmp_path, drift):
    prior, planned, actual = (tmp_path / name for name in ("prior", "planned", "actual"))
    for path in (prior, planned, actual):
        path.mkdir()
    old_file, new_file = planned / "source.md", actual / "source.md"
    old_unnamed, new_unnamed = planned / "unnamed.md", actual / "unnamed.md"
    old_file.write_text("approved content")
    new_file.write_text("changed content" if drift == "between_runs" else "approved content")
    old_unnamed.write_text("old unused input")
    new_unnamed.write_text("different unused input")
    planner = CorrectionRunner(planned, prior, [], [], [], 0, plan_only=True)
    old_prompt = f"Open {old_file}"
    with pytest.raises(LiveBoundary):
        planner.run_recorded(["claude", "-p", old_prompt], old_prompt,
                             {str(old_file): control.digest(old_file), str(old_unnamed): control.digest(old_unnamed)})
    plan = {"reused_before_first_live": 0, "first_live": planner.first_live}
    assert plan["first_live"]["named_input_hashes"] == {"<CONTROL>/source.md": control.digest(old_file)}
    calls = []
    def fake(command, **kwargs):
        calls.append(command[:])
        from types import SimpleNamespace
        return SimpleNamespace(pid=1, returncode=0, communicate=lambda: ("{}", ""))
    runner = CorrectionRunner(actual, prior, [], [], [], 0, launch=fake, approved_plan=plan)
    prompt = f"Open {new_file}"
    captured = {str(new_file): control.digest(new_file), str(new_unnamed): control.digest(new_unnamed)}
    if drift == "after_capture":
        new_file.write_text("changed after capture")
    if drift == "none":
        runner.run_recorded(["claude", "-p", prompt], prompt, captured)
        assert len(calls) == 1
    else:
        with pytest.raises(RecordingError, match="(correction plan|changed after recording capture)"):
            runner.run_recorded(["claude", "-p", prompt], prompt, captured)
        assert calls == []


def test_unchanged_control_reuses_every_response_without_launch(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    new, runner, calls = correct(tmp_path, *prior_state)
    control.pipeline(new, prior_state[0], runner)
    runner.source.finish()
    assert calls == []
    control.verify_records(new)
    journal = control.read_json(new / "runner-journal.json")
    boundary = prior_state[-1]
    assert [e["reuse_basis"] for e in journal] == [SOURCE_BASIS] * boundary + [DOWNSTREAM_BASIS] * (len(journal) - boundary)
    report = verify_correction(tmp_path / "new")
    assert (report["source_responses_reused"], report["downstream_responses_reused"], report["new_actual_launches"]) == (boundary, 4, 0)
    assert all(item["request_sha256"] == item["original_request_sha256"]
               for item in request_validity(new, prior_state[1]))


def test_changed_downstream_request_launches_and_later_identical_request_is_reused(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    change_digest_requests(monkeypatch)
    new, runner, calls = correct(tmp_path, *prior_state)
    control.pipeline(new, prior_state[0], runner)
    runner.source.finish()
    assert len(calls) == 2 and all(command[0] == "claude" for command in calls)
    control.verify_records(new)
    report = verify_correction(tmp_path / "new")
    assert (report["downstream_responses_reused"], report["new_actual_launches"]) == (2, 2)
    validity = {item["stage"]: item["execution_kind"] for item in request_validity(new, prior_state[1])}
    assert validity == {"analyze": "replayed", "checker": "replayed", "reconcile_scope": "replayed",
                        "digest": "live", "firm_page": "replayed"}
    # A tampered reused response no longer matches its original record.
    journal = control.read_json(new / "runner-journal.json")
    journal[-1]["stdout"] += " "
    atomic_json(new / "runner-journal.json", journal)
    with pytest.raises(RecordingError, match="reused response mismatch"):
        verify_correction(tmp_path / "new")


def test_verification_rejects_reuse_across_the_boundary(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    new, runner, _ = correct(tmp_path, *prior_state)
    control.pipeline(new, prior_state[0], runner)
    runner.source.finish()
    verify_correction(tmp_path / "new")
    journal = control.read_json(new / "runner-journal.json")
    journal[-1]["reuse_basis"] = SOURCE_BASIS  # a downstream reuse relabelled as source
    atomic_json(new / "runner-journal.json", journal)
    with pytest.raises(RecordingError, match="boundary"):
        verify_correction(tmp_path / "new")


def test_changed_prompt_named_input_goes_live_instead_of_reusing(tmp_path, monkeypatch):
    sources, prior, journal, records, links, boundary = make_prior(tmp_path, monkeypatch)
    digest_index = next(i for i, r in enumerate(records) if r["stage"] == "digest")
    named = next(n for n in records[digest_index]["input_file_hashes"] if n in records[digest_index]["full_prompt"])
    records = list(records)
    records[digest_index] = dict(records[digest_index],
                                 input_file_hashes={**records[digest_index]["input_file_hashes"], named: "0" * 64})
    new, runner, calls = correct(tmp_path, sources, prior, journal, records, links, boundary)
    control.pipeline(new, sources, runner)
    runner.source.finish()
    assert len(calls) == 1 and runner.logical[digest_index]["execution_kind"] == "live"


def test_live_launch_outside_downstream_stages_fails_validity(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    change_digest_requests(monkeypatch)
    new, runner, _ = correct(tmp_path, *prior_state)
    control.pipeline(new, prior_state[0], runner)
    runner.source.finish()
    index = control.read_json(new / "model-records/index.json")["attempts"]
    live_at = next(i for i, e in enumerate(runner.logical) if e["execution_kind"] == "live")
    path = new / "model-records" / index[live_at]["file"]
    record = control.read_json(path)
    atomic_json(path, dict(record, stage="analyze"))
    with pytest.raises(RecordingError, match="outside the downstream stages"):
        request_validity(new, prior_state[1])


def test_launch_cap_blocks_the_next_changed_request(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    change_digest_requests(monkeypatch)
    new, runner, calls = correct(tmp_path, *prior_state, limit=1)
    with pytest.raises(RecordingError, match="limit"):
        control.pipeline(new, prior_state[0], runner)
    assert len(calls) == 1
    assert runner.logical[-1]["execution_kind"] == "blocked"
    report = control.verify_records(new, allow_incomplete=True)
    assert report["actual_runner_invocations"] == 1 and report["terminal_failures"]


def test_changed_source_request_never_falls_through_to_live(tmp_path, monkeypatch):
    sources, prior, journal, records, links, boundary = make_prior(tmp_path, monkeypatch)
    (tmp_path / "first.md").write_text(QUOTE + " Changed.")
    new, runner, calls = correct(tmp_path, sources, prior, journal, records, links, boundary)
    with pytest.raises(RecordingError):
        control.pipeline(new, sources, runner)
    assert calls == [] and runner.live.entries == []
    report = control.verify_records(new, allow_incomplete=True)
    assert report["actual_runner_invocations"] == 0 and report["terminal_failures"]


def test_prompt_named_inputs_must_be_unchanged(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir(); new.mkdir()
    named, unnamed = new / "doc.md", new / "output.csv"
    named.write_text("document"); unnamed.write_text("changed rows")
    record = {"full_prompt": f"Open {old / 'doc.md'} and summarise.",
              "input_file_hashes": {str(old / "doc.md"): control.digest(named),
                                    str(old / "output.csv"): "0" * 64}}
    assert named_input_check(record, old, new) == ([str(old / "doc.md")], [str(old / "output.csv")])
    named.write_text("edited document")
    with pytest.raises(RecordingError, match="prompt-named model input changed"):
        named_input_check(record, old, new)


def _row(leaf, view, segments, *, firm="Firm", source="Doc", notes="", flag="none"):
    commentary = Commentary(tuple(Segment(source, locator, "Reason.", evidence) for locator, evidence in segments), notes)
    return {"Firm": firm, "Source": source, "Sub-Asset Class": leaf, "View": view, "review_flag": flag,
            **row_columns(commentary)}


def test_global_ig_qualification_needs_flag_note_and_named_field():
    finding = {"row": {"Firm": "Firm", "Source": "Doc", "Sub-Asset Class": "Global IG Credit", "View": "N"},
               "checker_verdict": {"asset_match": "unclear", "supports_view": "pass", "note": "aggregate sleeve"}}
    notes = "Retained evidence from 'Doc' p.4: checker asset_match=unclear (aggregate sleeve)."
    qualified = _row("Global IG Credit", "N", [("p.4", "IG dot")], notes=notes, flag="review")
    assert global_ig_qualified([qualified], finding)
    assert not global_ig_qualified([dict(qualified, review_flag="none")], finding)
    assert not global_ig_qualified([_row("Global IG Credit", "N", [("p.4", "IG dot")], flag="review")], finding)
    assert not global_ig_qualified([qualified, qualified], finding)


def test_ai_reviewed_difference_requires_both_scopes_to_survive():
    qualification = "Checker: unconfirmed (sector-only scope)."
    finding = {"row": {"Firm": "Firm", "Source": "Equity", "Sub-Asset Class": "AI", "View": "O",
                       "Verbatim Evidence": "AI plays over telecoms", "Reviewer Notes": qualification}}
    ai = _row("AI", "O", [("p.21", "AI plays over telecoms")], source="Equity", flag="review", notes=qualification)
    large_cap = _row("US Large Cap", "O", [("p.5", "AI-exposed large caps")], source="AAO")
    prior = [ai, large_cap]
    assert ai_scopes_preserved([ai, large_cap], prior, finding)
    unqualified = _row("AI", "O", [("p.21", "AI plays over telecoms")], source="Equity", flag="review")
    assert not ai_scopes_preserved([unqualified, large_cap], prior, finding)
    # The AAO scope passage must not disappear, and the qualified AI call keeps review.
    assert not ai_scopes_preserved([ai, _row("US Large Cap", "O", [("p.5", "other")], source="AAO")], prior, finding)
    assert not ai_scopes_preserved([dict(ai, review_flag="none"), large_cap], prior, finding)
    assert not ai_scopes_preserved([_row("AI", "N", [("p.21", "AI plays over telecoms")], source="Equity",
                                         flag="review"), large_cap], prior, finding)
