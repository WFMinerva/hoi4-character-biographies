from __future__ import annotations
from common import ROOT, STRUCTURE, lex_script


def instance_order_errors(text, path):
    tokens = lex_script(text)
    errors = []
    for index, token in enumerate(tokens):
        if token.quoted or token.value != "instance":
            continue
        tail = tokens[index + 1:index + 5]
        if tuple(t.value for t in tail[:2]) != ("=", "{"):
            continue
        if len(tail) != 4 or tail[2].quoted or tuple(t.value for t in tail[2:]) != ("allowed", "="):
            errors.append(f"人物定义的 instance 必须先写 allowed: {path}:{token.line}")
    return errors

errors = []
checked = 0
for base in (ROOT/'src/shared', ROOT/'src/full_only'):
    for p in base.rglob('*.txt'):
        rel = p.relative_to(ROOT)
        try:
            text = p.read_text(encoding='utf-8-sig')
        except UnicodeDecodeError as exc:
            errors.append(f'UTF-8 解码失败: {rel}: {exc}')
            continue
        checked += 1
        depth = 0
        for match in STRUCTURE.finditer(text):
            value = match[0]
            if value == '{':
                depth += 1
            elif value == '}':
                if depth:
                    depth -= 1
                else:
                    errors.append(f'多余右括号: {rel}:{text.count(chr(10), 0, match.start()) + 1}')
            elif value == '"':
                errors.append(f'字符串引号未闭合: {rel}')
                break
        else:
            if depth:
                errors.append(f'大括号不平衡({depth}): {rel}')
            if 'instance' in text and p.relative_to(base).parts[:2] == ("common", "characters"):
                errors.extend(instance_order_errors(text, rel))
for e in errors: print('ERROR',e)
print(f'structure: checked={checked} errors={len(errors)}')
raise SystemExit(1 if errors else 0)
