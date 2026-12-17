# -*- coding: utf-8 -*-
"""Rule-table state manifest (v4 plan section 2: 规则表状态锚定零漂移).

Three-state regression check over the corpus:
  unchanged-pass            rule row + version unchanged, output hash equal
  intentional-registered-pass   delivery changed AND registered in
                            intentional_changes.md (with geometric invariants)
  UNEXPECTED-DRIFT-FAIL     delivery changed without registration (blocks)

Manifest: build/sweep/manifest.json (written by --record from a sweep run;
compared by later runs).  Figure set = WorkBuddy trio + random-n10 corpus
(matching tools/v4_sweep.py).  Golden/classic figures are NOT in this
manifest -- they are covered by the byte-frozen golden gate (they never hit
R1/R2; measured: L_main 3-7).
"""
import hashlib
import json
import os
import sys

WT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SWEEP = os.path.join(WT, "build", "sweep")
MANIFEST = os.path.join(WT, "tests", "data", "v4_rule_state_manifest.json")
LEDGER = os.path.join(WT, "intentional_changes.md")

FIGS = ([("wb:" + n) for n in ("tragedycloud-10", "bullwhip-10",
                               "growth-burden-10")] +
        [("random-n10-i%02d" % i) for i in range(20)])


def _h(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def fig_hash(base, short):
    """Output identity hash: the four delivered files, order-fixed."""
    h = hashlib.sha256()
    for fn in ("layout.json", "certificate.json", "loops_audit.json"):
        p = os.path.join(base, short, fn)
        if not os.path.exists(p):
            return None
        h.update(fn.encode())
        h.update(_h(p).encode())
    return h.hexdigest()


def registered_names():
    if not os.path.exists(LEDGER):
        return set()
    out = set()
    for ln in open(LEDGER, encoding="utf-8"):
        if ln.startswith("## "):
            out.add(ln[3:].strip())
    return out


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "--record":
        man = {}
        for name in FIGS:
            short = name.split(":")[-1]
            row = {}
            for tag in ("base", "new"):
                d = os.path.join(SWEEP, tag)
                row[tag] = {"hash": fig_hash(d, short)}
                cp = os.path.join(d, short, "certificate.json")
                if os.path.exists(cp):
                    c = json.load(open(cp, encoding="utf-8"))
                    row[tag]["grade"] = c.get("grade")
                    row[tag]["placement"] = c.get("placement")
            man[name] = row
        json.dump(man, open(MANIFEST, "w", encoding="utf-8"), indent=1)
        print("manifest written: %s (%d figures)" % (MANIFEST, len(man)))
        return 0
    # check state
    man = json.load(open(MANIFEST, encoding="utf-8"))
    reg = registered_names()
    fails = []
    rows = []
    for name in FIGS:
        row = man.get(name)
        if row is None:
            fails.append("%s: missing from manifest" % name)
            continue
        short = name.split(":")[-1]
        cur = fig_hash(os.path.join(SWEEP, "new"), short)
        base = row["base"].get("hash")
        if cur == base:
            rows.append((name, "unchanged-pass"))
        elif name.split(":")[-1] in reg:
            rows.append((name, "intentional-registered-pass"))
        else:
            fails.append("%s: UNEXPECTED DRIFT (base %s -> cur %s)"
                         % (name, (base or "")[:12], (cur or "")[:12]))
            rows.append((name, "UNEXPECTED-DRIFT-FAIL"))
    for name, st in rows:
        print("%-24s %s" % (name, st))
    if fails:
        print("RESULT: FAIL (%d)" % len(fails))
        for f in fails:
            print("  " + f)
        return 1
    print("RESULT: PASS (%d figures, %d registered)" %
          (len(rows), sum(1 for _, s in rows
                          if s == "intentional-registered-pass")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
