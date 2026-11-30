"""Freeze and verify a private, pre-label paired-PDF audit without model calls."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import tempfile
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from sampling import build_sampling_design

from marketsrecon import pdfinventory, provenance, reconcile, run
from marketsrecon.engine_settings import resolve_engine_settings
from marketsrecon.ingest import PDF_PAGE_CHUNK_SIZE, _flagged_pdf_chunks, load_sources
from marketsrecon.resources import PACKAGE_ROOT
from marketsrecon.results import document_version_id


SCHEMA_VERSION = 1
ORIGINS = {"PDF": "original_pdf", "HTML": "saved_html_render"}
TOOLS = Path(__file__).resolve().parent
PRODUCT_ROOT = PACKAGE_ROOT.parents[1]
RUBRIC_PATH = TOOLS / "reviewer-rubric.md"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def planned_chunks(pdf: Path, selected: tuple[int, ...]) -> list[dict]:
    chunks = _flagged_pdf_chunks(pdf, selected)
    require(tuple(page for chunk in chunks for page in chunk.pages) == selected,
            "planned chunks must cover every production flag exactly once")
    return [{"chunk_id": chunk.chunk_id, "pages": list(chunk.pages)} for chunk in chunks]


def page_rows(reports, document: str, pdf_hash: str, origin: str) -> list[dict]:
    rows = []
    for report in reports:
        page_id = sha256(f"{document}\n{pdf_hash}\n{report.page}\n".encode())
        shadow = (not report.flagged and report.excluded != "boilerplate"
                  and report.image_area >= pdfinventory.SHADOW_MIN_IMAGE_AREA)
        rows.append({"page_id": page_id, "document_version_id": document,
                     "pdf_sha256": pdf_hash, "origin": origin, "shadow_addition": shadow,
                     **asdict(report)})
    return rows


def build_frame(source_list: Path, render_audit: list[dict], expected_sources: int) -> tuple[list, list]:
    records = load_sources(source_list)
    require(len(records) == expected_sources, f"expected {expected_sources} source rows, found {len(records)}")
    by_source = {(row["firm"], row["title"]): row for row in render_audit}
    require(len(by_source) == len(render_audit) == expected_sources, "render audit source coverage differs")
    require(len({row["index_row"] for row in render_audit}) == expected_sources,
            "duplicate source index in render audit")
    sources = []
    pages = []
    for position, record in enumerate(records, start=1):
        where = f"source list row {position}"
        audit = by_source.pop((record.firm, record.source), None)
        require(audit is not None, f"{where}: no matching render-audit row")
        origin = ORIGINS[audit["original_format"]]
        require(record.source_type == "md" and record.local_path is not None,
                f"{where}: expected a local Markdown input")
        md = record.local_path.resolve(strict=True)
        pdf = record.pdf_path.resolve(strict=True) if record.pdf_path is not None else None
        audited_pdf = audit.get("pdf_file")
        require(pdf == (Path(audited_pdf).resolve(strict=True) if audited_pdf else None),
                f"{where}: PDF path differs from the render audit")
        md_hash = file_sha256(md)
        pdf_hash = file_sha256(pdf) if pdf else None
        require(pdf_hash == audit.get("pdf_sha256"), f"{where}: PDF digest differs from the render audit")
        doc = document_version_id(record.source_id, md_hash, pdf_hash)
        exceptions = []
        page_count = None
        selected = ()
        chunks = []
        shadow_chunks = []
        shadow_additions = []
        if pdf is None:
            exceptions.append("absent_pdf")
        else:
            reports = pdfinventory.page_reports(md, pdf)
            expected_pages = audit.get("page_count")
            require(type(expected_pages) is int and expected_pages > 0,
                    f"{where}: no usable render-audit page count")
            page_count = len(reports)
            require(tuple(report.page for report in reports) == tuple(range(1, expected_pages + 1)),
                    f"{where}: missing, duplicate or out-of-order physical pages")
            selected = tuple(report.page for report in reports if report.flagged)
            require(list(selected) == audit["flagged_pages"] and len(selected) == audit["flagged_page_count"],
                    f"{where}: recomputed production flags differ from the render audit")
            source_pages = page_rows(reports, doc, pdf_hash, origin)
            shadow_additions = [page["page"] for page in source_pages if page["shadow_addition"]]
            chunks = planned_chunks(pdf, selected)
            shadow_chunks = planned_chunks(pdf, tuple(sorted([*selected, *shadow_additions])))
            pages.extend(source_pages)
            require(file_sha256(pdf) == pdf_hash, f"{where}: PDF changed during the scan")
        require(file_sha256(md) == md_hash, f"{where}: Markdown changed during the scan")
        sources.append({
            "source_order": position, "source_id": record.source_id, "firm": record.firm,
            "title": record.source, "date": record.date, "url": record.url, "origin": origin,
            "markdown_path": str(md), "source_sha256": md_hash,
            "pdf_path": str(pdf) if pdf else None, "pdf_sha256": pdf_hash, "document_version_id": doc,
            "pdf_page_count": page_count, "selected_pages": list(selected),
            "shadow_addition_pages": shadow_additions, "planned_paired_pdf_chunks": chunks,
            "planned_shadow_paired_pdf_chunks": shadow_chunks,
            "render_audit_index_row": audit["index_row"],
            "render_observations": {key: audit[key] for key in (
                "render_started_at", "render_seconds", "failed_images", "render_base_url",
                "previous_blank_pdf_sha256", "render_error") if key in audit},
            "page_frame_exceptions": exceptions,
        })
    require(len({page["page_id"] for page in pages}) == len(pages), "duplicate page ID in the frame")
    return sources, pages


def reference_config() -> dict:
    args = run.build_parser().parse_args(["--sources", "unused", "--run-id", "unused"])
    matrix = {}
    for stage, prefix in {"analyze": "", "checker": "checker_", "arbiter": "arbiter_",
                          "grouper": "grouper_", "quote_visual": "quote_visual_",
                          "shared_evidence": "evidence_"}.items():
        engine = getattr(args, prefix + "engine")
        # The analyzer's codex fallback is resolved in run.main after CLI parsing.
        model = getattr(args, prefix + "model") or "gpt-6.2-sol"
        model, effort = resolve_engine_settings(engine, model, getattr(args, prefix + "effort"))
        matrix[stage] = {"engine": engine, "model": model, "effort": effort}
    recon = reconcile.build_parser().parse_args(["--outputs", "unused", "--out-dir", "unused"])
    matrix["scope_gate"] = {"engine": recon.engine, "model": reconcile._resolve_model(recon.engine, recon.model),
                            "effort": recon.effort}
    return {"status": "checked_in_defaults_only; future live configuration requires separate authorization",
            "model_settings": matrix, "checker_context": args.checker_context,
            "evidence_gate": not args.no_evidence_gate, "group_notes": args.group_notes,
            "reconcile_scope_gate": not recon.no_llm, "reconcile_near_leaf": recon.near_leaf,
            "future_manifest_gate": "Before comparing final outputs, verify the authorized run configuration "
                                    "and exact processing provenance against the frozen reference. Record "
                                    "and resolve any differences before matching outcomes."}


def pinned_configuration() -> dict:
    files = provenance.file_hashes()
    return {
        "runtime": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                    **{name: version(name) for name in ("pdfplumber", "pdfminer.six", "pypdfium2")}},
        "implementation_sha256": provenance.implementation_hash(files),
        "engine_file_sha256": files,
        "audit_tool_sha256": {name: file_sha256(TOOLS / name) for name in (
            Path(__file__).name, "sampling.py", RUBRIC_PATH.name)},
        "inventory_thresholds": {name: getattr(pdfinventory, name) for name in (
            "MIN_VECTOR_OBJECTS", "MIN_FILLED_CURVES", "MIN_BODY_LINES", "MIN_CHART_RECTS",
            "MIN_ROUND_MARKS", "MIN_VECTOR_AREA", "MIN_CHART_IMAGE_AREA", "SHADOW_MIN_IMAGE_AREA",
            "MIN_TEXT_COVERAGE", "MIN_PAGE_WORDS", "BODY_TOP", "BODY_BOTTOM", "MAX_OBJECT_AREA",
            "MIN_MARK_SIZE", "MAX_MARK_SIZE", "MIN_MARK_ASPECT", "MAX_MARK_ASPECT")},
        "paired_pdf_chunk_size": PDF_PAGE_CHUNK_SIZE,
        "default_configuration_reference": reference_config(),
    }


def blind_packet(sources: list[dict], pages: list[dict], sampling: dict) -> dict:
    by_document = {source["document_version_id"]: source for source in sources}
    picked = {row["page_id"] for row in sampling["pages"] if row["sampled"]}
    selected = []
    for page in pages:
        if page["page_id"] in picked:
            source = by_document[page["document_version_id"]]
            selected.append({"page_id": page["page_id"], "physical_page": page["page"],
                             **{key: source[key] for key in ("firm", "title", "date", "markdown_path", "pdf_path")}})
    require(len(selected) == len(picked), "review packet misses sampled pages")
    selected.sort(key=lambda row: sha256(f"review-order-v1\n{row['page_id']}".encode()))
    return {"schema_version": SCHEMA_VERSION, "pages": selected}


def frame_summary(sources: list[dict], pages: list[dict], sampling: dict) -> dict:
    return {
        "sources": len(sources), "physical_pages": len(pages),
        "production_selected_pages": sum(page["flagged"] for page in pages),
        "shadow_addition_pages": sum(page["shadow_addition"] for page in pages),
        "planned_production_chunks": sum(len(source["planned_paired_pdf_chunks"]) for source in sources),
        "planned_shadow_chunks": sum(len(source["planned_shadow_paired_pdf_chunks"]) for source in sources),
        "sources_with_frame_exceptions": sum(bool(source["page_frame_exceptions"]) for source in sources),
        "sampled_pages": sum(page["sampled"] for page in sampling["pages"]),
    }


def build_bundle(sources_path: Path, render_path: Path, expected_sources: int) -> tuple[dict, dict[str, bytes]]:
    config = pinned_configuration()
    source_list = sources_path.read_bytes()
    render_audit = render_path.read_bytes()
    sources, pages = build_frame(sources_path, json.loads(render_audit), expected_sources)
    missing_pdf = sum(bool(source["page_frame_exceptions"]) for source in sources)
    require(bool(pages) and not missing_pdf,
            f"cannot freeze a complete frame: {missing_pdf} sources have absent PDFs")
    sampling = build_sampling_design(pages)
    require(sources_path.read_bytes() == source_list, "source list changed during the scan")
    require(render_path.read_bytes() == render_audit, "render audit changed during the scan")
    require(config == pinned_configuration(), "configuration changed during the scan")
    artifacts = {
        "source-list.csv": source_list,
        "render-audit.json": render_audit,
        "sources.json": json_bytes({"schema_version": SCHEMA_VERSION, "sources": sources}),
        "pages.json": json_bytes({"schema_version": SCHEMA_VERSION, "pages": pages}),
        "sampling.json": json_bytes(sampling),
        "review-packet.json": json_bytes(blind_packet(sources, pages, sampling)),
        "reviewer-rubric.md": RUBRIC_PATH.read_bytes(),
    }
    manifest = {
        "schema_version": SCHEMA_VERSION, "source_list_path": str(sources_path),
        "render_audit_path": str(render_path),
        "expected_sources": expected_sources, "configuration": config,
        "artifact_sha256": {name: sha256(data) for name, data in artifacts.items()},
        "summary": frame_summary(sources, pages, sampling),
    }
    return manifest, artifacts


def write_private(path: Path, data: bytes) -> None:
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def check_artifacts(root: Path, manifest: dict) -> None:
    expected = {"source-list.csv", "render-audit.json", "sources.json", "pages.json",
                "sampling.json", "review-packet.json", "reviewer-rubric.md"}
    require(set(manifest["artifact_sha256"]) == expected, "unexpected manifest artifact list")
    require({item.name for item in root.iterdir()} == expected | {"manifest.json"},
            "unexpected or missing bundle files")
    require(os.stat(root).st_mode & 0o077 == 0, "bundle directory is not private")
    require(not (root / "manifest.json").is_symlink()
            and os.stat(root / "manifest.json").st_mode & 0o077 == 0, "manifest is not private")
    for name, digest in manifest["artifact_sha256"].items():
        path = root / name
        require(path.is_file() and not path.is_symlink() and path.stat().st_mode & 0o077 == 0,
                f"bundle artifact {name} is not an owner-only file")
        require(file_sha256(path) == digest, f"bundle artifact digest mismatch: {name}")


def freeze(sources: Path, render: Path, out: Path, expected_sources: int) -> str:
    # Resolve the parent without following a destination symlink. Never replace it.
    out = out.parent.resolve(strict=True) / out.name
    git_common_dir = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=PRODUCT_ROOT, check=True, capture_output=True, text=True,
    ).stdout.strip()
    canonical_product_root = Path(git_common_dir).resolve().parent
    for protected in (PRODUCT_ROOT, canonical_product_root, canonical_product_root.parent / "poc"):
        require(not out.is_relative_to(protected.resolve()), "private bundles must stay outside product and the POC")
    require(not os.path.lexists(out), "freeze destination already exists")
    manifest, artifacts = build_bundle(sources.resolve(strict=True), render.resolve(strict=True), expected_sources)
    manifest_data = json_bytes(manifest)
    lock = out.with_name(f".{out.name}.freeze-lock")
    lock.mkdir(mode=0o700)
    try:
        require(not os.path.lexists(out), "freeze destination already exists")
        with tempfile.TemporaryDirectory(prefix=f".{out.name}.", dir=out.parent) as temporary:
            staged = Path(temporary) / "bundle"
            staged.mkdir(mode=0o700)
            for name, data in artifacts.items():
                write_private(staged / name, data)
            write_private(staged / "manifest.json", manifest_data)
            check_artifacts(staged, manifest)
            require(not os.path.lexists(out), "freeze destination already exists")
            staged.rename(out)
    finally:
        lock.rmdir()
    return sha256(manifest_data)


def verify(root: Path, expected_manifest: str) -> str:
    require(root.is_dir() and not root.is_symlink(), "expected a real bundle directory")
    manifest_data = (root / "manifest.json").read_bytes()
    digest = sha256(manifest_data)
    require(digest == expected_manifest, "trusted manifest SHA-256 mismatch")
    manifest = json.loads(manifest_data)
    require(manifest["schema_version"] == SCHEMA_VERSION, "unsupported bundle schema")
    check_artifacts(root, manifest)
    require(manifest["configuration"] == pinned_configuration(), "runtime or pinned configuration differs")
    source_list = Path(manifest["source_list_path"])
    render = Path(manifest["render_audit_path"])
    recomputed, _ = build_bundle(source_list, render, manifest["expected_sources"])
    require(json_bytes(recomputed) == manifest_data, "bundle does not reproduce from its source and configuration pins")
    require(file_sha256(root / "manifest.json") == digest, "manifest changed during verification")
    check_artifacts(root, manifest)
    return digest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    freezer = sub.add_parser("freeze")
    freezer.add_argument("--sources", type=Path, required=True)
    freezer.add_argument("--render-audit", type=Path, required=True)
    freezer.add_argument("--out", type=Path, required=True)
    freezer.add_argument("--expected-sources", type=int, required=True)
    verifier = sub.add_parser("verify")
    verifier.add_argument("--root", type=Path, required=True)
    verifier.add_argument("--expected-manifest-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "freeze":
            digest = freeze(args.sources, args.render_audit, args.out, args.expected_sources)
        else:
            digest = verify(args.root, args.expected_manifest_sha256)
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Audit {args.action} failed: {exc}\n")
    print(f"Audit {args.action} passed. Manifest SHA-256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
