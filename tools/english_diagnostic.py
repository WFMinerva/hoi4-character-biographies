"""仅在 build/en/diagnostic-lab 中构造、复验有缺口的英文技术副本。有效副本仍阻断候选（退出码 3）。"""
from __future__ import annotations

import argparse
from collections import Counter
import io
import json
from pathlib import Path
import sys
import zipfile

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import english_pack as pack
from build_release import UNIFIED_GAME_VERSION, encode_unified_zip
from check_unified import check_path, require, unique_object
from common import ROOT, find_vanilla_reference, sha256_bytes
from english_catalog import ZIP_SHA
from plan_unified import key_values

LAB = ROOT / "build/en/diagnostic-lab"
VERSION = "v2.0"
ARCHIVE = f"{pack.BASE}-en-diagnostic-only.zip"
INPUTS = ("catalog", "draft", "selection", "holds")
BLOCKED = 3


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def check_archive(raw, expected):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(sorted(archive.namelist()) == sorted(expected)
                and all(archive.read(k) == v for k, v in expected.items()), "ZIP 路径或内容不符")


def freeze(inputs, version, vanilla, members):
    require(version == VERSION and pack.BASE == "china_bio_" + version, "仅支持合一基准 v2.0")
    require(vanilla and vanilla.is_dir(), "缺少本体目录，请设置 HOI4_VANILLA_PATH")
    launcher = (vanilla / "launcher-settings.json").read_bytes()
    game = parse(launcher)
    require(game["gameId"] == "hoi4" and game["rawVersion"] == UNIFIED_GAME_VERSION, "本体版本不符")
    manifest = (ROOT / "audit/baselines/unified_manifest.json").read_bytes()
    baseline = parse(manifest)
    release = (ROOT / "releases" / (pack.BASE + ".zip")).read_bytes()
    require(baseline["baseline"] == version and baseline["game_version"] == UNIFIED_GAME_VERSION
            and sha256_bytes(release) == ZIP_SHA == baseline["zip_sha256"], "正式包或登记版本、摘要不符")
    check_archive(release, members)
    require(set(inputs) == set(INPUTS), "必须显式提供四份输入")
    tools = ("english_diagnostic", "english_pack", "english_catalog", "plan_unified", "build_release",
             "check_unified", "common", "rebuild_with_vanilla")
    lock = dict(schema=1, purpose="diagnostic only", baseline=version, game_version=UNIFIED_GAME_VERSION,
                launcher_sha256=sha256_bytes(launcher), release_sha256=ZIP_SHA,
                baseline_manifest_sha256=sha256_bytes(manifest),
                mapping_sha256=sha256_bytes((ROOT / "audit/allowlists/unified.json").read_bytes()),
                tools_sha256={name: sha256_bytes((ROOT / "tools" / (name + ".py")).read_bytes()) for name in tools},
                inputs_sha256={name: sha256_bytes(raw) for name, raw in inputs.items()})
    return json_bytes(lock)


def render(values):
    files = {}
    for path, mixed in ((pack.BODY_PATH, False), (pack.MIXED_PATH, True)):
        lines = [f' {k}:0 "{v}"' for k, v in sorted(values.items()) if (k in pack.PREFIXES) == mixed]
        files[path] = ("l_english:\n" + "\n".join(lines) + "\n").encode("utf-8-sig")
    return files


def selected_values(words, targets, index, refs, draft, selection, holds):
    require(isinstance(selection, dict) and selection and selection.keys() <= index.keys(), "必须显式选择代表键")
    require(isinstance(draft, dict) and draft.keys() == selection.keys(), "译文与显式选择范围不一致")
    require(isinstance(holds, dict) and holds.keys() <= words.keys()
            and all(isinstance(v, str) and v.strip() for v in holds.values()), "留置表含未知键或空原因")
    values, owners, notes = {}, {}, {}
    for key in sorted(selection):
        text = draft[key]
        require(isinstance(text, str) and sha256_bytes(text.encode()) == selection[key], f"所选译文摘要不符 {key}")
        escaped = pack.english_value(key, index[key]["zh"], text, notes)
        for other in index[key]["keys"]:
            owners[other] = key
            if other in pack.PREFIXES:
                values[other] = pack.PREFIXES[other] + pack.BREAK + "$" + refs[other] + "$"
            else:
                values[other] = words[other] if other in refs else escaped
    # Validate the unfiltered selection in memory, including the original complete-draft guards.
    checked = pack.validate_overlay(render(values), words, refs, owners, draft, targets)
    return values, checked, notes


