"""Offline input selection and capacity measurement for Task 20."""

from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
from itertools import islice
from math import ceil
from pathlib import Path
import json
import os
import re
import socket
from statistics import median
from urllib.parse import urlsplit
from unittest.mock import patch

from marketsrecon import ingest, llm, run
from marketsrecon.normalize import normalize_firm
from marketsrecon.taxonomy import load_taxonomy
from scripts import compare_task18_extraction as prior
from scripts.recorded_control import digest, read_json

ARMS = ("fixed_width", "whole_document")
REPO = prior.REPO
PRIVATE = REPO.parent / "private-controls"
FRAME = REPO.parent / "pre-build/Q4_2026_rendered/sources.csv"
TASK14 = PRIVATE / "task14/2026-11-19"
TASK18 = PRIVATE / "task18/20261201-chunk-layout-comparison-v1"
HISTORICAL_FRAMES = (TASK14 / "sources.csv", TASK18 / "sources.csv")
HISTORICAL_INDICES = (
    TASK14 / "live/model-records/index.json",
    TASK18 / "live/fixed_width/model-records/index.json",
    TASK18 / "live/paragraph/model-records/index.json",
)
BAND_UPPERS = (8_000, 20_000, 40_000, 60_000, 80_000)
QUOTAS = (1, 1, 1, 2, 2, 3)
SEED = "markets-recon-task20-q4-2026-v1"
STAGES = prior.STAGES
LEDGER_BYTES = 96_000
REPAIR_RESPONSE_JSON_BYTES = 300_000
REPAIR_ERROR_JSON_BYTES = 4_000
CHECKER_CANDIDATES = 384
CHECKER_STRESS_ROW_BYTES = 1_400
STDIN_BYTES = 840_000
CLAUDE_STDIN_BYTES = 10_000_000
API_REQUEST_BYTES = 128_000_000
CLAUDE_CONTEXT = 1_000_000
CLAUDE_COMPACTION = 975_000
CLAUDE_CODEX_CONTEXT_ANALOG = 475_000
TEXT_OUTPUT_TOKENS = 128_000
VISUAL_OUTPUT_TOKENS = 32_000
WRAPPER_HEADROOM_TOKENS = 40_000
VISUAL_TOKENS_PER_PAGE = 5_000
SOURCES = {
    "claude_models": "https://platform.claude.com/docs/en/models/overview",
    "claude_context": "https://code.claude.com/docs/en/model-config#extended-context",
    "claude_output_setting": "https://code.claude.com/docs/en/env-vars",
    "claude_stdin": "https://code.claude.com/docs/en/headless#pipe-data-through-claude",
    "claude_request": "https://platform.claude.com/docs/en/api/overview#request-size-limits",
    "claude_vision": "https://platform.claude.com/docs/en/build-with-claude/pdf-support#estimate-your-costs",
    "openai_model": "https://developers.openai.com/api/docs/models/gpt-6.2-sol",
    "codex_context": "https://learn.chatgpt.com/docs/models",
}

require = prior.require
sha_text = prior.checker_control.sha_text


@contextmanager
def offline():
    """No provider subprocess, network download, renderer browser, or verifier."""
    def no_network(*args, **kwargs):
        raise prior.ComparisonError("offline plan prohibited a network connection")

    with (prior.offline_subprocesses() as calls,
          patch.object(socket.socket, "connect", no_network),
          patch.object(socket.socket, "connect_ex", no_network),
          patch.object(socket, "getaddrinfo", no_network)):
        yield calls


def extra_pins(paths, pins):
    for path in paths:
        resolved = path.resolve(strict=True)
        require(resolved.is_file(), "missing comparison input")
        pins[str(resolved)] = digest(resolved)


def source_features(source, rendered, files):
    require(source.source_type == "md" and source.local_path is not None and source.pdf_path is not None,
            "comparison requires paired local Markdown/PDF sources")
    url = urlsplit(ingest.strip_tracking_params(source.resolved_url))
    words = re.findall(r"[^\W_]+", rendered.casefold())
    trigrams = set(zip(words, islice(words, 1, None), islice(words, 2, None)))
    return {
        "source_id": source.source_id,
        "normalized_title": ingest.slugify(source.source),
        "normalized_firm_title": (normalize_firm(source.firm), ingest.slugify(source.source)),
        "canonical_url": (url.netloc.casefold(), url.path.rstrip("/"), url.query) if url.netloc else None,
        "markdown_sha256": files[str(source.local_path.resolve())],
        "pdf_sha256": files[str(source.pdf_path.resolve())],
        "text_sha256": sha_text(rendered),
    }, trigrams


