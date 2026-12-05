#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bow-param acceptance probe (acceptance 4: interactive arc drag -> export
-> CLI --from-layout replay == what the user saw).

Chain (real input events, no synthetic dispatch shortcuts):
  1. render the bow fixture (--interactive);
  2. locate the bow edge's sampled arc, press its midpoint with a real
     pointer, drag it perpendicular by a known offset, release;
  3. read back the live ctrl + metrics chip (degenerate readout must NOT
     appear for a readable bow);
  4. export via __stdrawExportLayout (the Export layout button's payload):
     the edge entry carries style=arc + ctrl + bow, bow == sag/chord of the
     live geometry;
  5. feed the export to the CLI --from-layout replay and compare the
     delivered route points/ctrl to the live preview (0.1px ctrl-export
     rounding caliber) and the certificate bow_delivered gate.

SKIP (exit 2) when playwright is unavailable; otherwise exit 0/1.
Usage: python tests/probe_bow_drag.py
"""
import json
import math
import os
import sys
import tempfile

try:
    from playwright.sync_api import sync_playwright
except Exception:
    print("SKIP  probe_bow_drag: playwright unavailable (optional layer)")
    sys.exit(2)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
PY = sys.executable

FIXTURE = """graph "bow drag probe"
var A "Alpha"
var B "Beta"
var C "Gamma"
A -> + B @bow 0.35
B -> - C
"""

results = []


def chk(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS" if ok else "FAIL"), name, (" " + str(detail) if detail else ""))


def run_cli(args):
    import subprocess
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run([PY, "-m", "stdraw"] + args, capture_output=True,
                          text=True, env=env)


def main():
    tmp = tempfile.mkdtemp(prefix="bow_drag_probe_")
    cld = os.path.join(tmp, "bow.cld")
    with open(cld, "w", encoding="utf-8") as f:
        f.write(FIXTURE)
    out = os.path.join(tmp, "out")
    r = run_cli(["layout", cld, "--outdir", out, "--interactive"])
    chk("CLI renders the bow fixture", r.returncode == 0, r.stderr[:200])
    page_path = os.path.join(out, "demo-2d.html")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1600, "height": 1500},
                                  device_scale_factor=1)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("file:///" + page_path.replace("\\", "/"))
        page.wait_for_load_state("load")

        # live ctrl of the bow edge (payload edge index 0 = A -> B)
        ctrl0 = page.evaluate(
            "window.__stdrawData ? null : JSON.parse("
            "document.getElementById('stdraw-data').textContent)"
            ".edges[0].ctrl")
        chk("payload carries the requested ctrl", ctrl0 is not None, ctrl0)

        # screen position of the arc midpoint: first sampled path of edge 0
        d_attr = page.evaluate(
            "document.querySelectorAll('[data-edge=\"0\"] path')[0]"
            ".getAttribute('d')")
        chk("arc path present", d_attr is not None and "Q" in (d_attr or ""),
            (d_attr or "")[:80])
        # midpoint of the quad: d = "M x0 y0 Q cx cy x1 y1 ..."
        nums = [float(t) for t in d_attr.replace("M", " ").replace("Q", " ")
                .replace("L", " ").split()]
        x0, y0, cx, cy, x1, y1 = nums[0], nums[1], nums[2], nums[3], nums[-2], nums[-1]
        # apex = midpoint + 0.5*(ctrl - chord midpoint)
        apex = [(x0 + x1) / 4 + cx / 2, (y0 + y1) / 4 + cy / 2]
        # SVG -> screen coords via the svg's own CTM
        scr = page.evaluate(
            """([x, y]) => {
                 const svg = document.getElementById('stdraw-svg');
                 const pt = svg.createSVGPoint();
                 pt.x = x; pt.y = y;
                 const sp = pt.matrixTransform(svg.getScreenCTM());
                 return [sp.x, sp.y];
               }""", [apex[0], apex[1]])

        # chord direction to drag perpendicular
        dxu, dyu = x1 - x0, y1 - y0
        cl = math.hypot(dxu, dyu)
        nx, ny = dyu / cl, -dxu / cl
        drag_px = 20.0

        page.mouse.move(scr[0], scr[1])
        page.mouse.down()
        page.mouse.move(scr[0] + nx * drag_px, scr[1] + ny * drag_px,
                        steps=8)
        page.mouse.up()
        page.wait_for_timeout(120)

        st = page.evaluate(
            """() => {
                 const i = 0;
                 const styles = window.__stdrawEdgeStyle(i);
                 const lay = window.__stdrawExportLayout();
                 const m = document.getElementById('stdraw-metrics').textContent;
                 return {style: styles, entry: (lay.edges || []).find(
                     e => e.a === 'A' && e.b === 'B') || null, metrics: m};
               }""")
        e = st["entry"] or {}
        chk("dragged edge is user-styled arc", st["style"] == "arc", st["style"])
        chk("export entry carries style arc + ctrl + bow",
            e.get("style") == "arc" and e.get("ctrl") and e.get("bow") is not None,
            e)
        bow = e.get("bow")
        chk("bow readable (> 6px sag)", bow is not None and
            abs(bow) * math.hypot(x1 - x0, y1 - y0) >= 6.0, bow)
        chk("no degenerate readout in the metrics chip",
            "degenerate" not in st["metrics"], st["metrics"])

        # CLI replay of the export
        mp = os.path.join(tmp, "manual.json")
        lay = page.evaluate("window.__stdrawExportLayout()")
        with open(mp, "w", encoding="utf-8") as f:
            json.dump(lay, f)
        out2 = os.path.join(tmp, "replay")
        r2 = run_cli(["layout", cld, "--outdir", out2, "--from-layout", mp,
                      "--interactive"])
        chk("CLI --from-layout replay renders", r2.returncode == 0,
            r2.stderr[:200])
        cert = json.load(open(os.path.join(out2, "certificate.json"),
                              encoding="utf-8"))
        chk("replay certificate bow_delivered passes",
            cert["gates"].get("bow_delivered") is True,
            cert["gates"].get("bow_delivered"))
        lay2 = json.load(open(os.path.join(out2, "layout.json"),
                              encoding="utf-8"))
        e2 = next(x for x in lay2["edges"] if x["a"] == "A" and x["b"] == "B")
        chk("replay ctrl matches the export (0.1px caliber)",
            e2["route"]["ctrl"] == e["ctrl"],
            (e2["route"]["ctrl"], e["ctrl"]))
        chk("replay echoes the requested bow",
            e2["route"].get("bow") == bow, e2["route"].get("bow"))
        # delivered sag matches bow * chord within 2px (acceptance 1 caliper)
        pts = e2["route"]["points"]
        chord_r = math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1])
        ux, uy = (pts[-1][0] - pts[0][0]) / chord_r, (pts[-1][1] - pts[0][1]) / chord_r
        apex_off = max(abs((p[0] - pts[0][0]) * uy - (p[1] - pts[0][1]) * ux)
                       for p in pts)
        chk("delivered sag == request within 2px",
            abs(apex_off - abs(bow) * chord_r) <= 2.0,
            (apex_off, abs(bow) * chord_r))
        chk("zero page errors", not errors, errors[:3])
        browser.close()

    print()
    bad = [r for r in results if not r[1]]
    print("== ALL PASS (%d/%d)" % (len(results) - len(bad), len(results))
          if not bad else "== HAS FAILURES (%d/%d)" % (len(results) - len(bad),
                                                       len(results)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
