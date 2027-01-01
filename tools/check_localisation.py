from __future__ import annotations
from collections import defaultdict
from common import SOURCE_ROOTS, iter_desc_assignments, legacy_words, read_utf8, source_relative

locations = defaultdict(dict)
# Some retained language files have only a header and comments.
files = [p for base in SOURCE_ROOTS for p in base.rglob("*.yml")]
keys = set()
errors = []
for language, rel, no, key, _ in legacy_words(errors):
    keys.add(key)
    book = locations[language]
    if key in book:
        errors.append(f'{language}重复key {key}: {book[key]}, {rel}:{no}')
    else:
        book[key] = f'{rel}:{no}'

# The historical English dictionaries are partial. All project keys need a Chinese entry.
refs = 0
for base in SOURCE_ROOTS:
    for path in base.rglob('*.txt'):
        text = read_utf8(path)
        if 'CBIO_' not in text:
            continue
        for line, value, _ in iter_desc_assignments(text):
            key = value.strip('"')
            if key.startswith('CBIO_'):
                refs += 1
                if key not in locations['l_simp_chinese']:
                    errors.append(f'CBIO desc引用缺少MOD本地化 {key}: {source_relative(path)}:{line}')

for error in errors:
    print('ERROR', error)
print(f'localisation: files={len(files)} languages={len(locations)} keys={len(keys)} cbio_desc_refs={refs} errors={len(errors)}')
raise SystemExit(1 if errors else 0)
