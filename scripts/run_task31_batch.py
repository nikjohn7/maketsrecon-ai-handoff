"""Preflight and run the pinned 105-source candidate in nine resumable shards."""

from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager, nullcontext
from functools import partial
from hashlib import sha256
import json
from math import ceil
import multiprocessing
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import audit_task31_canary_flags as audit
from scripts import run_task30_batch_canary as canary
from marketsrecon.csvio import read_csv
from marketsrecon.normalize import normalize_firm
from marketsrecon.recording import RecordingContext
from marketsrecon.source_records import parse_source_records


mixed, prior, frozen, task22 = canary.mixed, canary.prior, canary.frozen, canary.task22
llm, run, reconcile = mixed.llm, mixed.run, mixed.reconcile
require, digest, read_private = canary.require, canary.digest, canary.read_private
ROOT = canary.trial.PRIVATE / "task31/20261203-batch-v1"
LAYOUT = canary.LAYOUT
ROUNDS = {round_id: tuple(f"r{round_id}s{shard}" for shard in (1, 2, 3)) for round_id in (1, 2, 3)}
SHARDS = {name: size for names in ROUNDS.values() for name, size in zip(names, (12, 12, 11), strict=True)}
FINAL_CAP = 100
UNIT_FILES = ("output.csv", "source_records.json", "failures.csv")
SOURCE_ERRORS = {"ingest_error", "engine_error", "json_parse_error", "checker_error"}
REQUEST_SIZE_ERRORS = {
    "source ledger exceeds the byte cap", "Codex outbound prompt or pages exceed frozen context or input guard",
    "Claude prompt exceeds frozen size guard", "scoped PDF exceeds frozen Claude transport envelope",
}


def script_dependencies():
    """Find statically imported scripts, including imports inside functions."""
    directory = Path(__file__).resolve().parent
    pending = [Path(__file__).resolve()]
    found = set()
    while pending:
        path = pending.pop()
        if path in found:
            continue
        found.add(path)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module == "scripts":
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("scripts."):
                names = [node.module.split(".")[1]]
            elif isinstance(node, ast.Import):
                names = [alias.name.split(".")[1] for alias in node.names if alias.name.startswith("scripts.")]
            for name in names:
                dependency = directory / f"{name}.py"
                require(dependency.is_file(), f"imported script is missing: {name}")
                pending.append(dependency.resolve())
    return found


def script_pins():
    paths = script_dependencies()
    for module in (canary, audit, mixed, prior, frozen, task22, mixed.sizing, canary.transport,
                   prior.checker_control, canary.trial, canary.task29, frozen.task21):
        paths.add(Path(module.__file__).resolve())
    return {str(path): digest(path) for path in paths}


def requests(geometry):
    return len(geometry["chunks"]), min(canary.PAGE_BUDGET, len(geometry["selected_physical_pages"]))


def pack(groups, geometries):
    bins = {name: [] for name in SHARDS}
    demands = {i: requests(row) for i, row in geometries.items()}

    def load(positions):
        return sum(demands[i][0] for i in positions), sum(demands[i][1] for i in positions)

    for group in sorted(groups, key=lambda group: (-len(group), -load(group)[1], -load(group)[0], group[0])):
        available = [name for name, size in SHARDS.items() if len(bins[name]) + len(group) <= size]
        require(bool(available), "a firm or companion group cannot fit an intact shard")
        name = min(available, key=lambda key: ((load(bins[key])[1] + len(bins[key])) / SHARDS[key],
                                               load(bins[key])[0] / SHARDS[key], key))
        bins[name].extend(group)
    require(all(len(bins[name]) == size for name, size in SHARDS.items()), "shard sizes differ from the round plan")
    return {name: sorted(positions) for name, positions in bins.items()}


