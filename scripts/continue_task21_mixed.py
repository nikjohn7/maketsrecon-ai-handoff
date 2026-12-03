"""Continue Task 21 by reusing the exact first completion after two CLI startup notices."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import compare_task21_mixed as mixed

require, digest, read_json, atomic_json = mixed.require, mixed.digest, mixed.read_json, mixed.atomic_json
prior, transport, sizing, task21 = mixed.prior, mixed.transport, mixed.sizing, mixed.task21
ORIGINAL_FILES = {
    "live/outcome.json": "c834d99cc48a0e04824a2a9f2d21d26b4419e588ce1f2bf12cc0b94ac2aec555",
    "live/launches.json": "777a007ade64a7fdefd04a2c14074af61bd29bfe0d625fd0b2961bb81b9f68a8",
    "billing-preflight.json": "acf6a50b57a84b5715519ba1053bf5370616ec81ff32710f0cdcc75b6bede3dd",
    "mixed-provider-billing-preflight.json": "c663a230aae07dd72c7199eb53d6ba2f74939302b5814bafdd35b17fa6b8d7c0",
}
ORIGINAL_INDEX_SHA = "5fab8c2ad3718f872e1ca4f43929ee84a91af8304c49f7bed15afb1d4a1cd2c2"
ORIGINAL_ATTEMPT_SHA = "1a6a605e06e6121fc3324e161b074a1a102f46f471cb29e0e43686ab7a345e54"
STARTUP_NOTICES = {
    "7be2181ba5ecff7c6fef5ef204bcf8d4e40c3e018c0b1be17b76917bd9b8e17d",
    "098e801ebc95c9c7312a945849442846324dcf639365a297313248993822711b",
}
ATTEST_CODEX = transport.attest_codex
RECORDING_CONTEXT = mixed.task20.RecordingContext
CONTINUATION = "continuation"


def codex_with_startup_notices(completed, model):
    # Codex reports these two startup diagnostics as error items. Accept each
    # exact message once, only after thread start and before any turn event.
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    kept, notices = [], []
    for line in lines:
        event = json.loads(line)
        require(isinstance(event, dict), "invalid Codex continuation event")
        if len(kept) == 1 and kept[0][0] == "thread.started" and event.get("type") == "item.completed":
            item = event.get("item") or {}
            if isinstance(item, dict) and item.get("type") == "error" and isinstance(item.get("message"), str):
                signature = sizing.sha_text(item["message"])
                require(signature in STARTUP_NOTICES and signature not in notices, "unapproved Codex startup error")
                notices.append(signature)
                continue
        kept.append((event.get("type"), line))
    # Preserve the unmodified stdout for the normal production attempt record.
    filtered = subprocess.CompletedProcess(completed.args, completed.returncode,
                                           "\n".join(line for _, line in kept), completed.stderr)
    return ATTEST_CODEX(filtered, model), notices


def frozen_attempt(root, plan_sha):
    paths = {str(root / path): value for path, value in ORIGINAL_FILES.items()}
    directory = root / "live" / mixed.TREATMENT / "model-records"
    index_path = directory / "index.json"
    index = mixed.read_pinned(index_path, ORIGINAL_INDEX_SHA)
    require(len(index["attempts"]) == 1, "original attempt index differs")
    path = directory / index["attempts"][0]["file"]
    original = mixed.read_pinned(path, ORIGINAL_ATTEMPT_SHA)
    paths.update({str(index_path): ORIGINAL_INDEX_SHA, str(path): ORIGINAL_ATTEMPT_SHA})
    mixed.verify_files(paths)
    stopped = read_json(root / "live/outcome.json")
    rows = read_json(root / "live/launches.json")
    require(stopped["status"] == "stopped" and stopped["plan_sha256"] == plan_sha and stopped["launch_reservations"] == 1
            and stopped["completed_arms"] == [] and len(rows) == 1 and original["status"] == "runner_error"
            and original["engine"] == "codex" and original["model"] == mixed.SOL and original["effort"] == "high",
            "original failure does not match the approved continuation")
    row = rows[0]
    require(row["sequence"] == row["logical_request"] == row["attempt"] == original["attempt"] == 1
            and row["status"] == "stopped" and row["stage"] == original["stage"] == "analyze"
            and row["requested_physical_pages"] == [] and sizing.sha_text(original["full_prompt"]) == row["prompt_sha256"]
            and row["prompt_sha256"] == row["provider_prompt_sha256"], "original attempt identity or payload differs")
    completed = subprocess.CompletedProcess(original["command"], original["exit_code"],
                                            original["raw_stdout"], original["raw_stderr"])
    (turns, reasons, output_tokens), notices = codex_with_startup_notices(completed, mixed.SOL)
    require(set(notices) == STARTUP_NOTICES, "original attempt lacks its two pinned startup diagnostics")
    payload, usage, _, error = mixed.llm._provider_output("codex", completed.stdout)
    require(error is None and usage.get("output_tokens") == output_tokens, "original Codex result or usage differs")
    candidates, summary = prior.parse_complete("analyze", original["inputs"], mixed.llm.parse_response, payload)
    require(len(candidates) == 7 and bool(summary), "original completion failed the unchanged extraction parser")
    replay = {**row, "status": "returned", "returncode": 0, "provider_reported_turns": turns,
              "provider_stop_reasons": reasons, "provider_reported_output_tokens": output_tokens,
              "reuses_prior_started_cli": True, "original_model_attempt_sha256": ORIGINAL_ATTEMPT_SHA}
    return original, replay, completed, paths


class ContinuationDispatcher(mixed.Dispatcher):
    def __init__(self, root, plan, verify, env, continuation, evidence):
        super().__init__(root, plan, verify, env)
        self.journal = continuation / "launches.json"
        self.original, first_row, self.saved, _ = evidence
        self.entries = [first_row]
        self.replayed = False
        self.persist()

    def run_attempt(self, arm, context, expected, pdf, projection, logical, attempt, command, prompt, input_hashes):
        if self.replayed:
            return super().run_attempt(arm, context, expected, pdf, projection, logical, attempt,
                                       command, prompt, input_hashes)
        self.verify_journal()
        self.verify()
        mixed.verify_files(input_hashes)
        row = self.entries[0]
        require(arm == row["arm"] and logical == attempt == 1 and expected is not None
                and pdf is None and projection is None and context.stage == row["stage"]
                and context.source_id == row["source_id"] and context.chunk_id == row["chunk_id"]
                and input_hashes == self.original["input_file_hashes"]
                and list(input_hashes.values()) == [expected["input_sha256"]]
                and command == self.original["command"] and prompt == self.original["full_prompt"],
                "reconstructed first request does not match the saved completion")
        self.replayed = True
        print("Task 21 reused launch 1/438 (codex, analyze) from its exact recorded completion", flush=True)
        return self.saved


def recovery_verification(root, plan, plan_sha, approval_sha, code_sha):
    mixed.verify_approval(root, plan, plan_sha, approval_sha)
    require(digest(__file__) == code_sha, "continuation code changed after verification")
    return frozen_attempt(root, plan_sha)


def continue_comparison(root, plan_sha, approval_sha, code_sha):
    with prior.dispatch_lock(root.parent):
        plan = mixed.verify_plan(root, plan_sha)
        evidence = recovery_verification(root, plan, plan_sha, approval_sha, code_sha)
        out = root / CONTINUATION
        out.mkdir(mode=0o700, exist_ok=True)
        prior.private_root(out)
        require(not any((out / name).exists() for name in ("outcome.json", "launches.json", "continuation-plan.json"))
                and not (root / "live" / mixed.TREATMENT / "reconciled/results.json").exists(),
                "the one-time continuation already started or an authoritative result exists")
        env = {"claude": mixed.task20.dispatch_env(), "codex": transport.codex_env()}
        receipt, claude_account = mixed.billing_preflight(out, plan, plan_sha, approval_sha, env)
        original_pins = evidence[3]
        freeze_path = out / "continuation-plan.json"
        atomic_json(freeze_path, {"plan_sha256": plan_sha, "approval_sha256": approval_sha,
                                  "continuation_code_sha256": code_sha, "original_artifacts": original_pins,
                                  "startup_notice_sha256": sorted(STARTUP_NOTICES), "budget": plan["budget"],
                                  "billing_preflight_sha256": receipt, "prior_launches_included": 1,
                                  "replay_additional_launches": 0, "created_at": datetime.now(timezone.utc).isoformat()})
        prior.sync_directory(out)
        work_pins = {}
        fixed_pins = original_pins | {str(Path(__file__).resolve()): code_sha, str(freeze_path): digest(freeze_path),
                                      str(out / "mixed-provider-billing-preflight.json"): receipt}

        def before_launch():
            mixed.verify_plan(root, plan_sha, full=False)
            mixed.verify_approval(root, plan, plan_sha, approval_sha)
            check = prior.checker_control.check_concurrency
            for engine in env:
                check(Path(plan["tool_paths"][engine]))
            prior.checker_control.check_managed_settings(env["claude"])
            mixed.verify_files(fixed_pins | work_pins)
            require(mixed.task20.dispatch_env() == env["claude"] and transport.codex_env() == env["codex"]
                    and prior.checked_billing_profile(env["claude"]) == claude_account,
                    "provider subscription configuration changed")

        outcome = out / "outcome.json"
        state = {"status": "started", "plan_sha256": plan_sha, "completed_arms": [],
                 "authoritative_result_digests": {}, "historical_baseline_model_launches": 0,
                 "original_dispatch_outcome_sha256": ORIGINAL_FILES["live/outcome.json"], "prior_launches_included": 1}
        atomic_json(outcome, state)
        dispatcher = None
        try:
            dispatcher = ContinuationDispatcher(root, plan, before_launch, env, out, evidence)
            sources = mixed.ingest.load_sources(task21.CANONICAL_ROOT / mixed.task20.SELECTED)
            require([source.source_id for source in sources] == [row["source_id"] for row in plan["selected_sources"]],
                    "source order changed before continuation")
            frames, offset = {}, 0
            common, template = sizing.analyze_template()
            work = root / "live" / mixed.TREATMENT / "work" / mixed.TREATMENT
            for source, frozen in zip(sources, plan["arm_sources"][mixed.TREATMENT], strict=True):
                frame = mixed.ingest.create_snapshot(source, work, text_layout=mixed.TREATMENT)
                require(sizing.describe_analyze(frame, root, mixed.TREATMENT, common, template, offset) == frozen,
                        "reconstructed treatment snapshot differs from the original freeze")
                frames[source.source_id] = frame
                offset += len(frozen["chunks"])
                for path in (frame.snapshot_text_path, frame.pdf_snapshot_text_path, frame.native_source_path, frame.pdf_native_path):
                    work_pins[str(path)] = digest(path)

            def continuation_context(run_id, record_dir, stage):
                require(run_id == mixed.TREATMENT and stage == "run", "continuation recorder route differed")
                return RECORDING_CONTEXT(run_id, out / "model-records", stage)

            def attest(completed, model):
                return codex_with_startup_notices(completed, model)[0]

            with (patch.object(transport, "attest_codex", attest),
                  patch.object(mixed.task20, "RecordingContext", continuation_context)):
                state["authoritative_result_digests"][mixed.TREATMENT] = mixed.run_treatment(root, sources, frames, dispatcher)
            require(dispatcher.replayed, "the original completion was not replayed")
            state["completed_arms"] = [mixed.TREATMENT]
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="stopped", error_type=type(error).__name__)
            if isinstance(error, prior.ComparisonError):
                state["stop_reason"] = str(error)
            raise
        finally:
            entries = dispatcher.entries if dispatcher is not None else None
            state["incomplete_calls"] = dispatcher.incomplete_calls if dispatcher is not None else None
            state["original_completion_replayed_offline"] = dispatcher.replayed if dispatcher is not None else None
            state["launch_reservations"] = len(entries) if entries is not None else None
            state["launch_reservations_by_stage"] = Counter(row["stage"] for row in entries) if entries is not None else None
            state["launch_reservations_by_provider"] = Counter(row["engine"] for row in entries) if entries is not None else None
            atomic_json(outcome, state)
    return state


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "live"))
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--approval-sha256", required=True)
    parser.add_argument("--continuation-code-sha256")
    args = parser.parse_args(argv)
    try:
        root = prior.private_root(mixed.ROOT)
        with task21.experiment_profile():
            if args.action == "verify":
                code_sha = digest(__file__)
                plan = mixed.verify_plan(root, args.plan_sha256)
                recovery_verification(root, plan, args.plan_sha256, args.approval_sha256, code_sha)
                print(json.dumps({"continuation_code_sha256": code_sha, "original_completion_valid": True,
                                  "prior_launches_included": 1, "model_launches": 0}))
            else:
                require(bool(args.continuation_code_sha256), "the verified continuation digest is required")
                state = continue_comparison(root, args.plan_sha256, args.approval_sha256, args.continuation_code_sha256)
                print(json.dumps(state, sort_keys=True))
    except prior.ComparisonError as error:
        print(f"Task 21 continuation stopped: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, mixed.task20.RecordingError, subprocess.SubprocessError) as error:
        print(f"Task 21 continuation stopped with {type(error).__name__}. Review private records.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
