"""Freeze and operate the one-use, four-arm Task 28 qualifier trial."""

from __future__ import annotations

import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import run_task24_qualifier_pilot as task24
from marketsrecon.resources import PROMPTS_DIR
from marketsrecon.schemas import VALID_VIEWS
from marketsrecon.taxonomy import load_taxonomy

task23 = task24.task23
task22, frozen, mixed, prior, sizing, transport = (
    task24.task22, task24.frozen, task24.mixed, task24.prior, task24.sizing, task24.transport,
)
digest, require, atomic_json = task24.digest, task24.require, task24.atomic_json
REPO = Path(__file__).resolve().parents[1]
PROJECT = Path("/Users/nikhil/Documents/nik-coding/marketsRecon/product")
PRIVATE = PROJECT.parent / "private-controls"
FRAME = PROJECT.parent / "pre-build/Q4_2026_rendered/sources.csv"
TASK18_ROOT = PRIVATE / "task18/20261201-chunk-layout-comparison-v1"
TASK20_REFERENCE_PLAN = PRIVATE / "task20/20261202-whole-document-comparison-v1" / frozen.task20.PLAN
TASK21_ROOT = PRIVATE / "task21/20261202-30k-chunking-comparison-v1"
TASK22_ROOT = PRIVATE / "task22/20261202-30k-evidence-selection-v3"
TASK23_ROOT = PRIVATE / "task23/20261202-30k-review-savings-v1"
TASK24_ROOT = PRIVATE / "task24/20261203-qualifier-slot-pilot-v1"
TASK24_SCOPE_SHA = "fff03c8535b4e80df8ade1926a234eb2e557cf07cee8ea24202d471630f727c8"
TASK24_LAUNCHER_SHA = "dc219dd8d962666d4d41f69a2287c89506c798b949c570d092272c320d4ec582"
ROOT = PRIVATE / "task28/20261203-replicated-qualifier-trial-v2"
BRIEF = REPO / "tasks/28-replicated-qualifier-trial.md"
SEED = "marketsrecon-task28-replicated-qualifier-trial-v1"
ARMS = task24.ARMS
LAYOUT = task24.LAYOUT
TARGET_CHARS, MAXIMUM_CHARS = task24.TARGET_CHARS, task24.MAXIMUM_CHARS
SOURCE_COUNT = 6
PER_ARM_CAP, COMBINED_CAP = 60, 240
CONDITIONAL_SCREEN = task24.CONDITIONAL_SCREEN
SCREEN_REPAIR_HEADROOM = task24.SCREEN_REPAIR_HEADROOM
REFERENCE_INPUTS = task24.REFERENCE_INPUTS
REFERENCE = task24.REFERENCE
APPROVAL = task24.APPROVAL
RUNTIME = task24.RUNTIME
OUTCOME = task24.OUTCOME
SCOPE = task24.SCOPE
SOURCES = task24.SOURCES


def private_root(root):
    require(prior.private_root(root) == ROOT, "the destination differs from the authorized Task 28 root")


def source_alias(source_id):
    return sha256(f"{SEED}\0{source_id}".encode()).hexdigest()[:16]


def publishing_firm(name):
    # The archived HPS and iShares sources are published on blackrock.com.
    # Task 18 abbreviates the frame's MetLife Investment Management label.
    name = frozen.task20.reconcile.normalize_firm(name)
    return {"ishares": "blackrock", "hps investment partners": "blackrock",
            "metlife im": "metlife investment management"}.get(name, name)


def provider_initial_screen(analyze):
    counts = {"analyze": analyze, "checker": SOURCE_COUNT, **CONDITIONAL_SCREEN}
    return {engine: sum(count for stage, count in counts.items() if mixed.MODELS[stage][0] == engine)
            for engine in ("codex", "claude")}


