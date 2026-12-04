"""Synthetic blind-protocol and decision-gate checks for Task 23."""

from copy import deepcopy
from dataclasses import replace
from itertools import combinations
import json

import pytest

from scripts import adjudicate_task23_review_savings as scorer
from tests.unit.test_task22_evidence_adjudication import (
    DEFECT, LOCATION, PASSAGE, SOURCE, comparison as task22_comparison, evidence, private_row, support, task, warrant,
)


@pytest.fixture
def comparison(task22_comparison):
    trial, verdicts, warrants = task22_comparison
    return replace(trial, anchors={"protected": trial.anchors["protected"]}), verdicts, warrants


def matches(trial, assessments=None):
    assessments = assessments or {}
    result = {}
    for pair in combinations(sorted(trial.tasks), 2):
        if any(trial.tasks[pair[0]][key] != trial.tasks[pair[1]][key]
               for key in ("house", "taxonomy_leaf", "view")):
            continue
        verdict, coverage = assessments.get(pair, ("equivalent", "retained"))
        result[pair] = {"verdict": verdict, "coverage": dict.fromkeys(pair, coverage)}
    return result


def add_row(comparison, arm, name, *, reason=None, assessment=None, verdict="supported", leaf="Japan Equities"):
    trial, support_labels, warrants = comparison
    subject = task(name, [evidence(name, f"Evidence fixture for {name}.")], taxonomy_leaf=leaf)
    trial.tasks[name] = subject
    trial.rows[arm].append(private_row(subject, reason=reason, evidence_id=name))
    support_labels[name] = support(*([name] if verdict == "supported" else []), verdict=verdict)
    warrants[name] = warrant({name: deepcopy(assessment or PASSAGE)})
    return trial.rows[arm][-1]


def evaluate(comparison, assessments=None):
    trial, verdicts, warrants = comparison
    return scorer.score(trial, verdicts, warrants, matches(trial, assessments))


def test_one_repaired_review_is_a_pass_and_counts_are_nested(comparison):
    report = evaluate(comparison)
    assert report["decision"] == "pass"
    assert report["avoidability"]["cleared"] == {"result-old": "repaired_evidence"}
    assert report["treatment_minus_control"]["supported"] == 0
    assert report["treatment_minus_control"]["supported_long"] == 0
    assert report["by_source"][SOURCE]["control"]["avoidability_repaired_evidence"] == 1


def test_verified_repetition_removal_clears_evidence_review(comparison):
    _, _, warrants = comparison
    warrants["old"]["passages"]["weak"] = {**DEFECT, "assessment": "repetition", "deficiency": "none"}
    warrants["old"]["dimensions"]["grounding"] = "no_issue"
    assert evaluate(comparison)["avoidability"]["cleared_count"] == 1


def test_surplus_weak_duplicate_counts_once_with_supported_opposite_survivor(comparison):
    trial, _, _ = comparison
    trial.rows["control"] = [{**trial.rows["treatment"][0], "id": "control-survivor"}]
    duplicate = add_row(comparison, "control", "duplicate", reason="checker_unclear", assessment=DEFECT,
                        verdict="unsupported")
    report = evaluate(comparison)
    assert report["decision"] == "pass"
    assert report["avoidability"]["cleared"] == {duplicate["id"]: "redundant_row"}
    assert report["treatment_minus_control"]["supported"] == 0
    assert report["paired_rows"] == 1


@pytest.mark.parametrize("problem", ["distinct sibling", "grounding missing", "genuine issue", "operational", "no surplus"])
def test_disappeared_row_does_not_earn_a_redundancy_credit_without_proof(comparison, problem):
    trial, _, warrants = comparison
    trial.rows["control"] = [{**trial.rows["treatment"][0], "id": "control-survivor"}]
    flagged = add_row(comparison, "control", "duplicate", reason="checker_unclear", assessment=DEFECT,
                      verdict="unsupported")
    assessment = {}
    if problem == "distinct sibling":
        assessment[("duplicate", "new")] = ("distinct", "missing")
    elif problem == "grounding missing":
        assessment[("duplicate", "new")] = ("equivalent", "missing")
    elif problem == "genuine issue":
        warrants["duplicate"] = warrant({"duplicate": DEFECT}, genuine=True)
    elif problem == "operational":
        flagged["reasons"][0]["code"] = "checker_missing"
    else:
        trial.rows["treatment"].append({**trial.rows["treatment"][0], "id": "second-treatment-copy"})
    report = evaluate(comparison, assessment)
    assert report["decision"] == "fail"
    assert report["avoidability"]["cleared_count"] == 0


