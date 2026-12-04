"""Rebuild Task 31 sources whose qualifier-page checks failed, from saved model records only.

The replay mirrors ``run_task31_batch.process_source`` with every model call
served from the source's saved attempts. Nothing is launched. ``--check-dir``
writes outside the private root, ``--apply`` adds new source attempt folders
and rebinds the nine shard indexes to the current plan, and ``--verify``
recomputes the applied state from disk.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
from functools import partial
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import run_task31_batch as batch
from marketsrecon.recording import RecordingContext, jsonable
from marketsrecon.schemas import SchemaError
from marketsrecon.source_records import parse_source_records


canary, mixed, prior, llm, run = batch.canary, batch.mixed, batch.prior, batch.llm, batch.run
require, digest = batch.require, batch.digest
ROOT = batch.ROOT
LAYOUT = batch.LAYOUT
OLD_PLAN_SHA = "21de5ae66366ee7ae4808fca98b5b4313df3210b695395a02ae88a9785b7c854"
SAVED_INDEX = f"output.plan-{OLD_PLAN_SHA[:12]}.json"
RECORD = ROOT / "qualifier-replay" / "rebind.json"
EXPECTED_AFFECTED = 16
COMPARED = ("output.csv", "source_records.json", "failures.csv", "pagecheck-audit.csv")
# Live Dispatcher.call_parsed turned these recorded runner failures into RuntimeError(str(error)).
FORWARDED_RUNNER_ERRORS = {"ProviderFailure", "LaunchBudget"}
# The exceptions llm.call_parsed records as parse_error (and may repair).
PARSE_ERRORS = (json.JSONDecodeError, SchemaError, TypeError, ValueError)
# The rebuilt outputs keep the true current provenance. A changed implementation
# hash is the parser fix itself; it is reported with the other provenance fields.
PROVENANCE_FIELDS = {"processing[*].code_commit", "processing[*].implementation_sha256",
                     "processing[*].processing_id"}
REGRESSIONS = {("visual_verified", "not_independently_checked"), ("not_verified", "not_independently_checked"),
               ("visual_verified", "not_verified")}
# validated_qualifiers is canonical; rows and failures carry copies of the same units.
QUALIFIER_FIELDS = {f"{prefix}.{name}" for prefix in ("validated_qualifiers[*]", "rows[*].qualifiers[*]",
                                                      "failures[*].qualifiers[*]")
                    for name in ("verification_status", "physical_page")}
MISSING = "<missing>"


class ReplayDivergence(prior.RecordingError):
    """The pipeline asked for something the saved records do not answer."""


def qualifier_page(stage, chunk_id):
    return stage == "visual_verifier" and str(chunk_id).startswith("qualifiers:p")


def read_attempts(records):
    """Saved attempts in index order, checked against their record files."""
    index = json.loads((records / "index.json").read_text(encoding="utf-8"))
    rows = index["attempts"]
    on_disk = {path.name for path in records.glob("attempt-*.json")}
    require(index["record_count"] == len(rows) and {row["file"] for row in rows} == on_disk
            and len(on_disk) == len(rows), f"{records}: record index does not match its attempt files")
    attempts = []
    for row in rows:
        saved = json.loads((records / row["file"]).read_text(encoding="utf-8"))
        require(all(saved[key] == row[key] for key in ("call_id", "attempt", "stage", "chunk_id", "status", "source_id")),
                f"{records / row['file']}: record differs from its index row")
        attempts.append((records / row["file"], saved))
    return attempts


def logical_calls(attempts):
    """Group contiguous attempts of one logical request (attempt 1, then repairs)."""
    calls = []
    for path, saved in attempts:
        if calls and calls[-1][-1][1]["call_id"] == saved["call_id"]:
            calls[-1].append((path, saved))
        else:
            calls.append([(path, saved)])
    seen = Counter(call[0][1]["call_id"] for call in calls)
    for call in calls:
        name = call[0][0].name
        require(seen[call[0][1]["call_id"]] == 1, f"{name}: attempts of one request are not contiguous")
        require([saved["attempt"] for _, saved in call] == list(range(1, len(call) + 1)),
                f"{name}: attempts of one request are not numbered 1..n")
    return calls


def page_number(chunk_id):
    return int(str(chunk_id).removeprefix("qualifiers:p"))


def request_quotes(inputs):
    return [row["quote"] for row in inputs["quotes"]]


def saved_judgments(saved):
    """What a saved qualifier-page response said, for the report only; never applied."""
    if saved["status"] == "runner_error":
        return {"status": "runner_error", "message": (saved["exception"] or {}).get("message")}
    quotes = request_quotes(saved["inputs"])
    try:
        payload = llm.parse_single_json_object(saved["response_text"])
        return {"status": saved["status"], "judgments": {
            quotes[row["quote_id"]]: row["judgment"] for row in payload["judgments"]}}
    except (KeyError, IndexError, TypeError, ValueError) as error:
        return {"status": saved["status"], "unparsed": str(error)}


class SavedCalls:
    """Serve one source's saved attempts to the pipeline.

    Qualifier-page reads are optional and each page is read at most once, so
    they are served by physical page. Every other request is strictly sequential.
    """

    def __init__(self, records, label):
        self.records, self.label = Path(records), label
        calls = logical_calls(read_attempts(self.records))
        self.pages = {}
        self.calls = []
        for call in calls:
            path, saved = call[0]
            if not qualifier_page(saved["stage"], saved["chunk_id"]):
                self.calls.append(call)
                continue
            page = page_number(saved["chunk_id"])
            require(len(call) == 1 and page not in self.pages and saved["inputs"]["physical_page"] == page,
                    f"{label}: {path.name}: qualifier page {page} was not read exactly once")
            self.pages[page] = call
        self.saved_sequence = [{"page": page, "file": call[0][0].name} for page, call in self.pages.items()]
        self.position = 0
        self.requested = []
        self.recovered = {}
        self.served = {}
        self.fail_closed = []
        self.errors = []
        self.remapped_rows = 0

    def diverge(self, message):
        message = f"{self.label}: {message}"
        self.errors.append(message)
        raise ReplayDivergence(message)

    def check(self, condition, message):
        if not condition:
            self.diverge(message)

    def page_call(self, context, inputs):
        """The saved read of the requested page, or a fail-closed refusal.

        Returns the saved call and whether the request asks for a subset of
        the saved quotes; the prompt judges each quote independently.
        """
        page = page_number(context.chunk_id)
        self.check(inputs["physical_page"] == page, f"qualifier request for {context.chunk_id} names another page")
        self.check(all(row["page"] != page for row in self.requested), f"qualifier page {page} requested twice")
        call = self.pages.get(page)
        quotes = request_quotes(inputs)
        current = jsonable(inputs)
        saved_inputs = None if call is None else call[0][1]["inputs"]
        subset = (saved_inputs is not None and saved_inputs != current and set(saved_inputs) == set(current)
                  and all(saved_inputs[key] == current[key] for key in current if key != "quotes")
                  and len(set(quotes)) == len(quotes) and set(quotes) <= set(request_quotes(saved_inputs)))
        if subset:
            self.requested.append({"page": page, "outcome": None, "file": call[0][0].name,
                                   "requested_quotes": quotes, "saved_quotes": request_quotes(saved_inputs)})
            return call, True
        if call is None or saved_inputs != current:
            saved = None if call is None else call[0][1]
            said = None if saved is None else saved_judgments(saved)
            case = {"page": page, "reason": "no saved attempt for this page" if saved is None else "request differs",
                    "requested_quotes": quotes, "saved_file": None if saved is None else call[0][0].name,
                    "saved_quotes": None if saved is None else request_quotes(saved["inputs"]),
                    "saved_judgments_for_requested": None if said is None else {
                        **{key: value for key, value in said.items() if key != "judgments"},
                        "judgments": {quote: said.get("judgments", {}).get(quote) for quote in quotes}}}
            self.fail_closed.append(case)
            self.requested.append({"page": page, "outcome": "fail_closed", "file": case["saved_file"]})
            # The pipeline treats this as a failed optional check, as for any request error.
            raise RuntimeError("no saved response for this request")
        self.requested.append({"page": page, "outcome": None, "file": call[0][0].name})
        return call, False

    def saved_request_parser(self, context, engine, model, effort, saved_inputs, parser):
        """The current pipeline's page parser, built for the saved request's quotes."""
        captured = {}

        def capture(prompt, inputs, *, parser, **_options):
            captured.update(inputs=jsonable(inputs), parser=parser)
            return llm.ParsedCallResult({}, "", engine, 1, ())

        verify = run._make_qualifier_page_verifier(context.source_id, engine=engine, model=model, effort=effort,
                                                    runner=forbidden_runner, context=context, stats={})
        with patch.object(run, "call_parsed", capture):
            verify(Path(saved_inputs["native_source_path"]), saved_inputs["physical_page"],
                   tuple(request_quotes(saved_inputs)))
        self.check(captured.get("inputs") == saved_inputs
                   and f"{captured['parser'].__module__}.{captured['parser'].__qualname__}"
                   == f"{parser.__module__}.{parser.__qualname__}",
                   f"qualifier page {saved_inputs['physical_page']}: saved request cannot be rebuilt")
        return captured["parser"]

    def skipped(self):
        used = {row["file"] for row in self.requested if row["outcome"] != "fail_closed"}
        return [{"page": page, "file": call[0][0].name, "saved": saved_judgments(call[0][1])}
                for page, call in self.pages.items() if call[0][0].name not in used]

    def qualifier_report(self):
        return {"saved_sequence": self.saved_sequence, "replayed_sequence": self.requested,
                "served_judgments": self.served, "fail_closed": self.fail_closed, "skipped": self.skipped(),
                "subset_requests": [row for row in self.requested if "requested_quotes" in row]}

    def live_inputs(self, stage, inputs, saved_inputs, name):
        """Inputs as the live process sent them, and its row ids mapped to this process.

        Shared-evidence row ids are ``id(entry)`` values, so they differ in every
        process. They are matched by position; everything else must be equal.
        """
        current = jsonable(inputs)
        if stage != "shared_evidence":
            return current, None
        mapping = {}
        try:
            pairs = [(now, then) for group, saved in zip(current["groups"], saved_inputs["groups"], strict=True)
                     for now, then in zip(group["candidates"], saved["candidates"], strict=True)]
        except (KeyError, TypeError, ValueError):
            self.diverge(f"{name}: shared-evidence groups changed shape")
        for now, then in pairs:
            self.check(mapping.setdefault(then["row_id"], now["row_id"]) == now["row_id"],
                       f"{name}: shared-evidence row ids are not one-to-one")
            now["row_id"] = then["row_id"]
        self.check(len(set(mapping.values())) == len(mapping), f"{name}: shared-evidence row ids are not one-to-one")
        return current, mapping

    def current_ids(self, payload, mapping, name):
        self.check(all(row_id in mapping for verdict in payload.values() for row_id in verdict.keep),
                   f"{name}: shared-evidence verdict names a row outside its request")
        return {group: replace(verdict, keep=tuple(mapping[row_id] for row_id in verdict.keep))
                for group, verdict in payload.items()}

    def __call__(self, prompt, inputs, *, parser, context, engine, model, effort, **options):
        page_request = qualifier_page(context.stage, context.chunk_id)
        subset = False
        if page_request:
            call, subset = self.page_call(context, inputs)
        else:
            if self.position >= len(self.calls):
                self.diverge(f"unexpected model call {context.stage} {context.chunk_id} after every saved attempt was used")
            call = self.calls[self.position]
            self.position += 1
        repairs = options.get("max_repair_attempts", 2)
        repair_format = options.get("repair_format", "JSON")
        template_vars = options.get("template_vars")
        base = llm._fill_template(Path(prompt).read_bytes().decode("utf-8"), template_vars)
        files = {str(path.resolve()): digest(path) for path in context.input_files}
        if subset:
            # Check and parse against the saved request (its full prompt must be the
            # current template with the saved quotes), then serve only the requested quotes.
            live, mapping = call[0][1]["inputs"], None
            saved_parser = self.saved_request_parser(context, engine, model, effort, live, parser)
        else:
            live, mapping = self.live_inputs(context.stage, inputs, call[0][1]["inputs"], call[0][0].name)
            saved_parser = parser
        # The live dispatcher applied the same completeness check around each stage parser.
        complete = partial(prior.parse_complete, context.stage, live, saved_parser)
        paths = []
        last_error = ""
        for offset, (path, saved) in enumerate(call):
            name = path.name
            paths.append(path)
            final = offset == len(call) - 1
            self.check((saved["stage"], saved["source_id"], saved["chunk_id"], saved["run_id"])
                       == (context.stage, context.source_id, context.chunk_id, context.run_id)
                       and saved["upstream_lineage"] == list(context.upstream_lineage),
                       f"{name}: saved request was {saved['stage']} {saved['chunk_id']}, "
                       f"pipeline asked for {context.stage} {context.chunk_id}")
            self.check((saved["engine"], saved["model"], saved["effort"]) == (engine, model, effort)
                       and saved["configuration"]["max_repair_attempts"] == repairs
                       and saved["parser"] == f"{parser.__module__}.{parser.__qualname__}",
                       f"{name}: saved model settings, repair limit or parser changed")
            self.check(saved["inputs"] == live and saved["template_variables"] == jsonable(template_vars or {}),
                       f"{name}: saved inputs changed")
            self.check(saved["prompt_file_hash"] == digest(prompt), f"{name}: saved prompt hash changed")
            expected_prompt = (llm._compose_prompt(base, live) if offset == 0 else llm._repair_prompt(
                base, live, call[offset - 1][1]["response_text"], call[offset - 1][1]["parse_error"]["message"],
                repair_format=repair_format))
            self.check(saved["full_prompt"] == expected_prompt, f"{name}: saved full prompt changed")
            self.check(sorted(saved["input_file_hashes"].values()) == sorted(files.values()),
                       f"{name}: saved input file contents changed")
            visual = context.visual_pdf
            self.check((saved.get("visual_pdf") is None) == (visual is None) and (visual is None or (
                saved["visual_pdf"]["requested_pages"] == list(visual.requested_pages)
                and saved["visual_pdf"]["page_scope_complete"] == visual.page_scope_complete
                and saved["visual_pdf"]["pdf_sha256"] == digest(visual.pdf_path))),
                f"{name}: saved visual page scope changed")

            status, raw = saved["status"], saved["response_text"]
            if status == "runner_error":
                exception = saved["exception"] or {}
                self.check(final and exception.get("type") in FORWARDED_RUNNER_ERRORS,
                           f"{name}: runner failure {exception.get('type')} did not end its request in live")
                if page_request:
                    self.requested[-1]["outcome"] = "runner_error"
                # As live: the dispatcher's RuntimeError carries no record paths.
                raise RuntimeError(exception["message"])
            if status not in {"success", "parse_error"}:
                self.diverge(f"{name}: unsupported saved status {status}")
            try:
                payload = complete(raw)
            except PARSE_ERRORS as error:
                self.check(status == "parse_error", f"{name}: current parser rejects a saved success: {error}")
                last_error = str(error)
                continue
            except Exception as error:
                self.diverge(f"{name}: current parser raised {type(error).__name__}: {error}")
            if status == "success":
                self.check(final and jsonable(payload) == saved["parsed_payload"],
                           f"{name}: current parser changed a saved payload")
            if subset:
                # Judgments are keyed by quote text, so this also re-indexes them to the new request.
                payload = {quote: payload[quote] for quote in request_quotes(inputs) if quote in payload}
            if status == "parse_error":
                # A recovered response is only legitimate where live made no repair
                # request: the single-read qualifier page verifier.
                self.check(final and repairs == 0 and qualifier_page(context.stage, context.chunk_id),
                           f"{name}: current parser accepts a saved parse error that live repaired or retried")
                self.recovered[name] = {"chunk_id": context.chunk_id, "physical_page": inputs["physical_page"],
                                        "judgments": jsonable(payload)}
            if page_request:
                self.requested[-1]["outcome"] = ("served_subset" if subset else
                                                 "recovered" if status == "parse_error" else "served")
                self.requested[-1]["recovered"] = status == "parse_error"
                self.served[name] = {"physical_page": inputs["physical_page"], "recovered": status == "parse_error",
                                     "subset": subset, "judgments": jsonable(payload)}
            if mapping is not None:
                payload = self.current_ids(payload, mapping, name)
                self.remapped_rows += len(mapping)
            return llm.ParsedCallResult(payload, raw, engine, saved["attempt"], tuple(paths))
        self.check(len(call) == repairs + 1, f"{call[-1][0].name}: parse errors ended before the repair limit")
        if page_request:
            self.requested[-1]["outcome"] = "parse_error"
        error = llm.LLMParseError(f"invalid LLM {repair_format} after repair attempts: {last_error}")
        error.record_paths = tuple(paths)
        raise error

    def finish(self):
        unused = [path.name for call in self.calls[self.position:] for path, _ in call]
        require(not self.errors, "; ".join(self.errors))
        require(not unused, f"{self.label}: unused saved attempts: {', '.join(unused)}")


def forbidden_runner(*_args, **_kwargs):
    raise ReplayDivergence("model launch attempted during saved-response replay")


def private_copy(source, destination):
    shutil.copyfile(source, destination)
    os.chmod(destination, 0o600)
    require(digest(destination) == digest(source), f"copy of {source.name} differs")


def file_digests(directory):
    require(all(path.is_file() and not path.is_symlink() for path in directory.iterdir()),
            f"{directory}: unexpected directory or link")
    return {path.name: digest(path) for path in sorted(directory.iterdir())}


def replay_source(plan, source, position, root, records, label):
    """process_source with the saved records in place of the dispatcher."""
    work = root / "live" / LAYOUT / "work" / LAYOUT
    output = root / "live" / LAYOUT
    (root / "live" / "empty-cli-cwd").mkdir(parents=True, mode=0o700)
    copied = output / "model-records"
    copied.mkdir(parents=True, mode=0o700)
    originals = file_digests(records)
    for name in originals:
        private_copy(records / name, copied / name)
    require(file_digests(copied) == originals, f"{label}: model-record copy differs")
    mixed.verify_files(plan["source_pins"][position])
    failure = None
    try:
        frame, _, _, _ = batch.materialize(plan, source, position, work)
    except prior.RecordingError:
        raise
    except (OSError, ValueError, RuntimeError) as error:
        failure = error

    def snapshot(current, location, *, text_layout):
        require(current == source and location == work and text_layout == LAYOUT, "source snapshot route changed")
        if failure is not None:
            raise failure
        return frame

    calls = SavedCalls(copied, label)
    context = RecordingContext(LAYOUT, copied, "run")
    prompt = Path(plan["prompt"])
    engine, model, effort = mixed.MODELS["analyze"]
    with (patch.dict(mixed.STAGES, {"analyze": (engine, model, effort, prompt)}),
          patch.object(run, "call_parsed", calls), patch.object(llm, "call_parsed", calls),
          patch.object(llm, "CODEX_MODELS", (*llm.CODEX_MODELS, mixed.TERRA)),
          patch.object(llm, "_default_runner", prior.checker_control.forbidden_runner),
          patch.object(run, "_project_qualifier_page", lambda path, _page, _directory: path),
          patch.object(mixed, "TemporaryDirectory",
                       lambda *, prefix, dir: TemporaryDirectory(prefix=prefix, dir=root / "live")),
          patch.object(run, "create_snapshot", snapshot)):
        _, _, path = run.run_pipeline(sources=[source], run_id=LAYOUT, out_root=output, runner=forbidden_runner,
                                      analyze_prompt=prompt, checker_context=False, evidence_gate=True, context=context,
                                      text_layout=LAYOUT, **mixed.pipeline_settings())
    calls.finish()
    # The recorder rewrites the index at the end of a run; it must be unchanged.
    require(file_digests(copied) == originals, f"{label}: replay changed the copied model records")
    return path, calls, originals


def qualifier_statuses(path):
    records = parse_source_records((path / "source_records.json").read_text(encoding="utf-8"))
    return Counter(unit.verification_status or "none" for unit in records.validated_qualifiers)


def tree_differences(old, new, path=""):
    if isinstance(old, dict) and isinstance(new, dict):
        return [difference for key in sorted(set(old) | set(new)) for difference in tree_differences(
            old.get(key, MISSING), new.get(key, MISSING), f"{path}.{key}" if path else key)]
    if isinstance(old, list) and isinstance(new, list):
        if len(old) != len(new):
            return [(f"{path}[length]", len(old), len(new))]
        return [difference for i, (a, b) in enumerate(zip(old, new)) for difference in tree_differences(a, b, f"{path}[{i}]")]
    return [] if old == new and type(old) is type(new) else [(path, old, new)]


def compare_records(old_path, new_path):
    """Classify every source_records.json difference by field."""
    old = json.loads(old_path.read_text(encoding="utf-8"))
    new = json.loads(new_path.read_text(encoding="utf-8"))
    renamed = {}
    if len(old.get("processing", [])) == len(new.get("processing", [])):
        renamed = {a["processing_id"]: b["processing_id"] for a, b in zip(old["processing"], new["processing"])}
    classes = {"processing_provenance": set(), "processing_reference": set(), "qualifier": set(), "other": []}
    for path, before, after in tree_differences(old, new):
        pattern = re.sub(r"\[\d+\]", "[*]", path)
        if pattern in PROVENANCE_FIELDS:
            classes["processing_provenance"].add(pattern)
        elif isinstance(before, str) and renamed.get(before) == after:
            classes["processing_reference"].add(pattern)
        elif pattern in QUALIFIER_FIELDS:
            classes["qualifier"].add(pattern)
        else:
            classes["other"].append(path)
    return {key: sorted(value) for key, value in classes.items()}, old, new


def qualifier_changes(old, new, served):
    """Each changed qualifier must follow from a saved judgment served in this replay.

    Returns gate failures, the changes with their backing records, and regressions.
    """
    failures, changes, regressions = [], [], []
    before, after = old.get("validated_qualifiers", []), new.get("validated_qualifiers", [])
    if len(before) != len(after):
        return ["validated qualifier count changed"], changes, regressions
    for a, b in zip(before, after):
        if a == b:
            continue
        rest = {key for key in set(a) | set(b) if a.get(key, MISSING) != b.get(key, MISSING)}
        old_status, status = a.get("verification_status"), b.get("verification_status")
        accepted = ({"present_verbatim"} if status == "visual_verified"
                    else {"absent", "present_paraphrase"} if status == "not_verified" else set())
        backing = [{"file": name, "physical_page": row["physical_page"], "recovered": row["recovered"],
                    "judgment": row["judgments"][a["quote"]]}
                   for name, row in served.items() if row["judgments"].get(a["quote"]) in accepted
                   and (status != "visual_verified" or row["physical_page"] == b.get("physical_page"))]
        changes.append({"quote": a["quote"], "chunk": a.get("chunk"), "from": old_status, "to": status,
                        "physical_page": [a.get("physical_page"), b.get("physical_page")], "backing": backing})
        if (old_status, status) in REGRESSIONS:
            regressions.append({"quote": a["quote"], "from": old_status, "to": status})
            failures.append(f"qualifier {a['quote']!r} regressed from {old_status} to {status}")
        elif not rest <= {"verification_status", "physical_page"}:
            failures.append(f"qualifier {a['quote']!r} changed fields {sorted(rest)}")
        elif status not in {"visual_verified", "not_verified"} or (status == "not_verified" and "physical_page" in rest):
            failures.append(f"qualifier {a['quote']!r} changed to an unexpected state {status}")
        elif not backing:
            failures.append(f"qualifier {a['quote']!r} became {status} without a served saved judgment")
    return failures, changes, regressions


def gate_source(original, rebuilt, served):
    """Compare one source's original and rebuilt outputs."""
    report, failures = {"files": {}}, []
    for name in COMPARED:
        a, b = original / name, rebuilt / name
        if not a.exists() and not b.exists():
            report["files"][name] = "absent in both"
        elif not (a.is_file() and b.is_file()):
            report["files"][name] = "present in only one"
            failures.append(f"{name} present in only one output")
        else:
            report["files"][name] = "identical" if a.read_bytes() == b.read_bytes() else "differs"
    for name in ("output.csv", "failures.csv", "pagecheck-audit.csv"):
        if report["files"][name] not in {"identical", "absent in both"}:
            failures.append(f"{name} differs")
    if report["files"]["output.csv"] == "differs":
        old_rows, new_rows = batch.read_csv(original / "output.csv")[1], batch.read_csv(rebuilt / "output.csv")[1]
        report["output_rows"] = {"original": len(old_rows), "rebuilt": len(new_rows),
                                 "rows_equal": old_rows == new_rows}
    fields, old, new = compare_records(original / "source_records.json", rebuilt / "source_records.json")
    report["source_records_differences"] = fields
    if fields["other"]:
        failures.append(f"source_records.json differs outside masked fields: {fields['other'][:10]}")
    changed, report["qualifier_changes"], report["regressions"] = qualifier_changes(old, new, served)
    failures += changed
    report["qualifier_status"] = {"before": dict(qualifier_statuses(original)), "after": dict(qualifier_statuses(rebuilt))}
    transitions = Counter(f"{change['from']} -> {change['to']}" for change in report["qualifier_changes"])
    report["status_transitions"] = dict(sorted(transitions.items()))
    report["gate_failures"] = failures
    return report


