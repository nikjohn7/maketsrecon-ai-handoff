"""Check the Task 28 launch boundaries without contacting providers."""

from pathlib import Path
from types import SimpleNamespace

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
