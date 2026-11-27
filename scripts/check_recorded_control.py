"""Compare a recorded control's deterministic replay and critical cases.

Private source-derived findings are written only beside the private control.
Historical qv3 artifacts and the rendered-grid control are read in place.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from marketsrecon.commentary import PDF_READ_MARKER, commentary_from_row
from marketsrecon.ingest import slugify
from marketsrecon.pagecheck import cited_pages
from marketsrecon.recording import atomic_json
from marketsrecon.recording import content_hash
from scripts.recorded_control import LIMIT, REPO, TITLES, check_destination, digest, read_json, verify_records


def normalized(value, root):
    if isinstance(value, str):
        return value.replace(str(root), "<CONTROL>").replace("\r\n", "\n")
    if isinstance(value, list):
        return [normalized(v, root) for v in value]
    if isinstance(value, dict):
        return {k: normalized(v, root) for k, v in value.items()}
    return value


def csv_rows(path):
    import csv
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def comparison_files(root, directories=("control", "reconciled", "deliverables", "digests", "firm-pages")):
    result = {}
    for directory in directories:
        folder = root / directory
        if not folder.is_dir():
            raise ValueError(f"missing completed output directory: {directory}")
        for path in folder.iterdir():
            relative = str(path.relative_to(root))
            if path.suffix == ".csv":
                # Preserve exact column names, ordered rows, quotes and escapes.
                result[relative] = normalized(path.read_text(encoding="utf-8-sig"), root)
            elif path.suffix == ".xlsx":
                from openpyxl import load_workbook
                workbook = load_workbook(path, data_only=False)
                sheets = {}
                for sheet in workbook:
                    cells = []
                    for row in sheet:
                        if any(cell.data_type == "f" for cell in row):
                            raise ValueError(f"formula in generated workbook: {relative}")
                        cells.append([(cell.data_type, normalized(cell.value, root)) for cell in row])
                    sheets[sheet.title] = cells
                workbook.close()
                result[relative] = sheets
            elif path.suffix == ".json":
                if path.name in {"results.json", "source_records.json"}:
                    from marketsrecon import results as rc
                    from marketsrecon.source_records import parse_source_records
                    raw = path.read_text(encoding="utf-8")
                    data = rc.load_results(raw) if path.name == "results.json" else parse_source_records(raw)
                    # IDs, evidence and judgments compare; attempt UUIDs and
                    # processing/run references follow the approved contract.
                    result[relative] = normalized(rc._strip_run_scoped(rc.to_plain(data)), root)
                else:
                    result[relative] = normalized(read_json(path), root)
            elif directory == "firm-pages" and path.suffix == ".md":
                result[relative] = normalized(path.read_text(), root)
            elif path.suffix == ".docx":
                # Compare document body/links, not ZIP timestamps or package metadata.
                with ZipFile(path) as archive:
                    result[relative] = {name: normalized(archive.read(name).decode(), root)
                        for name in ("word/document.xml", "word/_rels/document.xml.rels")}
    return result


def compare_replay(live, replay):
    old, new = comparison_files(live), comparison_files(replay)
    differences = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    if differences:
        raise ValueError(f"replay output mismatch: {differences}")
    old_index = read_json(live / "model-records/index.json")
    new_index = read_json(replay / "model-records/index.json")
    if len(old_index['attempts']) != len(new_index['attempts']):
        raise ValueError("replay attempt count mismatch")
    # UUIDs, times and root-dependent file hashes are intentionally excluded;
    # every stage, input, attribution, outcome and parsed payload must agree.
    fields = ("stage", "source_id", "chunk_id", "attempt", "engine", "model", "effort",
              "configuration", "inputs", "upstream_lineage", "template_variables",
              "status", "parsed_payload", "response_text", "parse_error", "parser",
              "prompt_file_hash", "implementation_hash", "configuration_hash",
              "code_commit", "configuration_version", "schema_version")
    for old_entry, new_entry in zip(old_index['attempts'], new_index['attempts']):
        a, b = [read_json(root / 'model-records' / e['file']) for root, e in ((live, old_entry), (replay, new_entry))]
        if any(normalized(a[f], live) != normalized(b[f], replay) for f in fields):
            raise ValueError("replay semantic attempt mismatch")
        inputs = []
        for record, root in ((a, live), (b, replay)):
            hashed = {}
            for name, expected in record['input_file_hashes'].items():
                path = Path(name)
                if digest(path) != expected:
                    raise ValueError('recorded input file hash mismatch')
                content = path.read_bytes()
                # Original documents compare byte-for-byte. Generated CSV/text
                # can contain the explicitly relocated control root.
                if path.name == "results.json":
                    from marketsrecon import results as rc
                    content = rc.content_sha256(rc.load_results(content.decode("utf-8")))
                elif path.suffix in {'.csv','.txt','.md','.json'} and path.is_relative_to(root):
                    content = normalized(content.decode('utf-8'), root).encode('utf-8')
                hashed[normalized(name,root)] = content
            inputs.append(hashed)
        if inputs[0] != inputs[1]:
            raise ValueError('replay input provenance mismatch')
    return {"files_compared": len(old), "attempts_compared": len(old_index['attempts'])}


def verify_record_integrity(live):
    index=read_json(live/'model-records/index.json')
    for entry in index['attempts']:
        record=read_json(live/'model-records'/entry['file'])
        for field in ('call_id','attempt','stage','run_id','invocation_id','source_id','chunk_id','status','started_at','upstream_lineage'):
            if entry[field] != record[field]:
                raise ValueError('index attribution mismatch')
        for field in ('inputs','configuration','template_variables'):
            if content_hash(record[field]) != record[field+'_hash']:
                raise ValueError(f'{field} hash mismatch')
        if digest(record['prompt_file']) != record['prompt_file_hash']:
            raise ValueError('prompt template changed')
        if record['full_prompt'] != record['command'][-1]:
            raise ValueError('recorded full prompt differs from dispatch')
        if record['attempt'] > 3 or record['configuration']['max_repair_attempts'] > 2:
            raise ValueError('repair allowance exceeded')


def verify_continuation(root):
    """Reconcile historical response reuse separately from new provider launches."""
    manifest=read_json(root/'continuation.json')
    prior=Path(manifest['prior_root'])/'live'
    verify_records(prior,allow_incomplete=True)
    verify_record_integrity(prior)
    old=read_json(prior/'runner-journal.json')
    old_index=read_json(prior/'model-records/index.json')['attempts']
    combined=read_json(root/'live/runner-journal.json')
    fresh=read_json(root/'live/new-runner-journal.json')
    index=read_json(root/'live/model-records/index.json')['attempts']
    links=manifest['source_records']
    prior_count=sum(e.get('pid') is not None for e in old)
    if (prior_count!=manifest['prior_actual_launches'] or len(old)!=len(old_index)
            or manifest['new_launch_allowance']!=LIMIT-prior_count
            or manifest['reused_responses']!=len(links) or len(links)!=len(old)-1):
        raise ValueError('continuation prior accounting mismatch')
    if len(combined)!=len(index) or [e['sequence'] for e in combined]!=list(range(1,len(combined)+1)):
        raise ValueError('continuation logical sequence mismatch')
    for position,link in enumerate(links):
        original=prior/'model-records'/old_index[position]['file']
        if link!={'path':str(original),'sha256':digest(original)}:
            raise ValueError('continuation original response link mismatch')
        entry=combined[position]
        record=read_json(original)
        if (entry.get('execution_kind')!='replayed' or entry.get('replayed_from')!=link
                or entry.get('pid') is not None or record['status']!='success'
                or entry.get('usage_accounting')!='historical response; no new provider invocation'):
            raise ValueError('continuation replay attribution mismatch')
        if any(entry.get(f)!=old[position].get(f) for f in ('stdout','stderr','returncode','status')):
            raise ValueError('continuation reused response mismatch')
        if normalized(entry['command'][-1],root/'live')!=normalized(old[position]['command'][-1],prior):
            raise ValueError('continuation reused prompt mismatch')
    dispatched=[e for e in combined[len(links):] if e.get('execution_kind')=='live']
    if len(dispatched)!=len(fresh):
        raise ValueError('continuation new launch count mismatch')
    for position,(logical,actual) in enumerate(zip(dispatched,fresh),1):
        expected=dict(actual,new_launch_sequence=actual['sequence'],sequence=logical['sequence'])
        if logical!=expected or actual['sequence']!=position:
            raise ValueError('continuation new launch journal mismatch')
    if any(e.get('execution_kind') not in ('live','blocked') for e in combined[len(links):]):
        raise ValueError('unexpected continuation response reuse')
    actual_new=sum(e.get('pid') is not None for e in fresh)
    if prior_count+actual_new>LIMIT or len(fresh)>manifest['new_launch_allowance']:
        raise ValueError('continuation cumulative invocation cap exceeded')
    records=[read_json(root/'live/model-records'/e['file']) for e in index]
    return {'historical_actual_launches':prior_count,'reused_responses':len(links),
            'new_actual_launches':actual_new,'cumulative_actual_launches':prior_count+actual_new,
            'historical_usage_records':sum(r['usage'] is not None for r in records[:len(links)]),
            'new_usage_records':sum(r['usage'] is not None for r,e in zip(records,combined)
                                    if e.get('execution_kind')=='live'),
            'unknown_new_usage_records':sum(r['usage'] is None for r,e in zip(records,combined)
                                           if e.get('execution_kind')=='live'),
            'actual_expenditure':None}


def source_segments(row, title):
    titles = [t.strip() for t in row['Source'].split('|') if t.strip()]
    if title not in titles:
        return []
    return [s for s in commentary_from_row(row).segments if s.evidence.strip()
            and (s.title == title or (not s.title and titles == [title]))]


def grid_passes(row, title, expected, additional_pages=()):
    if row['View'] != expected['view']:
        return False
    for segment in source_segments(row,title):
        if PDF_READ_MARKER not in segment.locator:
            continue
        if any(page in cited_pages(segment.locator) for page in (expected['page'],*additional_pages)):
            return True
    return False


def grid_page_overrides(root, grid_path, source_pdf, grid, path=None):
    """Accept only privately documented, independently reviewed duplicate grids."""
    path=path or root/'reviewed-grid-pages.json'
    if not path.exists(): return {}
    review=read_json(path)
    if (review['source_title']!=TITLES[1] or review['source_pdf_sha256']!=digest(source_pdf)
            or review['grid_control_sha256']!=digest(grid_path)
            or set(review['reviewed_by'])!={'lead','independent'}):
        raise ValueError('grid page review source/hash binding mismatch')
    result={}
    for leaf,entry in review['equivalents'].items():
        expected=grid.get(leaf)
        if (expected is None or entry['view']!=expected['view']
                or entry['detailed_page']!=expected['page'] or expected['page'] not in (5,6)
                or entry['additional_pages']!=[4] or not entry['reason'].strip()):
            raise ValueError('grid page review differs from source-reviewed endpoint')
        result[leaf]=entry['additional_pages']
    return result


# Task 06: the fresh extractor may name the inferred long-rate claim with either
# locked leaf; both passages are on original PDF physical page 5 (task 05).
TIKEHAU_COMPANIONS = ('Duration - Long', 'Long-Dated Bonds')
TIKEHAU_PAGE = 5
REVIEW_FLAGS = ('review', 'strong_review')


def reviewed_findings(root):
    """The prior control's source-review findings and final rows, bound to its
    recorded outcome; None for a control without a recorded correction."""
    if not (root / 'correction.json').exists():
        return None
    prior = Path(read_json(root / 'correction.json')['prior_root'])
    path = prior / 'source-review-findings.json'
    if digest(path) != read_json(prior / 'control-outcome.json')['source_review_sha256']:
        raise ValueError('prior source-review findings differ from the recorded outcome')
    data = read_json(path)
    findings = {f['id']: f for f in data['findings']}
    # The same original PDF and grid control: reuse the prior root's reviewed
    # duplicate-page map only when it is the one these findings recorded.
    grid_map = prior / 'reviewed-grid-pages.json'
    if digest(grid_map) != data['grid_page_review_sha256']:
        raise ValueError('prior reviewed grid-page map differs from the recorded findings')
    return findings, csv_rows(prior / 'live/reconciled/output.csv'), grid_map


def global_ig_qualified(rows, finding):
    identity = ('Firm', 'Source', 'Sub-Asset Class', 'View')
    matches = [r for r in rows if all(r[k] == finding['row'][k] for k in identity)]
    verdict = finding['checker_verdict']
    unclear = [f for f in ('supports_view', 'forward_looking', 'asset_match') if verdict.get(f) == 'unclear']
    return (len(matches) == 1 and matches[0]['review_flag'] in REVIEW_FLAGS and bool(unclear)
            and verdict['note'] in matches[0]['Reviewer Notes']
            and all(f'{f}=unclear' in matches[0]['Reviewer Notes'] for f in unclear))


def ai_scopes_preserved(rows, prior_rows, finding):
    """The reviewed AI difference: the qualified Equity AI call keeps its view,
    evidence and review flag, and no evidence either AI-related leaf held in the
    prior final output is lost. No AI merge is required or forced."""
    firm = finding['row']['Firm']
    ai = [r for r in rows if r['Firm'] == firm and r['Sub-Asset Class'] == finding['row']['Sub-Asset Class']]
    qualification = finding['row']['Reviewer Notes'].strip()
    if (len(ai) != 1 or ai[0]['View'] != finding['row']['View'] or ai[0]['review_flag'] not in REVIEW_FLAGS
            or not qualification or qualification not in ai[0]['Reviewer Notes']
            or finding['row']['Verbatim Evidence'] not in {s.evidence for s in source_segments(ai[0], finding['row']['Source'])}):
        return False
    # The finding records the other scope's passage as retained in US Large Cap.
    for leaf in (finding['row']['Sub-Asset Class'], 'US Large Cap'):
        before = {s.evidence for r in prior_rows if r['Firm'] == firm and r['Sub-Asset Class'] == leaf
                  for s in commentary_from_row(r).segments}
        after = {s.evidence for r in rows if r['Firm'] == firm and r['Sub-Asset Class'] == leaf
                 for s in commentary_from_row(r).segments}
        if not before or not before <= after:
            return False
    return True


def critical_cases(root, poc):
    live = root / "live"
    reviewed = reviewed_findings(root)
    reference = poc / "client-runs/runs-23102026-16rows"
    grid_path = reference / "quality-v2-validation/neuberger-rendered-grid-control.json"
    grid = read_json(grid_path)["checked_cells"]
    if len(grid) != 42:
        raise ValueError("unexpected grid-control size")
    from marketsrecon.ingest import load_sources
    source_pdf=next(s.pdf_path for s in load_sources(root/'sources.csv') if s.source==TITLES[1])
    grid_map=None if reviewed is None or (root/'reviewed-grid-pages.json').exists() else reviewed[2]
    additional_pages=grid_page_overrides(root,grid_path,source_pdf,grid,grid_map)
    rows = csv_rows(live / "reconciled/output.csv")
    failures = []
    grid_results = []
    for leaf, expected in grid.items():
        matches = [r for r in rows if r["Firm"] == "Neuberger Berman" and r["Sub-Asset Class"] == leaf and TITLES[1] in r["Source"]]
        okay = len(matches) == 1 and grid_passes(matches[0],TITLES[1],expected,additional_pages.get(leaf,()))
        grid_results.append({"leaf":leaf,"expected_view":expected['view'],"pass":okay})
        if not okay: failures.append(f"grid endpoint: {leaf}")
    audit = csv_rows(live / "reconciled/reconcile-audit.csv")
    historical = csv_rows(reference / "oct26md-qv3-combined/reconcile-audit.csv")
    merge_keys = {r['Sub-Asset Class'] for r in historical if r['Firm'] == 'Neuberger Berman' and r['action'] == 'merged'}
    if len(merge_keys) != 12:
        raise ValueError("unexpected historical merge case count")
    merge_results = []
    for leaf in sorted(merge_keys):
        final = [r for r in rows if r['Firm'] == 'Neuberger Berman' and r['Sub-Asset Class'] == leaf]
        fresh = [r for r in audit if r['Firm'] == 'Neuberger Berman' and r['Sub-Asset Class'] == leaf]
        okay = len(final) == 1 and all(source_segments(final[0],t) for t in TITLES[:2]) and any(r['action']=='merged' for r in fresh)
        result = {'leaf':leaf,'pass':okay}
        if not okay and reviewed and leaf == reviewed[0]['neuberger-ai-scope-difference']['row']['Sub-Asset Class']:
            # Reported, source-reviewed difference (tasks 04/05): distinct scopes.
            result['reviewed_difference'] = ai_scopes_preserved(rows, reviewed[1], reviewed[0]['neuberger-ai-scope-difference'])
            okay = result['reviewed_difference']
        merge_results.append(result)
        if not okay: failures.append(f"historical merge needs review: {leaf}")
    global_ig = None
    if reviewed:
        global_ig = global_ig_qualified(rows, reviewed[0]['global-ig-review-loss'])
        if not global_ig: failures.append('Global IG retained checker qualification')
    tikehau_leaves = ('Duration', *TIKEHAU_COMPANIONS)
    tikehau = [r for r in rows if r['Firm']=='Tikehau Capital' and r['Sub-Asset Class'] in tikehau_leaves]
    near = csv_rows(live / 'reconciled/reconcile-nearleaf-audit.csv')
    tikehau_ok = len(tikehau)==1 and tikehau[0]['Sub-Asset Class']=='Duration' and tikehau[0]['View']=='U'
    tikehau_ok = tikehau_ok and any(r.get('Firm')=='Tikehau Capital'
        and r.get('original_leaf') in TIKEHAU_COMPANIONS and r.get('canonical_leaf')=='Duration'
        and r.get('mapping_action')=='merged' and r.get('relationship_verdict')=='same_claim'
        and r.get('review_required')=='true' for r in near)
    if tikehau_ok:
        before = csv_rows(live / 'control/output.csv')
        by_leaf = {leaf:[s for r in before if r['Firm']=='Tikehau Capital'
                    and r['Sub-Asset Class']==leaf for s in source_segments(r,TITLES[2])]
                   for leaf in tikehau_leaves}
        present = [segments for leaf, segments in by_leaf.items() if segments]
        before_segments = [s for segments in present for s in segments]
        final_segments = source_segments(tikehau[0],TITLES[2])
        # Both claims, every passage on the source-reviewed page, before and after.
        tikehau_ok = (len(present) == 2 and bool(by_leaf['Duration'])
                      and all(cited_pages(s.locator) == (TIKEHAU_PAGE,) for s in before_segments + final_segments)
                      and {s.evidence for s in before_segments} <= {s.evidence for s in final_segments}
                      and tikehau[0].get('review_flag') in REVIEW_FLAGS)
    if not tikehau_ok: failures.append('Tikehau duration near-leaf case needs review')
    state = [r for r in rows if TITLES[3] in r['Source']]
    state_ok = bool(state) and all(r['Date']=='06/10/2026' for r in state)
    if state_ok:
        metadata = read_json(live / 'work/control' / slugify(f"{state[0]['Firm']} {TITLES[3]}") / 'ingest_meta.json')
        state_ok = (metadata.get('date')=='06/10/2026' and metadata.get('date_from')=='md_text'
                    and metadata.get('source_type')=='md'
                    and metadata.get('source_id')==slugify(f"{state[0]['Firm']} {TITLES[3]}"))
    if not state_ok: failures.append('State Street source date')
    return {'grid_control_sha256':digest(grid_path),
            'reviewed_grid_pages_sha256':digest(grid_map or root/'reviewed-grid-pages.json') if additional_pages else None,
            'additional_grid_pages':additional_pages,'grid':grid_results,'same_view_merges':merge_results,
            'global_ig_qualification':global_ig,
            'tikehau_duration':tikehau_ok,'state_street_date':state_ok,'findings':failures,
            'note':'Automated checks identify cases for source/evidence review; historical counts are not ground truth.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--poc-root',required=True,type=Path)
    p.add_argument('--replay-name',default='replay')
    p.add_argument('--accounting-only',action='store_true',
                   help='audit an incomplete continuation without claiming baseline acceptance')
    args=p.parse_args()
    root,poc=args.root.resolve(strict=True),args.poc_root.resolve(strict=True)
    check_destination(root,poc)
    if args.accounting_only:
        report={'records':verify_records(root/'live',allow_incomplete=True),
                'continuation':verify_continuation(root),'baseline_acceptance':'not assessed'}
        verify_record_integrity(root/'live')
        atomic_json(root/'continuation-accounting.json',report)
        print(json.dumps(report,indent=2))
        return 0
    verify_records(root/'live')
    verify_record_integrity(root/'live')
    from scripts.replay_recorded_control import replay_path
    replay=replay_path(root,args.replay_name)
    report={'replay':compare_replay(root/'live',replay),'replay_directory':str(replay),
            'critical':critical_cases(root,poc)}
    if (root/'continuation.json').exists():
        report['continuation']=verify_continuation(root)
    if (root/'correction.json').exists():
        from scripts.correct_recorded_control import verify_correction
        report['correction']=verify_correction(root)
    sys.path.insert(0,str(REPO))
    from tests.qv3_support import verify_reference
    from scripts.check_qv3_acceptance import listing
    verify_reference(str(poc))
    before,after=read_json(root/'poc-before.json'),jsonable_listing(listing(poc))
    changed=sorted(k for k in before.keys() | after.keys() if before.get(k)!=after.get(k))
    report['poc_changed_entries']=changed
    index=read_json(root/'live/model-records/index.json')
    report['stages']=dict(Counter(r['stage'] for r in index['attempts']))
    atomic_json(root/'acceptance-report.json',report)
    print(json.dumps({'replay':report['replay'],'critical_findings':len(report['critical']['findings']),
                      'poc_changed_entries':len(changed),'stages':report['stages']},indent=2))
    return int(bool(changed or report['critical']['findings']))


def jsonable_listing(value):
    return json.loads(json.dumps(value))


if __name__=='__main__':
    raise SystemExit(main())