def test_symmetric_new_duplicate_offsets_confirmed_prior_savings(comparison):
    trial, _, _ = comparison
    add_row(comparison, "control", "new-grounding-control", leaf="Cash")
    trial.rows["treatment"].append({**trial.rows["control"][-1], "id": "new-grounding-treatment"})
    duplicate = add_row(comparison, "treatment", "giveback", reason="checker_unclear", assessment=DEFECT,
                        verdict="unsupported", leaf="Cash")
    report = evaluate(comparison)
    assert report["decision"] == "fail"
    assert report["avoidability"]["cleared_count"] == report["avoidability"]["added_count"] == 1
    assert report["avoidability"]["added"] == {duplicate["id"]: "redundant_row"}


def test_one_repair_and_one_surplus_credit_never_reuse_a_review_row(comparison):
    trial, _, _ = comparison
    sibling = add_row(comparison, "control", "other-duplicate", reason="checker_unclear", assessment=DEFECT)
    report = evaluate(comparison)
    assert report["avoidability"]["cleared"] == {"result-old": "repaired_evidence", sibling["id"]: "redundant_row"}
    assert report["treatment_minus_control"]["supported"] == -1
    assert report["treatment_minus_control"]["supported_long"] == -1
    assert report["decision"] == "pass"
    add_row(comparison, "control", "third-supported", leaf="Cash")
    assert evaluate(comparison)["decision"] == "fail"


@pytest.mark.parametrize("prior", ["new", "lost_support", "lost_flag", "identical_preexisting", "paraphrased_preexisting"])
def test_material_unsupported_gate_distinguishes_new_from_preexisting(comparison, prior):
    trial, labels, _ = comparison
    bad = add_row(comparison, "treatment", "bad", verdict="unsupported", leaf="Cash")
    if prior == "identical_preexisting":
        trial.rows["control"].append({**bad, "id": "already-exposed"})
    elif prior != "new":
        add_row(comparison, "control", "previous", verdict="supported" if prior == "lost_support" else "unsupported",
                reason="checker_unclear" if prior == "lost_flag" else None, leaf="Cash")
    report = evaluate(comparison)
    if prior.endswith("preexisting"):
        assert report["decision"] == "pass"
        assert report["newly_unflagged_unsupported"] == []
    else:
        assert report["decision"] == "fail"
        assert [row["row"] for row in report["newly_unflagged_unsupported"]] == [bad["id"]]
    assert labels["bad"]["verdict"] == "unsupported"


def test_cannot_reuse_one_preexisting_unsupported_occurrence_twice(comparison):
    trial, _, _ = comparison
    before = add_row(comparison, "control", "bad", verdict="unsupported", leaf="Cash")
    trial.rows["treatment"].extend([{**before, "id": "same-1"}, {**before, "id": "same-2"}])
    report = evaluate(comparison)
    assert report["decision"] == "fail"
    assert len(report["newly_unflagged_unsupported"]) == 1


def test_ambiguity_counts_only_when_it_can_change_a_gate(comparison):
    trial, labels, _ = comparison
    uncertain = add_row(comparison, "control", "uncertain", verdict="unresolved", leaf="Cash")
    trial.rows["treatment"].append({**uncertain, "id": "uncertain-twin"})
    assert evaluate(comparison)["decision"] == "pass"
    trial.rows["treatment"].pop()
    trial.rows["control"].pop()
    labels["new"]["verdict"] = "unresolved"
    labels["new"]["supporting_evidence_ids"] = []
    labels["new"]["anchor_matches"] = {}
    report = evaluate(comparison)
    assert report["decision"] == "inconclusive"
    assert report["decision_sensitivity_bounds"]["lost_control_captured_critical"] == [0, 1]


def test_unresolved_critical_reference_only_counts_for_differential_capture(comparison):
    trial, verdicts, _ = comparison
    trial.anchors["protected"]["status"] = "unresolved"
    assert evaluate(comparison)["decision"] == "pass"
    verdicts["new"]["anchor_matches"] = {}
    report = evaluate(comparison)
    assert report["decision"] == "inconclusive"
    assert report["anchors"]["lost_control_captured_critical"] == []
    assert report["decision_sensitivity_bounds"]["lost_control_captured_critical"] == [0, 1]
    trial.anchors["protected"]["status"] = "supported"
    assert evaluate(comparison)["decision"] == "fail"


