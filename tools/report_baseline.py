from common import ROOT, load_json
from build_release import MANIFESTS, documented_version, unified_version

version = documented_version()
unified = unified_version(version)
filename = MANIFESTS[version] if unified else 'baseline_summary.json'
s = load_json(ROOT / 'audit/baselines' / filename)
if s['baseline'] != version:
    raise ValueError('基准卡与发行清单不一致')
print(f"{version} baseline")
if unified:
    print(f"unified: china_bio_{version}.zip root={s['root']} ({s['file_count']} files) sha256={s['zip_sha256']}")
else:
    print('lite:', s['lite_zip'])
    print('full:', s['full_zip'])
    print('comparison:', s['normalized_comparison'])
