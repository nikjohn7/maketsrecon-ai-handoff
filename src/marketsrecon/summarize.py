"""Generate per-document digests and firm pages, then bind pages into Word.

The reconciled results file supplies every allocation stance. Native documents
and rolling memory supply digest themes. The binder consumes saved pages.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from marketsrecon.engine_settings import extract_json, resolve_model
from marketsrecon import llm, provenance, results as rc
from marketsrecon.recording import RecordingContext, atomic_json, require_context
from marketsrecon.normalize import leaf_key, normalize_firm
from marketsrecon.rows import Row, load_rows
from marketsrecon.ingest import slugify

from marketsrecon.resources import invocation_root, PROMPTS_DIR
DIGEST_PROMPT = PROMPTS_DIR / "summarize_digest.md"
FIRM_PAGE_PROMPT = PROMPTS_DIR / "summarize_firm_page.md"

# Both reader-summary stages produce client-facing prose, so each is pinned to an
# exact model id rather than the `sonnet` alias: the alias re-points over time and
# the client's approved voice must not silently drift. Stage 1 (digest) reads
# documents at medium effort; stage 2 (firmpages) synthesizes prose at high effort.
# Overridable by flags on every command, like every pipeline step.
PINNED_DIGEST_SONNET_ID = "claude-sonnet-5-5"
PINNED_FIRMPAGE_SONNET_ID = "claude-sonnet-5-5"
DIGEST_ENGINE, DIGEST_MODEL, DIGEST_EFFORT = "claude", PINNED_DIGEST_SONNET_ID, "medium"
FIRMPAGE_ENGINE, FIRMPAGE_MODEL, FIRMPAGE_EFFORT = "claude", PINNED_FIRMPAGE_SONNET_ID, "high"

Runner = Callable[[list[str], str], object]

class SummarizeError(RuntimeError):
    """A fatal problem locating or loading run artifacts."""


# --------------------------------------------------------------------------- #
# Task 1 plumbing - map a frozen run's artifacts back to per-source inputs
# --------------------------------------------------------------------------- #


@dataclass(frozen=True, slots=True)
class RunSource:
    document: rc.DocumentVersion
    native_doc: Path
    memory_path: Path
    chunks_path: Path
    calls: tuple[dict, ...]


def _work_dir_for(run_dir: Path) -> Path:
    """The run's work directory holds the per-source ingest artifacts + memory.

    A default run writes outputs to ``runs/<id>`` and work to ``work/<id>``;
    an ``--out-root`` run writes ``<out-root>/<id>`` and ``<out-root>/work/<id>``
    (work is a sibling of the run dir). Prefer the sibling when it exists so
    out-root runs resolve without symlink workarounds; a default-layout run has
    no ``runs/work/<id>`` sibling, so it falls back to the current directory's work path."""
    sibling = run_dir.resolve().parent / "work" / run_dir.name
    if sibling.is_dir():
        return sibling
    return invocation_root() / "work" / run_dir.name


def _call_input(
    result: rc.AuthoritativeResult,
    passages: list[rc.Passage],
    documents: dict[str, rc.DocumentVersion],
    decisions: dict[str, rc.Decision],
) -> dict:
    return {
        "sub_asset_leaf": result.sub_asset_class,
        "view": result.view,
        "basis": result.basis,
        "review_status": result.review_status,
        "review_reasons": [
            {"code": reason.code, "detail": reason.display_text}
            for reason in result.review_reasons
            if reason.passage_id is None or any(p.passage_id == reason.passage_id for p in passages)
        ],
        "resolution": rc.to_plain(result.resolution),
        "decisions": [
            {"decision_id": decision.decision_id, "kind": decision.kind,
             "verdict": decision.verdict, "reason": decision.reason}
            for decision in (decisions[key] for key in result.lineage.decision_ids)
        ],
        "passages": [
            {"source_title": passage.source_title, "date": documents[passage.document_version_id].date_iso,
             "locator": passage.locator.display, "evidence": list(passage.spans),
             "reasoning": passage.reasoning, "checker_note": passage.checker.note}
            for passage in passages
        ],
    }


