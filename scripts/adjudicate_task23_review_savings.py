"""Blind offline adjudication of the one-use Task 23 comparison."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from hashlib import sha256
from itertools import combinations, product
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import adjudicate_task22_evidence as blind, run_task23_review_savings as launcher


ARMS = launcher.ARMS
PIN_NAMES = ("scope", "approval", "launcher", "outcome", "reference", "scorer")
REFERENCE_SEAL = Path("critical-reference/seal.json")
TASK22_SCORER_SHA = "909de633c8d2f9cca2ef837e0fc1f794fc47b044cd82bb2e525f9877b78a2205"
MATCH_RULES = (
    "For each pair, decide whether the two versions assert the same material stance, exact asset and role, "
    "scope, conditions, qualifiers and horizon. Compare what each version asserts, even if its retained material "
    "fails to establish it. Allow equivalent wording and different valid bases. Use unresolved when the source "
    "and supplied version do not settle the meaning. Check both versions in their original source context. "
    "For each version in turn, decide whether the other version's retained evidence establishes the focal "
    "version's full assertion and retains its substantive supporting grounding. A different passage can provide "
    "the same grounding. A material qualification, condition, horizon, scope or distinct supporting rationale "
    "missing from the other version makes coverage missing. A weak or repetitive secondary is not distinct "
    "grounding. Name the other version's exact retained evidence IDs and source locations when coverage is retained."
)
COVERAGE_SCHEMA = {
    "verdict": ["retained", "missing", "unresolved"],
    "other_supporting_evidence_ids": ["verified evidence ID from the other version"],
    "verified_source_locations": blind.LOCATION_SCHEMA,
    "explanation": "source-grounded explanation of what the other version retains",
}
MATCH_SCHEMA = {**blind.MATCH_SCHEMA, "coverage": {"focal version ID": COVERAGE_SCHEMA}}
FAILED_SEARCH_SCHEMA = {"reason": "why the passage could not be located", "scopes": blind.LOCATION_SCHEMA}
_verify_task22_match = blind.verify_match
_verify_task22_warrant = blind.verify_warrant
_task22_signature = blind.signature


def read_reference_file(directory, record):
    name = record["file"]
    launcher.require(blind.text_field(name) and Path(name).name == name and name.endswith(".json"),
                     "critical reference file must be inside its sealed directory")
    return launcher.task22.read_private_file(directory / name, record["sha256"])


def load_reference(root, scope, reference_sha, sources):
    directory = launcher.prior.private_root(root / REFERENCE_SEAL.parent)
    seal = launcher.task22.read_private_file(root / REFERENCE_SEAL, reference_sha)
    expected = {"scope_sha256": launcher.SCOPE_SHA, "sources_csv_sha256": launcher.SOURCES_SHA,
                "outputs_observed": False}
    launcher.require(seal["schema_version"] == 1 and all(seal[key] == value for key, value in expected.items())
                     and len(seal["readers"]) == 2, "critical reference is not sealed source-only evidence")
    roles = [*seal["readers"], seal["closed_reference"], seal["coordinator"], *seal["disputes"].values()]
    launcher.require(len({ref["file"] for ref in roles}) == len(roles), "critical reference receipt path was reused")
    readers = [read_reference_file(directory, entry) for entry in seal["readers"]]
    closed = read_reference_file(directory, seal["closed_reference"])
    coordinator = read_reference_file(directory, seal["coordinator"])
    packet_ref = seal["disputes"]["packet"]
    packet = read_reference_file(directory, packet_ref)
    resolver = read_reference_file(directory, seal["disputes"]["resolver"])
    for receipt in [*readers, closed, resolver, coordinator]:
        launcher.require(all(receipt[key] == value for key, value in expected.items()),
                         "critical reference receipt has different inputs or observed outputs")
    reader_names = [receipt["reader_id"] for receipt in [*readers, resolver]]
    launcher.require(all(map(blind.text_field, reader_names))
                     and len({blind.normalized(name) for name in reader_names}) == len(reader_names),
                     "critical references require independent readers and resolver")
    expected_geometry = {row["source_id"]: row["archived_analyze_geometry"] for row in scope["selected_sources"]}
    for receipt in [*readers, closed]:
        launcher.require(set(receipt["sources"]) == set(expected_geometry), "critical source coverage differs")
        for source_id, entry in receipt["sources"].items():
            geometry = expected_geometry[source_id]
            launcher.require(entry["snapshot_sha256"] == geometry["text_snapshot_sha256"]
                             and entry["examined_pages"] == geometry["selected_physical_pages"]
                             and blind.text_field(entry["coverage_note"]) and isinstance(entry["anchors"], list),
                             "critical reference did not cover the exact snapshot and physical pages")
    expected_anchors = reconstruct_reference(seal, readers, coordinator, packet, resolver, sources)
    anchors = {}
    for source_id, reference in closed["sources"].items():
        for anchor in reference["anchors"]:
            key = anchor["anchor_id"]
            qualifiers = anchor.get("material_qualifiers", [])
            launcher.require(blind.text_field(key) and key not in anchors and anchor["priority"] == "high"
                             and anchor["status"] in {"supported", "unresolved"}
                             and anchor["view"] in {"O", "N", "U", "UNCERTAIN"}
                             and all(blind.text_field(anchor[field]) for field in ("leaf", "scope"))
                             and (anchor["horizon"] is None or blind.text_field(anchor["horizon"]))
                             and all(isinstance(items, list) and all(map(blind.text_field, items))
                                     for items in (anchor["material_conditions"], qualifiers)),
                             "invalid or repeated critical anchor")
            locators = [{**location, "source_id": location.get("source_id", source_id)}
                        for location in anchor["locators"]]
            launcher.require(all(item["source_id"] == source_id for item in locators),
                             "critical anchor cited a different source")
            blind.verify_locations(locators, sources)
            expected_source, expected_anchor = expected_anchors[key]
            launcher.require(source_id == expected_source and anchor_terms(anchor) == expected_anchor,
                             "closed critical anchor differs from its approved source-reference lineage")
            anchors[key] = {**anchor, "source_id": source_id, "locators": locators, "material_qualifiers": qualifiers}
    launcher.require(set(anchors) == set(expected_anchors), "closed critical reference omits an adjudicated anchor")
    return anchors


def anchor_terms(anchor):
    terms = ("anchor_id", "priority", "status", "leaf", "view", "scope", "horizon", "material_conditions", "locators", "lineage")
    return {**{key: anchor[key] for key in terms}, "material_qualifiers": anchor.get("material_qualifiers", [])}


def material_signature(anchor):
    return (anchor["leaf"], anchor["view"], blind.normalized(anchor["scope"]),
            blind.normalized(anchor["horizon"] or ""),
            *(tuple(sorted(map(blind.normalized, anchor.get(field, []))))
              for field in ("material_conditions", "material_qualifiers")))


def sealed_location_list(locations, source_id, sources):
    physical = [{**entry, "source_id": entry.get("source_id", source_id)} for entry in locations]
    launcher.require(all(entry["source_id"] == source_id for entry in physical), "critical reference locator changed source")
    blind.verify_locations(physical, sources)


def reconstruct_reference(seal, readers, coordinator, packet, resolver, sources):
    """Prove complete reader coverage and derive the exact single-origin closure."""
    ref_readers = [{**record, "reader_id": payload["reader_id"]}
                   for record, payload in zip(seal["readers"], readers, strict=True)]
    packet_ref = seal["disputes"]["packet"]
    cases = packet["cases"]
    launcher.require(coordinator["readers"] == ref_readers and coordinator["disputes"] == packet_ref
                     and resolver["disputes_sha256"] == packet_ref["sha256"]
                     and packet["scope_sha256"] == launcher.SCOPE_SHA
                     and packet["sources_csv_sha256"] == launcher.SOURCES_SHA
                     and packet.get("outputs_observed", False) is False
                     and set(cases) == set(coordinator["dispute_mappings"]) == set(resolver["decisions"]),
                     "critical reference dispute receipts do not bind the complete neutral case manifest")
    raw = {(record["file"], source_id, index): anchor
           for record, reader in zip(ref_readers, readers, strict=True)
           for source_id, source in reader["sources"].items() for index, anchor in enumerate(source["anchors"])}
    for (_, source_id, _), anchor in raw.items():
        sealed_location_list(anchor["locators"], source_id, sources)
    used, consensus_origins, dispositions, expected = set(), set(), set(), {}

    def source_claims(group, *, consensus=False):
        source_id = group["source_id"]
        refs = [(item["reader_file"], source_id, item["anchor_index"]) for item in group["source_claims"]]
        launcher.require(bool(refs) and len(set(refs)) == len(refs) and all(type(key[2]) is int for key in refs)
                         and set(refs) <= set(raw) - consensus_origins,
                         "critical reference repeats a claim within its case or invents a reader claim")
        if consensus:
            consensus_origins.update(refs)
        used.update(refs)
        return refs

    def add_anchor(source_id, anchor, anchor_id, status, *, kind, reference_id, anchor_index):
        launcher.require(anchor_id not in expected, "critical reference repeats an anchor identifier")
        derived = {**anchor, "anchor_id": anchor_id, "priority": "high", "status": status,
                   "lineage": [{"kind": kind, "id": reference_id, "anchor_index": anchor_index}]}
        signature = (source_id, derived["leaf"], derived["view"], blind.normalized(derived["scope"]),
                     blind.normalized(derived["horizon"] or ""),
                     *(tuple(sorted(map(blind.normalized, derived.get(field, []))))
                       for field in ("material_conditions", "material_qualifiers")))
        launcher.require(signature not in dispositions, "critical reference repeats a final material disposition")
        dispositions.add(signature)
        sealed_location_list(derived["locators"], source_id, sources)
        expected[anchor_id] = source_id, anchor_terms(derived)

    for key, group in coordinator["consensus"].items():
        refs = source_claims(group, consensus=True)
        anchor = group["anchor"]
        launcher.require(len(refs) == len(ref_readers) and {ref[0] for ref in refs} == {r["file"] for r in ref_readers}
                         and all(raw[ref]["status"] == "supported" and
                                 material_signature(raw[ref]) == material_signature(anchor) for ref in refs)
                         and anchor["anchor_id"] == key and anchor["priority"] == "high" and anchor["status"] == "supported",
                         "critical consensus requires matching material terms from both readers; otherwise use the resolver")
        add_anchor(group["source_id"], anchor, key, "supported", kind="consensus", reference_id=key, anchor_index=0)

    for key, group in coordinator["dispute_mappings"].items():
        source_claims(group)
        source_id, case, decision = group["source_id"], cases[key], resolver["decisions"][key]
        launcher.require(case["source_id"] == source_id and blind.text_field(decision["reason"]),
                         "critical reference resolver disposition lacks a reason or changes source")
        sealed_location_list(case["source_locators"], source_id, sources)
        sealed_location_list(decision["locators"], source_id, sources)
        status, anchors = decision["status"], decision["anchors"]
        launcher.require(status in {"supported", "rejected", "unresolved"} and isinstance(anchors, list)
                         and bool(anchors) == (status != "rejected"), "critical reference resolver anchors do not match the disposition")
        for index, anchor in enumerate(anchors):
            bits = ["task23-reference-resolver-anchor-v1", launcher.SCOPE_SHA, key, index]
            anchor_id = sha256(json.dumps(bits, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            add_anchor(source_id, anchor, anchor_id, status, kind="resolver", reference_id=key, anchor_index=index)
    launcher.require(used == set(raw), "critical reference omits an initial reader claim from consensus or disputes")
    return expected


def source_catalog(root, scope):
    return {row["source_id"]: {
        "firm": row["firm"], "title": row["title"], "snapshot_characters": row["rendered_chars"],
        "snapshot_sha256": row["archived_analyze_geometry"]["text_snapshot_sha256"],
        "snapshot": str(root / "adjudication" / "sources" / f"{row['source_id']}.txt"),
        "pages": {str(page): {} for page in row["archived_analyze_geometry"]["selected_physical_pages"]},
    } for row in scope["selected_sources"]}


def load_trial(root, pins):
    launcher.require(pins["scope"] == launcher.SCOPE_SHA
                     and launcher.digest(Path(__file__).resolve()) == pins["scorer"]
                     and launcher.digest(Path(blind.__file__).resolve()) == TASK22_SCORER_SHA,
                     "the scored scope, reviewed scorer or inherited Task 22 scorer digest differs")
    scope, _, _ = launcher.verified_scope(root)
    sources = source_catalog(root, scope)
    anchors = load_reference(root, scope, pins["reference"], sources)
    terminal = launcher.verify_completed(root, *(pins[key] for key in ("approval", "launcher", "outcome")))
    marker = root / "live"
    runtime = launcher.task22.read_private_file(marker / launcher.RUNTIME, terminal["runtime_sha256"])
    snapshots, results = {}, {}
    for source_id, source in sources.items():
        launcher.require(Path(source_id).name == source_id, "invalid source identifier")
        data = blind.private_bytes(marker / "work" / source_id / "snapshot.txt", source["snapshot_sha256"])
        launcher.require(len(data.decode()) == source["snapshot_characters"], "sealed snapshot character count differs")
        snapshots[source_id] = data
        source["pages"] = {page: {field: image[field] for field in ("path", "sha256")}
                           for page, image in runtime["image_pins"][source_id].items()}
    for arm in ARMS:
        arm_root = Path(runtime["routing"]["root_by_arm"][arm])
        path = arm_root / "live" / launcher.LAYOUT / "reconciled" / "results.json"
        data = blind.private_bytes(path, terminal["arms"][arm]["results_sha256"])
        results[arm] = launcher.mixed.rc.load_results(data.decode())
    tasks, rows, markdown_ranges = blind.row_frames(results, sources)
    rubric = {"rules": scope["preregistered_decision_rules"], "support": blind.review.RUBRIC,
              "a": blind.PHASE_A_RULES, "m": MATCH_RULES, "b": blind.PHASE_B_RULES, "scorer": pins["scorer"]}
    return blind.Trial(root, pins, sha256(blind.encode(rubric)).hexdigest(), scope["conventions_sha256"],
                       sources, snapshots, anchors, tasks, rows, markdown_ranges)


def phase_a(trial):
    neutral = {key: {**anchor, "status": "supported"} for key, anchor in trial.anchors.items()}
    packet = blind.phase_a(replace(trial, anchors=neutral))
    packet["instructions"] = blind.review.RUBRIC + "\n" + packet["instructions"]
    for task in packet["tasks"]:
        for key, anchor in task["source_reference"].items():
            anchor["material_qualifiers"] = neutral[key].get("material_qualifiers", [])
    return packet


def phase_match(trial, support):
    groups = defaultdict(list)
    for key, task in trial.tasks.items():
        groups[(task["house"], task["taxonomy_leaf"], task["view"])].append(key)
    tasks, pair_ids = [], {}
    for (house, leaf, view), keys in groups.items():
        for pair in combinations(sorted(keys), 2):
            pair_id = blind.content_hash(["task23-match", pair])
            versions, version_ids = [], {}
            for key in pair:
                task = trial.tasks[key]
                version = version_ids[key] = blind.content_hash(["task23-version", pair_id, key])
                versions.append({"version": version, "claim": support[key]["claim"], "basis": task["basis"],
                                 "call_language": task["call_language"], "retained_evidence": [
                    {**item, "evidence_id": blind.content_hash([version, item["evidence_id"]])}
                    for item in task["retained_evidence"]
                ]})
            pair_ids[pair] = (pair_id, version_ids)
            tasks.append({"blind_id": pair_id, "house": house, "taxonomy_leaf": leaf, "view": view,
                          "versions": sorted(versions, key=lambda item: item["version"])})
    packet = {**blind.base_packet(trial, "M"), "instructions": MATCH_RULES, "judgment_schema": MATCH_SCHEMA,
              "tasks": sorted(tasks, key=lambda item: item["blind_id"])}
    return packet, pair_ids


def phase_b(trial):
    packet, row_ids, evidence_ids = blind.phase_b(trial)
    packet["instructions"] += (
        " For each passage give at least one location that checks the passage itself: an overlapping recorded "
        "Markdown span, a window covering the exact retained quote in its eligible source region, or its "
        "cited physical PDF page and artifact detail. Include separate contextual locations when needed. "
        "If an eligible Markdown passage with no recorded span cannot be located, only a provenance deficiency "
        "or unresolved passage assessment may document a failed_search. Check its complete eligible_search_scopes, "
        "copy those exact scopes to your receipt and explain what you searched and why it failed."
    )
    packet["judgment_schema"] = {**packet["judgment_schema"], "passages": {"retained ID": {
        **blind.WARRANT_SCHEMA["passages"]["retained ID"], "failed_search (optional)": FAILED_SEARCH_SCHEMA,
    }}}
    masked_tasks = {masked: original for original, masked in row_ids.items()}
    for task in packet["tasks"]:
        original = masked_tasks[task["blind_id"]]
        ids = {new: old for old, new in evidence_ids[original].items()}
        for item in task["retained_evidence"]:
            scopes = eligible_search_scopes(trial, original, {**item, "evidence_id": ids[item["evidence_id"]]})
            if scopes:
                item["eligible_search_scopes"] = scopes
    return packet, row_ids, evidence_ids


def eligible_search_scopes(trial, task, evidence):
    if evidence["origin"] != "markdown" or evidence["snapshot_span"] is not None:
        return []
    source = evidence["source_id"]
    file_range = (0, trial.sources[source]["snapshot_characters"])
    candidate_ranges = trial.markdown_ranges.get(task, {}).get(evidence["evidence_id"], (None,))
    return [{"kind": "markdown", "source_id": source, "start": start, "end": end}
            for start, end in sorted({item or file_range for item in candidate_ranges}) if start < end]


def verify_warrant(trial, original_key, evidence_ids, label, task, sources):
    _verify_task22_warrant(label, task, sources)
    original = {evidence_ids[item["evidence_id"]]: item for item in trial.tasks[original_key]["retained_evidence"]}
    for masked, entry in label["passages"].items():
        item, failure = original[masked], entry.get("failed_search")
        ranges = trial.markdown_ranges.get(original_key, {})
        located = blind.supports_location(item, entry["locations"], trial.snapshots, ranges)
        if failure is not None:
            launcher.require(set(failure) == set(FAILED_SEARCH_SCHEMA) and blind.text_field(failure["reason"])
                             and entry["assessment"] in {"weak_or_irrelevant", "unresolved"}
                             and entry["deficiency"] in {"provenance", "unresolved"},
                             "a failed passage search requires a provenance or unresolved judgment and explicit reason")
            scopes = eligible_search_scopes(trial, original_key, item)
            launcher.require(bool(scopes) and isinstance(failure["scopes"], list)
                             and sorted(map(blind.encode, failure["scopes"])) == sorted(map(blind.encode, scopes))
                             and not located and not blind.supports_location(item, scopes, trial.snapshots, ranges),
                             "a failed passage search must cover the exact eligible Markdown range without a matching quote")
        launcher.require(located or failure is not None,
                         "warrant passage judgment must locate the retained span, quote window or cited physical PDF page")


def verify_match(trial, pair_ids, label, task, sources):
    launcher.require(set(label) == set(MATCH_SCHEMA), "invalid combined equivalence and coverage judgment")
    _verify_task22_match({key: label[key] for key in blind.MATCH_SCHEMA}, task, sources)
    versions = {version["version"]: version for version in task["versions"]}
    launcher.require(set(label["coverage"]) == set(versions), "coverage proof must assess both directions")
    version_tasks = pair_ids[task["blind_id"]]
    for focal, proof in label["coverage"].items():
        launcher.require(set(proof) == set(COVERAGE_SCHEMA) and proof["verdict"] in COVERAGE_SCHEMA["verdict"]
                         and blind.text_field(proof["explanation"]), "invalid directional coverage assessment")
        other, = set(versions) - {focal}
        original = {blind.content_hash([other, item["evidence_id"]]): item
                    for item in trial.tasks[version_tasks[other]]["retained_evidence"]}
        ids = proof["other_supporting_evidence_ids"]
        launcher.require(isinstance(ids, list) and len(ids) == len(set(ids)) and set(ids) <= set(original)
                         and bool(ids) == (proof["verdict"] == "retained")
                         and (not ids or label["verdict"] == "equivalent"),
                         "directional proof must cite the other equivalent version's exact retained evidence")
        locations = proof["verified_source_locations"]
        blind.verify_locations(locations, sources)
        launcher.require({place["source_id"] for place in locations} <= {
            item["source_id"] for version in versions.values() for item in version["retained_evidence"]
        } and all(blind.supports_location(original[key], locations, trial.snapshots,
                                          trial.markdown_ranges.get(version_tasks[other], {})) for key in ids),
                         "directional proof must locate each retained supporting passage in the original source")


def phase_signature(phase, label):
    if phase == "M":
        return (label["verdict"], {key: (value["verdict"], sorted(value["other_supporting_evidence_ids"]))
                                  for key, value in label["coverage"].items()})
    signature = _task22_signature(phase, label)
    if phase == "B":
        return signature, {key: sorted(map(blind.encode, value["failed_search"]["scopes"]))
                           for key, value in label["passages"].items() if value.get("failed_search") is not None}
    return signature


def source_matches(pair_ids, labels):
    return {pair: {"verdict": labels[packet_id]["verdict"], "coverage": {
                key: labels[packet_id]["coverage"][version]["verdict"] for key, version in versions.items()
            }} for pair, (packet_id, versions) in pair_ids.items()}


def result_key(row):
    return row["source"], row["house"], row["leaf"], row["view"]


def relation(left, right, matches):
    if blind.base_claim(left) != blind.base_claim(right):
        return "distinct"
    if left["task"] == right["task"]:
        return "equivalent"
    key = tuple(sorted((left["task"], right["task"])))
    return matches[key]["verdict"]


def coverage(left, right, matches):
    if result_key(left) != result_key(right):
        return "missing"
    if left["task"] == right["task"]:
        return "retained"
    key = tuple(sorted((left["task"], right["task"])))
    match = matches[key]
    return "unresolved" if match["verdict"] == "unresolved" else match["coverage"][left["task"]]


def aligned_rows(rows, matches, *, evidence_rank=None, unchanged_only=False):
    """Align exact occurrences first, then mutually unique material and evidence counterparts."""
    remaining = {arm: sorted(rows[arm], key=lambda r: (blind.flagged(r), r["id"])) for arm in ARMS}
    control, treatment = (remaining[arm] for arm in ARMS)
    by_task = defaultdict(list)
    for row in treatment:
        by_task[row["task"]].append(row)
    found = [(row, by_task[row["task"]].pop(0)) for row in control if by_task[row["task"]]]
    pairs = []
    if not found and not unchanged_only:
        found = unique_alignment(remaining, matches, evidence_rank)
    while found:
        pairs.extend(found)
        for position, arm in enumerate(ARMS):
            paired_ids = {pair[position]["id"] for pair in found}
            remaining[arm] = [row for row in remaining[arm] if row["id"] not in paired_ids]
        found = [] if unchanged_only else unique_alignment(remaining, matches, evidence_rank)
    return pairs, remaining


def unique_alignment(rows, matches, evidence_rank):
    control, treatment = (rows[arm] for arm in ARMS)
    candidates, ranks = [], (defaultdict(list), defaultdict(list))
    for left in control:
        for right in treatment:
            status = relation(left, right, matches)
            if status != "distinct":
                low, high = evidence_rank(left, right) if evidence_rank is not None else (0, 0)
                candidates.append((left, right, status, low, high))
                ranks[0][left["id"]].append(high)
                ranks[1][right["id"]].append(high)
    return [(left, right) for left, right, status, low, high in candidates if status == "equivalent"
            and all(sum(rank >= low for rank in group) == 1
                    for group in (ranks[0][left["id"]], ranks[1][right["id"]]))]


def passage_key(item):
    return blind.content_hash({field: item[field] for field in ("source_id", "origin", "spans", "snapshot_span", "physical_pages")})


def retained_grounding(trial, task):
    items = trial.tasks[task]["retained_evidence"]
    if not items or any(item["snapshot_span"] is None and not item["physical_pages"] for item in items):
        return None
    return tuple(sorted(passage_key(item) for item in items))


def evidence_ranker(trial, support, warrants, matches):
    groundings = {task: retained_grounding(trial, task) for task in trial.tasks}

    def proven(row):
        ids = set(support[row["task"]]["supporting_evidence_ids"])
        evidence = {item["evidence_id"]: passage_key(item)
                    for item in trial.tasks[row["task"]]["retained_evidence"] if item["evidence_id"] in ids}
        return set(evidence.values()), {key for eid, key in evidence.items() if eid not in row["secondary"]}

    def rank(left, right):
        grounding = groundings[left["task"]]
        if grounding is not None and grounding == groundings[right["task"]]:
            return 4, 4
        old, old_primary = proven(left)
        new, new_primary = proven(right)
        if old_primary & new_primary:
            return 3, 3
        if old & new:
            return 2, 2
        qualified = [(coverage(affected, peer, matches), repair_status(affected, peer, trial, support, warrants))
                     for affected, peer in ((left, right), (right, left)) if blind.flagged(affected)]
        return (int(("retained", "confirmed") in qualified),
                int(any(proof != "missing" and status != "excluded" for proof, status in qualified)))

    return rank


def avoidable_defect(row, warrants):
    """Identify all causes on the affected review row before asking what changed."""
    label = warrants[row["task"]]
    if blind.is_operational(row) or label["genuine_issues"] or not row["reasons"]:
        return "excluded", set()
    evidence = set()
    for reason in row["reasons"]:
        key = reason["evidence_id"]
        if reason["code"] != "checker_unclear" or key not in label["passages"]:
            return "excluded", set()
        item = label["passages"][key]
        assessment, deficiency = item["assessment"], item["deficiency"]
        if ("unresolved" not in (assessment, deficiency) and deficiency != "provenance"
                and assessment not in {"repetition", "weak_or_irrelevant"}):
            return "excluded", set()
        if assessment == "weak_or_irrelevant" and deficiency == "none":
            return "excluded", set()
        evidence.add(key)
    return ("possible" if blind.indeterminate(label) else "confirmed"), evidence


def repair_status(row, peer, trial, support, warrants):
    if blind.flagged(peer) or blind.is_operational(peer):
        return "excluded"
    quality = [support[item["task"]]["verdict"] for item in (row, peer)]
    after = warrants[peer["task"]]
    if ("unsupported" in quality or after["genuine_issues"]
            or any(item["assessment"] == "conflict" or item["deficiency"] in {"weak_support", "provenance"}
                   for item in after["passages"].values())):
        return "excluded"
    status, keys = avoidable_defect(row, warrants)
    before = {item["evidence_id"]: passage_key(item) for item in trial.tasks[row["task"]]["retained_evidence"]}
    later = Counter(passage_key(item) for item in trial.tasks[peer["task"]]["retained_evidence"])
    removed = Counter(before.values()) - later
    if status == "excluded" or not Counter(before[key] for key in keys) <= removed:
        return "excluded"
    if "unresolved" in quality or blind.indeterminate(after):
        return "possible"
    return status


def redundant_status(row, same, opposite, support, warrants, matches):
    status, _ = avoidable_defect(row, warrants)
    if status == "excluded":
        return status
    siblings = [peer for peer in same if peer["id"] != row["id"] and result_key(row) == result_key(peer)]
    surviving = [peer for peer in opposite if support[peer["task"]]["verdict"] != "unsupported"
                 and relation(row, peer, matches) != "distinct" and result_key(row) == result_key(peer)]
    siblings = [relation(row, peer, matches) for peer in siblings]
    coverage_status = []
    for peer in surviving:
        retained = coverage(row, peer, matches)
        if retained != "missing":
            proven = retained == "retained" and support[peer["task"]]["verdict"] == "supported"
            coverage_status.append("confirmed" if proven else "possible")
    if not (set(siblings) & {"equivalent", "unresolved"}) or not coverage_status:
        return "excluded"
    return "confirmed" if status == "confirmed" and "equivalent" in siblings and "confirmed" in coverage_status else "possible"


def redundant_capacity(row, same, opposite, matches):
    """Bound how many surplus instances of this material claim could disappear."""
    own = [(peer, relation(row, peer, matches)) for peer in same if result_key(row) == result_key(peer)]
    other = [(peer, relation(row, peer, matches)) for peer in opposite if result_key(row) == result_key(peer)]
    definite = [peer for peer, judgment in own if judgment == "equivalent"]
    possible = [peer for peer, judgment in own if judgment != "distinct"]
    verified_family = definite + [peer for peer, judgment in other if judgment == "equivalent"]
    consistent = all(relation(left, right, matches) == "equivalent"
                     for left, right in combinations(verified_family, 2))
    low = max(0, len(definite) - sum(j != "distinct" for _, j in other)) if consistent else 0
    high = max(0, len(possible) - sum(j == "equivalent" for _, j in other))
    return low, high, tuple(sorted(peer["id"] for peer in definite))


def savings(trial, support, warrants, matches, pairs, remaining, position, evidence_rank):
    arm, other_arm = ARMS[position], ARMS[1 - position]
    same, opposite = trial.rows[arm], trial.rows[other_arm]
    counted, options, capacities = {}, defaultdict(set), {}
    for pair in pairs:
        row, peer = pair[position], pair[1 - position]
        if not blind.flagged(row):
            continue
        status = repair_status(row, peer, trial, support, warrants)
        if status == "confirmed":
            counted[row["id"]] = "repaired_evidence"
        elif status == "possible":
            options[row["id"]].add(("repair", peer["id"]))
    allocated = Counter()
    uncertain_links = [(row["id"], peer["id"]) for row in remaining[arm] for peer in remaining[other_arm]
                       if relation(row, peer, matches) == "unresolved"]
    uncertain_rows = {left for left, _ in uncertain_links}
    uncertain_peers = {right for _, right in uncertain_links}
    for row in sorted(remaining[arm], key=lambda item: item["id"]):
        if not blind.flagged(row):
            continue
        status = redundant_status(row, same, opposite, support, warrants, matches)
        low, high, family = redundant_capacity(row, same, opposite, matches)
        if status == "confirmed" and allocated[family] < low:
            counted[row["id"]] = "redundant_row"
            allocated[family] += 1
        elif status != "excluded" and high:
            capacities[family] = max(capacities.get(family, 0), high)
            options[row["id"]].add(("surplus", family))
        for peer in remaining[other_arm]:
            if relation(row, peer, matches) == "distinct":
                continue
            repair = repair_status(row, peer, trial, support, warrants)
            if repair != "excluded" and (evidence_rank(row, peer)[1]
                    or row["id"] in uncertain_rows or peer["id"] in uncertain_peers):
                options[row["id"]].add(("repair", peer["id"]))
    options = {row: choices for row, choices in options.items() if row not in counted}
    slots = {choice: [{"id": (choice, index), "choice": choice} for index in range(
                       1 if choice[0] == "repair" else max(0, capacities[choice[1]] - allocated[choice[1]]))]
             for choices in options.values() for choice in choices}
    candidates = [{"id": row, "choices": {choice for choice in choices if slots[choice]}}
                  for row, choices in options.items()]
    possible = largest_matching(candidates, [slot for group in slots.values() for slot in group],
                                lambda row, slot: slot["choice"] in row["choices"])
    return counted, {row["id"] for row in candidates if row["choices"]}, len(possible)


def largest_matching(left, right, is_edge):
    linked = {}

    def augment(row, seen):
        for peer in right:
            key = peer["id"]
            if key in seen or not is_edge(row, peer):
                continue
            seen.add(key)
            if key not in linked or augment(linked[key], seen):
                linked[key] = row
                return True
        return False

    for row in left:
        augment(row, set())
    return {row["id"]: key for key, row in linked.items()}


def maximum_alignments(left, right, edge):
    size = len(largest_matching(left, right, edge))

    def assign(index, available, chosen):
        if len(chosen) == size:
            yield chosen
        elif index < len(left) and len(chosen) + len(left) - index >= size:
            row = left[index]
            for peer in available:
                if edge(row, peer):
                    yield from assign(index + 1, [item for item in available if item["id"] != peer["id"]],
                                      (*chosen, (row, peer)))
            yield from assign(index + 1, available, chosen)

    yield from assign(0, right, ())


def grounding_alignments(trial, matches):
    exact, remaining = aligned_rows(trial.rows, matches, unchanged_only=True)
    eligible = defaultdict(lambda: {arm: [] for arm in ARMS})
    for arm in ARMS:
        for row in remaining[arm]:
            grounding = retained_grounding(trial, row["task"])
            if grounding is not None:
                eligible[result_key(row), grounding][arm].append(row)
    choices = [maximum_alignments(group["control"], group["treatment"],
                                   lambda before, after: relation(before, after, matches) == "equivalent")
               for group in eligible.values() if all(group.values())]
    for extra in product(*choices):
        yield [*exact, *(pair for group in extra for pair in group)]


def exposure_for_alignment(rows, support, matches, continuity):
    def candidates(arm, verdicts):
        return [row for row in rows[arm] if not blind.flagged(row) and support[row["task"]]["verdict"] in verdicts]

    exact_by_treatment = {after["id"]: before for before, after in continuity}
    used = {arm: {pair[position]["id"] for pair in continuity} for position, arm in enumerate(ARMS)}
    old, new = (candidates(arm, {"unsupported"}) for arm in ARMS)
    old = [row for row in old if row["id"] not in used["control"]]
    maybe_old = [row for row in candidates("control", {"unsupported", "unresolved"})
                 if row["id"] not in used["control"]]
    maybe_new = candidates("treatment", {"unsupported", "unresolved"})

    def has_support(row, arm, *, possible):
        verdicts = {"supported", "unresolved"} if possible else {"supported"}
        relations = {"equivalent", "unresolved"} if possible else {"equivalent"}
        return any(peer["id"] != row["id"] or arm == "control" for peer in rows[arm]
                   if support[peer["task"]]["verdict"] in verdicts and relation(row, peer, matches) in relations)

    def lacks_preserved_support(row, *, possible):
        return has_support(row, "control", possible=possible) and not has_support(row, "treatment", possible=not possible)

    def carryover(treatment, control, edge, *, potential, possible_prior=False):
        eligible = [row for row in treatment if not lacks_preserved_support(row, possible=not potential)]
        allowed = {"unsupported", "unresolved"} if possible_prior else {"unsupported"}
        preserved = {row["id"] for row in eligible if row["id"] in exact_by_treatment
                     and not blind.flagged(exact_by_treatment[row["id"]])
                     and support[exact_by_treatment[row["id"]]["task"]]["verdict"] in allowed}
        unmatched = [row for row in eligible if row["id"] not in used["treatment"]]
        return preserved | set(largest_matching(unmatched, control, edge))

    same_material = lambda after, before: relation(before, after, matches) == "equivalent"
    observed = carryover(new, old, same_material, potential=True)
    possible_carryover = carryover(new, maybe_old, lambda after, before: relation(before, after, matches) != "distinct",
                                  potential=True, possible_prior=True)
    guaranteed_carryover = carryover(maybe_new, old, same_material, potential=False)
    regressions = {row["id"] for row in new if row["id"] not in observed}
    return regressions, [len(new) - len(possible_carryover), len(maybe_new) - len(guaranteed_carryover)]


def unsupported_regressions(trial, support, matches):
    cases = [exposure_for_alignment(trial.rows, support, matches, continuity)
             for continuity in grounding_alignments(trial, matches)]
    definite = set.intersection(*(rows for rows, _ in cases))
    observed = [row for row in trial.rows["treatment"] if row["id"] in definite]
    return observed, [min(bounds[0] for _, bounds in cases), max(bounds[1] for _, bounds in cases)]


def anchor_witnesses(support):
    witnesses = defaultdict(set)
    for task, label in support.items():
        if label["verdict"] == "supported":
            for anchor in label["anchor_matches"]:
                witnesses[anchor].add(task)
    return witnesses


def excludes_anchor_capture(task, witnesses, matches):
    verdicts = {matches.get(tuple(sorted((task, witness))), {}).get("verdict") for witness in witnesses}
    return "distinct" in verdicts and "equivalent" not in verdicts


def anchor_options(trial, support, matches):
    witnesses = anchor_witnesses(support)
    return {task["blind_id"]: {key: anchor for key, anchor in task["source_reference"].items()
                               if not excludes_anchor_capture(task["blind_id"], witnesses[key], matches)}
            for task in phase_a(trial)["tasks"]}


def anchor_results(trial, support, matches):
    confirmed = {key for key, item in trial.anchors.items() if item["status"] == "supported"}
    captured, maybe = {}, {}
    options = anchor_options(trial, support, matches)
    for arm in ARMS:
        captured[arm], maybe[arm] = set(), defaultdict(set)
        for row in trial.rows[arm]:
            label = support[row["task"]]
            captured[arm].update(label["anchor_matches"])
            if label["verdict"] == "unresolved":
                for anchor in options[row["task"]]:
                    maybe[arm][anchor].add(row["task"])
    control, treatment = ARMS
    lost = (captured[control] - captured[treatment]) & confirmed
    definite = lost - set(maybe[treatment])
    possible_control_only = {anchor for anchor, ids in maybe[control].items() if ids - maybe[treatment].get(anchor, set())}
    possible = (captured[control] | possible_control_only) - captured[treatment]
    return {"captured": {arm: sorted(value & confirmed) for arm, value in captured.items()},
            "both_missed": sorted(confirmed - captured[control] - captured[treatment]),
            "unresolved_reference": sorted(set(trial.anchors) - confirmed),
            "lost_control_captured_critical": sorted(lost), "possibly_lost": sorted(possible)}, [len(definite), len(possible)]


def warrant_changes(pairs, remaining, warrants):
    changes = defaultdict(list)
    for before, after in pairs:
        old_label, new_label = (warrants[row["task"]] for row in (before, after))
        same, removed, added, unresolved = blind.issue_correspondence(old_label, new_label)
        key = {"source_id": before["source"], "control": before["id"], "treatment": after["id"]}
        for kind, items in (("resolved_issues", removed), ("new_issues", added), ("unresolved_correspondence", unresolved)):
            if items:
                changes[kind].append({**key, "issues": sorted(items)})
        if blind.flagged(before) and not blind.flagged(after) and same:
            changes["still_present_issues_no_longer_flagged"].append({**key, "issues": sorted(same)})
        if not blind.flagged(before) and blind.flagged(after) and same:
            changes["still_present_issues_newly_flagged"].append({**key, "issues": sorted(same)})
    for arm in ARMS:
        for row in remaining[arm]:
            issues = warrants[row["task"]]["genuine_issues"]
            if issues:
                changes[f"{arm}_unmatched_issues"].append({"source_id": row["source"], "row": row["id"],
                                                           "flagged": blind.flagged(row), "issues": issues})
    return dict(changes)


def score(trial, support, warrants, matches):
    active = {row["task"] for arm in ARMS for row in trial.rows[arm]}
    matches = {pair: label for pair, label in matches.items() if set(pair) <= active}
    conflicts = semantic_conflicts(matches)
    if conflicts:
        matches = uncertain_material_families(matches, conflicts)
    rank = evidence_ranker(trial, support, warrants, matches)
    pairs, remaining = aligned_rows(trial.rows, matches, evidence_rank=rank)
    counts = {arm: Counter() for arm in ARMS}
    by_source = {source: {arm: Counter() for arm in ARMS} for source in trial.sources}
    for arm in ARMS:
        for row in trial.rows[arm]:
            key = row["task"]
            metrics = blind.count_row(row, support[key], warrants[key], trial)
            counts[arm].update(metrics)
            by_source[row["source"]][arm].update(metrics)
    cleared, possible_cleared, _ = savings(trial, support, warrants, matches, pairs, remaining, 0, rank)
    added, possible_added, _ = savings(trial, support, warrants, matches, pairs, remaining, 1, rank)
    for arm, affected in zip(ARMS, (cleared, added), strict=True):
        for row in trial.rows[arm]:
            if row["id"] in affected:
                by_source[row["source"]][arm][f"avoidability_{affected[row['id']]}"] += 1
    net = len(cleared) - len(added)
    unsafe, _ = unsupported_regressions(trial, support, matches)
    for row in unsafe:
        by_source[row["source"]]["treatment"]["newly_unflagged_unsupported"] += 1
    anchors, _ = anchor_results(trial, support, matches)
    for key in anchors["lost_control_captured_critical"]:
        by_source[trial.anchors[key]["source_id"]]["treatment"]["lost_control_captured_critical"] += 1
    old_counts, new_counts = (counts[arm] for arm in ARMS)
    delta = {key: new_counts[key] - old_counts[key] for key in sorted(old_counts.keys() | new_counts.keys())}
    observed = {**delta, "avoidable_net_gain": net, "newly_unflagged_unsupported": len(unsafe),
                "lost_control_captured_critical": len(anchors["lost_control_captured_critical"])}
    gates = {key: observed.get(key, 0) >= limit for key, limit in QUALITY_MINIMUM.items()}
    gates.update({key: observed[key] == 0 for key in QUALITY_ZERO})
    intervals, can_pass = joint_sensitivity(trial, support, warrants, matches)
    must_pass = all(intervals[key][0] >= limit for key, limit in QUALITY_MINIMUM.items()) and all(
        intervals[key][1] == 0 for key in QUALITY_ZERO)
    return {
        "decision": "pass" if must_pass else "inconclusive" if can_pass else "fail",
        "gates_at_closed_judgments": gates, "decision_sensitivity_bounds": intervals,
        "joint_pass_feasible": can_pass,
        "contradictory_material_families": [sorted(family) for family in conflicts],
        "counts": counts, "treatment_minus_control": delta, "by_source": by_source,
        "avoidability": {"cleared": dict(sorted(cleared.items())), "added": dict(sorted(added.items())),
                         "cleared_count": len(cleared), "added_count": len(added), "net_gain": net,
                         "possibly_cleared": sorted(possible_cleared), "possibly_added": sorted(possible_added)},
        "newly_unflagged_unsupported": [{"source_id": row["source"], "row": row["id"],
                                        "leaf": row["leaf"], "view": row["view"]} for row in unsafe],
        "anchors": anchors, "paired_rows": len(pairs), "warrant_changes": warrant_changes(pairs, remaining, warrants),
        "unmatched": {arm: [{"row": row["id"], "source_id": row["source"], "leaf": row["leaf"], "view": row["view"],
                             "flagged": blind.flagged(row), "support": support[row["task"]]["verdict"]}
                            for row in remaining[arm]] for arm in ARMS},
    }


QUALITY_MINIMUM = {"avoidable_net_gain": 1, "supported": -1, "supported_long": -1}
QUALITY_ZERO = ("newly_unflagged_unsupported", "lost_control_captured_critical")


def support_choices(trial, task, label, anchor_options):
    """One unresolved version has one shared resolution across its occurrences."""
    launcher.require(label["claim"] is not None,
                     "resolve the unresolved judgment or supply a structured claim before sensitivity analysis")
    yield {**label, "verdict": "unsupported", "supporting_evidence_ids": [], "anchor_matches": {}}
    evidence = {item["evidence_id"]: item["source_id"] for item in trial.tasks[task]["retained_evidence"]}
    for size in range(1, len(evidence) + 1):
        for ids in combinations(evidence, size):
            eligible = {key: [item for item in ids if evidence[item] == anchor["source_id"]]
                        for key, anchor in anchor_options.items()}
            eligible = {key: items for key, items in eligible.items() if items}
            for count in range(len(eligible) + 1):
                for claimed in combinations(eligible, count):
                    yield {**label, "verdict": "supported", "supporting_evidence_ids": list(ids),
                           "anchor_matches": {key: eligible[key] for key in claimed}}


def semantic_conflicts(matches):
    components = {}
    for (left, right), judgment in matches.items():
        if judgment["verdict"] == "equivalent":
            family = components.get(left, {left}) | components.get(right, {right})
            for task in family:
                components[task] = family
    return sorted({frozenset(components[left]) for (left, right), judgment in matches.items()
                   if judgment["verdict"] == "distinct" and right in components.get(left, set())}, key=lambda group: sorted(group))


def uncertain_material_families(matches, conflicts):
    # Keep the signed votes in the locked receipt. None of the contradictory edges
    # can establish an exact material match without an independent reconciliation.
    return {pair: {"verdict": "unresolved", "coverage": dict.fromkeys(pair, "unresolved")}
            if any(set(pair) <= family for family in conflicts) else label for pair, label in matches.items()}


def resolved_matches(matches):
    undecided = [pair for pair, label in matches.items() if label["verdict"] == "unresolved"]
    if not undecided:
        if not semantic_conflicts(matches):
            yield matches
        return
    for verdicts in product(("equivalent", "distinct"), repeat=len(undecided)):
        resolution = {**matches, **{pair: {**matches[pair], "verdict": verdict}
                                   for pair, verdict in zip(undecided, verdicts, strict=True)}}
        if not semantic_conflicts(resolution):
            yield resolution


def conditional_intervals(trial, support, warrants, matches):
    rank = evidence_ranker(trial, support, warrants, matches)
    pairs, remaining = aligned_rows(trial.rows, matches, evidence_rank=rank)
    cleared, _, possible_cleared = savings(trial, support, warrants, matches, pairs, remaining, 0, rank)
    added, _, possible_added = savings(trial, support, warrants, matches, pairs, remaining, 1, rank)
    net = len(cleared) - len(added)
    _, unsafe = unsupported_regressions(trial, support, matches)
    _, critical = anchor_results(trial, support, matches)
    overall = long = 0
    for arm, sign in zip(ARMS, (-1, 1), strict=True):
        for row in trial.rows[arm]:
            label = support[row["task"]]
            if label["verdict"] == "supported":
                overall += sign
                long += sign * bool(set(label["supporting_evidence_ids"]) & blind.long_items(trial, row["task"]))
    return {"avoidable_net_gain": [net - possible_added, net + possible_cleared],
            "supported": [overall, overall], "supported_long": [long, long],
            "newly_unflagged_unsupported": unsafe, "lost_control_captured_critical": critical}


def pareto(vectors):
    """Keep only outcomes that can still meet all three additive quality minimums."""
    vectors = sorted(set(vectors), reverse=True)
    best = []
    for candidate in vectors:
        if not any(all(left >= right for left, right in zip(existing, candidate, strict=True)) for existing in best):
            best.append(candidate)
    return best


def joint_sensitivity(trial, support, warrants, matches):
    """Preserve dependencies within exact leaf/view groups and combine feasible totals."""
    compatible_anchors = anchor_options(trial, support, matches)
    witnesses = anchor_witnesses(support)
    by_leaf = defaultdict(lambda: {arm: [] for arm in ARMS})
    for arm in ARMS:
        for row in trial.rows[arm]:
            by_leaf[row["leaf"], row["view"]][arm].append(row)
    frontier = [(0, 0, 0)]
    intervals = {key: [0, 0] for key in (*QUALITY_MINIMUM, *QUALITY_ZERO)}
    for rows in by_leaf.values():
        keys = {row["task"] for arm in ARMS for row in rows[arm]}
        anchors = {key for task in keys for key in compatible_anchors[task]}
        anchors.update(key for task in keys for key in support[task]["anchor_matches"])
        group = replace(trial, rows=rows, tasks={key: trial.tasks[key] for key in keys},
                        anchors={key: trial.anchors[key] for key in anchors})
        group_match = {pair: label for pair, label in matches.items() if set(pair) <= keys}
        unknown = sorted(key for key in keys if support[key]["verdict"] == "unresolved")
        options = [support_choices(group, key, support[key], compatible_anchors[key]) for key in unknown]
        local = None
        feasible = set()
        for values in product(*options):
            resolution = {**support, **dict(zip(unknown, values, strict=True))}
            for matching in resolved_matches(group_match):
                if any(excludes_anchor_capture(task, witnesses[anchor], matching)
                       for task in unknown for anchor in resolution[task]["anchor_matches"]):
                    continue
                bounds = conditional_intervals(group, resolution, warrants, matching)
                if local is None:
                    local = {key: values[:] for key, values in bounds.items()}
                else:
                    for key, (low, high) in bounds.items():
                        local[key] = [min(local[key][0], low), max(local[key][1], high)]
                if all(bounds[key][0] == 0 for key in QUALITY_ZERO):
                    feasible.add(tuple(bounds[key][1] for key in QUALITY_MINIMUM))
        launcher.require(local is not None, "blind material relations have no consistent resolution")
        for key, (low, high) in local.items():
            intervals[key][0] += low
            intervals[key][1] += high
        frontier = pareto(tuple(sum(pair) for pair in zip(prior, current, strict=True))
                          for prior in frontier for current in pareto(feasible))
    return intervals, any(all(value >= limit for value, limit in zip(totals, QUALITY_MINIMUM.values(), strict=True))
                          for totals in frontier)


def adjudicate(trial, action, *, phase_a_sha=None, match_sha=None, phase_b_sha=None, first=None, second=None, third=None):
    verb, phase = (action, None) if action == "score" else action.split("-")
    a_packet = phase_a(trial)
    if action == "prepare-a":
        blind.private_directory(trial.directory)
        blind.private_directory(trial.directory / "coordinator")
        source_dir = blind.private_directory(trial.directory / "sources")
        for key, data in trial.snapshots.items():
            blind.publish_bytes(source_dir / f"{key}.txt", data)
        return {"packet_sha256": blind.publish(blind.phase_path(trial, "A"), a_packet), "tasks": len(a_packet["tasks"])}
    a_digest = blind.verified_packet(trial, a_packet)
    if phase == "a":
        return complete_phase(trial, verb, a_packet, a_digest, first, second, third)
    support = blind.verify_lock(trial, a_packet, a_digest, phase_a_sha)
    m_packet, pair_ids = phase_match(trial, support)
    if action == "prepare-match":
        return blind.stage_release(trial, m_packet, phase_a_sha, publish_packet=True)
    m_digest = blind.stage_release(trial, m_packet, phase_a_sha)
    by_match_id = {pair_id: {version: key for key, version in versions.items()}
                   for pair_id, versions in pair_ids.values()}

    def validate_match(label, task, sources):
        verify_match(trial, by_match_id, label, task, sources)

    with patch.object(blind, "verify_match", validate_match), patch.object(blind, "signature", phase_signature):
        if phase == "match":
            return complete_phase(trial, verb, m_packet, m_digest, first, second, third)
        matched = blind.verify_lock(trial, m_packet, m_digest, match_sha)
    b_packet, row_ids, evidence_ids = phase_b(trial)
    if action == "prepare-b":
        return blind.stage_release(trial, b_packet, phase_a_sha, match_sha, publish_packet=True)
    b_digest = blind.stage_release(trial, b_packet, phase_a_sha, match_sha)
    original_ids = {masked: original for original, masked in row_ids.items()}

    def validate_warrant(label, task, sources):
        original = original_ids[task["blind_id"]]
        verify_warrant(trial, original, evidence_ids[original], label, task, sources)

    with patch.object(blind, "verify_warrant", validate_warrant), patch.object(blind, "signature", phase_signature):
        if phase == "b":
            return complete_phase(trial, verb, b_packet, b_digest, first, second, third)
        labels = blind.verify_lock(trial, b_packet, b_digest, phase_b_sha)
    warrants = {key: {**labels[bid], "passages": {
        old: labels[bid]["passages"][new] for old, new in evidence_ids[key].items()
    }} for key, bid in row_ids.items()}
    report = score(trial, support, warrants, source_matches(pair_ids, matched))
    digest = blind.publish(blind.coordinator(trial) / "score.json", {"schema_version": 1, "pins": trial.pins,
                           "phase_a_sha256": phase_a_sha, "match_sha256": match_sha, "phase_b_sha256": phase_b_sha,
                           **report})
    return {"score_sha256": digest, "decision": report["decision"]}


def complete_phase(trial, verb, packet, packet_sha, first, second, third):
    launcher.require(first is not None and second is not None, "both exact independent reader receipts are required")
    if verb == "close":
        return {"lock_sha256": blind.publish_lock(trial, packet, packet_sha, first, second, third)}
    lock = blind.lock_path(trial, packet["phase"])
    launcher.require(not lock.exists() and not lock.is_symlink(), "a locked phase cannot release disputes")
    _, _, data, disputes = blind.reader_pair(trial, packet, packet_sha, first, second)
    digest = sha256(blind.encode(disputes)).hexdigest()
    release, receipt = blind.dispute_release(trial, disputes, digest, data)
    blind.publish(release, receipt)
    return {"dispute_packet_sha256": blind.publish(blind.dispute_path(trial, packet["phase"]), disputes),
            "disputed_rows": len(disputes["tasks"])}


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    actions = tuple(f"{verb}-{phase}" for phase in ("a", "match", "b") for verb in ("prepare", "disputes", "close"))
    parser.add_argument("action", choices=(*actions, "score"))
    for name in PIN_NAMES:
        parser.add_argument(f"--{name}-sha256", required=True, type=blind.sha256_arg)
    for name in ("phase-a", "match", "phase-b"):
        parser.add_argument(f"--{name}-sha256", type=blind.sha256_arg)
    for name in ("first", "second", "third"):
        parser.add_argument(f"--{name}", nargs=2, metavar=("FILE", "SHA256"))
    args = parser.parse_args(argv)
    try:
        root = launcher.prior.private_root(launcher.ROOT)
        pins = {name: getattr(args, f"{name}_sha256") for name in PIN_NAMES}
        trial = load_trial(root, pins)
        answer = adjudicate(trial, args.action, phase_a_sha=args.phase_a_sha256, match_sha=args.match_sha256,
                            phase_b_sha=args.phase_b_sha256, first=args.first, second=args.second, third=args.third)
        print(json.dumps(answer))
    except (OSError, ValueError, KeyError, TypeError, launcher.prior.RecordingError) as error:
        print(f"Task 23 adjudication stopped ({type(error).__name__}).", file=sys.stderr)
        if isinstance(error, launcher.prior.ComparisonError):
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
