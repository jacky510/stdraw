# -*- coding: utf-8 -*-
"""v4 corpus sweep: baseline (7a4c692) vs current tree, per-figure
certificate comparison for the rule-table state anchoring.

Figures: WorkBuddy trio + 20 random-n10 (corpus).  Renders both trees into
build/sweep/{base,new}/<name>/ and extracts placement / grade / crossings /
geometry fail / family_rule.  Writes build/sweep/summary.json +
build/sweep/SUMMARY.txt.  B2-pinned figures first (fail-fast signal).
"""
import json
import os
import subprocess
import sys

PY = sys.executable
# sweep tree overrides (dev tool; the committed defaults are repo-relative)
WT = os.environ.get("STDRAW_SWEEP_WT",
                    os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                 "..")))
BASE_TREE = os.environ.get("STDRAW_SWEEP_BASE", WT + r"/v4base")
WB = os.path.expanduser(os.path.join("~", "WorkBuddy",
                                     "2026-12-03-19-46-25",
                                     "outputs", "stdraw-n10"))
CORPUS = WT + "/benchmarks/corpus/random"

FIGS = [("wb:" + n, WB + "/" + n + ".cld")
        for n in ("tragedycloud-10", "bullwhip-10", "growth-burden-10")]
FIGS += [("random-n10-i%02d" % i, CORPUS + "/random-n10-i%02d.cld" % i)
         for i in range(20)]
# B2-pinned first
PIN = {"random-n10-i00", "random-n10-i01", "random-n10-i04", "random-n10-i05"}
FIGS.sort(key=lambda t: (not (t[0].split(":")[-1] in PIN
                              or t[0].startswith("wb:"))))


def render(tree, src, outdir):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["PYTHONUNBUFFERED"] = "1"
    try:
        r = subprocess.run([PY, "-m", "stdraw", "layout", src,
                            "--outdir", outdir],
                           cwd=tree, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1500,
                           env=env)
        return r.returncode
    except subprocess.TimeoutExpired:
        return 124


def extract(outdir):
    d = {"outdir": outdir, "exists": False}
    cp = os.path.join(outdir, "certificate.json")
    gp = os.path.join(outdir, "geometry_report.json")
    if os.path.exists(cp):
        d["exists"] = True
        c = json.load(open(cp, encoding="utf-8"))
        d["grade"] = c.get("grade")
        d["placement"] = c.get("placement")
        d["crossings"] = c.get("metrics", {}).get("crossings")
        d["vc"] = c.get("metrics", {}).get("visual_crossings")
        d["gates_fail"] = [k for k, v in (c.get("gates") or {}).items()
                           if v is False]
    else:
        d["error"] = "no certificate"
    if os.path.exists(gp):
        d["geo_fail"] = json.load(open(gp, encoding="utf-8")).get("fail")
    return d


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    summary = {}
    for name, src in FIGS:
        short = name.split(":")[-1]
        if only and only not in short and not name.startswith(only):
            continue
        row = {}
        for tag, tree in (("base", BASE_TREE), ("new", WT)):
            out = os.path.join(WT, "build", "sweep", tag, short)
            rc = render(tree, src, out)
            row[tag] = extract(out)
            row[tag]["rc"] = rc
        summary[name] = row
        b, n = row["base"], row["new"]
        changed = (b.get("grade") != n.get("grade")
                   or b.get("placement") != n.get("placement")
                   or b.get("crossings") != n.get("crossings"))
        print("%-22s base:%s/%s/x%s geo%s | new:%s/%s/x%s geo%s %s"
              % (short, b.get("grade"), b.get("placement"),
                 b.get("crossings"), b.get("geo_fail"),
                 n.get("grade"), n.get("placement"), n.get("crossings"),
                 n.get("geo_fail"), "<-- CHANGED" if changed else ""))
        sys.stdout.flush()
        json.dump(summary, open(os.path.join(WT, "build", "sweep",
                                             "summary.json"), "w",
                                encoding="utf-8"), indent=1)
    with open(os.path.join(WT, "build", "sweep", "SUMMARY.txt"), "w",
              encoding="utf-8") as f:
        for name, row in summary.items():
            f.write("%s: %s\n" % (name, json.dumps(row)))
    print("RESULT: SWEEP DONE %d figures" % len(summary))


if __name__ == "__main__":
    main()
