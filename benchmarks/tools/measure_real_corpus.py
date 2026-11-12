# W2 baseline measurement: first-render grades on the real-structure corpus.
#
# Protocol (stdraw20 W2): one deterministic render per graph, default recipe,
# no tuning.  Denominator = all graphs in the tier; numerator = grade in
# {best, certified_b} ("certified_b or better", v2.4 s5.2 caliber).  Density
# tiers by E/N: sparse <= 1.25 < typical < 1.60 <= dense (the 1.6 boundary
# is the engine's own ANCHOR_SNAP_DENSE_E_OVER_N caliber).
#
# usage: python measure_w2.py <corpus_dir> <out_root>
import json
import os
import subprocess
import sys
import time

PY = sys.executable
REPO = os.path.abspath(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools -> benchmarks -> repo root
TIER = {"sparse": [], "typical": [], "dense": []}


def run(cld, outdir):
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time()
    p = subprocess.run([PY, "-m", "stdraw", "layout", cld, "--outdir", outdir,
                        "--skip-3d"], capture_output=True, cwd=REPO, timeout=900)
    dt = time.time() - t0
    cert = json.load(open(os.path.join(outdir, "certificate.json"), encoding="utf-8"))
    lay = json.load(open(os.path.join(outdir, "layout.json"), encoding="utf-8"))
    audit = json.load(open(os.path.join(outdir, "loops_audit.json"), encoding="utf-8"))
    m, g = cert["metrics"], cert["gates"]
    core = all(g.get(k) for k in ("box_press_zero", "edge_box_clear_ge_16",
                                  "anchors_smooth", "min_gap_ge_16", "cv_le_035",
                                  "pitch_uniform", "anchors_standard")) \
        if cert["placement"] == "layered" else None
    er = cert.get("edge_rules")
    return {
        "n": cert["n"], "m": cert["m"], "en": round(cert["m"] / cert["n"], 3),
        "grade": cert["grade"], "placement": cert["placement"],
        "engine": lay["meta"].get("position_engine"),
        "er": None if er is None else ("exempt" if er.get("exempt") else "adopted"),
        "visual": m["visual_crossings"], "fan": m["fan_visual_crossings"],
        "cross": m["crossings"], "core": core, "rc": p.returncode,
        "loops_problems": audit["summary"]["problems"], "elapsed": round(dt, 1),
    }


def main(corpus, out_root):
    rows = []
    for fn in sorted(os.listdir(corpus)):
        if not fn.endswith(".cld"):
            continue
        name = fn[:-4]
        r = run(os.path.join(corpus, fn), os.path.join(out_root, name))
        with open(os.path.join(corpus, fn), encoding="utf-8") as f:
            head = f.read(400)
        tier = next((t for t in ("sparse", "typical", "dense")
                     if ("tier=%s" % t) in head), "?")
        r["name"], r["tier"] = name, tier
        TIER[tier].append(r)
        rows.append(r)
        print("%-28s %-8s n=%2d m=%2d %-10s %-8s %-18s %-8s vis=%2d fan=%2d core=%s rc=%s %ss"
              % (name, tier, r["n"], r["m"], r["grade"], r["er"], r["placement"],
                 r["engine"], r["visual"], r["fan"], r["core"], r["rc"], r["elapsed"]))
    print()
    summary = {}
    for t, sel in TIER.items():
        if not sel:
            continue
        num = sum(1 for r in sel if r["grade"] in ("best", "certified_b"))
        hist = {}
        for r in sel:
            hist[r["grade"]] = hist.get(r["grade"], 0) + 1
        summary[t] = {
            "graphs": len(sel),
            "certified_b_or_best": num,
            "rate": round(num / len(sel), 3),
            "grade_hist": hist,
            "core_pass": sum(1 for r in sel if r["core"]),
            "visual_le2_fan0": sum(1 for r in sel
                                   if r["visual"] <= 2 and r["fan"] == 0),
            "median_elapsed_s": sorted(r["elapsed"] for r in sel)[len(sel) // 2],
        }
        print("%-8s %2d graphs | B-or-best %2d (%.0f%%) | core-pass %d | vis<=2&fan0 %d | %s"
              % (t, len(sel), num, 100 * num / len(sel), summary[t]["core_pass"],
                 summary[t]["visual_le2_fan0"], hist))
    with open(os.path.join(out_root, "w2_baseline.json"), "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "summary": summary}, f, ensure_ascii=False, indent=1)
    print("\nwritten: %s" % os.path.join(out_root, "w2_baseline.json"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
