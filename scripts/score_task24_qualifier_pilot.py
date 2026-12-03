"""Publish and score Task 24 blind packets offline.

Every reader submission is <source_alias>.json containing source_alias,
packet_sha256 and rows (primary) or units (qualifiers). Give each reader
only their packet and its frozen context. Primary rows have row_id,
support, claim_class (null if ambiguous), and anchors. For each related
anchor, label every required element with a boolean. Claim equivalence
requires the same leaf, view, substantive scope, horizon and limits.
Grade support on attached evidence and frozen context.

Qualifier units have unit_id, material and attachments, mapping each
listed row_id to a boolean for whether the quoted material limit applies
to that exact stance. Do not infer unit materiality from model categories.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import results as rc
from marketsrecon.engine_settings import extract_json
from scripts import run_task24_qualifier_pilot as pilot

ARMS = pilot.ARMS
SUPPORT = ("supported", "unsupported", "unresolved")
STATUSES = ("none", "review", "strong_review")
require = pilot.require
read_pinned = pilot.task22.read_private_file
private_directory = pilot.prior.private_root


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def opaque_id(salt, *content):
    return sha256(canonical((salt, content)).encode()).hexdigest()[:24]


def write_json(path, data):
    pilot.atomic_json(path, data)
    return pilot.digest(path)


def publish_once(path, data):
    with tempfile.TemporaryDirectory(prefix=".receipt-", dir=path.parent) as scratch:
        candidate = Path(scratch) / "receipt.json"
        write_json(candidate, data)
        try:
            os.link(candidate, path)
        except FileExistsError:
            pass
    recorded, digest = read_label(path)
    require(recorded == data, "a different receipt already exists for this scoring stage")
    pilot.prior.sync_directory(path.parent)
    return digest


def read_label(path):
    require(path.is_file() and path.resolve() == path and path.stat().st_uid == os.getuid()
            and stat.S_IMODE(path.stat().st_mode) == 0o600, "missing or invalid owner-only review file")
    content = path.read_bytes()
    return json.loads(content, object_pairs_hook=rc._no_duplicate_keys,
                      parse_constant=rc._reject_constant), sha256(content).hexdigest()


def publish_directory(destination, write):
    require(not destination.exists() and not destination.is_symlink(), "scoring stage already published")
    scratch = Path(tempfile.mkdtemp(prefix=".scoring-", dir=destination.parent))
    try:
        result = write(scratch)
        pilot.prior.sync_directory(scratch)
        scratch.rename(destination)
        pilot.prior.sync_directory(destination.parent)
        return result
    finally:
        if scratch.exists():
            shutil.rmtree(scratch)


def unique_sorted(items):
    return [json.loads(item) for item in sorted({canonical(item) for item in items})]


def qualifier_wording(unit):
    return {"wording": unit.quote, "origin": unit.evidence_origin, "physical_page": unit.physical_page,
            "character_span": rc.to_plain(unit.char_span)}


def row_version(row, passages):
    evidence = []
    wording = set()
    for passage_id in row.passage_ids:
        passage = passages[passage_id]
        wording.add(passage.reasoning)
        loc = passage.locator
        physical = loc.pages if passage.match_basis in {"whole_page", "columns", "pdf_read"} else loc.found_pages
        evidence.append({"quotes": list(passage.spans), "origin": passage.evidence_origin,
                         "character_span": rc.to_plain(loc.char_span), "physical_pages": list(physical),
                         "cited_pages": list(loc.cited_pages)})
    for unit in row.qualifiers:
        evidence.append({"quotes": [unit.quote], "origin": unit.evidence_origin,
                         "character_span": rc.to_plain(unit.char_span),
                         "physical_pages": [] if unit.physical_page is None else [unit.physical_page],
                         "cited_pages": []})
    return {"asset_leaf": row.sub_asset_class, "view": row.view, "scope": row.scope, "horizon": row.horizon,
            "claim_wording": sorted(value for value in wording if value), "evidence": unique_sorted(evidence)}


def public_anchor(anchor):
    elements = ["asset_scope", "direction"]
    if anchor["horizon"] is not None:
        elements.append("horizon")
    elements.extend(f"material_limit_{index}" for index in range(1, len(anchor["material_limits"]) + 1))
    return {
        **{key: anchor[key] for key in ("anchor_id", "asset_leaf", "asset_scope", "direction",
                                       "horizon", "material_limits")},
        "evidence": [{key: proof.get(key) for key in ("element", "quote", "physical_page", "char_start", "char_end")}
                     for proof in anchor["evidence"]],
        "required_elements": elements,
    }


def raw_counts(output, receipt):
    counts = Counter()
    for filename, sha in receipt["attempt_record_sha256"].items():
        record = read_pinned(output / "model-records" / filename, sha)
        if record["stage"] != "analyze" or record["status"] != "success":
            continue
        counts["successful_analyze_records"] += 1
        payload = record.get("raw_response_json")
        if not isinstance(payload, dict):
            try:
                payload = json.loads(extract_json(record.get("response_text") or ""))
            except ValueError:
                payload = None
        if not isinstance(payload, dict) or not isinstance(payload.get("candidates"), list):
            counts["unreadable_successful_analyze_records"] += 1
            continue
        for mode, proposals in (("inline", payload["candidates"]), ("qualifier_only", payload.get("qualifier_only", []))):
            if not isinstance(proposals, list):
                counts["malformed_raw_qualifier_fields"] += 1
                continue
            for proposal in proposals:
                units = proposal.get("qualifiers", []) if isinstance(proposal, dict) else None
                if not isinstance(units, list):
                    counts["malformed_raw_qualifier_fields"] += 1
                    continue
                for unit in units:
                    if (isinstance(unit, dict) and set(unit) == {"kind", "quote"}
                            and all(isinstance(value, str) and value.strip() for value in unit.values())):
                        counts[mode] += 1
                    else:
                        counts["malformed_raw_qualifier_fields"] += 1
    return {key: counts[key] for key in ("successful_analyze_records", "unreadable_successful_analyze_records",
                                         "malformed_raw_qualifier_fields", "inline", "qualifier_only")}


def build_packets(arms, sources, anchor_seal, raw):
    salt = secrets.token_hex(32)
    aliases = {source["source_id"]: source["source_alias"] for source in sources}
    rows, qualifiers = defaultdict(dict), defaultdict(dict)
    role_key = {}
    for arm, result in arms.items():
        documents = {d.document_version_id: aliases[d.source_id] for d in result.documents}
        calls = {c.call_id: c for c in result.validated_calls}
        passages = {p.passage_id: p for p in result.passages}
        arm_rows, arm_units, on_rows = [], [], set()

        def qualifier_id(unit):
            alias = documents[unit.document_version_id]
            content = {**qualifier_wording(unit), "asset_leaf": unit.sub_asset_class, "view": unit.view}
            blind_id = opaque_id(salt, "qualifier", alias, content)
            qualifiers[alias].setdefault(blind_id, {"unit_id": blind_id, **content, "row_ids": set()})
            return blind_id

        for row in result.results:
            primary = passages[calls[row.lineage.primary_call_id].passage_id]
            alias = documents[primary.document_version_id]
            require(all(documents[passages[p].document_version_id] == alias for p in row.passage_ids),
                    "row evidence crosses the frozen source boundary")
            content = row_version(row, passages)
            row_id = opaque_id(salt, "row", alias, content)
            rows[alias][row_id] = {"row_id": row_id, **content}
            arm_rows.append({"row_id": row_id, "source_alias": alias, "result_id": row.result_id,
                             "ordinal": row.output_ordinal, "review_status": row.review_status})
            for unit in row.qualifiers:
                require(documents[unit.document_version_id] == alias, "qualifier crosses the frozen source boundary")
                unit_id = qualifier_id(unit)
                qualifiers[alias][unit_id]["row_ids"].add(row_id)
                on_rows.add(unit)
                arm_units.append({"unit_id": unit_id, "row_id": row_id})

        on_failures = {unit for failure in result.failures for unit in failure.qualifiers}
        accepted = result.validated_qualifiers
        require(on_rows | on_failures == set(accepted), "accepted qualifiers and authoritative destinations differ")
        role_key[arm] = {
            "rows": arm_rows, "attachments": arm_units,
            "accepted_ids": sorted(qualifier_id(unit) for unit in accepted),
            "qualifier_accounting": {
                "recorded_emitted_minimum": raw[arm]["inline"] + raw[arm]["qualifier_only"],
                "recorded_emitted_complete": not (raw[arm]["unreadable_successful_analyze_records"]
                                                  or raw[arm]["malformed_raw_qualifier_fields"]),
                "recorded_raw_details": raw[arm],
                "authoritative_accepted": len(accepted),
                "authoritative_accepted_on_final_rows": len(on_rows),
                "authoritative_accepted_only_on_failures": len(on_failures - on_rows),
                "authoritative_rejected": sum(f.rejected_qualifier is not None for f in result.failures),
                "authoritative_unattached": sum(len(f.qualifiers) for f in result.failures
                                                 if f.reason_code == "qualifier_unattached"),
            },
        }
    for versions in qualifiers.values():
        for unit in versions.values():
            unit["row_ids"] = sorted(unit["row_ids"])

    def ordered(versions):
        return {alias: [by_id[item] for item in sorted(by_id)] for alias, by_id in versions.items()}

    anchors = defaultdict(list)
    for anchor in anchor_seal["anchors"]:
        anchors[anchor["source_alias"]].append(public_anchor(anchor))
    return ordered(rows), ordered(qualifiers), anchors, role_key


def blind(args):
    root = pilot.ROOT
    pilot.private_root(root)
    path = Path(__file__).resolve()
    scope = read_pinned(root / pilot.SCOPE, args.scope_sha256)
    require(scope["reference_sha256"] == args.reference_sha256
            and scope["comparison_files"].get(str(path)) == args.scorer_sha256 == pilot.digest(path),
            "reference or scorer differs from its pre-dispatch scope pin")
    state = pilot.verify_completed(root, args.scope_sha256, args.approval_sha256,
                                   args.launcher_sha256, args.outcome_sha256)
    seal = read_pinned(root / pilot.REFERENCE, args.reference_sha256)
    inputs = read_pinned(root / pilot.REFERENCE_INPUTS, scope["source_inputs_sha256"])
    arms, raw = {}, {}
    for arm, receipt in state["arms"].items():
        output = Path(scope["routing"]["root_by_arm"][arm]) / "live" / pilot.LAYOUT
        saved = read_pinned(output / "reconciled/results.json", receipt["results_sha256"])
        arms[arm] = rc.load_results(canonical(saved))
        raw[arm] = raw_counts(output, receipt)
    rows, units, anchors, role_key = build_packets(arms, scope["selected_sources"], seal, raw)
    provenance = {item: getattr(args, item) for item in ("scope_sha256", "reference_sha256", "approval_sha256",
                                                       "launcher_sha256", "outcome_sha256", "scorer_sha256")}
    provenance["source_inputs_sha256"] = scope["source_inputs_sha256"]
    provenance["authoritative_results_sha256"] = {arm: receipt["results_sha256"]
                                                   for arm, receipt in state["arms"].items()}

    def publish(staging):
        primary, coordinator = staging / "primary", staging / "coordinator"
        primary.mkdir(mode=0o700)
        coordinator.mkdir(mode=0o700)
        pins = {}
        for source in inputs["sources"]:
            alias = source["source_alias"]
            context = {"markdown_snapshot": source["markdown_snapshot"], "selected_physical_pages": [
                {key: item[key] for key in ("path", "sha256", "physical_page")}
                for item in source["selected_physical_pages"]
            ]}
            pins[alias] = write_json(primary / f"{alias}.json", {
                "schema_version": 1, "source_alias": alias, "context": context,
                "anchors": anchors[alias], "rows": rows.get(alias, []),
            })
        receipt_sha = write_json(coordinator / "primary.json", {
            "schema_version": 1, "provenance": provenance, "primary_packet_sha256": pins,
            "arm_key": role_key, "qualifier_versions": units,
        })
        return {"primary_packet_sha256": pins, "primary_receipt_sha256": receipt_sha}

    return publish_directory(root / "scoring", publish)


def exact_items(items, id_key, expected):
    require(isinstance(items, list) and all(isinstance(item, dict) for item in items), "review items must be objects")
    by_id = {item[id_key]: item for item in items}
    require(len(by_id) == len(items) and set(by_id) == set(expected), "review is missing exact IDs or repeats one")
    return by_id


def validate_primary(packet, payload):
    rows = exact_items(payload["rows"], "row_id", (item["row_id"] for item in packet["rows"]))
    anchors = {item["anchor_id"]: item for item in packet["anchors"]}
    domains = {}
    for row in packet["rows"]:
        item = rows[row["row_id"]]
        require(set(item) == {"row_id", "support", "claim_class", "anchors"} and item["support"] in SUPPORT
                and isinstance(item["anchors"], dict) and set(item["anchors"]) <= set(anchors),
                "invalid support or sealed-anchor review domain")
        claim = item["claim_class"]
        require(claim is None or isinstance(claim, str) and bool(claim.strip()), "invalid claim class")
        if claim is not None:
            domain = (row["asset_leaf"], row["view"])
            require(domains.setdefault(claim, domain) == domain, "claim class crosses exact leaf or view")
        for anchor_id, elements in item["anchors"].items():
            anchor = anchors[anchor_id]
            require(row["asset_leaf"] == anchor["asset_leaf"] and isinstance(elements, dict)
                    and set(elements) == set(anchor["required_elements"])
                    and all(type(value) is bool for value in elements.values()), "sealed-element domain differs")
    return rows


def validate_qualifiers(packet, payload):
    units = exact_items(payload["units"], "unit_id", (item["unit_id"] for item in packet["units"]))
    for unit in packet["units"]:
        item = units[unit["unit_id"]]
        require(set(item) == {"unit_id", "material", "attachments"} and type(item["material"]) is bool
                and isinstance(item["attachments"], dict) and set(item["attachments"]) == set(unit["row_ids"])
                and all(type(value) is bool for value in item["attachments"].values()),
                "qualifier review must grade every exact unit and attachment")
    return units


def review_labels(directory, packets, expected, validate, items_key):
    directory = private_directory(directory)
    require({path.name for path in directory.glob("*.json")} == {f"{alias}.json" for alias in expected},
            "review directory differs from the frozen source aliases")
    labels, pins = {}, {}
    for alias, packet_sha in expected.items():
        payload, pins[alias] = read_label(directory / f"{alias}.json")
        require(set(payload) == {"source_alias", "packet_sha256", items_key}
                and payload["source_alias"] == alias and payload["packet_sha256"] == packet_sha,
                "review disagrees with its source and packet receipt")
        labels[alias] = validate(packets[alias], payload)
    return labels, pins


def coordinator(args):
    pilot.private_root(pilot.ROOT)
    scoring = private_directory(pilot.ROOT / "scoring")
    receipt = read_pinned(scoring / "coordinator/primary.json", args.primary_receipt_sha256)
    require(receipt["schema_version"] == 1
            and receipt["provenance"]["scorer_sha256"] == pilot.digest(Path(__file__).resolve()),
            "scorer differs from the frozen receipt")
    packets = {alias: read_pinned(scoring / "primary" / f"{alias}.json", sha)
               for alias, sha in receipt["primary_packet_sha256"].items()}
    return scoring, receipt, packets


def qualifier_packets(primary_packets, receipt):
    return {alias: {
        "schema_version": 1, "source_alias": alias, "context": packet["context"], "rows": packet["rows"],
        "units": receipt["qualifier_versions"].get(alias, []),
    } for alias, packet in primary_packets.items()}


def verify_qualifier_packets(directory, expected):
    private_directory(directory)
    pins = {}
    for alias, packet in expected.items():
        found, pins[alias] = read_label(directory / f"{alias}.json")
        require(found == packet, "qualifier packet differs from the frozen coordinator data")
    return pins


def lock_primary(args):
    scoring, receipt, packets = coordinator(args)
    expected = receipt["primary_packet_sha256"]
    dirs = {"reader_a": args.reader_a, "reader_b": args.reader_b, "adjudicated": args.adjudicated}
    require(len({private_directory(path) for path in dirs.values()}) == 3,
            "two independent reader directories and separate adjudication are required")
    reviewed, pins = {}, {}
    for role, directory in dirs.items():
        reviewed[role], pins[role] = review_labels(directory, packets, expected, validate_primary, "rows")
    lock = {"schema_version": 1, "primary_receipt_sha256": args.primary_receipt_sha256,
            "primary_packet_sha256": expected, "review_labels_sha256": pins, "reviews": reviewed}
    lock_path = scoring / "coordinator/primary-lock.json"
    # Require an immutable primary review before the qualifier packets become accessible.
    lock_sha = publish_once(lock_path, lock)

    qualifier_dir = scoring / "qualifiers"
    second_stage = qualifier_packets(packets, receipt)
    if qualifier_dir.exists():
        qualifier_pins = verify_qualifier_packets(qualifier_dir, second_stage)
    else:
        qualifier_pins = publish_directory(qualifier_dir, lambda staging: {
            alias: write_json(staging / f"{alias}.json", packet) for alias, packet in second_stage.items()
        })
    return {"primary_lock_sha256": lock_sha, "qualifier_packet_sha256": qualifier_pins}


def grouped_rows(rows, labels):
    groups, ambiguous = defaultdict(list), []
    for row in rows:
        alias = row["source_alias"]
        claim = labels[alias][row["row_id"]]["claim_class"]
        if claim is None:
            ambiguous.append(row)
        else:
            groups[(alias, claim)].append(row)
    return groups, ambiguous


def compare_pair(left, right, labels):
    left_groups, unmatched_left = grouped_rows(left, labels)
    right_groups, unmatched_right = grouped_rows(right, labels)
    matches, ambiguities = [], []
    for key in sorted(left_groups.keys() | right_groups.keys()):
        a, b = left_groups.get(key, []), list(right_groups.get(key, []))
        unpaired = []
        for row in a:
            index = next((i for i, other in enumerate(b) if other["row_id"] == row["row_id"]), None)
            if index is None:
                unpaired.append(row)
            else:
                matches.append({"left": row, "right": b.pop(index)})
        count = min(len(unpaired), len(b))
        if count and (len(unpaired) > 1 or len(b) > 1):
            ambiguities.append({"source_alias": key[0], "claim_class": key[1],
                                "left": len(unpaired), "right": len(b)})
        matches.extend({"left": a, "right": b} for a, b in zip(unpaired[:count], b[:count], strict=True))
        unmatched_left.extend(unpaired[count:])
        unmatched_right.extend(b[count:])
    changes = Counter((pair["left"]["review_status"], pair["right"]["review_status"]) for pair in matches)
    return {
        "matched": len(matches), "unmatched_left": len(unmatched_left), "unmatched_right": len(unmatched_right),
        "matched_review_status_transitions": {a: {b: changes[a, b] for b in STATUSES} for a in STATUSES},
        "matches": matches, "unmatched_left_rows": unmatched_left, "unmatched_right_rows": unmatched_right,
        "ambiguous_claim_classes": ambiguities,
    }


def arm_metrics(arm, labels, qualifiers):
    support, flags = Counter(), Counter()
    captured, complete, incomplete = set(), set(), []
    for row in arm["rows"]:
        label = labels[row["source_alias"]][row["row_id"]]
        support[label["support"]] += 1
        flags[row["review_status"]] += 1
        missing = {key: [element for element, retained in elements.items() if not retained]
                   for key, elements in label["anchors"].items()}
        if label["support"] == "supported":
            captured.update(key for key, elements in label["anchors"].items()
                            if elements["asset_scope"] and elements["direction"])
            complete.update(key for key, omitted in missing.items() if not omitted)
        if row["review_status"] == "none" and any(missing.values()):
            incomplete.append({**row, "missing_elements": {key: omitted for key, omitted in missing.items() if omitted}})
    attachments = arm["attachments"]
    correct = [item for item in attachments if qualifiers[item["unit_id"]]["material"]
               and qualifiers[item["unit_id"]]["attachments"][item["row_id"]]]
    correct_by_id = Counter(item["unit_id"] for item in correct)
    total_by_id = Counter(item["unit_id"] for item in attachments)
    return {
        "rows": len(arm["rows"]), "support": {key: support[key] for key in SUPPORT},
        "review_flags": flags["review"] + flags["strong_review"],
        "review_status": {key: flags[key] for key in STATUSES},
        "captured_anchor_count": len(captured), "captured_anchors": sorted(captured),
        "complete_anchor_count": len(complete), "complete_anchors": sorted(complete),
        "unflagged_rows_missing_sealed_element_count": len(incomplete),
        "unflagged_rows_missing_sealed_element": incomplete,
        "qualifiers": {
            **arm["qualifier_accounting"],
            "accepted_material": sum(qualifiers[item]["material"] for item in arm["accepted_ids"]),
            "final_attachments": len(attachments), "correct_material_attachments": len(correct),
            "distinct_material_units_with_correct_attachment": len(correct_by_id),
            "distinct_material_units_with_all_final_attachments_correct": sum(
                count == total_by_id[key] for key, count in correct_by_id.items()),
        },
    }


def score(args):
    scoring, receipt, packets = coordinator(args)
    lock = read_pinned(scoring / "coordinator/primary-lock.json", args.primary_lock_sha256)
    require(lock["schema_version"] == 1 and lock["primary_receipt_sha256"] == args.primary_receipt_sha256
            and lock["primary_packet_sha256"] == receipt["primary_packet_sha256"], "primary lock receipt differs")
    second_stage = qualifier_packets(packets, receipt)
    qualifier_pins = verify_qualifier_packets(scoring / "qualifiers", second_stage)
    grades, grade_pins = review_labels(args.qualifier_labels, second_stage, qualifier_pins,
                                       validate_qualifiers, "units")
    qualifiers = {key: grade for units in grades.values() for key, grade in units.items()}

    labels, key = lock["reviews"]["adjudicated"], receipt["arm_key"]
    metrics = {arm: arm_metrics(key[arm], labels, qualifiers) for arm in ARMS}
    captured = {arm: set(data["captured_anchors"]) for arm, data in metrics.items()}
    comparisons = {f"{a}/{b}": {
        **compare_pair(key[a]["rows"], key[b]["rows"], labels),
        "anchors_only_left": sorted(captured[a] - captured[b]),
        "anchors_only_right": sorted(captured[b] - captured[a]),
        "different_captured_anchor_count": len(captured[a] ^ captured[b]),
    } for a, b in combinations(ARMS, 2)}
    repeatability = {}
    for field in ("captured_anchor_count", "complete_anchor_count", "review_flags", "rows",
                  "supported", "unsupported", "unresolved"):
        values = {arm: metrics[arm]["support"][field] if field in SUPPORT else metrics[arm][field]
                  for arm in ARMS}
        repeatability[field] = {
            "within_R_absolute_difference": abs(values["R1"] - values["R2"]),
            "within_Q_absolute_difference": abs(values["Q1"] - values["Q2"]),
            "between_Q_minus_R_by_pair": {f"{q}/{r}": values[q] - values[r]
                                           for q in ("Q1", "Q2") for r in ("R1", "R2")},
        }
    report = {
        "schema_version": 1, "provenance": receipt["provenance"], "arms": metrics, "comparisons": comparisons,
        "anchors_captured_by_both_R_and_neither_Q": sorted((captured["R1"] & captured["R2"])
                                                               - (captured["Q1"] | captured["Q2"])),
        "repeatability": repeatability, "primary_receipt_sha256": args.primary_receipt_sha256,
        "primary_lock_sha256": args.primary_lock_sha256, "qualifier_packet_sha256": qualifier_pins,
        "qualifier_labels_sha256": grade_pins,
    }
    path = scoring / "coordinator/score.json"
    return {"score_sha256": publish_once(path, report)}


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    sha_arg = pilot.task22.prior_review.sha256_arg
    command = commands.add_parser("blind")
    for key in ("scope", "reference", "approval", "launcher", "outcome", "scorer"):
        command.add_argument(f"--{key}-sha256", required=True, type=sha_arg)
    for action in ("lock-primary", "score"):
        command = commands.add_parser(action)
        command.add_argument("--primary-receipt-sha256", type=sha_arg, required=True)
        if action == "lock-primary":
            for directory in ("reader-a", "reader-b", "adjudicated"):
                command.add_argument(f"--{directory}", type=Path, required=True)
        else:
            command.add_argument("--primary-lock-sha256", type=sha_arg, required=True)
            command.add_argument("--qualifier-labels", type=Path, required=True)
    args = parser.parse_args(argv)
    handlers = {"blind": blind, "lock-primary": lock_primary, "score": score}
    try:
        print(json.dumps(handlers[args.action](args), sort_keys=True))
    except (pilot.prior.RecordingError, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"Task 24 scoring {args.action} stopped ({type(error).__name__}).", file=sys.stderr)
        if isinstance(error, pilot.prior.ComparisonError):
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
