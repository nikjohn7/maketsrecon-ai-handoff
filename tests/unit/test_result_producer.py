from dataclasses import replace
from unittest.mock import patch

import pytest

from marketsrecon import reconcile, result_projection, results
from marketsrecon.csvio import write_csv
from marketsrecon.recording import RecordingContext, jsonable
from marketsrecon.normalize import normalize_firm
from marketsrecon.source_records import SourceRecords, SourceRow, parse_source_records, source_records_json
from tests.results_support import SyntheticBuilder


def source_fixture(tmp_path, views=("O", "O"), leaves=None, same_title=False, grouped=False,
                   secondary_missing_strength=False):
    build = SyntheticBuilder()
    leaves = leaves or ("US Large Cap",) * len(views)
    for i, view in enumerate(views):
        doc = build.document(f"source-{i}", "Example Investments")
        if same_title:
            doc = replace(doc, title="Shared title")
            build.documents[f"source-{i}"] = doc
        if grouped:
            doc = replace(doc, group_id="analyst-group", firm="Alternate Name" if i else doc.firm,
                          firm_key=normalize_firm("Alternate Name" if i else doc.firm))
            build.documents[f"source-{i}"] = doc
        call = build.call(doc, leaves[i], view, f"A distinct synthetic quotation number {i}.", confidence=90 - i)
        result = build.result("Example Investments", leaves[i], view, [call])
        if secondary_missing_strength and i == 1:
            definition = results.REVIEW_REASONS["checker_strength_missing"]
            reason = results.ReviewReason("checker_strength_missing", definition.severity, definition.stage,
                                          "result", None, None, "")
            result = replace(result, review_reasons=(*result.review_reasons, reason))
        build.results[-1] = replace(result, display=replace(result.display, source=doc.title))
    data = build.finish()
    links = tuple(SourceRow(r.lineage.primary_call_id, r.lineage.contributing_call_ids,
                            r.lineage.displaced_call_ids, r.lineage.decision_ids, r.review_reasons) for r in data.results)
    records = SourceRecords(data.processing, data.documents, data.candidates, data.validated_calls,
                            data.passages, data.decisions, data.failures, links)
    (tmp_path / "source_records.json").write_text(source_records_json(records))
    path = write_csv(tmp_path / "output.csv", reconcile.OUTPUT_COLUMNS, result_projection.output_rows(data), spreadsheet_safe=False)
    return path


@pytest.mark.parametrize("views,verdict,expected", [
    (("O", "O"), "same_claim", "reconcile_exact_merge"),
    (("O", "U"), "same_claim", "reconcile_exact_precedence"),
    (("O", "U"), "needs_human", "reconcile_exact_unresolved"),
])
def test_results_written_from_exact_decisions(tmp_path, views, verdict, expected):
    path = source_fixture(tmp_path, views)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict(verdict, "synthetic reason")}):
        result = reconcile.run_reconcile([path], context=ctx, use_llm=False)
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    assert any(d.kind == expected for d in data.decisions)
    from marketsrecon.csvio import clean_row, read_csv
    destination = tmp_path / "reconciled"
    client, _ = result_projection.failure_client_rows(data)
    assert read_csv(destination / "all-failures.csv")[1] == [clean_row(row) for row in client]
    assert read_csv(destination / "failures-client.csv", spreadsheet_escaped=True)[1] == [clean_row(row) for row in client]
    assert (destination / "failures-client.xlsx").is_file()
    assert read_csv(destination / "pagecheck-audit.csv", spreadsheet_escaped=True)[1] == [
        clean_row(row) for row in result_projection.pagecheck_rows(data)]
    if verdict == "needs_human":
        assert len(data.results) == 2
        assert all(r.resolution.status == "unresolved" for r in data.results)
    else:
        assert len(data.results) == 1
        assert len(data.failures) == 1


@pytest.mark.parametrize("views,kind", [(('O', 'O'), 'reconcile_near_leaf_merge'),
                                        (('O', 'U'), 'reconcile_near_leaf_supersede')])