def draw():
    """Use source identities and frozen sizing only, before opening source review or outcomes."""
    archive_locations = {
        TASK24_ROOT / "scope.json": TASK24_SCOPE_SHA,
        TASK21_ROOT / frozen.task20.AUDIT: frozen.AUDIT_SHA,
        TASK20_REFERENCE_PLAN: frozen.task21.REFERENCE_SHA256,
        TASK21_ROOT / "mixed-provider-v1" / mixed.PLAN: frozen.TASK21_MIXED_SHA,
        TASK22_ROOT / frozen.PLAN: task22.PLAN_SHA,
        TASK23_ROOT / "scope.json": task23.SCOPE_SHA,
        TASK18_ROOT / "comparison-plan.json": task24.TASK18_PLAN_SHA,
        TASK18_ROOT / "sources.csv": task24.TASK18_SOURCES_SHA,
    }
    archive = {path: mixed.read_pinned(path, pin) for path, pin in archive_locations.items()
               if path.suffix == ".json"}
    audit = archive[TASK21_ROOT / frozen.task20.AUDIT]
    base = archive[TASK20_REFERENCE_PLAN]
    csv_path = TASK18_ROOT / "sources.csv"
    require(digest(csv_path) == task24.TASK18_SOURCES_SHA and digest(FRAME) == audit["source_list_sha256"],
            "archived source lists differ")
    archived_rows = [row for item in archive.values() for row in item.get("selected_sources", ())]
    task18 = archive[TASK18_ROOT / "comparison-plan.json"]
    task18_geometry = {row["source_id"]: row for row in task18["arm_sources"]["fixed_width"]}
    for source in mixed.ingest.load_sources(csv_path):
        markdown_sha = task18["input_files"][str(source.local_path.resolve(strict=True))]
        pdf_sha = task18["input_files"][str(source.pdf_path.resolve(strict=True))]
        geometry = task18_geometry[source.source_id]
        require(geometry["pdf_sha256"] == pdf_sha, "archived Task 18 PDF identity differs")
        archived_rows.append({
            "source_id": source.source_id, "firm": source.firm, "title": source.source, "url": source.url,
            "markdown": {"sha256": markdown_sha}, "pdf": {"sha256": pdf_sha},
            "text_sha256": geometry["text_snapshot_sha256"],
        })
    normalize_firm = publishing_firm
    canonical_url = mixed.ingest.strip_tracking_params
    old_firms = {normalize_firm(row["firm"]) for row in archived_rows}
    old_ids = {row["source_id"] for row in archived_rows}
    old_titles = {mixed.ingest.slugify(row["title"]) for row in archived_rows}
    old_urls = {canonical_url(row["url"]) for row in archived_rows if row["url"]}
    old_markdown = {row["markdown"]["sha256"] for row in archived_rows}
    old_pdf = {row["pdf"]["sha256"] for row in archived_rows}
    old_text = {row["text_sha256"] for row in archived_rows if "text_sha256" in row}
    old_text.update(row["archived_analyze_geometry"]["text_snapshot_sha256"]
                    for row in archived_rows if "archived_analyze_geometry" in row)

    sources = mixed.ingest.load_sources(FRAME)
    geometry = {row["source_id"]: row for row in audit["sources"]}
    require(len(sources) == len(geometry) == 105 and {source.source_id for source in sources} == set(geometry),
            "the pinned source frame and archived geometry differ")
    eligible = []
    for source in sources:
        saved = geometry[source.source_id]
        analyze = saved["arms"][LAYOUT]["analyze"]
        markdown = source.local_path.resolve(strict=True)
        pdf = source.pdf_path.resolve(strict=True)
        md_sha, pdf_sha = base["input_files"][str(markdown)], analyze["pdf_sha256"]
        require(base["input_files"][str(pdf)] == pdf_sha, "archived PDF identity differs")
        if (normalize_firm(source.firm) in old_firms or source.source_id in old_ids
                or mixed.ingest.slugify(source.source) in old_titles
                or (source.url and canonical_url(source.url) in old_urls)
                or md_sha in old_markdown or pdf_sha in old_pdf or analyze["text_snapshot_sha256"] in old_text):
            continue
        eligible.append({
            "text_sha256": analyze["text_snapshot_sha256"],
            "source_id": source.source_id, "source_alias": source_alias(source.source_id),
            "firm": source.firm, "title": source.source, "url": source.url,
            "markdown": {"path": str(markdown), "sha256": md_sha},
            "pdf": {"path": str(pdf), "sha256": pdf_sha},
            "rendered_chars": saved["rendered_chars"], "rendered_utf8_bytes": saved["rendered_utf8_bytes"],
            "archived_analyze_geometry": analyze,
        })

    selected = select_sources(eligible)
    pins = {str(path): sha for path, sha in archive_locations.items()}
    pins[str(FRAME)] = audit["source_list_sha256"]
    pins.update({row[key]["path"]: row[key]["sha256"] for row in selected for key in ("markdown", "pdf")})
    mixed.verify_files(pins)
    stats = {
        "seed": SEED, "eligible_documents": len(eligible), "excluded_normalized_firms": len(old_firms),
        "ordered_aliases": [row["source_alias"] for row in selected],
        "preference": "multipart first, then selected PDF pages, then seeded source rank, six distinct firms",
        "run_order": "pinned source manifest order",
    }
    return selected, pins, stats, archive[TASK24_ROOT / "scope.json"]


def select_sources(eligible):
    def ranking(row):
        coverage = frozen.coverage([row["archived_analyze_geometry"]])
        return (coverage["text_analyses"] <= 1, coverage["pdf_analyses"] == 0,
                sha256(f"{SEED}\0{row['source_id']}".encode()).digest())

    selected, firms, markdown, pdf, text = [], set(), set(), set(), set()
    for row in sorted(eligible, key=ranking):
        firm = publishing_firm(row["firm"])
        md_sha, pdf_sha = row["markdown"]["sha256"], row["pdf"]["sha256"]
        text_sha = row["text_sha256"]
        if firm in firms or md_sha in markdown or pdf_sha in pdf or text_sha in text:
            continue
        selected.append(row["source_id"])
        firms.add(firm)
        markdown.add(md_sha)
        pdf.add(pdf_sha)
        text.add(text_sha)
        if len(selected) == SOURCE_COUNT:
            break
    require(len(selected) == SOURCE_COUNT, "the archive lacks six held-out firms")
    return [row for row in eligible if row["source_id"] in selected]


