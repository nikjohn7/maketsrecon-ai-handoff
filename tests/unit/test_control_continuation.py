import json
from types import SimpleNamespace

import pytest

from marketsrecon.recording import RecordingError
from scripts import recorded_control as control
from scripts.continue_recorded_control import ContinuationRunner, PrefixReplay
from scripts.check_recorded_control import verify_continuation
from tests.unit.test_recorded_control import QUOTE, launch


def make_prior(tmp_path,folder='old'):
    source=tmp_path/'source.md';source.write_text(QUOTE)
    sources=tmp_path/'sources.csv'
    sources.write_text(f'firm,source,url,local_file\nSynthetic,First,,{source}\nSynthetic,Second,,{source}\n')
    old=tmp_path/folder;old.mkdir()
    def fail_checker(command,**kwargs):
        if command[0]=='claude':
            return SimpleNamespace(pid=1,returncode=1,communicate=lambda:('', 'synthetic checker startup error'))
        return launch(command,**kwargs)
    prior=control.BoundedRunner(old,launch=fail_checker)
    with pytest.raises(RecordingError): control.pipeline(old,sources,prior)
    index=control.read_json(old/'model-records/index.json')['attempts']
    links=[{'path':str(old/'model-records'/e['file']),'sha256':control.digest(old/'model-records'/e['file'])} for e in index]
    boundary=dict(prior.entries[-1],recorded_from=links[-1])
    return old,sources,prior.entries[:-1],boundary,links[:-1]


def test_continue_reuses_extraction_and_counts_new_dispatch_only(tmp_path,monkeypatch):
    monkeypatch.setattr(control.llm,'_default_runner',control.forbidden_runner)
    old,sources,prefix,boundary,links=make_prior(tmp_path)
    new=tmp_path/'new';new.mkdir()
    calls=[]
    def counted(command,**kwargs):
        calls.append(list(command));return launch(command,**kwargs)
    runner=ContinuationRunner(new,old,prefix,boundary,links,13,launch=counted)
    control.pipeline(new,sources,runner)
    runner.replay.finish()
    report=control.verify_records(new)
    assert report['reused_response_count']==1
    assert report['actual_runner_invocations']==len(calls)==7
    assert calls[0][0]=='claude'
    assert sum(command[0]=='codex' for command in calls)==1
    assert runner.live.limit==107
    assert control.read_json(new/'runner-journal.json')[0]['replayed_from']==links[0]


def test_cumulative_cap_stops_before_extra_launch(tmp_path,monkeypatch):
    monkeypatch.setattr(control.llm,'_default_runner',control.forbidden_runner)
    old,sources,prefix,boundary,links=make_prior(tmp_path)
    new=tmp_path/'new';new.mkdir()
    runner=ContinuationRunner(new,old,prefix,boundary,links,118,launch=launch)
    with pytest.raises(RecordingError,match='limit'):
        control.pipeline(new,sources,runner)
    assert len(runner.live.entries)==2
    assert runner.entries[-1]['execution_kind']=='blocked'


def test_changed_checker_request_stops_before_new_launch(tmp_path):
    old,sources,prefix,boundary,links=make_prior(tmp_path)
    new=tmp_path/'new';new.mkdir()
    boundary=dict(boundary,command=[*boundary['command'][:-1],'changed request'])
    runner=ContinuationRunner(new,old,prefix,boundary,links,13,launch=launch)
    with pytest.raises(RecordingError,match='boundary request changed'):
        control.pipeline(new,sources,runner)
    assert runner.replay.position==1
    assert runner.live.entries==[]


def test_failed_new_launch_is_counted_and_recorded(tmp_path):
    old,sources,prefix,boundary,links=make_prior(tmp_path)
    new=tmp_path/'new';new.mkdir()
    def failed(command,**kwargs):
        return SimpleNamespace(pid=123,returncode=1,communicate=lambda:('', 'synthetic provider failure'))
    runner=ContinuationRunner(new,old,prefix,boundary,links,13,launch=failed)
    with pytest.raises(RecordingError): control.pipeline(new,sources,runner)
    report=control.verify_records(new,allow_incomplete=True)
    assert report['actual_runner_invocations']==1
    assert report['reused_response_count']==1
    assert len(report['terminal_failures'])==1


def test_regenerated_input_mismatch_rejects_saved_response(tmp_path):
    old=tmp_path/'old';new=tmp_path/'new';old.mkdir();new.mkdir()
    (old/'snapshot.txt').write_text('original synthetic evidence')
    (new/'snapshot.txt').write_text('changed evidence at identical prompt path')
    record=old/'attempt.json'
    record.write_text(json.dumps({'input_file_hashes':{str(old/'snapshot.txt'):control.digest(old/'snapshot.txt')}}))
    links=[{'path':str(record),'sha256':control.digest(record)}]
    command=['codex','exec',str(new/'snapshot.txt')]
    runner=PrefixReplay([{'command':['codex','exec',str(old/'snapshot.txt')]}],old,new,links)
    with pytest.raises(RecordingError,match='regenerated'):
        runner(command,command[-1])
    assert runner.position==0


@pytest.mark.parametrize('tamper',['none','original_link','response','launch','cap'])
def test_continuation_audit_reconciles_actual_launches_and_historical_responses(tmp_path,tamper):
    prior=tmp_path/'prior';prior.mkdir()
    old,sources,prefix,boundary,links=make_prior(prior,'live')
    root=tmp_path/'continued';root.mkdir();new=root/'live';new.mkdir()
    runner=ContinuationRunner(new,old,prefix,boundary,links,2,launch=launch)
    control.pipeline(new,sources,runner)
    manifest={'prior_root':str(prior),'prior_actual_launches':2,'reused_responses':1,
              'new_launch_allowance':118,'source_records':links}
    control.atomic_json(root/'continuation.json',manifest)
    if tamper=='original_link':
        manifest['source_records'][0]['sha256']='altered'
        control.atomic_json(root/'continuation.json',manifest)
    elif tamper in ('response','launch'):
        combined=control.read_json(new/'runner-journal.json')
        combined[0 if tamper=='response' else 1]['stdout']='altered'
        control.atomic_json(new/'runner-journal.json',combined)
    elif tamper=='cap':
        manifest['new_launch_allowance']=120
        control.atomic_json(root/'continuation.json',manifest)
    if tamper!='none':
        with pytest.raises(ValueError): verify_continuation(root)
    else:
        report=verify_continuation(root)
        assert report['reused_responses']==1
        assert report['new_actual_launches']==7
        assert report['cumulative_actual_launches']==9
