from copy import deepcopy

import pytest

from scripts import score_task28_qualifier_trial as scorer


def make_trial():
    documents = [f"doc-{i}" for i in range(1, 7)]
    return {
        "documents": documents,
        "anchors": [],
        "arms": {name: {"rows": [], "taxonomy_no_match": [], "qualifier_placements": [], "diagnostics": []}
                 for name in scorer.ARMS},
        "grades": {name: {} for name in ("rows", "taxonomy_no_match", "qualifier_placements")},
    }


def anchor(trial, anchor_id, source="doc-1", leaves=("Short duration",), evidence="main_text"):
    trial["anchors"].append({
        "anchor_id": anchor_id, "source_alias": source,
        "acceptable_leaves": list(leaves), "horizon": "this quarter",
        "material_limits": ["high grade only", "gradual purchases"],
        "evidence_type": evidence,
    })


def retained(horizon=True, limits=(True, True), scope=True, direction=True):
    return {"horizon": horizon, "limits": list(limits), "scope": scope, "direction": direction}


def row(trial, arms, row_id, anchors=None, *, source="doc-1", support=True, claim="short bonds",
        leaf="Short duration", flagged=False, conflict=False):
    trial["grades"]["rows"][row_id] = {
        "support": support, "claim_class": claim, "anchors": anchors or {},
    }
    for arm in arms:
        trial["arms"][arm]["rows"].append({
            "row_id": row_id, "source_alias": source, "asset_leaf": leaf,
            "flagged": flagged, "unresolved_conflict": conflict,
        })


def no_match(trial, arms, entry_id, anchors, source="doc-1"):
    trial["grades"]["taxonomy_no_match"][entry_id] = {"anchors": anchors}
    for arm in arms:
        trial["arms"][arm]["taxonomy_no_match"].append({"entry_id": entry_id, "source_alias": source})


def placement(trial, arms, placement_id, row_id, material=True, attached=True, action_error=False):
    trial["grades"]["qualifier_placements"][placement_id] = {
        "material": material, "correctly_attached": attached, "action_misstated": action_error,
    }
    for arm in arms:
        trial["arms"][arm]["qualifier_placements"].append({"placement_id": placement_id, "row_id": row_id})


def passing_trial():
    trial = make_trial()
    for i in range(1, 7):
        document, anchor_id = f"doc-{i}", f"A{i}"
        anchor(trial, anchor_id, source=document)
        row(trial, ("Q1", "Q2"), f"q-{i}", {anchor_id: retained()}, source=document)
        placement(trial, ("Q1", "Q2"), f"p-{i}", f"q-{i}")
        if i <= 2:
            row(trial, ("R1", "R2"), f"r-{i}", {anchor_id: retained()}, source=document)
    return trial


def test_all_gates_pass_and_both_repeat_pairs_are_scored():
    trial = passing_trial()
    original = deepcopy(trial)
    report = scorer.score_trial(trial)
    assert trial == original
    assert report["decision"] == "pass"
    assert report["leave_one_out"] == {}
    score = report["full_sample"]
    assert score["gates"] == dict.fromkeys(scorer.GATES, "pass")
    assert score["stable"]["R"]["complete_anchor_ids"] == ["A1", "A2"]
    assert score["stable_capture_gains"] == ["A3", "A4", "A5", "A6"]
    assert score["same_prompt_noise"]["R1/R2"]["matched_rows"] == 2
    assert score["same_prompt_noise"]["Q1/Q2"]["matched_rows"] == 6


