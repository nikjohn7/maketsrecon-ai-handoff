"""Count saved final-row reasons and replay the canary reconciliation only."""

from collections import Counter
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import run_task30_batch_canary as canary
from marketsrecon import llm, reconcile, results as rc
from marketsrecon.recording import RecordingContext, jsonable


OUTCOME_SHA = "707f0adef9248372175b39691415d8922780e3276f51043cf39a90a2b6a014fb"
TRIAL_ROOT = canary.trial.PRIVATE / "task28/20261203-replicated-qualifier-trial-v2"
COMPARATORS = {
    "Q1": ("runs/ce0c3dfc1a66724c", "c5f3ab9e57d36f5bfd6ba756ce4c838046b0f5b19de90280d9c8a23deae7ec51"),
    "Q2": ("continuation-q2", "2cc68ac7caafae66544dc2bfe9fb69b0079bcbcbec7b98fc00623d99fd9e464a"),
}


def counts(rows):
    return {"rows": len(rows), "flagged": sum(row.review_status != "none" for row in rows),
            "reason_rows": Counter(code for row in rows for code in {r.code for r in row.review_reasons})}


def replay(arm, plan, outcome):
    live = canary.ROOT / "runs" / arm / "live"
    receipt = canary.read_private(live / "outcome.json", outcome["arms"][arm]["outcome_sha256"])["receipt"]
    root = live / canary.LAYOUT
    published = root / "reconciled/results.json"
    canary.read_private(published, receipt["results_sha256"])
    saved_results = rc.load_results(published.read_text())
    records = root / "model-records"
    index = canary.read_private(records / "index.json", receipt["recorder_index_sha256"])
    attempts = iter([row for row in index["attempts"] if row["stage"].startswith("reconcile_")])

    def recorded(prompt, inputs, *, parser, context, engine, model, effort, **options):
        row = next(attempts)
        path = records / row["file"]
        saved = canary.read_private(path, receipt["attempt_record_sha256"][row["file"]])
        canary.require(saved["status"] == "success" and saved["stage"] == context.stage, "saved attempt stage or status changed")
        canary.require((saved["engine"], saved["model"], saved["effort"]) == (engine, model, effort), "saved attempt settings changed")
        canary.require(saved["inputs"] == jsonable(inputs) and saved["prompt_file_hash"] == canary.digest(Path(prompt)), "saved inputs or prompt hash changed")
        canary.require(saved["full_prompt"] == llm._compose_prompt(Path(prompt).read_text(), inputs), "saved full prompt changed")
        raw = saved["response_text"]
        payload = parser(raw)
        canary.require(jsonable(payload) == saved["parsed_payload"], "saved parsed payload changed")
        return llm.ParsedCallResult(payload, raw, engine, saved["attempt"], (path,))

    settings = plan["stage_settings"][arm]["reconcile_scope"]
    with patch.object(llm, "call_parsed", recorded):
        replayed = reconcile.run_reconcile(
            [root / canary.LAYOUT / "output.csv"], near_leaf=True, qualifier_experiment=True,
            engine=settings["engine"], model=settings["model"], effort=settings["effort"],
            context=RecordingContext(canary.LAYOUT, records, "run"),
        )
    canary.require(next(attempts, None) is None, "unused saved reconciliation attempts")
    rows = [reconcile.row_from_raw(raw, "reconciled", i) for i, raw in enumerate(replayed.output_rows)]
    rebuilt = replayed.results_tracker.finish(rows, replayed.tracked_rows, canary.LAYOUT)
    checked = rc.load_results(json.dumps(rc.to_plain(rebuilt)))
    canary.require({call for row in checked.results for call in row.lineage.contributing_call_ids} == {
        call for row in saved_results.results for call in row.lineage.contributing_call_ids
    }, "replayed lineage differs from saved results")
    return {"saved": counts(saved_results.results), "replay": counts(checked.results)}


def main():
    outcome = canary.read_private(canary.ROOT / "outcome.json", OUTCOME_SHA)
    plan = canary.read_private(canary.ROOT / canary.trial.RUNTIME, outcome["runtime_sha256"])
    report = {arm: replay(arm, plan, outcome) for arm in canary.ARMS}
    for arm, (directory, expected) in COMPARATORS.items():
        path = TRIAL_ROOT / directory / "live" / canary.LAYOUT / "reconciled/results.json"
        canary.read_private(path, expected)
        report[arm] = counts(rc.load_results(path.read_text()).results)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