def create_source_inputs(root):
    """Publish exact source materials for the independent pre-output readers."""
    private_root(root)
    task23.require_unused(root)
    selected, _, _, inherited = draw()
    budget(selected, inherited)
    reference_dir = root / "reference"
    reference_dir.mkdir(mode=0o700)
    inputs = []
    frames_root = reference_dir / "source-review"
    frames_root.mkdir(mode=0o700)
    sources = {source.source_id: source for source in mixed.ingest.load_sources(FRAME)}
    with frozen.task21.experiment_profile(), sizing.offline():
        for row in selected:
            source = sources[row["source_id"]]
            frame = frozen.shared_pdf_input(mixed.ingest.create_snapshot(source, frames_root / "work", text_layout=LAYOUT))
            geometry = frozen.describe_inputs(frame)
            task23.verify_geometry(geometry, row)
            alias = row["source_alias"]
            review_dir = frames_root / alias
            review_dir.mkdir(mode=0o700)
            snapshot = review_dir / "markdown-snapshot.txt"
            with snapshot.open("xb") as stream:
                stream.write(frame.snapshot_text_path.read_bytes())
            images = transport.render_pages(frame.pdf_native_path, geometry["selected_physical_pages"],
                                            review_dir / "physical-pages")
            inputs.append({"source_alias": alias,
                           "markdown_snapshot": {"path": str(snapshot), "sha256": digest(snapshot)},
                           "selected_physical_pages": [dict(physical_page=int(page), **item)
                                                       for page, item in images.items()]})
    # Only the snapshot and selected page images are supplied to the reference readers.
    shutil.rmtree(frames_root / "work")
    manifest = root / REFERENCE_INPUTS
    atomic_json(manifest, {"schema_version": 1, "sources": inputs})
    prior.sync_directory(reference_dir)
    return digest(manifest)



USER_APPROVAL = (
    "I approve one live comparison of these four arms on six documents, with at most 240 launches in total, "
    "at most 60 per arm, and US$0 incremental spend. Use the Task 23 and 24 billing, concurrency, payload and "
    "one-use launcher guards. Record this in the brief before dispatch. If the frozen scope would exceed any "
    "limit, stop and ask me."
)
TASK28_PROMPT_SHA = "637b3f905dd3522783fcb138f5eabb5192e940b8ac71d15ea20dd25225a28afb"
REFERENCE_READERS = ("reader-a", "reader-b", "resolver")
SCORE_RULES = (
    "Use the pre-output two-reader agreed anchor seal. Blind support, claim match, and item-level retention "
    "to arm and flag, adjudicate before unblinding, and score a complete anchor on one supported witness. "
    "Allow exact locked leaves and matching taxonomy_no_match evidence for no-fit anchors. Compare each Q "
    "repeat with each R repeat, require stable complete gains of at least three, and report every gate "
    "with and without documents contributing over 35 percent of anchors. Apply the Task 28 brief gates, "
    "including the inconclusive rule for R completeness spread and gate-changing unresolved judgments."
)

def verify_reference(root, selected, inputs_sha, reference_sha, *, prelaunch):
    if prelaunch:
        task23.require_unused(root)
    manifest = task22.read_private_file(root / REFERENCE_INPUTS, inputs_sha)
    seal = task22.read_private_file(root / REFERENCE, reference_sha)
    require(manifest["schema_version"] == 1
            and seal["schema_version"] == 1 and seal["status"] == "closed"
            and seal["outputs_observed"] is False and seal["source_inputs_sha256"] == inputs_sha
            and isinstance(seal["anchors"], list) and bool(seal["anchors"]),
            "a closed source-only reference for the exact input package is required")
    pins = {str(root / REFERENCE_INPUTS): inputs_sha, str(root / REFERENCE): reference_sha}
    receipts = [*seal["reader_receipts"], seal["resolver_receipt"]]
    require([item["reader_id"] for item in receipts] == list(REFERENCE_READERS),
            "the source reference requires two independent readers and one resolver")
    reports = {}
    aliases = [s["source_alias"] for s in selected]
    for item in receipts:
        reader = item["reader_id"]
        file = Path("reference") / f"{reader}.json"
        require(item["file"] == str(file), "source reference receipt path differs")
        path = root / file
        payload = task22.read_private_file(path, item["sha256"])
        require(payload["reader_id"] == reader and payload["source_inputs_sha256"] == inputs_sha
                and payload["outputs_observed"] is False and sorted(payload["reviewed_sources"]) == sorted(aliases),
                "source reference receipt differs from the pre-output input seal")
        pins[str(path)] = item["sha256"]
        reports[reader] = payload
    resolver = reports["resolver"]
    require(seal["anchors"] == resolver["anchors"] and resolver["reader_sha256"]
            == {r["reader_id"]: r["sha256"] for r in seal["reader_receipts"]},
            "agreed anchors differ from the resolution of these two sealed lists")
    verify_agreement(seal["anchors"], reports)
    by_alias = {}
    for entry, row in zip(manifest["sources"], selected, strict=True):
        alias = row["source_alias"]
        directory = root / "reference" / "source-review" / alias
        geometry = row["archived_analyze_geometry"]
        snapshot = directory / "markdown-snapshot.txt"
        page_rows = entry["selected_physical_pages"]
        require(entry["source_alias"] == alias
                and entry["markdown_snapshot"] == {"path": str(snapshot), "sha256": geometry["text_snapshot_sha256"]}
                and [item["physical_page"] for item in page_rows] == geometry["selected_physical_pages"],
                "source-only snapshot or selected physical page scope differs")
        pins.update([task23.private_pin(snapshot, geometry["text_snapshot_sha256"])])
        for item in page_rows:
            page = item["physical_page"]
            image = directory / "physical-pages" / f"physical-page-{page:04d}.png"
            require(str(image) == item["path"] and image.stat().st_size == item["bytes"],
                    "source-only page image path or size differs")
            pins.update([task23.private_pin(image, item["sha256"])])
        by_alias[alias] = (snapshot.read_text(encoding="utf-8"), geometry["selected_physical_pages"])

    anchor_ids = set()
    taxonomy = load_taxonomy()
    for item in seal["anchors"]:
        alias, anchor_id = item["source_alias"], item["anchor_id"]
        require(alias in by_alias and isinstance(anchor_id, str) and anchor_id.strip()
                and anchor_id not in anchor_ids
                and all(isinstance(item[key], str) and item[key].strip()
                        for key in ("asset_scope", "direction"))
                and isinstance(item["acceptable_leaves"], list)
                and all(isinstance(leaf, str) and taxonomy.is_valid_label(leaf) for leaf in item["acceptable_leaves"])
                and len(set(item["acceptable_leaves"])) == len(item["acceptable_leaves"])
                and item["direction"] in VALID_VIEWS
                and (item["horizon"] is None or isinstance(item["horizon"], str) and item["horizon"].strip())
                and isinstance(item["material_limits"], list)
                and all(isinstance(limit, str) and limit.strip() for limit in item["material_limits"])
                and isinstance(item["evidence"], list) and bool(item["evidence"]),
                "a pre-output anchor lacks its separate claim elements or source identity")
        anchor_ids.add(anchor_id)
        snapshot_text, selected_pages = by_alias[alias]
        for proof in item["evidence"]:
            require(isinstance(proof, dict), "pre-output anchor evidence must be structured")
            page = proof.get("physical_page")
            start, end = proof.get("char_start"), proof.get("char_end")
            quote = proof["quote"]
            require(isinstance(proof["element"], str) and bool(proof["element"].strip())
                    and isinstance(quote, str) and bool(quote.strip())
                    and (page is None or type(page) is int and page in selected_pages),
                    "pre-output anchor evidence exceeds its physical page scope or omits a quotation")
            if start is None and end is None:
                require(page is not None, "pre-output anchor evidence omits both text and physical page locators")
            else:
                require(type(start) is int and type(end) is int and 0 <= start < end <= len(snapshot_text)
                        and snapshot_text[start:end] == quote,
                        "pre-output anchor quote differs from its frozen Markdown offsets")
        elements = {"asset_scope", "direction"}
        if item["horizon"] is not None:
            elements.add("horizon")
        elements.update(f"material_limit_{index}" for index in range(1, len(item["material_limits"]) + 1))
        require(elements <= {proof["element"] for proof in item["evidence"]},
                "a sealed anchor element has no source evidence")
    return manifest, pins


