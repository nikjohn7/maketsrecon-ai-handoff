"""Verify and operate the one-use, sealed Task 22 comparison."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from functools import partial
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import compare_task22_evidence as frozen
from scripts import continue_task21_mixed as startup
from scripts import task21_mixed_adjudication as prior_review

mixed, prior, sizing, transport = frozen.mixed, frozen.prior, frozen.sizing, frozen.transport
digest, read_json, require, atomic_json = mixed.digest, mixed.read_json, mixed.require, mixed.atomic_json
PLAN_SHA = "808e9bcc2cefc475c0a10686b29a93f0a4b832ac2ed2e70acb36a7743ce85222"
PACKET_SHA = "092369401a4938be5f91e495ea1df068e39e670a4b11ff34fafe8dc56d5769f9"
SOURCES_SHA = "f3a4288b03238d668acb9d7833290a9b0e4ff5677bc68b1a253c53b07f2cd69e"
APPROVAL = "user-authorization.json"
REFERENCE = Path("reference/seal.json")
BRIEF = frozen.task21.REPO / "tasks/22-30k-evidence-selection.md"
USER_APPROVAL = "approved, go ahead with live trial"
REFERENCE_SCOPE = "six_source_markdown_and_selected_physical_pages"
BILLING_RECEIPTS = ("billing-preflight.json", "mixed-provider-billing-preflight.json")


def code_pins():
    return {str(path.resolve()): digest(path.resolve()) for path in (
        Path(__file__), Path(startup.__file__), Path(prior_review.__file__),
        Path(frozen.evidence.__file__), Path(sys.executable),
    )}


def approval_scope(root, plan, launcher_sha):
    pins = code_pins()
    require(pins[str(Path(__file__).resolve())] == launcher_sha, "reviewed launcher digest differs")
    require(digest(root / frozen.APPROVAL) == PACKET_SHA and digest(root / frozen.SELECTED) == SOURCES_SHA,
            "approved packet or input list differs")
    return {
        "schema_version": 1,
        "plan_sha256": PLAN_SHA,
        "approval_packet_sha256": PACKET_SHA,
        "sources_csv_sha256": SOURCES_SHA,
        "private_root": str(root),
        "budget": plan["budget"],
        "billing": plan["billing"],
        "code_sha256": pins,
        "user_authorization": USER_APPROVAL,
    }


def read_private_file(path, expected):
    require(path.is_file() and path.resolve() == path and path.stat().st_uid == os.getuid()
            and stat.S_IMODE(path.stat().st_mode) == 0o600, "missing or invalid owner-only receipt")
    return mixed.read_pinned(path, expected)


def verify_approval(root, plan, approval_sha, launcher_sha):
    path = root / APPROVAL
    require(read_private_file(path, approval_sha) == approval_scope(root, plan, launcher_sha)
            and f"Task 22 live approval SHA-256 `{approval_sha}`" in BRIEF.read_text(encoding="utf-8"),
            "the recorded user approval or Task 22 brief receipt differs")
    return {str(path): approval_sha, str(BRIEF): digest(BRIEF)}


def verify_reference(root, plan, reference_sha):
    path = root / REFERENCE
    directory = prior.private_root(path.parent)
    seal = read_private_file(path, reference_sha)
    pins = {
        "plan_sha256": PLAN_SHA, "sources_csv_sha256": SOURCES_SHA,
        "rubric_sha256": digest(root / frozen.RUBRIC),
    }
    require(seal["schema_version"] == 1 and seal["scope"] == REFERENCE_SCOPE
            and seal["outputs_observed"] is False and seal["status"] == "closed"
            and all(seal[key] == value for key, value in pins.items())
            and isinstance(seal["reader_receipts"], list) and len(seal["reader_receipts"]) == 2,
            "the sealed source-only reference is incomplete or differs from the approved scope")
    steps = [*seal["reader_receipts"]]
    if seal["resolver_receipt"] is not None:
        steps.append(seal["resolver_receipt"])
    require(len({entry["reader_id"] for entry in steps}) == len(steps)
            and all(isinstance(step["reader_id"], str) and step["reader_id"].strip() for step in steps),
            "source-only receipts require independent readers")
    expected_sources = {row["source_id"]: row for row in plan["arm_sources"]["control"]}
    evidence = {str(path): reference_sha}
    for record in (*steps, seal["closed_reference"]):
        filename = record["file"]
        require(isinstance(filename, str) and filename.endswith(".json") and Path(filename).name == filename,
                "source-only receipt must be inside the sealed reference directory")
        target = directory / filename
        require(str(target) not in evidence, "source-only receipt path was reused")
        payload = read_private_file(target, record["sha256"])
        require(payload["outputs_observed"] is False and all(payload[key] == value for key, value in pins.items())
                and ("reader_id" not in record or payload["reader_id"] == record["reader_id"]),
                "source-only receipt has different inputs or labels saw an output")
        if record is not seal["resolver_receipt"]:
            sources = payload["sources"]
            require(set(sources) == set(expected_sources) and all(
                source["snapshot_sha256"] == expected_sources[source_id]["text_snapshot_sha256"]
                and source["examined_pages"] == expected_sources[source_id]["selected_physical_pages"]
                and isinstance(source["coverage_note"], str) and source["coverage_note"].strip()
                and isinstance(source["anchors"], list)
                for source_id, source in sources.items()
            ), "source-only receipt did not cover the exact frozen input scope")
        evidence[str(target)] = record["sha256"]
    return evidence


def verified_inputs(root, plan_sha, approval_sha, launcher_sha, reference_sha):
    require(plan_sha == PLAN_SHA, "live execution requires the exact approved v3 plan")
    plan = frozen.verify_plan(root, plan_sha)
    approval_pins = verify_approval(root, plan, approval_sha, launcher_sha)
    reference_pins = verify_reference(root, plan, reference_sha)
    routing_path = root / frozen.ROUTING
    routing = read_private_file(routing_path, plan["artifacts"][str(routing_path)])
    production = {str(mixed.provenance.PROJECT_ROOT / path): sha for path, sha in plan["product_files"].items()}
    fixed = (plan["artifacts"] | production | plan["tool_sha256"] | plan["comparison_files"]
             | approval_pins | reference_pins | code_pins())
    fixed[str(root / frozen.PLAN)] = plan_sha
    fixed[str(root / frozen.APPROVAL)] = PACKET_SHA
    for row in plan["selected_sources"]:
        for kind in ("markdown", "pdf"):
            fixed[row[kind]["path"]] = row[kind]["sha256"]
    mixed.verify_files(fixed)
    return plan, routing, fixed


def provider_environment():
    return {"claude": mixed.task20.dispatch_env(), "codex": transport.codex_env()}


def preflight(root, plan, plan_sha, approval_sha, env):
    binaries = plan["tool_paths"]
    stamp, identity = mixed.billing_preflight(root, {
        **plan, "cli_binary": binaries["claude"], "cli_binary_sha256": plan["tool_sha256"][binaries["claude"]],
    }, plan_sha, approval_sha, env)
    mixed_pins = {str(root / BILLING_RECEIPTS[1]): stamp}
    receipt = read_private_file(root / BILLING_RECEIPTS[1], stamp)
    require(receipt["model_launches"] == 0 and receipt["plan_sha256"] == plan_sha
            and receipt["approval_sha256"] == approval_sha and receipt["billing"] == plan["billing"],
            "billing receipt differs from the approved scope")
    mixed_pins[str(root / BILLING_RECEIPTS[0])] = receipt["claude_subreceipt_sha256"]
    mixed.verify_files(mixed_pins)
    return mixed_pins, identity


def local_provider_check(plan, env, identity):
    require(provider_environment() == env and prior.checked_billing_profile(env["claude"]) == identity,
            "first-party subscription configuration changed")
    for engine in env:
        prior.checker_control.check_concurrency(Path(plan["tool_paths"][engine]))
    prior.checker_control.check_managed_settings(env["claude"])


def materialize(sources, dispatcher):
    work = dispatcher.root / "live" / frozen.LAYOUT / "work" / frozen.LAYOUT
    frames, pins = {}, {}
    with frozen.task21.experiment_profile(), sizing.offline():
        for source, expected in zip(sources, dispatcher.plan["arm_sources"][frozen.LAYOUT], strict=True):
            frame = frozen.shared_pdf_input(mixed.ingest.create_snapshot(source, work, text_layout=frozen.LAYOUT))
            require(frozen.describe_inputs(frame) == expected, "materialized source differs from the frozen arm")
            frames[source.source_id] = frame
            for path in (frame.snapshot_text_path, frame.pdf_snapshot_text_path, frame.native_source_path):
                pins[str(path)] = digest(path)
    return frames, pins


def run_arm(sources, frames, prompt, dispatcher):
    llm, run, reconcile = mixed.llm, mixed.run, mixed.reconcile
    layout = frozen.LAYOUT
    output = dispatcher.root / "live" / layout
    context = mixed.task20.RecordingContext(layout, output / "model-records", "run")
    routed_call = partial(dispatcher.call_parsed, layout)
    provider_output = llm._provider_output

    def pinned_snapshot(source, work_dir, *, text_layout):
        require(text_layout == layout and work_dir == output / "work" / layout, "pipeline snapshot route differs")
        return frames[source.source_id]

    def normalize_usage(engine, stdout, **options):
        brief, usage, cost, error = provider_output(engine, stdout, **options)
        if engine == "codex" and isinstance(usage, dict) and not any(usage.values()):
            usage = None
        return brief, usage, cost, error

    def attest(completed, model):
        return startup.codex_with_startup_notices(completed, model)[0]

    engine, model, effort = mixed.MODELS["analyze"]
    with (frozen.task21.experiment_profile(),
          patch.dict(mixed.STAGES, {"analyze": (engine, model, effort, prompt)}),
          patch.object(transport, "attest_codex", attest),
          patch.object(run, "create_snapshot", pinned_snapshot),
          patch.object(run, "call_parsed", routed_call),
          patch.object(llm, "call_parsed", routed_call),
          patch.object(llm, "_provider_output", normalize_usage),
          patch.object(llm, "CODEX_MODELS", (*llm.CODEX_MODELS, mixed.TERRA)),
          patch.object(llm, "_default_runner", prior.checker_control.forbidden_runner)):
        _, _, run_dir = run.run_pipeline(
            sources=sources, run_id=layout, out_root=output, runner=dispatcher, analyze_prompt=prompt,
            checker_context=False, evidence_gate=True, context=context, text_layout=layout, **mixed.pipeline_settings(),
        )
        require(not dispatcher.incomplete_calls, "incomplete model judgment before reconciliation")
        source_output = run_dir / "output.csv"
        engine, model, effort = mixed.MODELS["reconcile_scope"]
        require(mixed.MODELS["reconcile_nearleaf"] == (engine, model, effort), "reconciliation settings disagree")
        result = reconcile.run_reconcile(
            [source_output], near_leaf=True, engine=engine, model=model, effort=effort, runner=dispatcher, context=context,
        )
        require(not dispatcher.incomplete_calls, "incomplete model judgment before publication")
    return result, source_output, context


def verified_arm(plan, dispatcher, context, *, allow_qualifier_failures=False):
    dispatcher.verify_journal()
    entries = dispatcher.entries
    require(not dispatcher.incomplete_calls, "the arm has incomplete model judgments")
    index_path = context.record_dir / "index.json"
    index = read_json(index_path)
    attempts = index["attempts"]
    layout = frozen.LAYOUT
    limits = dispatcher.plan["budget"]
    by_stage = Counter(row["stage"] for row in entries)
    by_engine = Counter(row["engine"] for row in entries)
    require(index["run_id"] == layout and 0 < len(entries) == len(attempts) == index["record_count"]
            <= limits["combined_launch_limit"]
            and all(count <= limits["attempts_by_provider"][engine] for engine, count in by_engine.items())
            and all(count <= limits["arms"][layout]["attempts_by_stage"][stage] for stage, count in by_stage.items()),
            "terminal journal and recorder counts differ or exceed the approved caps")
    plans = dispatcher.plan["arm_sources"][layout]
    analyze = [(source["source_id"], chunk) for source in plans for chunk in source["chunks"]]
    completed = set()
    logical = Counter()
    analysis_count = 0
    record_pins = {}
    for position, (row, attempt) in enumerate(zip(entries, attempts, strict=True), 1):
        stage, request = row["stage"], row["logical_request"]
        key = (stage, request)
        optional_qualifier = (allow_qualifier_failures and stage == "visual_verifier"
                              and str(row["chunk_id"]).startswith("qualifiers:p"))
        settings = dispatcher.plan["stage_settings"][stage]
        returned = prior_review.verified_return(row, settings, plan["transport"])
        stopped_qualifier = (optional_qualifier and row["status"] == "stopped"
                             and (row["engine"], row["planned_model"], row["planned_effort"])
                             == (settings["engine"], settings["model"], settings["effort"]))
        require(row["sequence"] == position and row["arm"] == layout
                and 1 <= row["attempt"] == logical[key] + 1 <= 1 + limits["max_repairs_per_request"]
                and key not in completed
                and (returned or stopped_qualifier),
                "terminal attempt differs from the approved request or provider")
        logical[key] += 1
        if stage == "analyze":
            expected_source, expected = analyze[request - 1]
            pages = expected["physical_pages"]
            require(row["source_id"] == expected_source and row["chunk_id"] == expected["chunk_id"]
                    and row["requested_physical_pages"] == pages
                    and row["attached_images"] == [
                        {"physical_page": page, **plan["image_pins"][expected_source][str(page)]} for page in pages
                    ], "terminal analysis route differs from the frozen text or PDF inputs")
            analysis_count += row["attempt"] == 1
        filename = attempt["file"]
        path = context.record_dir / filename
        require(Path(filename).name == filename and path.is_file() and not path.is_symlink()
                and filename not in record_pins, "model attempt record path is not unique and private")
        saved = read_json(path)
        require(all(row[k] == attempt[k] == saved[k] for k in ("stage", "source_id", "chunk_id", "attempt"))
                and sizing.sha_text(saved["full_prompt"]) == row["prompt_sha256"]
                and saved["status"] == attempt["status"]
                and ((returned and saved["status"] in {"success", "parse_error"})
                     or (stopped_qualifier and saved["status"] in {"runner_error", "timeout"})),
                "model attempt record differs from the reservation journal")
        if optional_qualifier:
            require(saved["prompt_file_hash"] == dispatcher.plan["qualifier_visual_prompt"]
                    and saved["configuration"]["max_repair_attempts"] == 0
                    and saved["attempt"] == 1, "qualifier page request differs from the frozen verifier")
        if saved["status"] == "success" or optional_qualifier:
            completed.add(key)
        record_pins[filename] = digest(path)
    require(analysis_count == len(analyze) and completed == set(logical)
            and len([key for key in completed if key[0] == "analyze"]) == len(analyze)
            and all(req <= limits["arms"][layout]["logical_requests"][stage] for stage, req in logical)
            and set(logical) == {key for (_, stage), count in dispatcher.requests.items()
                                 for key in ((stage, number) for number in range(1, count + 1))},
            "a frozen analysis or required parsed judgment is incomplete")
    return {"journal_sha256": digest(dispatcher.journal), "recorder_index_sha256": digest(index_path),
            "attempt_record_sha256": record_pins, "launches": len(entries),
            "launches_by_stage": dict(by_stage), "launches_by_provider": dict(by_engine)}


def publish_arm(plan, sources, frames, prompt, dispatcher):
    result, source_output, context = run_arm(sources, frames, prompt, dispatcher)
    receipt = verified_arm(plan, dispatcher, context)
    output = dispatcher.root / "live" / frozen.LAYOUT / "reconciled"
    mixed.reconcile.write_outputs(result, output, [source_output])
    path = output / "results.json"
    authoritative = mixed.rc.load_results(path.read_text(encoding="utf-8"))
    require({document.source_id for document in authoritative.documents} == {source.source_id for source in sources},
            "authoritative results lack a source from the frozen cohort")
    return {**receipt, "results_sha256": digest(path)}


def live(root, plan_sha, approval_sha, launcher_sha, reference_sha):
    marker = root / "live"
    require(not marker.exists() and not marker.is_symlink(), "the one-use Task 22 trial already started")
    # The Task 22 lock is shared across all private Task 22 destinations.
    with prior.dispatch_lock(root.parent):
        runs = root / "runs"
        require(not marker.exists() and not marker.is_symlink() and not runs.exists() and not runs.is_symlink(),
                "the one-use Task 22 trial already started or has prior run artifacts")
        plan, routing, pins = verified_inputs(root, plan_sha, approval_sha, launcher_sha, reference_sha)
        sources = mixed.ingest.load_sources(root / frozen.SELECTED)
        require([row.source_id for row in sources] == [row["source_id"] for row in plan["selected_sources"]],
                "ordered live sources differ from the frozen list")
        env = provider_environment()
        billing_pins, identity = preflight(root, plan, plan_sha, approval_sha, env)
        pins.update(billing_pins)
        mixed.verify_files(pins)
        marker.mkdir(mode=0o700)
        prior.sync_directory(root)
        manifest = marker / "runtime.json"
        atomic_json(manifest, {
            "plan_sha256": plan_sha, "approval_sha256": approval_sha, "reference_sha256": reference_sha,
            "runtime_pins": pins, "budget": plan["budget"], "started_at": datetime.now(timezone.utc).isoformat(),
        })
        pins[str(manifest)] = digest(manifest)
        receipts, dispatchers = {}, {}
        outcome = marker / "outcome.json"
        state = {"status": "started", "plan_sha256": plan_sha, "runtime_sha256": pins[str(manifest)],
                 "arms": receipts, "launch_reservations": 0}
        atomic_json(outcome, state)

        def before_attempt():
            require(sum(len(item.entries) for item in dispatchers.values()) < plan["budget"]["combined_launch_limit"],
                    "the combined launch ceiling is exhausted")
            for item in dispatchers.values():
                item.verify_journal()
            mixed.verify_files(pins)
            local_provider_check(plan, env, identity)

        try:
            for arm in frozen.ARMS:
                arm_root, prompt, config = frozen.dispatcher_input(plan, routing, arm)
                require(arm_root.parent == runs, "arm path escapes the frozen runtime directory")
                (arm_root / "live" / "empty-cli-cwd").mkdir(mode=0o700, parents=True)
                dispatcher = dispatchers[arm] = mixed.Dispatcher(arm_root, config, before_attempt, env)
                frames, work_pins = materialize(sources, dispatcher)
                pins.update(work_pins)
                receipts[arm] = publish_arm(plan, sources, frames, prompt, dispatcher)
                paths = {"journal_sha256": dispatcher.journal,
                         "recorder_index_sha256": arm_root / "live" / frozen.LAYOUT / "model-records" / "index.json",
                         "results_sha256": arm_root / "live" / frozen.LAYOUT / "reconciled" / "results.json"}
                pins.update({str(path): receipts[arm][name] for name, path in paths.items()})
                pins.update({str(paths["recorder_index_sha256"].parent / name): sha
                             for name, sha in receipts[arm]["attempt_record_sha256"].items()})
            mixed.verify_files(pins)
            require(tuple(receipts) == frozen.ARMS
                    and sum(row["launches"] for row in receipts.values()) <= plan["budget"]["combined_launch_limit"],
                    "the paired comparison did not complete inside the combined cap")
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="stopped", error_type=type(error).__name__)
            if isinstance(error, prior.ComparisonError):
                state["stop_reason"] = str(error)
            raise
        finally:
            state["launch_reservations"] = sum(len(item.entries) for item in dispatchers.values())
            state["runtime_pins_sha256"] = mixed.provenance.implementation_hash(pins)
            atomic_json(outcome, state)
        state["outcome_sha256"] = digest(outcome)
        return state


def verify_completed(root, plan_sha, approval_sha, launcher_sha, reference_sha, outcome_sha):
    plan, routing, pins = verified_inputs(root, plan_sha, approval_sha, launcher_sha, reference_sha)
    marker = prior.private_root(root / "live")
    state = read_private_file(marker / "outcome.json", outcome_sha)
    manifest = read_private_file(marker / "runtime.json", state["runtime_sha256"])
    require(state["status"] == "complete" and state["plan_sha256"] == manifest["plan_sha256"] == plan_sha
            and manifest["approval_sha256"] == approval_sha and manifest["reference_sha256"] == reference_sha
            and manifest["budget"] == plan["budget"] and set(state["arms"]) == set(frozen.ARMS)
            and all(manifest["runtime_pins"].get(path) == sha for path, sha in pins.items() if path != str(BRIEF)),
            "both arms need complete outcomes tied to the approved live runtime")
    # Completion evidence can be appended to the brief after the run.
    mixed.verify_files({path: sha for path, sha in manifest["runtime_pins"].items() if path != str(BRIEF)})
    total = 0
    for arm in frozen.ARMS:
        receipt = state["arms"][arm]
        arm_root, _, config = frozen.dispatcher_input(plan, routing, arm)
        dispatcher = mixed.Dispatcher(arm_root, config, prior.checker_control.forbidden_runner, {})
        dispatcher.entries = read_private_file(dispatcher.journal, receipt["journal_sha256"])
        for row in dispatcher.entries:
            key = (frozen.LAYOUT, row["stage"])
            dispatcher.requests[key] = max(dispatcher.requests[key], row["logical_request"])
        output = arm_root / "live" / frozen.LAYOUT
        context = mixed.task20.RecordingContext(frozen.LAYOUT, output / "model-records", "run")
        checked = verified_arm(plan, dispatcher, context)
        result_path = output / "reconciled" / "results.json"
        require(result_path.is_file() and not result_path.is_symlink(), "completed result artifact is missing")
        result = mixed.rc.load_results(result_path.read_text(encoding="utf-8"))
        require(receipt == {**checked, "results_sha256": digest(result_path)}
                and {document.source_id for document in result.documents}
                == {source["source_id"] for source in plan["selected_sources"]},
                "completed result or recorded attempt digest differs")
        total += receipt["launches"]
    require(total == state["launch_reservations"] <= plan["budget"]["combined_launch_limit"],
            "completed launch reservations differ or exceed the paired ceiling")
    return state


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "live", "verify-result"))
    parser.add_argument("--plan-sha256", required=True, type=prior_review.sha256_arg)
    parser.add_argument("--approval-sha256", required=True, type=prior_review.sha256_arg)
    parser.add_argument("--launcher-sha256", required=True, type=prior_review.sha256_arg)
    parser.add_argument("--reference-sha256", required=True, type=prior_review.sha256_arg)
    parser.add_argument("--outcome-sha256", type=prior_review.sha256_arg)
    args = parser.parse_args(argv)
    try:
        root = prior.private_root(frozen.ROOT)
        pins = args.plan_sha256, args.approval_sha256, args.launcher_sha256, args.reference_sha256
        if args.action == "verify-result":
            require(args.outcome_sha256 is not None, "terminal verification requires the exact outcome digest")
            state = verify_completed(root, *pins, args.outcome_sha256)
            print(json.dumps({"verified": True, "status": state["status"],
                              "launch_reservations": state["launch_reservations"]}))
        elif args.action == "verify":
            verified_inputs(root, *pins)
            print(json.dumps({"verified": True, "plan_sha256": PLAN_SHA, "model_launches": 0}))
        else:
            state = live(root, *pins)
            print(json.dumps({k: state[k] for k in ("status", "plan_sha256", "launch_reservations", "outcome_sha256")}))
    except (prior.RecordingError, ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        print(f"Task 22 {args.action} stopped ({type(error).__name__}).", file=sys.stderr)
        if isinstance(error, prior.ComparisonError):
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
