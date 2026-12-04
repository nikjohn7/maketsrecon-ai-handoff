"""Zero-inference guards for the isolated Task 21 operator."""

from collections import Counter
from pathlib import Path
import json
import subprocess

from PIL import Image
import pypdfium2
import pytest

from scripts import compare_task21_mixed as mixed
from scripts import task21_mixed_transport as transport


def completed(*items, usage=None):
    events = [{"type": "thread.started"}, {"type": "turn.started"}]
    events.extend({"type": "item.completed", "item": item} for item in items)
    events.append({"type": "turn.completed", "usage": usage})
    return subprocess.CompletedProcess([], 0, "\n".join(map(json.dumps, events)), "")


def test_stage_matrix_and_caps_are_treatment_only():
    frames = [{"chunks": [None] * 7} for _ in range(10)]
    parent = {"budget": mixed.task20.budget({mixed.TREATMENT: frames})}
    budget = mixed.mixed_budget(parent, frames)
    assert budget["combined_launch_limit"] == 438
    assert budget["attempts_by_provider"] == {"codex": 288, "claude": 150}
    assert set(budget["arms"]) == {mixed.TREATMENT}
    assert mixed.pipeline_settings()["evidence_model"] == "gpt-6.1-terra"
    assert "gpt-6.1-terra" not in mixed.llm.CODEX_MODELS


def test_codex_attestation_accepts_final_message_and_unavailable_usage():
    process = completed({"type": "agent_message", "text": "Brief preliminary message"},
                        {"type": "reasoning", "text": "Reasoning"},
                        {"type": "agent_message", "text": "{}"},
                        usage={"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0})
    assert transport.attest_codex(process, mixed.SOL) == (1, None, None)


@pytest.mark.parametrize("item", [{"type": "command_execution"},
                                  {"type": "error", "message": "model rerouted"},
                                  {"type": "mcp_tool_call"}])
def test_codex_attestation_rejects_tools_and_reroutes(item):
    process = completed(item, {"type": "agent_message", "text": "{}"})
    with pytest.raises(mixed.prior.ComparisonError):
        transport.attest_codex(process, mixed.SOL)


def test_rendered_attachments_keep_exact_original_physical_numbers(tmp_path):
    original = tmp_path / "original.pdf"
    doc = pypdfium2.PdfDocument.new()
    for dimensions in ((100, 100), (2_000, 1_000), (1_000, 2_000)):
        doc.new_page(*dimensions).close()
    doc.save(original)
    doc.close()
    images = transport.render_pages(original, [1, 3], tmp_path / "pinned")
    assert list(images) == ["1", "3"]
    assert [Path(info["path"]).name for info in images.values()] == ["physical-page-0001.png", "physical-page-0003.png"]
    for info in images.values():
        with Image.open(info["path"]) as image:
            assert max(image.size) <= transport.CODEX_IMAGE_MAX_PIXELS
            assert image.crop((0, 0, image.width, 46)).convert("L").getextrema() == (0, 255)
        assert mixed.digest(info["path"]) == info["sha256"]
    text = transport.image_prompt(f"original request `{original}`", original, [1, 3])
    assert "Physical PDF page numbers are 1, 3." in text
    assert str(original) not in text


def test_dispatch_reserves_then_stops_on_provider_cap(tmp_path, monkeypatch):
    tmp_path = tmp_path.resolve()
    cwd = tmp_path / "live/empty-cli-cwd"
    cwd.mkdir(parents=True)
    stage = "reconcile_scope"
    context = mixed.task20.RecordingContext(mixed.TREATMENT, tmp_path, stage)
    tools = {"codex": Path("/synthetic/codex"), "claude": Path("/synthetic/claude")}
    plan = {"budget": {"combined_launch_limit": 4, "max_repairs_per_request": 2,
                       "attempts_by_provider": {"codex": 1, "claude": 1},
                       "arms": {mixed.TREATMENT: {"attempts_by_stage": {stage: 3}}}},
            "tool_paths": tools, "cli_binary": str(tools["claude"]),
            "transport": transport.transport_profile(tools, mixed.STAGES)}
    checks = Counter()

    def verify():
        checks["verified"] += 1

    def fake_cli(command, *, engine, cwd, env, launch, on_start, stdin_prompt):
        assert engine == "codex"
        assert Path(cwd).parent == Path("/private/tmp")
        assert not list(cwd.iterdir())
        assert stdin_prompt == "synthetic prompt"
        journal = mixed.read_json(tmp_path / "live/launches.json")
        assert journal[0]["status"] == "reserved"
        assert command[-2:] == ["--", "-"]
        on_start(12)
        assert mixed.read_json(tmp_path / "live/launches.json")[0]["status"] == "started"
        checks["launched"] += 1
        return completed({"type": "agent_message", "text": "{}"})

    monkeypatch.setattr(mixed.llm, "run_cli", fake_cli)
    dispatcher = mixed.Dispatcher(tmp_path, plan, verify, {"codex": {}})
    command = mixed.llm.ENGINE_CONFIGS["codex"].command("synthetic prompt", model=mixed.SOL, effort="medium")
    args = (mixed.TREATMENT, context, None, None, None, 1, 1, command, "synthetic prompt", {})
    dispatcher.run_attempt(*args)
    assert mixed.read_json(tmp_path / "live/launches.json")[0]["status"] == "returned"
    with pytest.raises(mixed.prior.ComparisonError, match="cap exhausted"):
        dispatcher.run_attempt(*args)
    assert checks == {"verified": 1, "launched": 1}
