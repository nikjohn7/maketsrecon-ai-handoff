"""Blind, lock and score Task 29 from verified offline receipts."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from itertools import combinations
import os
from pathlib import Path
import secrets
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import adjudicate_task28_qualifier_trial as review
from scripts import grade_task28_continuation as old
from scripts import run_task29_qualifier_layout as layout
from scripts import score_task28_qualifier_trial as rubric

base, require = review.base, review.require
SCORING = layout.ROOT / "scoring"
OLD_KEY = "da23b5ca1725bd4d5693b3014a2a4383cfbb3def5acfbd115f764f04d14141c1"
OLD_PRIMARY = "377c100dda4e060b58781d58c71e4735388bd51d57cf93e9e5b57b884912c189"
OLD_QUALITY = "a1c1f80b21b499e046f62ad09aee8ccba877f840bfcbf5e10d6223c611bf22ce"
OLD_SCORE = "e65a0bf033a152a5e96bf8c106cb4e7ec9793fe74e2d1c2134455acde054f45b"
REVIEWERS = ("reader-a", "reader-b", "resolver")
HISTORICAL_SIZE = 32
COMPARATORS = ("Q1", "Q2")
SENSITIVITY_OMIT = "fe1b3d8f5776a2c3"
PACKET_FIELDS = ("rows", "taxonomy_no_match", "qualifier_placements", "evidence_failures")


def code_pins():
    files = [__file__, review.__file__, rubric.__file__, base.__file__, old.__file__, layout.__file__]
    return {Path(path).name: sha256(Path(path).read_bytes()).hexdigest() for path in files}


def old_key():
    key = review.get_key(OLD_KEY)
    require(key["outcome_sha256"] == layout.OLD_OUTCOME and key["scope_sha256"] == old.SCOPE_SHA,
            "historical packets refer to a different experiment")
    return key


def old_primary(key):
    lock = base.read_pinned(old.SCORING / "coordinator/primary-lock.json", OLD_PRIMARY)
    require(lock["key_sha256"] == OLD_KEY, "historical primary lock refers to a different key")
    reviews = {}
    with patch.object(review, "SCORING", old.SCORING):
        for name, expected in zip(REVIEWERS, lock["submissions"], strict=True):
            grades, hashes = review.read_reviews(old.SCORING / name, key["packet_pins"], "primary")
            require(hashes == expected, "historical submission differs from its frozen lock")
            reviews[name] = grades
    require(reviews["resolver"] == lock["grades"], "historical resolver differs from the primary lock")
    return reviews


def old_score():
    score = base.read_pinned(old.SCORING / "coordinator/score.json", OLD_SCORE)
    require(score["key_sha256"] == OLD_KEY and score["primary_lock_sha256"] == OLD_PRIMARY
            and score["quality_lock_sha256"] == OLD_QUALITY, "historical score refers to different locks")
    return score["report"]


def historical_versions(arms, packets, grades, seed, count=HISTORICAL_SIZE):
    """Rank distinct content versions and first ensure every source and arm is represented."""
    known = {}
    for arm, items in arms.items():
        for row in items["rows"]:
            alias, row_id = row["source_alias"], row["row_id"]
            content = packets[alias]["rows"][row_id]
            require(row_id in grades[alias]["rows"], "historical final row lacks a locked grade")
            identity = base.canonical([alias, content])
            version = known.setdefault(identity, {"source_alias": alias, "row_ids": set(), "arms": set()})
            version["row_ids"].add(row_id)
            version["arms"].add(arm)
    ranked = sorted(known, key=lambda identity: (sha256(base.canonical([seed, identity]).encode()).hexdigest(),
                                                  identity))
    require(len(ranked) >= count, "too few distinct historical final rows")
    selected = set()
    for alias in sorted(packets):
        match = next((identity for identity in ranked if known[identity]["source_alias"] == alias), None)
        require(match is not None, "historical audit must cover every sealed source")
        selected.add(match)
    for arm in sorted(arms):
        if any(arm in known[identity]["arms"] for identity in selected):
            continue
        match = next((identity for identity in ranked if arm in known[identity]["arms"]), None)
        require(match is not None, "historical audit must cover every original arm")
        selected.add(match)
    require(len(selected) <= count, "historical audit cannot cover every original arm and source")
    selected.update([identity for identity in ranked if identity not in selected][:count - len(selected)])
    return [{"source_alias": known[identity]["source_alias"], "row_id": min(known[identity]["row_ids"]),
             "arms": sorted(known[identity]["arms"])} for identity in ranked if identity in selected]


def interleave_historical(packets, historical, sample, salt):
    mapping = {}
    for version in sample:
        alias, old_id = version["source_alias"], version["row_id"]
        new_id = base.opaque_id(salt, "historical row", alias, old_id)
        require(new_id not in packets[alias]["rows"], "opaque row identifier collision")
        packets[alias]["rows"][new_id] = historical[alias]["rows"][old_id]
        mapping[new_id] = version
    return mapping


def blind_packets(packets, sources, anchors):
    for source in sources:
        alias = source["source_alias"]
        visible = {kind: deepcopy(dict(sorted(packets[alias][kind].items()))) for kind in PACKET_FIELDS
                   if kind != "qualifier_placements"}
        for item in visible["taxonomy_no_match"].values():
            item.pop("part")
        for item in visible["evidence_failures"].values():
            item["part"] = "char:blinded" if item["part"].startswith("char:") else "pdf:blinded"
        yield alias, {"source_alias": alias, "source": source,
                      "anchors": [anchor for anchor in anchors if anchor["source_alias"] == alias], **visible}


def prepare(outcome_sha):
    state, roots = layout.verify_completed(outcome_sha)
    old_state, _ = layout.saved.verify_completed(layout.OLD_OUTCOME)
    trial = old.trial
    scope = base.read_pinned(trial.ROOT / trial.SCOPE, old.SCOPE_SHA)
    anchors = base.read_pinned(trial.ROOT / trial.REFERENCE, scope["reference_sha256"])["anchors"]
    sources = base.read_pinned(trial.ROOT / trial.REFERENCE_INPUTS, scope["source_inputs_sha256"])["sources"]
    manifest = base.read_pinned(layout.ROOT / "live" / trial.RUNTIME, state["runtime_sha256"])
    require(manifest["reference_sha256"] == scope["reference_sha256"], "new arms use a different anchor seal")
    geometry = {item["source_id"]: item for item in manifest["source_geometry"]}
    selected_sources = [{**source, "archived_analyze_geometry": geometry[source["source_id"]]}
                        for source in scope["selected_sources"]]
    key = old_key()
    require(key["anchors"] == anchors and set(key["arms"]) == set(rubric.ARMS),
            "historical grading used different sources or anchors")
    historical = {alias: base.read_pinned(old.SCORING / "primary" / f"{alias}.json", pin)
                  for alias, pin in key["packet_pins"].items()}
    require(set(historical) == {source["source_alias"] for source in sources},
            "historical primary packets omit a sealed source")
    sample = historical_versions(key["arms"], historical, old_primary(key)["resolver"], OLD_PRIMARY)
    old_score()
    for arm, items in key["arms"].items():
        launches = Counter(e["stage"] for e in items["diagnostics"] if e["kind"] == "launch")
        require(launches == old_state["arms"][arm]["launches_by_stage"],
                "historical grading key launch counts differ from the verified receipts")

    packets = {source["source_alias"]: {field: {} for field in PACKET_FIELDS} for source in sources}
    arms, salt = {}, secrets.token_hex(32)
    for arm in layout.ARMS:
        receipt, output = state["arms"][arm], Path(roots[arm])
        saved = base.read_pinned(output / "reconciled/results.json", receipt["results_sha256"])
        result = review.rc.load_results(base.canonical(saved))
        arms[arm] = review.collect_arm(result, receipt, output, selected_sources, packets, salt)
        launches = Counter(e["stage"] for e in arms[arm]["diagnostics"] if e["kind"] == "launch")
        require(launches == receipt["launches_by_stage"], "new grade input launch counts differ from receipt")
    mapping = interleave_historical(packets, historical, sample, salt)

    def publish(directory):
        primary, coordinator = directory / "primary", directory / "coordinator"
        primary.mkdir(mode=0o700)
        coordinator.mkdir(mode=0o700)
        pins = {alias: base.write_json(primary / f"{alias}.json", packet)
                for alias, packet in blind_packets(packets, sources, anchors)}
        return base.write_json(coordinator / "key.json", {
            "schema_version": 1, "scoring_code_sha256": code_pins(), "outcome_sha256": outcome_sha,
            "historical_primary_sha256": OLD_PRIMARY, "historical_score_sha256": OLD_SCORE,
            "packet_pins": pins, "arms": arms, "anchors": anchors, "historical_mapping": mapping,
            "placements": {alias: packet["qualifier_placements"] for alias, packet in packets.items()},
        })

    return base.publish_directory(SCORING, publish)


def get_key(key_sha):
    base.private_directory(SCORING)
    key = base.read_pinned(SCORING / "coordinator/key.json", key_sha)
    require(key["schema_version"] == 1 and key["scoring_code_sha256"] == code_pins()
            and key["historical_primary_sha256"] == OLD_PRIMARY and key["historical_score_sha256"] == OLD_SCORE,
            "scoring implementation or historical locks differ from the blind packet key")
    return key


def same_claim(grades, left, right):
    a, b = grades[left]["claim_class"], grades[right]["claim_class"]
    return None if a is None or b is None else a == b


def preserve_primary(grades):
    for alias, fields in grades["resolver"].items():
        left, right = (grades[name][alias] for name in REVIEWERS[:2])
        for field, items in fields.items():
            for item, resolved in items.items():
                a, b = left[field][item], right[field][item]
                if field == "rows":
                    a, b, resolved = ({k: v for k, v in grade.items() if k != "claim_class"}
                                      for grade in (a, b, resolved))
                review.preserve_agreed(a, b, resolved)
        for first, second in combinations(fields["rows"], 2):
            a, b = (same_claim(reader["rows"], first, second) for reader in (left, right))
            if a is not None and a == b:
                require(same_claim(fields["rows"], first, second) == a,
                        "resolver changed agreed claim-class co-membership")


def lock_primary(key_sha, reader_a, reader_b, resolver):
    key = get_key(key_sha)
    paths = (reader_a, reader_b, resolver)
    require(len({path.resolve() for path in paths}) == len(REVIEWERS), "duplicate review directory")
    with patch.object(review, "SCORING", SCORING):
        submissions = {name: review.read_reviews(path, key["packet_pins"], "primary")
                       for name, path in zip(REVIEWERS, paths, strict=True)}
    grades = {name: value[0] for name, value in submissions.items()}
    preserve_primary(grades)
    coordinator = SCORING / "coordinator"
    lock = base.publish_once(coordinator / "primary-lock.json", {
        "key_sha256": key_sha, "submissions": {name: value[1] for name, value in submissions.items()}, "grades": grades,
    })
    packets = {}
    for alias, pin in key["packet_pins"].items():
        primary = base.read_pinned(SCORING / "primary" / f"{alias}.json", pin)
        placements = key["placements"][alias]
        receiving_rows = {placement["row_id"] for placement in placements.values()}
        packets[alias] = {"source_alias": alias, "source": primary["source"],
                          "rows": {row: primary["rows"][row] for row in sorted(receiving_rows)},
                          "qualifier_placements": placements, "primary_lock_sha256": lock}
    qualifier_dir = SCORING / "qualifiers"
    if qualifier_dir.exists():
        pins = base.verify_qualifier_packets(qualifier_dir, packets)
    else:
        pins = base.publish_directory(qualifier_dir, lambda directory: {
            alias: base.write_json(directory / f"{alias}.json", packet) for alias, packet in packets.items()
        })
    return base.publish_once(coordinator / "qualifier-packets.json", {"primary_lock_sha256": lock, "pins": pins})


def agreement(old_grades, new_grades, mapping):
    counters = {name: Counter() for name in ("whole_row", "support", "anchor_nomination", "scope", "direction", "horizon",
                                            "material_limit", "claim_comembership")}
    by_source = defaultdict(list)
    absent = object()

    def compare(name, a, b):
        counters[name]["compared"] += 1
        counters[name]["agreed"] += int(a == b)
        return a == b

    for new_id, version in mapping.items():
        alias, old_id = version["source_alias"], version["row_id"]
        by_source[alias].append((old_id, new_id))
        before, after = old_grades[alias]["rows"][old_id], new_grades[alias]["rows"][new_id]
        checks = [compare("support", rubric.boolean_grade(before["support"]), rubric.boolean_grade(after["support"]))]
        for anchor in before["anchors"].keys() | after["anchors"].keys():
            checks.append(compare("anchor_nomination", anchor in before["anchors"], anchor in after["anchors"]))
            a, b = (grade["anchors"].get(anchor, {}) for grade in (before, after))
            for name in (a.keys() | b.keys()) - {"limits"}:
                values = [rubric.boolean_grade(elements[name]) if name in elements else absent
                          for elements in (a, b)]
                checks.append(compare(name, *values))
            left_limits, right_limits = (elements.get("limits", []) for elements in (a, b))
            for i in range(max(len(left_limits), len(right_limits))):
                values = [rubric.boolean_grade(limits[i]) if i < len(limits) else absent
                          for limits in (left_limits, right_limits)]
                checks.append(compare("material_limit", *values))
        compare("whole_row", all(checks), True)

    for alias, pairs in by_source.items():
        for (old_a, new_a), (old_b, new_b) in combinations(pairs, 2):
            a = same_claim(old_grades[alias]["rows"], old_a, old_b)
            b = same_claim(new_grades[alias]["rows"], new_a, new_b)
            if a is None or b is None:
                counters["claim_comembership"]["unresolved_pairs"] += 1
            else:
                compare("claim_comembership", a, b)
    return {name: {"compared": count["compared"], "agreed": count["agreed"],
                   "disagreed": count["compared"] - count["agreed"],
                   "agreement_fraction": count["agreed"] / count["compared"] if count["compared"] else None,
                   **({"unresolved_pairs": count["unresolved_pairs"]} if name == "claim_comembership" else {})}
            for name, count in counters.items()}


def layout_decision(arms):
    old_counts, new_counts = ([arms[arm]["complete_anchor_count"] for arm in pair]
                               for pair in (COMPARATORS, layout.ARMS))
    if min(new_counts) > max(old_counts):
        decision = "8k_wins"
    elif max(new_counts) < min(old_counts):
        decision = "30k_wins"
    else:
        decision = "tie"
    means = {label: sum(arms[arm]["unsupported_rows"] for arm in pair) / 2
             for label, pair in (("30k", COMPARATORS), ("8k", layout.ARMS))}
    difference = abs(means["8k"] - means["30k"])
    return {
        "decision": decision, "preferred_layout": "8k" if decision == "8k_wins" else "30k",
        "mean_unsupported_rows": means, "absolute_mean_unsupported_difference": difference,
        "unsupported_rows_concern": difference > 2,
    }


def scope_report(arms, anchors, grades, historical, omitted=None):
    anchors = {key: anchor for key, anchor in anchors.items() if anchor["source_alias"] != omitted}
    arms = {name: {key: [item for item in items if omitted is None or item["source_alias"] != omitted]
                   for key, items in arm.items()} for name, arm in arms.items()}
    bounds = {arm: rubric.anchor_bounds(items, anchors, grades) for arm, items in arms.items()}
    metrics = {name: rubric.arm_metrics(arms[name], anchors, grades, bounds[name]) for name in layout.ARMS}
    combined = {name: historical["arms"][name] for name in COMPARATORS} | metrics
    left, right = layout.ARMS
    require(historical["agreed_anchor_count"] == len(anchors), "historical score uses different anchor coverage")
    return {"documents": historical["documents"], "agreed_anchor_count": len(anchors), "arms": combined,
            "same_prompt_noise": {"Q8-1/Q8-2": rubric.repeat_noise(
                arms[left], arms[right], grades["rows"], (bounds[left], bounds[right])),
            }, **layout_decision(combined)}


def build_report(key, primary, quality, historical_report):
    adjudicated = primary["resolver"]
    arms = deepcopy(key["arms"])
    grades = {kind: {} for kind in ("rows", "taxonomy_no_match", "qualifier_placements")}
    for arm in arms.values():
        for kind, identity in rubric.WITNESSES:
            for item in arm[kind]:
                grades[kind][item[identity]] = deepcopy(adjudicated[item["source_alias"]][kind][item[identity]])
        for event in arm["diagnostics"]:
            if event["kind"] == "call_evidence_failure":
                event["cause"] = adjudicated[event["source_alias"]]["evidence_failures"][event.pop("blind_id")]["cause"]
    for labels in quality.values():
        grades["qualifier_placements"].update(deepcopy(labels["qualifier_placements"]))
    # The Task 28 validator expects four named arm slots. Reuse its checks on
    # both new arms through both slot pairs without re-scoring the historical controls.
    validation_arms = {name: arms[layout.ARMS[i % 2]] for i, name in enumerate(rubric.ARMS)}
    anchors = rubric.validate({"documents": list(key["packet_pins"]), "anchors": key["anchors"],
                               "arms": validation_arms, "grades": grades})
    full = scope_report(arms, anchors, grades, historical_report["full_sample"])
    sensitivity = scope_report(arms, anchors, grades, historical_report["leave_one_out"][SENSITIVITY_OMIT],
                               omitted=SENSITIVITY_OMIT)
    require((full["agreed_anchor_count"], sensitivity["agreed_anchor_count"]) == (35, 17),
            "the frozen primary or sensitivity anchor count differs")
    require([[scope["arms"][arm]["complete_anchor_count"] for arm in COMPARATORS]
             for scope in (full, sensitivity)] == [[23, 22], [10, 9]], "historical complete counts differ")
    return {"schema_version": 1, "full_sample": full, "sensitivity": sensitivity,
            "sensitivity_omitted_source": SENSITIVITY_OMIT, "decision": full["decision"],
            "preferred_layout": full["preferred_layout"]}


def finish(key_sha, packets_sha, quality_reader):
    key = get_key(key_sha)
    layout.verify_completed(key["outcome_sha256"])
    coordinator = SCORING / "coordinator"
    packets = base.read_pinned(coordinator / "qualifier-packets.json", packets_sha)
    lock = base.read_pinned(coordinator / "primary-lock.json", packets["primary_lock_sha256"])
    require(lock["key_sha256"] == key_sha, "primary lock refers to different blind packets")
    with patch.object(review, "SCORING", SCORING):
        quality, submissions = review.read_reviews(quality_reader, packets["pins"], "qualifiers")
    quality_sha = base.publish_once(coordinator / "quality-lock.json", {
        "qualifier_packets_sha256": packets_sha, "grades": quality, "submissions": submissions,
    })
    historical = old_primary(old_key())
    mapping = key["historical_mapping"]
    result = build_report(key, lock["grades"], quality, old_score())
    result["historical_agreement"] = {
        "sampled_versions": len(mapping),
        "by_source": dict(Counter(version["source_alias"] for version in mapping.values())),
        "by_arm": dict(Counter(arm for version in mapping.values() for arm in version["arms"])),
        "versus_corresponding_historical_reader": {
            name: agreement(historical[name], lock["grades"][name], mapping) for name in REVIEWERS[:2]
        },
        "versus_historical_adjudication": {
            name: agreement(historical["resolver"], lock["grades"][name], mapping) for name in REVIEWERS
        },
    }
    return base.publish_once(coordinator / "score.json", {
        "key_sha256": key_sha, "primary_lock_sha256": packets["primary_lock_sha256"],
        "quality_lock_sha256": quality_sha, "historical_score_sha256": OLD_SCORE, "report": result,
    })


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("blind").add_argument("--outcome-sha256", required=True)
    lock = commands.add_parser("lock-primary")
    lock.add_argument("--key-sha256", required=True)
    for path in REVIEWERS:
        lock.add_argument(f"--{path}", type=Path, required=True)
    score = commands.add_parser("score")
    score.add_argument("--key-sha256", required=True)
    score.add_argument("--packet-sha256", required=True)
    score.add_argument("--quality-reader", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "blind":
        print(prepare(args.outcome_sha256))
    elif args.action == "lock-primary":
        print(lock_primary(args.key_sha256, args.reader_a, args.reader_b, args.resolver))
    else:
        print(finish(args.key_sha256, args.packet_sha256, args.quality_reader))


if __name__ == "__main__":
    main()
