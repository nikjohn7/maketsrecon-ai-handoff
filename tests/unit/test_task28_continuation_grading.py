"""Exercise the continued trial's scorer selection without any private data."""
from scripts import grade_task28_continuation as grading
from scripts import score_task28_qualifier_trial as frozen
from test_task28_qualifier_score import passing_trial


def test_locked_grade_workflow_selects_amended_scorer(monkeypatch, tmp_path):
    payload = passing_trial()
    for index in (4, 5, 6):
        payload["grades"]["rows"][f"q-{index}"]["anchors"][f"A{index}"]["horizon"] = False
    pins = {"example": "pinned"}
    monkeypatch.setattr(grading, "scoring_files", lambda: pins)
    monkeypatch.setattr(grading.review, "get_key", lambda key: {"scoring_files": pins})

    def score_locked(key, packet, reader):
        from scripts.score_task28_qualifier_trial import score_trial
        assert (key, packet, reader) == ("key", "packet", tmp_path)
        return score_trial(payload)["decision"]

    monkeypatch.setattr(grading.review, "finish", score_locked)
    assert frozen.score_trial(payload)["decision"] == "fail"
    assert grading.finish("key", "packet", tmp_path) == "pass"
    assert frozen.score_trial(payload)["decision"] == "fail"
