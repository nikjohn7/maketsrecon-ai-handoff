from collections import Counter
from hashlib import sha256
import json

import pytest

from scripts import score_task27_leaf_mapping as scorer


@pytest.fixture
def key():
    def item(item_id, kind, site, anchor=None, origins=None, **extra):
        return {"item_id": item_id, "type": kind, "wording_site": site, "anchor_id": anchor,
                "option_origins": origins or {}, **extra}

    readers_first = {"A": ["readers"], "B": ["system"]}
    repeat = {"A": ["Q2"], "B": ["Q1"]}
    return {
        "schema_version": 1,
        "agreed_anchors": ["base", "loan", "bond", "gold", "cash", "equity"],
        "baseline_capture": {run: ["base"] for run in scorer.ARMS},
        "items": [
            item("one", "leaf_mismatch", "main_text", "loan", readers_first,
                 mapping_capture_arms=["R1", "R2"], published_capture_arms=["R1"]),
            item("two", "leaf_mismatch", "main_text", "loan", {"A": ["system"], "B": ["readers"]},
                 mapping_capture_arms=["R1", "Q1"], published_capture_arms=["R1", "Q1"]),
            item("three", "taxonomy_no_match", "pdf_page_prose", "bond", readers_first),
            item("four", "leaf_mismatch", "designed_layout", "gold", readers_first,
                 mapping_capture_arms=["Q2"], published_capture_arms=["Q2"]),
            item("five", "repeat_relabel", "pdf_page_prose", origins=repeat),
            item("six", "repeat_relabel", "designed_layout", origins=repeat),
            item("seven", "never_emitted", "main_text", "cash"),
            item("eight", "never_emitted", "main_text", "equity"),
        ],
    }


def test_reads_blind_answers_and_counts_each_anchor_once(tmp_path, key, capsys):
    answer_path = tmp_path / "answers.csv"
    answer_path.write_text(
        '\ufeffitem_id,answer,note\none, b ,"One note, with a comma"\ntwo,BOTH,\n'
        'three,BOTH,\nfour,A,\nfive,A,\nsix,NEITHER,\nseven,YES,\neight,NO,\n', encoding="utf-8",
    )
    score = scorer.score(key, answer_path)
    counts, baseline, mapping, published, anchor_total, preferred_runs = score

    assert counts == {
        ("leaf_mismatch", "main_text"): Counter({"System right": 1, "Both acceptable": 1}),
        ("taxonomy_no_match", "pdf_page_prose"): Counter({"Both acceptable": 1}),
        ("leaf_mismatch", "designed_layout"): Counter({"Readers right": 1}),
        ("repeat_relabel", "pdf_page_prose"): Counter({"System right": 1}),
        ("repeat_relabel", "designed_layout"): Counter({"Neither right": 1}),
        ("never_emitted", "main_text"): Counter({"Call should have been emitted": 1, "Call should be omitted": 1}),
    }
    assert anchor_total == 6 and preferred_runs == {"Q2": 1}
    assert baseline == {arm: {"base"} for arm in scorer.ARMS}
    assert mapping == {"R1": {"base", "loan"}, "R2": {"base", "loan"},
                       "Q1": {"base", "loan"}, "Q2": {"base"}}
    assert published == mapping | {"R2": {"base"}}
    scorer.render(*score)
    rendered = capsys.readouterr().out
    assert "| Leaf mismatch / Main text | 2 | 1 | 0 | 1 |" in rendered
    assert "| R2 | 6 | 1 | 1 | 2 |" in rendered


@pytest.mark.parametrize(("row", "message"), [
    ("one,,\n", "one needs one of"),
    ("seven,A,\n", "seven needs one of YES, NO"),
    ("unknown,A,\n", "unknown or duplicate item ID"),
    ("one,B,\none,A,\n", "unknown or duplicate item ID"),
    ("one,B,\n", "missing 7 item"),
])
def test_rejects_incomplete_or_changed_answer_sheet(tmp_path, key, row, message):
    answer_path = tmp_path / "answers.csv"
    answer_path.write_text("item_id,answer,note\n" + row, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        scorer.score(key, answer_path)


def test_key_pin_and_invalid_capture_path(tmp_path, key):
    key_path = tmp_path / "key.json"
    sealed = json.dumps(key).encode()
    key_path.write_bytes(sealed)
    assert scorer.load_key(key_path, sha256(sealed).hexdigest()) == key
    with pytest.raises(ValueError, match="SHA-256 differs"):
        scorer.load_key(key_path, "0" * 64)

    with pytest.raises(ValueError, match="invalid capture arms"):
        scorer.validate_item(key["items"][2] | {"mapping_capture_arms": ["R1"]}, key["agreed_anchors"])
