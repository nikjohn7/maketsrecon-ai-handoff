"""Score the locked, blinded Task 28 judgments offline.

Join grade records to occurrences by blind ID. A null Boolean permits both
values; a field can also specify {"alternatives": [false, true]}. Omit an
anchor from a witness's grade when it has no candidate match. An empty
acceptable_leaves list denotes no fit in the locked taxonomy.

Qualifiers are graded per placement. Diagnostics are source-scoped events,
except batch-wide launches, which carry a null source alias.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
import json
from pathlib import Path

ARMS = ("R1", "R2", "Q1", "Q2")
REPEATS = (("R1", "R2"), ("Q1", "Q2"))
EVIDENCE_TYPES = ("main_text", "pdf_prose", "designed_layout")
EVENT_KINDS = (
    "call_evidence_failure", "conflict_marked_candidate", "multi_view_group",
    "later_part_attachment", "launch",
)
GATES = (
    "completeness", "stable_losses", "support", "unsupported_exposure",
    "review_work", "qualifier_quality", "conflicts",
)
WITNESSES = (("rows", "row_id"), ("taxonomy_no_match", "entry_id"))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def index(items, key, label):
    check(isinstance(items, list), f"{label} must be a list")
    indexed = {}
    for item in items:
        check(isinstance(item, dict) and is_text(item.get(key)), f"{label} needs a {key}")
        identity = item[key]
        check(identity not in indexed, f"duplicate {key} in {label}: {identity}")
        indexed[identity] = item
    return indexed


def boolean_grade(value):
    if isinstance(value, dict) and set(value) == {"alternatives"}:
        options = value["alternatives"]
        check(isinstance(options, list) and options and all(type(item) is bool for item in options),
              "alternatives must be a nonempty list of Boolean grades")
        return options[0] if len(set(options)) == 1 else None
    check(value is None or type(value) is bool, "grade must be Boolean or null")
    return value


def normalize_grades(grades, anchors, locations):
    check(set(grades) == set(locations), "unexpected grade collections")
    for collection, items in locations.items():
        check(set(grades[collection]) == set(items), f"missing or extra grades in {collection}")
        for item_id, alias in items.items():
            grade = grades[collection][item_id]
            if collection == "qualifier_placements":
                check(set(grade) == {"material", "correctly_attached", "action_misstated"},
                      "every placement needs materiality, attachment and action grades")
                for key in grade:
                    grade[key] = boolean_grade(grade[key])
                continue
            expected = {"support", "claim_class", "anchors"} if collection == "rows" else {"anchors"}
            check(set(grade) == expected, f"incomplete witness grade: {item_id}")
            if collection == "rows":
                grade["support"] = boolean_grade(grade["support"])
                check(grade["claim_class"] is None or is_text(grade["claim_class"]),
                      f"invalid claim class for {item_id}")
            check(isinstance(grade["anchors"], dict), f"invalid anchors for {item_id}")
            for anchor_id, elements in grade["anchors"].items():
                check(anchor_id in anchors and anchors[anchor_id]["source_alias"] == alias,
                      f"anchor {anchor_id} crosses the witness source boundary")
                anchor = anchors[anchor_id]
                expected = {"scope", "direction", "limits"}
                if anchor["horizon"] is not None:
                    expected.add("horizon")
                check(set(elements) == expected, f"seal elements differ for anchor {anchor_id}")
                check(isinstance(elements["limits"], list)
                      and len(elements["limits"]) == len(anchor["material_limits"]),
                      f"every separate material limit needs a grade for {anchor_id}")
                for key in expected - {"limits"}:
                    elements[key] = boolean_grade(elements[key])
                elements["limits"] = [boolean_grade(value) for value in elements["limits"]]


def validate(payload):
    documents = payload["documents"]
    check(isinstance(documents, list) and all(is_text(item) for item in documents)
          and documents and len(set(documents)) == len(documents), "invalid document IDs")
    anchors = index(payload["anchors"], "anchor_id", "anchors")
    check(anchors, "score requires at least one agreed anchor")
    for anchor in anchors.values():
        check(anchor["source_alias"] in documents, "anchor on an unsealed document")
        leaves = anchor["acceptable_leaves"]
        limits = anchor["material_limits"]
        check(isinstance(leaves, list) and all(is_text(leaf) for leaf in leaves)
              and len(set(leaves)) == len(leaves), "invalid acceptable leaves")
        check(isinstance(limits, list) and all(is_text(limit) for limit in limits), "invalid material limits")
        check(anchor["horizon"] is None or is_text(anchor["horizon"]), "invalid horizon")
        check(anchor["evidence_type"] in EVIDENCE_TYPES, "invalid sealed evidence type")
    check(set(payload["arms"]) == set(ARMS), "exactly R1, R2, Q1 and Q2 are required")
    locations = {"rows": {}, "taxonomy_no_match": {}, "qualifier_placements": {}}
    row_leaves, placement_rows = {}, {}
    for name in ARMS:
        arm = payload["arms"][name]
        rows = index(arm["rows"], "row_id", f"{name} rows")
        failures = index(arm["taxonomy_no_match"], "entry_id", f"{name} no-fit entries")
        placements = index(arm["qualifier_placements"], "placement_id", f"{name} qualifier placements")
        for row_id, row in rows.items():
            check(is_text(row["asset_leaf"]) and type(row["flagged"]) is bool
                  and type(row["unresolved_conflict"]) is bool, "invalid final row metadata")
            check(row_leaves.setdefault(row_id, row["asset_leaf"]) == row["asset_leaf"],
                  "a blind row ID has different assigned leaves")
            status = row.get("review_status", "review" if row["flagged"] else "none")
            check(status in {"none", "review", "strong_review"} and (status != "none") == row["flagged"],
                  "row review status disagrees with its flag")
            row["review_status"] = status
        for placement_id, placement in placements.items():
            row_id = placement["row_id"]
            check(row_id in rows and placement_rows.setdefault(placement_id, row_id) == row_id,
                  "a qualifier placement must target a fixed final row")
            placement["source_alias"] = rows[row_id]["source_alias"]
        for kind, items in (("rows", rows), ("taxonomy_no_match", failures),
                            ("qualifier_placements", placements)):
            for item_id, item in items.items():
                alias = item["source_alias"]
                check(alias in documents and locations[kind].setdefault(item_id, alias) == alias,
                      f"{kind} ID is associated with a different or unsealed source")
        diagnostics = arm["diagnostics"]
        check(isinstance(diagnostics, list), "diagnostics must be a list")
        seen = set()
        for event in diagnostics:
            kind, alias = event["kind"], event["source_alias"]
            check(kind in EVENT_KINDS and is_text(event["id"]), "invalid diagnostic event")
            check(alias in documents or (alias is None and kind == "launch"),
                  "diagnostic source is missing or unsealed")
            key = (alias, kind, event["id"])
            check(key not in seen, "duplicate diagnostic event")
            seen.add(key)
            if kind in {"call_evidence_failure", "launch"}:
                dimension = "cause" if kind == "call_evidence_failure" else "stage"
                check(is_text(event[dimension]), f"{kind} must supply a {dimension}")
            if kind == "later_part_attachment":
                placement = placements.get(event["placement_id"])
                check(placement is not None and placement["source_alias"] == alias,
                      "later-part attachment must refer to a same-source final placement")
    normalize_grades(payload["grades"], anchors, locations)
    return anchors


@dataclass
class AnchorBounds:
    captured: set[str]
    possibly_captured: set[str]
    complete: set[str]
    possibly_complete: set[str]


def witness_grades(arm, anchors, grades):
    for collection, id_key in WITNESSES:
        for item in arm[collection]:
            grade = grades[collection][item[id_key]]
            for anchor_id, elements in grade["anchors"].items():
                yield collection, item, grade, anchor_id, anchors[anchor_id]["acceptable_leaves"], elements


def leaf_matches(collection, item, leaves):
    return item["asset_leaf"] in leaves if collection == "rows" else not leaves


def anchor_bounds(arm, anchors, grades):
    bounds = AnchorBounds(set(), set(), set(), set())
    for collection, item, grade, anchor_id, leaves, elements in witness_grades(arm, anchors, grades):
        if not leaf_matches(collection, item, leaves):
            continue
        captured = (grade.get("support", True), elements["scope"], elements["direction"])
        complete = (*captured, elements.get("horizon", True), *elements["limits"])
        for values, certain, possible in (
            (captured, bounds.captured, bounds.possibly_captured),
            (complete, bounds.complete, bounds.possibly_complete),
        ):
            if all(value is True for value in values):
                certain.add(anchor_id)
            if all(value is not False for value in values):
                possible.add(anchor_id)
    return bounds


def support_bounds(arm, grades, wanted, unflagged_only=False):
    selected = [grades[row["row_id"]]["support"] for row in arm["rows"]
                if not unflagged_only or not row["flagged"]]
    return sum(value is wanted for value in selected), sum(value in (wanted, None) for value in selected)


def placement_bounds(placements, grades):
    judgments = [grades[item["placement_id"]] for item in placements]
    correct = [(grade["material"], grade["correctly_attached"]) for grade in judgments]
    actions = [grade["action_misstated"] for grade in judgments]
    return (
        (sum(all(value is True for value in pair) for pair in correct),
         sum(all(value is not False for value in pair) for pair in correct)),
        (sum(value is True for value in actions), sum(value is not False for value in actions)),
    )


def conjunction(conditions):
    conditions = list(conditions)
    return all(lower for lower, _ in conditions), all(upper for _, upper in conditions)


def stable_sets(bounds, certain, possible):
    return (getattr(bounds[0], certain) & getattr(bounds[1], certain),
            getattr(bounds[0], possible) & getattr(bounds[1], possible))


def exclusive_stable(captured, other):
    certain, possible = stable_sets(captured, "captured", "possibly_captured")
    return (certain - (other[0].possibly_captured | other[1].possibly_captured),
            possible - (other[0].captured | other[1].captured))


def support_gate(name, arms, grades):
    # Sum occurrences of a shared grade algebraically before bounding uncertainty.
    supported = name == "support"
    weights = Counter()
    for name, arm in arms.items():
        sign = 1 if name.startswith("Q") == supported else -1
        for row in arm["rows"]:
            if supported or not row["flagged"]:
                weights[row["row_id"]] += sign
    lower = upper = 0
    for row_id, weight in weights.items():
        value = grades[row_id]["support"]
        if value is supported:
            lower += weight
            upper += weight
        elif value is None:
            lower += min(0, weight)
            upper += max(0, weight)
    minimum = -2 if supported else 0
    return lower >= minimum, upper >= minimum


def anchor_terms(arm, anchors, grades, complete):
    """Positive Boolean expressions keyed by anchor.

    Each term identifies the disputed fields that must all be true for one
    witness. A witness made impossible by a false grade contributes no term.
    An empty term is a fully confirmed witness.
    """
    terms = defaultdict(set)
    for collection, item, grade, anchor_id, leaves, elements in witness_grades(arm, anchors, grades):
        if not leaf_matches(collection, item, leaves):
            continue
        fields = witness_fields(collection, grade, elements, complete)
        if any(mapping[key] is False for mapping, key in fields):
            continue
        terms[anchor_id].add(frozenset((id(mapping), key) for mapping, key in fields if mapping[key] is None))
    return terms


def witness_fields(collection, grade, elements, complete):
    fields = [(elements, "scope"), (elements, "direction")]
    if collection == "rows":
        fields.append((grade, "support"))
    if complete:
        if "horizon" in elements:
            fields.append((elements, "horizon"))
        fields.extend((elements["limits"], i) for i in range(len(elements["limits"])))
    return fields


def possible_without(positive, negative):
    # Setting only the fields in one positive term to True is sufficient
    # whenever it contains no full term of the negative expression.
    return any(not any(blocker <= term for blocker in negative) for term in positive)


def stable_terms(pair, anchors):
    a, b = pair
    return {key: {x | y for x in a[key] for y in b[key]} for key in anchors}


def terms_difference(left, right, anchors):
    lower = upper = 0
    for key in anchors:
        a, b = left[key], right[key]
        if frozenset() in a and not b:
            lower += 1
        elif possible_without(b, a):
            lower -= 1
        if frozenset() in b and not a:
            upper -= 1
        elif possible_without(a, b):
            upper += 1
    return lower, upper


def exclusive_term_bounds(pair, opposing, anchors):
    stable = stable_terms(pair, anchors)
    definite = possible = 0
    for key in anchors:
        blocker = opposing[0][key] | opposing[1][key]
        definite += frozenset() in stable[key] and not blocker
        possible += possible_without(stable[key], blocker)
    return definite, possible


def threshold(bounds, minimum):
    return tuple(value >= minimum for value in bounds)


def gate_bounds(name, arms, anchors, grades):
    """Return definite and possible truth; partial anchor bounds may overlap."""
    r, q = (tuple(arms[arm] for arm in pair) for pair in REPEATS)
    if name in {"completeness", "stable_losses", "r_repeat_exceeds_three"}:
        complete = name != "stable_losses"
        rt, qt = (tuple(anchor_terms(arm, anchors, grades, complete) for arm in pair) for pair in (r, q))
        if name == "stable_losses":
            loss, gain = (exclusive_term_bounds(left, right, anchors) for left, right in ((rt, qt), (qt, rt)))
            return conjunction(((loss[1] <= 1, loss[0] <= 1),
                                threshold((gain[0] - loss[1], gain[1] - loss[0]), 1)))
        if name == "r_repeat_exceeds_three":
            lower, upper = terms_difference(*rt, anchors)
            return lower >= 4 or upper <= -4, lower <= -4 or upper >= 4
        stable_r, stable_q = (stable_terms(pair, anchors) for pair in (rt, qt))
        comparisons = [threshold(terms_difference(qt_run, rt_run, anchors), 1)
                       for qt_run in qt for rt_run in rt]
        return conjunction([*comparisons, threshold(terms_difference(stable_q, stable_r, anchors), 3)])
    if name in {"support", "unsupported_exposure"}:
        return support_gate(name, arms, grades["rows"])
    if name == "qualifier_quality":
        placements = [placement for arm in q for placement in arm["qualifier_placements"]]
        correct, actions = placement_bounds(placements, grades["qualifier_placements"])
        denominator = len(placements)
        return conjunction((
            (denominator > 0, denominator > 0),
            (10 * correct[0] >= 9 * denominator, 10 * correct[1] >= 9 * denominator),
            (actions[1] == 0, actions[0] == 0),
        ))
    if name == "review_work":
        (r1, r2), (q1, q2) = ([sum(row["flagged"] for row in run["rows"]) for run in pair]
                              for pair in (r, q))
        passed = abs(q1 + q2 - r1 - r2) <= 2 * max(abs(r1 - r2), abs(q1 - q2))
    else:
        assert name == "conflicts"
        rc, qc = (sum(row["unresolved_conflict"] for run in pair for row in run["rows"]) for pair in (r, q))
        passed = qc <= rc + 2
    return passed, passed


def disputed_anchor_fields(name, arms, anchors, grades):
    """Branch only on grades in a viable witness for this check."""
    seen = set()
    names = REPEATS[0] if name == "r_repeat_exceeds_three" else ARMS
    for arm_name in names:
        for collection, item, grade, _, leaves, elements in witness_grades(arms[arm_name], anchors, grades):
            if not leaf_matches(collection, item, leaves):
                continue
            fields = witness_fields(collection, grade, elements, name != "stable_losses")
            if any(mapping[key] is False for mapping, key in fields):
                continue
            for mapping, key in fields:
                identity = (id(mapping), key)
                if mapping[key] is None and identity not in seen:
                    seen.add(identity)
                    yield mapping, key


def verdict(name, arms, anchors, grades):
    """Return the invariant result, or unresolved when plausible grades change it."""
    definite, possible = gate_bounds(name, arms, anchors, grades)
    if definite == possible:
        return "pass" if definite else "fail"
    if name in {"support", "unsupported_exposure", "qualifier_quality"}:
        return "unresolved"  # their endpoints are both attainable

    ungraded = list(disputed_anchor_fields(name, arms, anchors, grades))
    outcomes = set()

    def visit(position):
        lower, upper = gate_bounds(name, arms, anchors, grades)
        if lower == upper:
            outcomes.add(lower)
            return
        assert position < len(ungraded), f"unresolved result after visiting all {name} grades"
        mapping, key = ungraded[position]
        try:
            for value in (False, True):
                mapping[key] = value
                visit(position + 1)
                if len(outcomes) == 2:
                    return
        finally:
            mapping[key] = None

    visit(0)
    if len(outcomes) > 1:
        return "unresolved"
    return "pass" if True in outcomes else "fail"


def repeat_noise(left, right, grades, anchor_results):
    """Task 24 table, preserving exact versions first inside blind claim classes."""
    groups = defaultdict(lambda: ([], []))
    unmatched = ([], [])
    for side, arm in enumerate((left, right)):
        for row in arm["rows"]:
            claim = grades[row["row_id"]]["claim_class"]
            if claim is None:
                unmatched[side].append(row)
            else:
                groups[row["source_alias"], claim][side].append(row)

    pairs, ambiguous_pairs = [], []
    for (alias, claim), group in sorted(groups.items()):
        a, b = ({row["row_id"]: row for row in rows} for rows in group)
        for row_id in sorted(a.keys() & b.keys()):
            pairs.append((a.pop(row_id), b.pop(row_id)))
        shared = min(len(a), len(b))
        if shared and max(len(a), len(b)) > 1:
            ambiguous_pairs.append({"source_alias": alias, "claim_class": claim,
                                    "left": len(a), "right": len(b)})
        pairs.extend(zip(a.values(), b.values()))
        for by_id, leftover in zip((a, b), unmatched, strict=True):
            leftover.extend(list(by_id.values())[shared:])

    changes = Counter((a["review_status"], b["review_status"]) for a, b in pairs)
    statuses = ("none", "review", "strong_review")
    a, b = anchor_results
    only_left = a.captured - b.possibly_captured
    only_right = b.captured - a.possibly_captured
    return {
        "matched_rows": len(pairs),
        "unmatched_rows": [len(rows) for rows in unmatched],
        "captured_anchors_only": [len(only_left), len(only_right)],
        "captured_anchor_ids_only": [sorted(only_left), sorted(only_right)],
        "possibly_captured_anchor_ids_only": [
            sorted(a.possibly_captured - b.captured), sorted(b.possibly_captured - a.captured),
        ],
        "matched_flags_added": sum(not a["flagged"] and b["flagged"] for a, b in pairs),
        "matched_flags_cleared": sum(a["flagged"] and not b["flagged"] for a, b in pairs),
        "flags_on_unmatched_rows": [sum(row["flagged"] for row in rows) for rows in unmatched],
        "matched_review_status_transitions": {a: {b: changes[a, b] for b in statuses} for a in statuses},
        "ambiguous_pairings": ambiguous_pairs,
        "matched_row_ids": [[a["row_id"], b["row_id"]] for a, b in pairs],
        "unmatched_row_ids": [[row["row_id"] for row in rows] for rows in unmatched],
        "unresolved_claim_classes": [
            [row["row_id"] for row in rows if grades[row["row_id"]]["claim_class"] is None]
            for rows in unmatched
        ],
    }


def qualifier_metrics(placements, grades):
    correct, actions = placement_bounds(placements, grades)
    denominator = len(placements)
    return {
        "validated_final_placements": denominator,
        "material": sum(grades[item["placement_id"]]["material"] is True for item in placements),
        "correctly_attached": sum(
            grades[item["placement_id"]]["correctly_attached"] is True for item in placements),
        "material_and_correctly_attached": correct[0],
        "possibly_material_and_correctly_attached": correct[1],
        "material_and_correctly_attached_fraction": correct[0] / denominator if denominator else None,
        "action_misstatements": actions[0],
        "possible_action_misstatements": actions[1],
        "unresolved_placement_ids": [
            item["placement_id"] for item in placements if None in grades[item["placement_id"]].values()
        ],
    }


def combine_boolean_grades(values):
    if any(value is False for value in values):
        return False
    if any(value is None for value in values):
        return None
    return True


def diagnostics(arm, anchors, grades):
    events = {kind: [] for kind in EVENT_KINDS}
    for event in arm["diagnostics"]:
        events[event["kind"]].append(event)
    leaf_errors = {kind: [] for kind in EVIDENCE_TYPES}
    possible_leaf_errors = {kind: [] for kind in EVIDENCE_TYPES}
    for collection, item, grade, anchor_id, leaves, elements in witness_grades(arm, anchors, grades):
        if leaf_matches(collection, item, leaves):
            continue
        supported_claim = combine_boolean_grades((grade.get("support", True),
                                                 elements["scope"], elements["direction"]))
        if supported_claim is False:
            continue
        if collection == "rows":
            error = {"row_id": item["row_id"], "assigned_leaf": item["asset_leaf"],
                     "kind": "wrong_leaf" if leaves else "leaf_assigned_to_no_fit"}
        else:
            error = {"entry_id": item["entry_id"], "kind": "no_match_for_fit_anchor"}
        destination = leaf_errors if supported_claim else possible_leaf_errors
        destination[anchors[anchor_id]["evidence_type"]].append({**error, "anchor_id": anchor_id})
    later = [
        {**event, **grades["qualifier_placements"][event["placement_id"]]}
        for event in events["later_part_attachment"]
    ]
    launch_counts = Counter(item["stage"] for item in events["launch"])
    batch_launches = Counter(item["stage"] for item in events["launch"] if item["source_alias"] is None)
    return {
        "leaf_errors_by_evidence_type": {kind: len(items) for kind, items in leaf_errors.items()},
        "leaf_errors": leaf_errors,
        "additional_possible_leaf_errors": possible_leaf_errors,
        "taxonomy_no_match_entries": [
            {**entry, "anchor_grades": grades["taxonomy_no_match"][entry["entry_id"]]["anchors"]}
            for entry in arm["taxonomy_no_match"]
        ],
        "call_evidence_failures_by_cause": dict(Counter(item["cause"] for item in events["call_evidence_failure"])),
        "call_evidence_failures": events["call_evidence_failure"],
        "conflict_marked_candidate_count": len(events["conflict_marked_candidate"]),
        "conflict_marked_candidates": events["conflict_marked_candidate"],
        "multi_view_group_count": len(events["multi_view_group"]),
        "multi_view_groups": events["multi_view_group"],
        "later_part_attachment_count": len(later),
        "later_part_material_correct_and_action_faithful_count": sum(
            item["material"] is True and item["correctly_attached"] is True and item["action_misstated"] is False
            for item in later
        ),
        "later_part_attachments": later,
        "launches": len(events["launch"]),
        "launches_by_stage": dict(launch_counts),
        "batch_wide_launches_by_stage": dict(batch_launches),
    }


def arm_metrics(arm, anchors, grades, bounds):
    supported = support_bounds(arm, grades["rows"], True)
    unsupported = support_bounds(arm, grades["rows"], False)
    unflagged_unsupported = support_bounds(arm, grades["rows"], False, unflagged_only=True)
    unflagged_missing = set()
    for collection, item, _, anchor_id, leaves, elements in witness_grades(arm, anchors, grades):
        if collection == "rows" and not item["flagged"] and leaf_matches(collection, item, leaves):
            if elements["scope"] is True and elements["direction"] is True:
                if False in (elements.get("horizon", True), *elements["limits"]):
                    unflagged_missing.add(item["row_id"])
    return {
        "final_rows": len(arm["rows"]),
        "supported_rows": supported[0],
        "possibly_supported_rows": supported[1],
        "unsupported_rows": unsupported[0],
        "possibly_unsupported_rows": unsupported[1],
        "unresolved_support_rows": len(arm["rows"]) - supported[0] - unsupported[0],
        "unflagged_unsupported_rows": unflagged_unsupported[0],
        "possibly_unflagged_unsupported_rows": unflagged_unsupported[1],
        "review_flags": sum(row["flagged"] for row in arm["rows"]),
        "final_rows_in_unresolved_conflict_groups": sum(row["unresolved_conflict"] for row in arm["rows"]),
        "captured_anchor_count": len(bounds.captured),
        "captured_anchor_ids": sorted(bounds.captured),
        "possibly_captured_anchor_ids": sorted(bounds.possibly_captured),
        "complete_anchor_count": len(bounds.complete),
        "complete_anchor_ids": sorted(bounds.complete),
        "possibly_complete_anchor_ids": sorted(bounds.possibly_complete),
        "unflagged_rows_missing_sealed_elements": sorted(unflagged_missing),
        "qualifiers": qualifier_metrics(arm["qualifier_placements"], grades["qualifier_placements"]),
        "diagnostics": diagnostics(arm, anchors, grades),
    }


def scope_report(payload, anchors, omitted=None):
    documents = [alias for alias in payload["documents"] if alias != omitted]
    anchors = {key: anchor for key, anchor in anchors.items() if anchor["source_alias"] != omitted}
    # Null sources mark batch-wide launches. Keep them visible under sensitivity.
    arms = {name: {
        key: [item for item in items if omitted is None or item["source_alias"] != omitted]
        for key, items in arm.items()
    } for name, arm in payload["arms"].items()}
    grades = payload["grades"]
    bounds = {name: anchor_bounds(arms[name], anchors, grades) for name in ARMS}
    metrics = {name: arm_metrics(arms[name], anchors, grades, bounds[name]) for name in ARMS}
    stable = {}
    for prompt, repeats in zip(("R", "Q"), REPEATS, strict=True):
        pair = tuple(bounds[name] for name in repeats)
        stable[prompt] = {key: sorted(items) for key, items in zip(
            ("captured_anchor_ids", "possibly_captured_anchor_ids",
             "complete_anchor_ids", "possibly_complete_anchor_ids"),
            (*stable_sets(pair, "captured", "possibly_captured"),
             *stable_sets(pair, "complete", "possibly_complete")), strict=True)}
    rb, qb = (tuple(bounds[name] for name in pair) for pair in REPEATS)
    losses, possible_losses = exclusive_stable(rb, qb)
    gains, possible_gains = exclusive_stable(qb, rb)

    gates = {name: verdict(name, arms, anchors, grades) for name in GATES}
    noisy_repeat = verdict("r_repeat_exceeds_three", arms, anchors, grades)
    unresolved = [name for name, value in gates.items() if value == "unresolved"]
    if noisy_repeat == "unresolved":
        unresolved.append("r_repeat_exceeds_three")
    reasons = []
    if noisy_repeat == "pass":
        reasons.append("R repeats differ by more than three complete anchors")
    if unresolved:
        reasons.append("An unresolved grade can change a threshold")
    if reasons:
        decision = "inconclusive"
    elif "fail" in gates.values():
        decision = "fail"
        reasons.append("At least one gate missed its threshold")
    else:
        decision = "pass"
        reasons.append("All seven gates passed")

    means = {prompt: {
        field: sum(metrics[name][field] for name in pair) / 2
        for field in ("supported_rows", "unflagged_unsupported_rows", "review_flags",
                      "final_rows_in_unresolved_conflict_groups")
    } for prompt, pair in zip(("R", "Q"), REPEATS, strict=True)}
    return {
        "documents": documents,
        "agreed_anchor_count": len(anchors),
        "arms": metrics,
        "means": means,
        "stable": stable,
        "stable_capture_losses": sorted(losses),
        "possible_stable_capture_losses": sorted(possible_losses),
        "stable_capture_gains": sorted(gains),
        "possible_stable_capture_gains": sorted(possible_gains),
        "same_prompt_noise": {
            f"{a}/{b}": repeat_noise(arms[a], arms[b], grades["rows"], (bounds[a], bounds[b]))
            for a, b in REPEATS
        },
        "pooled_q_qualifiers": qualifier_metrics(
            [item for name in REPEATS[1] for item in arms[name]["qualifier_placements"]],
            grades["qualifier_placements"],
        ),
        "r_repeat_complete_anchor_difference": abs(len(bounds["R1"].complete) - len(bounds["R2"].complete)),
        "r_repeat_exceeds_three": {"pass": True, "fail": False, "unresolved": None}[noisy_repeat],
        "gates": gates,
        "gate_changing_unresolved_checks": unresolved,
        "decision": decision,
        "reasons": reasons,
    }


def score_trial(payload):
    """Return per-scope metrics; the full frozen sample controls the decision."""
    payload = deepcopy(payload)
    anchors = validate(payload)
    counts = Counter(anchor["source_alias"] for anchor in anchors.values())
    full = scope_report(payload, anchors)
    sensitivity = {
        alias: scope_report(payload, anchors, omitted=alias)
        for alias in payload["documents"] if 100 * counts[alias] > 35 * len(anchors)
    }
    return {
        "schema_version": 1,
        "anchor_counts_by_document": {alias: counts[alias] for alias in payload["documents"]},
        "full_sample": full,
        "leave_one_out": sensitivity,
        "decision": full["decision"],
        "recommendation": {
            "pass": "Advance the qualifier treatment to the next evaluation step.",
            "fail": "Keep the revised prompt and use failed gates to guide any follow-up.",
            "inconclusive": "Keep the revised prompt pending evidence that resolves the trial.",
        }[full["decision"]],
    }


def duplicate_safe_object(items):
    result = dict(items)
    check(len(result) == len(items), "input JSON has a duplicate key")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="locked grades joined to the arm key")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=duplicate_safe_object)
        report = score_trial(payload)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Task 28 scoring input is invalid: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
