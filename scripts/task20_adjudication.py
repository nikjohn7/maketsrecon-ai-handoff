"""Create blind final-row review packets and score the four frozen Task 20 gates."""

from __future__ import annotations

from collections import Counter
import re

from marketsrecon import results as rc
from marketsrecon.recording import atomic_json, content_hash
from scripts import task20_sizing as sizing
from scripts.recorded_control import digest, read_json

RUBRIC = """# Final-row review

Read the frozen house conventions and the original sources referenced in the
packet. Review each task on its own merits. The packet contains only distinct
claims and the evidence actually retained on them. It can contain several
versions of a claim with different source evidence. Review every version.

A supported row has an exact retained source anchor that establishes the
current house stance, direction, taxonomy leaf, basis, time horizon and any
material condition needed to interpret the call. Check the source around the
citation for a broader heading, qualification, contrary position, chart
legend or jurisdiction that changes the meaning. For an inferred basis, cite
the grounding inference. For UNCERTAIN, verify the scope and actual
conditional or non-directional statement under the house conventions.
Readable explicit contrary evidence, a materially missing qualification,
mis-scoped asset, unsupported basis or no qualifying retained evidence makes
the row unsupported. If the original evidence is inaccessible, unreadable
or genuinely ambiguous after checking its context, use unresolved.

For every row, write a short source-grounded explanation and document the
locations you checked. Give rendered snapshot offsets or physical PDF pages
and chart, table or section details when applicable. A supported row must
identify the retained evidence items that independently or jointly support
the exact final claim. An item that only shows a displaced view or an
unrelated historical position does not support the final claim.

Two readers work independently. If their verdicts or IDs of supportive
evidence differ, a third independent reader receives the relevant original
blind tasks without the previous verdicts and issues the final judgment.
Any unresolved final judgment is counted separately.
"""

LAYOUT_WORDING = re.compile(
    r"\bchar:\d+-\d+\b|\b(?:fixed[-_ ]width|whole[-_ ]document) (?:arm|layout)\b|\b(?:fixed_width|whole_document)\b",
    re.IGNORECASE,
)


def blind_evidence(passage, document):
    span = passage.locator.char_span
    fields = {
        "source_id": document.source_id,
        "document_version": document.document_version_id,
        "origin": passage.evidence_origin,
        "evidence_kind": passage.evidence_kind,
        "spans": list(passage.spans),
        "interpretation": LAYOUT_WORDING.sub("[source locator]", passage.reasoning),
        "snapshot_span": [span.start, span.end] if span else None,
        "physical_pages": list(passage.locator.pages),
        "cited_pages": list(passage.locator.cited_pages),
        "physically_found_pages": list(passage.locator.found_pages),
        "region": passage.locator.region_label,
    }
    return {**fields, "evidence_id": content_hash(fields)}


def final_frame(results, expected_sources):
    blind_rows = {}
    mapping = {arm: [] for arm in sizing.ARMS}
    for arm in sizing.ARMS:
        result = results[arm]
        documents = {doc.document_version_id: doc for doc in result.documents}
        passages = {passage.passage_id: passage for passage in result.passages}
        sizing.require({d.source_id for d in documents.values()} == set(expected_sources),
                       "complete authoritative results must cover the frozen cohort")
        for row in result.results:
            supporting_call_ids = set(row.lineage.contributing_call_ids)
            evidence = {}
            for key in row.passage_ids:
                passage = passages[key]
                sizing.require(passage.call_id in supporting_call_ids,
                               "retained passage falls outside authoritative contributor lineage")
                item = blind_evidence(passage, documents[passage.document_version_id])
                evidence[item["evidence_id"]] = item
            subject = {
                "house": row.firm_key, "taxonomy_leaf": row.sub_asset_class, "view": row.view,
                "basis": row.basis, "call_language": row.call_language,
                "retained_evidence": [evidence[key] for key in sorted(evidence)],
            }
            key = content_hash([sizing.SEED, subject])
            blind_rows[key] = {"blind_id": key, **subject}
            mapping[arm].append({
                "blind_id": key, "result_id": row.result_id, "result_version": row.result_version,
                "review_flag": row.review_status != "none",
            })
    return [blind_rows[key] for key in sorted(blind_rows)], mapping


