import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from marketsrecon import llm, run, sharedevidence
from marketsrecon.recording import RecordingContext, jsonable
from scripts import replay_task31_qualifier_pages as replay


def parse_number(raw):
    value = json.loads(raw)
    if not isinstance(value, dict) or set(value) != {"n"}:
        raise ValueError("expected exactly one n")
    return value["n"]


def parse_number_or_judgments(raw):
    return {"ab"[row["quote_id"]]: row["judgment"] for row in json.loads(raw)["judgments"]}


LENIENT = False


def parse_page(raw):
    """The same parser before and after a fix that accepts trailing prose."""
    return parse_number(raw.split("\n")[0] if LENIENT else raw)


SETTINGS = ("claude", "claude-haiku-5-5", "high")


def page_inputs(page, *quotes):
    return {"native_source_path": "doc.pdf", "physical_page": page,
            "quotes": [{"quote_id": i, "quote": quote} for i, quote in enumerate(quotes)]}


def judgments(*values):
    return json.dumps({"judgments": [{"quote_id": i, "judgment": value} for i, value in enumerate(values)]})


class Saved:
    """Write synthetic model records in the recorder's index layout."""

    def __init__(self, tmp_path):
        self.records = tmp_path / "records"
        self.records.mkdir()
        self.prompt = tmp_path / "prompt.md"
        self.prompt.write_text("Judge the page.\n", encoding="utf-8")
        self.rows = []

    def context(self, stage="visual_verifier", chunk_id="qualifiers:p3"):
        return RecordingContext("run", self.records, "run").for_stage(stage, source_id="s1", chunk_id=chunk_id)

    def call(self, call_id, responses, *, stage="visual_verifier", chunk_id="qualifiers:p3", inputs=None,
             parser=parse_number, repairs=0, runner_error=None):
        inputs = page_inputs(3, "a") if inputs is None else inputs
        base = self.prompt.read_text(encoding="utf-8")
        prompt = llm._compose_prompt(base, inputs)
        for attempt, raw in enumerate(responses, 1):
            record = {
                "call_id": call_id, "attempt": attempt, "stage": stage, "chunk_id": chunk_id, "source_id": "s1",
                "run_id": "run", "upstream_lineage": [], "engine": SETTINGS[0], "model": SETTINGS[1],
                "effort": SETTINGS[2], "configuration": {"max_repair_attempts": repairs},
                "parser": f"{parser.__module__}.{parser.__qualname__}", "inputs": jsonable(inputs),
                "template_variables": {}, "input_file_hashes": {},
                "prompt_file_hash": hashlib.sha256(self.prompt.read_bytes()).hexdigest(), "full_prompt": prompt,
                "response_text": raw, "parsed_payload": None, "parse_error": None, "exception": None,
                "started_at": f"{len(self.rows):04d}",
            }
            if runner_error is not None and attempt == len(responses):
                record.update(status="runner_error", exception={"type": runner_error, "message": "provider request failed"})
            else:
                try:
                    record.update(status="success", parsed_payload=jsonable(parser(raw)))
                except ValueError as error:
                    record.update(status="parse_error", parse_error={"type": "ValueError", "message": str(error)})
                    prompt = llm._repair_prompt(base, inputs, raw, str(error))
            name = f"attempt-{call_id}-{attempt}.json"
            (self.records / name).write_text(json.dumps(record), encoding="utf-8")
            self.rows.append({"file": name, **{key: record[key] for key in (
                "call_id", "attempt", "stage", "run_id", "source_id", "chunk_id", "status", "started_at", "upstream_lineage")},
                "invocation_id": "x"})
        index = {"schema_version": 1, "run_id": "run", "record_count": len(self.rows), "attempts": self.rows}
        (self.records / "index.json").write_text(json.dumps(index), encoding="utf-8")
        return inputs

    def serve(self, inputs, *, stage="visual_verifier", chunk_id="qualifiers:p3", parser=parse_number, calls=None,
              **options):
        calls = calls or replay.SavedCalls(self.records, "test")
        engine, model, effort = SETTINGS
        options.setdefault("max_repair_attempts", 0)
        return calls, calls(self.prompt, inputs, parser=parser, context=self.context(stage, chunk_id),
                            engine=engine, model=model, effort=effort, runner=replay.forbidden_runner, **options)