def test_capture_requires_support_scope_direction_and_an_acceptable_leaf():
    trial = make_trial()
    anchor(trial, "fits", leaves=("Short duration", "Investment grade"))
    anchor(trial, "no-fit", leaves=(), evidence="designed_layout")
    row(trial, ["R1"], "unsupported", {"fits": retained()}, support=False)
    row(trial, ["R1"], "wrong scope", {"fits": retained(scope=False)})
    row(trial, ["R1"], "wrong direction", {"fits": retained(direction=False)})
    row(trial, ["R1"], "wrong leaf", {"fits": retained()}, leaf="Frontier equities")
    row(trial, ["R1"], "fit forced", {"no-fit": retained()})
    row(trial, ["Q1"], "acceptable alternate", {"fits": retained()}, leaf="Investment grade")
    no_match(trial, ["Q1"], "matched no fit", {"no-fit": retained(horizon=False)})
    no_match(trial, ["R1"], "false miss", {"fits": retained()})
    score = scorer.score_trial(trial)["full_sample"]["arms"]
    assert score["R1"]["captured_anchor_ids"] == []
    assert score["Q1"]["captured_anchor_ids"] == ["fits", "no-fit"]
    assert score["Q1"]["complete_anchor_ids"] == ["fits"]
    leaf_errors = score["R1"]["diagnostics"]["leaf_errors"]
    assert {item["kind"] for item in leaf_errors["main_text"]} == {"wrong_leaf", "no_match_for_fit_anchor"}
    assert [item["kind"] for item in leaf_errors["designed_layout"]] == ["leaf_assigned_to_no_fit"]


def test_no_union_across_witnesses_or_individual_limits():
    trial = make_trial()
    anchor(trial, "fits")
    anchor(trial, "no-fit", leaves=())
    row(trial, ["R1"], "owns first", {"fits": retained(limits=(True, False))})
    row(trial, ["R1"], "owns second", {"fits": retained(horizon=False, limits=(False, True))})
    no_match(trial, ["R1"], "first failure", {"no-fit": retained(limits=(True, False))})
    no_match(trial, ["R1"], "second failure", {"no-fit": retained(limits=(False, True))})
    no_match(trial, ["Q1"], "whole failure", {"no-fit": retained()})
    score = scorer.score_trial(trial)["full_sample"]["arms"]
    assert score["R1"]["captured_anchor_count"] == 2
    assert score["R1"]["complete_anchor_count"] == 0
    assert score["Q1"]["complete_anchor_ids"] == ["no-fit"]


def test_completeness_requires_both_q_runs_to_beat_both_r_runs():
    trial = passing_trial()
    for i in range(3, 7):
        row(trial, ["R1"], f"r1-extra-{i}", {f"A{i}": retained()}, source=f"doc-{i}")
    score = scorer.score_trial(trial)["full_sample"]
    assert len(score["stable"]["Q"]["complete_anchor_ids"]) - len(score["stable"]["R"]["complete_anchor_ids"]) == 4
    assert score["gates"]["completeness"] == "fail"
    assert score["r_repeat_complete_anchor_difference"] == 4
    assert score["decision"] == "inconclusive"


def test_stable_losses_must_be_strictly_less_than_gains_and_at_most_one():
    trial = passing_trial()
    for i in (7, 8):
        anchor(trial, f"A{i}", source=f"doc-{i - 4}")
        row(trial, ["R1", "R2"], f"r{i}", {f"A{i}": retained(horizon=False)}, source=f"doc-{i - 4}")
    score = scorer.score_trial(trial)["full_sample"]
    assert len(score["stable_capture_losses"]) == 2
    assert len(score["stable_capture_gains"]) == 4
    assert score["gates"]["stable_losses"] == "fail"
    for i in (3, 4, 5, 6):
        trial["grades"]["rows"][f"q-{i}"]["anchors"] = {}
    # Only A3 is stably gained and A8 is captured in a single Q repeat, so
    # A7 is the only stable loss. The tie must still fail.
    trial["grades"]["rows"]["q-3"]["anchors"] = {"A3": retained()}
    row(trial, ["Q1"], "Q1 A8", {"A8": retained()}, source="doc-4")
    score = scorer.score_trial(trial)["full_sample"]
    assert score["stable_capture_losses"] == ["A7"]
    assert score["stable_capture_gains"] == ["A3"]
    assert score["gates"]["stable_losses"] == "fail"


