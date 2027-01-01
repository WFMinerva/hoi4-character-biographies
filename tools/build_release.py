from __future__ import annotations
import argparse, zipfile, hashlib, json, re
from pathlib import Path
from common import ROOT, find_vanilla_reference, iter_source_files, load_json

UNIFIED_GAME_VERSION = "1.20.2.1"
# All unified releases share one save-compatible installation and registration.
INSTALL_ROOT = "china_bio_v2.0"
MANIFESTS = {"v2.0": "unified_manifest.json", "v2.1": "unified_v21_manifest.json",
             "v2.2": "unified_v22_manifest.json"}


def unified_version(version: str | None) -> bool:
    """Prevent the legacy writer from accepting alternate spellings of v2."""
    return bool(version and re.match(r"^v?2(?:\D|$)", version, re.I))


def unified_members(version: str) -> dict[str, bytes]:
    """Only the reviewed game files and the three distribution files belong in the ZIP."""
    from check_unified import load_unified_files
    if version not in MANIFESTS:
        raise ValueError("无对应的合一发行清单")
    payload = load_unified_files(ROOT, version)
    folder = INSTALL_ROOT
    members = {folder + '/' + name: data for name, data in payload.items()}
    packaging = ROOT / 'packaging/unified'
    desc = (packaging / 'descriptor.mod').read_bytes()
    outer = (packaging / 'outer.mod').read_bytes()
    # Existing saves match the internal name. Workshop titles can change independently.
    if desc != outer or hashlib.sha256(desc).hexdigest() != '9440366531113bd413e2ac56c87fc261589653c893df6bba6d97d34840fce941':
        raise ValueError('合一包的名称、版本或注册信息未核准')
    thumbnail = (ROOT / 'src/shared/thumbnail.png').read_bytes()
    if hashlib.sha256(thumbnail).hexdigest() != '7749518a827c40bee7aa75ec07ab511f517ae3551eb6b2c197ed3c03d1473b08':
        raise ValueError('包内缩略图与原包不符')
    members[folder + '/descriptor.mod'] = desc
    members[folder + '.mod'] = outer
    members[folder + '/thumbnail.png'] = thumbnail
    return members


def encode_unified_zip(members: dict[str, bytes]) -> bytes:
    """Use the same deterministic ZIP format for approved and isolated test inputs."""
    import io
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as z:
        for name, data in sorted(members.items()):
            entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def build_unified(version: str) -> Path:
    members = unified_members(version)
    archive = encode_unified_zip(members)
    path = ROOT / 'releases' / f'china_bio_{version}.zip'
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        if path.read_bytes() != archive:
            raise FileExistsError(f'拒绝覆盖已有的不同发布包 {path}')
    else:
        with path.open('xb') as f:
            f.write(archive)
    print(f'unified: {path} ({len(members)} files) sha256={hashlib.sha256(archive).hexdigest()}')
    return path

def documented_version() -> str:
    path = ROOT / "docs/CURRENT_BASELINE.md"
    versions = re.findall(r"^[ \t]*- 当前版本：[ \t]*(.*)$", path.read_text(encoding="utf-8-sig"), re.M)
    if len(versions) != 1 or not (versions[0].strip() in MANIFESTS or re.fullmatch(r"v[0-9]+[a-z0-9]*", versions[0].strip())):
        raise ValueError("基准卡缺少有效当前版本")
    return versions[0].strip()


def stage_legacy(target, root_name, members):
    """Retain the unpacked build without erasing other versions or packaging stale files."""
    from check_unified import check_path
    base = ROOT / 'build' / target
    folder = base / root_name
    check_path(ROOT, folder)
    for path in folder.rglob('*'):
        check_path(ROOT, path)
        if not path.is_dir() and path.relative_to(base).as_posix() not in members:
            raise FileExistsError(f'同版本暂存含未登记文件 {path}')
    missing = []
    for name, data in members.items():
        path = base / name
        check_path(ROOT, path)
        if path.exists():
            if path.read_bytes() != data:
                raise FileExistsError(f'拒绝覆盖已有的不同暂存文件 {path}')
        else:
            missing.append((path, data))
    for path, data in missing:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as out:
            out.write(data)


def rewrite_descriptor(data:bytes,name:str,root_name:str)->bytes:
    text=data.decode('utf-8-sig')
    text=re.sub(r'^name="[^"]*"',f'name="{name}"',text,flags=re.M)
    text=re.sub(r'^path="mod/[^"]*"',f'path="mod/{root_name}"',text,flags=re.M)
    return text.encode('utf-8')

