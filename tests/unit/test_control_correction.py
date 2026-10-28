"""Task 06 corrected-control reuse rules with synthetic sources and runners."""
import json

import pytest

from marketsrecon import llm, summarize
from marketsrecon.commentary import Commentary, Segment, row_columns
from marketsrecon.recording import RecordingError, atomic_json
from scripts import recorded_control as control
from scripts.check_recorded_control import ai_scopes_preserved, global_ig_qualified
from scripts.correct_recorded_control import (DOWNSTREAM_BASIS, LIMIT, SOURCE_BASIS, CorrectionRunner,
                                              named_input_check, request_validity, verify_correction)
from tests.unit.test_recorded_control import QUOTE, launch


def make_prior(tmp_path, monkeypatch):
    sources = tmp_path / "sources.csv"
    sources.write_text("firm,source,url,local_file\nSynthetic,First,,first.md\nSynthetic,Second,,second.md\n")
    for name in ("first.md", "second.md"):
        (tmp_path / name).write_text(QUOTE)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(control.llm, "_default_runner", control.forbidden_runner)
    prior = tmp_path / "prior/live"
    prior.mkdir(parents=True)
    runner = control.BoundedRunner(prior, launch=launch)
    control.pipeline(prior, sources, runner)
    index = control.read_json(prior / "model-records/index.json")["attempts"]
    records = [control.read_json(prior / "model-records" / e["file"]) for e in index]
    links = [{"path": str(prior / "model-records" / e["file"]),
              "sha256": control.digest(prior / "model-records" / e["file"])} for e in index]
    boundary = next(i for i, r in enumerate(records) if r["stage"] == "reconcile_scope")
    return sources, prior, runner.entries, records, links, boundary


def correct(tmp_path, sources, prior, journal, records, links, boundary, *, limit=LIMIT):
    new = tmp_path / "new/live"
    new.mkdir(parents=True)
    calls = []

    def counted(command, **kwargs):
        calls.append(list(command))
        return launch(command, **kwargs)

    runner = CorrectionRunner(new, prior, journal, records, links, boundary, launch=counted, limit=limit)
    atomic_json(tmp_path / "new/correction.json", {"prior_root": str(prior.parent), "source_responses": boundary,
                                                    "launch_limit": LIMIT, "prior_links": links})
    return new, runner, calls


def change_digest_requests(monkeypatch):
    original = llm.call_parsed

    def changed(prompt, inputs, **kwargs):
        if prompt == summarize.DIGEST_PROMPT:
            inputs = dict(inputs, synthetic_change="corrected kept calls")
        return original(prompt, inputs, **kwargs)

    monkeypatch.setattr(llm, "call_parsed", changed)