def test_success_is_served_with_its_record_reference(tmp_path):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", ['{"n": 4}'])
    calls, result = saved.serve(inputs)
    assert result.payload == 4 and [path.name for path in result.record_paths] == ["attempt-a1-1.json"]
    calls.finish()
    assert calls.recovered == {}


def test_parse_error_recovered_by_the_current_parser(tmp_path, monkeypatch):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", ['{"n": 7}\nThe quote is on the page.'], parser=parse_page)
    assert json.loads((saved.records / "attempt-a1-1.json").read_text())["status"] == "parse_error"
    monkeypatch.setitem(globals(), "LENIENT", True)
    calls, result = saved.serve(inputs, parser=parse_page)
    assert result.payload == 7 and result.attempts == 1
    calls.finish()
    assert calls.recovered == {"attempt-a1-1.json": {"chunk_id": "qualifiers:p3", "physical_page": 3, "judgments": 7}}


def test_parse_error_still_failing_raises_like_live(tmp_path):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", ["no json here"])
    calls = replay.SavedCalls(saved.records, "test")
    with pytest.raises(llm.LLMParseError) as raised:
        saved.serve(inputs, calls=calls)
    assert [path.name for path in raised.value.record_paths] == ["attempt-a1-1.json"]
    calls.finish()


def test_runner_error_is_the_dispatcher_runtime_error(tmp_path):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", [""], runner_error="ProviderFailure")
    calls = replay.SavedCalls(saved.records, "test")
    with pytest.raises(RuntimeError, match="^provider request failed$") as raised:
        saved.serve(inputs, calls=calls)
    assert not isinstance(raised.value, replay.prior.RecordingError)
    assert not hasattr(raised.value, "record_paths")
    calls.finish()


def test_unforwarded_runner_error_diverges(tmp_path):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", [""], runner_error="ComparisonError")
    with pytest.raises(replay.ReplayDivergence, match="did not end its request"):
        saved.serve(inputs)


def test_repair_chain_returns_the_repaired_payload(tmp_path):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", ["bad", '{"n": 2}'], chunk_id="pdf:p1-1", repairs=2)
    calls, result = saved.serve(inputs, chunk_id="pdf:p1-1", max_repair_attempts=2)
    assert result.payload == 2 and result.attempts == 2
    assert [path.name for path in result.record_paths] == ["attempt-a1-1.json", "attempt-a1-2.json"]
    calls.finish()


def test_repaired_parse_error_accepted_now_is_a_divergence(tmp_path, monkeypatch):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", ['{"n": 1}\nprose', '{"n": 2}'], chunk_id="pdf:p1-1", parser=parse_page, repairs=2)
    monkeypatch.setitem(globals(), "LENIENT", True)
    calls = replay.SavedCalls(saved.records, "test")
    with pytest.raises(replay.ReplayDivergence, match="live repaired or retried"):
        saved.serve(inputs, chunk_id="pdf:p1-1", parser=parse_page, calls=calls, max_repair_attempts=2)
    with pytest.raises(replay.prior.RecordingError):
        calls.finish()


QUOTE = {"stage": "visual_verifier", "chunk_id": "pdf:p1-1"}


def test_unused_sequential_attempt_is_an_error(tmp_path):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", ['{"n": 1}'], **QUOTE, repairs=2)
    saved.call("b2", ['{"n": 2}'], stage="visual_verifier", chunk_id="pdf:p2-2", inputs={"quote": "b"}, repairs=2)
    calls, _ = saved.serve(inputs, **QUOTE, max_repair_attempts=2)
    with pytest.raises(replay.prior.RecordingError, match="unused saved attempts: attempt-b2-1.json"):
        calls.finish()


def test_unexpected_call_is_an_error_even_if_swallowed(tmp_path):
    saved = Saved(tmp_path)
    inputs = saved.call("a1", ['{"n": 1}'], **QUOTE, repairs=2)
    calls, _ = saved.serve(inputs, **QUOTE, max_repair_attempts=2)
    try:
        saved.serve(inputs, calls=calls, **QUOTE, max_repair_attempts=2)
    except Exception:
        pass  # The verifiers swallow request failures.
    with pytest.raises(replay.prior.RecordingError, match="unexpected model call"):
        calls.finish()


