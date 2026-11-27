"""Control safety and real orchestration with synthetic source/model data."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import recorded_control as control
from marketsrecon.recording import RecordingError
from tests.unit.test_run import _echoed_candidate, _passing_verdicts
from scripts.check_recorded_control import compare_replay, grid_passes, grid_page_overrides, source_segments, verify_record_integrity
from marketsrecon.commentary import Commentary, Segment, row_columns

QUOTE = "We are overweight US Equities in our portfolio over the coming year."


def launch(command, **kwargs):
    inputs = json.loads(command[-1].split("## Machine-readable inputs\n", 1)[1])
    if "chunk_id" in inputs:
        payload = {"summary": "stance", "candidates": [_echoed_candidate(inputs["source_id"], inputs["chunk_id"], "US Equities", QUOTE, "char:0-2000")]}
    elif "candidates" in inputs:
        payload = json.loads(_passing_verdicts(len(inputs["candidates"])))
    elif "groups" in inputs:
        payload = {"groups": [{"group_id": g["group_id"], "verdict": "same_claim", "reason": "same"} for g in inputs["groups"]]}
    elif "native_source_path" in inputs:
        payload = {k: inputs[k] for k in ("firm", "document_title", "date", "url")}
        payload.update(stances=[], themes=[])
    elif "final_calls" in inputs:
        payload = "# Synthetic\n\n## Sources\n- Synthetic first\n- Synthetic second\n"
    else:
        raise AssertionError(inputs)
    return SimpleNamespace(pid=123, returncode=0, communicate=lambda: (payload if isinstance(payload, str) else json.dumps(payload), ""))


def test_full_control_and_strict_replay(tmp_path, monkeypatch):
    source_csv = tmp_path / "sources.csv"
    source_csv.write_text("firm,source,url,local_file\nSynthetic,First,,first.md\nSynthetic,Second,,second.md\n")
    for name in ("first.md", "second.md"):
        (tmp_path / name).write_text(QUOTE)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(control.llm, "_default_runner", control.forbidden_runner)
    live, replay = tmp_path / "live", tmp_path / "replay"
    live.mkdir(); replay.mkdir()
    runner = control.BoundedRunner(live, launch=launch)
    control.pipeline(live, source_csv, runner)
    control.verify_records(live)
    verify_record_integrity(live)
    assert len(runner.entries) == 8  # 2 extraction, 2 checker, reconcile, 2 digest, page
    replay_runner = control.ReplayRunner(runner.entries, live, replay)
    control.pipeline(replay, source_csv, replay_runner)
    replay_runner.finish()
    assert (live / "deliverables/output-client.csv").read_bytes() == (replay / "deliverables/output-client.csv").read_bytes()
    assert (live / "deliverables/failures-client.csv").read_bytes() == (replay / "deliverables/failures-client.csv").read_bytes()
    assert (live / "deliverables/firm-summaries.docx").exists()
    assert compare_replay(live, replay)['attempts_compared'] == 8
    changed = replay / 'deliverables/output-client.csv'
    changed.write_text(changed.read_text().replace('US Equities','UK Equities'))
    with pytest.raises(ValueError, match='replay output mismatch'):
        compare_replay(live, replay)


@pytest.mark.parametrize(
    ("expected_firm", "result_sources", "error", "expected_pages"),
    [
        ("Second firm", "", "missing source digests", 0),
        ("Second firm", "First firm,Second,,second.md\n", "missing firm pages", 1),
        ("First/firm", "First/firm,Second,,second.md\n", "missing firm pages", 1),
    ],
)
def test_control_rejects_incomplete_summary_coverage(
    tmp_path, monkeypatch, expected_firm, result_sources, error, expected_pages,
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(control.llm, "_default_runner", control.forbidden_runner)
    for name in ("first.md", "second.md"):
        (tmp_path / name).write_text(QUOTE)
    header = "firm,source,url,local_file\n"
    first_source = "First firm,First,,first.md\n"
    expected_csv = tmp_path / "sources.csv"
    expected_csv.write_text(header + first_source + f"{expected_firm},Second,,second.md\n")
    result_csv = tmp_path / "result-sources.csv"
    result_csv.write_text(header + first_source + result_sources)
    root = tmp_path / "live"
    root.mkdir()
    runner = control.BoundedRunner(root, launch=launch)
    artifacts = control.run_control_reconciliation(root, result_csv, runner)
    monkeypatch.setattr(control, "run_control_reconciliation", lambda *_: artifacts)

    with pytest.raises(RecordingError, match=error):
        control.pipeline(root, expected_csv, runner)

    assert len(list((root / "firm-pages").glob("*.md"))) == expected_pages
    assert not (root / "deliverables/firm-summaries.docx").exists()


def test_cap_prevents_next_launch_and_existing_journal_prevents_rerun(tmp_path):
    calls = []
    def fake(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(pid=1, returncode=0, communicate=lambda: ('{}', ''))
    runner = control.BoundedRunner(tmp_path, launch=fake, limit=2)
    for _ in range(2):
        runner(['claude', '-p', 'request'], 'request')
    assert all(command[-2:] == ['--','request'] for command in calls)
    with pytest.raises(RecordingError, match="limit"):
        runner(['claude', '-p', 'request'], 'request')
    assert len(calls) == 2
    with pytest.raises(RecordingError, match="already started"):
        control.BoundedRunner(tmp_path, launch=fake)


def test_provider_failure_stops_without_repair_and_retains_streams(tmp_path):
    runner = control.BoundedRunner(tmp_path, launch=lambda *a, **kw:
        SimpleNamespace(pid=1, returncode=1, communicate=lambda: ('partial', 'quota exceeded')))
    with pytest.raises(RecordingError) as caught:
        runner(['claude', '-p', 'request'], 'request')
    assert caught.value.stdout == 'partial'
    assert caught.value.stderr == 'quota exceeded'
    assert control.read_json(runner.journal)[0]['returncode'] == 1


def test_post_launch_journal_failure_terminates_provider(tmp_path, monkeypatch):
    events=[]
    process=SimpleNamespace(pid=1,returncode=-15,
        terminate=lambda:events.append('terminated'),
        communicate=lambda **kw:('partial','stopped'))
    runner=control.BoundedRunner(tmp_path,launch=lambda *a,**kw:process)
    real_write=control.atomic_json
    def fail_started(path,value):
        if value and value[-1]['status']=='started':
            raise RecordingError('disk failure after launch')
        real_write(path,value)
    monkeypatch.setattr(control,'atomic_json',fail_started)
    with pytest.raises(RecordingError,match='runner stopped'):
        runner(['claude','-p','request'],'request')
    assert events==['terminated']
    assert control.read_json(runner.journal)[0]['stdout']=='partial'


def test_stopped_control_audits_successes_but_cannot_pass_baseline(tmp_path,monkeypatch):
    source=tmp_path/'source.md'
    source.write_text(QUOTE)
    sources=tmp_path/'sources.csv'
    sources.write_text(f'firm,source,url,local_file\nSynthetic,First,,{source}\n')
    live=tmp_path/'live'; live.mkdir()
    def fail_checker(command,**kwargs):
        if command[0]=='claude':
            return SimpleNamespace(pid=1,returncode=1,communicate=lambda:('', 'synthetic argument error'))
        return launch(command,**kwargs)
    runner=control.BoundedRunner(live,launch=fail_checker)
    monkeypatch.setattr(control.llm,'_default_runner',control.forbidden_runner)
    with pytest.raises(RecordingError,match='provider error'):
        control.pipeline(live,sources,runner)
    report=control.verify_records(live,allow_incomplete=True)
    assert report['attempts']==2 and report['successful_parser_replays']==1
    assert report['terminal_failures']==[{'stage':'checker','status':'runner_error','attempt':1}]
    with pytest.raises(RecordingError,match='incomplete baseline'):
        control.verify_records(live)


@pytest.mark.parametrize("change", ["prompt", "model", "extra", "missing"])
def test_replay_rejects_drift_and_unconsumed_attempts(change):
    original = ['codex', 'exec', '-m', 'approved', '/old/input']
    runner = control.ReplayRunner([{'command': original, 'status': 'finished', 'returncode': 0, 'stdout': '{}', 'stderr': ''}], Path('/old'), Path('/new'))
    command = ['codex', 'exec', '-m', 'approved', '/new/input']
    if change == 'missing':
        with pytest.raises(RecordingError, match='unconsumed'): runner.finish()
        return
    if change == 'prompt': command[-1] += ' modified'
    if change == 'model': command[3] = 'different'
    if change == 'extra': runner.position = 1
    with pytest.raises(RecordingError): runner(command, command[-1])


@pytest.mark.parametrize('change', ['none','page','source','empty','view'])
def test_grid_evidence_is_bound_to_source_page_and_stance(change):
    title='Synthetic allocation'
    source=title if change!='source' else 'Different synthetic document'
    page=6 if change=='page' else 5
    evidence='' if change=='empty' else 'Synthetic current endpoint at target'
    row={'Source':source,'View':'U' if change=='view' else 'N',
         **row_columns(Commentary((Segment('',f'p.{page} (read from PDF)','Synthetic',evidence),)))}
    assert grid_passes(row,title,{'page':5,'view':'N'}) is (change=='none')


@pytest.mark.parametrize(('locator', 'additional_pages', 'expected'), [
    ("p.4 - '2026 p.5 outlook' (read from PDF)", (), False),
    ("p.4 - '2026 p.5 outlook' (read from PDF)", (4,), True),
    ("p.5 - '2026 p.4 outlook' (read from PDF)", (), True),
    ("p.4-6 - '2026 p.7 outlook' (read from PDF)", (), True),
    ("p.4; p.5 (read from PDF)", (), True),
    ("p.5 - '2026 outlook'", (), False),
])
def test_grid_page_citations_ignore_quoted_titles(locator, additional_pages, expected):
    title = 'Synthetic allocation'
    row = {'Source': title, 'View': 'N',
           **row_columns(Commentary((Segment('', locator, 'Synthetic', 'Synthetic evidence'),)))}
    assert grid_passes(row, title, {'page': 5, 'view': 'N'}, additional_pages) is expected


def test_merged_title_list_is_not_evidence_lineage():
    row={'Source':'First | Second',**row_columns(Commentary((Segment('', 'p.5 (read from PDF)','Synthetic','Synthetic evidence'),)))}
    assert source_segments(row,'Second') == []


@pytest.mark.parametrize('tamper',['none','source','view','page','leaf'])
def test_equivalent_grid_pages_require_reviewed_source_hash_and_endpoint(tmp_path,tamper):
    source=tmp_path/'source.pdf';source.write_bytes(b'synthetic source')
    reference=tmp_path/'control.json';reference.write_text('{}')
    grid={'Synthetic leaf':{'view':'N','page':5}}
    review={'source_title':control.TITLES[1],'source_pdf_sha256':control.digest(source),
            'grid_control_sha256':control.digest(reference),'reviewed_by':['lead','independent'],
            'equivalents':{'Synthetic leaf':{'view':'N','detailed_page':5,
                                           'additional_pages':[4],'reason':'Synthetic duplicated grid'}}}
    if tamper=='source': source.write_bytes(b'changed')
    if tamper=='view': review['equivalents']['Synthetic leaf']['view']='O'
    if tamper=='page': review['equivalents']['Synthetic leaf']['additional_pages']=[7]
    if tamper=='leaf': review['equivalents']['Other']=review['equivalents'].pop('Synthetic leaf')
    control.atomic_json(tmp_path/'reviewed-grid-pages.json',review)
    if tamper!='none':
        with pytest.raises(ValueError): grid_page_overrides(tmp_path,reference,source,grid)
    else:
        pages=grid_page_overrides(tmp_path,reference,source,grid)
        row={'Source':control.TITLES[1],'View':'N',
             **row_columns(Commentary((Segment('','p.4 (read from PDF)','Synthetic','Synthetic evidence'),)))}
        assert not grid_passes(row,control.TITLES[1],grid['Synthetic leaf'])
        assert grid_passes(row,control.TITLES[1],grid['Synthetic leaf'],pages['Synthetic leaf'])


def test_source_list_mutation_is_rejected_before_loading(tmp_path):
    source=tmp_path/'sources.csv'
    source.write_text('approved bytes')
    control.atomic_json(tmp_path/'billing-preflight.json', {'sources_csv_sha256':control.digest(source)})
    source.write_text('different document paths')
    with pytest.raises(RecordingError,match='source list changed'):
        control.verify_inputs(tmp_path)
