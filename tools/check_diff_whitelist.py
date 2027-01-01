from __future__ import annotations
import argparse
import fnmatch
from collections import defaultdict
from pathlib import Path
import re
from common import ROOT, changed_source_paths, git_available, load_json, resolve_diff_base, run_git
from check_unified import EDITIONS, load_unified_files
from rebase_evidence import OPERATION, rebase_version, validated_rebases

FORBIDDEN=re.compile(r'\b(ideology|traits?|skill|attack_skill|defense_skill|planning_skill|logistics_skill|cost|allowed|available|visible|trigger|ai_will_do|complete_effect|hidden_effect|immediate|option|add_political_power|set_country_leader_ideology|recruit_character|promote_character)\b\s*=')
DESC_ONLY=re.compile(r'^\s*desc\s*=')
COMMENT_OR_BLANK=re.compile(r'^\s*(?:#.*)?$')
SOURCE_RULES = {"src/shared/AGENTS.md", "src/full_only/AGENTS.md"} | {
    edition.folder + "/AGENTS.md" for edition in EDITIONS.values()
}
EXACT_OPERATIONS = {OPERATION} | {edition.operation for edition in EDITIONS.values()}

def partially_staged():
    """A repaired working copy must not hide an invalid staged release."""
    watched = ["src", "packaging/unified", "audit/allowlists", "audit/baselines",
               "docs/CURRENT_BASELINE.md", "workbench/decisions/human_decisions.json"]

    def changes(*flags):
        return set(run_git(["diff", *flags, "--name-only", "-z", "--no-renames", "--no-ext-diff",
                            "--", *watched]).stdout.split("\0")) - {""}

    staged = changes("--cached")
    if not staged:
        return set()
    # Restoring a staged deletion on disk creates an untracked file invisible to git diff.
    restored = {path for path in changes("--cached", "--diff-filter=D") if (ROOT / path).exists()}
    return (staged & changes()) | restored


def load_exceptions():
    p=ROOT/'audit/allowlists/diff_exceptions.json'
    return load_json(p) if p.exists() else {}

def validated_unified(base, changed, exceptions, version="v2.0"):
    """An exact addition is exempt only for a base tree that lacked the script."""
    edition = EDITIONS[version]
    folder = edition.folder + "/"
    entries = [ex for ex in exceptions if ex.get("operation") == edition.operation]
    paths = {p for p in changed if p.startswith(folder)}
    if not entries and not paths and not (ROOT / folder).exists():
        return set(), []
    expected = {folder + name: digest for name, digest in edition.additions.items()}
    errors = []
    try:
        load_unified_files(ROOT, version)
    except (ValueError, OSError) as exc:
        return set(), [f"合一来源核对失败 {exc}"]
    if len(entries) != len(expected) or {ex.get("path") for ex in entries} != set(expected):
        return set(), [f"{version} 合一新增文件必须逐一登记 {len(expected)} 个精确路径"]
    accepted = set()
    for ex in entries:
        path = ex["path"]
        digest = expected[path]
        if (set(ex) != {"path", "operation", "candidate_sha256", "reason", "approved_by_user", "allowed_regex"}
                or ex["candidate_sha256"] != edition.candidate_sha256 or ex["approved_by_user"] is not True
                or not isinstance(ex["reason"], str) or not ex["reason"].strip()
                or ex["allowed_regex"] != [f"^missing -> {digest}$"]):
            errors.append(f"合一新增脚本未获精确整文件批准 {path}")
            continue
        if path not in paths:
            continue
        if run_git(["ls-tree", "-z", base, "--", path]).stdout:
            errors.append(f"合一新增例外不允许修改基准已有脚本 {path}")
            continue
        accepted.add(path)
    return accepted, errors

def permitted(path,direction,line,exceptions,actual_counts):
    for ex in exceptions:
        if ex.get('operation') in EXACT_OPERATIONS: continue
        if not ex.get('approved_by_user',False) or not fnmatch.fnmatch(path,ex.get('path','')): continue
        exact=ex.get('exact_lines',[])
        if exact:
            for row in exact:
                if row.get('direction')==direction and row.get('line')==line:
                    actual_counts[(path,direction,line)]+=1
                    return True
            continue
        patterns=ex.get('allowed_regex',[])
        if ex.get('allow_all') or any(re.search(rx,line) for rx in patterns): return True
    return False

