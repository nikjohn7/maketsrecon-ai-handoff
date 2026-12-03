"""Run the two owner-authorized canaries with the Task 29 dispatch guards."""

from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from functools import partial
from hashlib import sha256
import json
import multiprocessing
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import run_task29_qualifier_layout as task29

trial, mixed, prior = task29.trial, task29.mixed, task29.prior
task22, frozen, transport = task29.task22, task29.frozen, mixed.transport
digest, require, read_private = task29.digest, task29.require, task29.read_private
ROOT = trial.PRIVATE / "task30/20261203-batch-canary-v1"
BRIEF = trial.REPO / "tasks/30-batch-canary.md"
FRAME = trial.PRIVATE / "pdf-inventory-coverage/q4-2026-audit-freeze-v1"
FRAME_SHA = "59ecaed9745426a72a00ec814eac68675747503d24b879a27ee3f01eda6a6dbd"
TASK29_RUNTIME_SHA = "8fc01cb239882b7bfe0b214d21427ce2945a76f6749169e7afe0d1e2c2f9350b"
ARMS = ("QA", "QB")
LAYOUT = trial.LAYOUT
RUN_CAP, CLAUDE_CAP = 40, 20
PAGE_BUDGET = 5


def budget(geometry):
    analyses = sum(len(row["chunks"]) for row in geometry)
    pages = sum(min(PAGE_BUDGET, len(row["selected_physical_pages"])) for row in geometry)
    logical = {"analyze": analyses, "checker": len(geometry), "arbiter": 4,
               "visual_verifier": pages + 2, "shared_evidence": 2,
               "reconcile_scope": 1, "reconcile_nearleaf": 3}
    screen = {"codex": analyses + 6 + 2, "claude": len(geometry) + 4 + pages + 2 + 2}
    require(sum(screen.values()) <= RUN_CAP and screen["claude"] <= CLAUDE_CAP,
            "the canary launch plan does not fit the owner's limits")
    return {"logical_requests": logical, "launch_limit": RUN_CAP, "planning_screen": screen,
            "attempts_by_provider": {"claude": CLAUDE_CAP, "codex": RUN_CAP},
            "attempts_by_stage": {stage: count * (1 + prior.REPAIRS) for stage, count in logical.items()}}


def build_plan():
    previous_path = task29.ROOT / "live" / trial.RUNTIME
    previous = read_private(previous_path, TASK29_RUNTIME_SHA)
    manifest = read_private(FRAME / "manifest.json", FRAME_SHA)
    paths = {name: FRAME / name for name in ("sources.json", "source-list.csv")}
    pins = {str(path): manifest["artifact_sha256"][name] for name, path in paths.items()}
    mixed.verify_files(pins)
    frame = mixed.read_json(paths["sources.json"])["sources"]
    sources = mixed.ingest.load_sources(paths["source-list.csv"])
    require(len(sources) == len(frame) == 105, "frozen source list size changed")
    archived_path = frozen.task21.CANONICAL_ROOT / mixed.task20.AUDIT
    archived = read_private(archived_path, frozen.AUDIT_SHA)
    require(archived["source_list_sha256"] == pins[str(paths["source-list.csv"])],
            "the sizing archive uses a different source order")
    archives = {row["source_id"]: row["arms"][LAYOUT]["analyze"] for row in archived["sources"]}
    geometry = []
    for i, (source, row) in enumerate(zip(sources[:4], frame[:4], strict=True), 1):
        prior_geometry = archives[source.source_id]
        require(row["source_order"] == i and source.source_id == row["source_id"]
                and prior_geometry["pdf_sha256"] == row["pdf_sha256"]
                and prior_geometry["selected_physical_pages"] == row["selected_pages"],
                "canary source identity or physical page selection differs")
        for path, key in ((source.local_path, "source_sha256"), (source.pdf_path, "pdf_sha256")):
            pins[str(path.resolve(strict=True))] = row[key]
        geometry.append(frozen.input_geometry(prior_geometry))
    require(mixed.run.QUALIFIER_VISUAL_PAGE_BUDGET == PAGE_BUDGET, "qualifier visual budget differs")
    prompt = previous["analyze_prompt_files"]["Q8-1"]
    stages = mixed.stage_settings()
    stages["analyze"]["prompt_sha256"] = prompt["sha256"]
    require(digest(Path(prompt["path"])) == prompt["sha256"] == trial.TASK28_PROMPT_SHA
            and stages == previous["stage_settings"]["Q8-1"] == previous["stage_settings"]["Q8-2"]
            and mixed.BILLING == previous["billing"], "Task 29 prompt, models or billing differs")
    pins.update({str(previous_path): TASK29_RUNTIME_SHA, str(FRAME / "manifest.json"): FRAME_SHA,
                 str(archived_path): frozen.AUDIT_SHA, **previous["tool_sha256"]})
    pins.update({str(mixed.provenance.PROJECT_ROOT / path): value
                 for path, value in mixed.provenance.file_hashes().items()})
    for module in (sys.modules[__name__], task29, trial, mixed, prior, task22, frozen,
                   transport, prior.checker_control, task22.prior_review):
        path = Path(module.__file__).resolve()
        pins[str(path)] = digest(path)
    mixed.verify_files(pins)
    by_arm = {"QA": geometry[:2], "QB": geometry[2:]}
    return {
        **{key: previous[key] for key in ("tool_paths", "tool_sha256", "transport", "billing")},
        "layout": LAYOUT, "target_chars": trial.TARGET_CHARS, "maximum_chars": trial.MAXIMUM_CHARS,
        "page_budget": PAGE_BUDGET, "source_geometry": by_arm, "fixed_pins": pins,
        "qualifier_visual_prompt": digest(mixed.run.QUALIFIER_VISUAL_PROMPT),
        "analyze_prompt_files": dict.fromkeys(ARMS, prompt), "stage_settings": dict.fromkeys(ARMS, stages),
        "qualifier_reconcile_by_arm": dict.fromkeys(ARMS, True),
        "budget": {"arms": {arm: budget(by_arm[arm]) for arm in ARMS},
                   "combined_launch_limit": RUN_CAP * len(ARMS), "max_repairs_per_request": prior.REPAIRS},
        "routing": {"root_by_arm": {arm: str(ROOT / "runs" / arm) for arm in ARMS}},
    }, {"QA": sources[:2], "QB": sources[2:4]}