def verify_agreement(agreed, reports):
    for reader in ("reader-a", "reader-b"):
        entries = reports[reader]["anchors"]
        by_id = {a["anchor_id"]: a for a in entries}
        require(len(by_id) == len(entries), "duplicate source-reader anchor")
        seen = set()
        for anchor in agreed:
            key = anchor["reader_anchor_ids"][reader]
            entry = by_id.get(key)
            require(key not in seen and entry is not None
                    and anchor["source_alias"] == entry["source_alias"]
                    and anchor["direction"] == entry["direction"]
                    and anchor["evidence_type"] in {"main_text", "pdf_prose", "designed_layout"},
                    "agreed anchor lacks distinct independent witnesses for its source and direction")
            seen.add(key)


def budget(selected, inherited):
    descriptions = [row["archived_analyze_geometry"] for row in selected]
    envelope = frozen.task20.budget({arm: descriptions for arm in ARMS})
    limits = inherited["budget"]["arms"]["R1"]["attempts_by_provider"]
    require(all(arm["attempts_by_provider"] == limits for arm in inherited["budget"]["arms"].values()),
            "the inherited per-provider guards differ across arms")
    initial = provider_initial_screen(sum(len(row["chunks"]) for row in descriptions))
    require(sum(initial.values()) + SCREEN_REPAIR_HEADROOM <= PER_ARM_CAP
            and all(initial[engine] <= limits[engine] for engine in initial)
            and len(ARMS) * PER_ARM_CAP == COMBINED_CAP, "the four-arm scope exceeds its launch authorization")
    return {
        "arms": {arm: {
            "logical_requests": stage["logical_requests"], "attempts_by_stage": stage["attempts_by_stage"],
            "worst_case_stage_envelope": stage["launch_limit"],
            "initial_analyze_plus_max_checker": stage["expected_mandatory_initial_launches"],
            "launch_limit": PER_ARM_CAP, "attempts_by_provider": limits,
        } for arm, stage in envelope["arms"].items()},
        "combined_launch_limit": COMBINED_CAP,
        "max_repairs_per_request": envelope["max_repairs_per_request"],
        "feasibility_screen": {
            "conditional_initials": CONDITIONAL_SCREEN, "provider_initials": initial,
            "screen_headroom": SCREEN_REPAIR_HEADROOM,
        },
    }


