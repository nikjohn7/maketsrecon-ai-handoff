import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from marketsrecon import confidence, ingest
from marketsrecon.recording import RecordingContext, RecordingError, VisualPdfRequest
from marketsrecon.schemas import CandidateCall
from scripts import compare_task18_extraction as comparison


@pytest.mark.parametrize("arm", comparison.ARMS)
def test_both_layouts_use_current_range_evidence(tmp_path, monkeypatch, arm):
    monkeypatch.setattr(ingest, "DEFAULT_TEXT_LAYOUT", ingest.PARAGRAPH_TEXT_LAYOUT)
    first = "We are underweight European bonds. " + "Background context. " * 408
    present = "We are clearly overweight Japanese government bonds."
    markdown = tmp_path / "fixture.md"
    markdown.write_text(f"# Governing heading\n\n{first}\n\n{present}\n", encoding="utf-8")
    source = ingest.SourceRecord("fixture", "Firm", "", "Outlook", "", "", "md", markdown)

    frame = comparison.snapshots([source], tmp_path / arm, arm)[source.source_id]
    chunk = frame.chunks[-1]
    body = comparison.render_chunk(frame, chunk, arm)
    snapshot = frame.snapshot_text_path.read_text(encoding="utf-8")

    assert chunk.paragraph_chunk
    assert present in body
    assert ("### Current chunk (new evidence)" in body) == (arm == "paragraph")
    if arm == "fixed_width":
        assert not chunk.heading_spans
        assert chunk.carry_span is None
    candidate = {
        "source_id": source.source_id, "chunk_id": chunk.chunk_id,
        "sub_asset_raw": "Duration", "sub_asset_class": "Duration", "taxonomy_match": "exact",
        "view": "O", "call_language": "explicit_stance", "evidence_kind": "prose",
        "locator": chunk.locator, "reasoning": "Fixture rationale",
    }

    def check(quote):
        call = CandidateCall.from_mapping({**candidate, "evidence_quote": quote})
        call = replace(call, paragraph_chunk=chunk.paragraph_chunk,
                       chunk_char_start=chunk.char_start, chunk_char_end=chunk.char_end)
        return confidence.evidence_passes(call, snapshot)

    assert check(present).passed
    assert not check("We are underweight European bonds.").passed
    assert not check("We are overweight Japanese government bonds.").passed


