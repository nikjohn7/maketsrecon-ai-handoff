"""Exercise the Task 24 boundary without starting any provider process."""

from contextlib import contextmanager
import json
from pathlib import Path

import pytest

from scripts import run_task24_qualifier_pilot as trial


def test_four_arm_budget_and_routing_preserve_provider_limits(tmp_path):
    selected = [
        {"archived_analyze_geometry": {"chunks": [None] * count}}
        for count in (4, 5)
    ]
    limits = {"claude": 20, "codex": 52}
    inherited = {"budget": {"arms": {"treatment": {"attempts_by_provider": limits}}}}
    budget = trial.budget(selected, inherited)
    assert budget["combined_launch_limit"] == 100
    assert budget["max_repairs_per_request"] == 2
    assert budget["feasibility_screen"]["provider_initials"] == {"codex": 15, "claude": 8}
    assert set(budget["arms"]) == {"R1", "R2", "Q1", "Q2"}
    for arm in budget["arms"].values():
        assert arm["launch_limit"] == 25
        assert arm["initial_analyze_plus_max_checker"] == 11
        assert arm["attempts_by_provider"] == limits

    roots = trial.routing(tmp_path)["root_by_arm"]
    paths = [Path(path) for path in roots.values()]
    assert len(set(paths)) == 4
    assert {path.parent for path in paths} == {tmp_path / "runs"}
    assert {len(path.name) for path in paths} == {16}


@pytest.mark.parametrize("last_arm_calls", [25, 26])
def test_dispatch_lock_seal_and_four_arm_ceiling(tmp_path, monkeypatch, last_arm_calls):
    root = tmp_path.resolve() / "trial"
    root.mkdir(mode=0o700)
    route = trial.routing(root)
    scope = {"routing": route, "budget": {"combined_launch_limit": 100}}
    chronology = []

    @contextmanager
    def lock(path):
        assert path == root.parent
        chronology.append("lock")
        yield
        chronology.append("unlock")

    def approved(path, scope_sha, approval_sha, launcher_sha, *, prelaunch):
        assert path == root and prelaunch
        assert (scope_sha, approval_sha, launcher_sha) == ("scope", "approval", "launcher")
        assert chronology == ["lock"]
        assert not (root / "live").exists()
        chronology.append("verify")
        return scope, [], {}

    def billing(path, current_scope, scope_sha, approval_sha, env):
        assert path == root and current_scope == scope
        assert (scope_sha, approval_sha, env) == ("scope", "approval", {})
        assert chronology == ["lock", "verify"]
        assert not (root / "live").exists()
        chronology.append("billing")
        return {}, None

    class Dispatcher:
        def __init__(self, root, config, verify, env):
            self.root = root
            self.entries = []
            self.verify = verify

        def verify_journal(self):
            pass

    def publish(plan, sources, frames, arm, dispatcher):
        assert (root / "live" / trial.RUNTIME).exists()
        assert dispatcher.root == Path(route["root_by_arm"][arm])
        chronology.append(arm)
        for _ in range(last_arm_calls if arm == "Q2" else 25):
            dispatcher.verify()
            dispatcher.entries.append({})
        return {"launches": len(dispatcher.entries)}

    monkeypatch.setattr(trial.prior, "dispatch_lock", lock)
    monkeypatch.setattr(trial, "approved_inputs", approved)
    monkeypatch.setattr(trial.task22, "provider_environment", dict)
    monkeypatch.setattr(trial.task22, "preflight", billing)
    monkeypatch.setattr(trial.task22, "local_provider_check", lambda *_: None)
    monkeypatch.setattr(trial.task23, "materialize", lambda *_: ({}, [], {}))
    monkeypatch.setattr(trial, "verify_review_images", lambda *_: None)
    monkeypatch.setattr(trial.task23, "derived_pins", lambda *_: {})
    monkeypatch.setattr(trial.task23, "artifact_pins", lambda *_: {})
    monkeypatch.setattr(trial, "dispatcher_input", lambda plan, route, arm: (Path(route["root_by_arm"][arm]), arm, {}))
    monkeypatch.setattr(trial.mixed, "Dispatcher", Dispatcher)
    monkeypatch.setattr(trial.task22, "publish_arm", publish)

    if last_arm_calls == 25:
        assert trial.run_live(root, "scope", "approval", "launcher")["status"] == "complete"
    else:
        with pytest.raises(trial.prior.ComparisonError, match="four-arm launch ceiling"):
            trial.run_live(root, "scope", "approval", "launcher")
    outcome = json.loads((root / "live" / trial.OUTCOME).read_text())
    assert outcome["launch_reservations"] == 100
    assert outcome["status"] == ("complete" if last_arm_calls == 25 else "stopped")
    assert chronology[:7] == ["lock", "verify", "billing", "R1", "R2", "Q1", "Q2"]
    with pytest.raises(trial.prior.ComparisonError, match="one-use"):
        trial.run_live(root, "scope", "approval", "launcher")


