"""Blind-review the Task 21 treatment and score against the frozen Task 20 baseline."""

from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import compare_task21_mixed as mixed, continue_task21_mixed as continuation

review, sizing, task21 = mixed.task21.review, mixed.sizing, mixed.task21
digest, read_json, require = mixed.digest, mixed.read_json, mixed.require
atomic_json = mixed.atomic_json


def verified_return(row, settings, transport):
    if (row["engine"], row["planned_model"], row["planned_effort"]) != (
            settings["engine"], settings["model"], settings["effort"]):
        return False
    if row["status"] != "returned" or type(row["returncode"]) is not int or row["returncode"] != 0:
        return False
    turns = row["provider_reported_turns"]
    reasons = row["provider_stop_reasons"]
    usage = row["provider_reported_output_tokens"]
    if type(turns) is not int:
        return False
    if row["engine"] == "codex":
        return (turns == 1 and reasons is None
                and (usage is None or type(usage) is int and 0 <= usage < transport["codex_output_token_reserve"]))
    visual = bool(row["requested_physical_pages"])
    route = "scoped_pdf" if visual else "text"
    return (1 <= turns <= (mixed.prior.PDF_TURNS if visual else mixed.prior.TEXT_TURNS)
            and isinstance(reasons, list) and bool(reasons) and all(isinstance(reason, str) for reason in reasons)
            and reasons[-1] in {"end_turn", "stop_sequence"}
            and not {"max_tokens", "model_context_window_exceeded", "length"}.intersection(reasons)
            and (usage is None or type(usage) is int and 0 <= usage <= turns * transport["claude_output_tokens"][route]))


def completed_outcome(root, plan, plan_sha, terminal_hashes):
    original_outcome = mixed.read_pinned(root / "live/outcome.json", continuation.ORIGINAL_FILES["live/outcome.json"])
    require(original_outcome["status"] == "stopped" and original_outcome["plan_sha256"] == plan_sha,
            "the original one-use dispatch outcome was replaced or differs from the approved plan")

    recovery = root / continuation.CONTINUATION
    path = recovery / "outcome.json"
    require(path.is_file() and not path.is_symlink(), "the treatment must complete before the blind review")
    mixed.prior.private_root(recovery)
    outcome = mixed.read_pinned(path, terminal_hashes["completion_outcome_sha256"])
    require(outcome["status"] == "complete" and outcome["original_completion_replayed_offline"] is True
            and outcome["prior_launches_included"] == 1
            and outcome["original_dispatch_outcome_sha256"] == continuation.ORIGINAL_FILES["live/outcome.json"],
            "the continuation must complete with its pinned original response before blind review")
    freeze_path = recovery / "continuation-plan.json"
    require(freeze_path.is_file() and not freeze_path.is_symlink(), "the continuation plan is missing or changed")
    freeze = read_json(freeze_path)
    _, original_entry, _, original_pins = continuation.recovery_verification(
        root, plan, plan_sha, freeze["approval_sha256"], freeze["continuation_code_sha256"],
    )
    budget = plan["budget"]
    require(freeze["plan_sha256"] == plan_sha and freeze["budget"] == budget
            and freeze["original_artifacts"] == original_pins and freeze["prior_launches_included"] == 1
            and freeze["replay_additional_launches"] == 0
            and freeze["startup_notice_sha256"] == sorted(continuation.STARTUP_NOTICES),
            "the continuation plan or original evidence pins differ")
    mixed.verify_files({str(recovery / "mixed-provider-billing-preflight.json"): freeze["billing_preflight_sha256"]})
    journal_path = recovery / "launches.json"
    entries = mixed.read_pinned(journal_path, terminal_hashes["continuation_journal_sha256"])
    by_stage = Counter(row["stage"] for row in entries)
    by_provider = Counter(row["engine"] for row in entries)
    stages, providers = budget["arms"][mixed.TREATMENT]["attempts_by_stage"], budget["attempts_by_provider"]
    require(0 < len(entries) == outcome["launch_reservations"] <= budget["combined_launch_limit"]
            and entries[0] == original_entry and by_stage == outcome["launch_reservations_by_stage"]
            and by_provider == outcome["launch_reservations_by_provider"]
            and all(count <= stages.get(key, 0) for key, count in by_stage.items())
            and all(count <= providers.get(key, 0) for key, count in by_provider.items())
            and all(row["sequence"] == index and row["arm"] == mixed.TREATMENT
                    and verified_return(row, plan["stage_settings"][row["stage"]], plan["transport"])
                    for index, row in enumerate(entries, 1)), "the completed continuation journal differs")
    require(not (recovery / "model-records/index.json").exists() or "recorder_index_sha256" in terminal_hashes,
            "recorder index exists but its SHA-256 was not supplied")
    if "recorder_index_sha256" in terminal_hashes:
        index = mixed.read_pinned(recovery / "model-records/index.json", terminal_hashes["recorder_index_sha256"])
        require(index["run_id"] == mixed.TREATMENT and len(entries) == index["record_count"] == len(index["attempts"])
                and all(attempt["status"] in {"success", "parse_error"}
                        and all(attempt[key] == row[key] for key in ("stage", "source_id", "chunk_id", "attempt"))
                        for row, attempt in zip(entries, index["attempts"], strict=True)),
                "the sealed recorder index differs from the continuation journal")
    return outcome, {**terminal_hashes, "continuation_plan_sha256": digest(freeze_path)}


