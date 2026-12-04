"""Resume the stopped Task 28 Q2 arm with its audited responses and frozen dispatcher."""

from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

# The original approval binds absolute paths, including the prompt locations.
PROJECT = Path("/Users/nikhil/Documents/nik-coding/marketsRecon/product")
sys.path[:0] = [str(PROJECT), str(PROJECT / "src")]

from marketsrecon.recording import content_hash, jsonable
from scripts import run_task28_qualifier_trial as trial
from scripts import verify_task28_stopped_run as stopped

mixed, task22, prior = trial.mixed, trial.task22, trial.prior
require, digest, atomic_json = trial.require, trial.digest, trial.atomic_json
read_private = task22.read_private_file
ROOT = trial.ROOT
CONTINUATION = ROOT / "continuation-q2"
AUDIT_SHA = "97a125a93d1236f1f0fcb7f832bed24e26949f805042bf7512f8a2f8c7c13540"
AMENDMENT = (
    "The owner authorizes Q2 alone to continue after verifying and reusing all 46 successful responses. "
    "Q2 now has an 80-launch cumulative limit and a 40-launch cumulative Claude limit, including the "
    "original 46 and 20 respectively. The trial retains its 240-launch ceiling, first-party subscription "
    "checks and US$0 incremental spend ceiling. Stop and report if Q2 would exceed a limit. Reuse the "
    "Task 28 launcher, model matrix, inputs and treatments. Preserve all original receipts."
)
PREFIX_LAUNCHES = 46
PREFIX_CLAUDE = 20
Q2_CAP = 80
Q2_CLAUDE_CAP = 40
WRITE_ATTEMPT = mixed.llm.write_attempt


def continuation_budget(budget):
    amended = deepcopy(budget)
    arm = amended["arms"]["Q2"]
    arm["launch_limit"] = Q2_CAP
    arm["attempts_by_provider"]["claude"] = Q2_CLAUDE_CAP
    return amended


def authorization():
    brief = trial.BRIEF.relative_to(PROJECT)
    committed = subprocess.run(
        ["git", "-C", str(PROJECT), "show", f"HEAD:{brief}"],
        capture_output=True, text=True, check=True, timeout=10,
    ).stdout
    require(all(AMENDMENT in book.splitlines() for book in (committed, trial.BRIEF.read_text())),
            "the Task 28 Q2 authorization is missing from the committed or working brief")
    return sha256(AMENDMENT.encode()).hexdigest()


def original_run():
    audit_path = ROOT / "terminal-audit.json"
    audit = stopped.verify()
    require(read_private(audit_path, AUDIT_SHA) == audit, "verified stopped run differs from the sealed terminal audit")
    outcome_path = ROOT / "live" / trial.OUTCOME
    outcome = read_private(outcome_path, stopped.OUTCOME_SHA)
    runtime_path = ROOT / "live" / trial.RUNTIME
    runtime = read_private(runtime_path, outcome["runtime_sha256"])
    scope = read_private(ROOT / trial.SCOPE, outcome["scope_sha256"])
    sources = trial.ordered_sources(ROOT, scope["selected_sources"])
    old_arm = Path(scope["routing"]["root_by_arm"]["Q2"])
    journal_path = old_arm / "live" / "launches.json"
    journal_sha = audit["arms"]["Q2"]["journal_sha256"]
    journal = read_private(journal_path, journal_sha)
    records_dir = old_arm / "live" / trial.LAYOUT / "model-records"
    index_path = records_dir / "index.json"
    index = read_private(index_path, audit["q2_index_sha256"])
    record_pins = {item["file"]: audit["q2_recorded_file_sha256"][item["file"]] for item in index["attempts"]}
    records = [read_private(records_dir / name, fingerprint) for name, fingerprint in record_pins.items()]
    require(len(journal) == PREFIX_LAUNCHES and len(records) == PREFIX_LAUNCHES + 1
            and sum(row["engine"] == "claude" for row in journal) == PREFIX_CLAUDE
            and scope["budget"]["combined_launch_limit"] == trial.COMBINED_CAP == 240,
            "original Q2 prefix or trial cap differs")
    pins = {**runtime["fixed_and_derived_pins"], **runtime["billing_pins"], str(audit_path): AUDIT_SHA,
            str(outcome_path): stopped.OUTCOME_SHA, str(runtime_path): outcome["runtime_sha256"],
            str(journal_path): journal_sha, str(index_path): audit["q2_index_sha256"]}
    pins[str(trial.BRIEF)] = digest(trial.BRIEF)
    pins.update({str(records_dir / name): fingerprint for name, fingerprint in record_pins.items()})
    for arm, receipt in outcome["arms"].items():
        pins.update(trial.task23.artifact_pins(Path(scope["routing"]["root_by_arm"][arm]), receipt))
    for row in journal:
        if row["scoped_pdf"]:
            pins.update([trial.task23.private_pin(Path(row["scoped_pdf"]), row["scoped_pdf_sha256"])])
    trial.verify_review_images(ROOT, scope, runtime["image_pins"])
    pins.update(trial.task23.derived_pins(ROOT / "live", scope, runtime["source_geometry"], runtime["image_pins"]))
    mixed.verify_files(pins)
    return scope, sources, runtime, outcome, journal, records, pins


