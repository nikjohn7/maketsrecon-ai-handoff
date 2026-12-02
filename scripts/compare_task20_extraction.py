"""Freeze and verify a 105-source offline plan and run a separately approved Task 20 comparison."""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from functools import partial
from importlib.metadata import version
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "src"), str(REPO)]

from marketsrecon import ingest, llm, provenance, reconcile, results as rc, run
from marketsrecon.llm_watchdog import WATCHDOG_LIMITS
from marketsrecon.recording import RecordingContext, RecordingError, atomic_json
from scripts import compare_task18_extraction as prior, task20_adjudication as review, task20_sizing as sizing
from scripts.recorded_control import digest, read_json

ARMS = sizing.ARMS
CANONICAL_ROOT = sizing.PRIVATE / "task20/20261202-whole-document-comparison-v1"
BRIEF = REPO / "tasks/20-whole-document-extraction.md"
PLAN = "comparison-plan.json"
AUDIT = "all-105-dry-run.json"
APPROVAL = "user-authorization.json"
RUBRIC = "blinded-adjudication-rubric.md"
SELECTED = "sources.csv"
CLAUDE_CLI_VERSION = "2.1.332"
CONDITIONAL_LIMITS = {
    "arbiter": 20, "visual_verifier": 20, "shared_evidence": 10, "reconcile_scope": 1, "reconcile_nearleaf": 15,
}
CLAUDE_ENV = {
    **prior.TRANSPORT_ENV,
    "DISABLE_AUTOUPDATER": "1",
    "CLAUDE_CODE_DISABLE_ULTRATHINK": "1",
}
require = prior.require


def frozen_code():
    return {str(path): digest(path) for path in (
        Path(__file__), Path(sizing.__file__), Path(review.__file__), Path(prior.__file__),
        Path(prior.checker_control.__file__), REPO / "scripts/recorded_control.py",
    )}


def executable(name):
    configured = shutil.which(name)
    require(configured is not None, f"local executable {name} is missing")
    path = Path(configured).resolve(strict=True)
    require(path.is_file() and os.access(path, os.X_OK), f"cannot pin local executable {name}")
    return path


def dispatch_env():
    return prior.checker_control.process_env() | CLAUDE_ENV


def transport_profile(binary):
    placeholder = Path("/task20-approved-scope.pdf")
    commands = {}
    for stage, (model, effort, _) in sizing.STAGES.items():
        logical_command = prior.base_command("", model, effort)
        commands[stage] = {
            name: sizing.transport_command(binary, logical_command, scoped, model)
            for name, scoped in (("text", None), ("scoped_pdf", placeholder))
        }
    env = dispatch_env()
    return {
        "command_templates": commands,
        "scope_placeholder": str(placeholder),
        "maximum_template_argv_bytes": max(sizing.check_argv(command, env) for routes in commands.values()
                                          for command in routes.values()),
        "cli_version": CLAUDE_CLI_VERSION,
        "host_arg_max_bytes": os.sysconf("SC_ARG_MAX"),
        "env": CLAUDE_ENV,
        "output_env": {"text": str(sizing.TEXT_OUTPUT_TOKENS), "scoped_pdf": str(sizing.VISUAL_OUTPUT_TOKENS)},
        "input": "exact request sent as UTF-8 stdin; no prompt in argv",
        "output": "stream-json with partial messages and required terminal result and generation reason",
        "startup_stall_seconds": WATCHDOG_LIMITS["claude"][0],
        "inactivity_stall_seconds": WATCHDOG_LIMITS["claude"][1],
        "text_cli_turn_cap": prior.TEXT_TURNS,
        "pdf_cli_turn_cap": prior.PDF_TURNS,
    }


def budget(arms):
    stages = {}
    for arm, frames in arms.items():
        analyze = sum(len(frame["chunks"]) for frame in frames)
        logical = {"analyze": analyze, "checker": len(frames), **CONDITIONAL_LIMITS}
        limits = {stage: count * (1 + prior.REPAIRS) for stage, count in logical.items()}
        stages[arm] = {"logical_requests": logical, "attempts_by_stage": limits,
                       "launch_limit": sum(limits.values()),
                       "expected_mandatory_initial_launches": analyze + len(frames)}
    return {"arms": stages, "max_repairs_per_request": prior.REPAIRS,
            "combined_launch_limit": sum(item["launch_limit"] for item in stages.values())}


