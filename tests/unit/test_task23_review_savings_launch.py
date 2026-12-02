"""Task 23 guard checks with synthetic receipts and no provider or renderer."""

from contextlib import contextmanager
from copy import deepcopy
import json

import pytest

from scripts import run_task23_review_savings as runner


def test_archived_geometry_checks_canonical_path_text_and_pdf_scope():
    row = {"pdf": {"path": "/new/original.pdf"}, "archived_analyze_geometry": {
        "source_id": "fixture", "selected_physical_pages": [2],
        "chunks": [
            {"chunk_id": "text", "physical_pages": [], "chunk_content_sha256": "text"},
            {"chunk_id": "visual", "physical_pages": [2], "chunk_content_sha256": "old-path-content"},
        ],
    }}
    runtime = deepcopy(row["archived_analyze_geometry"])
    runtime["pdf_work_path"] = "/new/original.pdf"
    runtime["chunks"][1]["chunk_content_sha256"] = "canonical-path-content"
    runner.verify_geometry(runtime, row)

    for change in (
        {"pdf_work_path": "/different/original.pdf"},
        {"selected_physical_pages": [3]},
        {"chunks": [{"chunk_id": "text", "physical_pages": [], "chunk_content_sha256": "drift"},
                    runtime["chunks"][1]]},
    ):
        with pytest.raises(runner.prior.ComparisonError, match="sealed archive"):
            runner.verify_geometry(runtime | change, row)


@pytest.fixture
def guarded_trial(tmp_path, monkeypatch):
    root = tmp_path.resolve() / "task-parent" / "trial"
    root.mkdir(mode=0o700, parents=True)
    calls = []
    locked = False
    payload = ({"fixture-source": object()}, [{"source_id": "fixture-source"}], {"fixture-source": {}})
    scope = {"budget": {"combined_launch_limit": 144}}

    @contextmanager
    def lock(path):
        nonlocal locked
        assert path == root.parent
        locked = True
        calls.append("lock")
        try:
            yield
        finally:
            locked = False

    def verify(path, approval, launcher):
        assert locked and path == root and (approval, launcher) == ("approval", "launcher")
        assert not (root / "live").exists()
        calls.append("approval")
        return scope, ["fixture-source"], {}

    def preflight(path, current_scope, scope_sha, approval, env):
        assert locked and (path, current_scope, scope_sha, approval) == (root, scope, runner.SCOPE_SHA, "approval")
        assert not (root / "live").exists()
        calls.append("billing")
        return {}, "account"

    def concurrency(current_scope, env, identity):
        assert locked and current_scope is scope and identity == "account"
        calls.append("concurrency")

    def materialize(marker, current_scope, sources):
        assert locked and marker == root / "live" and marker.is_dir() and current_scope is scope
        assert sources == ["fixture-source"]
        calls.append("materialize")
        return payload

    def dispatcher_input(plan, route, arm):
        assert all(plan["arm_sources"][name] is payload[1] for name in runner.ARMS)
        assert plan["image_pins"] is payload[2]
        return root / "runs" / route["root_by_arm"][arm].split("/")[-1], arm, {}

    class Dispatcher:
        def __init__(self, arm_root, config, verify, env):
            self.root = arm_root
            self.entries = []
            self.verify = verify

        def verify_journal(self):
            pass

    def publish(plan, sources, frames, arm, dispatcher):
        assert frames is payload[0]
        sealed = json.loads((root / "live" / runner.RUNTIME).read_text())
        assert sealed["derived_before_launch"] is True
        source_work = dispatcher.root / "live" / runner.LAYOUT / "work" / runner.LAYOUT / sources[0]
        assert source_work.is_dir() and source_work.stat().st_mode & 0o777 == 0o700
        (source_work / "memory.md").write_text(arm)
        (source_work / "checker-verdicts.json").write_text("[]")
        dispatcher.verify()
        dispatcher.entries.append({"sequence": 1})
        calls.append(arm)
        return {"launches": 1}

    scope["analyze_prompt_files"] = {arm: {"path": arm} for arm in runner.ARMS}
    monkeypatch.setattr(runner.prior, "dispatch_lock", lock)
    monkeypatch.setattr(runner, "approved_inputs", verify)
    monkeypatch.setattr(runner.task22, "provider_environment", dict)
    monkeypatch.setattr(runner.task22, "preflight", preflight)
    monkeypatch.setattr(runner.task22, "local_provider_check", concurrency)
    monkeypatch.setattr(runner, "materialize", materialize)
    monkeypatch.setattr(runner, "derived_pins", lambda *args: {})
    monkeypatch.setattr(runner.frozen, "dispatcher_input", dispatcher_input)
    monkeypatch.setattr(runner.mixed, "Dispatcher", Dispatcher)
    monkeypatch.setattr(runner.task22, "publish_arm", publish)
    monkeypatch.setattr(runner, "artifact_pins", lambda *args: {})
    return root, calls


def test_one_live_marker_and_one_materialization_feed_both_arms(guarded_trial):
    root, calls = guarded_trial
    result = runner.run_live(root, "approval", "launcher")
    assert result["status"] == "complete"
    assert result["launch_reservations"] == 2
    assert calls == ["lock", "approval", "billing", "concurrency", "materialize",
                     "concurrency", "control", "concurrency", "treatment"]
    runtime = json.loads((root / "live" / runner.RUNTIME).read_text())
    roots = tuple(runtime["routing"]["root_by_arm"].values())
    assert len(set(roots)) == 2 and all(len(path.rsplit("/", 1)[-1]) == 16 for path in roots)
    with pytest.raises(runner.prior.ComparisonError, match="one-use"):
        runner.run_live(root, "approval", "launcher")
    assert calls.count("billing") == calls.count("materialize") == 1


def test_billing_failure_never_creates_marker_or_materializes(guarded_trial, monkeypatch):
    root, calls = guarded_trial

    def denied(*args):
        raise runner.prior.ComparisonError("synthetic billing refusal")

    monkeypatch.setattr(runner.task22, "preflight", denied)
    with pytest.raises(runner.prior.ComparisonError, match="billing refusal"):
        runner.run_live(root, "approval", "launcher")
    assert calls == ["lock", "approval"]
    assert not (root / "live").exists()


def test_source_drift_stops_before_any_arm_reservation(guarded_trial, monkeypatch):
    root, calls = guarded_trial

    def denied(*args):
        raise runner.prior.ComparisonError("synthetic source drift")

    monkeypatch.setattr(runner, "materialize", denied)
    with pytest.raises(runner.prior.ComparisonError, match="source drift"):
        runner.run_live(root, "approval", "launcher")
    outcome = json.loads((root / "live" / runner.OUTCOME).read_text())
    assert outcome["status"] == "stopped" and outcome["launch_reservations"] == 0
    assert not (root / "runs").exists()
    assert calls == ["lock", "approval", "billing", "concurrency"]


def test_approval_requires_exact_credit_confirmation(guarded_trial):
    root, calls = guarded_trial
    with pytest.raises(runner.prior.ComparisonError, match="disabled usage-credit confirmation"):
        runner.record_approval(root, "launcher", "approved", "credits unknown")
    assert not calls and not (root / runner.APPROVAL).exists()