def test_unchanged_control_reuses_every_response_without_launch(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    new, runner, calls = correct(tmp_path, *prior_state)
    control.pipeline(new, prior_state[0], runner)
    runner.source.finish()
    assert calls == []
    control.verify_records(new)
    journal = control.read_json(new / "runner-journal.json")
    boundary = prior_state[-1]
    assert [e["reuse_basis"] for e in journal] == [SOURCE_BASIS] * boundary + [DOWNSTREAM_BASIS] * (len(journal) - boundary)
    report = verify_correction(tmp_path / "new")
    assert (report["source_responses_reused"], report["downstream_responses_reused"], report["new_actual_launches"]) == (boundary, 4, 0)
    assert all(item["request_sha256"] == item["original_request_sha256"]
               for item in request_validity(new, prior_state[1]))


def test_changed_downstream_request_launches_and_later_identical_request_is_reused(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    change_digest_requests(monkeypatch)
    new, runner, calls = correct(tmp_path, *prior_state)
    control.pipeline(new, prior_state[0], runner)
    runner.source.finish()
    assert len(calls) == 2 and all(command[0] == "claude" for command in calls)
    control.verify_records(new)
    report = verify_correction(tmp_path / "new")
    assert (report["downstream_responses_reused"], report["new_actual_launches"]) == (2, 2)
    validity = {item["stage"]: item["execution_kind"] for item in request_validity(new, prior_state[1])}
    assert validity == {"analyze": "replayed", "checker": "replayed", "reconcile_scope": "replayed",
                        "digest": "live", "firm_page": "replayed"}
    # A tampered reused response no longer matches its original record.
    journal = control.read_json(new / "runner-journal.json")
    journal[-1]["stdout"] += " "
    atomic_json(new / "runner-journal.json", journal)
    with pytest.raises(RecordingError, match="reused response mismatch"):
        verify_correction(tmp_path / "new")


def test_verification_rejects_reuse_across_the_boundary(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    new, runner, _ = correct(tmp_path, *prior_state)
    control.pipeline(new, prior_state[0], runner)
    runner.source.finish()
    verify_correction(tmp_path / "new")
    journal = control.read_json(new / "runner-journal.json")
    journal[-1]["reuse_basis"] = SOURCE_BASIS  # a downstream reuse relabelled as source
    atomic_json(new / "runner-journal.json", journal)
    with pytest.raises(RecordingError, match="boundary"):
        verify_correction(tmp_path / "new")


def test_changed_prompt_named_input_goes_live_instead_of_reusing(tmp_path, monkeypatch):
    sources, prior, journal, records, links, boundary = make_prior(tmp_path, monkeypatch)
    digest_index = next(i for i, r in enumerate(records) if r["stage"] == "digest")
    named = next(n for n in records[digest_index]["input_file_hashes"] if n in records[digest_index]["full_prompt"])
    records = list(records)
    records[digest_index] = dict(records[digest_index],
                                 input_file_hashes={**records[digest_index]["input_file_hashes"], named: "0" * 64})
    new, runner, calls = correct(tmp_path, sources, prior, journal, records, links, boundary)
    control.pipeline(new, sources, runner)
    runner.source.finish()
    assert len(calls) == 1 and runner.logical[digest_index]["execution_kind"] == "live"


def test_live_launch_outside_downstream_stages_fails_validity(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    change_digest_requests(monkeypatch)
    new, runner, _ = correct(tmp_path, *prior_state)
    control.pipeline(new, prior_state[0], runner)
    runner.source.finish()
    index = control.read_json(new / "model-records/index.json")["attempts"]
    live_at = next(i for i, e in enumerate(runner.logical) if e["execution_kind"] == "live")
    path = new / "model-records" / index[live_at]["file"]
    record = control.read_json(path)
    atomic_json(path, dict(record, stage="analyze"))
    with pytest.raises(RecordingError, match="outside the downstream stages"):
        request_validity(new, prior_state[1])


def test_launch_cap_blocks_the_next_changed_request(tmp_path, monkeypatch):
    prior_state = make_prior(tmp_path, monkeypatch)
    change_digest_requests(monkeypatch)
    new, runner, calls = correct(tmp_path, *prior_state, limit=1)
    with pytest.raises(RecordingError, match="limit"):
        control.pipeline(new, prior_state[0], runner)
    assert len(calls) == 1
    assert runner.logical[-1]["execution_kind"] == "blocked"


def test_changed_source_request_never_falls_through_to_live(tmp_path, monkeypatch):
    sources, prior, journal, records, links, boundary = make_prior(tmp_path, monkeypatch)
    (tmp_path / "first.md").write_text(QUOTE + " Changed.")
    new, runner, calls = correct(tmp_path, sources, prior, journal, records, links, boundary)
    with pytest.raises(RecordingError):
        control.pipeline(new, sources, runner)
    assert calls == [] and runner.live.entries == []


def test_prompt_named_inputs_must_be_unchanged(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir(); new.mkdir()
    named, unnamed = new / "doc.md", new / "output.csv"
    named.write_text("document"); unnamed.write_text("changed rows")
    record = {"full_prompt": f"Open {old / 'doc.md'} and summarise.",
              "input_file_hashes": {str(old / "doc.md"): control.digest(named),
                                    str(old / "output.csv"): "0" * 64}}
    assert named_input_check(record, old, new) == ([str(old / "doc.md")], [str(old / "output.csv")])
    named.write_text("edited document")
    with pytest.raises(RecordingError, match="prompt-named model input changed"):
        named_input_check(record, old, new)


def _row(leaf, view, segments, *, firm="Firm", source="Doc", notes="", flag="none"):
    commentary = Commentary(tuple(Segment(source, locator, "Reason.", evidence) for locator, evidence in segments), notes)
    return {"Firm": firm, "Source": source, "Sub-Asset Class": leaf, "View": view, "review_flag": flag,
            **row_columns(commentary)}


def test_global_ig_qualification_needs_flag_note_and_named_field():
    finding = {"row": {"Firm": "Firm", "Source": "Doc", "Sub-Asset Class": "Global IG Credit", "View": "N"},
               "checker_verdict": {"asset_match": "unclear", "supports_view": "pass", "note": "aggregate sleeve"}}
    notes = "Retained evidence from 'Doc' p.4: checker asset_match=unclear (aggregate sleeve)."
    qualified = _row("Global IG Credit", "N", [("p.4", "IG dot")], notes=notes, flag="review")
    assert global_ig_qualified([qualified], finding)
    assert not global_ig_qualified([dict(qualified, review_flag="none")], finding)
    assert not global_ig_qualified([_row("Global IG Credit", "N", [("p.4", "IG dot")], flag="review")], finding)
    assert not global_ig_qualified([qualified, qualified], finding)


def test_ai_reviewed_difference_requires_both_scopes_to_survive():
    qualification = "Checker: unconfirmed (sector-only scope)."
    finding = {"row": {"Firm": "Firm", "Source": "Equity", "Sub-Asset Class": "AI", "View": "O",
                       "Verbatim Evidence": "AI plays over telecoms", "Reviewer Notes": qualification}}
    ai = _row("AI", "O", [("p.21", "AI plays over telecoms")], source="Equity", flag="review", notes=qualification)
    large_cap = _row("US Large Cap", "O", [("p.5", "AI-exposed large caps")], source="AAO")
    prior = [ai, large_cap]
    assert ai_scopes_preserved([ai, large_cap], prior, finding)
    unqualified = _row("AI", "O", [("p.21", "AI plays over telecoms")], source="Equity", flag="review")
    assert not ai_scopes_preserved([unqualified, large_cap], prior, finding)
    # The AAO scope passage must not disappear, and the qualified AI call keeps review.
    assert not ai_scopes_preserved([ai, _row("US Large Cap", "O", [("p.5", "other")], source="AAO")], prior, finding)
    assert not ai_scopes_preserved([dict(ai, review_flag="none"), large_cap], prior, finding)
    assert not ai_scopes_preserved([_row("AI", "N", [("p.21", "AI plays over telecoms")], source="Equity",
                                         flag="review"), large_cap], prior, finding)
