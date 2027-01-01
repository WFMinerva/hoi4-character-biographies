"""Small input regressions, independent of installed DLC and local configuration."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import common


def exercise_inputs():
    sample = 'role={ # } desc = CBIO_ignored\n name="a\\\"#{\n}" desc\n= "CBIO_kept" }'
    assert [t.value for t in common.lex_script(sample)] == common.script_values(sample)
    assert list(common.iter_desc_assignments(sample)) == [(3, '"CBIO_kept"', ('role',))]
    for parse in (common.lex_script, common.script_values):
        try:
            parse('name = "unterminated\\"')
        except ValueError:
            pass
        else:
            raise AssertionError("转义引号错误地结束了字符串")

    with TemporaryDirectory(prefix="cbio_input_") as tmp:
        root = Path(tmp).resolve()
        ref = root / "reference"
        ref.mkdir()
        (ref / "vanilla_path.json").write_text(json.dumps({"path": str(ref)}), "utf8")
        env = dict(os.environ, CBIO_ROOT=str(root), HOI4_VANILLA_PATH=str(root / "missing"))

        def run(script, *args, error=None):
            proc = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name(script)), *args],
                                  cwd=root, env=env, capture_output=True, encoding="utf8")
            output = proc.stdout + proc.stderr
            if error is None:
                assert proc.returncode == 0, output
            else:
                assert proc.returncode != 0 and error in output, output
            return output

        with patch.object(common, "ROOT", root), patch.dict(os.environ, env):
            try:
                common.find_vanilla_reference()
            except FileNotFoundError as exc:
                assert "HOI4_VANILLA_PATH" in str(exc)
            else:
                raise AssertionError("显式失效路径回退到另一份安装")
            del os.environ["HOI4_VANILLA_PATH"]
            assert common.find_vanilla_reference() == ref
        run("audit_all.py", "--require-vanilla", "--skip-vanilla", error="--skip-vanilla")
        src = root / "src/shared"
        src.mkdir(parents=True)
        script = src / "sample.txt"
        lang = src / "sample.yml"
        lang.write_text('l_simp_chinese:\n CBIO_kept:0 "正常"\n', "utf-8-sig")
        script.write_text(sample, "utf8")
        assert "cbio_desc_refs=1" in run("check_localisation.py")
        run("check_script_structure.py")
        script.write_text(sample.replace("CBIO_kept", "CBIO_missing"), "utf8")
        run("check_localisation.py", error="CBIO_missing")
        lang.write_text('l_simp_chinese:\n CBIO_kept:0 "缺右引号\n', "utf-8-sig")
        run("check_localisation.py", error="非法本地化行")
        script.write_text('name = "unclosed\\"', "utf8")
        run("check_script_structure.py", error="未闭合")
        stale = root / "build/lite/other.txt"
        stale.parent.mkdir(parents=True)
        stale.write_bytes(b"preserve")
        from build_release import stage_legacy
        with patch("build_release.ROOT", root):
            stage_legacy("lite", "fresh", {"fresh.mod": b"new"})
            try:
                stage_legacy("lite", "fresh", {"other.txt": b"different"})
            except FileExistsError:
                pass
            else:
                raise AssertionError("旧版构建覆盖已有文件")
            leftover = stale.parent / "fresh/old.txt"
            leftover.parent.mkdir()
            leftover.write_bytes(b"other script")
            try:
                stage_legacy("lite", "fresh", {"fresh/current.txt": b"new"})
            except FileExistsError:
                assert not leftover.with_name("current.txt").exists()
                assert leftover.read_bytes() == b"other script"
            else:
                raise AssertionError("旧版同版本暂存混装")
        assert stale.read_bytes() == b"preserve"
    print("OK  脚本引号、注释、带引号引用、语言行、审计参数、原版引用和暂存保护")