def materialize(plan, source_groups):
    materialized = dict.fromkeys(ARMS)
    image_root = ROOT / "pinned-page-images"
    image_root.mkdir(mode=0o700)
    common, _ = mixed.sizing.analyze_template()
    prompt = Path(plan["analyze_prompt_files"]["QA"]["path"]).read_text()
    plan.update(arm_sources={}, image_pins={}, payload_probes={})
    with frozen.task21.experiment_profile(), mixed.sizing.offline():
        for arm, sources in source_groups.items():
            root = Path(plan["routing"]["root_by_arm"][arm])
            (root / "live" / "empty-cli-cwd").mkdir(mode=0o700, parents=True)
            work = root / "live" / LAYOUT / "work" / LAYOUT
            frames, descriptions, probes = {}, [], []
            for source, expected in zip(sources, plan["source_geometry"][arm], strict=True):
                frame = frozen.shared_pdf_input(mixed.ingest.create_snapshot(source, work, text_layout=LAYOUT))
                geometry = frozen.describe_inputs(frame)
                require(frozen.input_geometry(geometry) == expected, "live canary source geometry differs")
                images = transport.render_pages(frame.pdf_native_path, geometry["selected_physical_pages"],
                                                image_root / source.source_id)
                plan["image_pins"][source.source_id] = images
                files = (frame.snapshot_text_path, frame.pdf_snapshot_text_path, frame.native_source_path)
                plan["fixed_pins"].update({str(p): digest(p) for p in files})
                plan["fixed_pins"].update({row["path"]: row["sha256"] for row in images.values()})
                probes.extend(mixed.analyze_probes(source, frame, geometry, images, common, prompt))
                descriptions.append(geometry)
                frames[source.source_id] = frame
            plan["arm_sources"][arm] = descriptions
            plan["payload_probes"][arm] = probes
            materialized[arm] = frames
    return materialized


def qualifier_scope(context, source, stage):
    visual = context.visual_pdf
    require(stage == "visual_verifier" and source is not None and visual is not None
            and len(visual.requested_pages) == 1, "qualifier verification requires one frozen physical page")
    page, = visual.requested_pages
    path = Path(source["pdf_work_path"])
    require(context.chunk_id == f"qualifiers:p{page}" and visual.pdf_path == path
            and visual.page_scope_complete and page in source["selected_physical_pages"]
            and any(page in chunk["physical_pages"] for chunk in source["chunks"])
            and path.is_file() and not path.is_symlink() and digest(path) == source["pdf_sha256"],
            "qualifier verification exceeds the frozen PDF scope")
    return path


class CanaryDispatcher(mixed.Dispatcher):
    def _call_parsed(self, arm, prompt_file, inputs, **options):
        if Path(prompt_file) != mixed.run.QUALIFIER_VISUAL_PROMPT:
            return super()._call_parsed(arm, prompt_file, inputs, **options)
        context = options["context"]
        earlier = [row for row in self.entries if row["source_id"] == context.source_id
                   and row["stage"] == "visual_verifier" and str(row["chunk_id"]).startswith("qualifiers:p")]
        require(len(earlier) < PAGE_BUDGET and all(row["chunk_id"] != context.chunk_id for row in earlier),
                "qualifier page budget or single-read scope exhausted")
        stage = "visual_verifier"
        settings = {**self.plan["stage_settings"][stage], "prompt_sha256": self.plan["qualifier_visual_prompt"]}
        with (patch.dict(self.plan["stage_settings"], {stage: settings}),
              patch.dict(mixed.STAGES, {stage: (*mixed.MODELS[stage], Path(prompt_file))}),
              patch.object(prior, "visual_permission", qualifier_scope),
              patch.object(prior, "REPAIRS", 0)):
            before = len(self.entries)
            try:
                return super()._call_parsed(arm, prompt_file, inputs, **options)
            except prior.ComparisonError:
                if len(self.entries) == before + 1 and self.incomplete_calls:
                    failed = self.incomplete_calls[-1]
                    if failed["stage"] == stage and failed["chunk_id"] == context.chunk_id:
                        self.incomplete_calls.pop()
                raise


