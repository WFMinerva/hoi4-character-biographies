"""Local read-only editorial import. Export only the de-identified candidate source."""
import argparse
import json
import re
from pathlib import Path
from rc04 import (PINS, OUT, ZIP, RESTORE, LANG, parent, rows, read, sha, stream, dump,
                  require, index, route, body, decode, display, Counter, defaultdict)

Y_PIN = 'ab2ea547546e8a20adb22d9384d5b9a15600bd1ab5a52061eac9b063b2e16da5'
D_PIN = '439cd1cb1a94428569de9d8b3513e67e4c264304c8a7181ecaf2b62a3b4e36c8'
R_PIN = '7515bf0df32fb5e25a94935a21f7759bd56c179497861d1d288c843938c8040b'
REVISION = {71,77,89,96,150,227,410,423,659,811,929,943,961,1088,1154,1162,1173,
            1192,1194,1277,1278,1333,1371,1649,1683,1698,1900,1999,2159,2176,
            2239,2266,2295,2377,2407,2409,2588,2680,2723,2725,2732,2814,2908,
            2938,3182,3421,3637,1476,1481,1491,1507,1511,1570,3250,3260,3302,
            3317,3320,3343}
QUALITY = {887,950,1575,1578,2211,2881,2891,3259,3286,3376,3726}


def replay(a, l):
    s = a['before'][l]
    spans = []
    for p in a['patch']:
        require(p['lang'] in LANG, 'unknown language')
        if p['lang'] != l:
            continue
        old = p['old']
        require(old and s.count(old)==1, 'patch position '+a['key'])
        start = s.index(old)
        spans.append((start, start+len(old), p['new']))
    edge = len(s)
    for start, end, val in sorted(spans, reverse=True):
        require(end <= edge, 'overlap '+a['key'])
        s, edge = s[:start] + val + s[end:], start
    require(s == a['after'][l] and sha(s)==a['after_sha'][l], 'patch result '+a['key'])
    return len(spans)


def load_y(y, keys, base):
    h = y/'汇合'
    f = json.loads(read(h/'汇总.json', Y_PIN))
    require(not f['failures'] and len(f['inputs'])==49 and len(f['sha256'])==24, 'audit scope')
    for n, meta in f['inputs'].items():
        read(y/n/'review.jsonl', meta['sha256'])
    for n, pin in f['sha256'].items():
        read(h/n,pin)
    original = f['original']
    require([original[n] for n in ('archive','keys','manifest')]==[PINS[ZIP],PINS['keys.jsonl'],PINS['manifest.json']], 'wrong baseline')
    book = rows(y/'底表/book.jsonl',original['book'])
    require([r['id'] for r in book]==list(range(1,3756)), 'book order')
    full = rows(h/'全书.jsonl')
    fifth = next(x for x in full if x['id']==5)
    rejected = {p['lang']:p['old'] for p in fifth['candidate_patch'] if not p['new']}
    require(len(rejected)==2 and len(fifth['keys'])==2, 'guard')
    table = index(rows(h/'逐键.jsonl'))
    edits = index(rows(h/'工程逐键改稿.jsonl'))
    targets = {k:r['emitted_target'] if r['active'] else None for k,r in keys.items()}
    require(list(table)==list(keys) and len(edits)==6431, 'Y key count')
    require(set(edits)=={k for k,r in table.items() if r['was_live'] and r['action'] in ('改','暂缓','撤')}, 'edits')
    stats = Counter()
    merged = {}
    quoted = set()
    for line,(k,r) in enumerate(keys.items(),1):
        t, a, i = table[k], edits.get(k), r['id']
        require((t['line'],t['id'],t['was_live'],t['script_writes'])==
                (line,i,r['active'],r['script_writes']), 'Y routing '+k)
        require(t['chain']==route(k,targets), 'Y chain '+k)
        if not r['active']:
            continue
        if a:
            require(all(a[x]==t[x] for x in ('line','id','action','script_writes','chain')), 'Y record '+k)
            for l in LANG:
                require(sha(a['before'][l])==a['before_sha'][l]==r[l+'_sha'], 'before '+k)
                require(decode(a['original'][l])==base[k][l], 'original '+k)
        if not t['kept']:
            require(a and a['after'] is None and not a['patch'], 'unhook '+k)
            merged[k] = ('Y', 'hold' if t['action']=='暂缓' else 'remove', None)
            continue
        if not a:
            require(all(t[l]==r[l+'_sha'] for l in LANG), 'unchanged '+k)
            merged[k] = ('RC03', 'use', base[k])
            continue
        val = {}
        for l in LANG:
            stats[l] += replay(a,l)
            require(a['after_sha'][l]==t[l], 'after '+k)
            master = a['master'][l]
            if master is None:
                require(i==1215 and l=='en' and a['after'][l].count('Constanţa')==2, 'ambiguous '+k)
                master = a['after'][l].replace('Constanţa','Constanța')
            if l=='zh' and re.search(r'(?<!\\)"',master):
                quoted.add(i)
            val[l] = decode(master)
        merged[k] = ('Y','use',val)
    require(len(quoted)==13, 'ZH quote scope')
    print('Y',len(table),len(edits),dict(stats),'quote ids',sorted(quoted))
    return merged, rejected, stats


