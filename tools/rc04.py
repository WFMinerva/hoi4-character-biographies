"""Rebuild the bilingual test candidate from the frozen RC03 and a reviewed delta."""
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import unicodedata
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'build/receipt-pack/rc03'
OUT = ROOT / 'build/rc04'
SOURCE = ROOT / 'workbench/rc04'
ZIP = 'china_bio_v2.0.zip'
TESTED_ZIP_SHA = '1feba1a2c36c0a01e4c18bb08663daedb545c837441020eb8af6e593354446f8'
TESTED_MANIFEST_SHA = '53f295477bab641d937c216c6f49ff5976bf53f4d1b081c42dfbffaf9c79bffa'
PINS = {
    ZIP: 'c8280dbdd39b18d9cceff9410d9709b8d4bddb7880228902b2158e41a6d4dea6',
    'manifest.json': '09b3c8c5cc37d51a251959d3d20e6ec180c4d885bef53e283cc8b9054c3bd21c',
    'keys.jsonl': 'f92c10bafc08a5ad10221d204eb75ba992542346ab200f6057cb376c0cff366e',
    'display.jsonl': '19ca64a68fea63716a15161eef0f025678fc03dc2652e5628ab800be074ec20a',
}
RESTORE = {'CBIO_KAL_im_badmayev_desc': None,
           'KAL_im_badmayev_desc': 'CBIO_KAL_im_badmayev_desc',
           'CBIO_CUB_eugenio_molinet_castro_desc': None,
           'CUB_eugenio_molinet_castro_desc': 'CBIO_CUB_eugenio_molinet_castro_desc',
           'CBIO_NZL_w_a_veitch_milne_desc': None,
           'NZL_w_a_veitch_milne_desc': 'CBIO_NZL_w_a_veitch_milne_desc',
           'CBIO_HOI120_christiaan_du_toit_desc': None,
           'SAF_c_de_weenburg_du_toit_desc': 'CBIO_HOI120_christiaan_du_toit_desc'}
MAIN = 'china_bio_v2.0/common/on_actions/cbx45_biographies.txt'
ENTRY = re.compile(r'\s*([A-Za-z0-9_.-]+):\d*\s+"((?:[^"\\]|\\["n])*)"\s*(?:#.*)?')
LANG = ('zh', 'en')
GLYPHS = {'en': str.maketrans('Șșțạảấầậếễố','Şşţaaâââêêô'), 'zh': str.maketrans('Čř','Cr')}
ICON = '£GFX_cbio_m020_04e8_texticon£'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(x):
    return hashlib.sha256(x.encode() if isinstance(x, str) else x).hexdigest()


def read(path, pin=None):
    data = path.read_bytes()
    require(not pin or sha(data) == pin, 'input drift ' + path.name)
    return data.decode('utf-8-sig')


def rows(path, pin=None):
    return [json.loads(x) for x in read(path, pin).splitlines()]


def dump(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()


def stream(data):
    return ''.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) + '\n' for x in data).encode()


def index(items):
    indexed = {r['key']:r for r in items}
    require(len(indexed) == len(items), 'duplicate key')
    return indexed