def gaps_for(index, refs, selected, holds):
    gaps = {}
    for owner, row in index.items():
        for key in row["keys"]:
            current = key
            while current not in holds and current in refs:
                current = refs[current]
            if current in holds:
                reason = "held" if current == key else "blocked_by_hold"
                gaps[key] = dict(reason=reason, blocked_by=current, hold_reason=holds[current])
            elif owner not in selected:
                gaps[key] = dict(reason="not_selected")
            else:
                continue
            gaps[key].update(owner=owner, target=refs.get(key), selected=owner in selected)
    return gaps


def check_filtered(files, coverage, refs, holds):
    require(set(files) == {pack.BODY_PATH, pack.MIXED_PATH}, "英文增量路径错误")
    bodies = key_values(pack.BODY_PATH, files[pack.BODY_PATH])
    mixed = key_values(pack.MIXED_PATH, files[pack.MIXED_PATH])
    require(mixed.keys() == coverage.keys() & pack.PREFIXES.keys()
            and not bodies.keys() & pack.PREFIXES.keys(), "姓名替换范围错误")
    values = bodies | mixed
    require(values.keys() == coverage.keys() and not values.keys() & holds.keys(), "留置键泄漏或实物键集合不符")
    _, links = pack.resolve(values)
    require(links == {k: refs[k] for k in values if k in refs}, "英文转引目标与简中不一致")
    for key, value in values.items():
        require(sha256_bytes(value.encode()) == coverage[key]["value_sha256"], f"筛除后英文值变动 {key}")


def gate(required, present):
    missing = sorted(required - present)
    return dict(required=len(required), covered=len(required) - len(missing), missing_count=len(missing),
                missing_keys=missing, blocked=bool(missing))


def diagnostic(inputs, version, vanilla, lock_sha256=None):
    members, payload, words, targets = pack.base_files()
    lock = freeze(inputs, version, vanilla, members)
    digest = sha256_bytes(lock)
    require(lock_sha256 is None or digest == lock_sha256, "冻结输入、版本、基准或工具摘要已变")
    rows, draft, selection, holds = (parse(inputs[name]) for name in INPUTS)
    index, refs = pack.check_catalog(rows, words)
    values, checked, notes = selected_values(words, targets, index, refs, draft, selection, holds)
    gaps = gaps_for(index, refs, selection, holds)
    coverage = {key: item for key, item in checked.items() if key not in gaps}
    require(coverage and gaps, "诊断仅接受留有缺口且至少可输出一键的子集，全量请走原验收")
    require(coverage.keys() | gaps.keys() == words.keys(), "覆盖与缺口合计不符")
    additions = render({k: values[k] for k in coverage})
    check_filtered(additions, coverage, refs, holds)
    require(not payload.keys() & additions.keys(), "覆盖已发布文件")
    payload.update(additions)
    pack.check_vanilla(payload, vanilla)
    pack.vanilla_names(vanilla, words)
    closure, advisors = pack.entry_points(vanilla, words, targets, refs, index)
    for key, item in (coverage | gaps).items():
        item.update(script=key in targets, script_or_dependency=key in closure,
                    advisor_candidate=key in advisors, unsuffixed=key in pack.UNSUFFIXED)
    present = coverage.keys()
    gates = {name: gate(required, present) for name, required in (
        ("script_targets", targets), ("script_with_dependencies", closure), ("unsuffixed", pack.UNSUFFIXED),
        ("advisor_candidates", advisors), ("all_keys", words.keys()))}
    members.update({f"{pack.BASE}/{name}": data for name, data in additions.items()})
    require(len(members) == 100, "必须保留原 98 件且只增加两份词表")
    archive = encode_unified_zip(members)
    check_archive(archive, members)
    emitted = {v["owner"] for v in coverage.values()}
    incomplete = {v["owner"] for v in gaps.values()}
    counts = Counter(v["kind"] for v in coverage.values())
    reasons = Counter(v["reason"] for v in gaps.values())
    counts = dict(body=counts["body"], alias=counts["alias"], mixed=counts["mixed"],
                  selected_groups=len(selection), groups=len(emitted), partial_groups=len(emitted & incomplete),
                  missing_groups=len(index) - len(emitted), all_groups=len(index), keys=len(coverage),
                  missing_keys=len(gaps), all_keys=len(words), held=reasons["held"],
                  blocked_by_hold=reasons["blocked_by_hold"], not_selected=reasons["not_selected"],
                  script_targets=len(targets & present), all_script_targets=len(targets),
                  script_with_dependencies=len(closure & present), all_script_with_dependencies=len(closure),
                  advisor_candidates=len(advisors & present), all_advisor_candidates=len(advisors),
                  preserved_members=98, added_files=2, number_or_style_notes=len(notes))
    info = dict(baseline=version, game_version=UNIFIED_GAME_VERSION, stage="diagnostic", purpose="diagnostic only",
                approval=False, candidate=False, status="blocked", gates=gates, counts=counts,
                lock_sha256=digest, zip_sha256=sha256_bytes(archive),
                members={k: sha256_bytes(v) for k, v in members.items()}, coverage=coverage, gaps=gaps,
                number_or_style_notes=notes)
    outputs = {f"payload/{name}": data for name, data in payload.items()}
    outputs.update({f"frozen/{name}.json": raw for name, raw in inputs.items()})
    outputs.update({"frozen/lock.json": lock, "manifest.json": json_bytes(info), ARCHIVE: archive})
    return outputs, info


