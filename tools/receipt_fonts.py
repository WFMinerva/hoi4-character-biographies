"""Test-only, read the original bitmap font indexes. No font data is redistributed."""
from collections import Counter
import argparse
import io
import json
import re
import zipfile
import receipt_pack as p
from receipt_import import rows

CHAINS={
    'en':{'ToolTip':['cg_16b','hoi_16tooltip3'],'panel':['hoi_18mbs','hoi_18mbs_cryllic']},
    'zh':{k:[f'chinese/{base}_{n}of4EX' for n in range(1,5)] for k,base in
          [('ToolTip','cg_18b'),('panel','hoi_18mbs')]}}
UI={'interface/core.gui':[74,83], 'interface/core.gfx':[[1182,1205],[1765,1789]],
    'interface/core_chinese.gfx':[[191,196],[417,431]]}

def chained(table,route):
    seen=set()
    while route['emitted_target']:
        key=route['emitted_target']
        p.require(key not in seen,key)
        seen.add(key)
        route=table[key]
    return route['key']

def fonts(ref):
    docs={n:(ref/n).read_bytes() for n in UI}
    lines=docs['interface/core.gui'].decode('utf8','replace').splitlines()
    p.require('ToolTip' in lines[74] and 'cg_16b' in lines[77],'check tooltip definition')
    records={n:dict(lines=UI[n],sha=p.sha(d))for n,d in docs.items()}
    cov={}
    for lang,groups in CHAINS.items():
        cfg='interface/core'+('_chinese' if lang=='zh' else '')+'.gfx'
        cfg_lines=docs[cfg].decode('utf8','replace').splitlines()
        for label,names in groups.items():
            lo,hi=UI[cfg][int(label=='ToolTip')]
            area='\n'.join(line.split('#')[0]for line in cfg_lines[lo-1:hi])
            c=set()
            for name in names:
                p.require('"gfx/fonts/'+name+'"' in area,'verify font selection '+name)
                path='gfx/fonts/'+name+'.fnt'
                data=(ref/path).read_bytes()
                raw=data.decode('utf8','replace')
                points={int(x) for x in re.findall(r'(?m)^char\s+id=\s*(\d+)',raw)}
                declared=int(re.search(r'(?m)^chars count=\s*(\d+)',raw)[1])
                p.require(len(points)==declared,'font index '+name)
                c.update(points)
                records[path]=dict(sha=p.sha(data),points=len(points))
            cov[lang,label]=c
    return cov,records

def check(version,save):
    folder=p.LAB/version
    ref=p.find_vanilla_reference()
    p.require(ref is not None,'vanilla reference needed')
    cov,records=fonts(ref)
    raw=(folder/(p.BASE+'.zip')).read_bytes()
    m=json.loads((folder/'manifest.json').read_bytes())
    p.require(p.sha(raw)==m['sha256'] and m['keys_sha']==p.sha((folder/'keys.jsonl').read_bytes()),'package')
    table=p.index(rows(folder/'keys.jsonl'),'key')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        books=p.extract({k.removeprefix(p.BASE+'/'):z.read(k) for k in z.namelist() if k.endswith('.yml')})
    results=[]
    for lang,book in books.items():
        counts=Counter(ch for v in book.values() for ch in v if ord(ch)>127)
        for label in CHAINS[lang]:
            coverage=cov[lang,label]
            missing={ch:counts[ch]for ch in sorted(counts) if ord(ch) not in coverage}
            errors=[]
            for k in book:
                target=chained(table,table[k]) if k in table else k
                hits=Counter(ch for ch in book[target] if ch in missing)
                if hits:
                    errors.append(dict(id=table.get(k,{}).get('id'),key=k,terminal=target,missing=hits))
            item=dict(language=lang,font=label,coverage=len(coverage),keys=len(book),
                      non_ascii=len(counts),occurrences=sum(counts.values()),missing=missing,
                      direct=sum(e['key']==e['terminal']for e in errors),affected=len(errors),
                      ids=len({e['id']for e in errors}),resolved_count=sum(sum(e['missing'].values())for e in errors))
            print(item)
            results.append(dict(**item,entries=errors))
    out=dict(version=version,zip_sha256=p.sha(raw),indexes=records,results=results,game_verified=False)
    if save:
        dest=p.LAB/('fonts-'+version+'.json')
        data=(json.dumps(out,ensure_ascii=False,indent=2)+'\n').encode()
        if not dest.exists():
            with dest.open('xb')as f:
                f.write(data)
        p.require(dest.read_bytes()==data,'evidence drift')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('version',choices=['rc02','rc03'])
    a.add_argument('--save',action='store_true')
    args=a.parse_args()
    check(args.version,args.save)