def test_near_leaf_capture_uses_partition_and_retains_both_passages(tmp_path, views, kind):
    path = source_fixture(tmp_path, views, ("US Treasuries", "Intermediate US Treasuries"))
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    group = reconcile.NearLeafGroup((0, 1), "same_claim", "Intermediate US Treasuries", 0, "synthetic")
    with patch.object(reconcile, "nearleaf_verdicts", return_value={0: reconcile.NearLeafVerdict((group,))}):
        result = reconcile.run_reconcile([path], context=ctx, use_llm=False, near_leaf=True)
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    assert len(data.results) == 1
    assert len(data.results[0].passage_ids) == 2
    assert any(d.kind == kind for d in data.decisions)


@pytest.mark.parametrize("near_leaf", [False, True])
def test_retained_missing_checker_strength_remains_bound_to_its_passage(tmp_path, near_leaf):
    leaves = ("US Treasuries", "Intermediate US Treasuries") if near_leaf else None
    path = source_fixture(tmp_path, leaves=leaves, secondary_missing_strength=True)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    group = reconcile.NearLeafGroup((0, 1), "same_claim", "Intermediate US Treasuries", 0, "same")
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict("same_claim", "same")}), \
         patch.object(reconcile, "nearleaf_verdicts", return_value={0: reconcile.NearLeafVerdict((group,))}):
        result = reconcile.run_reconcile([path], context=ctx, near_leaf=near_leaf)
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    row = data.results[0]
    reason = next(r for r in row.review_reasons if r.code == "checker_strength_missing")
    assert reason.scope == "passage"
    assert reason.passage_id == row.passage_ids[1]


def test_reordered_source_links_are_rejected_before_model_or_outputs(tmp_path):
    path = source_fixture(tmp_path)
    sidecar = tmp_path / "source_records.json"
    records = parse_source_records(sidecar.read_text())
    sidecar.write_text(source_records_json(replace(records, rows=tuple(reversed(records.rows)))))
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts") as scope:
        with pytest.raises(reconcile.ReconcileError, match="source record.*does not match"):
            reconcile.run_reconcile([path], context=ctx)
        scope.assert_not_called()
    assert not (tmp_path / "reconciled").exists()


def test_invalid_authoritative_file_stops_before_any_final_output(tmp_path):
    path = source_fixture(tmp_path)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict("same_claim", "same")}):
        result = reconcile.run_reconcile([path], context=ctx)
    result.results_tracker.sources[0] = replace(result.results_tracker.sources[0], candidates=())
    with pytest.raises(results.ResultsValidationError):
        reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    assert not (tmp_path / "reconciled").exists()


def test_same_display_titles_keep_distinct_failure_identity(tmp_path):
    path = source_fixture(tmp_path, ("O", "O", "O"), same_title=True)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict("same_claim", "same")}):
        result = reconcile.run_reconcile([path], context=ctx)
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    assert len(data.failures) == 2
    assert len({f.candidate_id for f in data.failures}) == 2
    assert {f.call_id for f in data.failures} == set(data.results[0].lineage.contributing_call_ids[1:])


def test_mixed_legacy_and_source_record_inputs_fail_before_model(tmp_path):
    first = tmp_path / "first"
    first.mkdir()
    second = tmp_path / "second"
    second.mkdir()
    path = source_fixture(first)
    missing = write_csv(second / "output.csv", reconcile.OUTPUT_COLUMNS, [], spreadsheet_safe=False)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts") as scope:
        with pytest.raises(reconcile.ReconcileError, match="source records are missing"):
            reconcile.run_reconcile([path, missing], context=ctx)
        scope.assert_not_called()


def test_deleting_every_sidecar_cannot_downgrade_a_structured_run(tmp_path):
    path = source_fixture(tmp_path)
    (tmp_path / "source_records.json").unlink()
    (tmp_path / "manifest.md").write_text("# Synthetic run\n- source records: source_records.json\n")
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts") as scope:
        with pytest.raises(reconcile.ReconcileError, match="structured source run"):
            reconcile.run_reconcile([path], context=ctx)
        scope.assert_not_called()


