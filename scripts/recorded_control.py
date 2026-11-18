"""Task 04's explicitly authorized private control and strict no-model replay.

This is an operator control harness, not production job management. Real runs
require the task's approved scope plus a separately verified billing preflight.
No private inputs or generated artifacts belong in the repository.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from marketsrecon import csvio, export, ingest, llm, reconcile, summarize
from marketsrecon.assemble import CLIENT_FAILURE_COLUMNS
from marketsrecon.recording import RecordingContext, RecordingError, atomic_json, jsonable

REPO = Path(__file__).resolve().parents[1]
TITLES = (
    "Equity Outlook 4Q 2026: Rising Rates Shift the Balance of Risks",
    "Asset Allocation Outlook 4Q 2026: Repricing Risk, Recalibrating Exposure",
    "CIO Outlook 2027: Start, Middle or End of the Cycle?",
    "Sector Market Perspectives: Q4 2026",
)
LIMIT = 120
# Task 04 recorded its extraction with this model. The product no longer offers
# it; only this harness re-allows it, to reproduce that recorded control.
RECORDED_EXTRACTION_MODEL = "gpt-6.1-sol"
AUTH_OVERRIDE_MARKERS = ("API_KEY", "AUTH_TOKEN", "BEDROCK", "VERTEX", "FOUNDRY",
                         "ANTHROPIC_BASE", "OPENAI_BASE")


def read_json(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def forbidden_runner(*args, **kwargs):
    raise RecordingError("real model dispatch forbidden outside the control runner")


class BoundedRunner:
    """Single-use serial journal; counts launches, including repair invocations."""

    def __init__(self, root: Path, *, launch=subprocess.Popen, limit=LIMIT,
                 journal_name="runner-journal.json"):
        self.root, self.launch, self.limit = root, launch, limit
        self.entries = []
        self.journal = root / journal_name
        if self.journal.exists():
            raise RecordingError("control already started; automatic rerun is forbidden")
        atomic_json(self.journal, self.entries)

    def __call__(self, command, prompt):
        if len(self.entries) >= self.limit:
            raise RecordingError("approved runner invocation limit reached")
        if command[0] not in {"claude", "codex"} or command[-1] != prompt:
            raise RecordingError("unexpected control command")
        # Explicit process-local access. No ambient plugins, MCP or write tools
        # for Claude; Codex writes only in this private cwd under its sandbox.
        extra = (["--ephemeral", "--sandbox", "workspace-write", "--skip-git-repo-check",
                  "--ignore-user-config"] if command[0] == "codex" else
                 ["--tools", "Read", "--allowedTools", "Read", "--permission-mode", "dontAsk",
                  "--setting-sources", "", "--settings", '{"disableAllHooks":true}',
                  "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
                  "--no-session-persistence", "--add-dir", str(self.root), "--"])
        command[-1:-1] = extra
        entry = {"sequence": len(self.entries) + 1, "command": list(command), "execution_kind":"live",
                 "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(), "status": "reserved",
                 "stdout": "", "stderr": "", "returncode": None}
        self.entries.append(entry)
        atomic_json(self.journal, self.entries)
        print(f"dispatch {entry['sequence']}/{self.limit}: {command[0]}", flush=True)
        process = None
        auth_override = False
        try:
            # Repeat the billing preflight's environment check at each launch.
            # Pass this same snapshot to the child so a later environment change
            # cannot slip between validation and dispatch.
            env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
            if any(marker in key for key in env for marker in AUTH_OVERRIDE_MARKERS):
                auth_override = True
                raise RecordingError("provider authentication override present at dispatch")
            process = self.launch(command, text=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                  cwd=self.root, env=env)
            entry.update(pid=process.pid, status="started")
            atomic_json(self.journal, self.entries)
            stdout, stderr = process.communicate()
            entry.update(status="finished", returncode=process.returncode,
                         stdout=stdout, stderr=stderr)
            atomic_json(self.journal, self.entries)
        except BaseException as exc:
            def capture(stdout=None, stderr=None, returncode=None):
                # Preserve partial output from both the initial failure and
                # cleanup without duplicating a later complete stream.
                for name, value in (("stdout", stdout), ("stderr", stderr)):
                    value = llm._text(value)
                    previous = entry[name]
                    if value and value not in previous:
                        entry[name] = value if previous in value else previous + value
                if returncode is not None:
                    entry["returncode"] = returncode

            def capture_exception(error):
                capture(getattr(error, "stdout", None) or getattr(error, "output", None),
                        getattr(error, "stderr", None), getattr(error, "returncode", None))

            capture_exception(exc)
            if process is not None:
                # A recording/communication failure must not leave the provider
                # running after this control reports that it has stopped.
                cleanup_errors = []
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
                except BaseException as cleanup_error:
                    cleanup_errors.append(f"terminate:{type(cleanup_error).__name__}")
                    capture_exception(cleanup_error)
                    try:
                        process.kill()
                    except BaseException as kill_error:
                        cleanup_errors.append(f"kill:{type(kill_error).__name__}")
                        capture_exception(kill_error)
                try:
                    stdout, stderr = process.communicate(timeout=5)
                    capture(stdout, stderr, process.returncode)
                except BaseException as cleanup_error:
                    cleanup_errors.append(f"communicate:{type(cleanup_error).__name__}")
                    capture_exception(cleanup_error)
                    try:
                        process.kill()
                    except BaseException as kill_error:
                        cleanup_errors.append(f"kill:{type(kill_error).__name__}")
                        capture_exception(kill_error)
                    try:
                        stdout, stderr = process.communicate(timeout=5)
                        capture(stdout, stderr, process.returncode)
                    except BaseException as final_error:
                        cleanup_errors.append(f"communicate_after_kill:{type(final_error).__name__}")
                        capture_exception(final_error)
                capture(returncode=process.returncode)
                if cleanup_errors:
                    entry["cleanup_errors"] = cleanup_errors
            entry.update(status="runner_error", error=type(exc).__name__)
            if auth_override:
                entry["error_reason"] = "provider authentication override present at dispatch"
            atomic_json(self.journal, self.entries)
            reason = entry.get("error_reason", type(exc).__name__)
            failure = RecordingError(f"control runner stopped: {reason}")
            failure.stdout, failure.stderr, failure.returncode = entry["stdout"], entry["stderr"], entry["returncode"]
            raise failure from exc
        try:
            _, _, _, error = llm._provider_output(command[0], stdout)
        except (ValueError, TypeError):
            error = None  # normal parser repair remains recorded by llm
        if process.returncode or error:
            failure = RecordingError("provider error: control stopped; inspect private runner journal")
            failure.stdout, failure.stderr, failure.returncode = stdout, stderr, process.returncode
            raise failure
        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


class ReplayRunner:
    def __init__(self, journal, old_root: Path, new_root: Path):
        self.entries, self.old_root, self.new_root = journal, old_root, new_root
        self.position = 0

    def __call__(self, command, prompt):
        if self.position >= len(self.entries):
            raise RecordingError("unexpected extra replay invocation")
        entry = self.entries[self.position]
        recorded = entry["command"]
        if command[0] != recorded[0] or prompt.replace(str(self.new_root), str(self.old_root)) != recorded[-1]:
            raise RecordingError(f"replay request mismatch at invocation {self.position + 1}")
        # Compare provider/model/effort arguments before process-local flags.
        if recorded[:len(command)-1] != command[:-1]:
            raise RecordingError("replay configuration mismatch")
        if entry["status"] != "finished":
            raise RecordingError("unsupported interrupted runner record")
        self.position += 1
        return subprocess.CompletedProcess(command, entry["returncode"], entry["stdout"], entry["stderr"])

    def finish(self):
        if self.position != len(self.entries):
            raise RecordingError("unconsumed recorded invocations")


def prepare(root: Path, poc: Path):
    sys.path.insert(0, str(REPO))
    from tests.qv3_support import verify_reference
    from scripts.check_qv3_acceptance import listing
    verify_reference(str(poc))
    if (root / "sources.csv").exists():
        raise ValueError("control already prepared")
    source_csv = poc / "client-runs/runs-23102026-16rows/md-sources-15.csv"
    with source_csv.open(encoding="utf-8-sig", newline="") as stream:
        all_rows = list(csv.DictReader(stream))
    selected = []
    hashes = {}
    for title in TITLES:
        matching = [r for r in all_rows if r["Title"] == title]
        if len(matching) != 1:
            raise ValueError(f"expected one approved source: {title}")
        row = dict(matching[0])
        for field in ("local_file", "pdf_file"):
            path = (poc / row[field]).resolve(strict=True)
            if not path.is_relative_to(poc / "client-inputs"):
                raise ValueError("source outside approved original-input root")
            row[field] = str(path)
            hashes[str(path)] = digest(path)
        selected.append(row)
    with (root / "sources.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=selected[0].keys())
        writer.writeheader(); writer.writerows(selected)
    sources = ingest.load_sources(root / "sources.csv")
    if any(s.source_type != "md" or not s.pdf_path for s in sources):
        raise ValueError("control requires four local Markdown/PDF pairs")
    atomic_json(root / "input-hashes.json", hashes)
    atomic_json(root / "poc-before.json", listing(poc))
    print("prepared: 4 pairs; D1 verified 199 artifacts and 32 originals")


def verify_inputs(root):
    approved = read_json(root / "billing-preflight.json")
    if approved.get("sources_csv_sha256") != digest(root / "sources.csv"):
        raise RecordingError("approved source list changed after preflight")
    hashes = read_json(root / "input-hashes.json")
    sources = ingest.load_sources(root / "sources.csv")
    if tuple(s.source for s in sources) != TITLES or any(s.source_type != "md" or s.pdf_path is None for s in sources):
        raise RecordingError("source list differs from approved four document pairs")
    selected = {str(path.resolve()) for s in sources for path in (s.local_path, s.pdf_path)}
    if selected != set(hashes):
        raise RecordingError("source list paths differ from the approved input manifest")
    for name, expected in hashes.items():
        if digest(name) != expected:
            raise RecordingError("approved source changed")


def pipeline(root: Path, sources_csv: Path, runner):
    with patch.object(llm, "CODEX_MODELS", (*llm.CODEX_MODELS, RECORDED_EXTRACTION_MODEL)):
        return _pipeline(root, sources_csv, runner)


def _pipeline(root: Path, sources_csv: Path, runner):
    from marketsrecon.run import run_pipeline
    context = RecordingContext("control", root / "model-records", "run")
    _, _, run_dir = run_pipeline(sources=ingest.load_sources(sources_csv), run_id="control",
        engine="codex", model=RECORDED_EXTRACTION_MODEL, effort="high",
        checker_engine="claude", checker_model="claude-opus-5-5", checker_effort="high", checker_context=False,
        arbiter_engine="claude", arbiter_model="claude-haiku-5-5", arbiter_effort="high",
        quote_visual_engine="codex", quote_visual_model="gpt-6-luna", quote_visual_effort="high",
        evidence_engine="claude", evidence_model="claude-opus-5-5", evidence_effort="medium", runner=runner,
        context=context, out_root=root)
    result = reconcile.run_reconcile([run_dir / "output.csv"], near_leaf=True,
        engine="claude", model="claude-opus-5-5", effort="medium",
        runner=runner, context=context.for_stage("reconcile"))
    reconciled = root / "reconciled"
    reconcile.write_outputs(result, reconciled, [run_dir / "output.csv"])
    if result.results_tracker is None:
        _, source_failures = csvio.read_csv(run_dir / "failures-client.csv", spreadsheet_escaped=True)
        folded = export.merge_failure_rows(source_failures, [failure.client_row() for failure in result.failures])
        csvio.write_csv(reconciled / "all-failures.csv", CLIENT_FAILURE_COLUMNS, folded, spreadsheet_safe=False)
    export.export(reconciled / "output.csv", root / "deliverables",
                  failures_csv=reconciled / "all-failures.csv",
                  nearleaf_audit=reconciled / "reconcile-nearleaf-audit.csv")
    # A real reconciliation audit is supplied as the compatibility input. It
    # carries no legacy agent_verdict, so conflicts remain unresolved. Assert
    # consumers cannot collapse any remaining duplicate key before calling.
    outputs = [reconciled / "output.csv"]
    rows = summarize.load_rows(outputs)
    keys = [(r.firm_key, r.leaf) for r in rows]
    if len(set(keys)) != len(keys):
        raise RecordingError("summary boundary unsupported: reconciled duplicate keys remain")
    digests = summarize.run_digests(run_dir, root / "digests", engine="claude", model="claude-sonnet-5-5",
        effort="medium", runner=runner, context=context.for_stage("digest"))
    expected_sources = ingest.load_sources(sources_csv)
    if len(digests) != len(expected_sources):
        raise RecordingError("missing source digests")
    pages = summarize.run_firmpages(root / "digests", outputs, root / "firm-pages",
        crosscheck_path=reconciled / "reconcile-audit.csv", runner=runner,
        engine="claude", model="claude-sonnet-5-5", effort="high",
        context=context.for_stage("firm_page",
            input_files=tuple(outputs + digests + [reconciled / "reconcile-audit.csv"]),
            upstream_lineage=tuple(str(p) for p in outputs + digests + [reconciled / "reconcile-audit.csv"])))
    if len(pages) != len({s.firm for s in expected_sources}):
        raise RecordingError("missing firm pages")
    summarize.bind_pages(root / "firm-pages", root / "deliverables/firm-summaries.docx")


def verify_records(root, *, allow_incomplete=False):
    directory = root / "model-records"
    index = read_json(directory / "index.json")
    entries = read_json(root / "runner-journal.json")
    records = [read_json(directory / row["file"]) for row in index["attempts"]]
    if len(records) != len(entries) or index["record_count"] != len(entries):
        raise RecordingError("runner/index accounting mismatch")
    if {p.name for p in directory.glob('attempt-*.json')} != {r['file'] for r in index['attempts']}:
        raise RecordingError("unindexed or missing attempt file")
    parser_successes = parser_failures = 0
    terminal_failures = []
    for record, entry in zip(records, entries):
        if (record["command"] != entry["command"] or record["raw_stdout"] != entry["stdout"]
                or record['raw_stderr'] != entry['stderr'] or record['exit_code'] != entry['returncode']):
            raise RecordingError("runner/attempt attribution mismatch")
        module_name, name = record["parser"].rsplit(".", 1)
        if module_name not in {"marketsrecon.llm", "marketsrecon.run", "marketsrecon.reconcile",
                               "marketsrecon.summarize", "marketsrecon.sharedevidence"}:
            raise RecordingError("unsupported parser")
        parser = getattr(importlib.import_module(module_name), name)
        if record["status"] == "success":
            if jsonable(parser(record["response_text"])) != record["parsed_payload"]:
                raise RecordingError("parser replay mismatch")
            parser_successes += 1
        elif record["status"] == "parse_error":
            try:
                parser(record["response_text"])
            except Exception:
                parser_failures += 1
            else:
                raise RecordingError("expected recorded parser failure")
        else:
            terminal_failures.append({'stage':record['stage'],'status':record['status'],'attempt':record['attempt']})
    report = {'attempts':len(records),'successful_parser_replays':parser_successes,
              'expected_parse_failures':parser_failures,'terminal_failures':terminal_failures,
              'actual_runner_invocations':sum(e.get('execution_kind','live')=='live' and e.get('pid') is not None for e in entries),
              'reused_response_count':sum(e.get('execution_kind')=='replayed' for e in entries)}
    if terminal_failures and not allow_incomplete:
        raise RecordingError(f"incomplete baseline: {terminal_failures}")
    print(json.dumps(report,indent=2))
    return report


def check_destination(root, poc):
    allowed = REPO.parent / "private-controls/task04"
    if root == allowed or not root.is_relative_to(allowed.resolve()) or root.is_relative_to(poc):
        raise ValueError("destination must be a private Task 04 child directory")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "run", "replay", "verify", "audit"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--poc-root", type=Path, required=True)
    args = parser.parse_args()
    root, poc = args.root.resolve(strict=True), args.poc_root.resolve(strict=True)
    check_destination(root, poc)
    if args.mode == "prepare":
        prepare(root, poc); return
    verify_inputs(root)
    if args.mode == "audit":
        report=verify_records(root / 'live',allow_incomplete=True)
        atomic_json(root/'partial-record-audit.json',report)
        return
    if args.mode == "verify":
        verify_records(root / "live"); return
    if args.mode == "run":
        approval = read_json(root / "billing-preflight.json")
        if approval.get("subscription_only_verified") is not True:
            raise RecordingError("subscription billing preflight required")
        live = root / "live"
        live.mkdir(exist_ok=False)
        runner = BoundedRunner(live)
        with patch.object(llm, "_default_runner", forbidden_runner):
            pipeline(live, root / "sources.csv", runner)
        verify_records(live)
    else:
        replay = root / "replay"
        replay.mkdir(exist_ok=False)
        runner = ReplayRunner(read_json(root / "live/runner-journal.json"), root / "live", replay)
        with patch.object(llm, "_default_runner", forbidden_runner):
            pipeline(replay, root / "sources.csv", runner)
        runner.finish()
        print("downstream replay completed; result comparison required")


if __name__ == "__main__":
    main()
