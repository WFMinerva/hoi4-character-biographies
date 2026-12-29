"""只读核合一基准，合成译文故障仅进内存及 build/en/diagnostic-lab 临时目录。"""
from __future__ import annotations

import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import english_diagnostic as diag
import english_pack as pack
from common import ROOT, find_vanilla_reference, sha256_bytes
from plan_unified import key_values, plan
from test_english_pack import fixtures

ROOT_KEY = "CBIO_HOI120_nagumo_common_revision_desc"
FIRST = "CBIO_JAP_chuichi_nagumo_desc"
SECOND = "chuichi_nagumo_desc"
SIBLING = "CBIO_JAP_chuuichi_nagumo_desc"
IVANOVA = "CBIO_BUL_dimitrana_ivanova_desc"
MIXED = "BUL_dimitrana_ivanova_desc"
DUPLICATE = "BOL_bernardino_bilbao_rioja_air_chief_desc"
INDEPENDENT = "BOL_bernardino_bilbao_rioja_theorist_desc"
HOLDS = {ROOT_KEY: "二级转引", IVANOVA: "姓名拼接", DUPLICATE: "同文独立挂接"}


def selection(draft):
    return {k: sha256_bytes(v.encode()) for k, v in draft.items()}


class EnglishDiagnostic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        diag.check_out(diag.LAB / "temporary")
        diag.LAB.mkdir(parents=True, exist_ok=True)
        cls.vanilla = find_vanilla_reference()
        cls.members, _, cls.words, cls.targets = pack.base_files()
        cls.rows, cls.full = fixtures(cls.words)
        cls.index, cls.refs = pack.check_catalog(cls.rows, cls.words)
        cls.sample = {k: cls.full[k] for k in pack.SAMPLE}
        cls.inputs = dict(catalog=diag.json_bytes(cls.rows), selection=diag.json_bytes(selection(cls.sample)),
                          draft=diag.json_bytes(cls.sample), holds=diag.json_bytes(HOLDS))
        cls.outputs, cls.info = diag.diagnostic(cls.inputs, diag.VERSION, cls.vanilla)
        cls.files = {name: cls.outputs["payload/" + name] for name in (pack.BODY_PATH, pack.MIXED_PATH)}

    def test_actual_english_keys_and_blocked_manifest(self):
        info = diag.parse(self.outputs["manifest.json"])
        self.assertEqual((info["purpose"], info["status"], info["candidate"], info["approval"]),
                         ("diagnostic only", "blocked", False, False))
        c = info["counts"]
        self.assertEqual((c["keys"], c["missing_keys"], c["held"], c["blocked_by_hold"], c["not_selected"]),
                         (18, 7590, 3, 4, 7583))
        self.assertEqual((c["groups"], c["partial_groups"], c["selected_groups"]), (10, 1, 12))
        self.assertEqual((c["script_targets"], c["all_script_targets"], c["all_script_with_dependencies"]),
                         (5, 1526, 1539))
        coverage, gaps = info["coverage"], info["gaps"]
        self.assertEqual(coverage.keys() | gaps.keys(), self.words.keys())
        self.assertFalse(coverage.keys() & gaps.keys())
        self.assertEqual(gaps[SECOND]["target"], FIRST)
        self.assertEqual(gaps[SECOND]["blocked_by"], ROOT_KEY)
        self.assertEqual(gaps[MIXED]["blocked_by"], IVANOVA)
        self.assertIn(INDEPENDENT, coverage)
        self.assertEqual(coverage[INDEPENDENT]["owner"], DUPLICATE)
        self.assertTrue(all(v["blocked"] for v in info["gates"].values()))
        self.assertEqual(set(info["gates"]["script_targets"]["missing_keys"]), self.targets - coverage.keys())
        self.assertIn(ROOT_KEY, info["gates"]["script_with_dependencies"]["missing_keys"])
        self.assertEqual(set(info["gates"]["unsuffixed"]["missing_keys"]), pack.UNSUFFIXED)
        archive = self.outputs[diag.ARCHIVE]
        self.assertEqual(sha256_bytes(archive), info["zip_sha256"])
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            self.assertEqual(len(z.namelist()), 100)
            self.assertEqual({k: z.read(k) for k in self.members}, self.members)
            for name, content in self.files.items():
                self.assertEqual(z.read(pack.BASE + "/" + name), content)
        en = key_values(pack.BODY_PATH, self.files[pack.BODY_PATH])
        self.assertFalse(key_values(pack.MIXED_PATH, self.files[pack.MIXED_PATH]))
        self.assertEqual(en.keys(), coverage.keys())
        self.assertFalse(set(pack.resolve(en)[1].values()) & gaps.keys())

    def test_intermediate_alias_does_not_hide_sibling_or_root(self):
        held = {FIRST: "alias", MIXED: "only mixed", next(iter(pack.UNSUFFIXED)): "not selected"}
        gaps = diag.gaps_for(self.index, self.refs, self.sample, held)
        self.assertEqual({k for k in gaps if gaps[k]["selected"]}, {FIRST, SECOND, MIXED})
        self.assertEqual(gaps[SECOND]["blocked_by"], FIRST)
        self.assertTrue({ROOT_KEY, SIBLING, IVANOVA}.isdisjoint(gaps))
        self.assertTrue(all(gaps[k]["reason"] == "held" for k in held))

    def test_full_draft_with_actual_script_gap_stays_blocked(self):
        held = {ROOT_KEY: "script dependency", **dict.fromkeys(pack.UNSUFFIXED, "special key")}
        inputs = self.inputs | dict(draft=diag.json_bytes(self.full), selection=diag.json_bytes(selection(self.full)),
                                    holds=diag.json_bytes(held))
        _, info = diag.diagnostic(inputs, diag.VERSION, self.vanilla)
        gates = info["gates"]
        self.assertEqual(info["counts"]["selected_groups"], 3755)
        self.assertTrue(gates["script_targets"]["blocked"] and gates["unsuffixed"]["blocked"])
        self.assertIn(SIBLING, gates["script_targets"]["missing_keys"])
        self.assertIn(ROOT_KEY, gates["script_with_dependencies"]["missing_keys"])
        self.assertEqual(set(gates["unsuffixed"]["missing_keys"]), pack.UNSUFFIXED)
        self.assertEqual(info["status"], "blocked")
        with self.assertRaisesRegex(ValueError, "全量请走原验收"):
            diag.diagnostic(inputs | {"holds": b"{}"}, diag.VERSION, self.vanilla)
        with self.assertRaisesRegex(ValueError, "全量测试包"):
            pack.render(self.words, self.index, self.sample, "full")

    def test_input_faults(self):
        chosen = selection(self.sample)
        for draft, keys, holds in (
            ({}, {}, {}), (self.sample, {}, {}), (self.sample, chosen | {FIRST: "alias"}, {}),
            (self.sample, chosen | {ROOT_KEY: "changed"}, {}), (self.sample | {ROOT_KEY: "Edited"}, chosen, {}),
            (self.sample, chosen, []), (self.sample, chosen, {"unknown": "typo"}),
            (self.sample, chosen, {ROOT_KEY: "   "}), (self.sample, chosen, {FIRST: None}),
        ):
            with self.subTest(keys=list(keys), holds=holds), self.assertRaises(ValueError):
                diag.selected_values(self.words, self.targets, self.index, self.refs, draft, keys, holds)
        with self.assertRaisesRegex(ValueError, "JSON 重复键"):
            diag.parse(b'{"same":"a","same":"b"}')
        with self.assertRaisesRegex(ValueError, "v2.0"):
            diag.freeze(self.inputs, "v2.1", self.vanilla, self.members)
        with tempfile.TemporaryDirectory(dir=diag.LAB) as folder:
            fake = Path(folder)
            (fake / "launcher-settings.json").write_bytes(b'{"gameId":"hoi4","rawVersion":"x"}')
            with self.assertRaisesRegex(ValueError, "本体版本"):
                diag.freeze(self.inputs, diag.VERSION, fake, self.members)

    def test_overlay_faults(self):
        direct = self.files[pack.BODY_PATH]
        for data in (direct + b' ' + ROOT_KEY.encode() + b':0 "Leak"\n',
                     direct.replace(b"$CHI_fu_zuoyi_desc$", b"$missing$"),
                     direct.replace(b"$CHI_fu_zuoyi_desc$", b"$SHX_fu_zuoyi_desc$"),
                     direct.replace(b"$CHI_fu_zuoyi_desc$", b"$CBIO_LIB_edwin_barclay_desc$"),
                     direct.replace(b"Synthetic", b"Changed", 1), direct[3:]):
            with self.assertRaises(ValueError):
                diag.check_filtered(self.files | {pack.BODY_PATH: data}, self.info["coverage"], self.refs, HOLDS)
        with self.assertRaisesRegex(ValueError, "留置键泄漏"):
            diag.check_filtered(self.files, self.info["coverage"], self.refs, {INDEPENDENT: "forged coverage"})

    def test_outside_lab(self):
        for path in (ROOT / "releases", ROOT / "build/en/pilot05", diag.LAB, diag.LAB / "../other"):
            with self.assertRaises(ValueError):
                diag.check_out(path)

    def test_frozen_replay_and_no_overwrite(self):
        with tempfile.TemporaryDirectory(dir=diag.LAB) as folder:
            out = Path(folder).resolve() / "diagnostic"
            with self.assertRaisesRegex(ValueError, "未找到"):
                pack.stage_output(out, self.outputs, False)
            self.assertFalse(out.exists())
            pack.stage_output(out, self.outputs, True)
            for name, raw in self.inputs.items():
                self.assertEqual((out / f"frozen/{name}.json").read_bytes(), raw)
            digest = self.info["lock_sha256"]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(diag.main(["--out", str(out), "--verify", "--lock-sha256", digest]), 3)
            report = plan(ROOT, out / "payload", vanilla=self.vanilla)
            self.assertEqual(report["counts"], {"added": 2})
            with self.assertRaisesRegex(ValueError, "外部锁摘要"):
                diag.verify(out, self.vanilla, "0" * 64)
            for file in ("frozen/holds.json", "frozen/selection.json", "frozen/draft.json", "frozen/catalog.json"):
                path = out / file
                path.write_bytes(self.outputs[file] + b" ")
                with self.assertRaisesRegex(ValueError, "冻结输入"):
                    diag.verify(out, self.vanilla, digest)
                path.write_bytes(self.outputs[file])
            for file in ("manifest.json", diag.ARCHIVE, "payload/" + pack.BODY_PATH, "extra"):
                path = out / file
                path.write_bytes(b"tampered")
                with self.assertRaisesRegex(ValueError, "拒绝覆盖"):
                    pack.stage_output(out, self.outputs, True)
                self.assertEqual(path.read_bytes(), b"tampered")
                if file in self.outputs:
                    path.write_bytes(self.outputs[file])


if __name__ == "__main__":
    unittest.main()
