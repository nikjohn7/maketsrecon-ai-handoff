"""Freeze the recorded Task 14 candidates and run the separately approved Task 17 checker."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import ingest, llm, provenance, run
from marketsrecon.assemble import pdf_chunk_pages
from marketsrecon.recording import RecordingContext, RecordingError, atomic_json, content_hash, jsonable
from marketsrecon.schemas import CandidateCall, CheckVerdict
from scripts.recorded_control import AUTH_OVERRIDE_MARKERS, digest, forbidden_runner, read_json
from scripts import task17_source_grounded


PROJECT = Path(__file__).resolve().parents[2]
PRIVATE = PROJECT / "private-controls"
HISTORY = PRIVATE / "task14" / "2026-11-19"
POC = PROJECT / "poc"
HISTORICAL_HASHES = {
    "plan.json": "63df1680eb825c48a734439d50e0d90f5144e22445271b01055e19554c7ad1f7",
    "input-hashes.json": "b32e02bb7751fa921ed4ac303d62ba5be2525aa463d76064ef8ff5484b927664",
    "sources.csv": "58e982cd15b142ddec2a1cb27417f3c7a9ff6ea688f8b7427292bbe45b8ff36a",
    "live/model-records/index.json": "e6564e97a2e067475f84a998d7ec9660668c6873fe8738bf1e0d31b6b731083e",
    "live/runner-journal.json": "dcda41996bcf5edd8c4a547deb069b04280f93a60786f0372fd2a74ea1480195",
}
OLD_CHECKER_SHA256 = "cc3139857a0e91cc187ee6c01b1d1379f43f0ff6cd2fdbb4291826e2172b0e7a"
CONVENTIONS_SHA256 = "e92e1587faf6f94a78026d5a74a5b7564f27c2cd2cc8f75174dc4da6902a2749"
HISTORICAL_ASSET_COMMIT = "b351976"
SETTINGS = {"engine": "claude", "model": "claude-opus-5-5", "effort": "high"}
MAX_REPAIRS = 2
SOURCE_COUNT = 6
LOGICAL_REQUESTS = SOURCE_COUNT * 2
LAUNCH_CAP = LOGICAL_REQUESTS * (MAX_REPAIRS + 1)
ORIGINAL_PLAN_SHA256 = "c918a7a82358bf1eb1dcaf3e148907d2cacc8601130aed0b96d7db96d650a1a7"
AMENDED_PLAN_NAME = "dual-live-plan.json"
OLD_TEMPLATE_NAME = "old-checker-template.md"
MAX_PROMPT_BYTES = 262_144
ARGV_HEADROOM = 16_384
ATTEMPT_TIMEOUT_SECONDS = 600
APPROVAL_BASIS = {"maximum_incremental_spend_usd": 0, "billing": "first-party subscription, extra usage disabled"}
EXPECTED_COUNTS = {
    "sources": 6, "original_files": 12, "chunks": 49, "candidates": 263,
    "pdf_origin": 67, "visual_evidence": 69, "text_unverifiable_visual": 0,
    "missing_old_verdicts": 0,
}
REPAIR_MARKER = "\n\nThe previous response did not satisfy the JSON contract. Return only corrected JSON.\n\n"


def require(condition, message):
    if not condition:
        raise RecordingError(message)


def sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class FrozenFiles:
    def __init__(self):
        self.hashes: dict[str, str] = {}

    def pin(self, path: Path, expected: str | None = None) -> Path:
        path = path.resolve(strict=True)
        name = str(path)
        previous = self.hashes.get(name)
        actual = digest(path)
        require(previous is None or previous == actual, "input changed during freeze")
        require(expected is None or actual == expected, "historical input hash mismatch")
        self.hashes[name] = actual
        return path

    def read(self, path: Path, expected: str | None = None):
        return read_json(self.pin(path, expected))


def command_for(prompt: str) -> list[str]:
    return llm.ENGINE_CONFIGS[SETTINGS["engine"]].command(
        prompt, model=SETTINGS["model"], effort=SETTINGS["effort"],
    )


def historical_prefix(root: Path) -> list[str]:
    return [
        "--tools", "Read", "--allowedTools", "Read", "--permission-mode", "dontAsk",
        "--setting-sources", "", "--settings", '{"disableAllHooks":true}',
        "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
        "--no-session-persistence", "--add-dir", str(root / "live"), "--",
    ]


def verify_attempt(record, row, journal, sequence, files: FrozenFiles):
    require(all(record[key] == row[key] for key in (
        "attempt", "call_id", "chunk_id", "invocation_id", "run_id",
        "source_id", "stage", "status", "upstream_lineage",
    )), "historical model attempt differs from index")
    require(record["status"] == "success" and record["attempt"] == 1,
            "expected one successful historical attempt per logical request")
    require(content_hash(record["inputs"]) == record["inputs_hash"]
            and content_hash(record["configuration"]) == record["configuration_hash"]
            and content_hash(record["template_variables"]) == record["template_variables_hash"]
            and sha_text(record["prompt_template"]) == record["prompt_file_hash"],
            "historical model request hash mismatch")
    prompt = llm._compose_prompt(
        llm._fill_template(record["prompt_template"], record["template_variables"]), record["inputs"],
    )
    require(record["full_prompt"] == prompt and journal["command"][-1] == prompt
            and journal["prompt_sha256"] == sha_text(prompt), "historical full prompt mismatch")
    require(journal["sequence"] == sequence and journal["execution_kind"] == "live"
            and journal["status"] == "finished" and journal["returncode"] == record["exit_code"] == 0
            and journal["stdout"] == record["raw_stdout"] and journal["stderr"] == record["raw_stderr"],
            "historical process result differs from journal")
    for name, expected in record["input_file_hashes"].items():
        files.pin(Path(name), expected)


def saved_attempts(root: Path, files: FrozenFiles, historical_plan):
    model_dir = root / "live/model-records"
    rows = read_json(model_dir / "index.json")["attempts"]
    entries = read_json(root / "live/runner-journal.json")
    analyze = {}
    checker = {}
    for sequence, (row, entry) in enumerate(zip(rows, entries, strict=True), 1):
        if row["stage"] not in {"analyze", "checker"}:
            continue
        path = model_dir / row["file"]
        record = files.read(path)
        verify_attempt(record, row, entry, sequence, files)
        require(record["implementation_hash"] == historical_plan["product_implementation_sha256"]
                and record["code_commit"] == historical_plan["product_commit"],
                "historical model attempt code provenance mismatch")
        source_id = record["source_id"]
        if row["stage"] == "analyze":
            key = (source_id, record["chunk_id"])
            require(key not in analyze, "duplicate historical analyze request")
            analyze[key] = (path, record)
        else:
            require(source_id not in checker, "duplicate historical checker request")
            require(record["configuration"] == {**SETTINGS, "max_repair_attempts": MAX_REPAIRS}
                    and {key: record[key] for key in SETTINGS} == SETTINGS,
                    "historical checker settings mismatch")
            expected = command_for(record["full_prompt"])
            archived = [*expected[:-1], *historical_prefix(root), expected[-1]]
            require(record["command"] in (expected, archived) and entry["command"] == archived,
                    "historical checker command mismatch")
            checker[source_id] = (path, record, archived[:-1])
    return analyze, checker


def historical_chunk(item, snapshot_path, native_pdf, text_size, page_count):
    locator, chunk_id = item["locator"], item["chunk_id"]
    path = Path(item["source_path"])
    if match := re.fullmatch(r"char:(\d+)-(\d+)", chunk_id):
        start, end = map(int, match.groups())
        require(path == snapshot_path and locator == chunk_id and 0 <= start < end <= text_size,
                "historical Markdown chunk scope mismatch")
        return ingest.Chunk(chunk_id, locator, path, "markdown_text", char_start=start, char_end=end)
    pages = pdf_chunk_pages(chunk_id)
    require(path == native_pdf and bool(pages) and max(pages) <= page_count
            and locator == f"p.{pages[0]}-{pages[-1]}", "historical PDF chunk scope mismatch")
    return ingest.Chunk(chunk_id, locator, path, "paired_pdf_pages", tuple(pages))


def deserialize_candidate(saved):
    model_fields = {key: value for key, value in saved.items() if key != "evidence_spans"}
    candidate = CandidateCall.from_mapping({**model_fields, "evidence_quote": saved["evidence_spans"]})
    require(jsonable(candidate) == saved, "historical candidate cannot be round-tripped")
    return candidate


def verdict_index(payload, count):
    verdicts = {}
    for item in payload:
        verdict = CheckVerdict.from_mapping(item)
        require(verdict.index < count and verdict.index not in verdicts, "invalid or duplicate checker verdict index")
        verdicts[verdict.index] = jsonable(verdict)
    return verdicts


@dataclass
class SourceFrame:
    source: ingest.SourceRecord
    source_manifest: dict
    candidates: list[CandidateCall]
    native_pdf: Path
    snapshot_path: Path
    snapshot: str
    readable_pdf_pages: dict[int, str]
    visual_unverified: set[int]


def historical_candidates(source, archived, analyze, files, original_files):
    original_md, original_pdf = source.local_path, source.pdf_path
    require(original_md is not None and original_pdf is not None and source.source_type == "md",
            "expected original Markdown and paired PDF")
    for original in (original_md, original_pdf):
        require(str(original) in original_files and original.resolve().is_relative_to(POC),
                "unexpected original source path")
        files.pin(archived / original.name, original_files[str(original)])
    native_pdf = (archived / original_pdf.name).resolve()
    snapshot_path = files.pin(archived / "snapshot.txt")
    pdf_snapshot_path = files.pin(archived / "pdf_snapshot.txt")
    snapshot = snapshot_path.read_text(encoding="utf-8")
    pdf_snapshot = pdf_snapshot_path.read_text(encoding="utf-8")
    meta_path = archived / "ingest_meta.json"
    meta = files.read(meta_path)
    require(meta["source_id"] == source.source_id and meta["source_type"] == "md"
            and not (meta["page_count"] or meta["visual_heavy"] or meta["printed_pdf"])
            and Path(meta["pdf_file"]) == native_pdf,
            "historical ingest metadata mismatch")
    chunks = [
        historical_chunk(item, snapshot_path, native_pdf, len(snapshot), meta["pdf_page_count"])
        for item in files.read(archived / "chunks.json")
    ]
    require(len(chunks) == len({chunk.chunk_id for chunk in chunks}), "duplicate historical chunk")
    require(set((archived / "candidates").glob("*.json")) == {
        archived / "candidates" / f"chunk-{i}.json" for i in range(len(chunks))
    }, "historical candidate sidecar set mismatch")
    require(sorted(page for chunk in chunks for page in chunk.pages) == meta["flagged_pages"],
            "historical flagged page list differs from chunks")
    page_texts = run._pdf_page_texts(native_pdf) if any(chunk.pages for chunk in chunks) else None
    require(page_texts is None and not meta["flagged_pages"]
            or page_texts is not None and len(page_texts) == meta["pdf_page_count"],
            "paired PDF page text could not be recovered")
    page_spans = run._pdf_page_spans(pdf_snapshot, page_texts, frozenset(meta["pdf_ocr_pages"]))
    pdf_chunk_texts = {
        chunk.chunk_id: run._pdf_chunk_text(pdf_snapshot, page_spans, chunk.pages)
        for chunk in chunks if chunk.pages
    }
    visual_pages = {(source.source_id, chunk.chunk_id): set(chunk.pages) for chunk in chunks if chunk.pages}
    unreadable = set(meta["pdf_scrambled_pages"]) | set(meta["pdf_ocr_pages"])
    readable = {
        i: text for i, text in enumerate(page_texts or (), 1)
        if text and i in meta["flagged_pages"] and i not in unreadable
    }
    validation_contexts = {}
    candidates = []
    identities = []
    original_ingest = ingest.IngestedSource(source, snapshot_path, archived / original_md.name, chunks,
                                            pdf_native_path=native_pdf)
    for i, chunk in enumerate(chunks):
        sidecar_path = archived / "candidates" / f"chunk-{i}.json"
        sidecar = files.read(sidecar_path)
        analyzed_path, analyzed = analyze.pop((source.source_id, chunk.chunk_id))
        require(sidecar["chunk_id"] == chunk.chunk_id and sidecar["records"] == [str(analyzed_path)],
                "historical sidecar chunk/attempt mismatch")
        require(analyzed["inputs"] == {"source_id": source.source_id, "chunk_id": chunk.chunk_id}
                and set(analyzed["input_file_hashes"]) == {str(chunk.source_path)}
                and analyzed["template_variables"]["chunk_content"] == run._chunk_content(original_ingest, chunk),
                "historical analyzed text or page assignment mismatch")
        response, _, _, error = llm._provider_output(analyzed["engine"], analyzed["raw_stdout"])
        parsed, summary = llm.parse_response(response)
        payload = json.loads(llm.extract_json(response))
        require(error is None and response == analyzed["response_text"] == sidecar["raw_response"]
                and payload == analyzed["raw_response_json"] == sidecar["returned_payload"]
                and jsonable([parsed, summary]) == analyzed["parsed_payload"]
                and jsonable(parsed) == sidecar["candidates"], "historical parsed candidate array mismatch")
        for position, raw in enumerate(sidecar["candidates"]):
            candidate = replace(
                deserialize_candidate(raw), source_id=source.source_id, chunk_id=chunk.chunk_id,
                chunk_kind=chunk.kind, chunk_pages=chunk.pages, chunk_char_start=chunk.char_start,
                chunk_char_end=chunk.char_end, paragraph_chunk=chunk.paragraph_chunk,
            )
            index = len(candidates)
            candidates.append(candidate)
            identities.append({
                "candidate_id": f"{source.source_id}:{index}", "source_id": source.source_id,
                "chunk_id": chunk.chunk_id, "chunk_index": i, "chunk_position": position,
                "checker_index": index, "evidence_origin": "pdf" if chunk.pages else "markdown",
                "uses_visual_evidence": candidate.evidence_kind == "visual",
                "chunk_pages": list(chunk.pages), "chunk_char_start": chunk.char_start,
                "chunk_char_end": chunk.char_end, "candidate_sha256": content_hash(raw),
                "cited_pages": list(candidate.cited_pages),
                "candidate": {k: v for k, v in candidate.to_dict().items() if k != "reasoning"},
            })
        validation_contexts[chunk.chunk_id] = {
            "snapshot_text": pdf_chunk_texts.get(chunk.chunk_id, snapshot),
            "page_count": meta["pdf_page_count"] if chunk.pages else meta["page_count"],
            "scrambled_pages": meta["pdf_scrambled_pages"] if chunk.pages else meta["scrambled_pages"],
            "ocr_pages": meta["pdf_ocr_pages"] if chunk.pages else meta["ocr_pages"],
            "visual_pages": list(chunk.pages),
        }
    visual_unverified = run._pdf_visual_unverified_candidate_indexes(
        candidates, chunk_texts=pdf_chunk_texts, visual_pages=visual_pages,
    )
    for row in identities:
        row["text_unverifiable_visual"] = row["checker_index"] in visual_unverified
    manifest = {
        "source_id": source.source_id, "original_md_path": str(original_md),
        "original_pdf_path": str(original_pdf), "archived_pdf_path": str(native_pdf),
        "snapshot_path": str(snapshot_path), "pdf_snapshot_path": str(pdf_snapshot_path),
        "ingest_meta_path": str(meta_path), "chunk_count": len(chunks),
        "validation_contexts": validation_contexts, "candidates": identities,
    }
    return SourceFrame(source, manifest, candidates, native_pdf, snapshot_path, snapshot, readable, visual_unverified)


def old_fields(index, candidate: CandidateCall, visual_unverified):
    fields = {
        key: getattr(candidate, key) for key in (
            "sub_asset_raw", "sub_asset_class", "view", "call_language", "evidence_kind",
            "evidence_quote", "locator", "basis", "reasoning",
        )
    }
    return {**fields, "index": index, "text_unverifiable_visual": index in visual_unverified}


def request_manifest(record, candidate_rows, command_prefix, pdf_scope):
    return {
        "command_prefix": command_prefix,
        "prompt_template_sha256": record["prompt_file_hash"],
        "conventions_sha256": sha_text(record["template_variables"]["conventions"]),
        "template_variables_sha256": record["template_variables_hash"],
        "inputs_sha256": record["inputs_hash"], "input_file_hashes": record["input_file_hashes"],
        "full_prompt_sha256": sha_text(record["full_prompt"]),
        "prompt_bytes": len(record["full_prompt"].encode("utf-8")),
        "input_bytes": len(json.dumps(record["inputs"], ensure_ascii=False).encode("utf-8")),
        "configuration": record["configuration"], "configuration_sha256": record["configuration_hash"],
        "candidate_count": len(candidate_rows), "candidate_order": [row["candidate_id"] for row in candidate_rows],
        "visual_pdf": pdf_scope,
    }


def match_old(root, frame, attempt, files):
    path, record, command_prefix = attempt
    candidate_rows = frame.source_manifest["candidates"]
    source = frame.source
    inputs = {
        "source_id": source.source_id, "firm": source.firm, "source_title": source.source,
        "native_source_path": str(frame.native_pdf),
        "candidates": [old_fields(i, c, frame.visual_unverified) for i, c in enumerate(frame.candidates)],
    }
    memory_path = files.pin(root / "live/work/task14" / source.source_id / "memory.md")
    conventions = record["template_variables"]["conventions"]
    require(record["prompt_file_hash"] == OLD_CHECKER_SHA256
            and sha_text(conventions) == CONVENTIONS_SHA256
            and record["template_variables"] == {
                "conventions": conventions, "memory": memory_path.read_text(encoding="utf-8"),
            } and inputs == record["inputs"]
            and set(record["input_file_hashes"]) == {str(frame.native_pdf)},
            "historical checker template, memory, source inputs or candidate order mismatch")
    response, _, _, error = llm._provider_output(SETTINGS["engine"], record["raw_stdout"])
    saved = files.read(memory_path.parent / "checker-verdicts.json")
    require(error is None and response == saved["raw_response"] == record["response_text"]
            and set(json.loads(record["raw_stdout"])["modelUsage"]) == {SETTINGS["model"]}
            and jsonable(llm.parse_verdicts(response)) == saved["verdicts"] == record["parsed_payload"]
            and saved["records"] == [str(path)], "historical checker verdict recording mismatch")
    old = verdict_index(saved["verdicts"], len(candidate_rows))
    for row in candidate_rows:
        row["old_verdict"] = old.get(row["checker_index"])
    frame.source_manifest["old_request"] = {
        **request_manifest(record, candidate_rows, command_prefix, None),
        "record_path": str(path), "record_sha256": files.hashes[str(path)],
        "rolling_memory_sha256": files.hashes[str(memory_path)],
        "native_pdf": {"pdf_path": str(frame.native_pdf), "read_scope": "file permission in historical work area",
                       "requested_pages": None, "opened_pages": None},
    }
    return conventions


def live_command(binary: Path, base, pdf_path: str) -> list[str]:
    # A fresh empty cwd provides no discoverable inputs. The only permission
    # outside it is the exact PDF when the production request needs to use Read.
    tools = ["--tools", ""]
    if pdf_path:
        # Claude's file permission patterns treat parentheses as literal.
        require(not any(char in pdf_path for char in "*?[]\\\n\r")
                and pdf_path.count("(") == pdf_path.count(")"), "unsupported PDF access rule path")
        tools = ["--tools", "Read", "--allowedTools", f"Read(/{pdf_path})"]
    settings = json.dumps({
        "disableAllHooks": True, "autoMemoryEnabled": False, "switchModelsOnFlag": False,
        "availableModels": [SETTINGS["model"]],
    }, separators=(",", ":"))
    return [
        str(binary), *base[1:-1], *tools, "--permission-mode", "dontAsk",
        "--setting-sources", "", "--settings", settings, "--disallowedTools", "mcp__*",
        "--safe-mode", "--disable-slash-commands", "--strict-mcp-config",
        "--mcp-config", '{"mcpServers":{}}', "--no-session-persistence", "--", base[-1],
    ]


def process_env():
    # Both the billing check and the CLI receive exactly this small environment.
    # CLI auth can use its normal account cache and host keychain.
    require(not os.environ.get("CLAUDE_CONFIG_DIR")
            and not any(marker in key for key in os.environ for marker in AUTH_OVERRIDE_MARKERS),
            "provider authentication override present")
    allow = ("HOME", "USER", "LOGNAME", "PATH", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE")
    return {key: os.environ[key] for key in allow if key in os.environ}


def check_request_size(command, env):
    prompt_bytes = len(command[-1].encode("utf-8"))
    argv_bytes = sum(len(os.fsencode(arg)) + 1 for arg in command)
    env_bytes = sum(len(os.fsencode(f"{key}={value}")) + 1 for key, value in env.items())
    single_arg_limit = os.sysconf("SC_PAGESIZE") * 32 - 1 if sys.platform.startswith("linux") else MAX_PROMPT_BYTES
    require("\x00" not in command[-1] and prompt_bytes <= min(MAX_PROMPT_BYTES, single_arg_limit)
            and argv_bytes + env_bytes + ARGV_HEADROOM <= os.sysconf("SC_ARG_MAX"),
            "checker request exceeds the frozen size limits")


def verify_new_input(frame: SourceFrame, record):
    inputs = record["inputs"]
    rows = frame.source_manifest["candidates"]
    require(len(inputs["candidates"]) == len(rows)
            and inputs["source_id"] == frame.source.source_id
            and inputs["firm"] == frame.source.firm
            and inputs["source_title"] == frame.source.source, "new checker source or candidate count mismatch")
    requested_pages = []
    for candidate, row, checked in zip(frame.candidates, rows, inputs["candidates"], strict=True):
        common = old_fields(row["checker_index"], candidate, frame.visual_unverified)
        del common["reasoning"]
        require({key: checked[key] for key in common} == common
                and checked["source_chunk_id"] == candidate.chunk_id
                and "reasoning" not in checked, "new checker candidate identity or order mismatch")
        pages = checked["source_pdf_pages"]
        require(set(pages).issubset(set(candidate.chunk_pages) & set(candidate.cited_pages)),
                "new checker PDF permission exceeds physical candidate scope")
        requested_pages.extend(pages)
        for passage in checked["source_passages"]:
            locator, excerpt = passage["locator"], passage["text"]
            if candidate.chunk_pages:
                page = int(locator.removeprefix("p. "))
                require(locator == f"p. {page}" and bool(excerpt)
                        and excerpt in frame.readable_pdf_pages.get(page, "")
                        and (passage["role"] != "primary"
                             or page in set(candidate.chunk_pages) & set(candidate.cited_pages)),
                        "PDF passage differs from the original physical page or primary scope")
            else:
                start, end = map(int, locator.removeprefix("char:").split("-"))
                require(locator == f"char:{start}-{end}" and 0 <= start < end <= len(frame.snapshot)
                        and excerpt == frame.snapshot[start:end]
                        and (passage["role"] != "primary"
                             or candidate.chunk_char_start <= start < end <= candidate.chunk_char_end),
                        "Markdown passage differs from frozen text or primary scope")
        row["new_input"] = checked
    unique_pages = list(dict.fromkeys(requested_pages))
    visual = jsonable(record.get("visual_pdf"))
    require((visual["requested_pages"] if visual else []) == unique_pages
            and inputs["native_source_path"] == (str(frame.native_pdf) if unique_pages else "")
            and (visual is None or (visual["pdf_path"] == str(frame.native_pdf)
                                    and visual["opened_pages"] is None)),
            "new checker request page attribution mismatch")
    return visual


def check_frame(frame, root, conventions, runner):
    return task17_source_grounded.check_candidates(
        frame.source, frame.candidates, conventions=conventions, **SETTINGS,
        runner=runner, context=RecordingContext("task17", root / "model-records", "checker"),
        native_source_path=frame.native_pdf, snapshot_text=frame.snapshot, snapshot_path=frame.snapshot_path,
        visual_unverified=frame.visual_unverified, pdf_page_texts=frame.readable_pdf_pages,
        checker_context=False,
    )


def capture_request(call_checker):
    called = []
    captured = []

    def fake_runner(command, prompt):
        called.append((command, prompt))
        return subprocess.CompletedProcess(command, 0, '{"verdicts":[]}', "")

    def capture(context, record):
        require(context.stage == "checker" and record["status"] == "success",
                "request planner did not produce one valid checker call")
        captured.append(record)
        return context.record_dir / "dry-run.json"

    # Keep synthetic program state in memory. The manifest is the only output
    # of freeze and contains no pretend responses or pretend provider attempts.
    with (
        patch.object(llm, "write_attempt", capture),
        patch.object(run, "atomic_json"),
        patch.object(task17_source_grounded, "atomic_json"),
    ):
        call_checker(fake_runner)
    require(len(called) == len(captured) == 1
            and called[0] == (captured[0]["command"], captured[0]["full_prompt"]),
            "request planner dispatched something other than one fake checker call")
    return captured[0]


def fake_request(frame, root, conventions):
    return capture_request(lambda runner: check_frame(frame, root, conventions, runner))


def call_old(root, original, record, runner):
    source_id = record["source_id"]
    return llm.call_parsed(
        root / OLD_TEMPLATE_NAME, record["inputs"], **SETTINGS, max_repair_attempts=MAX_REPAIRS,
        runner=runner, template_vars=record["template_variables"], parser=llm.parse_verdicts,
        context=RecordingContext("task17-old", original / "model-records", "checker").for_stage(
            "checker", source_id=source_id, chunk_id=None,
            upstream_lineage=(source_id,), input_files=tuple(map(Path, record["input_file_hashes"])),
        ),
    )


def historical_assets(historical_plan):
    paths = ("CURRENT_ASSET_HASHES.json", "src/marketsrecon/prompts/check_candidates.md",
             "src/marketsrecon/prompts/conventions.md")
    assets = [
        subprocess.run(
            ["git", "show", f"{HISTORICAL_ASSET_COMMIT}:{path}"], cwd=PROJECT / "product",
            capture_output=True, check=True, timeout=10,
        ).stdout for path in paths
    ]
    pins_sha256, prompt_sha256, conventions_file_sha256 = [
        hashlib.sha256(value).hexdigest() for value in assets
    ]
    require(pins_sha256 == historical_plan["asset_hash_manifest_sha256"]
            and prompt_sha256 == OLD_CHECKER_SHA256
            and sha_text(assets[2].decode("utf-8").strip()) == CONVENTIONS_SHA256,
            "historical policy asset provenance mismatch")
    return {
        "asset_commit": HISTORICAL_ASSET_COMMIT, "asset_manifest_sha256": pins_sha256,
        "checker_template_sha256": prompt_sha256, "conventions_file_sha256": conventions_file_sha256,
    }


def build_plan(root, historical_root=HISTORY):
    files = FrozenFiles()
    for name, expected in HISTORICAL_HASHES.items():
        files.pin(historical_root / name, expected)
    historical_plan = read_json(historical_root / "plan.json")
    old_assets = historical_assets(historical_plan)
    original_files = read_json(historical_root / "input-hashes.json")
    sources = ingest.load_sources(historical_root / "sources.csv")
    selected_files = [str(path) for source in sources for path in (source.local_path, source.pdf_path)]
    require(len(selected_files) == 12 and set(selected_files) == set(original_files), "original input set mismatch")
    for name, expected in original_files.items():
        files.pin(Path(name), expected)
    analyze, checker = saved_attempts(historical_root, files, historical_plan)
    require(list(checker) == [source.source_id for source in sources] and len(analyze) == 49,
            "historical source order or chunk coverage mismatch")
    binary_name = shutil.which("claude")
    require(binary_name is not None, "Claude CLI is unavailable")
    binary = files.pin(Path(binary_name))
    env = process_env()
    frames = []
    conventions = None
    counts = Counter(sources=len(sources), original_files=len(original_files))
    for source in sources:
        archived = historical_root / "live/work/task14" / source.source_id
        frame = historical_candidates(source, archived, analyze, files, original_files)
        frames.append(frame)
        conventions = match_old(historical_root, frame, checker[source.source_id], files)
        record = fake_request(frame, root, conventions)
        rows = frame.source_manifest["candidates"]
        visual = verify_new_input(frame, record)
        command = live_command(binary, record["command"], record["inputs"]["native_source_path"])
        check_request_size(command, env)
        frame.source_manifest["new_request"] = request_manifest(record, rows, command[:-1], visual)
        counts["chunks"] += frame.source_manifest["chunk_count"]
        counts["candidates"] += len(rows)
        counts["pdf_origin"] += sum(row["evidence_origin"] == "pdf" for row in rows)
        counts["visual_evidence"] += sum(row["uses_visual_evidence"] for row in rows)
        counts["text_unverifiable_visual"] += sum(row["text_unverifiable_visual"] for row in rows)
        counts["missing_old_verdicts"] += sum(row["old_verdict"] is None for row in rows)
    require(not analyze and dict(counts) == EXPECTED_COUNTS, "historical comparison coverage mismatch")
    code = provenance.file_hashes()
    implementation = provenance.implementation_hash(code)
    harness = files.pin(Path(__file__))
    files.pin(Path(task17_source_grounded.__file__))
    files.pin(task17_source_grounded.CHECK_PROMPT)
    plan = {
        "schema_version": 1, "private_root": str(root), "historical_root": str(historical_root),
        "historical_commit": historical_plan["product_commit"],
        "historical_assets": old_assets,
        "historical_implementation_sha256": historical_plan["product_implementation_sha256"],
        "harness_sha256": files.hashes[str(harness)],
        "new_implementation_sha256": implementation, "new_code_files": code,
        "pinned_files": files.hashes, "counts": dict(counts),
        "settings": SETTINGS, "billing": APPROVAL_BASIS,
        "caps": {"logical_requests": SOURCE_COUNT, "launches": SOURCE_COUNT * (MAX_REPAIRS + 1),
                 "repairs_per_request": MAX_REPAIRS,
                 "prompt_bytes": MAX_PROMPT_BYTES, "argv_headroom_bytes": ARGV_HEADROOM,
                 "attempt_timeout_seconds": ATTEMPT_TIMEOUT_SECONDS},
        "conventions": conventions, "conventions_sha256": CONVENTIONS_SHA256,
        "checker_context": False, "new_cli_binary": str(binary), "child_working_directory": str(root / "empty-cli-cwd"),
        "dry_run": {"fake_checker_calls": len(frames), "model_launches": 0},
        "sources": [frame.source_manifest for frame in frames],
    }
    verify_files(plan["pinned_files"])
    return plan, frames


def verify_files(files):
    require(all(digest(name) == expected for name, expected in files.items()), "frozen input hash mismatch")


def validate_root(path):
    root = path.resolve()
    require(root == Path(os.path.abspath(path)) and root.parent == PRIVATE / "task17",
            "use a fresh named output directory directly under private-controls/task17")
    return root


def freeze(root):
    plan, _ = build_plan(root)
    root.parent.mkdir(mode=0o700, exist_ok=True)
    root.mkdir(mode=0o700)
    atomic_json(root / "plan.json", plan)
    print(f"Frozen plan SHA-256 {digest(root / 'plan.json')}")
    print(json.dumps({"counts": plan["counts"], "caps": plan["caps"], "settings": plan["settings"],
                      "billing": plan["billing"], "dry_run": plan["dry_run"],
                      "request_bytes": [[row[arm]["prompt_bytes"] for row in plan["sources"]]
                                        for arm in ("old_request", "new_request")]}, sort_keys=True))


def load_plan(root, approved_sha256, name="plan.json"):
    plan_path = root / name
    require(plan_path.is_file() and not plan_path.is_symlink(), "frozen plan file missing or redirected")
    raw = plan_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == approved_sha256, "frozen plan digest mismatch")
    plan = json.loads(raw)
    require(plan["private_root"] == str(root), "frozen private destination mismatch")
    return plan


def verify_original(root, original_sha256):
    require(original_sha256 == ORIGINAL_PLAN_SHA256, "expected the exact original Task 17 frozen plan")
    original = load_plan(root, original_sha256)
    rebuilt, frames = build_plan(root)
    # The amendment changes the runner only. Every model input and production
    # input hash must still match the approved immutable original plan.
    harness_path = str(Path(__file__).resolve())
    require(rebuilt["pinned_files"].pop(harness_path) == rebuilt.pop("harness_sha256"),
            "amended harness hash differs from its file pin")
    expected = {**original, "pinned_files": dict(original["pinned_files"])}
    require(expected["pinned_files"].pop(harness_path) == expected.pop("harness_sha256"),
            "original harness hash differs from its file pin")
    require(rebuilt == expected, "amendment changed a frozen checker input, request or shared setting")
    return original, frames


def derive_amendment(root, original, original_sha256):
    template = root / OLD_TEMPLATE_NAME
    require(template.is_file() and not template.is_symlink() and digest(template) == OLD_CHECKER_SHA256,
            "archived checker template is missing or changed")
    binary = Path(original["new_cli_binary"])
    env = process_env()
    requests = []
    for i, source in enumerate(original["sources"]):
        old = source["old_request"]
        record = read_json(old["record_path"])
        dry = capture_request(lambda runner: call_old(root, root / "dry-run", record, runner))
        dry_manifest = request_manifest(dry, source["candidates"], old["command_prefix"], None)
        require(dry_manifest == {key: old[key] for key in dry_manifest},
                "rebuilt old checker request does not match its original manifest")
        require(dry["full_prompt"] == record["full_prompt"], "rebuilt old checker prompt bytes changed")
        command = live_command(binary, dry["command"], old["native_pdf"]["pdf_path"])
        check_request_size(command, env)
        by_arm = {
            "old": {**old, "command_prefix": command[:-1], "read_pdf": old["native_pdf"]["pdf_path"]},
            "new": {**source["new_request"], "read_pdf": (
                source["new_request"]["visual_pdf"] or {}).get("pdf_path", "")},
        }
        for arm in (("old", "new") if i % 2 == 0 else ("new", "old")):
            requests.append({"source_id": source["source_id"], "arm": arm, **by_arm[arm],
                             "child_working_directory": str(root / "empty-cli-cwd" / arm)})
    require(len(requests) == LOGICAL_REQUESTS, "amended logical request coverage mismatch")
    return {
        "schema_version": 1, "private_root": str(root), "original_plan_sha256": original_sha256,
        "conventions_sha256": original["conventions_sha256"], "settings": SETTINGS, "billing": APPROVAL_BASIS,
        "caps": {**original["caps"], "logical_requests": LOGICAL_REQUESTS, "launches": LAUNCH_CAP},
        "new_cli_binary": str(binary), "new_code_files": original["new_code_files"],
        "pinned_files": {
            **original["pinned_files"], str(Path(__file__).resolve()): digest(__file__), str(template): digest(template),
        },
        "requests": requests,
        "dry_run": {"fake_checker_calls": len(requests), "model_launches": 0},
    }


def freeze_amendment(root, original_sha256):
    original, _ = verify_original(root, original_sha256)
    amended_path = root / AMENDED_PLAN_NAME
    require(not amended_path.exists() and not (root / "live").exists(), "amended plan or live attempt already exists")
    source = original["sources"][0]["old_request"]
    template = read_json(source["record_path"])["prompt_template"]
    require(sha_text(template) == OLD_CHECKER_SHA256, "archived checker template changed")
    template_path = root / OLD_TEMPLATE_NAME
    if not template_path.exists():
        descriptor = os.open(template_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(template.encode("utf-8"))
    amended = derive_amendment(root, original, original_sha256)
    verify_files(amended["pinned_files"])
    atomic_json(amended_path, amended)
    print(f"Amended plan SHA-256 {digest(amended_path)}")
    print(f"Matched {len(amended['requests'])} old/new requests to the immutable original plan, zero model launches")


def authorization_scope(plan, amended_sha256):
    return {
        "plan_sha256": plan["original_plan_sha256"], "amended_plan_sha256": amended_sha256,
        "private_root": plan["private_root"],
        "conventions_sha256": plan["conventions_sha256"], "settings": plan["settings"],
        "caps": plan["caps"], "billing": plan["billing"],
    }


def record_authorization(root, original_sha256, amended_sha256, user_text, confirmation):
    plan = load_plan(root, amended_sha256, AMENDED_PLAN_NAME)
    require(plan["original_plan_sha256"] == original_sha256, "amended plan does not match the approved original")
    require(user_text.strip() and confirmation.strip(), "explicit user authorization and concurrency confirmation required")
    require(not (root / "live").exists(), "comparison has already started")
    approval = root / "user-authorization.json"
    record = {
        **authorization_scope(plan, amended_sha256), "user_authorization": user_text.strip(),
        "no_other_live_run_confirmation": confirmation.strip(), "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    descriptor = os.open(approval, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(record, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    print(f"User authorization SHA-256 {digest(approval)}")


def verify_authorization(root, plan, amended_sha256, approval_sha256):
    approval_path = root / "user-authorization.json"
    require(approval_path.is_file() and not approval_path.is_symlink(), "recorded user authorization is required")
    raw = approval_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == approval_sha256, "user authorization digest mismatch")
    approval = json.loads(raw)
    require(all(approval.get(key) == value for key, value in authorization_scope(plan, amended_sha256).items())
            and approval.get("user_authorization") and approval.get("no_other_live_run_confirmation"),
            "recorded approval differs from the approved live scope")


def check_concurrency(binary, *, approved_parents=()):
    # Inspect locally and keep process arguments (which can include private
    # prompts) out of status messages, errors and evidence files.
    fields = "pid=,uid=,etime=,command="
    if approved_parents:
        fields = "ppid=," + fields
    had_other_run = subprocess.run(
        ["/bin/ps", "-axww", "-o", fields], capture_output=True, text=True,
        check=True, timeout=10,
    )
    now = datetime.now(timezone.utc).timestamp()
    pattern = re.compile(r"^(?:\S*/)?(?:claude|codex)(?:\s|$)")
    idle_sdk_sessions = 0
    concurrent_headless = 0
    for line in had_other_run.stdout.splitlines():
        parent = None
        if approved_parents:
            parent, line = line.strip().split(maxsplit=1)
        pid, uid, age, command = line.strip().split(maxsplit=3)
        if (pattern.match(command) or command.startswith(f"{binary} ")) and re.search(
            r"(?:^|\s)(?:-p|--print|exec)(?:\s|$)", command
        ):
            if parent in approved_parents and uid == str(os.getuid()):
                concurrent_headless += 1
                continue
            require(uid == str(os.getuid()) and idle_interactive_sdk_session(pid, age, command, now),
                    "another headless model CLI process is in progress")
            idle_sdk_sessions += 1
    return {"idle_interactive_sdk_sessions": idle_sdk_sessions, "concurrent_headless_runs": concurrent_headless}


def idle_interactive_sdk_session(pid, age, command, now):
    # Claude Remote Control keeps a headless-looking worker alive after a turn.
    session = re.search(r"(?:^|\s)--session-id cse_([A-Za-z0-9]{24})(?:\s|$)", command)
    endpoint = re.search(r"(?:^|\s)--sdk-url ([^\s]+)(?:\s|$)", command)
    if (not pid.isdigit() or any(str(root) in command for root in (PRIVATE, POC))
            or session is None or endpoint is None
            or not all(flag in command for flag in (
                " --input-format stream-json ", " --output-format stream-json ",
            ))):
        return False
    try:
        url = urlsplit(endpoint.group(1))
        alias = session.group(1)
        if url.netloc != "api.anthropic.com" or url.scheme != "https" or f"cse_{alias}" not in url.path.split("/"):
            return False
        registry_path = Path.home() / ".claude/sessions" / f"{pid}.json"
        if registry_path.is_symlink() or registry_path.stat().st_uid != os.getuid():
            return False
        status = read_json(registry_path)
        days, _, clock = age.rpartition("-")
        elapsed = int(days or 0) * 86400 + sum(
            int(part) * 60 ** i for i, part in enumerate(reversed(clock.split(":")))
        )
        same_process = abs(now - elapsed - status["startedAt"] / 1000) <= 5
    except (OSError, ValueError, KeyError, TypeError):
        return False
    # The SDK transport and registry bridge ID use different prefixes.
    return (same_process and status.get("pid") == int(pid) and status.get("bridgeSessionId") == f"session_{alias}"
            and status.get("kind") == "interactive" and status.get("entrypoint") == "sdk-cli"
            and status.get("status") == "idle")


def billing_account(env):
    config_dir = Path(env["HOME"])
    account = read_json(config_dir / ".claude.json").get("oauthAccount", {})
    require(account.get("hasExtraUsageEnabled") is False
            and account.get("organizationType") == "claude_max"
            and account.get("billingType") == "stripe_subscription",
            "Claude account does not verify personal Max subscription with extra usage disabled")
    # Avoid publishing identity fields or the cache hash. Compare the account
    # snapshot again before dispatch under the same process environment.
    return content_hash({key: account.get(key) for key in (
        "accountUuid", "organizationUuid", "organizationType", "billingType", "hasExtraUsageEnabled",
    )})


def check_managed_settings(env):
    home = Path(env["HOME"])
    managed = [
        Path("/Library/Application Support/ClaudeCode"),
        Path("/Library/Managed Preferences/com.anthropic.claudecode.plist"),
        Path("/Library/Preferences/com.anthropic.claudecode.plist"),
        Path("/Library/Managed Preferences") / home.name / "com.anthropic.claudecode.plist",
        home / "Library/Preferences/com.anthropic.claudecode.plist",
        home / "Library/Managed Preferences/com.anthropic.claudecode.plist",
        Path("/etc/claude-code"),
    ]
    require(not any(path.exists() for path in managed)
            and not any(path for path in (home / ".claude").glob("*")
                        if "managed" in path.name.lower() or "policy" in path.name.lower()),
            "local Claude managed policy needs independent billing and tool-scope review")


def billing_preflight(root, plan, amended_sha256, approval_sha256, env):
    binary = Path(plan["new_cli_binary"])
    concurrency = check_concurrency(binary)
    check_managed_settings(env)
    require(digest(binary) == plan["pinned_files"][str(binary)], "Claude CLI changed since freeze")
    account_hash = billing_account(env)
    with TemporaryDirectory(prefix=".auth-cwd-", dir=root) as auth_cwd:
        result = subprocess.run(
            [str(binary), "auth", "status", "--json"], env=env, cwd=auth_cwd,
            capture_output=True, text=True, check=True, timeout=20,
        )
    auth = json.loads(result.stdout)
    require(auth.get("loggedIn") is True and auth.get("authMethod") == "claude.ai"
            and auth.get("apiProvider") == "firstParty" and account_hash == billing_account(env),
            "Claude first-party subscription authentication could not be verified")
    path = root / "billing-preflight.json"
    atomic_json(path, {
        "checked_at": datetime.now(timezone.utc).isoformat(), **APPROVAL_BASIS,
        "subscription_only_verified": True, "auth_method": "claude.ai", "api_provider": "firstParty",
        "extra_usage_enabled": False, "subscription": "personal Max",
        "plan_sha256": plan["original_plan_sha256"], "amended_plan_sha256": amended_sha256,
        "authorization_sha256": approval_sha256, "concurrency": concurrency,
    })
    return digest(path), account_hash


def repaired_initial_prompt(prompt):
    template, marker, payload = prompt.rpartition(REPAIR_MARKER)
    if not marker:
        return prompt, False
    repair = json.loads(payload)
    require(set(repair) == {"original_inputs", "validation_error", "previous_response"}
            and isinstance(repair["validation_error"], str) and isinstance(repair["previous_response"], str),
            "unrecognized checker repair request")
    return llm._compose_prompt(template, repair["original_inputs"]), True


class LiveRunner:
    def __init__(self, root, plan, amended_sha256, approval_sha256, billing_digest, account_hash, env, launch=subprocess.Popen):
        self.root = root
        self.plan = plan
        self.amended_sha256 = amended_sha256
        self.approval_sha256 = approval_sha256
        self.billing_digest = billing_digest
        self.account_hash = account_hash
        self.env = env
        self.launch = launch
        self.entries = []
        self.position = -1
        self.attempts = 0
        self.journal = root / "live/runner-journal.json"
        atomic_json(self.journal, self.entries)

    def start_request(self, source_id, arm):
        self.position += 1
        require(self.position < LOGICAL_REQUESTS, "checker request count exceeds the amended plan")
        expected = self.plan["requests"][self.position]
        require((source_id, arm) == (expected["source_id"], expected["arm"]),
                "checker source or arm order differs from the amended plan")
        self.attempts = 0

    def run_recorded(self, command, prompt, input_file_hashes):
        require(0 <= self.position < LOGICAL_REQUESTS
                and len(self.entries) < LAUNCH_CAP and self.attempts <= MAX_REPAIRS,
                "approved checker dispatch cap reached")
        expected = self.plan["requests"][self.position]
        initial, repair = repaired_initial_prompt(prompt)
        require(sha_text(initial) == expected["full_prompt_sha256"] and repair == (self.attempts > 0)
                and command == command_for(prompt) and input_file_hashes == expected["input_file_hashes"],
                "outbound checker request differs from frozen manifest")
        safe = live_command(Path(self.plan["new_cli_binary"]), command, expected["read_pdf"])
        require(safe[:-1] == expected["command_prefix"], "outbound CLI settings differ from frozen manifest")
        check_request_size(safe, self.env)
        verify_files(self.plan["pinned_files"])
        require(provenance.file_hashes() == self.plan["new_code_files"], "checker implementation changed")
        load_plan(self.root, self.plan["original_plan_sha256"])
        require(load_plan(self.root, self.amended_sha256, AMENDED_PLAN_NAME) == self.plan, "amended plan changed")
        verify_authorization(self.root, self.plan, self.amended_sha256, self.approval_sha256)
        cwd = self.root / "empty-cli-cwd" / expected["arm"]
        require(str(cwd) == expected["child_working_directory"], "CLI working directory differs from amended plan")
        require(cwd.is_dir() and cwd.resolve() == cwd and not any(cwd.iterdir()), "private CLI working directory changed")
        preflight = self.root / "billing-preflight.json"
        require(not preflight.is_symlink() and digest(preflight) == self.billing_digest
                and process_env() == self.env and billing_account(self.env) == self.account_hash,
                "billing configuration changed since preflight")
        check_managed_settings(self.env)
        check_concurrency(Path(self.plan["new_cli_binary"]))

        self.attempts += 1
        entry = {
            "sequence": len(self.entries) + 1, "source_id": expected["source_id"], "arm": expected["arm"],
            "attempt": self.attempts, "prompt_sha256": sha_text(prompt), "prompt_bytes": len(prompt.encode("utf-8")),
            "status": "reserved", "repair": repair, "pid": None, "returncode": None,
        }
        self.entries.append(entry)
        atomic_json(self.journal, self.entries)
        print(f"Checker launch {entry['sequence']}/{LAUNCH_CAP}, {expected['arm']} arm, "
              f"request {self.position + 1}/{LOGICAL_REQUESTS}, attempt {self.attempts}", flush=True)
        process = None
        try:
            process = self.launch(
                safe, cwd=cwd, env=self.env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
            )
            entry.update(status="started", pid=process.pid)
            atomic_json(self.journal, self.entries)
            stdout, stderr = process.communicate(timeout=ATTEMPT_TIMEOUT_SECONDS)
            entry.update(status="finished", returncode=process.returncode)
            atomic_json(self.journal, self.entries)
            try:
                output = json.loads(stdout)
            except json.JSONDecodeError:
                output = None
            expected_envelope = (
                isinstance(output, dict) and output.get("type") == "result"
                and (output.get("is_error") is True
                     or (output.get("is_error") is False and isinstance(output.get("modelUsage"), dict)
                         and set(output["modelUsage"]) == {SETTINGS["model"]}))
            )
            if process.returncode == 0 and not expected_envelope:
                error = RecordingError("provider did not attest the exact approved checker model")
                error.stdout = stdout
                error.stderr = stderr
                error.returncode = process.returncode
                raise error
            if expected_envelope and output.get("permission_denials"):
                error = RecordingError("checker encountered a provider tool permission denial")
                error.stdout = stdout
                error.stderr = stderr
                error.returncode = process.returncode
                raise error
            return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
        except BaseException as exc:
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate(timeout=10)
            entry.update(status="rejected" if entry["status"] == "finished" else "interrupted",
                         error=type(exc).__name__)
            atomic_json(self.journal, self.entries)
            raise


def verify_amendment(root, original_sha256, amended_sha256):
    amended = load_plan(root, amended_sha256, AMENDED_PLAN_NAME)
    original, frames = verify_original(root, original_sha256)
    require(amended == derive_amendment(root, original, original_sha256), "amended request manifests drifted")
    verify_files(amended["pinned_files"])
    return original, amended, frames


def run_comparison(root, original_sha256, amended_sha256, approval_sha256):
    amended = load_plan(root, amended_sha256, AMENDED_PLAN_NAME)
    require(amended["original_plan_sha256"] == original_sha256, "wrong original plan digest for this amendment")
    verify_authorization(root, amended, amended_sha256, approval_sha256)
    require(not (root / "live").exists(), "comparison has already started")
    original, amended, frames = verify_amendment(root, original_sha256, amended_sha256)
    env = process_env()
    lock_path = root.parent / ".checker-dispatch.lock"
    with lock_path.open("a", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RecordingError("another Task 17 dispatch process owns the private control lock") from exc
        live = root / "live"
        require(not live.exists(), "comparison has already started")
        billing_digest, account_hash = billing_preflight(root, amended, amended_sha256, approval_sha256, env)
        live.mkdir(mode=0o700)
        (root / "empty-cli-cwd").mkdir(mode=0o700)
        for arm in ("old", "new"):
            (root / "empty-cli-cwd" / arm).mkdir(mode=0o700)
        runner = LiveRunner(root, amended, amended_sha256, approval_sha256, billing_digest, account_hash, env)
        compare_sources(root, live, original, amended, frames, amended_sha256, runner)


def get_verdicts(root, live, original, frame, request, runner):
    if request["arm"] == "old":
        record = read_json(request["record_path"])
        require(digest(request["record_path"]) == request["record_sha256"], "archived checker request changed")
        return jsonable(call_old(root, live, record, runner).payload)
    _, failure = check_frame(frame, live, original["conventions"], runner)
    if failure is not None:
        index = read_json(live / "model-records/index.json")["attempts"]
        source_attempts = [row for row in index if row["source_id"] == frame.source.source_id]
        if len(source_attempts) == MAX_REPAIRS + 1 and all(row["status"] == "parse_error" for row in source_attempts):
            raise llm.LLMParseError("checker exhausted its approved JSON repairs")
    require(failure is None, "checker call failed; inspection of private recorded attempts is required")
    return read_json(live / frame.source.source_id / "checker-verdicts.json")["verdicts"]


def compare_sources(root, live, original, amended, frames, amended_sha256, runner):
    by_source = {frame.source.source_id: frame for frame in frames}
    outcomes = {
        row["candidate_id"]: {"new_verdict": None, "old_today_verdict": None,
                              "status": "not_run", "old_today_status": "not_run"}
        for frame in frames for row in frame.source_manifest["candidates"]
    }
    comparison = {
        "schema_version": 2, "plan_sha256": amended["original_plan_sha256"],
        "amended_plan_sha256": amended_sha256, "outcomes": outcomes,
        "status": "in_progress", "launches": 0, "logical_requests_completed": {"old": 0, "new": 0},
        "requests": [],
    }
    result_path = root / "comparison.json"
    atomic_json(result_path, comparison)
    try:
        for request in amended["requests"]:
            source_id, arm = request["source_id"], request["arm"]
            frame = by_source[source_id]
            runner.start_request(source_id, arm)
            rows = frame.source_manifest["candidates"]
            status_key, verdict_key = ("old_today_status", "old_today_verdict") if arm == "old" else ("status", "new_verdict")
            request_status = {"source_id": source_id, "arm": arm, "status": "started"}
            comparison["requests"].append(request_status)
            try:
                payload = get_verdicts(root, live / arm, original, frame, request, runner)
            except llm.LLMParseError:
                request_status["status"] = "parse_exhausted"
                for row in rows:
                    outcomes[row["candidate_id"]][status_key] = "checker_failed"
                atomic_json(result_path, comparison)
                continue
            except (OSError, RuntimeError, subprocess.SubprocessError):
                request_status["status"] = "stopped"
                for row in rows:
                    outcomes[row["candidate_id"]][status_key] = "checker_failed"
                raise
            try:
                verdicts = verdict_index(payload, len(rows))
            except (ValueError, RecordingError):
                request_status["status"] = "invalid_verdict_indexes"
                for row in rows:
                    outcomes[row["candidate_id"]][status_key] = "invalid_verdicts"
                atomic_json(result_path, comparison)
                continue
            for row in rows:
                verdict = verdicts.get(row["checker_index"])
                outcome = outcomes[row["candidate_id"]]
                outcome[verdict_key] = verdict
                outcome[status_key] = "judged" if verdict is not None else "missing"
            comparison["logical_requests_completed"][arm] += 1
            request_status["status"] = "parsed"
            atomic_json(result_path, comparison)
        comparison["status"] = "complete"
    except BaseException:
        comparison["status"] = "stopped"
        raise
    finally:
        comparison["launches"] = len(runner.entries)
        comparison["processes_started"] = sum(entry["pid"] is not None for entry in runner.entries)
        comparison["usage"] = {arm: recorded_usage(live / arm) for arm in ("old", "new")}
        atomic_json(result_path, comparison)


def recorded_usage(live):
    attempts = [read_json(path) for path in sorted((live / "model-records").glob("attempt-*.json"))]
    token_counts = Counter()
    reported = 0
    costs = []
    for attempt in attempts:
        if attempt["usage"] is not None:
            reported += 1
            token_counts.update(attempt["usage"])
        if attempt["provider_reported_cost_usd"] is not None:
            costs.append(attempt["provider_reported_cost_usd"])
    return {
        "recorded_attempts": len(attempts), "attempts_with_reported_tokens": reported,
        "reported_token_totals": dict(token_counts) if reported else None,
        "attempts_with_provider_reported_cost": len(costs),
        "provider_reported_cost_sum_usd": sum(costs) if costs else None,
        "actual_expenditure_usd": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "freeze-amendment", "verify-amendment", "record-approval", "run"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--plan-sha256")
    parser.add_argument("--amended-plan-sha256")
    parser.add_argument("--approval-sha256")
    parser.add_argument("--authorization-file", type=Path)
    parser.add_argument("--no-other-live-run-confirmation")
    args = parser.parse_args()
    try:
        root = validate_root(args.root)
        with patch.object(llm, "_default_runner", forbidden_runner):
            if args.mode == "freeze":
                freeze(root)
            elif args.mode == "freeze-amendment":
                require(args.plan_sha256, "exact original plan digest is required")
                freeze_amendment(root, args.plan_sha256)
            elif args.mode == "verify-amendment":
                require(args.plan_sha256 and args.amended_plan_sha256, "both exact plan digests are required")
                verify_amendment(root, args.plan_sha256, args.amended_plan_sha256)
                print("Verified both exact prompt manifests and all frozen inputs, zero model launches")
            elif args.mode == "record-approval":
                require(args.authorization_file is not None and args.plan_sha256 and args.amended_plan_sha256
                        and args.no_other_live_run_confirmation, "exact plan and explicit recorded authorization required")
                record_authorization(root, args.plan_sha256, args.amended_plan_sha256,
                                     args.authorization_file.read_text(encoding="utf-8"),
                                     args.no_other_live_run_confirmation)
            else:
                require(args.plan_sha256 and args.amended_plan_sha256 and args.approval_sha256,
                        "exact original plan, amended plan and authorization digests required")
                run_comparison(root, args.plan_sha256, args.amended_plan_sha256, args.approval_sha256)
    except (ValueError, OSError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        # Provider or source errors can contain excerpts. Live attempts and
        # runtime details remain in the private artifacts.
        error = str(exc) if isinstance(exc, RecordingError) else type(exc).__name__
        parser.exit(1, f"Comparison stopped ({error}).\n")


if __name__ == "__main__":
    main()