def load_frame(path, expected):
    sources = ingest.load_sources(path)
    require(len(sources) == expected and all(s.source_type == "md" and s.local_path and s.pdf_path for s in sources),
            "unexpected source count or non-local comparison input")
    paths = [path, *(file for s in sources for file in (s.local_path, s.pdf_path))]
    pins = {}
    extra_pins(paths, pins)
    rows = {}
    for source in sources:
        rendered = ingest.markdown_to_text(source.local_path.read_text(encoding="utf-8"))
        keys, trigrams = source_features(source, rendered, pins)
        rows[source.source_id] = (keys, trigrams, len(rendered), len(rendered.encode("utf-8")))
    return sources, pins, rows


def band(chars):
    return sum(chars > edge for edge in BAND_UPPERS)


def select_sample(sources, frame, history):
    excluded = set()
    exclusion_matches = []
    for task, prior_rows in history:
        for old_id, (keys, trigrams, _, _) in prior_rows.items():
            matches = []
            best_similarity = 0.0
            for source_id, (current, current_trigrams, _, _) in frame.items():
                reasons = [key for key, value in keys.items() if value and value == current[key]]
                union = trigrams | current_trigrams
                similarity = len(trigrams & current_trigrams) / len(union) if union else 0.0
                best_similarity = max(similarity, best_similarity)
                if similarity >= 0.85:
                    reasons.append("markdown_trigram_jaccard_at_least_0.85")
                if reasons:
                    matches.append({"source_id": source_id, "matches": reasons, "markdown_trigram_jaccard": similarity})
                    excluded.add(source_id)
            exclusion_matches.append({
                "trial": task, "historical_source_id": old_id, "frame_matches": matches,
                "best_jaccard_over_frame": best_similarity,
            })

    population = Counter(band(row[2]) for row in frame.values())
    eligible = Counter(band(row[2]) for source_id, row in frame.items() if source_id not in excluded)
    require(eligible[len(QUOTAS) - 1] == QUOTAS[-1], "the frozen sample must include every eligible source above 80k")
    selected_ids = set()
    firms = set()
    for index in reversed(range(len(QUOTAS))):
        candidates = sorted((source for source in sources
                             if source.source_id not in excluded and band(frame[source.source_id][2]) == index),
                            key=lambda source: sha_text(SEED + "\0" + source.source_id))
        require(len(candidates) >= QUOTAS[index], "an eligible length band cannot fill its frozen quota")
        for _ in range(QUOTAS[index]):
            position = next((i for i, source in enumerate(candidates) if normalize_firm(source.firm) not in firms), 0)
            source = candidates.pop(position)
            selected_ids.add(source.source_id)
            firms.add(normalize_firm(source.firm))
    largest = max(frame, key=lambda source_id: frame[source_id][2])
    require(largest in selected_ids and len(selected_ids) == sum(QUOTAS),
            "frozen sample omitted the largest source or a required quota")
    selected = [source for source in sources if source.source_id in selected_ids]
    return selected, {
        "seed": SEED,
        "rule": "descending length bands, SHA-256 rank of seed/NUL/source ID, prefer unused normalized firm, run in manifest order",
        "upper_char_edges_inclusive": list(BAND_UPPERS),
        "selected_per_band": list(QUOTAS),
        "population_per_band": [population[i] for i in range(len(QUOTAS))],
        "eligible_per_band": [eligible[i] for i in range(len(QUOTAS))],
        "exclusion_matches": exclusion_matches,
        "excluded_unique_frame_sources": len(excluded),
        "selected_distinct_firms": len(firms),
        "largest_source_id": largest,
    }


def transport_command(binary, recorded_command, scoped_pdf, model):
    """Only the small, pinned flags are in argv; user text is written as UTF-8 stdin."""
    safe = prior.provider_command(binary, recorded_command, scoped_pdf, model)
    require(safe[-2] == "--" and safe[-1] == recorded_command[-1], "unexpected Claude argv shape")
    end_options = safe[:-2] + ["--input-format", "text", "--autocompact", str(CLAUDE_COMPACTION)]
    return llm.streaming_command(end_options, engine="claude")