def source_row(source, frame, pins):
    def input_ref(path):
        canonical = str(path.resolve(strict=True))
        return {"path": canonical, "sha256": pins[canonical]}

    return {
        "source_id": source.source_id, "firm": source.firm, "title": source.source, "url": source.url,
        "markdown": input_ref(source.local_path), "pdf": input_ref(source.pdf_path),
        "text_sha256": frame[0]["text_sha256"], "rendered_chars": frame[2], "rendered_utf8_bytes": frame[3],
    }


def publish_sources(path, selected):
    with path.open("x", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("firm", "source", "url", "local_file", "pdf_file"))
        writer.writerows((row["firm"], row["title"], row["url"], row["markdown"]["path"], row["pdf"]["path"])
                         for row in selected)


def projected_size(pdf, pages, destination):
    prior.scoped_pdf(pdf, destination, set(pages))
    size = destination.stat().st_size
    destination.unlink()
    return size


def max_transport_bytes(stdin_bytes, pdf_bytes):
    # Escaped text allowance plus a base64 size allowance for a local scoped PDF.
    # Claude's actual request uses its own tool protocol and image encoding.
    return 6 * stdin_bytes + (4 * pdf_bytes + 2) // 3 + 200_000


def measure_frame(root, sources, identity, selected_ids, archived):
    common, template = sizing.analyze_template()
    all_rows = []
    arms_for_sample = {arm: [] for arm in ARMS}
    all_counts = {arm: Counter() for arm in ARMS}
    part_count_histogram = Counter()
    max_part_chars = {arm: 0 for arm in ARMS}
    max_part_chars_selected = {arm: 0 for arm in ARMS}
    max_analyze = {arm: Counter() for arm in ARMS}
    scope_sizes = Counter()
    with TemporaryDirectory(prefix=".task20-offline-ingest-", dir=root) as scratch_name:
        scratch = Path(scratch_name)
        for position, source in enumerate(sources, 1):
            source_id = source.source_id
            selected = source_id in selected_ids
            snapshots = {
                arm: ingest.create_snapshot(source, scratch / arm, text_layout=arm)
                for arm in ARMS
            }
            frames = {
                arm: sizing.describe_analyze(
                    snapshots[arm], root, arm, common, template,
                    sum(len(item["chunks"]) for item in arms_for_sample[arm]) if selected else 0,
                )
                for arm in ARMS
            }
            prior.verify_pair({prior.ARMS[0]: [frames[ARMS[0]]], prior.ARMS[1]: [frames[ARMS[1]]]})
            row = {"source_id": source_id, "in_comparison": selected,
                   "rendered_chars": identity[source_id][2], "rendered_utf8_bytes": identity[source_id][3]}
            require(frames[ARMS[0]]["text_snapshot_sha256"] == identity[source_id][0]["text_sha256"],
                    "captured Markdown snapshot differs from the selection frame")
            fixed_visual = [chunk for chunk in frames[ARMS[0]]["chunks"] if chunk["physical_pages"]]
            visual_pdf = snapshots[ARMS[0]].pdf_native_path
            scoped_sizes = {
                tuple(item["physical_pages"]): projected_size(visual_pdf, item["physical_pages"], scratch / "projected.pdf")
                for item in fixed_visual
            }
            all_pages = tuple(frames[ARMS[0]]["selected_physical_pages"])
            if all_pages and all_pages not in scoped_sizes:
                scoped_sizes[all_pages] = projected_size(visual_pdf, all_pages, scratch / "projected.pdf")
            scope_sizes["max_pages_in_analyze_request"] = max(
                [scope_sizes["max_pages_in_analyze_request"], *(len(chunk["physical_pages"]) for chunk in fixed_visual)]
            )
            scope_sizes["max_pages_in_checker_scope"] = max(scope_sizes["max_pages_in_checker_scope"], len(all_pages))
            scope_sizes["max_scoped_pdf_bytes"] = max([scope_sizes["max_scoped_pdf_bytes"], *scoped_sizes.values()])
            row["scoped_pdf_transport"] = [{"physical_pages": list(pages), "projected_file_bytes": size}
                                           for pages, size in scoped_sizes.items()]
            row["arms"] = {}
            expected = ceil(identity[source_id][2] * archived["text_only_proposals_per_10k_snapshot_chars"]["median"] / 10_000)
            expected += ceil(archived["analyze"]["visual"]["max_candidates"] * len(all_pages) / 5)
            for arm, frame in frames.items():
                if selected:
                    arms_for_sample[arm].append(frame)
                text_chunks = [chunk for chunk in frame["chunks"] if chunk["current_range"] is not None]
                all_counts[arm].update({"text_analyze": len(text_chunks), "visual_analyze": len(fixed_visual),
                                        "physical_pages": frame["physical_page_count"], "flagged_pages": len(all_pages)})
                if arm == "whole_document":
                    part_count_histogram[len(text_chunks)] += 1
                if selected:
                    all_counts[arm].update({"selected_text_analyze": len(text_chunks),
                                            "selected_visual_analyze": len(fixed_visual)})
                for chunk in frame["chunks"]:
                    route = "visual" if chunk["physical_pages"] else "text"
                    probe = chunk["request_probes"]["full_ledger_and_repair"]
                    if chunk["current_range"] is not None:
                        start, end = chunk["current_range"]
                        max_part_chars[arm] = max(max_part_chars[arm], end - start)
                        if selected:
                            max_part_chars_selected[arm] = max(max_part_chars_selected[arm], end - start)
                    else:
                        estimate = max_transport_bytes(probe["stdin_bytes"], scoped_sizes[tuple(chunk["physical_pages"])])
                        scope_sizes["max_analyze_estimated_api_request_bytes"] = max(
                            scope_sizes["max_analyze_estimated_api_request_bytes"], estimate,
                        )
                        require(estimate <= sizing.API_REQUEST_BYTES, "a scoped analyze estimate exceeds the API envelope")
                    require(probe["fits_claude_stdin_and_single_read_screen"],
                            "an actual analyze scope exceeds the frozen transport or context size")
                    max_analyze[arm][route + "_max_initial_prompt_bytes"] = max(
                        max_analyze[arm][route + "_max_initial_prompt_bytes"],
                        chunk["request_probes"]["initial"]["stdin_bytes"],
                    )
                    max_analyze[arm][route + "_max_capped_ledger_and_repair_bytes"] = max(
                        max_analyze[arm][route + "_max_capped_ledger_and_repair_bytes"], probe["stdin_bytes"],
                    )
                row["arms"][arm] = {"analyze": frame}
                checker = row["arms"][arm]["checker_probes"] = sizing.describe_checker(
                    snapshots[arm], frame, root, arm, min(max(40, expected), sizing.CHECKER_CANDIDATES),
                )
                for variants in checker.values():
                    if "visual" in variants:
                        probe = variants["visual"]["full_ledger_and_repair"]
                        probe["estimated_first_party_request_bytes_with_scoped_pdf"] = max_transport_bytes(
                            probe["stdin_bytes"], scoped_sizes[all_pages])
            all_rows.append(row)
            for layout in ARMS:
                shutil.rmtree(scratch / layout / source_id)
            if position % 15 == 0 or position == len(sources):
                print(f"Offline Task 20 dry run measured {position}/{len(sources)} sources.", flush=True)
    return arms_for_sample, {
        "sources": all_rows, "population_totals": all_counts, "whole_document_text_part_counts": part_count_histogram,
        "longest_text_part_chars": max_part_chars, "longest_selected_text_part_chars": max_part_chars_selected,
        "maximums_by_arm_and_route": max_analyze, "pdf_scope_summary": scope_sizes,
        "largest_population_part_reply_probes": sizing.stress_output(max_part_chars["whole_document"], archived),
        "largest_selected_part_reply_probes": sizing.stress_output(max_part_chars_selected["whole_document"], archived),
    }