def rebuild_frames(sources, runtime):
    frames = {}
    ingest = mixed.ingest
    with trial.frozen.task21.experiment_profile():
        for source, expected in zip(sources, runtime["source_geometry"], strict=True):
            frozen_dir = ROOT / "live" / "work" / source.source_id
            native = frozen_dir / source.local_path.name
            snapshot = frozen_dir / "snapshot.txt"
            markdown, blocks = ingest._markdown_snapshot(native.read_text(encoding="utf-8"))
            require(source.source_type == "md" and markdown == snapshot.read_text(encoding="utf-8"),
                    "materialized Q2 snapshot differs from its frozen Markdown")
            pdf = source.pdf_path.resolve(strict=True)
            pages = tuple(expected["selected_physical_pages"])
            frame = ingest.IngestedSource(
                source=replace(source, date=ingest.extract_pdf_text_date(markdown)),
                snapshot_text_path=snapshot, native_source_path=native,
                chunks=[*ingest._text_chunks(snapshot, markdown, blocks, trial.LAYOUT),
                        *ingest._flagged_pdf_chunks(pdf, pages)],
                pdf_native_path=pdf, pdf_snapshot_text_path=frozen_dir / "pdf_snapshot.txt",
                pdf_page_count=expected["physical_page_count"], flagged_pages=pages,
                pdf_scrambled_pages=tuple(expected["scrambled_physical_pages"]),
                pdf_ocr_pages=tuple(expected["ocr_physical_pages"]),
            )
            require(trial.frozen.describe_inputs(frame) == expected, "original Q2 snapshot differs from its frozen geometry")
            frames[source.source_id] = frame
    return frames


class PrefixVerified(prior.RecordingError):
    """Offline replay stopped at the audited request before any reservation."""


