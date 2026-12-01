"""Source-grounded request builder retained for the Task 17 experiment."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from marketsrecon.assemble import FailureRecord, pdf_chunk_pages
from marketsrecon.checker_sources import paragraph_bounds, pdf_passages, text_passages, with_peer_passages
from marketsrecon.ingest import Chunk
from marketsrecon.llm import call_parsed, parse_verdicts
from marketsrecon.recording import (
    RecordingContext, RecordingError, VisualPdfRequest, atomic_json, jsonable,
    model_attempt, require_context,
)
from marketsrecon.run import CHUNK_CALL_ERRORS, _native_pdf_path
from marketsrecon.schemas import CandidateCall, CheckVerdict

CHECK_PROMPT = Path(__file__).with_name("task17_source_grounded_prompt.md")


def check_candidates(
    source,
    candidates: list[CandidateCall],
    *,
    conventions: str = "",
    engine: str,
    model: str | None,
    effort: str | None,
    runner=None,
    context: RecordingContext | None = None,
    source_work_dir: Path | None = None,
    native_source_path: str | Path | None = None,
    visual_unverified: set[int] | None = None,
    checker_context: bool = False,
    snapshot_text: str = "",
    snapshot_path: Path | None = None,
    pdf_page_texts: dict[int, str] | None = None,
    paragraph_chunks: dict[str, Chunk] | None = None,
    attempt_ref_sink: dict[str, tuple[str, int] | None] | None = None,
) -> tuple[dict[int, CheckVerdict], FailureRecord | None]:
    """Check proposed calls against located passages or the cited PDF pages."""
    native_pdf = _native_pdf_path(native_source_path)
    paragraphs = paragraph_bounds(snapshot_text)
    related_limit = 6 if checker_context else 3
    fields = [
        _checker_candidate_fields(
            index, candidate, snapshot_text, paragraphs, pdf_page_texts or {},
            native_pdf_available=native_pdf is not None,
            visual_unverified=index in (visual_unverified or ()),
            related_limit=related_limit,
            paragraph_chunk=(paragraph_chunks or {}).get(candidate.chunk_id),
        )
        for index, candidate in enumerate(candidates)
    ]
    _add_peer_passages(candidates, fields, related_limit=related_limit)
    visual_scopes = [
        (tuple(item["source_pdf_pages"]), set(candidate.cited_pages))
        for candidate, item in zip(candidates, fields)
        if item.get("context_unreliable") or item["text_unverifiable_visual"]
    ]
    pages = tuple(dict.fromkeys(page for scope, _ in visual_scopes for page in scope))
    visual = None
    if native_pdf is not None and visual_scopes:
        complete = all(scope and set(scope) == cited for scope, cited in visual_scopes)
        visual = VisualPdfRequest(native_pdf, pages, complete)
    input_files = tuple(dict.fromkeys(
        Path(path) for path in (native_source_path, snapshot_path) if path is not None
    ))
    inputs = {
        "source_id": source.source_id,
        "firm": source.firm,
        "source_title": source.source,
        "native_source_path": str(native_pdf) if pages else "",
        "candidates": fields,
    }
    return _run_checker(
        source.source_id, inputs, template_vars={"conventions": conventions},
        engine=engine, model=model, effort=effort, runner=runner, context=context,
        source_work_dir=source_work_dir, input_files=input_files, visual=visual,
        attempt_ref_sink=attempt_ref_sink,
    )


def _candidate_chunk_pages(candidate: CandidateCall) -> tuple[int, ...]:
    """The PDF pages a candidate's chunk read; empty for a text chunk."""
    chunk_pages = candidate.chunk_pages or pdf_chunk_pages(candidate.chunk_id)
    if not chunk_pages and candidate.chunk_kind is None and re.fullmatch(r"p\d+-\d+", candidate.chunk_id):
        chunk_pages = pdf_chunk_pages("pdf:" + candidate.chunk_id)
    return tuple(chunk_pages)


def _add_peer_passages(candidates: list[CandidateCall], fields: list[dict], *, related_limit: int) -> None:
    """Show each call the located source text behind the source's other calls
    on the same leaf, so support or contradiction phrased in other words is
    not lost to word matching. Only located primaries are shared: an unlocated
    quote's fallback window is not evidence. Text and PDF-page evidence stay
    separate, as for word-matched passages. A cited page whose quote was not
    located keeps the page image as its only evidence."""
    text_route = [not _candidate_chunk_pages(candidate) for candidate in candidates]
    located = [
        [passage for passage in item["source_passages"] if passage["role"] == "primary"]
        if item["source_quote_located"] else []
        for item in fields
    ]
    for index, (candidate, item) in enumerate(zip(candidates, fields)):
        peers = [
            passage
            for other_index, other in enumerate(candidates)
            if other_index != index and other.sub_asset_class == candidate.sub_asset_class
            and text_route[other_index] == text_route[index]
            for passage in located[other_index]
        ]
        if not peers:
            continue
        excluded = frozenset(
            f"p. {page}" for page in candidate.cited_pages
        ) if not item["source_quote_located"] else frozenset()
        item["source_passages"] = with_peer_passages(
            item["source_passages"], peers, related_limit=related_limit, excluded_locators=excluded,
        )