def shard_indexes(plan, sources, expected_sha):
    """Verified shard indexes with their journal digests."""
    indexes = {}
    for shard, positions in plan["shards"].items():
        root = ROOT / "runs" / shard
        receipt = batch.checkpoint(root / "output.json", expected_sha, positions, sources)
        require(set(receipt["sources"]) == {str(i) for i in positions}, f"{shard}: shard index is incomplete")
        indexes[shard] = receipt
    return indexes


def affected_sources(indexes):
    targets = []
    for shard, receipt in indexes.items():
        for position, entry in sorted(receipt["sources"].items(), key=lambda item: int(item[0])):
            records = Path(entry["path"]).parent / "model-records"
            if any(qualifier_page(saved["stage"], saved["chunk_id"]) and saved["status"] != "success"
                   for _, saved in read_attempts(records)):
                targets.append((shard, int(position)))
    require(len(targets) == EXPECTED_AFFECTED, f"expected {EXPECTED_AFFECTED} affected sources, found {len(targets)}")
    return targets


def attempt_folder(shard_root, position):
    prefix = f"source-{position:03d}-attempt-"
    return f"{prefix}{1 + len(list((shard_root / 'work').glob(f'{prefix}*'))):03d}"


def replay_targets(plan, sources, indexes, targets, destination):
    """Replay every affected source under destination/<shard>/work/<next attempt>."""
    results = {}
    for shard, position in targets:
        entry = indexes[shard]["sources"][str(position)]
        original = Path(entry["path"])
        label = f"{shard}/source-{position:03d}"
        new_root = destination / shard / "work" / attempt_folder(ROOT / "runs" / shard, position)
        require(not new_root.exists(), f"{new_root} already exists")
        new_root.mkdir(parents=True, mode=0o700)
        path, calls, record_digests = replay_source(plan, sources[position], position, new_root,
                                                    original.parent / "model-records", label)
        gate = gate_source(original, path, calls.served)
        replay = {"source_id": sources[position].source_id, "shard": shard, "position": position,
                  "original_path": str(original), "original_pins": entry["pins"], "new_path": str(path),
                  "model_record_sha256": record_digests, "recovered_judgments": calls.recovered,
                  "qualifier_requests": calls.qualifier_report(),
                  "remapped_shared_evidence_rows": calls.remapped_rows,
                  "qualifier_status": gate["qualifier_status"], "qualifier_changes": gate["qualifier_changes"],
                  "regressions": gate["regressions"], "launches": 0}
        canary.trial.atomic_json(new_root / "replay.json", replay)
        prior.sync_directory(new_root)
        results[label] = {"replay": replay, "gate": gate, "path": path}
    return results