def check_argv(command, env):
    argv_bytes = sum(len(os.fsencode(arg)) + 1 for arg in command)
    env_bytes = sum(len(os.fsencode(f"{key}={value}")) + 1 for key, value in env.items())
    require(argv_bytes + env_bytes + prior.checker_control.ARGV_HEADROOM <= os.sysconf("SC_ARG_MAX"),
            "CLI argv and environment exceed the host transport allowance")
    return argv_bytes


def text_prompt_bytes(prompt):
    require("\x00" not in prompt, "comparison prompt contains a NUL input")
    return len(prompt.encode("utf-8"))


def repair_json_bytes(value):
    return len(json.dumps(value, ensure_ascii=False).encode("utf-8")) - 2


def check_repair(prompt):
    marker = prior.checker_control.REPAIR_MARKER
    _, sep, payload = prompt.rpartition(marker)
    require(sep, "comparison repair prompt has no recognized envelope")
    request = json.loads(payload)
    require(set(request) == {"original_inputs", "previous_response", "validation_error"}
            and all(isinstance(request[k], str) for k in ("previous_response", "validation_error"))
            and repair_json_bytes(request["previous_response"]) <= REPAIR_RESPONSE_JSON_BYTES
            and repair_json_bytes(request["validation_error"]) <= REPAIR_ERROR_JSON_BYTES,
            "serialized comparison repair payload exceeds the frozen limit")


def context_probe(prompt_bytes, pages=0):
    turns = prior.PDF_TURNS if pages else prior.TEXT_TURNS
    per_turn_output = VISUAL_OUTPUT_TOKENS if pages else TEXT_OUTPUT_TOKENS
    cap = min(STDIN_BYTES, CLAUDE_STDIN_BYTES)
    single_read = prompt_bytes + WRAPPER_HEADROOM_TOKENS + per_turn_output + pages * VISUAL_TOKENS_PER_PAGE
    repeated_reads = (prompt_bytes + WRAPPER_HEADROOM_TOKENS + turns * per_turn_output
                      + (turns - 1) * pages * VISUAL_TOKENS_PER_PAGE)
    return {
        "stdin_bytes": prompt_bytes,
        "per_turn_output_tokens": per_turn_output,
        "estimated_single_read_context_upper": single_read,
        "estimated_repeated_read_context_upper": repeated_reads,
        "fits_claude_stdin_and_single_read_screen": prompt_bytes <= cap and single_read < CLAUDE_COMPACTION,
        "fits_claude_repeated_read_screen": prompt_bytes <= cap and repeated_reads < CLAUDE_COMPACTION,
        "fits_codex_default_text_context_screen": (
            not pages and prompt_bytes + WRAPPER_HEADROOM_TOKENS + TEXT_OUTPUT_TOKENS <= CLAUDE_CODEX_CONTEXT_ANALOG
        ),
    }