def capacity(positions, geometry):
    analyses, eligible = map(sum, zip(*(requests(geometry[i]) for i in positions)))
    n = len(positions)
    codex = analyses + n + max(4, ceil(analyses / 6))
    claude = min(80, n + eligible + ceil(1.5 * n) + 4)
    require(codex + claude <= 200, "planned shard exceeds 200 launches")
    return {"analyze": analyses, "checker": n, "eligible_qualifier_pages": eligible,
            "codex": codex, "claude": claude, "total": codex + claude}


def source_artifacts(path):
    files = [path / file for file in UNIT_FILES]
    page_audit = path / "pagecheck-audit.csv"
    if page_audit.exists():
        files.append(page_audit)
    require(all(file.is_file() and not file.is_symlink() for file in files), "missing or redirected source output")
    return {str(file): digest(file) for file in files}


def build_plan():
    outcome_path = canary.ROOT / "outcome.json"
    outcome = read_private(outcome_path, audit.OUTCOME_SHA)
    runtime_path = canary.ROOT / canary.trial.RUNTIME
    candidate = read_private(runtime_path, outcome["runtime_sha256"])
    frame_path = canary.FRAME / "manifest.json"
    frame = read_private(frame_path, canary.FRAME_SHA)
    # The approved input has no analyst companion groups. All documents of
    # each normalized firm are kept on the same shard.
    require(not frame["configuration"]["default_configuration_reference"]["group_notes"], "frozen companion plan changed")
    paths = {name: canary.FRAME / name for name in ("sources.json", "source-list.csv")}
    pins = {str(path): frame["artifact_sha256"][name] for name, path in paths.items()}
    mixed.verify_files(pins)
    sources = mixed.ingest.load_sources(paths["source-list.csv"])
    frozen_rows = mixed.read_json(paths["sources.json"])["sources"]
    archived_path = frozen.task21.CANONICAL_ROOT / mixed.task20.AUDIT
    archived = read_private(archived_path, frozen.AUDIT_SHA)
    require(len(sources) == len(frozen_rows) == 105 and len({source.source_id for source in sources}) == 105
            and archived["source_list_sha256"] == pins[str(paths["source-list.csv"])],
            "the frozen source frame or sizing archive changed")
    archive = {row["source_id"]: row["arms"][LAYOUT]["analyze"] for row in archived["sources"]}
    geometries, source_pins, groups = {}, {}, defaultdict(list)
    for position, (source, row) in enumerate(zip(sources, frozen_rows, strict=True), 1):
        expected = archive[source.source_id]
        require(row["source_id"] == source.source_id and row["source_order"] == position
                and expected["pdf_sha256"] == row["pdf_sha256"]
                and expected["selected_physical_pages"] == row["selected_pages"], "frozen source geometry changed")
        geometries[position] = frozen.input_geometry(expected)
        source_pins[position] = {str(source.local_path.resolve(strict=True)): row["source_sha256"],
                                 str(source.pdf_path.resolve(strict=True)): row["pdf_sha256"]}
        groups[normalize_firm(source.firm)].append(position)

    prompt = candidate["analyze_prompt_files"]["QA"]
    stages = mixed.stage_settings()
    stages["analyze"]["prompt_sha256"] = digest(Path(prompt["path"]))
    require(stages == candidate["stage_settings"]["QA"] == candidate["stage_settings"]["QB"]
            and prompt == candidate["analyze_prompt_files"]["QB"]
            and prompt["sha256"] == canary.trial.TASK28_PROMPT_SHA == stages["analyze"]["prompt_sha256"]
            and all(candidate["qualifier_reconcile_by_arm"].get(arm) is True for arm in canary.ARMS)
            and candidate["billing"] == mixed.BILLING
            and candidate["layout"] == LAYOUT and candidate["target_chars"] == canary.trial.TARGET_CHARS
            and candidate["maximum_chars"] == canary.trial.MAXIMUM_CHARS
            and candidate["page_budget"] == run.QUALIFIER_VISUAL_PAGE_BUDGET == canary.PAGE_BUDGET
            and digest(run.QUALIFIER_VISUAL_PROMPT) == candidate["qualifier_visual_prompt"],
            "the pinned candidate or its transport settings changed")
    slots = pack(groups.values(), geometries)
    require(sorted(i for positions in slots.values() for i in positions) == list(range(1, 106)),
            "shards must cover every frozen position exactly once")
    budgets = {name: capacity(positions, geometries) for name, positions in slots.items()}
    total = FINAL_CAP + sum(budget["total"] for budget in budgets.values())
    require(total <= 1400, "cumulative launch caps exceed 1,400")

    pins.update({str(outcome_path): audit.OUTCOME_SHA, str(runtime_path): outcome["runtime_sha256"],
                 str(frame_path): canary.FRAME_SHA, str(archived_path): frozen.AUDIT_SHA, **candidate["tool_sha256"]})
    pins.update({str(mixed.provenance.PROJECT_ROOT / key): value
                 for key, value in mixed.provenance.file_hashes().items()})
    pins.update(script_pins())
    mixed.verify_files(pins)
    plan = {"pins": pins, "source_pins": source_pins, "geometry": geometries, "shards": slots, "budgets": budgets,
            "final_cap": FINAL_CAP, "total_cap": total, "incremental_spend_usd": 0,
            "prompt": prompt["path"], "stages": stages, "shard_root": str(ROOT),
            **{key: candidate[key] for key in ("transport", "billing", "tool_paths", "tool_sha256", "qualifier_visual_prompt")}}
    return plan, {i: source for i, source in enumerate(sources, 1)}


