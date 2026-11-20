"""Client export from authoritative results, with saved-CSV compatibility.

This deterministic projection keeps the client-facing format:

- the four structured commentary columns replace `Full Commentary` (parsed
  from the blob for legacy rows, taken directly from new rows);
- internal diagnostics (`basis`, `checker_strength`, `call_language`,
  `quote_match`) are dropped - they confused readers and one was undocumented;
- `char:` locators (HTML / transcript chunk offsets) are blank, keeping any
  figure name that followed them;
- reconciliation decisions, unresolved rows and review flags are preserved;
- the files are written as BOM-prefixed UTF-8 with single-line cells, plus a
  native .xlsx twin (see src/csvio.py).

Usage:
    python -m marketsrecon.export --results <results.json> --out-dir <dir>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from marketsrecon.commentary import append_note, commentary_from_row, row_columns
from marketsrecon.csvio import clean_cell, read_csv, write_csv_and_xlsx

CLIENT_COLUMNS = (
    "Firm",
    "Date",
    "Source",
    "URL",
    "Sub-Asset Class",
    "Asset Class Category",
    "Canva Groupings",
    "Asset Class",
    "View",
    "Reasoning",
    "Verbatim Evidence",
    "Locator",
    "Reviewer Notes",
    "confidence",
    "band",
    "review_flag",
)

CLIENT_FAILURE_COLUMNS = (
    "Firm",
    "Source",
    "Sub-Asset Class",
    "View (proposed)",
    "What happened",
    "Explanation",
    "Evidence / notes",
)

SHARED_KEY_MARKER = "Also held by this firm:"

# A row is a review item when its notes record a judgment made or dodged.
# Everything else the pipeline appends (caps, evidence-check detail, call
# language) is information the band already carries.
JUDGMENT_MARKERS = (
    "Arbiter:",
    "Sibling consistency:",
    "Implied-call challenge",
    "Checker: unconfirmed",
    "Checker: not run",
    "could not be ranked",
    # A same-firm, same-asset pair is a judgment only when the views conflict:
    # a rule picked one ("this row kept by ...") or none could ("a human should
    # decide"). A same-view merge ("Also held by this firm: the same view in
    # ...") decides nothing and is not flagged.
    "this row kept by",
    "Merged from related assets:",
    "a human should decide",
)


def normalize_row(row: dict[str, str]) -> dict[str, str]:
    """A copy of the row with the structured columns present and current
    (rendered from the row's commentary) and reader-facing locators."""
    out = dict(row)
    commentary = commentary_from_row(row)
    out.update(row_columns(commentary))
    return out


def _leaf_key(label: str) -> str:
    return " ".join((label or "").split()).lower()


def _notes(row: dict[str, str]) -> str:
    return row.get("Reviewer Notes") or row.get("Full Commentary") or ""


def recompute_review_flags(rows: list[dict[str, str]]) -> int:
    """Apply the review-flag policy to rows produced under the old one (every
    Medium row was flagged). Low score → strong_review; UNCERTAIN view or a
    judgment marker in the notes → review; otherwise none. Returns the number
    of rows whose flag changed."""
    changed = 0
    for row in rows:
        try:
            score = int((row.get("confidence") or "").strip())
        except ValueError:
            score = None
        notes = _notes(row)
        if score is not None and score < 50:
            flag = "strong_review"
        elif (row.get("View") or "").strip() == "UNCERTAIN" or any(m in notes for m in JUDGMENT_MARKERS):
            flag = "review"
        else:
            flag = "none"
        if (row.get("review_flag") or "none") != flag:
            row["review_flag"] = flag
            changed += 1
    return changed


def annotate_nearleaf_winners(rows: list[dict[str, str]], audit_csv: str | Path) -> int:
    """Near-leaf merges made before 2026-10 flagged their survivor without a
    note. Read the stage's audit file and write the note those rows now carry
    natively, so the flag is explained (and survives recompute). Returns the
    number of rows annotated."""
    from marketsrecon.normalize import normalize_firm

    _, audit = read_csv(audit_csv)
    folded: dict[tuple[str, str], list[str]] = {}
    for entry in audit:
        action = (entry.get("mapping_action") or "").strip()
        canonical = (entry.get("canonical_leaf") or "").strip()
        if action not in {"merged", "superseded"} or not canonical:
            continue
        key = (normalize_firm(entry.get("Firm", "")), _leaf_key(canonical))
        leaf = (entry.get("original_leaf") or "").strip()
        if leaf and leaf not in folded.setdefault(key, []):
            folded[key].append(leaf)
    annotated = 0
    for row in rows:
        key = (normalize_firm(row.get("Firm", "")), _leaf_key(row.get("Sub-Asset Class", "")))
        leaves = folded.get(key)
        if not leaves or "Merged from related assets:" in _notes(row):
            continue
        append_note(
            row,
            "Merged from related assets: "
            + ", ".join(f"'{leaf}'" for leaf in leaves)
            + f" (read as one call on '{row.get('Sub-Asset Class', '')}'; review recommended).",
        )
        annotated += 1
    return annotated


def resolve_shared_keys(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """One row per (firm, sub-asset class), resolved exactly as reconcile does:
    same view → merged, conflicting → precedence ladder with the loser(s) sent
    to the failures file; no unique winner → every row kept and flagged with a
    note naming the others. Rows already carrying the shared-key note are left
    alone (idempotent). Returns (rows, client failure rows)."""
    from marketsrecon import reconcile
    from marketsrecon.assemble import client_failure_label
    from marketsrecon.normalize import normalize_firm

    groups: dict[tuple[str, str], list[int]] = {}
    for index, row in enumerate(rows):
        key = (normalize_firm(row.get("Firm", "")), _leaf_key(row.get("Sub-Asset Class", "")))
        groups.setdefault(key, []).append(index)

    emitted: dict[int, dict[str, str] | None] = {}
    failures: list[dict[str, str]] = []
    for key, indexes in groups.items():
        if len(indexes) < 2 or any(SHARED_KEY_MARKER in _notes(rows[i]) for i in indexes):
            continue
        members = [reconcile.row_from_raw(rows[i], "export", i) for i in indexes]
        views = {m.view for m in members}
        if len(views) == 1:
            merged, winner, losers = reconcile.merge_same_view(members)
            append_note(
                merged,
                "Also held by this firm: the same view in "
                + "; ".join(f"'{r.source_title}'" + (f" ({r.date})" if r.date else "") for r in losers)
                + "; merged to keep one row per asset.",
            )
            emitted[winner.index] = merged
            code = reconcile.REASON_MERGED
            for loser in losers:
                emitted[loser.index] = None
                failures.append(_failure_row(loser, code, (
                    f"same {loser.view} view on '{loser.raw.get('Sub-Asset Class', '')}' merged into the "
                    f"kept row from {winner.source_title}; wording preserved in the merged row"
                )))
            continue
        winner, rule, detail = reconcile.resolve_conflict(members)
        if winner is None:
            for member in members:
                out = dict(member.raw)
                others = "; ".join(
                    f"{m.view} in '{m.source_title}'" + (f" ({m.date})" if m.date else "")
                    for m in members if m is not member
                )
                append_note(out, f"Also held by this firm: {others} on the same asset; no rule picks one, a human should decide.")
                out["review_flag"] = "review"
                emitted[member.index] = out
            continue
        out = dict(winner.raw)
        losers = [m for m in members if m is not winner]
        append_note(
            out,
            "Also held by this firm: "
            + "; ".join(f"{m.view} in '{m.source_title}'" + (f" ({m.date})" if m.date else "") for m in losers)
            + f" on the same asset; this row kept by {rule} ({detail}), the other view is listed in the failures file.",
        )
        out["review_flag"] = "review"
        emitted[winner.index] = out
        for loser in losers:
            emitted[loser.index] = None
            failures.append(_failure_row(loser, reconcile.REASON_SUPERSEDED, (
                f"{loser.view} superseded by {winner.source_title}'s {winner.view} ({rule}: {detail})"
            )))

    resolved: list[dict[str, str]] = []
    for index, row in enumerate(rows):
        if index in emitted:
            if emitted[index] is not None:
                resolved.append(emitted[index])  # type: ignore[arg-type]
        else:
            resolved.append(row)
    return resolved, failures


def _failure_row(member, code: str, notes: str) -> dict[str, str]:
    from marketsrecon.assemble import client_failure_label

    what_happened, explanation = client_failure_label(code)
    return {
        "Firm": member.firm,
        "Source": member.source_title,
        "Sub-Asset Class": member.raw.get("Sub-Asset Class", ""),
        "View (proposed)": member.view,
        "What happened": what_happened,
        "Explanation": explanation,
        "Evidence / notes": notes,
    }


def _label_rank() -> dict[str, int]:
    from marketsrecon.assemble import CLIENT_FAILURE_LABELS

    ranks: dict[str, int] = {}
    for rank, (label, _) in enumerate(CLIENT_FAILURE_LABELS.values()):
        ranks.setdefault(label, rank)
    return ranks


def _failure_key(row: dict[str, str]) -> tuple[tuple[str, str], ...]:
    # Compared as written to disk (single-line cells), so a row read back from
    # a failures file matches the same row built in memory.
    return tuple(sorted((k, clean_cell(v or "")) for k, v in row.items()))


def merge_failure_rows(existing: list[dict[str, str]], added: list[dict[str, str]]) -> list[dict[str, str]]:
    """Append new client failure rows in label-block order (stable within a
    label), matching the pipeline's importance sort. Exact repeats are listed
    once: the same candidate proposed in several chunks reads identically in
    the client columns, and re-exporting a run whose failures file already
    holds its shared-key losers must not list them twice."""
    ranks = _label_rank()
    seen: set[tuple[tuple[str, str], ...]] = set()
    rows: list[dict[str, str]] = []
    for row in [*existing, *added]:
        key = _failure_key(row)
        if key not in seen:
            seen.add(key)
            rows.append(row)
    return sorted(rows, key=lambda r: ranks.get(r.get("What happened", ""), -1))


def _project_client_rows(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], dict[str, int]]:
    projected = [{column: row.get(column, "") for column in CLIENT_COLUMNS} for row in rows]
    stats = {
        "rows_in": len(rows),
        "rows_out": len(projected),
        "review_rows": sum(row["review_flag"] in {"review", "strong_review"} for row in projected),
        "blank_locators": sum(not row["Locator"] for row in projected),
        "merged_rows": sum("||||" in row["Verbatim Evidence"] for row in projected),
    }
    return projected, stats


def client_rows(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, int]]:
    """Project saved rows and source-stage diagnostics."""
    projected, stats = _project_client_rows([normalize_row(row) for row in rows])
    return projected, [], stats


