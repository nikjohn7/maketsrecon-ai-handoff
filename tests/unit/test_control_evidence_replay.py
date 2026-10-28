from dataclasses import replace
import json
from types import SimpleNamespace

import pytest

from marketsrecon import sharedevidence as gate
from marketsrecon.recording import RecordingContext,RecordingError
from scripts import recorded_control as control
from scripts.replay_recorded_control import SharedEvidenceReplay,bind_evidence_ids,replay_path


def groups():
    return [gate.EvidenceGroup(i,'Synthetic','Synthetic source',f'Evidence {i}',
             tuple(gate.Member(i*100+j,f'Leaf {j}','O','Reason','stated','Asset','Category') for j in (1,2)),
             source_id='synthetic') for i in (1,2)]


@pytest.mark.parametrize('change',['reason','order','old_id','new_id','group_count'])
def test_binding_rejects_nonidentity_drift(change):
    current=groups();saved=[gate._group_input(g) for g in current]
    if change=='reason': saved[0]['candidates'][0]['reasoning']='Changed'
    if change=='order': saved.reverse()
    if change=='old_id': saved[1]['candidates'][0]['row_id']=saved[0]['candidates'][0]['row_id']
    if change=='new_id':
        current[1]=replace(current[1],members=(replace(current[1].members[0],row_id=101),current[1].members[1]))
    if change=='group_count': saved.pop()
    with pytest.raises(RecordingError): bind_evidence_ids(current,saved)


@pytest.mark.parametrize('batch_size',[1,20])
def test_replay_records_original_ids_and_applies_same_verdict_to_current_objects(tmp_path,monkeypatch,batch_size):
    monkeypatch.setattr(control.llm,'_default_runner',control.forbidden_runner)
    monkeypatch.setattr(gate,'BATCH_MAX_GROUPS',batch_size)
    old,new=tmp_path/'old',tmp_path/'new';old.mkdir();new.mkdir()
    def launch(command,**kwargs):
        inputs=json.loads(command[-1].split('## Machine-readable inputs\n',1)[1])
        payload={'groups':[{'group_id':g['group_id'],'keep':[g['candidates'][0]['row_id']],
                            'reason':'First leaf is supported'} for g in inputs['groups']]}
        return SimpleNamespace(pid=1,returncode=0,communicate=lambda:(json.dumps(payload),''))
    original=groups();live=control.BoundedRunner(old,launch=launch)
    before=gate.judge_groups(original,runner=live,context=RecordingContext('synthetic',old/'model-records','shared_evidence'))
    regenerated=[replace(g,members=tuple(replace(m,row_id=m.row_id+1000) for m in g.members)) for g in original]
    runner=control.ReplayRunner(live.entries,old,new)
    adapter=SharedEvidenceReplay(runner,new/'mapping.json')
    after=adapter(regenerated,runner=runner,context=RecordingContext('synthetic',new/'model-records','shared_evidence'))
    runner.finish()
    for a,b in zip(original,regenerated):
        left=gate.apply_verdict(a,before[a.group_id]);right=gate.apply_verdict(b,after[b.group_id])
        assert tuple(i+1000 for i in left.kept)==right.kept
        assert tuple(i+1000 for i in left.dropped)==right.dropped
        assert left.reason==right.reason
    old_index=control.read_json(old/'model-records/index.json')['attempts']
    new_index=control.read_json(new/'model-records/index.json')['attempts']
    for a,b in zip(old_index,new_index):
        first=control.read_json(old/'model-records'/a['file']);second=control.read_json(new/'model-records'/b['file'])
        for field in ('inputs','parsed_payload','raw_stdout','response_text','full_prompt'):
            assert first[field]==second[field]
    assert all(e['status']=='applied' for e in control.read_json(new/'mapping.json'))


@pytest.mark.parametrize('kind',['cross_group_member','unexpected_group'])
def test_replay_rejects_verdicts_without_group_membership(tmp_path,kind):
    current=groups();old=tmp_path/'old';new=tmp_path/'new';old.mkdir();new.mkdir()
    payload={'groups':[{'group_id':1,'keep':[201 if kind=='cross_group_member' else 101],'reason':'first'},
                       {'group_id':2,'keep':[201],'reason':'second'}]}
    if kind=='unexpected_group': payload['groups'].append({'group_id':3,'keep':[301],'reason':'unexpected'})
    live=control.BoundedRunner(old,launch=lambda *a,**k:SimpleNamespace(
        pid=1,returncode=0,communicate=lambda:(json.dumps(payload),'')))
    gate.judge_groups(current,runner=live,context=RecordingContext('synthetic',old/'model-records','shared_evidence'))
    runner=control.ReplayRunner(live.entries,old,new)
    adapter=SharedEvidenceReplay(runner,new/'mapping.json')
    with pytest.raises(RecordingError):
        adapter(current,runner=runner,context=RecordingContext('synthetic',new/'model-records','shared_evidence'))


def test_replay_destination_cannot_replace_live_or_escape_root(tmp_path):
    for name in ('live','../replay','replay/other'):
        with pytest.raises(RecordingError): replay_path(tmp_path,name)
    assert replay_path(tmp_path,'replay-02')==tmp_path/'replay-02'
