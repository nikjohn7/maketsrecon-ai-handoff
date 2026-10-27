"""Read-only qv3 guards and comparisons, also testable with synthetic data.

Mismatch messages contain counts/column names, never private cell contents.
Normalization intentionally does not collapse internal spaces, case, punctuation,
or row duplicates. Only explicitly identified current client CSVs decode the
spreadsheet transport escape, after validating its exact canonical encoding.
"""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import tempfile


RUNS = Path("client-runs/runs-23102026-16rows")
COMBINED = RUNS / "oct26md-qv3-combined"
SPLITS = tuple(f"oct26md-qv3-split{i}" for i in (1, 2, 3))
REPO = Path(__file__).resolve().parents[1]
REFERENCE = REPO / "reference/qv3_reference.json"


class ReferenceUnavailable(ValueError):
    pass


def scratch_base():
    private_tmp = Path('/private/tmp')
    return private_tmp if private_tmp.is_dir() else Path(tempfile.gettempdir())


def safe_scratch_base(poc):
    base = scratch_base().resolve()
    if base.is_relative_to(REPO.resolve()) or base.is_relative_to(Path(poc).resolve()):
        raise ValueError('scratch base must be outside product and POC repositories')
    return base


def reference_path(root, relative):
    """Refuse traversal/symlink escapes from the read-only reference root."""
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ReferenceUnavailable("qv3 reference unavailable: path outside POC root")
    return path


def verify_reference(root, manifest_path=REFERENCE):
    """D1: all 199 artifacts AND the 32 independently pinned intake documents."""
    if not root or not Path(root).is_dir():
        raise ReferenceUnavailable(
            "qv3 reference unavailable: set MR_POC_ROOT to the unchanged POC checkout"
        )
    root = Path(root).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    groups = (manifest["files"], manifest["client_input_documents_from_intake_manifest"])
    for group in groups:
        for relative, expected in group.items():
            path = reference_path(root, relative)
            try:
                content = path.read_bytes()
            except OSError as exc:
                raise ReferenceUnavailable(
                    f"qv3 reference unavailable: missing/unreadable {relative}"
                ) from exc
            if len(content) != expected["bytes"] or hashlib.sha256(content).hexdigest() != expected["sha256"]:
                raise ReferenceUnavailable(f"qv3 reference unavailable: altered {relative}")
    intake = json.loads((root / RUNS / "intake-manifest.json").read_text(encoding="utf-8"))
    declared = {
        source[kind]["path"]: {key: source[kind][key] for key in ("bytes", "sha256")}
        for source in intake["sources"] for kind in ("markdown", "pdf")
    }
    if declared != groups[1]:
        raise ReferenceUnavailable("qv3 reference unavailable: intake pin set differs")
    return root


def text(value):
    value = "" if value is None else str(value)
    return "\n".join(line.rstrip() for line in value.removeprefix("\ufeff").replace("\r\n", "\n").split("\n"))


def csv_table(path, *, spreadsheet_escaped=False):
    """Read literal legacy cells by default; decode only known current exports."""
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames
        if not columns or len(columns) != len(set(columns)):
            raise AssertionError("missing/duplicate CSV headers")
        rows = list(reader)
    if any(None in row or any(v is None for v in row.values()) for row in rows):
        raise AssertionError("ragged CSV row")
    if spreadsheet_escaped:
        from marketsrecon.csvio import read_csv, spreadsheet_cell
        decoded_columns, decoded = read_csv(path, spreadsheet_escaped=True)
        if decoded_columns != columns or len(decoded) != len(rows):
            raise AssertionError("spreadsheet CSV shape changed while reading")
        # Validate the wire representation too: missing required escapes must
        # fail even when the unsafe raw value equals the legacy logical value.
        if any(raw[key] != spreadsheet_cell(logical[key])
               for raw, logical in zip(rows, decoded) for key in columns):
            raise AssertionError("noncanonical spreadsheet CSV encoding")
        rows = decoded
    return columns, rows


def row_counts(rows):
    return Counter(tuple(sorted((text(k), text(v)) for k, v in row.items())) for row in rows)