def summary(sources, indexes, results):
    """Qualifier status counts over the affected sources and over all 105."""
    rebuilt = {(row["replay"]["shard"], row["replay"]["position"]): row["path"] for row in results.values()}
    counts = {"affected": {"before": Counter(), "after": Counter()}, "all": {"before": Counter(), "after": Counter()}}
    for shard, receipt in indexes.items():
        for position, entry in receipt["sources"].items():
            before = qualifier_statuses(Path(entry["path"]))
            key = shard, int(position)
            after = qualifier_statuses(rebuilt[key]) if key in rebuilt else before
            counts["all"]["before"] += before
            counts["all"]["after"] += after
            if key in rebuilt:
                counts["affected"]["before"] += before
                counts["affected"]["after"] += after
    failures = [f"{label}: {failure}" for label, row in results.items() for failure in row["gate"]["gate_failures"]]
    return {
        "affected_sources": [{"source": label, "source_id": row["replay"]["source_id"]} for label, row in results.items()],
        "affected_count": len(results),
        "sources": {label: {**row["gate"], "recovered_judgments": row["replay"]["recovered_judgments"],
                            "qualifier_requests": row["replay"]["qualifier_requests"],
                            "new_path": str(row["path"])} for label, row in results.items()},
        "recovered_records": sum(len(row["replay"]["recovered_judgments"]) for row in results.values()),
        "subset_requests": sum(len(row["replay"]["qualifier_requests"]["subset_requests"]) for row in results.values()),
        "fail_closed_requests": sum(len(row["replay"]["qualifier_requests"]["fail_closed"]) for row in results.values()),
        "skipped_saved_pages": sum(len(row["replay"]["qualifier_requests"]["skipped"]) for row in results.values()),
        "regressions": {label: row["gate"]["regressions"] for label, row in results.items() if row["gate"]["regressions"]},
        "qualifier_status": {scope: {when: dict(sorted(value.items())) for when, value in rows.items()}
                             for scope, rows in counts.items()},
        "gates_passed": not failures, "gate_failures": failures, "launches": 0,
    }


