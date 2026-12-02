"""Build and verify the offline Task 22 comparison package."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import chdir
from dataclasses import replace
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import compare_task21_mixed as mixed, task22_analyze_prompt as evidence, task21_mixed_transport as transport

task21, task20, sizing, prior = mixed.task21, mixed.task20, mixed.sizing, mixed.prior
digest, require = mixed.digest, mixed.require
LAYOUT = mixed.TREATMENT
ARMS = ("control", "treatment")
ROOT = sizing.PRIVATE / "task22/20261202-30k-evidence-selection-v3"
TASK21_MIXED_SHA = "fd117d2a6595444f4353f93b756dadb113649f96f849867975cd038fbd1d4a5c"
AUDIT_SHA = "c101582a4739b16e58bfe4f19e4b1702b447ae6ac09de37eadf0e16d4429fda7"
SEED = "marketsrecon-task22-q4-2026-evidence-v1"
BAND_EDGES = (8_000, 20_000, 30_000, 40_000, 60_000, 80_000)
QUOTAS = (0, 1, 0, 2, 1, 2, 0)
PLAN = "comparison-plan.json"
DRY_RUN = "offline-sizing.json"
RUBRIC = "blinded-adjudication-rubric.md"
APPROVAL = "approval-packet.md"
SELECTED = "sources.csv"
ROUTING = Path("coordinator/runtime-routing.json")
PER_ARM_CAPS = {"claude": 20, "codex": 52}
COMBINED_CAP = 144
PROBE_CASES = ("initial", "full_ledger", "full_ledger_and_repair")

SCORE_RULES = """
## Source reference before model output

Independently read each frozen Markdown snapshot and all selected physical PDF
pages. Before seeing any output, freeze qualifying important current calls with
exact taxonomy leaf, view, scope, material conditions, horizon and source
locator. Include qualification-bearing calls and preserve supported long-source
anchors. Retain unresolved judgments. Two independent readers prepare the
reference and a third resolves conflicts before the coordinator receives both
arms. Count misses common to both arms on this bounded source reference. Report
coverage and any material findings outside the supplied page scope separately.
The historical protected sources are a separate safety check and contribute
zero held-out rows or new launches.

## Phase A - Blind final-row support

Review the union of both validated, reconciled final-output files. Hide arm
labels, flags, scores, checker verdicts and notes, reconciliation notes, output
IDs, chunk boundaries, run paths and reason-triggered dimensions. Only the
coordinator holds the crosswalk and structured review reasons. Apply the
source-support rubric to each evidence version. Record each supporting
passage separately and have a third reader adjudicate disputes while blinded.
Freeze both reviewers' labels and the adjudicated support and passage
selection before preparing the Phase B packet.

## Phase B - Blind review warrant

After Phase A locks, the coordinator matches equivalent claims one-to-one by
house, exact taxonomy leaf, view, scope and horizon. Translate triggered
review reasons into neutral questions about stance, scope, horizon, material
qualifiers, grounding and conflicts. Present the union of those questions
symmetrically to both versions of each eligible paired claim. Include unflagged
control rows and evidence versions with the same question wording without
identifying their selection, pair, arm or flag. Keep machine reasons and
trigger identities with the coordinator.

For each retained secondary passage independently label whether it grounds
the call, supplies a material qualification, repeats support, gives only
weak or irrelevant support, conflicts with the call, or is unresolved, with
source locators. Judge whether the source warrants review using the exact
retained material in its original context. Separate genuine source conflicts
or uncertainty from evidence deficiencies. Keep operational reasons such as
missing judgments, processing failures and unresolved reconciliation separate.
Two readers label independently and a third adjudicates disagreements while
blinded. Freeze all labels before exposing flags or arm mapping.

## Paired scoring

