"""Apply the approved rendering exceptions after the frozen bilingual build."""
import argparse
import io
import zipfile
import receipt_pack as p
from receipt_fonts import chained
from receipt_import import decode, h, j

RC02='3331dc334862fe79226a49af5485b719c7ed531319d5b92efe399fabe8940955'
SOURCE='Șșțạảấầậếễố'
DEST='Şşţaaâââêêô'
EN=dict(zip(SOURCE,DEST,strict=True))
JA='Osamu Shimomura (下村治) was an economist'
JA_DISPLAY='Osamu Shimomura was an economist'
ZH={'Č':'C','ř':'r'}
M020='MON_olziytrygyn_badrak_desc'
ICON='£GFX_cbio_m020_04e8_texticon£'
ART={'gfx/texticons/cbio_m020_04e8.dds':'7c52ed2a2e58d4dab7372b968b242f7506d586df81994fc0028f5a463fd7434c',
     'interface/cbio_m020_04e8.gfx':'10dc3df798149792d92b5737443aff6021ad6c507067fb087c65a285da4aae28'}
TARGET='rc03'
ARCHIVE=p.BASE+'.zip'
EXPECTED={'en':(22,39,21),'zh':(25,25,12)}

def display(language,r,value):
    if language=='en':
        text=value.translate(str.maketrans(EN))
        if r['id']==2601:
            p.require(r['key']=='CBIO_JAP_osamu_shimomura_desc' and value.count(JA)==1,'L005')
            text=text.replace(JA,JA_DISPLAY)
        return text
    if r['key']==M020:
        p.require('蒙古语：Өлзийтийн Бадрах' in value and 'M020' in r['cases'],'M020')
        p.require(value.count('Ө')==1 and '£' not in value,'M020 uniqueness')
        return value.replace('Ө',ICON)
    return value.translate(str.maketrans(ZH))

def rewrite(name,raw,routes,delta):
    lang='en' if name.endswith('_l_english.yml') else 'zh'
    lines=raw.decode('utf-8-sig').splitlines(keepends=True)
    for i,line in enumerate(lines):
        m=p.ENTRY.fullmatch(line)
        if not m or m[1] not in routes:
            continue
        key,before=m[1],m[2]
        r=routes[key]
        p.require(r['active'] and h(before)==r[lang+'_value_sha'],'old key '+key)
        if r['emitted_target']:
            continue
        after=display(lang,r,before)
        if before!=after:
            p.require((lang,key) not in delta and r['active'] and '$' not in after,key)
            delta[lang,key]=dict(member=name,line=i+1,original=before,display=after)
            lines[i]=line[:m.start(2)]+after+line[m.end(2):]
    return ''.join(lines).encode('utf-8-sig')

def decoded(lang,raw):
    return raw if lang=='zh' else raw.replace(r'\"','"').replace(r'\n','\n')

def verify_changes(previous,current,routes,delta):
    changes=[]
    counts={}
    for lang in p.LANG:
        book=current[lang]
        old=previous[lang]
        p.require(old.keys()==book.keys(),'word set '+lang)
        p.require({k for k in book if book[k]!=old[k]}=={k for a,k in delta if a==lang},'changed words')
        affected=[]
        for key,r in routes.items():
            if not r['active']:
                p.require(key not in book,'inactive '+key)
                continue
            end=chained(routes,r)
            source=decoded(lang,old[end])
            now=decoded(lang,book[end])
            p.require(h(source)==r[lang+'_sha'],key+' old body')
            if source==now:
                continue
            p.require((lang,end) in delta and display(lang,routes[end],source)==now,'mapping '+key)
            if end!=key:
                p.require(book[key]==old[key],'changed alias '+key)
            affected.append(dict(id=r['id'],language=lang,key=key,terminal=end,
                                 source_sha=h(source),display_sha=h(now),
                                 **(delta[lang,end] if key==end else {})))
            r[lang+'_source_sha']=r[lang+'_sha']
            r[lang+'_sha']=h(now)
            r[lang+'_value_sha']=h(book[key])
            r['adjustments'].append('显示字形-'+lang)
        n=sum(a['key']==a['terminal'] for a in affected)
        ids={a['id'] for a in affected}
        p.require((n,len(affected),len(ids))==EXPECTED[lang],lang+' scope')
        if lang=='en':
            p.require(not set(SOURCE+'下村治').intersection(''.join(book.values())),'unsupported English')
            p.require(sum(a['id']==2601 for a in affected)==2,'2601')
        counts[lang]=dict(direct=n,keys=len(affected),ids=sorted(ids))
        changes.extend(affected)
    p.require(current['zh'][M020].replace(ICON,'Ө')==previous['zh'][M020] and
              ICON+'лзийтийн Бадрах' in current['zh'][M020] and
              sum(s.count(ICON)for s in current['zh'].values())==1,'M020 changed')
    return changes,counts