def test_unapproved_and_preflight_failure_prohibit_provider_dispatch(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    plan = {"budget": {}, "billing": {}}
    monkeypatch.setattr(comparison, "load_plan", lambda *_: plan)
    preflights = []

    def failed_preflight(*args):
        preflights.append(args[2])
        raise RecordingError("fake preflight failure")

    monkeypatch.setattr(comparison, "billing_preflight", failed_preflight)
    monkeypatch.setattr(comparison, "verify_plan", lambda *_: plan)
    monkeypatch.setattr(comparison.checker_control, "process_env", dict)

    with pytest.raises(RecordingError, match="explicit user approval"):
        comparison.run_comparison(root, "plan", "approval")
    assert preflights == []

    approval_sha = comparison.write_authorization(root, "plan", "Exact approval", "Credits off")
    brief = root / "brief.md"
    brief.write_text(f"Task 18 live approval SHA-256 `{approval_sha}`", encoding="utf-8")
    monkeypatch.setattr(comparison, "BRIEF", brief)
    for _ in range(2):
        with pytest.raises(RecordingError, match="fake preflight failure"):
            comparison.run_comparison(root, "plan", approval_sha)
        assert not (root / "live").exists()
    assert preflights == ["plan", "plan"]

    (root / "live").mkdir()
    with pytest.raises(RecordingError, match="existing reservations prohibit replay"):
        comparison.run_comparison(root, "plan", approval_sha)
    assert preflights == ["plan", "plan"]


def test_combined_attempt_cap_and_durable_reservations(tmp_path):
    root = tmp_path.resolve()
    cwd = root / "live" / "empty-cli-cwd"
    cwd.mkdir(parents=True)
    plan = {
        "cli_binary": "/bin/false",
        "budget": {
            "max_repairs_per_request": 2,
            "combined_launch_limit": 2,
            "arms": {arm: {"launch_limit": 2} for arm in comparison.ARMS},
        },
    }
    calls = []

    def fake_launch(command, **options):
        journal = comparison.read_json(root / "live" / "launches.json")
        assert journal[-1]["status"] == "reserved"
        assert options["cwd"] == cwd
        calls.append(journal[-1]["sequence"])
        result = json.dumps({"type": "result", "is_error": False, "num_turns": 1, "modelUsage": {comparison.OPUS: {}}})
        return SimpleNamespace(pid=100, returncode=0, communicate=lambda timeout: (result, ""), poll=lambda: 0)

    dispatch = comparison.Dispatcher(root, plan, lambda: None, {}, launch=fake_launch)
    model, effort, _ = comparison.STAGES["analyze"]
    prompt = "test prompt"
    command = comparison.base_command(prompt, model, effort)
    context = RecordingContext("run", root / "records", "analyze")

    for arm in comparison.ARMS:
        dispatch.run_attempt(arm, context, None, None, None, 1, 1, command, prompt, {})
    with pytest.raises(RecordingError, match="reservation cap exhausted"):
        dispatch.run_attempt(comparison.ARMS[1], context, None, None, None, 1, 2, command, prompt, {})
    assert calls == [1, 2]


def test_failed_reservation_write_prevents_launch(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    (root / "live" / "empty-cli-cwd").mkdir(parents=True)
    arm = comparison.ARMS[0]
    plan = {"cli_binary": "/bin/false", "budget": {"max_repairs_per_request": 2,
            "combined_launch_limit": 1, "arms": {arm: {"launch_limit": 1}}}}

    def failed_save(*args):
        raise RecordingError("could not write reservation")

    def unexpected_launch(*args, **kwargs):
        pytest.fail("provider ran without a durable reservation")

    monkeypatch.setattr(comparison, "atomic_json", failed_save)
    dispatcher = comparison.Dispatcher(root, plan, lambda: None, {}, launch=unexpected_launch)
    context = RecordingContext("run", root / "records", "analyze")
    model, effort, _ = comparison.STAGES["analyze"]
    with pytest.raises(RecordingError, match="could not write reservation"):
        dispatcher.run_attempt(arm, context, None, None, None, 1, 1,
                               comparison.base_command("prompt", model, effort), "prompt", {})


def test_checker_and_visual_verifier_cannot_request_unselected_pdf_pages(tmp_path):
    pdf = tmp_path / "native.pdf"
    pdf.write_bytes(b"synthetic PDF identity")
    source = {
        "pdf_work_path": str(pdf), "pdf_sha256": comparison.digest(pdf),
        "selected_physical_pages": [2, 4],
        "chunks": [{"chunk_id": "pdf:2-2", "physical_pages": [2]}],
    }

    def context(stage, pages):
        return RecordingContext("run", tmp_path / "records", stage, source_id="s", chunk_id="pdf:2-2",
                                visual_pdf=VisualPdfRequest(pdf, pages, bool(pages)))

    assert comparison.visual_permission(context("checker", (2, 4)), source, "checker") == pdf
    with pytest.raises(RecordingError, match="frozen inventory"):
        comparison.visual_permission(context("checker", (2, 3)), source, "checker")
    with pytest.raises(RecordingError, match="frozen pages"):
        comparison.visual_permission(context("visual_verifier", (4,)), source, "visual_verifier")


@pytest.mark.parametrize("missing_checker", [False, True])
def test_fake_provider_through_both_arms_records_repair_and_authoritative_results(tmp_path, monkeypatch, missing_checker):
    monkeypatch.setattr(ingest, "DEFAULT_TEXT_LAYOUT", ingest.PARAGRAPH_TEXT_LAYOUT)
    from marketsrecon import pagecheck, pdfinventory
    from marketsrecon.results import parse_results

    root = tmp_path.resolve()
    (root / "live" / "empty-cli-cwd").mkdir(parents=True)
    quote = "We are overweight Japanese government bonds."
    markdown = root / "fixture.md"
    markdown.write_text(quote + "\n", encoding="utf-8")
    pdf = root / "fixture.pdf"
    pdf.write_bytes(b"%PDF synthetic")
    monkeypatch.setattr(ingest, "_extract_pdf_text", lambda *args, **kwargs: (quote, 1, (), (), ""))
    monkeypatch.setattr(pagecheck, "load_pdf_pages", lambda _: [quote])
    monkeypatch.setattr(pagecheck, "load_pdf_column_pages", lambda _: [quote])
    monkeypatch.setattr(pdfinventory, "inventory_selection",
                        lambda *_: pdfinventory.PdfInventorySelection((), ()))
    source = ingest.SourceRecord("fixture", "Fixture Firm", "", "Outlook", "", "", "md", markdown, pdf)
    frames = {arm: comparison.snapshots([source], root / "live" / arm / "work" / arm, arm)
              for arm in comparison.ARMS}
    binary = Path("/bin/false")
    descriptions = {arm: comparison.describe_arm(frames[arm], root, arm, binary) for arm in comparison.ARMS}
    plan = {"cli_binary": str(binary), "arm_sources": descriptions, "budget": comparison.budget(descriptions),
            "stage_settings": {stage: {"prompt_sha256": comparison.digest(prompt)}
                               for stage, (_, _, prompt) in comparison.STAGES.items()}}
    fake_responses = 0

    def fake_launch(command, **kwargs):
        nonlocal fake_responses
        fake_responses += 1
        prompt = command[-1]
        marker = "## Machine-readable inputs\n"
        if marker in prompt:
            inputs = json.loads(prompt.rsplit(marker, 1)[1])
        else:
            inputs = json.loads(prompt.rsplit("Return only corrected JSON.\n\n", 1)[1])["original_inputs"]
        if "candidates" in inputs:
            data = {"verdicts": [
                {"index": 0, "supports_view": "pass", "forward_looking": "pass", "asset_match": "pass",
                 "evidence_strength": "decisive"},
            ]}
            if missing_checker and fake_responses <= 5:
                data = {"verdicts": []}
        else:
            data = {"summary": "Fixture result", "candidates": [{
                "source_id": "fixture", "chunk_id": inputs["chunk_id"],
                "sub_asset_raw": "Duration", "sub_asset_class": "Duration", "taxonomy_match": "exact",
                "view": "O", "call_language": "explicit_stance", "evidence_kind": "prose",
                "locator": inputs["chunk_id"], "reasoning": "Source states the portfolio stance.",
                "evidence_quote": quote,
            }]}
        answer = "malformed fixture" if fake_responses == 1 else json.dumps(data)
        output = json.dumps({"type": "result", "is_error": False, "num_turns": 1, "modelUsage": {comparison.OPUS: {}},
                             "result": answer})
        return SimpleNamespace(pid=100, returncode=0, communicate=lambda timeout: (output, ""), poll=lambda: 0)

    dispatcher = comparison.Dispatcher(root, plan, lambda: None, {}, launch=fake_launch)
    for arm in comparison.ARMS:
        comparison.run_arm(root, arm, [source], frames[arm], dispatcher)
        result = parse_results((root / "live" / arm / "reconciled" / "results.json").read_text())
        assert len(result.results) == 1
        manifest = (root / "live" / arm / arm / "manifest.md").read_text(encoding="utf-8")
        assert "- text layout:" not in manifest
    expected = [
        ("fixed_width", "analyze", 1), ("fixed_width", "analyze", 2),
        ("fixed_width", "checker", 1), ("paragraph", "analyze", 1), ("paragraph", "checker", 1),
    ]
    if missing_checker:
        expected[3:3] = [("fixed_width", "checker", 2), ("fixed_width", "checker", 3)]
        assert dispatcher.incomplete_calls == [{"arm": "fixed_width", "stage": "checker",
                                                "source_id": "fixture", "chunk_id": None,
                                                "reason": "parse_repairs_exhausted"}]
    else:
        assert dispatcher.incomplete_calls == []
    assert fake_responses == len(expected)
    assert [(row["arm"], row["stage"], row["attempt"]) for row in dispatcher.entries] == expected


def test_offline_guard_blocks_provider_process():
    with comparison.offline_subprocesses() as calls:
        with pytest.raises(RecordingError, match="offline plan blocked"):
            comparison.subprocess.Popen(["claude", "-p", "never launched"])
    assert calls == {}


def test_scoped_pdf_keeps_physical_number_and_content(tmp_path):
    from contextlib import closing

    from PIL import Image
    import pypdfium2

    original = tmp_path / "original.pdf"
    destination = tmp_path / "scoped.pdf"
    with pypdfium2.PdfDocument.new() as document:
        for color in ("red", "green", "blue"):
            with closing(document.new_page(80, 80)) as page:
                bitmap = pypdfium2.PdfBitmap.from_pil(Image.new("RGB", (20, 20), color))
                image = pypdfium2.PdfImage.new(document)
                image.set_bitmap(bitmap)
                image.set_matrix(pypdfium2.PdfMatrix().scale(80, 80))
                page.insert_obj(image)
                page.gen_content()
                bitmap.close()
        document.save(original)

    assert comparison.scoped_pdf(original, destination, {2}) == comparison.digest(destination)
    with pypdfium2.PdfDocument(original) as base, pypdfium2.PdfDocument(destination) as copy:
        assert len(base) == len(copy) == 3
        with closing(base[1]) as source, closing(copy[1]) as restricted:
            assert comparison.visible_page(source) == comparison.visible_page(restricted)
        for index in (0, 2):
            with closing(base[index]) as source, closing(copy[index]) as restricted:
                assert list(source.get_objects())
                assert not list(restricted.get_objects())
    assert comparison.prompt_with_scoped_pdf(f"Read `{original}`", original, destination) == f"Read `{destination}`"


def test_checked_billing_profile_rejects_stale_or_different_account(tmp_path):
    profile = tmp_path / ".claude.json"
    account = {"accountUuid": "local", "organizationUuid": "fixture-org", "emailAddress": "fixture@example.invalid",
               "profileFetchedAt": datetime.now(timezone.utc).timestamp() * 1000,
               "organizationType": "claude_max", "billingType": "stripe_subscription", "hasExtraUsageEnabled": False}
    profile.write_text(json.dumps({"oauthAccount": account}))
    identity = comparison.checked_billing_profile({"HOME": str(tmp_path)})
    status = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "subscriptionType": "max",
              "email": "fixture@example.invalid", "orgId": "fixture-org"}
    comparison.verify_auth_identity(status, identity)
    with pytest.raises(RecordingError, match="does not match"):
        comparison.verify_auth_identity({**status, "orgId": "another-account"}, identity)
    profile.write_text(json.dumps({"oauthAccount": {**account, "profileFetchedAt": 0}}))
    with pytest.raises(RecordingError, match="freshness"):
        comparison.checked_billing_profile({"HOME": str(tmp_path)})


def test_dispatch_setup_failure_propagates_as_recording_error(tmp_path, monkeypatch):
    dispatcher = comparison.Dispatcher(tmp_path, {"cli_binary": "/bin/false"}, lambda: None, {})

    def fail(*args, **kwargs):
        raise OSError("simulated provider or setup error")

    monkeypatch.setattr(dispatcher, "_call_parsed", fail)
    with pytest.raises(RecordingError, match="comparison model setup"):
        dispatcher.call_parsed("fixed_width", "prompt", {})