class ContinuationDispatcher(mixed.Dispatcher):
    def __init__(self, root, plan, verify, env, journal, records, *, offline):
        super().__init__(root, plan, verify, env)
        self.original_journal = journal
        self.records = records
        self.position = 0
        self.blocked_verified = False
        self.offline = offline
        self.saved_response = None
        self.last_stage = None

    def checked_call(self, prompt_file, inputs, **options):
        if self.blocked_verified:
            return self.parse(prompt_file, inputs, **options)
        row = self.records[self.position]
        context = options["context"]
        visual = None
        if context.visual_pdf:
            request = context.visual_pdf
            pdf = request.pdf_path.resolve()
            visual = {
                "pdf_path": str(pdf), "pdf_sha256": digest(pdf), "transport": "pdf_path",
                "requested_pages": list(request.requested_pages), "page_scope_complete": request.page_scope_complete,
                "attached_pages": [], "opened_pages": None,
            }
        configuration = {key: options.get(key) for key in ("engine", "model", "effort")}
        configuration["max_repair_attempts"] = options.get("max_repair_attempts", prior.REPAIRS)
        parser = options["parser"]
        prompt_path = Path(prompt_file).resolve()
        variables = options.get("template_vars") or {}
        require(
            row["run_id"] == context.run_id and row["stage"] == context.stage
            and row["source_id"] == context.source_id and row["chunk_id"] == context.chunk_id
            and row["upstream_lineage"] == list(context.upstream_lineage)
            and row["parser"] == f"{parser.__module__}.{parser.__qualname__}"
            and row["prompt_file"] == str(prompt_path) and row["prompt_file_hash"] == digest(prompt_path)
            and row["prompt_template"] == prompt_path.read_text(encoding="utf-8")
            and row["configuration"] == configuration and row["configuration_hash"] == content_hash(configuration)
            and row["inputs"] == jsonable(inputs) and row["inputs_hash"] == content_hash(inputs)
            and row["template_variables"] == jsonable(variables)
            and row["template_variables_hash"] == content_hash(variables) and row.get("visual_pdf") == visual,
            f"Q2 replay request metadata differs at position {self.position + 1}",
        )
        return self.parse(prompt_file, inputs, **options)

    def run_attempt(self, arm, context, expected, pdf, projection, logical, attempt, command, prompt, input_hashes):
        if not self.blocked_verified:
            row = self.records[self.position]
            self.verify_journal()
            mixed.verify_files(input_hashes)
            require(arm == trial.LAYOUT and attempt == row["attempt"] == 1
                    and context.stage == row["stage"] and row["command"] == command
                    and row["input_file_hashes"] == input_hashes and row["full_prompt"] == prompt,
                    f"Q2 replay request bytes differ at position {self.position + 1}")
            if self.position < len(self.original_journal):
                entry = self.original_journal[self.position]
                pages = list(context.visual_pdf.requested_pages) if pdf else []
                require(bool(projection) == bool(entry["scoped_pdf"]),
                        f"Q2 replay PDF route differs at position {self.position + 1}")
                outbound = prompt
                if projection:
                    outbound = prior.prompt_with_scoped_pdf(prompt, pdf, Path(entry["scoped_pdf"]))
                elif pages:
                    outbound = trial.transport.image_prompt(prompt, pdf, pages)
                require(logical == entry["logical_request"] and pages == entry["requested_physical_pages"]
                        and trial.sizing.sha_text(prompt) == entry["prompt_sha256"]
                        and trial.sizing.sha_text(outbound) == entry["provider_prompt_sha256"],
                        f"Q2 replay request routing differs at position {self.position + 1}")
                self.entries.append(dict(entry))
                self.persist()
                self.saved_response = row
                return subprocess.CompletedProcess(command, row["exit_code"], row["raw_stdout"], row["raw_stderr"])
            require(context.stage == "visual_verifier" and logical == 17 and len(self.entries) == PREFIX_LAUNCHES,
                    "rebuilt Q2 pipeline reached a different previously blocked request")
            self.blocked_verified = True
            if self.offline:
                raise PrefixVerified("all 46 responses and the previously blocked request matched")
        return super().run_attempt(arm, context, expected, pdf, projection, logical, attempt, command, prompt, input_hashes)

    def write_attempt(self, context, regenerated):
        if self.saved_response is None:
            return WRITE_ATTEMPT(context, regenerated)
        saved = self.saved_response
        private_run_fields = {"started_at", "ended_at", "duration_seconds", "invocation_id", "call_id", "code_commit"}
        require(jsonable({key: val for key, val in regenerated.items() if key not in private_run_fields})
                == {key: val for key, val in saved.items() if key not in private_run_fields},
                f"Q2 replay parser or recorder differs at position {self.position + 1}")
        path = WRITE_ATTEMPT(context, saved)
        self.saved_response = None
        self.position += 1
        return path

    def call_parsed(self, arm, prompt_file, inputs, **options):
        self.last_stage = options["context"].stage
        # Apply metadata checks to the guarded parser selected by the frozen dispatcher.
        original_call = prior.CALL_PARSED
        with patch.object(prior, "CALL_PARSED", self.checked_call):
            self.parse = original_call
            return super().call_parsed(arm, prompt_file, inputs, **options)


