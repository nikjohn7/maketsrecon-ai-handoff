import os
from types import SimpleNamespace

import pytest

from marketsrecon.recording import RecordingContext, RecordingError, VisualPdfRequest
from scripts import run_task30_batch_canary as canary


def test_parallel_concurrency_only_admits_approved_same_user_children(monkeypatch):
    check = canary.prior.checker_control
    uid = os.getuid()
    binary = "/tmp/claude"

    def use_process(parent, owner):
        output = f"{parent} 321 {owner} 00:01 {binary} --print\n"
        monkeypatch.setattr(check.subprocess, "run", lambda *a, **kw: SimpleNamespace(stdout=output))

    use_process(123, uid)
    assert check.check_concurrency(binary, approved_parents=("123",))["concurrent_headless_runs"] == 1
    for parent, owner in [(321, uid), (123, uid + 1)]:
        use_process(parent, owner)
        with pytest.raises(RecordingError, match="another headless"):
            check.check_concurrency(binary, approved_parents=("123",))


def test_batched_visual_request_reuses_guarded_single_page_transport(tmp_path, monkeypatch):
    mixed, prior = canary.mixed, canary.prior
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"test PDF")
    prompt = mixed.run.QUALIFIER_VISUAL_PROMPT
    plan = {
        "stage_settings": mixed.stage_settings(),
        "qualifier_visual_prompt": canary.digest(prompt),
        "cli_binary": "/tmp/claude",
        "arm_sources": {canary.LAYOUT: [{
            "source_id": "a", "pdf_work_path": str(pdf), "pdf_sha256": canary.digest(pdf),
            "selected_physical_pages": [2], "chunks": [{"physical_pages": [2]}],
        }]},
        "budget": {"arms": {canary.LAYOUT: {"logical_requests": {"visual_verifier": 2}}}},
    }
    dispatcher = canary.CanaryDispatcher(tmp_path, plan, lambda: None, {})
    monkeypatch.setattr(prior, "transport_path", lambda *args: tmp_path / "projection.pdf")

    def project(original, projection, pages):
        assert (original, pages) == (pdf, {2})
        return "projection-digest"

    monkeypatch.setattr(prior, "scoped_pdf", project)
    monkeypatch.setattr(prior, "CALL_PARSED", lambda path, inputs, **kw: (path, kw["max_repair_attempts"]))

    def parse_page(page):
        context = RecordingContext("test", tmp_path / "records", "visual_verifier", source_id="a",
                                   chunk_id=f"qualifiers:p{page}", visual_pdf=VisualPdfRequest(pdf, (page,), True))
        engine, model, effort = mixed.MODELS["visual_verifier"]
        return dispatcher.call_parsed(canary.LAYOUT, prompt, {}, context=context, engine=engine, model=model,
                                      effort=effort, max_repair_attempts=0, runner=dispatcher, parser=lambda raw: raw)

    assert parse_page(2) == (prompt, 0)
    with pytest.raises(prior.ComparisonError, match="exceeds the frozen PDF scope"):
        parse_page(3)
    assert mixed.STAGES["visual_verifier"][3] == mixed.run.QUOTE_VISUAL_PROMPT