def check_out(out):
    out = out.absolute()
    check_path(ROOT / "build", LAB)
    check_path(LAB, out)
    require(out != LAB, "输出必须使用诊断目录下的独立子目录")
    return out


def verify(out, vanilla, lock_sha256=None):
    out = check_out(out)
    paths = {name: out / "frozen" / (name + ".json") for name in (*INPUTS, "lock")}
    for path in paths.values():
        check_path(out, path)
    lock = paths["lock"].read_bytes()
    digest = sha256_bytes(lock)
    require(lock_sha256 is None or digest == lock_sha256, "外部锁摘要不符")
    inputs = {name: paths[name].read_bytes() for name in INPUTS}
    outputs, info = diagnostic(inputs, parse(lock)["baseline"], vanilla, digest)
    pack.stage_output(out, outputs, False)
    return info


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=(VERSION,), help="确认基版 v2.0，冻结复验时从锁中读取")
    parser.add_argument("--catalog", type=Path, help="完整 3755 组关联表")
    parser.add_argument("--draft", type=Path, help="代表键到英文纯文本的 JSON 对象")
    parser.add_argument("--selection", type=Path, help="代表键到英文原字符串 UTF-8 SHA-256 的 JSON 对象")
    parser.add_argument("--holds", type=Path, help="关联键到非空留置原因的 JSON 对象，无留置用 {}")
    parser.add_argument("--out", type=Path, required=True, help="build/en/diagnostic-lab 下的独立目录")
    parser.add_argument("--lock-sha256", help="与另行保存的冻结锁摘要比对")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="仅首次生成，已有目录只核对")
    mode.add_argument("--verify", action="store_true", help="按输出内冻结的版本、输入和摘要只读复验")
    args = parser.parse_args(argv)
    paths = {name: getattr(args, name) for name in INPUTS}
    try:
        out = check_out(args.out)
        vanilla = find_vanilla_reference()
        if args.verify:
            if args.version or any(paths.values()):
                parser.error("--verify 从冻结副本读取版本和四份输入，不接受替换")
            info = verify(out, vanilla, args.lock_sha256)
        else:
            if not args.version or not all(paths.values()):
                parser.error("请显式给出 --version --catalog --draft --selection --holds，或使用 --verify")
            inputs = {name: path.read_bytes() for name, path in paths.items()}
            outputs, info = diagnostic(inputs, args.version, vanilla, args.lock_sha256)
            pack.stage_output(out, outputs, args.apply)
    except (OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"ERROR english_diagnostic: {exc}\n")
    print(f"diagnostic only | 技术副本已核对，候选阻断 | {out}")
    print(f"zip_sha256={info['zip_sha256']} lock_sha256={info['lock_sha256']}")
    print(json.dumps(info["counts"], sort_keys=True))
    return BLOCKED


if __name__ == "__main__":
    sys.exit(main())
