"""Synthetic faults for unified audit. Only temporary files and temporary Git index."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import check_unified as check
from common import sha256_bytes


def expect_failure(label, operation):
    try:
        operation()
    except ValueError as exc:
        if label in str(exc):
            return
        raise AssertionError(f"预期 {label}，实际 {exc}") from exc
    raise AssertionError(f"未拦截 {label}")


def test_unified(root, run, setup_git_fixture, git):
    def expect_cli(script, *args, error=None):
        proc = run(script, fx, *args)
        if (proc.returncode != 0) != bool(error) or (error and error not in proc.stdout):
            raise AssertionError(f"{script} 预期 {error or '通过'}\n{proc.stdout[-500:]}")

    with TemporaryDirectory(prefix="cbio_unified_") as tmp:
        fx = Path(tmp)
        (fx / ".gitattributes").write_bytes(b"* -text\n")
        manifest = fx / check.MANIFEST
        manifest.parent.mkdir(parents=True)
        shutil.copyfile(root / check.MANIFEST, manifest)
        permit = fx / "audit/allowlists/diff_exceptions.json"
        shutil.copyfile(root / permit.relative_to(fx), permit)
        doc = json.loads(manifest.read_text(encoding="utf-8"))
        for row in doc["files"].values():
            if row["source"].startswith("src/shared/"):
                p = fx / row["source"]
                p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / row["source"], p)
        for path in (check.V21_MANIFEST, check.V22_MANIFEST):
            shutil.copyfile(root / path, fx / path)
        setup_git_fixture(fx)
        for folder in ("src/unified", "src/unified_v21", "src/unified_v22"):
            shutil.copytree(root / folder, fx / folder)
        for folder in ("unified", "shared", "full_only"):
            rules = fx / "src" / folder / "AGENTS.md"
            rules.parent.mkdir(parents=True, exist_ok=True)
            rules.write_text("fixture rules, not game content\n", encoding="utf-8")
        vanilla = fx / "reference/vanilla"
        name = vanilla / check.VANILLA_NAME_FILE
        name.parent.mkdir(parents=True)
        name.write_text('l_simp_chinese:\n BUL_dimitrana_ivanova: "fixture"\n', encoding="utf-8-sig")
        files = check.audit(fx, vanilla=vanilla)
        from test_unified_build import exercise_build
        exercise_build(root, fx, files, expect_cli)
        # Leave the original suite on v2.0, including its deliberately corrupted card and descriptor cases.
        card = fx / "docs/CURRENT_BASELINE.md"
        card.write_text("- 当前版本：v2.0\n", encoding="utf-8")
        shutil.copyfile(root / "packaging/unified/outer.mod", fx / "packaging/unified/outer.mod")
        from test_plan_unified import exercise_plan
        exercise_plan(fx, files, run)
        expect_cli("check_unified.py", "--skip-vanilla")
        expect_cli("check_diff_whitelist.py", "--base", "HEAD")
        exercise_bilingual(fx, expect_cli, vanilla, "v2.1", check.V21_SHA256)
        exercise_bilingual(fx, expect_cli, vanilla, "v2.2", check.V22_SHA256)
        with TemporaryDirectory(prefix="cbio_eof_") as eof:
            exercise_inherited_eof(root, Path(eof), setup_git_fixture, git, vanilla)
        original = permit.read_bytes()
        for operation in (check.OPERATION, check.V21_ADD, check.V22_ADD):
            broad = json.loads(original)
            entry = next(e for e in broad["exceptions"] if e["operation"] == operation)
            entry["allowed_regex"] = [".*"]
            permit.write_text(json.dumps(broad), encoding="utf-8")
            expect_cli("check_diff_whitelist.py", "--base", "HEAD", error="精确整文件批准")
        permit.write_bytes(original)

        new = fx / "src/unified_v22" / check.MAIN
        light = new.read_bytes()
        new.write_bytes((fx / "src/unified_v21" / check.MAIN).read_bytes())
        expect_cli("check_diff_whitelist.py", "--base", "HEAD", error="SHA256")
        git(fx, "add", "src/unified_v22")
        expect_cli("check_diff_whitelist.py", "--base", "HEAD", error="SHA256")
        forged = json.loads((fx / check.V22_MANIFEST).read_bytes())
        forged["files"][check.MAIN]["sha256"] = check.V21_MAIN_SHA
        (fx / check.V22_MANIFEST).write_text(json.dumps(forged), encoding="utf-8")
        expect_cli("check_unified.py", "--version", "v2.2", "--skip-vanilla", error="偏离批准包")
        git(fx, "add", check.V22_MANIFEST)
        shutil.copyfile(root / check.V22_MANIFEST, fx / check.V22_MANIFEST)
        new.write_bytes(light)
        expect_cli("check_diff_whitelist.py", "--base", "HEAD", error="暂存内容不符")
        git(fx, "add", "src/unified_v22")
        expect_cli("check_diff_whitelist.py", "--base", "HEAD", error=check.V22_MANIFEST)
        git(fx, "add", check.V22_MANIFEST)
        expect_cli("check_diff_whitelist.py", "--base", "HEAD")
        git(fx, "rm", "--cached", check.V22_MANIFEST)
        expect_cli("check_diff_whitelist.py", "--base", "HEAD", error=check.V22_MANIFEST)
        git(fx, "add", check.V22_MANIFEST)
        expect_cli("check_diff_whitelist.py", "--base", "HEAD")

        # A changed script is rejected as untracked, staged, and after forging its manifest entry.
        main = fx / "src/unified" / check.MAIN
        main.write_bytes(files[check.MAIN] + b"# drift\n")
        expect_cli("check_diff_whitelist.py", "--base", "HEAD", error="SHA256")
        git(fx, "add", "src/unified")
        expect_cli("check_diff_whitelist.py", "--base", "HEAD", error="SHA256")
        doc["files"][check.MAIN]["sha256"] = sha256_bytes(main.read_bytes())
        manifest.write_text(json.dumps(doc), encoding="utf-8")
        expect_cli("check_unified.py", "--skip-vanilla", error="偏离批准包")
        shutil.copyfile(root / check.MANIFEST, manifest)
        main.write_bytes(files[check.MAIN])
        git(fx, "add", "src/unified")
        expect_cli("check_diff_whitelist.py", "--base", "HEAD")
        (fx / "src/unified/extra.txt").write_bytes(b"extra")
        expect_failure("缺失或多余", lambda: check.load_unified_files(fx))
        name.write_bytes(b"")
        expect_failure("原版姓名", lambda: check.check_vanilla(files, vanilla))
        extra = vanilla / check.MAIN
        extra.parent.mkdir(parents=True)
        extra.write_bytes(b"collision")
        expect_failure("覆盖原版", lambda: check.check_vanilla(files, vanilla))
        (vanilla / "dlc").mkdir()
        with ZipFile(vanilla / "dlc/dlc000.zip", "w") as z:
            z.writestr(check.SEVEN.upper(), b"collision")
        expect_failure("覆盖 DLC", lambda: check.check_vanilla({check.SEVEN: b""}, vanilla))
        loose = vanilla / "dlc/dlc046_graveyard_of_empires"
        loose.mkdir()
        (loose / "dlc046.dlc").write_text("path = dlc/dlc046_graveyard_of_empires/\n", encoding="utf-8")
        hit = loose / check.RULE
        hit.parent.mkdir(parents=True)
        hit.write_bytes(b"collision")
        expect_failure("DLC 散装", lambda: check.check_vanilla({check.RULE: b""}, vanilla))
        (loose / "nested.dlc").write_text('path = "dlc/dlc046_graveyard_of_empires/nested"\n', encoding="utf-8")
        nested = loose / "nested" / check.SEVEN.upper()
        nested.parent.mkdir(parents=True)
        nested.write_bytes(b"collision")
        expect_failure("DLC 散装", lambda: check.check_vanilla({check.SEVEN: b""}, vanilla))

    # Exercise semantics independently of the outer byte pins.
    words = check.check_localisation(files)
    p = "localisation/simp_chinese/cbx45_biographies_l_simp_chinese.yml"
    for reason, line in [
        ("重复键", ' CBX45_MODE: "duplicate"'),
        ("非法本地化行", ' INVALID: "unterminated'),
        ("转引缺失", ' BAD: "prefix $MISSING$"'),
        ("转引循环", ' BAD: "$NEXT$"\n NEXT: "prefix $BAD$"'),
        ("空正文", ' BAD: " "'),
    ]:
        bad = files | {p: files[p] + ("\n" + line + "\n").encode()}
        expect_failure(reason, lambda: check.check_localisation(bad))
    expect_failure("BOM", lambda: check.check_localisation(files | {p: files[p][3:]}))
    for path, old, new, reason in [
        (check.RULE, b"SERVING", b"KEEP", "默认档"),
        (check.MAIN, b"CBIO_HOI120_zia_desc", b"CBIO_MISSING", "说明引用缺失"),
        (check.SEVEN, b"CBIO_EGY_muhammad_naguib_desc", b"CBIO_MISSING", "说明引用缺失"),
        (check.MAIN, b"Graveyard of Empires", b"Unknown", "关闭 DLC"),
        (check.SEVEN, b"option = CHECKED", b"option = KEEP", "规则保护"),
    ]:
        bad = files | {path: files[path].replace(old, new, 1)}
        expect_failure(reason, lambda: check.check_scripts(bad, words))
    print("OK  check_unified.py: 清单、内容、脚本例外、原版、转引、规则与身份入口")


def exercise_inherited_eof(root, fx, setup_git_fixture, git, vanilla):
    from check_rebuild_whitespace import GER_ADVISORS, unauthorized_whitespace

    # Windows TEMP may use an 8.3 alias. Match the canonical root used by common.ROOT.
    fx = fx.resolve(strict=True)

    def expect_inherited(stage):
        errors, count = unauthorized_whitespace(fx, vanilla, "HEAD")
        assert not errors and count == 1, (stage, errors, count)

    current = fx / "src/unified_v21" / GER_ADVISORS
    previous = fx / "src/shared" / GER_ADVISORS
    for source in (check.MANIFEST, check.V21_MANIFEST, previous.relative_to(fx), ".gitattributes"):
        (fx / source).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / source, fx / source)
    setup_git_fixture(fx)
    current.parent.mkdir(parents=True)
    shutil.copyfile(root / current.relative_to(fx), current)
    # New files must receive identical scrutiny before and after staging.
    expect_inherited("untracked")
    git(fx, "add", current.relative_to(fx).as_posix())
    expect_inherited("staged")
    for path, corrupt in (
        (current, lambda b: b + b"\n"),
        (current, lambda b: b.replace(b":", b": ", 1)),
        (previous, lambda b: b.replace(b":", b": ", 1)),
        (fx / check.MANIFEST, lambda b: b"{}"),
        (fx / check.V21_MANIFEST, lambda b: b"{}"),
    ):
        data = path.read_bytes()
        path.write_bytes(corrupt(data))
        errors, count = unauthorized_whitespace(fx, vanilla, "HEAD")
        assert count == 0 and any(GER_ADVISORS in e for e in errors), (path.relative_to(fx), errors, count)
        path.write_bytes(data)
    elsewhere = current.with_name("elsewhere.yml")
    elsewhere.write_bytes(current.read_bytes())
    errors, count = unauthorized_whitespace(fx, vanilla, "HEAD")
    assert count == 1 and any("elsewhere.yml" in e for e in errors), ("other file", errors, count)
    elsewhere.unlink()
    expect_inherited("restored")
    print("OK  v2.1: 旧词表尾行继承、两版正文与批准摘要、未跟踪及暂存空白")


def exercise_bilingual(fx, expect, vanilla, version, pin):
    """The public archive name changes, the installed name and path must not."""
    card = fx / "docs/CURRENT_BASELINE.md"
    old_card = card.read_bytes()
    card.write_text(f"- 当前版本：{version}\n", encoding="utf-8")
    en = vanilla / "localisation/english/nsb_characters_l_english.yml"
    en.parent.mkdir(parents=True, exist_ok=True)
    en.write_text('l_english:\n BUL_dimitrana_ivanova: "fixture"\n', encoding="utf-8-sig")
    files = check.audit(fx, version=version, vanilla=vanilla)
    if version == "v2.2":
        previous = check.load_unified_files(fx, "v2.1")
        assert previous.keys() == files.keys()
        assert [key for key in files if previous[key] != files[key]] == [check.MAIN]
        assert sha256_bytes(files[check.MAIN]) == check.V22_MAIN_SHA
    expect("check_unified.py", "--skip-vanilla")
    expect("plan_unified.py", "--check-vanilla")
    expect("build_release.py", "--version", version, "--targets", "full", error="unified")
    expect("build_release.py")
    for built in ("v2.0", "v2.1", "v2.2"):
        expect("verify_build.py", "--version", built)
        if built == version:
            break
    archive = fx / f"releases/china_bio_{version}.zip"
    with ZipFile(archive) as z:
        assert len(z.namelist()) == 101
        assert z.read("china_bio_v2.0.mod") == z.read("china_bio_v2.0/descriptor.mod")
        assert all(z.read("china_bio_v2.0/" + k) == v for k, v in files.items())
    stable = fx / "audit/baselines/unified_manifest.json"
    before = stable.read_bytes()
    if sha256_bytes(archive.read_bytes()) == pin:
        expect("build_release.py", "--baseline")
        expect("verify_build.py")
        expect("report_baseline.py")
        with ZipFile(archive, "a") as z:
            z.comment = b"tampered"
        expect("verify_build.py", error="合一基准清单")
    else:
        expect("build_release.py", "--baseline", error="仅可登记")
    assert stable.read_bytes() == before
    # Also test semantic checks in memory, without relying on the mapping pins to fail first.
    books = check.check_localisation(files, version)
    missing = dict(books, english={k:v for k,v in books["english"].items() if k != "CBIO_KAL_im_badmayev_desc"})
    expect_failure("说明引用缺失", lambda: check.check_scripts(files, missing, version))
    bad = files | {check.MAIN: files[check.MAIN].replace(b"Graveyard of Empires", b"Unknown", 1)}
    expect_failure("关闭 DLC", lambda: check.check_scripts(bad, books, version))
    entries = check.approved_entries(fx, version)
    for rel in (check.MAIN, *check.ICONS, "localisation/english/cbio_biographies_l_english.yml"):
        p = fx / entries[rel]["source"]
        p.write_bytes(files[rel] + b"tampered")
        expect_failure("SHA256", lambda: check.load_unified_files(fx, version))
        p.write_bytes(files[rel])
    card.write_bytes(old_card)
    print(f"OK  {version}: 双语脚本、字形、历史版本并存、默认构建与整包锁")
