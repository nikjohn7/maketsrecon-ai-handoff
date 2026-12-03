from copy import deepcopy

import pytest

from scripts import score_task28_continuation as scorer
from scripts import score_task28_qualifier_trial as original
from test_task28_qualifier_score import anchor, passing_trial, placement, retained, row


def test_each_q_only_needs_one_more_complete_anchor_than_each_r():
    trial = passing_trial()
    for i in (4, 5, 6):
        trial["grades"]["rows"][f"q-{i}"]["anchors"][f"A{i}"]["horizon"] = False
    original_score = original.score_trial(trial)["full_sample"]
    report = scorer.score_trial(trial)["full_sample"]
    assert original_score["gates"]["completeness"] == "fail"
    assert report["gates"] == dict.fromkeys(scorer.DECIDING_GATES, "pass")
    assert report["stable"] == original_score["stable"]
    assert report["decision"] == "pass"


def test_failed_diagnostics_are_reported_without_vetoing_a_pass():
    trial = passing_trial()
    for i in (3, 4):
        alias, anchor_id = f"doc-{i}", f"r-only-{i}"
        anchor(trial, anchor_id, source=alias)
        row(trial, ("R1", "R2"), f"r-missing-{i}", {anchor_id: retained(horizon=False)}, source=alias)
    for i in range(6):
        row(trial, ("R1", "R2"), f"r-extra-{i}")
    for i in range(2):
        row(trial, ("Q1", "Q2"), f"q-review-{i}", flagged=True, conflict=True)
    report = scorer.score_trial(trial)["full_sample"]
    assert report["diagnostic_gates"] == dict.fromkeys(scorer.DIAGNOSTIC_GATES, "fail")
    assert report["decision"] == "pass"


def test_diagnostic_uncertainty_cannot_veto():
    trial = passing_trial()
    for i in range(5):
        row(trial, ("R1", "R2"), f"r-extra-{i}")
    row(trial, ("R1", "R2"), "flagged-dispute", flagged=True, support=None)
    report = scorer.score_trial(trial)["full_sample"]
    assert report["diagnostic_gates"]["support"] == "unresolved"
    assert report["gate_changing_unresolved_checks"] == []
    assert report["decision"] == "pass"


@pytest.mark.parametrize("horizon,expected", [(False, "fail"), (None, "unresolved"), (True, "pass")])
def test_tied_q_and_r_counts_fail_or_require_resolution(horizon, expected):
    trial = passing_trial()
    for i in (3, 4, 5, 6):
        trial["grades"]["rows"][f"q-{i}"]["anchors"][f"A{i}"]["horizon"] = False
    row(trial, ("Q1",), "q1-third", {"A3": retained()}, source="doc-3")
    row(trial, ("Q2",), "q2-third", {"A3": retained(horizon=horizon)}, source="doc-3")
    report = scorer.score_trial(trial)["full_sample"]
    assert report["gates"]["completeness"] == expected
    assert report["decision"] == ("inconclusive" if expected == "unresolved" else expected)


def test_completeness_uses_one_resolution_for_all_cross_repeat_comparisons():
    trial = passing_trial()
    for arm in ("R1", "R2", "Q1", "Q2"):
        for item in trial["arms"][arm]["rows"]:
            trial["grades"]["rows"][item["row_id"]]["anchors"].clear()
    for name in ("first", "second", "third"):
        anchor(trial, name)
    row(trial, ("R1", "R2"), "r-fixed", {"first": retained()})
    row(trial, ("Q1",), "q1-fixed", {"third": retained()})
    row(trial, ("Q2",), "q2-fixed", {"first": retained(), "second": retained()})
    row(trial, ("R1", "R2", "Q1"), "shared", {"first": retained(), "second": retained()}, support=None)
    # With the shared grade false, Q1 ties both R runs. With it true, Q2 ties them.
    report = scorer.score_trial(trial)["full_sample"]
    assert report["gate_changing_unresolved_checks"] == []
    assert report["gates"]["completeness"] == "fail"
    assert report["decision"] == "fail"


@pytest.mark.parametrize("last_horizon,expected", [(False, False), (True, True), (None, None)])
def test_r_repeat_veto_uses_the_original_strict_threshold(last_horizon, expected):
    trial = passing_trial()
    for i in (3, 4, 5, 6):
        row(trial, ("R1",), f"r1-only-{i}", {f"A{i}": retained(horizon=last_horizon if i == 6 else True)},
            source=f"doc-{i}")
    anchor(trial, "Q edge", source="doc-6")
    row(trial, ("Q1", "Q2"), "Q edge", {"Q edge": retained()}, source="doc-6")
    report = scorer.score_trial(trial)["full_sample"]
    assert report["r_repeat_exceeds_three"] is expected
    assert report["gates"]["completeness"] == "pass"
    assert report["decision"] == ("pass" if expected is False else "inconclusive")
    assert report["gate_changing_unresolved_checks"] == (["r_repeat_exceeds_three"] if expected is None else [])


@pytest.mark.parametrize("support, action, failed_gate", [
    (False, False, "unsupported_exposure"),
    (True, True, "qualifier_quality"),
    (None, False, "unsupported_exposure"),
    (True, None, "qualifier_quality"),
])
def test_unsupported_exposure_and_qualifier_quality_keep_their_decision_role(support, action, failed_gate):
    trial = passing_trial()
    row(trial, ("Q1",), "disputed", support=support)
    placement(trial, ("Q1",), "action", "disputed", action_error=action)
    report = scorer.score_trial(trial)["full_sample"]
    disputed = support is None or action is None
    assert report["gates"][failed_gate] == ("unresolved" if disputed else "fail")
    assert report["decision"] == ("inconclusive" if disputed else "fail")


def test_full_35_and_sensitivity_17_keep_original_tables_and_primary_decision():
    trial = passing_trial()
    for i in range(29):
        alias = "doc-1" if i < 17 else f"doc-{2 + i % 5}"
        anchor(trial, f"extra-{i}", source=alias)
        if i < 17:
            row(trial, ("Q1", "Q2"), f"q-extra-{i}", {f"extra-{i}": retained()}, source=alias)
    for i in (3, 4, 5, 6):
        trial["grades"]["rows"][f"q-{i}"]["anchors"][f"A{i}"]["horizon"] = False
    original_trial = deepcopy(trial)
    baseline = original.score_trial(trial)
    report = scorer.score_trial(trial)
    assert trial == original_trial
    assert report["full_sample"]["agreed_anchor_count"] == 35
    assert report["decision"] == "pass"
    assert set(report["leave_one_out"]) == {"doc-1"}
    assert report["leave_one_out"]["doc-1"]["agreed_anchor_count"] == 17
    assert report["leave_one_out"]["doc-1"]["decision"] == "fail"
    for amended, previous in (
        (report["full_sample"], baseline["full_sample"]),
        (report["leave_one_out"]["doc-1"], baseline["leave_one_out"]["doc-1"]),
    ):
        changes = {"gates", "decision", "reasons", "gate_changing_unresolved_checks"}
        for key in previous.keys() - changes:
            assert amended[key] == previous[key]