def packed(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for n, b in sorted(files.items()):
            info = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, b, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buf.getvalue()


def unpack(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(len(z.namelist()) == len(set(n.casefold() for n in z.namelist())), 'ZIP collision')
        return {n:z.read(n) for n in z.namelist()}


def decode(s):
    return s.replace('\\"','"').replace('\\n','\n')


def escape(s):
    return s.replace('"','\\"').replace('\n','\\n')


def body(s, l):
    return escape(s) if l == 'zh' else s


def display(i, l, text):
    val = text.translate(GLYPHS[l])
    if i == 998:
        val = val.replace('ṣarrāf', 'sarrāf')
    if i == 2295 and l == 'zh':
        val = val.replace('Ion C. Inculeţ','Ion C. Inculet')
    if i == 2601 and l == 'en':
        val = val.replace('Osamu Shimomura (下村治)', 'Osamu Shimomura')
    if i == 3325 and l == 'zh':
        require(val.count('Өлзийтийн Бадрах') == 1, 'M020')
        val = val.replace('Өлзийтийн Бадрах', ICON+'лзийтийн Бадрах')
    return val


def entries(files):
    books = {l:{} for l in LANG}
    for n, buf in files.items():
        if not n.endswith('.yml'):
            continue
        l = 'zh' if '/simp_chinese/' in n else 'en'
        lines = buf.decode('utf-8').splitlines(keepends=True)
        require(lines[0].rstrip() == '\ufeffl_' + ('simp_chinese' if l=='zh' else 'english') + ':', n)
        for pos, line in enumerate(lines[1:],1):
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            m = ENTRY.fullmatch(line)
            require(m and m[1] not in books[l] and m[2].strip(), f'bad localisation {n}:{pos+1}')
            books[l][m[1]] = (n, pos, m[2])
    return books


def route(key, targets):
    chain = []
    while key is not None:
        require(key in targets and key not in chain, 'invalid reference '+key)
        chain.append(key)
        key = targets[key]
    return chain


def scripts(files):
    counts = Counter()
    for n, buf in files.items():
        if '/on_actions/' not in n:
            continue
        s = buf.decode('utf-8-sig')
        depth = 0
        for token in re.findall(r'[{}]', s):
            depth += 1 if token == '{' else -1
            require(depth >= 0, n)
        require(depth == 0, n)
        counts.update(re.findall(r'\b(?:set_leader_description|desc)\s*=\s*"?([\w.-]+)', s))
    return counts


def parent():
    raw = (BASE/ZIP).read_bytes()
    require(sha(raw)==PINS[ZIP], 'wrong RC03')
    files = unpack(raw)
    manifest = json.loads(read(BASE/'manifest.json', PINS['manifest.json']))
    require({k:sha(v) for k,v in files.items()} == manifest['files'], 'member list')
    keys = index(rows(BASE/'keys.jsonl', PINS['keys.jsonl']))
    books = entries(files)
    targets = {k:r['emitted_target'] for k,r in keys.items() if r['active']}
    require(len(keys)==7608 and len(targets)==7550, 'RC03 count')
    require(scripts(files) == Counter({k:r['script_writes'] for k,r in keys.items()}),'RC03 scripts')
    prior = rows(BASE/'display.jsonl', PINS['display.jsonl'])
    originals = {(r['language'],r['key']):decode(r['original']) for r in prior if 'original' in r}
    masters = {}
    for k in targets:
        end = route(k,targets)[-1]
        masters[k] = {}
        for l in LANG:
            raw = books[l][end][2]
            require(sha(books[l][k][2]) == keys[k][l+'_value_sha'], 'raw '+k)
            require(sha(body(decode(raw), l)) == keys[k][l+'_sha'], 'body '+k)
            val = originals.get((l,end),decode(raw))
            require(display(keys[k]['id'],l,val) == decode(raw), 'prior glyph '+k)
            masters[k][l] = val
    return files, keys, books, masters


def norm(s):
    return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).casefold())


def validate(groups, keys, prior, lock):
    require(lock['parent']==PINS and lock['master_sha']==sha(stream(groups)), 'source checksum')
    require(len({r['id'] for r in groups})==len(groups),'duplicate article')
    lookup = {}
    bad = []
    for l,(pos,size,digest) in lock['guard'].items():
        old = norm(prior[next(k for k,t in keys.items() if t['id']==5)][l])
        cut = old[pos:pos+size]
        require(len(cut)>15 and sha(cut)==digest, 'old text control')
        bad.append(cut)
    require(len(set(bad))==2,'both guards required')
    for a in groups:
        i, act, val = a['id'],a['action'],a['master']
        require(a['keys'] and act in ('hold','remove','use'), 'unknown action')
        for k in a['keys']:
            require(k not in lookup and keys[k]['id']==i, 'source key '+k)
            lookup[k]=a
        if act!='use':
            require(val is None, 'inactive text')
            continue
        for l in LANG:
            s = val[l]
            require(s.strip() and not re.search(r'[\\§£$\[\]{}<>\r#\x00-\x09\x0b-\x1f\ufffd\ufeff]',s), 'control '+str(i))
            require((i==1504 and s.count('\n')==2 and '\n\n' in s) or (i!=1504 and '\n' not in s),'line breaks '+str(i))
            require(not re.search(r'(?i)https?://|[a-z]:[/\\]|@[\w.-]+|\.jsonl\b|人工复核|待核实|校对说明|manual review',s), 'internal '+str(i))
            clean = norm(s)
            require(not any(x in clean for x in bad), 'old text '+str(i))
            require(decode(escape(s))==s, 'escaping')
    restored = set(lookup)-set(prior)
    require(restored==set(RESTORE) if lock['locked'] else restored in (set(),set(RESTORE)), 'restore scope')
    require(set(prior)<=set(lookup), 'incomplete')
    for k in restored:
        require(lookup[k]['source']=='restore' and keys[k]['source_target']==RESTORE[k] and
                not keys[k]['script_writes'] and lookup[k]['action']=='use','bad restore')
    for k,r in keys.items():
        if r['id']==5:
            require(lookup[k]['source']=='decisions' and lookup[k]['action']=='use', '5')
    return lookup,bad