Count a removed flag as avoidable savings only on a retained, supported
equivalent claim with an evidence-fixable review reason and no independently
warranted unresolved issue or operational reason that independently warrants
review. Apply the same rule to a new avoidable flag and
report both directions by source. A missing claim, weaker claim, ambiguous
match or legitimately cleared conflict contributes zero avoidable savings.
Trace flags through authoritative structured review reasons. Judge actual
review status, including strong review, and report unflagged unsupported
outputs and the capture of source-warranted issues.

## Acceptance gates

Require strictly fewer avoidable review flags on comparable supported claims
and no increase in total flags. Require no decrease in supported final calls,
supported calls with retained evidence from more than 60,000 snapshot
characters, or capture of genuine review-worthy issues. Require no increase in
unsupported, unflagged unsupported or unresolved final rows, and no lost
confirmed high-priority pre-output source anchor. Publish per-source counts,
unmatched claims and sensitivity to unresolved labels. An unresolved comparison
that could change the decision is inconclusive. Incomplete arms, exceeded caps
and unavailable receipts also give no quality decision.
"""
RUBRIC_TEXT = task20.review.RUBRIC + SCORE_RULES


def band(chars):
    return sum(chars > edge for edge in BAND_EDGES)


def same_source(current, previous):
    keys, words, _, _ = current
    other, other_words, _, _ = previous
    if any(value and value == other[key] for key, value in keys.items()):
        return True
    return bool(words and other_words and 100 * len(words & other_words) >= 85 * len(words | other_words))


def selection(sources, frame, excluded):
    """Rank before source labels and prior outcomes enter the experiment."""
    selected, firms = set(), set()
    for index, quota in reversed(list(enumerate(QUOTAS))):
        ranked = sorted(
            (row for row in sources if row.source_id not in excluded and band(frame[row.source_id][2]) == index),
            key=lambda row: sha256(f"{SEED}\0{row.source_id}".encode()).digest(),
        )
        require(len(ranked) >= quota, "a held-out length band cannot fill its frozen quota")
        for _ in range(quota):
            position = next((i for i, row in enumerate(ranked)
                             if task20.reconcile.normalize_firm(row.firm) not in firms), 0)
            source = ranked.pop(position)
            selected.add(source.source_id)
            firms.add(task20.reconcile.normalize_firm(source.firm))
    require(len(firms) == sum(QUOTAS), "the frozen sample requires six distinct normalized firms")
    return [row for row in sources if row.source_id in selected]


def historical_exclusions(frame, task20_plan):
    """Use input identities from earlier trials, without using their outcomes."""
    poc = task20.REPO.parent / "poc"
    qv3_root = poc / "client-runs/runs-23102026-16rows"
    intake_path = qv3_root / "intake-manifest.json"
    qv3 = mixed.read_json(intake_path)["sources"]
    require(len(qv3) == 16, "historical qv3 intake count differs")
    intake_hashes = {"markdown_sha256": {r["markdown"]["sha256"] for r in qv3},
                     "pdf_sha256": {r["pdf"]["sha256"] for r in qv3}}
    history = {}
    pins = {str(intake_path): digest(intake_path)}
    with chdir(poc):
        _, qv3_pins, history["qv3"] = sizing.load_frame(qv3_root / "md-sources-15.csv", 15)
    pins.update(qv3_pins)
    history["task20_and_task21"] = {r["source_id"]: frame[r["source_id"]] for r in task20_plan["selected_sources"]}
    histories = (
        ("task14_and_task17", sizing.HISTORICAL_FRAMES[0], 6),
        ("task18", sizing.HISTORICAL_FRAMES[1], 2),
        ("task04_corrected", sizing.PRIVATE / "task04/20261028-corrected01/sources.csv", 4),
        ("task14_followup", sizing.PRIVATE / "task14/2026-11-27-v2/sources.csv", 6),
    )
    for name, path, count in histories:
        _, historical_pins, history[name] = sizing.load_frame(path, count)
        pins.update(historical_pins)
    require(pins[str(sizing.HISTORICAL_FRAMES[0])] == prior.checker_control.HISTORICAL_HASHES["sources.csv"],
            "the original Task 14 and Task 17 source list differs")
    task16_dir = sizing.PRIVATE / "pdf-inventory-coverage/2026-11-30"
    manifests = list(task16_dir.glob("*-manifest.json"))
    require(len(manifests) == 1, "the Task 16 development inventory manifest is unavailable")
    pairs_path = manifests[0]
    pairs = [row for row in mixed.read_json(pairs_path)["pairs"] if row["split"] == "development"]
    require(len(pairs) == 20, "the Task 16 development cohort differs")
    pins[str(pairs_path)] = digest(pairs_path)
    development = {"markdown_sha256": {r["md_sha256"] for r in pairs},
                   "pdf_sha256": {r["pdf_sha256"] for r in pairs}}
    matches = {}
    for source_id, row in frame.items():
        reasons = [name for name, rows in history.items() if any(same_source(row, old) for old in rows.values())]
        if any(row[0][key] in hashes for key, hashes in intake_hashes.items()):
            reasons.append("qv3_intake_hash")
        if any(row[0][key] in hashes for key, hashes in development.items()):
            reasons.append("task16_development_hash")
        if reasons:
            matches[source_id] = reasons
    return matches, pins


def load_study():
    mixed_path = mixed.ROOT / mixed.PLAN
    audit_path = task21.CANONICAL_ROOT / task20.AUDIT
    mixed_plan = mixed.read_pinned(mixed_path, TASK21_MIXED_SHA)
    reference = mixed.read_pinned(task21.REFERENCE_PLAN, task21.REFERENCE_SHA256)
    audit = mixed.read_pinned(audit_path, AUDIT_SHA)
    sources, pins, frame = sizing.load_frame(sizing.FRAME, 105)
    physical = {row["source_id"]: row for row in audit["sources"]}
    require(len(physical) == len(sources) and set(physical) == set(frame)
            and pins[str(sizing.FRAME)] == audit["source_list_sha256"]
            and all(reference["input_files"].get(path) == sha for path, sha in pins.items()),
            "Task 21 sizing and the Task 13 source frame differ")
    for source_id, (identity, _, chars, byte_count) in frame.items():
        old = physical[source_id]
        shape = old["arms"][LAYOUT]["analyze"]
        require((shape["text_snapshot_sha256"], shape["pdf_sha256"], old["rendered_chars"], old["rendered_utf8_bytes"])
                == (identity["text_sha256"], identity["pdf_sha256"], chars, byte_count),
                "frozen identity, snapshot lengths or PDF hash differs")
    excluded, historical_pins = historical_exclusions(frame, reference)
    selected = selection(sources, frame, excluded)
    eligible_bands = Counter(band(frame[row.source_id][2]) for row in sources if row.source_id not in excluded)
    source_rows = [task20.source_row(row, frame[row.source_id], pins) for row in selected]
    archived_plans = {str(mixed_path): TASK21_MIXED_SHA, str(task21.REFERENCE_PLAN): task21.REFERENCE_SHA256,
                      str(audit_path): AUDIT_SHA}
    return {
        "prior_mixed_plan": mixed_plan,
        "prior_sizing": physical,
        "archived_output": audit["archival_sizing_observations"],
        "selected": selected,
        "selected_rows": source_rows,
        "exclusions": excluded,
        "eligible_bands": [eligible_bands[i] for i in range(len(QUOTAS))],
        "input_pins": pins | historical_pins | archived_plans,
    }


def profile(old, frozen_prompt):
    stages = {arm: mixed.stage_settings() for arm in ARMS}
    require(stages["control"] == old["stage_settings"]
            and stages["control"]["analyze"]["prompt_sha256"] == evidence.BASELINE_SHA256
            and digest(mixed.run.CONVENTIONS_FILE) == old["conventions_sha256"],
            "Task 21 model, base prompt or convention pins differ")
    stages["treatment"]["analyze"]["prompt_sha256"] = evidence.verify_analyze_prompt(frozen_prompt)
    binaries = {engine: Path(old["tool_paths"][engine]) for engine in PER_ARM_CAPS}
    render_versions = {name: version(name) for name in ("pypdfium2", "Pillow")}
    require(transport.transport_profile(binaries, mixed.STAGES) == old["transport"]
            and render_versions == old["render_library_versions"] and mixed.BILLING == old["billing"]
            and mixed.provenance.file_hashes() == old["product_files"],
            "Task 21 CLI transport, libraries, billing policy or product bytes differ")
    new_scripts = (Path(__file__), Path(evidence.__file__), evidence.EVIDENCE_RULE)
    script_pins = old["comparison_files"] | {str(path.resolve()): digest(path) for path in new_scripts}
    mixed.verify_files(script_pins | old["tool_sha256"])
    return {
        "stage_settings": stages, "transport": old["transport"], "policy": old["policy"], "billing": old["billing"],
        "tool_paths": old["tool_paths"], "tool_sha256": old["tool_sha256"], "render_library_versions": render_versions,
        "conventions_sha256": old["conventions_sha256"], "product_files": old["product_files"],
        "comparison_files": script_pins,
    }


def input_geometry(description):
    """Drop prompt probes and destination-dependent paths from a source comparison."""
    return {
        **{key: value for key, value in description.items() if key not in {"pdf_work_path", "chunks"}},
        "chunks": [{k: v for k, v in row.items() if k not in {"chunk_content_sha256", "request_probes"}}
                   for row in description["chunks"]],
    }


def runtime_routing(root):
    """Keep model-visible run paths neutral and the role mapping private."""
    alias = {arm: sha256(f"{SEED}:runtime:v2:{i}".encode()).hexdigest()[:16] for i, arm in enumerate(ARMS)}
    return {"root_by_arm": {arm: str(root / "runs" / name) for arm, name in alias.items()},
            "native_pdf_route": "shared canonical original path"}


def shared_pdf_input(frame):
    """Use the same read-only original PDF path in each arm's model request."""
    path = frame.source.pdf_path.resolve(strict=True)
    require(path.is_file() and digest(path) == digest(frame.pdf_native_path),
            "materialized PDF differs from the frozen original")
    chunks = [replace(chunk, source_path=path) if mixed.run._reads_pdf_pages(frame, chunk) else chunk
              for chunk in frame.chunks]
    return replace(frame, pdf_native_path=path, chunks=chunks)


