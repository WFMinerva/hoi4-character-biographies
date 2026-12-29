"""Reconcile the English work list with the exact released Chinese values, in order."""
import argparse
import csv
import json
import re
import zipfile
from collections import Counter, defaultdict
from build_release import unified_members
from check_unified import ENTRY, PLACEHOLDER, check_localisation, require, load_unified_files
from common import ROOT, find_vanilla_reference, sha256_bytes
from rebuild_with_vanilla import parse_script

TSV_SHA = '982f67f8eb5aac56f16581f68f925a3dc1b7656bc1ff7f5094c836a094cdf2e7'
ZIP_SHA = '9b199e4f79dee381be9f03eeeea6e502324d074b0a9cc4f65ce33eedb25bdacb'
EXTRA = {'CBX_UNIFIED_PER_CROWN_046', 'CBX_UNIFIED_BUL_IVAN_SAPUNDZHIEV'}


def descriptions(zh):
    return {k: v for k, v in zh.items()
            if (k.lower().endswith('_desc') and not k.startswith('CBX45_')) or k in EXTRA}


def read_names(game, en):
    names = defaultdict(list)
    loc = game / 'localisation'
    for p in sorted(loc.rglob('*_l_english.yml')):
        for no, line in enumerate(p.read_text('utf-8-sig').splitlines(), 1):
            m = ENTRY.fullmatch(line)
            if m:
                names[m[1]].append((m[2], p.relative_to(loc).as_posix(), no))
    for key, val in en.items():
        names[key].append((val, 'v2.0', 0))
    return names


def options(keys, names):
    found = {}
    def visit(k, visited):
        if k in visited:
            return
        for value, file, no in names.get(k, []):
            link = PLACEHOLDER.fullmatch(value)
            if link:
                visit(link[1], visited | {k})
            elif value.strip():
                found.setdefault(value, []).append([k, file, no])
    for key in keys:
        stem = re.sub('_desc$', '', key.removeprefix('CBIO_'), flags=re.I)
        for k in [stem, 'CBIO_NAME_' + stem]:
            visit(k, set())
    return found


def collect(tsv):
    require(sha256_bytes(tsv.read_bytes()) == TSV_SHA, '研究取样表变更，先核样本与排序')
    base = ROOT / 'releases/china_bio_v2.0.zip'
    require(sha256_bytes(base.read_bytes()) == ZIP_SHA, '正式包异常')
    members = unified_members('v2.0')
    with zipfile.ZipFile(base) as z:
        require(sorted(z.namelist()) == sorted(members) and
                all(z.read(k) == v for k, v in members.items()), '发行件与来源不同')
    files = load_unified_files(ROOT)
    books = check_localisation(files)
    desc = descriptions(books['simp_chinese'])
    game = find_vanilla_reference()
    require(game and game.is_dir(), '缺本体')
    names = read_names(game, books['english'])
    script = defaultdict(set)
    for path, raw in files.items():
        if path.startswith('common/on_actions/'):
            for a in parse_script(raw.decode(), {'desc','set_leader_description'}).assignments:
                script[a.field].add(a.value.strip('"'))
    require(len(script['desc']) == 581 and len(script['set_leader_description']) == 1020
            and len(set.union(*script.values())) == 1526, '脚本目标偏移')
    grouped = defaultdict(set)
    kinds = Counter()
    for k, v in desc.items():
        refs = PLACEHOLDER.findall(v)
        kind = 'alias' if PLACEHOLDER.fullmatch(v) else ('mixed' if refs else 'text')
        kinds[kind] += 1
        seen = {k}
        while refs:
            target, = [r for r in refs if r in desc]
            require(target not in seen, '描述转引环')
            seen.add(target)
            v = desc[target]
            refs = PLACEHOLDER.findall(v)
        grouped[v].add(k)
    require(kinds == {'text':6310,'alias':1292,'mixed':6} and len(grouped)==3755, '关联范围不一致')
    rows = []
    def keys(t):
        return [] if t == '无' else t.split(' | ')
    with tsv.open(encoding='utf-8-sig', newline='') as fh:
        for i, r in enumerate(csv.DictReader(fh,delimiter='\t'),1):
            key = r['代表正文键']
            zh = desc[key]
            sha = sha256_bytes(zh.encode())
            assoc = keys(r['关联键全集'])
            require(sha == r['原文值SHA256'] and len(zh)==int(r['原文字符']) and
                    grouped.pop(zh)==set(assoc) and len(assoc)==len(set(assoc)), key)
            leaders = keys(r['领袖脚本直接键'])
            commanders = keys(r['军官脚本直接键'])
            require(set(leaders) == set(assoc) & script['desc'] and
                    set(commanders) == set(assoc) & script['set_leader_description'], '挂接异常 '+key)
            ns = options(assoc, names)
            rows.append(dict(id=i,key=key,zh=zh,sha=sha,keys=assoc,group=r['建议分组'],
                             scope=r['范围'],priority=r['优先看'],names=ns,
                             expected_names=int(r['英文称名候选数']),leaders=leaders,
                             officers=commanders,advisors=keys(r['顾问后缀候选键'])))
    require(not grouped and len(rows)==3755 and sum(len(x['keys']) for x in rows[:12])==25
            and sum(len(x['zh']) for x in rows[12:112])==32343
            and sum(x['priority']=='未触发' for x in rows[12:112])==70, '抽样范围异常')
    print(kinds, len(rows), sum(len(x['zh']) for x in rows), 'names',Counter(len(x['names']) for x in rows))
    print('Names to reconcile:', sum(len(x['names']) != x['expected_names'] for x in rows))
    return rows


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--apply',action='store_true')
    args=ap.parse_args()
    dest=ROOT/'build/en/catalog.json'
    data=collect(dest.with_name('selection.tsv'))
    if dest.exists():
        require(json.loads(dest.read_text('utf8'))==data,'已有底账不同，请先隔离')
    elif args.apply:
        with dest.open('x',encoding='utf8',newline='\n') as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
            f.write('\n')
