# -*- coding: utf-8 -*-
"""Grade-by-grade comparison of two A-tier sweep legs (base vs card).

Reads both legs' sweep_index.json + per-figure certificate.json, emits a
per-figure table (grade base -> card, gate-fail count delta) and a verdict:
0 grade regressions = PASS.  Grade rank: best > crossed-certified >
certified > uncertainted (uncertified lowest).
"""
import json
import os
import sys

RANK = {"best": 3, "crossed-certified": 2, "certified": 1, "uncertified": 0}

BASE = sys.argv[1]
CARD = sys.argv[2]

bi = json.load(open(os.path.join(BASE, "sweep_index.json"), encoding="utf-8"))
ci = json.load(open(os.path.join(CARD, "sweep_index.json"), encoding="utf-8"))

def _recs(idx):
    out = {}
    for key, rec in idx.items():
        if key == "_meta" or not isinstance(rec, dict):
            continue
        out[key] = rec
    return out

br, cr = _recs(bi), _recs(ci)
keys = sorted(set(br) | set(cr))
print("figures: base=%d card=%d" % (len(br), len(cr)))

regress = []
upgrades = []
rows = []
for k in keys:
    def _cert(rec, leg):
        p = os.path.join(leg, k, "certificate.json")
        if os.path.exists(p):
            return json.load(open(p, encoding="utf-8"))
        return None
    bc, cc = _cert(None, BASE), _cert(None, CARD)
    gb = (bc or {}).get("grade", "?")
    gc = (cc or {}).get("grade", "?")
    fb = len((bc or {}).get("blocking_gates") or [])
    fc = len((cc or {}).get("blocking_gates") or [])
    rows.append((k, "%s->%s" % (gb, gc), fb, fc))
    if RANK.get(gc, -1) < RANK.get(gb, -1):
        regress.append((k, gb, gc, fb, fc))
    elif RANK.get(gc, -1) > RANK.get(gb, -1):
        upgrades.append((k, gb, gc))
    elif fb > fc:
        regress.append((k, gb, gc, fb, fc))

w = max(len(r[0]) for r in rows) if rows else 8
for k, ch, fb, fc in rows:
    print("%-*s  %-24s block_fail %s->%s" % (w, k, ch, fb, fc))
print("\ngrade upgrades: %d %s" % (len(upgrades), upgrades))
print("grade/blocking regressions: %d %s" % (len(regress), regress))
print("VERDICT:", "PASS" if not regress else "FAIL")