def test_current_written_approval_is_required_before_scope_read(tmp_path):
    with pytest.raises(trial.prior.ComparisonError, match="current exact Task 24 approval"):
        trial.record_approval(tmp_path, "scope", "launcher", trial.task23.USER_APPROVAL)
    assert not (tmp_path / trial.APPROVAL).exists()


def test_source_only_seal_requires_exact_offsets_and_unused_trial(tmp_path):
    root = tmp_path.resolve()
    snapshot = root / "reference" / "source-review" / "sample" / "markdown-snapshot.txt"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text("Á source stance.", encoding="utf-8")
    snapshot.chmod(0o600)
    snapshot_pin = {"path": str(snapshot), "sha256": trial.digest(snapshot)}
    selected = [{
        "source_alias": "sample",
        "archived_analyze_geometry": {
            "text_snapshot_sha256": snapshot_pin["sha256"],
            "selected_physical_pages": [],
        },
    }]
    inputs_file = root / trial.REFERENCE_INPUTS
    trial.atomic_json(inputs_file, {
        "schema_version": 1,
        "sources": [{
            "source_alias": "sample",
            "markdown_snapshot": snapshot_pin,
            "selected_physical_pages": [],
        }],
    })
    inputs_sha = trial.digest(inputs_file)
    evidence = {"element": "direction", "char_start": 2, "char_end": 8, "quote": "source"}
    seal = {
        "schema_version": 1, "status": "closed", "outputs_observed": False,
        "source_inputs_sha256": inputs_sha,
        "anchors": [{
            "anchor_id": "one", "source_alias": "sample", "asset_leaf": "US Equities",
            "asset_scope": "An example sleeve", "direction": "O", "horizon": None,
            "material_limits": [], "evidence": [evidence, {**evidence, "element": "asset_scope"}],
        }],
    }
    path = root / trial.REFERENCE
    trial.atomic_json(path, seal)
    trial.verify_reference(root, selected, inputs_sha, trial.digest(path), prelaunch=True)
    evidence["char_start"] = 3
    trial.atomic_json(path, seal)
    with pytest.raises(trial.prior.ComparisonError, match="frozen Markdown offsets"):
        trial.verify_reference(root, selected, inputs_sha, trial.digest(path), prelaunch=True)
    (root / "runs").mkdir()
    with pytest.raises(trial.prior.ComparisonError, match="one-use"):
        trial.verify_reference(root, selected, inputs_sha, trial.digest(path), prelaunch=True)


def test_dispatched_image_must_match_the_frozen_review_image(tmp_path):
    manifest = tmp_path.resolve() / trial.REFERENCE_INPUTS
    trial.atomic_json(manifest, {"sources": [{"selected_physical_pages": [{"physical_page": 2, "sha256": "review"}]}]})
    scope = {"source_inputs_sha256": trial.digest(manifest), "selected_sources": [{"source_id": "fixture"}]}
    trial.verify_review_images(tmp_path.resolve(), scope, {"fixture": {"2": {"sha256": "review"}}})
    with pytest.raises(trial.prior.ComparisonError, match="sealed source-only review images"):
        trial.verify_review_images(tmp_path.resolve(), scope, {"fixture": {"2": {"sha256": "changed"}}})
