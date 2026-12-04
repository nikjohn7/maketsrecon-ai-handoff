"""Verify the frozen terminal receipts and the unlaunched Q2 request offline."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import run_task28_qualifier_trial as trial
from scripts.score_task24_qualifier_pilot import canonical

OUTCOME_SHA = "e402a80532ca0c94a46f774679c37c32d7301fb73ad270c78fa24008495ec600"
LAUNCHER_SHA = "76c203aac6de562aa79fa130994e9b46488183278da392464cdbb5a384918a70"
require = trial.require


def verify():
    root = trial.ROOT
    state = trial.task22.read_private_file(root / "live" / trial.OUTCOME, OUTCOME_SHA)
    require(state["status"] == "stopped" and set(state["arms"]) == {"R1", "R2", "Q1"}
            and state["stop_reason"] == "approved launch or repair cap exhausted", "unexpected terminal state")
    scope, sources, _ = trial.approved_inputs(root, state["scope_sha256"], state["approval_sha256"],
                                              LAUNCHER_SHA, prelaunch=False)
    runtime = trial.task22.read_private_file(root / "live" / trial.RUNTIME, state["runtime_sha256"])
    require(runtime["scope_sha256"] == state["scope_sha256"] and runtime["approval_sha256"] == state["approval_sha256"]
            and runtime["budget"] == scope["budget"] and runtime["routing"] == scope["routing"], "runtime differs")
    # The brief records completion evidence after dispatch. Its launch-time bytes are in Git.
    fixed = dict(runtime["fixed_and_derived_pins"])
    fixed.pop(str(trial.BRIEF))
    trial.mixed.verify_files(fixed | runtime["billing_pins"])
    plan = trial.dispatch_plan(scope, runtime["source_geometry"], runtime["image_pins"])
    rows = {}
    for arm in trial.ARMS:
        arm_root, _, config = trial.dispatcher_input(plan, scope["routing"], arm)
        dispatcher = trial.mixed.Dispatcher(arm_root, config, trial.prior.checker_control.forbidden_runner, {})
        journal_sha = trial.digest(dispatcher.journal)
        entries = trial.task22.read_private_file(dispatcher.journal, journal_sha)
        dispatcher.entries = entries
        for entry in entries:
            key = trial.LAYOUT, entry["stage"]
            dispatcher.requests[key] = max(dispatcher.requests[key], entry["logical_request"])
        output = arm_root / "live" / trial.LAYOUT
        context = trial.mixed.task20.RecordingContext(trial.LAYOUT, output / "model-records", "run")
        result_path = output / "reconciled/results.json"
        if arm in state["arms"]:
            receipt = state["arms"][arm]
            trial.task23.artifact_pins(arm_root, receipt)
            checked = trial.task22.verified_arm(plan, dispatcher, context)
            require({**checked, "results_sha256": trial.digest(result_path)} == receipt, "completed receipt differs")
            result = trial.mixed.rc.load_results(result_path.read_text())
            require({d.source_id for d in result.documents} == {s.source_id for s in sources}, "source set differs")
        else:
            require(not result_path.exists(), "partial arm unexpectedly published final results")
            index_path = context.record_dir / "index.json"
            require(journal_sha == "1a89d3ba110627e7c9562d7e62bf8a56bf9076d204472cb8567f3a385e1ba50d",
                    "stopped-arm journal differs from the audited prefix")
            index = trial.task22.read_private_file(
                index_path, "da01d7f64e4a3d6e6003768ed3b0ce68df2ffa4a6edb5cedbf881ecec4bb6558")
            attempts = index["attempts"]
            require(index["record_count"] == len(attempts) == len(entries) + 1, "partial recorder count differs")
            partial_pins = {}
            for i, item in enumerate(attempts):
                name = item["file"]
                require(name == Path(name).name and name not in partial_pins, "duplicate or invalid attempt path")
                path = context.record_dir / name
                partial_pins[name] = trial.digest(path)
                record = trial.task22.read_private_file(path, partial_pins[name])
                if i == len(entries):
                    require(record["status"] == item["status"] == "runner_error"
                            and record["stage"] == item["stage"] == "visual_verifier"
                            and record["attempt"] == item["attempt"] == 1
                            and not record.get("response_text") and not record.get("raw_response_json"),
                            "final recorder entry differs from the rejected verifier")
                    break
                entry = entries[i]
                require(entry["sequence"] == i + 1 and record["status"] == item["status"] == "success"
                        and all(entry[k] == item[k] == record[k] for k in ("stage", "source_id", "chunk_id", "attempt"))
                        and entry["prompt_sha256"] == trial.sizing.sha_text(record["full_prompt"])
                        and trial.task22.prior_review.verified_return(entry, config["stage_settings"][entry["stage"]],
                                                                    plan["transport"]), "partial attempt differs")
            require(sha256(canonical(partial_pins).encode()).hexdigest()
                    == "dc49b73a0320a4d77166419170ecba5a6359be8d9b83e1d097b965dff36cf0f5",
                    "partial record set differs from its terminal audit")
            require(sum(e["engine"] == "claude" for e in entries) == config["budget"]["attempts_by_provider"]["claude"]
                    and len(entries) < config["budget"]["combined_launch_limit"], "provider ceiling differs")
        rows[arm] = {"launches": len(entries), "stages": dict(Counter(e["stage"] for e in entries)),
                     "providers": dict(Counter(e["engine"] for e in entries)), "journal_sha256": journal_sha,
                     "repairs": sum(e["attempt"] > 1 for e in entries),
                     "results_sha256": trial.digest(result_path) if result_path.exists() else None}
    require(sum(a["launches"] for a in rows.values()) == state["launch_reservations"] == 163,
            "combined launches differ")
    return {"outcome_sha256": OUTCOME_SHA, "arms": rows, "q2_recorded_file_sha256": partial_pins,
            "q2_index_sha256": trial.digest(index_path), "decision": "inconclusive"}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True))
