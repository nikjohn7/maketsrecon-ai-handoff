"""Freeze and operate the one-use, four-arm Task 24 qualifier pilot."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from itertools import combinations
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import run_task23_review_savings as task23
from marketsrecon.resources import PROMPTS_DIR
from marketsrecon.schemas import VALID_VIEWS
from marketsrecon.taxonomy import load_taxonomy

task22, frozen, mixed, prior, sizing, transport = (
    task23.task22, task23.frozen, task23.mixed, task23.prior, task23.sizing, task23.transport,
)
digest, require, atomic_json = task23.digest, task23.require, task23.atomic_json
REPO = task23.REPO
ROOT = REPO.parent / "private-controls/task24/20261203-qualifier-slot-pilot-v1"
BRIEF = REPO / "tasks/24-qualifier-slot-pilot.md"
SEED = "marketsrecon-task24-qualifier-slot-pilot-v1"
ARMS = ("R1", "R2", "Q1", "Q2")
LAYOUT = task23.LAYOUT
TARGET_CHARS, MAXIMUM_CHARS = 30_000, 40_000
COMBINED_CAP = 100
PROVIDER_CAPS = {"codex": 16, "claude": 9}
CONDITIONAL_SCREEN = {
    "arbiter": 4, "visual_verifier": 2, "shared_evidence": 2,
    "reconcile_scope": 1, "reconcile_nearleaf": 3,
}
SCREEN_REPAIR_HEADROOM = 2
TASK18_SOURCES_SHA = "d38c4d8be8e73bfee3d1057e788252dd137e223a9ec7428fb2b49ab9a59a8a08"
TASK18_PLAN_SHA = "48dcb2e3ab1f4a98f875e72b78d1c3d1aa11ea4e975f8d21e630e4a3328d3895"
TASK23_APPROVAL_SHA = "91991d9a619c899d95e775d597351d624373eaf0b3326e1cd378e4e1714cc47f"
REFERENCE_INPUTS = Path("reference/source-inputs.json")
REFERENCE = Path("reference/source-only-anchors.json")
SCORER = Path(__file__).with_name("score_task24_qualifier_pilot.py").resolve()
APPROVAL = task23.APPROVAL
RUNTIME = task23.RUNTIME
OUTCOME = task23.OUTCOME

SCORE_RULES = (
    "Freeze each source-only critical anchor before arm output, with exact leaf, asset scope, direction, "
    "horizon and the separately enumerated material limits. Hide arm labels, prompt identity, review flags, "
    "review reasons and machine judgment notes from the readers. Judge final row support on the attached "
    "passages and their frozen source context. Label unresolved evidence explicitly. Match equivalent claims "
    "within a document by exact taxonomy leaf, direction, asset scope and horizon. Match one-to-one and leave "
    "ambiguous or unmatched versions visible. Judge every sealed element separately against the retained "
    "evidence on the matching row. Count an anchor as complete only when a supported matching row retains "
    "all its required elements. Count a material qualifier as correctly attached only when its verbatim "
    "evidence is source-supported and qualifies the exact matched stance. Lock the blinded judgments before "
    "revealing roles or flags. For each repeat pair count matches, both directions of unmatched rows and "
    "flag changes, and each repeat's unique anchors. Count anchors captured by both R runs and neither Q run, "
    "complete anchors, unflagged matched rows missing a sealed element, supported and unsupported rows, and "
    "correctly attached material qualifiers by arm. Report unresolved judgments and compare within-prompt "
    "repeat variability with between-prompt differences when assessing the six-document trial. Make no "
    "adoption decision."
)


def private_root(root):
    require(prior.private_root(root) == ROOT, "the destination differs from the authorized Task 24 root")


def source_alias(source_id):
    return sha256(f"{SEED}\0{source_id}".encode()).hexdigest()[:16]


def provider_initial_screen(analyze):
    counts = {"analyze": analyze, "checker": 2, **CONDITIONAL_SCREEN}
    return {engine: sum(count for stage, count in counts.items() if mixed.MODELS[stage][0] == engine)
            for engine in PROVIDER_CAPS}


def draw():
    """Use source identities and frozen sizing only, before opening source review or outcomes."""
    archive_locations = {
        frozen.task21.CANONICAL_ROOT / frozen.task20.AUDIT: frozen.AUDIT_SHA,
        frozen.task21.REFERENCE_PLAN: frozen.task21.REFERENCE_SHA256,
        mixed.ROOT / mixed.PLAN: frozen.TASK21_MIXED_SHA,
        frozen.ROOT / frozen.PLAN: task22.PLAN_SHA,
        task23.ROOT / "scope.json": task23.SCOPE_SHA,
        sizing.TASK18 / "comparison-plan.json": TASK18_PLAN_SHA,
        sizing.TASK18 / "sources.csv": TASK18_SOURCES_SHA,
    }
    archive = {path: mixed.read_pinned(path, pin) for path, pin in archive_locations.items()
               if path.suffix == ".json"}
    audit = archive[frozen.task21.CANONICAL_ROOT / frozen.task20.AUDIT]
    base = archive[frozen.task21.REFERENCE_PLAN]
    csv_path = sizing.TASK18 / "sources.csv"
    require(digest(csv_path) == TASK18_SOURCES_SHA and digest(sizing.FRAME) == audit["source_list_sha256"],
            "archived source lists differ")
    archived_rows = [row for item in archive.values() for row in item.get("selected_sources", ())]
    task18 = archive[sizing.TASK18 / "comparison-plan.json"]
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
    normalize_firm = frozen.task20.reconcile.normalize_firm
    canonical_url = mixed.ingest.strip_tracking_params
    old_firms = {normalize_firm(row["firm"]) for row in archived_rows}
    old_ids = {row["source_id"] for row in archived_rows}
    old_titles = {mixed.ingest.slugify(row["title"]) for row in archived_rows}
    old_urls = {canonical_url(row["url"]) for row in archived_rows if row["url"]}
    old_markdown = {row["markdown"]["sha256"] for row in archived_rows}
    old_pdf = {row["pdf"]["sha256"] for row in archived_rows}
    old_text = {row["text_sha256"] for row in archived_rows if "text_sha256" in row}

    sources = mixed.ingest.load_sources(sizing.FRAME)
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
            "source_id": source.source_id, "source_alias": source_alias(source.source_id),
            "firm": source.firm, "title": source.source, "url": source.url,
            "markdown": {"path": str(markdown), "sha256": md_sha},
            "pdf": {"path": str(pdf), "sha256": pdf_sha},
            "rendered_chars": saved["rendered_chars"], "rendered_utf8_bytes": saved["rendered_utf8_bytes"],
            "archived_analyze_geometry": analyze,
        })

    def ranking(pair):
        coverage = [frozen.coverage([row["archived_analyze_geometry"]]) for row in pair]
        pair_ids = sorted(row["source_id"] for row in pair)
        rank = sha256("\0".join((SEED, *pair_ids)).encode()).digest()
        return (-sum(row["text_analyses"] > 1 for row in coverage),
                -sum(row["pdf_analyses"] > 0 for row in coverage), rank)

    feasible = []
    for pair in combinations(eligible, 2):
        left, right = pair
        if (normalize_firm(left["firm"]) == normalize_firm(right["firm"])
                or left["pdf"]["sha256"] == right["pdf"]["sha256"]
                or left["archived_analyze_geometry"]["text_snapshot_sha256"]
                == right["archived_analyze_geometry"]["text_snapshot_sha256"]):
            continue
        analyze = sum(len(row["archived_analyze_geometry"]["chunks"]) for row in pair)
        initial = provider_initial_screen(analyze)
        if (sum(initial.values()) + SCREEN_REPAIR_HEADROOM <= sum(PROVIDER_CAPS.values())
                and all(initial[engine] <= cap for engine, cap in PROVIDER_CAPS.items())):
            feasible.append(pair)
    require(feasible, "no held-out two-firm pair fits the authorized four-arm screen")
    selected = list(min(feasible, key=ranking))
    pins = {str(path): sha for path, sha in archive_locations.items()}
    pins[str(sizing.FRAME)] = audit["source_list_sha256"]
    pins.update({row[key]["path"]: row[key]["sha256"] for row in selected for key in ("markdown", "pdf")})
    mixed.verify_files(pins)
    stats = {
        "seed": SEED, "eligible_documents": len(eligible), "excluded_normalized_firms": len(old_firms),
        "feasible_pairs": len(feasible), "ordered_aliases": [row["source_alias"] for row in selected],
        "preference": "prefer two multipart documents, then two actively selected PDFs, then seeded pair rank",
        "run_order": "pinned source manifest order",
    }
    return selected, pins, stats, archive[frozen.ROOT / frozen.PLAN]


def create_source_inputs(root):
    """Publish exact source materials for the independent pre-output readers."""
    private_root(root)
    task23.require_unused(root)
    selected, _, _, _ = draw()
    reference_dir = root / "reference"
    reference_dir.mkdir(mode=0o700)
    inputs = []
    frames_root = reference_dir / "source-review"
    frames_root.mkdir(mode=0o700)
    sources = {source.source_id: source for source in mixed.ingest.load_sources(sizing.FRAME)}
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
    "I approve one live comparison of these four arms on two documents, with at most 100 launches "
    "in total and US$0 incremental spend, using the Task 23 billing, concurrency and launcher guards. "
    "Record this in the brief before dispatch. If the exact scope would exceed any of these limits, stop and ask me."
)
SCOPE = "scope.json"
SOURCES = "sources.csv"
TASK23_LAUNCHER_SHA = "70fc99dfafbff319a53a1a2e1a4c283463456c21742825f320c0df9bd5668552"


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
                        for key in ("asset_leaf", "asset_scope", "direction"))
                and taxonomy.is_valid_label(item["asset_leaf"]) and item["direction"] in VALID_VIEWS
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


def budget(selected, inherited):
    descriptions = [row["archived_analyze_geometry"] for row in selected]
    envelope = frozen.task20.budget({arm: descriptions for arm in ARMS})
    hard_limits = inherited["budget"]["arms"]["treatment"]["attempts_by_provider"]
    per_arm = COMBINED_CAP // len(ARMS)
    initial = provider_initial_screen(sum(len(row["chunks"]) for row in descriptions))
    require(sum(initial.values()) + SCREEN_REPAIR_HEADROOM <= per_arm
            and all(initial[engine] <= hard_limits[engine] for engine in initial)
            and len(ARMS) * per_arm == COMBINED_CAP, "the four-arm scope exceeds its launch authorization")
    return {
        "arms": {arm: {
            "logical_requests": limits["logical_requests"], "attempts_by_stage": limits["attempts_by_stage"],
            "worst_case_stage_envelope": limits["launch_limit"],
            "initial_analyze_plus_max_checker": limits["expected_mandatory_initial_launches"],
            "launch_limit": per_arm, "attempts_by_provider": hard_limits,
        } for arm, limits in envelope["arms"].items()},
        "combined_launch_limit": COMBINED_CAP,
        "max_repairs_per_request": envelope["max_repairs_per_request"],
        "feasibility_screen": {
            "conditional_initials": CONDITIONAL_SCREEN, "provider_initials": initial,
            "screen_headroom": SCREEN_REPAIR_HEADROOM,
        },
    }


def profile(inherited):
    task23_plan = mixed.read_pinned(task23.ROOT / "scope.json", task23.SCOPE_SHA)
    common_keys = ("transport", "tool_paths", "tool_sha256", "render_library_versions", "policy",
                   "conventions_sha256", "billing")
    default = mixed.stage_settings()
    revised = task23_plan["analyze_prompt_files"]["treatment"]
    qualifier = PROMPTS_DIR / "analyze_qualifiers.md"
    require(all(task23_plan[key] == inherited[key] for key in common_keys)
            and default == inherited["stage_settings"]["control"]
            and task23_plan["stage_settings"]["treatment"] == inherited["stage_settings"]["treatment"]
            and revised["path"] == inherited["treatment_prompt"]
            and revised["sha256"] == inherited["stage_settings"]["treatment"]["analyze"]["prompt_sha256"]
            and digest(Path(revised["path"])) == revised["sha256"]
            and mixed.BILLING == inherited["billing"]
            and digest(mixed.run.CONVENTIONS_FILE) == inherited["conventions_sha256"]
            and inherited["render_library_versions"] == {name: version(name) for name in ("pypdfium2", "Pillow")}
            and inherited["transport"] == transport.transport_profile(
                {name: Path(path) for name, path in inherited["tool_paths"].items()}, mixed.STAGES,
            ), "the Task 23 prompt, model matrix, policy, libraries or transport differ")
    qualifier_pin = {"path": str(qualifier), "sha256": digest(qualifier)}
    require(qualifier_pin["sha256"] not in (revised["sha256"], default["analyze"]["prompt_sha256"]),
            "the opt-in qualifier prompt must be distinct")
    prompts = {"R1": revised, "R2": revised, "Q1": qualifier_pin, "Q2": qualifier_pin}
    stages = {arm: {**default, "analyze": {**default["analyze"], "prompt_sha256": prompt["sha256"]}}
              for arm, prompt in prompts.items()}
    scripts = inherited["comparison_files"] | {
        str(REPO / "scripts" / name): sha for name, sha in task23.INHERITED_SCRIPTS.items()
    } | {str(REPO / "scripts" / "run_task23_review_savings.py"): TASK23_LAUNCHER_SHA, str(SCORER): digest(SCORER)}
    production_files = mixed.provenance.file_hashes()
    unchanged = {name for name in production_files if name.startswith(("prompts/", "taxonomy/"))}
    unchanged.discard("prompts/analyze_qualifiers.md")
    require({name: production_files[name] for name in unchanged}
            == {name: digest_ for name, digest_ in inherited["product_files"].items()
                if name.startswith(("prompts/", "taxonomy/"))},
            "a default prompt or taxonomy file differs from Task 23")
    tools = inherited["tool_sha256"]
    mixed.verify_files(scripts | tools)
    return {**{key: inherited[key] for key in common_keys},
            "analyze_prompt_files": prompts, "stage_settings": stages, "comparison_files": scripts,
            "runtime_product_files": production_files,
            "runtime_product_implementation_sha256": mixed.provenance.implementation_hash(production_files)}


def ordered_sources(root, selected):
    sources = mixed.ingest.load_sources(root / SOURCES)
    require(len(sources) == len(selected) == 2, "the frozen pilot must have exactly two sources")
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


def sizing_probes(root, sources, selected, manifest, prompts):
    common, _ = sizing.analyze_template()
    unique = {arm: Path(prompts[arm]["path"]).read_text(encoding="utf-8") for arm in ("R1", "Q1")}
    by_arm = {arm: [] for arm in unique}
    with (TemporaryDirectory(prefix=".sizing-", dir=root) as scratch,
          frozen.task21.experiment_profile(), sizing.offline()):
        for source, row, item in zip(sources, selected, manifest["sources"], strict=True):
            local = mixed.ingest.create_snapshot(source, Path(scratch), text_layout=LAYOUT)
            frame = frozen.shared_pdf_input(local)
            description = frozen.describe_inputs(frame)
            task23.verify_geometry(description, row)
            image_by_page = {str(image["physical_page"]): image for image in item["selected_physical_pages"]}
            rendered = transport.render_pages(frame.pdf_native_path, description["selected_physical_pages"],
                                              Path(scratch) / row["source_alias"])
            require({page: image["sha256"] for page, image in rendered.items()}
                    == {page: image["sha256"] for page, image in image_by_page.items()},
                    "the source-only PDF review inputs differ from the independently rendered physical pages")
            for arm, template in unique.items():
                by_arm[arm].append(mixed.analyze_probes(source, frame, description, image_by_page, common, template))
    return by_arm


def scope_data(root, selected, archive, selection, inherited, sources_sha, inputs_sha, reference_sha):
    return {
        "schema_version": 1, "private_destination": str(root), "arm_order": list(ARMS),
        "text_layout": LAYOUT, "target_chars": TARGET_CHARS, "maximum_chars": MAXIMUM_CHARS,
        "selection": selection, "selected_sources": selected, "pinned_archive": archive,
        "sources_csv_sha256": sources_sha, "source_inputs_sha256": inputs_sha, "reference_sha256": reference_sha,
        "routing": routing(root), "score_rules": SCORE_RULES,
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
        require(len(scope["payload_probes"]["R1"]) == len(scope["payload_probes"]["Q1"]) == 2,
                "both distinct prompts must pass the initial and full-ledger payload screen")
        atomic_json(root / SCOPE, scope)
    except BaseException:
        csv_path.unlink(missing_ok=True)
        raise
    prior.sync_directory(root)
    return digest(root / SCOPE)


def verify_payload_probes(probes, selected):
    counts = [len(row["archived_analyze_geometry"]["chunks"]) for row in selected]
    require(set(probes) == {"R1", "Q1"}
            and all([len(chunks) for chunks in probes[arm]] == counts for arm in probes),
            "missing mandatory offline prompt geometry")
    for arm in probes:
        for chunks, row in zip(probes[arm], selected, strict=True):
            for probe, expected in zip(chunks, row["archived_analyze_geometry"]["chunks"], strict=True):
                require(probe["chunk_id"] == expected["chunk_id"]
                        and probe["physical_pages"] == expected["physical_pages"]
                        and probe["initial"]["fits"] is True and probe["full_ledger"]["fits"] is True,
                        "initial or full-ledger prompt geometry differs")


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
    prior_approval = task23.ROOT / task23.APPROVAL
    original = task22.read_private_file(prior_approval, TASK23_APPROVAL_SHA)
    require(original["credits_disabled_confirmation"] == task23.CREDITS_CONFIRMATION,
            "the original written usage credits attestation differs")
    pins.update(archive | reference_pins | scope["comparison_files"] | scope["tool_sha256"])
    pins.update({str(prior_approval): TASK23_APPROVAL_SHA})
    pins.update({str(mixed.provenance.PROJECT_ROOT / path): sha
                 for path, sha in scope["runtime_product_files"].items()})
    pins.update({item["path"]: item["sha256"] for item in scope["analyze_prompt_files"].values()})
    mixed.verify_files(pins)
    return scope, ordered_sources(root, selected), pins


def approval_line(approval_sha):
    return f"Task 24 live approval SHA-256 `{approval_sha}`."


def approval_scope(root, scope, scope_sha, launcher_sha):
    launcher = Path(__file__).resolve()
    executable = Path(sys.executable).resolve()
    require(digest(launcher) == launcher_sha, "the reviewed Task 24 launcher digest differs")
    return {
        "schema_version": 1, "private_root": str(root), "user_authorization": USER_APPROVAL,
        "scope_sha256": scope_sha, "sources_csv_sha256": scope["sources_csv_sha256"],
        "source_inputs_sha256": scope["source_inputs_sha256"], "reference_sha256": scope["reference_sha256"],
        "historical_credits_attestation_sha256": TASK23_APPROVAL_SHA,
        "budget": scope["budget"], "billing": scope["billing"], "stage_settings": scope["stage_settings"],
        "runtime_product_implementation_sha256": scope["runtime_product_implementation_sha256"],
        "code_sha256": {str(launcher): launcher_sha, str(executable): digest(executable)},
    }


def record_approval(root, scope_sha, launcher_sha, user_text):
    require(user_text == USER_APPROVAL, "record the current exact Task 24 approval from the user")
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
            "the exact written authorization receipt is absent from the committed Task 24 brief")
    pins.update(receipt["code_sha256"])
    pins.update({str(path): approval_sha, str(BRIEF): digest(BRIEF)})
    mixed.verify_files(pins)
    return scope, sources, pins


def dispatch_plan(scope, descriptions, images):
    return {**scope, "arm_sources": {arm: descriptions for arm in ARMS}, "image_pins": images}


def dispatcher_input(plan, route, arm):
    path = plan["analyze_prompt_files"][arm]["path"]
    return frozen.dispatcher_input({**plan, "baseline_prompt": path, "treatment_prompt": path}, route, arm)


def verify_review_images(root, scope, images):
    reference = task22.read_private_file(root / REFERENCE_INPUTS, scope["source_inputs_sha256"])
    for source, item in zip(scope["selected_sources"], reference["sources"], strict=True):
        expected = {str(image["physical_page"]): image["sha256"] for image in item["selected_physical_pages"]}
        actual = {page: image["sha256"] for page, image in images[source["source_id"]].items()}
        require(actual == expected, "live page images differ from the sealed source-only review images")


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
                receipts[arm] = task22.publish_arm(plan, sources, frames, prompt, dispatcher)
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
        print(f"Task 24 {args.action} stopped ({type(error).__name__}).", file=sys.stderr)
        if isinstance(error, prior.ComparisonError):
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