def _write_client_files(out: Path, rows, stats, failures, stem: str) -> dict[str, object]:
    csv_path, xlsx_path = write_csv_and_xlsx(out / f"{stem}.csv", CLIENT_COLUMNS, rows)
    report = {**stats, "output_csv": str(csv_path), "output_xlsx": str(xlsx_path)}
    if failures is not None:
        f_csv, f_xlsx = write_csv_and_xlsx(out / "failures-client.csv", CLIENT_FAILURE_COLUMNS, failures)
        report.update(failure_rows=len(failures), failures_csv=str(f_csv), failures_xlsx=str(f_xlsx))
    return report


def write_client_files(
    out_dir: str | Path,
    output_rows: list[dict[str, str]],
    failure_rows: list[dict[str, str]] | None = None,
    *,
    stem: str = "output-client",
) -> dict[str, object]:
    """Write the client twin of intermediate diagnostic rows or saved CSVs."""
    projected, _, stats = client_rows(output_rows)
    failures = merge_failure_rows(failure_rows, []) if failure_rows is not None else None
    return _write_client_files(Path(out_dir), projected, stats, failures, stem)


def _write_report(out_dir: Path, report: dict[str, object], inputs: list[Path], captured: dict) -> None:
    from marketsrecon import provenance

    lines = provenance.stage_lines("export", inputs, captured=captured)
    (out_dir / "export-report.md").write_text(render_report(report) + "\n" + "\n".join(lines), encoding="utf-8")