def check(plan, sources, directory):
    require(not RECORD.exists(), "the rebind is already applied; use --verify")
    directory = directory.resolve()
    require(not directory.is_relative_to(canary.trial.PRIVATE.resolve()), "--check-dir must be outside the private root")
    require(not directory.exists() or not any(directory.iterdir()), "--check-dir must be new or empty")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    indexes = shard_indexes(plan, sources, OLD_PLAN_SHA)
    results = replay_targets(plan, sources, indexes, affected_sources(indexes), directory / "runs")
    return summary(sources, indexes, results)


def git_head():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[1],
                                   text=True, timeout=10).strip()


def apply(plan, sources):
    require(not RECORD.exists(), "the qualifier replay rebind already ran; refusing to run twice")
    require(not any((ROOT / "runs" / shard / SAVED_INDEX).exists() for shard in plan["shards"]),
            "a saved pre-rebind index already exists; refusing to run twice")
    current = batch.plan_sha(plan)
    indexes = shard_indexes(plan, sources, OLD_PLAN_SHA)
    launches = {shard: digest(ROOT / "runs" / shard / "launches.json") for shard in plan["shards"]}
    old_index = {shard: digest(ROOT / "runs" / shard / "output.json") for shard in plan["shards"]}
    results = replay_targets(plan, sources, indexes, affected_sources(indexes), ROOT / "runs")
    report = summary(sources, indexes, results)
    require(report["gates_passed"], "replay gates failed; new attempt folders were written but no index was rebound: "
            + "; ".join(report["gate_failures"]))
    moved = {(row["replay"]["shard"], str(row["replay"]["position"])): row for row in results.values()}
    record = {"old_plan_sha256": OLD_PLAN_SHA, "new_plan_sha256": current, "shards": {}, "sources": {},
              "script_sha256": digest(Path(__file__).resolve()), "git_head": git_head(), "launches": 0,
              "qualifier_status": report["qualifier_status"]}
    for shard, receipt in indexes.items():
        root = ROOT / "runs" / shard
        saved = root / SAVED_INDEX
        private_copy(root / "output.json", saved)
        sources_after = dict(receipt["sources"])
        for (name, position), row in moved.items():
            if name != shard:
                continue
            path = row["path"]
            failed = batch.verify_source_output(path, {sources[int(position)].source_id})
            sources_after[position] = {"path": str(path), "pins": batch.source_artifacts(path), "failed": bool(failed)}
            record["sources"][f"{shard}/{int(position):03d}"] = {
                "old": receipt["sources"][position], "new": sources_after[position],
                "replay_sha256": digest(path.parents[2] / "replay.json")}
        canary.trial.atomic_json(root / "output.json", {**receipt, "plan_sha256": current, "sources": sources_after})
        prior.sync_directory(root)
        after = digest(root / "launches.json")
        require(after == launches[shard], f"{shard}: launch journal changed during the replay")
        record["shards"][shard] = {"old_index_sha256": old_index[shard], "saved_index": str(saved),
                                   "new_index_sha256": digest(root / "output.json"),
                                   "launches_sha256_before": launches[shard], "launches_sha256_after": after}
    RECORD.parent.mkdir(exist_ok=True, mode=0o700)
    canary.trial.atomic_json(RECORD, record)
    prior.sync_directory(RECORD.parent)
    return {**report, "plan_sha256": current, "rebind_record_sha256": digest(RECORD)}


