#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Manual layout closed-loop regression (ref-scrubbed):

A. identical manual layout: auto coordinates fed back verbatim via
   --from-layout -> geometry fail=0, layout.json viewBox/nodes match auto
   key-for-key (same-pipeline invariant);
B. perturbed manual layout: engine=manual + from_layout metadata +
   coordinates snapped to 2px + exit-code semantics (rc==1 iff geometry
   fail>0) + tools/compare_auto.py dual-certificate comparison;
C. browser export subset formats (both {x,y} and [x,y]) and id-set
   mismatch -> exit 2;
D. tools/layoutdiff.py (hypothetical manual layout of debt-spiral): three
   layers present + numbers reproducible (|d| and loop cohesion
   cross-checked by in-test independent recompute);
E. determinism: two --from-layout runs byte-identical; the default demo
   page is STATIC (no interactive layer) and the --interactive opt-in
   demo carries the drag layer.

Stdlib only.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "examples", "classic-cld-growth-and-burden.cld")
DEBT = os.path.join(ROOT, "benchmarks", "corpus", "classic", "debt-spiral.cld")

failures = []


def ok(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + str(detail)[:180] if detail else ""))
    if not cond:
        failures.append(name)


def run(args):
    return subprocess.run([sys.executable, "-m", "stdraw"] + args,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)


