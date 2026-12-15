# -*- coding: utf-8 -*-
"""Manual-layout replay fidelity gauge (formalized; see registry entry #27).

Replaces the scratch-era gauge that read `anchor_ids` with a/b side keys
(actual side keys are src/dst) and compared absolute node coordinates, which
misread a whole-figure translation as drift. Contract:

- anchor side keys are exactly {src, dst}; any other key name is an explicit
  error (rc=2) -- never a silent zero;
- node fidelity is translation-invariant: subtract the per-figure median
  offset, then take the max residual; the offset itself is reported too;
- style fidelity treats straight and line as synonyms;
- schema drift guard: if the manual file declares anchors but the replayed
  layout carries no `anchor_ids` anywhere, that is an explicit error.

Usage (repeat --case as needed):

    python tests/replay_fidelity.py --case NAME=manual.json=replay_dir

rc=0 iff every declared anchor is delivered, every declared style is kept,
and the de-translated node residual is <= --tol (default 2.0 px;
the engine may snap individual nodes by ~1 px while preserving the layout).
"""
import argparse
import json
import math
import os
import statistics
import sys

SIDE_KEYS = {"src", "dst"}


def hard_fail(msg):
    # Wrong key names / schema drift must fail loudly, never silently count 0.
    print("GAUGE ERROR: " + msg)
    sys.exit(2)


def gauge_case(name, manual_path, replay_dir, tol):
    with open(manual_path, encoding="utf-8") as f:
        mine = json.load(f)
    with open(os.path.join(replay_dir, "layout.json"), encoding="utf-8") as f:
        lay = json.load(f)
    with open(os.path.join(replay_dir, "certificate.json"), encoding="utf-8") as f:
        cer = json.load(f)

    for e in mine["edges"]:
        for k in ("a", "b"):
            if k not in e:
                hard_fail("%s: manual edge missing key %r" % (name, k))
        for side in (e.get("anchors") or {}):
            if side not in SIDE_KEYS:
                hard_fail("%s: manual anchor side key %r not in %s"
                          % (name, side, sorted(SIDE_KEYS)))
    rep = {(r["a"], r["b"]): r for r in lay["edges"]}
    if any(e.get("anchors") for e in mine["edges"]) and \
            not any(r.get("anchor_ids") for r in lay["edges"]):
        hard_fail("%s: replay layout carries no anchor_ids at all (schema drift)"
                  % name)

    # Node fidelity, translation-invariant.
    dxs, dys = [], []
    for nid, nd in mine["nodes"].items():
        rn = lay["nodes"].get(nid)
        if rn is None:
            hard_fail("%s: replay missing node %r" % (name, nid))
        dxs.append(rn["x"] - nd["x"])
        dys.append(rn["y"] - nd["y"])
    ox, oy = statistics.median(dxs), statistics.median(dys)
    resid = max(math.hypot(dx - ox, dy - oy) for dx, dy in zip(dxs, dys))

    # Anchor fidelity (src/dst side keys, exact match on the delivered id).
    a_tot = a_ok = 0
    a_bad = []
    for e in mine["edges"]:
        rp = rep.get((e["a"], e["b"]))
        if rp is None:
            hard_fail("%s: replay missing edge %s->%s" % (name, e["a"], e["b"]))
        for side, aid in (e.get("anchors") or {}).items():
            a_tot += 1
            got = (rp.get("anchor_ids") or {}).get(side)
            if got == aid:
                a_ok += 1
            else:
                a_bad.append("%s->%s:%s want %s got %s"
                             % (e["a"], e["b"], side, aid, got))

    # Style fidelity (straight == line synonyms).
    s_tot = s_ok = 0
    s_bad = []
    for e in mine["edges"]:
        st = e.get("style")
        if not st or st == "auto":
            continue
        s_tot += 1
        kind = (rep[(e["a"], e["b"])].get("route") or {}).get("kind")
        if kind == st or (st == "straight" and kind == "line"):
            s_ok += 1
        else:
            s_bad.append("%s->%s want %s got %s" % (e["a"], e["b"], st, kind))

    m = cer.get("metrics", {})
    row = {
        "name": name,
        "anchors": "%d/%d" % (a_ok, a_tot),
        "styles": "%d/%d" % (s_ok, s_tot),
        "node_offset_px": [round(ox, 2), round(oy, 2)],
        "node_residual_px": round(resid, 2),
        "grade": cer.get("grade"),
        "gates": cer.get("gates_passed"),
        "blocking": cer.get("blocking_gates"),
        "crossings": m.get("crossings"),
        "min_clear": m.get("edge_box_min_clear"),
        "line_kinds": m.get("line_kind_counts"),
    }
    ok = (a_ok == a_tot and s_ok == s_tot and resid <= tol)
    print(json.dumps(row, ensure_ascii=False))
    if a_bad:
        print("  anchors not delivered: " + "; ".join(a_bad))
    if s_bad:
        print("  styles not kept: " + "; ".join(s_bad))
    print("  => %s: %s (tol=%s)" % (name, "PASS" if ok else "FAIL", tol))
    return ok


def main():
    ap = argparse.ArgumentParser(description="manual-layout replay fidelity gauge")
    ap.add_argument("--case", action="append", required=True,
                    help="NAME=manual.json=replay_dir (repeatable)")
    ap.add_argument("--tol", type=float, default=2.0)
    args = ap.parse_args()
    ok = True
    for spec in args.case:
        parts = spec.split("=")
        if len(parts) != 3:
            hard_fail("--case expects NAME=manual.json=replay_dir, got %r" % spec)
        ok &= gauge_case(parts[0], parts[1], parts[2], args.tol)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