def load_run_sources(run_dir: Path, data: rc.ResultsFile, *, only: set[str] | None = None) -> list[RunSource]:
    """Attach a run's native context to the results retaining each document's passages."""
    work_dir = _work_dir_for(run_dir)
    if not work_dir.is_dir():
        raise SummarizeError(f"run work directory not found: {work_dir}")
    documents = {d.document_version_id: d for d in data.documents}
    by_source = {d.source_id: d for d in data.documents}
    if len(by_source) != len(documents):
        raise SummarizeError("results contain more than one document version for a source ID")
    by_document = rc.results_by_document(data)
    passages = {p.passage_id: p for p in data.passages}
    decisions = {d.decision_id: d for d in data.decisions}

    requested = set(by_source) if only is None else only
    work_sources = {p.name: p for p in work_dir.iterdir() if p.is_dir()}
    missing = requested - (by_source.keys() & work_sources.keys())
    if missing or not requested:
        raise SummarizeError(f"requested source IDs not available in run: {sorted(missing)}")

    sources = []
    for source_id in sorted(requested):
        doc = by_source[source_id]
        source_dir = work_sources[source_id]
        memory_path = source_dir / "memory.md"
        chunks_path = source_dir / "chunks.json"
        if not memory_path.is_file() or not chunks_path.is_file():
            raise SummarizeError(f"digest context missing for source: {doc.source_id}")
        calls = []
        for result in by_document[doc.document_version_id]:
            local = [passages[key] for key in result.passage_ids
                     if passages[key].document_version_id == doc.document_version_id]
            calls.append(_call_input(result, local, documents, decisions))
        native = _native_doc_path(source_dir, doc)
        sources.append(RunSource(doc, native, memory_path, chunks_path, tuple(calls)))
    return sources


def _native_doc_path(source_dir: Path, document: rc.DocumentVersion) -> Path:
    """Resolve the exact captured source and optional PDF by their recorded bytes."""
    wanted = {document.source_sha256, document.pdf_sha256} - {None}
    matched: dict[str, Path] = {}
    for path in sorted(source_dir.iterdir()):
        if not path.is_file() or path.is_symlink():
            continue
        with path.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum in wanted:
            matched[checksum] = path
            if wanted == matched.keys():
                # A companion PDF verifies the Markdown version, but full
                # visual reading is reserved for native PDF and printed HTML.
                native = document.source_sha256 if document.source_type == "md" else (
                    document.pdf_sha256 or document.source_sha256
                )
                return matched[native]
    raise SummarizeError(f"native document version does not match results: {document.source_id}")


# --------------------------------------------------------------------------- #
# Task 1 - Stage 1 per-source digest
# --------------------------------------------------------------------------- #

_STANCE_WORDS = frozenset({"overweight", "neutral", "underweight", "uncertain", "mixed"})


def parse_digest(raw_response: str) -> dict:
    """Validate the stage-1 digest contract; raise so the repair loop re-prompts."""
    payload = json.loads(extract_json(raw_response))
    if not isinstance(payload, dict):
        raise ValueError("digest response must be a JSON object")
    for field in ("firm", "document_title"):
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"digest needs a non-empty {field}")
    for field in ("url", "date"):
        if not isinstance(payload.get(field, ""), str):
            raise ValueError(f"digest {field} must be a string")
    themes = payload.get("themes")
    if not isinstance(themes, list):
        raise ValueError("digest themes must be a list")
    for theme in themes:
        if not isinstance(theme, dict):
            raise ValueError("each theme must be an object")
        if not isinstance(theme.get("label"), str) or not theme["label"].strip():
            raise ValueError("each theme needs a non-empty label")
        if not isinstance(theme.get("summary"), str):
            raise ValueError("each theme needs a summary string")
        points = theme.get("points", [])
        if not isinstance(points, list) or not all(isinstance(p, str) for p in points):
            raise ValueError("theme points must be a list of strings")
    stances = payload.get("stances")
    if not isinstance(stances, list):
        raise ValueError("digest stances must be a list")
    for stance in stances:
        if not isinstance(stance, dict):
            raise ValueError("each stance must be an object")
        if not isinstance(stance.get("asset_class"), str) or not stance["asset_class"].strip():
            raise ValueError("each stance needs a non-empty asset_class")
        if stance.get("stance") not in _STANCE_WORDS:
            raise ValueError(f"stance must be one of {sorted(_STANCE_WORDS)}; got {stance.get('stance')!r}")
        if not isinstance(stance.get("detail", ""), str):
            raise ValueError("stance detail must be a string")
    return payload


