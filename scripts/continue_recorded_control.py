"""Approved Task 04 response-prefix replay followed by bounded live execution.

Original artifacts are read in place. The combined logical journal labels
historical responses explicitly; actual new launches have a separate journal.
This is a single-use control tool, not production checkpoint/resume machinery.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from marketsrecon import llm, provenance
from marketsrecon.ingest import slugify
from marketsrecon.recording import RecordingError, atomic_json
from scripts.recorded_control import (LIMIT, BoundedRunner, ReplayRunner,
    TITLES, check_destination, digest, forbidden_runner, pipeline, read_json, verify_inputs, verify_records)
from scripts.check_recorded_control import verify_record_integrity


def load_prefix(prior):
    verify_inputs(prior)
    verify_records(prior/'live',allow_incomplete=True)
    verify_record_integrity(prior/'live')
    directory=prior/'live/model-records'
    index=read_json(directory/'index.json')['attempts']
    journal=read_json(prior/'live/runner-journal.json')
    records=[read_json(directory/e['file']) for e in index]
    if len(records)!=13 or any(r['stage']!='analyze' or r['status']!='success' or r['attempt']!=1 for r in records[:-1]):
        raise RecordingError('expected successful extraction prefix only')
    if records[-1]['stage']!='checker' or records[-1]['status']!='runner_error':
        raise RecordingError('expected original failed checker boundary')
    if {r['source_id'] for r in records}!={slugify(f'Neuberger Berman {TITLES[0]}')}:
        raise RecordingError('prefix spans unexpected source identities')
    current=provenance.collect()['implementation']
    for record in records:
        if record['implementation_hash'] != current:
            raise RecordingError('implementation changed since recorded prefix')
        for name,expected in record['input_file_hashes'].items():
            if digest(name)!=expected:
                raise RecordingError('recorded prefix input changed')
    if not all(e.get('pid') is not None for e in journal):
        raise RecordingError('original actual launch accounting unavailable')
    links=[{'path':str(directory/e['file']),'sha256':digest(directory/e['file'])} for e in index[:-1]]
    boundary=dict(journal[-1],recorded_from={'path':str(directory/index[-1]['file']),
                                           'sha256':digest(directory/index[-1]['file'])})
    return journal[:-1],boundary,links,len(journal)


def verify_relocated_inputs(link,old_root,new_root):
    if digest(link['path'])!=link['sha256']:
        raise RecordingError('original response record changed')
    record=read_json(link['path'])
    for name,expected in record['input_file_hashes'].items():
        original=Path(name)
        relocated=new_root/original.relative_to(old_root) if original.is_relative_to(old_root) else original
        if digest(relocated)!=expected:
            raise RecordingError('regenerated model input differs from recorded source')


class PrefixReplay(ReplayRunner):
    def __init__(self,journal,old_root,new_root,links):
        super().__init__(journal,old_root,new_root)
        self.links=links

    def __call__(self,command,prompt):
        if self.position>=len(self.links):
            raise RecordingError('unexpected prefix response request')
        verify_relocated_inputs(self.links[self.position],self.old_root,self.new_root)
        return super().__call__(command,prompt)


class ContinuationRunner:
    def __init__(self,root,prior_root,prefix,boundary,links,prior_launches,*,launch=subprocess.Popen):
        self.root,self.boundary,self.links=root,boundary,links
        self.replay=PrefixReplay(prefix,prior_root,root,links)
        self.prior_root=prior_root
        self.live=BoundedRunner(root,launch=launch,limit=LIMIT-prior_launches,
                                journal_name='new-runner-journal.json')
        self.journal=root/'runner-journal.json'
        if self.journal.exists():
            raise RecordingError('continuation already started')
        self.entries=[]
        atomic_json(self.journal,self.entries)
        self.boundary_checked=False

    def __call__(self,command,prompt):
        if self.replay.position < len(self.replay.entries):
            position=self.replay.position
            result=self.replay(command,prompt)
            self.entries.append({'sequence':len(self.entries)+1,'execution_kind':'replayed',
                'replayed_from':self.links[position],'command':list(command),'status':'finished',
                'stdout':result.stdout,'stderr':result.stderr,'returncode':result.returncode,
                'usage_accounting':'historical response; no new provider invocation'})
            atomic_json(self.journal,self.entries)
            return result
        if not self.boundary_checked:
            verify_relocated_inputs(self.boundary['recorded_from'],self.prior_root,self.root)
            recorded=self.boundary['command']
            if (prompt.replace(str(self.root),str(self.prior_root))!=recorded[-1]
                    or command[:-1]!=recorded[:len(command)-1]):
                raise RecordingError('failed-checker boundary request changed')
            self.boundary_checked=True
        count=len(self.live.entries)
        try:
            return self.live(command,prompt)
        finally:
            if len(self.live.entries)>count:
                entry=dict(self.live.entries[-1])
                entry['new_launch_sequence']=entry['sequence']
                entry['sequence']=len(self.entries)+1
            else:
                entry={'sequence':len(self.entries)+1,'execution_kind':'blocked','command':list(command),
                    'stdout':'','stderr':'','returncode':None,'status':'blocked'}
            self.entries.append(entry)
            atomic_json(self.journal,self.entries)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--prior-root',required=True,type=Path)
    p.add_argument('--poc-root',required=True,type=Path)
    p.add_argument('--validate-only',action='store_true')
    args=p.parse_args()
    root,prior,poc=[x.resolve(strict=True) for x in (args.root,args.prior_root,args.poc_root)]
    check_destination(root,poc);check_destination(prior,poc)
    if root==prior: raise RecordingError('continuation must preserve original root')
    verify_inputs(root)
    prefix,boundary,links,prior_launches=load_prefix(prior)
    if digest(root/'sources.csv')!=digest(prior/'sources.csv'):
        raise RecordingError('continuation source list differs')
    if args.validate_only:
        # Regenerate deterministic inputs and replay extraction; stop exactly at
        # the failed checker boundary, before any real subprocess can launch.
        class BoundaryReached(BaseException): pass
        target=Path(tempfile.mkdtemp(prefix='validation-',dir=root))
        replay=PrefixReplay(prefix,prior/'live',target,links)
        def runner(command,prompt):
            if replay.position<len(prefix): return replay(command,prompt)
            verify_relocated_inputs(boundary['recorded_from'],prior/'live',target)
            if (prompt.replace(str(target),str(prior/'live'))!=boundary['command'][-1]
                    or command[:-1]!=boundary['command'][:len(command)-1]):
                raise RecordingError('checker boundary differs')
            raise BoundaryReached()
        try:
            with patch.object(llm,'_default_runner',forbidden_runner):
                pipeline(target,root/'sources.csv',runner)
        except BoundaryReached:
            atomic_json(root/'prefix-validation.json',{'replayed':len(prefix),'boundary':'checker',
                'source_records':links,'validation_directory':str(target),'prior_actual_launches':prior_launches,
                'new_launch_allowance':LIMIT-prior_launches})
            print(f'PASS: {len(prefix)} exact requests replayed; checker boundary matches; zero new model launches')
            return
        raise RecordingError('expected checker boundary was not reached')
    preflight=read_json(root/'billing-preflight.json')
    validation=read_json(root/'prefix-validation.json')
    if preflight.get('subscription_only_verified') is not True or validation['source_records']!=links:
        raise RecordingError('verified billing and prefix validation required')
    live=root/'live';live.mkdir(exist_ok=False)
    runner=ContinuationRunner(live,prior/'live',prefix,boundary,links,prior_launches)
    atomic_json(root/'continuation.json',{'prior_root':str(prior),'prior_actual_launches':prior_launches,
        'reused_responses':len(prefix),'new_launch_allowance':LIMIT-prior_launches,'source_records':links})
    with patch.object(llm,'_default_runner',forbidden_runner):
        pipeline(live,root/'sources.csv',runner)
    runner.replay.finish()
    verify_records(live)


if __name__=='__main__': main()