def build_plan(root):
    require(not any((root / path).exists() for path in (PLAN, AUDIT, SELECTED, RUBRIC, "live")),
            "private destination already holds a plan or live marker")
    with sizing.offline() as calls:
        sources, frame_pins, identity = sizing.load_frame(sizing.FRAME, 105)
        historical, archived_pins = {}, {}
        for task, path, count in zip(("14", "18"), sizing.HISTORICAL_FRAMES, (6, 2), strict=True):
            _, pins, historical[task] = sizing.load_frame(path, count)
            archived_pins.update(pins)
        archived = sizing.count_archived_records(historical, archived_pins)
        selection, selection_notes = sizing.select_sample(sources, identity, list(historical.items()))
        selected = [source_row(source, identity[source.source_id], frame_pins) for source in selection]
        tools = {name: str(executable(name)) for name in ("claude", "pdftoppm", "tesseract")}
        tool_hashes = {path: digest(Path(path)) for path in tools.values()}
        code = provenance.collect()
        require(code["commit"] != "unknown" and code["dirty"] is not None,
                "cannot identify product checkout and code provenance")
        scripts = frozen_code()
        transport = transport_profile(Path(tools["claude"]))
        prior.checker_control.check_managed_settings(dispatch_env())
        arms, report = measure_frame(root, sources, identity, {row["source_id"] for row in selected}, archived)
        prior.checker_control.verify_files(frame_pins | archived_pins | tool_hashes | scripts)
        require(provenance.file_hashes() == code["files"], "product implementation changed during planning")
    report.update(schema_version=1, source_list_sha256=frame_pins[str(sizing.FRAME.resolve())],
                  cohort_selection=selection_notes, archival_sizing_observations=archived,
                  offline_subprocesses=dict(calls), model_launches=0)
    atomic_json(root / AUDIT, report)
    publish_sources(root / SELECTED, selected)
    (root / RUBRIC).write_text(review.RUBRIC, encoding="utf-8")
    conventions_sha256 = digest(run.CONVENTIONS_FILE)
    plan = {
        "schema_version": 1, "private_root": str(root),
        "checkout_commit_at_planning": code["commit"], "product_files": code["files"],
        "implementation_sha256": code["implementation"], "comparison_files": scripts,
        "input_files": frame_pins | archived_pins, "tool_paths": tools, "tool_sha256": tool_hashes,
        "cli_binary": tools["claude"], "cli_binary_sha256": tool_hashes[tools["claude"]],
        "arm_order": list(ARMS), "selected_sources": selected, "arm_sources": arms,
        "transport": transport, "budget": budget(arms), "billing": prior.BILLING,
        "stage_settings": {stage: {"engine": "claude", "model": model, "effort": effort,
                                   "prompt_sha256": digest(path)}
                           for stage, (model, effort, path) in sizing.STAGES.items()},
        "all_source_report_sha256": digest(root / AUDIT), "selected_sources_csv_sha256": digest(root / SELECTED),
        "rubric_sha256": digest(root / RUBRIC), "conventions_sha256": conventions_sha256,
        "policy": {"checker_context": False, "shared_evidence": True, "near_leaf_reconciliation": True,
                   "companion_groups": False, "summaries": False, "per_range_prose_evidence": True,
                   "pdf_implementation_version": version("pypdfium2"),
                   "max_memo_bytes": sizing.LEDGER_BYTES, "max_checker_candidates": sizing.CHECKER_CANDIDATES,
                   "max_escaped_repair_response_bytes": sizing.REPAIR_RESPONSE_JSON_BYTES,
                   "max_escaped_repair_error_bytes": sizing.REPAIR_ERROR_JSON_BYTES,
                   "max_transport_stdin_bytes": sizing.STDIN_BYTES,
                   "published_cli_stdin_max_bytes": sizing.CLAUDE_STDIN_BYTES,
                   "published_first_party_messages_request_max_bytes": sizing.API_REQUEST_BYTES,
                   "published_claude_model_context_tokens": sizing.CLAUDE_CONTEXT,
                   "published_claude_model_max_output_tokens": sizing.TEXT_OUTPUT_TOKENS,
                   "published_production_openai_context_tokens": 1_050_000,
                   "published_production_openai_max_input_tokens": 922_000,
                   "published_production_openai_max_output_tokens": 128_000,
                   "local_codex_context_window": 500_000, "local_codex_effective_percentage": 95,
                   "local_codex_explicit_max_output_tokens": None},
        "capacity_assumptions": {
            "input_screen": "one token per UTF-8 prompt byte with 40000 tokens for CLI framing and full output reserve",
            "visual": "5000 estimated tokens per requested page per estimated read, plus output reserve, with no claim of the CLI opening the requested pages",
            "checker_cap": "synthetic 1400-byte rows; near-cap candidate/repair/visual combinations may fail the dynamic context or stdin guard",
            "reply": "visible JSON token estimates at 2.5 bytes/token, separate empirical total output estimates including reasoning; dense cases may exceed the CLI limit",
        },
        "provider_documentation": sizing.SOURCES,
        "production_default_differences": {
            "analyze": "codex/gpt-6.2-sol/high",
            "visual_verifier": "codex/gpt-6-luna/high",
        },
        "model_launches_in_plan": 0,
    }
    atomic_json(root / PLAN, plan)
    return plan


