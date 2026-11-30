"""Strict control replay with a verified mapping for process-local evidence IDs.

Only the shared-evidence judgment boundary needs this mapping. Requests and
recorded parser results retain their original IDs; deterministic application
receives the corresponding current objects' IDs. No judgment is reconstructed.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from marketsrecon import llm, run, sharedevidence
from marketsrecon.recording import RecordingError, VisualPdfRequest, atomic_json, content_hash
from scripts.recorded_control import (ReplayRunner, check_destination, digest, forbidden_runner,
                                     pipeline, read_json, verify_inputs, verify_records)


def replay_path(root,name):
    if re.fullmatch(r'replay(?:-[0-9]+)?',name) is None:
        raise RecordingError('replay destination must be a fresh replay[-number] directory')
    return root/name


def replay_legacy_checker(
    source,
    candidates,
    *,
    conventions,
    engine,
    model,
    effort,
    runner,
    context,
    source_work_dir,
    native_source_path,
    visual_unverified,
    checker_context,
    attempt_ref_sink,
    **_source_passages,
):
    """Recreate the control's pre-source-passage request against saved responses."""
    if type(runner) is not ReplayRunner or checker_context:
        raise RecordingError("legacy checker requires the recorded, context-off replay")
    native_pdf = run._native_pdf_path(native_source_path)
    visual = None
    if native_pdf is not None and visual_unverified:
        scopes = [candidate.cited_pages for index, candidate in enumerate(candidates)
                  if index in visual_unverified]
        if scopes:
            pages = tuple(dict.fromkeys(page for scope in scopes for page in scope))
            visual = VisualPdfRequest(native_pdf, pages, all(scopes))
    inputs = {
        "source_id": source.source_id,
        "firm": source.firm,
        "source_title": source.source,
        "native_source_path": str(native_source_path) if native_source_path else "",
        "candidates": [
            {
                "index": index,
                "sub_asset_raw": candidate.sub_asset_raw,
                "sub_asset_class": candidate.sub_asset_class,
                "view": candidate.view,
                "call_language": candidate.call_language,
                "evidence_kind": candidate.evidence_kind,
                "evidence_quote": candidate.evidence_quote,
                "locator": candidate.locator,
                "reasoning": candidate.reasoning,
                "basis": candidate.basis,
                "text_unverifiable_visual": index in (visual_unverified or ()),
            }
            for index, candidate in enumerate(candidates)
        ],
    }
    memory = (source_work_dir / "memory.md").read_text(encoding="utf-8")
    return run._run_checker(
        source.source_id, inputs, template_vars={"conventions": conventions, "memory": memory},
        engine=engine, model=model, effort=effort, runner=runner, context=context,
        source_work_dir=source_work_dir, input_files=(Path(native_source_path),) if native_source_path else (),
        visual=visual, attempt_ref_sink=attempt_ref_sink,
    )


def bind_evidence_ids(groups,saved):
    current=[sharedevidence._group_input(g) for g in groups]
    if len(current)!=len(saved): raise RecordingError('shared-evidence group count changed')
    reverse={};member_maps={};mapped=[]
    current_ids=set();recorded_ids=set();group_ids=set()
    for group,actual,expected in zip(groups,current,saved):
        def without_ids(value):
            return dict(value,candidates=[{k:v for k,v in m.items() if k!='row_id'} for m in value['candidates']])
        if without_ids(actual)!=without_ids(expected) or group.group_id in group_ids:
            raise RecordingError('shared-evidence semantic request changed')
        group_ids.add(group.group_id)
        members=[];mapping={}
        for member,recorded in zip(group.members,expected['candidates']):
            old,new=recorded['row_id'],member.row_id
            if (type(old) is not int or type(new) is not int
                    or old in recorded_ids or new in current_ids):
                raise RecordingError('shared-evidence IDs are not bijective')
            current_ids.add(new);recorded_ids.add(old)
            mapping[old]=new;reverse[old]=new
            members.append(replace(member,row_id=old))
        member_maps[group.group_id]=mapping
        mapped.append(replace(group,members=tuple(members)))
    return mapped,member_maps,reverse


