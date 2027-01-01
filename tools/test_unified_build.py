"""Exercise the actual release commands inside the self-test's disposable copy."""
from __future__ import annotations

import hashlib
from io import BytesIO
import json
import shutil
import stat
from zipfile import ZipFile, ZipInfo

from test_unified import expect_failure
from verify_build import manifest_zip


def check_zip_types():
    for name, kind, data, message in (
        ("file", stat.S_IFLNK, b"target", "普通文件"),
        ("link/", stat.S_IFLNK, b"", "目录项"),
        ("folder/", stat.S_IFDIR, b"content", "目录项"),
    ):
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            info = ZipInfo("mod/" + name)
            info.create_system = 3
            info.external_attr = (kind | 0o644) << 16
            archive.writestr(info, data)
        expect_failure(message, lambda: manifest_zip(buffer, "mod", "mod.mod"))


def exercise_build(root, fx, files, expect):
    check_zip_types()

    def require(condition, what):
        if not condition:
            raise AssertionError(what)

    shutil.copytree(root / "packaging/unified", fx / "packaging/unified")
    cover = fx / "src/shared/thumbnail.png"
    shutil.copyfile(root / "src/shared/thumbnail.png", cover)
    args = ("--version", "v2.0")
    build, verify = "build_release.py", "verify_build.py"
    expect(build, *args, "--targets", "lite,full", error="unified")
    expect(build, *args, "--baseline", error="unified")
    expect(build, *args)
    expect(verify, *args)
    name = "china_bio_v2.0"
    path = fx / "releases" / (name + ".zip")
    original = path.read_bytes()
    expected = {name + "/" + k: b for k, b in files.items()}
    expected[name + "/thumbnail.png"] = cover.read_bytes()
    for dst, src in [(name + ".mod", "outer.mod"), (name + "/descriptor.mod", "descriptor.mod")]:
        expected[dst] = (fx / "packaging/unified" / src).read_bytes()
        require(b'name="china_bio_lite_v130i"' in expected[dst].splitlines(), "兼容版旧档注册名丢失")
    with ZipFile(path) as z:
        require(len(z.namelist()) == 98 and {p:z.read(p) for p in z.namelist()} == expected, "ZIP 与独立源文件比对失败")
    expect(build, *args)
    require(path.read_bytes() == original, "重复构建非确定")

    card = fx / "docs/CURRENT_BASELINE.md"
    card.parent.mkdir(exist_ok=True)
    card.write_text("- 当前版本：v2.0\n", encoding="utf-8")
    baseline = fx / "audit/baselines/unified_manifest.json"
    baseline.parent.mkdir(exist_ok=True)
    old = [baseline.with_name(x + ".json") for x in ("baseline_summary", "encoding_baseline", "lite_manifest", "full_manifest")]
    for p in old:
        p.write_bytes(b"historical")
    vanilla = fx / "reference/vanilla"
    (fx / "reference/vanilla_path.json").write_text(json.dumps({"path": str(vanilla)}), encoding="utf-8")
    expect(verify, error="unified_manifest.json")
    expect(build, "--baseline", "--targets", "full", error="unified")
    settings = vanilla / "launcher-settings.json"
    settings.write_text('{"rawVersion":"1.20.0.0"}', encoding="utf-8")
    expect(build, "--baseline", error="原版 1.20.2.1")
    settings.write_text('{"rawVersion":"1.20.2.1"}', encoding="utf-8")
    expect(build, "--baseline")
    expect(verify)
    saved_manifest = baseline.read_bytes()
    for key in (b'"file_count":', b'"sha256":'):
        baseline.write_bytes(saved_manifest.replace(key, key + b'0, ' + key, 1))
        expect(verify, error="重复键")
    data = json.loads(saved_manifest)
    require(data["file_count"] == 98 and data["zip_sha256"] == hashlib.sha256(original).hexdigest(),
            "合一版基准清单未绑定实物")
    data["files"][0]["sha256"] = "0" * 64
    baseline.write_text(json.dumps(data), encoding="utf-8")
    expect(verify, error="合一基准清单")
    expect(verify, *args)
    tampered_manifest = baseline.read_bytes()
    expect(build, "--baseline", error="拒绝重写已有合一基准清单")
    require(baseline.read_bytes() == tampered_manifest, "意外覆盖稳定清单")
    baseline.write_bytes(saved_manifest)
    stamp = baseline.stat().st_mtime_ns
    expect(build, "--baseline", "--targets", "unified")
    require(baseline.read_bytes() == saved_manifest and baseline.stat().st_mtime_ns == stamp
            and all(p.read_bytes() == b"historical" for p in old),
            "合一基准不可复现或误改历史基准")
    with ZipFile(path, "a") as z:
        z.comment = b"unchanged members, changed archive"
    expect(verify, error="合一基准清单")
    expect(build, "--baseline", error="拒绝覆盖")
    path.write_bytes(original)
    with card.open("a", encoding="utf-8") as f:
        f.write("- 当前版本：v130i\n")
    expect(build, "--baseline", error="有效当前版本")
    expect(verify, error="有效当前版本")
    for wrong_version in ("V2.0", "2.0", "2", "v2", "v2.0-test", "v2.3", "V2.1", "V2.2", "v2.0.1"):
        expect(build, "--version", wrong_version, "--targets", "full", error="unified")
        expect(verify, "--version", wrong_version, error="合一发行清单")
    require(path.read_bytes() == original, "版本大小写绕过发行包保护")
    with ZipFile(path, "a") as z:
        z.getinfo(name + "/thumbnail.png").external_attr = (stat.S_IFIFO | 0o644) << 16
        z.comment = b"non-regular"
    expect(verify, *args, error="普通文件")
    path.write_bytes(original)
    with ZipFile(path, "a") as z:
        z.writestr(name + "/", b"")
    expect(verify, *args, error="普通文件")
    path.write_bytes(original)
    with ZipFile(path, "a") as z:
        z.writestr(name + "/common/characters/stale.txt", b"# old character file")
    tampered = path.read_bytes()
    expect(verify, *args, error="stale.txt")
    expect(build, *args, error="拒绝覆盖")
    require(path.read_bytes() == tampered, "意外写回已有包")
    path.write_bytes(original)
    desc = fx / "packaging/unified/outer.mod"
    inner = desc.with_name("descriptor.mod")
    saved = desc.read_bytes()
    for p in (desc, inner):
        p.write_bytes(saved.replace(b'china_bio_lite_v130i', '钢四人物小传'.encode()))
    expect(build, *args, error="注册信息未核准")
    for p in (desc, inner):
        p.write_bytes(saved)
    desc.write_bytes(desc.read_bytes() + b'remote_file_id="3762643540"\n')
    for script in (build, verify):
        expect(script, *args, error="注册信息未核准")
    print("OK  unified build: 单包、全内容比对、重复构建、拒绝残留、错误物品和覆盖")