def execute(root, prepared, verify, env, *, offline):
    scope, sources, runtime, _, journal, records, _ = prepared
    plan = trial.dispatch_plan({**scope, "budget": continuation_budget(scope["budget"])},
                               runtime["source_geometry"], runtime["image_pins"])
    _, prompt, config = trial.dispatcher_input(plan, scope["routing"], "Q2")
    (root / "live" / "empty-cli-cwd").mkdir(mode=0o700, parents=True)
    for source in sources:
        (root / "live" / trial.LAYOUT / "work" / trial.LAYOUT / source.source_id).mkdir(mode=0o700, parents=True)
    dispatcher = ContinuationDispatcher(root, config, verify, env, journal, records, offline=offline)
    return plan, sources, runtime, prompt, dispatcher


def publish(plan, sources, runtime, prompt, dispatcher):
    frames = rebuild_frames(sources, runtime)
    with patch.object(mixed.llm, "write_attempt", dispatcher.write_attempt):
        receipt = trial.publish_arm(plan, sources, frames, prompt, dispatcher, "Q2")
    require(dispatcher.position == PREFIX_LAUNCHES and dispatcher.blocked_verified,
            "the completed Q2 arm did not reuse the full audited prefix")
    return receipt


def preflight():
    authorization()
    prepared = original_run()
    with TemporaryDirectory(prefix=".q2-replay-", dir=ROOT) as scratch:
        *args, dispatcher = execute(
            Path(scratch), prepared, prior.checker_control.forbidden_runner, {}, offline=True,
        )
        with patch.object(mixed.llm, "run_cli", prior.checker_control.forbidden_runner):
            try:
                publish(*args, dispatcher)
            except PrefixVerified:
                require(dispatcher.position == PREFIX_LAUNCHES and dispatcher.blocked_verified
                        and dispatcher.entries == prepared[4], "offline replay did not verify the complete prefix")
            else:
                raise prior.ComparisonError("offline replay did not stop at the audited next request")
    return {"reused_responses": PREFIX_LAUNCHES, "blocked_request_verified": True, "new_model_launches": 0}


