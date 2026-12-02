import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from scripts import compare_task22_evidence as plan


def fixture_source(key, chars, firm=None):
    return SimpleNamespace(source_id=key, firm=firm or key), ({}, set(), chars, chars)


def test_draw_repeats_in_source_frame_order_and_honors_exclusions():
    rows = [fixture_source(key, chars) for key, chars in (
        ("long-2", 75_000), ("bottom-outside", 7_000), ("short-1", 12_000),
        ("middle-3-excluded", 35_000), ("middle-1", 34_000), ("large", 55_000),
        ("long-1", 60_001), ("middle-2", 40_000), ("top-outside", 100_000),
    )]
    sources = [source for source, _ in rows]
    frame = {source.source_id: features for source, features in rows}
    excluded = {"middle-3-excluded"}
    expected = ["long-2", "short-1", "middle-1", "large", "long-1", "middle-2"]
    assert [row.source_id for row in plan.selection(sources, frame, excluded)] == expected
    assert [row.source_id for row in plan.selection(list(reversed(sources)), frame, excluded)] == expected[::-1]
    with pytest.raises(plan.prior.ComparisonError, match="length band"):
        plan.selection(sources, frame, excluded | {"middle-1"})


def fake_study(monkeypatch, tmp_path):
    source_id = "synthetic-sensitive-source-id"
    source = {
        "source_id": source_id, "title": "Synthetic private title", "firm": "Synthetic private firm",
        "url": "", "rendered_chars": 60_001,
        **{route: {"path": str(tmp_path / route), "sha256": "demo"} for route in ("markdown", "pdf")},
    }
    frames = [{
        "source_id": source_id, "physical_page_count": 2, "selected_physical_pages": [2],
        "pdf_work_path": str(tmp_path / "pdf"),
        "chunks": [
            {"chunk_id": "char:0-3", "physical_pages": [], "current_range": [0, 3]},
            {"chunk_id": "pdf:2", "physical_pages": [2], "current_range": None},
        ],
    }]
    old_frames = {source_id: {"arms": {plan.LAYOUT: {"analyze": frames[0]}}}}
    monkeypatch.setattr(plan, "load_study", lambda: {
        "prior_mixed_plan": {}, "selected_rows": [source], "exclusions": {"prior": ["known"]},
        "eligible_bands": [1] * 7, "input_pins": {}, "prior_sizing": old_frames,
    })

    def fake_profile(_, prompt):
        original = {"engine": "codex", "model": "fixture", "effort": "high", "prompt_sha256": plan.evidence.BASELINE_SHA256}
        changed = {**original, "prompt_sha256": plan.evidence.verify_analyze_prompt(prompt)}
        return {
            "stage_settings": {"control": {"analyze": original}, "treatment": {"analyze": changed}},
            "tool_paths": {"claude": "/fixture/claude", "codex": "/fixture/codex"}, "transport": {},
        }

    def fake_measure(study, root, prompt, routing):
        image_dir = root / "pinned-page-images" / source_id
        image_dir.mkdir(parents=True)
        asset = image_dir / "physical-page-0002.png"
        Image.new("RGB", (32, 24)).save(asset)
        images = {source_id: {"2": {"path": str(asset), "sha256": plan.digest(asset), "bytes": asset.stat().st_size,
                                    "width": 32, "height": 24}}}
        stress = {arm: {"oversize": 2, "probes": 2} for arm in plan.ARMS}
        return {arm: frames for arm in plan.ARMS}, images, {"model_launches": 0, "codex_repair_stress": stress}

    monkeypatch.setattr(plan, "profile", fake_profile)
    monkeypatch.setattr(plan, "measure", fake_measure)
    return source_id


def test_offline_package_verifies_and_packet_keeps_input_details_private(tmp_path, monkeypatch):
    source_id = fake_study(monkeypatch, tmp_path)
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    arm = plan.build_plan(root)
    plan_sha = plan.digest(root / plan.PLAN)
    assert plan.verify_plan(root, plan_sha) == arm
    assert plan.coverage(arm["arm_sources"]["control"])["selected_pdf_pages"] == 1
    assert arm["budget"]["combined_launch_limit"] == 144
    assert arm["budget"]["attempts_by_provider"] == {"claude": 40, "codex": 104}
    assert arm["budget"]["arms"]["control"]["initial_analyze_plus_max_checker"] == 3
    approval = (root / plan.APPROVAL).read_text()
    assert plan_sha in approval
    assert str(root / plan.SELECTED) in approval
    assert "actual repair must pass" in approval
    assert source_id not in approval
    assert "Synthetic private title" not in approval
    with pytest.raises(plan.prior.ComparisonError, match="empty owner-only"):
        plan.build_plan(root)

    image = root / "pinned-page-images" / source_id / "physical-page-0002.png"
    image.write_bytes(image.read_bytes() + b"drift")
    with pytest.raises(plan.prior.ComparisonError, match="page attestation"):
        plan.verify_plan(root, plan_sha)