def digest_source(
    source: RunSource,
    *,
    engine: str,
    model: str | None,
    effort: str | None,
    runner: Runner | None = None,
    context: RecordingContext | None = None,
) -> dict:
    """Generate document themes alongside stances projected from results."""
    doc = source.document
    identity = {"firm": doc.firm, "document_title": doc.title, "url": doc.url, "date": doc.date_iso or ""}
    inputs = {
        "source_id": doc.source_id,
        **identity,
        "native_source_path": str(source.native_doc.resolve()),
        "kept_calls": list(source.calls),
    }
    context = require_context(context)
    context = context.for_stage(
        "digest", source_id=doc.source_id, chunk_id=None,
        input_files=(*context.input_files, source.native_doc, source.memory_path, source.chunks_path),
        upstream_lineage=(doc.document_version_id,),
    )
    result = llm.call_parsed(
        DIGEST_PROMPT,
        inputs,
        engine=engine,
        model=model,
        effort=effort,
        runner=runner,
        template_vars={"memory": source.memory_path.read_text(encoding="utf-8")},
        parser=parse_digest, context=context,
    )
    stances = [
        {"asset_class": call["sub_asset_leaf"], "stance": rc.VIEW_WORDS[call["view"]].lower(),
         "detail": "Unresolved" if call["resolution"]["status"] == "unresolved" else "",
         "review_status": call["review_status"], "resolution": call["resolution"]}
        for call in source.calls
    ]
    return {**identity, "themes": result.payload["themes"], "stances": stances}


def run_digests(
    run_dir: Path,
    results_path: Path,
    out_dir: Path,
    *,
    only: set[str] | None = None,
    engine: str = DIGEST_ENGINE,
    model: str | None = DIGEST_MODEL,
    effort: str | None = DIGEST_EFFORT,
    runner: Runner | None = None,
    context: RecordingContext | None = None,
) -> list[Path]:
    """Write one digest per selected source using the reconciled results."""
    run_dir = run_dir.resolve()
    data = rc.load_results(results_path.read_text(encoding="utf-8"))
    version = data.content_sha256
    sources = load_run_sources(run_dir, data, only=only)
    context = context or RecordingContext(run_dir.name or "digest", _work_dir_for(run_dir) / "model-records", "digest")
    context = context.for_stage("digest", input_files=(results_path,))
    input_paths = [results_path]
    for source in sources:
        input_paths.extend([source.memory_path, source.chunks_path, source.native_doc])
    captured = provenance.capture_stage(input_paths)
    written: list[Path] = []
    for source in sources:
        payload = digest_source(source, engine=engine, model=model, effort=effort, runner=runner, context=context)
        path = out_dir / f"{source.document.source_id}.json"
        atomic_json(path, {**payload, "results_content_sha256": version})
        written.append(path)
    _write_provenance(out_dir, "digest", input_paths, context, captured)
    return written


RES_SINGLE = "single"
RES_SAME_VIEW = "duplicate_same_view"
RES_SUPERSEDED = "superseded"
RES_SAME_CALL = "same_call"
RES_UNRESOLVED = "unresolved"


@dataclass(frozen=True, slots=True)
class FinalCall:
    """The reconciled outcome for one (firm, leaf) key across N run outputs."""

    firm: str
    firm_key: str
    leaf: str
    resolution: str
    unresolved: bool
    view: str                     # resolved view, or "" when unresolved
    views: tuple[str, ...]        # unresolved: the distinct differing views (both kept)
    commentary: str               # kept row's commentary (resolved); "" when unresolved
    note: str
    provenance: tuple[Row, ...]   # every contributing row


@dataclass(frozen=True, slots=True)
class _CCVerdict:
    bucket: str
    verdict: str
    note: str
    needs_human: bool


def _load_crosscheck(path: Path) -> dict[tuple[str, str], _CCVerdict]:
    """Load crosscheck.csv into {(firm_key, leaf): verdict}. Keyed identically to
    reconcile (imported `marketsrecon.normalize` normalization), so the join is exact."""
    if not path.is_file():
        raise SummarizeError(f"crosscheck file not found: {path}")
    verdicts: dict[tuple[str, str], _CCVerdict] = {}
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for raw in csv.DictReader(handle):
            key = (normalize_firm(raw.get("Firm") or ""), leaf_key(raw.get("Sub-Asset Class") or ""))
            verdicts[key] = _CCVerdict(
                bucket=(raw.get("bucket") or "").strip(),
                verdict=(raw.get("agent_verdict") or "").strip(),
                note=(raw.get("note") or "").strip(),
                needs_human=(raw.get("needs_human") or "").strip().lower() == "true",
            )
    return verdicts