def load_z(y, z, keys, pins):
    d = y/'亲审/重筛-1229'
    read(d/'本人裁决.json',R_PIN)
    records = json.loads(read(d/'分流.json',D_PIN))['records']
    groups = {'decisions':{r['id'] for r in records if r['route']!='暂缓补证'}|{717},
              'revision':REVISION,'evidence':{3146,3267,3338,3342},'quality':QUALITY}
    paths = {g:z/g/'final.jsonl' for g in groups}
    restore = z/'revision/restore.jsonl'
    if ('restore' in pins if pins is not None else restore.exists()):
        paths['restore'] = restore
    require(pins is None or set(pins)==set(paths), 'lock groups')
    zdata, hashes = {}, {}
    for g,p in paths.items():
        pin = pins[g] if pins is not None else sha(p.read_bytes())
        require(re.fullmatch('[a-f0-9]{64}',pin),'pin '+g)
        data = index(rows(p,pin))
        expected = set(RESTORE) if g=='restore' else {k for k,r in keys.items() if r['active'] and r['id'] in groups[g]}
        require(set(data)==expected and not data.keys() & zdata.keys(), 'Z scope '+g+' '+str(sorted(set(data)^expected)[:4]))
        for k,a in data.items():
            i = keys[k]['id']
            require(i==a['id'] and a['action'] in ('use','hold','remove') and a['reason'] and isinstance(a['refs'],list), 'Z row '+k)
            if g=='restore':
                require(i in (961,1900,2266,2725) and not keys[k]['active'] and keys[k]['source_target']==RESTORE[k] and a['action']=='use',k)
            use = a['action']=='use'
            require(all(isinstance(a[l],str) and bool(a[l].strip())==use for l in LANG), 'Z body '+k)
            zdata[k] = (g, a['action'], {l:decode(a[l]) for l in LANG} if use else None)
        hashes[g] = pin
        print(g,len({r['id'] for r in data.values()}),len(data),Counter(a['action'] for a in data.values()),pin)
    return zdata,hashes


def prepare(y, z, pins):
    from rc04 import norm, build
    original = parent()
    _, keys, _, base = original
    data, reject, stats = load_y(y, keys, base)
    updates, hashes = load_z(y, z, keys, pins)
    data.update(updates)
    groups = {}
    for k,r in keys.items():
        if k not in data:
            require(not r['active'], 'missing '+k)
            continue
        g,act,val = data[k]
        i = r['id']
        item = groups.setdefault(i,dict(id=i,keys=[],source=g,action=act,master=val))
        require((item['source'],item['action'],item['master'])==(g,act,val), 'same-id divergence '+str(i))
        item['keys'].append(k)
    blocked = {}
    for l,cut in reject.items():
        part = norm(cut.split(',' if l=='zh' else '. ')[0])
        old = norm(base[groups[5]['keys'][0]][l])
        require(len(part)>15 and old.count(part)==1, 'negative control')
        blocked[l] = [old.index(part),len(part),sha(part)]
    payload = stream(groups.values())
    lock = dict(parent=PINS,summary=Y_PIN,routing=D_PIN,decisions=R_PIN,groups=hashes,
                patches=dict(stats),guard=blocked,master_sha=sha(payload),locked=pins is not None)
    files = {'master.jsonl':payload, 'source.json':dump(lock)}
    out = build(original, list(groups.values()), lock)
    return files, out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('--lock',type=Path)
    p.add_argument('--apply',action='store_true',help='export new source under build/rc04/imported')
    args = p.parse_args()
    pins = json.loads(read(args.lock)) if args.lock else None
    require(not args.apply or pins is not None, 'missing approval digests')
    files, out = prepare(args.root/'Y-发行前审计',args.root/'Z-双语终稿',pins)
    print('test only',sha(out[ZIP]),json.loads(out['manifest.json'])['counts'])
    if args.apply:
        dest = OUT/'imported'
        dest.mkdir(parents=True,exist_ok=False)
        for n,b in files.items():
            (dest/n).write_bytes(b)


if __name__=='__main__':
    main()
