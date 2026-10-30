"""Task 06 corrected control: saved source responses, then reuse-or-run downstream.

Source-stage responses are reused only with exact requests, configuration and
regenerated input hashes (the Task 05 rule). A downstream request reuses a saved
response only when its full prompt and configuration are byte-identical and
every recorded input file the prompt names (each file the model is told to
open) is unchanged; any other request is a bounded live launch. The original
control and continuation are read in place and never written.

This is a single-use control tool, not production checkpoint/resume machinery.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketsrecon import llm, sharedevidence
from marketsrecon.recording import RecordingError, atomic_json, content_hash
from scripts.check_recorded_control import normalized, verify_record_integrity
from scripts.continue_recorded_control import PrefixReplay
from scripts.recorded_control import (BoundedRunner, check_destination, digest, forbidden_runner,
                                      pipeline, read_json, verify_inputs, verify_records)
from scripts.replay_recorded_control import SharedEvidenceReplay

LIMIT = 15
DOWNSTREAM_STAGES = frozenset({"reconcile_scope", "reconcile_nearleaf", "digest", "firm_page"})
# Recorded fields that must agree between a reused response and its original.
REUSED_FIELDS = ("stage", "source_id", "engine", "model", "effort", "configuration",
                 "parsed_payload", "response_text", "prompt_file_hash")
SOURCE_BASIS = "source request, configuration and regenerated input hashes identical"
DOWNSTREAM_BASIS = "downstream request and configuration identical; prompt-named inputs unchanged"
HISTORICAL_USAGE = "historical response; no new provider invocation"


class LiveBoundary(BaseException):
    """Plan-only stop before the first live launch (outside repair handlers)."""


def load_prior(prior: Path):
    """The completed continuation's journal, records and links, verified in place."""
    verify_inputs(prior)
    return read_prior(prior / "live")


def read_prior(live: Path):
    """Verified prior journal, records, record links and the source/downstream boundary."""
    verify_records(live)
    verify_record_integrity(live)
    index = read_json(live / "model-records/index.json")["attempts"]
    journal = read_json(live / "runner-journal.json")
    records = [read_json(live / "model-records" / entry["file"]) for entry in index]
    links = [{"path": str(live / "model-records" / entry["file"]),
              "sha256": digest(live / "model-records" / entry["file"])} for entry in index]
    boundary = next(i for i, record in enumerate(records) if record["stage"] == "reconcile_scope")
    if any(record["stage"] in DOWNSTREAM_STAGES for record in records[:boundary]) or any(
            record["stage"] not in DOWNSTREAM_STAGES for record in records[boundary:]):
        raise RecordingError("prior stages do not split at the reconciliation boundary")
    return journal, records, links, boundary


def relocate(name: str, old_root: Path, new_root: Path) -> Path:
    path = Path(name)
    return new_root / path.relative_to(old_root) if path.is_relative_to(old_root) else path


def named_input_check(record, old_root: Path, new_root: Path):
    """(unchanged prompt-named inputs, changed inputs the prompt does not name),
    or a RecordingError when a prompt-named input changed."""
    named, unnamed_changed = [], []
    for name, expected in record["input_file_hashes"].items():
        current = relocate(name, old_root, new_root)
        same = current.exists() and digest(current) == expected
        if name in record["full_prompt"]:
            if not same:
                raise RecordingError("prompt-named model input changed")
            named.append(name)
        elif not same:
            unnamed_changed.append(name)
    return named, unnamed_changed


