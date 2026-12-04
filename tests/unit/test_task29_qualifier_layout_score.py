"""Invented grades for the fixed-width qualifier comparison and blind audit."""

from copy import deepcopy

import pytest

from scripts import grade_task29_qualifier_layout as score
from scripts.compare_task18_extraction import ComparisonError


@pytest.mark.parametrize(("counts", "expected", "preference"), [
    ((24, 24), "8k_wins", "8k"),
    ((21, 21), "30k_wins", "30k"),
    ((24, 23), "tie", "30k"),
    ((21, 22), "tie", "30k"),
    ((24, 21), "tie", "30k"),
])
def test_decision_compares_both_repeats_strictly(counts, expected, preference):
    arms = {arm: {"complete_anchor_count": value, "unsupported_rows": failures}
            for arm, value, failures in zip(
                (*score.COMPARATORS, *score.layout.ARMS), (23, 22, *counts), (0, 1, 2, 3), strict=True)}
    result = score.layout_decision(arms)
    assert result["decision"] == expected
    assert result["preferred_layout"] == preference
    assert result["absolute_mean_unsupported_difference"] == 2
    assert not result["unsupported_rows_concern"]
    arms["Q8-1"]["unsupported_rows"] += 1
    assert score.layout_decision(arms)["unsupported_rows_concern"]


def test_historical_sample_ranks_distinct_content_and_keeps_all_sources_and_arms():
    sources = {"first": ("r1", "r2", "q1"), "second": ("q2", "extra")}
    historical = {alias: {"rows": {row: {"wording": row} for row in ids}} for alias, ids in sources.items()}
    historical["first"]["rows"]["duplicate"] = historical["first"]["rows"]["r1"]
    grades = {alias: {"rows": {row: {} for row in packet["rows"]}} for alias, packet in historical.items()}
    arms = {
        "R1": {"rows": [{"source_alias": "first", "row_id": "r1"}]},
        "R2": {"rows": [{"source_alias": "first", "row_id": "r2"}]},
        "Q1": {"rows": [{"source_alias": "first", "row_id": "duplicate"},
                        {"source_alias": "first", "row_id": "q1"}]},
        "Q2": {"rows": [{"source_alias": "second", "row_id": "q2"},
                        {"source_alias": "second", "row_id": "extra"}]},
    }
    sample = score.historical_versions(arms, historical, grades, "invented", count=4)
    assert len(sample) == 4
    assert sample == score.historical_versions(dict(reversed(list(arms.items()))), historical,
                                               grades, "invented", count=4)
    assert {item["source_alias"] for item in sample} == set(sources)
    assert {arm for item in sample for arm in item["arms"]} == set(arms)
    assert sum(item["row_id"] in {"r1", "duplicate"} for item in sample) == 1
    assert next(item["arms"] for item in sample if item["row_id"] in {"r1", "duplicate"}) == ["Q1", "R1"]

    packets = {alias: {field: {} for field in score.PACKET_FIELDS} for alias in sources}
    packets["first"]["rows"]["fresh"] = {"wording": "fresh"}
    packets["first"]["taxonomy_no_match"]["unfit"] = {"part": "char:0-8000", "claim": "invented"}
    packets["first"]["evidence_failures"]["failed"] = {"part": "char:8000-16000", "claim": "invented"}
    mapping = score.interleave_historical(packets, historical, sample, "private invented salt")
    visible = dict(score.blind_packets(packets, [{"source_alias": alias} for alias in sources], []))
    assert all(len(row) == 24 for row in mapping)
    assert visible["first"]["rows"]["fresh"] == {"wording": "fresh"}
    assert set(visible["first"]["rows"]) == {"fresh"} | {
        row_id for row_id, version in mapping.items() if version["source_alias"] == "first"}
    assert visible["first"]["taxonomy_no_match"]["unfit"] == {"claim": "invented"}
    assert visible["first"]["evidence_failures"]["failed"]["part"] == "char:blinded"
    assert "historical_mapping" not in visible["first"]


def labels(classes, *, anchors=None):
    return {"doc": {"rows": {str(i): {"claim_class": cls, "support": True, "anchors": anchors or {}}
                             for i, cls in enumerate(classes)}}}


def test_agreement_counts_class_pairs_and_missing_elements():
    old = labels(["first", "first", None], anchors={
        "position": {"scope": True, "direction": True, "limits": [True, False], "horizon": True}})
    new = labels(["renamed", "renamed", "other"], anchors={
        "position": {"scope": True, "direction": True, "limits": [True, None], "horizon": True}})
    new["doc"]["rows"]["2"]["anchors"] = {}
    new["doc"]["rows"]["2"]["support"] = False
    mapping = {str(i): {"source_alias": "doc", "row_id": str(i)} for i in range(3)}
    report = score.agreement(old, new, mapping)
    assert report["whole_row"]["compared"] == 3 and report["whole_row"]["agreed"] == 0
    assert report["support"]["agreed"] == 2
    assert report["anchor_nomination"]["disagreed"] == 1
    assert report["material_limit"]["compared"] == 6
    assert report["material_limit"]["agreed"] == 2
    assert report["claim_comembership"] == {"compared": 1, "agreed": 1, "disagreed": 0,
                                            "agreement_fraction": 1, "unresolved_pairs": 2}


