"""Replay the Task 24 saved PDF extraction responses with no model launches."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from inspect import signature
import json
import os
from pathlib import Path
from types import SimpleNamespace

from marketsrecon.assemble import _attach_qualifiers
from marketsrecon.ingest import Chunk
from marketsrecon.llm import _parse_qualifier_only, call_parsed, extract_json, parse_qualifier_response
from marketsrecon.recording import RecordingError, VisualPdfRequest
from marketsrecon.results import ModelRecordRef, load_results
from marketsrecon.run import _validate_qualifiers
from marketsrecon.source_producer import CandidateFactory, chunk_reference
from marketsrecon.source_records import parse_source_records


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def pinned(path, expected):
    data = path.read_bytes()
    require(digest(data) == expected, f"hash mismatch for {path.name}")
    return data


SOURCE_RECORDS_SHA256 = {
    "Q1": "f3f9962dcc65897e6d2e37cb9f1a4e0bc67290afa3e9cf5688ae7a94358683c1",
    "Q2": "278c88d8fc103c307afdabd9dd576a252c7b8cd04907a6131f9a25fd193bc635",
}


def unique_file(root, name):
    matches = list(root.rglob(name))
    require(len(matches) == 1, f"expected exactly one {name}")
    return matches[0]


def review_key(arm, call_id, group, entry_index, qualifier_index):
    return arm, call_id, group, entry_index, qualifier_index


def proposal_key(proposal, leaf, view):
    return leaf, view, proposal.kind, digest(proposal.quote.encode("utf-8"))


def confirm_attachment(qualifier, assembly, result_file, reviewed):
    candidates = {item.candidate_id: item for item in assembly.candidates}
    calls = {item.call_id: candidates[item.candidate_id] for item in assembly.validated_calls}
    survivors = []
    for row in assembly.rows:
        merged = [
            SimpleNamespace(scored=SimpleNamespace(candidate=calls[call_id]))
            for call_id in row.contributing_call_ids if call_id != row.primary_call_id
        ]
        survivors.append(SimpleNamespace(
            scored=SimpleNamespace(candidate=calls[row.primary_call_id]), merged_evidence=merged,
        ))
    failures = []
    attached, ambiguous = _attach_qualifiers((qualifier,), survivors, failures, {})
    indices = [index for index, qualifiers in enumerate(attached) if qualifier in qualifiers]
    require(not failures and not ambiguous and len(indices) == 1, "qualifier attachment is not unique")
    row = assembly.rows[indices[0]]
    stance = qualifier.document_version_id, qualifier.sub_asset_class, qualifier.view
    calls_with_stance = {
        call_id for call_id in row.contributing_call_ids
        if (calls[call_id].document_version_id, calls[call_id].sub_asset_class, calls[call_id].view) == stance
    }
    require(bool(calls_with_stance), "source attachment has no same-stance contributing call")
    final = [
        item for item in result_file.results
        if (item.sub_asset_class, item.view) == stance[1:]
        and calls_with_stance.intersection(item.lineage.contributing_call_ids)
    ]
    require(len(final) == 1, "qualifier attachment has no unique preserved final lineage")
    require(
        not reviewed["ambiguous"]
        and reviewed["source_assembly_match_count"] == len(indices)
        and reviewed["saved_final_match_count"] == len(final)
        and reviewed["document_version_id"] == stance[0]
        and reviewed["source_assembly_primary_call_id"] == row.primary_call_id
        and set(reviewed["source_assembly_same_stance_call_ids"]) == calls_with_stance
        and reviewed["saved_final_result_id"] == final[0].result_id,
        "attachment differs from sealed semantics review",
    )
    return {
        "source_primary_call_id": row.primary_call_id,
        "source_same_stance_call_ids": sorted(calls_with_stance),
        "final_result_id": final[0].result_id,
        "final_result_version": final[0].result_version,
        "sealed_semantics_agree": True,
    }


def replay_proposal(chunk, document, visual, page_cache, candidate, later, proposal, sealed_page):
    leaf = (candidate or later).sub_asset_class
    view = (candidate or later).view
    candidates = [] if candidate is None else [replace(candidate, qualifiers=(proposal,))]
    qualifier_only = () if later is None else (replace(later, qualifiers=(proposal,)),)

    def run(allowed_page):
        attempted_pages = []

        def verify(request, pdf_path):
            if not (
                pdf_path == visual.pdf_path and request.chunk_id == chunk.chunk_id
                and request.sub_asset_class == leaf and request.view == view
                and request.evidence_quote == proposal.quote
                and request.cited_pages == (request.page,) and request.page in visual.requested_pages
            ):
                raise RecordingError("replay callback called with wrong quote or physical page scope")
            attempted_pages.append(request.page)
            return "present_verbatim" if request.page == allowed_page else "absent"

        accepted, rejected = _validate_qualifiers(
            chunk, candidates, qualifier_only, document, visual_pdf=visual,
            pdf_texts=page_cache, verify_visual=verify,
        )
        require(len(accepted) + len(rejected) == 1, "validator did not account for emission")
        if rejected:
            require(rejected[0].reason_code == "qualifier_quote_not_found", "unexpected rejection")
            require(rejected[0].rejected_qualifier == proposal, "rejected proposal changed")
        if accepted:
            result = accepted[0]
            require(result.quote == proposal.quote and result.kind == proposal.kind
                    and result.target_candidate_id == (candidate.candidate_id if candidate else None),
                    "qualifier identity changed")
        return accepted[0] if accepted else None, attempted_pages

    deterministic, scanned = run(None)
    supported, stopped = run(sealed_page)
    if scanned:
        cited = candidate.cited_pages if candidate is not None else ()
        ordered_scope = sorted(visual.requested_pages, key=lambda page: page not in cited)
        require(scanned == ordered_scope, "fallback did not scan ordered physical request scope")
        require(sealed_page in scanned and stopped == scanned[:scanned.index(sealed_page) + 1],
                "seal-backed fallback did not stop at the confirmed physical page")
    else:
        require(not stopped and deterministic == supported, "unexpected fallback without a miss")
    return deterministic, supported, scanned, stopped


def audit_task24(task24, seal_path, seal_sha256):
    seal = json.loads(pinned(seal_path, seal_sha256))
    pins = seal["seal_inputs"]
    terminal = json.loads(pinned(task24 / "live/outcome.json", pins["task24_outcome_sha256"]))
    pinned(task24 / "live/runtime.json", pins["task24_runtime_sha256"])
    scope = json.loads(pinned(task24 / "scope.json", pins["task24_scope_sha256"]))
    sources = {item["source_id"]: item for item in scope["selected_sources"]}
    reviewed = {}
    for item in seal["emissions"]:
        saved = item["saved_emission"]
        key = review_key(item["arm"], saved["record_call_id"], saved["group"],
                         saved["entry_index_zero_based"], saved["qualifier_index_zero_based"])
        require(key not in reviewed, "duplicate slot in sealed review")
        reviewed[key] = item
    for images in seal["visually_reviewed_page_images"].values():
        for image in images.values():
            require(image["review_copy_pixels_equal"], "review image differs from pinned source image")
            pinned(task24 / image["path_relative_to_task24"], image["sha256"])

    seen_reviewed = set()
    request_receipts = []
    emissions = []
    page_cache = {}
    for arm in ("Q1", "Q2"):
        receipt = terminal["arms"][arm]
        names = receipt["attempt_record_sha256"]
        directories = {path.parent for path in (task24 / "runs").rglob(next(iter(names)))}
        require(len(directories) == 1, "could not uniquely locate arm recorder")
        directory = directories.pop()
        pinned(directory / "index.json", receipt["recorder_index_sha256"])
        attempts = [json.loads(pinned(directory / filename, expected)) for filename, expected in names.items()]
        run = directory.parent
        source_file = unique_file(run, "source_records.json")
        source_text = pinned(source_file, SOURCE_RECORDS_SHA256[arm])
        assembly = parse_source_records(source_text.decode("utf-8"))
        final_file = unique_file(run, "results.json")
        final = load_results(pinned(final_file, receipt["results_sha256"]).decode("utf-8"))
        require(assembly.validated_qualifiers == final.validated_qualifiers,
                "saved qualifier ledger differs between assembly and authoritative result")
        old_candidates = {item.candidate_id: item for item in assembly.candidates}
        final_candidates = {item.candidate_id: item for item in final.candidates}
        old_failures = {item.failure_id: item for item in final.failures
                        if item.reason_code == "qualifier_quote_not_found"}
        used_failures = set()
        used_acceptances = set()
        known_acceptances = {item for item in assembly.validated_qualifiers if item.evidence_origin == "pdf"}
        documents = {item.source_id: item for item in assembly.documents}
        extracts = [
            a for a in attempts if a["stage"] == "analyze"
            and a["status"] == "success" and a.get("visual_pdf")
        ]
        require(len(extracts) == scope["coverage_per_arm"]["pdf_analyses"], "PDF request count changed")
        for record in extracts:
            request = record["visual_pdf"]
            requested_pages = tuple(request["requested_pages"])
            require(request["page_scope_complete"] and bool(requested_pages), "incomplete saved page scope")
            visual = VisualPdfRequest(Path(request["pdf_path"]), requested_pages, True)
            document = documents[record["source_id"]]
            source = sources[document.source_id]
            alias = source["source_alias"]
            pdf_digest = pins["source_inputs"][alias]["native_pdf_sha256"]
            require(
                request["pdf_sha256"] == source["pdf"]["sha256"] == document.pdf_sha256 == pdf_digest
                and record["input_file_hashes"][str(visual.pdf_path.resolve())] == pdf_digest
                and document.pdf_page_count == pins["source_inputs"][alias]["native_pdf_physical_pages"],
                "original PDF identity differs between pins and recording",
            )
            pinned(visual.pdf_path, pdf_digest)
            chunk_id = record["chunk_id"]
            require(chunk_id == record["inputs"]["chunk_id"] and document.source_id == record["inputs"]["source_id"],
                    "recorded request identity differs")
            kind = "paired_pdf_pages" if chunk_id.startswith("pdf:") else "native_pdf_pages"
            chunk = Chunk(chunk_id, "", visual.pdf_path, kind=kind, pages=requested_pages)
            raw = record["response_text"]
            parsed, _ = parse_qualifier_response(raw)
            payload = json.loads(extract_json(raw))
            require(payload == record["raw_response_json"], "saved parsed payload differs from raw response")
            later = _parse_qualifier_only(payload)
            model_record = ModelRecordRef(record["call_id"], record["attempt"])
            factory = CandidateFactory()
            saved_slots = {c.candidate_id for c in old_candidates.values() if c.model_record == model_record}
            replay_slots = set()
            slots = []
            for index, candidate in enumerate(parsed):
                candidate = replace(
                    candidate, source_id=document.source_id, document_version_id=document.document_version_id,
                    chunk_id=chunk_id, chunk_kind=kind, chunk_pages=requested_pages,
                    model_attempt=(model_record.call_id, model_record.attempt),
                )
                identity = factory.create(candidate, document, chunk_reference(candidate), "replay", model_record)
                old = old_candidates[identity.candidate_id]
                require(old == replace(identity, processing_id=old.processing_id,
                                       visual_verifier_record=old.visual_verifier_record),
                        "reparsed candidate differs from recorded source candidate")
                require(final_candidates.get(old.candidate_id) == old,
                        "source candidate differs from authoritative candidate")
                replay_slots.add(old.candidate_id)
                candidate = replace(candidate, candidate_id=old.candidate_id, candidate_occurrence=old.occurrence)
                slots.extend(("candidates", index, pos, candidate, None, proposal)
                             for pos, proposal in enumerate(candidate.qualifiers))
            require(saved_slots == replay_slots, "candidate slots differ from saved attempt")
            for index, item in enumerate(later):
                slots.extend(("qualifier_only", index, pos, None, item, proposal)
                             for pos, proposal in enumerate(item.qualifiers))
            request_receipts.append({
                "arm": arm, "source_alias": alias, "chunk_id": chunk_id,
                "call_id": record["call_id"], "attempt": record["attempt"], "physical_pages": requested_pages,
                "candidate_slots": len(replay_slots), "emissions": len(slots),
            })
            for group, entry_index, qualifier_index, candidate, item, proposal in slots:
                key = review_key(arm, record["call_id"], group, entry_index, qualifier_index)
                review = reviewed.get(key)
                leaf = (candidate or item).sub_asset_class
                view = (candidate or item).view
                target = candidate.candidate_id if candidate else None
                identity = proposal_key(proposal, leaf, view)
                if review is not None:
                    seen_reviewed.add(key)
                    old = old_failures[review["failure_id"]]
                    require((old.document_version_id, old.chunk_id) == (document.document_version_id, chunk_id)
                            and proposal_key(old.rejected_qualifier, old.sub_asset_class, old.view) == identity
                            and identity[-1] == review["quote_sha256"],
                            "sealed failure does not match the saved emission")
                    require(review["source_alias"] == alias and review["chunk_id"] == chunk_id
                            and tuple(review["requested_physical_pages"]) == requested_pages,
                            "reviewed request scope differs")
                    used_failures.add(old.failure_id)
                    sealed_page = review["verified_physical_page"]
                    require(sealed_page in requested_pages, "reviewed page is outside original request")
                    sealed_image = seal["visually_reviewed_page_images"][alias][str(sealed_page)]
                    require(sealed_image["sha256"] == review["verified_image_sha256"], "review image hash differs")
                else:
                    matching = {
                        accepted for accepted in known_acceptances
                        if accepted.document_version_id == document.document_version_id
                        and accepted.chunk.chunk_id == chunk_id and accepted.target_candidate_id == target
                        and proposal_key(accepted, accepted.sub_asset_class, accepted.view) == identity
                    }
                    require(len(matching) == 1, "emission missing an exact historical accepted qualifier")
                    historical = matching.pop()
                    used_acceptances.add(historical)
                    sealed_page = None

                deterministic, supported, full, conditional = replay_proposal(
                    chunk, document, visual, page_cache, candidate, item, proposal, sealed_page,
                )
                if review is not None:
                    require(supported is not None and supported.physical_page == sealed_page,
                            "replayed page differs from independent visual review")
                else:
                    require(deterministic == historical, "previous acceptance changed on replay")

                row = {
                    "arm": arm, "source_alias": alias, "chunk_id": chunk_id, "call_id": record["call_id"],
                    "group": group, "entry_index": entry_index, "qualifier_index": qualifier_index,
                    "target_candidate_id": target, "quote_sha256": identity[-1],
                    "old_failure_id": review["failure_id"] if review else None,
                    "failure_class": review["classification"] if review else None,
                    "deterministic_page": deterministic.physical_page if deterministic else None,
                    "historical_page": historical.physical_page if review is None else None,
                    "sealed_page": sealed_page,
                    "deterministic_page_in_image_review": bool(deterministic and
                        str(deterministic.physical_page) in seal["visually_reviewed_page_images"][alias]),
                    "all_absent_callback_pages": full, "sealed_reader_callback_pages": conditional,
                }
                if review is not None and item is not None:
                    row["attachment"] = confirm_attachment(supported, assembly, final, review["attachment"])
                emissions.append(row)
        require(used_acceptances == known_acceptances, "some historical PDF acceptances were not replayed")
        require(used_failures == set(old_failures), "some historical PDF failures were not replayed")
    require(seen_reviewed == set(reviewed), "some sealed review entries were not replayed")
    failures = [item for item in emissions if item["old_failure_id"]]
    previously_accepted = [item for item in emissions if not item["old_failure_id"]]
    repair_attempts = signature(call_parsed).parameters["max_repair_attempts"].default
    full_scan = sum(len(e["all_absent_callback_pages"]) for e in emissions)
    short_circuit = sum(len(e["sealed_reader_callback_pages"]) for e in emissions)
    summary = {
        "pdf_requests": len(request_receipts),
        "emissions": len(emissions),
        "previous_acceptances_preserved": len(previously_accepted),
        "previous_acceptances_on_pages_in_image_review": sum(
            e["deterministic_page_in_image_review"] for e in previously_accepted
        ),
        "previous_failures": len(failures),
        "previous_failures_by_class": dict(Counter(e["failure_class"] for e in failures)),
        "new_deterministic_by_class": dict(Counter(e["failure_class"] for e in failures if e["deterministic_page"])),
        "visual_only_by_class": dict(Counter(e["failure_class"] for e in failures if not e["deterministic_page"])),
        "qualifier_only_deterministic": sum(bool(e["deterministic_page"]) for e in failures if e.get("attachment")),
        "qualifier_only_unique_attachments": sum(bool(e.get("attachment")) for e in failures),
        "all_absent_single_page_callbacks": full_scan,
        "sealed_reader_single_page_callbacks": short_circuit,
        "actual_repair_attempts": 0,
        "production_max_repair_attempts_per_callback": repair_attempts,
        "all_absent_launch_ceiling_with_repairs": full_scan * (1 + repair_attempts),
        "sealed_reader_launch_ceiling_with_repairs": short_circuit * (1 + repair_attempts),
        "product_launches": 0,
    }
    return {
        "independent_image_review_sha256": seal_sha256,
        "task24_outcome_sha256": pins["task24_outcome_sha256"],
        "requests": request_receipts,
        "emissions": emissions,
        "summary": summary,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--task24", type=Path, required=True)
    parser.add_argument("--seal", type=Path, required=True)
    parser.add_argument("--seal-sha256", required=True)
    parser.add_argument("--receipt", type=Path)
    options = parser.parse_args()
    receipt = audit_task24(options.task24, options.seal, options.seal_sha256)
    if options.receipt is not None:
        # The caller selects a private output directory. Create a new 0600 file.
        payload = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")
        with os.fdopen(os.open(options.receipt, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as output:
            output.write(payload)
        print("receipt_sha256", digest(payload))
    print(json.dumps(receipt["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
