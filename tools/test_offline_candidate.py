"""Independently replay the two permitted v2.1 control-flow edits in reverse."""
import re
from collections import Counter

from check_unified import V21_MAIN_SHA
from common import sha256_bytes


def _tree(raw):
    # The pinned script has only ordered assignments/comparisons. Keep quotes and duplicate keys.
    tokens = iter(re.findall(rb'"(?:[^"\\]|\\.)*"|[^\s{}=<>#"]+|\S', raw))

    def block(nested):
        rows = []
        for key in tokens:
            if key == b"}":
                if not nested:
                    raise AssertionError("多余的闭括号")
                return tuple(rows)
            op, value = next(tokens, None), next(tokens, None)
            if op not in (b"=", b"<", b">") or value is None:
                raise AssertionError(f"无效的脚本语句 {key!r}")
            rows.append((key, op, block(True) if value == b"{" else value))
        if nested:
            raise AssertionError("脚本块没有结束")
        return tuple(rows)

    return block(False)


def _compare_tree(raw, *, original):
    start = (b"on_actions", b"on_startup", b"effect")
    groups = Counter()

    def walk(rows, path=(), date=None):
        for key, op, value in rows:
            if isinstance(value, tuple) and value:
                if original and key == b"if" and path == start:
                    date = value[0]
                if original and key == b"if" and path == start + (b"if", b"if") and value[0] == date:
                    # Only the baseline's repeated date gate in the same startup effect.
                    yield from value[1:]
                    continue
                if not original and key == b"if" and len(value) > 2:
                    guard, *body = value
                    match guard:
                        case (b"limit", b"=", ((b"has_character", b"=", _),)) if all(
                            row[0] != b"else_if" for row in body
                        ):
                            groups[len(body)] += 1
                            for action in body:
                                yield key, op, (guard, action)
                            continue
                value = tuple(walk(value, path + (key,), date))
            yield key, op, value

    result = tuple(walk(_tree(raw)))
    if not original and groups != {2: 27, 3: 1, 4: 3, 5: 2}:
        raise AssertionError(f"同人合并分布异常 {groups}")
    return result


def exercise_candidate(before: bytes, after: bytes):
    if sha256_bytes(before) != V21_MAIN_SHA:
        raise AssertionError("原件不是已核准的 v2.1 主脚本")
    expected = _compare_tree(before, original=True)

    def verify(raw):
        if _compare_tree(raw, original=False) != expected:
            raise AssertionError("候选还原后脚本作用域、条件、效果或顺序不同")

    verify(after)
    for old, new in (
        (b"has_start_date >", b"has_start_date <"),
        (b"has_character = XSM_ma_buqing", b"has_character = XSM_ma_bufang"),
        (b"owner = { tag = GSM", b"owner = { tag = XSM"),
        (b"else_if =", b"if ="),
        (b"PREV =", b"ROOT ="),
        (b"option = CHECKED", b"option = KEEP"),
        (b"Graveyard of Empires", b"other"),
        (b"add_to_temp_variable =", b"set_temp_variable ="),
        (b"days < 2", b"days < 3"),
        (b"CBIO_HOI120_zia_desc", b"CBIO_HOI120_janjua_desc"),
    ):
        try:
            verify(after.replace(old, new, 1))
        except AssertionError:
            continue
        raise AssertionError(f"未拦截篡改 {old!r}")
    print("OK  offline_candidate.py: 33 组合并、开局日期、完整有序脚本树和篡改反例")
