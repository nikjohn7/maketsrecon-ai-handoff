from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from marketsrecon.csvio import read_csv, write_csv
from marketsrecon.export import (
    CLIENT_COLUMNS,
    client_rows,
    export,
    export_saved_csv,
    merge_failure_rows,
    normalize_row,
)


def _legacy_row(**extra) -> dict[str, str]:
    base = {
        "Firm": "Wellington Management", "Date": "29/06/2026", "Source": "Equity Market Outlook",
        "URL": "https://x", "Sub-Asset Class": "Asia Equities", "Asset Class Category": "Equities - Region",
        "Canva Groupings": "Equities", "Asset Class": "Equities", "View": "O",
        "Full Commentary": "Wellington favours Asia. Evidence: We favour Asia ex Japan. Locator: char:0-8000. Checker: not run.",
        "confidence": "82", "band": "High", "review_flag": "none", "basis": "stated",
        "checker_strength": "decisive", "call_language": "explicit_stance", "quote_match": "exact",
    }
    base.update(extra)
    return base


class NormalizeTest(unittest.TestCase):
    def test_legacy_row_gains_structured_columns_and_blank_html_locator(self) -> None:
        row = normalize_row(_legacy_row())
        self.assertEqual("Wellington favours Asia.", row["Reasoning"])
        self.assertEqual("We favour Asia ex Japan", row["Verbatim Evidence"])
        self.assertEqual("", row["Locator"])
        self.assertEqual("Checker: not run.", row["Reviewer Notes"])
        # Full Commentary is re-rendered without the char: locator clause.
        self.assertEqual(
            "Wellington favours Asia. Evidence: We favour Asia ex Japan. Checker: not run.",
            row["Full Commentary"],
        )


class ClientRowsTest(unittest.TestCase):
    def test_conflicting_rows_and_review_flags_survive_without_failures(self) -> None:
        rows = [_legacy_row(View="O", review_flag="strong_review"), _legacy_row(View="U", review_flag="review")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_csv(root / "output.csv", tuple(rows[0]), rows)
            export_saved_csv(root / "output.csv", root / "client")
            result = read_csv(root / "client" / "output-client.csv")[1]
        self.assertEqual([("O", "strong_review"), ("U", "review")], [(r["View"], r["review_flag"]) for r in result])

    def test_reexport_decodes_explicitly_encoded_failures_for_workbook(self) -> None:
        from openpyxl import load_workbook
        from marketsrecon.export import CLIENT_FAILURE_COLUMNS
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_csv(root / "output.csv", tuple(_legacy_row()), [_legacy_row()])
            write_csv(root / "failures.csv", CLIENT_FAILURE_COLUMNS, [{"Evidence / notes": "=example"}, {"Evidence / notes": "'=literal"}])
            export_saved_csv(root / "output.csv", root / "client", failures_csv=root / "failures.csv", failures_spreadsheet_escaped=True)
            sheet = load_workbook(root / "client" / "failures-client.xlsx").active
            self.assertEqual("=example", sheet.cell(2, 7).value)
            self.assertEqual("s", sheet.cell(2, 7).data_type)
            self.assertEqual("'=literal", sheet.cell(3, 7).value)

    def test_projection_drops_diagnostics_and_blob(self) -> None:
        projected, failures, stats = client_rows([_legacy_row()])
        self.assertEqual(list(CLIENT_COLUMNS), list(projected[0]))
        for column in ("Full Commentary", "basis", "checker_strength", "call_language", "quote_match"):
            self.assertNotIn(column, projected[0])
        self.assertEqual((1, 1, 1), (stats["rows_in"], stats["rows_out"], stats["blank_locators"]))
        self.assertEqual([], failures)
        self.assertEqual("none", projected[0]["review_flag"])

    def test_merge_failure_rows_keeps_label_block_order(self) -> None:
        existing = [{"What happened": "Duplicate - already covered"}, {"What happened": "Document could not be ingested"}]
        added = [{"What happened": "Superseded - a newer document from this firm updated this view"}]
        merged = merge_failure_rows(existing, added)
        self.assertEqual(
            ["Document could not be ingested", "Superseded - a newer document from this firm updated this view", "Duplicate - already covered"],
            [r["What happened"] for r in merged],
        )

    def test_merge_failure_rows_lists_exact_repeats_once(self) -> None:
        loser = {"What happened": "Superseded - a newer document from this firm updated this view", "Evidence / notes": "a  b"}
        existing = [{"What happened": "Superseded - a newer document from this firm updated this view", "Evidence / notes": "a b"}]
        self.assertEqual(1, len(merge_failure_rows(existing, [loser])))
        self.assertEqual(1, len(merge_failure_rows([*existing, *existing], [])))

    def test_export_preserves_rows_and_failure_records(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "output.csv"
            write_csv(src, tuple(_legacy_row()), [_legacy_row(), _legacy_row(View="U", Date="30/06/2026", Source="Later")])
            fail = Path(temp_dir) / "failures-client.csv"
            write_csv(fail, ("Firm", "Source", "Sub-Asset Class", "View (proposed)", "What happened", "Explanation", "Evidence / notes"),
                      [{"Firm": "F", "Source": "S", "Sub-Asset Class": "X", "View (proposed)": "O", "What happened": "Duplicate - already covered", "Explanation": "e", "Evidence / notes": "n\nm"}])
            out = Path(temp_dir) / "client"
            report = export_saved_csv(src, out, failures_csv=fail)
            self.assertEqual((2, 2), (report["rows_in"], report["rows_out"]))
            for name in ("output-client.csv", "output-client.xlsx", "failures-client.csv", "failures-client.xlsx", "export-report.md"):
                self.assertTrue((out / name).is_file(), name)
            columns, rows = read_csv(out / "output-client.csv")
            self.assertEqual(list(CLIENT_COLUMNS), columns)
            self.assertEqual(["O", "U"], [r["View"] for r in rows])
            self.assertTrue((out / "output-client.csv").read_bytes().startswith(b"\xef\xbb\xbf"))
            _, failure_rows = read_csv(out / "failures-client.csv")
            self.assertEqual(1, len(failure_rows))
            self.assertEqual("n m", failure_rows[0]["Evidence / notes"])


class AuthoritativeExportTest(unittest.TestCase):
    def test_validated_results_are_the_only_input(self) -> None:
        from marketsrecon import results
        from tests.results_support import synthetic_results

        data = synthetic_results()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "results.json"
            path.write_text(results.dumps(data), encoding="utf-8")
            report = export(path, root / "client")
            _, rows = read_csv(report["output_csv"], spreadsheet_escaped=True)
            self.assertEqual(
                [(r.sub_asset_class, r.view, r.review_status) for r in results.results_by_call(data)],
                [(row["Sub-Asset Class"], row["View"], row["review_flag"]) for row in rows],
            )
            self.assertTrue(Path(report["failures_xlsx"]).is_file())

    def test_invalid_results_fail_before_writing(self) -> None:
        from marketsrecon import results

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "results.json"
            path.write_text("{}", encoding="utf-8")
            with self.assertRaises(results.ResultsValidationError):
                export(path, root / "client")
            self.assertFalse((root / "client").exists())


if __name__ == "__main__":
    unittest.main()
