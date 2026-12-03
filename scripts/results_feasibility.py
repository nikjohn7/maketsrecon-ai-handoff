"""Feasibility report for the authoritative results contract (Task 07).

Builds contract records from saved qv3 artifacts and from the corrected control,
reads everything in place and writes nothing there. It makes no model call and no
network call. Output is field names and counts only, never client text, so the
report can be committed.

It answers three questions, like the D9 boundary in REPLAY_COVERAGE.md:

- Can the contract hold today's real results? For the control it builds a complete
  results file, validates it strictly and projects it back onto today's columns.
- Which fields do saved artifacts supply, and which need Task 08 producers? See
  FIELD_COVERAGE, which a unit test keeps complete against the dataclasses.
- Does the reason-code registry explain every review flag on real rows?

MEASUREMENT ONLY: functions named `measure_*` classify note and locator wording to
measure coverage. That wording is never a valid source of review status or evidence
origin, and nothing under `src/` imports this script. Task 08 records these facts
where they are decided.

    .venv/bin/python -B scripts/results_feasibility.py --poc-root <poc> \\
        --control-root <private-controls/task04/20261028-corrected01> \\
        --prior-control-root <private-controls/task04/20261028-continuation01> \\
        --out docs/RESULTS_FEASIBILITY.md
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field, fields, is_dataclass, replace
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterable, get_args, get_origin, get_type_hints

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from marketsrecon import assemble, confidence, export, pagecheck, reconcile, results as rc, run as run_module, sharedevidence
from marketsrecon.commentary import Commentary, PDF_READ_MARKER, Segment, commentary_from_row, display_locator, row_columns
from marketsrecon.csvio import clean_cell, read_csv
from marketsrecon.ingest import slugify
from marketsrecon.normalize import normalize_firm
from marketsrecon.schemas import CandidateCall, CheckVerdict
from marketsrecon.taxonomy import load_taxonomy
from tests.results_support import json_schema_errors, synthetic_results

QV3_RUNS = Path("client-runs/runs-23102026-16rows")
QV3_COMBINED = QV3_RUNS / "oct26md-qv3-combined"
QV3_SPLITS = tuple(f"oct26md-qv3-split{i}" for i in (1, 2, 3))

class UnsupportedShape(RuntimeError):
    """This fixed dataset has a shape the measurement builder does not cover."""


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_ids(problem: str) -> str:
    """Report a problem by kind: no identifier, since identifiers hash private text."""
    return re.sub(r"\b(?:bat|doc|can|cal|pas|evk|dec|res|ver|fai|prc)_[0-9a-f]{32}\b", "<id>", problem)


# --------------------------------------------------------------------------- #
# Measurement-only classification of wording. Never production logic.
# --------------------------------------------------------------------------- #


def measure_note_reasons(notes: str) -> set[str]:
    """Review reason codes a Reviewer Notes cell shows, read from its wording."""
    found: set[str] = set()
    if "Arbiter:" in notes:
        found.add("arbiter_resolved")
    if "Implied-call challenge" in notes:
        found.add("implied_challenge")
    if "Sibling consistency:" in notes:
        found.add("sibling_opposite_views")
    if "could not be ranked" in notes:
        found.add("shared_evidence_unranked")
    if "equally supports" in notes:
        found.add("shared_evidence_kept_separate")
    if "most compelling fit" in notes:
        found.add("shared_evidence_most_compelling")
    if "this row kept by" in notes:
        found.add("precedence_resolved")
    if "no rule picks one" in notes:
        found.add("distinct_unresolved")
    if "could not be reconciled automatically" in notes:
        found.add("conflict_unresolved_or_scope_needs_human")
    if "merged to keep one row per asset" in notes:
        found.add("distinct_same_view_merged")
    if "Merged from related assets:" in notes:
        found.add("near_leaf_merged_or_superseded")
    if "Checker: unconfirmed" in notes or "Unclear checker fields" in notes:
        found.add("checker_unclear")
    if "Checker: not run" in notes:
        found.add("checker_missing")
    if "Low confidence" in notes:
        found.add("low_confidence")
    if "Within-source conflict" in notes:
        found.add("within_source_conflict")
    if "Uncertain view" in notes:
        found.add("uncertain_view")
    if "evidence_strength" in notes:
        found.add("checker_thin_or_strength_missing")
    if "Basis: inferred" in notes:
        found.add("basis_inferred")
    if "Basis: forecast_delta" in notes:
        found.add("basis_forecast_delta")
    if "Evidence check:" in notes:
        found.add("evidence_degraded_or_visual")
    if "Call language:" in notes:
        found.add("call_language_downgraded")
    if "Page check:" in notes:
        found.add("page_check")
    return found


_REVIEW_WORDING = {
    "arbiter_resolved", "implied_challenge", "sibling_opposite_views", "shared_evidence_unranked",
    "precedence_resolved", "distinct_unresolved", "conflict_unresolved_or_scope_needs_human",
    "near_leaf_merged_or_superseded", "checker_unclear", "checker_missing", "low_confidence",
    "within_source_conflict", "uncertain_view",
}


def measure_row_flag(row: dict[str, str]) -> tuple[str, str]:
    """(flag the row's visible facts explain, what explained it). Facts visible on a
    row are the score, the view and the note wording. A within-source conflict and
    a failed near-leaf cluster flag a row with no note, so neither is visible here."""
    notes = row.get("Reviewer Notes") or ""
    try:
        score = int(row.get("confidence") or "")
    except ValueError:
        score = None
    if score is not None and score < 50:
        return "strong_review", "low_confidence"
    if (row.get("View") or "").strip() == "UNCERTAIN":
        return "review", "uncertain_view"
    judged = sorted(measure_note_reasons(notes) & _REVIEW_WORDING)
    return ("review", judged[0]) if judged else ("none", "")


def measure_pages_from_wording(locator: str) -> tuple[int | None, tuple[int, ...]]:
    """Both page readers on one locator: the loose `confidence._cited_page` and the
    quote-aware `pagecheck.cited_pages`."""
    return confidence._cited_page(locator), pagecheck.cited_pages(locator)


def measure_page_readers(locators: Iterable[str]) -> dict[str, int]:
    """How often the two readers disagree on the first page."""
    total = disagree = no_page = multi = shortened = 0
    for locator in locators:
        loose, strict = measure_pages_from_wording(locator)
        total += 1
        no_page += not strict
        multi += len(strict) > 1
        disagree += loose != (strict[0] if strict else None)
        shortened += bool(re.search(r"\bpp?\.?\s*\d+\s*(?:,|&|and)\s*\d+", locator, re.IGNORECASE))
    return {"locators": total, "no_page": no_page, "several_pages": multi, "first_page_disagrees": disagree, "number_list_after_page": shortened}


# --------------------------------------------------------------------------- #
# Reading saved artifacts
# --------------------------------------------------------------------------- #


def table(path: Path, *, escaped: bool = False) -> tuple[list[str], list[dict[str, str]]]:
    return read_csv(path, spreadsheet_escaped=escaped)


def clean(value: str) -> str:
    return clean_cell(value)


def pages_from_audit(cell: str) -> tuple[int, ...]:
    """The audit's own page list, written by `_pages_text` as `p.3, p.4`."""
    return tuple(int(item) for item in re.findall(r"p\.(\d+)", cell or ""))


def iso_from_text(text: str) -> str | None:
    match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", (text or "").strip())
    if not match:
        return None
    try:
        return date(int(match.group(3)), int(match.group(2)), int(match.group(1))).isoformat()
    except ValueError:
        return None


def chunk_ref(chunk_id: str) -> rc.ChunkRef:
    """Measurement of a code-generated token. Task 08 records the kind when the chunk
    is made, so no one parses this."""
    pages = assemble.pdf_chunk_pages(chunk_id)
    if pages:
        return rc.ChunkRef(chunk_id, "paired_pdf_pages", pages, None, None)
    match = re.fullmatch(r"char:(\d+)-(\d+)", chunk_id)
    if match:
        return rc.ChunkRef(chunk_id, "text_chars", (), int(match.group(1)), int(match.group(2)))
    match = re.fullmatch(r"p(\d+)-(\d+)", chunk_id)
    if match:
        return rc.ChunkRef(chunk_id, "native_pdf_pages", tuple(range(int(match.group(1)), int(match.group(2)) + 1)), None, None)
    raise UnsupportedShape("unknown chunk id shape")


def region_specific(locator: str, cited: tuple[int, ...]) -> bool:
    """Today's `_has_specific_visual_locator` test with `cited_pages` in place of the
    loose page reader, and nothing else changed."""
    lowered = locator.lower()
    if not cited and not re.search(r"\bchar:\d+-\d+\b", lowered):
        return False
    if re.fullmatch(r"\s*p\.?\s*\d+\s*", lowered) or re.fullmatch(r"\s*char:\d+-\d+\s*", lowered):
        return False
    keywords = ("table", "figure", "fig.", "grid", "chart", "dashboard", "matrix", "caption", "heading", "panel", "view")
    return any(word in lowered for word in keywords) or " - " in lowered or "\u2014" in locator or "\u2013" in locator


def intake_locator(locator: str) -> tuple[tuple[int, ...], str, bool]:
    """The one permitted read of a model's locator wording: at candidate intake, with
    the quote-aware parser. Downstream reads only these structured values. Page numbers
    are 1-indexed, so a cited page below 1 is not a page."""
    cited = tuple(page for page in pagecheck.cited_pages(locator) if page >= 1)
    return cited, pagecheck.strip_page(display_locator(locator)), region_specific(locator, cited)


def char_span(snapshot: str, spans: tuple[str, ...]) -> rc.CharSpan | None:
    """Raw offsets when every span is verbatim, in order, else none. A normalized match
    has offsets only in the normalized text, which are not offsets in the file."""
    cursor = 0
    start: int | None = None
    for span in (item.strip() for item in spans):
        index = snapshot.find(span, cursor)
        if index < 0:
            return None
        start = index if start is None else start
        cursor = index + len(span)
    return rc.CharSpan(start, cursor) if start is not None and cursor > start else None


def manifest_provenance(text: str) -> dict[str, str]:
    """The provenance lines `provenance.manifest_lines` writes. Generated by code."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        for key, label in (("commit", "- code commit: "), ("tree", "- working tree (src, prompts, taxonomy): "),
                           ("implementation", "- implementation hash: "),
                           ("taxonomy", "- taxonomy/Asset Class List - Locked.csv: ")):
            if line.startswith(label) and key not in values:
                values[key] = line[len(label):].strip()
    return values


def full_taxonomy_hash(prefix: str) -> str:
    from marketsrecon.provenance import TAXONOMY_FILE
    from marketsrecon.resources import PACKAGE_ROOT

    digest = sha256_file(PACKAGE_ROOT / TAXONOMY_FILE)
    if not digest.startswith(prefix):
        raise UnsupportedShape("taxonomy changed since the recorded run")
    return digest


# --------------------------------------------------------------------------- #
# Corrected control: a complete, strictly validated results file
# --------------------------------------------------------------------------- #


@dataclass
class ScoredCall:
    index: int
    candidate: CandidateCall
    record: rc.Candidate
    scored: confidence.ConfidenceResult | None
    hard_failure: str
    verdict: CheckVerdict | None
    read_quality: bool = False
    failure: dict[str, str] | None = None
    audit: dict[str, str] | None = None
    by_columns: bool = False


@dataclass
class TrackedRow:
    """One row as it moves through reconciliation."""

    firm: str
    firm_key: str
    leaf: str
    view: str
    source: str
    date: str
    confidence: int
    band: str
    basis: str
    calls: list[int]
    decisions: list[str] = field(default_factory=list)
    displaced: list[int] = field(default_factory=list)
    open_decisions: list[str] = field(default_factory=list)
    open_reason: list[tuple[str, str]] = field(default_factory=list)
    near_leaf_kind: str = ""
    near_leaf_decision: str = ""


@dataclass
class ControlBuild:
    results: rc.ResultsFile
    problems: list[str]
    schema_errors: list[str]
    round_trip: bool
    projection: dict[str, dict[str, Any]]
    flag_mismatches: int
    reason_sources: Counter
    columns_found: Counter
    page_outcomes: Counter
    candidate_locators: list[str]
    table_visual_without_region: int
    char_spans: Counter
    score_mismatches: int
    hard_failure_mismatches: int
    gate_disagreements: int
    table_visual_candidates: int
    wording_mismatches: int
    lost_retained_evidence: int


def build_control(root: Path, run: str = "live") -> ControlBuild:
    live = root / run
    taxonomy = load_taxonomy()
    _, source_rows_csv = table(root / "sources.csv")
    manifest = manifest_provenance((live / "control/manifest.md").read_text(encoding="utf-8"))
    reconcile_prov = manifest_provenance((live / "reconciled/reconcile-summary.md").read_text(encoding="utf-8"))
    attempts = json.loads((live / "model-records/index.json").read_text(encoding="utf-8"))["attempts"]

    prompt_hashes: dict[str, dict[str, str]] = defaultdict(dict)
    settings: dict[str, dict[str, rc.ModelSetting]] = defaultdict(dict)
    stage_groups = {"analyze": "extraction", "checker": "extraction", "arbiter": "extraction",
                    "shared_evidence": "extraction", "reconcile_scope": "exact_scope", "reconcile_nearleaf": "exact_scope"}
    records_by_stage: dict[str, list[rc.ModelRecordRef]] = defaultdict(list)
    checker_record: dict[str, rc.ModelRecordRef] = {}
    arbiter_record: dict[tuple[str, str], rc.ModelRecordRef] = {}
    last_started = ""
    for attempt in attempts:
        group = stage_groups.get(attempt["stage"])
        if group is None:
            continue  # digests and firm pages read results; they make no call of record here
        data = json.loads((live / "model-records" / attempt["file"]).read_text(encoding="utf-8"))
        prompt_hashes[group][data["prompt_file_name"]] = data["prompt_file_hash"]
        settings[group][attempt["stage"]] = rc.ModelSetting(attempt["stage"], data["engine"], data["model"], data["effort"])
        reference = rc.ModelRecordRef(attempt["call_id"], attempt["attempt"])
        records_by_stage[attempt["stage"]].append(reference)
        last_started = max(last_started, attempt["started_at"])
        if attempt["stage"] == "checker":
            checker_record[attempt["source_id"]] = reference
        elif attempt["stage"] == "arbiter":
            arbiter_record[(data["inputs"]["source_id"], data["inputs"]["sub_asset_class"])] = reference

    def processing(stage: str, prov: dict[str, str]) -> rc.ProcessingRef:
        tax = full_taxonomy_hash(manifest["taxonomy"])
        clean_tree = {"clean": True}.get(prov["tree"], False if prov["tree"] != "unknown" else None)
        models = tuple(settings[stage][name] for name in sorted(settings[stage]))
        pid = rc.processing_id(stage, prov["commit"], clean_tree, prov["implementation"], tax, dict(prompt_hashes[stage]), models)
        return rc.ProcessingRef(pid, stage, prov["commit"], clean_tree, prov["implementation"], tax, dict(prompt_hashes[stage]), models)

    source_processing = processing("extraction", manifest)
    reconcile_processing = processing("exact_scope", reconcile_prov)

    # Documents, candidates, recorded verdicts and deterministic rescoring.
    documents: dict[str, rc.DocumentVersion] = {}
    title_to_source: dict[str, str] = {}
    calls: list[ScoredCall] = []
    snapshots: dict[str, str] = {}
    pdf_paths: dict[str, Path] = {}
    identity_counts: Counter = Counter()
    char_spans: Counter = Counter()
    candidate_locators: list[str] = []
    gate_disagreements = table_visual_candidates = 0
    for source in source_rows_csv:
        source_id = slugify(f"{source['Firm']} {source['Title']}")
        work = live / "work/control" / source_id
        meta = json.loads((work / "ingest_meta.json").read_text(encoding="utf-8"))
        markdown = work / Path(source["local_file"]).name
        pdf_path = Path(meta["pdf_file"]) if meta.get("pdf_file") else None
        pdf_local = work / pdf_path.name if pdf_path else None
        source_hash, pdf_hash = sha256_file(markdown), sha256_file(pdf_local) if pdf_local else None
        doc_id = rc.document_version_id(source_id, source_hash, pdf_hash)
        documents[source_id] = rc.DocumentVersion(
            document_version_id=doc_id, source_id=source_id, firm=source["Firm"], firm_key=normalize_firm(source["Firm"]),
            title=source["Title"], url=source["Source Link"], source_type=meta["source_type"], date_text=meta["date"],
            date_iso=iso_from_text(meta["date"]), date_from=meta["date_from"], group_id=None, source_sha256=source_hash,
            pdf_sha256=pdf_hash, pdf_page_count=meta.get("pdf_page_count"), flagged_pages=tuple(meta.get("flagged_pages") or ()),
            scrambled_pages=tuple(meta.get("pdf_scrambled_pages") or ()), ocr_pages=tuple(meta.get("pdf_ocr_pages") or ()),
        )
        title_to_source[source["Title"]] = source_id
        snapshot = (work / "snapshot.txt").read_text(encoding="utf-8")
        pdf_text = (work / "pdf_snapshot.txt").read_text(encoding="utf-8") if pdf_local else ""
        snapshots[source_id] = snapshot
        if pdf_local:
            pdf_paths[source_id] = pdf_local
        spans = run_module._pdf_page_spans(pdf_text, run_module._pdf_page_texts(pdf_local), frozenset(meta.get("pdf_ocr_pages") or ())) if pdf_local else None
        verdicts = {
            item["index"]: CheckVerdict.from_mapping(item)
            for item in json.loads((work / "checker-verdicts.json").read_text(encoding="utf-8"))["verdicts"]
        }
        chunks = json.loads((work / "chunks.json").read_text(encoding="utf-8"))
        local_index = 0
        for chunk_number, chunk in enumerate(chunks):
            side = json.loads((work / "candidates" / f"chunk-{chunk_number}.json").read_text(encoding="utf-8"))
            if side["chunk_id"] != chunk["chunk_id"]:
                raise UnsupportedShape("chunk order differs from its sidecar")
            call_ref = None
            for record_path in side["records"]:
                match = re.fullmatch(r"attempt-([0-9a-f]+)-(\d+)\.json", Path(record_path).name)
                if match:
                    call_ref = rc.ModelRecordRef(match.group(1), int(match.group(2)))
            for raw in side["candidates"]:
                candidate = CandidateCall(
                    source_id=source_id, chunk_id=chunk["chunk_id"], sub_asset_raw=raw["sub_asset_raw"],
                    sub_asset_class=raw["sub_asset_class"], taxonomy_match=raw["taxonomy_match"], view=raw["view"],
                    call_language=raw["call_language"], evidence_kind=raw["evidence_kind"],
                    evidence_spans=tuple(raw["evidence_spans"]), locator=raw["locator"], reasoning=raw["reasoning"],
                    conflict=raw["conflict"], basis=raw["basis"], delta_value=raw["delta_value"], delta_unit=raw["delta_unit"],
                )
                candidate_locators.append(candidate.locator)
                identity = (doc_id, candidate.chunk_id, candidate.sub_asset_class, candidate.view,
                            tuple(rc.normalized_spans(candidate.evidence_spans)))
                occurrence = identity_counts[identity]
                identity_counts[identity] += 1
                cited, region, specific = intake_locator(candidate.locator)
                if candidate.evidence_kind != "prose":
                    table_visual_candidates += 1
                    gate_disagreements += specific != confidence._has_specific_visual_locator(candidate.locator)
                reference = chunk_ref(candidate.chunk_id)
                record = rc.Candidate(
                    candidate_id=rc.candidate_id(doc_id, candidate.chunk_id, candidate.sub_asset_class, candidate.view,
                                                 candidate.evidence_spans, occurrence),
                    document_version_id=doc_id, chunk=reference, occurrence=occurrence, sub_asset_raw=candidate.sub_asset_raw,
                    sub_asset_class=candidate.sub_asset_class, taxonomy_match=candidate.taxonomy_match, view=candidate.view,
                    call_language=candidate.call_language, evidence_kind=candidate.evidence_kind,
                    evidence_spans=candidate.evidence_spans, locator_text=candidate.locator, cited_pages=cited,
                    region_label=region, region_specific=specific, reasoning=candidate.reasoning, conflict=candidate.conflict, basis=candidate.basis,
                    delta_value=candidate.delta_value, delta_unit=candidate.delta_unit,
                    processing_id=source_processing.processing_id, model_record=call_ref, visual_verifier_record=None,
                )
                verdict = verdicts.get(local_index)
                local_index += 1
                chunk_pages = assemble.pdf_chunk_pages(candidate.chunk_id)
                hard_failure, scored = "", None
                scoring_text = run_module._pdf_chunk_text(pdf_text, spans, chunk_pages) if chunk_pages else snapshot
                scoring_pages = meta.get("pdf_page_count") if chunk_pages else meta.get("page_count")
                if chunk_pages and (not cited or not set(cited) <= set(chunk_pages)):
                    hard_failure = confidence.HARD_FAILURE_QUOTE
                else:
                    try:
                        scored = confidence.score_candidate(
                            candidate, taxonomy=taxonomy,
                            snapshot_text=scoring_text,
                            page_count=scoring_pages,
                            scrambled_pages=frozenset(meta.get("pdf_scrambled_pages") or ()) if chunk_pages else frozenset(meta.get("scrambled_pages") or ()),
                            ocr_pages=frozenset(meta.get("pdf_ocr_pages") or ()) if chunk_pages else frozenset(meta.get("ocr_pages") or ()),
                            visual_pages=frozenset(chunk_pages) if chunk_pages else frozenset(),
                            verdict=verdict, checker_enabled=True,
                        )
                    except ValueError as exc:
                        hard_failure = str(exc)
                calls.append(ScoredCall(len(calls), candidate, record, scored, hard_failure, verdict,
                                        confidence.snapshot_read_quality(scoring_text, page_count=scoring_pages)))

    # Join each internal failure row to its candidate, by every field it repeats.
    pool: dict[tuple, deque[int]] = defaultdict(deque)
    for call in calls:
        candidate = call.candidate
        pool[(candidate.source_id, candidate.chunk_id, candidate.sub_asset_class, candidate.view,
              clean(candidate.evidence_quote), clean(candidate.locator), clean(candidate.reasoning))].append(call.index)
    _, failure_rows = table(live / "control/failures.csv", escaped=True)
    hard_failure_mismatches = 0
    failure_calls: list[ScoredCall] = []
    for row in failure_rows:
        key = (row["source_id"], row["chunk_id"], row["sub_asset_class"], row["view"], row["evidence_quote"], row["locator"], row["reasoning"])
        if not pool.get(key):
            raise UnsupportedShape("a failure row has no candidate")
        call = calls[pool[key].popleft()]
        call.failure = row
        failure_calls.append(call)
        if call.hard_failure and call.hard_failure != row["reason_code"] and row["reason_code"] != "quote_not_found_visual":
            hard_failure_mismatches += 1
        if not call.hard_failure and row["reason_code"] in rc._NO_CALL_FAILURES:
            hard_failure_mismatches += 1
        if call.hard_failure and row["reason_code"] not in rc._NO_CALL_FAILURES:
            hard_failure_mismatches += 1

    # Join each source row's segments to candidates, primary first, then its audit row.
    _, source_rows = table(live / "control/output.csv")
    _, page_audit = table(live / "control/pagecheck-audit.csv", escaped=True)
    audit_queue = deque(page_audit)
    audit_position: dict[int, int] = {}
    tracked: list[TrackedRow] = []
    score_mismatches = 0
    pdf_page_text: dict[str, list[str]] = {}
    for row in source_rows:
        source_id_candidates: list[int] = []
        for position, segment in enumerate(commentary_from_row(row).segments):
            source_id = title_to_source[segment.title]
            matching = [
                call.index for call in calls
                if call.candidate.source_id == source_id and call.candidate.sub_asset_class == row["Sub-Asset Class"]
                and call.candidate.view == row["View"] and clean(call.candidate.evidence_quote) == segment.evidence
                and clean(call.candidate.reasoning) == segment.reasoning and call.audit is None
                and call.hard_failure == "" and (call.failure is None) == (position == 0)
            ]
            if not matching:
                raise UnsupportedShape("a row segment has no candidate")
            call = calls[matching[0]]
            audit = audit_queue.popleft()
            if audit["evidence"] != segment.evidence:
                raise UnsupportedShape("page audit order differs from the rows")
            call.audit = audit
            audit_position[call.index] = len(audit_position)
            if audit["outcome"] in ("confirmed", "corrected", "added"):
                if source_id not in pdf_page_text:
                    pdf_page_text[source_id] = pagecheck.load_pdf_pages(pdf_paths[source_id])
                call.by_columns = not pagecheck.found_pages(segment.evidence, pdf_page_text[source_id])
            source_id_candidates.append(call.index)
        primary = calls[source_id_candidates[0]]
        if str(primary.scored.confidence) != row["confidence"] or primary.scored.band != row["band"]:
            score_mismatches += 1
        tracked.append(TrackedRow(
            firm=row["Firm"], firm_key=normalize_firm(row["Firm"]), leaf=row["Sub-Asset Class"], view=row["View"],
            source=row["Source"], date=row["Date"], confidence=int(row["confidence"]), band=row["band"], basis=row["basis"],
            calls=source_id_candidates,
        ))
    if audit_queue:
        raise UnsupportedShape("page audit rows left over")

    # Validated calls and passages for every candidate that passed validation.
    call_records: list[rc.ValidatedCall] = []
    passage_records: list[rc.Passage] = []
    call_ids: dict[int, str] = {}
    table_visual_without_region = 0
    page_outcomes: Counter = Counter()
    columns_found: Counter = Counter()
    for call in calls:
        if call.scored is None:
            continue
        record, scored = call.record, call.scored
        cid = rc.call_id(record.candidate_id)
        pid = rc.passage_id(record.candidate_id)
        call_ids[call.index] = cid
        status = scored.checker_status
        document = documents[call.candidate.source_id]
        caps = []
        if scored.evidence_check.degraded:
            caps.append("degraded_evidence")
        if scored.evidence_check.visual_unverified_by_text and status != "confirmed":
            caps.append("visual_unconfirmed")
        if call.candidate.basis in ("forecast_delta", "inferred"):
            caps.append(call.candidate.basis)
        if status in ("unclear", "missing"):
            caps.append("checker_unconfirmed")
        if status == "confirmed" and scored.checker_strength == "thin":
            caps.append("checker_thin")
        call_records.append(rc.ValidatedCall(
            call_id=cid, candidate_id=record.candidate_id, passage_id=pid, confidence=scored.confidence, band=scored.band,
            review_status=scored.review_flag, effective_call_language=scored.call_language,
            read_quality_ok=call.read_quality,
            evidence_degraded=scored.evidence_check.degraded,
            visual_unverified_by_text=scored.evidence_check.visual_unverified_by_text,
            score_caps=tuple(caps), processing_id=source_processing.processing_id,
        ))
        origin = "pdf" if record.chunk.kind == "paired_pdf_pages" else "markdown"
        audit = call.audit
        marker = f" {PDF_READ_MARKER}" if origin == "pdf" else ""
        before = (display_locator(call.candidate.locator) + marker).strip()
        if audit is not None:
            outcome = audit["outcome"]
            found = pages_from_audit(audit["found_pages"])
            before, display = audit["locator_before"], audit["locator_after"]
        else:
            outcome = "not_checked"
            found, display = (), before
        pages = record.cited_pages if outcome in ("pdf_read", "no_pdf", "not_checked") else found if outcome in ("confirmed", "corrected", "added") else ()
        basis = {"pdf_read": "pdf_read", "no_pdf": "unverified", "not_checked": "unverified", "ambiguous": "ambiguous", "not_found": "not_found"}.get(
            outcome, "columns" if call.by_columns else "whole_page")
        page_outcomes[outcome] += 1
        if basis == "columns":
            columns_found[outcome] += 1
        if record.evidence_kind != "prose" and not record.region_label:
            table_visual_without_region += 1
        tier = scored.evidence_check.quote_match or "none"
        span_text = snapshots[call.candidate.source_id] if origin == "markdown" else ""
        span = char_span(span_text, record.evidence_spans) if span_text and record.evidence_kind == "prose" and tier == "exact" else None
        char_spans["set" if span else ("exact_pdf_chunk_unset" if tier == "exact" else "not_exact")] += 1
        verdict = call.verdict
        passage_records.append(rc.Passage(
            passage_id=pid, call_id=cid, document_version_id=record.document_version_id, source_title=document.title,
            evidence_key=rc.evidence_key(document.source_sha256, document.pdf_sha256, record.evidence_spans), evidence_kind=record.evidence_kind,
            spans=record.evidence_spans, reasoning=record.reasoning,
            locator=rc.Locator(cited_pages=record.cited_pages, pages=pages, found_pages=found, region_label=record.region_label,
                               char_span=span, display_before_check=before, display=display),
            match_basis=basis, page_outcome=outcome, evidence_origin=origin, quote_match=tier,
            checker=rc.CheckerFields(
                status=status,
                supports_view=verdict.supports_view if verdict and status in ("confirmed", "unclear") else None,
                forward_looking=verdict.forward_looking if verdict and status in ("confirmed", "unclear") else None,
                asset_match=verdict.asset_match if verdict and status in ("confirmed", "unclear") else None,
                evidence_strength=scored.checker_strength or None,
                note=verdict.note if verdict else "",
                model_record=checker_record.get(call.candidate.source_id) if verdict else None,
            ),
        ))

    # Page-checked passages in audit order, then the rest: projections rely on this order.
    passage_of_call = {record.call_id: record for record in passage_records}
    index_of_id = {cid: index for index, cid in call_ids.items()}
    passage_records = sorted(
        passage_records,
        key=lambda item: (0, audit_position[index_of_id[item.call_id]]) if index_of_id[item.call_id] in audit_position else (1, index_of_id[item.call_id]),
    )
    calls_by_id = {record.call_id: record for record in call_records}
    passages_by_id = {passage.passage_id: passage for passage in passage_records}

    def member_for(row: TrackedRow, role: str, firm: str | None = None) -> rc.DecisionMember:
        ids = tuple(call_ids[index] for index in row.calls)
        return rc.DecisionMember(role, ids[0], ids, row.leaf, row.view, row.confidence, row.band, row.basis, firm or row.firm, row.source, row.date)

    decisions: dict[str, rc.Decision] = {}

    def decide(stage: str, kind: str, members: list[rc.DecisionMember], *, verdict: str = "", rule: str = "", detail: str = "",
               reason: str = "", canonical: str | None = None, lanes: tuple[str, ...] = (), overlap: str = "",
               processing_ref: str = source_processing.processing_id, record: rc.ModelRecordRef | None = None) -> str:
        identifier = rc.decision_id(stage, kind, [(m.role, m.call_ids) for m in members], verdict=verdict, rule=rule, canonical_leaf=canonical)
        decisions[identifier] = rc.Decision(identifier, stage, kind, tuple(members), verdict, rule, detail, reason, canonical, lanes, overlap, processing_ref, record)
        return identifier

    # Assembly decisions.
    leaf_rows: dict[tuple[str, str], TrackedRow] = {}
    for row in tracked:
        primary = calls[row.calls[0]]
        leaf_rows[(primary.candidate.source_id, row.leaf)] = row
        if len(row.calls) > 1:
            members = [rc.DecisionMember("winner" if position == 0 else "merged", call_ids[index], (call_ids[index],),
                                         row.leaf, row.view, calls[index].scored.confidence, calls[index].scored.band,
                                         calls[index].candidate.basis, row.firm, row.source, row.date)
                       for position, index in enumerate(row.calls)]
            row.decisions.append(decide("assembly", "assembly_same_view", members))
    arbiter_groups: dict[tuple[str, str], list[ScoredCall]] = defaultdict(list)
    cross_leaf_groups: dict[tuple[str, str, tuple], list[ScoredCall]] = defaultdict(list)
    for call in calls:
        if not call.failure:
            continue
        code = call.failure["reason_code"]
        if code == "arbitrated_out":
            arbiter_groups[(call.candidate.source_id, call.candidate.sub_asset_class)].append(call)
        elif code == "duplicate_cross_leaf":
            cross_leaf_groups[(call.candidate.source_id, call.candidate.view,
                               tuple(sorted(set(rc.normalized_spans(call.candidate.evidence_spans)))))].append(call)
        elif code in ("unresolved_conflict", "implied_challenges_stated", "shared_evidence_weaker_fit"):
            if code != "shared_evidence_weaker_fit":
                raise UnsupportedShape(f"no {code} rows expected in this control")
    displaced_by_call: dict[int, int] = {}
    arbiter_decision_of: dict[int, str] = {}
    for (source_id, leaf), losers in arbiter_groups.items():
        winner_row = leaf_rows[(source_id, leaf)]
        winner_call = calls[winner_row.calls[0]]
        members = [rc.DecisionMember("winner", call_ids[winner_call.index], (call_ids[winner_call.index],), leaf, winner_row.view,
                                     winner_call.scored.confidence, winner_call.scored.band, winner_call.candidate.basis, winner_row.firm, winner_row.source, winner_row.date)]
        for loser in losers:
            members.append(rc.DecisionMember("arbitrated_out", call_ids[loser.index], (call_ids[loser.index],), leaf, loser.candidate.view,
                                             loser.scored.confidence, loser.scored.band, loser.candidate.basis, winner_row.firm, winner_row.source, winner_row.date))
            winner_row.displaced.append(loser.index)
            displaced_by_call[loser.index] = winner_call.index
        identifier = decide("assembly", "assembly_arbiter", members, record=arbiter_record.get((source_id, leaf)))
        winner_row.decisions.append(identifier)
        arbiter_decision_of[winner_call.index] = identifier
    cross_decision_of: dict[int, str] = {}
    for (source_id, view, span_key), dropped in cross_leaf_groups.items():
        keepers = [row for row in tracked
                   if calls[row.calls[0]].candidate.source_id == source_id and row.view == view
                   and tuple(sorted(set(rc.normalized_spans(calls[row.calls[0]].candidate.evidence_spans)))) == span_key]
        if not keepers:
            raise UnsupportedShape("a cross-leaf duplicate has no kept row")
        members = [member_for(row, "kept") for row in keepers]
        members += [rc.DecisionMember("dropped", call_ids[item.index], (call_ids[item.index],), item.candidate.sub_asset_class, view,
                                      item.scored.confidence, item.scored.band, item.candidate.basis, documents[source_id].firm, documents[source_id].title, documents[source_id].date_text)
                    for item in dropped]
        identifier = decide("assembly", "assembly_cross_leaf", members)
        for item in dropped:
            cross_decision_of[item.index] = identifier
        for row in keepers:
            row.decisions.append(identifier)

    # Shared-evidence groups, regrouped by the gate's own deterministic rule.
    weaker = [call for call in calls if call.failure and call.failure["reason_code"] == "shared_evidence_weaker_fit"]
    gate_inputs = []
    for position, row in enumerate(tracked):
        primary = calls[row.calls[0]].candidate
        gate_inputs.append(sharedevidence.Entry(position, primary.source_id, row.firm, documents[primary.source_id].title,
                                                primary.evidence_quote, primary.sub_asset_class, primary.view, primary.reasoning, primary.basis, "", ""))
    shared_decision_of: dict[int, str] = {}
    weaker_decision_of: dict[int, str] = {}
    row_decision_detail: dict[str, Any] = {}
    offset = len(tracked)
    for position, item in enumerate(weaker):
        candidate = item.candidate
        gate_inputs.append(sharedevidence.Entry(offset + position, candidate.source_id, "", "", candidate.evidence_quote, candidate.sub_asset_class,
                                                candidate.view, candidate.reasoning, candidate.basis, "", ""))
    for group in sharedevidence.build_groups(gate_inputs):
        members, rows_in_group = [], []
        for member in group.members:
            if member.row_id < offset:
                members.append(member_for(tracked[member.row_id], "kept"))
                rows_in_group.append(tracked[member.row_id])
            else:
                item = weaker[member.row_id - offset]
                members.append(rc.DecisionMember("dropped", call_ids[item.index], (call_ids[item.index],), item.candidate.sub_asset_class,
                                                 item.candidate.view, item.scored.confidence, item.scored.band, item.candidate.basis,
                                                 documents[item.candidate.source_id].firm, documents[item.candidate.source_id].title, documents[item.candidate.source_id].date_text))
        identifier = decide("shared_evidence", "assembly_shared_evidence", members,
                            record=records_by_stage["shared_evidence"][0] if records_by_stage["shared_evidence"] else None)
        for row in rows_in_group:
            row.decisions.append(identifier)
            shared_decision_of[id(row)] = identifier
            row_decision_detail[identifier] = group
        for member in group.members:
            if member.row_id >= offset:
                weaker_decision_of[weaker[member.row_id - offset].index] = identifier

    # Exact-leaf reconciliation, from its audit file.
    _, exact_audit = table(live / "reconciled/reconcile-audit.csv")
    by_key: dict[tuple, list[TrackedRow]] = defaultdict(list)
    for row in tracked:
        by_key[(row.firm, row.leaf, row.source, row.view, row.date)].append(row)
    exact_groups: dict[tuple[str, str], list[tuple[dict[str, str], TrackedRow]]] = defaultdict(list)
    for entry in exact_audit:
        matched = by_key[(entry["Firm"], entry["Sub-Asset Class"], entry["row_source"], entry["row_view"], entry["row_date"])]
        if len(matched) != 1:
            raise UnsupportedShape("an exact audit row does not map to one source row")
        exact_groups[(entry["Firm"], entry["Sub-Asset Class"])].append((entry, matched[0]))
    removed: set[int] = set()
    failure_records_reconcile: list[dict[str, Any]] = []
    for (firm, leaf), group in exact_groups.items():
        actions = {entry["action"] for entry, _ in group}
        first = group[0][0]
        role_of = {"winner": "winner", "merged": "merged", "superseded": "superseded", "kept_distinct": "kept_unresolved", "needs_human": "kept_unresolved"}
        members = [member_for(row, role_of[entry["action"]], entry["Firm"]) for entry, row in group]
        if actions <= {"winner", "merged"}:
            kind = "reconcile_exact_merge"
        elif actions <= {"winner", "superseded"}:
            kind = "reconcile_exact_precedence"
        else:
            kind = "reconcile_exact_unresolved"
        identifier = decide("exact_scope", kind, members, verdict=first["scope_verdict"], rule=first["precedence_rule"],
                            reason=first["scope_reason"], processing_ref=reconcile_processing.processing_id,
                            record=records_by_stage["reconcile_scope"][0] if records_by_stage["reconcile_scope"] else None)
        if kind == "reconcile_exact_unresolved":
            raise UnsupportedShape("no unresolved exact group expected in this control")
        winner = next(row for entry, row in group if entry["action"] == "winner")
        winner.decisions.append(identifier)
        for entry, row in group:
            if row is winner:
                continue
            removed.add(id(row))
            if entry["action"] == "merged":
                winner.decisions.extend(item for item in row.decisions if item not in winner.decisions)
                winner.calls.extend(row.calls)
                winner.displaced.extend(row.displaced)
            else:
                winner.displaced.extend(row.calls + row.displaced)
            failure_records_reconcile.append({
                "code": "merged_by_reconcile" if entry["action"] == "merged" else "superseded_by_reconcile", "row": row,
                "primary": row.calls[0], "winner": winner, "decision": identifier, "stage": "exact_scope",
            })
        if kind == "reconcile_exact_merge":
            winner.source = reconcile._pipe_join_dedupe([row.source for _, row in group])
            winner.date = reconcile._pipe_join_dedupe([row.date for _, row in group])
    tracked_after_exact = [row for row in tracked if id(row) not in removed]

    # Near-leaf reconciliation, from its audit file.
    _, near_audit = table(live / "reconciled/reconcile-nearleaf-audit.csv")
    near_key: dict[tuple, list[TrackedRow]] = defaultdict(list)
    for row in tracked_after_exact:
        near_key[(row.firm, row.leaf, row.view, row.source, row.date)].append(row)
    near_groups: dict[tuple, list[tuple[dict[str, str], TrackedRow]]] = defaultdict(list)
    for position, entry in enumerate(near_audit):
        matched = near_key[(entry["Firm"], entry["original_leaf"], entry["row_view"], entry["row_source"], entry["row_date"])]
        if len(matched) != 1:
            raise UnsupportedShape("a near-leaf audit row does not map to one row")
        key = (entry["Firm"], entry["canonical_leaf"], entry["mapping_reason"]) if entry["mapping_action"] != "kept" else ("kept", position)
        near_groups[key].append((entry, matched[0]))
    near_decision_record = records_by_stage["reconcile_nearleaf"][0] if records_by_stage["reconcile_nearleaf"] else None
    near_removed: set[int] = set()
    for key, group in near_groups.items():
        first = group[0][0]
        lanes = tuple(item.strip() for item in first["candidate_generation_rule"].split(" + ") if item.strip())
        if first["mapping_action"] == "kept":
            row = group[0][1]
            identifier = decide("near_leaf", "reconcile_near_leaf_distinct", [member_for(row, "kept", first["Firm"])], verdict=first["relationship_verdict"],
                                reason=first["mapping_reason"], lanes=lanes, overlap=first["token_overlap"],
                                processing_ref=reconcile_processing.processing_id, record=near_decision_record)
            row.decisions.append(identifier)
            continue
        actions = {entry["mapping_action"] for entry, _ in group}
        if "needs_human" in actions:
            raise UnsupportedShape("no failed near-leaf cluster expected in this control")
        kind = "reconcile_near_leaf_supersede" if "superseded" in actions else "reconcile_near_leaf_merge"
        members = [member_for(row, entry["mapping_action"], entry["Firm"]) for entry, row in group]
        identifier = decide("near_leaf", kind, members, verdict=first["relationship_verdict"], reason=first["mapping_reason"],
                            canonical=first["canonical_leaf"], lanes=lanes, overlap=first["token_overlap"],
                            processing_ref=reconcile_processing.processing_id, record=near_decision_record)
        winner = next(row for entry, row in group if entry["mapping_action"] == "winner")
        winner.decisions.append(identifier)
        winner.near_leaf_kind = kind
        winner.near_leaf_decision = identifier
        for entry, row in group:
            if row is winner:
                continue
            near_removed.add(id(row))
            winner.decisions.extend(item for item in row.decisions if item not in winner.decisions)
            winner.calls.extend(row.calls)
            winner.displaced.extend(row.displaced)
            failure_records_reconcile.append({
                "code": "near_leaf_merged" if entry["mapping_action"] == "merged" else "near_leaf_superseded", "row": row,
                "primary": row.calls[0], "winner": winner, "decision": identifier, "stage": "near_leaf",
            })
        winner.source = reconcile._pipe_join_dedupe([row.source for _, row in group])
        winner.date = reconcile._pipe_join_dedupe([row.date for _, row in group])
        winner.leaf = first["canonical_leaf"]
    final_tracked = [row for row in tracked_after_exact if id(row) not in near_removed]

    # Final rows become authoritative results.
    _, final_rows = table(live / "reconciled/output.csv")
    unmatched = deque(final_tracked)
    results_out: list[rc.AuthoritativeResult] = []
    flag_mismatches = 0
    reason_sources: Counter = Counter()
    wording_mismatches = 0
    row_of_result: dict[str, TrackedRow] = {}
    for ordinal, row in enumerate(final_rows):
        segments = commentary_from_row(row).segments
        matches = [item for item in unmatched
                   if item.firm == row["Firm"] and item.leaf == row["Sub-Asset Class"] and item.view == row["View"]
                   and len(item.calls) == len(segments)
                   and all(clean(calls[index].candidate.evidence_quote) == segment.evidence for index, segment in zip(item.calls, segments))]
        if len(matches) != 1:
            raise UnsupportedShape("a final row does not map to one tracked row")
        item = matches[0]
        unmatched.remove(item)
        contributing = [call_ids[index] for index in item.calls]
        pids = tuple(calls_by_id[cid].passage_id for cid in contributing)
        reasons = _control_reasons(item, calls, call_ids, calls_by_id, passages_by_id, decisions, reason_sources)
        reason_records = tuple(reasons)
        wording_mismatches += _review_codes(reason_records) != _review_wording(row.get("Reviewer Notes") or "", row["View"])
        status = rc.derive_review_status(reason_records)
        if status != row["review_flag"]:
            flag_mismatches += 1
        primary = calls[item.calls[0]]
        passage = passages_by_id[pids[0]]
        origin = rc.derive_row_origin(passages_by_id[pid].evidence_origin for pid in pids)
        locked = taxonomy.output_fields_for(row["Sub-Asset Class"])
        lineage = rc.Lineage(primary_call_id=contributing[0], contributing_call_ids=tuple(contributing),
                             displaced_call_ids=tuple(call_ids[index] for index in item.displaced),
                             decision_ids=tuple(dict.fromkeys(item.decisions)),
                             processing_ids=(source_processing.processing_id, reconcile_processing.processing_id))
        identifier = rc.result_id(normalize_firm(row["Firm"]), row["Sub-Asset Class"], row["View"], contributing)
        result = rc.AuthoritativeResult(
            result_id=identifier, result_version="ver_" + "0" * 32, output_ordinal=ordinal, firm=row["Firm"], firm_key=normalize_firm(row["Firm"]),
            sub_asset_class=row["Sub-Asset Class"], asset_class_category=locked["Asset Class Category"], canva_groupings=locked["Canva Groupings"],
            asset_class=locked["Asset Class"], view=row["View"], confidence=primary.scored.confidence, band=primary.scored.band,
            basis=primary.candidate.basis, checker_strength=passage.checker.evidence_strength, call_language=primary.scored.call_language,
            quote_match=passage.quote_match, review_status=status, review_reasons=reason_records,
            resolution=rc.Resolution("resolved", ()), passage_ids=pids, evidence_origin=origin, lineage=lineage, decision_ref=None,
            display=rc.ResultDisplay(date=row["Date"], source=row["Source"], url=row["URL"], reasoning=row["Reasoning"],
                                     verbatim_evidence=row["Verbatim Evidence"], locator=row["Locator"],
                                     reviewer_notes=row["Reviewer Notes"], full_commentary=row["Full Commentary"]),
        )
        result = replace(result, result_version=rc.result_version(result, passages_by_id, calls_by_id, {call.record.candidate_id: call.record for call in calls}))
        results_out.append(result)
        row_of_result[result.result_id] = item
    result_of_call = {cid: result for result in results_out for cid in result.lineage.contributing_call_ids}
    result_of_displaced = {cid: result for result in results_out for cid in result.lineage.displaced_call_ids}

    # Failures, in today's order: source rows, then reconcile rows.
    failure_records: list[rc.Failure] = []
    lost_retained_evidence = 0
    for call in failure_calls:
        code = call.failure["reason_code"]
        document = documents[call.candidate.source_id]
        cid = call_ids.get(call.index)
        related = result_of_call.get(cid) or result_of_displaced.get(cid)
        decision = {
            "arbitrated_out": arbiter_decision_of.get(displaced_by_call.get(call.index)),
            "duplicate_cross_leaf": cross_decision_of.get(call.index),
            "shared_evidence_weaker_fit": weaker_decision_of.get(call.index),
        }.get(code)
        if code == "duplicate_same_view":
            decision = next((d.decision_id for d in decisions.values() if d.kind == "assembly_same_view"
                             and any(cid in m.call_ids for m in d.members)), None)
            lost_retained_evidence += cid not in result_of_call
        stage = rc.FAILURE_STAGES[code]
        failure_records.append(rc.Failure(
            failure_id=rc.failure_id(code, stage, call.candidate.source_id, call.candidate.chunk_id, candidate=call.record.candidate_id, decision=decision, occurrence=0),
            reason_code=code, stage=stage, scope="candidate", occurrence=0, source_ref=call.candidate.source_id, firm=document.firm,
            source_display=document.title, sub_asset_class=call.candidate.sub_asset_class, view=call.candidate.view,
            document_version_id=call.record.document_version_id, chunk_id=call.candidate.chunk_id, candidate_id=call.record.candidate_id,
            call_id=cid, related_result_id=related.result_id if related else None, evidence_retained=bool(cid and cid in result_of_call),
            decision_id=decision, message=call.failure["message"], checker_strength=call.failure["checker_strength"] or None,
        ))
    for entry in failure_records_reconcile:
        primary = calls[entry["primary"]]
        cid = call_ids[primary.index]
        related = result_of_call.get(cid) or result_of_displaced.get(cid)
        retained = cid in result_of_call
        row: TrackedRow = entry["row"]
        code = entry["code"]
        message = _reconcile_failure_message(code, row, entry["winner"], decisions[entry["decision"]])
        source_ref = primary.candidate.source_id
        failure_records.append(rc.Failure(
            failure_id=rc.failure_id(code, entry["stage"], source_ref, "", candidate=primary.record.candidate_id, decision=entry["decision"], occurrence=0),
            reason_code=code, stage=entry["stage"], scope="candidate", occurrence=0, source_ref=source_ref, firm=row.firm, source_display=row.source,
            sub_asset_class=row.leaf, view=row.view, document_version_id=primary.record.document_version_id, chunk_id="", candidate_id=primary.record.candidate_id,
            call_id=cid, related_result_id=related.result_id if related else None, evidence_retained=retained, decision_id=entry["decision"],
            message=message, checker_strength=None,
        ))

    label = "control"
    results_file = rc.ResultsFile(
        schema_version="1.0", id_scheme="content-sha256-v1", content_sha256="0" * 64,
        batch=rc.Batch(rc.batch_id(label, [d.document_version_id for d in documents.values()]), label, last_started[:19] + "Z"),
        processing=(source_processing, reconcile_processing), documents=tuple(documents.values()),
        candidates=tuple(call.record for call in calls), validated_calls=tuple(call_records), passages=tuple(passage_records),
        decisions=tuple(decisions.values()), results=tuple(results_out), failures=tuple(failure_records),
    )
    results_file = replace(results_file, content_sha256=rc.content_sha256(results_file))
    problems = rc.results_problems(results_file, taxonomy=taxonomy)
    text = rc.dumps(results_file)
    round_trip = rc.parse_results(text) == results_file
    schema = json.loads((REPO / "src/marketsrecon/results_schema.json").read_text(encoding="utf-8"))
    schema_errors = json_schema_errors(schema, json.loads(text))
    projection = _control_projection(results_file, live, row_of_result, calls, taxonomy)
    return ControlBuild(
        results=results_file, problems=[strip_ids(item) for item in problems], schema_errors=schema_errors, round_trip=round_trip,
        projection=projection, flag_mismatches=flag_mismatches, reason_sources=reason_sources, columns_found=columns_found,
        page_outcomes=page_outcomes, candidate_locators=candidate_locators, table_visual_without_region=table_visual_without_region,
        char_spans=char_spans, score_mismatches=score_mismatches, hard_failure_mismatches=hard_failure_mismatches,
        gate_disagreements=gate_disagreements, table_visual_candidates=table_visual_candidates, wording_mismatches=wording_mismatches,
        lost_retained_evidence=lost_retained_evidence,
    )


def _reconcile_failure_message(code: str, row: TrackedRow, winner: TrackedRow, decision: rc.Decision) -> str:
    """Rendered as `reconcile._decide_key` and `apply_cluster` do. Display only."""
    distinct = f" (read as distinct claims: {decision.reason})" if decision.verdict == "distinct_claims" and decision.reason else ""
    winner_member = next(member for member in decision.members if member.role == "winner")
    source = winner_member.source_display
    if code == "merged_by_reconcile":
        return (f"same {row.view} view on '{row.leaf}' merged into the kept row from {source}; wording preserved in the merged commentary{distinct}")
    if code == "superseded_by_reconcile":
        return f"{row.view} superseded by {source}'s {winner_member.view} ({decision.rule}: {decision.rule_detail}){distinct}"
    if code == "near_leaf_merged":
        return (f"same {row.view} view on near-leaf '{row.leaf}' merged into the kept '{decision.canonical_leaf}' row from {source}; "
                "wording preserved in the merged commentary")
    return (f"{row.view} on '{row.leaf}' folded into {source}'s {winner_member.view} on '{decision.canonical_leaf}' as the more relevant collective call; flagged for review")


def _control_reasons(item, calls, call_ids, calls_by_id, passages_by_id, decisions, reason_sources) -> list[rc.ReviewReason]:
    """Every reason here comes from structure: candidates, verdicts, the page audit and
    decisions. Note wording is only compared with the result, in `_review_wording`."""
    reasons: list[rc.ReviewReason] = []

    def add(code: str, passage_id: str | None, decision: str | None) -> None:
        entry = rc.REVIEW_REASONS[code]
        reason_sources[entry.severity] += 1
        reasons.append(rc.ReviewReason(code, entry.severity, entry.stage, "passage" if passage_id else "result", passage_id, decision, ""))

    for position, index in enumerate(item.calls):
        call = calls[index]
        record = calls_by_id[call_ids[index]]
        passage = passages_by_id[record.passage_id]
        for code in rc.required_call_reasons(candidate=call.record, call=record, passage=passage):
            add(code, passage.passage_id if position else None, None)

    held = {call_ids[index] for index in item.calls}
    for identifier in dict.fromkeys(item.decisions):
        decision = decisions[identifier]
        if decision.kind == "assembly_arbiter":
            add("arbiter_resolved", None, identifier)
        elif decision.kind == "assembly_shared_evidence":
            others = [member for member in decision.members if not held & set(member.call_ids)]
            if any(member.role == "kept" for member in others):
                add("shared_evidence_kept_separate", None, identifier)
            if any(member.role == "dropped" for member in others):
                add("shared_evidence_most_compelling", None, identifier)
        elif decision.kind == "reconcile_exact_merge" and decision.verdict == "distinct_claims":
            add("distinct_same_view_merged", None, identifier)
        elif decision.kind == "reconcile_near_leaf_merge":
            add("near_leaf_merged", None, identifier)
        elif decision.kind == "reconcile_near_leaf_supersede":
            add("near_leaf_superseded", None, identifier)
        elif decision.kind not in ("assembly_same_view", "assembly_cross_leaf", "reconcile_exact_merge", "reconcile_near_leaf_distinct"):
            raise UnsupportedShape("a decision kind not expected in this control")
    return reasons


_COMPARED_REVIEW_CODES = {
    "arbiter_resolved": "arbiter_resolved",
    "near_leaf_merged": "near_leaf_merged_or_superseded",
    "near_leaf_superseded": "near_leaf_merged_or_superseded",
    "checker_unclear": "checker_unclear",
    "checker_missing": "checker_missing",
    "implied_challenge": "implied_challenge",
    "sibling_opposite_views": "sibling_opposite_views",
    "shared_evidence_unranked": "shared_evidence_unranked",
    "precedence_resolved": "precedence_resolved",
}


def _review_codes(reasons: Iterable[rc.ReviewReason]) -> set[str]:
    """Review-severity reasons built from structure, in the wording measure's terms."""
    return {_COMPARED_REVIEW_CODES[reason.code] for reason in reasons if reason.code in _COMPARED_REVIEW_CODES}


def _review_wording(notes: str, view: str) -> set[str]:
    """MEASUREMENT ONLY: the same reasons as the Reviewer Notes wording shows them."""
    return measure_note_reasons(notes) & set(_COMPARED_REVIEW_CODES.values())


def _control_projection(results_file: rc.ResultsFile, live: Path, row_of_result, calls, taxonomy) -> dict[str, dict[str, Any]]:
    """Project the file back to today's columns and compare every cell."""
    out: dict[str, dict[str, Any]] = {}
    passages = {p.passage_id: p for p in results_file.passages}
    candidates = {c.candidate_id: c for c in results_file.candidates}
    documents = {d.document_version_id: d for d in results_file.documents}
    calls_by_id = {c.call_id: c for c in results_file.validated_calls}

    def compare(name: str, expected: list[dict[str, str]], actual: list[dict[str, str]], columns: Iterable[str]) -> None:
        # Compared position by position, so row order counts.
        columns = list(columns)
        same = sum(1 for e, a in zip(expected, actual) for column in columns if clean(e.get(column, "") or "") == clean(a.get(column, "") or ""))
        by_column = Counter()
        for e, a in zip(expected, actual):
            for column in columns:
                if clean(e.get(column, "") or "") != clean(a.get(column, "") or ""):
                    by_column[column] += 1
        out[name] = {"rows_expected": len(expected), "rows_built": len(actual), "columns": len(columns),
                     "cells_equal": same, "cells_total": len(expected) * len(columns) if len(expected) == len(actual) else None,
                     "columns_differing": dict(by_column)}

    results = sorted(results_file.results, key=lambda r: r.output_ordinal)
    built_rows = []
    for result in results:
        d = result.display
        # Only the notes and the Date, Source and URL cells are stored display strings
        # here. The other commentary cells are rendered from passage fields.
        rendered = row_columns(Commentary(
            tuple(Segment(passages[item].source_title, passages[item].locator.display, passages[item].reasoning,
                          " ... ".join(passages[item].spans)) for item in result.passage_ids),
            d.reviewer_notes,
        ))
        built_rows.append({
            "Firm": result.firm, "Date": d.date, "Source": d.source, "URL": d.url, "Sub-Asset Class": result.sub_asset_class,
            "Asset Class Category": result.asset_class_category, "Canva Groupings": result.canva_groupings, "Asset Class": result.asset_class,
            "View": result.view, "Full Commentary": rendered["Full Commentary"], "Reasoning": rendered["Reasoning"],
            "Verbatim Evidence": rendered["Verbatim Evidence"],
            "Locator": rendered["Locator"], "Reviewer Notes": d.reviewer_notes, "confidence": str(result.confidence), "band": result.band,
            "review_flag": result.review_status, "basis": result.basis, "checker_strength": result.checker_strength or "",
            "call_language": result.call_language, "quote_match": "" if result.quote_match == "none" else result.quote_match,
            "evidence_origin": result.evidence_origin,
        })
    _, expected = table(live / "reconciled/output.csv")
    compare("output.csv (reconciled)", expected, built_rows, assemble.OUTPUT_COLUMNS)
    columns, expected = table(live / "deliverables/output-client.csv", escaped=True)
    compare("output-client.csv", expected, built_rows, columns)

    source_failures = [f for f in results_file.failures if f.reason_code not in rc._RECONCILE_FAILURES]
    reconcile_failures = [f for f in results_file.failures if f.reason_code in rc._RECONCILE_FAILURES]
    built_failures = []
    for failure in source_failures:
        candidate = candidates[failure.candidate_id]
        call = calls_by_id.get(failure.call_id) if failure.call_id else None
        built_failures.append({
            "reason_code": failure.reason_code, "message": failure.message, "source_id": failure.source_ref, "chunk_id": failure.chunk_id,
            "sub_asset_raw": candidate.sub_asset_raw, "sub_asset_class": candidate.sub_asset_class, "view": candidate.view,
            "taxonomy_match": candidate.taxonomy_match, "evidence_kind": candidate.evidence_kind,
            "evidence_quote": " ... ".join(candidate.evidence_spans), "locator": candidate.locator_text, "reasoning": candidate.reasoning,
            "basis": candidate.basis, "checker_strength": failure.checker_strength or "",
            "call_language": call.effective_call_language if call else confidence.effective_call_language(candidate)[0],
        })
    _, expected_failures = table(live / "control/failures.csv", escaped=True)
    compare("failures.csv", expected_failures, built_failures, assemble.FAILURE_COLUMNS)

    def client_row(failure: rc.Failure) -> dict[str, str]:
        what, why = assemble.client_failure_label(failure.reason_code)
        candidate = candidates.get(failure.candidate_id) if failure.candidate_id else None
        notes = failure.message or (candidate.reasoning if candidate else "") or (" ... ".join(candidate.evidence_spans) if candidate else "")
        return {"Firm": failure.firm, "Source": failure.source_display, "Sub-Asset Class": failure.sub_asset_class,
                "View (proposed)": failure.view or "", "What happened": what, "Explanation": why, "Evidence / notes": notes}

    # As the pipeline does it: source rows ranked by code, reconcile rows folded in by label.
    client_source = sorted((f for f in source_failures if f.reason_code not in assemble._CLIENT_FILE_EXCLUDED_CODES),
                           key=lambda f: assemble.client_failure_rank(f.reason_code))
    reconcile_rows = [client_row(f) for f in reconcile_failures]
    merged = export.merge_failure_rows([client_row(f) for f in client_source], reconcile_rows)
    _, expected_client = table(live / "deliverables/failures-client.csv", escaped=True)
    compare("failures-client.csv", expected_client, merged, export.CLIENT_FAILURE_COLUMNS)
    _, expected_reconcile = table(live / "reconciled/reconcile-failures-client.csv", escaped=True)
    compare("reconcile-failures-client.csv", expected_reconcile, reconcile_rows, export.CLIENT_FAILURE_COLUMNS)

    # Page-check audit: every page-checked passage, in the file's passage order.
    audit_rows = []
    for passage in results_file.passages:
        if passage.page_outcome == "not_checked":
            continue
        call = calls_by_id[passage.call_id]
        candidate = candidates[call.candidate_id]
        audit_rows.append({
            "Firm": documents[passage.document_version_id].firm, "Source": passage.source_title, "Sub-Asset Class": candidate.sub_asset_class,
            "View": candidate.view, "outcome": passage.page_outcome, "cited_pages": ", ".join(f"p.{p}" for p in passage.locator.cited_pages),
            "found_pages": ", ".join(f"p.{p}" for p in passage.locator.found_pages), "locator_before": passage.locator.display_before_check,
            "locator_after": passage.locator.display, "evidence": " ... ".join(passage.spans),
        })
    _, expected_audit = table(live / "control/pagecheck-audit.csv", escaped=True)
    compare("pagecheck-audit.csv", expected_audit, audit_rows, pagecheck.AUDIT_COLUMNS)

    # Reconcile audits, from decisions in list order.
    exact_rows = []
    for decision in results_file.decisions:
        if not decision.kind.startswith("reconcile_exact"):
            continue
        winner = next((m for m in decision.members if m.role == "winner"), None)
        surviving = "(all rows kept)" if winner is None else (
            reconcile._pipe_join_dedupe([m.source_display for m in decision.members]) if decision.kind == "reconcile_exact_merge" else winner.source_display)
        for member in decision.members:
            action = member.role
            if action == "kept_unresolved":
                action = "kept_distinct" if decision.verdict == "distinct_claims" else "needs_human"
            exact_rows.append({
                "Firm": member.firm_display, "Sub-Asset Class": member.sub_asset_class, "action": action,
                "scope_verdict": decision.verdict, "scope_reason": decision.reason, "precedence_rule": decision.rule, "row_view": member.view,
                "row_source": member.source_display, "row_date": member.date_display, "row_confidence": str(member.confidence),
                "row_band": member.band, "row_basis": member.basis, "surviving_row": surviving,
            })
    _, expected_exact = table(live / "reconciled/reconcile-audit.csv")
    compare("reconcile-audit.csv", expected_exact, exact_rows, reconcile.AUDIT_COLUMNS)

    near_rows = []
    for decision in results_file.decisions:
        if not decision.kind.startswith("reconcile_near_leaf"):
            continue
        for member in decision.members:
            near_rows.append({
                "Firm": member.firm_display, "original_leaf": member.sub_asset_class, "canonical_leaf": decision.canonical_leaf or "",
                "row_view": member.view, "row_source": member.source_display, "row_date": member.date_display, "join_type": "near_leaf",
                "candidate_generation_rule": " + ".join(decision.lanes), "token_overlap": decision.token_overlap,
                "relationship_verdict": decision.verdict, "mapping_action": "needs_human" if member.role == "kept_unresolved" else member.role,
                "review_required": "false" if member.role == "kept" else "true", "mapping_reason": decision.reason,
            })
    _, expected_near = table(live / "reconciled/reconcile-nearleaf-audit.csv")
    compare("reconcile-nearleaf-audit.csv", expected_near, near_rows, reconcile.NEARLEAF_AUDIT_COLUMNS)

    # Coverage advisory: recomputed from the rows before the near-leaf pass.
    before_near = []
    for result in results:
        leaves = None
        for item in result.lineage.decision_ids:
            decision = next(d for d in results_file.decisions if d.decision_id == item)
            if decision.kind in ("reconcile_near_leaf_merge", "reconcile_near_leaf_supersede"):
                leaves = [m.sub_asset_class for m in decision.members]
        for position, leaf in enumerate(leaves or [result.sub_asset_class]):
            before_near.append(reconcile.row_from_raw({"Firm": result.firm, "Sub-Asset Class": leaf, "View": result.view}, "x", position))
    merged_sets = [frozenset(m.sub_asset_class for m in d.members) for d in results_file.decisions
                   if d.kind in ("reconcile_near_leaf_merge", "reconcile_near_leaf_supersede")]
    built_coverage = reconcile.coverage_advisory(before_near, taxonomy, merged_sets)
    _, expected_coverage = table(live / "reconciled/taxonomy-coverage-review.csv", escaped=True)
    compare("taxonomy-coverage-review.csv", expected_coverage, built_coverage, reconcile.COVERAGE_COLUMNS)
    return out


# --------------------------------------------------------------------------- #
# qv3: result-level records. Candidates and verdicts were not persisted.
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Qv3SavedResult:
    """Only saved final fields; no invented identity, calls, reasons or lineage.

    This is a compatibility projection, never an AuthoritativeResult or a
    complete results file. It stays in memory and is not printed in reports.
    """

    output_ordinal: rc.Ordinal
    firm: str
    firm_key: str
    sub_asset_class: str
    asset_class_category: str
    canva_groupings: str
    asset_class: str
    view: rc.View
    confidence: rc.Score
    band: rc.Band
    basis: rc.Basis
    checker_strength: rc.EvidenceStrength | None
    call_language: rc.CallLanguage
    quote_match: rc.QuoteMatch
    review_status: rc.ReviewStatus
    evidence_origin: rc.RowEvidenceOrigin
    display: rc.ResultDisplay


def saved_qv3_result(row: dict[str, str], ordinal: int) -> Qv3SavedResult:
    record = Qv3SavedResult(
        ordinal, row["Firm"], normalize_firm(row["Firm"]), row["Sub-Asset Class"],
        row["Asset Class Category"], row["Canva Groupings"], row["Asset Class"], row["View"],
        int(row["confidence"]), row["band"], row["basis"], row["checker_strength"] or None,
        row["call_language"], row["quote_match"] or "none", row["review_flag"], row["evidence_origin"],
        rc.ResultDisplay(*(row[key] for key in ("Date", "Source", "URL", "Reasoning", "Verbatim Evidence",
                                               "Locator", "Reviewer Notes", "Full Commentary"))),
    )
    return rc.decode(Qv3SavedResult, rc.to_plain(record))


@dataclass
class Qv3Build:
    results: int
    pre_reconcile_rows: int
    passages: int
    failures: int
    client_failures: int
    documents: int
    exact_audit: int
    near_audit: int
    audit_rows: int
    band_mismatches: int
    origin_mismatches: int
    page_rule_mismatches: int
    locator_problems: Counter
    review_rows: int
    explained: Counter
    unexplained_review: int
    over_explained: int
    measured_ids_unique: int
    readers: dict[str, dict[str, int]]
    outcomes: Counter
    resolution: Counter
    failure_candidates_buildable: int
    char_span_set: int
    char_span_tried: int
    region_labels: int
    flagged_page_violations: int
    gate_disagreements: int
    table_visual_failures: int
    saved_result_records: tuple[Qv3SavedResult, ...]


def build_qv3(poc: Path) -> Qv3Build:
    combined = poc / QV3_COMBINED
    runs = poc / QV3_RUNS
    _, rows = table(combined / "output.csv")
    _, pre = table(combined / "output.pre-reconcile.csv")
    _, failures = table(combined / "failures.csv")
    _, client_failures = table(combined / "failures-client.csv")
    _, exact = table(combined / "reconcile-audit.csv")
    _, near = table(combined / "reconcile-nearleaf-audit.csv")
    intake = json.loads((runs / "intake-manifest.json").read_text(encoding="utf-8"))

    # Page-audit rows align one to one with each split's row segments, in order.
    outcomes: Counter = Counter()
    page_rule_mismatches = 0
    locator_issues: Counter = Counter()
    region_labels = 0
    readers_final, readers_audit = [], []
    flagged_page_violations = 0
    audit_total = 0
    metas: dict[str, dict] = {}
    # Enumerate the manifest, never unpinned additions beside private fixtures.
    from tests.qv3_support import REFERENCE
    pinned = json.loads(REFERENCE.read_text(encoding="utf-8"))["files"]
    def paths(pattern: str) -> list[Path]:
        return sorted(poc / name for name in pinned if Path(name).match(pattern))

    for split in QV3_SPLITS:
        for meta_path in paths(f"{QV3_RUNS}/work/{split}/*/ingest_meta.json"):
            metas[meta_path.parent.name] = json.loads(meta_path.read_text(encoding="utf-8"))
    title_to_meta: dict[str, dict] = {}
    for split_csv in paths(f"{QV3_RUNS}/splits/split-*.csv"):
        for source in table(split_csv)[1]:
            title_to_meta[source["Title"]] = metas.get(slugify(f"{source['Firm']} {source['Title']}"), {})
    for split in QV3_SPLITS:
        _, audit = table(runs / split / "pagecheck-audit.csv")
        audit_total += len(audit)
        for record in audit:
            outcome = record["outcome"]
            outcomes[outcome] += 1
            cited = pages_from_audit(record["cited_pages"])
            found = pages_from_audit(record["found_pages"])
            readers_audit.append(record["locator_before"].replace(PDF_READ_MARKER, ""))
            pages = cited if outcome in ("pdf_read", "no_pdf") else found if outcome in ("confirmed", "corrected", "added") else ()
            shown = pagecheck.cited_pages(record["locator_after"].replace(PDF_READ_MARKER, ""))
            if tuple(pages) != tuple(shown):
                page_rule_mismatches += 1
            basis = {"pdf_read": "pdf_read", "no_pdf": "unverified", "ambiguous": "ambiguous", "not_found": "not_found"}.get(outcome, "whole_page")
            origin = "pdf" if outcome == "pdf_read" else "markdown"
            stub = _stub_passage(cited, tuple(pages), found, basis, outcome, origin)
            for problem in rc.locator_problems(stub):
                locator_issues[strip_ids(problem)] += 1
            region_labels += bool(pagecheck.strip_page(record["locator_before"].replace(PDF_READ_MARKER, "")).strip())
            if outcome == "pdf_read":
                flagged = set(title_to_meta.get(record["Source"], {}).get("flagged_pages") or ())
                if flagged and not set(pages) <= flagged:
                    flagged_page_violations += 1

    band_mismatches = origin_mismatches = 0
    explained: Counter = Counter()
    unexplained = over = review_rows = passages = 0
    measured_ids = Counter()
    char_set = char_tried = 0
    snapshots: dict[str, str] = {}
    for split in QV3_SPLITS:
        for snapshot in paths(f"{QV3_RUNS}/work/{split}/*/snapshot.txt"):
            snapshots[snapshot.parent.name] = snapshot.read_text(encoding="utf-8")
    title_to_snapshot = {}
    for split_csv in paths(f"{QV3_RUNS}/splits/split-*.csv"):
        for source in table(split_csv)[1]:
            title_to_snapshot[source["Title"]] = snapshots.get(slugify(f"{source['Firm']} {source['Title']}"), "")
    for row in rows:
        commentary = commentary_from_row(row)
        segments = commentary.segments
        passages += len(segments)
        readers_final.extend(segment.locator.replace(PDF_READ_MARKER, "") for segment in segments)
        if confidence.score_band(int(row["confidence"])) != row["band"]:
            band_mismatches += 1
        origins = ["pdf" if PDF_READ_MARKER in segment.locator else "markdown" for segment in segments]
        if rc.derive_row_origin(origins) != row["evidence_origin"]:
            origin_mismatches += 1
        flag, source = measure_row_flag(row)
        if row["review_flag"] != "none":
            review_rows += 1
            if flag == "none":
                unexplained += 1
            else:
                explained[source] += 1
        elif flag != "none":
            over += 1
        measured_ids[measure_result_key(row, segments)] += 1
        primary = segments[0] if segments else None
        if primary is not None and row.get("quote_match") == "exact" and PDF_READ_MARKER not in primary.locator:
            char_tried += 1
            snapshot = title_to_snapshot.get(primary.title, "")
            if snapshot and primary.evidence and snapshot.find(primary.evidence.split(" ... ")[0]) >= 0:
                char_set += 1

    resolution = Counter()
    for entry in exact:
        resolution[f"exact:{entry['action']}"] += 1
    for entry in near:
        resolution[f"near_leaf:{entry['mapping_action']}"] += 1

    buildable = sum(1 for failure in failures if failure["evidence_quote"] and failure["locator"])
    table_visual = [failure["locator"] for failure in failures if failure["evidence_kind"] in ("table", "visual")]
    gate_disagreements = sum(intake_locator(locator)[2] != confidence._has_specific_visual_locator(locator) for locator in table_visual)
    return Qv3Build(
        results=len(rows), pre_reconcile_rows=len(pre), passages=passages, failures=len(failures), client_failures=len(client_failures),
        documents=len(intake["sources"]), exact_audit=len(exact), near_audit=len(near), audit_rows=audit_total, band_mismatches=band_mismatches,
        origin_mismatches=origin_mismatches, page_rule_mismatches=page_rule_mismatches, locator_problems=locator_issues,
        review_rows=review_rows, explained=explained, unexplained_review=unexplained, over_explained=over,
        measured_ids_unique=len(measured_ids),
        readers={"final passages": measure_page_readers(readers_final), "failure rows": measure_page_readers(f["locator"] for f in failures),
                 "audit, before check": measure_page_readers(readers_audit)},
        outcomes=outcomes, resolution=resolution, failure_candidates_buildable=buildable,
        char_span_set=char_set, char_span_tried=char_tried, region_labels=region_labels, flagged_page_violations=flagged_page_violations,
        gate_disagreements=gate_disagreements, table_visual_failures=len(table_visual),
        saved_result_records=tuple(saved_qv3_result(row, ordinal) for ordinal, row in enumerate(rows)),
    )


def _stub_passage(cited, pages, found, basis, outcome, origin) -> rc.Passage:
    """A passage holding only what the locator rule reads."""
    blank = "pas_" + "0" * 32
    return rc.Passage(
        passage_id=blank, call_id="cal_" + "0" * 32, document_version_id="doc_" + "0" * 32, source_title="", evidence_key="evk_" + "0" * 32,
        evidence_kind="prose", spans=(), reasoning="", match_basis=basis, page_outcome=outcome, evidence_origin=origin, quote_match="none",
        locator=rc.Locator(cited_pages=tuple(cited), pages=tuple(pages), found_pages=tuple(found), region_label="", char_span=None, display_before_check="", display=""),
        checker=rc.CheckerFields("off", None, None, None, None, "", None),
    )


def measure_result_key(row: dict[str, str], segments: Iterable[Segment]) -> str:
    """A result id approximated from a final row: no chunk ids or call ids exist
    there, so the row's source titles and quotes stand in for its calls."""
    evidence = sorted({(segment.title, tuple(rc.normalized_spans([segment.evidence]))) for segment in segments})
    return rc._hash("res", {"firm": normalize_firm(row["Firm"]), "leaf": row["Sub-Asset Class"], "view": row["View"], "evidence": evidence})


# --------------------------------------------------------------------------- #
# Identifier schemes measured on real reruns
# --------------------------------------------------------------------------- #


def _pages_of(results: rc.ResultsFile, passage_id: str) -> tuple[int, ...] | None:
    return next((item.locator.pages for item in results.passages if item.passage_id == passage_id), None)


def measure_id_schemes(current: ControlBuild, corrected_root: Path, prior_root: Path | None) -> dict[str, Any]:
    """What the schemes do on real runs, using the contract's own identifiers. A replay
    changes nothing by design, so it shows stability only. The rerun against the
    predecessor control is the informative case: a known, small change."""
    replay = build_control(corrected_root, "replay-01").results
    now = current.results
    report: dict[str, Any] = {
        "replay": {
            "results": len(now.results),
            "ids_equal": sum(a.result_id == b.result_id for a, b in zip(now.results, replay.results)),
            "versions_equal": sum(a.result_version == b.result_version for a, b in zip(now.results, replay.results)),
            "content_hash_equal": now.content_sha256 == replay.content_sha256,
        }
    }
    if prior_root is not None:
        prior = build_control(prior_root).results
        before = {result.result_id: result for result in prior.results}
        after = {result.result_id: result for result in now.results}
        kept = set(before) & set(after)
        report["rerun"] = {
            "prior_results": len(prior.results),
            "results": len(now.results),
            "documents_kept": len({d.document_version_id for d in prior.documents} & {d.document_version_id for d in now.documents}),
            "documents": len(now.documents),
            "candidates_kept": len({c.candidate_id for c in prior.candidates} & {c.candidate_id for c in now.candidates}),
            "candidates": len(now.candidates),
            "ids_kept": len(kept),
            "ids_new": len(set(after) - set(before)),
            "ids_gone": len(set(before) - set(after)),
            "versions_equal": sum(before[item].result_version == after[item].result_version for item in kept),
            "versions_moved_by_pages": sum(
                before[item].result_version != after[item].result_version and any(
                    _pages_of(prior, passage) != _pages_of(now, passage) for passage in after[item].passage_ids
                )
                for item in kept
            ),
            "positions_holding_the_same_call": sum(
                a.result_id == b.result_id
                for a, b in zip(sorted(prior.results, key=lambda r: r.output_ordinal), sorted(now.results, key=lambda r: r.output_ordinal))
            ),
        }
    return report


# --------------------------------------------------------------------------- #
# Field coverage. A unit test keeps this complete against the dataclasses.
# --------------------------------------------------------------------------- #

SUPPLIED = "supplied"            # a saved artifact holds it
DERIVED = "derived"              # computed without a model and without reading wording
WORDING = "wording only"         # only note or locator wording shows it: measurement, not a source
PARTIAL = "partial"              # some records only; see the note
UNRECOVERABLE = "unrecoverable"  # no saved artifact holds it; Task 08 must record it
RESERVED = "reserved"            # null by design until Task 10


def contract_paths(record_type: type = rc.ResultsFile, prefix: str = "") -> list[str]:
    """Every leaf field path of the contract, by record: `Passage.locator.pages`."""
    hints = get_type_hints(record_type, include_extras=True)
    paths: list[str] = []
    for item in fields(record_type):
        hint = hints[item.name]
        nested = _nested_record(hint)
        name = f"{prefix or record_type.__name__}.{item.name}"
        if nested is None:
            paths.append(name)
        elif record_type is rc.ResultsFile:
            paths.extend(contract_paths(nested))
        else:
            paths.extend(contract_paths(nested, name))
    return paths


def _nested_record(hint: Any) -> type | None:
    if isinstance(hint, type) and is_dataclass(hint):
        return hint
    for arm in get_args(hint):
        found = _nested_record(arm)
        if found is not None:
            return found
    return None


def _coverage(q: str, c: str, producer: str, note: str = "") -> tuple[str, str, str, str]:
    return q, c, producer, note


_QUALIFIER_RECORD_FIELDS = (
    "kind", "quote", "document_version_id", "chunk.chunk_id", "chunk.kind", "chunk.pages",
    "chunk.char_start", "chunk.char_end", "evidence_origin", "sub_asset_class", "view",
    "physical_page", "char_span.start", "char_span.end", "target_candidate_id",
    "verification_status", "attachment_status", "candidate_cited_pages",
)


FIELD_COVERAGE: dict[str, tuple[str, str, str, str]] = {
    **{f"Candidate.{name}": _coverage(UNRECOVERABLE, UNRECOVERABLE, "experimental extraction")
       for name in ("scope", "horizon", "qualifiers.kind", "qualifiers.quote")},
    **{f"AuthoritativeResult.{name}": _coverage(UNRECOVERABLE, UNRECOVERABLE, "reconciliation")
       for name in ("scope", "horizon")},
    **{f"{record}.{name}": _coverage(UNRECOVERABLE, UNRECOVERABLE, producer)
       for record, producer in (("ValidatedQualifier", "validation"),
                                ("AuthoritativeResult.qualifiers", "reconciliation"),
                                ("Failure.qualifiers", "failing stage"))
       for name in _QUALIFIER_RECORD_FIELDS},
    **{f"Failure.rejected_qualifier.{name}": _coverage(UNRECOVERABLE, UNRECOVERABLE, "validation")
       for name in ("kind", "quote")},
    "ResultsFile.schema_version": _coverage(DERIVED, DERIVED, "results file writer"),
    "ResultsFile.id_scheme": _coverage(DERIVED, DERIVED, "results file writer"),
    "ResultsFile.content_sha256": _coverage(UNRECOVERABLE, DERIVED, "results file writer", "qv3 lacks the candidates and calls it covers"),
    "Batch.batch_id": _coverage(DERIVED, DERIVED, "batch start"),
    "Batch.label": _coverage(SUPPLIED, SUPPLIED, "batch start", "the run name"),
    "Batch.generated_at": _coverage(UNRECOVERABLE, UNRECOVERABLE, "results file writer", "neither run wrote a results file; control builder uses the last attempt start as a placeholder, not the file-write time"),
    "ProcessingRef.processing_id": _coverage(DERIVED, DERIVED, "each stage"),
    "ProcessingRef.stage": _coverage(SUPPLIED, SUPPLIED, "each stage"),
    "ProcessingRef.code_commit": _coverage(SUPPLIED, SUPPLIED, "each stage", "run manifest"),
    "ProcessingRef.working_tree_clean": _coverage(SUPPLIED, SUPPLIED, "each stage", "run manifest"),
    "ProcessingRef.implementation_sha256": _coverage(SUPPLIED, SUPPLIED, "each stage", "run manifest"),
    "ProcessingRef.taxonomy_sha256": _coverage(PARTIAL, PARTIAL, "each stage", "manifests keep 12 characters; the full hash comes from the unchanged locked file"),
    "ProcessingRef.prompt_sha256": _coverage(PARTIAL, SUPPLIED, "each stage", "qv3 manifests keep 12 characters; control attempt records keep the full hash"),
    "ProcessingRef.text_layout": _coverage(UNRECOVERABLE, UNRECOVERABLE, "extraction", "historical records do not carry the layout field"),
    "ProcessingRef.model_settings.stage": _coverage(SUPPLIED, SUPPLIED, "each stage"),
    "ProcessingRef.model_settings.engine": _coverage(SUPPLIED, SUPPLIED, "each stage"),
    "ProcessingRef.model_settings.model": _coverage(SUPPLIED, SUPPLIED, "each stage"),
    "ProcessingRef.model_settings.effort": _coverage(SUPPLIED, SUPPLIED, "each stage"),
    **{f"DocumentVersion.{name}": _coverage(SUPPLIED, SUPPLIED, "ingestion") for name in (
        "source_id", "firm", "title", "url", "source_type", "date_text", "date_from", "source_sha256", "pdf_sha256",
        "pdf_page_count", "flagged_pages", "scrambled_pages", "ocr_pages",
    )},
    "DocumentVersion.document_version_id": _coverage(DERIVED, DERIVED, "ingestion"),
    "DocumentVersion.firm_key": _coverage(DERIVED, DERIVED, "ingestion"),
    "DocumentVersion.date_iso": _coverage(DERIVED, DERIVED, "ingestion", "parsed once from the document date"),
    "DocumentVersion.group_id": _coverage(SUPPLIED, SUPPLIED, "ingestion", "no grouped sources in either dataset, so null"),
    # Candidates.
    "Candidate.candidate_id": _coverage(PARTIAL, DERIVED, "extraction", "qv3: failure rows only, and only with occurrence assumed"),
    "Candidate.document_version_id": _coverage(PARTIAL, DERIVED, "extraction", "qv3: failure rows only"),
    "Candidate.chunk.chunk_id": _coverage(PARTIAL, SUPPLIED, "extraction", "qv3: failure rows only"),
    "Candidate.chunk.kind": _coverage(PARTIAL, DERIVED, "ingestion", "qv3: failure rows only"),
    "Candidate.chunk.pages": _coverage(PARTIAL, DERIVED, "ingestion", "qv3: failure rows only"),
    "Candidate.chunk.char_start": _coverage(PARTIAL, DERIVED, "ingestion", "qv3: failure rows only"),
    "Candidate.chunk.char_end": _coverage(PARTIAL, DERIVED, "ingestion", "qv3: failure rows only"),
    "Candidate.occurrence": _coverage(UNRECOVERABLE, DERIVED, "extraction", "qv3 has no candidate order"),
    "Candidate.sub_asset_raw": _coverage(PARTIAL, SUPPLIED, "extraction", "qv3: failure rows only; D9 boundary"),
    "Candidate.sub_asset_class": _coverage(SUPPLIED, SUPPLIED, "extraction", "qv3: row and failure columns"),
    "Candidate.taxonomy_match": _coverage(PARTIAL, SUPPLIED, "extraction", "qv3: failure rows only; D9 boundary"),
    "Candidate.view": _coverage(SUPPLIED, SUPPLIED, "extraction", "qv3: row and failure columns"),
    "Candidate.call_language": _coverage(UNRECOVERABLE, SUPPLIED, "extraction", "qv3 keeps the effective language only"),
    "Candidate.evidence_kind": _coverage(PARTIAL, SUPPLIED, "extraction", "qv3: failure rows only; D9 boundary"),
    "Candidate.evidence_spans": _coverage(WORDING, SUPPLIED, "extraction", "qv3 keeps a joined quote; span boundaries only through the ellipsis wording (D9 boundary)"),
    "Candidate.locator_text": _coverage(PARTIAL, SUPPLIED, "extraction", "qv3: failure rows only; kept rows hold the display form"),
    "Candidate.cited_pages": _coverage(SUPPLIED, DERIVED, "candidate intake", "qv3: the audit's cited_pages column; control: parsed once at intake"),
    "Candidate.region_label": _coverage(WORDING, WORDING, "candidate intake", "parsed once at intake; the model gives one locator string and prompts cannot change here"),
    "Candidate.region_specific": _coverage(WORDING, WORDING, "candidate intake", "today's gate run once at intake, with the safe page read"),
    "Candidate.reasoning": _coverage(SUPPLIED, SUPPLIED, "extraction"),
    "Candidate.conflict": _coverage(UNRECOVERABLE, SUPPLIED, "extraction", "D9 boundary; no note shows it"),
    "Candidate.basis": _coverage(SUPPLIED, SUPPLIED, "extraction", "qv3: primary rows and failure rows together hold every candidate"),
    "Candidate.delta_value": _coverage(DERIVED, SUPPLIED, "extraction", "qv3 holds no forecast_delta candidate, so null"),
    "Candidate.delta_unit": _coverage(DERIVED, SUPPLIED, "extraction", "qv3 holds no forecast_delta candidate, so null"),
    "Candidate.processing_id": _coverage(DERIVED, DERIVED, "extraction"),
    "Candidate.model_record.call_id": _coverage(UNRECOVERABLE, SUPPLIED, "extraction", "qv3 has no attempt records"),
    "Candidate.model_record.attempt": _coverage(UNRECOVERABLE, SUPPLIED, "extraction", "qv3 has no attempt records"),
    "Candidate.visual_verifier_record.call_id": _coverage(RESERVED, RESERVED, "validation", "neither dataset recorded a verifier call"),
    "Candidate.visual_verifier_record.attempt": _coverage(RESERVED, RESERVED, "validation", "neither dataset recorded a verifier call"),
    # Validated calls.
    "ValidatedCall.call_id": _coverage(UNRECOVERABLE, DERIVED, "validation", "qv3 has no candidate ids for kept rows"),
    "ValidatedCall.candidate_id": _coverage(UNRECOVERABLE, DERIVED, "validation", "qv3 has no candidate ids for kept rows"),
    "ValidatedCall.passage_id": _coverage(UNRECOVERABLE, DERIVED, "validation", "qv3 has no candidate ids for kept rows"),
    "ValidatedCall.confidence": _coverage(PARTIAL, DERIVED, "validation", "qv3: primary rows only, not rescorable (D9); control: rescored and compared"),
    "ValidatedCall.band": _coverage(PARTIAL, DERIVED, "validation", "qv3: primary rows only"),
    "ValidatedCall.review_status": _coverage(UNRECOVERABLE, DERIVED, "validation", "qv3 keeps the row's merged flag only"),
    "ValidatedCall.review_policy": _coverage(UNRECOVERABLE, RESERVED, "validation", "historical calls omit the policy marker"),
    "ValidatedCall.effective_call_language": _coverage(PARTIAL, DERIVED, "validation", "qv3: primary rows and failure rows only"),
    "ValidatedCall.read_quality_ok": _coverage(PARTIAL, DERIVED, "validation", "no artifact stores it; computable from the saved snapshot only where the chunk is known"),
    "ValidatedCall.evidence_degraded": _coverage(WORDING, DERIVED, "validation", "qv3: only the Evidence check note"),
    "ValidatedCall.visual_unverified_by_text": _coverage(WORDING, DERIVED, "validation", "qv3: only the Evidence check note"),
    "ValidatedCall.score_caps": _coverage(WORDING, DERIVED, "validation", "qv3: only note wording"),
    "ValidatedCall.processing_id": _coverage(DERIVED, DERIVED, "validation"),
    # Passages.
    "Passage.passage_id": _coverage(UNRECOVERABLE, DERIVED, "validation", "qv3 has no candidate ids for kept rows"),
    "Passage.call_id": _coverage(UNRECOVERABLE, DERIVED, "validation", "qv3 has no candidate ids for kept rows"),
    "Passage.document_version_id": _coverage(DERIVED, DERIVED, "validation", "qv3: by source title within the firm"),
    "Passage.source_title": _coverage(SUPPLIED, SUPPLIED, "validation"),
    "Passage.evidence_key": _coverage(WORDING, DERIVED, "validation", "qv3: needs span boundaries"),
    "Passage.evidence_kind": _coverage(PARTIAL, SUPPLIED, "extraction", "qv3: retained duplicates' failure rows hold it; primary passages do not (D9 boundary)"),
    "Passage.spans": _coverage(WORDING, SUPPLIED, "extraction", "qv3 keeps a joined quote"),
    "Passage.reasoning": _coverage(SUPPLIED, SUPPLIED, "extraction"),
    "Passage.locator.cited_pages": _coverage(SUPPLIED, SUPPLIED, "candidate intake", "the audit's cited_pages column"),
    "Passage.locator.pages": _coverage(DERIVED, DERIVED, "page check", "from outcome, cited and found pages; equals the displayed page on every audit row"),
    "Passage.locator.found_pages": _coverage(SUPPLIED, SUPPLIED, "page check", "the audit's found_pages column"),
    "Passage.locator.region_label": _coverage(WORDING, WORDING, "candidate intake", "parsed once at intake"),
    "Passage.locator.char_span.start": _coverage(PARTIAL, DERIVED, "validation", "computable where a quote is verbatim in the snapshot; no artifact stores it"),
    "Passage.locator.char_span.end": _coverage(PARTIAL, DERIVED, "validation", "computable where a quote is verbatim in the snapshot; no artifact stores it"),
    "Passage.locator.display_before_check": _coverage(SUPPLIED, SUPPLIED, "page check", "the audit's locator_before column"),
    "Passage.locator.display": _coverage(SUPPLIED, SUPPLIED, "page check", "the audit's locator_after column"),
    "Passage.match_basis": _coverage(DERIVED, DERIVED, "page check", "qv3 predates the column read, so every hit is whole_page; control: recomputed from the PDF because the audit does not record it"),
    "Passage.page_outcome": _coverage(SUPPLIED, SUPPLIED, "page check", "the audit's outcome column"),
    "Passage.evidence_origin": _coverage(DERIVED, DERIVED, "validation", "from the outcome and, for the control, the chunk"),
    "Passage.quote_match": _coverage(PARTIAL, DERIVED, "validation", "qv3: primary passage only; control: rescored"),
    "Passage.checker.status": _coverage(WORDING, DERIVED, "validation", "qv3: only the Checker note; control: from the verdict"),
    "Passage.checker.supports_view": _coverage(UNRECOVERABLE, SUPPLIED, "checker", "D9 boundary"),
    "Passage.checker.forward_looking": _coverage(UNRECOVERABLE, SUPPLIED, "checker", "D9 boundary"),
    "Passage.checker.asset_match": _coverage(UNRECOVERABLE, SUPPLIED, "checker", "D9 boundary"),
    "Passage.checker.evidence_strength": _coverage(PARTIAL, SUPPLIED, "checker", "qv3: primary passage and failure rows only"),
    "Passage.checker.note": _coverage(WORDING, SUPPLIED, "checker", "qv3: only inside a note, when one was written"),
    "Passage.checker.model_record.call_id": _coverage(UNRECOVERABLE, SUPPLIED, "checker", "qv3 has no attempt records"),
    "Passage.checker.model_record.attempt": _coverage(UNRECOVERABLE, SUPPLIED, "checker", "qv3 has no attempt records"),
    # Decisions.
    "Decision.decision_id": _coverage(UNRECOVERABLE, DERIVED, "assembly, reconciliation", "qv3 members have no call ids"),
    "Decision.stage": _coverage(SUPPLIED, SUPPLIED, "assembly, reconciliation"),
    "Decision.kind": _coverage(PARTIAL, DERIVED, "assembly, reconciliation", "qv3: reconciliation audits only; assembly decisions from failure rows"),
    "Decision.members.role": _coverage(PARTIAL, SUPPLIED, "assembly, reconciliation", "qv3: reconciliation audits only"),
    "Decision.members.primary_call_id": _coverage(UNRECOVERABLE, DERIVED, "assembly, reconciliation", "qv3 audits name rows, not calls"),
    "Decision.members.call_ids": _coverage(UNRECOVERABLE, DERIVED, "assembly, reconciliation", "qv3 audits name rows, not calls"),
    "Decision.members.sub_asset_class": _coverage(SUPPLIED, SUPPLIED, "assembly, reconciliation"),
    "Decision.members.view": _coverage(SUPPLIED, SUPPLIED, "assembly, reconciliation"),
    "Decision.members.confidence": _coverage(PARTIAL, SUPPLIED, "assembly, reconciliation", "the near-leaf audit has no score; matched through rows"),
    "Decision.members.band": _coverage(PARTIAL, SUPPLIED, "assembly, reconciliation", "the near-leaf audit has no band; matched through rows"),
    "Decision.members.basis": _coverage(PARTIAL, SUPPLIED, "assembly, reconciliation", "the near-leaf audit has no basis; matched through rows"),
    "Decision.members.firm_display": _coverage(SUPPLIED, SUPPLIED, "assembly, reconciliation"),
    "Decision.members.source_display": _coverage(SUPPLIED, SUPPLIED, "assembly, reconciliation"),
    "Decision.members.date_display": _coverage(SUPPLIED, SUPPLIED, "assembly, reconciliation"),
    "Decision.verdict": _coverage(PARTIAL, SUPPLIED, "exact scope, near-leaf", "qv3: categorical audit fields, original verdict JSON absent"),
    "Decision.rule": _coverage(SUPPLIED, SUPPLIED, "exact scope"),
    "Decision.rule_detail": _coverage(WORDING, WORDING, "exact scope", "today only inside the note and failure message"),
    "Decision.reason": _coverage(SUPPLIED, SUPPLIED, "exact scope, near-leaf", "the audit's reason columns; arbiter and shared-evidence reasons in notes or attempt records"),
    "Decision.canonical_leaf": _coverage(SUPPLIED, SUPPLIED, "near-leaf"),
    "Decision.lanes": _coverage(SUPPLIED, SUPPLIED, "near-leaf"),
    "Decision.token_overlap": _coverage(SUPPLIED, SUPPLIED, "near-leaf"),
    "Decision.processing_id": _coverage(DERIVED, DERIVED, "assembly, reconciliation"),
    "Decision.model_record.call_id": _coverage(UNRECOVERABLE, PARTIAL, "assembly, reconciliation", "control: one attempt per batched stage, not bound to a decision; qv3 has no attempt records"),
    "Decision.model_record.attempt": _coverage(UNRECOVERABLE, PARTIAL, "assembly, reconciliation", "control: one attempt per batched stage, not bound to a decision; qv3 has no attempt records"),
    # Results.
    "AuthoritativeResult.result_id": _coverage(UNRECOVERABLE, DERIVED, "reconciliation", "qv3 has no call ids; a row-level stand-in is measured instead"),
    "AuthoritativeResult.result_version": _coverage(UNRECOVERABLE, DERIVED, "reconciliation", "qv3 lacks the checker fields it covers"),
    "AuthoritativeResult.output_ordinal": _coverage(SUPPLIED, SUPPLIED, "reconciliation", "row position"),
    **{f"AuthoritativeResult.{name}": _coverage(SUPPLIED, SUPPLIED, "reconciliation") for name in (
        "firm", "sub_asset_class", "asset_class_category", "canva_groupings", "asset_class", "view", "confidence", "band",
        "basis", "checker_strength", "call_language", "quote_match", "review_status", "evidence_origin",
    )},
    "AuthoritativeResult.firm_key": _coverage(DERIVED, DERIVED, "reconciliation"),
    "AuthoritativeResult.review_reasons.code": _coverage(WORDING, DERIVED, "each deciding stage", "control: from candidates, verdicts, the page audit and decisions, cross-checked against note wording; qv3: wording, and conflict is invisible"),
    "AuthoritativeResult.review_reasons.severity": _coverage(WORDING, DERIVED, "each deciding stage", "follows the code"),
    "AuthoritativeResult.review_reasons.stage": _coverage(WORDING, DERIVED, "each deciding stage", "follows the code"),
    "AuthoritativeResult.review_reasons.scope": _coverage(UNRECOVERABLE, DERIVED, "each deciding stage", "qv3 cannot bind a note to a passage except through retained-evidence wording"),
    "AuthoritativeResult.review_reasons.passage_id": _coverage(UNRECOVERABLE, DERIVED, "each deciding stage", "qv3 has no passage ids"),
    "AuthoritativeResult.review_reasons.decision_id": _coverage(UNRECOVERABLE, DERIVED, "each deciding stage", "qv3 has no decision ids"),
    "AuthoritativeResult.review_reasons.display_text": _coverage(WORDING, WORDING, "each deciding stage", "one notes cell holds them all; Task 08 records each"),
    "AuthoritativeResult.resolution.status": _coverage(DERIVED, DERIVED, "reconciliation", "from audit actions"),
    "AuthoritativeResult.resolution.unresolved_decision_ids": _coverage(UNRECOVERABLE, DERIVED, "reconciliation", "qv3 has no decision ids"),
    "AuthoritativeResult.passage_ids": _coverage(UNRECOVERABLE, DERIVED, "reconciliation", "qv3 has no passage ids; segments are recoverable"),
    "AuthoritativeResult.lineage.primary_call_id": _coverage(UNRECOVERABLE, DERIVED, "reconciliation", "qv3: row-level lineage only, as D10"),
    "AuthoritativeResult.lineage.contributing_call_ids": _coverage(UNRECOVERABLE, DERIVED, "reconciliation", "qv3: row-level lineage only, as D10"),
    "AuthoritativeResult.lineage.displaced_call_ids": _coverage(UNRECOVERABLE, DERIVED, "reconciliation", "qv3: row-level lineage only, as D10"),
    "AuthoritativeResult.lineage.decision_ids": _coverage(UNRECOVERABLE, DERIVED, "reconciliation", "qv3 has no decision ids"),
    "AuthoritativeResult.lineage.processing_ids": _coverage(DERIVED, DERIVED, "reconciliation"),
    "AuthoritativeResult.decision_ref.decisions_file": _coverage(RESERVED, RESERVED, "Task 10"),
    "AuthoritativeResult.decision_ref.decision_id": _coverage(RESERVED, RESERVED, "Task 10"),
    **{f"AuthoritativeResult.display.{name}": _coverage(SUPPLIED, SUPPLIED, "projection") for name in (
        "date", "source", "url", "reasoning", "verbatim_evidence", "locator", "reviewer_notes", "full_commentary",
    )},
    # Failures.
    "Failure.failure_id": _coverage(PARTIAL, DERIVED, "the failing stage", "qv3: needs candidate ids"),
    "Failure.reason_code": _coverage(SUPPLIED, SUPPLIED, "the failing stage", "reconcile rows: from the client label"),
    "Failure.stage": _coverage(DERIVED, DERIVED, "the failing stage", "follows the code"),
    "Failure.scope": _coverage(DERIVED, DERIVED, "the failing stage", "follows the code"),
    "Failure.occurrence": _coverage(UNRECOVERABLE, DERIVED, "the failing stage", "qv3 has no candidate order"),
    "Failure.source_ref": _coverage(PARTIAL, SUPPLIED, "the failing stage", "qv3: failure rows; reconcile rows hold only a source title"),
    "Failure.firm": _coverage(SUPPLIED, SUPPLIED, "the failing stage"),
    "Failure.source_display": _coverage(SUPPLIED, SUPPLIED, "the failing stage"),
    "Failure.sub_asset_class": _coverage(SUPPLIED, SUPPLIED, "the failing stage"),
    "Failure.view": _coverage(SUPPLIED, SUPPLIED, "the failing stage"),
    "Failure.document_version_id": _coverage(DERIVED, DERIVED, "the failing stage"),
    "Failure.chunk_id": _coverage(SUPPLIED, SUPPLIED, "the failing stage"),
    "Failure.candidate_id": _coverage(PARTIAL, DERIVED, "the failing stage", "qv3: computable with occurrence assumed"),
    "Failure.call_id": _coverage(UNRECOVERABLE, DERIVED, "the failing stage", "qv3 has no call ids"),
    "Failure.related_result_id": _coverage(UNRECOVERABLE, DERIVED, "the failing stage", "qv3 has no result ids"),
    "Failure.evidence_retained": _coverage(DERIVED, DERIVED, "the failing stage", "follows the code and the rows"),
    "Failure.decision_id": _coverage(UNRECOVERABLE, DERIVED, "the failing stage", "qv3 has no decision ids"),
    "Failure.message": _coverage(SUPPLIED, SUPPLIED, "the failing stage"),
    "Failure.checker_strength": _coverage(SUPPLIED, SUPPLIED, "the failing stage"),
}


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #


def _synthetic_cover_line(kinds: Counter, codes: Counter) -> str:
    """Stated from what the synthetic file actually holds, not assumed."""
    synthetic = synthetic_results()
    held_kinds = {decision.kind for decision in synthetic.decisions}
    held_codes = {reason.code for result in synthetic.results for reason in result.review_reasons}
    missing_kinds = sorted(kind for kind in rc._ROLES_BY_KIND if kind not in kinds and kind not in held_kinds)
    missing_codes = sorted(code for code in rc.REVIEW_REASONS if code not in codes and code not in held_codes)
    if missing_kinds or missing_codes:
        return f"Not covered by the synthetic file either: {missing_kinds + missing_codes}."
    return "The synthetic test file holds every absent kind and reason, so each of those shapes has validator coverage but no real-data evidence."


def render_report(qv3: Qv3Build, control: ControlBuild, schemes: dict[str, Any]) -> str:
    lines = [
        "# Results contract feasibility report",
        "",
        "Generated by `scripts/results_feasibility.py`. Read-only: no model call, no network, nothing written to the POC or the private controls. Field names and counts only.",
        "",
        "## Summary",
        "",
        "| | qv3 | corrected control |",
        "| --- | ---: | ---: |",
        f"| Authoritative results | {qv3.results} | {len(control.results.results)} |",
        f"| Supporting passages in those results | {qv3.passages} | {sum(len(r.passage_ids) for r in control.results.results)} |",
        f"| Rows before reconciliation | {qv3.pre_reconcile_rows} | 113 |",
        f"| Candidates persisted | failure rows only ({qv3.failures}) | {len(control.results.candidates)} |",
        f"| Failure rows, internal | {qv3.failures} | 87 |",
        f"| Failure rows, client | {qv3.client_failures} | 30 |",
        f"| Page-audit rows | {qv3.audit_rows} | 181 |",
        f"| Exact and near-leaf audit rows | {qv3.exact_audit} and {qv3.near_audit} | 22 and 16 |",
        "",
        "## Corrected control: complete file",
        "",
        f"A complete results file was built in memory: {len(control.results.documents)} documents, {len(control.results.candidates)} candidates, "
        f"{len(control.results.validated_calls)} validated calls, {len(control.results.passages)} passages, {len(control.results.decisions)} decisions, "
        f"{len(control.results.results)} results and {len(control.results.failures)} failures. It was not written to disk.",
        "",
        "`Batch.generated_at` is unrecoverable: the in-memory builder uses the last recorded attempt's start time only as a placeholder. Task 08 must record the actual results-file write time.",
        "",
        f"- Strict validation problems: {len(control.problems)}.",
        f"- JSON schema errors: {len(control.schema_errors)}.",
        f"- Round trip through JSON equal: {control.round_trip}.",
        f"- Rescored confidence or band differing from the saved row: {control.score_mismatches} of 113.",
        f"- Hard-failure disagreements between rescoring and the failure rows: {control.hard_failure_mismatches} of 87.",
        f"- Rows whose review flag differs from the strongest registered reason: {control.flag_mismatches} of {len(control.results.results)}.",
        f"- Reasons built from structure, by severity: {dict(sorted(control.reason_sources.items()))}.",
        f"- Rows where note wording shows different review reasons than structure gives (measurement): {control.wording_mismatches} of {len(control.results.results)}.",
        f"- Table or visual candidates where the region gate with the safe page read differs from today's gate: {control.gate_disagreements} of {control.table_visual_candidates}.",
        f"- `duplicate_same_view` rows whose evidence is in no result, because the kept row was later dropped: {control.lost_retained_evidence}.",
        f"- Page outcomes across all validated calls: {dict(sorted(control.page_outcomes.items()))}.",
        f"- Found only by reading columns, recomputed from the PDFs (the saved audit does not record it): {dict(sorted(control.columns_found.items()))}.",
        f"- Table or visual passages with no region label: {control.table_visual_without_region}.",
        f"- Character spans: {dict(sorted(control.char_spans.items()))}.",
        "",
    ]
    if control.problems:
        lines += ["Validation problems by kind:", ""]
        for problem, count in Counter(control.problems).most_common():
            lines.append(f"- {count} x {problem}")
        lines.append("")
    lines += [
        "### Projection back to today's columns",
        "",
        "Each file was rebuilt from the contract records and compared cell by cell, position by position, with the saved file, so row order counts. A stored value matches by construction, so this table is evidence only for rebuilt values. List order itself comes from the saved runs, because no producer exists yet. Rebuilt: confidence, band, review flag, basis, checker strength, call language, quote match, evidence origin and the taxonomy fields (from candidates, verdicts and rescoring); Full Commentary, Reasoning, Verbatim Evidence and Locator (rendered from passage fields); every candidate column of `failures.csv`; `cited_pages` and `evidence` of the page audit; reconcile failure messages; `surviving_row`; the client failure sort; and the whole coverage advisory. Stored: Date, Source, URL and Reviewer Notes; failure `message`; `found_pages` and the locator strings of the page audit; and the audit columns that decisions carry over.",
        "",
        "| File | Rows saved / built | Columns | Cells equal | Columns differing |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for name, item in control.projection.items():
        total = item["cells_total"]
        lines.append(f"| `{name}` | {item['rows_expected']} / {item['rows_built']} | {item['columns']} | {item['cells_equal']} of {total} | {item['columns_differing'] or 'none'} |")
    kinds = Counter(decision.kind for decision in control.results.decisions)
    codes = Counter(reason.code for result in control.results.results for reason in result.review_reasons)
    lines += [
        "",
        "### Shapes the real data did not exercise",
        "",
        f"Decision kinds present: {dict(sorted(kinds.items()))}.",
        "",
        "Decision kinds absent from the control: " + ", ".join(f"`{kind}`" for kind in sorted(rc._ROLES_BY_KIND) if kind not in kinds) + ".",
        "",
        f"Review reasons present: {dict(sorted(codes.items()))}.",
        "",
        "Review reasons absent from the control: " + ", ".join(f"`{code}`" for code in sorted(rc.REVIEW_REASONS) if code not in codes) + ".",
        "",
        _synthetic_cover_line(kinds, codes),
        "",
        "## qv3: result-level records",
        "",
        "qv3 persisted no candidates and no checker verdicts, so no complete file can be built (the D9 boundary). These checks apply to what exists.",
        "",
        f"- Band not following confidence: {qv3.band_mismatches} of {qv3.results}.",
        f"- Row evidence origin not following its passages: {qv3.origin_mismatches} of {qv3.results}.",
        f"- Page rule disagreeing with the page shown in the after-check locator: {qv3.page_rule_mismatches} of {qv3.audit_rows}.",
        f"- Locator rule problems: {sum(qv3.locator_problems.values())} of {qv3.audit_rows}.",
        f"- `pdf_read` pages outside the document's flagged pages: {qv3.flagged_page_violations}.",
        f"- Page outcomes: {dict(sorted(qv3.outcomes.items()))}.",
        f"- Reconciliation actions: {dict(sorted(qv3.resolution.items()))}.",
        f"- Primary verbatim prose quotes locatable in the raw snapshot: {qv3.char_span_set} of {qv3.char_span_tried}.",
        f"- Table or visual failure rows where the region gate with the safe page read differs from today's gate: {qv3.gate_disagreements} of {qv3.table_visual_failures}. Kept qv3 rows do not record their evidence kind.",
        "",
        "### Review flags against the registry (measured from wording)",
        "",
        f"`{qv3.review_rows}` rows are flagged. Their visible facts (score, view, note wording) explain `{sum(qv3.explained.values())}`: {dict(sorted(qv3.explained.items()))}.",
        f"`{qv3.unexplained_review}` flagged rows show no visible reason. Two registered reasons can flag a row with no note: `within_source_conflict` and `near_leaf_needs_human`. qv3 did not save `conflict`, so it cannot show which rows had a conflict that another reason also explains.",
        f"`{qv3.over_explained}` unflagged rows show review wording.",
        "",
        "## Page readers on real locators (measured from wording)",
        "",
        "`confidence._cited_page` against the quote-aware `pagecheck.cited_pages`. A synthetic test covers `S&P 500 table`, which the first reads as page 500.",
        "",
        "| Locators | Count | No page | Several pages | First page differs | Number list after a page |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, item in qv3.readers.items():
        lines.append(f"| qv3 {name} | {item['locators']} | {item['no_page']} | {item['several_pages']} | {item['first_page_disagrees']} | {item['number_list_after_page']} |")
    item = measure_page_readers(control.candidate_locators)
    lines.append(f"| control candidates, raw | {item['locators']} | {item['no_page']} | {item['several_pages']} | {item['first_page_disagrees']} | {item['number_list_after_page']} |")
    lines += [
        "",
        "## Identifier schemes on real reruns",
        "",
        "These use the contract's own identifiers, built for each run. A no-model replay changes nothing by design, so run-assigned sequence ids would match too and it proves stability only. The rerun is the informative case: the corrected control against its predecessor, a known, small change. Run-assigned sequence ids are row positions.",
        "",
        f"- Replay against the live run: {schemes['replay']['ids_equal']} of {schemes['replay']['results']} result ids equal, {schemes['replay']['versions_equal']} result versions equal, content hash equal: {schemes['replay']['content_hash_equal']}.",
    ]
    rerun = schemes.get("rerun")
    if rerun:
        lines += [
            f"- Rerun, documents: {rerun['documents_kept']} of {rerun['documents']} ids kept. Candidates: {rerun['candidates_kept']} of {rerun['candidates']} ids kept.",
            f"- Rerun, results ({rerun['prior_results']} to {rerun['results']}): {rerun['ids_kept']} ids kept, {rerun['ids_new']} new, {rerun['ids_gone']} gone.",
            f"- Rerun, of the {rerun['ids_kept']} ids kept: {rerun['versions_equal']} versions equal; {rerun['ids_kept'] - rerun['versions_equal']} moved while the call stood, {rerun['versions_moved_by_pages']} of them because a passage's page changed (the column read).",
            f"- Run-assigned sequence ids over the same rerun: {rerun['positions_holding_the_same_call']} of {rerun['results']} positions still hold the same call.",
        ]
    lines += [f"- qv3, row-level stand-in (qv3 has no call ids): {qv3.measured_ids_unique} distinct ids across {qv3.results} results."]
    lines += ["", "## Field coverage", "",
              "`supplied`: a saved artifact holds it. `derived`: computed with no model and no wording. `wording only`: only note or locator wording shows it, which is measurement, not a source. `partial`: some records only. `unrecoverable`: no saved artifact holds it, so Task 08 must record it. `reserved`: null until Task 10.",
              "",
              "| Field | qv3 | Control | Task 08 producer | Note |",
              "| --- | --- | --- | --- | --- |"]
    for path in contract_paths():
        q, c, producer, note = FIELD_COVERAGE[path]
        lines.append(f"| `{path}` | {q} | {c} | {producer} | {note} |")
    lines += ["", "## Fields that cannot be recovered", ""]
    for label, position in (("qv3", 0), ("corrected control", 1)):
        missing = [path for path in contract_paths() if FIELD_COVERAGE[path][position] == UNRECOVERABLE]
        wording = [path for path in contract_paths() if FIELD_COVERAGE[path][position] == WORDING]
        partial = [path for path in contract_paths() if FIELD_COVERAGE[path][position] == PARTIAL]
        lines += [f"### {label}", "",
                  f"Unrecoverable ({len(missing)}): " + (", ".join(f"`{item}`" for item in missing) or "none") + ".", "",
                  f"Only in wording ({len(wording)}): " + (", ".join(f"`{item}`" for item in wording) or "none") + ".", "",
                  f"Partial ({len(partial)}): " + (", ".join(f"`{item}`" for item in partial) or "none") + ".", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Results contract feasibility report (read-only).")
    parser.add_argument("--poc-root", required=True, type=Path)
    parser.add_argument("--control-root", required=True, type=Path)
    parser.add_argument("--prior-control-root", type=Path)
    parser.add_argument("--out", type=Path, help="write the report here; refused under the POC or private controls")
    args = parser.parse_args(argv)
    target = args.out.resolve() if args.out else None
    if target is not None:
        for protected in (args.poc_root, args.control_root, args.control_root.parent):
            if target.is_relative_to(protected.resolve()):
                parser.error("--out must be outside the POC and the private controls")
    qv3 = build_qv3(args.poc_root)
    control = build_control(args.control_root)
    schemes = measure_id_schemes(control, args.control_root, args.prior_control_root)
    report = render_report(qv3, control, schemes)
    if target is not None:
        target.write_text(report + "\n", encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
