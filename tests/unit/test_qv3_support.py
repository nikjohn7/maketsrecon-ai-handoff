"""Synthetic checks of the regression comparator and fail-closed guard."""
import hashlib
import json

import pytest

from tests.qv3_support import (
    RUNS, ReferenceUnavailable, assert_csv, assert_rows, assert_twins, assert_xlsx,
    csv_table, normalize_work_paths, verify_reference,
)


def test_rows_normalize_transport_but_preserve_meaning():
    assert_rows([{"quote": "\ufeffone  \r\ntwo\t", "view": "U"}],
                [{"view": "U", "quote": "one\ntwo"}])
    assert_rows([{"x": "a"}, {"x": "b"}], [{"x": "b"}, {"x": "a"}])
    for actual, expected in [
        ([{"x": "a"}] * 2, [{"x": "a"}]),
        ([{"x": "a  b"}], [{"x": "a b"}]),
        ([{"view": "U"}], [{"view": "N"}]),
        ([{"x": "'=value"}], [{"x": "=value"}]),
        ([{"x": "a"}], [{"y": "a"}]),
    ]:
        with pytest.raises(AssertionError):
            assert_rows(actual, expected)
    with pytest.raises(AssertionError):
        assert_rows([{"x": "a"}, {"x": "b"}], [{"x": "b"}, {"x": "a"}], ordered=True)


def test_csv_headers_bom_and_bad_rows(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_bytes(b'\xef\xbb\xbfx,y\r\na,b\r\nc,d\r\n')
    b.write_text("y,x\nb,a\nd,c\n")
    assert_csv(a, b)
    for invalid in ("x,x\na,b\n", "x,y\na\n", "x\na,b\n", ""):
        a.write_text(invalid)
        with pytest.raises(AssertionError):
            csv_table(a)


def test_xlsx_compares_cells_and_preserves_row_order(tmp_path):
    from openpyxl import Workbook
    def write(path, rows):
        wb = Workbook()
        for row in rows:
            wb.active.append(row)
        wb.save(path)
        wb.close()
    a, b = tmp_path / "a.xlsx", tmp_path / "b.xlsx"
    write(a, [["view", "score"], ["U", 75], ["N", None]])
    write(b, [["view", "score"], ["U", "75"], ["N", ""]])
    assert_xlsx(a, b)
    csv = tmp_path / "a.csv"
    csv.write_text("view,score\nU,75\nN,\n")
    assert_twins(csv, a)
    write(b, [["view", "score"], ["N", None], ["U", 75]])
    with pytest.raises(AssertionError):
        assert_xlsx(a, b)
    write(b, [["view", "score"], ["U", "=1+1"], ["N", None]])
    with pytest.raises(AssertionError):
        assert_xlsx(a, b)


def test_xlsx_rejects_formula_cells_and_formula_position_differences(tmp_path):
    from openpyxl import Workbook
    def write(path, formula):
        wb = Workbook()
        wb.active.append(['value'])
        cell = wb.active.cell(2, 1, '=1+1')
        if not formula:
            cell.data_type = 's'
        wb.save(path)
        wb.close()
    formula, literal = tmp_path / 'formula.xlsx', tmp_path / 'literal.xlsx'
    write(formula, True)
    write(literal, False)
    with pytest.raises(AssertionError, match='formula positions differ'):
        assert_xlsx(literal, formula)
    with pytest.raises(AssertionError, match='formula positions differ'):
        assert_xlsx(formula, literal)
    with pytest.raises(AssertionError, match='contains formula'):
        assert_xlsx(formula, formula)


def test_scratch_base_fallback_and_containment(tmp_path, monkeypatch):
    from tests import qv3_support as support
    monkeypatch.setattr(support, 'scratch_base', lambda: tmp_path / 'product' / 'tmp')
    monkeypatch.setattr(support, 'REPO', tmp_path / 'product')
    with pytest.raises(ValueError, match='outside product and POC'):
        support.safe_scratch_base(tmp_path / 'poc')
    monkeypatch.setattr(support, 'scratch_base', lambda: tmp_path / 'poc' / 'tmp')
    with pytest.raises(ValueError, match='outside product and POC'):
        support.safe_scratch_base(tmp_path / 'poc')


def test_current_client_csv_preserves_legacy_values_and_native_xlsx(tmp_path):
    from marketsrecon.csvio import write_csv, write_csv_and_xlsx
    values = ["=1+1", "+2", "-3", "@SUM(A1)", "'literal", "'=literal", "''literal", "'", "ordinary"]
    encoded = ["'=1+1", "'+2", "'-3", "'@SUM(A1)", "''literal", "''=literal", "'''literal", "''", "ordinary"]
    rows = [{"value": v} for v in values]
    legacy = write_csv(tmp_path / "legacy.csv", ("value",), rows, spreadsheet_safe=False)
    current, workbook = write_csv_and_xlsx(tmp_path / "current.csv", ("value",), rows)
    assert [r["value"] for r in csv_table(current)[1]] == encoded
    assert csv_table(legacy)[1] == rows  # Literal apostrophes remain in qv3.
    assert csv_table(current, spreadsheet_escaped=True)[1] == rows
    with pytest.raises(AssertionError):
        assert_csv(current, legacy)  # Default comparison stays literal.
    assert_csv(current, legacy, spreadsheet_escaped=True)
    assert_twins(current, workbook, spreadsheet_escaped=True)
    with pytest.raises(AssertionError):
        assert_twins(current, workbook)


@pytest.mark.parametrize("unsafe", ["=1+1", "+2", "-3", "@SUM(A1)", "'literal", "'"])
def test_current_client_csv_requires_the_transport_escape(tmp_path, unsafe):
    import csv
    path = tmp_path / "unsafe.csv"
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["value"])
        writer.writerow([unsafe])
    with pytest.raises(AssertionError, match="noncanonical spreadsheet CSV encoding"):
        # Decoding alone could accept an unsafe =/+/-/@ cell unchanged.
        csv_table(path, spreadsheet_escaped=True)