def frame_payloads(root, plan, plan_sha, terminal_hashes):
    live = root / "live"
    outcome, completion_pins = completed_outcome(root, plan, plan_sha, terminal_hashes)
    require(outcome["status"] == "complete" and outcome["plan_sha256"] == plan_sha
            and outcome["completed_arms"] == [mixed.TREATMENT] and not outcome["incomplete_calls"]
            and set(outcome["authoritative_result_digests"]) == {mixed.TREATMENT}
            and outcome["historical_baseline_model_launches"] == 0,
            "the treatment must complete before the blind review")
    result_file = live / mixed.TREATMENT / "reconciled/results.json"
    result_sha = outcome["authoritative_result_digests"][mixed.TREATMENT]
    require(result_file.is_file() and not result_file.is_symlink() and digest(result_file) == result_sha,
            "the frozen treatment result is missing or changed")
    result = mixed.rc.load_results(result_file.read_text(encoding="utf-8"))
    sources = {item["source_id"]: item for item in plan["selected_sources"]}
    with patch.object(sizing, "ARMS", (mixed.TREATMENT,)):
        tasks, rows = review.final_frame({mixed.TREATMENT: result}, sources)
    sources_in_frame = {quote["source_id"] for task in tasks for quote in task["retained_evidence"]}
    catalog = {key: {name: source[name] for name in ("title", "firm", "markdown", "pdf", "text_sha256")}
               for key, source in sources.items() if key in sources_in_frame}
    blind = {"schema_version": 1, "rubric_sha256": plan["rubric_sha256"],
             "conventions_sha256": plan["conventions_sha256"], "sources": catalog, "tasks": tasks}
    crosswalk = {"plan_sha256": plan_sha, "treatment_result_sha256": result_sha, "completion_pins": completion_pins,
                 "historical_baseline_files": plan["historical_baseline_files"], "rows": rows[mixed.TREATMENT]}
    return blind, crosswalk


def publish_frame(root, plan, plan_sha, terminal_hashes):
    frame, crosswalk = frame_payloads(root, plan, plan_sha, terminal_hashes)
    directory = root / "adjudication"
    directory.mkdir(mode=0o700)
    (directory / "coordinator").mkdir(mode=0o700)
    atomic_json(directory / "blind-frame.json", frame)
    atomic_json(directory / "coordinator/crosswalk.json",
                {**crosswalk, "blind_frame_sha256": digest(directory / "blind-frame.json")})
    return len(frame["tasks"])