def _confidence(row: Row) -> int:
    try:
        return int(row.confidence)
    except (TypeError, ValueError):
        return -1


def _date_key(row: Row) -> tuple[int, int, int]:
    """A sortable (Y, M, D) from an ``M/D/YYYY`` date; (0,0,0) when unparseable."""
    match = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})", row.date or "")
    if not match:
        return (0, 0, 0)
    month, day, year = (int(match.group(i)) for i in (1, 2, 3))
    return (year, month, day)


def _keep_highest_confidence(rows: tuple[Row, ...]) -> Row:
    # Highest confidence wins; stable tie-break on (source_file, index) so the
    # kept row is deterministic across invocations.
    return min(rows, key=lambda r: (-_confidence(r), r.source_file, r.index))


def _keep_most_recent(rows: tuple[Row, ...]) -> Row:
    # "Superseded" == a more current reading wins: most recent date first, then
    # highest confidence, then the same stable tie-break.
    return min(
        rows,
        key=lambda r: (tuple(-v for v in _date_key(r)), -_confidence(r), r.source_file, r.index),
    )


def reconcile_firm_calls(
    output_paths: list[Path],
    crosscheck_path: Path | None = None,
) -> list[FinalCall]:
    """Reduce N run outputs (+ their cross-check) to one final call per key.

    Rules, per (firm, leaf):
      - one row              -> final as-is (`single`);
      - all-same-view rows   -> that view once, highest-confidence row kept
                                (`duplicate_same_view`);
      - conflicting + `superseded` -> the more-current row (most recent date,
                                then highest confidence) kept;
      - conflicting + `same_call`  -> the shared substance, highest-confidence
                                row kept once;
      - conflicting + `needs_human`/failed/absent verdict -> BOTH views kept,
                                flagged `unresolved` (never silently collapsed).
    A conflicting key with no crosscheck entry is `unresolved` by construction -
    we never pick a side without a verdict.

    The keep-rules are documented deterministic tie-breaks, NOT dual-confidence
    scoring; this is the v1 stopgap for the v1.2 firm-reconcile stage.
    """
    rows = load_rows(output_paths)
    crosscheck = _load_crosscheck(crosscheck_path) if crosscheck_path is not None else {}

    by_key: dict[tuple[str, str], list[Row]] = {}
    firm_display: dict[str, str] = {}
    for row in rows:
        by_key.setdefault((row.firm_key, row.leaf), []).append(row)
        firm_display.setdefault(row.firm_key, row.firm)

    finals: list[FinalCall] = []
    for (firm_key, leaf), members in by_key.items():
        ordered = tuple(sorted(members, key=lambda r: (r.source_file, r.index)))
        finals.append(_reconcile_key(firm_key, firm_display[firm_key], leaf, ordered, crosscheck))
    finals.sort(key=lambda f: (f.firm_key, f.leaf))
    return finals


def _reconcile_key(
    firm_key: str,
    firm: str,
    leaf: str,
    rows: tuple[Row, ...],
    crosscheck: dict[tuple[str, str], _CCVerdict],
) -> FinalCall:
    distinct_views = tuple(sorted({r.view for r in rows}))
    if len(rows) == 1:
        return _resolved(firm, firm_key, leaf, RES_SINGLE, rows[0], rows, "")
    if len(distinct_views) == 1:
        kept = _keep_highest_confidence(rows)
        note = f"{len(rows)} same-view rows across sources; kept highest-confidence provenance."
        return _resolved(firm, firm_key, leaf, RES_SAME_VIEW, kept, rows, note)

    cc = crosscheck.get((firm_key, leaf))
    if cc is not None and not cc.needs_human:
        if cc.verdict == "superseded":
            kept = _keep_most_recent(rows)
            return _resolved(firm, firm_key, leaf, RES_SUPERSEDED, kept, rows, cc.note)
        if cc.verdict == "same_call":
            kept = _keep_highest_confidence(rows)
            return _resolved(firm, firm_key, leaf, RES_SAME_CALL, kept, rows, cc.note)

    # needs_human, a failed/unknown verdict, or no crosscheck entry: keep both.
    note = cc.note if cc is not None and cc.note else "the firm's documents differ on this leaf; unresolved."
    return FinalCall(
        firm=firm,
        firm_key=firm_key,
        leaf=leaf,
        resolution=RES_UNRESOLVED,
        unresolved=True,
        view="",
        views=distinct_views,
        commentary="",
        note=note,
        provenance=rows,
    )