def live():
    with prior.dispatch_lock(ROOT.parent):
        CONTINUATION.mkdir(mode=0o700, exist_ok=True)
        prior.private_root(CONTINUATION)
        require({entry.name for entry in CONTINUATION.iterdir()} <= set(task22.BILLING_RECEIPTS),
                "the one-use Q2 continuation already started or contains unexpected files")
        prepared = original_run()
        scope, _, _, original, _, _, pins = prepared
        approval_sha = authorization()
        code = Path(__file__).resolve()
        pins[str(code)] = digest(code)
        mixed.verify_files(pins)
        env = task22.provider_environment()
        billing, identity = task22.preflight(CONTINUATION, scope, original["scope_sha256"], approval_sha, env)
        for path, fingerprint in billing.items():
            trial.task23.private_pin(Path(path), fingerprint)
        pins.update(billing)
        task22.local_provider_check(scope, env, identity)
        prior.sync_directory(ROOT)
        outcome = CONTINUATION / trial.OUTCOME
        state = {
            "status": "started", "scope_sha256": original["scope_sha256"], "approval_sha256": approval_sha,
            "original_outcome_sha256": stopped.OUTCOME_SHA, "continuation_code_sha256": pins[str(code)],
            "budget": continuation_budget(scope["budget"]), "arms": dict(original["arms"]), "billing_pins": billing,
        }
        atomic_json(outcome, state)
        dispatcher = None
        other_launches = sum(receipt["launches"] for receipt in original["arms"].values())

        def before_launch():
            require(other_launches + len(dispatcher.entries) < trial.COMBINED_CAP,
                    "the original 240-launch trial cap is exhausted")
            mixed.verify_files(pins)
            task22.local_provider_check(scope, env, identity)

        try:
            *args, dispatcher = execute(CONTINUATION, prepared, before_launch, env, offline=False)
            state["arms"]["Q2"] = publish(*args, dispatcher)
            mixed.verify_files(pins)
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="stopped", error_type=type(error).__name__)
            cause = error
            while cause.__cause__ is not None:
                cause = cause.__cause__
            if isinstance(cause, prior.ComparisonError):
                state["stop_reason"] = str(cause)
                if dispatcher is not None:
                    state["stop_stage"] = dispatcher.last_stage
                raise cause
            raise
        finally:
            q2_launches = len(dispatcher.entries) if dispatcher is not None and dispatcher.blocked_verified else PREFIX_LAUNCHES
            state["launch_reservations"] = other_launches + q2_launches
            state["new_q2_launches"] = q2_launches - PREFIX_LAUNCHES
            state["reused_q2_responses"] = dispatcher.position if dispatcher is not None else 0
            entries = dispatcher.entries if dispatcher is not None and dispatcher.blocked_verified else prepared[4]
            state["q2_launches_by_stage"] = dict(Counter(entry["stage"] for entry in entries))
            state["q2_launches_by_provider"] = dict(Counter(entry["engine"] for entry in entries))
            atomic_json(outcome, state)
            prior.sync_directory(CONTINUATION)
    return {**state, "outcome_sha256": digest(outcome)}