def plan_sha(plan):
    return sha256(canary.task29.plan_bytes(plan)).hexdigest()


def verify_source_output(path, expected):
    records = parse_source_records((path / "source_records.json").read_text())
    observed = {doc.source_id for doc in records.documents} | {f.source_ref for f in records.failures}
    require(observed == expected and len(records.rows) == len(read_csv(path / "output.csv")[1]),
            "source checkpoint does not match its output or expected source")
    return sorted({failure.source_ref for failure in records.failures if failure.reason_code in SOURCE_ERRORS})


def materialize(plan, source, position, work):
    mixed.verify_files(plan["source_pins"][position])
    with frozen.task21.experiment_profile(), mixed.sizing.offline():
        frame = frozen.shared_pdf_input(mixed.ingest.create_snapshot(source, work, text_layout=LAYOUT))
        description = frozen.describe_inputs(frame)
        require(frozen.input_geometry(description) == plan["geometry"][position], "materialized geometry changed")
        images = canary.transport.render_pages(frame.pdf_native_path, description["selected_physical_pages"],
                                               work / "pinned-page-images")
        common, _ = mixed.sizing.analyze_template()
        probes = mixed.analyze_probes(source, frame, description, images, common, Path(plan["prompt"]).read_text())
    return frame, description, images, len(probes)


class LaunchBudget(prior.RecordingError):
    pass


class ProviderFailure(prior.RecordingError):
    pass


class RateLimited(ProviderFailure):
    pass


class Journal:
    def __init__(self, path, caps):
        self.path, self.caps = path, caps
        self.rows = mixed.read_json(path) if path.is_file() else []
        self.check()
        require(all(row["shard_sequence"] == i for i, row in enumerate(self.rows, 1)), "invalid shard journal sequence")
        require(len(self.rows) <= caps["total"] and all(sum(row["engine"] == engine for row in self.rows) <= caps[engine]
                                                        for engine in ("codex", "claude")), "existing journal exceeds its caps")

    def check(self):
        require(not self.path.is_symlink() and (mixed.read_json(self.path) if self.path.exists() else []) == self.rows,
                "shard launch journal changed")

    def check_capacity(self, engine, reserve):
        if (len(self.rows) + sum(reserve.values()) >= self.caps["total"]
                or sum(row["engine"] == engine for row in self.rows) + reserve[engine] >= self.caps[engine]):
            raise LaunchBudget("launch budget exhausted for this request")

    def persist(self, prefix_length, unit, entries):
        updated = [*self.rows[:prefix_length], *(
            {**row, "unit": unit, "shard_sequence": prefix_length + offset} for offset, row in enumerate(entries, 1)
        )]
        canary.trial.atomic_json(self.path, updated)
        prior.sync_directory(self.path.parent)
        self.rows = updated


