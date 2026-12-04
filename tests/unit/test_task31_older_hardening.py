from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys

import pytest

from scripts import continue_task21_mixed as continuation
from scripts import grade_task28_continuation as grade28
from scripts import replay_task25_pdf_qualifiers as replay
from scripts import report_task25_repeat_traces as report
from scripts import run_task29_qualifier_layout as task29
from scripts import score_task24_qualifier_pilot as score24
from scripts import score_task27_leaf_mapping as score27
from scripts import score_task28_qualifier_trial as score28


def test_dispatcher_failure_writes_stopped_outcome(tmp_path, monkeypatch):
    m = continuation.mixed
    monkeypatch.setattr(continuation.prior, 'dispatch_lock', lambda *_: nullcontext())
    monkeypatch.setattr(continuation.prior, 'private_root', lambda p: p)
    monkeypatch.setattr(continuation.prior, 'sync_directory', lambda *_: None)
    monkeypatch.setattr(m, 'verify_plan', lambda *_: {'budget': {}})
    monkeypatch.setattr(continuation, 'recovery_verification', lambda *_: (None, None, None, {}))
    monkeypatch.setattr(m.task20, 'dispatch_env', lambda: {})
    monkeypatch.setattr(continuation.transport, 'codex_env', lambda: {})
    monkeypatch.setattr(m, 'billing_preflight', lambda *_: ('billing', 'account'))
    monkeypatch.setattr(continuation, 'ContinuationDispatcher', lambda *_: (_ for _ in ()).throw(RuntimeError('bad')))
    with pytest.raises(RuntimeError, match='bad'):
        continuation.continue_comparison(tmp_path, 'plan', 'approval', 'code')
    state = m.read_json(tmp_path / continuation.CONTINUATION / 'outcome.json')
    assert state['status'] == 'stopped' and state['error_type'] == 'RuntimeError'
    assert state['launch_reservations'] is None and state['original_completion_replayed_offline'] is None


def test_scope_and_horizon_are_not_interchangeable():
    row = SimpleNamespace(scope='local', horizon='annual', passage_ids=[], qualifiers=[], sub_asset_class='asset', view='O')
    a = score24.row_version(row, {})
    row.scope, row.horizon = row.horizon, row.scope
    assert a != score24.row_version(row, {})
    assert a['scope'] == 'local' and a['horizon'] == 'annual'


def test_report_integrity_enforced_under_optimized_python(tmp_path):
    path = tmp_path / 'file.json'
    path.write_text('{}')
    command = [sys.executable, '-O', '-c', 'from pathlib import Path; from scripts.report_task25_repeat_traces import read; read(Path(__import__("sys").argv[1]), "wrong")', str(path)]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode != 0 and 'integrity mismatch' in result.stderr


def test_replay_requires_unique_files_and_correct_digest(tmp_path):
    path = tmp_path / 'source_records.json'
    path.write_text('{}')
    assert replay.unique_file(tmp_path, path.name) == path
    with pytest.raises(ValueError, match='hash mismatch'):
        replay.pinned(path, 'wrong')
    (tmp_path / 'other').mkdir()
    (tmp_path / 'other' / path.name).write_text('{}')
    with pytest.raises(ValueError, match='exactly one'):
        replay.unique_file(tmp_path, path.name)


def test_leaf_scorer_requires_key_hash():
    with pytest.raises(SystemExit):
        score27.main(['answer.csv', 'key.json'])


def test_continuation_pins_shared_qualifier_scorer():
    assert grade28.scoring_files()['score_task28_qualifier_trial.py'] == grade28.trial.digest(Path(score28.__file__))


def test_invalid_anchor_collection_raises_input_error():
    grades = {'rows': {'row': {'support': True, 'claim_class': 'x', 'anchors': []}}}
    with pytest.raises(ValueError, match='invalid anchors'):
        score28.normalize_grades(grades, {}, {'rows': {'row': 'doc'}})


def test_task29_visual_limit_uses_planned_stage_budget():
    logical = {key: 99 for key in task29.mixed.MODELS}
    result = task29.budget([{'chunks': [1]}], {'logical_requests': logical})
    assert result['arms']['Q8-1']['logical_requests']['visual_verifier'] == 33
