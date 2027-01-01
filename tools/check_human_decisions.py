from __future__ import annotations
import re
from pathlib import Path
from common import ROOT, iter_desc_assignments, legacy_words, load_json, read_utf8

errors = []
loc = {key: value for lang, _, _, key, value in legacy_words(errors) if lang == 'l_simp_chinese'}

def require(cond,msg):
    if not cond: errors.append(msg)

require(loc.get('SHX_fu_zuoyi_desc')=='$CHI_fu_zuoyi_desc$','傅作义顾问别名未保持 SHX_fu_zuoyi_desc -> CHI_fu_zuoyi_desc')
require('CHI_fu_zuoyi_desc' in loc,'傅作义正文主键CHI_fu_zuoyi_desc缺失')
daigo=loc.get('CBIO_JAP_tadashige_daigo_desc','')
require('坤甸事件' in daigo and '1947年10月3日' in daigo and '12月6日' in daigo,'醍醐忠重v130c7人工审定正文疑似被旧稿覆盖')

protected=['EGY - Egypt.txt','ISR - Israel.txt','JOR - Jordan.txt','LEB - Lebanon.txt','LIB - Liberia.txt','PAL - Palestine.txt','SYR - Syria.txt']
for name in protected:
    require((ROOT/'src/full_only/history/countries'/name).exists(),f'受保护运行时领袖文件缺失: {name}')

pu_ref=0
for p in (ROOT/'src/full_only').rglob('*.txt'):
    text = read_utf8(p)
    if 'MAN_aisin_gioro_puyi_desc' in text:
        pu_ref += sum(value.strip('"') == 'MAN_aisin_gioro_puyi_desc'
                      for _, value, _ in iter_desc_assignments(text))
require(pu_ref>=1,'完整版溥仪动态身份desc补挂缺失')

decisions=load_json(ROOT/'workbench/decisions/human_decisions.json')

def confirmed_scope(rule, expected):
    # Python equates 1 and True. A numeric flag cannot grant publication rights.
    value = rule.get("scope")
    return (rule.get("status") == "confirmed" and value == expected
            and all(type(value[k]) is type(v) for k, v in expected.items()))

english_rules = [r for r in decisions.get('rules', []) if r.get('id') == 'en_equivalent_candidate']
require(len(english_rules) == 1 and confirmed_scope(english_rules[0], {
            'source': 'v2.0-stable', 'language': 'english',
            'content': 'equivalent_biographies_only', 'admission': 'isolated_candidate_only',
            'human_reviewed': False, 'waive_owner_playtest': False, 'publish': False,
        }), '等义英译仅限隔离候选，不得冒记人工、免测或发布')
require(any(r.get('id') == 'ai_text_review' and r.get('status') == 'confirmed'
            and r.get('decision') == 'AI或外部写手正文未经人工审核不得进入发布源码。'
            for r in decisions.get('rules', [])), '通用人工审核规则须保留')

# Parity: machine and human ledgers must expose the exact same item IDs and
# statuses. Markers are HTML comments, so the human document stays readable.
md_path=ROOT/'docs/HUMAN_DECISIONS.md'
md=read_utf8(md_path) if md_path.exists() else ''
require(md_path.exists(),'docs/HUMAN_DECISIONS.md缺失')
baseline_path=ROOT/'docs/CURRENT_BASELINE.md'
baseline_md=read_utf8(baseline_path) if baseline_path.exists() else ''
baseline_match=re.search(r'当前版本：(\S+)',baseline_md)
expected_baseline=f'{baseline_match.group(1)}-stable' if baseline_match else None
require(baseline_match is not None,'docs/CURRENT_BASELINE.md缺少“当前版本：”行')
require(decisions.get('baseline')==expected_baseline,f'机器裁定台账baseline与当前基准不一致: 台账={decisions.get("baseline")} 基准={expected_baseline}')

if expected_baseline in ("v2.1-stable", "v2.2-stable"):
    from check_unified import V21_SHA256
    approved = [r for r in decisions.get("rules", []) if r.get("id") == "rc04_promotion"]
    require(len(approved) == 1 and confirmed_scope(approved[0], {
        "version": "v2.1", "zip_sha256": V21_SHA256, "waive_owner_playtest": True,
        "human_reviewed": False, "github_release": True,
    }), "v2.1 整包授权范围与实测材料不符")

if expected_baseline == "v2.2-stable" or any(r.get("id") == "v22_promotion" for r in decisions["rules"]):
    from check_unified import V22_SHA256
    approved = [r for r in decisions.get("rules", []) if r.get("id") == "v22_promotion"]
    require(len(approved) == 1 and confirmed_scope(approved[0], {
        "version": "v2.2", "zip_sha256": V22_SHA256, "require_isolated_playtest": True,
        "waive_owner_playtest": True, "github_release": True, "workshop": "3736859636", "paradox": "146603",
    }), "v2.2 只允许隔离实测通过的整包按原址发布")

def slug(value):
    return re.sub(r'[^a-z0-9]+','_',value.lower()).strip('_')

expected_markers=set()
for rule in decisions.get('rules',[]):
    expected_markers.add(('rule',rule.get('id',''),rule.get('status','')))
for ent in decisions.get('entities',[]):
    expected_markers.add(('entity',slug(ent.get('entity','')),ent.get('status','')))
    for key in ent.get('keys',[]):
        require(key in md,f'裁定台账md未提及实体key: {key} ({ent.get("entity")})')
for index,group in enumerate(decisions.get('protected_files',[]),start=1):
    expected_markers.add(('protected',f'group_{index}',group.get('status','')))
    for path in group.get('paths',[]):
        tag=Path(path).name.split(' ')[0]
        require(tag in md,f'裁定台账md未提及保护文件: {path}')
if decisions.get('placeholder_name_restores'):
    expected_markers.add(('placeholder','placeholder_name_restores','confirmed'))

marker_re=re.compile(r'<!--\s*ledger:(rule|entity|protected|placeholder):([a-z0-9_]+)\s+status=([a-z_]+)\s*-->')
actual_markers=set(marker_re.findall(md))
for marker in sorted(expected_markers-actual_markers):
    errors.append(f'裁定台账md缺少ledger标记: {marker}')
for marker in sorted(actual_markers-expected_markers):
    errors.append(f'裁定台账md存在JSON没有的ledger标记: {marker}')

for tag,keys in decisions.get('placeholder_name_restores',{}).items():
    if tag=='decision': continue
    for key in keys:
        value=loc.get(key)
        require(value is not None,f'占位姓名恢复key缺失: {key}')
        if value is not None:
            require(not re.search(r'[\u4e00-\u9fff]',value),f'占位人物又显示中文名: {key}={value}')

for e in errors: print('ERROR',e)
print(f'human_decisions: protected_files={len(protected)} placeholder_keys={sum(len(v) for k,v in decisions.get("placeholder_name_restores",{}).items() if isinstance(v,list))} puyi_dynamic_desc_refs={pu_ref} errors={len(errors)}')
raise SystemExit(1 if errors else 0)