def rate_limited(error):
    # Only look at diagnostics and failed provider envelopes, never at model prose.
    parts = [getattr(error, "stderr", "") or ""]
    for line in (getattr(error, "stdout", "") or "").splitlines():
        try:
            event = json.loads(line)
        except (TypeError, ValueError):
            continue
        if isinstance(event, dict) and (event.get("type") in {"error", "turn.failed"} or event.get("is_error") is True):
            parts.append(json.dumps(event))
    diagnostics = "\n".join(parts)
    if not re.search(r"\b429\b|rate[_ -]limit|usage[_ -]limit|too many requests|hit your limit", diagnostics, re.I):
        return None
    retry = re.search(r"retry[-_ ]after[\s\"':=]+(\d+)", diagnostics, re.I)
    return max(1, int(retry[1])) if retry else 60


def retry_rate_limit(call, *args, **kwargs):
    for attempt in (1, 2):
        try:
            return call(*args, **kwargs)
        except RateLimited as error:
            time.sleep(error.delay)
            if attempt == 2:
                raise


class Dispatcher(canary.CanaryDispatcher):
    def __init__(self, root, plan, verify, env, journal, descriptions, images, reserve):
        stages = dict.fromkeys(mixed.MODELS, journal.caps["total"])
        stages["analyze"] = sum(len(row["chunks"]) for row in descriptions)
        config = {**plan, "cli_binary": plan["tool_paths"]["claude"], "image_pins": images,
                  "stage_settings": dict(plan["stages"]), "arm_sources": {LAYOUT: descriptions},
                  "budget": {"arms": {LAYOUT: {"logical_requests": stages,
                                              "attempts_by_stage": dict.fromkeys(stages, journal.caps["total"])}},
                             "combined_launch_limit": journal.caps["total"], "max_repairs_per_request": prior.REPAIRS,
                             "attempts_by_provider": {engine: journal.caps[engine] for engine in ("claude", "codex")}}}
        super().__init__(root, config, verify, env)
        self.shard_journal = journal
        self.prefix_length = len(journal.rows)
        self.reserve = reserve

    def verify_journal(self):
        self.shard_journal.check()

    def persist(self):
        self.shard_journal.persist(self.prefix_length, self.root.name, self.entries)

    def run_attempt(self, arm, context, expected, pdf, projection, logical, attempt, command, prompt, input_hashes):
        qualifier = context.stage == "visual_verifier" and str(context.chunk_id).startswith("qualifiers:p")
        pages_used = sum(row["source_id"] == context.source_id and row["stage"] == "visual_verifier"
                         and str(row["chunk_id"]).startswith("qualifiers:p") for row in self.entries)
        if qualifier and (pages_used >= canary.PAGE_BUDGET or attempt > 1):
            raise LaunchBudget("optional qualifier page allowance exhausted")
        if attempt > 1 + self.plan["budget"]["max_repairs_per_request"]:
            raise ProviderFailure("retry and repair allowance exhausted")
        reserve = self.reserve.copy()
        for stage in ("analyze", "checker"):
            engine = mixed.MODELS[stage][0]
            reserve[engine] -= len({r["logical_request"] for r in self.entries if r["stage"] == stage})
            if stage == context.stage and attempt == 1:
                reserve[engine] -= 1
            reserve[engine] = max(0, reserve[engine])
        engine = mixed.MODELS[context.stage][0]
        self.shard_journal.check_capacity(engine, reserve)
        before = len(self.entries)
        # The transport normally treats attempt 2+ as parser repairs. After a
        # rate limit, the recorder may start again with the identical initial prompt.
        repeated_initial = (attempt > 1 and "rate_limit_wait_seconds" in self.entries[-1]
                            and any(row["stage"] == context.stage and row["logical_request"] == logical
                                    and row["attempt"] == 1 and row["prompt_sha256"] == mixed.sizing.sha_text(prompt)
                                    for row in self.entries))
        sizing_check = patch.object(mixed.sizing, "check_repair", lambda _prompt: None) if repeated_initial else nullcontext()
        try:
            with sizing_check:
                return super().run_attempt(arm, context, expected, pdf, projection, logical, attempt,
                                           command, prompt, input_hashes)
        except (prior.ComparisonError, ValueError, subprocess.TimeoutExpired) as error:
            if len(self.entries) == before or self.entries[-1]["pid"] is None:
                raise
            delay = rate_limited(error)
            if delay is not None:
                self.entries[-1]["rate_limit_wait_seconds"] = delay
                self.persist()
                failure = RateLimited("provider rate limited the request")
                failure.delay = delay
            else:
                failure = ProviderFailure("provider request failed")
            for attr in ("stdout", "stderr", "returncode"):
                if hasattr(error, attr):
                    setattr(failure, attr, getattr(error, attr))
            raise failure from error

    def call_parsed(self, arm, prompt_file, inputs, **options):
        initial = prior.CALL_PARSED
        try:
            with patch.object(prior, "CALL_PARSED", partial(retry_rate_limit, initial)):
                return super().call_parsed(arm, prompt_file, inputs, **options)
        except (ProviderFailure, LaunchBudget) as error:
            raise RuntimeError(str(error)) from error
        except prior.ComparisonError as error:
            if isinstance(error.__cause__, llm.LLMParseError):
                raise error.__cause__ from error
            cause = error.__cause__ if isinstance(error.__cause__, prior.ComparisonError) else error
            if str(cause) in REQUEST_SIZE_ERRORS:
                raise RuntimeError(str(cause)) from error
            raise