def run_tool(script, args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "tools", script)]
                          + args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=ROOT)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    tmp = tempfile.mkdtemp(prefix="stdraw-manual-")
    try:
        # -- auto baseline --
        out_auto = os.path.join(tmp, "auto")
        r = run(["layout", EX, "--outdir", out_auto])
        ok("A0 auto baseline rc=0", r.returncode == 0, r.stderr[-200:])
        lay_a = load(os.path.join(out_auto, "layout.json"))

        # A. identical manual layout
        ident = {"tool": "stdraw", "kind": "manual-layout", "graph": "x",
                 "viewBox": lay_a["viewBox"],
                 "nodes": {v: {"x": p["x"], "y": p["y"]}
                           for v, p in lay_a["nodes"].items()}}
        ip = os.path.join(tmp, "ident.json")
        with open(ip, "w", encoding="utf-8") as f:
            json.dump(ident, f, ensure_ascii=False)
        out_i1 = os.path.join(tmp, "ident1")
        out_i2 = os.path.join(tmp, "ident2")
        r1 = run(["layout", EX, "--outdir", out_i1, "--from-layout", ip])
        run(["layout", EX, "--outdir", out_i2, "--from-layout", ip])
        geo_i = load(os.path.join(out_i1, "geometry_report.json"))
        lay_i = load(os.path.join(out_i1, "layout.json"))
        ok("A1 identical manual rc=0 & geometry fail=0",
           r1.returncode == 0 and geo_i["fail"] == 0,
           f"rc={r1.returncode} fail={geo_i['fail']}")
        ok("A2 identical manual reproduces auto nodes/viewBox",
           lay_i["nodes"] == lay_a["nodes"] and lay_i["viewBox"] == lay_a["viewBox"])
        ok("A3 meta manual + from_layout",
           lay_i["meta"]["position_engine"] == "manual" and
           lay_i["meta"]["from_layout"]["source"] == "ident.json")
        # E. determinism (byte-identical across two runs)
        det = all(open(os.path.join(out_i1, fn), "rb").read() ==
                  open(os.path.join(out_i2, fn), "rb").read()
                  for fn in ("layout.json", "certificate.json", "demo-2d.html"))
        ok("E1 from-layout deterministic (byte-identical x2)", det)
        html = open(os.path.join(out_i1, "demo-2d.html"), encoding="utf-8").read()
        ok("E2 default demo page is STATIC (no drag layer)",
           all(s in html for s in ('id="stdraw-svg"', "data-node="))
           and not any(s in html for s in ("stdraw-toolbar", "stdraw-export",
                                           "__stdrawExportLayout")))
        out_i3 = os.path.join(tmp, "ident3")
        run(["layout", EX, "--outdir", out_i3, "--from-layout", ip,
             "--interactive"])
        html3 = open(os.path.join(out_i3, "demo-2d.html"), encoding="utf-8").read()
        ok("E3 --interactive demo carries the drag layer (opt-in)",
           all(s in html3 for s in ('id="stdraw-svg"', "data-node=",
                                    "stdraw-export", "__stdrawExportLayout")))

        # B. perturbed manual layout (browser-drag shape: nudge one node +30x)
        first = list(lay_a["nodes"])[0]
        pert = json.loads(json.dumps(ident))
        pert["nodes"][first]["x"] += 30
        pp = os.path.join(tmp, "pert.json")
        with open(pp, "w", encoding="utf-8") as f:
            json.dump(pert, f, ensure_ascii=False)
        out_p = os.path.join(tmp, "pert")
        r2 = run(["layout", EX, "--outdir", out_p,
                  "--from-layout", pp])
        lay_p = load(os.path.join(out_p, "layout.json"))
        geo_p = load(os.path.join(out_p, "geometry_report.json"))
        ok("B1 perturbed manual honest exit semantics",
           r2.returncode in (0, 1) and (r2.returncode == 1) == (geo_p["fail"] > 0),
           f"rc={r2.returncode} fail={geo_p['fail']}")
        ok("B2 perturbed coordinate applied (snapped 2px)",
           lay_p["nodes"][first]["x"] == lay_a["nodes"][first]["x"] + 30)
        # B3: tools/compare_auto.py dual-certificate comparison (moved out of
        # the CLI by the T16 subtraction card; retry 3x1s for Windows/AV lag)
        import time
        r_cmp = run_tool("compare_auto.py",
                         [EX, "--from-layout", pp, "--outdir", out_p])
        cmp_path = os.path.join(out_p, "compare-auto.json")
        cmp_dir2 = os.path.join(tmp, "pert-compare-auto")
        for _ in range(3):
            if os.path.exists(cmp_path) and \
               os.path.exists(os.path.join(cmp_dir2, "certificate.json")):
                break
            time.sleep(1.0)
        ok("B3 compare-auto artifacts (tools/compare_auto.py)",
           r_cmp.returncode == 0 and
           os.path.exists(cmp_path) and
           os.path.exists(os.path.join(cmp_dir2, "certificate.json")),
           "stdout_tail=" + " | ".join((r_cmp.stdout or r2.stdout).strip().splitlines()[-6:]))
        cmpj = load(cmp_path)
        ok("B4 compare table has both columns",
           set(cmpj["metrics"]["crossings"].keys()) ==
           {"manual", "auto", "delta_manual_minus_auto"})

        # C. subset format: [x,y] arrays also accepted; id mismatch -> exit 2
        arr = {"viewBox": lay_a["viewBox"],
               "nodes": {v: [p["x"], p["y"]] for v, p in lay_a["nodes"].items()}}
        ap_ = os.path.join(tmp, "arr.json")
        with open(ap_, "w", encoding="utf-8") as f:
            json.dump(arr, f, ensure_ascii=False)
        out_c = os.path.join(tmp, "arr")
        rc_ = run(["layout", EX, "--outdir", out_c, "--from-layout", ap_])
        ok("C1 [x,y] array subset accepted", rc_.returncode == 0, rc_.stderr[-150:])
        bad = {"viewBox": [0, 0, 100, 100], "nodes": {"nope": {"x": 1, "y": 2}}}
        bp = os.path.join(tmp, "bad.json")
        with open(bp, "w", encoding="utf-8") as f:
            json.dump(bad, f)
        rc2 = run(["layout", EX, "--outdir", os.path.join(tmp, "bad"),
                   "--from-layout", bp])
        ok("C2 id-set mismatch → exit 2 with honest error",
           rc2.returncode == 2 and "does not match" in (rc2.stderr + rc2.stdout),
           rc2.stderr[-150:])

        # D. layout-diff: hypothetical manual layout of debt-spiral (pull debt 20px toward the R1 loop center)
        out_da = os.path.join(tmp, "debt-auto")
        run(["layout", DEBT, "--outdir", out_da])
        lay_d = load(os.path.join(out_da, "layout.json"))
        # hypothetical manual: pull debt toward the R1 loop center (debt/interest/deficit)
        peers = ["interest", "deficit"]
        cx = (lay_d["nodes"]["debt"]["x"] +
              sum(lay_d["nodes"][q]["x"] for q in peers)) / 3
        cy = (lay_d["nodes"]["debt"]["y"] +
              sum(lay_d["nodes"][q]["y"] for q in peers)) / 3
        manual_d = json.loads(json.dumps(
            {"viewBox": lay_d["viewBox"],
             "nodes": {v: {"x": p["x"], "y": p["y"]}
                       for v, p in lay_d["nodes"].items()}}))
        dx, dy = cx - lay_d["nodes"]["debt"]["x"], cy - lay_d["nodes"]["debt"]["y"]
        nrm = math.hypot(dx, dy) or 1.0
        manual_d["nodes"]["debt"]["x"] = int(round(lay_d["nodes"]["debt"]["x"] + dx / nrm * 20))
        manual_d["nodes"]["debt"]["y"] = int(round(lay_d["nodes"]["debt"]["y"] + dy / nrm * 20))
        md = os.path.join(tmp, "debt-manual-layout.json")
        with open(md, "w", encoding="utf-8") as f:
            json.dump(manual_d, f, ensure_ascii=False)
        out_dm = os.path.join(tmp, "debt-manual")
        run(["layout", DEBT, "--outdir", out_dm, "--from-layout", md])
        dpath = os.path.join(tmp, "debt-diff.json")
        r3 = run_tool("layoutdiff.py",
                      [os.path.join(out_da, "layout.json"),
                       os.path.join(out_dm, "layout.json"),
                       "--cld", DEBT, "--out", dpath])
        ok("D0 tools/layoutdiff.py rc=0", r3.returncode == 0, r3.stderr[-200:])
        d = load(dpath)
        ok("D1 three layers present",
           d.get("node_level") and d.get("structural") and d.get("semantic"))
        # numbers reproducible: debt's displacement = coordinate diff of the two layout.json files (independently recomputed in-test)
        lay_dm = load(os.path.join(out_dm, "layout.json"))
        want_dx = (lay_dm["nodes"]["debt"]["x"] -
                   lay_d["nodes"]["debt"]["x"])
        want_dy = (lay_dm["nodes"]["debt"]["y"] -
                   lay_d["nodes"]["debt"]["y"])
        it = next(n for n in d["node_level"] if n["node"] == "debt")
        ok("D2 debt displacement reproducible",
           it["dx"] == want_dx and it["dy"] == want_dy and
           abs(it["|d|"] - math.hypot(want_dx, want_dy)) < 0.1,
           f"dx={it['dx']} dy={it['dy']} tags={it['tags']}")
        ok("D3 debt tagged toward-loop-center",
           any("toward loop center" in t for t in it["tags"]), it["tags"])
        # structural level: seven metrics in two columns + delta, all numeric
        ok("D4 structural 7 metrics numeric",
           len(d["structural"]) == 7 and all(
               isinstance(v["auto"], (int, float)) and
               isinstance(v["manual"], (int, float))
               for v in d["structural"].values()), list(d["structural"]))
        # semantic level: debt is on loops R1/R2; R1 cohesion cross-checked by in-test independent recompute
        sem_debt = next(n for n in d["semantic"]["nodes"] if n["node"] == "debt")
        ok("D5 debt role on-ring with loops",
           sem_debt["role"] == "on-ring" and set(sem_debt["loops"]) == {"R1", "R2"})

        def cohesion(lay, members):
            ps = [(lay["nodes"][v]["x"], lay["nodes"][v]["y"]) for v in members]
            ds = [math.dist(a, b) for i, a in enumerate(ps) for b in ps[i + 1:]]
            dia = max(ds)
            return (sum(ds) / len(ds)) / dia if dia else None

        ok("D6 R1/R2 cohesion reproducible",
           abs(d["semantic"]["loops"]["R1"]["cohesion_manual"] -
               cohesion(lay_dm, ["debt", "interest", "deficit"])) < 0.002 and
           abs(d["semantic"]["loops"]["R2"]["cohesion_manual"] -
               cohesion(lay_dm, ["debt", "credit", "rate", "interest", "deficit"])) < 0.002,
           d["semantic"]["loops"])

        # -- G. ref-scrubbed: full waypoints chain (bend handle -> export -> --from-layout recompute) --
        # fixture: a third node pressed onto a straight edge midpoint -> from-layout yields a vg polyline (jacky's scenario)
        # ref-scrubbed: fixture search adds a "clean recompute" condition -- the pressed midpoint forms a dirty manual
        # layout against some auto layout coordinates (honest scoring rc=1, a B1 scenario, not a defect of this chain);
        # take the first combination that "yields vg and waypoint recompute geo fail=0" (deterministic order unchanged).
        vg_edge = None
        wp_ready = None            # (man_try_json_path, wps, lay_try)
        for e in lay_a["edges"]:
            if e["route"]["kind"] not in ("line", "arc"):
                continue
            fa, fb = e["a"], e["b"]
            for fc in lay_a["nodes"]:
                if fc in (fa, fb):
                    continue
                man_try = json.loads(json.dumps(ident))
                mxx = (lay_a["nodes"][fa]["x"] + lay_a["nodes"][fb]["x"]) / 2
                myy = (lay_a["nodes"][fa]["y"] + lay_a["nodes"][fb]["y"]) / 2
                man_try["nodes"][fc] = {"x": int(mxx) - int(mxx) % 2,
                                        "y": int(myy) - int(myy) % 2}
                pth = os.path.join(tmp, "wp-fixture.json")
                with open(pth, "w", encoding="utf-8") as f:
                    json.dump(man_try, f, ensure_ascii=False)
                out_try = os.path.join(tmp, "wp-fixture")
                run(["layout", EX, "--outdir", out_try,
                     "--from-layout", pth])
                lay_try = load(os.path.join(out_try, "layout.json"))
                geo_try = load(os.path.join(out_try, "geometry_report.json"))
                if geo_try.get("fail", 0) != 0:
                    continue       # dirty manual layout: honest scoring failed, try the next combination
                vgs = [x for x in lay_try["edges"]
                       if x["route"]["kind"] == "vg"
                       and len(x["route"].get("via") or ()) >= 3]
                # (>= 3 via points = at least one INTERIOR waypoint; a bare
                # 2-corner vg detour yields an empty waypoint list and the
                # whole chain degenerates -- measured on the presentation-
                # gates geometry, where the first vg edge has exactly the
                # two endpoints' corners)
                if vgs:
                    vg_edge = vgs[0]
                    wp_ready = (pth, lay_try)
                    break
            if vg_edge:
                break
        ok("G0 vg fixture built", vg_edge is not None,
           f"{vg_edge['a']}->{vg_edge['b']}" if vg_edge else "no vg")
        if vg_edge:
            wps = [[int(round(p[0])), int(round(p[1]))]
                   for p in vg_edge["route"]["via"][1:-1]]
            # ref-scrubbed: wps come from the fixture's delivered coordinates -- before --from-layout delivery there
            # is a dx/dy normalization shift (+16px measured on the v0.6.x fixture), so the recompute base must be
            # in the same frame, otherwise waypoints shift ~16px relative to nodes -> fake clearance-gate break (G1 15.8px).
            # Hence the base uses the fixture's post-delivery node coordinates (identity recompute, zero shift, measured).
            lay_try = load(os.path.join(out_try, "layout.json"))
            wp_base = {"viewBox": lay_try["viewBox"],
                       "nodes": {v: {"x": q["x"], "y": q["y"]}
                                 for v, q in lay_try["nodes"].items()}}
            wp_base["edges"] = [{"a": vg_edge["a"], "b": vg_edge["b"],
                                 "waypoints": wps}]
            wpth = os.path.join(tmp, "wp-manual.json")
            with open(wpth, "w", encoding="utf-8") as f:
                json.dump(wp_base, f, ensure_ascii=False)
            out_w1 = os.path.join(tmp, "wp1")
            out_w2 = os.path.join(tmp, "wp2")
            r_w1 = run(["layout", EX, "--outdir", out_w1,
                        "--from-layout", wpth])
            run(["layout", EX, "--outdir", out_w2,
                 "--from-layout", wpth])
            geo_w = load(os.path.join(out_w1, "geometry_report.json"))
            lay_w = load(os.path.join(out_w1, "layout.json"))
            e_w = next(x for x in lay_w["edges"]
                       if (x["a"], x["b"]) == (vg_edge["a"], vg_edge["b"]))
            ok("G1 waypoints honored (kind/via/geometry)",
               r_w1.returncode == 0 and geo_w["fail"] == 0 and
               e_w["route"]["kind"] == "waypoints" and
               e_w["route"]["via"] == [[float(q[0]), float(q[1])]
                                       for q in wps] and
               lay_w["meta"]["from_layout"].get("waypoint_edges") == 1,
               f"rc={r_w1.returncode} fail={geo_w['fail']} "
               f"kind={e_w['route']['kind']} via={e_w['route'].get('via')}")
            # certificate geometric recheck caliber includes waypoints: route.points = anchor + waypoints + anchor
            pts_w = e_w["route"]["points"]
            ok("G2 route.points embed waypoints (certificate caliber)",
               len(pts_w) == len(wps) + 2 and
               all(math.hypot(pts_w[k + 1][0] - wps[k][0],
                              pts_w[k + 1][1] - wps[k][1]) < 0.6
                   for k in range(len(wps))),
               f"n_pts={len(pts_w)} n_wps={len(wps)}")
            det_w = all(open(os.path.join(out_w1, fn), "rb").read() ==
                        open(os.path.join(out_w2, fn), "rb").read()
                        for fn in ("layout.json", "certificate.json",
                                   "demo-2d.html"))
            ok("G3 waypoints layout deterministic (byte-identical x2)", det_w)
            # anchor caliber (T2 plan A): first/last points are members of
            # their box's 16 standard anchor set (anchors.py) -- the same
            # membership the certificate anchors_standard hard gate enforces
            from stdraw.anchors import standard_anchors as _std16
            ea = lay_w["nodes"][vg_edge["a"]]
            eb = lay_w["nodes"][vg_edge["b"]]
            _chh = lay_w["meta"]["cardH"] / 2.0
            _pts16_a = _std16(ea["x"], ea["y"], ea["w"] / 2.0, _chh)
            _pts16_b = _std16(eb["x"], eb["y"], eb["w"] / 2.0, _chh)
            p0, pl = pts_w[0], pts_w[-1]
            ok("G4 waypoints endpoints in 16-anchor set (a+b)",
               any(abs(ax - p0[0]) <= 0.75 and abs(ay - p0[1]) <= 0.75
                   for _i, ax, ay in _pts16_a) and
               any(abs(bx - pl[0]) <= 0.75 and abs(by - pl[1]) <= 0.75
                   for _i, bx, by in _pts16_b),
               f"p0={p0} pl={pl} a={ea} b={eb}")
            # layout-diff works on waypoints layouts (third leg of the full chain)
            dpath_w = os.path.join(tmp, "wp-diff.json")
            r_dw = run_tool("layoutdiff.py",
                            [os.path.join(out_auto, "layout.json"),
                             os.path.join(out_w1, "layout.json"),
                             "--cld", EX, "--out", dpath_w])
            ok("G5 tools/layoutdiff.py accepts waypoints layout", r_dw.returncode == 0,
               r_dw.stderr[-120:])

        # H. ref-scrubbed: waypoints honest errors (unknown edge/bad format -> exit 2)
        bad1 = json.loads(json.dumps(ident))
        bad1["edges"] = [{"a": "nope", "b": "nada", "waypoints": [[1, 2]]}]
        bp1 = os.path.join(tmp, "wp-bad1.json")
        with open(bp1, "w", encoding="utf-8") as f:
            json.dump(bad1, f, ensure_ascii=False)
        rc_b1 = run(["layout", EX, "--outdir", os.path.join(tmp, "wpbad1"),
                     "--from-layout", bp1])
        ok("H1 unknown edge in waypoints → exit 2",
           rc_b1.returncode == 2 and "not in the graph" in (rc_b1.stderr + rc_b1.stdout),
           rc_b1.stderr[-120:])
        bad2 = json.loads(json.dumps(ident))
        bad2["edges"] = [{"a": lay_a["edges"][0]["a"],
                          "b": lay_a["edges"][0]["b"],
                          "waypoints": [["x", "y"]]}]
        bp2 = os.path.join(tmp, "wp-bad2.json")
        with open(bp2, "w", encoding="utf-8") as f:
            json.dump(bad2, f, ensure_ascii=False)
        rc_b2 = run(["layout", EX, "--outdir", os.path.join(tmp, "wpbad2"),
                     "--from-layout", bp2])
        ok("H2 non-numeric waypoint → exit 2",
           rc_b2.returncode == 2 and "not numeric" in (rc_b2.stderr + rc_b2.stdout),
           rc_b2.stderr[-120:])
        # no edges field = original behavior (A1 already covers the identical case; here verify the default is unaffected)
        rc_ne = run(["layout", EX, "--outdir", os.path.join(tmp, "wp-noedge"),
                     "--from-layout", ip])
        ok("H3 manual without edges key unchanged (rc=0)", rc_ne.returncode == 0,
           rc_ne.stderr[-100:])

        print()
        if failures:
            print("FAILURES:", failures)
            return 1
        print("All manual-layout regression checks passed.")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())


# pytest entry (CI full-suite collection; script behavior unchanged).
def test_manual_layout():
    assert main() == 0
