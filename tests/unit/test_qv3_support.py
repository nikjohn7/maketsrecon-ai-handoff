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
