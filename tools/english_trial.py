"""Reconcile actual native receipts for the 100-item trial without issuing model requests."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
import math
from random import Random
import re
import uuid

from common import ROOT, sha256_bytes
from check_unified import check_path, require, unique_object
from english_pack import base_files, check_catalog, english_value
from english_signals import inspect_entry

D = ROOT / 'build/en'
FIELDS = ('input_tokens','cached_input_tokens','output_tokens','reasoning_output_tokens')
COHORT_SHA = 'f35c65a093ed3ab609de3eb08ceb534c6c41261a9f914a713317d30a1f4e1343'
TAGS = tuple(f'{i:04d}-{i+9:04d}.json' for i in range(13,113,10))


def load(p):
    return json.loads(p.read_bytes(), object_pairs_hook=unique_object)


def sha(s):
    return sha256_bytes(s.encode('utf8'))


def group(row):
    return row['scope'] + ('普通' if row['priority']=='未触发' else '优先')


def aggregate(ds):
    failed = [d for d in ds if 'reason' in d]
    return {'calls':len(ds), 'seconds':round(sum(d['seconds'] for d in ds),2),
            'failed':len(failed),
            'unknown_usage':sum(bool(d.get('unknown_usage')) or
                                not {'input_tokens','output_tokens'} <= d['usage'].keys() for d in ds),
            'failed_usage':{f:sum(d['usage'].get(f,0) for d in failed) for f in FIELDS},
            'from':min((d['started'] for d in ds),default=None),
            'to':max((d['ended'] for d in ds),default=None),
            **{f:sum(d['usage'].get(f,0) for d in ds) for f in FIELDS}}


def validate_attempt(a,p,failed):
    require(isinstance(a.get('model'),str) and a['model'].strip()
            and re.fullmatch('[0-9a-f]{64}',a['job']) and isinstance(a.get('usage'),dict)
            and all(type(v) is int and v>=0 for v in a['usage'].values())
            and type(a.get('seconds')) in (int,float) and math.isfinite(a['seconds']) and a['seconds']>=0
            and datetime.fromisoformat(a['ended'])>=datetime.fromisoformat(a['started']),
            f'Bad usage or metadata {p}')
    if failed:
        require('reason' in a, f'Missing failure evidence {p}')
    else:
        require(a['code']==0 and 'reason' not in a and isinstance(a['data'],dict)
                and a['usage'].get('input_tokens',0)>0 and a['usage'].get('output_tokens',0)>0,
                f'Bad receipt {p}')
        if 'attempt_id' in a or 'data_sha' in a:
            require(a.get('data_sha')==sha(json.dumps(a['data'],sort_keys=True)), f'Payload drift {p}')
    return a


def evidence(p):
    return validate_attempt(load(p),p,False)


def indexed(path,receipt,tag):
    lo,hi = map(int,tag[:-5].split('-'))
    entries = load(path)
    labels = {str(i) for i in range(lo,hi+1)}
    require(entries.keys()==labels and len(receipt['data'])==len(entries)
            and {x['code'] for x in entries.values()}==receipt['data'].keys(),
            f'Incomplete, repeated or unrelated labels {path}')
    return entries


def review(folder,tag,idx,row,text):
    traces = {}
    for role in 'zeb':
        raw = D/'reviews'/folder/role/tag
        source = evidence(raw)
        report = indexed(raw.parent/'indexed'/tag,source,tag)[idx]
        code = sha(role+row['sha']+text)[:8]
        require(report['code']==code and report['zh_sha']==row['sha'] and
                report['en_sha']==sha(text), f'Stale {raw} {idx}')
        data = source['data'][code]
        issue_keys = ('en','why','fix') if role=='e' else ('zh','en','why','fix')
        require(all(data[k]==report[k] for k in ('status','issues','check'))
                and data['status'] in ('ok','error','unsure') and data['check'].strip()
                and isinstance(data['issues'],list) and (data['status']!='error' or data['issues'])
                and all(all(isinstance(x[k],str) for k in issue_keys) for x in data['issues'])
                and (data['status']!='ok' or not data['issues']), f'Bad review {raw}')
        traces[role] = dict(model=source['model'], job=source['job'], code=code,
                            status=data['status'], objections=len(data['issues']))
    require(len({v['job'] for v in traces.values()})==3 and
            len({v['model'] for v in traces.values()})>=2, 'Incomplete review')
    return traces


def replay_choice(row,which,sel,selected,originals):
    idx = row['id']
    code = sha(row['sha']+str(which))[:8]
    require(sel['code']==code and all(sel[k]==selected[k] for k in ('pick','reason','edits','risk')),
            f'Choice drift {idx}')
    # panel.decide shuffles a/b per row. A hold stores the first choice for inspection only.
    order = ['x','y'] if which==1 else ['timed-r1']
    Random(code).shuffle(order)
    require(selected['pick'] in (('a','b','hold') if which==1 else ('a','hold'))
            and selected['risk'] in ('none','identity','source','translation')
            and isinstance(selected['edits'],list) and selected['reason'].strip(), f'Bad choice {idx}')
    writer = order[int(selected['pick']=='b')]
    require(sel['writer']==writer, f'Wrong writer {idx}')
    before = originals[writer]['en']
    edited = before
    for pair in selected['edits']:
        require(isinstance(pair,list) and len(pair)==2 and all(isinstance(v,str) for v in pair)
                and pair[0] and edited.count(pair[0])==1, f'Invalid edit {idx}')
        edited = edited.replace(*pair,1)
    return before,edited


def reconcile(row,tag,identity):
    idx = str(row['id'])
    require(identity['id']==row['id'] and type(identity['identity_review']) is bool, f'Identity drift {idx}')
    holds = ['identity index'] if identity['identity_review'] else []
    result = dict(key=row['key'], sha=row['sha'], scope=group(row), linked=len(row['keys']),
                  verdict='pending', admitted=False, stages=[])
    def check(which):
        v = str(which)
        label = 'timed-r'+v
        w = D/'working'
        target = w/('judge'+v)/tag
        if not target.exists():
            return
        originals = {}
        for f in (('x','y') if which==1 else ('timed-r1',)):
            raw = evidence(D/'drafts'/f/tag) if which==1 else None
            if raw:
                lo,hi = map(int,tag[:-5].split('-'))
                require(set(raw['data'])=={str(i) for i in range(lo,hi+1)}, f'Wrong drafts {f} {tag}')
            text = raw['data'][idx] if raw else load(w/f/tag)[idx]
            originals[f] = dict(en=text, audit=review(f,tag,idx,row,text),
                                writer=raw['model'] if raw else f)
        if which==1:
            require(len({x['writer'] for x in originals.values()})==2,'Same writer')
        decision = evidence(D/'decisions'/label/tag)
        sel = indexed(w/('selection'+v)/tag,decision,tag)[idx]
        selected = decision['data'][sel['code']]
        before,edited = replay_choice(row,which,sel,selected,originals)
        require(edited==load(w/label/tag)[idx], f'Repaired text mismatch {idx}')
        judge = evidence(D/'adjudication'/label/tag)
        verdict = indexed(target,judge,tag)[idx]
        require(verdict['code']==sha(edited+row['sha'])[:8], f'Wrong target {idx}')
        j = judge['data'][verdict['code']]
        require(all(j[k]==verdict[k] for k in ('verdict','why','issues')) and j['why'].strip()
                and j['verdict'] in ('accept','revise','hold') and isinstance(j['issues'],list)
                and type(verdict['quarantine']) is bool
                and ((j['verdict']=='accept') == (not j['issues'])), f'Judgment drift {idx}')
        for rec in (sel,verdict):
            require(rec['zh_sha']==row['sha'] and rec['en_sha']==sha(edited), f'Digest mismatch {idx}')
        audit = review(label,tag,idx,row,edited)
        notes = {}
        problems = []
        try:
            english_value(row['key'],row['zh'],edited,notes)
        except ValueError as exc:
            problems.append(str(exc))
        if verdict['quarantine'] or sel['pick']=='hold' or int(idx) in (71,75):
            holds.append(label+' quarantine')
        if sel['risk']=='identity':
            holds.append(label+' identity')
        if j['verdict']=='hold':
            holds.append(label+' adjudication')
        signals = inspect_entry(row,edited)
        stage = dict(version=which, label=label, tag=tag, en_sha=sha(edited), writer=sel['writer'],
                     edited=before!=edited, audit=audit, choice_job=decision['job'], verdict_job=judge['job'],
                     ruling=j['verdict'], issues=j['issues'], reason=j['why'], risk=sel['risk'],
                     quarantine=bool(holds), hold_reasons=list(holds), signals=signals,
                     structural=problems, digits=notes.get(row['key']))
        result['stages'].append(stage)
        result['en_sha'] = sha(edited)
        if stage['quarantine'] or problems or signals['blockers']:
            result['verdict']='hold'
        elif j['verdict']=='accept':
            result['verdict']='reviewed'
        else:
            result['verdict']='hold' if which==2 else 'revision'
    check(1)
    if (D/'working/judge2'/tag).exists():
        require(result['stages'], f'Round 2 without round 1 {tag}')
        check(2)
    return result


def record_attempt(seen,rec,path,failed):
    validate_attempt(rec,path,failed)
    # A provider job digest is shared by its retries. Old receipts lack attempt_id.
    key = rec.get('attempt_id') or (rec['job'],rec['started'],rec['ended'])
    signature = sha(json.dumps(rec,sort_keys=True))
    if key in seen:
        require(failed and seen[key]==signature, f'Conflicting or repeated receipt {path}')
        return False
    seen[key] = signature
    return True


def count_receipts(rows,strata):
    receipts = defaultdict(list)
    seen, profiles, supplemental = {}, {}, []
    started,finished = {},{}
    duplicate_failures = 0
    for loc in ('drafts','reviews','decisions','adjudication'):
        for p in sorted((D/loc).rglob('*.json')):
            match = re.fullmatch(r'(\d{4})-(\d{4})(?:-[0-9a-f]{8}(?:[0-9a-f]{24})?)?\.json',p.name)
            if not match or p.parent.name=='indexed':
                continue
            lo,hi = map(int,match.groups())
            if lo<13 or hi>112:
                continue
            require(lo<=hi,f'Bad interval {p}')
            rec = load(p)
            if p.parent.name=='attempts':
                require(rec['id'] not in started and p.stem==rec['phase']+'-'+rec['id'],
                        f'Misfiled attempt {p}')
                started[rec['id']] = (p.parent.parent,rec['phase'],rec['job'],rec['started'])
                continue
            failed = p.parent.name=='failed'
            if not record_attempt(seen,rec,p,failed):
                duplicate_failures += 1
                continue
            receipts[loc].append(rec)
            folder = p.parent.parent if failed else p.parent
            if 'attempt_id' in rec:
                finished[rec['attempt_id']] = (folder,p.stem[:9],rec['job'],rec['started'])
            parts = folder.relative_to(D/loc).parts
            if parts[0] not in ('x','y','timed-r1','timed-r2'):
                supplemental.append(rec)
                continue
            require(f'{lo:04d}-{hi:04d}.json' in TAGS, f'Unexpected timed interval {p}')
            role = (loc,parts[-1] if loc in ('drafts','reviews') else loc)
            profile = (rec['model'],rec['effort'],rec['provider'])
            require(profiles.setdefault(role,profile)==profile, f'Role changed {p}')
            cohort = rows[lo-1:hi]
            weight = sum(len(r['zh']) for r in cohort)
            for r in cohort:
                part = len(r['zh'])/weight
                st = strata[group(r)]
                st['seconds'] += rec['seconds']*part
                for f in FIELDS:
                    st[f] += rec['usage'].get(f,0)*part
    require(all(started.get(k)==v for k,v in finished.items()), 'Attempt markers and receipts disagree')
    return receipts,supplemental,duplicate_failures,sorted(started.keys()-finished.keys())


def compile_report():
    rows = load(D/'catalog.json')
    check_catalog(rows,base_files()[2])
    cohort = [(r['id'],r['key'],r['sha'],r['scope'],r['priority']) for r in rows[12:112]]
    require(sha(json.dumps(cohort,separators=(',',':')))==COHORT_SHA, 'Timed cohort drift')
    identity = load(D/'identity/index.json')
    strata = defaultdict(Counter)
    measurement = []
    for row in rows[12:112]:
        lo = 13+(row['id']-13)//10*10
        measurement.append(reconcile(row,f'{lo:04d}-{lo+9:04d}.json',identity[row['key']]))
        strata[group(row)]['n']+=1
        strata[group(row)]['chars']+=len(row['zh'])
    totals=Counter(r['verdict'] for r in measurement)
    receipts,supplemental,duplicate_failures,unsettled = count_receipts(rows,strata)
    all_rows=Counter(group(r) for r in rows[112:])
    complete=not (totals['pending'] or totals['revision'] or unsettled) and all(
        x['stages'][0]['ruling']!='revise' or len(x['stages'])==2 for x in measurement)
    for k,m in strata.items():
        m['remaining']=all_rows[k]
        if complete:
            m['projected_session_hours']=m['seconds']/m['n']*m['remaining']/3600
    all_calls=sum(receipts.values(),[])
    return dict(generated=datetime.now().astimezone().isoformat(timespec='seconds'),
                note='按每批中文字符占比分摊。定点复查计入总量，另列 supplemental，不外推。失败尝试计入总量，缺少用量的回执计入 unknown_usage，已知量为下界。会话耗时并行重叠，不能当墙钟或费用。reviewed 仅指译审，不代表身份、实机、发布或人工通过。',
                complete=complete, counts=dict(totals), usage=aggregate(all_calls),
                supplemental=aggregate(supplemental), duplicate_failures=duplicate_failures,
                unsettled_attempts=unsettled,
                steps={k:aggregate(d) for k,d in receipts.items()},
                strata={k:{f:round(v,2) for f,v in s.items()} for k,s in strata.items()}, items=measurement)


def checked_resolution(item,row,prior):
    idx = row['id']
    require(item['id']==idx and item['key']==row['key'] and item['sha']==row['sha']
            and prior and item['previous']==prior and sha(item['en'])==item['en_sha'],
            f'Stale resolution {idx}')
    require(item['status'] in ('hold','reviewed') and re.fullmatch(r'[\w-]+',item['folder'])
            and re.fullmatch(r'\d{4}-\d{4}\.json',item['tag']), f'Bad resolution reference {idx}')
    source = D/item['source']
    check_path(D,source)
    require(source.is_file() and source.stat().st_size, f'Missing ruling {idx}')
    records = review(item['folder'],item['tag'],str(idx),row,item['en'])
    require(item['status']=='hold' or all(v['status']=='ok' for v in records.values()) or item.get('ruling'),
            f'Unresolved objections {idx}')
    return item['en'],item['status'],item['folder']


def verify_exports(report):
    """Call only after status_live exports. Never treat an old export as the trial's input."""
    catalog = load(D/'catalog.json')
    identity = load(D/'identity/index.json')
    state = load(D/'key-status.json')
    reviewed,isolated = load(D/'text-reviewed.json'),load(D/'text-quarantine.json')
    require(state['approval'] is False and not reviewed.keys() & isolated.keys(), 'Export conflict')
    keys = {r['key'] for r in catalog}
    require((reviewed.keys() | isolated.keys()) <= keys, 'Unknown key in exported texts')
    fixes = {}
    for path in (D/'resolved').glob('*.json'):
        item = load(path)
        if 13<=item['id']<=112:
            require(item['key'] not in fixes and item['key']==catalog[item['id']-1]['key'],
                    f'Duplicate or wrong resolution {path.name}')
            fixes[item['key']] = (path.name,item)
    totals = Counter()
    for row,original in zip(catalog[12:112],report['items'],strict=True):
        key,idx = row['key'],row['id']
        require(original['key']==key and row['sha']==original['sha'], f'Wrong trial entry {idx}')
        status,text,stage = original['verdict'],None,'not-yet-reviewed'
        if original['stages']:
            last = original['stages'][-1]
            stage = last['label']
            text = load(D/'working'/stage/last['tag'])[str(idx)]
            require(sha(text)==original['en_sha']==last['en_sha'], f'Stale candidate text {idx}')
        exported = state['groups'][key]
        if key in fixes:
            filename,item = fixes[key]
            require(exported.get('proof')==filename,f'Wrong proof {idx}')
            text,status,stage = checked_resolution(item,row,original.get('en_sha'))
        if text is not None:
            if identity[key]['identity_review'] or inspect_entry(row,text)['blockers']:
                status = 'hold'
            if status=='reviewed':
                english_value(key,row['zh'],text,{})
            destination = reviewed if status=='reviewed' else isolated
            require(destination.get(key)==text and exported['en_sha']==sha(text), f'Wrong export {idx}')
        else:
            require(key not in reviewed and key not in isolated and 'en_sha' not in exported, f'Pending text {idx}')
        require(exported['status']==status and exported['stage']==stage and exported['zh_sha']==row['sha'],
                f'Export status drift {idx} expected {stage} {status}')
        for alias in row['keys']:
            entry = state['keys'][alias]
            require(entry['representative']==key and entry['id']==idx and entry['status']==status,
                    f'Export alias drift {alias}')
        totals[status] += 1
    return dict(totals)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--apply', action='store_true', help='仅更新隔离构建目录的试验报告')
    args.add_argument('--verify-exports', action='store_true', help='在状态导出后，另核计时百篇候选及逐键去向')
    opts=args.parse_args()
    data=compile_report()
    print(data['counts'],data['usage'],data['complete'])
    if opts.verify_exports:
        print('trial export snapshot',verify_exports(data))
    if opts.apply:
        temp=D/(uuid.uuid4().hex+'.tmp')
        temp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        temp.replace(D/'trial.json')
