"""Use Task 28 blind review on the three original arms and the completed Q2."""

import argparse
import os
from pathlib import Path
import secrets
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import adjudicate_task28_qualifier_trial as review
from scripts import run_task28_qualifier_trial as trial

SCOPE_SHA = "370c0f6821d2cf1cdd9ede2f3063ba6cdeb0083b9a8b67e2d6afcb9222b90cd7"
SCORING = review.SCORING
base = review.base


def scoring_files():
    return {name: trial.digest(Path(__file__).with_name(name)) for name in (
        "grade_task28_continuation.py", "score_task28_continuation.py", "continue_task28_q2.py",
        "score_task28_qualifier_trial.py")}


def prepare(outcome_sha):
    from scripts.continue_task28_q2 import verify_completed
    state, roots = verify_completed(outcome_sha)
    scope = base.read_pinned(trial.ROOT / trial.SCOPE, SCOPE_SHA)
    aliases = base.read_pinned(trial.ROOT / trial.REFERENCE_INPUTS, scope["source_inputs_sha256"])["sources"]
    anchors = base.read_pinned(trial.ROOT / trial.REFERENCE, scope["reference_sha256"])["anchors"]
    packets = {s["source_alias"]: {kind: {} for kind in (
        "rows", "taxonomy_no_match", "qualifier_placements", "evidence_failures")} for s in aliases}
    salt, arms = secrets.token_hex(32), {}
    for arm in trial.ARMS:
        receipt = state["arms"][arm]
        output = Path(roots[arm])
        saved = base.read_pinned(output / "reconciled/results.json", receipt["results_sha256"])
        arms[arm] = review.collect_arm(review.rc.load_results(base.canonical(saved)), receipt, output,
                                       scope["selected_sources"], packets, salt)

    def publish(directory):
        primary, coordinator = directory / "primary", directory / "coordinator"
        primary.mkdir(mode=0o700)
        coordinator.mkdir(mode=0o700)
        pins, placements = {}, {}
        for source in aliases:
            alias = source["source_alias"]
            views = {kind: dict(sorted(content.items())) for kind, content in packets[alias].items()}
            placements[alias] = views.pop("qualifier_placements")
            pins[alias] = base.write_json(primary / f"{alias}.json", {
                "source_alias": alias, "source": source,
                "anchors": [a for a in anchors if a["source_alias"] == alias], **views})
        return base.write_json(coordinator / "key.json", {
            "scope_sha256": SCOPE_SHA, "outcome_sha256": outcome_sha, "scoring_files": scoring_files(),
            "adjudicator_sha256": scope["comparison_files"][str(Path(review.__file__).resolve())],
            "packet_pins": pins, "arms": arms, "anchors": anchors, "placements": placements})

    return base.publish_directory(SCORING, publish)


def finish(key_sha, packet_sha, quality_reader):
    from scripts import score_task28_continuation
    key = review.get_key(key_sha)
    trial.require(key["scoring_files"] == scoring_files(), "scoring files differ from the pre-grading pins")
    # The frozen workflow imports the scoring function locally, after loading
    # the two locks. Keep its publication and join logic intact.
    with patch.dict(sys.modules, {"scripts.score_task28_qualifier_trial": score_task28_continuation}):
        return review.finish(key_sha, packet_sha, quality_reader)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("blind").add_argument("--outcome-sha256", required=True)
    score = sub.add_parser("score")
    score.add_argument("--key-sha256", required=True)
    score.add_argument("--packet-sha256", required=True)
    score.add_argument("--quality-reader", required=True, type=Path)
    args = parser.parse_args()
    if args.action == "blind":
        print(prepare(args.outcome_sha256))
    else:
        print(finish(args.key_sha256, args.packet_sha256, args.quality_reader))