@contextmanager
def routed(dispatcher, prompt):
    engine, model, effort = mixed.MODELS["analyze"]
    call = partial(dispatcher.call_parsed, LAYOUT)
    provider_output = llm._provider_output

    def normalize_usage(engine, stdout, **options):
        brief, usage, cost, error = provider_output(engine, stdout, **options)
        if engine == "codex" and isinstance(usage, dict) and not any(usage.values()):
            usage = None
        return brief, usage, cost, error

    with (patch.dict(mixed.STAGES, {"analyze": (engine, model, effort, prompt)}),
          patch.object(canary.transport, "attest_codex",
                       lambda completed, model: task22.startup.codex_with_startup_notices(completed, model)[0]),
          patch.object(run, "call_parsed", call), patch.object(llm, "call_parsed", call),
          patch.object(llm, "_provider_output", normalize_usage),
          patch.object(llm, "CODEX_MODELS", (*llm.CODEX_MODELS, mixed.TERRA)),
          patch.object(llm, "_default_runner", prior.checker_control.forbidden_runner),
          patch.object(run, "_project_qualifier_page", lambda path, _page, _directory: path),
          patch.object(mixed, "TemporaryDirectory",
                       lambda *, prefix, dir: TemporaryDirectory(prefix=prefix, dir=dispatcher.root / "live"))):
        yield