def assert_rows(actual, expected, *, context="rows", ordered=False):
    if ordered:
        equal = [tuple(sorted((text(k), text(v)) for k, v in row.items())) for row in actual] == [
            tuple(sorted((text(k), text(v)) for k, v in row.items())) for row in expected
        ]
    else:
        equal = row_counts(actual) == row_counts(expected)
    if not equal:
        a, e = row_counts(actual), row_counts(expected)
        raise AssertionError(
            f"{context}: {len(actual)} actual / {len(expected)} expected rows; "
            f"{sum((a-e).values())} unexpected / {sum((e-a).values())} missing "
            f"(order {'checked' if ordered else 'ignored'}, duplicates retained)"
        )


def assert_csv(actual, expected, *, ordered=False, spreadsheet_escaped=False):
    # The encoding option applies to actual/current output only. In particular,
    # a leading apostrophe in the legacy reference is never auto-decoded.
    ac, ar = csv_table(actual, spreadsheet_escaped=spreadsheet_escaped)
    ec, er = csv_table(expected)
    if set(ac) != set(ec):
        raise AssertionError("CSV columns differ")
    assert_rows(ar, er, context=Path(actual).name, ordered=ordered)


def xlsx_table(path):
    from openpyxl import load_workbook
    workbook = load_workbook(path, read_only=True, data_only=False)
    try:
        if len(workbook.worksheets) != 1:
            raise AssertionError("expected one XLSX worksheet")
        cells = list(workbook.active.iter_rows())
        values = [[cell.value for cell in row] for row in cells]
        formulas = {(row_index, column_index) for row_index, row in enumerate(cells)
                    for column_index, cell in enumerate(row) if cell.data_type == 'f'}
    finally:
        workbook.close()
    if not values:
        raise AssertionError("empty XLSX worksheet")
    columns = [text(v) for v in values[0]]
    if not all(columns) or len(set(columns)) != len(columns):
        raise AssertionError("missing/duplicate XLSX headers")
    return columns, [{key: text(v) for key, v in zip(columns, row)} for row in values[1:]], formulas


def assert_xlsx(actual, expected):
    ac, ar, af = xlsx_table(actual)
    ec, er, ef = xlsx_table(expected)
    if af != ef:
        raise AssertionError('XLSX formula positions differ')
    if af:
        raise AssertionError('generated XLSX contains formula cells')
    if ac != ec:
        raise AssertionError("XLSX columns/order differ")
    assert_rows(ar, er, context=Path(actual).name, ordered=True)


def assert_twins(csv_path, xlsx_path, *, spreadsheet_escaped=False):
    cc, cr = csv_table(csv_path, spreadsheet_escaped=spreadsheet_escaped)
    xc, xr, _ = xlsx_table(xlsx_path)
    if cc != xc:
        raise AssertionError("CSV/XLSX columns/order differ")
    assert_rows(cr, xr, context="CSV/XLSX cells", ordered=True)


def normalize_work_paths(payload, prefix):
    """Replace only known generated work prefixes, retaining filenames/fields."""
    def path(value):
        if not value:
            return value
        try:
            return "<work>/" + Path(value).relative_to(prefix).as_posix()
        except ValueError as exc:
            raise AssertionError("generated path outside expected source work directory") from exc
    if isinstance(payload, list):
        return [{**chunk, "source_path": path(chunk["source_path"])} for chunk in payload]
    return {**payload, "pdf_file": path(payload["pdf_file"])}


def docx_text(path):
    """Paragraph order and hyperlink text, independent of ZIP bytes/metadata."""
    from docx import Document
    document = Document(path)
    return [text(paragraph.text) for paragraph in document.paragraphs]


def sources(root, split):
    """Resolve saved source CSV paths in place without changing process cwd."""
    from marketsrecon.ingest import SourceRecord, slugify
    rows = csv_table(root / RUNS / "splits" / f"split-{split}.csv")[1]
    return [SourceRecord(
        source_id=slugify(f"{row['Firm']} {row['Title']}"), firm=row["Firm"],
        date="", source=row["Title"], url=row["Source Link"],
        resolved_url=row["Source Link"], source_type="md",
        local_path=reference_path(root, row["local_file"]),
        pdf_path=reference_path(root, row["pdf_file"]),
    ) for row in rows]
