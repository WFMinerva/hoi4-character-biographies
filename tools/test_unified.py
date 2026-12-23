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
        setup_git_fixture(fx)
        shutil.copytree(root / "src/unified", fx / "src/unified")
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
        from test_plan_unified import exercise_plan
        exercise_plan(fx, files, run)
        expect_cli("check_unified.py", "--skip-vanilla")
        expect_cli("check_diff_whitelist.py", "--base", "HEAD")
        original = permit.read_bytes()
        broad = json.loads(original)
        broad["exceptions"][0]["allowed_regex"] = [".*"]
        permit.write_text(json.dumps(broad), encoding="utf-8")
        expect_cli("check_diff_whitelist.py", "--base", "HEAD", error="精确整文件批准")
        permit.write_bytes(original)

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