def test_total_flags_and_genuine_warrants_are_descriptive(comparison):
    _, _, warrants = comparison
    for leaf in ("Cash", "Gold"):
        add_row(comparison, "treatment", leaf, reason="within_source_conflict", verdict="unsupported", leaf=leaf)
        warrants[leaf] = warrant({leaf: PASSAGE}, genuine=True)
    report = evaluate(comparison)
    assert report["decision"] == "pass"
    assert report["treatment_minus_control"]["flagged"] == 1
    assert report["treatment_minus_control"]["unsupported"] == 2
    assert len(report["warrant_changes"]["treatment_unmatched_issues"]) == 2


def test_semantic_packet_includes_unsupported_equal_strings_and_remains_neutral(comparison):
    trial, verdicts, _ = comparison
    verdicts["old"] = support(verdict="unsupported")
    packet, ids = scorer.phase_match(trial, verdicts)
    assert len(ids) == 1
    versions = packet["tasks"][0]["versions"]
    assert versions[0]["claim"] == versions[1]["claim"]
    assert all(set(row) == {"version", "claim", "basis", "call_language", "retained_evidence"} for row in versions)
    assert not {row["version"] for row in versions} & {"old", "new", "control", "treatment"}
    assert not {item["evidence_id"] for row in versions for item in row["retained_evidence"]} & {"weak", "primary"}
    forbidden = ('"review"', '"flagged"', '"arm"', '"control"', '"treatment"', '"resolution"', '"reasons"', '"score"')
    for blind_packet in (scorer.phase_a(trial), packet, scorer.blind.phase_b(trial)[0]):
        assert not any(token in json.dumps(blind_packet) for token in forbidden)


def receipt(trial, stage, packet_sha, labels, name):
    path = trial.root / f"{stage}-{name}.json"
    value = {"blind_packet_sha256": packet_sha, "rubric_sha256": trial.rubric_sha256,
             "reader": name, "judgments": labels}
    digest = scorer.blind.publish(path, value)
    return str(path), digest


def test_three_blind_locks_and_directional_receipt_binding(comparison):
    trial, support_labels, warrants = comparison
    a = scorer.adjudicate(trial, "prepare-a")["packet_sha256"]
    with pytest.raises(scorer.launcher.prior.ComparisonError, match="exact locked Phase A"):
        scorer.adjudicate(trial, "prepare-match")
    readers = [receipt(trial, "a", a, support_labels, name) for name in ("one", "two")]
    lock_a = scorer.adjudicate(trial, "close-a", first=readers[0], second=readers[1])["lock_sha256"]
    m = scorer.adjudicate(trial, "prepare-match", phase_a_sha=lock_a)["packet_sha256"]
    packet, ids = scorer.phase_match(trial, support_labels)
    task_id, mapping = ids[("new", "old")]
    sites = {item["version"]: item for item in packet["tasks"][0]["versions"]}
    labels = {task_id: {"verdict": "equivalent", "verified_source_locations": [LOCATION], "explanation": "Same material claim.",
                        "coverage": {key: {"verdict": "retained", "verified_source_locations": [LOCATION],
                                          "other_supporting_evidence_ids": [scorer.blind.content_hash([other, "primary"])],
                                          "explanation": "Equivalent material support."}
                                     for key, other in (tuple(mapping.values()), tuple(reversed(mapping.values())))}}}
    bad = deepcopy(labels)
    focal = mapping["old"]
    bad[task_id]["coverage"][focal]["other_supporting_evidence_ids"] = [sites[focal]["retained_evidence"][0]["evidence_id"]]
    first = receipt(trial, "match", m, labels, "one")
    bad_receipt = receipt(trial, "match", m, bad, "bad")
    with pytest.raises(scorer.launcher.prior.ComparisonError, match="other equivalent version"):
        scorer.adjudicate(trial, "close-match", phase_a_sha=lock_a, first=first, second=bad_receipt)
    disagreement = deepcopy(labels)
    disagreement[task_id]["coverage"][focal].update(verdict="missing", other_supporting_evidence_ids=[])
    second = receipt(trial, "match", m, disagreement, "two")
    dispute = scorer.adjudicate(trial, "disputes-match", phase_a_sha=lock_a, first=first, second=second)
    assert dispute["disputed_rows"] == 1
    third = receipt(trial, "match", dispute["dispute_packet_sha256"], labels, "three")
    lock_m = scorer.adjudicate(trial, "close-match", phase_a_sha=lock_a, first=first, second=second, third=third)["lock_sha256"]
    b = scorer.adjudicate(trial, "prepare-b", phase_a_sha=lock_a, match_sha=lock_m)["packet_sha256"]
    _, row_ids, evidence_ids = scorer.blind.phase_b(trial)
    labels_b = {blind_id: {**warrants[key], "passages": {masked: warrants[key]["passages"][original]
                for original, masked in evidence_ids[key].items()}} for key, blind_id in row_ids.items()}
    readers = [receipt(trial, "b", b, labels_b, name) for name in ("one", "two")]
    lock_b = scorer.adjudicate(trial, "close-b", phase_a_sha=lock_a, match_sha=lock_m, first=readers[0],
                               second=readers[1])["lock_sha256"]
    score = scorer.adjudicate(trial, "score", phase_a_sha=lock_a, match_sha=lock_m, phase_b_sha=lock_b)
    assert score["decision"] == "pass"
    assert scorer.blind.private_bytes(trial.directory / "coordinator" / "score.json", score["score_sha256"])