def describe_inputs(frame):
    """Describe the shared inputs consumed by the paired mixed dispatchers."""
    chunks = []
    for chunk in frame.chunks:
        visual = mixed.run._reads_pdf_pages(frame, chunk)
        chunks.append({
            "chunk_id": chunk.chunk_id, "kind": chunk.kind, "locator": chunk.locator,
            "physical_pages": list(chunk.pages) if visual else [],
            "input_sha256": digest(chunk.source_path),
            "chunk_content_sha256": sizing.sha_text(mixed.run._chunk_content(frame, chunk)),
            "current_range": None if visual else [chunk.char_start, chunk.char_end],
        })
    return {
        "source_id": frame.source.source_id, "date": frame.source.date,
        "text_snapshot_sha256": digest(frame.snapshot_text_path),
        "pdf_snapshot_sha256": digest(frame.pdf_snapshot_text_path),
        "pdf_sha256": digest(frame.pdf_native_path), "pdf_work_path": str(frame.pdf_native_path),
        "physical_page_count": frame.pdf_page_count, "selected_physical_pages": list(frame.flagged_pages),
        "scrambled_physical_pages": list(frame.pdf_scrambled_pages),
        "ocr_physical_pages": list(frame.pdf_ocr_pages), "chunks": chunks,
    }