def build(target:str,version:str|None,baseline:bool):
    stem = "china_bio_lite" if target == "lite" else "china_bio"
    if not version:
        raise ValueError("--version 必填，除非使用 --baseline")
    root_name = f"{stem}_{version}"
    outer_name = f"{root_name}.mod"
    sources = {}
    for part in (('shared', 'full_only') if target == 'full' else ('shared',)):
        base = ROOT / 'src' / part
        for path in base.rglob('*'):
            if path.is_file() and path.name != 'AGENTS.md':
                sources[root_name + '/' + path.relative_to(base).as_posix()] = path.read_bytes()
    for filename, name in (('descriptor.mod', root_name + '/descriptor.mod'), ('outer.mod', outer_name)):
        data = (ROOT / 'packaging' / target / filename).read_bytes()
        sources[name] = data if baseline else rewrite_descriptor(data, root_name, root_name)
    releases = ROOT / 'releases'
    releases.mkdir(exist_ok=True)
    zip_path = releases / (root_name + '.zip')
    existing = zip_path.exists()
    if existing:
        # An existing download may use a different compressor. Preserve its original bytes.
        from verify_build import manifest_zip, member_manifest
        if manifest_zip(zip_path, root_name, outer_name) != member_manifest(sources, root_name, outer_name):
            raise FileExistsError(f'拒绝覆盖已有的不同发布包 {zip_path}')
    stage_legacy(target, root_name, sources)
    if not existing:
        archive = encode_unified_zip(sources)
        with zip_path.open('xb') as out:
            out.write(archive)
    digest=hashlib.sha256(zip_path.read_bytes()).hexdigest()
    print(f'{target}: {zip_path} sha256={digest}')
    return zip_path, digest, root_name, outer_name

