"""Compile the v2.1 startup table to an exact replay and an offline-only proposal."""
import argparse
from pathlib import Path
from string import Template

from check_unified import MAIN, check_path, load_unified_files, require
from common import ROOT, sha256_bytes

TABLE = ROOT / "workbench/startup_v21.txt"
LIGHT_SHA = "275148d3edde23392b9d1d0705560901d11ada23cde8d35218c1a5f2b232d1fa"
OFFICER = Template("""    $person = {
     if = { limit = { is_character = $person is_unit_leader = yes is_${branch}_leader = yes owner = { tag = $country } }
      set_leader_description = "$key"
     }
    }
""")
RULING = Template("""    if = { limit = { has_government = $party has_country_leader_ideology = $ideology }
     if = { limit = { has_country_leader = { character = $person ruling_only = yes } $person = { is_character = $person owner = { tag = $country } has_ideology = $ideology } }
      set_country_leader_description = { desc = "$key" }
     }
    }
""")
OPPOSITION = Template("""    else_if = { limit = { has_game_rule = { rule = cbx45_mode option = CHECKED } NOT = { has_government = $party } $person = { has_ideology = $ideology NOT = { OR = { $others } } } $person = { is_character = $person owner = { tag = $country } } NOT = { any_character = { has_ideology_group = $party NOT = { is_character = $person } } } }
     party_leader = {
      limit = { has_ideology = $ideology }
      if = { limit = { is_character = $person }
       PREV = { set_country_leader_description = { ideology = $party desc = "$key" } }
      }
     }
    }
""")
PARTIES = ("democratic", "fascism", "neutrality", "communism")


def role(kind, country, person, key, *politics):
    fields = dict(country=country, person=person, key=key)
    if kind in ("@army", "@navy") and not politics:
        return OFFICER.substitute(fields, branch=kind[1:])
    party, ideology = politics
    require(kind in ("@ruling", "@both") and party in PARTIES, f"未知岗位 {kind} {party}")
    fields.update(party=party, ideology=ideology)
    text = RULING.substitute(fields)
    if kind == "@both":
        others = " ".join("has_ideology_group = " + p for p in PARTIES if p != party)
        text += OPPOSITION.substitute(fields, others=others)
    return text


def render(light=False):
    """Only adjacent table rows may share a guard. Any literal line ends a run."""
    out = []
    previous = None
    date = None
    for line in TABLE.read_text("utf-8").splitlines(keepends=True):
        if line.startswith(("@army ", "@navy ", "@ruling ", "@both ")):
            kind, country, person, *args = line.split()
            if light and previous == (country, person):
                out.pop()  # End of the preceding generated has_character block.
            else:
                out.append("if = { limit = { has_character = " + person + " }\n")
            out.extend((role(kind, country, person, *args), "}\n"))
            previous = country, person
            continue
        previous = None
        if line.startswith("@date "):
            date = line.removeprefix("@date ")
            out.append(date)
        elif line == "@repeat_date\n" or line == "@end_repeat\n":
            require(date is not None, "重复日期缺少外层保护")
            if not light:
                out.append(date if line == "@repeat_date\n" else "}\n")
        else:
            require(not line.startswith("@"), f"未知模板行 {line}")
            out.append(line)
    return "".join(out).encode()


def proposals():
    files = load_unified_files(version="v2.1")
    require(render() == files[MAIN], "岗位表无法逐字节还原 v2.1 主脚本")
    light = render(light=True)
    require(sha256_bytes(light) == LIGHT_SHA, "轻量脚本偏离独立复核范围")
    return files, files | {MAIN: light}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="只生成 build/offline-v21 下两份新载荷")
    args = parser.parse_args()
    replay, light = proposals()
    print(f"v2.1 exact={len(replay[MAIN])} light={len(light[MAIN])} sha256={LIGHT_SHA}")
    if args.apply:
        dest = ROOT / "build/offline-v21"
        check_path(ROOT, dest)
        dest.mkdir(parents=True, exist_ok=False)
        for name, files in (("replay", replay), ("light", light)):
            for rel, data in files.items():
                path = dest / name / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(data)
            print(name, len(files), dest / name)


if __name__ == "__main__":
    main()
