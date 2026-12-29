"""Seal or exercise the RC04 delta. No game, account, research files or network needed."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LAB = Path('build/rc04')
PARENT = Path('build/receipt-pack/rc03')
TOOLS = ('rc04','rc04_import','rc04_verify','rc04_receipts','rc04_recovery')
MEMBERS = (['tools/'+name+'.py' for name in TOOLS] +
           ['workbench/rc04/'+n for n in ('source.json','master.jsonl','README.md')] +
           ['workbench/cards/010_RC04双语终稿合入.md'] +
           ['build/rc04/'+n for n in ('approved.json','READY.json','clean01.json','offline.json','controls.json')])
BUNDLE = ROOT/LAB/'recovery-rc04.zip'


def digest(buf):
    return hashlib.sha256(buf).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def restore(bundle, pin):
    require(digest(bundle.read_bytes())==pin,'bundle digest')
    target=Path(tempfile.mkdtemp(prefix='restored-',dir=ROOT/LAB))
    with zipfile.ZipFile(bundle) as z:
        require(sorted(z.namelist())==sorted(MEMBERS),'unlisted member')
        for n in MEMBERS:
            dest=target/('controls.expected' if n=='build/rc04/controls.json' else n)
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb') as out:
                out.write(z.read(n))
    lock=json.loads((target/'workbench/rc04/source.json').read_bytes())
    require(set(lock['parent'])=={'china_bio_v2.0.zip','keys.jsonl','display.jsonl','manifest.json'},'baseline files')
    (target/PARENT).mkdir(parents=True)
    for n,sha in lock['parent'].items():
        raw=(ROOT/PARENT/n).read_bytes()
        require(digest(raw)==sha,n)
        (target/PARENT/n).write_bytes(raw)
    subprocess.run([sys.executable,'-I','-B','tools/rc04.py','--apply'],cwd=target,check=True)
    expected=json.loads((target/LAB/'clean01.json').read_bytes())['matched']
    regenerated={f.name:digest(f.read_bytes()) for f in (target/LAB/'rc04').iterdir()}
    require(expected==regenerated and len(expected)==5,'different rebuild')
    subprocess.run([sys.executable,'-B','tools/rc04_receipts.py','--apply'],cwd=target,check=True)
    require((target/LAB/'controls.json').read_bytes()==(target/'controls.expected').read_bytes(),'controls')
    result=dict(bundle=pin,members=len(MEMBERS),reproduced=regenerated,
                current_keys=digest((target/LAB/'current-keys.jsonl').read_bytes()))
    (target/'verified.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n')
    print('verified',target.name,pin)


def seal():
    from rc04 import packed
    blob=packed({n:(ROOT/n).read_bytes() for n in MEMBERS})
    with BUNDLE.open('xb') as out:
        out.write(blob)
    with BUNDLE.with_suffix('.sha256').open('x',encoding='ascii',newline='\n') as out:
        out.write(digest(blob)+'  '+BUNDLE.name+'\n')
    return digest(blob)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    m=cli.add_mutually_exclusive_group(required=True)
    m.add_argument('--seal',action='store_true')
    m.add_argument('--restore',metavar='SHA256')
    cli.add_argument('--apply',action='store_true')
    args=cli.parse_args()
    require(args.apply,'pass --apply to write a new directory')
    restore(BUNDLE,seal() if args.seal else args.restore)
