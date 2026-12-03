"""Score locked Task 28 grades under the continuation decision amendment."""

from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

if __package__:
    from . import score_task28_qualifier_trial as original
else:
    import score_task28_qualifier_trial as original


DECIDING_GATES = ("completeness", "unsupported_exposure", "qualifier_quality")
DIAGNOSTIC_GATES = ("stable_losses", "support", "review_work", "conflicts")
REPEAT_VETO = "r_repeat_exceeds_three"
RECOMMENDATIONS = {
    "pass": "Advance the qualifier treatment to the next evaluation step.",
    "fail": "Keep the revised prompt and use failed gates to guide any follow-up.",
    "inconclusive": "Keep the revised prompt pending evidence that resolves the trial.",
}


def completeness(arms, anchors, grades):
    """Resolve whether every Q repeat exceeds every R repeat."""
    def bounds():
        terms = {
            arm: original.anchor_terms(arms[arm], anchors, grades, complete=True)
            for arm in original.ARMS
        }
        return original.conjunction(
            original.threshold(original.terms_difference(terms[q], terms[r], anchors), 1)
            for q in original.REPEATS[1] for r in original.REPEATS[0]
        )

    minimum, maximum = bounds()
    if minimum == maximum:
        return "pass" if minimum else "fail"

    # The four comparisons share grades. Explore coherent completions when
    # the bounds cannot settle the conjunction.
    disputed = list(original.disputed_anchor_fields("completeness", arms, anchors, grades))
    outcomes = set()

    def visit(position):
        minimum, maximum = bounds()
        if minimum == maximum:
            outcomes.add(minimum)
            return
        mapping, key = disputed[position]
        try:
            for value in (False, True):
                mapping[key] = value
                visit(position + 1)
                if len(outcomes) == 2:
                    break
        finally:
            mapping[key] = None

    visit(0)
    if len(outcomes) == 2:
        return "unresolved"
    return "pass" if True in outcomes else "fail"


def apply_amendment(report, payload, anchors):
    documents = set(report["documents"])
    scoped_anchors = {
        anchor_id: anchor for anchor_id, anchor in anchors.items()
        if anchor["source_alias"] in documents
    }
    arms = {
        name: {
            collection: [item for item in arm[collection] if item["source_alias"] in documents]
            for collection, _ in original.WITNESSES
        }
        for name, arm in payload["arms"].items()
    }
    gates = {
        name: completeness(arms, scoped_anchors, payload["grades"]) if name == "completeness"
        else report["gates"][name]
        for name in DECIDING_GATES
    }
    report["diagnostic_gates"] = {name: report["gates"][name] for name in DIAGNOSTIC_GATES}
    report["gates"] = gates
    unresolved = [name for name, result in gates.items() if result == "unresolved"]
    noisy_repeat = report[REPEAT_VETO]
    if noisy_repeat is None:
        unresolved.append(REPEAT_VETO)

    reasons = []
    if noisy_repeat:
        reasons.append("R repeats differ by more than three complete anchors")
    if unresolved:
        reasons.append("An unresolved grade can change a deciding gate or the repeat veto")
    if reasons:
        decision = "inconclusive"
    elif "fail" in gates.values():
        decision = "fail"
        reasons.append("At least one deciding gate missed its threshold")
    else:
        decision = "pass"
        reasons.append("All three deciding gates passed")
    report.update(gate_changing_unresolved_checks=unresolved, decision=decision, reasons=reasons)


def score_trial(payload):
    """Apply the amendment to the full report and every original sensitivity report."""
    report = original.score_trial(payload)
    normalized = deepcopy(payload)
    anchors = original.validate(normalized)
    for scope in (report["full_sample"], *report["leave_one_out"].values()):
        apply_amendment(scope, normalized, anchors)
    report["decision"] = report["full_sample"]["decision"]
    report["recommendation"] = RECOMMENDATIONS[report["decision"]]
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="locked grades joined to the arm key")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(
            args.input.read_text(encoding="utf-8"), object_pairs_hook=original.duplicate_safe_object
        )
        report = score_trial(payload)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Task 28 scoring input is invalid: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