def revise(files, keys, books, active, targets):
    new = dict(files)
    lines = {n:raw.decode('utf8').splitlines(keepends=True) for n,raw in files.items() if n.endswith('.yml')}
    for l in LANG:
        for k,r in keys.items():
            if not r['active']:
                continue
            n,pos,old = books[l][k]
            if k not in active:
                lines[n][pos]=''
            elif not targets[k]:
                text = escape(display(r['id'],l,active[k]['master'][l]))
                line = lines[n][pos]
                start,end = ENTRY.fullmatch(line).span(2)
                lines[n][pos] = line[:start]+text+line[end:]
        for k,t in RESTORE.items():
            if k not in active:
                continue
            i = keys[k]['id']
            # The adjacent record has the same original source file for each role.
            match = next(x for x,v in keys.items() if v['id']==i-1 and bool(v['emitted_target'])==bool(t))
            n = books[l][match][0]
            raw = '$'+t+'$' if t else escape(display(i,l,active[k]['master'][l]))
            require(lines[n][-1].endswith('\n'), 'end of '+n)
            lines[n].append(f' {k}:0 "{raw}"\n')
    for n,seq in lines.items():
        new[n]=''.join(seq).encode()
    seq = files[MAIN].splitlines(keepends=True)
    block = b''.join(seq[2866:2881])
    require(sha(block)=='71b052269b7aa0f636d9470765a82abd3499799c8290015cfef408fca72a2a0c',
            'COS block')
    require('CBIO_COS_lisandro_barillas_desc' not in active,'386 scope')
    if 'CBIO_KAL_im_badmayev_desc' in active:
        block = b"""if = { limit = { has_character = KAL_im_badmayev }
    if = { limit = { has_government = communism has_country_leader_ideology = leninism }
     if = { limit = { has_country_leader = { character = KAL_im_badmayev ruling_only = yes } KAL_im_badmayev = { is_character = KAL_im_badmayev owner = { tag = KAL } has_ideology = leninism } }
      set_country_leader_description = { desc = "CBIO_KAL_im_badmayev_desc" }
     }
    }
}
"""
        require(sha(block)=='16e0747ebd83737f4a59cb64a0a48b04026fa386d7286f7955a7693b96172ebb', 'KAL')
        require(b'tag = KAL original_tag = KAL' in seq[7122] and b'KAL_nikolai_tundutov' in seq[7123], 'KAL position')
        seq.insert(7123,block)
    new[MAIN] = b''.join(seq[:2866]+seq[2881:])
    return new