def export(results_path: str | Path, out_dir: str | Path, *, stem: str = "output-client") -> dict[str, object]:
    """Write client CSV/XLSX and failures from a validated results file."""
    from marketsrecon import provenance, result_projection, results

    path, out = Path(results_path), Path(out_dir)
    captured = provenance.capture_stage([path])
    data = results.load_results(path.read_text(encoding="utf-8"))
    rows, stats = _project_client_rows(result_projection.output_rows(data))
    failures, _ = result_projection.failure_client_rows(data)
    report = _write_client_files(out, rows, stats, failures, stem)
    _write_report(out, report, [path], captured)
    return report


def export_saved_csv(
    output_csv: str | Path,
    out_dir: str | Path,
    *,
    failures_csv: str | Path | None = None,
    failures_spreadsheet_escaped: bool = False,
) -> dict[str, object]:
    """Re-export saved CSVs for historical comparisons with no result contract."""
    from marketsrecon import provenance

    inputs = [Path(output_csv)]
    if failures_csv is not None:
        inputs.append(Path(failures_csv))
    captured = provenance.capture_stage(inputs)
    _, rows = read_csv(output_csv)
    failures = read_csv(failures_csv, spreadsheet_escaped=failures_spreadsheet_escaped)[1] if failures_csv is not None else None
    report = write_client_files(out_dir, rows, failures)
    _write_report(Path(out_dir), report, inputs, captured)
    return report


def render_report(report: dict[str, object]) -> str:
    lines = ["# Client export report", ""]
    for key, value in report.items():
        lines.append(f"- {key}: {value}")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m marketsrecon.export",
        description="Write the client-facing CSV and XLSX from authoritative results.",
    )
    parser.add_argument("--results", required=True, type=Path, help="validated reconciled results.json")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--stem", default="output-client", help="file stem for the client output (default output-client)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = export(args.results, args.out_dir, stem=args.stem)
    print(render_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
