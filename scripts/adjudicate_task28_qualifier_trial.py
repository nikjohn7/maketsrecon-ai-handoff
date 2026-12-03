"""Prepare arm-blind review packets and bind locked judgments to Task 28 receipts."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import secrets
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import results as rc
from scripts import score_task24_qualifier_pilot as base
from scripts.score_task28_qualifier_trial import normalize_grades

ROOT = base.pilot.REPO.parent / "private-controls/task28/20261203-replicated-qualifier-trial-v2"
SCORING = ROOT / "scoring"
require = base.require
CALL_EVIDENCE = {"quote_not_found", "quote_not_found_visual", "visual_locator_missing", "evidence_check_failed"}


def candidate_wording(candidate):
    return {"asset": candidate.sub_asset_raw, "proposed_leaf": candidate.sub_asset_class,
            "view": candidate.view, "claim": candidate.reasoning, "quotes": list(candidate.evidence_spans),
            "scope": candidate.scope, "horizon": candidate.horizon, "cited_pages": list(candidate.cited_pages),
            "locator": candidate.locator_text, "part": candidate.chunk.chunk_id}


def collect_arm(result, receipt, output, sources, packets, salt):
    aliases = {s["source_id"]: s["source_alias"] for s in sources}
    chunks = {s["source_alias"]: {c["chunk_id"]: i for i, c in enumerate(s["archived_analyze_geometry"]["chunks"])}
              for s in sources}
    documents = {d.document_version_id: aliases[d.source_id] for d in result.documents}
    candidates = {c.candidate_id: c for c in result.candidates}
    calls = {c.call_id: c for c in result.validated_calls}
    passages = {p.passage_id: p for p in result.passages}
    open_multiview = {decision.decision_id for decision in result.decisions
                      if len({member.view for member in decision.members}) > 1}
    arm = {"rows": [], "taxonomy_no_match": [], "qualifier_placements": [], "diagnostics": []}
    occurrences = Counter()

    def blind(alias, kind, content):
        version = base.opaque_id(salt, alias, kind, content)
        occurrences[version] += 1
        key = base.opaque_id(salt, version, occurrences[version])
        packets[alias][kind][key] = content
        return key

    def event(alias, kind, event_id, **fields):
        arm["diagnostics"].append({"source_alias": alias, "kind": kind, "id": event_id, **fields})

    by_multiview = defaultdict(set)
    for candidate in candidates.values():
        alias = documents[candidate.document_version_id]
        if candidate.conflict:
            event(alias, "conflict_marked_candidate", candidate.candidate_id)
        if candidate.taxonomy_match != "none" and candidate.sub_asset_class:
            by_multiview[alias, candidate.sub_asset_class].add(candidate.view)
    for (alias, leaf), views in sorted(by_multiview.items()):
        if len(views) > 1:
            event(alias, "multi_view_group", base.opaque_id(salt, alias, leaf), leaf=leaf, views=sorted(views))

    for row in result.results:
        alias = documents[passages[calls[row.lineage.primary_call_id].passage_id].document_version_id]
        require(all(documents[passages[p].document_version_id] == alias for p in row.passage_ids),
                "cross-source row in six-firm trial")
        version = base.row_version(row, passages)
        row_id = blind(alias, "rows", version)
        arm["rows"].append({"row_id": row_id, "source_alias": alias, "asset_leaf": row.sub_asset_class,
                            "review_status": row.review_status, "flagged": row.review_status != "none",
                            "unresolved_conflict": bool(open_multiview.intersection(
                                row.resolution.unresolved_decision_ids))})
        for unit in row.qualifiers:
            require(documents[unit.document_version_id] == alias, "cross-source qualifier")
            placement_id = blind(alias, "qualifier_placements",
                                 {"row_id": row_id, "qualifier": base.qualifier_wording(unit),
                                  "asset_leaf": unit.sub_asset_class, "view": unit.view})
            arm["qualifier_placements"].append({"placement_id": placement_id, "row_id": row_id})
            if unit.target_candidate_id is None:
                receivers = [candidates[calls[c].candidate_id] for c in row.lineage.contributing_call_ids]
                earlier = [c for c in receivers if c.sub_asset_class == unit.sub_asset_class and c.view == unit.view
                           and chunks[alias][c.chunk.chunk_id] < chunks[alias][unit.chunk.chunk_id]]
                if earlier:
                    event(alias, "later_part_attachment", base.opaque_id(salt, row.result_id, rc.to_plain(unit)),
                          placement_id=placement_id, call_parts=sorted({c.chunk.chunk_id for c in earlier}),
                          qualifier_part=unit.chunk.chunk_id, result_id=row.result_id,
                          qualifier_quote=unit.quote, call_evidence=list(earlier[0].evidence_spans))
    for failure in result.failures:
        if failure.reason_code not in CALL_EVIDENCE | {"taxonomy_no_match"}:
            continue
        candidate = candidates[failure.candidate_id]
        alias = documents[candidate.document_version_id]
        wording = candidate_wording(candidate)
        if failure.reason_code == "taxonomy_no_match":
            entry_id = blind(alias, "taxonomy_no_match", wording)
            arm["taxonomy_no_match"].append({"entry_id": entry_id, "source_alias": alias})
        else:
            blind_id = blind(alias, "evidence_failures", {"recorded_reason": failure.reason_code, **wording})
            event(alias, "call_evidence_failure", failure.failure_id, blind_id=blind_id,
                  recorded_reason=failure.reason_code, cause=failure.reason_code)
    for name, digest in receipt["attempt_record_sha256"].items():
        record = base.read_pinned(output / "model-records" / name, digest)
        event(aliases.get(record["source_id"]), "launch", digest, stage=record["stage"])
    require(sum(e["kind"] == "launch" for e in arm["diagnostics"]) == receipt["launches"],
            "launches disagree with verified receipt")
    return arm


def prepare(scope_sha, approval_sha, launcher_sha, outcome_sha):
    from scripts import run_task28_qualifier_trial as trial
    state = trial.verify_completed(ROOT, scope_sha, approval_sha, launcher_sha, outcome_sha)
    scope = base.read_pinned(ROOT / trial.SCOPE, scope_sha)
    own_pin = scope["comparison_files"][str(Path(__file__).resolve())]
    require(own_pin == trial.digest(Path(__file__)), "adjudication script differs from freeze")
    inputs = base.read_pinned(ROOT / trial.REFERENCE_INPUTS, scope["source_inputs_sha256"])["sources"]
    anchors = base.read_pinned(ROOT / trial.REFERENCE, scope["reference_sha256"])["anchors"]
    packets = {s["source_alias"]: {kind: {} for kind in
               ("rows", "taxonomy_no_match", "qualifier_placements", "evidence_failures")} for s in inputs}
    salt = secrets.token_hex(32)
    arms = {}
    for arm in trial.ARMS:
        output = Path(scope["routing"]["root_by_arm"][arm]) / "live" / trial.LAYOUT
        receipt = state["arms"][arm]
        saved = base.read_pinned(output / "reconciled/results.json", receipt["results_sha256"])
        arms[arm] = collect_arm(rc.load_results(base.canonical(saved)), receipt, output,
                                scope["selected_sources"], packets, salt)

    def publish(directory):
        primary, coordinator = directory / "primary", directory / "coordinator"
        primary.mkdir(mode=0o700)
        coordinator.mkdir(mode=0o700)
        pins, placements = {}, {}
        for source in inputs:
            alias = source["source_alias"]
            public = {k: dict(sorted(v.items())) for k, v in packets[alias].items()}
            placements[alias] = public.pop("qualifier_placements")
            pins[alias] = base.write_json(primary / f"{alias}.json", {
                "source_alias": alias, "source": source, "anchors": [a for a in anchors if a["source_alias"] == alias],
                **public})
        return base.write_json(coordinator / "key.json", {
            "scope_sha256": scope_sha, "approval_sha256": approval_sha, "launcher_sha256": launcher_sha,
            "outcome_sha256": outcome_sha, "adjudicator_sha256": own_pin, "packet_pins": pins,
            "arms": arms, "anchors": anchors, "placements": placements})

    return base.publish_directory(SCORING, publish)


def get_key(digest):
    data = base.read_pinned(SCORING / "coordinator/key.json", digest)
    require(data["adjudicator_sha256"] == sha256(Path(__file__).read_bytes()).hexdigest(),
            "blind packet tool differs from pinned copy")
    return data


def read_reviews(path, pins, stage):
    answers = {}
    hashes = {}
    base.private_directory(path)
    require({p.name for p in path.glob("*.json")} == {f"{alias}.json" for alias in pins},
            "incomplete source coverage in reader directory")
    fields = ("rows", "taxonomy_no_match", "evidence_failures") if stage == "primary" else ("qualifier_placements",)
    for alias, pin in pins.items():
        packet = base.read_pinned(SCORING / stage / f"{alias}.json", pin)
        data, hashes[alias] = base.read_label(path / f"{alias}.json")
        require(set(data) == {"source_alias", "packet_sha256", *fields} and data["source_alias"] == alias
                and data["packet_sha256"] == pin, "reader submission bound to wrong packet")
        for field in fields:
            require(isinstance(data[field], dict) and set(data[field]) == set(packet[field]),
                    "reader did not label every packet item")
        locs = {k: {key: alias for key in data[k]} for k in fields if k != "evidence_failures"}
        normalize_grades(deepcopy({k: data[k] for k in locs}),
                         {a["anchor_id"]: a for a in packet.get("anchors", [])}, locs)
        if stage == "primary":
            classes = {}
            for key, row in packet["rows"].items():
                claim = data["rows"][key]["claim_class"]
                domain = row["asset_leaf"], row["view"]
                require(claim is None or classes.setdefault(claim, domain) == domain,
                        "blind claim class crosses a leaf or direction")
            for key, failure in packet["evidence_failures"].items():
                label = data["evidence_failures"][key]
                require(set(label) == {"cause"} and isinstance(label["cause"], str) and label["cause"].strip()
                        and (label["cause"] != "stitched_markdown_table" or failure["part"].startswith("char:")),
                        "invalid call evidence failure cause")
        answers[alias] = {k: data[k] for k in fields}
    return answers, hashes


def preserve_agreed(left, right, resolved):
    if left == right:
        require(resolved == left, "resolver changed an agreed judgment")
    elif isinstance(left, dict) and isinstance(right, dict) and isinstance(resolved, dict):
        require(resolved.keys() <= left.keys() | right.keys(), "resolver added a judgment absent from both readers")
        for key in left.keys() & right.keys():
            require(key in resolved, "resolver omitted a judgment from both readers")
            preserve_agreed(left[key], right[key], resolved[key])
    elif isinstance(left, list) and isinstance(right, list) and isinstance(resolved, list):
        for a, b, value in zip(left, right, resolved, strict=True):
            preserve_agreed(a, b, value)


def lock_primary(key_sha, reader_a, reader_b, resolver):
    data = get_key(key_sha)
    pins = data["packet_pins"]
    require(len({p.resolve() for p in (reader_a, reader_b, resolver)}) == 3, "duplicate review directory")
    reviews = [read_reviews(path, pins, "primary") for path in (reader_a, reader_b, resolver)]
    # The resolver can adjudicate disputed labels. Preserve identical judgments.
    for alias, fields in reviews[2][0].items():
        for field, items in fields.items():
            for item, resolved in items.items():
                left, right = (reviews[i][0][alias][field][item] for i in (0, 1))
                preserve_agreed(left, right, resolved)
    lock = base.publish_once(SCORING / "coordinator/primary-lock.json", {
        "key_sha256": key_sha, "submissions": [r[1] for r in reviews], "grades": reviews[2][0]})

    packets = {}
    for alias, primary_sha in data["packet_pins"].items():
        pack = base.read_pinned(SCORING / "primary" / f"{alias}.json", primary_sha)
        packets[alias] = {"source_alias": alias, "source": pack["source"], "rows": pack["rows"],
                          "qualifier_placements": data["placements"][alias], "primary_lock_sha256": lock}
    if (SCORING / "qualifiers").exists():
        qpins = base.verify_qualifier_packets(SCORING / "qualifiers", packets)
    else:
        qpins = base.publish_directory(SCORING / "qualifiers", lambda directory: {
            alias: base.write_json(directory / f"{alias}.json", packet) for alias, packet in packets.items()})
    return base.publish_once(SCORING / "coordinator/qualifier-packets.json",
                             {"primary_lock_sha256": lock, "pins": qpins})


def finish(key_sha, packet_sha, quality_reader):
    from scripts.score_task28_qualifier_trial import score_trial
    data = get_key(key_sha)
    second = base.read_pinned(SCORING / "coordinator/qualifier-packets.json", packet_sha)
    lock = base.read_pinned(SCORING / "coordinator/primary-lock.json", second["primary_lock_sha256"])
    require(lock["key_sha256"] == key_sha, "primary lock refers to different blind packets")
    quality, pins = read_reviews(quality_reader, second["pins"], "qualifiers")
    quality_sha = base.publish_once(SCORING / "coordinator/quality-lock.json", {
        "qualifier_packets_sha256": packet_sha, "grades": quality, "submissions": pins})
    grades = {k: {} for k in ("rows", "taxonomy_no_match", "qualifier_placements")}
    for alias, labels in lock["grades"].items():
        for k in ("rows", "taxonomy_no_match"):
            grades[k].update(labels[k])
        grades["qualifier_placements"].update(quality[alias]["qualifier_placements"])
    for arm in data["arms"].values():
        for e in arm["diagnostics"]:
            if e["kind"] == "call_evidence_failure":
                e["cause"] = lock["grades"][e["source_alias"]]["evidence_failures"][e.pop("blind_id")]["cause"]
                require(isinstance(e["cause"], str) and bool(e["cause"].strip()), "missing evidence failure cause")
    result = score_trial({"documents": list(data["packet_pins"]), "anchors": data["anchors"],
                          "arms": data["arms"], "grades": grades})
    return base.publish_once(SCORING / "coordinator/score.json", {
        "key_sha256": key_sha, "primary_lock_sha256": second["primary_lock_sha256"],
        "quality_lock_sha256": quality_sha, "report": result})


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    p = subs.add_parser("blind")
    for pin in ("scope", "approval", "launcher", "outcome"):
        p.add_argument(f"--{pin}-sha256", required=True)
    p = subs.add_parser("lock-primary")
    p.add_argument("--key-sha256", required=True)
    for path in ("reader-a", "reader-b", "resolver"):
        p.add_argument(f"--{path}", required=True, type=Path)
    p = subs.add_parser("finish")
    p.add_argument("--key-sha256", required=True)
    p.add_argument("--packet-sha256", required=True)
    p.add_argument("--quality-reader", required=True, type=Path)
    args = parser.parse_args()
    if args.action == "blind":
        print(prepare(args.scope_sha256, args.approval_sha256, args.launcher_sha256, args.outcome_sha256))
    elif args.action == "lock-primary":
        print(lock_primary(args.key_sha256, args.reader_a, args.reader_b, args.resolver))
    else:
        print(finish(args.key_sha256, args.packet_sha256, args.quality_reader))


if __name__ == "__main__":
    main()