def process_source(plan, source, position, root, journal, reserve, verify, env):
    work = root / "live" / LAYOUT / "work" / LAYOUT
    output = root / "live" / LAYOUT
    (root / "live" / "empty-cli-cwd").mkdir(parents=True, mode=0o700)
    mixed.verify_files(plan["source_pins"][position])
    failure = None
    try:
        frame, description, images, _ = materialize(plan, source, position, work)
    except prior.RecordingError:
        raise
    except (OSError, ValueError, RuntimeError) as error:
        # Publish the pipeline's typed ingest failure for this source.
        # Frozen input drift and recorder failures still stop dispatch.
        failure = error

    def snapshot(current, location, *, text_layout):
        require(current == source and location == work and text_layout == LAYOUT, "source snapshot route changed")
        if failure is not None:
            raise failure
        return frame

    dispatcher = Dispatcher(root, plan, verify, env, journal, [] if failure else [description],
                            {} if failure else {source.source_id: images}, reserve)
    context = RecordingContext(LAYOUT, output / "model-records", "run")
    prompt = Path(plan["prompt"])
    with routed(dispatcher, prompt), patch.object(run, "create_snapshot", snapshot):
        _, _, path = run.run_pipeline(sources=[source], run_id=LAYOUT, out_root=output, runner=dispatcher,
                                      analyze_prompt=prompt, checker_context=False, evidence_gate=True, context=context,
                                      text_layout=LAYOUT, **mixed.pipeline_settings())
    failed = verify_source_output(path, {source.source_id})
    return {"path": str(path), "pins": source_artifacts(path), "failed": bool(failed)}


def checkpoint(path, expected_sha, positions, sources):
    if not path.exists():
        return {"plan_sha256": expected_sha, "sources": {}}
    require(not path.is_symlink(), "shard checkpoint is a symbolic link")
    receipt = mixed.read_json(path)
    require(receipt["plan_sha256"] == expected_sha and set(receipt["sources"]) <= {str(i) for i in positions},
            "shard checkpoint belongs to a different plan")
    for index, entry in receipt["sources"].items():
        output = Path(entry["path"])
        require(output.resolve() == output and output.is_relative_to(path.parent),
                "source checkpoint is outside its shard")
        require(entry["pins"] == source_artifacts(output), "source checkpoint files changed")
        failed = verify_source_output(output, {sources[int(index)].source_id})
        require(entry["failed"] is bool(failed), "source checkpoint failure status changed")
    return receipt


def process_shard(plan, sources, shard, root, verify, env, *, process=process_source):
    positions = plan["shards"][shard]
    state_path = root / "output.json"
    receipt = checkpoint(state_path, plan_sha(plan), positions, sources)
    journal = Journal(root / "launches.json", plan["budgets"][shard])
    pending = [i for i in positions if str(i) not in receipt["sources"]]
    counts = Counter(codex=sum(requests(plan["geometry"][i])[0] for i in pending), claude=len(pending))
    for position in pending:
        source = sources[position]
        prefix = f"source-{position:03d}-attempt-"
        attempt = 1 + len(list((root / "work").glob(f"{prefix}*")))
        path = root / "work" / f"{prefix}{attempt:03d}"

        def verify_source():
            verify()
            mixed.verify_files(plan["source_pins"][position])

        result = process(plan, source, position, path, journal, counts.copy(), verify_source, env)
        receipt["sources"][str(position)] = result
        canary.trial.atomic_json(state_path, receipt)
        prior.sync_directory(root)
        counts["codex"] -= requests(plan["geometry"][position])[0]
        counts["claude"] -= 1
    return {"shard": shard, "sources": len(positions), "launches": len(journal.rows),
            "failed_sources": sum(entry["failed"] for entry in receipt["sources"].values())}


def final_inputs(plan, sources):
    files = {}
    current = plan_sha(plan)
    for name, positions in plan["shards"].items():
        state = checkpoint(ROOT / "runs" / name / "output.json", current, positions, sources)
        require(len(state["sources"]) == len(positions), "every shard must account for all its sources before reconciliation")
        for index, entry in state["sources"].items():
            files[int(index)] = Path(entry["path"]) / "output.csv"
    return [files[i] for i in range(1, 106)]


def batched_scope(groups, **options):
    # Exact-scope groups are disjoint. Preserve the original per-group result
    # order while keeping the full-batch request within the transport envelope.
    verdicts = {}
    start = 0
    while start < len(groups):
        end, rows = start, 0
        while end < len(groups) and (end == start or rows + len(groups[end]) <= 40):
            rows += len(groups[end])
            end += 1
        verdicts.update({start + i: value for i, value in ORIGINAL_SCOPE(groups[start:end], **options).items()})
        start = end
    return verdicts


