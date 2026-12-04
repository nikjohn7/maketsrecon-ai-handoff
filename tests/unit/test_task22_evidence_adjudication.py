"""Synthetic tests for the Task 22 blind stages and paired decision gates."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import pytest

from scripts import adjudicate_task22_evidence as adjudication
from tests.unit.test_task22_evidence_launch import trial as synthetic_live_trial


SOURCE = "synthetic-source"
LOCATION = {"source_id": SOURCE, "kind": "markdown", "start": 1, "end": 12}
CLAIM = {"stance": "overweight", "scope": ["Japan equities"], "material_conditions": ["unhedged"],
         "material_qualifiers": [], "horizon": "year-end"}
DEFECT = {"assessment": "weak_or_irrelevant", "deficiency": "weak_support",
          "locations": [LOCATION], "explanation": "This passage describes a market observation."}
PASSAGE = {"assessment": "independent_support", "deficiency": "none", "locations": [LOCATION],
           "explanation": "Exact current stance and condition."}


def evidence(key, excerpt):
    return {"evidence_id": key, "source_id": SOURCE, "origin": "markdown", "evidence_kind": "prose",
            "spans": [excerpt], "interpretation": "Current stance or context.", "snapshot_span": [1, 12],
            "physical_pages": [], "region": "allocation"}


def task(key, items, *, basis="stated", taxonomy_leaf="Japan Equities"):
    return {"blind_id": key, "house": "fixture firm", "taxonomy_leaf": taxonomy_leaf, "view": "O", "basis": basis,
            "call_language": "explicit_stance", "retained_evidence": items}


def private_row(subject, *, reason=None, evidence_id=None):
    return {"id": f"result-{subject['blind_id']}", "version": "example-output-version", "task": subject["blind_id"],
            "source": SOURCE, "house": subject["house"], "leaf": subject["taxonomy_leaf"], "view": subject["view"],
            "review": "review" if reason else "none", "resolution": "resolved", "secondary": ["weak"],
            "reasons": ([{"code": reason, "severity": "review", "evidence_id": evidence_id, "scope": "passage"}]
                        if reason else [])}


def support(*ids, anchor=False, claim=None, verdict="supported"):
    return {"verdict": verdict, "supporting_evidence_ids": list(ids), "verified_source_locations": [LOCATION],
            "explanation": "Verified the retained source evidence.", "claim": deepcopy(CLAIM if claim is None else claim),
            "anchor_matches": {"protected": list(ids)} if anchor else {}}


def warrant(passages, *, genuine=False, unresolved=False):
    dimensions = dict.fromkeys(adjudication.WARRANT_QUESTIONS, "no_issue")
    if any(item["deficiency"] in {"weak_support", "provenance"} for item in passages.values()):
        dimensions["grounding"] = "evidence_deficiency"
    if unresolved:
        dimensions["scope"] = "unresolved"
    issues = []
    if genuine:
        dimensions["conflict"] = "genuine_issue"
        issues = [{"dimension": "conflict", "kind": "unresolved house conflict", "location": LOCATION,
                   "explanation": "The source states live opposing allocations."}]
    return {"dimensions": dimensions, "genuine_issues": issues, "passages": passages,
            "verified_source_locations": [LOCATION], "explanation": "Inspected original text and retained evidence."}


@pytest.fixture
def comparison(tmp_path):
    root = tmp_path.resolve()
    primary = evidence("primary", "Overweight unhedged Japan equities through year-end.")
    weak = evidence("weak", "Recent market movements were mixed.")
    old = task("old", [primary, weak])
    new = task("new", [primary], basis="inferred")
    rows = {"control": [private_row(old, reason="checker_unclear", evidence_id="weak")],
            "treatment": [private_row(new)]}
    anchors = {
        "protected": {"source_id": SOURCE, "priority": "high", "status": "supported", "leaf": "Japan Equities",
                      "view": "O", "scope": "Japan equities", "material_conditions": ["unhedged"],
                      "horizon": "year-end", "locators": [{"kind": "markdown", "start": 1, "end": 12}]},
        "missed": {"source_id": SOURCE, "priority": "standard", "status": "supported", "leaf": "Cash",
                   "view": "U", "scope": "cash", "material_conditions": [], "horizon": None,
                   "locators": [{"kind": "markdown", "start": 13, "end": 24}]},
    }
    snapshots = {SOURCE: b"x" * 60_001}
    sources = {SOURCE: {"firm": "Fixture firm", "title": "Fixture outlook", "snapshot_characters": 60_001,
                        "snapshot": str(root / "adjudication" / "sources" / f"{SOURCE}.txt"), "pages": {"2": {}}}}
    sealed = adjudication.Trial(root, {key: "a" * 64 for key in adjudication.PIN_NAMES}, "b" * 64, "c" * 64,
                                sources, snapshots, anchors, {"old": old, "new": new}, rows)
    labels = {"old": support("primary", anchor=True), "new": support("primary", anchor=True)}
    warrants = {"old": warrant({"primary": PASSAGE, "weak": DEFECT}), "new": warrant({"primary": PASSAGE})}
    return sealed, labels, warrants


def test_removed_weak_secondary_credit_and_paired_basis_change(comparison):
    trial, labels, warrants = comparison
    report = adjudication.score(trial, labels, warrants)
    assert report["decision"] == "pass"
    assert report["pairs"] == 1
    assert report["avoidability"] == {"cleared": 1, "added": 0, "net_gain": 1,
                                      "change_attributions": {"avoidable_cleared": 1}}
    assert report["counts"]["treatment"]["supported_long"] == 1
    assert report["anchors"]["both_missed"] == ["missed"]
    assert report["by_source"][SOURCE]["treatment_minus_control"]["flagged"] == -1


@pytest.mark.parametrize("kind", ["deleted", "weaker", "unmatched", "ambiguous"])
def test_deleted_weaker_or_ambiguous_claim_has_no_savings(comparison, kind):
    trial, labels, warrants = comparison
    if kind == "deleted":
        trial.rows["treatment"].clear()
    elif kind == "weaker":
        labels["new"]["claim"]["material_conditions"].clear()
        labels["new"]["anchor_matches"].clear()
    elif kind == "unmatched":
        trial.rows["treatment"][0]["leaf"] = "Cash"
    else:
        trial.rows["treatment"].append({**trial.rows["treatment"][0], "id": "duplicate-meaning"})
    report = adjudication.score(trial, labels, warrants)
    assert report["pairs"] == 0
    assert report["avoidability"]["cleared"] == 0
    assert report["decision"] != "pass"


@pytest.mark.parametrize("reason", ["checker_missing", "scope_needs_human", "low_confidence", "within_source_conflict"])
def test_no_credit_for_independent_operational_or_review_reason(comparison, reason):
    trial, labels, warrants = comparison
    trial.rows["control"][0]["reasons"].append({"code": reason, "evidence_id": "weak"})
    result = adjudication.score(trial, labels, warrants)
    assert result["decision"] == "fail"
    assert result["avoidability"]["cleared"] == 0


def test_still_present_genuine_warrant_lost_even_with_equivalent_claim(comparison):
    trial, labels, warrants = comparison
    warrants["old"] = warrant(warrants["old"]["passages"], genuine=True)
    warrants["new"] = warrant(warrants["new"]["passages"], genuine=True)
    report = adjudication.score(trial, labels, warrants)
    assert report["warrants"]["still_present_lost"]
    assert report["warrants"]["treatment_unflagged"]
    assert not report["gates_at_closed_judgments"]["lost_still_present_warrants"]
    assert report["avoidability"]["net_gain"] == 0


def test_repaired_conflict_and_unresolved_assessment_are_distinct(comparison):
    trial, labels, warrants = comparison
    warrants["old"] = warrant(warrants["old"]["passages"], genuine=True)
    report = adjudication.score(trial, labels, warrants)
    assert report["pair_cases"][0]["genuine_repaired"]
    assert report["avoidability"]["cleared"] == 0
    warrants["old"] = warrant(warrants["old"]["passages"], unresolved=True)
    report = adjudication.score(trial, labels, warrants)
    assert report["decision"] == "inconclusive"
    assert report["decision_sensitivity_bounds"]["avoidable_net_gain"] == [0, 1]


def add_genuine_comparison(comparison):
    trial, labels, warrants = comparison
    subject = task("genuine", [trial.tasks["new"]["retained_evidence"][0]], taxonomy_leaf="Global Bonds")
    trial.tasks["genuine"] = subject
    ground = {**CLAIM, "scope": ["global bonds"]}
    labels["genuine"] = support("primary", claim=ground)
    warrants["genuine"] = warrant({"primary": PASSAGE}, genuine=True)
    control = private_row(subject, reason="within_source_conflict", evidence_id="primary")
    trial.rows["control"].append(control)
    resolved = {**subject, "blind_id": "genuine-fixed"}
    trial.tasks["genuine-fixed"] = resolved
    trial.rows["treatment"].append(private_row(resolved))
    labels["genuine-fixed"] = support("primary", claim=ground)
    warrants["genuine-fixed"] = warrant({"primary": PASSAGE})
    return trial, labels, warrants


def test_repaired_genuine_warrant_does_not_fail_capture_when_other_savings_exist(comparison):
    trial, labels, warrants = add_genuine_comparison(comparison)
    report = adjudication.score(trial, labels, warrants)
    assert report["treatment_minus_control"]["genuine_warrants_captured"] == -1
    assert report["decision"] == "pass"
    assert report["avoidability"]["net_gain"] == 1


def test_distinct_warrants_at_different_source_ranges_remain_distinct(comparison):
    trial, labels, warrants = comparison
    warrants["old"] = warrant(warrants["old"]["passages"], genuine=True)
    warrants["new"] = warrant(warrants["new"]["passages"], genuine=True)
    warrants["new"]["genuine_issues"][0]["location"] = {**LOCATION, "start": 30, "end": 40}
    warrants["new"]["genuine_issues"][0]["kind"] = "conflicting sector position"
    report = adjudication.score(trial, labels, warrants)
    assert not report["warrants"]["still_present_lost"]
    assert report["warrants"]["new_warrants_unflagged"]
    assert report["pair_cases"][0]["genuine_repaired"]
    warrants["new"]["genuine_issues"][0]["location"] = {**LOCATION, "start": 6, "end": 18}
    warrants["new"]["genuine_issues"][0]["kind"] = warrants["old"]["genuine_issues"][0]["kind"]
    assert adjudication.score(trial, labels, warrants)["warrants"]["still_present_lost"]


@pytest.mark.parametrize("location", [
    {"source_id": SOURCE, "kind": "pdf", "page": 2, "detail": "Allocation chart"},
    {**LOCATION, "start": 30, "end": 40},
])
def test_relocated_genuine_warrant_makes_otherwise_passable_comparison_inconclusive(comparison, location):
    trial, labels, warrants = add_genuine_comparison(comparison)
    warrants["genuine-fixed"] = warrant({"primary": PASSAGE}, genuine=True)
    warrants["genuine-fixed"]["genuine_issues"][0]["location"] = location
    report = adjudication.score(trial, labels, warrants)
    case = next(item for item in report["pair_cases"] if item["control_result"] == "result-genuine")
    assert report["avoidability"]["net_gain"] == 1
    assert report["decision"] == "inconclusive"
    assert report["decision_sensitivity_bounds"]["lost_still_present_warrants"] == [0, 1]
    assert report["warrants"]["possible_still_present_losses"] == ["result-genuine"]
    assert case["genuine_correspondence_unresolved"]
    assert not case["genuine_repaired"] and not case["genuine_newly_warranted"]


def test_weak_primary_repair_is_eligible_for_an_equivalent_supported_claim(comparison):
    trial, labels, warrants = comparison
    old = trial.rows["control"][0]
    old["secondary"] = ["primary"]
    old["reasons"][0]["scope"] = "result"
    report = adjudication.score(trial, labels, warrants)
    assert report["decision"] == "pass"
    assert report["avoidability"]["cleared"] == 1


def test_semantic_equivalence_of_paraphrase_requires_a_closed_blind_match(comparison):
    trial, labels, warrants = comparison
    labels["new"]["claim"]["horizon"] = "through the end of the calendar year"
    key = ("new", "old")
    unresolved = adjudication.score(trial, labels, warrants, {key: "unresolved"})
    assert unresolved["decision"] == "inconclusive"
    assert unresolved["avoidability"]["cleared"] == 0
    assert unresolved["decision_sensitivity_bounds"]["avoidable_net_gain"] == [0, 1]
    assert adjudication.score(trial, labels, warrants, {key: "equivalent"})["decision"] == "pass"
    distinct = adjudication.score(trial, labels, warrants, {key: "distinct"})
    assert distinct["decision"] == "fail"
    assert distinct["decision_sensitivity_bounds"]["avoidable_net_gain"] == [0, 0]


def test_relocated_qualifier_or_lost_qualifier_is_decided_by_blind_matching(comparison):
    trial, labels, warrants = comparison
    moved = labels["new"]["claim"]["material_conditions"].pop()
    labels["new"]["claim"]["material_qualifiers"].append(moved)
    pair = ("new", "old")
    assert pair in adjudication.phase_match(trial, labels)[1]
    assert adjudication.score(trial, labels, warrants, {pair: "equivalent"})["decision"] == "pass"
    labels["new"]["claim"]["material_qualifiers"].clear()
    assert pair in adjudication.phase_match(trial, labels)[1]
    report = adjudication.score(trial, labels, warrants, {pair: "distinct"})
    assert report["decision"] == "fail" and report["avoidability"]["cleared"] == 0


def test_potential_scope_competitor_makes_exact_pair_ambiguous(comparison):
    trial, labels, warrants = comparison
    subject = task("paraphrase", trial.tasks["new"]["retained_evidence"])
    trial.tasks["paraphrase"] = subject
    trial.rows["treatment"].append(private_row(subject))
    labels["paraphrase"] = support("primary", claim={**CLAIM, "scope": ["Japanese listed shares"]})
    warrants["paraphrase"] = warrants["new"]
    assert adjudication.score(trial, labels, warrants)["pairs"] == 0
    assert adjudication.score(trial, labels, warrants, {("old", "paraphrase"): "distinct"})["pairs"] == 1


def test_exact_anchor_long_and_unflagged_unsupported_gates(comparison):
    trial, labels, warrants = comparison
    trial.sources[SOURCE]["snapshot_characters"] = 60_000
    report = adjudication.score(trial, labels, warrants)
    assert report["counts"]["treatment"]["supported_long"] == 0
    labels["new"] = support(verdict="unsupported")
    report = adjudication.score(trial, labels, warrants)
    assert report["anchors"]["lost_control_captured_high_priority"] == ["protected"]
    assert report["counts"]["treatment"]["unflagged_unsupported"] == 1
    assert not report["gates_at_closed_judgments"]["lost_priority_anchors"]
    assert not report["gates_at_closed_judgments"]["unflagged_unsupported"]


def test_avoidable_givebacks_offset_savings_symmetrically(comparison):
    trial, labels, warrants = comparison
    for arm, from_key in (("control", "new"), ("treatment", "old")):
        subject = deepcopy(trial.tasks[from_key])
        subject.update(blind_id=f"bond-{from_key}", taxonomy_leaf="Global Bonds")
        key = subject["blind_id"]
        trial.tasks[key] = subject
        row = private_row(subject, reason="checker_unclear", evidence_id="weak") if arm == "treatment" else private_row(subject)
        trial.rows[arm].append(row)
        labels[key] = support("primary", claim={**CLAIM, "scope": ["global bonds"]})
        warrants[key] = warrants[from_key]
    report = adjudication.score(trial, labels, warrants)
    assert report["avoidability"]["cleared"] == 1
    assert report["avoidability"]["added"] == 1
    assert report["avoidability"]["net_gain"] == 0
    assert report["decision"] == "fail"


def receipt(directory, key, packet, packet_sha, labels):
    path = directory / f"{key}.json"
    sha = adjudication.publish(path, {"reader": key, "blind_packet_sha256": packet_sha,
                                    "rubric_sha256": packet["rubric_sha256"], "judgments": labels})
    return path, sha


def test_locked_blind_stages_and_tampering(comparison):
    trial, labels, warrants = comparison
    a = adjudication.phase_a(trial)
    a_sha = adjudication.adjudicate(trial, "prepare-a")["packet_sha256"]
    assert adjudication.phase_path(trial, "A").stat().st_mode & 0o777 == 0o600
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="owner-only"):
        adjudication.adjudicate(trial, "prepare-b", phase_a_sha="a" * 64)
    assert not adjudication.phase_path(trial, "B").exists()
    first = receipt(trial.root, "first", a, a_sha, labels)
    differing = deepcopy(labels)
    differing["old"]["anchor_matches"].clear()
    second = receipt(trial.root, "second", a, a_sha, differing)
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="dispute resolution"):
        adjudication.adjudicate(trial, "close-a", first=first, second=second)
    disputed = adjudication.adjudicate(trial, "disputes-a", first=first, second=second)
    assert disputed["disputed_rows"] == 1
    dispute_packet = json.loads(adjudication.dispute_path(trial, "A").read_bytes())
    assert set(item["blind_id"] for item in dispute_packet["tasks"]) == {"old"}
    third = receipt(trial.root, "third", dispute_packet, disputed["dispute_packet_sha256"], {"old": labels["old"]})
    different_first = receipt(trial.root, "different-first", a, a_sha, labels)
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="hash differs"):
        adjudication.adjudicate(trial, "close-a", first=different_first, second=second, third=third)
    a_lock = adjudication.adjudicate(trial, "close-a", first=first, second=second, third=third)["lock_sha256"]
    b, row_ids, evidence_ids = adjudication.phase_b(trial)
    b_sha = adjudication.adjudicate(trial, "prepare-b", phase_a_sha=a_lock)["packet_sha256"]
    blind = adjudication.phase_path(trial, "B").read_text()
    assert set(row_ids) & set(row_ids.values()) == set()
    assert all(secret not in blind for secret in ("result-old", "result-new", "example-output-version", "checker_unclear",
                                                    "review_status", "secondary", "source_reference", "control", "treatment"))
    b_labels = {row_ids[key]: {**entry, "passages": {evidence_ids[key][eid]: label
                for eid, label in entry["passages"].items()}} for key, entry in warrants.items()}
    b_first = receipt(trial.root, "first-b", b, b_sha, b_labels)
    b_second = receipt(trial.root, "second-b", b, b_sha, b_labels)
    b_lock = adjudication.adjudicate(trial, "close-b", phase_a_sha=a_lock, first=b_first, second=b_second)["lock_sha256"]
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="locked phase"):
        adjudication.adjudicate(trial, "disputes-b", phase_a_sha=a_lock, first=b_first, second=b_second)
    assert not adjudication.dispute_path(trial, "B").exists()
    scored = adjudication.adjudicate(trial, "score", phase_a_sha=a_lock, phase_b_sha=b_lock)
    assert scored["decision"] == "pass"
    release = adjudication.coordinator(trial) / "phase-b-release.json"
    original_release = release.read_bytes()
    release.write_text("Rebound release")
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="hash differs"):
        adjudication.adjudicate(trial, "score", phase_a_sha=a_lock, phase_b_sha=b_lock)
    release.write_bytes(original_release)
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="hash differs"):
        adjudication.publish(adjudication.phase_path(trial, "A"), {"modified": True})
    archived = adjudication.coordinator(trial) / "phase-a-reader-1.json"
    archived.write_text("tampered exact reader receipt")
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="hash differs"):
        adjudication.adjudicate(trial, "score", phase_a_sha=a_lock, phase_b_sha=b_lock)


def test_source_receipt_cannot_cite_out_of_scope_page_or_foreign_evidence(comparison):
    trial, labels, _ = comparison
    tasks = {entry["blind_id"]: entry for entry in adjudication.phase_a(trial)["tasks"]}
    labels["new"]["verified_source_locations"] = [{"source_id": SOURCE, "kind": "pdf", "page": 3, "detail": "Chart"}]
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="frozen physical scope"):
        adjudication.verify_support(labels["new"], tasks["new"], trial.sources)
    labels["new"]["verified_source_locations"] = [LOCATION]
    labels["new"]["anchor_matches"]["protected"] = ["weak"]
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="retained evidence"):
        adjudication.verify_support(labels["new"], tasks["new"], trial.sources)


def test_claim_details_and_exact_source_checks_cannot_be_faked(comparison):
    trial, labels, warrants = comparison
    tasks = {entry["blind_id"]: entry for entry in adjudication.phase_a(trial)["tasks"]}
    label = deepcopy(labels["new"])
    label["claim"] = None
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="structured material claim"):
        adjudication.verify_support(label, tasks["new"], trial.sources)
    trial.sources["other"] = trial.sources[SOURCE]
    wrong = {**LOCATION, "source_id": "other"}
    label = deepcopy(labels["new"])
    label["verified_source_locations"] = [LOCATION, wrong]
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="retained source evidence"):
        adjudication.verify_support(label, tasks["new"], trial.sources)
    judgment = warrant(warrants["new"]["passages"], genuine=True)
    judgment["genuine_issues"][0]["location"] = wrong
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="outside this row"):
        adjudication.verify_warrant(judgment, tasks["new"], trial.sources)


def test_each_supporting_id_needs_its_own_overlapping_snapshot_location(comparison):
    trial, labels, _ = comparison
    old = trial.tasks["old"]
    next(item for item in old["retained_evidence"] if item["evidence_id"] == "weak")["snapshot_span"] = [20, 36]
    task = next(item for item in adjudication.phase_a(trial)["tasks"] if item["blind_id"] == "old")
    label = deepcopy(labels["old"])
    label["supporting_evidence_ids"].append("weak")
    label["verified_source_locations"].append({**LOCATION, "start": 36, "end": 45})
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="each supporting passage"):
        adjudication.verify_support(label, task, trial.sources)
    label["verified_source_locations"].append({**LOCATION, "start": 32, "end": 38})
    adjudication.verify_support(label, task, trial.sources)


def test_pdf_support_requires_matching_retained_page_within_screenshot_scope(comparison):
    trial, labels, _ = comparison
    item = trial.tasks["new"]["retained_evidence"][0]
    item.update(origin="pdf", snapshot_span=None, physical_pages=[2])
    trial.sources[SOURCE]["pages"]["4"] = {}
    task = next(item for item in adjudication.phase_a(trial)["tasks"] if item["blind_id"] == "new")
    label = labels["new"]
    wrong = {"source_id": SOURCE, "kind": "pdf", "page": 4, "detail": "Different chart"}
    label["verified_source_locations"].append(wrong)
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="eligible cited physical page"):
        adjudication.verify_support(label, task, trial.sources)
    label["verified_source_locations"].append({**wrong, "page": 2, "detail": "Allocation chart"})
    adjudication.verify_support(label, task, trial.sources)
    item["physical_pages"] = [3]
    task = next(item for item in adjudication.phase_a(trial)["tasks"] if item["blind_id"] == "new")
    label["verified_source_locations"] = [{**wrong, "page": 3}]
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="frozen physical scope"):
        adjudication.verify_support(label, task, trial.sources)


def test_no_span_normalized_support_is_verified_in_the_checked_current_window(comparison):
    trial, labels, _ = comparison
    rendered_quote = "The team’s\tunhedged position is overweight Japanese equities."
    beginning = "The initial paragraph describes global bonds only.\n"
    bridge = "\nThe intervening paragraph describes cash only.\n"
    rendered = f"{beginning}{rendered_quote}{bridge}{rendered_quote}\n"
    start, end = len(beginning), len(beginning) + len(rendered_quote)
    later = end + len(bridge)

    trial.tasks["new"]["retained_evidence"] = [{
        **trial.tasks["new"]["retained_evidence"][0], "snapshot_span": None,
        "spans": ["The team's unhedged position is overweight Japanese equities."],
    }]
    trial.sources[SOURCE]["snapshot_characters"] = len(rendered)
    trial.snapshots[SOURCE] = rendered.encode()
    trial.markdown_ranges["new"] = {"primary": {(start, end)}}
    packet = adjudication.phase_a(trial)
    assert "current_range" not in adjudication.encode(packet).decode()
    packet_sha = adjudication.adjudicate(trial, "prepare-a")["packet_sha256"]

    for read_range in ([0, start], [later, later + len(rendered_quote)]):
        proposed = deepcopy(labels)
        proposed["new"]["verified_source_locations"] = [{**LOCATION, "start": read_range[0], "end": read_range[1]}]
        first = receipt(trial.root, f"wrong-{read_range[0]}", packet, packet_sha, proposed)
        with pytest.raises(adjudication.launcher.prior.ComparisonError, match="matching Markdown quote window"):
            adjudication.read_judgments(trial, packet, packet_sha, first)

    labels["new"]["verified_source_locations"] = [{**LOCATION, "start": start, "end": end}]
    first = receipt(trial.root, "normalized-a-first", packet, packet_sha, labels)
    second = receipt(trial.root, "normalized-a-second", packet, packet_sha, labels)
    closed = adjudication.adjudicate(trial, "close-a", first=first, second=second)
    assert adjudication.verify_lock(trial, packet, packet_sha, closed["lock_sha256"])["new"]["verdict"] == "supported"


@pytest.mark.parametrize("kind", ["table", "visual"])
def test_no_span_text_artifact_support_checks_ordered_financial_tokens(comparison, kind):
    trial, labels, _ = comparison
    trial.tasks["new"]["retained_evidence"] = [{
        **trial.tasks["new"]["retained_evidence"][0], "snapshot_span": None, "evidence_kind": kind,
        "spans": ["Japan equities | +3 %", "Horizon | year-end"],
    }]
    reversed_text = "Horizon | year-end\nJapan equities | +3%"
    wrong_sign = "Japan equities | −3%\nHorizon | year-end"
    correct = "Japan equities | +3%\nHorizon | year-end"
    rendered = f"{reversed_text}\n{wrong_sign}\n{correct}"
    trial.sources[SOURCE]["snapshot_characters"] = len(rendered)
    trial.snapshots[SOURCE] = rendered.encode()
    task = next(item for item in adjudication.phase_a(trial)["tasks"] if item["blind_id"] == "new")
    label = labels["new"]
    for start, length in ((0, len(reversed_text)), (len(reversed_text) + 1, len(wrong_sign))):
        label["verified_source_locations"] = [{**LOCATION, "start": start, "end": start + length}]
        with pytest.raises(adjudication.launcher.prior.ComparisonError, match="matching Markdown quote window"):
            adjudication.verify_support(label, task, trial.sources, snapshots=trial.snapshots)
    label["verified_source_locations"] = [{**LOCATION, "start": len(rendered) - len(correct), "end": len(rendered)}]
    adjudication.verify_support(label, task, trial.sources, snapshots=trial.snapshots)


def test_match_packet_closes_before_phase_b_and_hides_roles(comparison):
    trial, labels, _ = comparison
    labels["new"]["claim"]["horizon"] = "through the end of the calendar year"
    a = adjudication.phase_a(trial)
    a_sha = adjudication.adjudicate(trial, "prepare-a")["packet_sha256"]
    first = receipt(trial.root, "a-first", a, a_sha, labels)
    second = receipt(trial.root, "a-second", a, a_sha, labels)
    a_lock = adjudication.adjudicate(trial, "close-a", first=first, second=second)["lock_sha256"]
    alternate = deepcopy(labels)
    alternate["new"]["anchor_matches"] = {}
    other = receipt(trial.root, "a-other", a, a_sha, alternate)
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="locked phase"):
        adjudication.adjudicate(trial, "disputes-a", first=first, second=other)
    assert not adjudication.dispute_path(trial, "A").exists()
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="equivalence must be locked"):
        adjudication.adjudicate(trial, "prepare-b", phase_a_sha=a_lock)
    m = adjudication.adjudicate(trial, "prepare-match", phase_a_sha=a_lock)
    path = adjudication.phase_path(trial, "M")
    assert m["tasks"] == 1
    payload = path.read_text()
    assert all(secret not in payload for secret in ("result-new", "result-old", "checker_unclear", "review_status",
                                                    "genuine_issues", "secondary", "control", "treatment"))
    packet = json.loads(payload)
    match = {packet["tasks"][0]["blind_id"]: {"verdict": "equivalent", "verified_source_locations": [LOCATION],
                                              "explanation": "Both horizons mean calendar year end."}}
    first = receipt(trial.root, "m-first", packet, m["packet_sha256"], match)
    second = receipt(trial.root, "m-second", packet, m["packet_sha256"], match)
    match_lock = adjudication.adjudicate(trial, "close-match", phase_a_sha=a_lock, first=first, second=second)["lock_sha256"]
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="locked phase"):
        adjudication.adjudicate(trial, "disputes-match", phase_a_sha=a_lock, first=first, second=second)
    assert adjudication.adjudicate(trial, "prepare-b", phase_a_sha=a_lock, match_sha=match_lock)["tasks"] == 2


def test_typed_runtime_frame_uses_both_arms_and_cryptographic_result_pins(synthetic_live_trial):
    root, plan, routing, launch, _, requests = synthetic_live_trial
    terminal = adjudication.launcher.live(*launch)
    outcome = terminal["outcome_sha256"]
    verified = adjudication.launcher.verify_completed(*launch, outcome)
    expected_sources = [plan["selected_sources"][0]["source_id"]]
    results = {}
    for arm in adjudication.frozen.ARMS:
        arm_root = Path(routing["root_by_arm"][arm])
        path = arm_root / "live" / adjudication.frozen.LAYOUT / "reconciled" / "results.json"
        data = adjudication.private_bytes(path, verified["arms"][arm]["results_sha256"])
        results[arm] = adjudication.launcher.mixed.rc.load_results(data.decode())
    tasks, mapped, ranges = adjudication.row_frames(results, expected_sources)
    assert len(tasks) == 1
    assert not ranges
    assert mapped["control"][0]["task"] == mapped["treatment"][0]["task"]
    result = results["control"]
    row = result.results[0]
    original = next(item for item in result.passages if item.passage_id == row.passage_ids[0])
    normalized = replace(original, locator=replace(original.locator, char_span=None), quote_match="normalized")
    results["control"] = replace(result, passages=tuple(normalized if item == original else item for item in result.passages))
    tasks, mapped, ranges = adjudication.row_frames(results, expected_sources)
    normalized_task = mapped["control"][0]["task"]
    normalized_evidence = tasks[normalized_task]["retained_evidence"][0]
    assert ranges[normalized_task][normalized_evidence["evidence_id"]] == {(0, len(original.spans[0]))}
    assert "current_range" not in normalized_evidence and "char_start" not in normalized_evidence
    repeated = replace(original, passage_id="distinct-occurrence", call_id="distinct-secondary-call")
    lineage = replace(row.lineage, contributing_call_ids=(*row.lineage.contributing_call_ids, repeated.call_id))
    altered = replace(row, passage_ids=(*row.passage_ids, repeated.passage_id), lineage=lineage)
    results["control"] = replace(result, results=(altered,), passages=(*result.passages, repeated))
    tasks, mapped, _ = adjudication.row_frames(results, expected_sources)
    assert len(tasks) == 2
    multi = tasks[mapped["control"][0]["task"]]["retained_evidence"]
    assert len(multi) == 2 and len({entry["evidence_id"] for entry in multi}) == 2
    assert mapped["control"][0]["secondary"][0] in {entry["evidence_id"] for entry in multi}
    assert {tuple(entry["spans"]) for entry in multi} == {tuple(original.spans)}
    assert not set(multi[0]) & {"passage_id", "call_id", "role", "secondary"}
    assert len(requests) == 6  # All model calls belong to the fake launcher fixture.
    pins = dict(zip(adjudication.PIN_NAMES, (*launch[1:], "0" * 64), strict=True))
    with pytest.raises(adjudication.launcher.prior.RecordingError):
        adjudication.load_trial(root, pins)
    assert not (root / "adjudication").exists() and len(requests) == 6


def test_terminal_verifier_receives_all_exact_approval_and_outcome_pins(comparison, monkeypatch):
    trial, _, _ = comparison
    pins = {key: str(index) * 64 for index, key in enumerate(adjudication.PIN_NAMES)}
    observed = []

    def rejected(root, *args):
        assert root == trial.root
        observed.extend(args)
        raise adjudication.launcher.prior.ComparisonError("provider receipt or outcome differs")

    monkeypatch.setattr(adjudication.launcher, "verify_completed", rejected)
    with pytest.raises(adjudication.launcher.prior.ComparisonError, match="provider receipt or outcome differs"):
        adjudication.load_trial(trial.root, pins)
    assert observed == list(pins.values())
    assert not trial.directory.exists()
