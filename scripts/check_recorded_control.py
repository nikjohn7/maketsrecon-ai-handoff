"""Compare a recorded control's deterministic replay and critical cases.

Private source-derived findings are written only beside the private control.
Historical qv3 artifacts and the rendered-grid control are read in place.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from marketsrecon.commentary import PDF_READ_MARKER, commentary_from_row
from marketsrecon.ingest import slugify
from marketsrecon.recording import atomic_json
from marketsrecon.recording import content_hash
from scripts.recorded_control import REPO, TITLES, check_destination, digest, read_json, verify_records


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


def comparison_files(root):
    result = {}
    for directory in ("control", "reconciled", "deliverables", "digests", "firm-pages"):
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
                if path.suffix in {'.csv','.txt','.md','.json'} and path.is_relative_to(root):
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


def source_segments(row, title):
    titles = [t.strip() for t in row['Source'].split('|') if t.strip()]
    if title not in titles:
        return []
    return [s for s in commentary_from_row(row).segments if s.evidence.strip()
            and (s.title == title or (not s.title and titles == [title]))]


def grid_passes(row, title, expected):
    if row['View'] != expected['view']:
        return False
    for segment in source_segments(row,title):
        if PDF_READ_MARKER not in segment.locator:
            continue
        for start,end in re.findall(r'p\.\s*(\d+)(?:\s*[-–]\s*(\d+))?',segment.locator):
            if int(start) <= expected['page'] <= int(end or start):
                return True
    return False


def critical_cases(root, poc):
    live = root / "live"
    reference = poc / "client-runs/runs-23102026-16rows"
    grid_path = reference / "quality-v2-validation/neuberger-rendered-grid-control.json"
    grid = read_json(grid_path)["checked_cells"]
    if len(grid) != 42:
        raise ValueError("unexpected grid-control size")
    rows = csv_rows(live / "reconciled/output.csv")
    failures = []
    grid_results = []
    for leaf, expected in grid.items():
        matches = [r for r in rows if r["Firm"] == "Neuberger Berman" and r["Sub-Asset Class"] == leaf and TITLES[1] in r["Source"]]
        okay = len(matches) == 1 and grid_passes(matches[0],TITLES[1],expected)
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
        merge_results.append({'leaf':leaf,'pass':okay})
        if not okay: failures.append(f"historical merge needs review: {leaf}")
    tikehau = [r for r in rows if r['Firm']=='Tikehau Capital' and r['Sub-Asset Class'] in ('Duration','Duration - Long')]
    near = csv_rows(live / 'reconciled/reconcile-nearleaf-audit.csv')
    tikehau_ok = len(tikehau)==1 and tikehau[0]['Sub-Asset Class']=='Duration' and tikehau[0]['View']=='U'
    tikehau_ok = tikehau_ok and any(r.get('Firm')=='Tikehau Capital'
        and r.get('original_leaf')=='Duration - Long' and r.get('canonical_leaf')=='Duration'
        and r.get('mapping_action')=='merged' and r.get('relationship_verdict')=='same_claim'
        and r.get('review_required')=='true' for r in near)
    if tikehau_ok:
        before = csv_rows(live / 'control/output.csv')
        by_leaf = {leaf:{s.evidence for r in before if r['Firm']=='Tikehau Capital'
                    and r['Sub-Asset Class']==leaf for s in source_segments(r,TITLES[2]) if s.locator.strip()}
                   for leaf in ('Duration','Duration - Long')}
        evidence=set.union(*by_leaf.values())
        preserved = {s.evidence for s in source_segments(tikehau[0],TITLES[2])}
        tikehau_ok = all(by_leaf.values()) and evidence <= preserved and tikehau[0].get('review_flag') in ('review','strong_review')
    if not tikehau_ok: failures.append('Tikehau duration near-leaf case needs review')
    state = [r for r in rows if TITLES[3] in r['Source']]
    state_ok = bool(state) and all(r['Date']=='06/10/2026' for r in state)
    if state_ok:
        metadata = read_json(live / 'work/control' / slugify(f"{state[0]['Firm']} {TITLES[3]}") / 'ingest_meta.json')
        state_ok = (metadata.get('date')=='06/10/2026' and metadata.get('date_from')=='md_text'
                    and metadata.get('source_type')=='md'
                    and metadata.get('source_id')==slugify(f"{state[0]['Firm']} {TITLES[3]}"))
    if not state_ok: failures.append('State Street source date')
    return {'grid_control_sha256':digest(grid_path),'grid':grid_results,'same_view_merges':merge_results,
            'tikehau_duration':tikehau_ok,'state_street_date':state_ok,'findings':failures,
            'note':'Automated checks identify cases for source/evidence review; historical counts are not ground truth.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--poc-root',required=True,type=Path)
    args=p.parse_args()
    root,poc=args.root.resolve(strict=True),args.poc_root.resolve(strict=True)
    check_destination(root,poc)
    verify_records(root/'live')
    verify_record_integrity(root/'live')
    report={'replay':compare_replay(root/'live',root/'replay'),'critical':critical_cases(root,poc)}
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
