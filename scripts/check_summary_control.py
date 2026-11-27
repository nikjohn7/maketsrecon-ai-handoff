"""Plan, validate and replay Task 09's bounded summary control."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import llm
from marketsrecon.recording import RecordingContext, RecordingError, atomic_json, content_hash
from scripts.check_authoritative_replay import EXPECTED_ATTEMPTS, check_results, compare_attempts, compare_outputs
from scripts.check_qv3_acceptance import listing
from scripts.check_recorded_control import comparison_files, verify_record_integrity
from scripts.correct_recorded_control import CorrectionRunner
from scripts.recorded_control import (AUTH_OVERRIDE_MARKERS, ReplayRunner, digest, forbidden_runner,
                                      read_json, run_control_reconciliation, run_control_summaries,
                                      verify_inputs, verify_records)
from scripts.replay_recorded_control import SharedEvidenceReplay
from tests.qv3_support import verify_reference

LIMIT = 10
SUMMARY_DIRS = ("digests", "firm-pages", "deliverables")
INPUTS_MARKER = "\n## Machine-readable inputs\n"
REPAIR_MARKERS = tuple(
    f"\n\nThe previous response did not satisfy the {kind} contract. Return only corrected {kind}.\n\n"
    for kind in ("JSON", "Markdown")
)


def request(command, prompt):
    marker = max((INPUTS_MARKER, *REPAIR_MARKERS), key=prompt.rfind)
    repair = marker in REPAIR_MARKERS
    template, _, payload = prompt.rpartition(marker)
    inputs = json.loads(payload)
    if repair:
        inputs = inputs["original_inputs"]
    stage = "digest" if "native_source_path" in inputs else "firm_page"
    if stage == "firm_page":
        # The input shape and final calls are known at plan time. Digest theme
        # text becomes available after the four upstream summary calls finish.
        inputs["digests"] = [{k: v for k, v in item.items() if k != "themes"} for item in inputs["digests"]]
    key = {"stage": stage, "identity": inputs.get("source_id") or inputs["firm"],
           "sha256": content_hash([command[:-1], template.rstrip(), inputs])}
    return key, repair, inputs


class PlanRunner:
    def __init__(self, reuse):
        self.reuse = reuse
        self.requests = []

    def __call__(self, command, prompt):
        key, repair, inputs = request(command, prompt)
        if repair:
            raise RecordingError("plan response requires an unexpected repair")
        match = self.reuse._reuse(command, prompt)
        self.requests.append({**key, "exact_reuse": match is not None})
        if match is not None:
            stdout = match[0]["stdout"]
        elif key["stage"] == "digest":
            stdout = json.dumps({"firm": inputs["firm"], "document_title": inputs["document_title"],
                                 "themes": [], "stances": []})
        else:
            stdout = f"# {inputs['firm']}\n\n## Sources\n"
        return subprocess.CompletedProcess(command, 0, stdout, "")


class LiveSummaryRunner(CorrectionRunner):
    def __init__(self, *args, requests, **kwargs):
        super().__init__(*args, limit=LIMIT, **kwargs)
        self.requests = [{k: v for k, v in item.items() if k != "exact_reuse"} for item in requests]
        self.position_in_plan = 0
        self.current = None

    def run_recorded(self, command, prompt, input_file_hashes):
        key, repair, _ = request(command, prompt)
        if repair:
            if key != self.current:
                raise RecordingError("summary repair differs from the planned request")
        else:
            if self.position_in_plan >= len(self.requests) or key != self.requests[self.position_in_plan]:
                raise RecordingError("summary request differs from the plan")
            self.current = key
            self.position_in_plan += 1
        if any(digest(name) != expected for name, expected in input_file_hashes.items()):
            raise RecordingError("recorded summary input changed before dispatch")
        return super().run_recorded(command, prompt, input_file_hashes)


def prior_summaries(prior_live):
    index = read_json(prior_live / "model-records/index.json")["attempts"]
    journal = read_json(prior_live / "runner-journal.json")
    paths = [prior_live / "model-records" / row["file"] for row in index[EXPECTED_ATTEMPTS:]]
    records = [read_json(path) for path in paths]
    entries = journal[EXPECTED_ATTEMPTS:]
    if [row["stage"] for row in records] != ["digest"] * 4 + ["firm_page"] * 3:
        raise RecordingError("corrected control must contain four digest and three firm-page requests")
    for record, entry in zip(records, entries, strict=True):
        if content_hash(record["inputs"]) != record["inputs_hash"] or entry["command"][-1] != record["full_prompt"]:
            raise RecordingError("historical summary request integrity check failed")
    return entries, records, [{"path": str(path), "sha256": digest(path)} for path in paths]


def subscription_preflight(root):
    if any(marker in key for marker in AUTH_OVERRIDE_MARKERS for key in os.environ):
        raise RecordingError("provider authentication override present")
    status = subprocess.run(["claude", "auth", "status", "--json"], capture_output=True, text=True, check=True)
    auth = json.loads(status.stdout)
    if auth.get("loggedIn") is not True or auth.get("authMethod") != "claude.ai" or auth.get("apiProvider") != "firstParty":
        raise RecordingError("Claude first-party subscription authentication was not verified")
    config_dir = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home())
    account = read_json(config_dir / ".claude.json").get("oauthAccount", {})
    if account.get("hasExtraUsageEnabled") is not False:
        raise RecordingError("Claude account cache does not confirm that extra usage is disabled")
    atomic_json(root / "billing-preflight.json", {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "subscription_only_verified": True, "auth_method": "claude.ai", "api_provider": "firstParty",
        "extra_usage_enabled": False,
    })


def generate(root, out, runner):
    context = RecordingContext("task09-summaries", out / "model-records", "digest")
    return run_control_summaries(root / "control", root / "reconciled/results.json", out, runner, context)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "run"))
    parser.add_argument("--prior-root", type=Path, required=True)
    parser.add_argument("--poc-root", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    prior, root = args.prior_root.resolve(strict=True), args.root.resolve()
    poc = verify_reference(args.poc_root)
    verify_inputs(prior)
    if (prior.name != "20261028-corrected01" or prior.parent.name != "task04"
            or prior.parent.parent.name != "private-controls" or root.parent != prior.parent or root == prior):
        raise RecordingError("use the corrected control and a fresh sibling private directory")
    protected = {folder: listing(folder) for folder in (prior, poc)}
    prior_live = prior / "live"
    verify_records(prior_live)
    history = prior_summaries(prior_live)

    with patch.object(llm, "_default_runner", forbidden_runner):
        if args.mode == "plan":
            root.mkdir(mode=0o700)
            journal = read_json(prior_live / "runner-journal.json")
            replay = ReplayRunner(journal[:EXPECTED_ATTEMPTS], prior_live, root)
            adapter = SharedEvidenceReplay(replay, root / "shared-evidence-id-map.json")
            from marketsrecon import sharedevidence
            with patch.object(sharedevidence, "judge_groups", adapter):
                run_control_reconciliation(root, prior / "sources.csv", replay)
            replay.finish()
            files = compare_outputs(prior_live, root)
            attempts = compare_attempts(prior_live, root)
            counts = check_results(root)
            # The reuse matcher needs the same root for named document paths,
            # but its synthetic journal lives with the plan artifacts.
            reuse = CorrectionRunner(root, prior_live, *history, 0, plan_only=True)
            planner = PlanRunner(reuse)
            digests, pages = generate(root, root / "plan", planner)
            if (len(digests), len(pages), len(planner.requests)) != (4, 3, 7):
                raise RecordingError("plan does not match the approved summary scope")
            baseline_files = [root / "reconciled/results.json", *(root / "work/control").glob("*/*")]
            baseline = {str(path): digest(path) for path in baseline_files if path.is_file()}
            atomic_json(root / "plan.json", {"requests": planner.requests, "baseline": baseline,
                        "upstream_files": files, "upstream_attempts": attempts, "counts": counts})
            print(f"PASS: {attempts} upstream attempts and {files} legacy files matched, zero model calls")
            print("PASS: planned four digests and three firm pages with at most seven initial launches and ten total")
        else:
            plan = read_json(root / "plan.json")
            if len(plan["requests"]) != 7 or any(digest(name) != expected for name, expected in plan["baseline"].items()):
                raise RecordingError("planned summary inputs changed")
            subscription_preflight(root)
            live = root / "live"
            live.mkdir(mode=0o700)
            # The plan-only matcher never dispatched or recorded an attempt.
            plan_journal = root / "runner-journal.json"
            if read_json(plan_journal) != []:
                raise RecordingError("summary control has already started")
            plan_journal.rename(root / "plan" / "reuse-journal.json")
            runner = LiveSummaryRunner(root, prior_live, *history, 0, requests=plan["requests"])
            generate(root, live, runner)
            if runner.position_in_plan != 7:
                raise RecordingError("summary run did not consume its plan")
            atomic_json(live / "runner-journal.json", runner.logical)
            verify_records(live)
            verify_record_integrity(live)
            replay = ReplayRunner(runner.logical, root, root)
            out = root / "replay"
            generate(root, out, replay)
            replay.finish()
            if comparison_files(live, SUMMARY_DIRS) != comparison_files(out, SUMMARY_DIRS):
                raise RecordingError("summary replay outputs differ")
            reused = len(runner.logical) - len(runner.live.entries)
            atomic_json(root / "summary-validation.json", {"launches": len(runner.live.entries), "reused": reused,
                        "replay_attempts": replay.position, "replay_matches": True})
            print(f"PASS: {len(runner.live.entries)} launches, {reused} reused requests, {replay.position} zero-model replay attempts")

    if any(listing(folder) != before for folder, before in protected.items()):
        raise RecordingError("protected reference directory changed")
    verify_reference(poc)
    print("PASS: corrected control and POC unchanged")


if __name__ == "__main__":
    main()
