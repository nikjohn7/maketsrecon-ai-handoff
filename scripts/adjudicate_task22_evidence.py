"""Blind offline review and paired scoring of the sealed Task 22 experiment."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from hashlib import sha256
from itertools import combinations
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import NamedTemporaryFile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon.confidence import (_spans_in_order, artifact_quote_locations, normalize_artifact_text,
                                     normalize_quote_text)
from scripts import run_task22_evidence as launcher

frozen = launcher.frozen
review = frozen.task20.review
require = launcher.require
digest = launcher.digest
sha256_arg = launcher.prior_review.sha256_arg
content_hash = review.content_hash

PHASE_A_RULES = (
    "Apply the frozen final-row support rubric to every version independently. Give supported, unsupported or "
    "unresolved, the exact retained evidence IDs that jointly establish a supported claim, the locations checked "
    "and an explanation. For each supporting ID, check a Markdown range overlapping its exact snapshot_span. "
    "If no exact span is listed, give offsets covering all retained quote text in order. If it appears more than "
    "once, include the qualifying occurrences you verified. Alternatively check the cited physical page in the "
    "supplied images. Give the matching page and chart, table or section "
    "for PDF evidence. Additional context locations are allowed. Describe every supported claim in consistent "
    "source terms. Record null for claim only "
    "if the verdict is unsupported or unresolved and the meaning cannot be determined. Use the same material "
    "conditions, qualifiers and horizon terms. Empty lists or a null horizon mean the factor is absent. "
    "Match a reference anchor only for the same stance, leaf, material scope, conditions, qualifications and "
    "horizon. Name the retained supporting evidence IDs for each match. Use only the supplied source material."
)
MATCH_RULES = (
    "Compare each pair of claim records in its original source context. Equivalent versions assert the same "
    "material stance, asset and role, scope, conditions, qualifications and horizon. Equivalent wording may "
    "differ, and different stated or inferred bases can still support the same substantive stance. Use distinct "
    "when a material difference is established and unresolved when the available source cannot settle equivalence. "
    "Give exact source locations and explain the conclusion."
)
WARRANT_QUESTIONS = {
    "stance": "Does the retained material justify the current house stance and the direction or uncertainty stated?",
    "scope": "Does it justify the asset, role and material scope actually represented?",
    "horizon": "Are the time horizon and its interpretation grounded?",
    "qualifiers": "Are material conditions and qualifications preserved?",
    "grounding": "Is the retained grounding sufficient and correctly located in the original source?",
    "conflict": "Does the source contain a genuine conflicting stance or unresolved interpretation relevant here?",
}
PHASE_B_RULES = (
    "Answer every question for every row using the original source context. Identify each genuine source reason "
    "that independently warrants review. Use the same neutral issue kind and dimension for the same source "
    "issue wherever it appears. Distinguish genuine source uncertainty or conflict from fixable evidence or "
    "provenance deficiencies. Assess each retained passage independently for its support, material qualification, "
    "repetition, weakness, conflict or unresolved meaning and identify any fixable deficiency on that passage. "
    "Give exact source locations and a short explanation. Name the substantive kind of each issue consistently "
    "if it is grounded in another part or rendering of the same source. Use only the supplied source material."
)
PASSAGE_ASSESSMENTS = frozenset({"independent_support", "material_qualification", "repetition",
                                  "weak_or_irrelevant", "conflict", "unresolved"})
DEFICIENCIES = frozenset({"none", "weak_support", "provenance", "unresolved"})
DIMENSION_ANSWERS = frozenset({"no_issue", "evidence_deficiency", "genuine_issue", "unresolved"})
OPERATIONAL_REASONS = frozenset({"checker_missing", "shared_evidence_unranked", "scope_needs_human",
                                 "near_leaf_needs_human"})
PIN_NAMES = ("plan", "approval", "launcher", "reference", "outcome")
CLAIM_LISTS = ("scope", "material_conditions", "material_qualifiers")
BLIND_EVIDENCE_FIELDS = ("source_id", "origin", "evidence_kind", "spans", "interpretation", "snapshot_span",
                         "physical_pages", "region")
LOCATION_SCHEMA = [{"source_id": "source catalog ID", "kind": "markdown", "start": "integer", "end": "integer"},
                   {"source_id": "source catalog ID", "kind": "pdf", "page": "physical page integer",
                    "detail": "chart, table or section"}]
SUPPORT_SCHEMA = {"verdict": ["supported", "unsupported", "unresolved"],
                  "supporting_evidence_ids": ["exact retained ID with an overlapping span, a matching quote window, or a cited page"],
                  "verified_source_locations": LOCATION_SCHEMA,
                  "explanation": "source-grounded explanation", "anchor_matches": {"anchor ID": ["supporting ID"]},
                  "claim": {"stance": "short source-native stance", "scope": ["material asset scope"],
                            "material_conditions": ["condition"], "material_qualifiers": ["qualifier"],
                            "horizon": "term or null"}}
MATCH_SCHEMA = {"verdict": ["equivalent", "distinct", "unresolved"], "verified_source_locations": LOCATION_SCHEMA,
                "explanation": "source-grounded equivalence or material difference"}
WARRANT_SCHEMA = {"dimensions": {key: sorted(DIMENSION_ANSWERS) for key in WARRANT_QUESTIONS},
                  "genuine_issues": [{"dimension": "question key", "kind": "neutral short issue kind",
                                      "location": "one location object in the form below",
                                      "explanation": "why review is warranted"}],
                  "passages": {"retained ID": {"assessment": sorted(PASSAGE_ASSESSMENTS),
                                               "deficiency": sorted(DEFICIENCIES), "locations": LOCATION_SCHEMA,
                                               "explanation": "source-grounded explanation"}},
                  "verified_source_locations": LOCATION_SCHEMA, "explanation": "source-grounded explanation"}


@dataclass(frozen=True)
class Trial:
    root: Path
    pins: dict
    rubric_sha256: str
    conventions_sha256: str
    sources: dict
    snapshots: dict
    anchors: dict
    tasks: dict
    rows: dict
    markdown_ranges: dict = field(default_factory=dict)

    @property
    def directory(self):
        return self.root / "adjudication"


def private_bytes(path, expected):
    require(path.is_file() and path.resolve() == path and path.stat().st_uid == os.getuid()
            and stat.S_IMODE(path.stat().st_mode) == 0o600, "adjudication file must be regular, canonical and owner-only")
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, "adjudication file hash differs")
    return data


def private_directory(path):
    path.mkdir(mode=0o700, exist_ok=True)
    return launcher.prior.private_root(path)


def publish_bytes(path, data):
    """Atomically publish once, or verify an identical existing publication."""
    expected = sha256(data).hexdigest()
    with NamedTemporaryFile(prefix=".publication-", dir=path.parent) as temporary:
        temporary.write(data)
        temporary.flush()
        os.fsync(temporary.fileno())
        try:
            os.link(temporary.name, path, follow_symlinks=False)
        except FileExistsError:
            private_bytes(path, expected)
        else:
            launcher.prior.sync_directory(path.parent)
    return expected


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def publish(path, value):
    return publish_bytes(path, encode(value))


def load_reference(root, seal_sha, plan):
    seal_path = root / launcher.REFERENCE
    seal = launcher.read_private_file(seal_path, seal_sha)
    ref = seal["closed_reference"]
    closed = launcher.read_private_file(seal_path.parent / ref["file"], ref["sha256"])
    by_source = {row["source_id"]: row for row in plan["arm_sources"]["control"]}
    require(set(closed["sources"]) == set(by_source), "closed source reference differs from the cohort")
    anchors = {}
    for source_id, source in closed["sources"].items():
        for anchor in source["anchors"]:
            key = anchor["anchor_id"]
            require(text_field(key) and key not in anchors and anchor["priority"] in {"standard", "high"}
                    and anchor["status"] in {"supported", "unresolved"} and anchor["view"] in {"O", "N", "U", "UNCERTAIN"}
                    and text_field(anchor["leaf"]) and text_field(anchor["scope"])
                    and isinstance(anchor["material_conditions"], list) and all(map(text_field, anchor["material_conditions"]))
                    and (anchor["horizon"] is None or text_field(anchor["horizon"])), "invalid or repeated sealed source anchor")
            anchors[key] = {**anchor, "source_id": source_id}
    return anchors, by_source


def make_catalog(root, plan, by_source):
    sources, snapshots = {}, {}
    for source in plan["selected_sources"]:
        key = source["source_id"]
        frame = by_source[key]
        markdown = Path(source["markdown"]["path"])
        require(Path(key).name == key and digest(markdown) == source["markdown"]["sha256"],
                "frozen Markdown input differs")
        text, _ = frozen.mixed.ingest._markdown_snapshot(markdown.read_text(encoding="utf-8"))
        snapshot = text.encode()
        require(sha256(snapshot).hexdigest() == frame["text_snapshot_sha256"]
                and len(text) == source["rendered_chars"], "reconstructed review snapshot differs")
        snapshots[key] = snapshot
        pages = {str(page): plan["image_pins"][key][str(page)] for page in frame["selected_physical_pages"]}
        sources[key] = {
            "firm": source["firm"], "title": source["title"],
            "snapshot": str(root / "adjudication" / "sources" / f"{key}.txt"),
            "snapshot_sha256": frame["text_snapshot_sha256"], "snapshot_characters": len(text),
            "pages": {page: {field: image[field] for field in ("path", "sha256")} for page, image in pages.items()},
        }
    return sources, snapshots


def row_frames(results, expected_sources):
    # Retain Task 20's typed cohort and contributor checks. Build the Task 22
    # packet from the full passage multiset so identical occurrences stay distinct.
    with patch.object(review.sizing, "ARMS", frozen.ARMS):
        base_tasks, base_rows = review.final_frame(results, expected_sources)
    grouped = {task["blind_id"]: task for task in base_tasks}
    tasks, markdown_ranges = {}, defaultdict(lambda: defaultdict(set))
    rows = {}
    for arm in frozen.ARMS:
        result = results[arm]
        passages = {p.passage_id: p for p in result.passages}
        documents = {d.document_version_id: d for d in result.documents}
        chunks = {candidate.candidate_id: candidate.chunk for candidate in result.candidates}
        call_chunks = {call.call_id: chunks[call.candidate_id] for call in result.validated_calls}
        arm_rows = []
        for row, original in zip(result.results, base_rows[arm], strict=True):
            base = grouped[original["blind_id"]]
            subject = {key: base[key] for key in ("house", "taxonomy_leaf", "view", "basis", "call_language")}
            mapping, secondary, primary, evidence, occurrences = {}, [], [], [], Counter()
            unlocated_ranges = {}
            for passage_id in sorted(row.passage_ids):
                passage = passages[passage_id]
                document = documents[passage.document_version_id]
                item = review.blind_evidence(passage, document)
                visible = {key: item[key] for key in BLIND_EVIDENCE_FIELDS}
                key = content_hash(["task22-evidence", visible])
                occurrences[key] += 1
                blind = content_hash([key, occurrences[key]])
                mapping[passage_id] = blind
                evidence.append({"evidence_id": blind, **visible})
                if visible["origin"] == "markdown" and visible["snapshot_span"] is None:
                    chunk = call_chunks[passage.call_id]
                    unlocated_ranges[blind] = ((chunk.char_start, chunk.char_end)
                                               if chunk.char_start is not None and chunk.char_end is not None else None)
                if passage.call_id == row.lineage.primary_call_id:
                    primary.append((document.source_id, blind))
                else:
                    secondary.append(blind)
            subject["retained_evidence"] = sorted(evidence, key=lambda item: item["evidence_id"])
            task_id = content_hash(["task22-phase-a", subject])
            tasks[task_id] = {"blind_id": task_id, **subject}
            for blind, current in unlocated_ranges.items():
                markdown_ranges[task_id][blind].add(current)
            require(len(primary) == 1, "authoritative result must have a single primary passage")
            source, primary_id = primary[0]
            reasons = []
            for reason in row.review_reasons:
                if reason.severity in {"review", "strong_review"}:
                    primary_fact = primary_id if reason.code in launcher.mixed.rc.FACT_REASON_CODES else None
                    reasons.append({"code": reason.code, "severity": reason.severity,
                                    "evidence_id": mapping.get(reason.passage_id, primary_fact),
                                    "scope": reason.scope})
            arm_rows.append({"id": row.result_id, "version": row.result_version, "task": task_id,
                             "source": source, "house": row.firm_key,
                             "leaf": row.sub_asset_class, "view": row.view, "review": row.review_status,
                             "resolution": row.resolution.status, "reasons": reasons,
                             "secondary": sorted(secondary)})
        rows[arm] = arm_rows
    return tasks, rows, markdown_ranges


def load_trial(root, pins):
    terminal = launcher.verify_completed(root, *(pins[name] for name in PIN_NAMES))
    plan = launcher.mixed.read_pinned(root / frozen.PLAN, pins["plan"])
    routing_path = root / frozen.ROUTING
    routing = launcher.read_private_file(routing_path, plan["artifacts"][str(routing_path)])
    results = {}
    for arm in frozen.ARMS:
        path, _, _ = frozen.dispatcher_input(plan, routing, arm)
        path = path / "live" / frozen.LAYOUT / "reconciled" / "results.json"
        data = private_bytes(path, terminal["arms"][arm]["results_sha256"])
        results[arm] = launcher.mixed.rc.load_results(data.decode())
    anchors, by_source = load_reference(root, pins["reference"], plan)
    sources, snapshots = make_catalog(root, plan, by_source)
    tasks, rows, markdown_ranges = row_frames(results, sources)
    return Trial(root, pins, digest(root / frozen.RUBRIC), plan["conventions_sha256"], sources, snapshots,
                 anchors, tasks, rows, markdown_ranges)


def base_packet(trial, phase):
    return {"schema_version": 1, "phase": phase, "rubric_sha256": trial.rubric_sha256,
            "conventions_sha256": trial.conventions_sha256, "sources": trial.sources,
            "receipt_schema": {"blind_packet_sha256": "exact digest of this file", "rubric_sha256": trial.rubric_sha256,
                               "reader": "independent reader ID", "judgments": {"blind_id": "judgment object"}}}


def phase_a(trial):
    anchors = {key: {field: item[field] for field in ("source_id", "leaf", "view", "scope",
                                                      "material_conditions", "horizon", "locators")}
               for key, item in trial.anchors.items() if item["status"] == "supported"}
    tasks = []
    for key in sorted(trial.tasks):
        row = trial.tasks[key]
        sources = {e["source_id"] for e in row["retained_evidence"]}
        options = {aid: anchor for aid, anchor in anchors.items() if anchor["source_id"] in sources
                   and (anchor["leaf"], anchor["view"]) == (row["taxonomy_leaf"], row["view"])}
        tasks.append({**row, "source_reference": options})
    return {**base_packet(trial, "A"), "instructions": PHASE_A_RULES,
            "judgment_schema": SUPPORT_SCHEMA, "tasks": tasks}


def phase_match(trial, support):
    groups = defaultdict(list)
    for key, task in trial.tasks.items():
        if support[key]["verdict"] != "unsupported":
            groups[(task["house"], task["taxonomy_leaf"], task["view"])].append(key)
    tasks, pair_ids = {}, {}
    for (house, leaf, view), keys in groups.items():
        for pair in combinations(sorted(keys), 2):
            left, right = (support[key]["claim"] for key in pair)
            if left is not None and claim_key(left) == claim_key(right):
                continue
            blind = content_hash(["task22-match", pair])
            pair_ids[pair] = blind
            versions = []
            for key in pair:
                version = content_hash(["task22-match-version", blind, key])
                versions.append({"version": version, "claim": support[key]["claim"],
                                 "basis": trial.tasks[key]["basis"], "retained_evidence": [
                    {field: item[field] for field in BLIND_EVIDENCE_FIELDS}
                    for item in trial.tasks[key]["retained_evidence"]
                ]})
            tasks[blind] = {"blind_id": blind, "house": house, "taxonomy_leaf": leaf, "view": view,
                            "versions": sorted(versions, key=lambda entry: entry["version"])}
    return ({**base_packet(trial, "M"), "instructions": MATCH_RULES, "judgment_schema": MATCH_SCHEMA,
             "tasks": [tasks[key] for key in sorted(tasks)]}, pair_ids)


def phase_b(trial):
    tasks, row_ids, evidence_ids = {}, {}, {}
    for aid, row in trial.tasks.items():
        bid = content_hash(["task22-phase-b", aid])
        row_ids[aid] = bid
        ids = evidence_ids[aid] = {}
        items = []
        for evidence in row["retained_evidence"]:
            key = evidence["evidence_id"]
            ids[key] = content_hash(["task22-phase-b-evidence", bid, key])
            items.append({**evidence, "evidence_id": ids[key]})
        tasks[bid] = {**row, "blind_id": bid, "retained_evidence": sorted(items, key=lambda item: item["evidence_id"])}
    return ({**base_packet(trial, "B"), "instructions": PHASE_B_RULES, "questions": WARRANT_QUESTIONS,
             "judgment_schema": WARRANT_SCHEMA,
             "tasks": [tasks[key] for key in sorted(tasks)]}, row_ids, evidence_ids)


def text_field(value):
    return isinstance(value, str) and bool(value.strip())


def normalized(value):
    return " ".join(value.casefold().split())


def verify_locations(locations, sources):
    require(isinstance(locations, list) and bool(locations), "source locations are required")
    for location in locations:
        source = sources.get(location["source_id"])
        require(source is not None, "judgment cited a source outside the frozen cohort")
        if location["kind"] == "markdown":
            start, end = location["start"], location["end"]
            require(type(start) is int and type(end) is int and 0 <= start < end <= source["snapshot_characters"],
                    "judgment offset is outside the exact Markdown snapshot")
        else:
            require(location["kind"] == "pdf" and type(location["page"]) is int
                    and str(location["page"]) in source["pages"] and text_field(location["detail"]),
                    "judgment page is outside the frozen physical scope or lacks detail")


def spans_overlap(first, second):
    return max(first[0], second[0]) < min(first[1], second[1])


def matches_markdown_window(evidence, text, window, current):
    start, end = window
    if current is not None:
        start, end = max(start, current[0]), min(end, current[1])
    if start >= end:
        return False
    scoped = text[start:end]
    if evidence["evidence_kind"] != "prose":
        return bool(artifact_quote_locations(normalize_artifact_text(scoped), tuple(evidence["spans"])))
    quote = [normalize_quote_text(span, preserve_tokens=True) for span in evidence["spans"]]
    return bool(quote and all(quote) and _spans_in_order(normalize_quote_text(scoped, preserve_tokens=True), quote,
                                                       complete_tokens=True) == "matched")


def supports_location(evidence, locations, snapshots, current_ranges):
    source_id = evidence["source_id"]
    checked = [location for location in locations if location["source_id"] == source_id]
    if any(location["kind"] == "pdf" and location["page"] in evidence["physical_pages"] for location in checked):
        return True
    if evidence["origin"] != "markdown":
        return False
    windows = [(location["start"], location["end"]) for location in checked if location["kind"] == "markdown"]
    if evidence["snapshot_span"] is not None:
        return any(spans_overlap(evidence["snapshot_span"], window) for window in windows)
    if not windows or source_id not in snapshots:
        return False
    text = snapshots[source_id].decode()
    return all(any(matches_markdown_window(evidence, text, window, current) for window in windows)
               for current in current_ranges.get(evidence["evidence_id"], (None,)))


def verify_support(label, task, sources, *, snapshots=None, current_ranges=None):
    require(set(label) == set(SUPPORT_SCHEMA), "invalid Phase A judgment fields")
    verify_locations(label["verified_source_locations"], sources)
    verdict, support = label["verdict"], label["supporting_evidence_ids"]
    evidence = {item["evidence_id"]: item for item in task["retained_evidence"]}
    require(verdict in {"supported", "unsupported", "unresolved"} and text_field(label["explanation"])
            and isinstance(support, list) and len(set(support)) == len(support) and set(support) <= set(evidence)
            and bool(support) == (verdict == "supported"), "invalid support judgment or retained evidence IDs")
    locations = label["verified_source_locations"]
    checked = {location["source_id"] for location in locations}
    require(checked <= {item["source_id"] for item in evidence.values()},
            "support judgment must locate its retained source evidence")
    require(all(supports_location(evidence[eid], locations, snapshots or {}, current_ranges or {}) for eid in support),
            "each supporting passage requires a matching Markdown quote window or eligible cited physical page")
    claim = label["claim"]
    require(verdict != "supported" or claim is not None, "supported rows require structured material claim details")
    if claim is not None:
        require(set(claim) == set(SUPPORT_SCHEMA["claim"]) and text_field(claim["stance"])
                and (claim["horizon"] is None or text_field(claim["horizon"]))
                and all(isinstance(claim[field], list) and all(map(text_field, claim[field])) for field in CLAIM_LISTS)
                and bool(claim["scope"]), "claim must record exact substantive scope, stance and horizon")
    matches = label["anchor_matches"]
    require(isinstance(matches, dict) and set(matches) <= set(task["source_reference"])
            and (not matches or verdict == "supported" and claim is not None), "invalid reference anchor match")
    for key, ids in matches.items():
        anchor = task["source_reference"][key]
        require(isinstance(ids, list) and ids and len(set(ids)) == len(ids) and set(ids) <= set(support)
                and {evidence[eid]["source_id"] for eid in ids} == {anchor["source_id"]},
                "reference anchor must be supported by retained evidence from its exact source")


def verify_warrant(label, task, sources):
    require(set(label) == set(WARRANT_SCHEMA) and text_field(label["explanation"]), "invalid Phase B judgment fields")
    verify_locations(label["verified_source_locations"], sources)
    evidence = {item["evidence_id"]: item for item in task["retained_evidence"]}
    relevant = {item["source_id"] for item in evidence.values()}
    require({location["source_id"] for location in label["verified_source_locations"]} <= relevant,
            "warrant judgment cited a source outside this row")
    dimensions = label["dimensions"]
    require(isinstance(dimensions, dict) and set(dimensions) == set(WARRANT_QUESTIONS)
            and set(dimensions.values()) <= DIMENSION_ANSWERS, "warrant questions require complete neutral answers")
    issue_dimensions = set()
    issues = label["genuine_issues"]
    require(isinstance(issues, list), "genuine source issues must be explicit")
    for issue in issues:
        require(issue["dimension"] in WARRANT_QUESTIONS and text_field(issue["kind"])
                and text_field(issue["explanation"]), "invalid genuine source issue")
        verify_locations([issue["location"]], sources)
        require(issue["location"]["source_id"] in relevant, "genuine issue location is outside this row's original sources")
        issue_dimensions.add(issue["dimension"])
    require(issue_dimensions == {key for key, result in dimensions.items() if result == "genuine_issue"}
            and len({issue_key(issue) for issue in issues}) == len(issues),
            "genuine issues must cover each warranted dimension once per source issue")
    passages = label["passages"]
    require(isinstance(passages, dict) and set(passages) == set(evidence), "every retained passage needs a judgment")
    for key, entry in passages.items():
        require(entry["assessment"] in PASSAGE_ASSESSMENTS and entry["deficiency"] in DEFICIENCIES
                and text_field(entry["explanation"]), "invalid retained passage judgment")
        verify_locations(entry["locations"], sources)
        checked = {location["source_id"] for location in entry["locations"]}
        require(checked <= relevant and evidence[key]["source_id"] in checked,
                "passage judgment must check its original source")
    require(("evidence_deficiency" in dimensions.values()) == any(
        item["deficiency"] in {"weak_support", "provenance"} for item in passages.values()
    ), "warrant and fixable passage judgments disagree")


def verify_match(label, task, sources):
    require(set(label) == set(MATCH_SCHEMA) and label["verdict"] in MATCH_SCHEMA["verdict"]
            and text_field(label["explanation"]), "invalid blind equivalence judgment")
    verify_locations(label["verified_source_locations"], sources)
    checked = {location["source_id"] for location in label["verified_source_locations"]}
    versions = [{item["source_id"] for item in version["retained_evidence"]} for version in task["versions"]]
    require(checked <= set.union(*versions) and all(checked & scope for scope in versions),
            "equivalence requires inspecting both original source versions")


def claim_key(claim):
    if claim is None:
        return None
    return (normalized(claim["stance"]), normalized(claim["horizon"]) if claim["horizon"] else None,
            *(tuple(sorted({normalized(item) for item in claim[field]})) for field in CLAIM_LISTS))


def issue_key(issue):
    location = issue["location"]
    detail = (location["start"], location["end"]) if location["kind"] == "markdown" else (
        location["page"], normalized(location["detail"])
    )
    return (issue["dimension"], normalized(issue["kind"]), location["source_id"], location["kind"], detail)


def signature(phase, label):
    if phase == "A":
        return (label["verdict"], sorted(label["supporting_evidence_ids"]), claim_key(label["claim"]),
                {key: sorted(ids) for key, ids in label["anchor_matches"].items()})
    if phase == "M":
        return label["verdict"]
    return (label["dimensions"], sorted(issue_key(issue) for issue in label["genuine_issues"]),
            {key: (item["assessment"], item["deficiency"]) for key, item in label["passages"].items()})


def read_judgments(trial, packet, packet_sha, receipt):
    path, expected = receipt
    data = private_bytes(Path(path).absolute(), expected)
    value = json.loads(data)
    tasks = {task["blind_id"]: task for task in packet["tasks"]}
    reader, labels = value["reader"], value["judgments"]
    require(set(value) == {"blind_packet_sha256", "rubric_sha256", "reader", "judgments"}
            and value["blind_packet_sha256"] == packet_sha and value["rubric_sha256"] == packet["rubric_sha256"]
            and text_field(reader) and isinstance(labels, dict) and set(labels) == set(tasks),
            "blind reader receipt differs from exact packet or required coverage")
    verify = {"A": verify_support, "M": verify_match, "B": verify_warrant}[packet["phase"]]
    for key, label in labels.items():
        scope = ({"snapshots": trial.snapshots, "current_ranges": trial.markdown_ranges.get(key, {})}
                 if packet["phase"] == "A" else {})
        verify(label, tasks[key], packet["sources"], **scope)
    return normalized(reader), labels, data


def reader_pair(trial, packet, packet_sha, first, second):
    names, labels, data = zip(*(read_judgments(trial, packet, packet_sha, ref) for ref in (first, second)), strict=True)
    require(names[0] != names[1], "the two blind readers must be independent")
    differing = {key for key in labels[0]
                 if signature(packet["phase"], labels[0][key]) != signature(packet["phase"], labels[1][key])}
    disputes = {**packet, "parent_packet_sha256": packet_sha, "tasks": [
        task for task in packet["tasks"] if task["blind_id"] in differing
    ]}
    return names, labels[0], data, disputes


def phase_path(trial, phase):
    return trial.directory / f"phase-{phase.casefold()}.json"


def dispute_path(trial, phase):
    return trial.directory / f"phase-{phase.casefold()}-disputes.json"


def coordinator(trial):
    return launcher.prior.private_root(trial.directory / "coordinator")


def lock_path(trial, phase):
    return coordinator(trial) / f"phase-{phase.casefold()}-lock.json"


def dispute_release(trial, packet, packet_sha, data):
    phase = packet["phase"].casefold()
    path = coordinator(trial) / f"phase-{phase}-dispute-release.json"
    receipt = {"parent_packet_sha256": packet["parent_packet_sha256"], "dispute_packet_sha256": packet_sha,
               "initial_reader_sha256": [sha256(raw).hexdigest() for raw in data]}
    return path, receipt


def verified_packet(trial, packet):
    path = phase_path(trial, packet["phase"])
    expected = sha256(encode(packet)).hexdigest()
    private_bytes(path, expected)
    for key, data in trial.snapshots.items():
        private_bytes(Path(trial.sources[key]["snapshot"]), sha256(data).hexdigest())
    return expected


def close_phase(trial, packet, packet_sha, first, second, third=None):
    names, labels, data, disputes = reader_pair(trial, packet, packet_sha, first, second)
    phase = packet["phase"]
    require((third is not None) == bool(disputes["tasks"]),
            "independent blind dispute resolution is required exactly for existing packet differences")
    dispute_sha = sha256(encode(disputes)).hexdigest()
    release, released = dispute_release(trial, disputes, dispute_sha, data)
    if disputes["tasks"] or release.exists() or release.is_symlink():
        private_bytes(release, sha256(encode(released)).hexdigest())
    if disputes["tasks"]:
        path = dispute_path(trial, phase)
        private_bytes(path, dispute_sha)
        name, updates, third_data = read_judgments(trial, disputes, dispute_sha, third)
        require(name not in names, "the dispute resolver must be independent")
        labels.update(updates)
        names, data = (*names, name), (*data, third_data)
    receipts = [
        {"reader": name, "file": f"phase-{phase.casefold()}-reader-{index}.json",
         "sha256": sha256(raw).hexdigest()}
        for index, (name, raw) in enumerate(zip(names, data, strict=True), 1)
    ]
    lock = {"schema_version": 1, "phase": phase, "packet_sha256": packet_sha, "pins": trial.pins,
            "disputed_rows": len(disputes["tasks"]), "receipts": receipts, "judgments": labels}
    return lock, data, (release, released)


def publish_lock(trial, packet, packet_sha, first, second, third):
    locked, data, release = close_phase(trial, packet, packet_sha, first, second, third)
    publish(*release)
    directory = coordinator(trial)
    for receipt, raw in zip(locked["receipts"], data, strict=True):
        publish_bytes(directory / receipt["file"], raw)
    return publish(lock_path(trial, packet["phase"]), locked)


def verify_lock(trial, packet, packet_sha, lock_sha):
    phase = packet["phase"]
    require(lock_sha is not None, f"the exact locked Phase {phase} digest is required")
    locked = json.loads(private_bytes(lock_path(trial, phase), lock_sha))
    receipts = locked["receipts"]
    require(len(receipts) in {2, 3} and all(receipt["file"] == f"phase-{phase.casefold()}-reader-{index}.json"
                                          for index, receipt in enumerate(receipts, 1)), "review closure receipts differ")
    paths = [(coordinator(trial) / item["file"], item["sha256"]) for item in receipts]
    rebuilt, _, (release, released) = close_phase(trial, packet, packet_sha, *paths)
    private_bytes(release, sha256(encode(released)).hexdigest())
    require(rebuilt == locked, "review closure differs from the two blind receipts and adjudication")
    return locked["judgments"]


def base_claim(row):
    return row["house"], row["leaf"], row["view"]


def relation(control, treatment, support, equivalence):
    if base_claim(control) != base_claim(treatment):
        return "distinct"
    left, right = (support[row["task"]] for row in (control, treatment))
    if any(label["verdict"] == "unsupported" for label in (left, right)):
        return "distinct"
    if left["claim"] is not None and claim_key(left["claim"]) == claim_key(right["claim"]):
        result = "equivalent"
    else:
        result = equivalence.get(tuple(sorted((control["task"], treatment["task"]))), "unresolved")
    if result == "equivalent" and any(label["verdict"] != "supported" for label in (left, right)):
        return "unresolved"
    return result


def paired_rows(rows, support, equivalence):
    control, treatment = (rows[arm] for arm in frozen.ARMS)
    plausible = []
    for before in control:
        for after in treatment:
            status = relation(before, after, support, equivalence)
            if status != "distinct":
                plausible.append((before, after, status))
    old_links = Counter(before["id"] for before, _, _ in plausible)
    new_links = Counter(after["id"] for _, after, _ in plausible)
    pairs = [(before, after) for before, after, status in plausible if status == "equivalent"
             and old_links[before["id"]] == new_links[after["id"]] == 1]
    used = {arm: {group[position]["id"] for group in pairs} for position, arm in enumerate(frozen.ARMS)}
    return pairs, {arm: [row for row in rows[arm] if row["id"] not in used[arm]] for arm in frozen.ARMS}


def flagged(row):
    return row["review"] in {"review", "strong_review"}


def indeterminate(warrant):
    return "unresolved" in warrant["dimensions"].values() or any(
        "unresolved" in (item["assessment"], item["deficiency"]) for item in warrant["passages"].values()
    )


def is_operational(row):
    return bool({item["code"] for item in row["reasons"]} & OPERATIONAL_REASONS
                or row["resolution"] == "unresolved" and not has_confirmed_conflict(row))


def has_confirmed_conflict(row):
    return bool({item["code"] for item in row["reasons"]} & {"conflict_unresolved", "distinct_unresolved"})


def evidence_key(evidence):
    return content_hash({key: evidence[key] for key in BLIND_EVIDENCE_FIELDS if key != "interpretation"})


def flag_change(flagged_row, unflagged_row, before, after, tasks):
    if is_operational(flagged_row) or is_operational(unflagged_row):
        return "operational_warrant"
    if before["genuine_issues"] or after["genuine_issues"]:
        return "genuine_warrant"
    if indeterminate(before) or indeterminate(after):
        return "indeterminate_warrant"
    retained = Counter(evidence_key(item) for item in tasks[unflagged_row["task"]]["retained_evidence"])
    old = {item["evidence_id"]: item for item in tasks[flagged_row["task"]]["retained_evidence"]}
    original = Counter(map(evidence_key, old.values()))
    if any(entry["deficiency"] != "none" or entry["assessment"] == "conflict"
           for entry in after["passages"].values()):
        return "unflagged_evidence_issue"
    repaired = set()
    for reason in flagged_row["reasons"]:
        key = reason["evidence_id"]
        if reason["code"] != "checker_unclear" or key not in old:
            return "independent_review_reason"
        assessment = before["passages"][key]
        repairable = (assessment["deficiency"] == "provenance" or assessment["deficiency"] == "weak_support"
                      and assessment["assessment"] in {"weak_or_irrelevant", "repetition"})
        if not repairable:
            return "no_demonstrated_evidence_repair"
        repaired.add(key)
    removed = Counter(evidence_key(old[key]) for key in repaired)
    return "avoidable" if removed and removed <= original - retained else "no_demonstrated_evidence_repair"


def bounds(base, changes):
    return [base + sum(min(0, value) for value in changes.values()),
            base + sum(max(0, value) for value in changes.values())]


def issue_identity(row, issue):
    return (row["source"], row["id"], *issue_key(issue))


def issue_correspondence(before, after):
    def overlapping_location(old, new):
        if old[3] != new[3]:
            return False
        if old[3] == "markdown":
            return spans_overlap(old[-1], new[-1])
        return old[-1][0] == new[-1][0]

    def plausible(old, new):
        return old[0] == new[0] and old[2] == new[2] and (old[1] == new[1] or overlapping_location(old, new))

    old = {issue_key(entry) for entry in before["genuine_issues"]}
    new = {issue_key(entry) for entry in after["genuine_issues"]}
    links = [(a, b) for a in old for b in new if plausible(a, b)]
    old_count, new_count = (Counter(pair[position] for pair in links) for position in (0, 1))
    same = {(a, b) for a, b in links if old_count[a] == new_count[b] == 1 and a[1] == b[1] and overlapping_location(a, b)
            and (a[3] == "markdown" or a[-1][1] == b[-1][1])}
    ambiguous = set(links) - same
    removed = old - set(old_count)
    added = new - set(new_count)
    return same, removed, added, ambiguous


def long_items(trial, task):
    return {item["evidence_id"] for item in trial.tasks[task]["retained_evidence"]
            if trial.sources[item["source_id"]]["snapshot_characters"] > 60_000}


def count_row(row, label, warrant, trial):
    verdict = label["verdict"]
    is_flagged = flagged(row)
    supported_long = verdict == "supported" and bool(
        set(label["supporting_evidence_ids"]) & long_items(trial, row["task"])
    )
    return {
        "rows": 1, "supported": verdict == "supported", "unsupported": verdict == "unsupported",
        "unflagged_unsupported": verdict == "unsupported" and not is_flagged, "unresolved": verdict == "unresolved",
        "flagged": is_flagged, "strong_review": row["review"] == "strong_review",
        "supported_long": supported_long, "machine_unresolved": row["resolution"] == "unresolved",
        "genuine_flagged_rows": bool(warrant["genuine_issues"]) and is_flagged,
        "genuine_unflagged_rows": bool(warrant["genuine_issues"]) and not is_flagged,
        "operational_flagged_rows": is_operational(row) and is_flagged,
    }


def possible_avoidance(unmatched, support, warrant, equivalence, tasks):
    control, treatment = (unmatched[arm] for arm in frozen.ARMS)
    possible, affected = Counter(), set()
    for before in control:
        for after in treatment:
            if flagged(before) == flagged(after) or relation(before, after, support, equivalence) == "distinct":
                continue
            flagged_row, peer = (before, after) if flagged(before) else (after, before)
            if flag_change(flagged_row, peer, warrant[flagged_row["task"]], warrant[peer["task"]], tasks) in {
                "avoidable", "indeterminate_warrant"
            }:
                affected.update({("control", before["id"]), ("treatment", after["id"])})
    for arm, rows in unmatched.items():
        for row in rows:
            if (arm, row["id"]) in affected:
                possible[arm, flagged(row)] += 1
    return (min(possible["control", True], possible["treatment", False]),
            min(possible["control", False], possible["treatment", True]))


def score(trial, support, warrant, equivalence=None):
    equivalence = equivalence or {}
    pairs, unmatched = paired_rows(trial.rows, support, equivalence)
    metrics = ("supported", "supported_long", "unsupported", "unflagged_unsupported", "unresolved")
    uncertain_counts = {metric: Counter() for metric in metrics}
    counts, captured, genuine, caught = {}, {}, {}, {}
    possible_anchors = {}
    by_source = {key: {arm: Counter() for arm in frozen.ARMS} for key in trial.sources}
    a_rows = {row["blind_id"]: row for row in phase_a(trial)["tasks"]}

    for arm in frozen.ARMS:
        counts[arm] = Counter({key: 0 for key in (*metrics, "rows", "flagged", "strong_review", "machine_unresolved",
                                                 "operational_flagged_rows", "genuine_flagged_rows",
                                                 "genuine_unflagged_rows", "genuine_warrants_captured")})
        captured[arm], possible_anchors[arm], genuine[arm], caught[arm] = set(), set(), set(), set()
        sign = 1 if arm == "treatment" else -1
        for row in trial.rows[arm]:
            key = row["task"]
            label, judgment = support[key], warrant[key]
            metrics_for_row = count_row(row, label, judgment, trial)
            counts[arm].update(metrics_for_row)
            by_source[row["source"]][arm].update(metrics_for_row)
            captured[arm].update(label["anchor_matches"])
            issues = {issue_identity(row, item) for item in judgment["genuine_issues"]}
            genuine[arm].update(issues)
            if flagged(row):
                caught[arm].update(issues)
            if label["verdict"] == "unresolved":
                possible_anchors[arm].update(a_rows[key]["source_reference"])
                uncertain_counts["supported"][key] += sign
                uncertain_counts["supported_long"][key] += sign * bool(long_items(trial, key))
                uncertain_counts["unsupported"][key] += sign
                uncertain_counts["unflagged_unsupported"][key] += sign * (not flagged(row))
                uncertain_counts["unresolved"][key] -= sign
        counts[arm]["genuine_warrants_captured"] = len(caught[arm])

    possible_gains, possible_losses = possible_avoidance(unmatched, support, warrant, equivalence, trial.tasks)
    changes, pair_cases = Counter(), []
    still_present_lost, maybe_lost_warrant = set(), set()
    new_warrants, unmatched_warrants = set(), set()
    for control in unmatched["control"]:
        before = warrant[control["task"]]
        if not flagged(control) or not before["genuine_issues"]:
            continue
        unmatched_warrants.update(issue_identity(control, issue) for issue in before["genuine_issues"])
        for treatment in unmatched["treatment"]:
            if flagged(treatment) or relation(control, treatment, support, equivalence) == "distinct":
                continue
            after = warrant[treatment["task"]]
            same, _, _, ambiguous = issue_correspondence(before, after)
            if same or ambiguous or indeterminate(after):
                maybe_lost_warrant.add(control["id"])
    for treatment in unmatched["treatment"]:
        after = warrant[treatment["task"]]
        if after["genuine_issues"] and not any(relation(control, treatment, support, equivalence) != "distinct"
                                               for control in unmatched["control"]):
            new_warrants.update(issue_identity(treatment, issue) for issue in after["genuine_issues"])
    for control, treatment in pairs:
        before, after = warrant[control["task"]], warrant[treatment["task"]]
        same, removed, added, ambiguous = issue_correspondence(before, after)
        old_issues = {issue_key(item) for item in before["genuine_issues"]}
        new_issues = {issue_key(item) for item in after["genuine_issues"]}
        repaired = removed if not indeterminate(after) else set()
        if not indeterminate(before):
            new_warrants.update((treatment["source"], treatment["id"], *issue) for issue in added)
        if flagged(control) and not flagged(treatment):
            still_present_lost.update((treatment["source"], treatment["id"], *new) for _, new in same)
            if ambiguous or old_issues and indeterminate(after):
                maybe_lost_warrant.add(control["id"])
        direction, attribution = None, None
        if flagged(control) != flagged(treatment):
            removed = flagged(control)
            direction = "cleared" if removed else "added"
            attribution = (flag_change(control, treatment, before, after, trial.tasks) if removed
                           else flag_change(treatment, control, after, before, trial.tasks))
            changes[f"{attribution}_{direction}"] += 1
            by_source[control["source"]]["treatment"][f"{attribution}_{direction}"] += 1
            if attribution == "indeterminate_warrant":
                possible_gains += removed
                possible_losses += not removed
        if direction or old_issues or new_issues:
            pair_cases.append({"control_result": control["id"], "treatment_result": treatment["id"],
                               "source": control["source"], "flag_direction": direction,
                               "attribution": attribution, "control_reasons": control["reasons"],
                               "treatment_reasons": treatment["reasons"],
                               "control_secondary_ids": control["secondary"],
                               "treatment_secondary_ids": treatment["secondary"], "genuine_repaired": sorted(repaired),
                               "genuine_correspondence_unresolved": sorted(ambiguous),
                               "genuine_newly_warranted": sorted(added) if not indeterminate(before) else [],
                               "genuine_treatment_unflagged": sorted(new_issues) if not flagged(treatment) else []})

    control, treatment = (counts[arm] for arm in frozen.ARMS)
    delta = {key: treatment[key] - control[key] for key in control}
    decisive_anchors = {key for key, item in trial.anchors.items() if item["status"] == "supported"}
    priority = {key for key in decisive_anchors if trial.anchors[key]["priority"] == "high"}
    missed = decisive_anchors - (captured["control"] | captured["treatment"])
    lost = (captured["control"] - captured["treatment"]) & priority
    definite_lost = lost - possible_anchors["treatment"]
    possible_lost = ((captured["control"] | possible_anchors["control"]) - captured["treatment"]) & priority
    net = changes["avoidable_cleared"] - changes["avoidable_added"]
    intervals = {metric: bounds(delta[metric], uncertain_counts[metric]) for metric in metrics}
    intervals.update({"avoidable_net_gain": [net - possible_losses, net + possible_gains],
                      "flagged": [delta["flagged"]] * 2,
                      "lost_priority_anchors": [len(definite_lost), len(possible_lost)],
                      "lost_still_present_warrants": [len(still_present_lost),
                                                      len(still_present_lost) + len(maybe_lost_warrant)]})
    actual = {**delta, "avoidable_net_gain": net, "lost_priority_anchors": len(lost),
              "lost_still_present_warrants": len(still_present_lost)}
    minimum = {"avoidable_net_gain": 1, "supported": 0, "supported_long": 0}
    maximum = {"flagged", "unsupported", "unflagged_unsupported", "unresolved", "lost_priority_anchors",
               "lost_still_present_warrants"}
    gates = {key: actual[key] >= limit for key, limit in minimum.items()}
    gates.update({key: actual[key] <= 0 for key in sorted(maximum)})
    robust_pass = all(intervals[key][0] >= limit for key, limit in minimum.items()) and all(
        intervals[key][1] <= 0 for key in maximum
    )
    robust_fail = any(intervals[key][1] < limit for key, limit in minimum.items()) or any(
        intervals[key][0] > 0 for key in maximum
    )
    source_report = {}
    for source, counts_for_source in by_source.items():
        old, new = (counts_for_source[arm] for arm in frozen.ARMS)
        source_report[source] = {"counts": counts_for_source,
                                 "treatment_minus_control": {key: new[key] - old[key] for key in sorted(old.keys() | new.keys())},
                                 "both_missed_anchors": sorted(key for key in missed
                                                               if trial.anchors[key]["source_id"] == source),
                                 "lost_priority_anchors": sorted(key for key in lost
                                                                  if trial.anchors[key]["source_id"] == source)}
    return {"decision": "pass" if robust_pass else "fail" if robust_fail else "inconclusive",
            "counts": counts, "treatment_minus_control": delta, "gates_at_closed_judgments": gates,
            "avoidability": {"cleared": changes["avoidable_cleared"], "added": changes["avoidable_added"],
                             "net_gain": net, "change_attributions": dict(changes)},
            "pairs": len(pairs), "pair_cases": pair_cases,
            "unmatched": {arm: [{"result_id": row["id"], "source": row["source"], "leaf": row["leaf"],
                                  "view": row["view"], "support": support[row["task"]]["verdict"]}
                                 for row in unmatched[arm]] for arm in frozen.ARMS},
            "anchors": {"captured": {arm: sorted(captured[arm]) for arm in frozen.ARMS},
                        "both_missed": sorted(missed), "lost_control_captured_high_priority": sorted(lost),
                        "reference_unresolved": sorted(set(trial.anchors) - decisive_anchors)},
            "warrants": {"still_present_lost": sorted(still_present_lost),
                         "possible_still_present_losses": sorted(maybe_lost_warrant),
                         "treatment_unflagged": sorted(genuine["treatment"] - caught["treatment"]),
                         "new_warranted_flags": sorted(new_warrants & caught["treatment"]),
                         "new_warrants_unflagged": sorted(new_warrants - caught["treatment"]),
                         "unmatched_flagged_control": sorted(unmatched_warrants)},
            "by_source": source_report, "decision_sensitivity_bounds": intervals}


def stage_release(trial, packet, *lock_digests, publish_packet=False):
    phase = packet["phase"]
    name = phase.casefold()
    path = coordinator(trial) / f"phase-{name}-release.json"
    packet_sha = sha256(encode(packet)).hexdigest()
    release = {"pins": trial.pins, "upstream_locks_sha256": list(lock_digests), "packet_sha256": packet_sha}
    if publish_packet:
        publish(path, release)
        return {"packet_sha256": publish(phase_path(trial, phase), packet), "tasks": len(packet["tasks"])}
    private_bytes(path, sha256(encode(release)).hexdigest())
    return verified_packet(trial, packet)


def adjudicate(trial, action, *, phase_a_sha=None, match_sha=None, phase_b_sha=None, first=None, second=None,
               third=None):
    a_packet = phase_a(trial)
    if action == "prepare-a":
        private_directory(trial.directory)
        private_directory(trial.directory / "coordinator")
        source_dir = private_directory(trial.directory / "sources")
        for key, data in trial.snapshots.items():
            publish_bytes(source_dir / f"{key}.txt", data)
        return {"packet_sha256": publish(phase_path(trial, "A"), a_packet), "tasks": len(a_packet["tasks"])}

    a_packet_sha = verified_packet(trial, a_packet)
    if action in {"disputes-a", "close-a"}:
        packet, packet_sha = a_packet, a_packet_sha
    else:
        support = verify_lock(trial, a_packet, a_packet_sha, phase_a_sha)
        match_packet, pair_ids = phase_match(trial, support)
        if action == "prepare-match":
            return stage_release(trial, match_packet, phase_a_sha, publish_packet=True)
        if action in {"disputes-match", "close-match"}:
            packet, packet_sha = match_packet, stage_release(trial, match_packet, phase_a_sha)
        else:
            equivalence = {}
            if pair_ids or match_sha is not None:
                require(match_sha is not None, "blind equivalence must be locked before Phase B")
                match_packet_sha = stage_release(trial, match_packet, phase_a_sha)
                matched = verify_lock(trial, match_packet, match_packet_sha, match_sha)
                equivalence = {pair: matched[bid]["verdict"] for pair, bid in pair_ids.items()}
            b_packet, row_ids, evidence_ids = phase_b(trial)
            if action == "prepare-b":
                return stage_release(trial, b_packet, phase_a_sha, match_sha, publish_packet=True)
            packet, packet_sha = b_packet, stage_release(trial, b_packet, phase_a_sha, match_sha)
            if action == "score":
                labels = verify_lock(trial, b_packet, packet_sha, phase_b_sha)
                warrants = {aid: {**labels[bid], "passages": {eid: labels[bid]["passages"][beid]
                             for eid, beid in evidence_ids[aid].items()}} for aid, bid in row_ids.items()}
                report = score(trial, support, warrants, equivalence)
                receipt = publish(coordinator(trial) / "score.json", {"schema_version": 1, "pins": trial.pins,
                                  "phase_a_sha256": phase_a_sha, "match_sha256": match_sha,
                                  "phase_b_sha256": phase_b_sha, **report})
                return {"score_sha256": receipt, "decision": report["decision"]}

    require(first is not None and second is not None, "both exact independent reader receipts are required")
    if action.startswith("disputes-"):
        lock = lock_path(trial, packet["phase"])
        require(not lock.exists() and not lock.is_symlink(), "a locked phase cannot release disputes")
        _, _, data, disputes = reader_pair(trial, packet, packet_sha, first, second)
        dispute_sha = sha256(encode(disputes)).hexdigest()
        release, receipt = dispute_release(trial, disputes, dispute_sha, data)
        publish(release, receipt)
        return {"dispute_packet_sha256": publish(dispute_path(trial, packet["phase"]), disputes),
                "disputed_rows": len(disputes["tasks"])}
    return {"lock_sha256": publish_lock(trial, packet, packet_sha, first, second, third)}


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare-a", "disputes-a", "close-a", "prepare-match", "disputes-match",
                                           "close-match", "prepare-b", "disputes-b", "close-b", "score"))
    for name in PIN_NAMES:
        parser.add_argument(f"--{name}-sha256", required=True, type=sha256_arg)
    parser.add_argument("--phase-a-sha256", type=sha256_arg)
    parser.add_argument("--match-sha256", type=sha256_arg)
    parser.add_argument("--phase-b-sha256", type=sha256_arg)
    for name in ("first", "second", "third"):
        parser.add_argument(f"--{name}", nargs=2, metavar=("FILE", "SHA256"))
    args = parser.parse_args(argv)
    try:
        root = launcher.prior.private_root(frozen.ROOT)
        pins = {name: getattr(args, f"{name}_sha256") for name in PIN_NAMES}
        trial = load_trial(root, pins)
        result = adjudicate(trial, args.action, phase_a_sha=args.phase_a_sha256, phase_b_sha=args.phase_b_sha256,
                            match_sha=args.match_sha256, first=args.first, second=args.second, third=args.third)
        print(json.dumps(result))
    except (OSError, ValueError, KeyError, TypeError, launcher.prior.RecordingError) as error:
        print(f"Task 22 adjudication stopped ({type(error).__name__}).", file=sys.stderr)
        if isinstance(error, launcher.prior.ComparisonError):
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