def check_semantic_line(path,direction,line,exceptions,errors,actual_counts,prefix=''):
    # These exact maintenance-only files are omitted by both packaging paths.
    if path in SOURCE_RULES: return
    if path.endswith(('.yml','.png')): return
    if COMMENT_OR_BLANK.match(line) or DESC_ONLY.match(line): return
    if permitted(path,direction,line,exceptions,actual_counts): return
    if FORBIDDEN.search(line): errors.append(f'{prefix}禁止字段变化: {path}: {line[:180]}')
    else: errors.append(f'{prefix}脚本非desc变化未获批准: {path}: {line[:180]}')

ap=argparse.ArgumentParser(); ap.add_argument('--base'); args=ap.parse_args()
if not git_available():
    print('diff_whitelist: SKIP（尚未初始化Git；首次迁移请运行verify_initial_baseline.py）')
    raise SystemExit(0)
base=resolve_diff_base(args.base)
document=load_exceptions()
version=rebase_version(document)
exceptions=document.get('exceptions',[])
changed=set(changed_source_paths(args.base))
actual_counts=defaultdict(int)
rebases, errors=validated_rebases(base, changed, exceptions)
unified, unified_errors = set(), []
for revision in EDITIONS:
    additions, issues = validated_unified(base, changed, exceptions, revision)
    unified.update(additions)
    unified_errors.extend(issues)
if not unified_errors:
    partial = partially_staged()
    if partial:
        unified_errors.append(f"以下文件与 Git 暂存内容不符，请分开核对两个版本 {sorted(partial)}")
if unified_errors:
    # Do not print thousands of irrelevant line errors after a failed exact-file check.
    for error in errors + unified_errors:
        print('ERROR', error)
    raise SystemExit(1)
approved_files = set(rebases) | unified
if version:
    scripts={p for p in changed if p.endswith('.txt') and p.startswith(('src/full_only/', 'src/shared/common/characters/'))}
    errors.extend(f'版本重建脚本缺少精确例外: {p}' for p in sorted(scripts-set(rebases)))
cp=run_git(['-c','core.quotePath=false','diff','--no-renames','--unified=0','--no-ext-diff',base,'--','src'])
current=''
for raw in cp.stdout.splitlines():
    if raw.startswith('diff --git '):
        current=''; continue
    if raw.startswith(('--- a/', '+++ b/')):
        current=raw[6:].removesuffix('\t'); continue
    if raw == '+++ /dev/null': continue
    if raw.startswith('--- ') or raw.startswith('@@') or raw.startswith('diff --git') or raw.startswith('index ') or raw.startswith('new file mode') or raw.startswith('deleted file mode'): continue
    if not current or not raw.startswith(('+','-')): continue
    if current not in approved_files:
        check_semantic_line(current,raw[0],raw[1:],exceptions,errors,actual_counts)
tracked_diff=set(x.strip() for x in run_git(['-c','core.quotePath=false','diff','--no-renames','--name-only',base,'--','src']).stdout.splitlines() if x.strip())
for path in sorted(changed-tracked_diff-approved_files):
    p=ROOT/path
    if not p.exists() or p.is_dir() or path.endswith(('.yml','.png')): continue
    try: lines=p.read_text(encoding='utf-8-sig').splitlines()
    except UnicodeDecodeError:
        errors.append(f'未跟踪源码无法按UTF-8检查: {path}'); continue
    for line in lines:
        check_semantic_line(path,'+',line,exceptions,errors,actual_counts,prefix='未跟踪文件：')
for ex in exceptions:
    if ex.get('operation') in EXACT_OPERATIONS or not ex.get('approved_by_user',False): continue
    path=ex.get('path','')
    for row in ex.get('exact_lines',[]):
        key=(path,row.get('direction'),row.get('line'))
        expected=row.get('count',1); got=actual_counts.get(key,0)
        if got!=expected: errors.append(f'精确例外未命中或次数不符: {path} direction={key[1]} expected={expected} got={got} line={str(key[2])[:160]}')
for e in errors: print('ERROR',e)
print(f'diff_whitelist: base={base} changed_files={len(changed)} unified_additions={len(unified)} errors={len(errors)}')
raise SystemExit(1 if errors else 0)
