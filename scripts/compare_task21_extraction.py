"""Prepare and verify the isolated 30,000-character chunk comparison."""

from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import contextmanager
from math import ceil
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import compare_task20_extraction as task20

ingest, prior, sizing, review = task20.ingest, task20.prior, task20.sizing, task20.review
digest, read_json, require = task20.digest, task20.read_json, task20.require
atomic_json = task20.atomic_json
task20_frozen_code = task20.frozen_code
task20_verify_plan = task20.verify_plan
task20_approval_scope = task20.approval_scope
REPO = task20.REPO
CANONICAL_ROOT = sizing.PRIVATE / "task21/20261202-30k-chunking-comparison-v1"
BRIEF = REPO / "tasks/21-30k-text-chunking.md"
REFERENCE_PLAN = task20.CANONICAL_ROOT / task20.PLAN
REFERENCE_AUDIT = task20.CANONICAL_ROOT / task20.AUDIT
REFERENCE_SHA256 = "7c2fca5ad104853089a966f5afef273def95190f4deb7b04065189e3f16e2605"
FIXED, TREATMENT = task20.ARMS
CONTROL_CHARS = 8_000
TEXT_TARGET_CHARS = 30_000
TEXT_MAX_CHARS = 40_000
LONG_SOURCE_THRESHOLD_CHARS = 60_000

PROFILE = {
    "comparison": "task21-30k-text-chunking",
    "task20_reference_plan_sha256": REFERENCE_SHA256,
    "control_layout": FIXED,
    "control_range_chars": CONTROL_CHARS,
    "treatment_layout_key": TREATMENT,
    "treatment_target_chars": TEXT_TARGET_CHARS,
    "treatment_single_part_max_chars": TEXT_MAX_CHARS,
    "treatment_hard_new_text_max_chars": TEXT_MAX_CHARS,
    "treatment_part_count_above_single_part_max": "ceil(rendered_snapshot_chars / treatment_target_chars)",
    "treatment_preferred_heading_margin_percent": 10,
    "treatment_requires_current_part_prose_evidence": True,
    "fresh_extraction_for_both_arms": True,
    "scoring_gates": {"minimum_supported_delta": 0, "maximum_unsupported_delta": 0, "maximum_flagged_delta": 2,
                      "long_source_threshold_exclusive_chars": LONG_SOURCE_THRESHOLD_CHARS,
                      "minimum_supported_delta_from_long_sources": 0},
}


@contextmanager
def experiment_profile():
    """Use only in the dedicated experiment process. Restore ingest on exit."""
    with (patch.object(ingest, "WHOLE_DOCUMENT_TARGET_CHARS", TEXT_TARGET_CHARS),
          patch.object(ingest, "WHOLE_DOCUMENT_MAX_CHARS", TEXT_MAX_CHARS)):
        verify_profile()
        yield


def verify_profile():
    require((ingest.HTML_CHAR_CHUNK_SIZE, ingest.WHOLE_DOCUMENT_TARGET_CHARS, ingest.WHOLE_DOCUMENT_MAX_CHARS)
            == (CONTROL_CHARS, TEXT_TARGET_CHARS, TEXT_MAX_CHARS), "Task 21 text profile is not active")


def verify_ranges(report):
    """Require full, contiguous rendered text coverage and the per-arm limits."""
    verify_profile()
    for row in report:
        size = row["rendered_chars"]
        for arm in task20.ARMS:
            ranges = [chunk["current_range"] for chunk in row["arms"][arm]["analyze"]["chunks"]
                      if chunk["current_range"] is not None]
            if arm == FIXED:
                expected = [[start, min(start + CONTROL_CHARS, size)] for start in range(0, size, CONTROL_CHARS)]
                require(ranges == expected, "fixed-width current range differs from the 8,000-character control")
            else:
                parts = 1 if size <= TEXT_MAX_CHARS else ceil(size / TEXT_TARGET_CHARS)
                require(len(ranges) == parts and ranges[0][0] == 0 and ranges[-1][1] == size
                        and all(0 < end - start <= TEXT_MAX_CHARS for start, end in ranges)
                        and all(left[1] == right[0] for left, right in zip(ranges, ranges[1:])),
                        "Task 21 treatment ranges do not match the 30,000/40,000-character profile")