def profile(inherited):
    common_keys = ("transport", "tool_paths", "tool_sha256", "render_library_versions", "policy",
                   "conventions_sha256", "billing")
    default = mixed.stage_settings()
    revised = inherited["analyze_prompt_files"]["R1"]
    previous = inherited["analyze_prompt_files"]["Q1"]
    qualifier = PROMPTS_DIR / "analyze_qualifiers_task28.md"
    require(revised == inherited["analyze_prompt_files"]["R2"]
            and previous == inherited["analyze_prompt_files"]["Q2"]
            and digest(Path(revised["path"])) == revised["sha256"]
            and digest(Path(previous["path"])) == previous["sha256"]
            and mixed.BILLING == inherited["billing"]
            and digest(mixed.run.CONVENTIONS_FILE) == inherited["conventions_sha256"]
            and inherited["render_library_versions"] == {name: version(name) for name in ("pypdfium2", "Pillow")}
            and inherited["transport"] == transport.transport_profile(
                {name: Path(path) for name, path in inherited["tool_paths"].items()}, mixed.STAGES,
            ), "the inherited prompt, policy, libraries or transport differ")
    removed = b" A changed view or contradiction is never a duplicate: emit it and set `conflict`."
    legacy = Path(previous["path"]).read_bytes()
    require(legacy.count(removed) == 1 and qualifier.read_bytes() == legacy.replace(removed, b"")
            and digest(qualifier) == TASK28_PROMPT_SHA, "the Task 28 qualifier prompt differs from its exact delta")
    qualifier_pin = {"path": str(qualifier), "sha256": TASK28_PROMPT_SHA}
    prompts = {"R1": revised, "R2": revised, "Q1": qualifier_pin, "Q2": qualifier_pin}
    stages = {arm: {**default, "analyze": {**default["analyze"], "prompt_sha256": prompt["sha256"]}}
              for arm, prompt in prompts.items()}
    for arm in ARMS:
        expected = inherited["stage_settings"][arm]
        require(stages[arm] == {**expected, "analyze": {**expected["analyze"],
                               "prompt_sha256": prompts[arm]["sha256"]}},
                "the exact Task 24 stage routing changed")
    task28_scripts = (
        "run_task28_qualifier_trial.py", "score_task28_qualifier_trial.py", "adjudicate_task28_qualifier_trial.py",
    )
    scripts = inherited["comparison_files"] | {
        str(REPO / "scripts" / name): digest(REPO / "scripts" / name) for name in task28_scripts
    } | {str(Path(task24.__file__).resolve()): TASK24_LAUNCHER_SHA}
    production_files = mixed.provenance.file_hashes()

    def prompt_assets(files):
        return {name: sha for name, sha in files.items() if name.startswith(("prompts/", "taxonomy/"))}

    unchanged = prompt_assets(production_files)
    unchanged.pop("prompts/analyze_qualifiers_task28.md")
    require(unchanged == prompt_assets(inherited["runtime_product_files"]),
            "an inherited prompt or taxonomy file differs from Task 24")
    mixed.verify_files(scripts | inherited["tool_sha256"])
    return {**{key: inherited[key] for key in common_keys},
            "analyze_prompt_files": prompts, "stage_settings": stages, "comparison_files": scripts,
            "runtime_product_files": production_files,
            "runtime_product_implementation_sha256": mixed.provenance.implementation_hash(production_files)}


def ordered_sources(root, selected):
    sources = mixed.ingest.load_sources(root / SOURCES)
    require(len(sources) == len(selected) == SOURCE_COUNT, "the frozen trial must have exactly six sources")
    for source, row in zip(sources, selected, strict=True):
        require((source.source_id, source.firm, source.source, source.url, source.source_type)
                == (row["source_id"], row["firm"], row["title"], row["url"], "md")
                and str(source.local_path.resolve(strict=True)) == row["markdown"]["path"]
                and str(source.pdf_path.resolve(strict=True)) == row["pdf"]["path"],
                "ordered Markdown and PDF identities differ from the draw")
    return sources


def routing(root):
    return {"root_by_arm": {
        arm: str(root / "runs" / sha256(f"{SEED}:runtime:{index}".encode()).hexdigest()[:16])
        for index, arm in enumerate(ARMS)
    }}


sizing_probes = task24.sizing_probes
verify_payload_probes = task24.verify_payload_probes


def scope_data(root, selected, archive, selection, inherited, sources_sha, inputs_sha, reference_sha):
    return {
        "schema_version": 1, "private_destination": str(root), "arm_order": list(ARMS),
        "text_layout": LAYOUT, "target_chars": TARGET_CHARS, "maximum_chars": MAXIMUM_CHARS,
        "selection": selection, "selected_sources": selected, "pinned_archive": archive,
        "sources_csv_sha256": sources_sha, "source_inputs_sha256": inputs_sha, "reference_sha256": reference_sha,
        "routing": routing(root), "score_rules": SCORE_RULES,
        "qualifier_reconcile_by_arm": {arm: arm.startswith("Q") for arm in ARMS},
        "coverage_per_arm": frozen.coverage([row["archived_analyze_geometry"] for row in selected]),
        "budget": budget(selected, inherited), **profile(inherited),
    }


def create_scope(root, inputs_sha, reference_sha):
    private_root(root)
    require(not (root / SOURCES).exists() and not (root / SCOPE).exists(),
            "the scope bundle already exists")
    selected, archive, selection, inherited = draw()
    manifest, _ = verify_reference(root, selected, inputs_sha, reference_sha, prelaunch=True)
    csv_path = root / SOURCES
    frozen.task20.publish_sources(csv_path, selected)
    try:
        scope = scope_data(root, selected, archive, selection, inherited, digest(csv_path), inputs_sha, reference_sha)
        scope["payload_probes"] = sizing_probes(root, ordered_sources(root, selected), selected, manifest,
                                                 scope["analyze_prompt_files"])
        require(len(scope["payload_probes"]["R1"]) == len(scope["payload_probes"]["Q1"]) == SOURCE_COUNT,
                "both distinct prompts must pass the initial and full-ledger payload screen")
        atomic_json(root / SCOPE, scope)
    except BaseException:
        csv_path.unlink(missing_ok=True)
        raise
    prior.sync_directory(root)
    return digest(root / SCOPE)




