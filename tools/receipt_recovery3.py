"""Recover rc03 using the pinned Git tree, stage330, and one local increment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

# In recovery mode these two recovery scripts are extracted side by side after checking the archive.
helper=Path(__file__).resolve().with_name('receipt_recovery.py')
if hashlib.sha256(helper.read_bytes()).hexdigest()!='aea1d57c7916e775394c70b651af0508dd466ee4b82bd642948ee6e77784a026':
    raise ValueError('wrong recovery helper')
import receipt_recovery as r

PREDECESSOR='9296f35b3485dfa3b51bf553e92e50f1f1a5425d8e5dcde0362b51ca6a2be0c6'
REAL='c8280dbdd39b18d9cceff9410d9709b8d4bddb7880228902b2158e41a6d4dea6'
PREV_READY=r.LAB+'READY-rc02.json'
LATEST=r.LAB+'READY.json'
GUIDE='workbench/receipt/README.md'
SUPPLEMENT=['tools/'+k+'.py' for k in ['receipt_fonts','receipt_display','test_receipt_display','receipt_recovery3']]
SUPPLEMENT+=['workbench/cards/008_中英字形与候选复建.md']
SUPPLEMENT+=['workbench/receipt/display/'+k for k in ['README.md','acceptance.json',
            'gfx/texticons/cbio_m020_04e8.dds','interface/cbio_m020_04e8.gfx']]
PROOF=['rc03/manifest.json','fonts-rc02.json','fonts-rc03.json','scope-rc03.json']
ALLOW=r.INCLUDE+[PREV_READY,*SUPPLEMENT]+[r.LAB+k for k in PROOF]
OUTPUT=[*r.PRODUCTS,'display.jsonl']

def verify_inputs(data):
    r.check(set(data)==set(ALLOW),'increment inventory')
    ready=json.loads(data[LATEST])
    m=json.loads(data[r.LAB+'rc03/manifest.json'])
    r.check(ready['version']==m['version']=='rc03' and m['sha256']==ready['sha256']==REAL,'candidate')
    r.check(r.sha(data[r.LAB+'rc03/manifest.json'])==ready['manifest_sha256'],'receipt')
    r.check(m['parent']==json.loads(data[PREV_READY])['sha256'],'parent')
    r.check(json.loads(data[r.LAB+'scope-rc03.json'])['rc03']==REAL,'scope')
    for key,hv in m['added_from_parent'].items():
        r.check(r.sha(data['workbench/receipt/display/'+key])==hv,'asset drift '+key)
    for name,raw in data.items():
        if not name.endswith('.dds'):
            raw.decode('utf8')
            r.check(not any(s in raw.lower() for s in (b'c:'+b'/users/',b'c:'+b'\\users\\',
                        b'-----begin '+b'private key-----',b'authorization'+b': bearer ')),name)
    return {m['zip']:REAL,'keys.jsonl':m['keys_sha'],'manifest.json':ready['manifest_sha256'],
            'display.jsonl':m['display_sha'],'links.jsonl':m['links_sha']}

def create():
    r.baseline_hashes()
    prior=r.local(r.OUT/'recovery-rc02.zip')
    r.check(r.digest(prior)==PREDECESSOR,'previous backup')
    with zipfile.ZipFile(prior) as archive:
        data={k:archive.read(k)for k in r.INCLUDE}
    data[PREV_READY]=data[LATEST]
    for k in [LATEST,GUIDE,*SUPPLEMENT,*[r.LAB+p for p in PROOF]]:
        data[k]=r.local(r.ROOT/k).read_bytes()
    for k,b in data.items():
        if k!=r.NEW_ENTRIES:
            r.check(r.local(r.ROOT/k).read_bytes()==b,'worktree drift '+k)
    old=r.prior(data[r.LAB+'before.json'],r.ROOT/r.PRIOR)
    r.check(r.previous_entries(r.ROOT/r.PRIOR)+data[r.NEW_ENTRIES]==(r.ROOT/r.ENTRIES).read_bytes(),'entries')
    expected=verify_inputs(data)
    for k,hv in expected.items():
        r.check(r.digest(r.local(r.OUT/'rc03'/k))==hv,'changed product '+k)
    manifest=dict(version='rc03',head=r.HEAD,stage330=r.PREVIOUS,test_only=True,release_approved=False,
                  products=expected,delta={k:r.sha(b)for k,b in data.items()},previous_count=len(old),
                  previous_texts=3755,new_entries=342,interpreter=sys.version.split()[0],
                  guide='workbench/receipt/display/README.md')
    target=r.OUT/'recovery-rc03.zip'
    with zipfile.ZipFile(target,'x')as z:
        for k,b in sorted((data|{'recovery.json':r.enc(manifest)}).items()):
            info=zipfile.ZipInfo(k,(2026,12,27,0,0,0))
            info.create_system=3
            z.writestr(info,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)
    with target.with_suffix('.sha256').open('x',encoding='ascii')as f:
        f.write(r.digest(target)+'  '+target.name+'\n')
    print(target.name,target.stat().st_size,r.digest(target))

def recover(archive,checksum,stage):
    r.check(checksum and r.digest(archive)==checksum,'package SHA-256')
    with zipfile.ZipFile(archive)as z:
        r.check(sorted(z.namelist())==sorted(['recovery.json',*ALLOW]),'unexpected file')
        data={k:z.read(k)for k in ALLOW}
        manifest=json.loads(z.read('recovery.json'))
    r.check({k:r.sha(b)for k,b in data.items()}==manifest['delta'],'source digest')
    expected=verify_inputs(data)
    r.check(expected==manifest['products'] and manifest['head']==r.HEAD and
            manifest['stage330']==r.PREVIOUS and manifest['test_only'],'recovery manifest drift')
    old=r.prior(data[r.LAB+'before.json'],stage)
    data[r.ENTRIES]=r.previous_entries(stage)+data.pop(r.NEW_ENTRIES)
    lock=json.loads(data['workbench/receipt/source.json'])
    r.check(r.sha(data[r.ENTRIES])==lock['source']['entries.jsonl'],'body restoration')
    base=r.git_inputs()
    work={k:data[k] for k in r.SRC+SUPPLEMENT}
    r.check(len(work|base|old)==len(work)+len(base)+len(old),'overlap')
    dest=Path(tempfile.mkdtemp(dir=r.OUT,prefix='restore-rc03-'))
    for k,b in (base|old|work).items():
        path=r.local(dest/k)
        r.check(path.is_relative_to(dest),'outside workspace')
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('xb')as f:
            f.write(b)
    env={k:v for k,v in os.environ.items() if k.upper() not in
         ('CBIO_ROOT','HOI4_VANILLA_PATH','PYTHONPATH','PYTHONHOME')}
    subprocess.run([sys.executable,'-B','-X','utf8','tools/receipt_display.py','--apply'],cwd=dest,check=True,env=env)
    results={k:r.digest(dest/r.LAB/'rc03'/k)for k in OUTPUT}
    r.check(results==expected,'rebuild drift')
    r.check(all(r.digest(dest/k)==r.sha(b)for k,b in (old|base|work).items()),'source changed')
    proof=dict(restored=dest.name,archive_sha256=checksum,head=r.HEAD,stage330=r.PREVIOUS,from_git=len(base),
               previous_work=len(old),increment=len(data),products=results,game_verified=False,release_approved=False)
    with (r.OUT/(dest.name+'.json')).open('xb')as f:
        f.write(r.enc(proof))
    print(r.enc(proof).decode())

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument('--create',action='store_true')
    g.add_argument('--restore',type=Path)
    parser.add_argument('--stage330',type=Path,default=r.ROOT/r.PRIOR)
    parser.add_argument('--sha256')
    args=parser.parse_args()
    r.local(r.OUT).mkdir(exist_ok=True,parents=True)
    if args.create:
        create()
    else:
        recover(args.restore,args.sha256,args.stage330)