def write_baseline_manifest(target:str,root_name:str,outer_name:str,zip_path:Path)->dict:
    rows=[]
    with zipfile.ZipFile(zip_path) as z:
        for i in sorted(z.infolist(),key=lambda x:x.filename):
            if i.is_dir(): continue
            parts=i.filename.split('/')
            rel='__outer__/'+i.filename if len(parts)==1 else '/'.join(parts[1:])
            data=z.read(i)
            rows.append({'path':rel,'size':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    manifest={'root':root_name,'outer_mod':outer_name,'file_count':len(rows),'files':rows}
    if target == "unified":
        version = zip_path.stem.removeprefix("china_bio_")
        digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        if version in ("v2.1", "v2.2"):
            from check_unified import V21_SHA256, V22_SHA256
            if digest != {"v2.1": V21_SHA256, "v2.2": V22_SHA256}[version]:
                raise ValueError(f"仅可登记已实测的 {version} 整包")
        manifest.update(baseline=version, game_version=UNIFIED_GAME_VERSION, zip_sha256=digest)
    filename = MANIFESTS[version] if target == "unified" else f"{target}_manifest.json"
    out = ROOT / "audit/baselines" / filename
    out.parent.mkdir(parents=True, exist_ok=True)
    serialized = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    if target == "unified":
        if out.is_symlink() or (out.exists() and out.read_bytes() != serialized):
            raise FileExistsError(f"拒绝重写已有合一基准清单 {out}")
        if not out.exists():
            with out.open("xb") as handle:
                handle.write(serialized)
    else:
        out.write_bytes(serialized)
    print(f'{target}: manifest -> {out} ({len(rows)} files)')
    return manifest

def write_baseline_summary(version: str, infos: dict, game_version: str):
    lite=infos['lite']; full=infos['full']
    lp={f['path']:f['sha256'] for f in lite['manifest']['files']}
    fp={f['path']:f['sha256'] for f in full['manifest']['files']}
    common=sorted(set(lp)&set(fp)); diff=[p for p in common if lp[p]!=fp[p]]
    lite_only=sorted(set(lp)-set(fp)); full_only=sorted(set(fp)-set(lp))
    summary={
     'baseline':version,
     'game_version':game_version,
     'normalized_comparison':{
       'common_paths':len(common),
       'same_content_paths':len(common)-len(diff),
       'different_common_paths':diff,
       'lite_only_paths':lite_only,
       'full_only_paths_count':len(full_only),
       'full_only_mod_files_count':len([p for p in full_only if not p.startswith('__outer__/')]),
     },
     'lite_zip':{'filename':lite['zip'].name,'sha256':lite['digest'],'root':lite['manifest']['root'],'files':lite['manifest']['file_count']},
     'full_zip':{'filename':full['zip'].name,'sha256':full['digest'],'root':full['manifest']['root'],'files':full['manifest']['file_count']},
    }
    out=ROOT/'audit'/'baselines'/'baseline_summary.json'
    out.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(f'baseline summary -> {out}')

def write_encoding_baseline(version: str) -> None:
    rows = []
    for p in sorted(iter_source_files(), key=lambda p: ("shared" not in p.relative_to(ROOT).parts[:2], p)):
        if p.suffix.lower() not in {".txt", ".yml"}:
            continue
        data = p.read_bytes()
        style = "crlf" if b"\r\n" in data else "lf" if b"\n" in data else "none"
        rows.append({
            "path": p.relative_to(ROOT).as_posix(),
            "utf8_bom": data.startswith(b"\xef\xbb\xbf"),
            "line_ending": style,
        })
    path = ROOT / "audit/baselines/encoding_baseline.json"
    path.write_text(json.dumps({"baseline": f"{version}-stable", "files": rows},
                               ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--baseline',action='store_true')
    ap.add_argument('--version')
    ap.add_argument('--targets',help='合一版仅 unified，历史版本默认 lite,full')
    args=ap.parse_args()
    if args.baseline and args.version is not None:
        ap.error("--baseline 从基准卡读取版本，unified 和历史包均不可同时指定 --version")
    version = documented_version() if args.version is None else args.version
    if unified_version(version):
        if args.targets not in (None, 'unified') or version not in MANIFESTS:
            ap.error('只允许构建已审定的 unified 单包，不重写旧基线')
        if args.baseline:
            reference = find_vanilla_reference()
            if (reference is None or not (reference / "launcher-settings.json").is_file()
                    or load_json(reference / "launcher-settings.json").get("rawVersion") != UNIFIED_GAME_VERSION):
                ap.error(f"--baseline 需要已核实的原版 {UNIFIED_GAME_VERSION}")
        archive = build_unified(version)
        if args.baseline:
            write_baseline_manifest("unified", INSTALL_ROOT, INSTALL_ROOT + ".mod", archive)
        return
    if not args.baseline and args.version is None:
        ap.error("历史双包请显式指定 --version")
    targets = [t.strip() for t in (args.targets or 'lite,full').split(",") if t.strip()]
    if not targets or not set(targets) <= {'lite', 'full'}:
        ap.error('历史构建只允许 lite 或 full')
    if args.baseline:
        if len(targets) != 2 or set(targets) != {"lite", "full"}:
            ap.error("--baseline 必须同时构建 lite 与 full")
        reference = find_vanilla_reference()
        if reference is None or not (reference / "launcher-settings.json").is_file():
            ap.error("--baseline 需要已核实的原版安装目录及游戏版本")
        game_version = load_json(reference / "launcher-settings.json")["rawVersion"]
        major, minor, *_ = game_version.split(".")
        metadata = {f'supported_version="{major}.{minor}.*"'}
        for target in targets:
            stem = "china_bio_lite" if target == "lite" else "china_bio"
            root_name = f"{stem}_{version}"
            expected = metadata | {f'name="{root_name}"', f'path="mod/{root_name}"'}
            for filename in ("descriptor.mod", "outer.mod"):
                path = ROOT / "packaging" / target / filename
                if not expected <= set(path.read_text(encoding="utf-8-sig").splitlines()):
                    ap.error(f"基准打包元数据不匹配: {path}")
    if not version:
        ap.error("--version 必填，除非使用 --baseline")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", version):
        ap.error("无效版本名")
    if unified_version(version):
        ap.error("禁止使用历史双包构建合一版")
    infos = {}
    for target in targets:
        if target not in {"lite", "full"}:
            ap.error(f"未知构建目标: {target}")
        zip_path, digest, root_name, outer_name = build(target,version,args.baseline)
        if args.baseline:
            manifest=write_baseline_manifest(target,root_name,outer_name,zip_path)
            infos[target]={"zip":zip_path,"digest":digest,"manifest":manifest}
    if args.baseline:
        write_baseline_summary(version, infos, game_version)
        write_encoding_baseline(version)


if __name__=='__main__': main()
