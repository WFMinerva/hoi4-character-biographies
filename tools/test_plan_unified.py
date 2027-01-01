"""Disposable cases for the read-only migration preview, called from self_test.py."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from common import sha256_bytes
from check_unified import MAIN, SEVEN, RULE, V21_MAIN_SHA, V22_MAIN_SHA, load_unified_files
from plan_unified import candidate_root
from test_unified import expect_failure


def exercise_plan(fx, files, run):
    def snapshot(root: Path):
        return {p.relative_to(root).as_posix(): (p.stat().st_mtime_ns, sha256_bytes(p.read_bytes()))
                for p in root.rglob("*") if p.is_file() and ".git" not in p.parts}

    def preview(code, *args):
        result = run("plan_unified.py", fx, "--json", *args)
        data = json.loads(result.stdout)
        if result.returncode != code or data["approval"] is not False:
            raise AssertionError(result.stdout[:500])
        return data

    initial = snapshot(fx)
    assert not preview(0)["changes"]
    assert preview(0, "--check-vanilla")["vanilla_checked"]
    with TemporaryDirectory(prefix="cbio_plan_") as tmp:
        # Windows runners may expose TEMP via an 8.3 alias such as RUNNER~1.
        candidate = Path(tmp).resolve(strict=True)
        args = ("--candidate", str(candidate))
        for rel, data in files.items():
            p = candidate / rel
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(data)
        assert not preview(0, *args)["changes"]
        via_parent = candidate / "common" / ".."
        assert not preview(0, "--candidate", str(via_parent))["changes"]
        # CI may lack permission to create real directory links.
        for kind in ("is_symlink", "is_junction"):
            with patch.object(Path, kind, lambda p: p == candidate / "common"):
                expect_failure("链接", lambda: candidate_root(via_parent))
        (candidate / MAIN).write_bytes(files[MAIN] + b"# review\n")
        (candidate / SEVEN).unlink()
        (candidate / RULE).with_name("future.txt").write_bytes(b"new_rule = { }\n")
        loc = "localisation/simp_chinese/cbx45_biographies_l_simp_chinese.yml"
        (candidate / loc).write_bytes(files[loc] + b'\n NEW_KEY:0 "test"\n')
        before = snapshot(candidate)
        report = preview(1, *args)
        assert report["counts"] == {"modified": 2, "removed": 1, "added": 1}
        assert next(r for r in report["changes"] if r["path"] == loc)["keys"]["added"] == ["NEW_KEY"]
        assert snapshot(candidate) == before
        (candidate / "AGENTS.md").write_text("unwanted metadata", encoding="utf-8")
        assert "超出合一载荷" in preview(2, *args)["error"]
    with TemporaryDirectory(prefix="cbio_plan_light_") as tmp:
        candidate = Path(tmp).resolve(strict=True)
        for rel, data in load_unified_files(fx, "v2.2").items():
            path = candidate / rel
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        args = ("--candidate", str(candidate))
        assert not preview(0, "--version", "v2.2")["changes"]
        assert not preview(0, "--version", "v2.2", *args)["changes"]
        report = preview(1, "--version", "v2.1", *args)
        assert report["counts"] == {"modified": 1}
        change, = report["changes"]
        assert (change["path"], change["before"], change["after"]) == (MAIN, V21_MAIN_SHA, V22_MAIN_SHA)
    assert snapshot(fx) == initial, "迁移预览写入工作树"
    print("OK  plan_unified.py: 工作副本、候选差异、改词、越界、无写入")