def verified_scope(root, scope_sha, *, prelaunch):
    private_root(root)
    scope = task22.read_private_file(root / SCOPE, scope_sha)
    selected, archive, selection, inherited = draw()
    sources_sha = scope["sources_csv_sha256"]
    inputs_sha, reference_sha = scope["source_inputs_sha256"], scope["reference_sha256"]
    expected = scope_data(root, selected, archive, selection, inherited, sources_sha, inputs_sha, reference_sha)
    require({key: value for key, value in scope.items() if key != "payload_probes"} == expected,
            "the frozen runtime, layout, scope or score rules differ")
    verify_payload_probes(scope["payload_probes"], selected)
    pins = dict([task23.private_pin(root / SCOPE, scope_sha), task23.private_pin(root / SOURCES, sources_sha)])
    _, reference_pins = verify_reference(root, selected, inputs_sha, reference_sha, prelaunch=prelaunch)
    prior_approval = TASK23_ROOT / task23.APPROVAL
    original = task22.read_private_file(prior_approval, task24.TASK23_APPROVAL_SHA)
    require(original["credits_disabled_confirmation"] == task23.CREDITS_CONFIRMATION,
            "the original written usage credits attestation differs")
    pins.update(archive | reference_pins | scope["comparison_files"] | scope["tool_sha256"])
    pins.update({str(prior_approval): task24.TASK23_APPROVAL_SHA})
    pins.update({str(mixed.provenance.PROJECT_ROOT / path): sha
                 for path, sha in scope["runtime_product_files"].items()})
    pins.update({item["path"]: item["sha256"] for item in scope["analyze_prompt_files"].values()})
    mixed.verify_files(pins)
    return scope, ordered_sources(root, selected), pins


def approval_line(approval_sha):
    return f"Task 28 live approval SHA-256 `{approval_sha}`."


def approval_scope(root, scope, scope_sha, launcher_sha):
    launcher = Path(__file__).resolve()
    executable = Path(sys.executable).resolve()
    require(digest(launcher) == launcher_sha, "the reviewed Task 28 launcher digest differs")
    return {
        "schema_version": 1, "private_root": str(root), "user_authorization": USER_APPROVAL,
        "scope_sha256": scope_sha, "sources_csv_sha256": scope["sources_csv_sha256"],
        "source_inputs_sha256": scope["source_inputs_sha256"], "reference_sha256": scope["reference_sha256"],
        "historical_credits_attestation_sha256": task24.TASK23_APPROVAL_SHA,
        "budget": scope["budget"], "billing": scope["billing"], "stage_settings": scope["stage_settings"],
        "runtime_product_implementation_sha256": scope["runtime_product_implementation_sha256"],
        "code_sha256": {str(launcher): launcher_sha, str(executable): digest(executable)},
    }


def record_approval(root, scope_sha, launcher_sha, user_text):
    require(user_text == USER_APPROVAL, "record the current exact Task 28 approval from the user")
    scope, _, _ = verified_scope(root, scope_sha, prelaunch=True)
    receipt = approval_scope(root, scope, scope_sha, launcher_sha)
    path = root / APPROVAL
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    prior.sync_directory(root)
    return digest(path)


def approved_inputs(root, scope_sha, approval_sha, launcher_sha, *, prelaunch):
    scope, sources, pins = verified_scope(root, scope_sha, prelaunch=prelaunch)
    path = root / APPROVAL
    receipt = task22.read_private_file(path, approval_sha)
    require(receipt == approval_scope(root, scope, scope_sha, launcher_sha),
            "the current written authorization does not bind this exact runtime scope")
    committed = subprocess.run(
        ["git", "-C", str(REPO), "show", f"HEAD:{BRIEF.relative_to(REPO)}"],
        capture_output=True, text=True, check=True, timeout=10,
    ).stdout
    working = BRIEF.read_text(encoding="utf-8")
    require(all(approval_line(approval_sha) in text.splitlines() for text in (committed, working)),
            "the exact written authorization receipt is absent from the committed Task 28 brief")
    pins.update(receipt["code_sha256"])
    pins.update({str(path): approval_sha, str(BRIEF): digest(BRIEF)})
    mixed.verify_files(pins)
    return scope, sources, pins


dispatch_plan = task24.dispatch_plan
dispatcher_input = task24.dispatcher_input
verify_review_images = task24.verify_review_images