def verify(plan, sources):
    require(RECORD.is_file(), "no rebind record; run --apply first")
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    current = batch.plan_sha(plan)
    require(record["old_plan_sha256"] == OLD_PLAN_SHA and record["new_plan_sha256"] == current,
            "rebind record does not match the current plan")
    old, new = {}, shard_indexes(plan, sources, current)
    for shard, row in record["shards"].items():
        root = ROOT / "runs" / shard
        saved = Path(row["saved_index"])
        require(saved == root / SAVED_INDEX and digest(saved) == row["old_index_sha256"]
                and digest(root / "output.json") == row["new_index_sha256"], f"{shard}: index digest changed")
        require(digest(root / "launches.json") == row["launches_sha256_before"] == row["launches_sha256_after"],
                f"{shard}: launch journal changed")
        old[shard] = batch.checkpoint(saved, OLD_PLAN_SHA, plan["shards"][shard], sources)
    require(set(record["shards"]) == set(plan["shards"]), "rebind record does not cover every shard")
    moved = {}
    for label, row in record["sources"].items():
        shard, position = label.split("/")
        position = str(int(position))
        require(old[shard]["sources"][position] == row["old"] and new[shard]["sources"][position] == row["new"],
                f"{label}: rebound index entry differs from the record")
        moved[shard, position] = row
    for shard in plan["shards"]:
        for position, entry in new[shard]["sources"].items():
            if (shard, position) not in moved:
                require(entry == old[shard]["sources"][position], f"{shard}/{position}: unaffected entry changed")
    targets = affected_sources(old)
    require({(shard, str(position)) for shard, position in targets} == set(moved), "affected sources changed")
    comparisons, results = {}, {}
    (ROOT / "qualifier-replay").mkdir(exist_ok=True, mode=0o700)
    with TemporaryDirectory(prefix=".verify-", dir=ROOT / "qualifier-replay") as directory:
        for shard, position in targets:
            label = f"{shard}/source-{position:03d}"
            applied = Path(moved[shard, str(position)]["new"]["path"])
            replay = json.loads((applied.parents[2] / "replay.json").read_text(encoding="utf-8"))
            require(digest(applied.parents[2] / "replay.json") == moved[shard, str(position)]["replay_sha256"],
                    f"{label}: replay.json changed")
            records = applied.parent / "model-records"
            require(file_digests(records) == replay["model_record_sha256"], f"{label}: copied model records changed")
            root = Path(directory) / shard / applied.parents[2].name
            root.mkdir(parents=True, mode=0o700)
            path, calls, _ = replay_source(plan, sources[position], position, root, records, label)
            require(calls.recovered == replay["recovered_judgments"]
                    and jsonable(calls.qualifier_report()) == replay["qualifier_requests"],
                    f"{label}: recovered judgments or qualifier requests changed")
            result = {}
            for name in COMPARED:
                a, b = applied / name, path / name
                if not a.exists() and not b.exists():
                    result[name] = "absent in both"
                    continue
                require(a.is_file() and b.is_file(), f"{label}: {name} present in only one output")
                if a.read_bytes() == b.read_bytes():
                    result[name] = "identical"
                    continue
                fields, _, _ = compare_records(a, b) if name == "source_records.json" else (None, None, None)
                require(fields is not None and not fields["other"] and not fields["qualifier"],
                        f"{label}: re-run {name} differs from the applied output")
                # Only the run's own commit and tree-state provenance may move between runs.
                result[name] = {"identical_except": fields["processing_provenance"] + fields["processing_reference"]}
            comparisons[label] = result
            original = Path(moved[shard, str(position)]["old"]["path"])
            results[label] = {"replay": replay, "gate": gate_source(original, applied, calls.served), "path": applied}
    return {**summary(sources, old, results), "plan_sha256": current, "rerun_comparison": comparisons,
            "rebind_record_sha256": digest(RECORD),
            "script_sha256_matches_record": digest(Path(__file__).resolve()) == record["script_sha256"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-dir", type=Path, help="replay into this directory outside the private root")
    mode.add_argument("--apply", action="store_true", help="write new attempt folders and rebind shard indexes")
    mode.add_argument("--verify", action="store_true", help="recompute the applied rebind from disk")
    args = parser.parse_args()
    os.umask(0o077)
    plan, sources = batch.build_plan()
    if args.check_dir:
        report = check(plan, sources, args.check_dir)
    elif args.apply:
        report = apply(plan, sources)
    else:
        report = verify(plan, sources)
    print(json.dumps(report, indent=2, sort_keys=True, default=str))
    if not report.get("gates_passed", True):
        sys.exit(1)


if __name__ == "__main__":
    main()