def _resolved(
    firm: str,
    firm_key: str,
    leaf: str,
    resolution: str,
    kept: Row,
    rows: tuple[Row, ...],
    note: str,
) -> FinalCall:
    return FinalCall(
        firm=firm,
        firm_key=firm_key,
        leaf=leaf,
        resolution=resolution,
        unresolved=False,
        view=kept.view,
        views=(kept.view,),
        commentary=kept.commentary,
        note=note,
        provenance=rows,
    )


# --------------------------------------------------------------------------- #
# Task 3 - Stage 2 per-firm page
# --------------------------------------------------------------------------- #


def parse_firm_page(raw_response: str) -> str:
    """Return the firm page as markdown; raise if it is missing its shape so the
    repair loop re-prompts. The page must open with an `# ` heading and carry a
    `## Sources` section (both required by the prompt)."""
    text = raw_response.strip()
    if text.startswith("```"):
        text = extract_json(text)  # strips a stray code fence symmetrically
    if not text:
        raise ValueError("firm page is empty")
    if not text.startswith("# "):
        raise ValueError("firm page must begin with an `# Firm` heading")
    if not re.search(r"(?im)^##\s+sources\b", text):
        raise ValueError("firm page must contain a `## Sources` section")
    return text


def write_firm_page(
    firm: str,
    digests: list[dict],
    final_calls: list[dict],
    sources: list[dict[str, str]],
    *,
    engine: str,
    model: str | None,
    effort: str | None,
    runner: Runner | None = None,
    context: RecordingContext | None = None,
) -> str:
    context = require_context(context).for_stage("firm_page", source_id=None, chunk_id=None)
    inputs = {
        "firm": firm,
        "digests": digests,
        "final_calls": final_calls,
        "sources": sources,
    }
    result = llm.call_parsed(
        FIRM_PAGE_PROMPT,
        inputs,
        engine=engine,
        model=model,
        effort=effort,
        runner=runner,
        parser=parse_firm_page, repair_format="Markdown", context=context,
    )
    return result.payload