@pytest.mark.parametrize("gate", ("support", "unsupported_exposure", "review_work", "conflicts"))
def test_individual_count_gates(gate):
    trial = passing_trial()
    if gate == "support":
        for i in range(6):
            row(trial, ("R1", "R2"), f"extra-{i}")
    elif gate == "unsupported_exposure":
        row(trial, ("Q1",), "unsupported", support=False)
    elif gate == "review_work":
        row(trial, ("Q1", "Q2"), "flag", flagged=True)
    else:
        for i in range(2):
            row(trial, ("Q1", "Q2"), f"conflicting-{i}", conflict=True)
    score = scorer.score_trial(trial)["full_sample"]
    assert score["gates"] == {name: "fail" if name == gate else "pass" for name in scorer.GATES}
    assert score["decision"] == "fail"


def test_quality_counts_every_placement_and_rejects_any_action_error():
    trial = passing_trial()
    grade = trial["grades"]["qualifier_placements"]
    # Keep exactly ten final placements and let one attach to the wrong stance.
    for arm in ("Q1", "Q2"):
        trial["arms"][arm]["qualifier_placements"] = trial["arms"][arm]["qualifier_placements"][:4]
    del grade["p-5"]
    del grade["p-6"]
    placement(trial, ("Q1",), "p-5-only", "q-5", attached=False)
    placement(trial, ("Q2",), "p-6-only", "q-6")
    score = scorer.score_trial(trial)["full_sample"]
    assert score["pooled_q_qualifiers"]["material_and_correctly_attached"] == 9
    assert score["gates"]["qualifier_quality"] == "pass"
    grade["p-5-only"]["action_misstated"] = True
    assert scorer.score_trial(trial)["full_sample"]["gates"]["qualifier_quality"] == "fail"
    grade["p-5-only"]["action_misstated"] = False
    grade["p-6-only"]["material"] = False
    assert scorer.score_trial(trial)["full_sample"]["gates"]["qualifier_quality"] == "fail"


def test_gate_changing_uncertainty_takes_precedence_over_fixed_failure():
    trial = passing_trial()
    row(trial, ("Q1", "Q2"), "flag", flagged=True)
    trial["grades"]["qualifier_placements"]["p-1"]["action_misstated"] = {"alternatives": [True, False]}
    score = scorer.score_trial(trial)["full_sample"]
    assert score["gates"]["review_work"] == "fail"
    assert score["gates"]["qualifier_quality"] == "unresolved"
    assert score["gate_changing_unresolved_checks"] == ["qualifier_quality"]
    assert score["decision"] == "inconclusive"


def test_shared_uncertain_grades_and_irrelevant_disputes_do_not_change_the_gate():
    trial = passing_trial()
    row(trial, scorer.ARMS, "shared-unresolved", support=None, claim=None)
    trial["grades"]["rows"]["q-3"]["anchors"]["A3"]["horizon"] = None
    score = scorer.score_trial(trial)["full_sample"]
    assert score["gates"] == dict.fromkeys(scorer.GATES, "pass")
    assert score["decision"] == "pass"
    assert score["arms"]["Q1"]["unresolved_support_rows"] == 1
    assert score["same_prompt_noise"]["Q1/Q2"]["unresolved_claim_classes"] == [
        ["shared-unresolved"], ["shared-unresolved"],
    ]


def test_uncertain_completeness_is_material_if_both_q_repeats_depend_on_it():
    trial = passing_trial()
    for i in (3, 4):
        trial["grades"]["rows"][f"q-{i}"]["anchors"][f"A{i}"]["horizon"] = None
    score = scorer.score_trial(trial)["full_sample"]
    assert score["gate_changing_unresolved_checks"] == ["completeness"]
    assert score["decision"] == "inconclusive"


def test_identical_shared_anchor_disputes_cancel_between_repeats():
    trial = passing_trial()
    for i in range(36):
        anchor_id, alias = f"extra-{i}", f"doc-{i % 6 + 1}"
        anchor(trial, anchor_id, source=alias)
        row(trial, scorer.ARMS, f"row-{i}", {anchor_id: retained(horizon=None)}, source=alias)
    score = scorer.score_trial(trial)["full_sample"]
    assert score["r_repeat_exceeds_three"] is False
    assert score["decision"] == "pass"