def load_plan(root, plan_sha):
    path = root / PLAN
    require(path.is_file() and not path.is_symlink() and digest(path) == plan_sha, "comparison plan digest mismatch")
    saved = read_json(path)
    require(saved["schema_version"] == 1 and saved["private_root"] == str(root)
            and saved["arm_order"] == list(ARMS) and saved["model_launches_in_plan"] == 0,
            "comparison plan scope mismatch")
    return saved


def verify_plan(root, plan_sha, *, full=True):
    value = load_plan(root, plan_sha)
    require(version("pypdfium2") == value["policy"]["pdf_implementation_version"],
            "pypdfium2 version differs from the frozen plan")
    pins = (value["input_files"] if full else {}) | value["comparison_files"] | value["tool_sha256"]
    for row in value["selected_sources"]:
        for route in ("markdown", "pdf"):
            pins[row[route]["path"]] = row[route]["sha256"]
    pins.update({
        str(root / AUDIT): value["all_source_report_sha256"],
        str(root / SELECTED): value["selected_sources_csv_sha256"],
        str(root / RUBRIC): value["rubric_sha256"],
    })
    prior.checker_control.verify_files(pins)
    require(provenance.file_hashes() == value["product_files"]
            and provenance.implementation_hash(value["product_files"]) == value["implementation_sha256"]
            and transport_profile(Path(value["cli_binary"])) == value["transport"],
            "production implementation or Claude transport differs from the frozen plan")
    return value