def test_source_only_reference_is_verified_before_any_terminal_outputs(comparison, monkeypatch):
    trial, _, _ = comparison
    pins = {"scope": scorer.launcher.SCOPE_SHA, "scorer": scorer.launcher.digest(scorer.Path(scorer.__file__)),
            "reference": "a" * 64}
    monkeypatch.setattr(scorer.launcher, "verified_scope", lambda root: ({}, None, None))
    monkeypatch.setattr(scorer, "source_catalog", lambda root, scope: {})

    def unavailable(*args):
        raise scorer.launcher.prior.ComparisonError("critical reference is unavailable")

    monkeypatch.setattr(scorer, "load_reference", unavailable)
    monkeypatch.setattr(scorer.launcher, "verify_completed", lambda *args: pytest.fail("opened terminal outputs"))
    with pytest.raises(scorer.launcher.prior.ComparisonError, match="reference is unavailable"):
        scorer.load_trial(trial.root, pins)


def test_exact_unsupported_occurrence_that_sheds_flag_cannot_borrow_material_carryover(comparison):
    trial, _, _ = comparison
    bad = add_row(comparison, "control", "exact-bad", reason="checker_unclear", verdict="unsupported", leaf="Cash")
    add_row(comparison, "control", "different-bad", verdict="unsupported", leaf="Cash")
    stripped = {**bad, "id": "stripped", "review": "none", "reasons": []}
    trial.rows["treatment"].append(stripped)
    report = evaluate(comparison)
    assert [row["row"] for row in report["newly_unflagged_unsupported"]] == [stripped["id"]]
    assert report["decision"] == "fail"


def test_verified_shared_primary_aligns_repair_in_ambiguous_material_group(comparison):
    add_row(comparison, "control", "same-material-other-control")
    add_row(comparison, "treatment", "same-material-other-treatment")
    report = evaluate(comparison)
    assert report["paired_rows"] == 2
    assert report["avoidability"]["cleared"] == {"result-old": "repaired_evidence"}
    assert report["decision"] == "pass"


def test_phase_b_rejects_unrelated_passage_locator_but_allows_additional_context(comparison):
    trial, _, warrants = comparison
    packet, row_ids, evidence_ids = scorer.phase_b(trial)
    key = "old"
    row_packet = next(row for row in packet["tasks"] if row["blind_id"] == row_ids[key])
    valid = {**warrants[key], "passages": {masked: deepcopy(warrants[key]["passages"][original])
             for original, masked in evidence_ids[key].items()}}
    extra = {**LOCATION, "start": 999, "end": 1000}
    scoped = valid["passages"][evidence_ids[key]["weak"]]
    scoped["deficiency"] = "provenance"
    scoped["locations"] = [extra]
    with pytest.raises(scorer.launcher.prior.ComparisonError, match="warrant passage judgment must locate"):
        scorer.verify_warrant(trial, key, evidence_ids[key], valid, row_packet, trial.sources)
    scoped["locations"].append(LOCATION)
    scorer.verify_warrant(trial, key, evidence_ids[key], valid, row_packet, trial.sources)