def verify_completed(outcome_sha):
    scope, sources, runtime, original, prefix, records, _ = original_run()
    state = read_private(CONTINUATION / trial.OUTCOME, outcome_sha)
    require(state["status"] == "complete" and state["original_outcome_sha256"] == stopped.OUTCOME_SHA
            and state["scope_sha256"] == original["scope_sha256"] and state["approval_sha256"] == authorization()
            and state["continuation_code_sha256"] == digest(Path(__file__).resolve())
            and state["budget"] == continuation_budget(scope["budget"])
            and state["reused_q2_responses"] == PREFIX_LAUNCHES
            and set(state["arms"]) == set(trial.ARMS)
            and all(state["arms"][arm] == receipt for arm, receipt in original["arms"].items()),
            "the completed continuation does not preserve the stopped run and its three complete arms")
    expected_billing = {str(CONTINUATION / name) for name in task22.BILLING_RECEIPTS}
    billing = state["billing_pins"]
    require(set(billing) == expected_billing, "missing Q2 continuation billing attestations")
    claude_path, mixed_path = (CONTINUATION / name for name in task22.BILLING_RECEIPTS)
    claude = read_private(claude_path, billing[str(claude_path)])
    both = read_private(mixed_path, billing[str(mixed_path)])
    require(both["plan_sha256"] == claude["plan_sha256"] == state["scope_sha256"]
            and both["approval_sha256"] == claude["authorization_sha256"] == state["approval_sha256"]
            and both["billing"] == scope["billing"] and both["model_launches"] == 0
            and both["claude_subreceipt_sha256"] == billing[str(claude_path)]
            and both["codex"]["paid_credit_balance"] == "0"
            and claude["fresh_credit_profile"] is True and claude["extra_usage_enabled"] is False
            and claude["identity_matches_first_party_status"] is True,
            "Q2 continuation billing attestations differ from the required subscription checks")
    receipt = state["arms"]["Q2"]
    trial.task23.artifact_pins(CONTINUATION, receipt)
    plan = trial.dispatch_plan({**scope, "budget": state["budget"]},
                               runtime["source_geometry"], runtime["image_pins"])
    _, _, config = trial.dispatcher_input(plan, scope["routing"], "Q2")
    dispatcher = mixed.Dispatcher(CONTINUATION, config, prior.checker_control.forbidden_runner, {})
    dispatcher.entries = read_private(dispatcher.journal, receipt["journal_sha256"])
    require(dispatcher.entries[:PREFIX_LAUNCHES] == prefix and len(dispatcher.entries) > PREFIX_LAUNCHES,
            "completed Q2 journal does not begin with the original 46 launches")
    outstanding = records[-1]
    first_new = dispatcher.entries[PREFIX_LAUNCHES]
    require(all(first_new[key] == outstanding[key] for key in ("stage", "source_id", "chunk_id", "attempt"))
            and first_new["logical_request"] == 17
            and first_new["prompt_sha256"] == trial.sizing.sha_text(outstanding["full_prompt"])
            and first_new["requested_physical_pages"] == outstanding["visual_pdf"]["requested_pages"],
            "the first new Q2 launch differs from the audited unlaunched request")
    for row in dispatcher.entries:
        key = (trial.LAYOUT, row["stage"])
        dispatcher.requests[key] = max(dispatcher.requests[key], row["logical_request"])
    q2_output = CONTINUATION / "live" / trial.LAYOUT
    record_dir = q2_output / "model-records"
    index = read_private(record_dir / "index.json", receipt["recorder_index_sha256"])
    for saved, entry in zip(records[:-1], index["attempts"][:PREFIX_LAUNCHES], strict=True):
        name = f"attempt-{saved['call_id']}-{saved['attempt']}.json"
        require(entry["file"] == name and read_private(record_dir / name, receipt["attempt_record_sha256"][name]) == saved,
                "completed Q2 recorder does not retain an original response and its attempt identity")
    first_new_file = index["attempts"][PREFIX_LAUNCHES]["file"]
    new_record = read_private(record_dir / first_new_file, receipt["attempt_record_sha256"][first_new_file])
    immutable_request = ("full_prompt", "command", "input_file_hashes", "inputs_hash", "configuration_hash",
                         "template_variables_hash", "prompt_file_hash", "visual_pdf", "parser")
    require(new_record["call_id"] != outstanding["call_id"]
            and all(new_record[key] == outstanding[key] for key in immutable_request),
            "the first live continuation record differs from the audited unlaunched request")
    context = mixed.task20.RecordingContext(trial.LAYOUT, record_dir, "run")
    checked = task22.verified_arm(plan, dispatcher, context)
    result_path = q2_output / "reconciled" / "results.json"
    result = mixed.rc.load_results(result_path.read_text(encoding="utf-8"))
    total = sum(arm["launches"] for arm in state["arms"].values())
    require(receipt == {**checked, "results_sha256": digest(result_path)}
            and {document.source_id for document in result.documents} == {source.source_id for source in sources}
            and total == state["launch_reservations"] <= trial.COMBINED_CAP
            and receipt["launches_by_stage"] == state["q2_launches_by_stage"]
            and receipt["launches_by_provider"] == state["q2_launches_by_provider"]
            and receipt["launches"] - PREFIX_LAUNCHES == state["new_q2_launches"],
            "the continued arm result or cumulative launch counts differ")
    roots = {arm: Path(path) / "live" / trial.LAYOUT for arm, path in scope["routing"]["root_by_arm"].items()}
    roots["Q2"] = q2_output
    return state, roots


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("preflight")
    sub.add_parser("live")
    sub.add_parser("verify-result").add_argument("--outcome-sha256", required=True, type=task22.prior_review.sha256_arg)
    args = parser.parse_args()
    try:
        if args.action == "preflight":
            state = preflight()
        elif args.action == "live":
            state = live()
        else:
            state, roots = verify_completed(args.outcome_sha256)
            state = {**state, "output_roots": {arm: str(path) for arm, path in roots.items()}}
    except prior.ComparisonError as error:
        print(f"Task 28 Q2 continuation stopped: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, prior.RecordingError, subprocess.SubprocessError) as error:
        print(f"Task 28 Q2 continuation stopped with {type(error).__name__}. See the private receipts.", file=sys.stderr)
        return 1
    print(json.dumps(state, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