def approval_scope(root, plan, plan_sha):
    return prior.authorization_scope(root, plan, plan_sha)


def verify_approval(root, plan, plan_sha, approval_sha):
    path = root / APPROVAL
    require(path.is_file() and not path.is_symlink() and digest(path) == approval_sha,
            "explicit approval of this plan digest is required")
    value = read_json(path)
    require(all(value.get(key) == expected for key, expected in approval_scope(root, plan, plan_sha).items())
            and bool(value.get("user_authorization", "").strip())
            and bool(value.get("credits_disabled_confirmation", "").strip())
            and f"Task 20 live approval SHA-256 `{approval_sha}`" in BRIEF.read_text(encoding="utf-8"),
            "recorded user approval differs or its task-brief receipt is absent")


def record_approval(root, plan_sha, authorization, credits_disabled):
    plan = verify_plan(root, plan_sha)
    require(authorization.strip() and credits_disabled.strip() and not (root / "live").exists(),
            "exact user approval and current disabled-credit confirmation are required")
    path = root / APPROVAL
    value = {**approval_scope(root, plan, plan_sha), "recorded_at": datetime.now(timezone.utc).isoformat(),
             "user_authorization": authorization, "credits_disabled_confirmation": credits_disabled}
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False, sort_keys=True, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    return digest(path)


def stop_reasons(stdout):
    reasons = []
    for line in stdout.split("\n"):
        if not line.strip():
            continue
        event = json.loads(line)
        require(not (event.get("type") == "system" and event.get("subtype") == "compact_boundary"),
                "provider compacted comparison evidence during the session")
        event = event.get("event", {}) if event.get("type") == "stream_event" else event
        if event.get("type") == "message_delta":
            reason = event.get("delta", {}).get("stop_reason")
        elif event.get("type") == "assistant":
            reason = event.get("message", {}).get("stop_reason")
        else:
            reason = event.get("stop_reason")
        if isinstance(reason, str):
            reasons.append(reason)
    return reasons


def attest_provider(process, model, turns_cap, per_turn_output):
    result = llm.claude_result(process.stdout)
    reasons = stop_reasons(process.stdout)
    require(not ({"max_tokens", "model_context_window_exceeded", "length"} & set(reasons)),
            "provider generation was truncated at its output or context limit")
    require(process.returncode == 0 and isinstance(result, dict) and result.get("type") == "result"
            and result.get("is_error") is False and not result.get("permission_denials")
            and isinstance(result.get("modelUsage"), dict) and set(result["modelUsage"]) == {model}
            and type(result.get("num_turns")) is int and 1 <= result["num_turns"] <= turns_cap
            and bool(reasons) and reasons[-1] in {"end_turn", "stop_sequence"},
            "missing approved model, turn, tool scope or complete generation attestation")
    usage = (result.get("usage") or {}).get("output_tokens")
    require(usage is None or (type(usage) is int and 0 <= usage <= result["num_turns"] * per_turn_output),
            "provider-reported output tokens exceed the frozen generation reserve")
    return result["num_turns"], reasons, usage


