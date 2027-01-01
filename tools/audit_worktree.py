from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
from common import ROOT, load_json
from rebase_evidence import baseline_game_version, load_rebase_document, rebase_version

ap = argparse.ArgumentParser()
ap.add_argument('--base')
vanilla = ap.add_mutually_exclusive_group()
vanilla.add_argument('--require-vanilla', action='store_true')
vanilla.add_argument('--skip-vanilla', action='store_true')
args = ap.parse_args()
checks=[
 ('check_encoding.py',[]),
 ('check_localisation.py',[]),
 ('check_aliases.py',[]),
 ('check_text_quality.py',[]),
 ('check_human_decisions.py',[]),
 ('check_snapshot.py',[]),
 ('check_script_structure.py',[]),
 ('check_desc_semantics.py',[]),
 ('check_unified.py',(['--skip-vanilla'] if args.skip_vanilla else [])),
 ('check_diff_whitelist.py',(['--base',args.base] if args.base else [])),
]
if not args.skip_vanilla:
    # 以下检查器依赖原版参考（CI 无游戏文件，--skip-vanilla 时整体跳过）
    checks.append(('check_rebuild_whitespace.py',(['--base',args.base] if args.base else [])))
    checks.append(('compare_with_vanilla.py',(['--base',args.base] if args.base else [])+(['--require'] if args.require_vanilla else [])))
    manifest = ROOT / "audit/allowlists/rebuild_manifest.json"
    version = rebase_version(load_rebase_document()) or baseline_game_version()
    historical_version = load_json(manifest)["game_version"] if manifest.is_file() else None
    if version and historical_version and version != historical_version:
        print(f"重建快照 {historical_version} 适用于旧版本，本轮由原版比对验证 {version} 源码。", flush=True)
    else:
        checks.append(('check_rebuild_overlay.py',[]))

def run_check(check):
    script, extra = check
    return subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / script), *extra], cwd=ROOT,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          encoding="utf-8", errors="replace")


failed = []
# The checks are independent readers. Run the slow reference comparison first, print in CLI order.
with ThreadPoolExecutor(max_workers=4) as pool:
    pending = {item[0]: pool.submit(run_check, item) for item in reversed(checks)}
    for script, _ in checks:
        result = pending[script].result()
        print(f'\n=== {script} ===\n{result.stdout}', end='')
        if result.returncode:
            failed.append(script)
print('\n=== DAILY AUDIT SUMMARY ===')
if failed:
    print('FAILED:',', '.join(failed)); raise SystemExit(1)
print('ALL DAILY STATIC CHECKS PASSED')