class CorrectionRunner:
    """Strict source prefix, exact downstream reuse, then bounded live launches."""

    def __init__(self, root: Path, prior_live: Path, journal, records, links, boundary,
                 *, launch=subprocess.Popen, limit=LIMIT, plan_only=False, approved_plan=None):
        self.root, self.prior_live = root, prior_live
        self.source = PrefixReplay(journal[:boundary], prior_live, root, links[:boundary])
        self.downstream = [(entry, record, link, False) for entry, record, link
                           in zip(journal[boundary:], records[boundary:], links[boundary:])]
        self.plan_only = plan_only
        self.approved_plan = approved_plan
        self.live = None if plan_only else BoundedRunner(
            root, launch=launch, limit=limit, journal_name="new-runner-journal.json")
        self.journal = root / "runner-journal.json"
        if self.journal.exists():
            raise RecordingError("correction already started; automatic rerun is forbidden")
        self.logical = []
        atomic_json(self.journal, self.logical)
        self.first_live = None

    # The shared-evidence adapter reads the source prefix directly.
    @property
    def entries(self):
        return self.source.entries

    @property
    def position(self):
        return self.source.position

    def _log(self, entry):
        entry["sequence"] = len(self.logical) + 1
        self.logical.append(entry)
        atomic_json(self.journal, self.logical)

    def _reuse(self, command, prompt):
        relocated = prompt.replace(str(self.root), str(self.prior_live))
        for i, (entry, record, link, used) in enumerate(self.downstream):
            recorded = entry["command"]
            if used or recorded[-1] != relocated or recorded[:len(command) - 1] != command[:-1]:
                continue
            if entry["status"] != "finished" or entry["returncode"] != 0:
                raise RecordingError("matching downstream record did not finish cleanly")
            if digest(link["path"]) != link["sha256"]:
                raise RecordingError("original downstream record changed")
            try:
                named, unnamed = named_input_check(record, self.prior_live, self.root)
            except RecordingError:
                return None  # the model would open changed content: a new live request
            self.downstream[i] = (entry, record, link, True)
            return entry, link, named, unnamed
        return None

    def __call__(self, command, prompt):
        return self.run_recorded(command, prompt, {})

    def run_recorded(self, command, prompt, input_file_hashes):
        count = len(self.logical)
        try:
            return self._run_recorded(command, prompt, input_file_hashes)
        except Exception as exc:
            # llm.call_parsed records every Exception as an attempt. Match it
            # even when a guard blocks before a live runner entry is reserved.
            # LiveBoundary is a BaseException and intentionally has no attempt.
            if len(self.logical) == count:
                self._log({"execution_kind": "blocked", "command": list(command), "status": "blocked",
                           "stdout": llm._text(getattr(exc, "stdout", None) or getattr(exc, "output", None)),
                           "stderr": llm._text(getattr(exc, "stderr", None)),
                           "returncode": getattr(exc, "returncode", None), "error": type(exc).__name__})
            raise

    def _run_recorded(self, command, prompt, input_file_hashes):
        if self.source.position < len(self.source.entries):
            link = self.source.links[self.source.position]
            result = self.source(command, prompt)
            self._log({"execution_kind": "replayed", "reuse_basis": SOURCE_BASIS, "replayed_from": link,
                       "command": list(command), "status": "finished", "stdout": result.stdout,
                       "stderr": result.stderr, "returncode": result.returncode,
                       "usage_accounting": HISTORICAL_USAGE})
            return result
        match = self._reuse(command, prompt)
        if match is not None:
            if self.approved_plan is not None and self.first_live is None and len(self.logical) >= self.approved_plan["reused_before_first_live"]:
                raise RecordingError("correction plan reuse boundary changed")
            entry, link, named, unnamed = match
            self._log({"execution_kind": "replayed", "reuse_basis": DOWNSTREAM_BASIS, "replayed_from": link,
                       "prompt_named_inputs": named, "changed_unnamed_inputs": unnamed,
                       "command": list(command), "status": "finished", "stdout": entry["stdout"],
                       "stderr": entry["stderr"], "returncode": entry["returncode"],
                       "usage_accounting": HISTORICAL_USAGE})
            return subprocess.CompletedProcess(command, entry["returncode"], entry["stdout"], entry["stderr"])
        named_inputs = {}
        for name, captured_hash in input_file_hashes.items():
            if name in prompt:
                try:
                    current_hash = digest(name)
                except OSError as exc:
                    raise RecordingError("prompt-named input unavailable at dispatch") from exc
                if current_hash != captured_hash:
                    raise RecordingError("prompt-named input changed after recording capture")
                path = Path(name)
                normalized = str(Path("<CONTROL>") / path.relative_to(self.root)) if path.is_relative_to(self.root) else name
                named_inputs[normalized] = current_hash
        first_live = {"invocation": len(self.logical) + 1,
                      "request_sha256": content_hash(prompt.replace(str(self.root), "<CONTROL>")),
                      "command": [part.replace(str(self.root), "<CONTROL>") for part in command[:-1]],
                      "named_input_hashes": named_inputs}
        if self.plan_only:
            self.first_live = first_live
            raise LiveBoundary()
        if self.approved_plan is not None and self.first_live is None:
            if (len(self.logical) != self.approved_plan["reused_before_first_live"] or
                    first_live != self.approved_plan["first_live"]):
                raise RecordingError("correction plan first live request or reuse boundary changed")
            self.first_live = first_live
        count = len(self.live.entries)
        try:
            return self.live(command, prompt)
        finally:
            if len(self.live.entries) > count:
                entry = dict(self.live.entries[-1])
                entry["new_launch_sequence"] = entry["sequence"]
            else:
                entry = {"execution_kind": "blocked", "command": list(command), "stdout": "",
                         "stderr": "", "returncode": None, "status": "blocked"}
            self._log(entry)


