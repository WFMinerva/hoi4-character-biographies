"""Convert one explicitly reviewed batch into key-specific patches. Never edits the source tree."""
import argparse
from pathlib import Path
from receipt_import import sha, index, rows, h, j
from check_unified import require
from common import ROOT

def amendment(src, expected, english):
    require(sha(src.read_bytes())==expected,'wrong batch')
    root=ROOT/'workbench/receipt'
    data=rows(src)
    changes=index(data,'id')
    original=index(rows(root/'entries.jsonl'),'ref')
    routes=index(rows(root/'routes.jsonl'),'key')
    out=[]
    for i,x in changes.items():
        group=[k for k,r in routes.items() if r['id']==i]
        keys=group if english else x['keys']
        require(keys and len(set(keys))==len(keys) and x['reason'].strip(),'empty or duplicate')
        for k in keys:
            r=routes[k]
            require(r['id']==i and r['body_ref']==f'old/{i}' and not r['cases'] and r['scope']=='范围外'
                    and not r['work_only_ref'],k)
            require(r['target_mode']!='锁定原链' and i not in (3619,412,2903,3711),k)
            old=original[r['body_ref']]
            if english:
                require(x['source_en_sha']==old['en_sha'] and old['en']!=x['en'],k+' prior English')
            entry=dict(id=i,key=k,before_zh=old['zh_sha'],before_en=old['en_sha'],en=x['en'],
                       origin=('等义复审' if english else '双语勘误')+str(i),batch_sha=expected)
            if not english:
                entry['zh']=x['zh']
            out.append(entry)
    return b''.join(map(j,out))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file',type=Path)
    p.add_argument('sha256')
    p.add_argument('--english',action='store_true')
    p.add_argument('--apply',action='store_true')
    args=p.parse_args()
    data=amendment(args.file,args.sha256,args.english)
    if args.apply:
        path=ROOT/'build/receipt-pack'/('increment-'+args.sha256[:12]+'.jsonl')
        with path.open('xb') as stream:
            stream.write(data)
    print(len(data.splitlines()),sha(data))
