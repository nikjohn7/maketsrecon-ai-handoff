"""Freeze and run the two authorized 8,000-character qualifier arms."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import continue_task28_q2 as saved
from scripts import grade_task28_continuation as grading

trial, mixed, prior = saved.trial, saved.mixed, saved.prior
frozen, task22 = trial.frozen, saved.task22
require, digest, read_private = saved.require, saved.digest, saved.read_private

ROOT = trial.PRIVATE / "task29/20261203-qualifier-layout-check-v1"
BRIEF = trial.REPO / "tasks/29-qualifier-layout-check.md"
ARMS = ("Q8-1", "Q8-2")
LAYOUT = mixed.ingest.FIXED_WIDTH_TEXT_LAYOUT
TEXT_WIDTH = 8_000
COMBINED_CAP = 200
ARM_CAP = 100
CLAUDE_CAP = 50
OLD_OUTCOME = "5261df9aac689ae794c0c94d362de94c0020ef1de1a68a1612a6d2f837cf306b"


def budget(descriptions, old_limits):
    analyses = sum(len(row["chunks"]) for row in descriptions)
    # Use the Task 28 reconciliation and arbitration screen. Reserve more
    # visual work than the busier saved arm and keep room for repairs.
    planned = {
        "codex": {"analyze": analyses, "shared_evidence": 2, "reconcile_scope": 1,
                  "reconcile_nearleaf": 3, "repairs": 2},
        "claude": {"checker": len(descriptions), "arbiter": 4, "visual_verifier": 33, "repairs": 2},
    }
    providers = {engine: sum(counts.values()) for engine, counts in planned.items()}
    require(sum(providers.values()) <= ARM_CAP and providers["claude"] <= CLAUDE_CAP
            and len(ARMS) * sum(providers.values()) <= COMBINED_CAP,
            "planned requests exceed Task 29 authorization; neither arm may start")
    logical = {**old_limits["logical_requests"], "analyze": analyses, "checker": len(descriptions),
               "visual_verifier": planned["claude"]["visual_verifier"]}
    attempts = {stage: min(logical[stage] * (1 + prior.REPAIRS), providers[engine])
                for stage, (engine, _, _) in mixed.MODELS.items()}
    limits = {"logical_requests": logical, "attempts_by_stage": attempts, "launch_limit": ARM_CAP,
              "attempts_by_provider": providers}
    return {"arms": {arm: limits for arm in ARMS}, "planned_by_provider": planned,
            "combined_launch_limit": COMBINED_CAP, "max_repairs_per_request": prior.REPAIRS}


def fixed_frames(sources, runtime):
    frames = saved.rebuild_frames(sources, runtime)
    descriptions, counts = [], []
    require(mixed.ingest.HTML_CHAR_CHUNK_SIZE == TEXT_WIDTH, "fixed-width layout has changed")
    for source, old in zip(sources, runtime["source_geometry"], strict=True):
        frame = frames[source.source_id]
        snapshot = frame.snapshot_text_path
        length = len(snapshot.read_text(encoding="utf-8"))
        text = mixed.ingest._html_chunks(snapshot, length, chunk_size=TEXT_WIDTH, current_text_only=True)
        frame = replace(frame, chunks=[*text, *(chunk for chunk in frame.chunks if chunk.pages)])
        current = frozen.describe_inputs(frame)
        ranges = [[start, min(start + TEXT_WIDTH, length)] for start in range(0, length, TEXT_WIDTH)]
        require([chunk["current_range"] for chunk in current["chunks"] if not chunk["physical_pages"]] == ranges
                and [chunk for chunk in current["chunks"] if chunk["physical_pages"]]
                == [chunk for chunk in old["chunks"] if chunk["physical_pages"]]
                and all(current[key] == value for key, value in old.items() if key != "chunks"),
                "fixed-width treatment changed source text coverage or PDF inputs")
        descriptions.append(current)
        counts.append({"alias": trial.source_alias(source.source_id), "characters": length,
                       "text_requests": len(ranges), "pdf_requests": len(current["chunks"]) - len(ranges),
                       "selected_pages": len(current["selected_physical_pages"])})
        frames[source.source_id] = frame
    return frames, descriptions, counts


def build_plan():
    scope, sources, runtime, _, _, _, _ = saved.original_run()
    original = read_private(saved.CONTINUATION / trial.OUTCOME, OLD_OUTCOME)
    require(original["status"] == "complete" and original["scope_sha256"] == grading.SCOPE_SHA
            and original["arms"]["Q2"]["launches_by_stage"]["visual_verifier"] == 19,
            "Task 28 completed reference differs")
    actual = mixed.provenance.file_hashes()
    require(actual == scope["runtime_product_files"], "live runs require the unchanged Task 28 engine")
    prompt = scope["analyze_prompt_files"]["Q1"]
    expected = mixed.stage_settings()
    expected["analyze"]["prompt_sha256"] = prompt["sha256"]
    require(scope["analyze_prompt_files"]["Q2"] == prompt and digest(Path(prompt["path"])) == prompt["sha256"]
            and expected == scope["stage_settings"]["Q1"] == scope["stage_settings"]["Q2"]
            and scope["qualifier_reconcile_by_arm"]["Q1"] is scope["qualifier_reconcile_by_arm"]["Q2"] is True
            and scope["billing"] == mixed.BILLING,
            "the sealed Task 28 qualifier treatment, stage routing or billing changed")
    frames, descriptions, counts = fixed_frames(sources, runtime)
    images = runtime["image_pins"]
    common, _ = trial.sizing.analyze_template()
    template = Path(prompt["path"]).read_text(encoding="utf-8")
    probes = [mixed.analyze_probes(source, frames[source.source_id], description, images[source.source_id],
                                   common, template)
              for source, description in zip(sources, descriptions, strict=True)]
    pins = dict(runtime["fixed_and_derived_pins"])
    pins.pop(str(trial.BRIEF))
    pins.update({str(saved.CONTINUATION / trial.OUTCOME): OLD_OUTCOME,
                 str(Path(saved.__file__).resolve()): digest(Path(saved.__file__)),
                 str(Path(__file__).resolve()): digest(Path(__file__)),
                 str(Path(sys.executable).resolve()): digest(Path(sys.executable).resolve())})
    mixed.verify_files(pins)
    return ({"layout": LAYOUT, "width": TEXT_WIDTH, "source_counts": counts, "payload_probes": probes,
             "source_geometry": descriptions, "image_pins": images, "fixed_pins": pins,
             "reference_sha256": scope["reference_sha256"], "budget": budget(descriptions, scope["budget"]["arms"]["Q1"]),
             "routing": {"root_by_arm": {arm: str(ROOT / "runs" / arm) for arm in ARMS}},
             "qualifier_reconcile_by_arm": dict.fromkeys(ARMS, True),
             "analyze_prompt_files": dict.fromkeys(ARMS, prompt), "stage_settings": dict.fromkeys(ARMS, expected),
             **{key: scope[key] for key in ("tool_paths", "tool_sha256", "transport", "billing")}}, sources, frames)


def plan_bytes(plan):
    return json.dumps(plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def committed_authority(plan_sha):
    line = f"Task 29 frozen launch plan SHA-256 `{plan_sha}`."
    committed = subprocess.run(["git", "show", f"HEAD:{BRIEF.relative_to(trial.REPO)}"],
                               cwd=trial.REPO, capture_output=True, text=True, check=True, timeout=10).stdout
    require(line in committed.splitlines() and line in BRIEF.read_text().splitlines(),
            "the exact launch plan is absent from the committed Task 29 authorization brief")
    return sha256(committed.encode()).hexdigest()


@contextmanager
def fixed_dispatch():
    # The established dispatcher and publisher each name their single layout
    # with a module constant. The attempt, payload and recorder checks are shared.
    with (patch.object(frozen, "LAYOUT", LAYOUT), patch.object(mixed, "TREATMENT", LAYOUT),
          patch.object(trial.task23, "LAYOUT", LAYOUT)):
        yield


def dispatch_inputs(manifest, arm):
    plan = {**manifest, "arm_sources": dict.fromkeys(ARMS, manifest["source_geometry"])}
    return plan, trial.dispatcher_input(plan, manifest["routing"], arm)


def live(plan_sha):
    ROOT.parent.mkdir(mode=0o700, exist_ok=True)
    prior.private_root(ROOT.parent)
    with prior.dispatch_lock(ROOT.parent):
        ROOT.mkdir(mode=0o700, exist_ok=True)
        prior.private_root(ROOT)
        trial.task23.require_unused(ROOT)
        manifest, sources, frames = build_plan()
        require(sha256(plan_bytes(manifest)).hexdigest() == plan_sha, "frozen Task 29 launch plan drifted")
        approval = committed_authority(plan_sha)
        with fixed_dispatch():
            inputs = {arm: dispatch_inputs(manifest, arm) for arm in ARMS}
        env = task22.provider_environment()
        billing, identity = task22.preflight(ROOT, manifest, plan_sha, approval, env)
        pins = {**manifest["fixed_pins"], **billing, str(BRIEF): digest(BRIEF)}
        mixed.verify_files(pins)
        task22.local_provider_check(manifest, env, identity)
        marker = ROOT / "live"
        marker.mkdir(mode=0o700)
        prior.sync_directory(ROOT)
        manifest_path = marker / trial.RUNTIME
        trial.atomic_json(manifest_path, manifest)
        dispatchers, receipts = {}, {}
        state = {"status": "started", "scope_sha256": plan_sha, "approval_sha256": approval,
                 "runtime_sha256": digest(manifest_path), "billing_pins": billing, "arms": receipts,
                 "launch_reservations": 0}
        pins[str(manifest_path)] = state["runtime_sha256"]
        outcome = marker / trial.OUTCOME
        trial.atomic_json(outcome, state)

        def before_attempt():
            require(sum(len(item.entries) for item in dispatchers.values()) < COMBINED_CAP,
                    "the two-arm launch ceiling is exhausted")
            for item in dispatchers.values():
                item.verify_journal()
            mixed.verify_files(pins)
            task22.local_provider_check(manifest, env, identity)

        try:
            with fixed_dispatch():
                for arm, (plan, (root, prompt, config)) in inputs.items():
                    (root / "live" / "empty-cli-cwd").mkdir(mode=0o700, parents=True)
                    work = root / "live" / LAYOUT / "work" / LAYOUT
                    for source_id in frames:
                        (work / source_id).mkdir(mode=0o700, parents=True)
                    dispatcher = dispatchers[arm] = mixed.Dispatcher(root, config, before_attempt, env)
                    receipts[arm] = trial.publish_arm(plan, sources, frames, prompt, dispatcher, arm)
                    pins.update(trial.task23.artifact_pins(root, receipts[arm]))
                    trial.atomic_json(outcome, state)
            total = sum(len(item.entries) for item in dispatchers.values())
            require(total == sum(row["launches"] for row in receipts.values()) <= COMBINED_CAP,
                    "terminal reservations differ from the two arm receipts")
            mixed.verify_files(pins)
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="stopped", error_type=type(error).__name__)
            if isinstance(error, prior.ComparisonError):
                state["stop_reason"] = str(error)
            raise
        finally:
            state["launch_reservations"] = sum(len(item.entries) for item in dispatchers.values())
            trial.atomic_json(outcome, state)
            prior.sync_directory(marker)
    return {**state, "outcome_sha256": digest(outcome)}


def verify_completed(outcome_sha):
    prior.private_root(ROOT)
    marker = ROOT / "live"
    state = read_private(marker / trial.OUTCOME, outcome_sha)
    require(state["status"] == "complete" and set(state["arms"]) == set(ARMS),
            "8k comparison has incomplete arms")
    manifest = read_private(marker / trial.RUNTIME, state["runtime_sha256"])
    require(sha256(plan_bytes(manifest)).hexdigest() == state["scope_sha256"], "completed scope differs")
    bills = state["billing_pins"]
    claude_path, mixed_path = (ROOT / name for name in task22.BILLING_RECEIPTS)
    claude = read_private(claude_path, bills[str(claude_path)])
    both = read_private(mixed_path, bills[str(mixed_path)])
    require(both["plan_sha256"] == claude["plan_sha256"] == state["scope_sha256"]
            and both["approval_sha256"] == claude["authorization_sha256"] == state["approval_sha256"]
            and both["model_launches"] == 0 and both["billing"] == manifest["billing"]
            and both["claude_subreceipt_sha256"] == bills[str(claude_path)]
            and both["codex"]["paid_credit_balance"] == "0" and claude["fresh_credit_profile"] is True
            and claude["extra_usage_enabled"] is False and claude["identity_matches_first_party_status"] is True,
            "completed billing receipt differs from the frozen subscription requirements")
    roots = {}
    with fixed_dispatch():
        for arm, receipt in state["arms"].items():
            plan, (root, _, config) = dispatch_inputs(manifest, arm)
            trial.task23.artifact_pins(root, receipt)
            dispatcher = mixed.Dispatcher(root, config, prior.checker_control.forbidden_runner, {})
            dispatcher.entries = read_private(dispatcher.journal, receipt["journal_sha256"])
            for row in dispatcher.entries:
                key = LAYOUT, row["stage"]
                dispatcher.requests[key] = max(dispatcher.requests[key], row["logical_request"])
            output = roots[arm] = root / "live" / LAYOUT
            context = mixed.task20.RecordingContext(LAYOUT, output / "model-records", "run")
            checked = task22.verified_arm(plan, dispatcher, context)
            result_path = output / "reconciled/results.json"
            result = mixed.rc.load_results(result_path.read_text(encoding="utf-8"))
            require(receipt == {**checked, "results_sha256": digest(result_path)}
                    and {doc.source_id for doc in result.documents} == {r["source_id"] for r in manifest["source_geometry"]},
                    "8k result or reservation journal differs from the published receipt")
    require(state["launch_reservations"] == sum(r["launches"] for r in state["arms"].values()) <= COMBINED_CAP,
            "completed 8k trial exceeds the combined cap")
    return state, roots


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("plan")
    actions.add_parser("live").add_argument("--plan-sha256", required=True)
    actions.add_parser("verify").add_argument("--outcome-sha256", required=True)
    arguments = parser.parse_args()
    match arguments.action:
        case "plan":
            plan, _, _ = build_plan()
            with fixed_dispatch():
                for arm in ARMS:
                    dispatch_inputs(plan, arm)
            result = {"scope_sha256": sha256(plan_bytes(plan)).hexdigest(), "sources": plan["source_counts"],
                      "budget": plan["budget"], "extraction_requests_per_arm": sum(len(p) for p in plan["payload_probes"]),
                      "repair_stress_oversize": sum(not row["full_ledger_and_repair"]["fits"]
                                                   for probes in plan["payload_probes"] for row in probes)}
        case "live":
            result = live(arguments.plan_sha256)
        case "verify":
            result, _ = verify_completed(arguments.outcome_sha256)
    print(json.dumps({**result, "arms": {arm: {k: v for k, v in receipt.items() if k != "attempt_record_sha256"}
                                         for arm, receipt in result.get("arms", {}).items()}}, indent=2))


if __name__ == "__main__":
    main()