def load_completed(root, plan, plan_sha):
    live = root / "live"
    outcome = read_json(live / "outcome.json")
    sizing.require(outcome["status"] == "complete" and outcome["plan_sha256"] == plan_sha
                   and outcome["completed_arms"] == list(sizing.ARMS)
                   and not outcome["incomplete_calls"], "comparison outcomes are incomplete")
    results, hashes = {}, {}
    for arm in sizing.ARMS:
        path = live / arm / "reconciled/results.json"
        expected = outcome["authoritative_result_digests"][arm]
        sizing.require(path.is_file() and not path.is_symlink() and digest(path) == expected,
                       "authoritative result is missing or changed")
        results[arm] = rc.load_results(path.read_text(encoding="utf-8"))
        hashes[arm] = expected
    sources = {row["source_id"]: row for row in plan["selected_sources"]}
    tasks, mapping = final_frame(results, sources)
    referenced_ids = {item["source_id"] for row in tasks for item in row["retained_evidence"]}
    catalog = {
        source_id: {k: row[k] for k in ("title", "firm", "markdown", "pdf", "text_sha256")}
        for source_id, row in sources.items() if source_id in referenced_ids
    }
    return sources, catalog, tasks, mapping, hashes


def publish_frame(root, plan, plan_sha):
    _, catalog, tasks, mapping, hashes = load_completed(root, plan, plan_sha)
    out = root / "adjudication"
    out.mkdir(mode=0o700)
    (out / "coordinator").mkdir(mode=0o700)
    header = {"schema_version": 1, "rubric_sha256": plan["rubric_sha256"],
              "conventions_sha256": plan["conventions_sha256"]}
    atomic_json(out / "blind-frame.json", {**header, "sources": catalog, "tasks": tasks})
    atomic_json(out / "coordinator/crosswalk.json", {
        "plan_sha256": plan_sha, "blind_frame_sha256": digest(out / "blind-frame.json"),
        "authoritative_result_digests": hashes, "rows": mapping,
    })
    return len(tasks)


def verified_frame(root, plan, plan_sha):
    out = root / "adjudication"
    sources, catalog, tasks, mapping, hashes = load_completed(root, plan, plan_sha)
    blind = out / "blind-frame.json"
    frame = read_json(blind)
    crosswalk = read_json(out / "coordinator/crosswalk.json")
    sizing.require(frame == {"schema_version": 1, "rubric_sha256": plan["rubric_sha256"],
                             "conventions_sha256": plan["conventions_sha256"], "sources": catalog, "tasks": tasks}
                   and crosswalk == {"plan_sha256": plan_sha, "blind_frame_sha256": digest(blind),
                                     "authoritative_result_digests": hashes, "rows": mapping},
                   "blind frame or coordinator mapping differs from authoritative results")
    return sources, frame, mapping, digest(blind)


def judgments(path, frame_digest, rubric_digest, tasks):
    value = read_json(path)
    sizing.require(value.get("blind_frame_sha256") == frame_digest and value.get("rubric_sha256") == rubric_digest
                   and isinstance(value.get("reader"), str) and value["reader"].strip()
                   and isinstance(value.get("judgments"), dict)
                   and value["judgments"].keys() == tasks.keys(), "blinded reader receipt or coverage mismatch")
    labels = value["judgments"]
    for key, label in labels.items():
        evidence_ids = {item["evidence_id"] for item in tasks[key]["retained_evidence"]}
        verified = label.get("verified_source_locations")
        support = label.get("supporting_evidence_ids")
        sizing.require(label.get("verdict") in {"supported", "unsupported", "unresolved"}
                       and isinstance(verified, list) and len(verified) > 0
                       and all(isinstance(item, str) and item.strip() for item in verified)
                       and isinstance(label.get("explanation"), str) and bool(label["explanation"].strip())
                       and isinstance(support, list) and all(isinstance(item, str) and item in evidence_ids for item in support)
                       and len(set(support)) == len(support)
                       and bool(support) == (label["verdict"] == "supported"), "invalid blind judgment or evidence references")
    return value["reader"].strip().casefold(), labels


def disputed_tasks(tasks, first, second):
    def decision(label):
        return label["verdict"], set(label["supporting_evidence_ids"])

    return {key: task for key, task in tasks.items() if decision(first[key]) != decision(second[key])}


