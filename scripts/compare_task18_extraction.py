"""Offline planning and approval-gated execution for the Task 18 extraction comparison."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import datetime, timezone
import fcntl
from functools import partial
from importlib.metadata import version
import json
from math import ceil
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pypdfium2

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src"), str(REPO)]

from marketsrecon import ingest, llm, provenance, reconcile, run, sharedevidence
from marketsrecon.pagecheck import cited_pages
from marketsrecon.recording import RecordingContext, RecordingError, atomic_json
from marketsrecon.taxonomy import load_taxonomy
from scripts import compare_task17_checkers as checker_control
from scripts.recorded_control import digest, read_json

ARMS = ("fixed_width", "paragraph")
BASELINE = "f124670ea7e00d7444ff5ba14ae86d098119a619"
PLAN_FILE = "comparison-plan.json"
AUTH_FILE = "user-authorization.json"
BRIEF = REPO / "tasks/18-paragraph-text-chunking.md"
REPAIRS = 2
PROMPT_BYTES = 180_000
MEMORY_BYTES = 48_000
REPAIR_TEST_BYTES = 32_000
TEXT_TURNS = 1
PDF_TURNS = 12
TIMEOUT = 600
PROFILE_MAX_AGE_S = 24 * 60 * 60
TRANSPORT_ENV = {
    "CLAUDE_CODE_MAX_RETRIES": "0",
    "CLAUDE_CODE_NONSTREAMING_TIMEOUT_RETRIES": "0",
    "CLAUDE_CODE_DISABLE_NONSTREAMING_FALLBACK": "1",
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
}
BILLING = checker_control.APPROVAL_BASIS
OPUS = "claude-opus-5-5"
HAIKU = "claude-haiku-5-5"
STAGES = {
    "analyze": (OPUS, "high", run.ANALYZE_PROMPT),
    "checker": (OPUS, "high", run.CHECK_PROMPT),
    "arbiter": (HAIKU, "high", run.ARBITER_PROMPT),
    "visual_verifier": (HAIKU, "high", run.QUOTE_VISUAL_PROMPT),
    "shared_evidence": (OPUS, "medium", sharedevidence.SELECT_EVIDENCE_PROMPT),
    "reconcile_scope": (OPUS, "medium", reconcile.RECONCILE_SCOPE_PROMPT),
    "reconcile_nearleaf": (OPUS, "medium", reconcile.RECONCILE_NEARLEAF_PROMPT),
}
# Observed requests in the previous six-source controls peaked at four
# arbitration, one shared-evidence and two near-leaf calls. Exact scope
# uses at most one production call. The allocations below are stop limits.
CONDITIONAL_LIMITS = {
    "arbiter": 8, "visual_verifier": 12, "shared_evidence": 4,
    "reconcile_scope": 1, "reconcile_nearleaf": 6,
}
CALL_PARSED = llm.call_parsed
CHUNK_CONTENT = run._chunk_content


class ComparisonError(RecordingError):
    """A stop message that can be reported without displaying private inputs."""


def require(condition, message):
    if not condition:
        raise ComparisonError(message)


def private_root(path):
    root = Path(path).expanduser().absolute()
    require(root.resolve() == root and root.is_dir(), "an existing canonical private destination is required")
    require("poc" not in root.parts and all(not (directory / ".git").exists() for directory in (root, *root.parents)),
            "comparison destination must be outside Git and the POC")
    permissions = root.stat()
    require(permissions.st_uid == os.getuid() and stat.S_IMODE(permissions.st_mode) == 0o700,
            "comparison destination must be owned by the operator with mode 0700")
    return root


def frozen_sources(root):
    paths = (root / "sources.csv", root / "case-bundle.json")
    require(all(path.is_file() and not path.is_symlink() for path in paths), "missing source list or case bundle")
    sources = ingest.load_sources(paths[0])
    bundle = read_json(paths[1])
    cases, rows = bundle["cases"], bundle["sources"]
    require(bundle["schema_version"] == 1 and bundle["baseline_git_commit"] == BASELINE
            and sources and cases and [source.source_id for source in sources] == [row["source_id"] for row in rows],
            "case bundle source order, baseline or schema mismatch")
    files = {str(path): digest(path) for path in paths}
    for source, row in zip(sources, rows, strict=True):
        require(source.source_type == "md" and source.local_path and source.pdf_path,
                "each frozen source must be a local Markdown and paired PDF")
        for name, supplied in (("markdown", source.local_path), ("pdf", source.pdf_path)):
            path = supplied.resolve(strict=True)
            require(path.is_file() and not path.is_relative_to(REPO) and not path.is_relative_to(root)
                    and str(path) == row[name]["path"] and digest(path) == row[name]["sha256"],
                    "source path or digest differs from the case bundle")
            files[str(path)] = row[name]["sha256"]
    ids = {source.source_id for source in sources}
    require(len(ids) == len(sources) and len({case["case_id"] for case in cases}) == len(cases)
            and all(case["source_id"] in ids for case in cases), "case IDs or source references are invalid")
    return sources, files, dict(Counter(case["category"] for case in cases))


def snapshots(sources, work_dir, arm):
    result = {}
    for source in sources:
        frame = ingest.create_snapshot(source, work_dir, legacy_fixed_width=arm == ARMS[0])
        if arm == ARMS[0]:
            # The flag selects current-range evidence downstream. Rendering
            # masks it only for old, unmarked analyze text.
            frame = replace(frame, chunks=tuple(
                replace(chunk, paragraph_chunk=True) if chunk.kind == "text_chars" else chunk
                for chunk in frame.chunks
            ))
            atomic_json(Path(work_dir) / source.source_id / "chunks.json",
                        [ingest._chunk_to_dict(chunk) for chunk in frame.chunks])
        result[source.source_id] = frame
    return result


def render_chunk(frame, chunk, arm):
    if arm == ARMS[0] and chunk.kind == "text_chars":
        chunk = replace(chunk, paragraph_chunk=False)
    return CHUNK_CONTENT(frame, chunk)


def provider_command(binary, command, pdf, model):
    command = checker_control.live_command(binary, command, str(pdf or ""))
    index = command.index("--settings") + 1
    settings = json.loads(command[index])
    settings["availableModels"] = [model]
    command[index] = json.dumps(settings, separators=(",", ":"))
    turns = PDF_TURNS if pdf else TEXT_TURNS
    return [*command[:-2], "--max-turns", str(turns), *command[-2:]]


def transport_path(root, arm, stage, logical):
    return root / "live" / arm / "pdf-transport" / f"{stage}-{logical:03d}.pdf"


def prompt_with_scoped_pdf(prompt, original, scoped):
    old, new = str(original), str(scoped)
    encoded_old, encoded_new = (json.dumps(value, ensure_ascii=False)[1:-1] for value in (old, new))
    require(old in prompt or encoded_old in prompt, "PDF permission does not match the request body")
    projected = prompt.replace(old, new)
    if encoded_old != old:
        projected = projected.replace(encoded_old, encoded_new)
    return projected


def visible_page(page):
    """Measure the PDFium rendering and text extracted from one permitted page."""
    import hashlib

    surface = page.render(scale=1)
    pixels = surface.to_pil().tobytes()
    surface.close()
    with closing(page.get_textpage()) as text:
        return page.get_size(), hashlib.sha256(pixels).hexdigest(), checker_control.sha_text(text.get_text_range())


def scoped_pdf(original, destination, pages):
    """Retain original physical page numbers while blanking every other page."""
    with pypdfium2.PdfDocument(original) as source, pypdfium2.PdfDocument.new() as projected:
        require(pages and all(1 <= number <= len(source) for number in pages), "PDF projection page out of scope")
        require(not destination.exists(), "private PDF transport already exists")
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        for index in range(len(source)):
            if index + 1 in pages:
                projected.import_pages(source, [index])
            else:
                with closing(source[index]) as page:
                    placeholder = projected.new_page(*page.get_size())
                    placeholder.close()
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as output:
            projected.save(output)
        with pypdfium2.PdfDocument(destination) as verified:
            require(len(verified) == len(source), "PDF projection lost physical page numbering")
            for index in range(len(verified)):
                with closing(verified[index]) as delivered:
                    if index + 1 in pages:
                        with closing(source[index]) as original_page:
                            require(visible_page(delivered) == visible_page(original_page),
                                    "PDF projection changed the rendered text or image of an approved page")
                    else:
                        with closing(delivered.get_textpage()) as text:
                            require(text.count_chars() == 0 and not list(delivered.get_objects()),
                                    "PDF projection exposed content on a page outside the approved scope")
    return digest(destination)


def base_command(prompt, model, effort):
    return llm.ENGINE_CONFIGS["claude"].command(prompt, model=model, effort=effort)


def request_size(command, env):
    checker_control.check_request_size(command, env)
    require(len(command[-1].encode()) <= PROMPT_BYTES, "comparison prompt exceeds the frozen byte limit")


def prompt_sizes(binary, stage, body, inputs, pdf=None):
    model, effort, _ = STAGES[stage]
    prompts = (
        llm._compose_prompt(body, inputs),
        llm._repair_prompt(body, inputs, "x" * REPAIR_TEST_BYTES, "invalid JSON"),
    )
    for prompt in prompts:
        request_size(provider_command(binary, base_command(prompt, model, effort), pdf, model), TRANSPORT_ENV)
    return [len(prompt.encode()) for prompt in prompts]


def text_metrics(chunk):
    headings = sum(end - start for start, end in chunk.heading_spans)
    carried = chunk.carry_span[1] - chunk.carry_span[0] if chunk.carry_span else 0
    return {
        "current_chars": chunk.char_end - chunk.char_start, "heading_chars": headings,
        "previous_paragraph_chars": carried, "total_context_chars": headings + carried,
    }


def analyze_inputs(frame, chunk, arm, common, memory):
    return {"source_id": frame.source.source_id, "chunk_id": chunk.chunk_id}, {
        **common, "memory": memory, "chunk_content": render_chunk(frame, chunk, arm),
    }


def describe_arm(frames, root, arm, binary, pdf_probes=None):
    common = {"taxonomy": load_taxonomy().grouped_block(), "brain_examples": run._brain_text(),
              "conventions": run._conventions_text()}
    template = STAGES["analyze"][2].read_text(encoding="utf-8")
    descriptions = []
    analyze_number = 0
    for source_id, frame in frames.items():
        pdf = root / "live" / arm / "work" / arm / source_id / frame.pdf_native_path.name
        memory = run._memory_header(frame.source)
        require(len(memory.encode()) <= MEMORY_BYTES, "source metadata exceeds rolling memory limit")
        chunks = []
        for chunk in frame.chunks:
            analyze_number += 1
            visual = run._reads_pdf_pages(frame, chunk)
            assembled = replace(chunk, source_path=pdf) if visual else chunk
            inputs, variables = analyze_inputs(frame, assembled, arm, common, memory)
            body = llm._fill_template(template, variables)
            full_memory = memory + "x" * (MEMORY_BYTES - len(memory.encode()))
            stressed = llm._fill_template(template, {**variables, "memory": full_memory})
            scoped = None
            if visual:
                scoped = transport_path(root, arm, "analyze", analyze_number)
                body = prompt_with_scoped_pdf(body, pdf, scoped)
                stressed = prompt_with_scoped_pdf(stressed, pdf, scoped)
                if pdf_probes is not None:
                    scoped_pdf(frame.pdf_native_path, pdf_probes / scoped.name, set(chunk.pages))
            initial, repair = prompt_sizes(binary, "analyze", stressed, inputs, scoped)
            chunks.append({
                "chunk_id": chunk.chunk_id, "locator": chunk.locator, "kind": chunk.kind,
                "physical_pages": list(chunk.pages) if visual else [],
                "input_sha256": digest(chunk.source_path),
                "chunk_content_sha256": checker_control.sha_text(variables["chunk_content"]),
                "base_initial_prompt_bytes": len(llm._compose_prompt(body, inputs).encode()),
                "full_ledger_initial_prompt_bytes": initial, "full_ledger_repair_stress_prompt_bytes": repair,
                **({} if visual else {
                    "current_range": [chunk.char_start, chunk.char_end],
                    "heading_ranges": [list(span) for span in chunk.heading_spans],
                    "carry_range": list(chunk.carry_span) if chunk.carry_span is not None else None,
                    **text_metrics(chunk),
                }),
            })
        descriptions.append({
            "source_id": source_id, "date": frame.source.date,
            "text_snapshot_sha256": digest(frame.snapshot_text_path),
            "pdf_snapshot_sha256": digest(frame.pdf_snapshot_text_path),
            "pdf_sha256": digest(frame.pdf_native_path), "pdf_work_path": str(pdf),
            "physical_page_count": frame.pdf_page_count, "selected_physical_pages": list(frame.flagged_pages),
            "scrambled_physical_pages": list(frame.pdf_scrambled_pages), "ocr_physical_pages": list(frame.pdf_ocr_pages),
            "chunks": chunks,
        })
    return descriptions


def verify_pair(arms):
    for fixed, paragraph in zip(arms[ARMS[0]], arms[ARMS[1]], strict=True):
        ignored = {"pdf_work_path", "chunks"}
        require({k: v for k, v in fixed.items() if k not in ignored}
                == {k: v for k, v in paragraph.items() if k not in ignored},
                "input snapshot or physical PDF selection differs between arms")
        pdf_chunks = [
            [(chunk["chunk_id"], chunk["physical_pages"], chunk["input_sha256"])
             for chunk in arm["chunks"] if chunk["physical_pages"]]
            for arm in (fixed, paragraph)
        ]
        require(pdf_chunks[0] == pdf_chunks[1], "visual chunk order or coverage differs between arms")


def verify_case_layout(root, arms):
    text_fields = ("chunk_id", "locator", "kind", "current_range", "heading_ranges", "carry_range")
    pdf_fields = ("chunk_id", "locator", "kind", "physical_pages")
    rows = read_json(root / "case-bundle.json")["sources"]
    for arm, frames in arms.items():
        for frame, row in zip(frames, rows, strict=True):
            text = [{name: chunk[name] for name in text_fields} for chunk in frame["chunks"] if not chunk["physical_pages"]]
            visual = [{name: chunk[name] for name in pdf_fields} for chunk in frame["chunks"] if chunk["physical_pages"]]
            require(text == row[f"{arm}_text_chunks"] and visual == row["paired_pdf_chunks"]
                    and frame["selected_physical_pages"] == row["selected_pdf_pages"]
                    and frame["physical_page_count"] == row["pdf_page_count"],
                    "case bundle coordinates or selected PDF pages differ from the rebuilt layout")


def archived_checker_sizes(root, arms, binary, pins):
    """Use fixed historical candidate arrays only to measure request size."""
    bundle = read_json(root / "case-bundle.json")
    template = STAGES["checker"][2].read_text(encoding="utf-8")
    convention = run._conventions_text()
    result = {arm: [] for arm in ARMS}
    for position, source in enumerate(bundle["sources"]):
        reference = source["archived_reference"]["task14_chunks"]
        chunks_path = Path(reference["path"])
        require(digest(chunks_path) == reference["sha256"], "archive chunk-map pin changed")
        records = chunks_path.parents[3] / "model-records"
        index = records / "index.json"
        pins.update({str(chunks_path): reference["sha256"], str(index): digest(index)})
        checker_rows = [
            row for row in read_json(index)["attempts"]
            if row["stage"] == "checker" and row["source_id"] == source["source_id"] and row["status"] == "success"
        ]
        require(len(checker_rows) == 1, "expected one archived checker request for a selected source")
        attempt = records / checker_rows[0]["file"]
        pins[str(attempt)] = digest(attempt)
        record = read_json(attempt)
        require(record.get("visual_pdf") is None, "unexpected archive checker PDF permission")
        memory = record["template_variables"]["memory"]
        require(len(memory.encode()) <= MEMORY_BYTES, "archived source ledger exceeds the frozen byte limit")
        padded = memory + "x" * (MEMORY_BYTES - len(memory.encode()))
        for arm in ARMS:
            frame = arms[arm][position]
            inputs = {**record["inputs"], "native_source_path": frame["pdf_work_path"]}
            current = llm._fill_template(template, {"conventions": convention, "memory": memory})
            stressed = llm._fill_template(template, {"conventions": convention, "memory": padded})
            initial, repair = prompt_sizes(binary, "checker", stressed, inputs)
            result[arm].append({
                "source_id": source["source_id"], "archived_candidate_count": len(inputs["candidates"]),
                "with_archived_ledger_bytes": len(llm._compose_prompt(current, inputs).encode()),
                "full_ledger_initial_prompt_bytes": initial, "full_ledger_repair_stress_prompt_bytes": repair,
            })
    return result


@contextmanager
def offline_subprocesses():
    """The dry run may use Git and local PDF/OCR tools only."""
    popen = subprocess.Popen
    calls = Counter()

    def guarded(command, *args, **kwargs):
        require(isinstance(command, (list, tuple)) and not kwargs.get("shell"),
                "offline plan rejected an unrecognized subprocess")
        name = Path(command[0]).name
        require(name in {"git", "pdftoppm", "tesseract"}, "offline plan blocked a subprocess")
        calls[name] += 1
        return popen(command, *args, **kwargs)

    with patch.object(subprocess, "Popen", guarded):
        yield calls


def budget(arms):
    limits = {}
    for arm, sources in arms.items():
        analyze = sum(len(source["chunks"]) for source in sources)
        max_retained_rows = len(load_taxonomy()) * len(sources)
        requests = {"analyze": analyze, "checker": len(sources), **CONDITIONAL_LIMITS}
        limits[arm] = {
            "logical_requests": requests, "launch_limit": sum(requests.values()) * (1 + REPAIRS),
            "expected_initial_launches": {"analyze": analyze, "checker_up_to": len(sources),
                                          "conditional_stage_planning_estimate": 6},
            "pipeline_upper_bounds_before_dispatch_limits": {
                "arbiter": max_retained_rows,
                "visual_verifier": "at most one per paired-PDF candidate; parser candidate count is not capped",
                "shared_evidence": ceil((max_retained_rows // 2) / sharedevidence.BATCH_MAX_GROUPS),
                "reconcile_scope": 1, "reconcile_nearleaf": max_retained_rows // 2,
            },
        }
    return {"arms": limits, "max_repairs_per_request": REPAIRS,
            "combined_launch_limit": sum(limit["launch_limit"] for limit in limits.values()),
            "cli_turn_limit_without_pdf": TEXT_TURNS, "cli_turn_limit_with_pdf": PDF_TURNS}


def build_plan(root, binary=None):
    with offline_subprocesses() as calls:
        result = _build_plan(root, binary)
    result["offline_subprocesses"] = dict(calls)
    return result


def _build_plan(root, binary):
    sources, files, cases = frozen_sources(root)
    binary = Path(binary or shutil.which("claude") or "").resolve(strict=True)
    require(binary.is_file() and os.access(binary, os.X_OK), "Claude CLI binary cannot be pinned")
    renderer = Path(shutil.which("pdftoppm") or "").resolve(strict=True)
    require(renderer.is_file() and os.access(renderer, os.X_OK), "local PDF rendering binary cannot be pinned")
    code = provenance.collect()
    require(code["dirty"] == [] and code["commit"] != "unknown"
            and provenance._git(["merge-base", "--is-ancestor", BASELINE, "HEAD"], REPO) is not None
            and provenance._git(["diff", "--quiet", BASELINE, "--", "src/marketsrecon"], REPO) is not None,
            "use a clean production package checkout matching the frozen main revision")
    checker_control.verify_files(files)
    with TemporaryDirectory(prefix=".task18-plan-", dir=root) as temporary:
        arms = {arm: describe_arm(snapshots(sources, Path(temporary) / arm, arm), root, arm, binary,
                                  Path(temporary) / "pdf-probes" / arm) for arm in ARMS}
    verify_pair(arms)
    verify_case_layout(root, arms)
    checker_sizes = archived_checker_sizes(root, arms, binary, files)
    checker_control.verify_files(files)
    return {
        "schema_version": 1, "private_root": str(root), "base_revision": BASELINE,
        "checkout_commit_at_planning": code["commit"], "product_files": code["files"],
        "implementation_sha256": code["implementation"], "comparison_files": {
            str(path): digest(path) for path in (Path(__file__).resolve(), Path(checker_control.__file__).resolve(),
                                                REPO / "scripts/recorded_control.py",
                                                REPO / "scripts/task17_source_grounded.py")
        },
        "input_files": files, "cases_per_category": cases, "arm_order": list(ARMS),
        "stage_settings": {stage: {"engine": "claude", "model": model, "effort": effort, "prompt_sha256": digest(prompt)}
                           for stage, (model, effort, prompt) in STAGES.items()},
        "policy": {"checker_context": False, "companion_group_notes": False, "shared_evidence": True,
                   "near_leaf_reconciliation": True, "current_chunk_prose_evidence_in_both_arms": True,
                   "paired_pdf_transport": "exact-path Read of a private derivative retaining physical numbering; "
                                           "requested pages preserved and all other pages blank; openings unknown",
                   "pdf_implementation_version": version("pypdfium2")},
        "claude_transport_environment": TRANSPORT_ENV,
        "cli_binary": str(binary), "cli_binary_sha256": digest(binary),
        "pdf_renderer": str(renderer), "pdf_renderer_sha256": digest(renderer),
        "prompt_limits": {"host_max_argv_bytes": os.sysconf("SC_ARG_MAX"), "max_prompt_bytes": PROMPT_BYTES,
                          "max_rolling_memory_bytes": MEMORY_BYTES, "repair_stress_response_bytes": REPAIR_TEST_BYTES,
                          "published_context_tokens": 1_000_000, "published_max_output_tokens": 128_000},
        "billing": BILLING, "arm_sources": arms, "checker_archived_candidate_size_probe": checker_sizes,
        "billing_evidence_limits": {"max_local_profile_age_seconds": PROFILE_MAX_AGE_S},
        "budget": budget(arms), "model_launches_in_plan": 0,
    }


def load_plan(root, plan_sha):
    path = root / PLAN_FILE
    require(path.is_file() and not path.is_symlink() and digest(path) == plan_sha, "frozen plan digest mismatch")
    plan = read_json(path)
    require(plan["schema_version"] == 1 and plan["private_root"] == str(root), "frozen plan scope mismatch")
    return plan


def verify_plan(root, plan_sha):
    saved = load_plan(root, plan_sha)
    rebuilt = build_plan(root, binary=saved["cli_binary"])
    # The task-brief approval entry can advance HEAD. Code and asset hashes are pinned.
    rebuilt["checkout_commit_at_planning"] = saved["checkout_commit_at_planning"]
    require(saved == rebuilt, "frozen plan inputs, settings or analyzed prompts drifted")
    return saved


def authorization_scope(root, plan, plan_sha):
    return {"plan_sha256": plan_sha, "private_root": str(root), "budget": plan["budget"], "billing": plan["billing"]}


def verify_authorization(root, plan, plan_sha, approval_sha):
    path = root / AUTH_FILE
    require(path.is_file() and not path.is_symlink() and digest(path) == approval_sha,
            "explicit user approval with the supplied digest is required")
    value = read_json(path)
    require(all(value.get(k) == v for k, v in authorization_scope(root, plan, plan_sha).items())
            and bool(value.get("user_authorization", "").strip())
            and bool(value.get("credits_disabled_confirmation", "").strip())
            and f"Task 18 live approval SHA-256 `{approval_sha}`" in BRIEF.read_text(encoding="utf-8"),
            "recorded approval differs from the plan or is missing from the task brief")
    return value


def write_authorization(root, plan_sha, user_text, credits_text):
    plan = load_plan(root, plan_sha)
    require(user_text.strip() and credits_text.strip(),
            "record the user's exact approval and confirmation that usage credits are disabled")
    require(not (root / "live").exists(), "comparison has already started")
    path = root / AUTH_FILE
    value = {**authorization_scope(root, plan, plan_sha), "user_authorization": user_text.strip(),
             "credits_disabled_confirmation": credits_text.strip(),
             "recorded_at": datetime.now(timezone.utc).isoformat()}
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        json.dump(value, output, sort_keys=True, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    return digest(path)


@contextmanager
def dispatch_lock(root):
    path = Path("/tmp") / f"marketsrecon-comparison-{os.getuid()}.lock"
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "r+") as lock:
        info = os.fstat(lock.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1,
                "comparison dispatch lock has unsafe ownership or permissions")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RecordingError("another comparison dispatch owns the lock") from error
        yield


def dispatch_environment():
    return checker_control.process_env() | TRANSPORT_ENV


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def checked_billing_profile(env):
    account = read_json(Path(env["HOME"]) / ".claude.json").get("oauthAccount", {})
    identity = {name: account.get(name) for name in ("accountUuid", "organizationUuid", "emailAddress")}
    fetched = account.get("profileFetchedAt")
    require(all(isinstance(value, str) and value.strip() for value in identity.values())
            and type(fetched) in (int, float) and 0 <= datetime.now(timezone.utc).timestamp() - fetched / 1000 <= PROFILE_MAX_AGE_S
            and account.get("organizationType") == "claude_max" and account.get("billingType") == "stripe_subscription"
            and account.get("hasExtraUsageEnabled") is False,
            "Claude account identity, personal Max subscription, or usage-credit freshness could not be verified")
    return identity


def verify_auth_identity(status, identity):
    require(status.get("loggedIn") is True and status.get("authMethod") == "claude.ai"
            and status.get("apiProvider") == "firstParty" and status.get("subscriptionType") == "max"
            and status.get("orgId") == identity["organizationUuid"]
            and isinstance(status.get("email"), str)
            and status["email"].casefold() == identity["emailAddress"].casefold(),
            "fresh first-party status does not match the billing profile")


def billing_preflight(root, plan, plan_sha, approval_sha, env):
    binary = Path(plan["cli_binary"])
    concurrency = checker_control.check_concurrency(binary)
    checker_control.check_managed_settings(env)
    require(digest(binary) == plan["cli_binary_sha256"], "Claude CLI drifted before billing preflight")
    with TemporaryDirectory(prefix=".task18-auth-", dir=root) as cwd:
        result = subprocess.run([str(binary), "auth", "status", "--json"], cwd=cwd, env=env,
                                capture_output=True, text=True, check=True, timeout=20)
    status = json.loads(result.stdout)
    account = checked_billing_profile(env)
    verify_auth_identity(status, account)
    path = root / "billing-preflight.json"
    atomic_json(path, {**BILLING, "plan_sha256": plan_sha, "authorization_sha256": approval_sha,
                       "concurrency": concurrency, "extra_usage_enabled": False,
                       "identity_matches_first_party_status": True, "fresh_credit_profile": True,
                       "subscription": "personal Max", "checked_at": datetime.now(timezone.utc).isoformat()})
    return digest(path), account


def visual_permission(context, source, stage):
    visual = context.visual_pdf
    if visual is None:
        require(stage != "visual_verifier", "visual verifier lacks frozen PDF scope")
        return None
    require(stage in {"analyze", "checker", "visual_verifier"} and source is not None,
            "unexpected visual PDF route")
    path = Path(source["pdf_work_path"])
    require(visual.pdf_path == path and visual.page_scope_complete and bool(visual.requested_pages)
            and set(visual.requested_pages).issubset(source["selected_physical_pages"])
            and path.is_file() and not path.is_symlink() and digest(path) == source["pdf_sha256"],
            "visual request exceeds the source's frozen inventory")
    if stage in {"analyze", "visual_verifier"}:
        matching = [chunk for chunk in source["chunks"] if chunk["chunk_id"] == context.chunk_id]
        require(len(matching) == 1 and set(visual.requested_pages).issubset(matching[0]["physical_pages"]),
                "visual request exceeds the analyzed chunk's frozen pages")
    return path


def parse_complete(stage, inputs, parser, raw_response):
    parsed = parser(raw_response)
    if stage == "checker":
        if sorted(verdict.index for verdict in parsed) != sorted(row["index"] for row in inputs["candidates"]):
            raise ValueError("return exactly one checker verdict for each submitted candidate")
    elif stage == "arbiter":
        raw = json.loads(llm.extract_json(raw_response))
        if "winning_index" not in raw or (parsed[0] is not None and parsed[0] >= len(inputs["candidates"])):
            raise ValueError("return an explicit null or a submitted candidate index")
    elif stage in {"shared_evidence", "reconcile_scope", "reconcile_nearleaf"}:
        collection, key = ("clusters", "cluster_id") if stage == "reconcile_nearleaf" else ("groups", "group_id")
        raw = json.loads(llm.extract_json(raw_response))
        expected = {item[key]: item for item in inputs[collection]}
        if sorted(item[key] for item in raw[collection]) != sorted(expected):
            raise ValueError("return exactly one judgment per submitted group or cluster")
        if stage == "shared_evidence":
            for index, outcome in parsed.items():
                if not set(outcome.keep).issubset(row["row_id"] for row in expected[index]["candidates"]):
                    raise ValueError("shared-evidence verdict referenced an unsubmitted row")
        if stage == "reconcile_nearleaf":
            for index, outcome in parsed.items():
                cluster = expected[index]
                rows = {row["row_id"]: row for row in cluster["rows"]}
                labels = {leaf["label"] for leaf in cluster["leaves"]}
                if sorted(member for group in outcome.groups for member in group.member_row_ids) != sorted(rows):
                    raise ValueError("near-leaf groups must partition their submitted rows")
                for group in outcome.groups:
                    members = group.member_row_ids
                    if len(members) > 1 and (group.canonical_leaf not in labels or (
                            len({rows[member]["view"] for member in members}) > 1 and group.primary_row_id not in members)):
                        raise ValueError("near-leaf merge must use a submitted canonical leaf and valid conflicting-view primary")
    return parsed


class Dispatcher:
    """Reserve each launch before starting it. A started comparison is one-shot."""

    def __init__(self, root, plan, verify, env, launch=subprocess.Popen):
        self.root = root
        self.plan = plan
        self.verify = verify
        self.env = env
        self.binary = Path(plan["cli_binary"])
        self.launch = launch
        self.entries = []
        self.journal = root / "live" / "launches.json"
        self.requests = Counter()
        self.candidate_chunks = {}
        self.incomplete_calls = []

    def persist(self):
        atomic_json(self.journal, self.entries)
        sync_directory(self.journal.parent)

    def verify_journal(self):
        require((self.journal.exists() and not self.journal.is_symlink() and read_json(self.journal) == self.entries)
                or (not self.entries and not self.journal.exists()), "dispatch reservation journal changed")

    def run_attempt(self, arm, context, expected, pdf, projection, logical, attempt, command, prompt, input_hashes):
        stage = context.stage
        model, effort, _ = STAGES[stage]
        limits = self.plan["budget"]
        require(attempt <= 1 + limits["max_repairs_per_request"]
                and len(self.entries) < limits["combined_launch_limit"]
                and sum(entry["arm"] == arm for entry in self.entries) < limits["arms"][arm]["launch_limit"],
                "approved launch reservation cap exhausted")
        self.verify_journal()
        self.verify()
        checker_control.verify_files(input_hashes)
        require(command == base_command(prompt, model, effort), "outbound command differs from approved settings")
        if expected is not None:
            require(list(input_hashes.values()) == [expected["input_sha256"]], "outbound chunk input drifted")
        if pdf is not None:
            require(input_hashes.get(str(pdf)) == digest(pdf), "outbound visual PDF input drifted")
        if projection:
            scoped_path, scoped_digest = projection
            require(not scoped_path.is_symlink() and digest(scoped_path) == scoped_digest,
                    "private PDF transport changed before launch")
            outbound_prompt = prompt_with_scoped_pdf(prompt, pdf, scoped_path)
        else:
            scoped_path, scoped_digest, outbound_prompt = None, None, prompt
        safe = provider_command(self.binary, [*command[:-1], outbound_prompt], scoped_path, model)
        request_size(safe, self.env)
        cwd = self.root / "live" / "empty-cli-cwd"
        require(cwd.is_dir() and cwd.resolve() == cwd and not any(cwd.iterdir()), "CLI working directory changed")
        record = {
            "sequence": len(self.entries) + 1, "logical_request": logical, "attempt": attempt,
            "arm": arm, "stage": stage, "source_id": context.source_id, "chunk_id": context.chunk_id,
            "prompt_sha256": checker_control.sha_text(prompt), "prompt_bytes": len(prompt.encode()),
            "requested_physical_pages": list(context.visual_pdf.requested_pages) if pdf else [],
            "opened_physical_pages": None, "status": "reserved", "pid": None,
            "provider_prompt_sha256": checker_control.sha_text(outbound_prompt),
            "provider_prompt_bytes": len(outbound_prompt.encode()),
            "scoped_pdf": str(scoped_path) if scoped_path else None, "scoped_pdf_sha256": scoped_digest,
        }
        self.entries.append(record)
        self.persist()
        print(f"Task 18 launch {record['sequence']}/{limits['combined_launch_limit']} ({arm}, {stage})", flush=True)
        process = None
        try:
            process = self.launch(safe, cwd=cwd, env=self.env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
            record.update(status="started", pid=process.pid)
            self.persist()
            stdout, stderr = process.communicate(timeout=TIMEOUT)
            record["returncode"] = process.returncode
            try:
                result = json.loads(stdout)
            except json.JSONDecodeError:
                result = None
            turns = result.get("num_turns") if isinstance(result, dict) else None
            limit = PDF_TURNS if pdf is not None else TEXT_TURNS
            if (process.returncode != 0 or not isinstance(result, dict) or result.get("type") != "result"
                    or result.get("is_error") is not False or result.get("permission_denials")
                    or not isinstance(result.get("modelUsage"), dict) or set(result["modelUsage"]) != {model}
                    or type(turns) is not int or not 1 <= turns <= limit):
                error = RecordingError("provider failure or missing attestation of the approved model and tool scope")
                error.stdout, error.stderr, error.returncode = stdout, stderr, process.returncode
                raise error
            record["status"] = "returned"
            record["provider_reported_turns"] = turns
            self.persist()
            return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
        except BaseException as error:
            if process is not None and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate(timeout=10)
            record.update(status="stopped", error_type=type(error).__name__)
            self.persist()
            raise

    def call_parsed(self, arm, prompt_file, inputs, **options):
        try:
            return self._call_parsed(arm, prompt_file, inputs, **options)
        except (RecordingError, llm.LLMParseError):
            raise
        except Exception as error:
            # The stock conditional stages catch ordinary exceptions. A failed
            # comparison guard, launch, or recording must stop both arms instead.
            failure = ComparisonError("comparison model setup or process failed")
            for attribute in ("stdout", "stderr", "returncode"):
                if hasattr(error, attribute):
                    setattr(failure, attribute, getattr(error, attribute))
            raise failure from error

    def _call_parsed(self, arm, prompt_file, inputs, **options):
        context = options["context"]
        stage = context.stage
        require(stage in STAGES and options.get("runner") is self, "model stage bypassed the comparison dispatcher")
        model, effort, approved_prompt = STAGES[stage]
        require((options.get("engine"), options.get("model"), options.get("effort")) == ("claude", model, effort)
                and Path(prompt_file) == approved_prompt and options.get("max_repair_attempts", REPAIRS) == REPAIRS,
                "outbound model settings or prompt template differ")
        require(digest(approved_prompt) == self.plan["stage_settings"][stage]["prompt_sha256"],
                "outbound model template changed")
        variables = options.get("template_vars") or {}
        require(len(variables.get("memory", "").encode()) <= MEMORY_BYTES, "source ledger exceeds the frozen byte limit")
        frames = {source["source_id"]: source for source in self.plan["arm_sources"][arm]}
        caps = self.plan["budget"]["arms"][arm]["logical_requests"]
        count = self.requests[arm, stage]
        require(count < caps[stage], "conditional or mandatory logical request cap exhausted")
        source = frames.get(context.source_id)
        pdf = visual_permission(context, source, stage)
        expected = None
        if stage == "analyze":
            planned = [(frame["source_id"], chunk) for frame in frames.values() for chunk in frame["chunks"]]
            source_id, expected = planned[count]
            require((context.source_id, context.chunk_id) == (source_id, expected["chunk_id"])
                    and inputs == {"source_id": source_id, "chunk_id": expected["chunk_id"]}
                    and checker_control.sha_text(variables["chunk_content"]) == expected["chunk_content_sha256"]
                    and list(context.visual_pdf.requested_pages if pdf else ()) == expected["physical_pages"],
                    "analysis scope, order, or chunk text differs from the frozen plan")
        if stage == "checker":
            require(source is not None and not any(entry["arm"] == arm and entry["stage"] == "checker"
                                                  and entry["source_id"] == context.source_id for entry in self.entries),
                    "checker source missing from plan or repeated")
            scopes = self.candidate_chunks[arm, context.source_id]
            require([row["index"] for row in inputs["candidates"]] == list(range(len(scopes))),
                    "checker candidates do not match the ordered analyze proposals")
            for row, allowed in zip(inputs["candidates"], scopes, strict=True):
                if row["text_unverifiable_visual"] or row.get("context_unreliable"):
                    pages = set(cited_pages(row["locator"]))
                    require(pages and pages.issubset(allowed),
                            "checker candidate requested a PDF page outside its analyzed chunk")
        self.requests[arm, stage] += 1
        attempts = 0
        projection = None
        if pdf is not None:
            selected = set(context.visual_pdf.requested_pages)
            scoped = transport_path(self.root, arm, stage, count + 1)
            projection = (scoped, scoped_pdf(pdf, scoped, selected))

        class AttemptRunner:
            def run_recorded(_, command, prompt, input_hashes):
                nonlocal attempts
                attempts += 1
                try:
                    return self.run_attempt(arm, context, expected, pdf, projection, count + 1, attempts,
                                            command, prompt, input_hashes)
                except RecordingError:
                    raise
                except Exception as error:
                    # Convert here so the production attempt record captures
                    # the stop rather than a recoverable engine exception.
                    failure = ComparisonError("provider process or launch recording failed")
                    for attribute in ("stdout", "stderr", "returncode"):
                        if hasattr(error, attribute):
                            setattr(failure, attribute, getattr(error, attribute))
                    raise failure from error

        parser = partial(parse_complete, stage, inputs, options["parser"])
        parser.__module__ = options["parser"].__module__
        parser.__qualname__ = options["parser"].__qualname__
        try:
            result = CALL_PARSED(prompt_file, inputs, **{**options, "runner": AttemptRunner(), "parser": parser})
        except llm.LLMParseError:
            self.incomplete_calls.append({"arm": arm, "stage": stage, "source_id": context.source_id,
                                          "chunk_id": context.chunk_id, "reason": "parse_repairs_exhausted"})
            raise
        if stage == "analyze":
            candidates, _ = result.payload
            scopes = self.candidate_chunks.setdefault((arm, context.source_id), [])
            scopes.extend([frozenset(expected["physical_pages"])] * len(candidates))
        return result


def pipeline_settings():
    assignments = {
        "": "analyze", "checker_": "checker", "arbiter_": "arbiter",
        "quote_visual_": "visual_verifier", "evidence_": "shared_evidence",
    }
    result = {}
    for prefix, stage in assignments.items():
        model, effort, _ = STAGES[stage]
        result.update({prefix + "engine": "claude", prefix + "model": model, prefix + "effort": effort})
    return result


def run_arm(root, arm, sources, frames, dispatcher):
    output = root / "live" / arm
    context = RecordingContext(arm, output / "model-records", "run")
    selected_call = partial(dispatcher.call_parsed, arm)
    with (patch.object(run, "create_snapshot", lambda source, _: frames[source.source_id]),
          patch.object(run, "_chunk_content", partial(render_chunk, arm=arm)),
          patch.object(run, "call_parsed", selected_call),
          patch.object(llm, "call_parsed", selected_call),
          patch.object(llm, "_default_runner", checker_control.forbidden_runner)):
        _, _, run_dir = run.run_pipeline(sources=sources, run_id=arm, out_root=output, runner=dispatcher,
                                         checker_context=False, evidence_gate=True, context=context, **pipeline_settings())
        source_output = run_dir / "output.csv"
        result = reconcile.run_reconcile([source_output], near_leaf=True, engine="claude", model=OPUS,
                                         effort="medium", runner=dispatcher, context=context)
        reconcile.write_outputs(result, output / "reconciled", [source_output])
    require((output / "reconciled" / "results.json").is_file(), "authoritative comparison output was not published")
    attempts = read_json(context.record_dir / "index.json")["attempts"]
    reservations = [entry for entry in dispatcher.entries if entry["arm"] == arm]
    require(len(attempts) == len(reservations),
            "model attempt recording differs from launch reservations")
    identity = ("stage", "source_id", "chunk_id", "attempt")
    for entry, indexed in zip(reservations, attempts, strict=True):
        recorded = read_json(context.record_dir / indexed["file"])
        require(all(entry[key] == indexed[key] == recorded[key] for key in identity)
                and checker_control.sha_text(recorded["full_prompt"]) == entry["prompt_sha256"]
                and recorded["status"] in {"success", "parse_error"} and entry["status"] == "returned",
                "model attempt identity or status differs from its launch reservation")
    require(dispatcher.requests[arm, "analyze"] == dispatcher.plan["budget"]["arms"][arm]["logical_requests"]["analyze"],
            "not every frozen analyze request was attempted")


def run_comparison(root, plan_sha, approval_sha):
    plan = load_plan(root, plan_sha)
    verify_authorization(root, plan, plan_sha, approval_sha)
    with dispatch_lock(root):
        live = root / "live"
        require(not live.exists(), "comparison already started; existing reservations prohibit replay")
        plan = verify_plan(root, plan_sha)
        verify_authorization(root, plan, plan_sha, approval_sha)
        env = dispatch_environment()
        billing_sha, account = billing_preflight(root, plan, plan_sha, approval_sha, env)
        require(not live.exists(), "comparison already started")
        live.mkdir(mode=0o700)
        sync_directory(root)
        (live / "empty-cli-cwd").mkdir(mode=0o700)
        materialized_files = {}

        def before_launch():
            load_plan(root, plan_sha)
            verify_authorization(root, plan, plan_sha, approval_sha)
            renderer = Path(shutil.which("pdftoppm", path=env.get("PATH")) or "").resolve(strict=True)
            require(str(renderer) == plan["pdf_renderer"], "PDF renderer changed in the approved child environment")
            checker_control.verify_files(plan["input_files"] | plan["comparison_files"] | materialized_files
                                         | {plan["cli_binary"]: plan["cli_binary_sha256"],
                                            str(renderer): plan["pdf_renderer_sha256"]})
            require(provenance.file_hashes() == plan["product_files"], "production code or prompt assets changed")
            require(digest(root / "billing-preflight.json") == billing_sha
                    and dispatch_environment() == env and checked_billing_profile(env) == account,
                    "subscription billing configuration changed")
            checker_control.check_managed_settings(env)
            checker_control.check_concurrency(Path(plan["cli_binary"]))

        dispatcher = Dispatcher(root, plan, before_launch, env)
        status = {"status": "started", "processed_arms": [], "completed_arms": [], "plan_sha256": plan_sha}
        status_path = live / "outcome.json"
        atomic_json(status_path, status)
        try:
            sources, _, _ = frozen_sources(root)
            frames = {arm: snapshots(sources, live / arm / "work" / arm, arm) for arm in ARMS}
            for arm in ARMS:
                require(describe_arm(frames[arm], root, arm, Path(plan["cli_binary"])) == plan["arm_sources"][arm],
                        "materialized run snapshots differ from the plan")
                for frame in frames[arm].values():
                    for path in (frame.snapshot_text_path, frame.pdf_snapshot_text_path,
                                 frame.native_source_path, frame.pdf_native_path):
                        materialized_files[str(path)] = digest(path)
            for arm in ARMS:
                run_arm(root, arm, sources, frames[arm], dispatcher)
                status["processed_arms"].append(arm)
                if not any(call["arm"] == arm for call in dispatcher.incomplete_calls):
                    status["completed_arms"].append(arm)
                atomic_json(status_path, status)
            status["status"] = "incomplete" if dispatcher.incomplete_calls else "complete"
        except BaseException as error:
            status.update(status="stopped", error_type=type(error).__name__)
            if isinstance(error, ComparisonError):
                status["stop_reason"] = str(error)
            raise
        finally:
            status["incomplete_calls"] = dispatcher.incomplete_calls
            status["launch_reservations"] = len(dispatcher.entries)
            status["launch_reservations_by_arm_and_stage"] = {
                arm: dict(Counter(entry["stage"] for entry in dispatcher.entries if entry["arm"] == arm))
                for arm in ARMS
            }
            status["analysis_inputs_without_launch"] = {
                arm: plan["budget"]["arms"][arm]["logical_requests"]["analyze"]
                - sum(entry["arm"] == arm and entry["stage"] == "analyze" and entry["attempt"] == 1
                      for entry in dispatcher.entries)
                for arm in ARMS
            }
            atomic_json(status_path, status)
        return status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "verify", "record-approval", "live"):
        command = commands.add_parser(action)
        command.add_argument("--root", required=True)
        if action != "plan":
            command.add_argument("--plan-sha256", required=True)
        if action == "record-approval":
            command.add_argument("--approval-text", type=Path, required=True)
            command.add_argument("--credits-disabled-text", type=Path, required=True)
        if action == "live":
            command.add_argument("--approval-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        root = private_root(args.root)
        if args.action == "plan":
            path = root / PLAN_FILE
            require(not path.exists() and not path.is_symlink() and not (root / "live").exists(),
                    "comparison plan or live work already exists")
            plan = build_plan(root)
            atomic_json(path, plan)
            print(json.dumps({"plan_sha256": digest(path), "budget": plan["budget"], "model_launches": 0}, indent=2))
        elif args.action == "verify":
            verify_plan(root, args.plan_sha256)
            print("Frozen Task 18 plan verified with zero model launches.")
        elif args.action == "record-approval":
            print(write_authorization(root, args.plan_sha256, args.approval_text.read_text(encoding="utf-8"),
                                      args.credits_disabled_text.read_text(encoding="utf-8")))
        else:
            outcome = run_comparison(root, args.plan_sha256, args.approval_sha256)
            if outcome["status"] != "complete":
                print("Task 18 completed processing with incomplete model judgments.", file=sys.stderr)
                return 2
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        reason = str(error) if isinstance(error, ComparisonError) else type(error).__name__
        print(f"Task 18 {args.action} stopped ({reason}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
