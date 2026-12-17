# -*- coding: utf-8 -*-
"""v4 rule-table cross-check (default review correction #1: the rule table
must be validated against every fixture / corpus figure -- fixture family
wins, criteria are refined, never the fixture).

Runs stdraw.family_rules.match over:
  - the 8 golden classic .cld (tests/golden)   -> expect R3/R4/R5 (the
    existing structural chain keeps byte continuity -- golden gate green)
  - the 19-figure classic corpus (benchmarks/corpus/classic)
  - the 20-figure random-n10 corpus (benchmarks/corpus/random)
  - the WorkBuddy n10 trio (bullwhip / growth-burden / tragedycloud)

Output: rule row + criteria per figure; R1/R2 candidates listed separately
(those are the figures whose delivery may change -> intentional-change
registration per the v4 regression contract).
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                "..")))

from stdraw.dsl import parse as dsl_parse          # noqa: E402
from stdraw import family_rules as fr              # noqa: E402


class _Cfg:
    min_gap = 16.0
    target_w = 900.0
    top = 40.0
    pitch = 56.0
    park_y = 40.0


def match_path(p):
    graph = dsl_parse(open(p, encoding="utf-8").read())
    nodes = sorted(graph.node_ids())
    m = fr.match(graph, nodes, {v: 140 for v in nodes}, 44, _Cfg())
    return m


def main():
    roots = [
        ("golden", "tests/golden/*.cld"),
        ("classic", "benchmarks/corpus/classic/*.cld"),
        ("random-n10", "benchmarks/corpus/random/random-n10-*.cld"),
    ]
    wb = os.environ.get("WB_DIR",
                        os.path.join(os.path.expanduser("~"),
                                     "WorkBuddy/2026-12-03-19-46-25/outputs/stdraw-n10"))
    rows = []
    r12 = []
    for tag, pat in roots:
        for p in sorted(glob.glob(pat)):
            m = match_path(p)
            name = "%s/%s" % (tag, os.path.basename(p))
            rows.append((name, m))
            if m["rule"] in ("R1", "R2"):
                r12.append(name)
    for nm in ("bullwhip-10", "growth-burden-10", "tragedycloud-10"):
        p = os.path.join(wb, nm + ".cld")
        if os.path.exists(p):
            m = match_path(p)
            rows.append(("workbuddy/" + nm, m))
            if m["rule"] in ("R1", "R2"):
                r12.append("workbuddy/" + nm)
    for name, m in rows:
        c = m["criteria"]
        print("%-55s %-3s %-10s L=%-2d k=%-2d Br=%.2f Ax=%s Sym=%s"
              % (name, m["rule"], m["family"], c["L_main"], c["k_core"],
                 c["Br"], c.get("Ax"), c.get("Sym")))
    print("\ntotal figures: %d" % len(rows))
    print("R1/R2 candidates (%d): %s" % (len(r12), ", ".join(r12)))
    json.dump({name: {"rule": m["rule"], "family": m["family"],
                      "criteria": m["criteria"], "why": m["why"]}
               for name, m in rows},
              open(os.path.join(os.path.dirname(__file__),
                                "rule_rows_snapshot.json"), "w",
                   encoding="utf-8"), indent=1, ensure_ascii=False)
    print("snapshot: tools/rule_rows_snapshot.json")


if __name__ == "__main__":
    main()
