"""Use isolated known-good and faulted pairs, never an inference about translation quality."""
import unittest
from english_signals import inspect_entry, inspect_batch


def row(zh, name="", key="person"):
    return {"key": key, "zh": zh, "names": {name: []} if name else {}}


def codes(result, kind="warnings"):
    return {item["code"] for item in result[kind]}


class Signals(unittest.TestCase):
    def clean(self, zh, en):
        self.assertEqual(inspect_entry(row(zh), en), dict(blockers=[], warnings=[]), (zh, en))

    def signal(self, zh, en, code, kind="warnings"):
        result = inspect_entry(row(zh), en)
        self.assertIn(code, codes(result, kind), (zh, en, result))

    def test_date_order(self):
        for good in ("March 6, 1941", "6th of March 1941", "6 Mar. 1941", "1941-03-06"):
            self.clean("1941年3月6日入伍。", f"He enlisted on {good}.")
        self.signal("1941年3月6日入伍。", "He enlisted on June 3, 1941.", "date_missing", "blockers")
        self.signal("1941年3月6日入伍。", "He enlisted on 03/06/1941.", "date_order")
        self.signal("1941年3月入伍。", "He enlisted in June 1941.", "month_missing")
        self.signal("1941年3月入伍。", "He enlisted on 6 March 1941.", "date_added")

    def test_date_relationship(self):
        zh = "1939年8月15日入伍，1941年9月12日离队。"
        self.clean(zh, "He joined on 15 August 1939 and left on 12 September 1941.")
        self.signal(zh, "He joined on 15 August 1941 and left on 12 September 1939.", "date_year", "blockers")
        self.signal(zh, "He joined on 12 September 1941 and left on 15 August 1939.", "date_sequence")
        self.signal("某人（1888—1941年9月12日）。1941年9月12日去世。",
                    "A man (1888–13 September 1941). He died on 12 September 1941.", "day_changed")

    def test_chinese_numerals_and_partial_dates(self):
        zh = "一九一〇年十一月二十八日生。"
        self.clean(zh, "She was born on 28 November 1910.")
        self.signal(zh, "She was born on 28 November 1912.", "year_missing", "blockers")
        self.clean("1940年3月28日至11月21日在任。", "He served from 28 March to 21 November 1940.")
        self.clean("1934年1至3月在任。", "He served from January through March 1934.")
        self.clean("1944年7月密谋案。", "The July Plot of 1944.")
        self.clean("参加九一八事变。", "He took part in the September 18 Incident.")
        self.clean("生于1901年2月19日或20日。", "He was born on 19 or 20 February 1901.")
        self.signal("生于1901年2月19日或20日。", "He was born on 19 February 1901.", "date_missing", "blockers")

    def test_date_relative_year(self):
        self.clean("1910年当选，次年卸任。", "He won in 1910 and left office in 1911.")
        self.clean("1910年当选，次年卸任。", "He won in 1910 and left office a year later.")
        self.clean("1910年当选，同年12月17日卸任。", "He won in 1910 and left on 17 December of that year.")
        self.signal("1910年当选，次年卸任。", "He won in 1910 and left that year.", "relative_year")
        self.signal("1910年当选，同年12月17日卸任。",
                    "He won in 1910 and left on 17 December of the following year.", "date_year", "blockers")

    def test_spans(self):
        self.clean("1921至22年任职。", "She served from 1921 to 1922.")
        self.clean("他（1898年—1963年2月16日）出生于村中。", "He (1898–16 February 1963) was born in a village.")
        self.signal("1921至1926年任职。", "She served from 1926 to 1921.", "year_span")
        self.signal("1921年末参战。", "He went to war in early 1921.", "year_part")
        self.clean("生于一八九〇年，战斗长达七月之久。", "He was born in 1890. Fighting lasted seven months.")

    def test_causality_and_negation(self):
        self.clean("他从未加入该党。", "He never joined the party.")
        self.signal("他从未加入该党。", "He joined the party.", "negation")
        self.signal("他拒绝参加。", "He took part.", "refusal")
        self.signal("他受伤导致失明。", "He was injured and later went blind.", "causality")
        self.signal("他受伤，之后失明。", "He went blind because of his injury.", "cause_added")
        self.signal("据称他参加了会议。", "He attended the meeting.", "qualification")

    def test_responsibility(self):
        zh = "法院认定他对屠杀负指挥责任。"
        self.clean(zh, "The court found that he bore command responsibility for the massacre.")
        self.signal(zh, "The court found that he personally ordered the massacre.", "command_order")
        self.signal(zh, "The court found him guilty of the massacre.", "command_responsibility")
        self.signal("他被控战争罪，最终获判无罪。", "He was convicted of war crimes.", "acquittal")
        self.signal("他被控战争罪。", "He committed war crimes.", "allegation")

    def test_terms(self):
        self.clean("他晋升海军中将。", "He was promoted to vice admiral.")
        self.signal("他晋升海军中将。", "He was promoted to rear admiral.", "term")
        self.clean("他是爱国联盟成员。", "He was a member of the Patriotic League.")

    def test_names(self):
        r = row("他后来成为将军。", "Jules Iserentant")
        self.assertIn("name_given", codes(inspect_entry(r, "Ernest Iserentant became a general.")))
        self.assertIn("name_unmatched", codes(inspect_entry(r, "John Smith became a general.")))
        r = row("他后来成为将军。", "François Dupond")
        self.assertFalse(codes(inspect_entry(r, "Francois Dupond became a general.")))
        self.assertIn("name_spelling", codes(inspect_entry(r, "François Dupond served. Dupont left.")))

    def test_same_subject(self):
        rows = [row("他任顾问。", "François Dupond", k) for k in ("k1", "k2")]
        partial = {"k1": "François Dupond served as an adviser."}
        self.assertFalse(codes(inspect_batch(rows, partial)["k1"]))
        both = inspect_batch(rows, partial | {"k2": "Francois Dupond became an advisor."})
        for result in both.values():
            self.assertEqual(codes(result), {"cross_spelling", "term_spelling"})
        with self.assertRaises(ValueError):
            inspect_batch(rows, {"invalid": "Text."})

    def test_tail(self):
        self.signal("他晚年定居巴黎，最终去世。", "He settled in Paris.", "tail_fact")
        self.signal("他取得了胜利。", "He won the", "tail_stop")
        self.signal("他取得了胜利。", "He won...", "tail_stop")
        self.signal("他取得了胜利。", "He won the 胜利.", "markup", "blockers")
        self.signal("他取得了胜利。", "", "empty", "blockers")
        self.signal("他在首都去世，享国葬。", "He died in the capital.", "tail_fact")
        self.clean("他在首都去世，享国葬。", "He died in the capital and was given a state funeral.")


if __name__ == "__main__":
    unittest.main()