def pinned_judgments(path, frame_sha, rubric_sha, tasks):
    require(path.is_file() and not path.is_symlink(), "the reader receipt must be a regular file")
    file_sha = digest(path)
    reader, labels = review.judgments(path, frame_sha, rubric_sha, tasks)
    require(digest(path) == file_sha, "the reader receipt changed during verification")
    return reader, labels, file_sha


def read_labels(root, plan, plan_sha, terminal_hashes, first, second):
    frame, crosswalk = frame_payloads(root, plan, plan_sha, terminal_hashes)
    directory = root / "adjudication"
    frame_file = directory / "blind-frame.json"
    frame_sha = digest(frame_file)
    require(read_json(frame_file) == frame and read_json(directory / "coordinator/crosswalk.json")
            == {**crosswalk, "blind_frame_sha256": frame_sha}, "frozen reviewer packet or crosswalk changed")
    tasks = {task["blind_id"]: task for task in frame["tasks"]}
    first_reader, first_labels, first_sha = pinned_judgments(first, frame_sha, plan["rubric_sha256"], tasks)
    second_reader, second_labels, second_sha = pinned_judgments(second, frame_sha, plan["rubric_sha256"], tasks)
    require(first_reader != second_reader, "two independent first readers are required")
    disputed = review.disputed_tasks(tasks, first_labels, second_labels)
    return frame_sha, tasks, crosswalk, (first_reader, second_reader), first_labels, [first_sha, second_sha], {
        **frame, "tasks": list(disputed.values()), "blind_frame_sha256": frame_sha,
    }


def treatment_report(plan, rows, tasks, labels):
    sizes = {row["source_id"]: row["rendered_chars"] for row in plan["selected_sources"]}
    report = review.score_rows({task21.FIXED: [], mixed.TREATMENT: rows}, tasks, labels, sizes)
    trial = report["counts"][mixed.TREATMENT]
    baseline = plan["historical_baseline_counts"]
    delta = {key: value - baseline[key] for key, value in trial.items()}
    limits = plan["gates"]
    require(limits["long_source_threshold_exclusive_chars"] == task21.LONG_SOURCE_THRESHOLD_CHARS,
            "blinded scoring long-source threshold differs")
    gates = {
        "supported_delta_at_least_zero": delta["supported"] >= limits["minimum_supported_delta"],
        "unsupported_delta_at_most_zero": delta["unsupported"] <= limits["maximum_unsupported_delta"],
        "flag_delta_at_most_two": delta["flagged"] <= limits["maximum_flagged_delta"],
        "supported_delta_above_60000_chars_at_least_zero": (
            delta["supported_above_60000_chars"] >= limits["minimum_supported_delta_from_long_sources"]),
    }
    sensitivity = report["sensitivity_if_unresolved_were_later_adjudicated"]
    measures = {"supported_delta": "supported", "unsupported_delta": "unsupported",
                "supported_delta_above_60000_chars": "supported_above_60000_chars"}
    adjusted = {name: [value - baseline[measure] for value in sensitivity[name]]
                for name, measure in measures.items()}
    return {"counts": {"historical_fixed_8k": baseline, "mixed_provider_30k": trial}, "treatment_minus_fixed": delta,
            "gates": gates, "passed": all(gates.values()),
            "sensitivity_if_unresolved_were_later_adjudicated": adjusted}