def reference_selection(reference, sources, frames):
    by_id = {source.source_id: source for source in sources}
    ordered = [row["source_id"] for row in reference["selected_sources"]]
    require(len(ordered) == len(set(ordered)) == 10 and all(source_id in by_id and source_id in frames
                                                           for source_id in ordered),
            "Task 20 frozen cohort is missing from the 105-source frame")
    return [by_id[source_id] for source_id in ordered], {
        "method": "Task 20 frozen cohort in its original order",
        "reference_plan_sha256": REFERENCE_SHA256,
        "selected_source_ids": ordered,
    }


def verify_unchanged_frame(current, archived):
    """Check the population and comparison inputs against Task 20's pinned audit."""
    verify_ranges(current)
    population_fields = ("source_id", "rendered_chars", "rendered_utf8_bytes", "in_comparison")
    excluded_frame_fields = {"pdf_work_path", "chunks"}
    chunk_fields = ("chunk_id", "kind", "locator", "physical_pages", "input_sha256", "current_range")
    require(len(current) == len(archived) == 105, "105-source audit is incomplete")
    for row, old_row in zip(current, archived, strict=True):
        require(all(row[field] == old_row[field] for field in population_fields), "frozen source population drifted")
        control, baseline = (record["arms"][FIXED]["analyze"] for record in (row, old_row))
        require({key: value for key, value in control.items() if key not in excluded_frame_fields}
                == {key: value for key, value in baseline.items() if key not in excluded_frame_fields},
                "frozen snapshot or PDF inventory selection differs from Task 20")
        require(len(control["chunks"]) == len(baseline["chunks"]), "Task 20 control chunk count differs")
        for new, old in zip(control["chunks"], baseline["chunks"], strict=True):
            require(all(new[field] == old[field] for field in chunk_fields)
                    and (bool(new["physical_pages"]) or new["chunk_content_sha256"] == old["chunk_content_sha256"]),
                    "fixed-width or visual analysis inputs differ from Task 20")


def comparison_files():
    return task20_frozen_code() | {str(Path(__file__).resolve()): digest(Path(__file__))}


def build_plan(root):
    verify_profile()
    require(root != task20.CANONICAL_ROOT, "Task 21 needs its own private destination")
    reference = task20.load_plan(task20.CANONICAL_ROOT, REFERENCE_SHA256)
    reference_pins = {str(REFERENCE_PLAN): REFERENCE_SHA256,
                      str(REFERENCE_AUDIT): reference["all_source_report_sha256"]}
    prior.checker_control.verify_files(reference_pins)
    archived_audit = read_json(REFERENCE_AUDIT)

    def select_sample(sources, frames, _history):
        return reference_selection(reference, sources, frames)

    def publish(path, payload):
        if path.name == task20.AUDIT:
            verify_unchanged_frame(payload["sources"], archived_audit["sources"])
            payload["text_chunking"] = PROFILE
            for part_group, lengths in (("population", payload["longest_text_part_chars"]),
                                        ("selected", payload["longest_selected_text_part_chars"])):
                payload[f"{part_group}_text_reply_probes_by_arm"] = {
                    arm: sizing.stress_output(lengths[arm], payload["archival_sizing_observations"])
                    for arm in task20.ARMS
                }
        if path.name == task20.PLAN:
            require(all(payload[field] == reference[field] for field in (
                "selected_sources", "selected_sources_csv_sha256", "input_files", "stage_settings", "billing",
                "policy", "transport", "conventions_sha256", "rubric_sha256", "tool_paths", "tool_sha256",
            )), "Task 21 differs from Task 20 outside the treatment or private destination")
            prior.checker_control.verify_files(reference_pins)
            payload["text_chunking"] = PROFILE
            payload["input_files"] |= reference_pins
        atomic_json(path, payload)

    with (patch.object(sizing, "select_sample", select_sample),
          patch.object(task20, "frozen_code", comparison_files),
          patch.object(task20, "atomic_json", publish)):
        return task20.build_plan(root)


