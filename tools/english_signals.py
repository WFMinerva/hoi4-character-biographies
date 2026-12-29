"""Bilingual warning signals for isolated English drafts. Never approves or edits a text."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import unicodedata

from check_unified import check_path, require, unique_object
from common import ROOT, sha256_bytes

BASE = ROOT / "build/en"
SIGNALS = BASE / "signals"
YEAR = r"(?:1[5-9]|20)\d\d"
YEARS = re.compile(rf"(?<!\d){YEAR}(?!\d)")
SPAN = re.compile(rf"(?<!\d)({YEAR})年?\s*(?:-|—|–|至|到|~|～|to|through|until)\s*({YEAR}|\d\d)(?!\d)", re.I)
DIGITS = str.maketrans("〇零○一二三四五六七八九", "000123456789")
MONTHS = "January February March April May June July August September October November December".split()
MONTH_NO = {m[:3].lower(): i for i, m in enumerate(MONTHS, 1)}
MONTH = r"\b(?:" + "|".join(MONTHS + [m[:3] for m in MONTHS] + ["Sept"]) + r")\b\.?"
DAY = r"(?:3[01]|[12]\d|0?[1-9])(?!\d)(?:st|nd|rd|th)?"
DAYS = rf"(?<!\d){DAY}(?:\s*(?:to|through|or|and|[-–—])\s*{DAY})?"
EN_DATE = re.compile(rf"(?:(?P<pre>{DAYS})\s+(?:of\s+)?)?(?P<month>{MONTH})"
                     rf"(?(pre)|(?:\s+(?P<post>{DAYS}))?)(?:,?\s+(?P<year>{YEAR})(?!\d))?", re.I)
ZH_DATE = re.compile(rf"(?P<y>{YEAR}年|次年|翌年|当年|同年|是年)?"
                     r"(?<!\d)(?P<m>1[0-2]|0?[1-9])月(?P<days>\d{1,2}日?(?:(?:至|到|或|、|—|–|-)\d{1,2})?日)?")
NEXT = r"(?:the )?(?:next|following) year|(?:one|a) year later"
REL = re.compile(rf"\b(?:{NEXT}|(?:the )?previous year|(?:the )?same year|that year)\b", re.I)
NUMERIC = re.compile(rf"\b(?:({YEAR})[./-](\d{{1,2}})[./-](\d{{1,2}})|"
                     rf"(\d{{1,2}})[./-](\d{{1,2}})[./-]({YEAR}))\b")


def clip(text, a, b, side=22):
    return text[max(a - side, 0):min(b + side, len(text))].strip()


def chinese_dates(zh):
    # Keep ordinary Chinese prose intact, including names containing numeral characters.
    def number(match):
        value = match[1].translate(DIGITS)
        if "十" in value:
            a, b = value.split("十")
            return (a or "1") + (b or "0")
        return value

    zh = re.sub(r"([一二][零〇○一二三四五六七八九]{3})(?=年|至|到|[—–-]|[，、）)])", number, zh)
    zh = re.sub(r"([一二三]?十[一二三四五六七八九]?|[一二三四五六七八九])(?=月|日)", number, zh)
    zh = re.sub(r"(\d{4}年)(1[0-2]|[1-9])(?:月至|月到|至|到)(1[0-2]|[1-9])月", r"\1\2月至\3月", zh)
    return zh


def intervals(text):
    for m in SPAN.finditer(text):
        # In "1898–16 February 1963" the end starts with the day, not the year 1916.
        if len(m[2]) == 2 and re.match(rf"(?:月|日|[./-]\d|\s+(?:of\s+)?{MONTH})", text[m.end():], re.I):
            continue
        end = m[2] if len(m[2]) == 4 else m[1][:2] + m[2]
        if end < m[1] and len(m[2]) == 2:
            end = str(int(end) + 100)
        yield m, m[1], end


def last_year(text, pos):
    prev = list(YEARS.finditer(text, 0, pos))
    return int(prev[-1][0]) if prev else None


@dataclass(frozen=True)
class Date:
    year: int | None
    month: int
    days: tuple
    explicit: bool
    quote: str


def dates(text, en):
    if en:
        for m in NUMERIC.finditer(text):
            if m[1]:
                yield Date(int(m[1]), int(m[2]), (int(m[3]),), True, m[0])
            else:
                a, b, yr = map(int, m.groups()[3:])
                for month, day in sorted({(a, b), (b, a)}):
                    if 1 <= month <= 12 and 1 <= day <= 31:
                        yield Date(yr, month, (day,), True, m[0])
    for m in (EN_DATE if en else ZH_DATE).finditer(text):
        prev = last_year(text, m.start())
        if en:
            month = MONTH_NO[m["month"][:3].lower()]
            days = m["pre"] or m["post"] or ""
            year = int(m["year"]) if m["year"] else None
            if not year and not days and m["month"].islower():
                continue
            if not year:
                following = text[m.end():m.end()+60]
                # Ranges commonly share a year at the end. A named event can also intervene.
                shared = re.match(rf"\s*(?:through|until|to|[-–—])\s*(?:{DAYS}\s+)?{MONTH}"
                                  rf"(?:\s+{DAYS})?,?\s+({YEAR})\b", following, re.I)
                event = re.match(rf"\s+(?:[A-Z][a-z]+\s+){{0,3}}of\s+({YEAR})\b", following)
                if shared or event:
                    year = int((shared or event)[1])
            if not year and prev:
                prefix, suffix = text[max(m.start()-25, 0):m.start()], text[m.end():m.end()+32]
                rel = re.match(rf"\s+(?:of )?({REL.pattern})", suffix, re.I)
                if rel:
                    year = prev + (1 if re.fullmatch(NEXT, rel[1], re.I) else -1 if "previous" in rel[1].lower() else 0)
                elif re.search(r"\b(?:that|the following|the next)\s+$", prefix, re.I):
                    year = prev if prefix.lower().endswith("that ") else None
        else:
            month = int(m["m"])
            days = m["days"] or ""
            y = m["y"] or ""
            before, after = text[max(0, m.start() - 3):m.start()], text[m.end():m.end()+3]
            if not (days or y) and (re.search(r"不足|历时|长达|为期|不到|共计|持续", before)
                                    or re.match(r"之久|区|革命|党|社|报|协会", after)):
                continue
            year = int(y[:-1]) if y[:1].isdigit() else None
            if not year and prev and y:
                year = prev + (y in ("次年", "翌年"))
        yield Date(year or prev, month, tuple(map(int, re.findall(r"\d+", days))), bool(year),
                   clip(text, m.start(), m.end(), 10))


def calendar_signals(zh, en, flag):
    z = chinese_dates(zh)
    src, dst = set(YEARS.findall(z)), set(YEARS.findall(en))
    spans = list(intervals(z))
    src.update(b for _, _, b in spans)
    english = list(intervals(en))
    dst.update(b for _, _, b in english)
    explicit = set(re.findall(rf"(?<!\d)({YEAR})年", z)) | {y for _, a, b in spans for y in (a, b)}
    if src - dst:
        flag("year_missing", ", ".join(sorted(src - dst)), ", ".join(sorted(dst - src)),
             "英文未找到对应四位数，核对明确年份及数字用途", bool((src - dst) & explicit))
    # Chinese may express the same year relatively, or name only the decade.
    inferred = set()
    for m in re.finditer(r"次年|翌年|前一年|(?<!\d)[一两二三四五六七八九\d]年后|[一二三四五六七八九]十年代", z):
        prev = last_year(z, m.start())
        if prev:
            if m[0].endswith("年代"):
                inferred.add(str(prev // 100 * 100 + int(m[0][0].translate(DIGITS)) * 10))
            else:
                offset = -1 if m[0] == "前一年" else 1
                if m[0].endswith("后"):
                    offset = int(m[0][0].replace("两", "二").translate(DIGITS))
                inferred.add(str(prev + offset))
    extra = dst - src - inferred
    if extra:
        flag("year_extra", "", ", ".join(sorted(extra)), "英文新增四位数，核对纪年、人数或番号")
    for match, a, b in spans:
        if not {a, b} <= dst:
            continue
        if any((a, b) == (x, y) for _, x, y in english):
            continue
        if any((b, a) == (x, y) for _, x, y in english) or not re.search(a + r".{0,110}?" + b, en, re.S):
            flag("year_span", match[0], " / ".join(m[0] for m, _, _ in english) or en[:80], "核对区间起止与顺序")
    for m in re.finditer(rf"({YEAR})年(初|底|末|上半年|下半年)", z):
        marker = {"初": r"early|start|beginning|first", "上半年": "first half", "下半年": "second half|latter half"}
        allowed = marker.get(m[2], "late|end|close|closing|last|final")
        if not re.search(rf"(?:{allowed}).{{0,16}}{m[1]}|{m[1]}.{{0,16}}(?:{allowed})", en, re.I):
            flag("year_part", m[0], near(en, m.start(), len(z)), "核对年初、年末或半年限定")
    english_dates, chinese = list(dates(en, True)), list(dates(z, False))
    for m in NUMERIC.finditer(en):
        if m[4] and int(m[4]) != int(m[5]) and max(int(m[4]), int(m[5])) <= 12:
            flag("date_order", "", m[0], "数字日期的日月顺序不唯一，宜使用英文月份")
    for date in chinese:
        hits = [dt for dt in english_dates if dt.month == date.month]
        candidates = [dt for dt in hits if not date.days or set(date.days) <= set(dt.days)]
        if not candidates:
            evidence = hits or [dt for dt in english_dates if dt.year == date.year] or english_dates
            conflict = any(dt.explicit and dt.year == date.year and dt.days for dt in evidence)
            flag("date_missing" if date.days else "month_missing", date.quote,
                 " / ".join(dt.quote for dt in evidence[:3]) or en[:80], "核对月日、备选日期、日月倒置或漏译",
                 bool(date.days and date.explicit and conflict))
        elif date.year and all(dt.year and dt.year != date.year for dt in candidates):
            flag("date_year", date.quote, candidates[0].quote, "月日相同，结合上下文复核所指年份",
                 date.explicit and all(dt.explicit for dt in candidates))
    for dt in english_dates:
        if (dt.month, dt.days) == (9, (18,)) and re.search(r"九·?一·?八事变", zh):
            continue
        if dt.days and dt.explicit and not NUMERIC.fullmatch(dt.quote) and not any(
                source.month == dt.month and set(dt.days) <= set(source.days) for source in chinese):
            repeated = [d for d in chinese if d.year == dt.year and d.month == dt.month and d.days]
            if repeated:
                flag("day_changed", repeated[0].quote, dt.quote,
                     "同年同月出现额外日期，检查是否只改了重复日期中的一处")
            elif not any(s.days and s.year == dt.year for s in chinese):
                flag("date_added", "", dt.quote, "英文具体月日未在中文同年找到，复核新增日期")
    left = [(d.year, d.month, d.days) for d in chinese if d.explicit and d.days]
    right = [(d.year, d.month, d.days) for d in english_dates if d.explicit and d.days]
    if left != right and Counter(left) == Counter(right):
        flag("date_sequence", str(left), str(right), "完整日期集合相同但先后调换，核对所属事件")
    for m in re.finditer(r"次年|翌年|同年", z):
        prev = last_year(z, m.start())
        if not prev:
            continue
        nxt = m[0] != "同年"
        window = near(en, m.start(), len(z), 140)
        opposite = r"that year|same year" if nxt else NEXT
        if re.search(opposite, window, re.I) and not re.search(NEXT if nxt else r"that year|same year", window, re.I):
            flag("relative_year", clip(z, *m.span()), window, "次年与同年可能对调")
        elif nxt and not re.search(rf"{NEXT}|{prev + 1}|\bfollowing\b|\bnext\b", window, re.I):
            flag("relative_year", clip(z, *m.span()), window, "核对下一年是否遗漏")


def near(en, pos, length, size=85):
    at = int(pos * len(en) / max(1, length))
    return clip(en, at, at, size)


# These are prompts to check the local clause, not acceptance rules or translations.
CLAUSES = [
    ("negation", r"从未|未曾|未能|未获|没有|并非|不能|无法|未取得|未再|未履行|不曾|不得(?!不)|未(?:参|下令|出任|加入|找到|达成|被|曾|在|当选|担任|受|实施|成功|指挥)|不(?:是|承认|支持|赞成|愿|同意|主张|再)",
     r"\b(?:no|not|never|neither|nor|without|cannot|unable|unsuccessful|lack\w*|fail\w*|refus\w*|reject\w*|denied|denial|prevent\w*|unfulfilled|unrealized|little|couldn't|didn't|wasn't|too few|too little|inadequate|incapacitated|insufficient|barred|barring|preclud\w*|withheld|unsuccessfully|untold)\b", "核对否定、未遂或未获许可"),
    ("refusal", r"拒绝|拒不|拒签|拒任|拒领|拒降",
     r"\b(?:refus\w*|declin\w*|reject\w*|would not|unwilling|turned down|vetoed|blocked|opposed|barred|resist\w*|rather than)\b", "核对拒绝的主体和对象"),
    ("qualification", r"一说|另说|另有说法|据称|据说|据传|相传|据记载|尚无定论|存疑|可能是|或许|说法不一|记载不一|受到质疑|有争议|无法确认",
     r"\b(?:perhaps|supposed\w*|report\w*|according|reputed\w*|possibly|may|might|believ\w*|said|some|accounts?|unclear|uncertain|disput\w*|differ\w*|controvers\w*|rumor\w*|question\w*|doubt\w*|apparently|alleg\w*|unconfirmed|suggest\w*|or)\b", "不确定或归因可能被写成定论"),
    ("allegation", r"被指控|被控|遭指控|涉嫌|被指(?!定|派|挥|名)|被怀疑",
     r"charg\w*|suspic\w*|suspect\w*|accus\w*|indict\w*|alleg\w*|claim\w*|implicat\w*|blam\w*", "指控与事实认定要区分"),
    ("acquittal", r"无罪|获判无罪|宣告无罪",
     r"acquit\w*|not guilty|cleared|innocen\w*|exonerat\w*", "核对无罪裁决"),
    ("war_crime", r"战争罪|战犯", r"war crim\w*|crimes? of war", "战争罪与战犯罪名"),
    ("massacre", r"屠杀|大规模杀害", r"massacr\w*|kill\w*|murder\w*|slaughter\w*|atrocit\w*|purge\w*|execut\w*|genocid\w*|bloodbath", "核对屠杀及责任归属"),
    ("execution", r"被处决|遭处决|被枪决|被绞死|被处死|遭枪决",
     r"execut\w*|put to death|hanged|shot|firing squad|guillotin\w*|behead\w*|hang\w*|killed", "核对处决及执行者"),
    ("death_sentence", r"判.{0,3}死刑", r"sentenc\w*.{0,18}death|death (?:sentence|penalty)|condemned to (?:die|death)", "核对死刑判决与是否执行"),
    ("causality", r"因此|因而|致使|导致|使得|因[^,，。；]{1,22}而|由此",
     r"\b(?:because|due to|on suspicion of|on (?:the )?grounds|reason|thereby|consequen\w*|caus\w*|result\w*|lead(?:ing|s)?|led|prompt\w*|bring\w*|brought|cost|earn\w*|driv\w*|drove|for|so|thus|over|as|since|made|making|forcing|forced|allowing|left|hence|triggered|turned|meant|setting|set|beginning)\b", "核对因果是否弱化为先后"),
]
TERMS = [
    (r"海军中将", r"vice[ -]admiral", "vice admiral"),
    (r"海军少将", r"rear[ -]admiral|flotilla admiral", "rear admiral"),
    (r"海军上将", r"\badmiral\b", "admiral"),
    (r"陆军中将", r"lieutenant[ -]general|general of (?:the )?\w+", "lieutenant general"),
    (r"陆军少将", r"major[ -]general", "major general"),
    (r"陆军上将", r"\bgeneral\b|generaloberst", "general"),
    (r"元帅", r"marshal|admiral of the fleet|fleet admiral|generalissimo|general of the army|grossadmiral|feldmarschall", "marshal / equivalent"),
    (r"总参谋长", r"chief of (?:the )?(?:\w+ ){0,4}staff|head of (?:the )?(?:\w+ ){0,4}staff", "chief of staff"),
    (r"第一次世界大战|(?<![战了此为仅有第])一战(?:期间|中|后|时|爆发)", r"world war (?:I|1|one)\b|first world war|great war|\bwwi\b", "World War I"),
    (r"第二次世界大战|二战", r"world war (?:II|2|two)\b|second world war|\bwwii\b", "World War II"),
    (r"国际联盟|(?<![爱法美德英苏俄中])国联(?!合|盟|邦)", r"league of nations", "League of Nations"),
    (r"联合国(?!军|家)", r"united nations|\bU\.?N\.?\b", "United Nations"),
    (r"珍珠港", r"pearl harbou?r", "Pearl Harbor"),
    (r"中途岛", r"midway", "Midway"),
]
SPELLINGS = [
    ("总司令", r"\bcommander[- ]in[- ]chief\b"),
    ("参谋长", r"\bchief[- ]of[- ]staff\b"),
    ("国防", r"\bdefen[sc]e\b"),
    ("顾问", r"\badvis[eo]r\b"),
    ("珍珠港", r"\bpearl harbou?r\b"),
    ("第二次世界大战|二战", r"\b(?:World War (?:Two|II|2)|Second World War|WWII)\b"),
]
TAIL_FACTS = [
    (r"去世|逝世|病逝|病故|病死|身亡|卒于|年卒|辞世|死亡|死于|遇害|阵亡|殉职|随舰沉没",
     r"\b(?:die[ds]?|death(?! penalty| sentence| row)|passed away|lost (?:his|her) life|killed|perished|dead|succumbed|fell|fallen|assassinated|shot|executed|took (?:his|her) own life|suicide|murdered|went down|sank)\b",
     "死亡信息"),
    (r"国葬|军葬|葬礼|葬仪|埋葬|安葬|葬于|火化|下葬", r"funeral|bur(?:ial|ied)|laid to rest|interred|cremat|military honors", "葬仪或安葬"),
    (r"追授|追赠|追封|追晋|追认", r"posthum\w*|after (?:his|her) death|after (?:he|she) died", "身后追授"),
    (r"以(?:其|他|她).{0,5}(?:命名|为名)", r"named|bear\w* .{0,15}name|in .{0,8}honou?r|commemorat\w*", "纪念命名"),
    (r"受(?:到)?质疑|存疑|争议|一说|尚无定论", r"controvers\w*|doubt\w*|disput\w*|challeng\w*|question\w*|uncertain|unclear|debate\w*|contested|account\w*", "史料分歧"),
    (r"自杀|自尽|自裁", r"suicide|suicidal|own life|shot (?:himself|herself)|killed (?:himself|herself)", "死亡方式"),
    (r"平反|昭雪|撤销原判", r"rehabilitat\w*|exonerat\w*|overturn\w*|cleared|quash\w*|revers\w*|annull\w*|vacat\w*|set aside", "身后平反或撤判"),
    (r"悼词|悼文", r"eulog\w*|tribute|memorial|obituar\w*|funeral", "悼词"),
]


def semantic_signals(zh, en, flag):
    for code, source, target, reason in CLAUSES:
        for hit in re.finditer(source, zh):
            window = near(en, hit.start(), len(zh), 200)
            if not re.search(target, window, re.I):
                flag(code, clip(zh, *hit.span()), near(en, hit.start(), len(zh)), reason)
                break
    for pattern, term, expected in TERMS:
        m = re.search(pattern, zh)
        if m and not re.search(term, en, re.I):
            flag("term", clip(zh, *m.span()), near(en, m.start(), len(zh)), "核对称谓或术语 " + expected)
    m = re.search(r"指挥责任|监督责任|上级责任|未能制止|疏于监督", zh)
    if m:
        command = re.search(r"command (?:responsibility|liability)|(?:responsib\w*|liab\w*).{0,48}(?:command|subordinates)|"
                            r"(?:command|subordinates).{0,48}(?:responsib\w*|liab\w*)|fail\w* to (?:prevent|stop|control)", en, re.I)
        act = re.search(r"\b(?:personally |directly |himself |herself )?(?:ordered|gave (?:the )?orders?|"
                        r"commanded (?:his |her )?(?:men|troops|subordinates) to|directed (?:them|his troops) to)\b"
                        r".{0,90}?(?:tortur|kill|arrest|massacr|execut|murder|slaughter|atrocit)", en, re.I)
        if act and not re.search(r"下令|命令|指令|亲自指挥|授意", zh):
            flag("command_order", clip(zh, *m.span()), clip(en, *act.span()), "指挥责任可能被改成亲自下令")
        if not command:
            flag("command_responsibility", clip(zh, *m.span()), near(en, m.start(), len(zh)), "复核指挥责任、未制止与直接实施的区别")
    added = re.search(r"\b(?:as a result of|because of|caused by|consequently|therefore|which caused|this led to)\b", en, re.I)
    if added and not re.search(r"因|由此|导致|使|造成|缘于|故|令|以.{1,12}为由|得益|引发|激起|招致|带来|而|为此|从而|促|源于|受.{1,8}影响|迫|遂|据此", zh):
        flag("cause_added", near(zh, added.start(), len(en), 24), clip(en, *added.span(), 40), "核对是否把先后改成因果")
    tail = re.split("[。！？]", zh.rstrip("。！？"))[-1][-35:]
    for source, concept, label in TAIL_FACTS:
        if re.search(source, tail) and not re.search(concept, en[-max(290, len(en)//4):], re.I):
            flag("tail_fact", tail, en[-112:], f"末句{label}可能遗漏或前移")
    if re.search(r"(?:\.{3}|…|[,;:\-–—])[\s\"'”’)]*$", en) or not re.search(r"[.!?][\"'”’)]*$", en):
        flag("tail_stop", tail, en[-112:], "核对末句中断、截短或标点缺失")
    if len(zh) >= 80 and len(en) < len(zh) * 1.5:
        flag("short", zh[-42:], en[-112:], f"篇幅异常短，检查漏译，原文{len(zh)}字符，译文{len(en)}字符")


def fold(s):
    s = unicodedata.normalize("NFKD", s.casefold()).translate(str.maketrans("ıøłđð", "ioldd"))
    return " ".join(re.findall("[a-z]+", "".join(c for c in s if not unicodedata.combining(c))))


def name_options(row):
    if row.get("names"):
        return list(row["names"])
    key = re.sub(r"(?i)^(?:CBIO_)?(?:[A-Z]{3}|POLITICS)_|_desc$", "", row["key"])
    return [key.replace("_", " ")] if re.fullmatch("[a-zA-Z]+_[a-zA-Z]+", key) else []


def seen_name(name, en):
    tokens = [k for k in fold(name).split() if len(k) >= 3 and k not in ("von", "van", "the", "bin", "ibn")]
    if not tokens:
        return None
    raw = list(re.finditer(r"[^\W\d_]+", en))
    actual = [fold(m[0]) for m in raw]
    # Retain spelling and accents for cross-entry checks. Permit inverted name order and middle names.
    for i, word in enumerate(actual):
        if word not in tokens:
            continue
        for j in range(i, min(i + len(tokens) + 3, len(actual))):
            if {tokens[0], tokens[-1]} <= set(actual[i:j+1]):
                return " ".join(m[0] for m in raw[i:j+1] if fold(m[0]) in (tokens[0], tokens[-1]))
    return None


def name_signals(row, en, flag):
    names = name_options(row)
    seen = [n for n in names if seen_name(n, en)]
    if len({fold(n) for n in names}) > 1:
        flag("name_candidates", row["zh"][:44], " / ".join(names), "同稿关联多个游戏称名，核对实际传主与各岗位")
    if names and not seen:
        tokens = set(fold(en).split())
        if not any(fold(name).split() and fold(name).split()[-1] in tokens for name in names):
            flag("name_unmatched", row["zh"][:44], en[:122], "未定位候选称名，可能是隐含主语或异译 " + " / ".join(names))
        elif all(fold(n).split() and fold(n).split()[0] not in tokens for n in names):
            flag("name_given", row["zh"][:44], en[:122], "仅姓氏命中，核对是否同人 " + " / ".join(names))
    for name in seen:
        surname = fold(name).split()[-1]
        if len(surname) < 6:
            continue
        for m in re.finditer(r"\b[A-Z][a-z]{4,}\b", en):
            word = fold(m[0])
            if (word != surname and len(word) == len(surname) and word[:2] == surname[:2]
                    and sum(a != b for a, b in zip(word, surname)) == 1):
                flag("name_spelling", name, clip(en, *m.span()), "传主姓名有仅差一个字母的拼写")
                break


def inspect_entry(row, text):
    """Return local flags with Chinese and English evidence. A blocker suspends automatic processing only."""
    result = {"blockers": [], "warnings": []}

    def flag(code, zh, en, why, block=False):
        field = result["blockers" if block else "warnings"]
        evidence = dict(code=code, zh=zh[:100], en=en[:175], why=why)
        if evidence not in field:
            field.append(evidence)

    if not isinstance(text, str) or not text.strip():
        flag("empty", row["zh"][:42], "", "空译文或类型错误", True)
        return result
    zh = row["zh"]
    if re.search(r"[\u3400-\u9fff]|[\x00$§\[\]{}]|(?:\x60){3}", text):
        flag("markup", "", re.search(r".{0,18}(?:[\u3400-\u9fff\x00$§\[\]{}]|\x60{3}).{0,18}", text)[0],
             "残留中文、占位符或脚本符号", True)
    if zh.replace(r"\n", "\n").count("\n") != text.replace(r"\n", "\n").count("\n"):
        flag("breaks", "", "", "原文与译文段落换行数不同", True)
    if text.count('"') % 2 or text.count("“") != text.count("”"):
        flag("quotes", "", text[-100:], "核对未闭合双引号")
    calendar_signals(zh, text, flag)
    semantic_signals(zh, text, flag)
    name_signals(row, text, flag)
    return result


def inspect_batch(rows, draft):
    """Return flags by representative key. Partial drafts are supported."""
    data = {r["key"]: r for r in rows}
    require(len(data) == len(rows), "底表代表键重复")
    require(isinstance(draft, dict) and draft and draft.keys() <= data.keys(), "需要已登记代表键到译文的非空字典")
    reports = {k: inspect_entry(data[k], text) for k, text in draft.items()}
    versions = defaultdict(lambda: defaultdict(set))
    for k, en in draft.items():
        if not isinstance(en, str):
            continue
        for name in name_options(data[k]):
            spelling = seen_name(name, en)
            if spelling:
                group = fold(name)
                versions[group, "name"][spelling].add(k)
                for source, pattern in SPELLINGS:
                    if re.search(source, data[k]["zh"]):
                        for m in re.finditer(pattern, en, re.I):
                            versions[group, source][m[0].casefold()].add(k)
    for (group, kind), spellings in versions.items():
        if len(spellings) <= 1:
            continue
        for form, keys in spellings.items():
            for k in keys:
                others = [f"{variant} ({min(refs)})" for variant, refs in spellings.items() if variant != form]
                reports[k]["warnings"].append(dict(
                    code="cross_spelling" if kind == "name" else "term_spelling", zh=data[k]["zh"][:30],
                    en=form + " / " + " / ".join(others)[:110],
                    why="同一候选称名出现拼写或姓名顺序差异，先核是否同人" if kind == "name"
                    else f"同名传主的术语写法不同，核对语境和一致性 {kind}"))
    return reports


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog", type=Path, default=BASE / "catalog.json")
    p.add_argument("--draft", type=Path, required=True)
    p.add_argument("--out", type=Path)
    p.add_argument("--apply", action="store_true", help="只在 build/en/signals 下新建报告，已存在时只比对")
    args = p.parse_args()
    if args.apply and not args.out:
        p.error("--apply 需要 --out")
    try:
        catalog, draft = args.catalog.read_bytes(), args.draft.read_bytes()
        entries = inspect_batch(json.loads(catalog, object_pairs_hook=unique_object),
                                json.loads(draft, object_pairs_hook=unique_object))
        counts = {kind: sum(bool(v[kind]) for v in entries.values()) for kind in ("blockers", "warnings")}
        codes = Counter(x["code"] for v in entries.values() for kind in v.values() for x in kind)
        report = dict(approval=False, catalog_sha256=sha256_bytes(catalog), draft_sha256=sha256_bytes(draft),
                      count=len(entries), flagged_entries=counts, flags_by_code=codes, entries=entries)
        raw = (json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
        if args.out:
            out = args.out.absolute()
            check_path(SIGNALS, out)
            require(out.suffix == ".json", "报告须使用 JSON 扩展名")
            if args.apply and not out.exists():
                out.parent.mkdir(parents=True, exist_ok=True)
                with out.open("xb") as fp:
                    fp.write(raw)
            require(out.read_bytes() == raw, "已有报告内容不同，请改用未占用的输出路径")
            print(len(entries), counts, dict(codes))
        else:
            print(raw.decode(), end="")
        return 1 if counts["blockers"] else 0
    except (ValueError, OSError, TypeError, KeyError) as error:
        p.exit(2, f"ERROR english_signals: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
