"""Count page batches from saved Q1 and Q2 requests with a fake visual verifier."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import replace
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import ingest, results, run
from marketsrecon.llm import _parse_qualifier_only, parse_qualifier_response
from marketsrecon.recording import VisualPdfRequest
from scripts import grade_task28_continuation as grading
from scripts import report_task28_verification_cost as audit
from scripts import run_task29_qualifier_layout as layout


def qualifier_inputs(records, source, document):
    pdf = Path(source["pdf"]["path"])
    chunks = {part["chunk_id"]: part for part in source["archived_analyze_geometry"]["chunks"]}
    pending, qualifiers, pdf_texts = [], [], {}
    for record in records:
        if record["stage"] != "analyze" or record["source_id"] != source["source_id"] or record["status"] != "success":
            continue
        part = chunks[record["chunk_id"]]
        pages = tuple(part["physical_pages"])
        if not pages:
            continue
        chunk = ingest.Chunk(part["chunk_id"], part["locator"], pdf, kind=part["kind"], pages=pages)
        candidates, _ = parse_qualifier_response(record["response_text"])
        identified = [replace(candidate, candidate_id=f"{record['call_id']}-{index}")
                      for index, candidate in enumerate(candidates)]
        units, rejected = run._validate_qualifiers(
            chunk, identified, _parse_qualifier_only(record["raw_response_json"]), document,
            visual_pdf=VisualPdfRequest(pdf, pages, True), pdf_texts=pdf_texts, pending_pdf=pending,
        )
        layout.require(not rejected, "new path should retain each proposed PDF qualifier")
        qualifiers.extend(units)
    return qualifiers, pending


def replay_document(qualifiers, pending, source, original, page_budget):
    saved_judgments = defaultdict(set)
    saved_pages = set()
    for item in original["qualifiers"]:
        for probe in item["probes"]:
            saved_judgments[probe["page"], item["quote"]].add(probe["judgment"])
            if probe["judgment"] == "present_verbatim":
                saved_pages.add((item["chunk_id"], item["quote"], probe["page"]))
    counts = Counter()

    def fake_verifier(path, page, quotes):
        layout.require(path == Path(source["pdf"]["path"]) and page in source["archived_analyze_geometry"]["selected_physical_pages"],
                       "replay page differs from the sealed PDF scope")
        counts["replayed_visual_launches"] += 1
        judgments = {}
        for quote in quotes:
            alternatives = saved_judgments.get((page, quote), set())
            if len(alternatives) == 1:
                judgments[quote], = alternatives
            else:
                counts["unavailable_quote_page_verdicts"] += 1
        return judgments

    checked = run._verify_pdf_qualifiers(pending, fake_verifier, page_budget=page_budget)
    outcomes = [checked.get(unit, unit) for unit in qualifiers]
    counts.update(unit.verification_status for unit in outcomes)
    confirmed_pages = {(unit.chunk.chunk_id, unit.quote, unit.physical_page) for unit in outcomes
                       if unit.verification_status == "visual_verified"}
    counts["recorded_visual_launches"] = sum(item["visual_launches"] for item in original["qualifiers"])
    counts["saved_verbatim_locations"] = len(saved_pages)
    counts["saved_verbatim_locations_recovered"] = len(confirmed_pages & saved_pages)
    return counts


def replay():
    saved = layout.saved
    trial = saved.trial
    state = saved.read_private(saved.CONTINUATION / trial.OUTCOME, layout.OLD_OUTCOME)
    scope = saved.read_private(saved.ROOT / trial.SCOPE, grading.SCOPE_SHA)
    layout.require(state["status"] == "complete" and state["scope_sha256"] == grading.SCOPE_SHA,
                   "Task 28 continuation does not match the frozen scope")
    sources = {source["source_id"]: source for source in scope["selected_sources"]}
    reports = {}
    for arm, recorded in (("Q1", 5), ("Q2", 19)):
        root = saved.CONTINUATION if arm == "Q2" else Path(scope["routing"]["root_by_arm"][arm])
        output = root / "live" / trial.LAYOUT
        receipt = state["arms"][arm]
        records = audit._records(output, receipt)
        original = audit._document_workload(sources, records, {})
        result_path = output / "reconciled/results.json"
        result = results.load_results(audit._pinned_bytes(result_path, receipt["results_sha256"]).decode("utf-8"))
        documents = {doc.source_id: doc for doc in result.documents}
        layout.require(set(documents) == set(sources), "saved qualifier arm lacks a source")
        layout.require(not any(doc["call_quote_probes"] for doc in original.values()),
                       "expected only qualifier visual requests in the saved arms")
        by_document, totals = {}, Counter()
        for source_id, source in sources.items():
            args = (*qualifier_inputs(records, source, documents[source_id]), source, original[source_id])
            counts = replay_document(*args, run.QUALIFIER_VISUAL_PAGE_BUDGET)
            uncapped = replay_document(*args, len(source["archived_analyze_geometry"]["selected_physical_pages"]))
            counts["uncapped_visual_launches"] = uncapped["replayed_visual_launches"]
            counts["uncapped_saved_verbatim_locations_recovered"] = uncapped["saved_verbatim_locations_recovered"]
            by_document[source["source_alias"]] = dict(counts)
            totals.update(counts)
        layout.require(totals["recorded_visual_launches"] == recorded == receipt["launches_by_stage"][audit.VISUAL],
                       "recorded qualifier launch count differs from the verified arms")
        reports[arm] = {"totals": dict(totals), "by_document": by_document}
    return {"page_budget_per_document": run.QUALIFIER_VISUAL_PAGE_BUDGET, "product_model_launches": 0,
            "arms": reports}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