def _attempt_records(live: Path):
    index = read_json(live / "model-records/index.json")["attempts"]
    return [read_json(live / "model-records" / entry["file"]) for entry in index]


def request_validity(live: Path, prior_live: Path):
    """One entry per logical invocation: how its response was obtained and why
    that is valid, rechecked from the records rather than the journal's labels."""
    journal = read_json(live / "runner-journal.json")
    records = _attempt_records(live)
    if len(journal) != len(records):
        raise RecordingError("correction journal/index count mismatch")
    report = []
    for entry, record in zip(journal, records):
        item = {"invocation": entry["sequence"], "stage": record["stage"], "source_id": record["source_id"],
                "attempt": record["attempt"], "status": record["status"],
                "execution_kind": entry["execution_kind"],
                "request_sha256": content_hash(record["full_prompt"].replace(str(live), "<CONTROL>"))}
        if entry["execution_kind"] == "replayed":
            original = read_json(entry["replayed_from"]["path"])
            item.update(basis=entry["reuse_basis"], replayed_from=entry["replayed_from"],
                        original_request_sha256=content_hash(original["full_prompt"].replace(str(prior_live), "<CONTROL>")))
            if item["request_sha256"] != item["original_request_sha256"]:
                raise RecordingError("reused response request differs from its original")
            if entry["reuse_basis"] == DOWNSTREAM_BASIS:
                # Recomputed now, not copied from the journal.
                named, unnamed = named_input_check(original, prior_live, live)
                item.update(prompt_named_inputs=named, changed_unnamed_inputs=unnamed)
        elif entry["execution_kind"] == "live":
            if record["stage"] not in DOWNSTREAM_STAGES:
                raise RecordingError("live launch outside the downstream stages")
            item["basis"] = "changed or new request: authorized live launch"
        else:
            raise RecordingError("incomplete correction: blocked invocation")
        report.append(item)
    return report


def verify_correction(root: Path):
    """Reconcile reused responses and new launches against the prior records:
    each reuse sits on its own side of the source/downstream boundary, the
    source prefix is replayed in order, and streams, prompts, configuration and
    parsed results equal the originals."""
    manifest = read_json(root / "correction.json")
    prior = Path(manifest["prior_root"])
    prior_journal, prior_records, prior_links, boundary = read_prior(prior / "live")
    prior_live, live = prior / "live", root / "live"
    if manifest["source_responses"] != boundary or manifest["prior_links"] != prior_links:
        raise RecordingError("correction manifest differs from the prior control")
    combined = read_json(live / "runner-journal.json")
    fresh = read_json(live / "new-runner-journal.json")
    records = _attempt_records(live)
    if len(combined) != len(records) or [e["sequence"] for e in combined] != list(range(1, len(combined) + 1)):
        raise RecordingError("correction logical sequence mismatch")
    position_of = {link["path"]: i for i, link in enumerate(prior_links)}
    used = set()
    source = downstream = 0
    for n, (entry, record) in enumerate(zip(combined, records)):
        if entry["execution_kind"] != "replayed":
            continue
        link = entry["replayed_from"]
        if link["path"] not in position_of or prior_links[position_of[link["path"]]] != link:
            raise RecordingError("correction reuse link mismatch")
        position = position_of[link["path"]]
        original, recorded = prior_journal[position], prior_records[position]
        if position in used or entry.get("pid") is not None or entry["usage_accounting"] != HISTORICAL_USAGE:
            raise RecordingError("correction reuse attribution mismatch")
        used.add(position)
        expected_basis = SOURCE_BASIS if position < boundary else DOWNSTREAM_BASIS
        if entry["reuse_basis"] != expected_basis or (position < boundary and n != position):
            raise RecordingError("correction reuse crosses the source/downstream boundary")
        if any(entry[f] != original[f] for f in ("stdout", "stderr", "returncode")):
            raise RecordingError("correction reused response mismatch")
        command = entry["command"]
        if (command[-1].replace(str(live), str(prior_live)) != original["command"][-1]
                or original["command"][:len(command) - 1] != command[:-1]):
            raise RecordingError("correction reused request mismatch")
        if any(normalized(record[f], live) != normalized(recorded[f], prior_live) for f in REUSED_FIELDS):
            raise RecordingError("correction reused record differs from its original")
        if position < boundary:
            source += 1
        else:
            downstream += 1
    if source != boundary:
        raise RecordingError("correction source prefix accounting mismatch")
    requests = request_validity(live, prior_live)
    dispatched = [e for e in combined if e["execution_kind"] == "live"]
    if len(dispatched) != len(fresh):
        raise RecordingError("correction new launch count mismatch")
    for position, (logical, actual) in enumerate(zip(dispatched, fresh), 1):
        expected = dict(actual, new_launch_sequence=actual["sequence"], sequence=logical["sequence"])
        if logical != expected or actual["sequence"] != position:
            raise RecordingError("correction new launch journal mismatch")
    actual = sum(e.get("pid") is not None for e in fresh)
    if actual > manifest["launch_limit"] or manifest["launch_limit"] != LIMIT:
        raise RecordingError("correction invocation cap exceeded")
    live_records = [r for r, e in zip(records, combined) if e["execution_kind"] == "live"]
    return {"source_responses_reused": source, "downstream_responses_reused": downstream,
            "new_actual_launches": actual, "launch_limit": LIMIT, "requests_checked": len(requests),
            "new_usage_records": sum(r["usage"] is not None for r in live_records),
            "unknown_new_usage_records": sum(r["usage"] is None for r in live_records),
            "actual_expenditure": None}


