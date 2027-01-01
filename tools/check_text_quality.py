from __future__ import annotations
import re
from common import legacy_words

residue_patterns=[
    (re.compile(r'(^|[：:])\s*自检\s*'), '自检残留'),
    (re.compile(r'§[Y!GRTB]'), '审稿/颜色标记'),
    (re.compile(r'```|---option'), 'Markdown或写作块残留'),
    (re.compile(r'^(资料来源|参考资料|Sources?|Source)\s*[：:]'), '来源说明残留'),
]
errors=[]; warnings=[]; bios=0
for _, rel, no, key, value in legacy_words(errors):
    if not value.strip():
        errors.append(f'空本地化正文: {rel}:{no}: {key}')
    if not key.endswith('_desc') or re.fullmatch(r'\$[^$]+\$', value):
        continue
    bios += 1
    for rx, label in residue_patterns:
        if rx.search(value):
            errors.append(f'{label}: {rel}:{no}: {key}')
    if len(value) > 500:
        warnings.append(f'正文超过500字符，仅提示: {key} len={len(value)} ({rel}:{no})')
for x in warnings[:10]: print('WARN',x)
if len(warnings)>10: print(f'WARN ... 另有{len(warnings)-10}条历史长文，仅提示不阻断')
for e in errors: print('ERROR',e)
print(f'text_quality: biographies={bios} errors={len(errors)} warnings={len(warnings)}')
raise SystemExit(1 if errors else 0)