def publish_arm(plan, sources, frames, prompt, dispatcher, arm):
    qualifier = plan["qualifier_reconcile_by_arm"][arm]
    require(qualifier is arm.startswith("Q") and str(prompt) == plan["analyze_prompt_files"][arm]["path"],
            "the extraction prompt or reconciliation route differs from the frozen arm")
    reconcile = mixed.reconcile
    run_reconcile = reconcile.run_reconcile

    def pinned_reconcile(*args, **kwargs):
        result = run_reconcile(*args, qualifier_experiment=qualifier, **kwargs)
        require(result.results_tracker is not None and result.results_tracker.qualifier_experiment is qualifier,
                "the reconciliation tracker does not reflect the frozen qualifier route")
        return result

    def defer_qualifier_projection(pdf_path, _page, _directory):
        # The guarded dispatcher verifies the frozen source and chunk scope,
        # then exposes only the authorized content at its original page number.
        require(isinstance(dispatcher, mixed.Dispatcher),
                "qualifier visual verification requires the guarded dispatcher")
        return pdf_path

    visual_route = (patch.object(mixed.run, "_project_qualifier_page", defer_qualifier_projection)
                    if qualifier else nullcontext())
    with patch.object(reconcile, "run_reconcile", pinned_reconcile), visual_route:
        return task22.publish_arm(plan, sources, frames, prompt, dispatcher)


def run_live(root, scope_sha, approval_sha, launcher_sha):
    task23.require_unused(root)
    with prior.dispatch_lock(root.parent):
        task23.require_unused(root)
        scope, sources, pins = approved_inputs(root, scope_sha, approval_sha, launcher_sha, prelaunch=True)
        env = task22.provider_environment()
        billing, identity = task22.preflight(root, scope, scope_sha, approval_sha, env)
        for path, sha in billing.items():
            task23.private_pin(Path(path), sha)
        pins.update(billing)
        mixed.verify_files(pins)
        task22.local_provider_check(scope, env, identity)
        marker = root / "live"
        marker.mkdir(mode=0o700)
        prior.sync_directory(root)
        manifest, outcome = marker / RUNTIME, marker / OUTCOME
        receipts, dispatchers = {}, {}
        state = {"status": "started", "scope_sha256": scope_sha, "approval_sha256": approval_sha,
                 "arms": receipts, "launch_reservations": 0}
        atomic_json(outcome, state)

        def before_attempt():
            require(sum(len(item.entries) for item in dispatchers.values()) < COMBINED_CAP,
                    "the authorized four-arm launch ceiling is exhausted")
            for item in dispatchers.values():
                item.verify_journal()
            mixed.verify_files(pins)
            task22.local_provider_check(scope, env, identity)

        try:
            frames, descriptions, images = task23.materialize(marker, scope, sources)
            verify_review_images(root, scope, images)
            pins.update(task23.derived_pins(marker, scope, descriptions, images))
            route = scope["routing"]
            plan = dispatch_plan(scope, descriptions, images)
            atomic_json(manifest, {
                "scope_sha256": scope_sha, "approval_sha256": approval_sha, "budget": scope["budget"],
                "fixed_and_derived_pins": pins, "billing_pins": billing, "routing": route,
                "source_geometry": descriptions, "image_pins": images, "derived_before_launch": True,
                "sealed_at": datetime.now(timezone.utc).isoformat(),
            })
            pins[str(manifest)] = state["runtime_sha256"] = digest(manifest)
            prior.sync_directory(marker)
            atomic_json(outcome, state)
            for arm in ARMS:
                arm_root, prompt, config = dispatcher_input(plan, route, arm)
                (arm_root / "live" / "empty-cli-cwd").mkdir(mode=0o700, parents=True)
                work = arm_root / "live" / LAYOUT / "work" / LAYOUT
                for source_id in frames:
                    (work / source_id).mkdir(mode=0o700, parents=True)
                dispatcher = dispatchers[arm] = mixed.Dispatcher(arm_root, config, before_attempt, env)
                receipts[arm] = publish_arm(plan, sources, frames, prompt, dispatcher, arm)
                pins.update(task23.artifact_pins(arm_root, receipts[arm]))
            total = sum(len(item.entries) for item in dispatchers.values())
            require(total == sum(receipt["launches"] for receipt in receipts.values()) <= COMBINED_CAP,
                    "terminal launches differ from the four reservation journals")
            mixed.verify_files(pins)
            state["status"] = "complete"
        except BaseException as error:
            state.update(status="stopped", error_type=type(error).__name__)
            if isinstance(error, prior.ComparisonError):
                state["stop_reason"] = str(error)
            raise
        finally:
            state["launch_reservations"] = sum(len(item.entries) for item in dispatchers.values())
            atomic_json(outcome, state)
            prior.sync_directory(marker)
        return {**state, "outcome_sha256": digest(outcome)}


