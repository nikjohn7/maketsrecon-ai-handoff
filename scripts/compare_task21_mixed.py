"""Freeze, verify and dispatch the single treatment arm of Task 21."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import nullcontext
from dataclasses import replace
from datetime import datetime, timezone
import errno
from functools import partial
from importlib.metadata import version
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import compare_task21_extraction as task21, task21_mixed_transport as transport

task20, prior, sizing = task21.task20, task21.prior, task21.sizing
ingest, llm, provenance, reconcile, rc, run = (task20.ingest, task20.llm, task20.provenance,
                                            task20.reconcile, task20.rc, task20.run)
atomic_json, digest, read_json, require = task21.atomic_json, task21.digest, task21.read_json, task21.require
verify_files = prior.checker_control.verify_files
TREATMENT = task21.TREATMENT
ROOT = task21.CANONICAL_ROOT / "mixed-provider-v1"
PARENT_SHA = "4f78cbd104e3e962aa37fc39e57247f0d5a2c3437bc4437d490a2a721a759a1e"
HISTORICAL_ROOT = task20.CANONICAL_ROOT
HISTORICAL_RESULT = HISTORICAL_ROOT / "live/fixed_width/reconciled/results.json"
HISTORICAL_OUTCOME = HISTORICAL_ROOT / "live/outcome.json"
HISTORICAL_OUTCOME_SHA = "b26e36e3c1164fbfd7617f8594f4417146cb811215138a237fe98325f6f0c7dc"
HISTORICAL_SCORE = HISTORICAL_ROOT / "adjudication/coordinator/score.json"
HISTORICAL_SCORE_SHA = "1ff23c80e4775215612d4892d57609f9e675a76681a882ff5b2211b86c612ea5"
HISTORICAL_COUNTS = {"final_rows": 129, "supported": 121, "unsupported": 8, "unresolved": 0,
                     "flagged": 25, "supported_above_60000_chars": 75}
PLAN = "comparison-plan.json"
AUDIT = "mixed-provider-dry-run.json"
APPROVAL = "user-authorization.json"
BILLING = {"incremental_usd_ceiling": 0, "paid_api_fallback": False,
           "claude": "first-party personal Max subscription, extra usage disabled",
           "codex": "ChatGPT subscription, usage credits disabled"}
SONNET = "claude-sonnet-5-5"
SOL = "gpt-6.2-sol"
TERRA = "gpt-6.1-terra"
MODELS = {
    "analyze": ("codex", SOL, "high"),
    "checker": ("claude", prior.OPUS, "high"),
    "arbiter": ("claude", SONNET, "high"),
    "visual_verifier": ("claude", prior.HAIKU, "high"),
    "shared_evidence": ("codex", TERRA, "high"),
    "reconcile_scope": ("codex", SOL, "medium"),
    "reconcile_nearleaf": ("codex", SOL, "medium"),
}
STAGES = {stage: (*model, prior.STAGES[stage][2]) for stage, model in MODELS.items()}
CREDITS_CONFIRMATION = "usage credits are disabled on both ChatGPT and Claude"


def stage_settings():
    return {stage: {"engine": engine, "model": model, "effort": effort, "prompt_sha256": digest(prompt)}
            for stage, (engine, model, effort, prompt) in STAGES.items()}


def pins_for_baseline(parent):
    verify_files({str(HISTORICAL_SCORE): HISTORICAL_SCORE_SHA, str(HISTORICAL_OUTCOME): HISTORICAL_OUTCOME_SHA})
    outcome = read_json(HISTORICAL_OUTCOME)
    score = read_json(HISTORICAL_SCORE)
    result_sha = outcome["authoritative_result_digests"][task21.FIXED]
    require(outcome["status"] == "complete" and outcome["plan_sha256"] == task21.REFERENCE_SHA256
            and score["plan_sha256"] == task21.REFERENCE_SHA256
            and score["counts"][task21.FIXED] == HISTORICAL_COUNTS,
            "the adjudicated historical 8,000-character baseline differs")
    verify_files({str(HISTORICAL_RESULT): result_sha})
    result = rc.load_results(HISTORICAL_RESULT.read_text(encoding="utf-8"))
    require({doc.source_id for doc in result.documents} == {row["source_id"] for row in parent["selected_sources"]}
            and len(result.results) == HISTORICAL_COUNTS["final_rows"]
            and sum(row.review_status != "none" for row in result.results) == HISTORICAL_COUNTS["flagged"],
            "the authoritative historical baseline or its cohort differs")
    return {str(HISTORICAL_RESULT): result_sha, str(HISTORICAL_SCORE): HISTORICAL_SCORE_SHA,
            str(HISTORICAL_OUTCOME): HISTORICAL_OUTCOME_SHA}


def selected_inputs(parent):
    return {row[route]["path"]: row[route]["sha256"] for row in parent["selected_sources"]
            for route in ("markdown", "pdf")}


def mixed_budget(parent, frames):
    value = task20.budget({TREATMENT: frames})
    require(value["arms"][TREATMENT] == parent["budget"]["arms"][TREATMENT]
            and value["combined_launch_limit"] == 438, "frozen single-arm cap differs from Task 21")
    stages = value["arms"][TREATMENT]["attempts_by_stage"]
    value["attempts_by_provider"] = {engine: sum(limit for stage, limit in stages.items() if MODELS[stage][0] == engine)
                                    for engine in ("claude", "codex")}
    require(value["attempts_by_provider"] == {"claude": 150, "codex": 288}, "frozen provider launch cap differs")
    return value


def analyze_probes(source, frame, description, images, common, template):
    # Describe the effective mixed-provider prompt, including the attachment
    # notice. Use the same escaped stress envelope as the prior frozen plan.
    pdf = Path(description["pdf_work_path"])
    raw = "\x01" * (sizing.REPAIR_RESPONSE_JSON_BYTES // 6)
    error = "\x01" * (sizing.REPAIR_ERROR_JSON_BYTES // 6)
    probes = []
    for chunk, frozen in zip(frame.chunks, description["chunks"], strict=True):
        pages = frozen["physical_pages"]
        text = run._chunk_content(frame, replace(chunk, source_path=pdf) if pages else chunk)
        base, stress = sizing.filled(template, common, run._memory_header(source), chunk_content=text)
        inputs = {"source_id": source.source_id, "chunk_id": chunk.chunk_id}
        by_case = {}
        for case, prompt in (("initial", llm._compose_prompt(base, inputs)),
                             ("full_ledger", llm._compose_prompt(stress, inputs)),
                             ("full_ledger_and_repair", llm._repair_prompt(stress, inputs, raw, error))):
            outbound = transport.image_prompt(prompt, pdf, pages) if pages else prompt
            image_bytes = sum(images[str(page)]["bytes"] for page in pages)
            by_case[case] = transport.codex_size(sizing.text_prompt_bytes(outbound), pages, image_bytes)
        require(by_case["initial"]["fits"] and by_case["full_ledger"]["fits"],
                "a frozen Codex analysis initial or full-ledger probe exceeds context")
        probes.append({"chunk_id": chunk.chunk_id, "physical_pages": pages, **by_case})
    return probes


def build_plan(root):
    require(not any(root.iterdir()), "mixed-provider planning requires an empty private directory")
    parent = task21.verify_plan(task21.CANONICAL_ROOT, PARENT_SHA)
    baseline = pins_for_baseline(parent)
    historical_plan = task20.load_plan(HISTORICAL_ROOT, task21.REFERENCE_SHA256)
    require(parent["selected_sources"] == historical_plan["selected_sources"], "historical source order differs")
    inputs = selected_inputs(parent)
    code_pins = parent["comparison_files"] | {str(Path(path).resolve()): digest(Path(path))
                                              for path in (__file__, transport.__file__)}
    binary = {"claude": task20.executable("claude"), "codex": transport.CODEX_BINARY.resolve(strict=True)}
    require(binary["codex"].is_file() and os.access(binary["codex"], os.X_OK), "cannot pin native Codex CLI")
    tool_pins = parent["tool_sha256"] | {str(path): digest(path) for path in binary.values()}
    tools = {**parent["tool_paths"], **{engine: str(path) for engine, path in binary.items()}}
    require(str(binary["claude"]) == parent["cli_binary"], "Claude CLI differs from the original freeze")
    sources = ingest.load_sources(task21.CANONICAL_ROOT / task20.SELECTED)
    require([item.source_id for item in sources] == [row["source_id"] for row in parent["selected_sources"]],
            "frozen selected source order changed")
    library_versions = {name: version(name) for name in ("pypdfium2", "Pillow")}
    frames, image_pins, rows, totals = [], {}, [], Counter()
    image_root = root / "pinned-page-images"
    image_root.mkdir(mode=0o700)
    with sizing.offline() as calls, TemporaryDirectory(prefix=".size-", dir=root) as work:
        common, template = sizing.analyze_template()
        offset = 0
        for source, previous in zip(sources, parent["arm_sources"][TREATMENT], strict=True):
            frame = ingest.create_snapshot(source, Path(work), text_layout=TREATMENT)
            require(sizing.describe_analyze(frame, task21.CANONICAL_ROOT, TREATMENT, common, template, offset)
                    == previous, "rendered snapshots, 30k ranges or frozen physical PDF scopes differ")
            description = sizing.describe_analyze(frame, root, TREATMENT, common, template, offset)
            pages = description["selected_physical_pages"]
            images = transport.render_pages(frame.pdf_native_path, pages, image_root / source.source_id)
            require(set(images) == {str(page) for page in pages}, "rendered page set differs from the frozen inventory")
            probes = analyze_probes(source, frame, description, images, common, template)
            frames.append(description)
            image_pins[source.source_id] = images
            rows.append({"source_id": source.source_id, "analyze_probes": probes})
            totals.update({"text_analyzes": sum(not row["physical_pages"] for row in probes),
                           "visual_analyzes": sum(bool(row["physical_pages"]) for row in probes),
                           "selected_physical_pages": len(pages)})
            offset += len(description["chunks"])
    require(totals == {"text_analyzes": 25, "visual_analyzes": 45, "selected_physical_pages": 102},
            "mixed-provider analyze or page count differs from the freeze")
    atomic_json(root / AUDIT, {"rows": rows, "totals": totals, "model_launches": 0, "offline_subprocesses": dict(calls)})
    plan = {"schema_version": 1, "private_root": str(root), "original_task21_plan_sha256": PARENT_SHA,
            "historical_task20_plan_sha256": task21.REFERENCE_SHA256, "historical_baseline_counts": HISTORICAL_COUNTS,
            "historical_baseline_files": baseline, "historical_baseline_model_launches": 0,
            "comparison_type": "entire pinned mixed-provider 30k configuration versus the historical fixed 8k arm",
            "gates": task21.PROFILE["scoring_gates"], "arm_order": [TREATMENT], "stage_settings": stage_settings(),
            "text_chunking": {**task21.PROFILE, "fresh_extraction_for_both_arms": False},
            "arm_sources": {TREATMENT: frames}, "selected_sources": parent["selected_sources"],
            "budget": mixed_budget(parent, frames), "policy": parent["policy"], "billing": BILLING,
            "transport": transport.transport_profile(binary, STAGES), "render_library_versions": library_versions,
            "dry_run_sha256": digest(root / AUDIT), "image_pins": image_pins, "model_launches_in_plan": 0,
            "rubric_sha256": parent["rubric_sha256"], "conventions_sha256": parent["conventions_sha256"],
            "tool_paths": tools, "tool_sha256": tool_pins, "cli_binary": str(binary["claude"]),
            "cli_binary_sha256": tool_pins[str(binary["claude"])], "comparison_files": code_pins,
            "product_files": parent["product_files"], "input_files": inputs}
    verify_files(code_pins | tool_pins | inputs | baseline)
    atomic_json(root / PLAN, plan)
    return plan


def read_pinned(path, expected):
    require(path.is_file() and not path.is_symlink() and digest(path) == expected,
            "private frozen file is missing or changed")
    return read_json(path)


def replace_unapproved_plan(root, expected_sha256):
    read_pinned(root / PLAN, expected_sha256)
    require({path.name for path in root.iterdir()} == {PLAN, AUDIT, "pinned-page-images"}
            and not (root / "pinned-page-images").is_symlink(), "cannot replace an approved or used plan")
    shutil.rmtree(root / "pinned-page-images")
    (root / AUDIT).unlink()
    (root / PLAN).unlink()


def verify_plan(root, plan_sha, full=True):
    plan = read_pinned(root / PLAN, plan_sha)
    require(plan["schema_version"] == 1 and plan["private_root"] == str(root)
            and plan["original_task21_plan_sha256"] == PARENT_SHA and plan["arm_order"] == [TREATMENT]
            and plan["stage_settings"] == stage_settings() and plan["billing"] == BILLING,
            "mixed-provider frozen scope or settings differ")
    parent = task21.verify_plan(task21.CANONICAL_ROOT, PARENT_SHA, full=full)
    paths = {engine: Path(plan["tool_paths"][engine]) for engine in ("claude", "codex")}
    require(plan["budget"] == mixed_budget(parent, plan["arm_sources"][TREATMENT])
            and plan["selected_sources"] == parent["selected_sources"]
            and plan["transport"] == transport.transport_profile(paths, STAGES)
            and plan["render_library_versions"] == {name: version(name) for name in ("pypdfium2", "Pillow")},
            "mixed-provider transport, libraries, cohort or launch caps differ")
    files = plan["comparison_files"] | plan["tool_sha256"] | plan["input_files"] | plan["historical_baseline_files"]
    files[str(root / AUDIT)] = plan["dry_run_sha256"]
    if full:
        files |= {row["path"]: row["sha256"] for images in plan["image_pins"].values() for row in images.values()}
        require(pins_for_baseline(parent) == plan["historical_baseline_files"], "historical baseline pins differ")
    verify_files(files)
    return plan


def scope(root, plan, plan_sha):
    return prior.authorization_scope(root, plan, plan_sha) | {"stage_settings": plan["stage_settings"],
                                                             "historical_baseline_model_launches": 0}


def save_approval(root, plan_sha, text):
    plan = verify_plan(root, plan_sha)
    require(CREDITS_CONFIRMATION in text and not (root / "live").exists(),
            "authorization does not confirm disabled usage credits on both providers")
    value = {**scope(root, plan, plan_sha), "user_authorization": text.strip(),
             "credits_disabled_confirmation": CREDITS_CONFIRMATION, "recorded_at": datetime.now(timezone.utc).isoformat()}
    path = root / APPROVAL
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, indent=2, sort_keys=True)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())
    prior.sync_directory(root)
    return digest(path)


def verify_approval(root, plan, plan_sha, approval_sha):
    value = read_pinned(root / APPROVAL, approval_sha)
    require(all(value.get(key) == expected for key, expected in scope(root, plan, plan_sha).items())
            and CREDITS_CONFIRMATION in value.get("user_authorization", "")
            and value.get("credits_disabled_confirmation") == CREDITS_CONFIRMATION
            and f"Task 21 mixed-provider live approval SHA-256 `{approval_sha}`" in task21.BRIEF.read_text(),
            "mixed-provider user authorization or its task-brief receipt differs")


class Dispatcher(prior.Dispatcher):
    def _call_parsed(self, arm, prompt_file, inputs, **options):
        context = options["context"]
        stage = context.stage
        require(arm == TREATMENT and stage in STAGES and options.get("runner") is self,
                "pipeline requested a stage outside the frozen treatment")
        engine, model, effort, approved_prompt = STAGES[stage]
        require((options.get("engine"), options.get("model"), options.get("effort")) == (engine, model, effort)
                and Path(prompt_file) == approved_prompt and options.get("max_repair_attempts", prior.REPAIRS) == prior.REPAIRS
                and digest(approved_prompt) == self.plan["stage_settings"][stage]["prompt_sha256"],
                "pipeline requested an unapproved model, effort or prompt")
        variables = options.get("template_vars") or {}
        require(len(variables.get("memory", "").encode()) <= sizing.LEDGER_BYTES, "source ledger exceeds the byte cap")
        frames = {source["source_id"]: source for source in self.plan["arm_sources"][arm]}
        caps = self.plan["budget"]["arms"][arm]["logical_requests"]
        count = self.requests[arm, stage]
        require(count < caps[stage], "logical model request cap exhausted")
        source = frames.get(context.source_id)
        pdf = prior.visual_permission(context, source, stage)
        pages = list(context.visual_pdf.requested_pages) if pdf else []
        expected = None
        if stage == "analyze":
            planned = [(frame["source_id"], chunk) for frame in frames.values() for chunk in frame["chunks"]]
            source_id, expected = planned[count]
            require((context.source_id, context.chunk_id) == (source_id, expected["chunk_id"])
                    and inputs == {"source_id": source_id, "chunk_id": expected["chunk_id"]}
                    and sizing.sha_text(variables["chunk_content"]) == expected["chunk_content_sha256"]
                    and pages == expected["physical_pages"], "analysis text, scope or order changed")
        if stage == "checker":
            scopes = self.candidate_chunks[arm, context.source_id]
            require(source is not None and len(scopes) <= sizing.CHECKER_CANDIDATES
                    and not any(row["stage"] == stage and row["source_id"] == context.source_id for row in self.entries)
                    and [row["index"] for row in inputs["candidates"]] == list(range(len(scopes))),
                    "checker candidate count, order or source changed")
            for row, allowed in zip(inputs["candidates"], scopes, strict=True):
                if row["text_unverifiable_visual"] or row.get("context_unreliable"):
                    cited = set(prior.cited_pages(row["locator"]))
                    require(cited and cited.issubset(allowed), "checker requested pages outside its analyzed chunk")

        projection = None
        if pdf and engine == "claude":
            path = prior.transport_path(self.root, arm, stage, count + 1)
            projection = (path, prior.scoped_pdf(pdf, path, set(pages)))
        self.requests[arm, stage] += 1
        attempt = 0

        class AttemptRunner:
            def run_recorded(_, command, prompt, input_hashes):
                nonlocal attempt
                attempt += 1
                try:
                    return self.run_attempt(arm, context, expected, pdf, projection, count + 1, attempt,
                                            command, prompt, input_hashes)
                except prior.RecordingError:
                    raise
                except Exception as error:
                    failure = prior.ComparisonError("provider process or launch recording failed")
                    for attribute in ("stdout", "stderr", "returncode"):
                        if hasattr(error, attribute):
                            setattr(failure, attribute, getattr(error, attribute))
                    raise failure from error

        parser = partial(prior.parse_complete, stage, inputs, options["parser"])
        parser.__module__ = options["parser"].__module__
        parser.__qualname__ = options["parser"].__qualname__
        try:
            result = prior.CALL_PARSED(prompt_file, inputs, **{**options, "runner": AttemptRunner(), "parser": parser})
        except llm.LLMParseError as error:
            self.incomplete_calls.append({"stage": stage, "source_id": context.source_id, "chunk_id": context.chunk_id,
                                          "reason": "parse_repairs_exhausted"})
            raise prior.ComparisonError("frozen model parser repairs exhausted") from error
        if stage == "analyze":
            candidates, _ = result.payload
            self.candidate_chunks.setdefault((arm, context.source_id), []).extend([frozenset(pages)] * len(candidates))
        return result

    def run_attempt(self, arm, context, expected, pdf, projection, logical, attempt, command, prompt, input_hashes):
        stage = context.stage
        engine, model, effort, _ = STAGES[stage]
        budget = self.plan["budget"]
        same_stage = [row for row in self.entries if row["stage"] == stage]
        require(arm == TREATMENT and len(self.entries) < budget["combined_launch_limit"]
                and sum(row["engine"] == engine for row in self.entries) < budget["attempts_by_provider"][engine]
                and len(same_stage) < budget["arms"][arm]["attempts_by_stage"][stage]
                and 1 <= attempt <= 1 + budget["max_repairs_per_request"]
                and sum(row["logical_request"] == logical for row in same_stage) == attempt - 1,
                "approved launch or repair cap exhausted")
        self.verify_journal()
        self.verify()
        verify_files(input_hashes)
        require(command == llm.ENGINE_CONFIGS[engine].command(prompt, model=model, effort=effort),
                "recorded command differs from the approved model or effort")
        if expected is not None:
            require(list(input_hashes.values()) == [expected["input_sha256"]], "outbound analyzed input differs")
        if pdf is not None:
            require(input_hashes.get(str(pdf)) == digest(pdf), "outbound visual input differs")
        if attempt > 1:
            sizing.check_repair(prompt)
        pages = list(context.visual_pdf.requested_pages) if pdf else []
        binary = Path(self.plan["tool_paths"][engine])
        profile = self.plan["transport"]
        env = dict(self.env[engine])
        live = self.root / "live"
        cwd = live / "empty-cli-cwd"
        require(cwd.is_dir() and cwd.resolve() == cwd and not any(cwd.iterdir()), "private CLI cwd changed")
        scoped_path, scoped_sha, images = None, None, []
        if engine == "claude":
            outbound = prompt
            route = "scoped_pdf" if projection else "text"
            if projection:
                scoped_path, scoped_sha = projection
                require(not scoped_path.is_symlink(), "scoped Claude PDF became a symbolic link")
                verify_files({str(scoped_path): scoped_sha})
                outbound = prior.prompt_with_scoped_pdf(prompt, pdf, scoped_path)
            safe = sizing.transport_command(binary, command, scoped_path, model)
            normalized = [arg.replace(str(scoped_path), profile["claude_scope_placeholder"])
                          if scoped_path else arg for arg in safe]
            require(normalized == profile["commands"][stage][route], "Claude argv differs from frozen transport")
            env |= {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(profile["claude_output_tokens"][route])}
            size = sizing.context_probe(sizing.text_prompt_bytes(outbound), len(pages))
            require(size["fits_claude_stdin_and_single_read_screen"], "Claude prompt exceeds frozen size guard")
            if scoped_path:
                projected = task20.max_transport_bytes(size["stdin_bytes"], scoped_path.stat().st_size)
                require(projected <= sizing.API_REQUEST_BYTES, "scoped PDF exceeds frozen Claude transport envelope")
                size["estimated_first_party_request_bytes_with_scoped_pdf"] = projected
        else:
            images = [self.plan["image_pins"][context.source_id][str(page)] for page in pages]
            require(all(Path(item["path"]).resolve() == Path(item["path"]) for item in images),
                    "pinned Codex page did not resolve to its frozen local file")
            verify_files({item["path"]: item["sha256"] for item in images})
            names = [Path(item["path"]).name for item in images]
            outbound = transport.image_prompt(prompt, pdf, pages) if pages else prompt
            size = transport.codex_size(sizing.text_prompt_bytes(outbound), pages, sum(item["bytes"] for item in images))
            require(size["fits"], "Codex outbound prompt or pages exceed frozen context or input guard")
            safe = transport.codex_command(binary, model, effort, names)
            placeholders = {name: f"/task21-approved-image-{index}.png" for index, name in enumerate(names)}
            require([placeholders.get(arg, arg) for arg in safe] == profile["commands"][stage][str(len(pages))],
                    "Codex argv differs from frozen transport")

        row = {"sequence": len(self.entries) + 1, "logical_request": logical, "attempt": attempt, "arm": arm,
               "stage": stage, "engine": engine, "source_id": context.source_id, "chunk_id": context.chunk_id,
               "prompt_sha256": sizing.sha_text(prompt), "provider_prompt_sha256": sizing.sha_text(outbound),
               "requested_physical_pages": pages, "opened_physical_pages": None, "pid": None, "status": "reserved",
               "scoped_pdf": str(scoped_path) if scoped_path else None, "scoped_pdf_sha256": scoped_sha,
               "attached_images": [{"physical_page": page, **image} for page, image in zip(pages if images else (), images, strict=True)],
               "argv_bytes": sizing.check_argv(safe, env), "request_sizing": size,
               "planned_model": model, "planned_effort": effort}
        self.entries.append(row)
        self.persist()

        def started(pid):
            row.update(status="started", pid=pid)
            self.persist()

        print(f"Task 21 launch {row['sequence']}/{budget['combined_launch_limit']} ({engine}, {stage})", flush=True)
        completed = None
        try:
            scratch_dir = (TemporaryDirectory(prefix="task21-codex-", dir="/private/tmp")
                           if engine == "codex" else nullcontext())
            with scratch_dir as scratch:
                if engine == "codex":
                    cwd = Path(scratch)
                if images:
                    for source, name in zip(images, names, strict=True):
                        try:
                            os.link(source["path"], cwd / name, follow_symlinks=False)
                        except OSError as error:
                            if error.errno != errno.EXDEV:
                                raise
                            shutil.copyfile(source["path"], cwd / name)
                    verify_files({str(cwd / name): item["sha256"] for name, item in zip(names, images, strict=True)})
                completed = llm.run_cli(safe, engine=engine, cwd=cwd, env=env, launch=self.launch,
                                        on_start=started, stdin_prompt=outbound)
            if engine == "codex":
                turns, reasons, usage = transport.attest_codex(completed, model)
            else:
                turns, reasons, usage = task20.attest_provider(completed, model, prior.PDF_TURNS if pdf else prior.TEXT_TURNS,
                                                              int(env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"]))
            row.update(status="returned", returncode=completed.returncode, provider_reported_turns=turns,
                       provider_stop_reasons=reasons, provider_reported_output_tokens=usage)
            self.persist()
            return subprocess.CompletedProcess(command, completed.returncode, completed.stdout, completed.stderr)
        except BaseException as error:
            if completed is not None:
                error.stdout, error.stderr, error.returncode = completed.stdout, completed.stderr, completed.returncode
            row.update(status="stopped", error_type=type(error).__name__)
            self.persist()
            raise


def pipeline_settings():
    stages = {"": "analyze", "checker_": "checker", "arbiter_": "arbiter", "quote_visual_": "visual_verifier",
              "evidence_": "shared_evidence"}
    return {prefix + key: setting for prefix, name in stages.items()
            for key, setting in zip(("engine", "model", "effort"), MODELS[name], strict=True)}


def run_treatment(root, sources, frames, dispatcher):
    output = root / "live" / TREATMENT
    context = task20.RecordingContext(TREATMENT, output / "model-records", "run")
    routed_call = partial(dispatcher.call_parsed, TREATMENT)
    recorded_provider_output = llm._provider_output

    def frozen_snapshot(source, work_dir, *, text_layout):
        require(text_layout == TREATMENT and work_dir == output / "work" / TREATMENT,
                "pipeline snapshot route differs")
        return frames[source.source_id]

    def normalize_provider_usage(engine, stdout, **options):
        brief, usage, cost, error = recorded_provider_output(engine, stdout, **options)
        if engine == "codex" and isinstance(usage, dict) and not any(usage.values()):
            usage = None
        return brief, usage, cost, error

    # The experiment process alone adds Terra to the stock recorder's allowlist.
    with (patch.object(run, "create_snapshot", frozen_snapshot),
          patch.object(run, "call_parsed", routed_call), patch.object(llm, "call_parsed", routed_call),
          patch.object(llm, "_provider_output", normalize_provider_usage),
          patch.object(llm, "CODEX_MODELS", (*llm.CODEX_MODELS, TERRA)),
          patch.object(llm, "_default_runner", prior.checker_control.forbidden_runner)):
        _, _, run_dir = run.run_pipeline(sources=sources, run_id=TREATMENT, out_root=output, runner=dispatcher,
                                         checker_context=False, evidence_gate=True, context=context,
                                         text_layout=TREATMENT, **pipeline_settings())
        require(not dispatcher.incomplete_calls, "incomplete model judgment before reconciliation")
        source_output = run_dir / "output.csv"
        engine, model, effort = MODELS["reconcile_scope"]
        require(MODELS["reconcile_nearleaf"] == (engine, model, effort), "reconciliation settings disagree")
        result = reconcile.run_reconcile([source_output], near_leaf=True, engine=engine, model=model,
                                         effort=effort, runner=dispatcher, context=context)
        require(not dispatcher.incomplete_calls, "incomplete model judgment before publication")
    attempts = read_json(context.record_dir / "index.json")["attempts"]
    dispatcher.verify_journal()
    require(len(attempts) == len(dispatcher.entries), "model attempt records differ from the launch journal")
    for entry, index in zip(dispatcher.entries, attempts, strict=True):
        saved = read_json(context.record_dir / index["file"])
        require(all(entry[key] == index[key] == saved[key] for key in ("stage", "source_id", "chunk_id", "attempt"))
                and sizing.sha_text(saved["full_prompt"]) == entry["prompt_sha256"]
                and saved["status"] in {"success", "parse_error"} and entry["status"] == "returned",
                "recorded model attempt identity, prompt or state differs")
    require(dispatcher.requests[TREATMENT, "analyze"] == 70, "the treatment missed a frozen analysis input")
    reconcile.write_outputs(result, output / "reconciled", [source_output])
    path = output / "reconciled/results.json"
    validated = rc.load_results(path.read_text(encoding="utf-8"))
    require({document.source_id for document in validated.documents} == {source.source_id for source in sources},
            "authoritative result lacks a source in the frozen cohort")
    return digest(path)


def billing_preflight(root, plan, plan_sha, approval_sha, env):
    binaries = {engine: Path(plan["tool_paths"][engine]) for engine in env}
    check = prior.checker_control.check_concurrency
    check(binaries["codex"])
    _, claude_account = prior.billing_preflight(root, plan, plan_sha, approval_sha, env["claude"])
    with TemporaryDirectory(prefix="task21-codex-account-", dir="/private/tmp") as cwd:
        account, models, limits = transport.codex_account(binaries["codex"], env["codex"], cwd)
        codex = transport.verify_codex_account(account, models, limits, {SOL: {"high", "medium"}, TERRA: {"high"}})
        current = subprocess.run([str(binaries["codex"]), "--version"], cwd=cwd, env=env["codex"],
                                 capture_output=True, text=True, check=True, timeout=10)
        require(current.stdout.strip() == f"codex-cli {transport.CODEX_VERSION}", "Codex CLI version changed")
    receipt_path = root / "mixed-provider-billing-preflight.json"
    atomic_json(receipt_path, {"plan_sha256": plan_sha, "approval_sha256": approval_sha,
                               "checked_at": datetime.now(timezone.utc).isoformat(), "codex": codex,
                               "claude_subreceipt_sha256": digest(root / "billing-preflight.json"),
                               "environment_overrides_removed": True, "model_launches": 0, "billing": BILLING})
    return digest(receipt_path), claude_account


def run_comparison(root, plan_sha, approval_sha):
    require(not (root / "live").exists(), "mixed-provider treatment already started")
    plan = verify_plan(root, plan_sha)
    verify_approval(root, plan, plan_sha, approval_sha)
    # Use the same cross-control dispatch lock as the prior comparison wrappers.
    with prior.dispatch_lock(root.parent):
        live = root / "live"
        require(not live.exists(), "mixed-provider treatment already started")
        env = {"claude": task20.dispatch_env(), "codex": transport.codex_env()}
        receipt, claude_account = billing_preflight(root, plan, plan_sha, approval_sha, env)
        sources = ingest.load_sources(task21.CANONICAL_ROOT / task20.SELECTED)
        require([source.source_id for source in sources] == [row["source_id"] for row in plan["selected_sources"]],
                "source order changed before execution")
        live.mkdir(mode=0o700)
        prior.sync_directory(root)
        (live / "empty-cli-cwd").mkdir(mode=0o700)
        work_pins = {}

        def before_launch():
            verify_plan(root, plan_sha, full=False)
            verify_approval(root, plan, plan_sha, approval_sha)
            check = prior.checker_control.check_concurrency
            for engine in env:
                check(Path(plan["tool_paths"][engine]))
            prior.checker_control.check_managed_settings(env["claude"])
            verify_files(work_pins | {str(root / "mixed-provider-billing-preflight.json"): receipt})
            require(task20.dispatch_env() == env["claude"] and transport.codex_env() == env["codex"]
                    and prior.checked_billing_profile(env["claude"]) == claude_account,
                    "provider subscription configuration changed")

        dispatcher = Dispatcher(root, plan, before_launch, env)
        state = {"status": "started", "plan_sha256": plan_sha, "completed_arms": [],
                 "authoritative_result_digests": {}, "historical_baseline_model_launches": 0}
        atomic_json(live / "outcome.json", state)
        try:
            common, template = sizing.analyze_template()
            frames, offset = {}, 0
            for source, frozen in zip(sources, plan["arm_sources"][TREATMENT], strict=True):
                frame = ingest.create_snapshot(source, live / TREATMENT / "work" / TREATMENT, text_layout=TREATMENT)
                require(sizing.describe_analyze(frame, root, TREATMENT, common, template, offset) == frozen,
                        "materialized treatment snapshot differs from the mixed-provider freeze")
                frames[source.source_id] = frame
                offset += len(frozen["chunks"])
                for path in (frame.snapshot_text_path, frame.pdf_snapshot_text_path,
                             frame.native_source_path, frame.pdf_native_path):
                    work_pins[str(path)] = digest(path)
            state["authoritative_result_digests"][TREATMENT] = run_treatment(root, sources, frames, dispatcher)
            state["completed_arms"] = [TREATMENT]
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="stopped", error_type=type(error).__name__)
            if isinstance(error, prior.ComparisonError):
                state["stop_reason"] = str(error)
            raise
        finally:
            state["incomplete_calls"] = dispatcher.incomplete_calls
            state["launch_reservations"] = len(dispatcher.entries)
            state["launch_reservations_by_stage"] = Counter(entry["stage"] for entry in dispatcher.entries)
            state["launch_reservations_by_provider"] = Counter(entry["engine"] for entry in dispatcher.entries)
            atomic_json(live / "outcome.json", state)
    return state


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    commands.add_parser("plan").add_argument("--replace-unapproved-plan-sha256")
    for action in ("verify", "receipt", "preflight", "live"):
        handler = commands.add_parser(action)
        handler.add_argument("--plan-sha256", required=True)
        if action == "receipt":
            handler.add_argument("--authorization-text", required=True, type=Path)
        if action in {"preflight", "live"}:
            handler.add_argument("--approval-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "plan" and not ROOT.exists():
            prior.private_root(ROOT.parent)
            ROOT.mkdir(mode=0o700)
        root = prior.private_root(ROOT)
        with task21.experiment_profile():
            if args.action == "plan":
                if args.replace_unapproved_plan_sha256:
                    replace_unapproved_plan(root, args.replace_unapproved_plan_sha256)
                plan = build_plan(root)
                print(json.dumps({"plan_sha256": digest(root / PLAN), "budget": plan["budget"], "model_launches": 0}))
            elif args.action == "verify":
                plan = verify_plan(root, args.plan_sha256)
                print(json.dumps({"plan_sha256": args.plan_sha256, "budget": plan["budget"], "model_launches": 0}))
            elif args.action == "receipt":
                print(save_approval(root, args.plan_sha256, args.authorization_text.read_text(encoding="utf-8")))
            elif args.action == "preflight":
                plan = verify_plan(root, args.plan_sha256)
                verify_approval(root, plan, args.plan_sha256, args.approval_sha256)
                env = {"claude": task20.dispatch_env(), "codex": transport.codex_env()}
                receipt, _ = billing_preflight(root, plan, args.plan_sha256, args.approval_sha256, env)
                print(json.dumps({"billing_preflight_sha256": receipt, "model_launches": 0}))
            else:
                state = run_comparison(root, args.plan_sha256, args.approval_sha256)
                print(json.dumps(state, sort_keys=True))
    except prior.ComparisonError as error:
        print(f"Task 21 mixed-provider control stopped: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, task20.RecordingError, subprocess.SubprocessError) as error:
        print(f"Task 21 mixed-provider control stopped with {type(error).__name__}. Review private records.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