def review_probes(frame, description, root, old):
    counts = [int(n) for n in old["checker_probes"]]
    expected = next((n for n in counts if n != sizing.CHECKER_CANDIDATES), sizing.CHECKER_CANDIDATES)
    return sizing.describe_checker(frame, description, root, LAYOUT, expected)


def measure(study, root, frozen_prompt, routing):
    """Use normal ingest, exact Task 21 routes, and local PDF tools only."""
    image_root = root / "pinned-page-images"
    image_root.mkdir(mode=0o700)
    frames = {arm: [] for arm in ARMS}
    probes, images = {}, {}
    common, control_template = sizing.analyze_template()
    templates = {"control": control_template, "treatment": frozen_prompt.read_text(encoding="utf-8")}
    delta_bytes = len(evidence.EVIDENCE_RULE.read_bytes())
    with (task21.experiment_profile(), sizing.offline() as calls,
          TemporaryDirectory(prefix=".ingest-", dir=root) as scratch):
        for source in study["selected"]:
            source_id = source.source_id
            old = study["prior_sizing"][source_id]["arms"][LAYOUT]
            frame = shared_pdf_input(mixed.ingest.create_snapshot(source, Path(scratch), text_layout=LAYOUT))
            expected = input_geometry(old["analyze"])
            description = describe_inputs(frame)
            require(input_geometry(description) == expected,
                    "rendered text, 30k ranges or PDF scope differs from the prior 105-source freeze")
            pages = expected["selected_physical_pages"]
            pinned = images[source_id] = transport.render_pages(frame.pdf_native_path, pages, image_root / source_id)
            require(set(pinned) == {str(page) for page in pages}, "Codex PNGs differ from the selected physical scope")
            for item in pinned.values():
                Path(item["path"]).chmod(0o600)
            probes[source_id] = {}
            for arm, template in templates.items():
                arm_root = Path(routing["root_by_arm"][arm])
                frames[arm].append(description)
                probes[source_id][arm] = {
                    "codex_analyze": mixed.analyze_probes(source, frame, description, pinned, common, template),
                    "claude_checker": review_probes(frame, description, arm_root, old),
                }
            for control, treatment in zip(*(probes[source_id][arm]["codex_analyze"] for arm in ARMS), strict=True):
                require((control["chunk_id"], control["physical_pages"]) == (treatment["chunk_id"], treatment["physical_pages"])
                        and all(treatment[case]["stdin_bytes"] - control[case]["stdin_bytes"] == delta_bytes
                                for case in PROBE_CASES), "paired analyze transport differs outside the evidence insertion")
            require(probes[source_id]["control"]["claude_checker"] == probes[source_id]["treatment"]["claude_checker"],
                    "paired checker routing sizes differ")
    text_ranges = [chunk["current_range"] for frame in frames["control"] for chunk in frame["chunks"]
                   if chunk["current_range"] is not None]
    text_max = max(end - start for start, end in text_ranges)
    stress = {}
    for arm in ARMS:
        checks = [item["full_ledger_and_repair"]["fits"] for source in probes.values() for item in source[arm]["codex_analyze"]]
        stress[arm] = {"probes": len(checks), "oversize": checks.count(False)}
    return frames, images, {
        "model_launches": 0, "offline_subprocesses": dict(calls), "sources": probes,
        "maximum_part_chars": text_max, "codex_repair_stress": stress,
        "text_output_estimates_both_arms": sizing.stress_output(text_max, study["archived_output"]),
        "historical_visual_output_observation": study["archived_output"]["analyze"]["visual"],
    }


