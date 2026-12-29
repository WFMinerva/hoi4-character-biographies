"""构造或逐项复验 v2.0 加英文词表的隔离测试包。不授予译审通过、发行或安装权限。"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import io
import json
from pathlib import Path
import re
import tempfile
import unicodedata
import zipfile

from build_release import encode_unified_zip, unified_members
from check_unified import (ENTRY, MAIN, PLACEHOLDER, RESIDUE, SEVEN, VANILLA_NAME, check_localisation,
                           check_path, check_scripts, check_vanilla, decode, require, unique_object)
from common import ROOT, find_vanilla_reference, sha256_bytes
from plan_unified import key_values
from rebuild_with_vanilla import parse_script

BASE = "china_bio_v2.0"
BODY_PATH = "localisation/english/cbio_biographies_l_english.yml"
MIXED_PATH = "localisation/replace/english/cbio_biography_names_l_english.yml"
UNSUFFIXED = {"CBX_UNIFIED_PER_CROWN_046", "CBX_UNIFIED_BUL_IVAN_SAPUNDZHIEV"}
SAMPLE = {
    "CBIO_LIB_edwin_barclay_desc", "POLITICS_EDWIN_BARCLAY_DESC", "CBIO_LIB_benjamin_o_davis_desc",
    "CBIO_LIB_john__r_fox_desc", "CBIO_LIB_won_loy_chan_desc", "CBIO_USA_franklin_delano_roosevelt_desc",
    "CBIO_USA_douglas_macarthur_desc", "CBIO_HOI120_nagumo_common_revision_desc",
    "CBIO_JAP_tadashige_daigo_desc", "CBIO_BUL_dimitrana_ivanova_desc", "CHI_fu_zuoyi_desc",
    "BOL_bernardino_bilbao_rioja_air_chief_desc",
}
# These six base-game keys carry names. Only their exact prefixes may be extended.
PREFIXES = {
    "BUL_atanas_pavlov_zhilkov_bftb_desc": "Atanas Pavlov Zhilkov",
    "BUL_dimitrana_ivanova_desc": "$BUL_dimitrana_ivanova$",
    "BUL_ivan_sapundzhiev_desc": "Ivan Hristov Sapundzhiev",
    "BUL_konstantin_lukash_desc": "Konstantin Ludvig Lukash",
    "BUL_sava_ivanov_desc": "Sava Nikolov Ivanov",
    "BUL_trifon_trifonov_desc": "Trifon Yordanov Trifonov",
}
BREAK = r"\n\n"


def base_files():
    members = unified_members("v2.0")
    manifest = json.loads((ROOT / "audit/baselines/unified_manifest.json").read_bytes(), object_pairs_hook=unique_object)
    paths = {("__outer__/" + name if name == BASE + ".mod" else name.removeprefix(BASE + "/")):
             (len(data), sha256_bytes(data)) for name, data in members.items()}
    require(len(paths) == len(manifest["files"]) == 98 and paths == {
        row["path"]: (row["size"], row["sha256"]) for row in manifest["files"]
    }, "基版 98 份成员与登记不符")
    payload = {name.removeprefix(BASE + "/"): data for name, data in members.items()
               if name.startswith((BASE + "/common/", BASE + "/localisation/"))}
    require(len(payload) == 95, "基版游戏载荷数不符")
    books = check_localisation(payload)
    check_scripts(payload, books)
    words = {k: v for k, v in books["simp_chinese"].items()
             if k in UNSUFFIXED or (k.lower().endswith("_desc") and not k.startswith("CBX45_"))}
    require(len(words) == 7608 and not words.keys() & books["english"].keys(), "描述键数量或既有英语冲突")
    targets = {a.value.strip('"') for path in (MAIN, SEVEN)
               for a in parse_script(decode(path, payload[path]), {"desc", "set_leader_description"}).assignments}
    require(len(targets) == 1526 and targets <= words.keys(), "脚本直接目标偏离合一版")
    return members, payload, words, targets


def vanilla_names(vanilla, keys):
    """Conservatively reject newly colliding keys, including DLC and changed name prefixes."""
    expected = PREFIXES | {VANILLA_NAME: "Dimitrana Ivanova"}
    wanted = {k.casefold() for k in (*keys, VANILLA_NAME)}
    seen = {}

    def scan(source, raw):
        for line in raw.decode("utf-8-sig").splitlines():
            token = re.match(r"\s*([\w.-]+):", line)
            if not token or token[1].casefold() not in wanted:
                continue
            m = ENTRY.fullmatch(line)
            require(m and m[1] not in seen and m[1] in expected and m[2] == expected[m[1]],
                    f"原版英文冲突或姓名变动 {source} {token[1]}")
            seen[m[1]] = m[2]

    for folder in (vanilla / "localisation", vanilla / "dlc"):
        for path in folder.rglob("*_l_english.yml", case_sensitive=False):
            scan(path, path.read_bytes())
    for path in (vanilla / "dlc").rglob("*.zip"):
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if name.casefold().endswith("_l_english.yml"):
                    scan(name, archive.read(name))
    require(seen == expected, f"原版英文姓名缺失 {sorted(expected.keys() - seen.keys())}")


def resolve(words):
    """Follow each translated description to a body, preserving the original alias chain."""
    bodies, refs = {}, {}
    for key, value in words.items():
        if key in PREFIXES:
            prefix, sep, value = value.partition(BREAK)
            require(prefix and sep and PLACEHOLDER.fullmatch(value), f"姓名拼接异常 {key}")
        m = PLACEHOLDER.fullmatch(value)
        if m:
            refs[key] = m[1]
        else:
            require("$" not in value, f"未识别的占位符 {key}")
            bodies[key] = value
    for key in refs:
        chain, current = set(), key
        while current not in bodies:
            require(current not in chain, f"转引循环 {key} → {current}")
            require(current in refs, f"缺转引目标 {key} → {current}")
            chain.add(current)
            current = refs[current]
        for item in chain:
            bodies[item] = bodies[current]
    return bodies, refs


def check_catalog(rows, words):
    bodies, refs = resolve(words)
    groups = defaultdict(set)
    for key, value in bodies.items():
        groups[value].add(key)
    require(isinstance(rows, list) and len(rows) == len(groups) == 3755, "底表应有 3755 种原始正文")
    require(len(refs) == 1298 and PREFIXES.keys() <= refs.keys(), "合一版转引或拼接数量不符")
    index, seen = {}, set()
    for row in rows:
        key, zh, keys = row["key"], row["zh"], row["keys"]
        require(key not in refs and key in words and words[key] == zh and zh not in seen
                and row["sha"] == sha256_bytes(zh.encode()), f"代表键、简中原值或摘要不符 {key}")
        require(isinstance(keys, list) and len(keys) == len(groups[zh]) and set(keys) == groups[zh],
                f"关联键遗漏、重复或错组 {key}")
        seen.add(zh)
        index[key] = row
    require(SAMPLE <= index.keys(), "缺固定的 12 篇试样代表键")
    return index, refs


def entry_points(vanilla, words, targets, refs, index):
    """Keep possible advisor lookups distinct from confirmed script targets and their aliases."""
    closure = set(targets)
    while more := {refs[k] for k in closure if k in refs} - closure:
        closure.update(more)
    require(len(closure) == 1539, "脚本与正向转引目标数量异常")
    advisors = {a.value.strip('"') + "_desc"
                for path in (vanilla / "common/characters").glob("*.txt")
                for a in parse_script(path.read_text("utf-8-sig"), {"idea_token"}).assignments
                if a.ancestors[-1:] == ("advisor",)} & words.keys()
    require(len(advisors) == 2499, "本体顾问后缀候选发生变化")
    for key, row in index.items():
        if "advisors" in row:
            require(set(row["advisors"]) == advisors.intersection(row["keys"]), f"顾问候选错组 {key}")
    return closure, advisors


def english_value(key, zh, text, notes):
    require(isinstance(text, str) and text and text == text.strip(), f"空译文或首尾空白 {key}")
    text = text.replace(r"\n", "\n")
    require(text.count("\n") == zh.count(r"\n") and "\n" not in text.replace("\n\n", ""),
            f"段落换行数量或位置异常 {key}")
    flat = text.replace("\n", " ")
    require(flat.isprintable() and re.search(r"[a-zA-Z]", flat) and not RESIDUE.search(flat)
            and not re.search(r"[$§£\[\]{}\\#]|https?://|(?i:\b(?:TODO|FIXME|TBD)\b)", flat)
            and all(not c.isalpha() or unicodedata.name(c, "").startswith("LATIN ") for c in flat)
            and not re.search(r"[\u3000-\u303f\uff00-\uffef]", flat), f"非英文、占位符或审稿残留 {key}")
    require(text.count('"') % 2 == 0, f"双引号未配对 {key}")
    years = set(re.findall(r"(?<!\d)(1[5-9]\d\d|20\d\d)年", zh))
    missing = years - set(re.findall(r"(?<!\d)\d{4}(?!\d)", flat))
    require(not missing, f"缺原文明确年份 {key} {sorted(missing)}")

    # Month names, spelled-out numbers and quote style differ by language. Keep deltas for review.
    def numbers(value):
        return Counter(re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", value)))

    a, b = numbers(zh), numbers(flat)
    if a != b or zh.count('"') != text.count('"') or len(flat) < len(zh):
        notes[key] = dict(zh_only=dict(a - b), en_only=dict(b - a), quotes=[zh.count('"'), text.count('"')],
                          lengths=[len(zh), len(flat)])
    return text.replace('"', r'\"').replace("\n", r"\n")


def render(words, index, draft, stage):
    required = SAMPLE if stage == "sample" else set(index)
    require(stage in ("sample", "full") and isinstance(draft, dict) and draft.keys() == required,
            "隔离样包须正好 12 篇，全量测试包须正好 3755 篇，均按代表正文键提供")
    notes, values, owners = {}, {}, {}
    for key in sorted(required):
        row = index[key]
        value = english_value(key, row["zh"], draft[key], notes)
        for other in row["keys"]:
            original = words[other]
            owners[other] = key
            if other in PREFIXES:
                values[other] = PREFIXES[other] + BREAK + original.split(BREAK)[1]
            else:
                values[other] = original if "$" in original else value
    require(len(values) == (25 if stage == "sample" else 7608), "关联键数量不符")
    additions = {}
    for path, mixed in ((BODY_PATH, False), (MIXED_PATH, True)):
        lines = [f' {k}:0 "{v}"' for k, v in sorted(values.items()) if (k in PREFIXES) == mixed]
        additions[path] = ("l_english:\n" + "\n".join(lines) + "\n").encode("utf-8-sig")
    return additions, owners, notes


def validate_overlay(files, words, refs, owners, draft, targets):
    require(set(files) == {BODY_PATH, MIXED_PATH}, "英文增量路径错误")
    direct = key_values(BODY_PATH, files[BODY_PATH])
    mixed = key_values(MIXED_PATH, files[MIXED_PATH])
    require(mixed.keys() == PREFIXES.keys() & owners.keys() and not direct.keys() & PREFIXES.keys(),
            "姓名替换范围错误")
    values = direct | mixed
    require(values.keys() == owners.keys(), "英文键有缺失或额外键")
    bodies, links = resolve(values)
    require(links == {k: v for k, v in refs.items() if k in values}, "英文转引目标与简中不一致")
    for key, raw in mixed.items():
        require(raw == PREFIXES[key] + BREAK + "$" + refs[key] + "$", f"原版姓名或拼接被改动 {key}")
    coverage = {}
    for key, body in sorted(bodies.items()):
        owner = owners[key]
        require(body.replace(r'\"', '"').replace(r"\n", "\n") == draft[owner].replace(r"\n", "\n"),
                f"正文与输入不符 {key}")
        coverage[key] = dict(owner=owner, target=links.get(key), script=key in targets,
                             kind="mixed" if key in mixed else "alias" if key in links else "body",
                             source_sha256=sha256_bytes(words[key].encode()),
                             value_sha256=sha256_bytes(values[key].encode()))
    if len(draft) == 3755:
        require(targets <= bodies.keys() and UNSUFFIXED <= bodies.keys(), "遗漏脚本目标或无后缀正文")
    return coverage


def candidate(catalog_bytes, draft_bytes, stage, vanilla):
    members, payload, words, targets = base_files()
    rows = json.loads(catalog_bytes, object_pairs_hook=unique_object)
    draft = json.loads(draft_bytes, object_pairs_hook=unique_object)
    index, refs = check_catalog(rows, words)
    additions, owners, notes = render(words, index, draft, stage)
    coverage = validate_overlay(additions, words, refs, owners, draft, targets)
    require(not payload.keys() & additions.keys(), "覆盖已发布文件")
    payload.update(additions)
    check_vanilla(payload, vanilla)
    vanilla_names(vanilla, words)
    closure, advisors = entry_points(vanilla, words, targets, refs, index)
    for key, item in coverage.items():
        item.update(script_or_dependency=key in closure, advisor_candidate=key in advisors)
    members.update({f"{BASE}/{name}": data for name, data in additions.items()})
    archive = encode_unified_zip(members)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        require(len(z.namelist()) == len(members) == 100 and sorted(z.namelist()) == sorted(members)
                and all(z.read(k) == d for k, d in members.items()), "ZIP 路径或内容不符")
    counts = dict(Counter(item["kind"] for item in coverage.values()))
    counts.update(groups=len(draft), keys=len(coverage), script_targets=len(targets & coverage.keys()),
                  script_with_dependencies=len(closure & coverage.keys()), advisor_candidates=len(advisors & coverage.keys()),
                  all_script_targets=len(targets), preserved_members=98, added_files=2, number_or_style_notes=len(notes))
    manifest = dict(baseline="v2.0", stage=stage, approval=False, purpose="isolated game test only",
                    counts=counts, zip_sha256=sha256_bytes(archive),
                    catalog_sha256=sha256_bytes(catalog_bytes), draft_sha256=sha256_bytes(draft_bytes),
                    members={k: sha256_bytes(v) for k, v in members.items()}, coverage=coverage,
                    number_or_style_notes=notes)
    outputs = {f"payload/{name}": data for name, data in payload.items()}
    outputs[f"{BASE}-en-{stage}.zip"] = archive
    outputs["manifest.json"] = (json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
    return outputs, manifest


def verify_output(out, expected):
    require(out.is_dir(), f"未找到隔离输出，首次生成须加 --apply {out}")
    found = set()
    for item in out.rglob("*"):
        check_path(out, item)
        path = item.relative_to(out).as_posix()
        if item.is_dir():
            require(any(name.startswith(path + "/") for name in expected), f"多余目录 {path}")
            continue
        require(item.is_file() and path in expected and item.read_bytes() == expected[path],
                f"已有隔离输出不同或混入异物，拒绝覆盖 {path}")
        found.add(path)
    require(found == expected.keys(), f"隔离输出缺件 {sorted(expected.keys() - found)}")


def stage_output(out, expected, apply):
    out = out.absolute()
    build = ROOT / "build"
    check_path(build, out)
    require(out != build, "输出必须是本工作树 build 下的独立目录")
    if apply and not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        # A failed build never leaves a half-written candidate under its final name.
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            folder = Path(tmp).resolve() / "new"
            for rel, data in expected.items():
                path = folder / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as handle:
                    handle.write(data)
            verify_output(folder, expected)
            folder.rename(out)
    verify_output(out, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True, help="3755 组原文与关联键 JSON 数组")
    parser.add_argument("--draft", type=Path, required=True, help="代表正文键到英文纯文本的 JSON 对象")
    parser.add_argument("--stage", required=True, choices=("sample", "full"))
    parser.add_argument("--out", required=True, type=Path, help="本工作树 build 下独立目录")
    parser.add_argument("--apply", action="store_true", help="首次生成，已有目录仅核对")
    args = parser.parse_args()
    try:
        outputs, info = candidate(args.catalog.read_bytes(), args.draft.read_bytes(), args.stage, find_vanilla_reference())
        stage_output(args.out, outputs, args.apply)
    except (OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"ERROR english_pack: {exc}\n")
    print(f"隔离测试包已核对，未判定译审或发布资格 {args.out} sha256={info['zip_sha256']}")
    print(json.dumps(info["counts"], sort_keys=True))


if __name__ == "__main__":
    main()