def test_resolver_may_rename_but_cannot_change_agreed_class_membership():
    primary = {"reader-a": labels(["a", "a", "b"]), "reader-b": labels(["x", "x", "y"]),
               "resolver": labels(["first", "first", "second"])}
    score.preserve_primary(primary)
    primary["resolver"]["doc"]["rows"]["1"]["claim_class"] = "second"
    with pytest.raises(ComparisonError, match="co-membership"):
        score.preserve_primary(primary)


def test_primary_lock_binds_packet_hashes_and_publishes_only_receiving_rows(tmp_path, monkeypatch):
    path = tmp_path.resolve()
    monkeypatch.setattr(score, "SCORING", path)
    (path / "primary").mkdir(mode=0o700)
    (path / "coordinator").mkdir(mode=0o700)
    packet = {
        "source_alias": "doc", "source": {}, "anchors": [],
        "rows": {row: {"asset_leaf": "Leaf", "view": "N"} for row in ("0", "1")},
        "taxonomy_no_match": {}, "evidence_failures": {},
    }
    primary_path = path / "primary/doc.json"
    pin = score.base.write_json(primary_path, packet)
    key = {"schema_version": 1, "scoring_code_sha256": score.code_pins(),
           "historical_primary_sha256": score.OLD_PRIMARY, "historical_score_sha256": score.OLD_SCORE,
           "packet_pins": {"doc": pin}, "placements": {"doc": {"placement": {"row_id": "0"}}}}
    key_sha = score.base.write_json(path / "coordinator/key.json", key)
    submissions = []
    for name in score.REVIEWERS:
        directory = path / name
        directory.mkdir(mode=0o700)
        grade = labels(["same", "other"])["doc"]
        score.base.write_json(directory / "doc.json", {
            "source_alias": "doc", "packet_sha256": pin, **grade,
            "taxonomy_no_match": {}, "evidence_failures": {},
        })
        submissions.append(directory)
    seal_sha = score.lock_primary(key_sha, *submissions)
    seal = score.base.read_pinned(path / "coordinator/qualifier-packets.json", seal_sha)
    qualifier = score.base.read_pinned(path / "qualifiers/doc.json", seal["pins"]["doc"])
    assert qualifier["rows"] == {"0": packet["rows"]["0"]}
    assert qualifier["primary_lock_sha256"] == seal["primary_lock_sha256"]
    assert score.lock_primary(key_sha, *submissions) == seal_sha
    score.base.write_json(primary_path, {**packet, "anchors": [{"changed": True}]})
    with pytest.raises(ComparisonError, match="private frozen file is missing or changed"):
        score.lock_primary(key_sha, *submissions)


def test_score_uses_frozen_comparators_and_separate_sensitivity_subset():
    dominant = score.SENSITIVITY_OMIT
    anchors = [
        {"anchor_id": f"anchor-{index}", "source_alias": dominant if index < 18 else "side",
         "acceptable_leaves": ["Leaf"], "evidence_type": "main_text", "horizon": None, "material_limits": []}
        for index in range(35)
    ]
    arm = {
        "rows": [{"source_alias": dominant, "row_id": "row", "asset_leaf": "Leaf",
                  "flagged": True, "unresolved_conflict": True}],
        "taxonomy_no_match": [],
        "qualifier_placements": [{"placement_id": "placement", "row_id": "row"}],
        "diagnostics": [{"source_alias": dominant, "id": "launch-1", "kind": "launch", "stage": "analyze"},
                        {"source_alias": None, "id": "launch-2", "kind": "launch", "stage": "reconcile_scope"}],
    }
    key = {"arms": dict.fromkeys(score.layout.ARMS, arm), "packet_pins": {dominant: "pin", "side": "pin"},
           "anchors": anchors}
    primary = {"resolver": {dominant: {"rows": {
        "row": {"support": True, "claim_class": "arbitrary",
                "anchors": {"anchor-0": {"scope": True, "direction": True, "limits": []}}},
        "historical": {"support": False, "claim_class": "irrelevant", "anchors": {}},
    }}}}
    quality = {dominant: {"qualifier_placements": {
        "placement": {"material": True, "correctly_attached": True, "action_misstated": False}}}}

    def historical(quantity, counts):
        return {"documents": [dominant, "side"] if quantity == 35 else ["side"], "agreed_anchor_count": quantity,
                "arms": {name: {"complete_anchor_count": count, "unsupported_rows": 0, "locked_metric": name}
                         for name, count in zip(score.COMPARATORS, counts, strict=True)}}

    saved = {"full_sample": historical(35, (23, 22)), "leave_one_out": {dominant: historical(17, (10, 9))}}
    frozen = deepcopy(saved)
    result = score.build_report(key, primary, quality, saved)
    assert saved == frozen
    assert result["decision"] == "30k_wins"
    full = result["full_sample"]
    assert full["arms"]["Q1"]["locked_metric"] == "Q1"
    assert full["arms"]["Q8-1"]["complete_anchor_count"] == 1
    assert full["arms"]["Q8-1"]["unsupported_rows"] == 0
    assert full["arms"]["Q8-1"]["final_rows_in_unresolved_conflict_groups"] == 1
    assert full["arms"]["Q8-2"]["qualifiers"]["material_and_correctly_attached"] == 1
    assert full["same_prompt_noise"]["Q8-1/Q8-2"]["matched_rows"] == 1
    sensitivity = result["sensitivity"]["arms"]["Q8-1"]
    assert sensitivity["final_rows"] == 0
    assert sensitivity["diagnostics"]["launches_by_stage"] == {"reconcile_scope": 1}
