from __future__ import annotations
import argparse, zipfile, hashlib, json, re, stat
from io import BytesIO
from pathlib import Path
from common import ROOT, load_json, unique_object
from build_release import INSTALL_ROOT, MANIFESTS, UNIFIED_GAME_VERSION, documented_version, rewrite_descriptor, unified_version

TARGETS={"lite":"lite_manifest.json", "full":"full_manifest.json"}

def manifest_zip(path: Path | BytesIO, root_name: str, outer_name: str, *, allow_directories=True):
    rows = {}
    seen = set()
    files, parents = set(), set()
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            name = member.orig_filename
            directory = member.is_dir()
            bare = name.removesuffix("/") if directory else name
            parts = bare.split("/")
            key = bare.casefold()
            ancestors = {"/".join(parts[:n]).casefold() for n in range(1, len(parts))}
            if (key in seen or ancestors & files or (not directory and key in parents)
                    or "\\" in name or "\x00" in name or ":" in name
                    or any(not part or part.endswith((" ", ".")) for part in parts)):
                raise ValueError(f"非法或重复的 ZIP 路径: {name}")
            seen.add(key)
            parents.update(ancestors)
            if not directory:
                files.add(key)
            kind = stat.S_IFMT(member.external_attr >> 16)
            if directory:
                if not allow_directories:
                    raise ValueError(f"合一发行包只允许普通文件: {name}")
                if member.file_size or kind not in (0, stat.S_IFDIR):
                    raise ValueError(f"ZIP 目录项类型异常或含数据: {name}")
            elif kind not in (0, stat.S_IFREG) or member.external_attr & 0x10:
                raise ValueError(f"ZIP 成员不是普通文件: {name}")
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

def member_manifest(files, root_name, outer_name):
    return {('__outer__/' + name if name == outer_name else name.removeprefix(root_name + '/')):
            (len(data), hashlib.sha256(data).hexdigest()) for name, data in files.items()}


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
    document=json.loads(data, object_pairs_hook=unique_object)
    files=document['files']; unchanged=document['unchanged']
    rows={r['path']:r['expected_sha256'] for r in files}|{r['path']:r['sha256'] for r in unchanged}
    if len(rows) != len(files) + len(unchanged):
        raise ValueError("语义清单路径重复")
    payload=json.dumps(rows,sort_keys=True,separators=(',',':')).encode('utf-8')
    if hashlib.sha256(payload).hexdigest()!=document['semantic_manifest_sha256']:
        raise ValueError('semantic_manifest_sha256与清单内容不符')
    from check_unified import check_path
    for rel, digest in rows.items():
        source = ROOT / rel
        check_path(ROOT / "src", source)
        if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError(f"语义清单与当前源码不符: {rel}")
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
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", version):
        ap.error("无效版本名")
    unified = unified_version(version)
    if unified:
        from build_release import unified_members
        if version not in MANIFESTS:
            ap.error('无对应的合一发行清单')
        root_name = INSTALL_ROOT
        outer_name = root_name + '.mod'
        try:
            files = unified_members(version)
            exp = member_manifest(files, root_name, outer_name)
            path = ROOT / 'releases' / f'china_bio_{version}.zip'
            archive = path.read_bytes()
            got = manifest_zip(BytesIO(archive), root_name, outer_name, allow_directories=False)
            if got != exp or len(got) != (98 if version == 'v2.0' else 101):
                errors.append(f'unified: missing={sorted(exp.keys()-got.keys())} extra={sorted(got.keys()-exp.keys())} '
                              f'changed={sorted(k for k in exp.keys() & got.keys() if exp[k]!=got[k])}')
            else:
                digest = hashlib.sha256(archive).hexdigest()
                if args.version is None:
                    baseline = load_json(ROOT / 'audit/baselines' / MANIFESTS[version])
                    if version in ('v2.1', 'v2.2'):
                        from check_unified import V21_SHA256, V22_SHA256
                        if digest != {'v2.1': V21_SHA256, 'v2.2': V22_SHA256}[version]:
                            raise ValueError(f'合一基准清单要求已实测的 {version} 整包')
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