def verify_plan(root, plan_sha, *, full=True):
    verify_profile()
    plan = task20_verify_plan(root, plan_sha, full=full)
    require(plan.get("text_chunking") == PROFILE and plan["input_files"].get(str(REFERENCE_PLAN)) == REFERENCE_SHA256
            and str(Path(__file__).resolve()) in plan["comparison_files"] and plan["budget"] == task20.budget(plan["arm_sources"]),
            "frozen Task 21 profile, reference, or launch caps differ")
    return plan


def approval_scope(root, plan, plan_sha):
    require(plan.get("text_chunking") == PROFILE, "approval requires a frozen Task 21 profile")
    return task20_approval_scope(root, plan, plan_sha) | {"text_chunking": PROFILE}


def verify_approval(root, plan, plan_sha, approval_sha):
    path = root / task20.APPROVAL
    require(path.is_file() and not path.is_symlink() and digest(path) == approval_sha,
            "explicit Task 21 approval of this plan digest is required")
    value = read_json(path)
    require(all(value.get(key) == expected for key, expected in approval_scope(root, plan, plan_sha).items())
            and bool(value.get("user_authorization", "").strip())
            and bool(value.get("credits_disabled_confirmation", "").strip())
            and f"Task 21 live approval SHA-256 `{approval_sha}`" in BRIEF.read_text(encoding="utf-8"),
            "recorded Task 21 user approval differs or its task-brief receipt is absent")


def record_approval(root, plan_sha, authorization, credits_disabled):
    with (patch.object(task20, "verify_plan", verify_plan),
          patch.object(task20, "approval_scope", approval_scope)):
        return task20.record_approval(root, plan_sha, authorization, credits_disabled)


def run_comparison(root, plan_sha, approval_sha):
    verify_profile()
    with (patch.object(task20, "verify_plan", verify_plan),
          patch.object(task20, "verify_approval", verify_approval)):
        return task20.run_comparison(root, plan_sha, approval_sha)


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
        require(root == CANONICAL_ROOT, "Task 21 requires its declared private control directory")
        with experiment_profile():
            if args.action == "plan":
                plan = build_plan(root)
                print(json.dumps({"plan_sha256": digest(root / task20.PLAN), "budget": plan["budget"], "model_launches": 0}))
            elif args.action == "record-approval":
                print(record_approval(root, args.plan_sha256, args.approval_text.read_text(encoding="utf-8"),
                                      args.credits_disabled_text.read_text(encoding="utf-8")))
            elif args.action == "live":
                run_comparison(root, args.plan_sha256, args.approval_sha256)
            else:
                plan = verify_plan(root, args.plan_sha256)
                if args.action == "verify":
                    print("Verified the frozen Task 21 comparison plan. Zero model launches.")
                elif args.action == "blind-frame":
                    print(f"Frozen row review tasks: {review.publish_frame(root, plan, args.plan_sha256)}")
                elif args.action == "blind-disputes":
                    count = review.publish_disputes(root, plan, args.plan_sha256, args.reader_one, args.reader_two)
                    print(f"Frozen disputed tasks: {count}")
                else:
                    report = review.score(root, plan, args.plan_sha256, args.reader_one, args.reader_two, args.resolver)
                    print(json.dumps(report))
        return 0
    except prior.ComparisonError as error:
        print(f"Task 21 stopped: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, task20.RecordingError) as error:
        print(f"Task 21 stopped with {type(error).__name__}. Review the private comparison records.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