def render():
    receipt=decode(p.fixed(p.SRC/'display/acceptance.json',
                            '3b76fef348aa07464058d3125546b4d606fa76e53dc54821fd826fd0c69f5c5b'))
    p.fixed(p.SRC/'acceptance.json',receipt['source_authority_sha'])
    p.require(receipt['assets']==ART and receipt['english']==EN and receipt['chinese']==ZH and
              receipt['parent']==RC02 and receipt['inputs_sha']==p.LOCK,'wrong display authorization')
    files,m=p.render('rc02')
    p.require(m['sha256']==p.sha(files[ARCHIVE])==RC02,'unrecognized parent')
    routes=p.index([decode(line)for line in files['keys.jsonl'].splitlines()],'key')
    with zipfile.ZipFile(io.BytesIO(files[ARCHIVE])) as z:
        members={n:z.read(n)for n in z.namelist()}
    orig=dict(members)
    changes={}
    for name,raw in orig.items():
        if name.endswith('.yml'):
            members[name]=rewrite(name,raw,routes,changes)
    old,new=(p.extract({n.removeprefix(p.BASE+'/'):raw for n,raw in obj.items()
                       if n.endswith('.yml')}) for obj in (orig,members))
    records,counts=verify_changes(old,new,routes,changes)
    touched=sorted(n for n in members if orig[n]!=members[n])
    p.require(set(touched)=={v['member'] for v in changes.values()},'member drift')
    for name in touched:
        files['payload/'+name.removeprefix(p.BASE+'/')]=members[name]
    for rel,hv in ART.items():
        content=p.fixed(p.SRC/'display'/rel,hv)
        p.require(p.BASE+'/'+rel not in members,'asset collision')
        members[p.BASE+'/'+rel]=files['extras/'+rel]=content
    files[ARCHIVE]=p.encode_unified_zip(members)
    with zipfile.ZipFile(io.BytesIO(files[ARCHIVE])) as z:
        p.require(len(z.namelist())==101 and z.namelist()==sorted(members) and all(z.read(n)==a for n,a in members.items()),'zip')
    files['keys.jsonl']=b''.join(j(r)for r in routes.values())
    files['display.jsonl']=b''.join(map(j,records))
    m.update(version=TARGET,sha256=p.sha(files[ARCHIVE]),keys_sha=p.sha(files['keys.jsonl']),
             display_sha=p.sha(files['display.jsonl']),parent=RC02,display_counts=counts,
             changed_from_parent=touched,added_from_parent=ART,files={n:p.sha(b)for n,b in members.items()})
    original=p.base_files()[0]
    m['unchanged']=sum(original.get(n)==b for n,b in members.items())
    for lang in p.LANG:
        resolved={r[lang+'_sha']for r in routes.values() if r['active']}
        p.require(len(resolved)==m['counts']['distinct_text'][lang],lang+' display collision')
    files['manifest.json']=j(m)
    p.require(m['sha256']==receipt['zip_sha'] and m['keys_sha']==receipt['keys_sha'] and
              m['display_sha']==receipt['display_sha'] and p.sha(files['manifest.json'])==receipt['manifest_sha'],
              'candidate drift against approved scope')
    return files,m

def emit(apply=False,verify=False,vanilla=False):
    p.require(not(apply and verify),'mode')
    ref=p.find_vanilla_reference() if vanilla else None
    if vanilla:
        p.require(ref is not None and (apply or verify),'reference missing')
        from check_unified import check_vanilla
        check_vanilla(ART,ref)
        p.check_origins(ref,p.index(p.rows(p.SRC/'routes.jsonl'),'key'),p.index(p.rows(p.SRC/'names.jsonl'),'key'))
    files,m=render()
    dest=p.LAB/TARGET
    p.check_path(p.ROOT,dest)
    if apply:
        dest.mkdir(parents=True,exist_ok=False)
        for name,data in files.items():
            path=dest/name
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb')as f:
                f.write(data)
    if apply or verify:
        p.require({f.relative_to(dest).as_posix() for f in dest.rglob('*') if f.is_file()}==files.keys(),'inventory')
        for name,data in files.items():
            p.check_path(p.ROOT,dest/name)
            p.require((dest/name).read_bytes()==data,'output drift '+name)
        report=p.plan(p.ROOT,dest/'payload',vanilla=ref)
        p.require(report['vanilla_checked']==vanilla and report['proposed_files']==96 and not report['approval'],'plan')
        print('plan',report['counts'],'separate approved icon files',len(ART),'vanilla',vanilla)
    print(TARGET,m['sha256'],m['changed_from_parent'],m['display_counts'])

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--apply',action='store_true')
    a.add_argument('--verify',action='store_true')
    a.add_argument('--check-vanilla',action='store_true')
    opt=a.parse_args()
    emit(opt.apply,opt.verify,opt.check_vanilla)