def test_historical_parsed_verdict_payload_excludes_attempt_references():
    exact = reconcile.parse_reconcile_scope('{"groups":[{"group_id":0,"verdict":"same_claim","reason":"same"}]}')
    near = reconcile.parse_nearleaf('{"clusters":[{"cluster_id":0,"groups":[{"member_row_ids":[0],'
                                    '"relationship":"distinct","reason":"different"}]}]}')
    exact[0] = replace(exact[0], model_record=results.ModelRecordRef("recorded-attempt", 1))
    near[0] = replace(near[0], model_record=results.ModelRecordRef("recorded-attempt", 1))
    assert jsonable(exact)["0"] == {"verdict": "same_claim", "reason": "same"}
    assert jsonable(near)["0"] == {"groups": [{"member_row_ids": [0], "relationship": "distinct",
        "canonical_leaf": None, "primary_row_id": None, "reason": "different"}], "failed": False, "reason": ""}


def test_grouped_firm_alias_is_accepted(tmp_path):
    path = source_fixture(tmp_path, grouped=True)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict("same_claim", "same")}):
        result = reconcile.run_reconcile([path], context=ctx)
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    assert len(results.load_results((tmp_path / "reconciled" / "results.json").read_text()).results) == 1


def test_sibling_lane_uses_document_ids_instead_of_joined_display_cells():
    taxonomy = reconcile.load_taxonomy()
    left = reconcile.row_from_raw({"Firm": "Firm", "Sub-Asset Class": "Duration", "View": "U", "Source": "Same"}, "", 0)
    right = reconcile.row_from_raw({"Firm": "Firm", "Sub-Asset Class": "Long-Dated Bonds", "View": "U", "Source": "Same"}, "", 1)
    left = replace(left, structured_documents=("document-a",))
    assert not reconcile.generate_candidates([left, replace(right, structured_documents=("document-b",))], taxonomy)
    assert reconcile.generate_candidates([left, replace(right, structured_documents=("document-a",))], taxonomy)


def test_live_merge_uses_passages_without_parsing_commentary_cells(tmp_path):
    path = source_fixture(tmp_path)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict("same_claim", "same")}), \
         patch.object(reconcile, "commentary_from_row", side_effect=AssertionError("legacy parser called")):
        result = reconcile.run_reconcile([path], context=ctx)
        reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    assert len(data.results[0].passage_ids) == 2


def grouped_fixture(tmp_path, *, sibling, exact_merge=False, missing_companion=False, group_date_iso=None):
    """Group has two documents; each output row retains only its own passage."""
    build = SyntheticBuilder()
    first = replace(build.document("first", "Example Investments"), group_id="group",
                    date_text="01/01/2020", date_iso="2020-01-01")
    second = replace(build.document("second", "Example Investments"), group_id="group",
                     date_text="01/01/2030", date_iso="2030-01-01")
    build.documents.update(first=first, second=second)
    if missing_companion:
        del build.documents["second"]
    left_leaf = "Duration" if sibling else "US Large Cap"
    first_call = build.call(first, left_leaf, "O", "A first synthetic forecast.", confidence=60)
    first_result = build.result(first.firm, left_leaf, "O", [first_call])
    group_display = dict(date="01/01/2020 | 01/01/2030", source=f"{first.title} | {second.title}",
                         url=f"{first.url} | {second.url}")
    if missing_companion and group_date_iso is None:
        group_display["date"] = "01/01/2020 | 31/02/2030"
    build.results[-1] = replace(first_result, display=replace(first_result.display, **group_display))
    if sibling:
        second_call = build.call(second, "Long-Dated Bonds", "O", "A second synthetic forecast.", confidence=90)
        second_result = build.result(second.firm, "Long-Dated Bonds", "O", [second_call])
        build.results[-1] = replace(second_result, display=replace(second_result.display, **group_display))
        if exact_merge:
            rival = build.document("rival", "Example Investments")
            rival_call = build.call(rival, left_leaf, "O", "A rival corroborating forecast.", confidence=95)
            rival_result = build.result(rival.firm, left_leaf, "O", [rival_call])
            build.results[-1] = replace(rival_result, display=replace(rival_result.display, source=rival.title))
    else:
        rival = replace(build.document("rival", "Example Investments"), date_text="01/01/2025", date_iso="2025-01-01")
        build.documents["rival"] = rival
        second_call = build.call(rival, left_leaf, "U", "A rival synthetic forecast.", confidence=90)
        second_result = build.result(rival.firm, left_leaf, "U", [second_call])
        build.results[-1] = replace(second_result, display=replace(second_result.display, date=rival.date_text, source=rival.title))
    data = build.finish()
    links = tuple(SourceRow(r.lineage.primary_call_id, r.lineage.contributing_call_ids,
                            r.lineage.displaced_call_ids, r.lineage.decision_ids, r.review_reasons) for r in data.results)
    if missing_companion:
        links = (replace(links[0], group_date_iso=group_date_iso), *links[1:])
    records = SourceRecords(data.processing, data.documents, data.candidates, data.validated_calls,
                            data.passages, data.decisions, data.failures, links)
    (tmp_path / "source_records.json").write_text(source_records_json(records))
    path = write_csv(tmp_path / "output.csv", reconcile.OUTPUT_COLUMNS, result_projection.output_rows(data), spreadsheet_safe=False)
    return path, first_call.call_id