class SharedEvidenceReplay:
    def __init__(self,runner,audit_path,judge=sharedevidence.judge_groups):
        self.runner,self.audit_path,self.judge=runner,audit_path,judge
        self.audit=[]

    def __call__(self,groups,**kwargs):
        if kwargs.get('runner') is not self.runner:
            raise RecordingError('unexpected shared-evidence replay runner')
        verdicts={}
        for start in range(0,len(groups),sharedevidence.BATCH_MAX_GROUPS):
            batch=groups[start:start+sharedevidence.BATCH_MAX_GROUPS]
            if self.runner.position>=len(self.runner.entries):
                raise RecordingError('missing recorded shared-evidence request')
            recorded=self.runner.entries[self.runner.position]
            prompt=recorded['command'][-1]
            saved=json.loads(prompt.split('## Machine-readable inputs\n',1)[1])
            if set(saved)!={'groups'}:
                raise RecordingError('unexpected shared-evidence input shape')
            mapped,members,reverse=bind_evidence_ids(batch,saved['groups'])
            evidence={'invocation':self.runner.position+1,'recorded_prompt_hash':content_hash(prompt),
                      'recorded_to_current_ids':reverse,'group_members':members,'status':'bound'}
            self.audit.append(evidence);atomic_json(self.audit_path,self.audit)
            position=self.runner.position
            result=self.judge(mapped,**kwargs)
            if self.runner.position<=position:
                raise RecordingError('shared-evidence replay consumed no recorded response')
            last=self.runner.entries[self.runner.position-1]
            raw=llm._provider_output(last['command'][0],last['stdout'])[0]
            # The ordinary judge filters unknown groups. Inspect the actual last
            # parsed response as well, including a successful repair response.
            try:
                parsed=sharedevidence.parse_select_evidence(raw)
            except (ValueError,TypeError) as exc:
                raise RecordingError('shared-evidence replay has no valid final verdict') from exc
            if parsed!=result:
                raise RecordingError('recorded shared-evidence verdict was filtered')
            if set(result)!=set(members):
                raise RecordingError('unexpected replay verdict group IDs')
            for group_id,verdict in result.items():
                if any(row_id not in members[group_id] for row_id in verdict.keep):
                    raise RecordingError('replay verdict ID outside recorded group')
                verdicts[group_id]=replace(verdict,keep=tuple(members[group_id][i] for i in verdict.keep))
            evidence['status']='applied';atomic_json(self.audit_path,self.audit)
        return verdicts


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--poc-root',required=True,type=Path)
    p.add_argument('--replay-name',default='replay-02')
    args=p.parse_args()
    root,poc=args.root.resolve(strict=True),args.poc_root.resolve(strict=True)
    check_destination(root,poc);verify_inputs(root);verify_records(root/'live')
    index = read_json(root / "live/model-records/index.json")
    from marketsrecon.summarize import DIGEST_PROMPT, FIRM_PAGE_PROMPT
    prompts = {"digest": DIGEST_PROMPT, "firm_page": FIRM_PAGE_PROMPT, "checker": run.CHECK_PROMPT}
    for entry in index["attempts"]:
        if entry["stage"] in prompts:
            record = read_json(root / "live/model-records" / entry["file"])
            if digest(prompts[entry["stage"]]) != record["prompt_file_hash"]:
                raise RecordingError(
                    "historical prompts differ; use the recorded revision for full replay "
                    "or check_authoritative_replay.py for the corrected-control upstream gate"
                )
    target=replay_path(root,args.replay_name);target.mkdir(exist_ok=False)
    runner=ReplayRunner(read_json(root/'live/runner-journal.json'),root/'live',target)
    adapter=SharedEvidenceReplay(runner,target/'shared-evidence-id-map.json')
    with patch.object(llm,'_default_runner',forbidden_runner),patch.object(sharedevidence,'judge_groups',adapter):
        if "{{memory}}" in run.CHECK_PROMPT.read_text(encoding="utf-8"):
            with patch.object(run, "_check_candidates", replay_legacy_checker):
                pipeline(target,root/'sources.csv',runner)
        else:
            pipeline(target,root/'sources.csv',runner)
    runner.finish()
    print(f'PASS: {runner.position} saved responses consumed; {len(adapter.audit)} shared-evidence ID mappings; zero model calls')


if __name__=='__main__': main()