def two_readers(root, plan, plan_sha, first, second):
    sources, frame, mapping, blind_sha = verified_frame(root, plan, plan_sha)
    tasks = {task["blind_id"]: task for task in frame["tasks"]}
    first_reader, first_labels = judgments(first, blind_sha, plan["rubric_sha256"], tasks)
    second_reader, second_labels = judgments(second, blind_sha, plan["rubric_sha256"], tasks)
    sizing.require(first_reader != second_reader, "two independent first readers are required")
    disputed = disputed_tasks(tasks, first_labels, second_labels)
    return sources, frame, mapping, blind_sha, tasks, (first_reader, second_reader), first_labels, disputed


def publish_disputes(root, plan, plan_sha, first, second):
    _, frame, _, blind_sha, _, _, _, disputed = two_readers(root, plan, plan_sha, first, second)
    path = root / "adjudication/blind-disputes.json"
    sizing.require(not path.exists(), "the blind dispute packet is already frozen")
    atomic_json(path, {**frame, "tasks": list(disputed.values()), "blind_frame_sha256": blind_sha})
    return len(disputed)


def score_rows(mapping, tasks, labels, source_chars):
    counts = {arm: Counter({"supported": 0, "unsupported": 0, "unresolved": 0,
                            "flagged": 0, "supported_above_60000_chars": 0, "final_rows": 0})
              for arm in sizing.ARMS}
    possible_support = Counter()
    possible_long_support = Counter()
    for arm, output in mapping.items():
        signed = 1 if arm == "whole_document" else -1
        for row in output:
            key = row["blind_id"]
            label = labels[key]
            item = tasks[key]
            support = set(label["supporting_evidence_ids"])
            long_items = {entry["evidence_id"] for entry in item["retained_evidence"]
                          if source_chars[entry["source_id"]] > 60_000}
            counts[arm][label["verdict"]] += 1
            counts[arm]["final_rows"] += 1
            counts[arm]["flagged"] += row["review_flag"]
            if label["verdict"] == "supported" and (long_items & support):
                counts[arm]["supported_above_60000_chars"] += 1
            if label["verdict"] == "unresolved":
                possible_support[key] += signed
                if long_items:
                    possible_long_support[key] += signed
    fixed, whole = (counts[arm] for arm in sizing.ARMS)
    delta = {key: whole[key] - fixed[key] for key in whole}
    gates = {
        "supported_delta_at_least_zero": delta["supported"] >= 0,
        "unsupported_delta_at_most_zero": delta["unsupported"] <= 0,
        "flag_delta_at_most_two": delta["flagged"] <= 2,
        "supported_delta_above_60000_chars_at_least_zero": delta["supported_above_60000_chars"] >= 0,
    }

    def sensitivity(base, possible):
        return [base + sum(min(0, change) for change in possible.values()),
                base + sum(max(0, change) for change in possible.values())]

    return {
        "counts": counts, "whole_minus_fixed": delta, "gates": gates, "passed": all(gates.values()),
        "sensitivity_if_unresolved_were_later_adjudicated": {
            "supported_delta": sensitivity(delta["supported"], possible_support),
            "unsupported_delta": sensitivity(delta["unsupported"], possible_support),
            "supported_delta_above_60000_chars": sensitivity(delta["supported_above_60000_chars"], possible_long_support),
        },
    }


def score(root, plan, plan_sha, first, second, third=None):
    sources, frame, mapping, blind_sha, tasks, readers, labels, disputed = two_readers(root, plan, plan_sha, first, second)
    if disputed:
        disputes = root / "adjudication/blind-disputes.json"
        sizing.require(third is not None and disputes.is_file()
                       and read_json(disputes) == {**frame, "tasks": list(disputed.values()), "blind_frame_sha256": blind_sha},
                       "independent blind resolution is missing or its packet changed")
        reader, resolved = judgments(third, digest(disputes), plan["rubric_sha256"], disputed)
        sizing.require(reader not in readers, "the resolution reader must be independent")
        labels.update(resolved)
    report = score_rows(mapping, tasks, labels, {key: row["rendered_chars"] for key, row in sources.items()})
    out = root / "adjudication/coordinator/score.json"
    sizing.require(not out.exists(), "the adjudication score is already frozen")
    atomic_json(out, {
        "plan_sha256": plan_sha, "blind_frame_sha256": blind_sha, "disputed_rows": len(disputed),
        "reader_file_digests": [digest(path) for path in (first, second, third) if path is not None],
        **report,
    })
    return report
