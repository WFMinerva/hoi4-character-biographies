"""Read-only proposal review. Never writes an approval, release, or baseline."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import zipfile

# Avoid writing __pycache__ when invoked directly for a read-only report.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from check_unified import (ENTRY, ICONS, SCRIPT_HASHES, approved_entries, check_path, check_vanilla,
                           decode, require)
from common import ROOT, find_vanilla_reference, sha256_bytes


def candidate_root(path: Path) -> Path:
    # Windows can collapse link/.. before resolving the link. Check each component first.
    absolute = path.absolute()
    folder = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        folder = folder.parent if part == ".." else folder / part
        require(not folder.is_symlink() and not folder.is_junction(), f"不允许链接 {folder}")
        require(folder.is_dir(), f"找不到候选目录 {folder}")
    return folder.resolve(strict=True)


def proposal_files(root, entries, candidate, folder_name):
    """In a working copy, a new unified file can propose a replacement for a shared one."""
    files = {}
    folder = candidate_root(candidate) if candidate is not None else root / folder_name
    check_path(folder if candidate is not None else root, folder)
    require(folder.is_dir(), f"找不到候选目录 {folder}")
    if candidate is None:
        for rel, row in entries.items():
            if not row["source"].startswith(folder_name + "/"):
                path = root / row["source"]
                check_path(root, path)
                if path.is_file():
                    files[rel] = (path, row["source"])
    for path in folder.rglob("*"):
        check_path(folder, path)
        rel = path.relative_to(folder).as_posix()
        if path.is_dir() or (candidate is None and rel == "AGENTS.md"):
            continue
        require(path.is_file(), f"候选必须是普通文件 {rel}")
        require(rel in ICONS or (rel.startswith("localisation/") and rel.endswith(".yml")) or
                (rel.startswith(("common/on_actions/", "common/game_rules/")) and rel.endswith(".txt")),
                f"超出合一载荷目录 {rel}")
        files[rel] = (path, "candidate/" + rel if candidate else folder_name + "/" + rel)
    require(files, "候选目录没有可分析的载荷")
    require(len({rel.casefold() for rel in files}) == len(files), "游戏相对路径大小写冲突")
    return files


def original(root, rel, row, version):
    """Read previous bytes only when independently verified against the approved mapping."""
    path = root / row["source"]
    check_path(root, path)
    if path.is_file():
        data = path.read_bytes()
        if sha256_bytes(data) == row["sha256"]:
            return data
    archive = root / f"releases/china_bio_{version}.zip"
    if archive.is_file():
        check_path(root, archive)
        with zipfile.ZipFile(archive) as z:
            data = z.read("china_bio_v2.0/" + rel)
        require(sha256_bytes(data) == row["sha256"], f"本地旧包与批准清单不符 {rel}")
        return data
    return None


def key_values(rel, data):
    lines = decode(rel, data).splitlines()
    lang = rel.split("/")[-2]
    require(lang in ("simp_chinese", "english") and lines and lines[0] == f"l_{lang}:", f"语言头异常 {rel}")
    result = {}
    for n, line in enumerate(lines[1:], 2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = ENTRY.fullmatch(line)
        require(m and m[2].strip(), f"非法本地化行 {rel}:{n}")
        require(m[1] not in result, f"重复键 {rel}:{n} {m[1]}")
        result[m[1]] = m[2]
    return result


def plan(root: Path, candidate: Path | None = None, *, vanilla=None, version="v2.0"):
    root = root.resolve()
    entries = approved_entries(root, version)
    folder = "src/unified_v21" if version == "v2.1" else "src/unified"
    paths = proposal_files(root, entries, candidate, folder)
    if vanilla is not None:
        check_vanilla(paths, vanilla, version)
    changes = []
    for rel in sorted(set(entries) | set(paths)):
        old = entries.get(rel)
        src, proposal = paths.get(rel, (None, None))
        data = src.read_bytes() if src else None
        after = sha256_bytes(data) if data is not None else None
        before = old["sha256"] if old else None
        owner = old["source"] if old else None
        if after == before and (candidate is not None or owner == proposal):
            continue
        status = ("added" if not old else "removed" if not src else
                  "source" if before == after else "modified")
        item = dict(path=rel, status=status, source=owner, proposed=proposal, before=before, after=after)
        if rel.endswith(".yml"):
            updated = key_values(rel, data) if data is not None else {}
            previous = original(root, rel, old, version) if old else None
            if old and previous is None:
                item["keys_unavailable"] = "缺少与清单相符的旧稿，仍列出整文件差异"
            else:
                prior = key_values(rel, previous) if previous is not None else {}
                item["keys"] = dict(added=sorted(updated.keys() - prior.keys()),
                                    removed=sorted(prior.keys() - updated.keys()),
                                    modified=sorted(k for k in prior.keys() & updated.keys() if updated[k] != prior[k]))
            item["review"] = "核准词键、转引及人工裁定"
            if owner and not owner.startswith(folder + "/"):
                item["review"] += f"，合一专用修改应在 {folder} 同路径替换，保留历史来源"
        elif rel in ICONS:
            item["review"] = "核查行内字形、绑定路径与游戏实拍"
        else:
            if data is not None:
                decode(rel, data)
            item["review"] = ("既有脚本" if rel in SCRIPT_HASHES else "新增脚本") + "，复核身份、时点、精确哈希及故障样本"
        changes.append(item)
    return dict(approval=False, baseline=version, mode="candidate" if candidate else "sources",
                vanilla_checked=vanilla is not None, previous_files=len(entries), proposed_files=len(paths),
                counts=dict(Counter(row["status"] for row in changes)), changes=changes)


def main():
    parser = argparse.ArgumentParser(description="合一载荷迁移预览，只读，不批准或构建任何版本")
    parser.add_argument("--candidate", type=Path, help="完整候选载荷根，含 common、localisation 和本版字形资源（gfx、interface）")
    parser.add_argument("--check-vanilla", action="store_true", help="额外查本机原版及 DLC 路径")
    parser.add_argument("--json", action="store_true", help="将机器可读结果写到标准输出")
    parser.add_argument("--version", choices=("v2.0", "v2.1"))
    args = parser.parse_args()
    from build_release import documented_version
    try:
        vanilla = find_vanilla_reference() if args.check_vanilla else None
        require(not args.check_vanilla or vanilla is not None, "需要配置原版参考目录")
        report = plan(ROOT, args.candidate, vanilla=vanilla,
                      version=args.version or documented_version())
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as error:
        print(json.dumps(dict(approval=False, error=str(error)), ensure_ascii=False) if args.json else f"ERROR {error}")
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"合一载荷 {report['previous_files']} → {report['proposed_files']}，变化 {len(report['changes'])} 项。"
              f"原版路径{'已核' if report['vanilla_checked'] else '未核'}。本次仅预览。")
        for row in report["changes"]:
            print(row["status"], row["path"], row["review"])
            for action, keys in row.get("keys", {}).items():
                if keys:
                    print(" ", action, ", ".join(keys))
            if "keys_unavailable" in row:
                print(" ", row["keys_unavailable"])
    return int(bool(report["changes"]))


if __name__ == "__main__":
    raise SystemExit(main())