def test_review_noise_preserves_exact_versions_then_pairs_blind_claims():
    trial = passing_trial()
    row(trial, ("R1", "R2"), "both", claim="shared claim")
    trial["arms"]["R2"]["rows"][-1]["flagged"] = True
    row(trial, ("R1",), "changed-version-1", claim="other claim", flagged=True)
    row(trial, ("R2",), "changed-version-2", claim="other claim")
    row(trial, ("R2",), "unique-row", claim="unique claim", flagged=True)
    noise = scorer.score_trial(trial)["full_sample"]["same_prompt_noise"]["R1/R2"]
    assert noise["matched_rows"] == 4
    assert noise["unmatched_rows"] == [0, 1]
    assert noise["captured_anchors_only"] == [0, 0]
    assert (noise["matched_flags_added"], noise["matched_flags_cleared"]) == (1, 1)
    assert noise["flags_on_unmatched_rows"] == [0, 1]


def test_sensitivity_rescores_all_metrics_and_leaves_primary_decision_unchanged():
    trial = passing_trial()
    for i in range(4):
        anchor(trial, f"D{i}")
        row(trial, ("Q1", "Q2"), f"dq{i}", {f"D{i}": retained()})
    for i in (3, 4):
        trial["grades"]["rows"][f"q-{i}"]["anchors"].clear()
    trial["arms"]["Q1"]["diagnostics"] = [
        {"kind": "later_part_attachment", "source_alias": "doc-1", "id": "attach", "placement_id": "p-1"},
        {"kind": "call_evidence_failure", "source_alias": "doc-1", "id": "failure",
         "cause": "stitched_markdown_table"},
        {"kind": "launch", "source_alias": "doc-1", "id": "launch-local", "stage": "extraction"},
        {"kind": "launch", "source_alias": None, "id": "launch-batch", "stage": "reconciliation"},
    ]
    report = scorer.score_trial(trial)
    assert report["decision"] == "pass"
    assert set(report["leave_one_out"]) == {"doc-1"}
    alternate = report["leave_one_out"]["doc-1"]
    assert alternate["agreed_anchor_count"] == 5
    assert alternate["decision"] == "fail"
    assert set(alternate["gates"]) == set(scorer.GATES)
    assert set(alternate["same_prompt_noise"]) == {"R1/R2", "Q1/Q2"}
    full = report["full_sample"]["arms"]["Q1"]["diagnostics"]
    filtered = alternate["arms"]["Q1"]["diagnostics"]
    assert full["later_part_material_correct_and_action_faithful_count"] == 1
    assert full["call_evidence_failures_by_cause"] == {"stitched_markdown_table": 1}
    assert filtered["later_part_attachment_count"] == 0
    assert filtered["call_evidence_failures_by_cause"] == {}
    assert full["launches_by_stage"] == {"extraction": 1, "reconciliation": 1}
    assert filtered["launches_by_stage"] == {"reconciliation": 1}


def test_exactly_35_percent_does_not_trigger_leave_one_out():
    trial = make_trial()
    for i in range(20):
        alias = "doc-1" if i < 7 else f"doc-{2 + i % 5}"
        anchor(trial, f"A{i}", source=alias)
    assert scorer.score_trial(trial)["leave_one_out"] == {}


def test_validates_exact_grade_coverage_and_rejects_cross_document_witnesses():
    trial = passing_trial()
    del trial["grades"]["qualifier_placements"]["p-1"]
    with pytest.raises(ValueError, match="missing or extra"):
        scorer.score_trial(trial)

    trial = passing_trial()
    trial["grades"]["rows"]["q-1"]["anchors"]["A2"] = retained()
    with pytest.raises(ValueError, match="crosses the witness source boundary"):
        scorer.score_trial(trial)