def budget(frames):
    envelope = task20.budget(frames)
    attempts = {}
    for arm in ARMS:
        old = envelope["arms"][arm]
        require(old["logical_requests"]["analyze"] <= PER_ARM_CAPS["codex"]
                and old["logical_requests"]["checker"] <= PER_ARM_CAPS["claude"],
                "mandatory requests exceed the proposed provider ceiling")
        attempts[arm] = {
            "logical_requests": old["logical_requests"],
            "attempts_by_stage": old["attempts_by_stage"],
            "worst_case_stage_envelope": old["launch_limit"],
            "initial_analyze_plus_max_checker": old["expected_mandatory_initial_launches"],
            "launch_limit": sum(PER_ARM_CAPS.values()),
            "attempts_by_provider": PER_ARM_CAPS,
        }
    require(sum(item["launch_limit"] for item in attempts.values()) == COMBINED_CAP,
            "per-arm and combined dispatch ceilings differ")
    return {"arms": attempts, "combined_launch_limit": COMBINED_CAP,
            "attempts_by_provider": {engine: len(ARMS) * cap for engine, cap in PER_ARM_CAPS.items()},
            "max_repairs_per_request": envelope["max_repairs_per_request"]}


def dispatcher_input(plan, routing, arm):
    """Map a frozen arm into the Task 21 single-arm dispatcher's input schema."""
    limits = plan["budget"]["arms"][arm]
    stages = plan["stage_settings"][arm]
    config = {key: plan[key] for key in ("transport", "tool_paths", "image_pins")}
    config.update({
        "cli_binary": plan["tool_paths"]["claude"], "stage_settings": stages,
        "arm_sources": {LAYOUT: plan["arm_sources"][arm]},
        "budget": {
            "arms": {LAYOUT: limits},
            "combined_launch_limit": limits["launch_limit"],
            "attempts_by_provider": limits["attempts_by_provider"],
            "max_repairs_per_request": plan["budget"]["max_repairs_per_request"],
        },
    })
    prompt = plan["baseline_prompt"] if arm == "control" else plan["treatment_prompt"]
    return Path(routing["root_by_arm"][arm]), Path(prompt), config


