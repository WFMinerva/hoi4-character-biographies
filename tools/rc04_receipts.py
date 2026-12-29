"""Produce a current-only key ledger and test the RC04 import boundaries."""
import argparse
import copy
import json
from collections import Counter
from rc04 import (SOURCE, OUT, LANG, RESTORE, TESTED_MANIFEST_SHA, TESTED_ZIP_SHA,
                  parent, rows, read, sha, stream, dump, body,
                  validate, require, index, route, entries, unpack, ZIP, decode)


def test_controls(master, lock, keys, prior):
    cases = []
    def rejects(name, operation, expected):
        try:
            operation()
        except ValueError as err:
            require(expected in str(err),'unexpected rejection '+str(err))
            cases.append(name)
            return
        raise ValueError('failed to block '+name)

    def probe(i, change):
        changed = master.copy()
        pos = next(pos for pos,a in enumerate(master) if a['id']==i)
        changed[pos] = copy.deepcopy(changed[pos])
        change(changed[pos])
        # Recompute the transport digest to exercise content checks.
        validate(changed,keys,prior,dict(lock,master_sha=sha(stream(changed))))

    for l in LANG:
        rejects('forbidden-'+l,lambda:probe(5,lambda a:a['master'].update({l:prior[a['keys'][0]][l]})),'old text')
    rejects('bad-control',lambda:probe(1,lambda a:a['master'].update(en='$other$')),'control')
    rejects('duplicate',lambda:probe(1,lambda a:a['keys'].append(a['keys'][0])),'source key')
    rejects('partial-restore',lambda:probe(961,lambda a:a['keys'].pop()),'restore scope')
    rejects('dangling',lambda:route('a',{'a':'b'}),'invalid reference')
    rejects('cycle',lambda:route('a',{'a':'b','b':'a'}),'invalid reference')
    rejects('illegal-text',lambda:entries({'x.yml':b'\xef\xbb\xbfl_english:\n a:0 "x"y"\n'}),'bad localisation')
    return cases


def run():
    base,keys,books,prior=parent()
    dest=OUT/'rc04'
    package=(dest/ZIP).read_bytes()
    # A fresh checkout has the tested manifest but no local handoff receipt.
    manifest = (dest/'manifest.json').read_bytes()
    require(sha(manifest) == TESTED_MANIFEST_SHA, 'RC04 manifest drift')
    pinned = json.loads(manifest)
    require(sha(package) == pinned['sha256'] == TESTED_ZIP_SHA, 'delivery')
    require(sha((dest/'keys.jsonl').read_bytes()) == pinned['keys_sha'], 'key ledger')
    if (OUT/'READY.json').exists():
        ready = json.loads(read(OUT/'READY.json'))
        require(ready['manifest_sha256'] == TESTED_MANIFEST_SHA and
                ready['sha256'] == TESTED_ZIP_SHA and ready['keys_sha'] == pinned['keys_sha'],
                'local receipt mismatch')
    raw=entries(unpack(package))
    master=rows(SOURCE/'master.jsonl')
    lock=json.loads(read(SOURCE/'source.json'))
    lookup,_=validate(master,keys,prior,lock)
    controls=test_controls(master,lock,keys,prior)
    current=index(rows(dest/'keys.jsonl'))
    aliases={k:r['emitted_target'] for k,r in current.items() if r['active']}
    result=[]
    old=Counter()
    changed=Counter()
    for k,r in current.items():
        item={n:r[n] for n in ('id','key','source_group','active','action','emitted_target','script_writes')}
        item['chain']=route(k,aliases) if r['active'] else []
        for l in LANG:
            field=l+'_source_sha'
            if r.get(field) and r[field]!=r['master_sha'][l]:
                old[l]+=1
            item[field]=item[l+'_sha']=item[l+'_value_sha']=None
            if not r['active']:
                require(k not in raw[l],k)
                continue
            end=item['chain'][-1]
            src=lookup[k]['master'][l]
            displayed=decode(raw[l][end][2])
            if src!=displayed:
                changed[l]+=1
            item[field]=sha(body(src,l))
            item[l+'_sha']=sha(body(displayed,l))
            item[l+'_value_sha']=sha(raw[l][k][2])
            require(item[field]==r['master_sha'][l] and item[l+'_sha']==r[l+'_sha']
                    and item[l+'_value_sha']==r[l+'_value_sha'], k)
            n,pos,_=raw[l][k]
            item[l+'_path']=n
            item[l+'_line']=pos+1
        result.append(item)
    require(len(result)==7608 and len(aliases)==7548 and sum(changed.values())==79,'total')
    report=dict(sha256=sha(package),keys=sha(stream(result)),rc03_source_fields_differ=old,
                display_adjustments=changed,rejections=controls)
    return {'current-keys.jsonl':stream(result),'controls.json':dump(report)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    outputs=run()
    for n,v in outputs.items():
        if args.apply:
            with (OUT/n).open('xb') as out:
                out.write(v)
        else:
            require((OUT/n).read_bytes()==v,n)
    print(outputs['controls.json'].decode())
