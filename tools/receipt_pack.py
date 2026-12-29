"""Rebuild and verify a bilingual, test-only package without writing to src or releases."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import argparse
import io
import json
import re
import zipfile

from common import ROOT, sha256_bytes as sha, find_vanilla_reference
from build_release import encode_unified_zip
from check_unified import ENTRY, MAIN, RULE, SEVEN, PLACEHOLDER, RESIDUE, require, check_path, decode as check_text
from english_pack import base_files, BASE, PREFIXES, VANILLA_NAME, BREAK, BODY_PATH, MIXED_PATH, english_value
from receipt_import import index, rows, h, j, decode, LANG, PAIRS
from rebuild_with_vanilla import parse_script
from plan_unified import plan, key_values

SRC = ROOT/'workbench/receipt'
LAB = ROOT/'build/receipt-pack'
LOCK = '69a8095edae65bde304d6e435d4a10ab875120a5201c1bc88770f21db6622f36'
CLEAN = '39137eeab18a7aa9e79e4d6542fcdad9a77d820dca2e2cdb7f9b8f5b7ceb960f'
SCRIPT = 'f4a2eec75157e26e29dc85448adedfdc549295f04a78eb34e1dbe9ff880cd945'
OMIT = {
    'CBIO_HOI120_jonas_savimbi_desc': (16,21,1),
    'CBIO_HOI120_eduardo_mondlane_desc': (88,93,1),
    'CBIO_COS_jorge_peralta_desc': (2894,2908,2),
    'CBIO_KAL_im_badmayev_desc': (7151,7157,1)
}
NAME = 'BRA_nero_fiuza_de_castro'
IRE = 'CBIO_NAME_IRE_eoin_oduffy'
BUL = 'BUL_atanas_pavlov_zhilkov_bftb_desc'
EMPTY = 'localisation/replace/simp_chinese/zz_v127b_dynamic_role_display_hotfix_l_simp_chinese.yml'
# Immutable input per RC. Add a new version only after its amendments have been cleared.
LINKS = '73d85610fbbd2e49cea92034e06020ed2aeb1d67955020cc567bfecd59cfccee'
FIVE = ('corrections.jsonl','a8bca2cbbd338d9004e0a0488dd1ac2ce2545b12e6a39981436eba73428ba100')
ENGLISH = ('english.jsonl','b10b55fca3523313af419c45b4f60f56bb37eb4659773e88c94e207aec99dbb1')
HOLDS = ('holds.jsonl','f02147bc291973899774770fab64db27a4c26dee788238505430f30114967aa6')
VERSIONS = {'w01': [], 'draft01':[FIVE], 'rc01':[FIVE,ENGLISH,HOLDS],
            'rc02':[FIVE,ENGLISH,HOLDS]}
UI = 'localisation/english/cbx67_rules_l_english.yml'
UI_KEYS = ('CBX45_CHECKED_DESC','CBX45_SERVING_DESC')
UI_OLD = 'Biographies are in Simplified Chinese.'
UI_NEW = 'Biographies are available in English and Simplified Chinese.'

def ui_edit(raw):
    require(sha(raw)=='2ba37b604ce95661a5e641bea460b1423db68be566b65759e92a130fa54bf2d0','UI base')
    book=key_values(UI,raw)
    for k in UI_KEYS:
        require(book[k].endswith(UI_OLD),k)
        book[k]=book[k].removesuffix(UI_OLD)+UI_NEW
    changed=raw.replace(UI_OLD.encode(),UI_NEW.encode())
    require(sha(changed)=='db2f2e58ed6a32e71591ec1f67f0a27d0b142014e1183c206e92e95b3b83bcfc'
            and key_values(UI,changed)==book,'unexpected UI change')
    return changed

def fixed(path, digest):
    check_path(ROOT,path)
    data=path.read_bytes()
    require(sha(data)==digest,'source drift '+path.name)
    return data

def materialize(version):
    lock=decode(fixed(SRC/'source.json',LOCK))
    for name,hv in lock['source'].items():
        fixed(SRC/name,hv)
    body=index(rows(SRC/'entries.jsonl'),'ref')
    routes=index(rows(SRC/'routes.jsonl'),'key')
    cases=index(rows(SRC/'cases.jsonl'),'id')
    names=index(rows(SRC/'names.jsonl'),'key')
    require(set(names)=={NAME,IRE,BUL} and len(cases)==358,'name or case drift')
    views={}
    for k,r in routes.items():
        r.update(w_ref=r['body_ref'],adjustments=[],active=bool(r['body_ref']),
                 human_cases=[x for x in r['cases'] if cases[x]['origin']=='本人亲审'])
        if not r['active']:
            require(r['operation'] in ('暂停挂接','撤下'),'unassigned '+k)
            continue
        b=body[r['body_ref']]
        require(r['id']==b['id'] and not r['work_only_ref'],k+' storage-only')
        views[k]={lang:b[lang] for lang in LANG}
    for e in rows(SRC/'supplements.jsonl'):
        k,lang=e['key'],e['language']
        r=routes[k]
        s=views[k][lang]
        a,b=e['start_codepoint'],e['end_codepoint']
        require(k==PAIRS[e['id']] and r['w_ref']==e['before'] and h(s)==e['before_sha256']
                and s[a:b]==e['old'] and s.count(e['old'])==1,k+' old sentence')
        new=s[:a]+e['new']+s[b:]
        require(h(new)==e['after_sha256'] and body[e['after']][lang]==new,k+' new sentence')
        views[k][lang]=new
        r['body_ref']=e['after']
        r['adjustments'].append(e['case']+'-'+lang)
    # W pinned a research view only. In game these keys still follow their original targets.
    fixed(SRC/'links.jsonl',LINKS)
    for e in rows(SRC/'links.jsonl'):
        k,t=e['key'],e['target']
        r=routes[k]
        require(r['target_mode']=='锁定原链' and t==r['source_target']==r['target']
                and e['path']==[k,t] and e['w_ref']==r['w_ref'] and e['emitted_ref']==routes[t]['body_ref']
                and e['w_sha']==[h(views[k][a]) for a in LANG]
                and e['final_sha']==[h(views[t][a]) for a in LANG],k+' W link')
        views[k]=dict(views[t])
        r['body_ref']=e['emitted_ref']
        r['adjustments'].append('原链随目标更新')
    changes=[('cleanup.jsonl',CLEAN),*VERSIONS[version]]
    for name,hv in changes:
        changed=set()
        for e in map(decode,fixed(SRC/name,hv).splitlines()):
            k=e['key']
            require(k in views and k not in changed,k+' duplicate or inactive amendment')
            r=routes[k]
            require(e['id']==r['id'] and not r['cases'] and k not in PAIRS.values() and
                    r['target_mode']!='锁定原链' and not r['work_only_ref'],k+' protected amendment')
            for lang in LANG:
                require(h(views[k][lang])==e['before_'+lang],k+' prior '+lang)
                if lang in e:
                    views[k][lang]=e[lang]
            changed.add(k)
            r['adjustments'].append(e['origin'])
            r['body_ref']=name+'/'+k
    for k,r in routes.items():
        t=r['target']
        r['emitted_target']=t if r['active'] else None
        if r['body_ref']:
            if t:
                require(t in views and routes[t]['id']==r['id'] and k!=t,k+' invalid target')
                require(views[t]==views[k],k+' keyed versions disagree')
            r.update(zh_sha=h(views[k]['zh']),en_sha=h(views[k]['en']))
        else:
            r.update(zh_sha=None,en_sha=None)
    return lock,routes,views,names,changes

def script_edit(raw):
    lines=raw.splitlines(keepends=True)
    removed=set()
    for k,(lo,hi,n) in OMIT.items():
        block=b''.join(lines[lo-1:hi]).decode()
        require(block.count(k)==block.count('set_country_leader_description')==n and
                block.count('{')==block.count('}'),k+' dedicated block')
        removed.update(range(lo,hi+1))
    data=b''.join(line for i,line in enumerate(lines,1) if i not in removed)
    require(len(removed)==34 and sha(data)==SCRIPT,'unexpected on_action byte delta')
    return data

def encode_body(i,zh,en,preflight):
    # Validate against project rules with only the W-prescribed script and short year isolated.
    check=en
    if i==2601:
        require(en.count('Osamu Shimomura (下村治)')==1 and '下村治' in zh,'L005')
        check=check.replace(' (下村治)','')
    if i==3326:
        require('1953至1954年间' in zh and 'In 1953–54, Yanjmaa performed' in en,'MG014')
        check=check.replace('1953–54','1953–1954')
    if i==2225 and preflight:
        require(en.count('$200,000')==1 and '二十万美元' in zh,'2225')
        check=check.replace('$200,000','200,000 U.S. dollars')
    english_value(str(i),zh,check,{})
    require(not re.search(r'(?<!\\)"|\\(?!["n])|[\n\r\t$§\[\]{}#]',zh) and
            not RESIDUE.search(zh) and zh==zh.strip() and zh, 'invalid zh '+str(i))
    require(zh.count(BREAK)==en.count('\n\n')==int(i==1504),'break '+str(i))
    require('建议人工' not in zh and 'a manual review of' not in en,'editorial note '+str(i))
    return en.replace('"',r'\"').replace('\n',r'\n')

def values(routes,views,words,preflight):
    zh,en={},{}
    for k,r in routes.items():
        t=r['emitted_target']
        source=r['source_target']
        if source:
            require(words[k].endswith('$'+source+'$'),'baseline target '+k)
        else:
            require('$' not in words[k],'unexpected reference '+k)
        if k not in views:
            continue
        v=views[k]
        if not t:
            zh[k]=v['zh']
            en[k]=encode_body(r['id'],zh[k],v['en'],preflight)
        else:
            tail='$'+t+'$'
            zh[k]=r['alias_zh']
            en[k]=(PREFIXES[k]+BREAK if k in PREFIXES else '')+tail
            require(zh[k]==(words[k].replace('阿塔纳斯·巴甫洛夫·基尔科夫','阿塔纳斯·帕夫洛夫·日尔科夫') if k==BUL else words[k])
                    and (not r['alias_en'] or r['alias_en']==en[k]),k+' alias drift')
        require(len(zh[k]) and len(en[k]),k)
        r.update(zh_value_sha=h(zh[k]),en_value_sha=h(en[k]))
    return zh,en

def rewrite(data,zh,routes,names):
    result=[]
    for line in data.decode('utf-8-sig').splitlines(keepends=True):
        m=ENTRY.fullmatch(line)
        if not m:
            result.append(line)
            continue
        k=m[1]
        if k in routes:
            if k not in zh:
                continue
            replacement=zh[k]
        elif k==IRE:
            require(m[2]==names[k]['before'],k)
            replacement=names[k]['after']
        else:
            replacement=m[2]
        result.append(line[:m.start(2)]+replacement+line[m.end(2):])
    return ''.join(result).encode('utf-8-sig')

def render_books(payload,zh,en,routes,names):
    out=dict(payload)
    out[MAIN]=script_edit(payload[MAIN])
    for path,data in payload.items():
        if path.endswith('_l_simp_chinese.yml'):
            out[path]=rewrite(data,zh,routes,names)
    # Both LIT records were withdrawn. No lower-priority MOD data is needed from this file.
    require(not key_values(EMPTY,out[EMPTY]),'unexpected retained LIT entry')
    del out[EMPTY]
    for path,mixed in [(BODY_PATH,False),(MIXED_PATH,True)]:
        keys={k:v for k,v in en.items() if (k in PREFIXES)==mixed}
        if mixed:
            keys[NAME]=names[NAME]['after']
        text='l_english:\n'+''.join(f' {k}:0 "{v}"\n' for k,v in sorted(keys.items()))
        require(path not in payload,path)
        out[path]=text.encode('utf-8-sig')
    return out

def scripts(out,books,orig,held):
    require(out[MAIN]==script_edit(orig[MAIN]) and out[RULE]==orig[RULE] and out[SEVEN]==orig[SEVEN],'script delta')
    targets=Counter()
    for path in (MAIN,SEVEN):
        parsed=parse_script(check_text(path,out[path]),{'set_leader_description','desc','option','rule','has_dlc'})
        depth=0
        for t in parsed.tokens:
            if not t.quoted:
                depth+=int(t.value=='{')-int(t.value=='}')
                require(depth>=0,'bracket '+path)
        require(not depth,path)
        gates={}
        options=Counter()
        counts=Counter()
        for a in parsed.assignments:
            s=a.value.strip('"')
            if a.field=='has_dlc':
                gates[a.line]=(s,a.ancestors[-1])
            elif a.field in ('option','rule'):
                options[s]+=1
            else:
                require(all(s in book for book in books.values()) and s not in held,'dangling '+s)
                counts[a.ancestors[1],a.field]+=1
                targets[s]+=1
        if path==MAIN:
            require(counts=={('on_startup','desc'):695,('on_startup','set_leader_description'):1027,
                            ('on_ruling_party_change','desc'):2,('on_daily_BOL','desc'):1},'script counts')
            require(options=={'cbx45_mode':113,'CHECKED':109,'SERVING':4},'script mode drift')
            for n in (195,9718,2120,2127,12623):
                require(gates[n]==('Graveyard of Empires' if n in (195,9718) else 'No Compromise, No Surrender','NOT'),'DLC')
        else:
            require(counts=={('on_startup','desc'):18},'seven countries')
    require(len(targets)==1522 and sum(targets.values())==1743,'script references')
    return targets

def extract(out):
    books={'zh':{},'en':{}}
    for path,raw in out.items():
        if path.endswith('.yml'):
            b=books['zh' if path.endswith('_l_simp_chinese.yml') else 'en']
            for k,v in key_values(path,raw).items():
                require(k not in b and not RESIDUE.search(v),'duplicate/residue '+k)
                b[k]=v
    return books

def validate(out,orig,routes,views,names,targets,preflight):
    books=extract(out)
    source=extract(orig)
    held=routes.keys()-views.keys()
    require(len(views)==7550 and len(held)==58 and targets&held==OMIT.keys(),'active scope')
    require(set(out)==(orig.keys()-{EMPTY})|{MIXED_PATH,BODY_PATH},'inventory')
    written=scripts(out,books,orig,held)
    require(written.keys()==targets-held,'unexpected script targets')
    for lang,b in books.items():
        retained={k:v for k,v in source[lang].items() if k not in routes}
        extra=IRE if lang=='zh' else NAME
        retained[extra]=names[extra]['after']
        require({k:v for k,v in b.items() if k not in routes}==retained,lang+' other keys')
        require(routes.keys()&b.keys()==views.keys() and len(b)==(7784 if lang=='zh' else 7721),lang+' wrong coverage')
        for k,v in b.items():
            if k not in views:
                require(not (set(PLACEHOLDER.findall(v))&held),'non-biography references held key '+k)
                continue
            r=routes[k]
            require(h(v)==r[lang+'_value_sha'],lang+' value '+k)
            if k in PREFIXES:
                title,br,v=v.partition(BREAK)
                require(title and br and (title==PREFIXES[k] if lang=='en' else title==r['alias_zh'].split(BREAK)[0]),k+' mixed')
            visited={k}
            t=r['emitted_target']
            while t:
                require(t in views and t not in visited and v=='$'+t+'$',k+' alias')
                visited.add(t)
                v=b[t]
                t=routes[t]['emitted_target']
            require('$' not in v or (preflight and r['id']==2225 and v.count('$')==1 and '$200,000' in v),k+' placeholder')
            decoded=v if lang=='zh' else v.replace(r'\"','"').replace(r'\n','\n')
            require(decoded==views[k][lang],k+' resolved mismatch '+lang)
    require(sum(r['target_mode']=='锁定原链' for r in routes.values())==7,'pinned')
    return written

def render(version):
    lock,routes,views,names,amendments=materialize(version)
    members,orig,words,targets=base_files()
    preflight=not version.startswith('rc')
    zh,en=values(routes,views,words,preflight)
    out=render_books(orig,zh,en,routes,names)
    writes=validate(out,orig,routes,views,names,targets,preflight)
    if version=='rc02':
        out[UI]=ui_edit(out[UI])
    root=BASE+'/'
    for path in orig:
        del members[root+path]
    members.update({root+k:b for k,b in out.items()})
    require(len(members)==99,'ZIP inventory')
    raw=encode_unified_zip(members)
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        require(len(z.namelist())==len(members) and set(z.namelist())==members.keys()
                and all(z.read(n)==data for n,data in members.items()),'zip drift')
    current={lang:len(set(v[lang]for v in views.values()))for lang in LANG}
    for k,r in routes.items():
        r.update(script_writes=writes[k],release_approved=False,
                 old_risk_review_required=r['active'] and not r['source_in_diagnostic'])
    table=b''.join(j(r)for r in routes.values())
    counts=dict(routes=len(routes),active=len(views),active_body_ids=len({r['id'] for r in routes.values() if r['active']}),
                distinct_text=current,aliases=sum(bool(r['emitted_target']) for r in routes.values())-len(PREFIXES),
                mixed=len(PREFIXES),original_links_followed=7,paused=47,withdrawn=11,script_keys=len(writes),assignments=sum(writes.values()),
                advisors=sum(r['active'] and r['advisor'] for r in routes.values()),
                previous=Counter(r['source_status'] for r in routes.values() if r['active']))
    summary=dict(version=version,zip=BASE+'.zip',sha256=sha(raw),base_sha256=lock['base'],test_only=True,
                 preflight=preflight,game_verified=False,release_approved=False,source=LOCK,
                 amendments=dict(amendments),links_sha=LINKS,counts=counts,keys_sha=sha(table),
                 files={n:sha(b) for n,b in sorted(members.items())},
                 removed=[EMPTY],unchanged=sum(out.get(n)==v for n,v in orig.items())+3)
    if version=='rc02':
        summary['interface_update']=dict(path=UI,keys=UI_KEYS,old=UI_OLD,new=UI_NEW,
                                         from_zip='06ef0e68576be73c433c0e5a54648d2d7a4b4162537ceca47801e80279051f91')
    files={BASE+'.zip':raw,'keys.jsonl':table,'manifest.json':j(summary)}
    files['links.jsonl']=(SRC/'links.jsonl').read_bytes()
    files.update({'payload/'+k:v for k,v in out.items()})
    return files,summary

def check_origins(vanilla, routes, names):
    """Cover loose files and archived DLC. Only seven explicit name overrides are intended."""
    expected=PREFIXES | {VANILLA_NAME:'Dimitrana Ivanova',NAME:names[NAME]['before']}
    wanted={k.casefold() for k in (*routes, *expected)}
    seen={}
    counts=Counter()
    def scan(source, data):
        for line in data.decode('utf-8-sig').splitlines():
            token=re.match(r'\s*([\w.-]+):',line)
            if not token or token[1].casefold() not in wanted:
                continue
            m=ENTRY.fullmatch(line)
            require(m and m[1] not in seen and m[1] in expected and m[2]==expected[m[1]],
                    f'Unexpected English key or changed title in {source} {token[1]}')
            seen[m[1]]=m[2]

    for folder in (vanilla/'localisation',vanilla/'dlc'):
        require(folder.is_dir(),'missing vanilla folder '+folder.name)
        for p in folder.rglob('*_l_english.yml',case_sensitive=False):
            scan(p.name,p.read_bytes())
            counts['loose']+=1
    for p in (vanilla/'dlc').rglob('*.zip',case_sensitive=False):
        with zipfile.ZipFile(p) as z:
            counts['archives']+=1
            for item in z.infolist():
                if item.filename.casefold().endswith('_l_english.yml'):
                    scan(item.filename,z.read(item))
                    counts['compressed']+=1
    require(seen==expected,'missing vanilla names '+str(sorted(expected.keys()-seen.keys())))
    print('vanilla English',dict(counts),'name matches',len(seen))

def emit(version,apply=False,verify=False,vanilla=False):
    require(not (apply and verify),'mode')
    ref=find_vanilla_reference() if vanilla else None
    if vanilla:
        require((apply or verify) and ref is not None,'need vanilla path and --apply or --verify')
        check_origins(ref,index(rows(SRC/'routes.jsonl'),'key'),index(rows(SRC/'names.jsonl'),'key'))
    files,summary=render(version)
    dest=LAB/version
    check_path(ROOT,LAB)
    if apply:
        dest.mkdir(parents=True,exist_ok=False)
        for name,data in files.items():
            p=dest/name
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb')as stream:
                stream.write(data)
    if verify or apply:
        check_path(ROOT,dest)
        actual={f.relative_to(dest).as_posix() for f in dest.rglob('*') if f.is_file()}
        require(actual==files.keys(),'extra or missing output')
        for name,data in files.items():
            check_path(ROOT,dest/name)
            require((dest/name).read_bytes()==data,'output mismatch '+name)
        review=plan(ROOT,dest/'payload',vanilla=ref)
        require(review['vanilla_checked']==vanilla,'vanilla scope')
        require(review['proposed_files']==96 and not review['approval'],'proposal')
        print('plan',review['counts'],'vanilla',review['vanilla_checked'])
    print(version,summary['sha256'],summary['counts'])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('version',choices=VERSIONS)
    p.add_argument('--apply',action='store_true')
    p.add_argument('--verify',action='store_true')
    p.add_argument('--check-vanilla',action='store_true')
    a=p.parse_args()
    emit(a.version,a.apply,a.verify,a.check_vanilla)

if __name__=='__main__':
    main()