def run_firmpages(
    digests_dir: Path,
    results_path: Path,
    out_dir: Path,
    *,
    firms: set[str] | None = None,
    engine: str = FIRMPAGE_ENGINE,
    model: str | None = FIRMPAGE_MODEL,
    effort: str | None = FIRMPAGE_EFFORT,
    runner: Runner | None = None,
    context: RecordingContext | None = None,
) -> list[Path]:
    """Write each firm's page and record the results-file content version."""
    if not digests_dir.is_dir():
        raise SummarizeError(f"digests directory not found: {digests_dir}")
    data = rc.load_results(results_path.read_text(encoding="utf-8"))
    version = data.content_sha256
    documents = {d.document_version_id: d for d in data.documents}
    paths = {p.stem: p for p in digests_dir.glob("*.json")}
    passages = {p.passage_id: p for p in data.passages}
    decisions = {d.decision_id: d for d in data.decisions}
    finals_by_firm: dict[str, list[rc.AuthoritativeResult]] = {}
    docs_by_firm: dict[str, dict[str, rc.DocumentVersion]] = {}
    for doc in data.documents:
        docs_by_firm.setdefault(doc.firm_key, {})[doc.document_version_id] = doc
    for result in rc.results_by_firm(data):
        finals_by_firm.setdefault(result.firm_key, []).append(result)
        firm_docs = docs_by_firm.setdefault(result.firm_key, {})
        for key in result.passage_ids:
            doc = documents[passages[key].document_version_id]
            firm_docs[doc.document_version_id] = doc

    wanted = {normalize_firm(firm) for firm in firms} if firms is not None else set(docs_by_firm)
    if not wanted or wanted - docs_by_firm.keys():
        raise SummarizeError(f"requested firms not found in batch: {sorted(wanted - docs_by_firm.keys())}")
    batches = []
    for firm_key in sorted(wanted):
        docs = sorted(docs_by_firm[firm_key].values(), key=lambda doc: (doc.title, doc.source_id))
        results = finals_by_firm.get(firm_key, [])
        firm = results[0].firm if results else docs[0].firm
        calls = [
            _call_input(result, [passages[key] for key in result.passage_ids], documents, decisions)
            for result in results
        ]
        digests = []
        inputs = [results_path]
        for doc in docs:
            if doc.source_id not in paths:
                raise SummarizeError(f"digest missing for source: {doc.source_id}")
            digest_path = paths[doc.source_id]
            digest = parse_digest(digest_path.read_text(encoding="utf-8"))
            if digest.get("results_content_sha256") != version:
                raise SummarizeError(f"digest was generated from different results: {digest_path}")
            inputs.append(digest_path)
            digests.append({"document_title": doc.title, "date": doc.date_iso or "", "themes": digest["themes"]})
        sources = [{"title": title, "url": url} for title, url in dict.fromkeys((d.title, d.url) for d in docs)]
        batches.append((firm, calls, sources, digests, inputs))

    record_out_dir = out_dir.resolve()
    context = context or RecordingContext(
        record_out_dir.name or "firm-page",
        record_out_dir.parent / "work" / record_out_dir.name / "model-records", "firm_page",
    )
    input_paths = list(dict.fromkeys(path for *_, inputs in batches for path in inputs))
    captured = provenance.capture_stage(input_paths)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for firm, calls, sources, digests, inputs in batches:
        page = write_firm_page(
            firm, digests, calls, sources, engine=engine, model=model, effort=effort, runner=runner,
            context=context.for_stage("firm_page", input_files=tuple(inputs)),
        )
        path = out_dir / f"{slugify(firm)}.md"
        unresolved = [
            f"- {call['sub_asset_leaf']}: {rc.VIEW_WORDS[call['view']]}"
            for call in calls if call["resolution"]["status"] == "unresolved"
        ]
        if unresolved:
            source_section = re.search(r"(?im)^##\s+sources\b", page)
            page = (page[:source_section.start()].rstrip() + "\n\n## Unresolved allocation calls\n"
                    + "\n".join(unresolved) + "\n\n" + page[source_section.start():])
        page_bytes = (page.replace("—", "-").rstrip() + "\n").encode("utf-8")
        path.write_bytes(page_bytes)
        atomic_json(path.with_suffix(".results.json"), {
            "results_content_sha256": version, "page_sha256": hashlib.sha256(page_bytes).hexdigest(),
        })
        written.append(path)
    _write_provenance(out_dir, "firm_page", input_paths, context, captured)
    return written


# --------------------------------------------------------------------------- #
# Task 4 - deterministic python-docx binder (no LLM)
# --------------------------------------------------------------------------- #

_MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)]*)\)")
_BOLD = re.compile(r"\*\*([^*]+)\*\*")


def _strip_inline(text: str) -> str:
    return _BOLD.sub(r"\1", text).strip()


def _add_hyperlink(paragraph, url: str, text: str) -> None:
    """Add a hyperlink run to a python-docx paragraph. Falls back to visible
    ``text (url)`` plain text when no URL is present."""
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    if not url:
        paragraph.add_run(text)
        return
    part = paragraph.part
    r_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    run_props = OxmlElement("w:rPr")
    style = OxmlElement("w:rStyle")
    style.set(qn("w:val"), "Hyperlink")
    run_props.append(style)
    run.append(run_props)
    text_el = OxmlElement("w:t")
    text_el.text = text
    run.append(text_el)
    link.append(run)
    paragraph._p.append(link)


def _render_page(document, markdown: str) -> None:
    """Render one firm markdown page into the docx (headings, bullets, sources)."""
    in_sources = False
    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            continue
        if line.startswith("# "):
            document.add_heading(_strip_inline(line[2:]), level=1)
            in_sources = False
        elif line.startswith("## "):
            heading = _strip_inline(line[3:])
            document.add_heading(heading, level=2)
            in_sources = heading.lower().startswith("sources")
        elif line.startswith(("- ", "* ")):
            _render_bullet(document, line[2:].strip(), in_sources)
        elif re.match(r"^\d+\.\s+", line):
            document.add_paragraph(_strip_inline(re.sub(r"^\d+\.\s+", "", line)), style="List Number")
        else:
            document.add_paragraph(_strip_inline(line))


