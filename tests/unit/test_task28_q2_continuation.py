"""Task 28 continuation guards, with invented requests and no provider CLI."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from scripts import continue_task28_q2 as resume


def test_continuation_changes_only_q2_cumulative_launch_and_claude_limits():
    budget = {
        "combined_launch_limit": 240,
        "max_repairs_per_request": 2,
        "arms": {
            arm: {
                "launch_limit": 60,
                "attempts_by_provider": {"claude": 20, "codex": 52},
                "logical_requests": {"visual_verifier": 20},
                "attempts_by_stage": {"visual_verifier": 60},
            }
            for arm in ("R1", "R2", "Q1", "Q2")
        },
    }
    changed = resume.continuation_budget(budget)
    assert changed["arms"]["Q2"] == {
        **budget["arms"]["Q2"],
        "launch_limit": 80,
        "attempts_by_provider": {"claude": 40, "codex": 52},
    }
    assert budget["arms"]["Q2"] == budget["arms"]["Q1"]
    assert changed["arms"]["Q1"] == budget["arms"]["Q1"]
    assert changed["arms"]["R1"] == budget["arms"]["R1"]
    assert changed["arms"]["R2"] == budget["arms"]["R2"]
    assert changed["combined_launch_limit"] == 240
    assert changed["max_repairs_per_request"] == 2


@pytest.mark.parametrize(
    ("offline", "prompt", "result"),
    [
        (True, "audited request", resume.PrefixVerified),
        (False, "audited request", None),
        (False, "different request", resume.prior.ComparisonError),
    ],
)
def test_previously_blocked_request_is_verified_before_live_dispatch(tmp_path, monkeypatch, offline, prompt, result):
    outstanding = {
        "stage": "visual_verifier", "attempt": 1, "command": ["claude", "fixture"],
        "full_prompt": "audited request", "input_file_hashes": {},
    }
    config = {"cli_binary": "/private/tmp/unused"}
    journal = [{} for _ in range(resume.PREFIX_LAUNCHES)]
    dispatcher = resume.ContinuationDispatcher(
        tmp_path, config, Mock(), {}, journal, [outstanding] * (len(journal) + 1), offline=offline,
    )
    dispatcher.position = len(journal)
    dispatcher.entries = journal.copy()
    monkeypatch.setattr(dispatcher, "verify_journal", Mock())
    guarded = Mock(return_value="stock dispatcher")
    monkeypatch.setattr(resume.mixed.Dispatcher, "run_attempt", guarded)
    call = (
        resume.trial.LAYOUT, SimpleNamespace(stage="visual_verifier"), None, None, None, 17, 1,
        outstanding["command"], prompt, {},
    )
    if result:
        with pytest.raises(result):
            dispatcher.run_attempt(*call)
        guarded.assert_not_called()
    else:
        assert dispatcher.run_attempt(*call) == "stock dispatcher"
        guarded.assert_called_once_with(*call)
    assert dispatcher.blocked_verified is (prompt == outstanding["full_prompt"])
    assert dispatcher.entries == journal