def test_recomputed_scope_rejects_a_changed_ceiling(tmp_path, monkeypatch):
    fake_study(monkeypatch, tmp_path)
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    original = plan.build_plan(root)
    original["budget"]["combined_launch_limit"] = 648
    path = root / plan.PLAN
    path.write_text(json.dumps(original))
    with pytest.raises(plan.prior.ComparisonError, match="dispatch ceilings"):
        plan.verify_plan(root, plan.digest(path))


def test_mixed_dispatcher_adapters_use_only_the_frozen_per_arm_caps(tmp_path, monkeypatch):
    fake_study(monkeypatch, tmp_path)
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    frozen = plan.build_plan(root)
    routing = plan.mixed.read_json(Path(frozen["runtime_routing"]))
    dispatchers = []
    for arm in plan.ARMS:
        run_root, prompt, settings = plan.dispatcher_input(frozen, routing, arm)
        dispatcher = plan.mixed.Dispatcher(run_root, settings, lambda: None, {})
        assert dispatcher.plan["budget"]["combined_launch_limit"] == 72
        assert dispatcher.plan["budget"]["attempts_by_provider"] == {"claude": 20, "codex": 52}
        assert dispatcher.plan["budget"]["max_repairs_per_request"] == 2
        assert dispatcher.plan["budget"]["arms"][plan.LAYOUT]["logical_requests"]["analyze"] == 2
        assert dispatcher.plan["arm_sources"][plan.LAYOUT] == frozen["arm_sources"][arm]
        assert dispatcher.plan["stage_settings"]["analyze"]["prompt_sha256"] == plan.digest(prompt)
        dispatchers.append(dispatcher)
    assert len({item.root for item in dispatchers}) == 2
    assert len({len(str(item.root)) for item in dispatchers}) == 1
    assert not any(item in str(dispatcher.root) for item in plan.ARMS for dispatcher in dispatchers)


def test_exact_analyze_insertion_and_equal_neutral_checker_sizes(tmp_path, monkeypatch):
    ingest = plan.mixed.ingest
    original = tmp_path / "original.pdf"
    copied = tmp_path / "copy.pdf"
    snapshot = tmp_path / "snapshot.txt"
    original.write_bytes(b"synthetic PDF input")
    copied.write_bytes(original.read_bytes())
    snapshot.write_text("We are overweight Japan equities through year-end.\n")
    source = ingest.SourceRecord("fixture", "Fixture firm", "", "Outlook", "", "", "md", snapshot, original)
    text_end = len(snapshot.read_text())
    chunks = [
        ingest.Chunk(f"char:0-{text_end}", f"char:0-{text_end}", snapshot, kind="text_chars",
                     char_start=0, char_end=text_end, current_text_only=True),
        ingest.Chunk("pdf:2", "p.2", copied, kind="paired_pdf_pages", pages=(2,)),
    ]
    input_frame = ingest.IngestedSource(source, snapshot, snapshot, chunks, pdf_native_path=copied,
                                        pdf_snapshot_text_path=snapshot, pdf_page_count=2, flagged_pages=(2,))
    frame = plan.shared_pdf_input(input_frame)
    description = plan.describe_inputs(frame)
    assert frame.pdf_native_path == frame.chunks[1].source_path == original
    assert description["pdf_work_path"] == str(original)

    common, control = plan.sizing.analyze_template()
    treatment = plan.evidence.render_analyze_prompt().decode()
    rule = plan.evidence.EVIDENCE_RULE.read_text()
    original_compose = plan.mixed.llm._compose_prompt
    original_repair = plan.mixed.llm._repair_prompt
    original_image = plan.transport.image_prompt

    def request_bytes(template):
        formatted = []
        visual = {}

        def show(function):
            def wrapper(*args, **kwargs):
                prompt = function(*args, **kwargs)
                formatted.append(prompt)
                return prompt
            return wrapper

        def attach(*args, **kwargs):
            outbound = original_image(*args, **kwargs)
            visual[args[0]] = outbound
            return outbound

        with monkeypatch.context() as context:
            context.setattr(plan.mixed.llm, "_compose_prompt", show(original_compose))
            context.setattr(plan.mixed.llm, "_repair_prompt", show(original_repair))
            context.setattr(plan.transport, "image_prompt", attach)
            plan.mixed.analyze_probes(source, frame, description, {"2": {"bytes": 32}}, common, template)
        return [visual.get(prompt, prompt) for prompt in formatted]

    left, right = request_bytes(control), request_bytes(treatment)
    assert len(left) == len(right) == 6
    assert all(item.count(rule) == 1 for item in right)
    assert [item.replace(rule, "", 1) for item in right] == left
    assert all(str(original) not in item for item in left[3:])
    assert all("attached page images" in item for item in left[3:])
    routing = plan.runtime_routing(tmp_path)
    roots = [Path(routing["root_by_arm"][arm]) for arm in plan.ARMS]
    checker = [plan.review_probes(frame, description, root, {"checker_probes": {"2": {}, "384": {}}})
               for root in roots]
    assert checker[0] == checker[1]
    assert all(item not in str(root) for root in roots for item in plan.ARMS)