def measure_prompts(body, stressed, inputs, pages=0):
    # This uses JSON-escaped control characters as well as non-ASCII text; the
    # serialized string budgets provide the actual guard on whatever was returned.
    raw = "\n" * (REPAIR_RESPONSE_JSON_BYTES // 2)
    error = "\t" * (REPAIR_ERROR_JSON_BYTES // 2)
    return {
        "initial": context_probe(text_prompt_bytes(llm._compose_prompt(body, inputs)), pages),
        "full_ledger": context_probe(text_prompt_bytes(llm._compose_prompt(stressed, inputs)), pages),
        "full_ledger_and_repair": context_probe(
            text_prompt_bytes(llm._repair_prompt(stressed, inputs, raw, error)), pages),
    }


def filled(template, common, memory, **fields):
    present = len(memory.encode("utf-8"))
    require(present <= LEDGER_BYTES, "source header exceeds frozen ledger limit")
    original = {**common, **fields, "memory": memory}
    return (llm._fill_template(template, original),
            llm._fill_template(template, {**original, "memory": memory + "x" * (LEDGER_BYTES - present)}))


def describe_analyze(frame, root, arm, common, template, offset=0):
    source_id = frame.source.source_id
    pdf = root / "live" / arm / "work" / arm / source_id / frame.pdf_native_path.name
    memory = run._memory_header(frame.source)
    chunks = []
    for index, chunk in enumerate(frame.chunks, offset + 1):
        visual = run._reads_pdf_pages(frame, chunk)
        content = run._chunk_content(frame, replace(chunk, source_path=pdf) if visual else chunk)
        inputs = {"source_id": source_id, "chunk_id": chunk.chunk_id}
        body, stressed = filled(template, common, memory, chunk_content=content)
        pages = list(chunk.pages) if visual else []
        projection = prior.transport_path(root, arm, "analyze", index) if visual else None
        if projection:
            body = prior.prompt_with_scoped_pdf(body, pdf, projection)
            stressed = prior.prompt_with_scoped_pdf(stressed, pdf, projection)
        chunks.append({
            "chunk_id": chunk.chunk_id, "kind": chunk.kind, "locator": chunk.locator,
            "physical_pages": pages, "input_sha256": digest(chunk.source_path),
            "chunk_content_sha256": sha_text(content),
            "current_range": [chunk.char_start, chunk.char_end] if not visual else None,
            "request_probes": measure_prompts(body, stressed, inputs, len(pages)),
        })
    return {
        "source_id": source_id, "date": frame.source.date,
        "text_snapshot_sha256": digest(frame.snapshot_text_path),
        "pdf_snapshot_sha256": digest(frame.pdf_snapshot_text_path),
        "pdf_sha256": digest(frame.pdf_native_path), "pdf_work_path": str(pdf),
        "physical_page_count": frame.pdf_page_count, "selected_physical_pages": list(frame.flagged_pages),
        "scrambled_physical_pages": list(frame.pdf_scrambled_pages),
        "ocr_physical_pages": list(frame.pdf_ocr_pages), "chunks": chunks,
    }


def analyze_template():
    return ({"taxonomy": load_taxonomy().grouped_block(), "brain_examples": run._brain_text(),
             "conventions": run._conventions_text()}, STAGES["analyze"][2].read_text(encoding="utf-8"))


def checker_rows(count):
    sample = ('“Quoted figures” show a near-term preference in the illustrative portfolio. '
              'The source distinguishes U.S. and euro-area assets, and the preference remains '
              'conditional on funding costs, timing and the risk range. \n')
    row = {
        "index": 0, "sub_asset_raw": "Illustrative segment with benchmark and maturity qualifier",
        "sub_asset_class": "Corporate Investment Grade (Global)", "view": "N",
        "call_language": "portfolio-positioning", "evidence_kind": "prose",
        "evidence_quote": sample * 3, "locator": "char:12000-19999",
        "reasoning": "The cited source ties the allocation to a current portfolio condition.",
        "basis": "INFERRED", "text_unverifiable_visual": False,
    }
    target = CHECKER_STRESS_ROW_BYTES - len(json.dumps(row, ensure_ascii=False, indent=2).encode())
    require(target >= 0, "synthetic checker row exceeded its declared target")
    row["reasoning"] += " x" * (target // 2) + "x" * (target % 2)
    return [{**row, "index": i} for i in range(count)]


def describe_checker(frame, description, root, arm, target_count):
    source = frame.source
    template = STAGES["checker"][2].read_text(encoding="utf-8")
    body, stressed = filled(template, {"conventions": run._conventions_text()}, run._memory_header(source))
    result = {}
    for count in sorted({target_count, CHECKER_CANDIDATES}):
        candidates = checker_rows(count)
        inputs = {"source_id": source.source_id, "firm": source.firm, "source_title": source.source,
                  "native_source_path": description["pdf_work_path"], "candidates": candidates}
        routes = {"text": measure_prompts(body, stressed, inputs)}
        pages = min(count, len(frame.flagged_pages))
        if pages:
            scoped = str(prior.transport_path(root, arm, "checker", 999))
            visual = [{"index": i, "locator": f"p.{frame.flagged_pages[i]}", "text_unverifiable_visual": True}
                      for i in range(pages)]
            routed = [{**row, **visual[i]} if i < pages else row for i, row in enumerate(candidates)]
            routes["visual"] = measure_prompts(body, stressed,
                                               {**inputs, "native_source_path": scoped, "candidates": routed}, pages)
            routes["visual_pages_budgeted"] = pages
        result[str(count)] = routes
    return result


def count_archived_records(rendered, pins):
    """Produce numeric capacity estimates, without inspecting candidate judgments."""
    text_counts = []
    densities = []
    analyze_record_stats = {"text": [], "visual": []}
    checker_rows_bytes = []
    checker_stats = []
    for index in HISTORICAL_INDICES:
        extra_pins((index,), pins)
        per_source = Counter()
        for row in read_json(index)["attempts"]:
            if row["stage"] not in {"analyze", "checker"} or row["status"] != "success":
                continue
            record_file = index.parent / row["file"]
            extra_pins((record_file,), pins)
            record = read_json(record_file)
            usage = (record["usage"] or {}).get("output_tokens")
            memory_bytes = len(record["template_variables"]["memory"].encode("utf-8"))
            reply_bytes = len(record["response_text"].encode("utf-8"))
            if row["stage"] == "analyze":
                visual = (row["chunk_id"] or "").startswith("pdf:")
                count = len(record["parsed_payload"][0])
                analyze_record_stats["visual" if visual else "text"].append((count, reply_bytes, usage, memory_bytes))
                if not visual:
                    per_source[row["source_id"]] += count
                    if count >= 10 and usage is not None:
                        text_counts.append(usage / count)
            else:
                candidates = record["inputs"]["candidates"]
                checker_stats.append((len(candidates), reply_bytes, usage, memory_bytes))
                checker_rows_bytes.extend(len(json.dumps(item, ensure_ascii=False, indent=2).encode("utf-8"))
                                          for item in candidates)
        historical = rendered["14" if index.is_relative_to(TASK14) else "18"]
        densities.extend(count * 10_000 / historical[source_id][2] for source_id, count in per_source.items())
    require(densities and text_counts and checker_rows_bytes, "historical sizing evidence is incomplete")

    def aggregate(rows):
        names = ("candidates", "reply_bytes", "provider_output_tokens", "prior_ledger_bytes")
        return {"requests": len(rows), **{f"max_{key}": max((row[i] for row in rows if row[i] is not None), default=None)
                                               for i, key in enumerate(names)}}

    return {
        "analyze": {key: aggregate(rows) for key, rows in analyze_record_stats.items()},
        "checker": aggregate(checker_stats),
        "checker_max_serialized_row_bytes": max(checker_rows_bytes),
        "text_only_proposals_per_10k_snapshot_chars": {
            "observations": len(densities), "minimum": min(densities),
            "median": median(densities), "maximum": max(densities),
        },
        "provider_output_tokens_per_proposal_for_text_analyze_with_at_least_10": {
            "observations": len(text_counts), "median": median(text_counts), "maximum": max(text_counts),
        },
    }


def stress_output(chars, archived):
    densities = archived["text_only_proposals_per_10k_snapshot_chars"]
    tokens = archived["provider_output_tokens_per_proposal_for_text_analyze_with_at_least_10"]
    total_counts = {
        "expected": ceil(chars * densities["median"] / 10_000),
        "densest_historical": ceil(chars * densities["maximum"] / 10_000),
        "explicit_40": 40,
    }
    # An illustrative valid-schema candidate with elided verbatim spans and
    # escaped characters. The estimate does not reuse any client material.
    candidate = {
        "source_id": "example-investment-house-quarterly-asset-allocation-perspectives",
        "chunk_id": "char:12000-19999",
        "sub_asset_class": "Developed Markets IG",
        "sub_asset_raw": "Investment-grade credit, including euro-area portfolios",
        "taxonomy_match": "exact",
        "view": "O", "call_language": "explicit_stance", "evidence_kind": "prose",
        "basis": "stated", "locator": "char:12000-19999",
        "evidence_quote": [
            '“Example” portfolio wording expresses a \"preference\" for a sleeve while retaining',
            "a three-to-five year horizon, limits on issuer risk, and the stated currency caveat.\n",
        ],
        "reasoning": "The current portfolio allocation is explicitly increased for the described segment.",
        "conflict": False,
    }
    summary = ("The illustration describes the overall portfolios, caveats, and chart references. "
               "It distinguishes the portfolio decision from historical commentary. ") * 8
    probes = {}
    for key, count in total_counts.items():
        emitted = json.dumps({"summary": summary, "candidates": [candidate] * count}, ensure_ascii=False, indent=2)
        parsed, _ = llm.parse_response(emitted)
        require(len(parsed) == count, "illustrative output stress did not parse to the expected number of calls")
        visible = len(emitted.encode("utf-8"))
        # These are empirical scenarios. Provider usage may include invisible
        # reasoning, so do not add the answer estimate to historical total usage.
        rate = tokens["maximum"] if key == "densest_historical" else tokens["median"]
        projected = ceil(8_000 + count * rate)
        probes[key] = {
            "text_proposals": count,
            "illustrative_reply_json_bytes": visible,
            "illustrative_reply_text_tokens_at_2_5_bytes_per_token": ceil(visible / 2.5),
            "estimated_total_output_tokens_including_reasoning": projected,
            "within_configured_text_ceiling": projected <= TEXT_OUTPUT_TOKENS,
        }
    return probes