def test_two_potential_redundant_flags_compete_for_one_surplus(comparison):
    trial, _, warrants = comparison
    trial.rows["control"], trial.rows["treatment"] = trial.rows["treatment"], trial.rows["control"]
    for name in ("might-save-first", "might-save-second"):
        add_row(comparison, "control", name, reason="checker_unclear", assessment=DEFECT,
                verdict="unsupported", leaf="Cash")
        warrants[name]["dimensions"]["scope"] = "unresolved"
    add_row(comparison, "treatment", "retained-coverage", leaf="Cash")
    report = evaluate(comparison)
    assert report["avoidability"]["added_count"] == 1
    assert len(report["avoidability"]["possibly_cleared"]) == 2
    assert report["decision_sensitivity_bounds"]["avoidable_net_gain"] == [-1, 0]
    assert report["decision"] == "fail"


def test_unchanged_unresolved_row_can_lose_the_only_verified_support(comparison):
    trial, _, _ = comparison
    add_row(comparison, "control", "old-supported", leaf="Cash")
    uncertain = add_row(comparison, "control", "same-uncertain", verdict="unresolved", leaf="Cash")
    trial.rows["treatment"].append({**uncertain, "id": "same-uncertain-treatment"})
    report = evaluate(comparison)
    assert report["decision_sensitivity_bounds"]["newly_unflagged_unsupported"] == [0, 1]
    assert report["decision"] == "inconclusive"


def test_no_joint_pass_when_saving_and_support_tolerance_require_opposite_resolutions(comparison):
    _, support_labels, _ = comparison
    support_labels["old"].update(verdict="unresolved", supporting_evidence_ids=[], anchor_matches={})
    add_row(comparison, "control", "lost-cash", leaf="Cash")
    add_row(comparison, "control", "lost-gold", leaf="Gold")
    report = evaluate(comparison)
    assert report["decision_sensitivity_bounds"]["avoidable_net_gain"] == [0, 1]
    assert report["decision_sensitivity_bounds"]["supported"] == [-2, -1]
    assert report["joint_pass_feasible"] is False
    assert report["decision"] == "fail"