def test_sequential_input_mismatch_is_an_error(tmp_path):
    saved = Saved(tmp_path)
    saved.call("a1", ['{"n": 1}'], **QUOTE, inputs={"quote": "a"}, repairs=2)
    calls = replay.SavedCalls(saved.records, "test")
    with pytest.raises(replay.ReplayDivergence, match="saved inputs changed"):
        saved.serve({"quote": "b"}, calls=calls, **QUOTE, max_repair_attempts=2)
    with pytest.raises(replay.prior.RecordingError):
        calls.finish()


def test_qualifier_pages_are_served_by_page_and_unrequested_pages_skipped(tmp_path):
    saved = Saved(tmp_path)
    saved.call("p2", [judgments("present_verbatim")], chunk_id="qualifiers:p2", inputs=page_inputs(2, "a"), parser=parse_number_or_judgments)
    saved.call("p5", [judgments("absent")], chunk_id="qualifiers:p5", inputs=page_inputs(5, "a"), parser=parse_number_or_judgments)
    calls, result = saved.serve(page_inputs(5, "a"), chunk_id="qualifiers:p5", parser=parse_number_or_judgments)
    assert result.payload == {"a": "absent"}
    calls.finish()
    report = calls.qualifier_report()
    assert report["saved_sequence"] == [{"page": 2, "file": "attempt-p2-1.json"}, {"page": 5, "file": "attempt-p5-1.json"}]
    assert report["replayed_sequence"] == [{"page": 5, "outcome": "served", "file": "attempt-p5-1.json",
                                            "recovered": False}]
    assert report["skipped"] == [{"page": 2, "file": "attempt-p2-1.json",
                                  "saved": {"status": "success", "judgments": {"a": "present_verbatim"}}}]
    assert report["fail_closed"] == []


def page_parser(tmp_path, page, *quotes):
    """The pipeline's own qualifier-page parser for one request."""
    captured = {}

    def capture(prompt, inputs, *, parser, **_options):
        captured["parser"] = parser
        return llm.ParsedCallResult({}, "", SETTINGS[0], 1, ())

    verify = run._make_qualifier_page_verifier("s1", engine=SETTINGS[0], model=SETTINGS[1], effort=SETTINGS[2],
                                               runner=None, context=RecordingContext("run", tmp_path, "run"),
                                               stats={})
    with patch.object(run, "call_parsed", capture), patch.object(run, "_project_qualifier_page", lambda p, _n, _d: p):
        verify(Path("doc.pdf"), page, quotes)
    return captured["parser"]


@pytest.fixture
def identity_projection(monkeypatch):
    # As in the live batch: the verifier reads the original PDF path.
    monkeypatch.setattr(run, "_project_qualifier_page", lambda path, _page, _directory: path)


def test_subset_request_is_served_and_reindexed(tmp_path, identity_projection):
    saved = Saved(tmp_path)
    saved.call("p3", ["Checked.\n" + judgments("present_verbatim", "absent") + "\nDone."], chunk_id="qualifiers:p3",
               inputs=page_inputs(3, "a", "b"), parser=page_parser(tmp_path, 3, "a", "b"))
    assert json.loads((saved.records / "attempt-p3-1.json").read_text())["status"] == "success"
    calls, result = saved.serve(page_inputs(3, "b"), parser=page_parser(tmp_path, 3, "b"))
    assert result.payload == {"b": "absent"} and [path.name for path in result.record_paths] == ["attempt-p3-1.json"]
    calls.finish()
    report = calls.qualifier_report()
    assert report["replayed_sequence"] == [{"page": 3, "outcome": "served_subset", "file": "attempt-p3-1.json",
                                            "requested_quotes": ["b"], "saved_quotes": ["a", "b"],
                                            "recovered": False}]
    assert report["served_judgments"]["attempt-p3-1.json"]["judgments"] == {"b": "absent"}
    assert report["fail_closed"] == [] and report["skipped"] == []