def build(original, groups, lock):
    files, keys, books, prior = original
    lookup, bad = validate(groups,keys,prior,lock)
    active = {k:v for k,v in lookup.items() if v['action']=='use'}
    targets = {k:RESTORE[k] if k in RESTORE else keys[k]['emitted_target'] for k in active}
    for k in targets:
        end = route(k,targets)[-1]
        require(active[end] is active[k], 'cross-person '+k)
    changes = revise(files,keys,books,active,targets)
    package = packed(changes)
    actual = unpack(package)
    require(changes==actual and files.keys()==actual.keys(),'archive')
    for n,raw in actual.items():
        if not n.endswith('.yml') and n!=MAIN:
            require(raw==files[n],n)
        if n.endswith('.yml'):
            text = norm(raw.decode('utf-8-sig'))
            require(not any(x in text for x in bad), 'forbidden '+n)
    parsed = entries(actual)
    writes = scripts(actual)
    expected = scripts(files)
    require(expected.pop('CBIO_COS_lisandro_barillas_desc')==2,'COS')
    if RESTORE.keys()<=active.keys():
        expected['CBIO_KAL_im_badmayev_desc']=1
    require(writes==expected and writes.keys()<=active.keys(), 'script mismatch')
    for l in LANG:
        require(parsed[l].keys() & keys.keys() == active.keys(), 'coverage '+l)
        require({k:(n,s) for k,(n,_,s) in parsed[l].items() if k not in keys}==
                {k:(n,s) for k,(n,_,s) in books[l].items() if k not in keys}, 'names/rules '+l)
    records, articles, glyphs = [], {}, []
    texts = defaultdict(set)
    mixed, links, hops = 0,0,0
    for k,r in keys.items():
        i = r['id']
        item = articles.setdefault(i,dict(id=i,keys=[],active_keys=[],inactive_keys=[],source=None,
                                           script_writes=0,release_approved=False))
        item['keys'].append(k)
        a = lookup.get(k)
        enabled = k in active
        action = a['action'] if a else ('remove' if r['operation']=='撤下' else 'hold')
        item['active_keys' if enabled else 'inactive_keys'].append(k)
        item['script_writes']+=writes[k]
        if a:
            item['source']=a['source']
        row = dict(r, active=enabled, emitted_target=targets.get(k), script_writes=writes[k],
                   rc03_active=r['active'], rc03_operation=r['operation'], source_group=a['source'] if a else 'RC03',
                   action=action, master_sha={}, changed={}, release_approved=False)
        if a and a['source']!='RC03':
            row['operation'] = {'hold':'暂停挂接','remove':'撤下','use':'原转引' if targets.get(k) else '改正文'}[action]
            row['body_ref'] = f'rc04/{i}' if enabled else None
            row['target'] = targets.get(k)
            row['target_mode'] = ('转引' if targets.get(k) else '正文') if enabled else '停用'
            row['scope'] = {'use':'改','hold':'暂缓','remove':'撤'}[action]
        records.append(row)
        if not enabled:
            for l in LANG:
                row[l+'_sha']=row[l+'_value_sha']=None
            continue
        chain = route(k,targets)
        row['chain']=chain
        end = chain[-1]
        if len(chain)>1:
            hops+=int(len(chain)>2)
            if parsed['en'][k][2].startswith('$'+targets[k]+'$'):
                links+=1
            else:
                mixed+=1
        for l in LANG:
            n, pos, raw = parsed[l][k]
            master = a['master'][l]
            view = display(i,l,master)
            if targets[k]:
                alias = '$'+targets[k]+'$'
                require(raw.endswith(alias) and raw==(alias if k in RESTORE else books[l][k][2]), 'alias '+k)
            require(parsed[l][end][2]==escape(view), 'round trip '+k)
            row[l+'_sha']=sha(body(view,l))
            row[l+'_value_sha']=sha(raw)
            row['master_sha'][l]=sha(body(master,l))
            row['changed'][l]=row[l+'_sha']!=r[l+'_sha']
            item[l+'_sha']=row[l+'_sha']
            item['master_sha']=row['master_sha']
            texts[l,row[l+'_sha']].add(i)
            if master!=view:
                glyphs.append(dict(id=i,language=l,key=k,terminal=end,source_sha=row['master_sha'][l],
                                   display_sha=row[l+'_sha'],member=n,line=pos+1,original=body(master,l),display=body(view,l)))
    require(len(articles)==3755 and mixed==6 and hops==6,'accounting')
    for l in LANG:
        pairs = sorted(sorted(s) for (lang,h),s in texts.items() if lang==l and len(s)>1)
        require(pairs==[[801,3733],[1979,1982]], 'duplicate texts '+str(pairs[:10]))
    result = {ZIP:package,'keys.jsonl':stream(records),'articles.jsonl':stream(articles.values()),
              'display.jsonl':stream(glyphs)}
    counts = dict(routes=len(records),active=len(active),active_body_ids=sum(bool(a['active_keys']) for a in articles.values()),
                  distinct_text={l:sum(lang==l for lang,_ in texts) for l in LANG},aliases=links,mixed=mixed,
                  paused=sum(r['action']=='hold' for r in records),withdrawn=sum(r['action']=='remove' for r in records),
                  script_keys=len(writes),assignments=writes.total(),advisors=sum(keys[k]['advisor'] for k in active),
                  restored=len(active.keys()-prior.keys()),disabled=len(prior.keys()-active.keys()),
                  changed={l:sum(r['changed'].get(l,False) for r in records) for l in LANG},
                  two_hop=hops,display=len(glyphs))
    result['manifest.json']=dump(dict(version='rc04',zip=ZIP,sha256=sha(package),base_sha256=PINS[ZIP],
            test_only=True,game_verified=False,release_approved=False,source=sha(dump(lock)),counts=counts,
            keys_sha=sha(result['keys.jsonl']),articles_sha=sha(result['articles.jsonl']),
            display_sha=sha(result['display.jsonl']),files={n:sha(b) for n,b in actual.items()},
            changed_from_parent=[n for n,b in actual.items() if files[n]!=b]))
    return result


def rebuild():
    lock = json.loads(read(SOURCE/'source.json'))
    require(lock['locked'] and sha(dump(lock['groups']))=='69cc7c84c362ee235e5c649af8f8526e182c36de391e4253ca42ce62527dd583',
            'unapproved input')
    groups = rows(SOURCE/'master.jsonl',lock['master_sha'])
    result = build(parent(),groups,lock)
    require(sha(result[ZIP]) == TESTED_ZIP_SHA, 'RC04 differs from the tested archive')
    require(sha(result['manifest.json']) == TESTED_MANIFEST_SHA, 'RC04 manifest drift')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--apply',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=p.parse_args()
    result=rebuild()
    dest=OUT/'rc04'
    if args.apply:
        dest.mkdir(parents=True,exist_ok=False)
        for n,b in result.items():
            (dest/n).write_bytes(b)
    if args.verify:
        for n,b in result.items():
            require((dest/n).read_bytes()==b,'rebuild mismatch '+n)
    print(sha(result[ZIP]),json.loads(result['manifest.json'])['counts'])


if __name__=='__main__':
    main()
