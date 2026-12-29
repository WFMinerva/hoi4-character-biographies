from __future__ import annotations
import argparse, zipfile, hashlib, json, stat
from pathlib import Path
from common import ROOT, load_json
from build_release import INSTALL_ROOT, MANIFESTS, UNIFIED_GAME_VERSION, documented_version, rewrite_descriptor, unified_version

TARGETS={"lite":"lite_manifest.json", "full":"full_manifest.json"}

def manifest_zip(path: Path, root_name: str, outer_name: str):
    rows = {}
    seen = set()
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            name = member.orig_filename
            directory = member.is_dir()
            bare = name.removesuffix("/") if directory else name
            parts = bare.split("/")
            if (bare in seen or "\\" in name or "\x00" in name
                    or any(part in {"", ".", ".."} for part in parts)):
                raise ValueError(f"非法或重复的 ZIP 路径: {name}")
            seen.add(bare)
            if not directory and name == outer_name:
                rel = f"__outer__/{outer_name}"
            else:
                if parts[0] != root_name or (len(parts) == 1 and not directory):
                    raise ValueError(f"ZIP 根目录或外层 MOD 不符: {name}")
                if len(parts) > 1 and parts[1] == "__outer__":
                    raise ValueError(f"ZIP 内部使用了保留路径: {name}")
                if directory:
                    continue
                rel = "/".join(parts[1:])
            data = archive.read(member)
            rows[rel] = (len(data), hashlib.sha256(data).hexdigest())
    return rows

def source_manifest(target:str,version:str):
    rows={}
    sources=[ROOT/'src/shared']
    if target=='full': sources.append(ROOT/'src/full_only')
    for source in sources:
        for p in source.rglob('*'):
            if p.is_file() and p.name!='AGENTS.md':
                data=p.read_bytes()
                rows[p.relative_to(source).as_posix()]=(len(data),hashlib.sha256(data).hexdigest())
    stem='china_bio_lite' if target=='lite' else 'china_bio'
    name=f'{stem}_{version}'
    for filename in ('descriptor.mod','outer.mod'):
        data=rewrite_descriptor((ROOT/f'packaging/{target}'/filename).read_bytes(),name,name)
        rel='descriptor.mod' if filename=='descriptor.mod' else f'__outer__/{name}.mod'
        rows[rel]=(len(data),hashlib.sha256(data).hexdigest())
    return rows

def semantic_manifest_check(path:Path):
    data=path.read_bytes()
    document=json.loads(data)
    files=document['files']; unchanged=document['unchanged']
    rows={r['path']:r['expected_sha256'] for r in files}|{r['path']:r['sha256'] for r in unchanged}
    payload=json.dumps(rows,sort_keys=True,separators=(',',':')).encode('utf-8')
    if hashlib.sha256(payload).hexdigest()!=document['semantic_manifest_sha256']:
        raise ValueError('semantic_manifest_sha256与清单内容不符')
    for row in files:
        source=ROOT/row['path']
        if not source.exists() or hashlib.sha256(source.read_bytes()).hexdigest()!=row['expected_sha256']:
            raise ValueError(f"语义清单与当前源码不符: {row['path']}")
    for row in unchanged:
        source=ROOT/row['path']
        if not source.exists() or hashlib.sha256(source.read_bytes()).hexdigest()!=row['sha256']:
            raise ValueError(f"不动文件与语义清单不符: {row['path']}")
    return hashlib.sha256(data).hexdigest()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--version')
    ap.add_argument('--semantic-manifest',type=Path)
    args=ap.parse_args()
    errors=[]
    if args.semantic_manifest:
        try:
            digest=semantic_manifest_check(args.semantic_manifest)
            print(f'semantic manifest: {args.semantic_manifest} sha256={digest}; bound to current sources')
        except (OSError,UnicodeDecodeError,json.JSONDecodeError,KeyError,TypeError,ValueError) as e:
            errors.append(f'semantic manifest: {e}')
    version = documented_version() if args.version is None else args.version
    unified = unified_version(version)
    if unified:
        from build_release import unified_members
        if version not in MANIFESTS:
            ap.error('无对应的合一发行清单')
        root_name = INSTALL_ROOT
        outer_name = root_name + '.mod'
        try:
            files = unified_members(version)
            exp = {('__outer__/' + name if name == outer_name else name.removeprefix(root_name + '/')):
                   (len(data), hashlib.sha256(data).hexdigest()) for name, data in files.items()}
            path = ROOT / 'releases' / f'china_bio_{version}.zip'
            with zipfile.ZipFile(path) as archive:
                if any(info.is_dir() or stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG)
                       for info in archive.infolist()):
                    raise ValueError('合一发行包只允许普通文件')
            got = manifest_zip(path, root_name, outer_name)
            if got != exp or len(got) != (101 if version == 'v2.1' else 98):
                errors.append(f'unified: missing={sorted(exp.keys()-got.keys())} extra={sorted(got.keys()-exp.keys())} '
                              f'changed={sorted(k for k in exp.keys() & got.keys() if exp[k]!=got[k])}')
            else:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if args.version is None:
                    baseline = load_json(ROOT / 'audit/baselines' / MANIFESTS[version])
                    if version == 'v2.1':
                        from check_unified import V21_SHA256
                        if digest != V21_SHA256:
                            raise ValueError('合一基准清单要求已实测的 v2.1 整包')
                    rows = [{'path': k, 'size': size, 'sha256': sha} for k, (size, sha) in sorted(exp.items())]
                    if baseline != dict(root=root_name, outer_mod=outer_name, file_count=len(rows), files=rows,
                                        baseline=version, game_version=UNIFIED_GAME_VERSION, zip_sha256=digest):
                        raise ValueError('合一基准清单与当前源码或 ZIP 摘要不符')
                print(f'unified: {len(got)} members verified, sha256={digest}')
        except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
            errors.append(f'unified: {exc}')
    for target,mname in (() if unified else TARGETS.items()):
        if args.version is not None:
            stem='china_bio_lite' if target=='lite' else 'china_bio'
            root_name=f'{stem}_{args.version}'
            outer_name=f'{root_name}.mod'
            exp=source_manifest(target,args.version)
            source='current sources'
        else:
            expected=load_json(ROOT/'audit/baselines'/mname)
            root_name=expected['root']
            outer_name=expected['outer_mod']
            exp={r['path']:(r['size'],r['sha256']) for r in expected['files']}
            source='baseline'
        p=ROOT/'releases'/f'{root_name}.zip'
        try:
            got=manifest_zip(p, root_name, outer_name)
        except (OSError,zipfile.BadZipFile,ValueError) as e:
            errors.append(f'{target}: {e}')
            continue
        if exp!=got:
            missing=sorted(set(exp)-set(got)); extra=sorted(set(got)-set(exp)); changed=sorted(k for k in set(exp)&set(got) if exp[k]!=got[k])
            errors.append(f'{target}: missing={missing[:10]} extra={extra[:10]} changed={changed[:10]}')
        else:
            print(f'{target}: normalized content exactly matches {source} ({len(got)} files)')
    for e in errors: print('ERROR',e)
    return 1 if errors else 0

if __name__=='__main__':
    raise SystemExit(main())