def coverage(frames):
    chapters = [chunk for row in frames for chunk in row["chunks"]]
    return {"sources": len(frames), "text_analyses": sum(not row["physical_pages"] for row in chapters),
            "pdf_analyses": sum(bool(row["physical_pages"]) for row in chapters),
            "selected_pdf_pages": sum(len(row["selected_physical_pages"]) for row in frames),
            "physical_pdf_pages": sum(row["physical_page_count"] for row in frames)}


def write_private(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(value)
    path.chmod(0o600)


def packet(plan, plan_sha):
    counts = plan["coverage"]
    stress = plan["codex_repair_stress"]
    stage_lines = "\n".join(f"| {name} | {control['engine']} | `{control['model']}` | {control['effort']} |"
                            for name, control in sorted(plan["stage_settings"]["control"].items()))
    return f"""# Task 22 proposed live comparison

Two fresh 30,000-character arms use the same {counts['sources']} held-out sources,
ordered Markdown/PDF pairs, taxonomy, conventions, staged model settings and
review rules. The treatment adds one extraction evidence-selection block.

- Plan SHA-256 `{plan_sha}`
- Private destination `{plan['private_root']}`
- Exact ordered input pairs are listed privately in `{Path(plan['private_root']) / SELECTED}`.
- Scope per arm is {counts['text_analyses']} text analyses, {counts['pdf_analyses']} PDF analyses and
  {counts['selected_pdf_pages']} of {counts['physical_pdf_pages']} physical PDF pages. A source with candidates can
  require one initial checker call.
- Request at most 144 combined launches, with at most 72 per arm, 52 Codex
  and 20 Claude per arm, and two parser repairs per logical request. The stage
  ceilings and the lower global and provider ceilings all apply. The trial
  requires both arms to finish within every ceiling.
- The deliberately largest escaped repair plus a capped ledger exceeded the
  Codex context guard on {stress['control']['oversize']} of {stress['control']['probes']} control analyze probes
  and {stress['treatment']['oversize']} of {stress['treatment']['probes']} treatment analyze probes.
  An actual repair must pass the unchanged escaped-payload and context guards
  before dispatch. A guard rejection stops the trial without a quality result.
- Request US$0 incremental spend on the original first-party subscriptions.
  Both credit features must be disabled. Paid API fallback is prohibited.
- The approved operator must verify the same provider and runtime scope, no
  concurrent live run, the exact input and artifact hashes, and source-only
  references frozen before outputs are visible.
- The blind gate requires fewer avoidable flags on retained supported claims,
  preservation of valid and long-supported output, and no degradation in
  unsupported outputs, total flags or capture of warranted review.

| Stage | Engine | Model | Effort |
| --- | --- | --- | --- |
{stage_lines}

Offline preparation used zero model launches. A new explicit authorization
must bind this plan digest, destination, provider and stage limits and the
US$0 ceiling before a live comparison can start.
"""


def build_plan(root):
    root = prior.private_root(root)
    require(not any(root.iterdir()), "planning requires an empty owner-only directory")
    study = load_study()
    routing = runtime_routing(root)
    routing_path = root / ROUTING
    routing_path.parent.mkdir(mode=0o700)
    mixed.atomic_json(routing_path, routing)
    prompt_directory = routing_path.parent / "prompt"
    prompt_directory.mkdir(mode=0o700)
    frozen_prompt = evidence.materialize_analyze_prompt(prompt_directory)
    frozen_prompt.chmod(0o600)
    settings = profile(study["prior_mixed_plan"], frozen_prompt)
    frames, images, dry_run = measure(study, root, frozen_prompt, routing)
    caps = budget(frames)
    counts = coverage(frames["control"])
    require(counts == coverage(frames["treatment"]), "the paired source or PDF coverage differs")
    task20.publish_sources(root / SELECTED, study["selected_rows"])
    (root / SELECTED).chmod(0o600)
    write_private(root / RUBRIC, RUBRIC_TEXT)
    mixed.atomic_json(root / DRY_RUN, dry_run)
    artifacts = (root / SELECTED, root / RUBRIC, root / DRY_RUN, frozen_prompt, routing_path)
    plan = {
        "schema_version": 2, "private_root": str(root), "arm_order": list(ARMS),
        "comparison": "fresh Task 21 mixed-provider 30k vs the same 30k with one analyze prompt insertion",
        "text_layout": LAYOUT, "target_chars": task21.TEXT_TARGET_CHARS, "maximum_chars": task21.TEXT_MAX_CHARS,
        "baseline_prompt": str(evidence.BASELINE_PROMPT), "treatment_prompt": str(frozen_prompt),
        "selection": {"seed": SEED, "inclusive_upper_band_edges": list(BAND_EDGES), "sample_quotas": list(QUOTAS),
                      "eligible_per_band": study["eligible_bands"], "exclusions_by_source_id": study["exclusions"],
                      "order": "descending bands, seed/NUL/source ID SHA-256, unused firm preferred, source-list run order"},
        "selected_sources": study["selected_rows"], "input_files": study["input_pins"],
        "arm_sources": frames, "image_pins": images, "coverage": counts, "budget": caps,
        "codex_repair_stress": dry_run["codex_repair_stress"],
        "runtime_routing": str(routing_path),
        "reference_lock": "Source-only labels and adjudication must be frozen privately before output inspection.",
        "model_launches_in_plan": 0, "provider_preflight_calls_in_plan": 0,
        "artifacts": {str(path): digest(path) for path in artifacts},
        **settings,
    }
    mixed.atomic_json(root / PLAN, plan)
    write_private(root / APPROVAL, packet(plan, digest(root / PLAN)))
    return plan


def verify_plan(root, plan_sha):
    root = prior.private_root(root)
    plan = mixed.read_pinned(root / PLAN, plan_sha)
    require(plan["schema_version"] == 2 and plan["private_root"] == str(root)
            and plan["arm_order"] == list(ARMS) and plan["text_layout"] == LAYOUT
            and plan["target_chars"] == task21.TEXT_TARGET_CHARS and plan["maximum_chars"] == task21.TEXT_MAX_CHARS
            and plan["model_launches_in_plan"] == plan["provider_preflight_calls_in_plan"] == 0,
            "comparison identity, layout or offline status differs")
    study = load_study()
    routing_path = root / ROUTING
    require(plan["runtime_routing"] == str(routing_path), "runtime routing receipt path differs")
    routing = mixed.read_pinned(routing_path, plan["artifacts"][str(routing_path)])
    require(routing == runtime_routing(root), "frozen neutral routing differs")
    expected_prompt = routing_path.parent / "prompt" / evidence.BASELINE_PROMPT.name
    require(plan["baseline_prompt"] == str(evidence.BASELINE_PROMPT) and plan["treatment_prompt"] == str(expected_prompt),
            "control or treatment path differs")
    require(all(plan[key] == value for key, value in profile(study["prior_mixed_plan"], expected_prompt).items()),
            "frozen provider, prompts, runtime or transport differs")
    recorded = plan["selection"]
    require(recorded["seed"] == SEED and recorded["inclusive_upper_band_edges"] == list(BAND_EDGES)
            and recorded["sample_quotas"] == list(QUOTAS)
            and recorded["eligible_per_band"] == study["eligible_bands"]
            and recorded["exclusions_by_source_id"] == study["exclusions"]
            and plan["input_files"] == study["input_pins"] and plan["selected_sources"] == study["selected_rows"],
            "recomputed exclusions, sample or source bytes differ")
    expected = [input_geometry(study["prior_sizing"][row["source_id"]]["arms"][LAYOUT]["analyze"])
                for row in plan["selected_sources"]]
    require(all([input_geometry(row) for row in plan["arm_sources"][arm]] == expected for arm in ARMS)
            and plan["arm_sources"]["control"] == plan["arm_sources"]["treatment"]
            and [row["pdf_work_path"] for row in plan["arm_sources"]["control"]]
            == [row["pdf"]["path"] for row in plan["selected_sources"]]
            and all(coverage(plan["arm_sources"][arm]) == plan["coverage"] for arm in ARMS)
            and budget(plan["arm_sources"]) == plan["budget"], "arm geometry or dispatch ceilings differ")
    dry_run_path = root / DRY_RUN
    dry_run = mixed.read_pinned(dry_run_path, plan["artifacts"][str(dry_run_path)])
    require(dry_run["codex_repair_stress"] == plan["codex_repair_stress"], "repair sizing disclosure differs")
    image_pins = {}
    for row in expected:
        source_id = row["source_id"]
        pages = row["selected_physical_pages"]
        images = plan["image_pins"][source_id]
        require(set(images) == {str(page) for page in pages}, "rendered page scope differs")
        for page in pages:
            item = images[str(page)]
            path = root / "pinned-page-images" / source_id / f"physical-page-{page:04d}.png"
            require(path.is_file() and path.resolve() == path and item["path"] == str(path)
                    and path.stat().st_size == item["bytes"] and max(item["width"], item["height"]) <= transport.CODEX_IMAGE_MAX_PIXELS,
                    "rendered page attestation differs")
            image_pins[str(path)] = item["sha256"]
    mixed.verify_files(plan["artifacts"] | image_pins)
    require((root / RUBRIC).read_text(encoding="utf-8") == RUBRIC_TEXT
            and (root / APPROVAL).read_text(encoding="utf-8") == packet(plan, plan_sha),
            "blinded rubric or approval packet differs")
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "verify"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--plan-sha256")
    args = parser.parse_args(argv)
    try:
        if args.mode == "plan":
            require(args.plan_sha256 is None, "planning does not take an existing digest")
            plan = build_plan(args.root)
        else:
            require(args.plan_sha256 and len(args.plan_sha256) == 64, "verification requires a frozen plan digest")
            plan = verify_plan(args.root, args.plan_sha256)
        print(json.dumps({"plan_sha256": digest(args.root / PLAN), "coverage": plan["coverage"],
                          "eligible_per_band": plan["selection"]["eligible_per_band"],
                          "combined_launch_ceiling": plan["budget"]["combined_launch_limit"], "model_launches": 0}))
    except (prior.ComparisonError, OSError, ValueError, KeyError, TypeError) as error:
        print(f"Task 22 offline {args.mode} failed ({type(error).__name__}).", file=sys.stderr)
        if isinstance(error, prior.ComparisonError):
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
