"""Feasibility script logic on synthetic text. The private run is a manual command."""
from __future__ import annotations

import contextlib
import io
from pathlib import Path
import re
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import results_feasibility as feasibility  # noqa: E402


class CoverageTableTest(unittest.TestCase):
    def test_every_contract_field_is_classified_for_both_datasets(self):
        paths = feasibility.contract_paths()
        self.assertEqual(len(paths), len(set(paths)))
        self.assertEqual(sorted(paths), sorted(feasibility.FIELD_COVERAGE))

    def test_only_known_statuses_are_used(self):
        known = {feasibility.SUPPLIED, feasibility.DERIVED, feasibility.WORDING, feasibility.PARTIAL,
                 feasibility.UNRECOVERABLE, feasibility.RESERVED}
        for path, (qv3, control, producer, _) in feasibility.FIELD_COVERAGE.items():
            self.assertIn(qv3, known, path)
            self.assertIn(control, known, path)
            self.assertTrue(producer, path)

    def test_d9_fields_are_named_unrecoverable_for_qv3(self):
        for path in ("Candidate.conflict", "Passage.checker.supports_view", "Passage.checker.forward_looking", "Passage.checker.asset_match"):
            self.assertEqual(feasibility.FIELD_COVERAGE[path][0], feasibility.UNRECOVERABLE, path)

    def test_file_write_time_is_unrecoverable_from_pre_contract_runs(self):
        qv3, control, producer, note = feasibility.FIELD_COVERAGE["Batch.generated_at"]
        self.assertEqual((qv3, control), (feasibility.UNRECOVERABLE,) * 2)
        self.assertEqual(producer, "results file writer")
        self.assertIn("placeholder", note)


