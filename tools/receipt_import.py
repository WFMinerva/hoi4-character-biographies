"""Verify a frozen W handover, compile a portable, keyed bilingual source in build/receipt-pack."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse, json, csv
from common import ROOT, sha256_bytes as sha
from check_unified import require, unique_object
from english_pack import base_files

FREEZE = "0d31411fcac66c1ab03f9601d2616e6c48437c731831a454789388364c4ce815"
EXTRA = "531b9669848f0d2dd33a70cd4b6411f10e18610b358ffef395743282768cb494"
PAIRS = {3619: 'JAP_emperor_hirohito_desc', 412: 'CZE_karel_pavala_desc', 2903: 'RAJ_karam_singh_mann_desc'}
LANG = ('zh','en')
OUT = ROOT/'build/receipt-pack/imported'
D = ROOT/'build/en/delivery01'

def decode(x):
    return json.loads(x, object_pairs_hook=unique_object)

def rows(file):
    return list(map(decode,file.read_bytes().splitlines()))

def subset(x, fields):
    return {k:x[k] for k in fields.split()}

def h(s):
    return sha(s.encode('utf8'))

def j(x):
    return (json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def index(data,k):
    result = {r[k]:r for r in data}
    require(len(result)==len(data),'duplicate '+k)
    return result

def compile_sources(w):
    t=w/'工作稿'
    freeze=t/'冻结.json'
    more=w/'收件/同文入口建议.jsonl'
    require(sha(freeze.read_bytes())==FREEZE and sha(more.read_bytes())==EXTRA,'W version')
    f=decode(freeze.read_bytes())
    require(not f['issues'] and len(f['input'])==17 and len(f['files'])==27,'W inventory')
    for root,files in [(w,f['input']),(t,f['files'])]:
        for name,digest in files.items():
            require(sha((root/name).read_bytes())==digest,'W drift '+name)
    for name in ('keys.jsonl','bilingual.jsonl'):
        require(sha((D/name).read_bytes())==next(v for k,v in f['inputs_fixed'].items() if k.endswith(name)),name)
    cases=index(decode((w/'裁决/定稿.json').read_bytes()),'id')
    require(len(cases)==358 and Counter(v['origin'] for v in cases.values())=={'本人亲审':24,'按原则代判':334},'case roles')
    with (t/'亲审落实.tsv').open(encoding='utf-8-sig',newline='') as stream:
        confirmed=list(csv.DictReader(stream,delimiter='\t'))
    human={c for c,v in cases.items() if v['origin']=='本人亲审'}
    require(len(confirmed)==27 and {r['案号'] for r in confirmed}==human and
            all(r['选项']==('B' if r['案号']=='D2967' else 'A') for r in confirmed),'human choices')
    before=rows(t/'原文.jsonl')
    drafts=rows(t/'bilingual.jsonl')
    body=index(before+drafts+rows(t/'variants.jsonl'),'ref')
    require(len(body)==7511 and len(before)==len(drafts)==3755,'body count')
    for i,(r,u) in enumerate(zip(before,rows(D/'bilingual.jsonl'),strict=True),1):
        require(i==r['id'] and r['ref']=='old/'+str(i) and all(r[n]==u[n] for n in ('id','key','keys','zh','en')),'original '+str(i))
    edits=defaultdict(list)
    for e in rows(t/'差异.jsonl'):
        edits[e['ref'],e['language']].append(e)
    count=0
    for ref,r in body.items():
        for lang in LANG:
            require(h(r[lang])==r[lang+'_sha'],ref+lang)
            if ref.startswith('old/'):
                continue
            s=before[r['id']-1][lang]
            bound=len(s)
            for e in sorted(edits.pop((ref,lang),[]),key=lambda e:e['source_start'],reverse=True):
                a,b=e['source_start'],e['source_end']
                require(0<=a<=b<=bound and s[a:b]==e['old'] and
                        r[lang][e['new_start']:e['new_end']]==e['new'],ref+' diff')
                s=s[:a]+e['new']+s[b:]
                bound=a
                count+=1
            require(s==r[lang],ref+' reconstruction')
    require(not edits and count==1699,'edit coverage')
    _,_,chinese,script=base_files()
    routes=index(rows(t/'keys.jsonl'),'key')
    require(routes.keys()==chinese.keys() and Counter(r['operation'] for r in routes.values())==f['statistics']['operations'],'route universe')
    scopes=defaultdict(set)
    for n,(r,old) in enumerate(zip(routes.values(),rows(D/'keys.jsonl'),strict=True),1):
        k=r['key']
        src=body[r['source_ref']]
        require(n==r['source_line'] and k in src['keys'] and r['owner']==src['key'] and r['id']==src['id'] and
                all(old[a]==r[a] for a in ('id','key','owner','script','advisor')) and old['target']==r['source_target']
                and old['in_diagnostic']==r['source_in_diagnostic'] and r['script']==(k in script),k+' original mapping')
        require((r['source_alias_zh'] or src['zh'])==chinese[k] and all(r['source_'+a+'_sha']==src[a+'_sha'] for a in LANG),k+' old text')
        for c in r['cases']:
            scopes[c].add(k)
        ref=r['body_ref']
        require((ref is None)==(r['operation'] in ('撤下','暂停挂接')),k+' hold')
        if ref:
            require(body[ref]['id']==r['id'] and all(body[ref][a+'_sha']==r[a+'_sha'] for a in LANG),k+' chosen')
        r['old_flags']=sorted({b['kind'] for b in old['reasons']})
        r['old_hold']=old['diagnostic_hold']
        r['old_affected_by']=old['blocked_by']
    require(scopes=={k:set(v['keys']) for k,v in cases.items()} and len(set.union(*(scopes[c] for c in human)))==34,'case scope')
    extras=rows(more)
    require(len(extras)==3 and {e['id']:e['key'] for e in extras}==PAIRS,'supplement scope')
    corrections=[]
    for e in extras:
        k=e['key']
        r=routes[k]
        after=routes[e['compare_to']]
        require(r['id']==e['id']==after['id'] and r['target'] is None and r['cases']==e['current_cases'],k)
        for lang in LANG:
            p=e['patch'][lang]
            s=body[r['body_ref']][lang]
            a,b=p['start_codepoint'],p['end_codepoint']
            require(p['source_sha256']==r['source_'+lang+'_sha'] and h(s)==p['before_sha256'] and s.count(p['old'])==1
                    and s[a:b]==p['old'] and all(h(p[t])==p[t+'_sha256'] for t in ('old','new')),k+lang+' before')
            v=s[:a]+p['new']+s[b:]
            require(h(v)==p['after_sha256'] and v==body[after['body_ref']][lang],k+lang+' after')
            corrections.append(dict(id=e['id'],key=k,language=lang,case=e['reuse'],before=r['body_ref'],after=after['body_ref'],
                                    **subset(p,'old new start_codepoint end_codepoint before_sha256 after_sha256')))
    keep={r['body_ref'] for r in routes.values()}|{r['work_only_ref'] for r in routes.values()}|{r['source_ref'] for r in routes.values()}
    sources={
        'entries.jsonl': [subset(v,'id ref zh en zh_sha en_sha') for ref,v in body.items() if ref in keep],
        'routes.jsonl':[subset(v,'id key owner key_type source_ref source_target source_status source_in_diagnostic old_flags old_hold old_affected_by script advisor cases scope operation body_ref work_only_ref target target_mode alias_zh alias_en') for v in routes.values()],
        'cases.jsonl':[subset(v,'id origin status keys') for v in cases.values()],
        'supplements.jsonl':corrections,
        'names.jsonl':[subset(v,'id key lang cases before after') for v in rows(t/'names.jsonl')]
    }
    output={name:b''.join(map(j,records))for name,records in sources.items()}
    lock=dict(freeze=FREEZE,supplements=EXTRA,decisions=f['input']['裁决/定稿.json'],base=f['chinese_zip'],
              source={k:sha(v)for k,v in output.items()},counts={k:len(v)for k,v in sources.items()})
    output['source.json']=j(lock)
    return output

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('w',type=Path)
    p.add_argument('--apply',action='store_true')
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    require(not(args.apply and args.verify),'mode')
    output=compile_sources(args.w)
    if args.apply:
        OUT.mkdir(exist_ok=False)
        for name,data in output.items():
            with (OUT/name).open('xb')as stream:stream.write(data)
    if args.verify:
        for name,data in output.items():
            require((ROOT/'workbench/receipt'/name).read_bytes()==data,name)
    print('W verified',sha(output['source.json']),decode(output['source.json'])['counts'])

if __name__=='__main__':
    main()
