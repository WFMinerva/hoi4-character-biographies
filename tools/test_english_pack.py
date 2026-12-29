"""故障样本使用合成英文，只在内存和 build/pack-tests 临时目录内构建。"""
from __future__ import annotations

from collections import defaultdict
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
import zipfile

import english_pack as pack
from common import ROOT, find_vanilla_reference, sha256_bytes
from plan_unified import plan


def fixtures(words):
    groups = defaultdict(list)
    for key, raw in words.items():
        while "$" in raw:
            raw = words[raw.split("$")[-2]]
        groups[raw].append(key)
    rows, strings = [], {}
    for i, (value, keys) in enumerate(groups.items()):
        key = next((k for k in keys if k in pack.SAMPLE), next(k for k in keys if words[k] == value))
        rows.append(dict(key=key, zh=value, sha=sha256_bytes(value.encode()), keys=keys))
        dates = " ".join(re.findall(r"\d+", value))
        strings[key] = f'Synthetic "quotation" {i} {dates}.' + ("\n\nTest." if r"\n" in value else "")
    return rows, strings


class EnglishPack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.members, _, cls.words, cls.targets = pack.base_files()
        cls.rows, cls.draft = fixtures(cls.words)
        cls.index, cls.refs = pack.check_catalog(cls.rows, cls.words)
        cls.sample = {k: cls.draft[k] for k in pack.SAMPLE}
        cls.files, cls.owners, _ = pack.render(cls.words, cls.index, cls.sample, "sample")
        cls.tmp = ROOT / "build/pack-tests"
        cls.tmp.mkdir(parents=True, exist_ok=True)

    def test_full_coverage(self):
        files, owners, _ = pack.render(self.words, self.index, self.draft, "full")
        actual = pack.validate_overlay(files, self.words, self.refs, owners, self.draft, self.targets)
        self.assertEqual(len(actual), 7608)
        self.assertEqual(sum(x["kind"] == "alias" for x in actual.values()), 1292)
        self.assertEqual(sum(x["kind"] == "mixed" for x in actual.values()), 6)
        self.assertEqual(sum(x["script"] for x in actual.values()), 1526)
        self.assertEqual(actual["LIT_jonas_Cernius_desc"]["target"], actual["LIT_jonas_cernius_desc"]["target"])
        self.assertTrue(pack.UNSUFFIXED <= actual.keys())
        self.assertIn(br"\n\nTest.", files[pack.BODY_PATH])
        self.assertIn(br'\"quotation\"', files[pack.BODY_PATH])

    def test_exact_pilot(self):
        outputs, info = pack.candidate(json.dumps(self.rows).encode(), json.dumps(self.sample).encode(),
                                      "sample", find_vanilla_reference())
        self.assertFalse(info["approval"])
        self.assertEqual(info["counts"]["keys"], 25)
        self.assertEqual(info["counts"]["groups"], 12)
        self.assertEqual(info["counts"]["script_targets"], 6)
        self.assertEqual(info["counts"]["advisor_candidates"], 10)
        self.assertEqual(info["coverage"]["SHX_fu_zuoyi_desc"]["target"], "CHI_fu_zuoyi_desc")
        self.assertIn(br"$BUL_dimitrana_ivanova$\n\n$CBIO_BUL_dimitrana_ivanova_desc$", self.files[pack.MIXED_PATH])
        with zipfile.ZipFile(io.BytesIO(outputs["china_bio_v2.0-en-sample.zip"])) as z:
            self.assertEqual(len(z.namelist()), 100)
            self.assertEqual({name: z.read(name) for name in self.members}, self.members)
        with tempfile.TemporaryDirectory(dir=self.tmp) as root:
            out = Path(root).resolve() / "sample"
            with self.assertRaisesRegex(ValueError, "未找到"):
                pack.stage_output(out, outputs, False)
            self.assertFalse(out.exists())
            pack.stage_output(out, outputs, True)
            pack.stage_output(out, outputs, False)
            report = plan(ROOT, out / "payload", vanilla=find_vanilla_reference())
            self.assertEqual(report["counts"], {"added": 2})
            self.assertEqual(sorted(len(x["keys"]["added"]) for x in report["changes"]), [1, 24])
            stray = out / "extra"
            stray.write_bytes(b"unrelated")
            with self.assertRaisesRegex(ValueError, "异物"):
                pack.stage_output(out, outputs, True)
            self.assertEqual(stray.read_bytes(), b"unrelated")

    def test_reject_overwrite_and_wrong_destination(self):
        with tempfile.TemporaryDirectory(dir=self.tmp) as root:
            out = Path(root).resolve()
            file = out / "original"
            file.write_bytes(b"unchanged")
            with self.assertRaisesRegex(ValueError, "拒绝覆盖"):
                pack.stage_output(out, {"original": b"changed"}, True)
            self.assertEqual(file.read_bytes(), b"unchanged")
        for unsafe in (ROOT / "releases", ROOT / "build", ROOT / "build/../src/unified"):
            with self.assertRaises(ValueError):
                pack.stage_output(unsafe, {}, False)

    def test_scope(self):
        for draft, stage in ((self.sample, "full"), (self.draft, "sample"), ({}, "sample"),
                             (self.sample | {"unrelated": "text"}, "sample")):
            with self.assertRaisesRegex(ValueError, "隔离样包"):
                pack.render(self.words, self.index, draft, stage)

    def test_reject_misgrouped_catalog(self):
        first = self.rows[0]
        for edit in (dict(sha="wrong"), dict(key="wrong"), dict(zh=first["zh"] + "-"),
                     dict(keys=first["keys"] * 2), dict(keys=self.rows[1]["keys"])):
            with self.subTest(field=list(edit)), self.assertRaises(ValueError):
                pack.check_catalog([first | edit, *self.rows[1:]], self.words)

    def test_reject_invalid_text(self):
        for text in ("", "中英 text", "Review: §Ytest§!", "Note [GetName]", "$KEY$", "Latin 文字",
                     "Text\nanother", "Draft #1", "Incomplete \"quote", "Note TODO", "T\u200bext"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                pack.english_value("test", "原文", text, {})
        with self.assertRaisesRegex(ValueError, "缺原文明确年份"):
            pack.english_value("test", "1928年生。", "Born in 1929.", {})
        with self.assertRaisesRegex(ValueError, "段落"):
            pack.english_value("test", r"甲\n\n乙", "A and B.", {})
        notes = {}
        self.assertEqual(pack.english_value("example", "1928年5月", "May 1928", notes), "May 1928")
        self.assertEqual(notes["example"]["zh_only"], {"5": 1})

    def test_overlay_faults(self):
        direct = self.files[pack.BODY_PATH]
        mixed = self.files[pack.MIXED_PATH]
        for path, data, reason in (
            (pack.BODY_PATH, direct[3:], "BOM"),
            (pack.BODY_PATH, direct.replace(b"l_english:", b"l_simp_chinese:"), "语言头"),
            (pack.BODY_PATH, direct + direct.splitlines(keepends=True)[1], "重复键"),
            (pack.BODY_PATH, direct.replace(b"$CHI_fu_zuoyi_desc$", b"$missing$"), "缺转引目标"),
            (pack.BODY_PATH, direct.replace(b"$CHI_fu_zuoyi_desc$", b"$SHX_fu_zuoyi_desc$"), "转引循环"),
            (pack.BODY_PATH, direct.replace(b"$CHI_fu_zuoyi_desc$", b"$CBIO_LIB_edwin_barclay_desc$"), "转引目标"),
            (pack.BODY_PATH, direct.replace(b'Synthetic', b'Changed', 1), "正文与输入不符"),
            (pack.MIXED_PATH, mixed.replace(b"$BUL_dimitrana_ivanova$", b"Wrong Name"), "原版姓名"),
            (pack.MIXED_PATH, mixed.replace(br"\n\n", br"\n"), "姓名拼接"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                pack.validate_overlay(self.files | {path: data}, self.words, self.refs, self.owners,
                                      self.sample, self.targets)

    def test_duplicate_json_keys(self):
        with self.assertRaisesRegex(ValueError, "JSON 重复键"):
            json.loads('{"test":"A","test":"B"}', object_pairs_hook=pack.unique_object)

    def test_vanilla_key_collision(self):
        with tempfile.TemporaryDirectory(dir=self.tmp) as root:
            game = Path(root).resolve()
            (game / "dlc").mkdir()
            with zipfile.ZipFile(game / "dlc/fixture.zip", "w") as z:
                z.writestr("localisation/english/fixture_l_english.yml", 'l_english:\n CHI_fu_zuoyi_desc: "Text"\n')
            with self.assertRaisesRegex(ValueError, "原版英文冲突"):
                pack.vanilla_names(game, self.words)


if __name__ == "__main__":
    unittest.main()