def test_non_subset_request_fails_closed(tmp_path, identity_projection):
    saved = Saved(tmp_path)
    saved.call("p3", [judgments("present_verbatim", "absent")], chunk_id="qualifiers:p3",
               inputs=page_inputs(3, "a", "b"), parser=page_parser(tmp_path, 3, "a", "b"))
    calls = replay.SavedCalls(saved.records, "test")
    with pytest.raises(RuntimeError, match="^no saved response for this request$") as raised:
        saved.serve(page_inputs(3, "b", "c"), calls=calls, parser=page_parser(tmp_path, 3, "b", "c"))
    assert not isinstance(raised.value, replay.prior.RecordingError)
    calls.finish()
    report = calls.qualifier_report()
    assert report["fail_closed"] == [{
        "page": 3, "reason": "request differs", "requested_quotes": ["b", "c"], "saved_file": "attempt-p3-1.json",
        "saved_quotes": ["a", "b"],
        "saved_judgments_for_requested": {"status": "success", "judgments": {"b": "absent", "c": None}}}]
    assert report["served_judgments"] == {} and [row["page"] for row in report["skipped"]] == [3]


def test_subset_of_a_runner_error_page_raises_like_live(tmp_path, identity_projection):
    saved = Saved(tmp_path)
    saved.call("p3", [""], chunk_id="qualifiers:p3", inputs=page_inputs(3, "a", "b"),
               parser=page_parser(tmp_path, 3, "a", "b"), runner_error="ProviderFailure")
    calls = replay.SavedCalls(saved.records, "test")
    with pytest.raises(RuntimeError, match="^provider request failed$"):
        saved.serve(page_inputs(3, "a"), calls=calls, parser=page_parser(tmp_path, 3, "a"))
    calls.finish()
    assert calls.qualifier_report()["replayed_sequence"][0]["outcome"] == "runner_error"


def test_missing_qualifier_page_fails_closed(tmp_path):
    saved = Saved(tmp_path)
    saved.call("p3", [judgments("absent")], chunk_id="qualifiers:p3", inputs=page_inputs(3, "a"), parser=parse_number_or_judgments)
    calls = replay.SavedCalls(saved.records, "test")
    with pytest.raises(RuntimeError, match="^no saved response for this request$"):
        saved.serve(page_inputs(7, "a"), calls=calls, chunk_id="qualifiers:p7", parser=parse_number_or_judgments)
    with pytest.raises(replay.ReplayDivergence, match="requested twice"):
        saved.serve(page_inputs(7, "a"), calls=calls, chunk_id="qualifiers:p7", parser=parse_number_or_judgments)
    case = calls.qualifier_report()["fail_closed"][0]
    assert case["reason"] == "no saved attempt for this page" and case["saved_file"] is None


def test_shared_evidence_row_ids_follow_this_process(tmp_path):
    saved = Saved(tmp_path)
    group = {"group_id": 0, "firm": "F", "source_title": "T", "evidence_quote": "q", "candidates": [
        {"row_id": row_id, "sub_asset_class": leaf, "asset_class": "A", "category": "C", "view": "O",
         "reasoning": "r", "basis": "stated"} for row_id, leaf in ((111, "x"), (222, "y"))]}
    response = '{"groups": [{"group_id": 0, "keep": [222], "reason": "fit"}]}'
    saved.call("a1", [response], stage="shared_evidence", chunk_id=None, inputs={"groups": [group]},
               parser=sharedevidence.parse_select_evidence, repairs=2)
    current = json.loads(json.dumps(group))
    current["candidates"][0]["row_id"], current["candidates"][1]["row_id"] = 9001, 9002
    calls, result = saved.serve({"groups": [current]}, stage="shared_evidence", chunk_id=None,
                                parser=sharedevidence.parse_select_evidence, max_repair_attempts=2)
    assert result.payload[0].keep == (9002,)
    calls.finish()


def test_rebind_refuses_to_run_twice(tmp_path, monkeypatch):
    record = tmp_path / "qualifier-replay" / "rebind.json"
    record.parent.mkdir()
    record.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(replay, "RECORD", record)
    monkeypatch.setattr(replay, "ROOT", tmp_path)
    with pytest.raises(replay.prior.RecordingError, match="refusing to run twice"):
        replay.apply({"shards": {"r1s1": [1]}}, {})
    record.unlink()
    (tmp_path / "runs" / "r1s1").mkdir(parents=True)
    (tmp_path / "runs" / "r1s1" / replay.SAVED_INDEX).write_text("{}", encoding="utf-8")
    with pytest.raises(replay.prior.RecordingError, match="refusing to run twice"):
        replay.apply({"shards": {"r1s1": [1]}}, {})