ORIGINAL_SCOPE = reconcile.scope_verdicts


def finish_batch(plan, sources, root, verify, env):
    files = final_inputs(plan, sources)
    destination = root / "reconciled"
    existing = destination / "results.json"
    expected = {source.source_id for source in sources.values()}
    receipt_path = destination / "completion-receipt.json"
    require(not destination.is_symlink(), "saved full-batch destination is a symlink")
    if destination.exists():
        require(not existing.is_symlink() and not receipt_path.is_symlink(), "saved full-batch files are symlinks")
        require(existing.is_file() and receipt_path.is_file(), "saved full-batch completion receipt or results missing")
        try:
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            result_bytes = existing.read_bytes()
        except (ValueError, OSError) as exc:
            raise RuntimeError("invalid full-batch completion receipt") from exc
        result_digest = sha256(result_bytes).hexdigest()
        require(receipt == {"plan_sha256": plan_sha(plan), "results_sha256": result_digest},
                "saved full-batch completion receipt does not match plan or results")
        result = mixed.rc.load_results(result_bytes.decode("utf-8"))
        require({doc.source_id for doc in result.documents} | {failure.source_ref for failure in result.failures} == expected,
                "saved full-batch results do not cover the frozen scope")
        return {"results_sha256": result_digest}
    journal = Journal(root / "launches.json", {"total": FINAL_CAP, "codex": FINAL_CAP, "claude": 0})
    attempt = root / f"reconcile-attempt-{len(list(root.glob('reconcile-attempt-*'))) + 1:03d}"
    (attempt / "live" / "empty-cli-cwd").mkdir(parents=True, mode=0o700)
    dispatcher = Dispatcher(attempt, plan, verify, env, journal, [], {}, Counter())
    engine, model, effort = mixed.MODELS["reconcile_scope"]
    with routed(dispatcher, Path(plan["prompt"])), patch.object(reconcile, "scope_verdicts", batched_scope):
        result = reconcile.run_reconcile(files, near_leaf=True, qualifier_experiment=True, engine=engine, model=model,
                                         effort=effort, runner=dispatcher,
                                         context=RecordingContext("task31-full-batch", attempt / "model-records", "reconcile"))
    staged = attempt / "reconciled"
    reconcile.write_outputs(result, staged, files)
    validated = mixed.rc.load_results((staged / "results.json").read_text())
    require({doc.source_id for doc in validated.documents} | {failure.source_ref for failure in validated.failures} == expected,
            "full-batch results do not account for every frozen source")
    canary.trial.atomic_json(staged / "completion-receipt.json", {
        "plan_sha256": plan_sha(plan), "results_sha256": digest(staged / "results.json"),
    })
    prior.sync_directory(staged)
    staged.rename(destination)
    prior.sync_directory(root)
    return {"results_sha256": digest(existing), "launches": len(journal.rows)}


def dry_run(plan, sources, shard):
    probes = 0
    with TemporaryDirectory(prefix=f".{shard}-dry-run-", dir=ROOT) as directory:
        for i in plan["shards"][shard]:
            _, _, _, count = materialize(plan, sources[i], i, Path(directory) / str(i))
            probes += count
    return {"shard": shard, "sources": len(plan["shards"][shard]), "probed": probes, "launches": 0,
            "capacity": plan["budgets"][shard]}


def private_directory(path):
    path.mkdir(exist_ok=True, mode=0o700, parents=True)
    prior.private_root(path)


def round_worker(shard, run_shard, process_ids, start, result):
    with result:
        require(start.wait(30), "round workers did not all start")
        result.send(run_shard(shard, tuple(str(pid) for pid in process_ids)))