def test_current_client_csv_extra_escape_is_a_content_change(tmp_path):
    from marketsrecon.csvio import write_csv
    legacy = write_csv(tmp_path / "legacy.csv", ("value",), [{"value": "'literal"}], spreadsheet_safe=False)
    current = write_csv(tmp_path / "current.csv", ("value",), [{"value": "''literal"}])
    # Canonical encoding is valid, but the additional literal quote is data.
    assert csv_table(current, spreadsheet_escaped=True)[1] == [{"value": "''literal"}]
    with pytest.raises(AssertionError):
        assert_csv(current, legacy, spreadsheet_escaped=True)


def test_generated_paths_only_normalize_the_known_prefix():
    from pathlib import Path
    chunks = [{"chunk_id": "pdf:p1-2", "locator": "p.1-2", "source_path": "/scratch/id/input.pdf"}]
    assert normalize_work_paths(chunks, Path("/scratch/id"))[0]["source_path"] == "<work>/input.pdf"
    assert normalize_work_paths({"pdf_file": "", "date": ""}, Path("/scratch")) == {"pdf_file": "", "date": ""}
    with pytest.raises(AssertionError):
        normalize_work_paths(chunks, Path("/other/id"))


def test_integrity_rejects_missing_altered_and_intake_documents(tmp_path):
    def pin(path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    root = tmp_path / "reference"
    md = "documents/synthetic.md"
    pdf = "documents/synthetic.pdf"
    inputs = {md: pin(root / md, b"synthetic markdown"), pdf: pin(root / pdf, b"synthetic PDF placeholder")}
    intake = {"sources": [{"markdown": {"path": md, **inputs[md]}, "pdf": {"path": pdf, **inputs[pdf]}}]}
    relative = RUNS / "intake-manifest.json"
    manifest = {"files": {str(relative): pin(root / relative, json.dumps(intake).encode())},
                "client_input_documents_from_intake_manifest": inputs}
    path = tmp_path / "pins.json"
    path.write_text(json.dumps(manifest))
    assert verify_reference(root, path) == root
    for invalid in (None, tmp_path / "absent"):
        with pytest.raises(ReferenceUnavailable, match="qv3 reference unavailable"):
            verify_reference(invalid, path)
    (root / md).write_bytes(b"synthetic markdowN")  # Same size, different hash.
    with pytest.raises(ReferenceUnavailable, match="altered"):
        verify_reference(root, path)
    (root / md).unlink()
    with pytest.raises(ReferenceUnavailable, match="missing/unreadable"):
        verify_reference(root, path)


def test_integrity_refuses_reference_escape(tmp_path):
    root = tmp_path / "reference"
    root.mkdir()
    path = tmp_path / "pins.json"
    path.write_text(json.dumps({"files": {"../outside": {}}, "client_input_documents_from_intake_manifest": {}}))
    with pytest.raises(ReferenceUnavailable, match="outside POC root"):
        verify_reference(root, path)