def verify_completed(root, scope_sha, approval_sha, launcher_sha, outcome_sha):
    scope, sources, pins = approved_inputs(root, scope_sha, approval_sha, launcher_sha, prelaunch=False)
    marker = prior.private_root(root / "live")
    state = task22.read_private_file(marker / OUTCOME, outcome_sha)
    require(state["status"] == "complete" and set(state["arms"]) == set(ARMS)
            and state["scope_sha256"] == scope_sha and state["approval_sha256"] == approval_sha,
            "four complete terminal arms must be tied to the approved scope")
    manifest = task22.read_private_file(marker / RUNTIME, state["runtime_sha256"])
    route = scope["routing"]
    require(manifest["scope_sha256"] == scope_sha and manifest["approval_sha256"] == approval_sha
            and manifest["budget"] == scope["budget"] and manifest["routing"] == route
            and manifest["derived_before_launch"] is True, "runtime manifest differs")
    billing = manifest["billing_pins"]
    require(set(billing) == {str(root / name) for name in task22.BILLING_RECEIPTS},
            "fresh live billing receipts are missing")
    for path, sha in billing.items():
        task23.private_pin(Path(path), sha)
    mixed_receipt = task22.read_private_file(root / task22.BILLING_RECEIPTS[1],
                                             billing[str(root / task22.BILLING_RECEIPTS[1])])
    require(mixed_receipt["plan_sha256"] == scope_sha and mixed_receipt["approval_sha256"] == approval_sha
            and mixed_receipt["billing"] == scope["billing"] and mixed_receipt["model_launches"] == 0
            and mixed_receipt["claude_subreceipt_sha256"] == billing[str(root / task22.BILLING_RECEIPTS[0])],
            "live billing evidence differs from the approved scope")
    claude = task22.read_private_file(root / task22.BILLING_RECEIPTS[0],
                                      billing[str(root / task22.BILLING_RECEIPTS[0])])
    require(claude["plan_sha256"] == scope_sha and claude["authorization_sha256"] == approval_sha
            and claude["fresh_credit_profile"] is True and claude["extra_usage_enabled"] is False
            and claude["identity_matches_first_party_status"] is True
            and mixed_receipt["codex"]["paid_credit_balance"] == "0",
            "terminal billing receipts do not show the required disabled Claude and zero Codex credits")
    pins.update(billing)
    descriptions, images = manifest["source_geometry"], manifest["image_pins"]
    verify_review_images(root, scope, images)
    pins.update(task23.derived_pins(marker, scope, descriptions, images))
    # Completion notes may change after dispatch while the committed approval remains present.
    sealed = manifest["fixed_and_derived_pins"]
    require({path: sha for path, sha in sealed.items() if path != str(BRIEF)}
            == {path: sha for path, sha in pins.items() if path != str(BRIEF)}, "sealed live input pins differ")
    plan = dispatch_plan(scope, descriptions, images)
    total = 0
    for arm in ARMS:
        receipt = state["arms"][arm]
        arm_root, _, config = dispatcher_input(plan, route, arm)
        task23.artifact_pins(arm_root, receipt)
        dispatcher = mixed.Dispatcher(arm_root, config, prior.checker_control.forbidden_runner, {})
        dispatcher.entries = task22.read_private_file(dispatcher.journal, receipt["journal_sha256"])
        for row in dispatcher.entries:
            key = (LAYOUT, row["stage"])
            dispatcher.requests[key] = max(dispatcher.requests[key], row["logical_request"])
        output = arm_root / "live" / LAYOUT
        context = mixed.task20.RecordingContext(LAYOUT, output / "model-records", "run")
        checked = task22.verified_arm(plan, dispatcher, context)
        result_path = output / "reconciled" / "results.json"
        result = mixed.rc.load_results(result_path.read_text(encoding="utf-8"))
        require(receipt == {**checked, "results_sha256": digest(result_path)}
                and {document.source_id for document in result.documents} == {source.source_id for source in sources},
                "authoritative result or recorded arm attempt digest differs")
        total += receipt["launches"]
    require(total == state["launch_reservations"] <= COMBINED_CAP,
            "terminal launch count differs or exceeds the authorized four-arm cap")
    return state


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("source-inputs")
    scope_command = sub.add_parser("create-scope")
    sha_arg = task22.prior_review.sha256_arg
    scope_command.add_argument("--source-inputs-sha256", required=True, type=sha_arg)
    scope_command.add_argument("--reference-sha256", required=True, type=sha_arg)
    for action in ("verify-scope", "record-approval", "live", "verify-result"):
        command = sub.add_parser(action)
        command.add_argument("--scope-sha256", required=True, type=sha_arg)
        if action != "verify-scope":
            command.add_argument("--launcher-sha256", required=True, type=sha_arg)
        if action == "record-approval":
            command.add_argument("--user-approval", required=True)
        if action in ("live", "verify-result"):
            command.add_argument("--approval-sha256", required=True, type=sha_arg)
        if action == "verify-result":
            command.add_argument("--outcome-sha256", required=True, type=sha_arg)
    args = parser.parse_args(argv)
    try:
        if args.action == "source-inputs":
            result = {"source_inputs_sha256": create_source_inputs(ROOT)}
        elif args.action == "create-scope":
            result = {"scope_sha256": create_scope(ROOT, args.source_inputs_sha256, args.reference_sha256)}
        elif args.action == "verify-scope":
            scope, _, _ = verified_scope(ROOT, args.scope_sha256, prelaunch=True)
            result = {"verified": True, "scope_sha256": args.scope_sha256,
                      "coverage_per_arm": scope["coverage_per_arm"], "budget": scope["budget"]}
        elif args.action == "record-approval":
            result = {"approval_sha256": record_approval(
                ROOT, args.scope_sha256, args.launcher_sha256, args.user_approval,
            )}
        elif args.action == "live":
            state = run_live(ROOT, args.scope_sha256, args.approval_sha256, args.launcher_sha256)
            result = {key: state[key] for key in ("status", "launch_reservations", "runtime_sha256", "outcome_sha256")}
        else:
            state = verify_completed(ROOT, args.scope_sha256, args.approval_sha256, args.launcher_sha256,
                                     args.outcome_sha256)
            result = {"verified": True, "status": state["status"], "launch_reservations": state["launch_reservations"]}
        print(json.dumps(result))
    except (prior.RecordingError, OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(f"Task 28 {args.action} stopped ({type(error).__name__}).", file=sys.stderr)
        if isinstance(error, prior.ComparisonError):
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