def _render_bullet(document, body: str, in_sources: bool) -> None:
    paragraph = document.add_paragraph(style="List Bullet")
    link = _MD_LINK.search(body)
    if in_sources and link:
        _add_hyperlink(paragraph, link.group(2).strip(), link.group(1).strip())
    else:
        paragraph.add_run(_strip_inline(body))


def bind_pages(pages_dir: Path, out_path: Path, *, title: str | None = None) -> Path:
    """Merge every ``*.md`` firm page (filename-sorted) into one Word document,
    a page break between firms. Content is deterministic given the same pages."""
    from docx import Document

    pages = sorted(pages_dir.glob("*.md"))
    if not pages:
        raise SummarizeError(f"no firm pages (*.md) found in {pages_dir}")

    captured = provenance.capture_stage(pages)
    document = Document()
    if title:
        document.add_heading(title, level=0)
        document.add_page_break()
    for index, page in enumerate(pages):
        if index:
            document.add_page_break()
        _render_page(document, page.read_text(encoding="utf-8"))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(out_path))
    _write_provenance(out_path.parent, "bind", pages, None, captured)
    return out_path


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def _resolve_model(engine: str, model: str | None, default_model: str | None) -> str | None:
    """Resolve the digest or firm-page default supplied by the caller."""
    return resolve_model(engine, model, default_model)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m marketsrecon.summarize",
        description="Reader summaries: per-source digests -> per-firm pages -> Word binder.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_digest = sub.add_parser("digest", help="Stage 1: per-source digests from a frozen run")
    p_digest.add_argument("--run", required=True, type=Path, help="frozen run dir (runs/<name>; read-only)")
    p_digest.add_argument("--results", required=True, type=Path)
    p_digest.add_argument("--out-dir", required=True, type=Path)
    p_digest.add_argument("--sources", nargs="+", default=None, help="source IDs in this run when digesting part of a batch (default: all batch documents)")
    p_digest.add_argument("--engine", default=DIGEST_ENGINE)
    p_digest.add_argument("--model", default=None)
    p_digest.add_argument("--effort", default=DIGEST_EFFORT)

    p_firm = sub.add_parser("firmpages", help="Stage 2: per-firm markdown pages")
    p_firm.add_argument("--digests", required=True, type=Path)
    p_firm.add_argument("--results", required=True, type=Path)
    p_firm.add_argument("--out-dir", required=True, type=Path)
    p_firm.add_argument("--firms", nargs="+", default=None)
    p_firm.add_argument("--engine", default=FIRMPAGE_ENGINE)
    p_firm.add_argument("--model", default=None)
    p_firm.add_argument("--effort", default=FIRMPAGE_EFFORT)

    p_bind = sub.add_parser("bind", help="deterministic python-docx binder")
    p_bind.add_argument("--pages", required=True, type=Path)
    p_bind.add_argument("--out", required=True, type=Path)
    p_bind.add_argument("--title", default=None)

    args = parser.parse_args(argv)

    if args.command == "digest":
        model = _resolve_model(args.engine, args.model, DIGEST_MODEL)
        written = run_digests(
            args.run,
            args.results,
            args.out_dir,
            only=set(args.sources) if args.sources else None,
            engine=args.engine,
            model=model,
            effort=args.effort,
        )
        print(f"digest: wrote {len(written)} source digests -> {args.out_dir}")
    elif args.command == "firmpages":
        model = _resolve_model(args.engine, args.model, FIRMPAGE_MODEL)
        written = run_firmpages(
            args.digests,
            args.results,
            args.out_dir,
            firms=set(args.firms) if args.firms else None,
            engine=args.engine,
            model=model,
            effort=args.effort,
        )
        print(f"firmpages: wrote {len(written)} firm pages -> {args.out_dir}")
    elif args.command == "bind":
        out = bind_pages(args.pages, args.out, title=args.title)
        print(f"bind: wrote {out}")
    return 0


def _write_provenance(out_dir: Path, stage: str, inputs: list[Path], context, captured) -> None:
    report = out_dir / "provenance" / f"{stage}.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(provenance.stage_lines(stage, inputs, context=context, captured=captured)), encoding="utf-8")


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
