"""Build or exercise a strictly incremental offline backup. Run in the repository root."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HEAD='530a0614d24924d13a6cfc14eb5e566b4a05b0a9'
PREVIOUS='8e00c0610c658e06834373a6d8448ada965ced3cf968a29c68dfd2dbe9a8165d'
BEFORE='35fe759c3422cfe60d1405a247967f2fecf1e5283af9e68fee9e3e124adb91ad'
ROOT=Path.cwd().resolve()
LAB='build/receipt-pack/'
PRIOR='build/en-recovery/stage330.zip'
OUT=ROOT/LAB
EVIDENCE=['before.json','READY-rc01.json','rc01/manifest.json','holds-rc01.json',
          'edges/rc01-3e7da8d2197fac61.json','edges/rc02-a5b8c0dac0a42c5c.json',
          'READY.json','rc02/manifest.json','holds-rc02.json',
          'previous/by-pack/rc02-ccea6cc3a5955713/summary.json']
SRC=['tools/'+n+'.py' for n in ('receipt_import','receipt_amend','receipt_pack','test_receipt_pack','receipt_recovery')]
SRC+=['workbench/cards/007_中英合一实机候选.md']
SRC+=['workbench/receipt/'+n for n in (
    'README.md','acceptance.json','routes.jsonl','entries.jsonl','names.jsonl','cases.jsonl',
    'supplements.jsonl','links.jsonl','source.json','cleanup.jsonl','corrections.jsonl','english.jsonl','holds.jsonl')]
ENTRIES='workbench/receipt/entries.jsonl'
NEW_ENTRIES='workbench/receipt/entries.delta.jsonl'
INCLUDE=[NEW_ENTRIES if k==ENTRIES else k for k in SRC]+[LAB+n for n in EVIDENCE]
BASE=['tools/'+n+'.py' for n in ('common','check_unified','plan_unified','rebuild_with_vanilla')]
BASE+=['audit/allowlists/unified.json','audit/baselines/unified_manifest.json','src/shared/thumbnail.png',
       'packaging/unified/descriptor.mod','packaging/unified/outer.mod']
PRODUCTS=['china_bio_v2.0.zip','keys.jsonl','manifest.json','links.jsonl']

def check(ok,msg):
    if not ok:
        raise ValueError(msg)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def enc(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()

def local(path):
    check(path.resolve()==path and path.is_relative_to(ROOT),'unsafe path '+str(path))
    return path

def prior(before,stage):
    check(sha(before)==BEFORE and digest(stage)==PREVIOUS,'baseline or previous archive drift')
    snapshot=json.loads(before)
    check(snapshot['head']==HEAD and snapshot['hashes'][PRIOR]==PREVIOUS,'wrong original snapshot')
    expected={k:h for k,h in snapshot['hashes'].items() if k.startswith(('tools/','docs/','workbench/'))}
    check(len(expected)==16,'original work inventory')
    with zipfile.ZipFile(stage) as z:
        index=json.loads(z.read('restore.json'))
        check(index['head']==HEAD and not index['files'].keys()&set(INCLUDE),'unexpected duplication')
        files={k:z.read(k) for k in expected}
        check(all(sha(files[k])==index['files'][k]==h for k,h in expected.items()),'old work mismatch')
    return files

def previous_entries(stage):
    with zipfile.ZipFile(stage) as z:
        raw=z.read('build/en/delivery01/bilingual.jsonl')
    check(sha(raw)=='87bacbcfd9a5b988262c26760aa70cebcaf8183afdae499c6cd1e66cdb02efe5','old table')
    original=[]
    for i,line in enumerate(raw.splitlines(),1):
        r=json.loads(line)
        check(r['id']==i,'previous order')
        x=dict(id=i,ref='old/'+str(i),zh=r['zh'],en=r['en'],zh_sha=r['zh_sha'],en_sha=r['en_sha'])
        original.append((json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    check(len(original)==3755,'previous count')
    return b''.join(original)

def baseline_hashes():
    record=json.loads((OUT/'before.json').read_bytes())
    for k,h in record['hashes'].items():
        if k!=PRIOR:
            check(digest(local(ROOT/k))==h,'pre-existing file changed '+k)
    check(digest(OUT/'before.zip')==record['backup'],'snapshot ZIP')
    check(subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==HEAD,'HEAD')

def create(stage):
    baseline_hashes()
    d={k:local(ROOT/k).read_bytes() for k in INCLUDE if k!=NEW_ENTRIES}
    old=prior(d[LAB+'before.json'],stage)
    old_text=previous_entries(stage)
    full=local(ROOT/ENTRIES).read_bytes()
    check(full.startswith(old_text),'unexpected old text')
    d[NEW_ENTRIES]=full[len(old_text):]
    check(len(d[NEW_ENTRIES].splitlines())==342,'new entries')
    for k,data in d.items():
        data.decode('utf-8')
        check(not any(marker in data.lower() for marker in
              (b'c:'+b'\\users\\',b'c:'+b'/users/',b'-----begin '+b'private key-----',b'authorization'+b': bearer ')),k)
    ready=json.loads(d[LAB+'READY.json'])
    results={k:digest(local(OUT/'rc02'/k)) for k in PRODUCTS}
    check(ready['test_only'] and not ready['release_approved'] and ready['version']=='rc02','test package only')
    check(results[PRODUCTS[0]]==ready['sha256'] and results['manifest.json']==ready['manifest_sha256']
          and results['keys.jsonl']==ready['keys_sha'],'handover mismatch')
    check(json.loads(d[LAB+'rc02/manifest.json'])['links_sha']==results['links.jsonl'],'reference list')
    meta=dict(head=HEAD,stage330=PREVIOUS,prior_work={k:sha(v)for k,v in old.items()},
              delta={k:sha(v)for k,v in d.items()},test_only=True,products=results,
              interpreter=sys.version.split()[0],guide='workbench/receipt/README.md')
    archive=OUT/'recovery-rc02.zip'
    with zipfile.ZipFile(archive,'x') as z:
        for k,data in sorted((d|{'recovery.json':enc(meta)}).items()):
            info=zipfile.ZipInfo(k,(2026,12,27,0,0,0))
            info.create_system=3
            z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)
    checksum=digest(archive)
    with (archive.with_suffix('.sha256')).open('x',encoding='ascii') as f:
        f.write(checksum+'  '+archive.name+'\n')
    print(archive.name,archive.stat().st_size,checksum)

def git_inputs():
    # Read only the pinned base objects. Do not check out over an existing worktree.
    def objects(paths):
        data=subprocess.check_output(['git','archive','--format=zip',HEAD,'--',*paths])
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return {k:z.read(k) for k in paths}
    common=objects(BASE)
    manifest=json.loads(common['audit/allowlists/unified.json'])['files']
    check(len(manifest)==95,'missing base')
    originals=objects([v['source'] for v in manifest.values()])
    check(all(sha(originals[v['source']])==v['sha256'] for v in manifest.values()),'base drift')
    return common|originals

def restore(stage,archive,checksum):
    check(checksum and digest(archive)==checksum,'supply and verify the recorded SHA-256')
    with zipfile.ZipFile(archive) as z:
        check(sorted(z.namelist())==sorted(['recovery.json',*INCLUDE]),'not a receipt delta')
        meta=json.loads(z.read('recovery.json'))
        check(meta['head']==HEAD and meta['stage330']==PREVIOUS and meta['test_only'],'unexpected version')
        data={k:z.read(k) for k in INCLUDE}
        check({k:sha(v) for k,v in data.items()}==meta['delta'],'delta mismatch')
    old=prior(data[LAB+'before.json'],stage)
    check(meta['prior_work']=={k:sha(v) for k,v in old.items()},'missing prior source')
    data[ENTRIES]=previous_entries(stage)+data.pop(NEW_ENTRIES)
    expected=json.loads(data['workbench/receipt/source.json'])['source']['entries.jsonl']
    check(sha(data[ENTRIES])==expected,'reconstituted text drift')
    base=git_inputs()
    check(not set(SRC)&(old.keys()|base.keys()) and not old.keys()&base.keys(),'source overlap')
    dest=Path(tempfile.mkdtemp(dir=OUT,prefix='restore-rc02-'))
    for k,raw in (base|old|{k:data[k] for k in SRC}).items():
        p=local(dest/k)
        check(p.is_relative_to(dest),'restore path')
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:
            f.write(raw)
    env={k:v for k,v in os.environ.items() if k.upper() not in
         ('CBIO_ROOT','HOI4_VANILLA_PATH','PYTHONPATH','PYTHONHOME')}
    subprocess.run([sys.executable,'-B','-X','utf8','tools/receipt_pack.py','rc02','--apply'],
                   cwd=dest,env=env,check=True)
    results={k:digest(dest/LAB/'rc02'/k)for k in PRODUCTS}
    check(results==meta['products'],'different rebuild')
    check(all(digest(dest/k)==sha(raw)for k,raw in old.items()),'original edits lost')
    proof=dict(restored=dest.name,archive_sha256=checksum,head=HEAD,stage330=PREVIOUS,
               previous_work=len(old),from_git=len(base),increment=len(data),products=results,
               game_verified=False,release_approved=False)
    with (OUT/(dest.name+'.json')).open('xb')as f:
        f.write(enc(proof))
    print(enc(proof).decode())

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage330',type=Path,default=ROOT/PRIOR)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--create',action='store_true')
    action.add_argument('--restore',type=Path)
    parser.add_argument('--sha256')
    args=parser.parse_args()
    local(OUT).mkdir(exist_ok=True,parents=True)
    if args.create:
        create(args.stage330)
    else:
        restore(args.stage330,args.restore,args.sha256)