def test_grouped_noncontributing_document_date_drives_precedence(tmp_path):
    path, first_call = grouped_fixture(tmp_path, sibling=False)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict("same_claim", "same")}):
        result = reconcile.run_reconcile([path], context=ctx)
    assert result.decisions[0].precedence_rule == "recency"
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    assert data.results[0].lineage.primary_call_id == first_call


@pytest.mark.parametrize("date_iso,expect_first", [("2030-01-01", True), (None, False)])
def test_failed_companion_group_date_or_null_drives_precedence(tmp_path, date_iso, expect_first):
    path, first_call = grouped_fixture(tmp_path, sibling=False, missing_companion=True, group_date_iso=date_iso)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict("same_claim", "same")}):
        result = reconcile.run_reconcile([path], context=ctx)
    assert result.decisions[0].precedence_rule == "recency"
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    assert (data.results[0].lineage.primary_call_id == first_call) is expect_first


def test_group_members_drive_sibling_candidates_after_exact_pass(tmp_path):
    path, _ = grouped_fixture(tmp_path, sibling=True)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    verdict = reconcile.NearLeafVerdict((reconcile.NearLeafGroup((0,), "distinct", None, None, "separate"),
                                         reconcile.NearLeafGroup((1,), "distinct", None, None, "separate")))
    with patch.object(reconcile, "nearleaf_verdicts", return_value={0: verdict}) as judge:
        result = reconcile.run_reconcile([path], context=ctx, near_leaf=True)
    assert judge.call_args.args[0][0].candidates[0].lane == "sibling_category"
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    assert len(data.results) == 2
    assert sum(d.kind == "reconcile_near_leaf_distinct" for d in data.decisions) == 2


def test_exact_merge_keeps_losing_member_group_for_sibling_generation(tmp_path):
    path, _ = grouped_fixture(tmp_path, sibling=True, exact_merge=True)
    ctx = RecordingContext("synthetic-batch", tmp_path / "records", "reconcile")
    verdict = reconcile.NearLeafVerdict((reconcile.NearLeafGroup((0,), "distinct", None, None, "separate"),
                                         reconcile.NearLeafGroup((1,), "distinct", None, None, "separate")))
    with patch.object(reconcile, "scope_verdicts", return_value={0: reconcile.Verdict("same_claim", "same")}), \
         patch.object(reconcile, "nearleaf_verdicts", return_value={0: verdict}) as judge:
        result = reconcile.run_reconcile([path], context=ctx, near_leaf=True)
    assert judge.call_args.args[0][0].candidates[0].lane == "sibling_category"
    reconcile.write_outputs(result, tmp_path / "reconciled", [path])
    data = results.load_results((tmp_path / "reconciled" / "results.json").read_text())
    assert any(d.kind == "reconcile_exact_merge" for d in data.decisions)
    assert sum(d.kind == "reconcile_near_leaf_distinct" for d in data.decisions) == 2