def _checker_candidate_fields(
    index: int,
    candidate: CandidateCall,
    snapshot: str,
    paragraphs: list[tuple[int, int]],
    pdf_page_texts: dict[int, str],
    *,
    native_pdf_available: bool,
    visual_unverified: bool,
    related_limit: int,
    paragraph_chunk: Chunk | None = None,
) -> dict:
    fields = {
        "index": index,
        "sub_asset_raw": candidate.sub_asset_raw,
        "sub_asset_class": candidate.sub_asset_class,
        "view": candidate.view,
        "call_language": candidate.call_language,
        "evidence_kind": candidate.evidence_kind,
        "evidence_quote": candidate.evidence_quote,
        "locator": candidate.locator,
        "basis": candidate.basis,
        "source_chunk_id": candidate.chunk_id,
        "text_unverifiable_visual": visual_unverified,
        "source_passages": [],
        "source_pdf_pages": [],
        "source_quote_located": False,
    }
    chunk_pages = _candidate_chunk_pages(candidate)
    if not chunk_pages:
        fields["source_passages"], fields["source_quote_located"] = text_passages(
            candidate, snapshot, paragraphs, related_limit=related_limit,
            heading_spans=paragraph_chunk.heading_spans if paragraph_chunk else (),
            carry_span=paragraph_chunk.carry_span if paragraph_chunk else None,
        )
        return fields
    cited_scope = candidate.cited_pages if set(candidate.cited_pages).issubset(chunk_pages) else ()
    prose_scope = ()
    if (candidate.evidence_kind == "prose" and not visual_unverified
            and set(cited_scope) == set(candidate.cited_pages)
            and all(page in pdf_page_texts for page in cited_scope)):
        prose_scope = cited_scope
    fields["source_passages"], fields["source_quote_located"] = pdf_passages(
        candidate, pdf_page_texts, prose_scope, related_limit=related_limit,
    )
    if not fields["source_quote_located"]:
        fields["context_unreliable"] = True
        if native_pdf_available:
            fields["source_pdf_pages"] = cited_scope
    return fields


def _run_checker(
    source_id: str,
    inputs: dict,
    *,
    template_vars: dict[str, str],
    engine: str,
    model: str | None,
    effort: str | None,
    runner,
    context: RecordingContext | None,
    source_work_dir: Path | None,
    input_files: tuple[Path, ...],
    visual: VisualPdfRequest | None,
    attempt_ref_sink: dict[str, tuple[str, int] | None] | None,
) -> tuple[dict[int, CheckVerdict], FailureRecord | None]:
    """Record checker attempts and return verdicts for submitted candidates."""
    context = require_context(context).for_stage(
        "checker", source_id=source_id, chunk_id=None,
        upstream_lineage=(source_id,), input_files=input_files, visual_pdf=visual,
    )
    try:
        result = call_parsed(
            CHECK_PROMPT,
            inputs,
            engine=engine,
            model=model,
            effort=effort,
            runner=runner,
            template_vars=template_vars,
            parser=parse_verdicts, context=context,
        )
    except RecordingError:
        raise
    except CHUNK_CALL_ERRORS as exc:
        if attempt_ref_sink is not None:
            attempt_ref_sink[source_id] = model_attempt(getattr(exc, "record_paths", ()))
        failure = FailureRecord.from_chunk(
            "checker_error", str(exc)[:300], source_id, "checker"
        )
        return {}, failure
    if attempt_ref_sink is not None:
        attempt_ref_sink[source_id] = model_attempt(result.record_paths)
    atomic_json(
        (source_work_dir or context.record_dir.parent / source_id) / "checker-verdicts.json",
        {
            "verdicts": jsonable(result.payload),
            "raw_response": result.raw_response,
            "records": [str(p) for p in result.record_paths],
        },
    )
    verdict_map = {
        verdict.index: replace(verdict, model_attempt=model_attempt(result.record_paths))
        for verdict in result.payload
        if 0 <= verdict.index < len(inputs["candidates"])
    }
    return verdict_map, None