class MeasurementTest(unittest.TestCase):
    def test_saved_projection_builds_only_available_contract_fields(self):
        from marketsrecon.result_projection import output_rows
        from tests.results_support import synthetic_results

        raw = output_rows(synthetic_results())[0]
        saved = feasibility.saved_qv3_result(raw, 0)
        self.assertEqual(saved.view, raw["View"])
        self.assertEqual(saved.confidence, int(raw["confidence"]))
        self.assertEqual(saved.display.verbatim_evidence, raw["Verbatim Evidence"])
        for missing in ("result_id", "result_version", "lineage", "review_reasons"):
            self.assertFalse(hasattr(saved, missing))

    def test_notes_classify_to_registered_kinds(self):
        self.assertIn("arbiter_resolved", feasibility.measure_note_reasons("Arbiter: the second call is clearer."))
        self.assertIn("near_leaf_merged_or_superseded", feasibility.measure_note_reasons("Merged from related assets: 'A' (read as one call)."))
        self.assertEqual(feasibility.measure_note_reasons("Page check: p.3 added."), {"page_check"})

    def test_row_flag_explains_from_visible_facts(self):
        self.assertEqual(feasibility.measure_row_flag({"confidence": "40", "View": "O"})[0], "strong_review")
        self.assertEqual(feasibility.measure_row_flag({"confidence": "90", "View": "UNCERTAIN"})[1], "uncertain_view")
        self.assertEqual(feasibility.measure_row_flag({"confidence": "90", "View": "O", "Reviewer Notes": "Basis: inferred - x."})[0], "none")
        self.assertEqual(feasibility.measure_row_flag({"confidence": "90", "View": "O", "Reviewer Notes": "Checker: not run."})[1], "checker_missing")

    def test_page_readers_expose_the_defect(self):
        counts = feasibility.measure_page_readers(["S&P 500 table", "p.3 - 'Rankings' table", "Top 10 holdings (p.4)", "p.3, 4"])
        self.assertEqual(counts["locators"], 4)
        self.assertEqual(counts["first_page_disagrees"], 2)
        self.assertEqual(counts["no_page"], 1)
        self.assertEqual(counts["number_list_after_page"], 1)

    def test_intake_parse_keeps_an_index_name_out_of_pages(self):
        self.assertEqual(feasibility.intake_locator("S&P 500 table"), ((), "S&P 500 table", False))
        self.assertEqual(feasibility.intake_locator("p.12 - 'Rankings' table"), ((12,), "'Rankings' table", True))
        self.assertEqual(feasibility.intake_locator("char:0-8000 - Figure 1"), ((), "Figure 1", True))

    def test_intake_drops_a_page_below_one(self):
        self.assertEqual(feasibility.intake_locator("p.0 - Rankings table")[0], ())

    def test_region_gate_keeps_todays_test_with_a_safe_page_read(self):
        # Today's gate on the left. Only the misread index name changes.
        for locator, today, proposed in (
            ("S&P 500 table", True, False),
            ("p.3 Asia", False, False),
            ("p.3 (footer)", False, False),
            ("Figure 1", False, False),
            ("p.3", False, False),
            ("p.3 - ", True, True),
            ("p.3 - 'Rankings' table", True, True),
            ("char:0-8000 - Figure 1", True, True),
            # Every difference comes from the page read, in both directions.
            ("Top 10 holdings table", True, False),
            ("Group 5 chart", True, False),
            ("p 4 - Rankings table", True, False),
            ("p.0 - Rankings table", True, False),
            ("page 12 - Rankings table", False, True),
        ):
            with self.subTest(locator=locator):
                self.assertEqual(feasibility.confidence._has_specific_visual_locator(locator), today)
                self.assertEqual(feasibility.intake_locator(locator)[2], proposed)

    def test_chunk_reference_kinds(self):
        self.assertEqual(feasibility.chunk_ref("pdf:p4-5").kind, "paired_pdf_pages")
        self.assertEqual(feasibility.chunk_ref("pdf:p4-5").pages, (4, 5))
        self.assertEqual(feasibility.chunk_ref("char:0-8000").char_end, 8000)
        self.assertEqual(feasibility.chunk_ref("p1-5").kind, "native_pdf_pages")
        with self.assertRaises(feasibility.UnsupportedShape):
            feasibility.chunk_ref("unknown")

    def test_character_span_only_for_verbatim_quotes(self):
        text = "Alpha beta gamma. Delta epsilon."
        self.assertEqual((feasibility.char_span(text, ("beta gamma",)).start, feasibility.char_span(text, ("beta gamma",)).end), (6, 16))
        self.assertIsNone(feasibility.char_span(text, ("beta  gamma",)))
        self.assertIsNone(feasibility.char_span(text, ("Delta", "Alpha")))
        spans = feasibility.char_span(text, ("Alpha", "Delta"))
        self.assertEqual((spans.start, spans.end), (0, 23))

    def test_identifiers_are_stripped_from_reported_problems(self):
        problem = "passage pas_" + "a" * 32 + ": a rule"
        self.assertEqual(feasibility.strip_ids(problem), "passage <id>: a rule")

    def test_iso_dates(self):
        self.assertEqual(feasibility.iso_from_text("06/10/2026"), "2026-10-06")
        self.assertIsNone(feasibility.iso_from_text(""))
        self.assertIsNone(feasibility.iso_from_text("October 2026"))
        self.assertIsNone(feasibility.iso_from_text("3/13/2026"))


class BoundaryTest(unittest.TestCase):
    def test_nothing_under_src_imports_this_script(self):
        for path in (REPO / "src/marketsrecon").glob("*.py"):
            self.assertNotIn("results_feasibility", path.read_text(encoding="utf-8"), path.name)

    def test_measurement_helpers_are_labelled(self):
        source = (REPO / "scripts/results_feasibility.py").read_text(encoding="utf-8")
        self.assertIn("MEASUREMENT ONLY", source)
        readers = re.findall(r"def (measure_\w+)", source)
        self.assertGreaterEqual(len(readers), 4)

    def test_output_guard_refuses_private_destinations_before_reading_anything(self):
        for destination in ("/nonexistent-poc/report.md", "/nonexistent-control/report.md", "/report.md"):
            control_parent_protected = destination == "/report.md"
            control = "/nonexistent-control" if not control_parent_protected else "/control-root"
            with self.assertRaises(SystemExit) as caught, contextlib.redirect_stderr(io.StringIO()):
                feasibility.main(["--poc-root", "/nonexistent-poc", "--control-root", control, "--out", destination])
            self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
