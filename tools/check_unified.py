"""Read-only checks for the approved unified payload, independent of the legacy editions."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import zipfile

from common import ROOT, find_vanilla_reference, lex_script, sha256_bytes
from rebuild_with_vanilla import parse_script

CANDIDATE_SHA256 = "9e544e8715cc056505d1fc9e280a58d5eb9979d1139e314d3a1e72d6daab3587"
# Derived independently from the accepted archive and unchanged v130i shared files.
# Pin the mapping as well as its bytes. Editing both the manifest and a file must fail.
MAPPING_SHA256 = "829a4457473bd9964edce96fcc758132c7bdd7488c0040f1da83210a7e1e6681"
MANIFEST = "audit/allowlists/unified.json"
RULE = "common/game_rules/cbx45_biographies.txt"
MAIN = "common/on_actions/cbx45_biographies.txt"
SEVEN = "common/on_actions/cbx158_seven.txt"
SCRIPT_HASHES = {
    RULE: "5c097b78bfed38253297b6f6c1bb18decfe04e0e0479fc1e46273759a569ada2",
    MAIN: "65cb1e662ce5420e9e7db6b5ef8bae506d65a841fc53d0fdc1e5d7fd6cd83def",
    SEVEN: "605e4477d721622abd6df4e73b3a9f6922348872f173c694a2dc5a33ddf1f3d8",
}
OPERATION = "unified_script_addition"
VANILLA_NAME = "BUL_dimitrana_ivanova"
VANILLA_NAME_FILE = "localisation/simp_chinese/nsb_characters_l_simp_chinese.yml"
ENTRY = re.compile(r'\s*([A-Za-z0-9_.-]+):\d*\s+"((?:[^"\\]|\\.)*)"\s*(?:#.*)?')
PLACEHOLDER = re.compile(r"\$([A-Za-z0-9_.-]+)\$")
RESIDUE = re.compile(r"(^|[：:])\s*自检\s*|§[Y!GRTB]|\x60{3}|---option|^(资料来源|参考资料|Sources?)\s*[：:]")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, f"JSON 重复键 {name}")
        result[name] = value
    return result


def check_path(root: Path, path: Path):
    require(path.resolve() == path and path.is_relative_to(root), f"文件越界或链接 {path}")
    require(not path.is_symlink() and not path.is_junction(), f"不允许链接 {path}")


def approved_entries(root: Path = ROOT):
    """Read the pinned mapping independently of proposed edits to the source files."""
    root = Path(root).resolve()
    manifest = root / MANIFEST
    check_path(root, manifest)
    doc = json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    require(isinstance(doc, dict) and doc.get("version") == "v2.0"
            and doc.get("candidate_sha256") == CANDIDATE_SHA256, "合一版本或批准包 SHA256 不符")
    entries = doc.get("files")
    require(isinstance(entries, dict) and len(entries) == 95, "合一清单应有 95 项")
    canonical = json.dumps(entries, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    require(sha256_bytes(canonical) == MAPPING_SHA256, "合一清单文件、来源或哈希偏离批准包")
    return entries


def load_unified_files(root: Path = ROOT) -> dict[str, bytes]:
    """Return only the 95 approved game-relative payloads. No descriptors or cover."""
    root = Path(root).resolve()
    entries = approved_entries(root)
    wanted = {v["source"] for v in entries.values() if v["source"].startswith("src/unified/")}
    actual = set()
    base = root / "src/unified"
    check_path(root, base)
    for p in base.rglob("*"):
        check_path(root, p)
        if not p.is_dir() and p.relative_to(base).as_posix() != "AGENTS.md":
            actual.add(p.relative_to(root).as_posix())
    require(actual == wanted and len(actual) == 25, f"合一源码缺失或多余 {sorted(actual ^ wanted)}")
    files = {}
    for rel, row in entries.items():
        src = row["source"]
        require(src in ("src/unified/" + rel, "src/shared/" + rel), f"合一来源路径不符 {src}")
        path = root / src
        check_path(root, path)
        data = path.read_bytes()
        require(sha256_bytes(data) == row["sha256"], f"合一内容 SHA256 不符 {src}")
        files[rel] = data
    return files


def loose_dlc_roots(vanilla: Path):
    """Include loose packs and explicit path mounts, with or without quotes or a trailing slash."""
    dlc = vanilla / "dlc"
    roots = {d for d in dlc.glob("*") if d.is_dir()}
    for descriptor in dlc.rglob("*.dlc"):
        tokens = lex_script(descriptor.read_text("utf-8-sig"))
        for i, token in enumerate(tokens):
            if token.value != "path" or token.quoted:
                continue
            require(i + 2 < len(tokens) and tokens[i + 1].value == "=", f"DLC 挂载语法异常 {descriptor}")
            rel = Path(tokens[i + 2].value.strip('"').replace("\\", "/"))
            require(rel.parts and rel.parts[0].casefold() == "dlc" and ".." not in rel.parts,
                    f"DLC 挂载路径异常 {descriptor}")
            roots.add(vanilla / rel)
    for root in sorted(roots):
        require(root.resolve().is_relative_to(dlc.resolve()) and root.is_dir(), f"DLC 挂载目录异常 {root}")
        yield root


def check_vanilla(files: dict[str, bytes], vanilla: Path):
    require(vanilla and vanilla.is_dir(), "合一审计需要原版参考目录或 HOI4_VANILLA_PATH")
    # Match case-insensitively on CI and Windows alike, including compressed DLC files.
    folded = {k.casefold() for k in files}
    folders = {Path(k).parent.as_posix() for k in files}
    for root in (vanilla, *loose_dlc_roots(vanilla)):
        label = "原版" if root == vanilla else "DLC 散装"
        for folder in folders:
            for directory in root.glob(folder, case_sensitive=False):
                if directory.is_dir():
                    for p in directory.iterdir():
                        require(p.relative_to(root).as_posix().casefold() not in folded, f"覆盖{label}路径 {p}")
    for archive in (vanilla / "dlc").rglob("*.zip"):
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                require(name.replace("\\", "/").casefold() not in folded, f"覆盖 DLC 路径 {archive.name}/{name}")
    lines = (vanilla / VANILLA_NAME_FILE).read_text("utf-8-sig").splitlines()
    names = [m[2] for line in lines if (m := ENTRY.fullmatch(line)) and m[1] == VANILLA_NAME]
    require(len(names) == 1 and names[0].strip() and "$" not in names[0], f"原版姓名转引异常 {VANILLA_NAME}")


def decode(path: str, raw: bytes) -> str:
    require(raw.startswith(b"\xef\xbb\xbf") == path.endswith(".yml"), f"BOM 不符 {path}")
    text = raw.decode("utf-8-sig")
    require(not re.search(r"[\r\0\u200b-\u200d\ufeff]", text), f"换行、零宽字符或嵌入 BOM 异常 {path}")
    return text


def check_localisation(files):
    books = defaultdict(dict)
    counts = Counter()
    aliases = 0
    for path, data in files.items():
        if path in SCRIPT_HASHES:
            continue
        lang = path.split("/")[-2]
        require(lang in ("simp_chinese", "english") and path.endswith(".yml"), f"未知合一文件 {path}")
        lines = decode(path, data).splitlines()
        require(lines and lines[0] == f"l_{lang}:", f"语言头不符 {path}")
        counts[lang] += 1
        for no, line in enumerate(lines[1:], 2):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            m = ENTRY.fullmatch(line)
            require(m, f"非法本地化行 {path}:{no}")
            key, value = m.groups()
            require(key not in books[lang], f"{lang} 重复键 {key} {path}:{no}")
            require(value.strip() and not RESIDUE.search(value), f"空正文或审稿残留 {path}:{no}")
            require("$" not in PLACEHOLDER.sub("", value), f"转引格式错误 {path}:{no}")
            aliases += bool(PLACEHOLDER.fullmatch(value))
            books[lang][key] = value
    for lang, words in books.items():
        done, stack = set(), set()

        def visit(key):
            if key in done:
                return
            require(key not in stack, f"{lang} 转引循环 {key}")
            stack.add(key)
            for ref in PLACEHOLDER.findall(words[key]):
                if lang == "simp_chinese" and key == VANILLA_NAME + "_desc" and ref == VANILLA_NAME:
                    continue
                require(ref in words, f"{lang} 转引缺失 {key} -> {ref}")
                visit(ref)
            stack.remove(key)
            done.add(key)

        for key in words:
            visit(key)
    require(counts == {"simp_chinese": 88, "english": 4}, "合一本地化文件数量错误")
    require({k: len(v) for k, v in books.items()} == {"simp_chinese": 7842, "english": 170}
            and aliases == 1292, "合一词表键数或转引数量不符")
    return books


def check_scripts(files, books):
    fields = {"name", "group", "text", "desc", "set_leader_description", "rule", "option", "has_dlc"}
    for path in SCRIPT_HASHES:
        parsed = parse_script(decode(path, files[path]), fields)
        depth = 0
        for token in parsed.tokens:
            if token.quoted:
                require(token.value.endswith('"') and len(token.value) > 1, f"脚本引号未闭合 {path}:{token.line}")
            elif token.value == "{":
                depth += 1
            elif token.value == "}":
                depth -= 1
                require(depth >= 0, f"脚本多余右括号 {path}:{token.line}")
        require(not depth, f"脚本括号未闭合 {path}")
        if path == RULE:
            expected = [("name", "CBX45_MODE", "cbx45_mode"), ("group", "CBX45_GROUP", "cbx45_mode")]
            for mode in ("SERVING", "CHECKED", "KEEP"):
                block = "default" if mode == "SERVING" else "option"
                expected.extend([("name", mode, block), ("text", "CBX45_" + mode, block),
                                 ("desc", "CBX45_" + mode + "_DESC", block)])
            actual = [(a.field, a.value.strip('"'), a.ancestors[-1]) for a in parsed.assignments]
            require(actual == expected, "规则名称、选项或默认档偏离批准值")
            for _, key, _ in expected:
                if key.startswith("CBX45_"):
                    require(all(key in lang for lang in books.values()), f"规则双语缺词 {key}")
            continue
        writes, countries, options = Counter(), Counter(), Counter()
        gates = {}
        for a in parsed.assignments:
            key = a.value.strip('"')
            stack = a.ancestors
            if a.field in ("option", "rule"):
                require(stack[-1] == "has_game_rule" and
                        (key == "cbx45_mode" if a.field == "rule" else key in ("SERVING", "CHECKED")),
                        f"规则保护异常 {path}:{a.line}")
                options[key] += 1
            elif a.field == "has_dlc":
                gates[a.line] = (key, stack[-1])
            elif a.field in ("set_leader_description", "desc"):
                require(len(stack) > 4 and stack[0] == "on_actions" and stack[2] == "effect"
                        and stack[-1] == ("if" if a.field == "set_leader_description"
                                         else "set_country_leader_description"),
                        f"说明写入位置异常 {path}:{a.line}")
                require(key in books["simp_chinese"], f"说明引用缺失 {path}:{a.line} {key}")
                writes[stack[1], a.field] += 1
                if path == SEVEN:
                    country = stack[4]
                    require(key.startswith("CBIO_" + country + "_"), f"七国人物归属异常 {key}")
                    countries[country] += 1
        if path == SEVEN:
            require(countries == {"EGY": 4, "ISR": 3, "JOR": 3, "LEB": 2, "LIB": 1, "PAL": 3, "SYR": 2}
                    and writes == {("on_startup", "desc"): 18}, "七国开局 18 处写入异常")
            require(options == {"cbx45_mode": 20, "CHECKED": 18, "SERVING": 2}, "七国规则保护异常")
        else:
            require(writes == {("on_startup", "set_leader_description"): 1027, ("on_startup", "desc"): 700,
                               ("on_ruling_party_change", "desc"): 2, ("on_daily_BOL", "desc"): 1},
                    "领袖、将领或回调计数异常")
            require(options == {"cbx45_mode": 114, "CHECKED": 110, "SERVING": 4}, "写入档位保护异常")
            for n in (207, 9752, 2132, 2139, 12657):
                dlc = "Graveyard of Empires" if n in (207, 9752) else "No Compromise, No Surrender"
                require(gates.get(n) == (dlc, "NOT"), f"关闭 DLC 条件异常 {path}:{n}")


def audit(root=ROOT, *, vanilla=None, skip_vanilla=False):
    files = load_unified_files(root)
    if not skip_vanilla:
        check_vanilla(files, vanilla)
    books = check_localisation(files)
    check_scripts(files, books)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-vanilla", action="store_true", help="仅 CI 跳过本体目录检查")
    args = parser.parse_args()
    try:
        audit(vanilla=None if args.skip_vanilla else find_vanilla_reference(), skip_vanilla=args.skip_vanilla)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"ERROR unified: {exc}")
        return 1
    print("unified: shared=70 unified=25 scripts=3 yml=92 keys=7842+170 aliases=1292 "
          "writes=1730+18 vanilla=" + ("SKIPPED" if args.skip_vanilla else "checked"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
