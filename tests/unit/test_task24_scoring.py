from pathlib import Path
from types import SimpleNamespace as Obj

import pytest

from scripts import score_task24_qualifier_pilot as scorer


def test_blind_lock_score_and_reject_incomplete_receipts(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    root.chmod(0o700)
    monkeypatch.setattr(scorer.pilot, "ROOT", root)
    monkeypatch.setattr(scorer.pilot, "private_root", scorer.private_directory)
    first, second = "a1", "a2"
    sources = [{"source_id": first, "source_alias": first}, {"source_id": second, "source_alias": second}]
    anchor = {"source_alias": first, "anchor_id": "A", "asset_leaf": "Synthetic debt",
              "asset_scope": "Short-term debt", "direction": "O", "horizon": "one year",
              "material_limits": ["High grade only"], "evidence": [{"element": "asset_scope", "quote": "Debt"}]}
    passage = Obj(passage_id="p", document_version_id="d1", evidence_origin="markdown", reasoning="The house prefers short duration.",
                  spans=("We favour short-term debt over one year.",), match_basis="not_found",
                  locator=Obj(char_span=None, pages=(), found_pages=(), cited_pages=()))
    unit = scorer.rc.ValidatedQualifier("quality", "High grade only", "d1",
                                       scorer.rc.ChunkRef("c1", "text", (), 0, 100), "md", "Synthetic debt", "O")
    row = Obj(result_id="internal-r", output_ordinal=0, review_status="none", passage_ids=("p",),
              sub_asset_class="Synthetic debt", view="O", scope=None, horizon=None,
              qualifiers=(), lineage=Obj(primary_call_id="c1"), confidence=99, display="internal-note")
    flagged = Obj(**{**vars(row), "result_id": "internal-r2", "review_status": "review"})
    treatment = Obj(**{**vars(row), "result_id": "internal-q", "qualifiers": (unit,), "scope": "Short-term debt"})
    result = dict(documents=(Obj(source_id=first, document_version_id="d1"),
                             Obj(source_id=second, document_version_id="d2")),
                  validated_calls=(Obj(call_id="c1", passage_id="p"),), passages=(passage,),
                  failures=(), validated_qualifiers=())
    results = {"R1": Obj(**result, results=(row,)), "R2": Obj(**result, results=(flagged,)),
               "Q1": Obj(**{**result, "validated_qualifiers": (unit,)}, results=(treatment,)),
               "Q2": Obj(**result, results=())}
    scope_path = root / scorer.pilot.SCOPE
    reference_path = root / scorer.pilot.REFERENCE
    source_path = root / scorer.pilot.REFERENCE_INPUTS
    reference_path.parent.mkdir(mode=0o700)
    source_sha = scorer.write_json(source_path, {"sources": [
        {**source, "markdown_snapshot": {"path": "source-only.txt", "sha256": "d" * 64},
         "selected_physical_pages": []} for source in sources
    ]})
    reference_sha = scorer.write_json(reference_path, {"anchors": [anchor]})
    scorer_path = Path(scorer.__file__).resolve()
    scorer_sha = scorer.pilot.digest(scorer_path)
    scope_sha = scorer.write_json(scope_path, {"reference_sha256": reference_sha, "source_inputs_sha256": source_sha,
                                               "comparison_files": {str(scorer_path): scorer_sha},
                                               "selected_sources": sources,
                                               "routing": {"root_by_arm": {arm: str(root / arm) for arm in results}}})
    scope_path.chmod(0o600)
    reference_path.chmod(0o600)
    source_path.chmod(0o600)
    expected_live_args = (root, scope_sha, "approval", "launcher", "outcome")
    calls = []

    def verify(*args):
        calls.append(args)
        return {"arms": {arm: {"results_sha256": arm} for arm in results}}

    real_read_pinned = scorer.read_pinned

    def load(path, digest):
        if path.name == "results.json":
            assert calls == [expected_live_args]
            return {"arm": digest}
        return real_read_pinned(path, digest)

    monkeypatch.setattr(scorer.pilot, "verify_completed", verify)
    monkeypatch.setattr(scorer, "read_pinned", load)
    monkeypatch.setattr(scorer.rc, "load_results", lambda saved: results[scorer.json.loads(saved)["arm"]])
    monkeypatch.setattr(scorer, "raw_counts", lambda *args: {
        "inline": int(args[1]["results_sha256"] == "Q1"), "qualifier_only": 0,
        "malformed_raw_qualifier_fields": 0, "unreadable_successful_analyze_records": 0,
    })
    blind_args = Obj(scope_sha256=scope_sha, reference_sha256=reference_sha, approval_sha256="approval",
                     launcher_sha256="launcher", outcome_sha256="outcome", scorer_sha256=scorer_sha)
    with pytest.raises(scorer.pilot.prior.ComparisonError, match="pre-dispatch"):
        scorer.blind(Obj(**{**vars(blind_args), "scorer_sha256": "d" * 64}))
    published = scorer.blind(blind_args)
    scoring = root / "scoring"
    primary = scoring / "primary"
    results_text = (primary / f"{first}.json").read_text()
    assert all(word not in results_text for word in ("internal-", "R1", "Q1", "review_status", "confidence"))
    first_packet = real_read_pinned(primary / f"{first}.json", published["primary_packet_sha256"][first])
    assert len(first_packet["rows"]) == 2 and not (scoring / "qualifiers").exists()

    def review_dir(name, packet_pins, item_key, items):
        path = root / name
        path.mkdir(mode=0o700)
        for alias, pin in packet_pins.items():
            scorer.write_json(path / f"{alias}.json", {"source_alias": alias, "packet_sha256": pin,
                                                        item_key: items if alias == first else []})
        return path

    labels = []
    for item in first_packet["rows"]:
        with_limit = any("High grade only" in piece["quotes"] for piece in item["evidence"])
        labels.append({"row_id": item["row_id"], "support": "supported",
                       "claim_class": "with limit" if with_limit else "without limit",
                       "anchors": {"A": {"asset_scope": True, "direction": True, "horizon": True,
                                         "material_limit_1": with_limit}}})
    packet_pins = published["primary_packet_sha256"]
    reader_a = review_dir("reader-a", packet_pins, "rows", labels)
    reader_b = review_dir("reader-b", packet_pins, "rows", labels)
    adjudicated = review_dir("adjudicated", packet_pins, "rows", labels[:-1])
    lock_args = Obj(primary_receipt_sha256=published["primary_receipt_sha256"],
                    reader_a=reader_a, reader_b=reader_b, adjudicated=adjudicated)
    with pytest.raises(scorer.pilot.prior.ComparisonError, match="exact IDs"):
        scorer.lock_primary(lock_args)
    assert not (scoring / "qualifiers").exists()
    scorer.write_json(adjudicated / f"{first}.json",
                      {"source_alias": first, "packet_sha256": packet_pins[first], "rows": labels})
    locked = scorer.lock_primary(lock_args)
    quality_packet = real_read_pinned(scoring / "qualifiers" / f"{first}.json", locked["qualifier_packet_sha256"][first])
    assert len(quality_packet["units"]) == 1
    qualifier = quality_packet["units"][0]
    quality = review_dir("quality", locked["qualifier_packet_sha256"], "units",
                         [{"unit_id": qualifier["unit_id"], "material": True,
                           "attachments": {row_id: True for row_id in qualifier["row_ids"]}}])
    report_sha = scorer.score(Obj(primary_receipt_sha256=published["primary_receipt_sha256"],
                                  primary_lock_sha256=locked["primary_lock_sha256"], qualifier_labels=quality))
    report = real_read_pinned(scoring / "coordinator/score.json", report_sha["score_sha256"])
    assert report["arms"]["R1"]["complete_anchor_count"] == 0
    assert report["arms"]["R1"]["unflagged_rows_missing_sealed_element_count"] == 1
    assert report["arms"]["Q1"]["complete_anchor_count"] == 1
    assert report["arms"]["Q1"]["qualifiers"]["correct_material_attachments"] == 1
    assert report["comparisons"]["R1/R2"]["matched_review_status_transitions"]["none"]["review"] == 1
    assert report["comparisons"]["R1/Q1"]["unmatched_right"] == 1