def worker(arm, plan, sources, frames, pins, env, identity, process_ids, start):
    if not start.wait(30):
        return
    clock_start = time.time()
    root, prompt, config = trial.dispatcher_input(plan, plan["routing"], arm)
    config["qualifier_visual_prompt"] = plan["qualifier_visual_prompt"]
    check = prior.checker_control.check_concurrency

    def before_attempt():
        mixed.verify_files(pins)
        with patch.object(prior.checker_control, "check_concurrency",
                          partial(check, approved_parents=tuple(str(pid) for pid in process_ids))):
            task22.local_provider_check(plan, env, identity)

    dispatcher = CanaryDispatcher(root, config, before_attempt, env)
    outcome = {"status": "stopped", "pid": os.getpid(), "started_at_epoch": clock_start}
    with (root / "live" / "dispatch.log").open("x", encoding="utf-8", buffering=1) as log:
        with redirect_stdout(log), redirect_stderr(log):
            try:
                verify = partial(task22.verified_arm, allow_qualifier_failures=True)
                with patch.object(task22, "verified_arm", verify):
                    outcome["receipt"] = trial.publish_arm(plan, sources, frames, prompt, dispatcher, arm)
                outcome["status"] = "complete"
            except Exception as error:
                traceback.print_exc()
                outcome["error_type"] = type(error).__name__
                if isinstance(error, prior.ComparisonError):
                    outcome["stop_reason"] = str(error)
            finally:
                outcome.update(ended_at_epoch=time.time(), launch_reservations=len(dispatcher.entries))
                trial.atomic_json(root / "live" / trial.OUTCOME, outcome)


def run_live(expected):
    os.umask(0o077)
    plan, source_groups = build_plan()
    require(sha256(task29.plan_bytes(plan)).hexdigest() == expected, "canary plan changed")
    committed = subprocess.check_output(["git", "show", f"HEAD:{BRIEF.relative_to(trial.REPO)}"],
                                        cwd=trial.REPO, timeout=10)
    line = f"Task 30 frozen launch plan SHA-256 `{expected}`."
    require(line in committed.decode().splitlines() and BRIEF.read_bytes() == committed,
            "the committed canary brief differs from the sealed plan")
    ROOT.parent.mkdir(mode=0o700, exist_ok=True)
    prior.private_root(ROOT.parent)
    with prior.dispatch_lock(ROOT.parent):
        ROOT.mkdir(mode=0o700)
        prior.private_root(ROOT)
        frames = materialize(plan, source_groups)
        env = task22.provider_environment()
        approval = sha256(committed).hexdigest()
        billing, identity = task22.preflight(ROOT, plan, expected, approval, env)
        task22.local_provider_check(plan, env, identity)
        manifest = ROOT / trial.RUNTIME
        trial.atomic_json(manifest, plan)
        pins = {**plan["fixed_pins"], **billing, str(BRIEF): approval, str(manifest): digest(manifest)}
        mixed.verify_files(pins)
        context = multiprocessing.get_context("fork")
        process_ids, start = context.Array("i", [0, 0]), context.Event()
        processes = [
            context.Process(target=worker, args=(arm, plan, source_groups[arm], frames[arm], pins, env,
                                                 identity, process_ids, start))
            for arm in ARMS
        ]
        for index, process in enumerate(processes):
            process.start()
            process_ids[index] = process.pid
        start.set()
        for process in processes:
            process.join()
        state = {"finished_at": datetime.now(timezone.utc).isoformat(),
                 "plan_sha256": expected, "runtime_sha256": digest(manifest), "billing_pins": billing,
                 "arms": {}}
        for arm, process in zip(ARMS, processes, strict=True):
            path = ROOT / "runs" / arm / "live" / trial.OUTCOME
            state["arms"][arm] = ({"exit_code": process.exitcode, "outcome_sha256": digest(path),
                                  "status": mixed.read_json(path)["status"]} if path.exists()
                                  else {"exit_code": process.exitcode, "status": "missing_outcome"})
        trial.atomic_json(ROOT / trial.OUTCOME, state)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-plan-sha256")
    args = parser.parse_args()
    if args.live_plan_sha256:
        report = run_live(args.live_plan_sha256)
    else:
        plan, _ = build_plan()
        report = {"plan_sha256": sha256(task29.plan_bytes(plan)).hexdigest(), "budget": plan["budget"]}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