def run(root: Path, prior: Path, *, plan_only: bool):
    journal, records, links, boundary = load_prior(prior)
    if digest(root / "sources.csv") != digest(prior / "sources.csv"):
        raise RecordingError("correction source list differs from the prior control")
    if plan_only:
        target = Path(tempfile.mkdtemp(prefix="plan-", dir=root))
    else:
        preflight = read_json(root / "billing-preflight.json")
        plan = read_json(root / "correction-plan.json")
        if preflight.get("subscription_only_verified") is not True:
            raise RecordingError("subscription billing preflight required")
        if plan["prior_links"] != links or plan["source_responses"] != boundary:
            raise RecordingError("plan-only validation must precede the live correction")
        first = plan.get("first_live")
        reused = plan.get("reused_before_first_live")
        if (type(reused) is not int or reused < boundary or not isinstance(first, dict) or
                first.get("invocation") != reused + 1 or
                not isinstance(first.get("request_sha256"), str) or
                not isinstance(first.get("command"), list) or
                not isinstance(first.get("named_input_hashes"), dict)):
            raise RecordingError("correction plan lacks a valid first live dispatch boundary")
        target = root / "live"
        target.mkdir(exist_ok=False)
        atomic_json(root / "correction.json", {"prior_root": str(prior), "source_responses": boundary,
                                               "launch_limit": LIMIT, "prior_links": links})
    runner = CorrectionRunner(target, prior / "live", journal, records, links, boundary, plan_only=plan_only,
                              approved_plan=None if plan_only else plan)
    adapter = SharedEvidenceReplay(runner, target / "shared-evidence-id-map.json")
    try:
        with patch.object(llm, "_default_runner", forbidden_runner), \
                patch.object(sharedevidence, "judge_groups", adapter):
            pipeline(target, root / "sources.csv", runner)
    except LiveBoundary:
        runner.source.finish()
        summary = {"source_responses": boundary, "prior_links": links, "validation_directory": str(target),
                   "reused_before_first_live": len(runner.logical), "first_live": runner.first_live}
        atomic_json(root / "correction-plan.json", summary)
        print(json.dumps({k: v for k, v in summary.items() if k != "prior_links"}, indent=2))
        return
    runner.source.finish()
    if plan_only:
        raise RecordingError("plan reached no live request; nothing to authorize")
    if runner.first_live is None:
        raise RecordingError("correction plan first live request was never reached")
    verify_records(target)
    report = {"accounting": verify_correction(root),
              "requests": request_validity(target, prior / "live"),
              "shared_evidence_id_mappings": len(adapter.audit)}
    atomic_json(root / "request-validity.json", report)
    print(json.dumps(report["accounting"], indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--prior-root", required=True, type=Path)
    parser.add_argument("--poc-root", required=True, type=Path)
    parser.add_argument("--plan-only", action="store_true",
                        help="replay and reuse up to the first live request, then stop without launching")
    args = parser.parse_args()
    root, prior, poc = (path.resolve(strict=True) for path in (args.root, args.prior_root, args.poc_root))
    check_destination(root, poc)
    check_destination(prior, poc)
    if root == prior:
        raise RecordingError("correction must preserve the prior control")
    verify_inputs(root)
    run(root, prior, plan_only=args.plan_only)


if __name__ == "__main__":
    main()