def sha256_arg(value):
    if re.fullmatch(r"[a-fA-F0-9]{64}", value) is None:
        raise argparse.ArgumentTypeError("expected a 64-digit hexadecimal SHA-256")
    return value.lower()


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="action")
    for name in ("blind-frame", "blind-disputes", "score"):
        action = commands.add_parser(name)
        action.add_argument("--plan-sha256", required=True)
        action.add_argument("--completion-outcome-sha256", type=sha256_arg, required=True)
        action.add_argument("--continuation-journal-sha256", type=sha256_arg, required=True)
        action.add_argument("--recorder-index-sha256", type=sha256_arg)
        if name != "blind-frame":
            action.add_argument("--reader-one", required=True, type=Path)
            action.add_argument("--reader-two", required=True, type=Path)
        if name == "score":
            action.add_argument("--resolver", type=Path)
    args = parser.parse_args(argv)
    terminal_hashes = {key: getattr(args, key) for key in (
        "completion_outcome_sha256", "continuation_journal_sha256", "recorder_index_sha256",
    ) if getattr(args, key) is not None}
    try:
        root = mixed.prior.private_root(mixed.ROOT)
        with task21.experiment_profile():
            plan = mixed.verify_plan(root, args.plan_sha256)
        if args.action == "blind-frame":
            print(f"Frozen blinded treatment tasks: {publish_frame(root, plan, args.plan_sha256, terminal_hashes)}")
            return 0
        frame_sha, tasks, crosswalk, readers, labels, reader_digests, disputes = read_labels(
            root, plan, args.plan_sha256, terminal_hashes, args.reader_one, args.reader_two,
        )
        disputed_tasks = {task["blind_id"]: task for task in disputes["tasks"]}
        coordinator = root / "adjudication/coordinator"
        dispute_file = root / "adjudication/blind-disputes.json"
        dispute_receipt = coordinator / "dispute-receipt.json"
        if args.action == "blind-disputes":
            require(not dispute_receipt.exists(), "the dispute packet has already been frozen")
            if not dispute_file.exists():
                atomic_json(dispute_file, disputes)
        dispute_sha = None
        if args.action == "blind-disputes" or disputed_tasks or dispute_file.exists() or dispute_receipt.exists():
            require(dispute_file.is_file() and not dispute_file.is_symlink() and read_json(dispute_file) == disputes,
                    "the frozen dispute packet is missing or changed")
            dispute_sha = digest(dispute_file)
            receipt = {"blind_frame_sha256": frame_sha, "blind_disputes_sha256": dispute_sha,
                       "reader_file_digests": reader_digests}
            if args.action == "blind-disputes":
                atomic_json(dispute_receipt, receipt)
            else:
                require(dispute_receipt.is_file() and not dispute_receipt.is_symlink()
                        and read_json(dispute_receipt) == receipt, "the frozen dispute or reader receipts changed")
        if args.action == "blind-disputes":
            print(f"Frozen blinded disputes: {len(disputed_tasks)}")
            return 0
        if disputed_tasks:
            require(args.resolver is not None, "independent blind resolution is missing")
            resolver, resolved, resolver_sha = pinned_judgments(
                args.resolver, dispute_sha, plan["rubric_sha256"], disputed_tasks,
            )
            require(resolver not in readers, "the resolver must be independent from the first two readers")
            labels.update(resolved)
            reader_digests.append(resolver_sha)
        report = treatment_report(plan, crosswalk["rows"], tasks, labels)
        score_file = coordinator / "score.json"
        require(not score_file.exists(), "the treatment score has already been frozen")
        atomic_json(score_file, {"plan_sha256": args.plan_sha256, "blind_frame_sha256": frame_sha,
                                 "blind_disputes_sha256": dispute_sha,
                                 "treatment_result_sha256": crosswalk["treatment_result_sha256"],
                                 "historical_baseline_files": crosswalk["historical_baseline_files"],
                                 "completion_pins": crosswalk["completion_pins"],
                                 "disputed_rows": len(disputed_tasks),
                                 "reader_file_digests": reader_digests, **report})
        print(json.dumps(report, sort_keys=True))
    except mixed.prior.ComparisonError as error:
        print(f"Task 21 treatment adjudication stopped: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, mixed.task20.RecordingError) as error:
        print(f"Task 21 treatment adjudication stopped with {type(error).__name__}. Review private records.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