def run_round(round_id, run_shard):
    names = ROUNDS[round_id]
    context = multiprocessing.get_context("fork")
    process_ids = context.Array("i", len(names))
    start = context.Event()
    workers = {}
    with ExitStack() as receivers:
        try:
            for i, name in enumerate(names):
                receive, send = context.Pipe(duplex=False)
                receivers.enter_context(receive)
                with send:
                    process = context.Process(target=round_worker, args=(name, run_shard, process_ids, start, send))
                    process.start()
                    workers[name] = (process, receive)
                    process_ids[i] = process.pid
            start.set()
        finally:
            if not start.is_set():
                for process, _ in workers.values():
                    process.terminate()
            for process, _ in workers.values():
                process.join()
        failed = [name for name, (process, _) in workers.items() if process.exitcode != 0]
        require(not failed, f"round {round_id} failed in shards: {', '.join(failed)}")
        # Each worker sends one small summary, with detailed state on disk.
        reports = {name: receive.recv() for name, (_, receive) in workers.items()}
    return {"round": round_id, "shards": reports, "launches": sum(row["launches"] for row in reports.values())}


def live(plan, sources, shard, expected, *, round_id=None):
    current = plan_sha(plan)
    require(current == expected, "the supplied launch plan hash differs")
    approval_path = ROOT / "authorization.json"
    prior.private_root(ROOT)
    require(approval_path.is_file(), "live dispatch requires separate owner authorization for this exact plan")
    approval_sha = digest(approval_path)
    approval = read_private(approval_path, approval_sha)
    require(approval == {"plan_sha256": current, "owner_approved": True, "incremental_spend_usd": 0},
            "live dispatch requires separate owner authorization for this exact plan")
    with prior.dispatch_lock(ROOT.parent):
        env = task22.provider_environment()

        def prepare(name):
            root = ROOT / "runs" / name if name else ROOT / "final"
            private_directory(root)
            billing_root = root / "billing"
            private_directory(billing_root)
            billing, identity = task22.preflight(billing_root, plan, current, approval_sha, env)
            pins = {**plan["pins"], **billing, str(approval_path): approval_sha}

            def verify():
                mixed.verify_files(pins)
                task22.local_provider_check(plan, env, identity)

            verify()
            return root, verify

        if round_id is not None:
            prepared = {name: prepare(name) for name in ROUNDS[round_id]}
            check = prior.checker_control.check_concurrency

            def run_shard(name, approved_parents):
                root, verify = prepared[name]
                with patch.object(prior.checker_control, "check_concurrency",
                                  partial(check, approved_parents=approved_parents)):
                    return process_shard(plan, sources, name, root, verify, env)

            return run_round(round_id, run_shard)

        root, verify = prepare(shard)
        return process_shard(plan, sources, shard, root, verify, env) if shard else finish_batch(plan, sources, root, verify, env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    unit = parser.add_mutually_exclusive_group(required=True)
    unit.add_argument("--shard", choices=SHARDS)
    unit.add_argument("--round", type=int, choices=ROUNDS)
    unit.add_argument("--reconcile", action="store_true")
    unit.add_argument("--plan", action="store_true")
    parser.add_argument("--live-plan-sha256", help="dispatch only with separate owner authorization")
    args = parser.parse_args()
    os.umask(0o077)
    plan, sources = build_plan()
    current = plan_sha(plan)
    if args.plan:
        report = {"shards": plan["shards"], "capacity": plan["budgets"], "total_cap": plan["total_cap"],
                  "final_cap": FINAL_CAP, "launches": 0}
    elif args.live_plan_sha256:
        report = live(plan, sources, args.shard, args.live_plan_sha256, round_id=args.round)
    elif args.shard:
        private_directory(ROOT)
        report = dry_run(plan, sources, args.shard)
    elif args.round is not None:
        private_directory(ROOT)
        report = run_round(args.round, lambda name, _: dry_run(plan, sources, name))
    else:
        report = {"source_outputs": len(final_inputs(plan, sources)), "launches": 0}
    print(json.dumps({"plan_sha256": current, **report}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