class Dispatcher(prior.Dispatcher):
    """Reuse Task 18's parser and per-source controls with a watched stdin transport."""

    def _call_parsed(self, arm, prompt_file, inputs, **options):
        stage = options["context"].stage
        if stage == "checker":
            require(len(inputs["candidates"]) <= sizing.CHECKER_CANDIDATES,
                    "checker candidate count exceeded the frozen limit")
        return super()._call_parsed(arm, prompt_file, inputs, **options)

    def run_attempt(self, arm, context, expected, pdf, projection, logical, attempt, command, prompt, input_hashes):
        stage = context.stage
        model, effort, _ = sizing.STAGES[stage]
        limits = self.plan["budget"]
        arm_caps = limits["arms"][arm]
        require(1 <= attempt <= 1 + limits["max_repairs_per_request"]
                and len(self.entries) < limits["combined_launch_limit"]
                and sum(row["arm"] == arm for row in self.entries) < arm_caps["launch_limit"]
                and sum(row["arm"] == arm and row["stage"] == stage for row in self.entries)
                    < arm_caps["attempts_by_stage"][stage], "approved launch reservation cap exhausted")
        self.verify_journal()
        self.verify()
        prior.checker_control.verify_files(input_hashes)
        require(command == prior.base_command(prompt, model, effort), "recorded command differs from approved settings")
        if expected is not None:
            require(list(input_hashes.values()) == [expected["input_sha256"]], "outbound analyzed input differs")
        if pdf is not None:
            require(input_hashes.get(str(pdf)) == digest(pdf), "outbound visual PDF input differs")
        if attempt > 1:
            sizing.check_repair(prompt)
        if projection:
            scoped_path, scoped_digest = projection
            require(not scoped_path.is_symlink() and digest(scoped_path) == scoped_digest,
                    "scoped PDF changed before the launch")
            outbound_prompt = prior.prompt_with_scoped_pdf(prompt, pdf, scoped_path)
        else:
            scoped_path, scoped_digest, outbound_prompt = None, None, prompt

        route = "scoped_pdf" if scoped_path else "text"
        safe = sizing.transport_command(self.binary, command, scoped_path, model)
        env = self.env | {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": self.plan["transport"]["output_env"][route]}
        normalized = [arg.replace(str(scoped_path), self.plan["transport"]["scope_placeholder"])
                      if scoped_path else arg for arg in safe]
        require(normalized == self.plan["transport"]["command_templates"][stage][route],
                "provider argv differs from the frozen transport command")
        argv_bytes = sizing.check_argv(safe, env)
        pages = list(context.visual_pdf.requested_pages) if pdf else []
        size = sizing.context_probe(sizing.text_prompt_bytes(outbound_prompt), len(pages))
        require(size["fits_claude_stdin_and_single_read_screen"],
                "actual outbound prompt exceeds the frozen stdin or context size")
        if scoped_path:
            size["estimated_first_party_request_bytes_with_scoped_pdf"] = max_transport_bytes(
                size["stdin_bytes"], scoped_path.stat().st_size)
            require(size["estimated_first_party_request_bytes_with_scoped_pdf"] <= sizing.API_REQUEST_BYTES,
                    "scoped PDF transport exceeds the frozen first-party request sizing limit")
        cwd = self.root / "live/empty-cli-cwd"
        require(cwd.is_dir() and cwd.resolve() == cwd and not any(cwd.iterdir()), "private CLI working directory changed")

        row = {
            "sequence": len(self.entries) + 1, "logical_request": logical, "attempt": attempt,
            "arm": arm, "stage": stage, "source_id": context.source_id, "chunk_id": context.chunk_id,
            "prompt_sha256": sizing.sha_text(prompt), "provider_prompt_sha256": sizing.sha_text(outbound_prompt),
            "requested_physical_pages": pages, "opened_physical_pages": None, "pid": None, "status": "reserved",
            "scoped_pdf": str(scoped_path) if scoped_path else None, "scoped_pdf_sha256": scoped_digest,
            "argv_bytes": argv_bytes, "request_sizing": size, "planned_model": model, "planned_effort": effort,
        }
        self.entries.append(row)
        self.persist()

        def started(pid):
            row.update(status="started", pid=pid)
            self.persist()

        print(f"Task 20 launch {row['sequence']}/{limits['combined_launch_limit']} ({arm}, {stage})", flush=True)
        completed = None
        try:
            completed = llm.run_cli(safe, engine="claude", cwd=cwd, env=env, launch=self.launch,
                                    on_start=started, stdin_prompt=outbound_prompt)
            turns, reasons, usage = attest_provider(
                completed, model, prior.PDF_TURNS if pdf else prior.TEXT_TURNS, int(env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"]),
            )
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


def run_arm(root, arm, sources, frames, dispatcher):
    output = root / "live" / arm
    context = RecordingContext(arm, output / "model-records", "run")
    routed_call = partial(dispatcher.call_parsed, arm)

    def frozen_snapshot(source, work_dir, *, text_layout):
        require(text_layout == arm and work_dir == output / "work" / arm, "pipeline snapshot route drifted")
        return frames[source.source_id]

    with (patch.object(prior, "MEMORY_BYTES", sizing.LEDGER_BYTES),
          patch.object(run, "create_snapshot", frozen_snapshot),
          patch.object(run, "call_parsed", routed_call),
          patch.object(llm, "call_parsed", routed_call),
          patch.object(llm, "_default_runner", prior.checker_control.forbidden_runner)):
        _, _, run_dir = run.run_pipeline(sources=sources, run_id=arm, out_root=output, runner=dispatcher,
                                         checker_context=False, evidence_gate=True, context=context,
                                         text_layout=arm, **prior.pipeline_settings())
        require(not dispatcher.incomplete_calls, "model parser repairs exhausted before complete publication")
        source_output = run_dir / "output.csv"
        result = reconcile.run_reconcile([source_output], near_leaf=True, engine="claude", model=prior.OPUS,
                                         effort="medium", runner=dispatcher, context=context)
        require(not dispatcher.incomplete_calls, "downstream parser repairs exhausted before complete publication")
        reconcile.write_outputs(result, output / "reconciled", [source_output])
    attempts = read_json(context.record_dir / "index.json")["attempts"]
    reservations = [item for item in dispatcher.entries if item["arm"] == arm]
    require(len(attempts) == len(reservations), "model attempts differ from journal reservations")
    for entry, indexed in zip(reservations, attempts, strict=True):
        recorded = read_json(context.record_dir / indexed["file"])
        require(all(entry[key] == indexed[key] == recorded[key] for key in ("stage", "source_id", "chunk_id", "attempt"))
                and sizing.sha_text(recorded["full_prompt"]) == entry["prompt_sha256"]
                and recorded["status"] in {"success", "parse_error"} and entry["status"] == "returned",
                "model attempt identity or status differs from the dispatch journal")
    require(dispatcher.requests[arm, "analyze"]
            == dispatcher.plan["budget"]["arms"][arm]["logical_requests"]["analyze"],
            "analysis was missing a frozen input")
    path = output / "reconciled/results.json"
    file = rc.load_results(path.read_text(encoding="utf-8"))
    require({doc.source_id for doc in file.documents} == {source.source_id for source in sources},
            "authoritative output is missing a frozen source")
    return digest(path)


def run_comparison(root, plan_sha, approval_sha):
    plan = load_plan(root, plan_sha)
    verify_approval(root, plan, plan_sha, approval_sha)
    with prior.dispatch_lock(root):
        live = root / "live"
        require(not live.exists(), "comparison already started; its reservations prohibit another dispatch")
        plan = verify_plan(root, plan_sha)
        verify_approval(root, plan, plan_sha, approval_sha)
        env = dispatch_env()
        billing_sha, account = prior.billing_preflight(root, plan, plan_sha, approval_sha, env)
        # A preflight failure is retryable with the same authorization. The
        # one-use marker is created only after the locked preflight succeeds.
        live.mkdir(mode=0o700)
        prior.sync_directory(root)
        (live / "empty-cli-cwd").mkdir(mode=0o700)
        work_hashes = {}

        def before_launch():
            verify_plan(root, plan_sha, full=False)
            verify_approval(root, plan, plan_sha, approval_sha)
            prior.checker_control.verify_files(work_hashes)
            require(digest(root / "billing-preflight.json") == billing_sha and dispatch_env() == env
                    and prior.checked_billing_profile(env) == account, "subscription billing configuration changed")
            prior.checker_control.check_managed_settings(env)
            prior.checker_control.check_concurrency(Path(plan["cli_binary"]))

        dispatcher = Dispatcher(root, plan, before_launch, env)
        status_path = live / "outcome.json"
        state = {"status": "started", "completed_arms": [], "plan_sha256": plan_sha,
                 "authoritative_result_digests": {}}
        atomic_json(status_path, state)
        try:
            sources = ingest.load_sources(root / SELECTED)
            require([source.source_id for source in sources] == [row["source_id"] for row in plan["selected_sources"]],
                    "frozen sample source identity or order mismatches")
            common, template = sizing.analyze_template()
            for arm in ARMS:
                frames, offset = {}, 0
                for source, frozen in zip(sources, plan["arm_sources"][arm], strict=True):
                    frame = ingest.create_snapshot(source, root / "live" / arm / "work" / arm, text_layout=arm)
                    description = sizing.describe_analyze(frame, root, arm, common, template, offset)
                    require(description == frozen, "materialized run snapshot differs from the frozen dry run")
                    offset += len(description["chunks"])
                    frames[source.source_id] = frame
                    for path in (frame.snapshot_text_path, frame.pdf_snapshot_text_path,
                                 frame.native_source_path, frame.pdf_native_path):
                        work_hashes[str(path)] = digest(path)
                state["authoritative_result_digests"][arm] = run_arm(root, arm, sources, frames, dispatcher)
                state["completed_arms"].append(arm)
                atomic_json(status_path, state)
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="stopped", error_type=type(error).__name__)
            if isinstance(error, prior.ComparisonError):
                state["stop_reason"] = str(error)
            raise
        finally:
            state["incomplete_calls"] = dispatcher.incomplete_calls
            state["launch_reservations"] = len(dispatcher.entries)
            state["launch_reservations_by_arm_and_stage"] = {
                arm: Counter(row["stage"] for row in dispatcher.entries if row["arm"] == arm) for arm in ARMS
            }
            atomic_json(status_path, state)
    return state


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("plan", "verify", "record-approval", "live", "blind-frame", "blind-disputes", "score"):
        sub = commands.add_parser(action)
        sub.add_argument("--root", type=Path, default=CANONICAL_ROOT)
        if action != "plan":
            sub.add_argument("--plan-sha256", required=True)
        if action == "live":
            sub.add_argument("--approval-sha256", required=True)
        if action == "record-approval":
            sub.add_argument("--approval-text", type=Path, required=True)
            sub.add_argument("--credits-disabled-text", type=Path, required=True)
        if action in {"blind-disputes", "score"}:
            sub.add_argument("--reader-one", type=Path, required=True)
            sub.add_argument("--reader-two", type=Path, required=True)
        if action == "score":
            sub.add_argument("--resolver", type=Path)
    args = parser.parse_args(argv)
    try:
        root = prior.private_root(args.root)
        require(root == CANONICAL_ROOT, "Task 20 requires its declared private control directory")
        if args.action == "plan":
            plan = build_plan(root)
            print(json.dumps({"plan_sha256": digest(root / PLAN), "budget": plan["budget"], "model_launches": 0}))
        elif args.action == "verify":
            verify_plan(root, args.plan_sha256)
            print("Verified the frozen Task 20 comparison plan. Zero model launches.")
        elif args.action == "record-approval":
            print(record_approval(root, args.plan_sha256, args.approval_text.read_text(encoding="utf-8"),
                                  args.credits_disabled_text.read_text(encoding="utf-8")))
        elif args.action == "live":
            run_comparison(root, args.plan_sha256, args.approval_sha256)
        else:
            plan = verify_plan(root, args.plan_sha256)
            if args.action == "blind-frame":
                print(f"Frozen row review tasks: {review.publish_frame(root, plan, args.plan_sha256)}")
            elif args.action == "blind-disputes":
                count = review.publish_disputes(root, plan, args.plan_sha256, args.reader_one, args.reader_two)
                print(f"Frozen disputed tasks: {count}")
            else:
                report = review.score(root, plan, args.plan_sha256, args.reader_one, args.reader_two, args.resolver)
                print(json.dumps(report))
        return 0
    except prior.ComparisonError as error:
        print(f"Task 20 stopped: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, RecordingError) as error:
        print(f"Task 20 stopped with {type(error).__name__}. Review the private comparison records.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