def source_only_fixture(trial, *, omit_closed=False, omit_mapping=False, shared_context=False, repeated_within=False):
    root = trial.root
    directory = scorer.blind.private_directory(root / scorer.REFERENCE_SEAL.parent)
    expected = {"scope_sha256": scorer.launcher.SCOPE_SHA, "sources_csv_sha256": scorer.launcher.SOURCES_SHA,
                "outputs_observed": False}
    geometry = {"text_snapshot_sha256": "a" * 64, "selected_physical_pages": [2]}
    scope = {"selected_sources": [{"source_id": SOURCE, "archived_analyze_geometry": geometry}]}
    covered = {"snapshot_sha256": "a" * 64, "examined_pages": [2], "coverage_note": "Read exact synthetic source."}
    terms = {"leaf": "Japan Equities", "view": "O", "scope": "Unhedged", "horizon": None,
             "material_conditions": [], "locators": [LOCATION]}
    original = {**terms, "status": "supported", "priority": "high"}

    def publish(name, value):
        return {"file": name, "sha256": scorer.blind.publish(directory / name, {**expected, **value})}

    one = publish("reader-one.json", {"reader_id": "one", "sources": {SOURCE: {**covered, "anchors": [original]}}})
    two = publish("reader-two.json", {"reader_id": "two", "sources": {SOURCE: {**covered, "anchors": []}}})
    mappings = {} if omit_mapping else {"case": {"source_id": SOURCE, "source_claims": [{"reader_file": one["file"],
                                                                                         "anchor_index": 0}]}}
    if shared_context:
        mappings["second-case"] = deepcopy(mappings["case"])
    if repeated_within:
        mappings["case"]["source_claims"] *= 2
    packet = publish("disputes.json", {"cases": {key: {"source_id": SOURCE, "source_locators": [LOCATION]}
                                                   for key in mappings}})
    coordinator = publish("coordinator.json", {"readers": [{**one, "reader_id": "one"}, {**two, "reader_id": "two"}],
                                               "disputes": packet, "consensus": {}, "dispute_mappings": mappings})
    resolver = publish("resolver.json", {"reader_id": "three", "disputes_sha256": packet["sha256"], "decisions": {
        key: {"status": "supported" if key == "case" else "rejected", "anchors": [terms] if key == "case" else [],
              "locators": [LOCATION], "reason": "Checked source stance for the neutral case."}
        for key in mappings}})
    id_parts = ["task23-reference-resolver-anchor-v1", scorer.launcher.SCOPE_SHA, "case", 0]
    anchor_id = scorer.sha256(json.dumps(id_parts, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    anchor = {**original, "anchor_id": anchor_id, "lineage": [{"kind": "resolver", "id": "case", "anchor_index": 0}]}
    closed = publish("closed-reference.json", {"sources": {SOURCE: {**covered, "anchors": [] if omit_closed else [anchor]}}})
    seal = publish("seal.json", {"schema_version": 1, "readers": [one, two], "closed_reference": closed,
                                "coordinator": coordinator, "disputes": {"packet": packet, "resolver": resolver}})
    return scope, seal["sha256"], anchor_id


@pytest.mark.parametrize("condition", ["valid", "dropped from case map", "dropped from closure"])
def test_reference_seal_preserves_every_origin_and_exact_resolved_anchor(comparison, condition):
    trial, _, _ = comparison
    scope, digest, anchor_id = source_only_fixture(trial, omit_closed=condition == "dropped from closure",
                                                  omit_mapping=condition == "dropped from case map")
    if condition == "valid":
        assert set(scorer.load_reference(trial.root, scope, digest, trial.sources)) == {anchor_id}
    else:
        with pytest.raises(scorer.launcher.prior.ComparisonError, match="omits"):
            scorer.load_reference(trial.root, scope, digest, trial.sources)


@pytest.mark.parametrize("repeated_within", [False, True])
def test_source_only_manifest_allows_shared_context_across_distinct_cases_only(comparison, repeated_within):
    trial, _, _ = comparison
    scope, digest, anchor_id = source_only_fixture(trial, shared_context=True, repeated_within=repeated_within)
    if repeated_within:
        with pytest.raises(scorer.launcher.prior.ComparisonError, match="within its case"):
            scorer.load_reference(trial.root, scope, digest, trial.sources)
    else:
        assert set(scorer.load_reference(trial.root, scope, digest, trial.sources)) == {anchor_id}


@pytest.mark.parametrize("reverse", [False, True])
def test_alt_valid_grounding_identifies_only_repair_or_giveback_in_two_by_two_group(comparison, reverse):
    trial, _, _ = comparison
    trial.tasks["new"]["retained_evidence"] = [evidence("primary", "A different valid passage.")]
    add_row(comparison, "control", "operational-control", reason="checker_missing")
    add_row(comparison, "treatment", "operational-treatment", reason="checker_missing")
    if reverse:
        trial.rows["control"], trial.rows["treatment"] = trial.rows["treatment"], trial.rows["control"]
    report = evaluate(comparison)
    assert report["paired_rows"] == 2
    direction = "added" if reverse else "cleared"
    assert report["avoidability"][direction] == {"result-old": "repaired_evidence"}
    assert report["avoidability"]["net_gain"] == (-1 if reverse else 1)


def test_failed_search_requires_exact_candidate_scope_and_negative_warrant(comparison):
    trial, _, warrants = comparison
    trial.tasks["old"]["retained_evidence"][1]["snapshot_span"] = None
    trial.markdown_ranges["old"] = {"weak": {(10, 70)}}
    packet, row_ids, evidence_ids = scorer.phase_b(trial)
    row_packet = next(row for row in packet["tasks"] if row["blind_id"] == row_ids["old"])
    masked = evidence_ids["old"]["weak"]
    passage = next(item for item in row_packet["retained_evidence"] if item["evidence_id"] == masked)
    searched = {**LOCATION, "start": 10, "end": 70}
    assert passage["eligible_search_scopes"] == [searched]
    receipt = {**warrants["old"], "passages": {new: deepcopy(warrants["old"]["passages"][old])
               for old, new in evidence_ids["old"].items()}}
    old = receipt["passages"][masked]
    old.update(assessment="unresolved", deficiency="provenance", locations=[searched])
    with pytest.raises(scorer.launcher.prior.ComparisonError, match="must locate the retained"):
        scorer.verify_warrant(trial, "old", evidence_ids["old"], receipt, row_packet, trial.sources)
    old["failed_search"] = {"reason": "Checked every rendered line in the allowed range; no quote match.",
                            "scopes": [{**searched, "start": 11}]}
    with pytest.raises(scorer.launcher.prior.ComparisonError, match="exact eligible Markdown range"):
        scorer.verify_warrant(trial, "old", evidence_ids["old"], receipt, row_packet, trial.sources)
    old["failed_search"]["scopes"] = [searched]
    scorer.verify_warrant(trial, "old", evidence_ids["old"], receipt, row_packet, trial.sources)
    old["assessment"] = "independent_support"
    with pytest.raises(scorer.launcher.prior.ComparisonError, match="provenance or unresolved judgment"):
        scorer.verify_warrant(trial, "old", evidence_ids["old"], receipt, row_packet, trial.sources)


def test_paraphrased_unsupported_continuity_is_paired_before_generic_carryover(comparison):
    trial, _, _ = comparison
    add_row(comparison, "control", "grounded-but-flagged", reason="checker_unclear", verdict="unsupported", leaf="Cash")
    add_row(comparison, "control", "different-grounding", verdict="unsupported", leaf="Cash")
    stripped = add_row(comparison, "treatment", "paraphrased", verdict="unsupported", leaf="Cash")
    original = trial.tasks["grounded-but-flagged"]["retained_evidence"][0]
    trial.tasks["paraphrased"]["retained_evidence"] = [{**original, "evidence_id": "paraphrased",
                                                         "interpretation": "Different wording on the identical quote."}]
    report = evaluate(comparison)
    assert [row["row"] for row in report["newly_unflagged_unsupported"]] == [stripped["id"]]
    assert report["decision"] == "fail"


def test_ambiguous_grounding_continuity_cannot_pick_only_favorable_prior_review_status(comparison):
    trial, _, _ = comparison
    add_row(comparison, "control", "formerly-flagged", reason="checker_unclear", verdict="unsupported", leaf="Cash")
    add_row(comparison, "control", "formerly-clear", verdict="unsupported", leaf="Cash")
    add_row(comparison, "treatment", "paraphrased", verdict="unsupported", leaf="Cash")
    original = trial.tasks["formerly-flagged"]["retained_evidence"][0]
    for key in ("formerly-clear", "paraphrased"):
        trial.tasks[key]["retained_evidence"] = [{**original, "evidence_id": key, "interpretation": f"Reworded {key}."}]
    report = evaluate(comparison)
    assert report["decision_sensitivity_bounds"]["newly_unflagged_unsupported"] == [0, 1]
    assert report["decision"] == "inconclusive"


def test_closed_nontransitive_material_votes_remain_uncertain(comparison):
    add_row(comparison, "treatment", "bridge")
    report = evaluate(comparison, {("bridge", "old"): ("distinct", "missing")})
    assert report["contradictory_material_families"] == [["bridge", "new", "old"]]
    assert report["avoidability"]["net_gain"] == 0
    assert report["decision_sensitivity_bounds"]["avoidable_net_gain"] == [0, 1]
    assert report["decision"] == "inconclusive"


@pytest.mark.parametrize("material_match, loss_bounds, decision", [
    ("distinct", [1, 1], "fail"),
    ("unresolved", [0, 1], "inconclusive"),
])
def test_unresolved_support_cannot_restore_proven_materially_distinct_critical_anchor(
    comparison, material_match, loss_bounds, decision,
):
    trial, labels, _ = comparison
    add_row(comparison, "control", "usd-year-end", leaf="Cash")
    add_row(comparison, "treatment", "eur-five-years", leaf="Cash", verdict="unresolved")
    trial.anchors["cash-critical"] = {**trial.anchors["protected"], "leaf": "Cash", "scope": "USD-only cash",
                                      "horizon": "year-end", "material_conditions": ["USD-only"]}
    labels["usd-year-end"]["claim"].update(scope=["USD-only cash"], horizon="year-end", material_conditions=["USD-only"])
    labels["usd-year-end"]["anchor_matches"] = {"cash-critical": ["usd-year-end"]}
    labels["eur-five-years"]["claim"].update(scope=["EUR-only cash"], horizon="five years",
                                            material_conditions=["EUR-only"])
    report = evaluate(comparison, {("eur-five-years", "usd-year-end"): (material_match, "unresolved")})
    assert report["avoidability"]["net_gain"] == 1
    assert report["decision_sensitivity_bounds"]["lost_control_captured_critical"] == loss_bounds
    assert report["decision"] == decision
