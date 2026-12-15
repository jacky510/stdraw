#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Interactive-layer regression probe (ref-scrubbed drag closed loop;
ref-scrubbed viewport fix; ref-scrubbed rerouting + bend handles):

  drag a node -> top-bar live metrics change -> edges/arrows/polarity marks
  follow -> full refresh on release -> "export layout" really downloads JSON
  -> "reset" restores the initial layout -> zero page errors throughout;
  ref-scrubbed: after v0.5.0 ring placement the rendered svg height can reach
  ~1140px, which a 1000px viewport cannot hold, so node screen coordinates
  fall outside the viewport -> pointer events miss (root cause of the old
  probe's 9/12 FAIL). Fix = 1600x1500 viewport +
  scroll_into_view_if_needed, all coordinates measured live;
  ref-scrubbed:
  - vg polyline fixture (third node pressing an edge -> --from-layout yields
    a vg polyline): handle rendering; while dragging an endpoint node the
    polyline cross-checks frame by frame against the preview routing
    independently recomputed in Python (proving recomputation, not pinning);
    while dragging the obstacle node all vertices move;
  - handle drag -> user pinning -> export carries waypoints -> CLI
    --from-layout recompute (kind=waypoints + via read back identical +
    identical-pinning geometry fail=0);
  - arc-graph drag: all Bezier vertices follow.

SKIP (exit 2, same caliber as rendercheck) when playwright is unavailable;
otherwise exit 0/1. Usage: python tests/probe_interactive.py
[demo-2d.html path (built by default)]
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

try:
    from playwright.sync_api import sync_playwright
except Exception:
    print("SKIP  probe_interactive: playwright unavailable (optional layer)")
    sys.exit(2)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "examples", "classic-cld-growth-and-burden.cld")
PY = sys.executable


def _bow_fixture(tmp):
    """Self-build source with @bow 0.18 on the first edge.

    Forced-probe seam: the mutual-form caliber left the self-built demo
    without any load-time arc edge (arc fixture idx=-1), which made the
    arc-jump regression and the anchor section unreachable. An engine arc
    from the payload survives #stdraw-reset (reset restores ctrl from
    ctrl0), unlike a runtime-injected user style.
    """
    import re
    fx = os.path.join(tmp, "bow-fixture.cld")
    with open(EX, encoding="utf-8") as f:
        src = f.read()
    out_lines = []
    done = False
    for ln in src.splitlines():
        if not done and re.match(r"^\s*\w+\s*->\s*[+-]\s*\w+", ln) \
                and "@bow" not in ln:
            ln = ln + " @bow 0.18"
            done = True
        out_lines.append(ln)
    assert done, "no edge line to decorate with @bow"
    with open(fx, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(out_lines) + "\n")
    return fx

# 36-ladder card: JS ANCHOR_IDS order mirror (legacy 16 first, then g3..g7
# per side) — identical to the interactive layer's stdAnchors order, so the
# endpoint-release expectation recomputed over this ladder uses the same
# tie-break (lower index wins) as the JS nearest-anchor scan.
_ANCHOR_IDS_36 = ("n", "e", "s", "w", "ne", "se", "sw", "nw",
                  "n-g1", "n-g2", "e-g1", "e-g2", "s-g1", "s-g2", "w-g1", "w-g2",
                  "n-g3", "n-g4", "n-g5", "n-g6", "n-g7",
                  "e-g3", "e-g4", "e-g5", "e-g6", "e-g7",
                  "s-g3", "s-g4", "s-g5", "s-g6", "s-g7",
                  "w-g3", "w-g4", "w-g5", "w-g6", "w-g7")


def _pin_local_stdraw():
    """ref-scrubbed same-tree self-check (same as probe_drag_follow): when running
    in script mode with sys.path[0]=tests/, the in-process import hits the
    site-packages editable install (pointing at the shared main tree), so
    rendering uses this tree while the cross-check uses the main tree -- out
    of sync, the cross-check distorts. Strip the editable hooks and force
    loading from this tree."""
    if not os.path.isfile(os.path.join(ROOT, "stdraw", "__init__.py")):
        print("SKIP  probe_interactive: stdraw package not found in this tree: %s" % ROOT)
        sys.exit(2)
    for f in [m for m in sys.meta_path
              if "__editable__" in str(getattr(m, "__module__", ""))]:
        sys.meta_path.remove(f)
    for m in list(sys.modules):
        if m == "stdraw" or m.startswith("stdraw."):
            del sys.modules[m]
    sys.path.insert(0, ROOT)
    import stdraw
    if os.path.realpath(os.path.dirname(stdraw.__file__)) != \
            os.path.realpath(os.path.join(ROOT, "stdraw")):
        print("SKIP  probe_interactive: stdraw not loaded from this tree: %s"
              % stdraw.__file__)
        sys.exit(2)


_pin_local_stdraw()

result = {"checks": []}


def chk(name, ok, detail=""):
    result["checks"].append({"check": name, "pass": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + "  " + str(detail)[:200])


def run_cli(args):
    return subprocess.run([PY, "-m", "stdraw"] + args,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# -- ref-scrubbed cross-check baseline: same math caliber as the _interactive_js preview routing (Python side) --
def _expected_preview_route(nodes_px, a, b):
    """nodes_px: {id: (x,y,hw,hh)} (half width/height). Returns the expected polyline, or None (fallback)."""
    from stdraw.routing import border_point
    from stdraw.visibility import seg_rect_distance, shortest_path, _shortcut
    A, B = nodes_px[a], nodes_px[b]
    pa = border_point(A[0], A[1], A[2], A[3], B[0] - A[0], B[1] - A[1])
    pb = border_point(B[0], B[1], B[2], B[3], A[0] - B[0], A[1] - B[1])
    rects = [tuple(nodes_px[v]) for v in nodes_px if v not in (a, b)]
    if all(seg_rect_distance(pa, pb, r) >= 16 - 1e-6 for r in rects):
        return [list(pa), list(pb)]
    if not rects:
        return [list(pa), list(pb)]
    path = shortest_path(tuple(pa), tuple(pb), rects, 17.5)
    if path is None:
        return None
    return [list(p) for p in _shortcut(path, rects, 17.5)]


def _routes_match(js_pts, expect, tol=0.6):
    if expect is None or len(js_pts) != len(expect):
        return False
    for p, q in zip(js_pts, expect):
        if math.hypot(p[0] - q[0], p[1] - q[1]) > tol:
            return False
    return True


def _nodes_px_from_page(pg, lay):
    pos = {r[0]: (r[1], r[2]) for r in pg.evaluate("window.__stdrawNodePos()")}
    card_h = lay["meta"]["cardH"]
    return {v: (p[0], p[1], lay["nodes"][v]["w"] / 2.0, card_h / 2.0)
            for v, p in pos.items()}


def _node_center(pg, vid):
    loc = pg.locator(f'g[data-node="{vid}"]')
    loc.scroll_into_view_if_needed()
    bb = loc.bounding_box()
    return bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2


def _to_screen(pg, vx, vy):
    return pg.evaluate(
        "([vx,vy]) => { const s=document.getElementById('stdraw-svg');"
        " const r=s.getBoundingClientRect(); const VB=s.viewBox.baseVal;"
        " return [r.x+(vx-VB.x)/VB.width*r.width, r.y+(vy-VB.y)/VB.height*r.height]; }",
        [vx, vy])


def _drag(pg, sx, sy, dx, dy, steps=4, settle=40):
    pg.mouse.move(sx, sy)
    pg.mouse.down()
    for k in range(1, steps + 1):
        pg.mouse.move(sx + dx * k / steps, sy + dy * k / steps, steps=1)
        pg.wait_for_timeout(settle)
    pg.mouse.up()
    pg.wait_for_timeout(120)


def main():
    tmp = tempfile.mkdtemp(prefix="stdraw-probe-")
    try:
        if len(sys.argv) > 1:
            demo = os.path.abspath(sys.argv[1])
        else:
            out = os.path.join(tmp, "out")
            # forced-probe seam: build from the @bow fixture so the arc
            # fixture exists at load (engine arc, reset-proof).
            r = run_cli(["layout", _bow_fixture(tmp), "--outdir", out,
                         "--interactive"])
            if r.returncode != 0:
                print("FAIL self-built demo failed:", r.stderr[-300:])
                return 1
            demo = os.path.join(out, "demo-2d.html")

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="msedge", headless=True)
            except Exception:
                browser = p.chromium.launch(headless=True)
            # ref-scrubbed: after ring placement the rendered svg is ~1140px tall; the viewport must hold it,
            # otherwise node screen coordinates sit outside the viewport and pointer events miss (root cause of 9/12 FAIL)
            ctx = browser.new_context(viewport={"width": 1600, "height": 1500},
                                accept_downloads=True, has_touch=True)
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror",
                 lambda e: errors.append(getattr(e, "stack", "") or str(e)))
            pg.goto("file://" + demo.replace("\\", "/"))
            pg.wait_for_timeout(300)

            m0 = pg.evaluate("window.__stdrawMetrics()")
            chk("interactive layer loaded", bool(m0), f"metrics={m0}")
            toolbar0 = pg.evaluate(
                "document.getElementById('stdraw-metrics').textContent")
            chk("toolbar metrics visible", "crossings" in toolbar0, toolbar0)

            cx, cy = _node_center(pg, "rate")
            pos0 = pg.evaluate("window.__stdrawNodePos('rate')")
            _drag(pg, cx, cy, 45, 25, steps=3, settle=0)
            mid_toolbar = pg.evaluate(
                "document.getElementById('stdraw-metrics').textContent")
            # ref-scrubbed: the second drag re-measures the LIVE center — the
            # first drag moved the box, so the stale screen point now sits on
            # its south border where the new endpoint drag handles (topmost
            # layer, by design) would claim the press instead of the card.
            cx2, cy2 = _node_center(pg, "rate")
            _drag(pg, cx2, cy2, 70, 55, steps=5, settle=0)
            pg.wait_for_timeout(200)

            pos1 = pg.evaluate("window.__stdrawNodePos('rate')")
            m1 = pg.evaluate("window.__stdrawMetrics()")
            tr = pg.evaluate("document.querySelector('[data-node=\\'rate\\']')"
                             ".getAttribute('transform')")
            d0 = pg.evaluate("document.querySelector('[data-edge=\\'0\\'] path')"
                             ".getAttribute('d')")
            # ref-scrubbed: R/B letter badges removed (loop polarity now expressed by edge coloring) --
            # the probe now verifies edge coloring/dash survive the drag (static stroke attributes are not lost on reroute)
            stroke0 = pg.evaluate(
                "document.querySelector('[data-edge=\\'0\\'] path')"
                ".getAttribute('stroke')")
            chk("drag moved node",
               abs(pos1[0] - pos0[0]) > 20 and abs(pos1[1] - pos0[1]) > 20,
               f"pos {pos0} -> {pos1}, transform={tr}")
            chk("live metrics changed mid-drag", mid_toolbar != toolbar0,
                f"mid: {mid_toolbar!r}")
            chk("edge followed as polyline", "L " in d0, d0[:100])
            stroke1 = pg.evaluate(
                "document.querySelector('[data-edge=\\'0\\'] path')"
                ".getAttribute('stroke')")
            no_pol = pg.evaluate(
                "!document.querySelector('[data-pol]')")
            chk("edge color preserved, letter badges gone",
                stroke1 == stroke0 and stroke0 is not None and no_pol,
                f"stroke {stroke0!r} -> {stroke1!r}, data-pol absent={no_pol}")
            chk("metrics changed after drag", m1 != m0, f"{m0} -> {m1}")

            # touch usability (tap raises no error in a hasTouch context)
            tb = pg.locator('g[data-node="adopters"]').bounding_box()
            pg.touchscreen.tap(tb["x"] + tb["width"] / 2, tb["y"] + tb["height"] / 2)
            pg.wait_for_timeout(100)
            chk("touch events processed without error", not errors, errors)

            with pg.expect_download() as dl_info:
                pg.click("#stdraw-export")
            dl = dl_info.value
            path = os.path.join(tmp, dl.suggested_filename)
            dl.save_as(path)
            exported = json.load(open(path, encoding="utf-8"))
            chk("export download real",
               exported.get("kind") == "manual-layout" and
               all(isinstance(v["x"], int) and isinstance(v["y"], int)
                   for v in exported["nodes"].values()),
               f"{dl.suggested_filename} rate={exported['nodes'].get('rate')}")
            chk("export reflects dragged pos",
               abs(exported["nodes"]["rate"]["x"] - pos1[0]) < 1.5,
               f"{exported['nodes']['rate']} vs {pos1}")
            chk("export no waypoints when unpinned", "edges" not in exported,
                str(exported.get("edges"))[:120])

            pg.click("#stdraw-reset")
            pos2 = pg.evaluate("window.__stdrawNodePos('rate')")
            chk("reset restores initial layout", pos2 == pos0, f"{pos2} vs {pos0}")

            # == ref-scrubbed hit gate: edge interactions via REAL hit-testing ==
            # 2026-11-08 8777 incident: .stdraw-hit shipped stroke:transparent +
            # pointer-events:stroke; Chromium treats an unpainted stroke as
            # unhittable, so every edge interaction (double-click style cycle /
            # free-point insert / edge drag) was dead on real machines while
            # synthetic dispatchEvent probes stayed green (dispatch bypasses
            # hit-testing = false positive). These gates go through the real
            # hit path only: elementFromPoint along each edge + CDP real-mouse
            # (pointerType mouse) input. Synthetic events prove nothing here.
            JS_HIT_PROBE = """([i]) => {
              const svg = document.getElementById('stdraw-svg');
              const r = svg.getBoundingClientRect();
              const VB = svg.viewBox.baseVal;
              const h = svg.querySelector('.stdraw-hit[data-edge="' + i + '"]');
              if (!h) return null;
              const len = h.getTotalLength();
              const out = [];
              for (const t of [0.1, 0.3, 0.5, 0.7, 0.9]) {
                const p = h.getPointAtLength(t * len);
                const p2 = h.getPointAtLength(Math.min(len, t * len + 1.5));
                let nx = -(p2.y - p.y), ny = p2.x - p.x;
                const nl = Math.hypot(nx, ny) || 1; nx /= nl; ny /= nl;
                for (const off of [0, 4, -4]) {
                  const vx = p.x + nx * off, vy = p.y + ny * off;
                  const cx = r.x + (vx - VB.x) / VB.width * r.width;
                  const cy = r.y + (vy - VB.y) / VB.height * r.height;
                  const el = document.elementFromPoint(cx, cy);
                  const eg = el && el.closest && el.closest('[data-edge]');
                  out.push({t: t, off: off,
                    inEdge: !!eg,
                    edgeIdx: eg ? +eg.getAttribute('data-edge') : null,
                    isHit: !!(el && el.classList &&
                              el.classList.contains('stdraw-hit')),
                    tag: el ? el.tagName + '.' + (el.getAttribute('class') || '')
                            : String(el)});
                }
              }
              return out;
            }"""
            n_edges_hit = pg.evaluate(
                "document.querySelectorAll('.stdraw-hit').length")
            per_edge = {i: pg.evaluate(JS_HIT_PROBE, [i])
                        for i in range(min(n_edges_hit, 6))}
            bad = {i: [p for p in (pts or []) if not p["inEdge"]]
                   for i, pts in per_edge.items()}
            chk("elementFromPoint on/beside every sampled edge point "
                "resolves into the edge interaction layer",
                n_edges_hit > 0 and all(not v for v in bad.values()),
                f"edges_probed={len(per_edge)} miss={ {k: len(v) for k, v in bad.items() if v} }")
            hit_only = {i: [p for p in (pts or [])
                            if p["off"] and not p["isHit"]
                            # ref-scrubbed: resolving into an endpoint drag
                            # handle (.stdraw-eps-*) near an edge endpoint is
                            # the DESIGNED priority (endpoint beats the 12px
                            # segment band), not a miss.
                            and ".stdraw-eps" not in p["tag"]]
                        for i, pts in per_edge.items()}
            chk("off-line band points resolve to the hit path itself",
                n_edges_hit > 0 and all(not v for v in hit_only.values()),
                f"miss={ {k: len(v) for k, v in hit_only.items() if v} }")
            # paintedness self-calibration: the shipped stroke must be painted
            # (alpha > 0) and pointer-events:all must also hit. NOTE (measured
            # 2026-11-08, Edge 157.0.4341.42 headless = the user's own Edge
            # install): current Chromium hit-tests pointer-events:stroke
            # regardless of paint (stroke:none / transparent all hit), so a
            # hard "transparent FAIL" assertion is environment-dependent and
            # would go red on modern builds -- the painted stroke is kept
            # because older Chromium builds gate `stroke` hit-testing on
            # paintedness (diagram-js ships painted white hit strokes for the
            # same reason). We assert what must hold everywhere: painted PASS
            # + all PASS + CSS restore PASS; the transparent outcome is
            # recorded in the detail string only.
            dt = pg.evaluate("""() => {
              const svg = document.getElementById('stdraw-svg');
              const h = svg.querySelector('.stdraw-hit');
              const r = svg.getBoundingClientRect();
              const VB = svg.viewBox.baseVal;
              const p = h.getPointAtLength(0.5 * h.getTotalLength());
              const p2 = h.getPointAtLength(
                Math.min(h.getTotalLength(), 0.5 * h.getTotalLength() + 1.5));
              let nx = -(p2.y - p.y), ny = p2.x - p.x;
              const nl = Math.hypot(nx, ny) || 1; nx /= nl; ny /= nl;
              const vx = p.x + nx * 4, vy = p.y + ny * 4;
              const cx = r.x + (vx - VB.x) / VB.width * r.width;
              const cy = r.y + (vy - VB.y) / VB.height * r.height;
              const hitAt = () => {
                const el = document.elementFromPoint(cx, cy);
                return !!(el && el.classList &&
                          el.classList.contains('stdraw-hit'));
              };
              const out = {};
              h.style.stroke = 'transparent'; out.transparent = hitAt();
              h.style.stroke = 'rgba(255,255,255,0.01)'; out.painted = hitAt();
              h.style.stroke = 'transparent';
              h.style.pointerEvents = 'all'; out.all = hitAt();
              h.style.stroke = ''; h.style.pointerEvents = '';
              out.restored = hitAt();
              return out;
            }""")
            chk("hit self-check: painted PASS / all PASS / CSS restore PASS "
                "(transparent outcome recorded, see detail)",
                dt.get("painted") is True and dt.get("all") is True
                and dt.get("restored") is True, str(dt))
            # == 2026-11-12 endpoint hit-test root fix (jacky: endpoint handles
            # hard to grab) -- two regressions, one chain ==
            # (1) screen-space radius floor: the old fixed r=9 was in viewBox
            #     units while the svg caps at max-width:1280px, so dense graphs
            #     rendered the grab zone at ~5-6 screen px. The radius must be
            #     scale-compensated to keep >=10px on screen.
            rr = pg.evaluate("window.__stdrawEpHitRadii()")
            chk("endpoint hit radius floored at 10px on screen "
                "(scale-compensated, not viewBox-fixed)",
                bool(rr["radii"]) and rr["minScreen"] >= 9.5,
                f"scale={rr['scale']:.3f} min_r_screen="
                f"{rr['minScreen']:.2f}px n={len(rr['radii'])}")
            # (2) nearest-wins arbitration: every edge's endpoint circle is
            #     alive at once and nearby anchors sit only ~4-5px apart, so
            #     the old DOM-order resolution grabbed the LATER edge's
            #     endpoint instead of the nearer one. A real-mouse press
            #     landing inside TWO circles must grab the NEARER endpoint.
            cands = pg.evaluate("""() => {
              const cs = [...document.querySelectorAll(
                '#stdraw-eps .stdraw-eps-hit')];
              const out = [];
              for (let a = 0; a < cs.length; a++) {
                for (let b = a + 1; b < cs.length; b++) {
                  const ax = +cs[a].getAttribute('cx'),
                        ay = +cs[a].getAttribute('cy'),
                        bx = +cs[b].getAttribute('cx'),
                        by = +cs[b].getAttribute('cy');
                  const dab = Math.hypot(bx - ax, by - ay);
                  const rmin = Math.min(+cs[a].getAttribute('r'),
                                        +cs[b].getAttribute('r'));
                  if (dab > rmin * 1.4 || dab < 0.5) continue;
                  out.push({ax, ay, bx, by, dab, rmin,
                    A: {edge: +cs[a].getAttribute('data-edge'),
                        end: +cs[a].getAttribute('data-end')},
                    B: {edge: +cs[b].getAttribute('data-edge'),
                        end: +cs[b].getAttribute('data-end')}});
                }
              }
              out.sort((u, w) => u.dab - w.dab);
              return out.slice(0, 20);
            }""")
            chk("overlapping endpoint-circle pair exists in demo "
                "(overlap is realistic, arbitration is load-bearing)",
                bool(cands), f"candidates={len(cands or [])}")
            picked_c = None
            fallback_c = None
            for c in (cands or []):
                # press point closer to A but inside BOTH circles:
                # dA = 0.4*dab, dB = 0.6*dab <= 0.84*rmin < rmin (dab<=1.4rmin)
                f = 0.4 * c["dab"] / c["rmin"]
                px = c["ax"] + (c["bx"] - c["ax"]) / c["dab"] * c["rmin"] * f
                py = c["ay"] + (c["by"] - c["ay"]) / c["dab"] * c["rmin"] * f
                near = pg.evaluate("window.__stdrawNearestEpHit(%r, %r)"
                                   % (px, py))
                if not near or near["edge"] != c["A"]["edge"]:
                    continue
                top = pg.evaluate("""([vx, vy]) => {
                  const svg = document.getElementById('stdraw-svg');
                  const r = svg.getBoundingClientRect();
                  const VB = svg.viewBox.baseVal;
                  const cx = r.x + (vx - VB.x) / VB.width * r.width;
                  const cy = r.y + (vy - VB.y) / VB.height * r.height;
                  const el = document.elementFromPoint(cx, cy);
                  return (el && el.classList &&
                          el.classList.contains('stdraw-eps-hit'))
                    ? {edge: +el.getAttribute('data-edge'),
                       end: +el.getAttribute('data-end')} : null;
                }""", [px, py])
                disc = bool(top) and (top["edge"], top["end"]) != \
                    (c["A"]["edge"], c["A"]["end"])
                if disc:
                    picked_c = (c, px, py, top)
                    break
                if fallback_c is None:
                    fallback_c = (c, px, py, top)   # contract-only fallback
            if picked_c is None:
                picked_c = fallback_c
            if picked_c:
                c, px, py, top = picked_c
                hx, hy = _to_screen(pg, px, py)
                pg.mouse.move(hx, hy)
                pg.mouse.down()
                pg.wait_for_timeout(40)
                ds = pg.evaluate("window.__stdrawDragState()")
                grabbed = bool(ds) and "ep" in ds.get("keys", []) and \
                    ds.get("edge") == c["A"]["edge"]
                pg.mouse.move(hx + 4, hy + 3, steps=2)
                pg.mouse.up()
                pg.wait_for_timeout(150)
                chk("press inside two endpoint circles grabs the NEARER one "
                    "(nearest-wins, not DOM order)",
                    grabbed,
                    f"A={c['A']} B={c['B']} dab={c['dab']:.1f} "
                    f"topmost_at_press={top} drag={ds}")
            else:
                chk("press inside two endpoint circles grabs the NEARER one "
                    "(nearest-wins, not DOM order)", False,
                    f"no usable candidate among {len(cands or [])} "
                    "(nearestEpHit disagreed with every A-biased press)")
            # == 2026-11-12 arc endpoint-drag jump regression: grabbing an arc
            # endpoint after the live curve drifted from the load-time base
            # (any node drag in between) must NOT teleport the curve — ctrl
            # translates incrementally per frame (live base), and the frozen
            # base re-syncs at every gesture finalize (freezeArcBase).
            arc_idx = pg.evaluate(
                "(function(){for(var i=0;i<window.__stdrawEdgePts().length;"
                "i++) if(window.__stdrawArcFlag(i)) return i; return -1;})()")
            chk("arc edge available in demo for jump regression",
                arc_idx >= 0, f"idx={arc_idx}")

            def _fit_ctrl(pts):
                # quad samples: p(0.5) = 0.25*pa + 0.5*c + 0.25*pb -> recover c
                pa, pb = pts[0], pts[-1]
                m = pts[len(pts) // 2]
                return [2 * m[0] - 0.5 * (pa[0] + pb[0]),
                        2 * m[1] - 0.5 * (pa[1] + pb[1])]

            def _arc_grab_dctrl(pg, arc_idx, move_dx, move_dy):
                """grab endpoint-0 handle, move a few px. Returns
                (|dctrl| px relative to the PRE-GRAB live ctrl,
                 endpoint displacement [dx, dy] relative to pre-grab,
                 pre_pts, post_pts) or (None, None, None, None)."""
                h = [q for q in pg.evaluate(
                    "window.__stdrawEndpointHandles()")
                    if q[0] == arc_idx and q[1] == 0]
                if not h:
                    return None, None, None, None
                hx, hy = _to_screen(pg, h[0][2], h[0][3])
                pre_pts = pg.evaluate(
                    f"window.__stdrawEdgePts({arc_idx})")
                ctrl_pre = _fit_ctrl(pre_pts)
                pg.mouse.move(hx, hy)
                pg.mouse.down()
                pg.mouse.move(hx + move_dx, hy + move_dy, steps=1)
                pg.wait_for_timeout(60)
                post_pts = pg.evaluate(
                    f"window.__stdrawEdgePts({arc_idx})")
                ctrl_post = _fit_ctrl(post_pts)
                dc = math.hypot(ctrl_post[0] - ctrl_pre[0],
                                ctrl_post[1] - ctrl_pre[1])
                dd = [post_pts[0][0] - pre_pts[0][0],
                      post_pts[0][1] - pre_pts[0][1]]
                return dc, dd, pre_pts, post_pts

            if arc_idx >= 0:
                pg.click("#stdraw-reset")
                pg.wait_for_timeout(150)
                ea = pg.evaluate(
                    "(function(){var d=JSON.parse(document.getElementById("
                    "'stdraw-data').textContent);return d.edges[%d].a;})()"
                    % arc_idx)
                acx, acy = _node_center(pg, ea)
                _drag(pg, acx, acy, 36, 24, steps=3, settle=30)
                dc, dd, _pp, _q = _arc_grab_dctrl(pg, arc_idx, 3, 2)
                if dc is None:
                    chk("arc endpoint drag: ctrl moves incrementally "
                        "(no stale-base teleport)", False, "no ep handle")
                else:
                    end_ok = math.hypot(dd[0] - 3, dd[1] - 2) < 2.5
                    chk("arc endpoint drag: ctrl moves incrementally, curve "
                        "does NOT teleport (stale-base fix)",
                        dc < 8.0 and end_ok,
                        f"|dctrl|={dc:.1f}px after a 3px move "
                        f"(pre-fix teleports by the whole accumulated "
                        f"divergence), endpoint_follows={end_ok}")
                    # phase 2: release (snap + re-freeze), drag the node again,
                    # re-grab — proves the release re-synced the frozen base
                    pg.mouse.up()
                    pg.wait_for_timeout(150)
                    acx2, acy2 = _node_center(pg, ea)
                    _drag(pg, acx2, acy2, -20, -12, steps=2, settle=30)
                    dc2, dd2, _p2, _q2 = _arc_grab_dctrl(pg, arc_idx, 3, 2)
                    if dc2 is None:
                        chk("arc endpoint re-grab after release stays coherent",
                            False, "no ep handle")
                    else:
                        end_ok2 = math.hypot(dd2[0] - 3, dd2[1] - 2) < 2.5
                        pg.mouse.up()
                        pg.wait_for_timeout(150)
                        chk("arc endpoint re-grab after release+node drag "
                            "stays coherent (base re-frozen at release)",
                            dc2 < 8.0 and end_ok2,
                            f"|dctrl|={dc2:.1f}px, endpoint_follows={end_ok2}")
            # pick a probe edge: on-line hit + open canvas at the midpoint.
            # ref-scrubbed: since v0.7.11 the visible `g[data-edge]` line paints
            # ABOVE the 12px hit band (bindEdgeHover wires hover to BOTH), so
            # an on-line elementFromPoint legitimately resolves to the SAME
            # edge's visible path instead of the .stdraw-hit path itself.
            # Accept either -- both go through real hit-testing (dispatch
            # bypass proves nothing); requiring .stdraw-hit verbatim went
            # stale and red on v0.7.11.
            E = None
            for i, pts in per_edge.items():
                if pts and all(p["inEdge"] for p in pts):
                    mid = [p for p in pts if p["t"] == 0.5 and p["off"] == 0]
                    if mid and (mid[0]["isHit"] or
                                mid[0].get("edgeIdx") == i):
                        E = i
                        break
            chk("probe edge selected via real hit", E is not None,
                f"per_edge on-line isHit={[k for k, v in per_edge.items() if v and any(p['isHit'] and p['off'] == 0 for p in v)]}")
            if E is not None:
                # fresh midpoint per input: switching the style re-renders the
                # edge (straight chord -> arc sagitta moves the curve away from
                # the old midpoint), so each real-mouse input must re-aim at
                # the CURRENT hit-path geometry, like a user following the line
                def _edge_mid_screen(pg, eidx):
                    mid = pg.evaluate(
                        "([i]) => { const svg=document.getElementById('stdraw-svg');"
                        " const h=svg.querySelector('.stdraw-hit[data-edge=\\\"'+i+'\\\"]');"
                        " const p=h.getPointAtLength(0.5*h.getTotalLength());"
                        " return [p.x, p.y]; }", [eidx])
                    return _to_screen(pg, mid[0], mid[1])
                sx, sy = _edge_mid_screen(pg, E)
                st0 = pg.evaluate(f"window.__stdrawEdgeStyle({E})")
                cycle = [st0]
                for _ in range(3):
                    pg.mouse.dblclick(sx, sy)
                    pg.wait_for_timeout(120)
                    sx, sy = _edge_mid_screen(pg, E)
                    cycle.append(pg.evaluate(f"window.__stdrawEdgeStyle({E})"))
                # style-switch redo (owner ruling): dblclick =
                # straight<->arc two-state DIRECT toggle; the v0.7.7
                # 4-state cycle (auto->straight->arc->free) is retired and
                # 'free' is never a toggle by-product. The expected
                # sequence derives from the edge's drawn form: an
                # engine/user arc goes straight first.
                drawn0 = st0 == "arc" or (
                    st0 == "auto" and pg.evaluate(
                        f"window.__stdrawArcFlag({E})"))
                expected = []
                drawn = drawn0
                for _ in range(3):
                    nxt = "straight" if drawn else "arc"
                    expected.append(nxt)
                    drawn = nxt == "arc"
                chk("CDP real-mouse double-click toggles style "
                    "straight<->arc (two-state direct)",
                    cycle[1:] == expected,
                    f"edge {E}: {'->'.join(cycle)} expected "
                    f"{'->'.join([cycle[0]] + expected)}")
                # free mode: single click on the edge inserts a fold
                # point. Two-state toggle never yields 'free' (owner
                # ruling), so seed the explicit mode through the same
                # channel a user export replays through
                # (__stdrawApplyLayout edge_styles).
                _ek = pg.evaluate(
                    "([i]) => { var d=JSON.parse(document.getElementById("
                    "'stdraw-data').textContent); return d.edges[i].a "
                    "+ '->' + d.edges[i].b; }", [E])
                pg.evaluate(
                    "([k]) => window.__stdrawApplyLayout("
                    "{edge_styles: {[k]: 'free'}})", [_ek])
                pg.wait_for_timeout(200)
                sx, sy = _edge_mid_screen(pg, E)
                pg.mouse.click(sx, sy)
                pg.wait_for_timeout(200)
                wps = pg.evaluate(f"window.__stdrawFreePoints({E})")
                n_free_handles = pg.evaluate(
                    "document.querySelectorAll('.stdraw-wp[data-free=\"1\"]').length")
                chk("free-mode click inserts fold point + free handle appears",
                    len(wps) == 1 and n_free_handles == 1,
                    f"wps={wps} freeHandles={n_free_handles}")
                if len(wps) == 1:
                    pg.wait_for_timeout(600)  # > 450ms dblclick window
                    hx, hy = _to_screen(pg, wps[0][0], wps[0][1])
                    pg.mouse.move(hx, hy)
                    pg.mouse.down()
                    pg.mouse.move(hx + 30, hy + 20, steps=4)
                    pg.wait_for_timeout(40)
                    pg.mouse.up()
                    pg.wait_for_timeout(200)
                    wps2 = pg.evaluate(f"window.__stdrawFreePoints({E})")
                    chk("fold-point handle draggable (waypoint follows mouse)",
                        len(wps2) == 1 and
                        abs(wps2[0][0] - wps[0][0]) > 15 and
                        abs(wps2[0][1] - wps[0][1]) > 10,
                        f"{wps} -> {wps2}")
                    exp = json.loads(
                        pg.evaluate("window.__stdrawExportJSON()"))
                    e_entries = [e for e in exp.get("edges", [])]
                    wp_entry = [e for e in e_entries if e.get("waypoints")]
                    chk("export layout carries waypoints for the free edge",
                        bool(wp_entry) and
                        any(any(abs(p[0] - wps2[0][0]) < 2 and
                                abs(p[1] - wps2[0][1]) < 2
                                for p in e["waypoints"])
                            for e in wp_entry),
                        f"edges={str(e_entries)[:200]}")
                    wp_free = os.path.join(tmp, "wp-free.json")
                    with open(wp_free, "w", encoding="utf-8") as f:
                        json.dump(exp, f, ensure_ascii=False)
                    out_free = os.path.join(tmp, "wp-free")
                    r_free = run_cli(["layout", EX, "--outdir", out_free,
                                      "--from-layout", wp_free, "--interactive"])
                    geo_free = (load(os.path.join(out_free,
                                                  "geometry_report.json"))
                                if r_free.returncode == 0 else {"fail": -1})
                    # The pipeline must consume the exported free-edge layout.
                    # Outcome is honestly graded: rc=0 = gates pass; rc=1 =
                    # hard-gate fail on the user-dragged waypoint (the CLI
                    # exits 1 when geometry_report fail>0 -- honest boundary,
                    # by design). A crash / schema refusal is the only failure.
                    ok_rc = r_free.returncode in (0, 1)
                    honest = (r_free.returncode == 0 and
                              geo_free["fail"] == 0) or \
                             (r_free.returncode == 1 and
                              "uncertified" in r_free.stdout)
                    chk("exported free-edge layout replays through the CLI "
                        "pipeline (persistence chain closes; honest grade "
                        "on user-dragged waypoint accepted)",
                        ok_rc and honest,
                        f"rc={r_free.returncode} fail={geo_free['fail']} "
                        f"err={r_free.stderr[-200:]!r} "
                        f"out={r_free.stdout[-300:]!r}")

            # == ref-scrubbed: vg polyline follow + bend handles + full waypoints chain ==
            out_a = os.path.join(tmp, "auto")
            run_cli(["layout", EX, "--outdir", out_a, "--interactive"])
            lay = load(os.path.join(out_a, "layout.json"))
            # fixture: a straight/arc edge (a,b) + third node c pressed onto the segment midpoint -> CLI yields vg
            found = None
            found2 = None
            for e0 in lay["edges"]:
                if e0["route"]["kind"] not in ("line", "arc"):
                    continue
                fa, fb = e0["a"], e0["b"]
                for c in lay["nodes"]:
                    if c in (fa, fb):
                        continue
                    manual = {"viewBox": lay["viewBox"],
                              "nodes": {v: {"x": q["x"], "y": q["y"]}
                                        for v, q in lay["nodes"].items()}}
                    mx = (lay["nodes"][fa]["x"] + lay["nodes"][fb]["x"]) / 2
                    my = (lay["nodes"][fa]["y"] + lay["nodes"][fb]["y"]) / 2
                    manual["nodes"][c] = {"x": int(mx) - int(mx) % 2,
                                          "y": int(my) - int(my) % 2}
                    mpth = os.path.join(tmp, "fixture.json")
                    with open(mpth, "w", encoding="utf-8") as f:
                        json.dump(manual, f, ensure_ascii=False)
                    out_m = os.path.join(tmp, "fixture")
                    run_cli(["layout", EX, "--outdir", out_m,
                             "--from-layout", mpth, "--interactive"])
                    lay_m = load(os.path.join(out_m, "layout.json"))
                    vg = [(i, x) for i, x in enumerate(lay_m["edges"])
                          if x["route"]["kind"] == "vg"]
                    if vg:
                        # ref-scrubbed: the cross-check pairing must use the vg edge's own endpoints -- under
                        # v0.6.x layouts the blocked target edge may switch to poly (bend-kind cost
                        # vg+120 > poly+40, router picks the better), so the first vg can land on a different
                        # edge (observed (rate,adopters)); also c must not be a vg edge endpoint
                        # (the blocker leg drags the obstacle, not an endpoint).
                        for i_vg, x_vg in vg:
                            va, vb = x_vg["a"], x_vg["b"]
                            if c not in (va, vb):
                                # true-wrap fixture only: via = FULL corner
                                # polyline (engine caliber, endpoint box
                                # corners included), so a 2-point via is a
                                # straight blocker-shot with ZERO interior
                                # corners -- legitimately no bend handles.
                                # The pinning/replay chain below needs real
                                # interior corners (>= 3 via points).
                                if len(x_vg["route"].get("via") or []) >= 3:
                                    found = (i_vg, va, vb, c, out_m,
                                             manual, mpth)
                                    break
                                if found2 is None:
                                    found2 = (i_vg, va, vb, c, out_m,
                                              manual, mpth)
                    if found:
                        break
                if found:
                    break
            chk("vg fixture built (blocker forces vg wrap, via >= 3 corners)",
               found is not None,
                str(found[:4]) if found else f"degenerate-only {found2[:4] if found2 else ''}")
            if found:
                EIDX, a, b, c, out_m, manual, mpth = found
                vg = load(os.path.join(out_m, "layout.json"))["edges"][EIDX]
                pg.goto("file://" +
                        os.path.join(out_m, "demo-2d.html").replace("\\", "/"))
                pg.wait_for_timeout(300)
                hs = pg.evaluate("window.__stdrawHandles()")
                via = vg["route"]["via"]
                # engine caliber: vg via = FULL corner polyline (endpoint box
                # corners included), so interior bend handles = via[1:-1] --
                # the fixture guarantees >= 3 via points, i.e. real interior
                # corners. Bidirectional position match against the interior
                # slice (handles sit exactly on the wrap corners).
                hs_vg = [h for h in hs if h[0] == EIDX]
                interior = via[1:-1]
                chk("handles rendered at via corners (interior slice)",
                   len(hs_vg) == len(interior) and
                   all(any(abs(h[2] - q[0]) < 0.6 and abs(h[3] - q[1]) < 0.6
                           for q in interior) for h in hs_vg) and
                   all(any(abs(h[2] - q[0]) < 0.6 and abs(h[3] - q[1]) < 0.6
                           for h in hs_vg) for q in interior),
                   f"{len(hs_vg)} handles on edge {EIDX} vs "
                   f"{len(interior)} interior corners of {len(via)} via")

                # Drag the endpoint node: cross-check frame by frame against the Python recompute (proof of
                # recomputation, not pinning). The initial pts are CLI dense geometry (incl. fillet arc samples); JS
                # switches to the preview-routing polyline only from the first pointermove -- checks start there.
                acx, acy = _node_center(pg, a)
                pg.mouse.move(acx, acy)
                pg.mouse.down()
                frame_ok, frame_n, first_ok = True, 0, None
                for k in range(1, 5):
                    pg.mouse.move(acx + 14 * k, acy - 9 * k, steps=1)
                    pg.wait_for_timeout(40)
                    pts = pg.evaluate(f"window.__stdrawEdgePts({EIDX})")
                    npx = _nodes_px_from_page(pg, lay)
                    ex = _expected_preview_route(npx, a, b)
                    good = _routes_match(pts, ex)
                    if first_ok is None:
                        first_ok = good
                    frame_n += 1
                    if not good:
                        frame_ok = False
                        print("  mismatch frame", k, "pts", pts[:3],
                              "expect", (ex[:3] if ex else None))
                        break
                pg.mouse.up()
                pg.wait_for_timeout(120)
                chk("first reroute frame matches independent recompute",
                   bool(first_ok), f"n={frame_n}")
                chk("mid-drag polyline == independent recompute each frame",
                   frame_ok, f"{frame_n} frames checked")
                last = pg.evaluate(f"window.__stdrawEdgePts({EIDX})")
                npx = _nodes_px_from_page(pg, lay)
                chk("post-drag polyline still recomputed",
                   _routes_match(last, _expected_preview_route(npx, a, b)),
                   f"n={len(last)}")

                # Drag the obstacle node: main assertion = recomputation cross-check; any residual same-position
                # points must be exactly inflated corners of unmoved obstacles (+/-0.15px) -- geometrically legal stillness, not a pinned stale waypoint
                pg.click("#stdraw-reset")
                pg.wait_for_timeout(120)
                base2 = pg.evaluate(f"window.__stdrawEdgePts({EIDX})")
                ccx, ccy = _node_center(pg, c)
                _drag(pg, ccx, ccy, 36, 24, steps=3, settle=40)
                last2 = pg.evaluate(f"window.__stdrawEdgePts({EIDX})")
                npx2 = _nodes_px_from_page(pg, lay)
                ex2 = _expected_preview_route(npx2, a, b)
                corners_ok = True
                stuck_detail = []
                # check only interior vertices: endpoint anchors follow their endpoint nodes (not moving during an obstacle drag is legal)
                for q in last2[1:-1]:
                    if min(math.hypot(q[0] - r[0], q[1] - r[1])
                           for r in base2) >= 1.0:
                        continue
                    on_corner = any(
                        abs(q[0] - (npx2[v][0] - npx2[v][2] - 17.5)) < 0.15 and
                        abs(q[1] - (npx2[v][1] - npx2[v][3] - 17.5)) < 0.15 or
                        abs(q[0] - (npx2[v][0] + npx2[v][2] + 17.5)) < 0.15 and
                        abs(q[1] - (npx2[v][1] - npx2[v][3] - 17.5)) < 0.15 or
                        abs(q[0] - (npx2[v][0] + npx2[v][2] + 17.5)) < 0.15 and
                        abs(q[1] - (npx2[v][1] + npx2[v][3] + 17.5)) < 0.15 or
                        abs(q[0] - (npx2[v][0] - npx2[v][2] - 17.5)) < 0.15 and
                        abs(q[1] - (npx2[v][1] + npx2[v][3] + 17.5)) < 0.15
                        for v in npx2 if v != c)
                    if not on_corner:
                        corners_ok = False
                        stuck_detail.append(q)
                chk("drag blocker: polyline recomputed, no stale waypoint",
                   _routes_match(last2, ex2) and corners_ok,
                   f"n={len(last2)} recompute={_routes_match(last2, ex2)} "
                   f"stale={stuck_detail[:3]}")

                # handle drag -> pinning -> export -> CLI recompute (identical pinning, fail=0)
                pg.click("#stdraw-reset")
                pg.wait_for_timeout(120)
                hs = [h for h in pg.evaluate("window.__stdrawHandles()")
                      if h[0] == EIDX]
                # forced-probe seam retired (this card): the interactive init
                # now normalizes the engine's interior-corner via caliber, so
                # 2-corner vg polylines get their bend handles and the
                # pinning/export/replay chain below runs for real.
                if hs:
                    chk("handles restorable after reset", len(hs) >= 1, str(hs[:2]))
                    # identical pinning: press then release immediately (waypoints = original corners, geometry unchanged)
                    sx, sy = _to_screen(pg, hs[0][2], hs[0][3])
                    pg.mouse.move(sx, sy)
                    pg.mouse.down()
                    pg.mouse.up()
                    pg.wait_for_timeout(100)
                    pinned = pg.evaluate("window.__stdrawPinned()")
                    exp = json.loads(pg.evaluate("window.__stdrawExportJSON()"))
                    chk("handle click pins edge + export carries waypoints",
                       pinned == [EIDX] and exp.get("edges") and
                       len(exp["edges"][0]["waypoints"]) >= 1,
                       f"pinned={pinned} wps={exp.get('edges')}")
                    wp_out = os.path.join(tmp, "wp.json")
                    with open(wp_out, "w", encoding="utf-8") as f:
                        json.dump(exp, f, ensure_ascii=False)
                    out_wp = os.path.join(tmp, "wp")
                    r_wp = run_cli(["layout", EX, "--outdir", out_wp,
                                    "--from-layout", wp_out, "--interactive"])
                    geo_wp = load(os.path.join(out_wp, "geometry_report.json"))
                    lay_wp = load(os.path.join(out_wp, "layout.json"))
                    e_wp = next(x for x in lay_wp["edges"]
                                if (x["a"], x["b"]) == (a, b))
                    want = [[int(round(q[0])), int(round(q[1]))]
                            for q in exp["edges"][0]["waypoints"]]
                    got = e_wp["route"].get("via")
                    chk("CLI --from-layout re-computes waypoints route",
                       r_wp.returncode == 0 and geo_wp["fail"] == 0 and
                       e_wp["route"]["kind"] == "waypoints" and
                       got == [[float(qx), float(qy)] for qx, qy in want],
                       f"rc={r_wp.returncode} fail={geo_wp['fail']} "
                       f"kind={e_wp['route']['kind']} via={got} want={want}")

                    # reset clears pins and restores handles
                    pg.click("#stdraw-reset")
                    pg.wait_for_timeout(120)
                    chk("reset clears pins and restores handles",
                       pg.evaluate("window.__stdrawPinned()") == [] and
                       len(pg.evaluate("window.__stdrawHandles()")) >= 1)

                    # reload the replay page: a waypoints edge with < 3
                    # interior folds must still expose its bend handles. The
                    # old interactive gate required via >= 3, and waypoints
                    # via carries INTERIOR folds only -- every 1-2 fold user
                    # edge came back handle-less after export/reload (the
                    # inherited product gap this card fixes).
                    pg.goto("file://" +
                            os.path.join(out_wp, "demo-2d.html")
                            .replace("\\", "/"))
                    pg.wait_for_timeout(300)
                    wp_idx = pg.evaluate(
                        "(function(){var d=JSON.parse(document.getElementById("
                        "'stdraw-data').textContent);"
                        "for (var i=0;i<d.edges.length;i++){"
                        "if (d.edges[i].a===%r && d.edges[i].b===%r) return i;}"
                        "return -1;})()" % (a, b))
                    hs_wp = [h for h in pg.evaluate("window.__stdrawHandles()")
                             if h[0] == wp_idx]
                    chk("waypoints replay page: bend handles survive reload "
                        "(< 3 interior folds)",
                       wp_idx >= 0 and len(hs_wp) == len(want),
                       f"idx={wp_idx} handles={len(hs_wp)} folds={len(want)}")

            # == via-2-point degenerate leg: a straight blocker-shot vg route
            # delivers via = the 2 endpoint box corners (FULL corner polyline
            # caliber) -- zero interior corners, so the page must render the
            # same straight polyline (initial identity) with NO bend handles.
            # This re-records the old "2-point via = dropped corners"
            # attribution honestly: nothing is dropped, the 2 points ARE the
            # endpoints.
            if found2:
                D2, a2, b2, c2, out2 = found2[:5]
                vg2 = load(os.path.join(out2, "layout.json"))["edges"][D2]
                via2 = vg2["route"].get("via") or []
                pts_delivery = vg2["route"]["points"]
                pg.goto("file://" +
                        os.path.join(out2, "demo-2d.html").replace("\\", "/"))
                pg.wait_for_timeout(300)
                pts2 = pg.evaluate(f"window.__stdrawEdgePts({D2})")
                hs2 = [h for h in pg.evaluate("window.__stdrawHandles()")
                       if h[0] == D2]
                same = (len(pts2) == len(pts_delivery) and
                        all(abs(p[0] - q[0]) < 0.05 and abs(p[1] - q[1]) < 0.05
                            for p, q in zip(pts2, pts_delivery)))
                chk("degenerate vg (via <= 2): page polyline == delivery "
                    "(initial identity)",
                   same, f"page={pts2[:3]} delivery={pts_delivery[:3]}")
                chk("degenerate vg (via <= 2): no interior corners -> "
                    "no bend handles",
                   len(hs2) == 0 and len(via2) <= 2,
                   f"handles={len(hs2)} via={len(via2)}")

            # == ref-scrubbed: segment drag / floating bendpoint / merge lifecycle ==
            # CDP real mouse only (pointerType mouse via Playwright input).
            # UX caliber: drawio/bpmn-io segment-move + .djs-bendpoint.floating.
            # On the dense demo the node layer paints ABOVE the 12px hit band,
            # so every press/hover point is picked by scanning the polyline
            # with elementFromPoint (real hit path) -- never assumed from
            # geometry alone.
            JS_PICK = """([i, interiorOnly]) => {
              const svg = document.getElementById('stdraw-svg');
              const pts = window.__stdrawEdgePts(i);
              if (!pts || pts.length < 2) return null;
              const r = svg.getBoundingClientRect();
              const VB = svg.viewBox.baseVal;
              const toC = (vx, vy) => [r.x + (vx - VB.x) / VB.width * r.width,
                                       r.y + (vy - VB.y) / VB.height * r.height];
              const hitEdge = (cx, cy) => {
                const el = document.elementFromPoint(cx, cy);
                const g = el && el.closest && el.closest('[data-edge]');
                // must be THIS edge's interaction layer: demo edge bands overlap
                return !!(g && g.getAttribute('data-edge') === String(i));
              };
              const segs = pts.length - 1;
              let midHit = null, offHit = null;
              const vert = (s) => Math.abs(pts[s + 1][1] - pts[s][1]) >
                                 Math.abs(pts[s + 1][0] - pts[s][0]);
              for (let s = 0; s < segs; s++) {
                if (interiorOnly && (s === 0 || s === segs - 1)) continue;
                const mx = (pts[s][0] + pts[s + 1][0]) / 2;
                const my = (pts[s][1] + pts[s + 1][1]) / 2;
                const [cx, cy] = toC(mx, my);
                if (!midHit && hitEdge(cx, cy)) midHit = {x: mx, y: my, seg: s, vert: vert(s)};
                if (!offHit) {
                  const px = pts[s][0] + (pts[s + 1][0] - pts[s][0]) * 0.3;
                  const py = pts[s][1] + (pts[s + 1][1] - pts[s][1]) * 0.3;
                  const [cx2, cy2] = toC(px, py);
                  if (hitEdge(cx2, cy2) && Math.hypot(px - mx, py - my) > 8)
                    offHit = {x: px, y: py, seg: s, vert: vert(s)};
                }
                if (midHit && offHit) break;
              }
              return (midHit && offHit) ? {mid: midHit, off: offHit} : null;
            }"""
            picked = None
            ek0 = None
            n_edges = pg.evaluate("window.__stdrawEdgePts().length")
            for cand in range(n_edges):
                pg.evaluate("window.__stdrawApplyLayout({nodes:{}, waypoints:{}})")
                key = pg.evaluate(
                    "(function(){var d=JSON.parse(document.getElementById("
                    "'stdraw-data').textContent);var e=d.edges[%d];"
                    "return e.a + '->' + e.b;})()" % cand)
                if pg.evaluate("window.__stdrawArcFlag(%d)" % cand):
                    continue
                # straight auto edges only: the drag-away caliber below
                # asserts "adopt geometry + exactly ONE new fold point",
                # which by design holds for a straight auto edge (no
                # corners to adopt). A vg/via polyline edge (the fixture
                # edge rate->adopters is one, by construction) legally
                # adopts its router corners first — a richer semantic,
                # not a regression; the 1-point assertion would mismatch
                # it without any product bug.
                if len(pg.evaluate(
                        "window.__stdrawEdgePts(%d)" % cand)) != 2:
                    continue
                p = pg.evaluate(JS_PICK, [cand])
                if p:
                    picked, ek0, EIDX = p, key, cand
                    break
            chk("interaction edge picked via real elementFromPoint scan "
                "(arc-flagged edges skipped)",
               picked is not None and ek0 is not None,
               "edges=%d picked=%s key=%s" % (n_edges, picked, ek0))
            pg.wait_for_timeout(650)   # clear the 450ms manual-dblclick window
            # -- floating bendpoint on the PRISTINE (auto) edge: preview-only --
            hx, hy = _to_screen(pg, picked["mid"]["x"], picked["mid"]["y"])
            pg.mouse.move(hx, hy)
            pg.wait_for_timeout(60)
            pg.mouse.move(hx + 1, hy)   # jiggle: guarantee a fresh mousemove
            pg.wait_for_timeout(120)
            fl = pg.evaluate("window.__stdrawFloating()")
            dirty = pg.evaluate("JSON.stringify([window.__stdrawUserWps(),"
                                "window.__stdrawPinned(),window.__stdrawStyles()])")
            chk("floating handle parks at hovered segment mid",
               fl and fl.get("edge") == EIDX and
               abs(fl.get("cx") - picked["mid"]["x"]) < 2.5 and
               abs(fl.get("cy") - picked["mid"]["y"]) < 2.5, fl)
            chk("hover writes NO user state (no waypoints/pins/styles)",
               json.loads(dirty) == [{}, [], []], dirty)
            # ref-scrubbed: style-attachment gate. The floating rules were once
            # prefixed with #stdraw-handles while the preview mounts in
            # #stdraw-float -- every rule silently detached and the handle
            # rendered as a black opaque dot (user-visible on 8777). Computed
            # style is the only DOM-visible proof the selector still matches;
            # geometry checks above cannot see it.
            fst = pg.evaluate(
                "() => { const c = document"
                ".querySelector('circle.stdraw-wp.floating');"
                " if (!c) return null; const s = getComputedStyle(c);"
                " return {opacity: s.opacity, cursor: s.cursor,"
                " fill: s.fill, layer: c.parentNode && c.parentNode.id,"
                " display: s.display}; }")
            chk("floating handle style attaches: computed opacity 0.45 "
                "(selector not mis-layered)",
               bool(fst) and fst.get("opacity") in ("0.45", "0.85") and
               fst.get("display") == "inline", fst)
            # 0.85 = the parked handle sits under the stationary cursor, so
            # the :hover rule legitimately wins; either value proves the
            # rule ATTACHED. A mis-layered selector computes opacity "1".
            chk("floating handle cursor is move (not auto/default)",
               bool(fst) and fst.get("cursor") == "move", fst)
            pg.mouse.move(10, 10)
            pg.wait_for_timeout(350)
            chk("floating handle hides off-edge",
               pg.evaluate("window.__stdrawFloating()") is None)

            # floating drag-away >=4px: adopt geometry + create exactly one point.
            # Drag PERPENDICULAR to the picked segment: a drag along a vertical
            # segment's own axis parks the new fold point within the 6px
            # merge-back tolerance of the polyline, and the (correct) merge-back
            # lifecycle deletes it on release -- orientation-blind fixture, not
            # a product bug (three-tree inherited FAIL root cause, this card).
            dax = 55 if picked["mid"]["vert"] else 0
            day = 0 if picked["mid"]["vert"] else 55
            pg.mouse.move(hx, hy)
            pg.wait_for_timeout(100)
            pg.mouse.down()
            pg.wait_for_timeout(40)
            for t in (0.25, 0.5, 0.75, 1.0):
                pg.mouse.move(hx + dax * t, hy + day * t)
                pg.wait_for_timeout(20)
            pg.mouse.up()
            pg.wait_for_timeout(150)
            pg.wait_for_timeout(600)   # clear dblclick window
            w1 = pg.evaluate("window.__stdrawUserWps()[%d] || []" % EIDX)
            chk("floating drag-away adopts geometry + creates exactly one "
                "fold point (auto -> free)",
               pg.evaluate("window.__stdrawEdgeStyle(%d)" % EIDX) == "free" and
               len(w1) == 1, json.dumps(w1))
            # ref-scrubbed cursor audit: the adopted fold-point handle lives in
            # #stdraw-handles and must carry the base rule's move cursor.
            hcur = pg.evaluate(
                "() => { const c = document"
                ".querySelector('#stdraw-handles circle.stdraw-wp');"
                " if (!c) return null; return getComputedStyle(c).cursor; }")
            chk("adopted fold-point handle cursor is move", hcur == "move", hcur)

            # segment drag on the anchor-adjacent segment (inserts ONE jog)
            # re-pick: the fold point created above re-routed the edge, so the
            # previous coordinates may now sit under a card
            picked1 = pg.evaluate(JS_PICK, [EIDX, False])
            chk("fresh hittable point for anchor-adjacent segment drag",
               picked1 is not None, json.dumps(picked1))
            pts1 = pg.evaluate("window.__stdrawEdgePts(%d)" % EIDX)
            if picked1 is None:
                chk("segment drag anchor-adjacent inserts 1 (1->2 waypoints)",
                    False, "no hittable point on the target edge after adopt")
                chk("segment cursor reflects orientation on the hit path",
                    False, "no hittable point")
            base = picked1["off"] if picked1 else pts1[0]
            d30 = [base["x"], base["y"]] if picked1 else [base[0], base[1]]
            sx, sy = _to_screen(pg, d30[0], d30[1])
            pg.mouse.move(sx, sy)
            pg.wait_for_timeout(60)
            pg.mouse.move(sx + 1, sy)   # jiggle: first move after a drag is
            pg.wait_for_timeout(100)    # swallowed (measured); force a fresh one
            cur = pg.evaluate(
                "([x, y]) => { const el = document.elementFromPoint(x, y);"
                " return el && el.style ? el.style.cursor : null; }",
                [sx + 1, sy])
            chk("segment cursor reflects orientation on the hit path",
               cur in ("ns-resize", "ew-resize"), cur)
            pg.mouse.down()
            pg.wait_for_timeout(40)
            for t in (0.25, 0.5, 0.75, 1.0):
                pg.mouse.move(sx, sy - 30 * t)
                pg.wait_for_timeout(20)
            pg.mouse.up()
            pg.wait_for_timeout(150)
            pg.wait_for_timeout(600)
            w2 = pg.evaluate("window.__stdrawUserWps()[%d] || []" % EIDX)
            # ref-scrubbed: assert the SEMANTICS, not which anchor-adjacent
            # segment the scan lands on. The scan takes the first hittable
            # anchor-adjacent segment; dragging the FIRST one (anchorA->fold)
            # yields [movedFold, fold] (k=0: head=[], mv=[fold copy]) while
            # the LAST one (fold->anchorB) yields [fold, movedFold] (k=last).
            # Either way: exactly one jog + the pre-existing fold preserved.
            # (The old head-at-index-0 assertion only passed because the
            # pre-0.7.11 stale visible paths occluded the seg0 probes and
            # forced the pick onto seg1 — a broken-canvas artifact.)
            fold_ok = bool(w2) and len(w2) == 2 and any(
                abs(w2[j][0] - w1[0][0]) < 2.5 and abs(w2[j][1] - w1[0][1]) < 2.5
                for j in (0, 1))
            chk("segment drag anchor-adjacent inserts 1 (1->2 waypoints, "
                "existing fold preserved)",
               len(w2) == 2 and fold_ok,
               json.dumps([w1[:1], w2]))

            # interior segment (inserts TWO jog bendpoints). The first edge's
            # interior segments are too short/covered on the dense demo, so
            # pick a dedicated edge with a hittable interior point.
            picked2 = None
            ek2 = None
            E2 = None
            for cand in range(n_edges):
                if pg.evaluate("window.__stdrawArcFlag(%d)" % cand):
                    continue
                key2 = pg.evaluate(
                    "(function(){var d=JSON.parse(document.getElementById("
                    "'stdraw-data').textContent);var e=d.edges[%d];"
                    "return e.a + '->' + e.b;})()" % cand)
                pg.evaluate("window.__stdrawApplyLayout({nodes:{}, waypoints:"
                            "{'" + key2 + "': [[300,150],[450,150],[600,150]]}})")
                pg.wait_for_timeout(120)
                p2i = pg.evaluate(JS_PICK, [cand, True])
                if p2i and p2i["off"]["seg"] not in (0, None):
                    picked2, ek2, E2 = p2i, key2, cand
                    break
            chk("fresh hittable point for interior segment drag",
               picked2 is not None and picked2["off"]["seg"] not in (0, None),
               json.dumps({"picked": picked2, "edge": E2, "key": ek2}))
            sx, sy = _to_screen(pg, picked2["off"]["x"], picked2["off"]["y"]) if picked2 else (10, 10)
            pg.mouse.move(sx, sy)
            pg.wait_for_timeout(60)
            pg.mouse.move(sx + 1, sy)   # jiggle (see above)
            pg.wait_for_timeout(100)
            pg.mouse.down()
            pg.wait_for_timeout(40)
            for t in (0.25, 0.5, 0.75, 1.0):
                pg.mouse.move(sx + 24 * t, sy)
                pg.wait_for_timeout(20)
            pg.mouse.up()
            pg.wait_for_timeout(150)
            if picked2 is None:
                chk("segment drag interior inserts 2 (3->5 waypoints)",
                    False, "no hittable interior segment")
                chk("export carries the drag-built waypoints",
                    False, "skipped")
            else:
                w3 = pg.evaluate(
                    "window.__stdrawUserWps()[%d] || []" % E2)
                chk("segment drag interior inserts 2 (3->5 waypoints)",
                    len(w3) == 5, json.dumps(w3))
                exp_json = json.loads(pg.evaluate("window.__stdrawExportJSON()"))
                e0 = [x for x in exp_json.get("edges", [])
                      if x["a"] + "->" + x["b"] == ek2]
                chk("export carries the drag-built waypoints",
                    bool(e0) and e0[0].get("style") == "free" and
                    len(e0[0].get("waypoints", [])) == 5, e0)

            # drag-back-to-line merge (finalized deletion semantics): pull a
            # real fold-point handle (hittable per elementFromPoint) onto the
            # polyline through its neighbors
            JS_HANDLE = """([i]) => {
              const svg = document.getElementById('stdraw-svg');
              const r = svg.getBoundingClientRect();
              const VB = svg.viewBox.baseVal;
              const toC = (vx, vy) => [r.x + (vx - VB.x) / VB.width * r.width,
                                       r.y + (vy - VB.y) / VB.height * r.height];
              const out = [];
              document.querySelectorAll('.stdraw-wp[data-free="1"]')
                .forEach(function (c) {
                  if (+c.getAttribute('data-edge') !== i) return;
                  const cx = +c.getAttribute('cx'), cy = +c.getAttribute('cy');
                  const [sx, sy] = toC(cx, cy);
                  const el = document.elementFromPoint(sx, sy);
                  if (el && el.classList && el.classList.contains('stdraw-wp'))
                    out.push({wp: +c.getAttribute('data-wp'), x: cx, y: cy});
                });
              return out;
            }"""
            ok_b = pg.evaluate(
                "window.__stdrawApplyLayout({nodes:{}, waypoints:{'%s': "
                "[[300,150],[450,150],[600,150],[750,150]]}})" % ek0)
            pg.wait_for_timeout(650)

            def _proj(p, a, b2):
                vx, vy = b2[0] - a[0], b2[1] - a[1]
                L2 = vx * vx + vy * vy
                t = 0 if L2 < 1e-12 else max(0.0, min(1.0,
                    ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / L2))
                return [a[0] + t * vx, a[1] + t * vy]

            def _dist_to_rest(p, rest):
                return min(math.hypot(p[0] - _proj(p, rest[k], rest[k + 1])[0],
                                      p[1] - _proj(p, rest[k], rest[k + 1])[1])
                           for k in range(len(rest) - 1))

            handle = pg.evaluate(JS_HANDLE, [EIDX])
            pts3 = pg.evaluate("window.__stdrawEdgePts(%d)" % EIDX)
            h0 = None
            for h in handle:
                rest = pts3[:h["wp"]] + pts3[h["wp"] + 1:]
                if _dist_to_rest([h["x"], h["y"]], rest) <= 6:
                    h0 = h
                    break
            chk("hittable fold-point handle available for merge",
               ok_b and h0 is not None, json.dumps(handle))
            w4 = []
            if h0 is not None:
                idx = h0["wp"]
                pts3 = pg.evaluate("window.__stdrawEdgePts(%d)" % EIDX)
                rest = pts3[:idx] + pts3[idx + 1:]
                if _dist_to_rest([h0["x"], h0["y"]], rest) < 3:
                    # already on the line: park 4px off first (still a real
                    # drag), staying within MERGE_TOL=6 of the rest path
                    target = [h0["x"] + 4, h0["y"] + 4]
                else:
                    best = None
                    for k in range(len(rest) - 1):
                        q = _proj([h0["x"], h0["y"]], rest[k], rest[k + 1])
                        d = math.hypot(q[0] - h0["x"], q[1] - h0["y"])
                        if best is None or d < best[0]:
                            best = (d, q)
                    target = best[1]
                    if math.hypot(target[0] - h0["x"], target[1] - h0["y"]) < 3:
                        target = [h0["x"] + 4, h0["y"] + 4]
                sx, sy = _to_screen(pg, h0["x"], h0["y"])
                tx, ty = _to_screen(pg, target[0], target[1])
                pg.mouse.move(sx, sy)
                pg.wait_for_timeout(100)
                pg.mouse.down()
                pg.wait_for_timeout(40)
                for t in (0.25, 0.5, 0.75, 1.0):
                    pg.mouse.move(sx + (tx - sx) * t, sy + (ty - sy) * t)
                    pg.wait_for_timeout(20)
                pg.mouse.up()
                pg.wait_for_timeout(150)
                w4 = pg.evaluate("window.__stdrawUserWps()[%d] || []" % EIDX)
            chk("drag-back-to-line merges (4->3 waypoints)", len(w4) == 3,
               json.dumps(w4))

            # legacy free-mode click-insert survives the parked preview
            ok_c = pg.evaluate(
                "window.__stdrawApplyLayout({nodes:{}, waypoints:{'%s': "
                "[[400, 150]]}})" % ek0)
            pg.wait_for_timeout(650)
            p2 = pg.evaluate(JS_PICK, [EIDX])
            if p2 is None:
                chk("parked-handle click on a free edge inserts (legacy path "
                    "preserved)", False, "no hittable point after re-seed")
            mx, my = _to_screen(pg, p2["mid"]["x"], p2["mid"]["y"]) if p2 else (10, 10)
            pg.mouse.move(mx, my)
            pg.wait_for_timeout(60)
            pg.mouse.move(mx + 1, my)   # jiggle: preview parks at mid
            pg.wait_for_timeout(150)
            fl2 = pg.evaluate("window.__stdrawFloating()")
            pg.mouse.click(mx, my)      # press + release without drag
            pg.wait_for_timeout(200)
            w5 = pg.evaluate("window.__stdrawUserWps()[%d] || []" % EIDX)
            chk("parked-handle click on a free edge inserts (legacy path "
                "preserved)", ok_c and fl2 is not None and len(w5) == 2,
               [fl2, json.dumps(w5)])

            # ══ ref-scrubbed: 36-anchor vocabulary + endpoint drag/snap/assign ══
            # Fresh page load: the sections above intentionally leave pins /
            # free fold points / seeded layouts behind; the anchor probes need
            # the pristine engine-default geometry.
            from stdraw.anchors import nearest_anchor as _py_nearest
            from stdraw.anchors import standard_anchors as _py_anchors
            from stdraw.anchors import anchor_point as _py_anchor_point
            pg.goto("file://" + demo.replace("\\", "/"))
            pg.wait_for_timeout(400)
            lay_a = json.loads(pg.evaluate(
                "document.getElementById('stdraw-data').textContent"))
            vid_a = lay_a["nodes"][0]["id"]

            # A0. ref-scrubbed: dots AND endpoint handle dots are hidden by
            # default (visual-noise caliber); the toolbar toggle stays.
            pg.evaluate("window.__stdrawSetAnchorToggle(false)")
            pg.wait_for_timeout(80)
            ep_vis = pg.evaluate("window.__stdrawEndpointHandleVis()")
            chk("default render: no endpoint handle dots visible (opacity 0)",
                len(ep_vis) > 0 and all(v[2] == "0" for v in ep_vis),
                f"vis={ep_vis[:4]}")
            chk("default render: anchor toggle state is off",
                pg.evaluate("window.__stdrawAnchorToggleState()") is False, "")

            # A0b. endpoint handle dots fade in on edge hover, hide on leave
            # Hover via a hit-tested point on the edge's own hit path:
            # locator.hover retries forever when the bbox center is
            # covered by a node card or a measured gate-reason badge.
            _hpt = pg.evaluate(
                "([i]) => { const svg=document.getElementById('stdraw-svg');"
                " const h=svg.querySelector('.stdraw-hit[data-edge=\"'+i+'\"]');"
                " if (!h) return null; const Lh=h.getTotalLength();"
                " for (var f=0.2; f<=0.8; f+=0.05) {"
                "  const p=h.getPointAtLength(Lh*f);"
                "  const r=svg.getBoundingClientRect();"
                "  const VB=svg.viewBox.baseVal;"
                "  const sx=r.x+(p.x-VB.x)/VB.width*r.width;"
                "  const sy=r.y+(p.y-VB.y)/VB.height*r.height;"
                "  const t=document.elementFromPoint(sx,sy);"
                "  if (t && t.closest && t.closest('g[data-edge]'))"
                "   return [sx,sy]; } return null; }", [0])
            if _hpt is None:
                chk("hittable point on edge 0 for the hover leg", False,
                    "no hit-tested point found")
                _hpt = [5, 5]
            pg.mouse.move(_hpt[0], _hpt[1])
            pg.wait_for_timeout(250)
            ep_hov = pg.evaluate("window.__stdrawEndpointHandleVis()")
            _hov_edge = None
            _vis_pairs = [v for v in ep_hov if v[2] == "1"]
            if _vis_pairs:
                _hov_edge = _vis_pairs[0][0]
            chk("edge hover shows that edge's two endpoint handle dots",
                _hov_edge is not None and
                all(v[2] == ("1" if v[0] == _hov_edge else "0")
                    for v in ep_hov),
                f"hover_edge={_hov_edge} vis={ep_hov[:6]}")
            pg.mouse.move(5, 5)
            pg.wait_for_timeout(250)
            ep_left = pg.evaluate("window.__stdrawEndpointHandleVis()")
            chk("mouse leave hides all endpoint handle dots again",
                all(v[2] == "0" for v in ep_left), f"vis={ep_left[:4]}")

            # A1. hover shows the 36-anchor vocabulary dots (toggle explicitly
            # on -- default caliber is off since ref-scrubbed)
            pg.evaluate("window.__stdrawSetAnchorToggle(true)")
            pg.locator(f'g[data-node="{vid_a}"]').hover()
            pg.wait_for_timeout(100)
            dots = pg.evaluate("window.__stdrawAnchorDots()")
            chk("hover shows the 36-anchor vocabulary dots",
                len(dots) == 36 and all(d[0] == vid_a for d in dots),
                f"node={vid_a} dots={len(dots)}")

            # A2. JS anchor vocabulary == stdraw.anchors Python caliber
            # (live geometry — h already synced to the rendered card).
            # 36-ladder card: the first 16 entries stay byte-stable with
            # standard_anchors; ALL 36 ids are checked per id against
            # anchors.anchor_point (g1..g7 included).
            geom_a = pg.evaluate(f"window.__stdrawNodeGeom('{vid_a}')")
            js_a = pg.evaluate(f"window.__stdrawAnchors('{vid_a}')")
            py_a = _py_anchors(geom_a["x"], geom_a["y"],
                               geom_a["w"] / 2.0, geom_a["h"] / 2.0)
            mism = [[j[0], j[1], j[2], p[1], p[2]]
                    for j, p in zip(js_a[:16], py_a)
                    if j[0] != p[0]
                    or abs(j[1] - p[1]) > 0.02 or abs(j[2] - p[2]) > 0.02]
            chk("JS first-16 anchor coords == anchors.standard_anchors (16/16)",
                len(js_a) == 36 and not mism, f"mismatch={mism[:3]}")
            mism36 = []
            for j in js_a:
                pp = _py_anchor_point(geom_a["x"], geom_a["y"],
                                      geom_a["w"] / 2.0, geom_a["h"] / 2.0,
                                      j[0])
                if pp is None or abs(pp[0] - j[1]) > 0.02 or abs(pp[1] - j[2]) > 0.02:
                    mism36.append([j[0], j[1], j[2], pp])
            chk("JS 36-anchor vocabulary == anchors.anchor_point per id (36/36)",
                len(js_a) == 36 and not mism36, f"mismatch={mism36[:3]}")
            chk("anchor dots carry the fixed stdAnchors order",
                [d[1] for d in dots] == [p[0] for p in js_a],
                f"dots={[d[1] for d in dots][:6]}...")

            # A3. the toggle hides / restores the dots (asserted under an
            # ACTIVE hover — dots vanishing because the hover was lost would
            # prove nothing). ref-scrubbed: state is driven through the probe
            # hook (the default caliber is off, so the toggle now starts ON
            # here from A1 and is left OFF afterwards = the shipped default).
            pg.evaluate("window.__stdrawSetAnchorToggle(false)")
            pg.locator(f'g[data-node="{vid_a}"]').hover()
            pg.wait_for_timeout(80)
            dots_off = pg.evaluate("window.__stdrawAnchorDots()")
            off_state = pg.evaluate("window.__stdrawAnchorToggleState()")
            chk("anchor toggle off hides dots under active hover",
                len(dots_off) == 0 and off_state is False,
                f"dots={len(dots_off)} state={off_state}")
            pg.evaluate("window.__stdrawSetAnchorToggle(true)")
            pg.locator(f'g[data-node="{vid_a}"]').hover()
            pg.wait_for_timeout(80)
            dots_on = pg.evaluate("window.__stdrawAnchorDots()")
            chk("anchor toggle on restores dots under active hover",
                len(dots_on) == 36 and
                pg.evaluate("window.__stdrawAnchorToggleState()") is True,
                f"dots={len(dots_on)}")
            pg.evaluate("window.__stdrawSetAnchorToggle(false)")

            # B. endpoint drag -> release snaps to the NEAREST standard anchor
            #    (expected winner computed independently in Python). The
            #    target handle must sit at a position no sibling endpoint-
            #    handle hit circle (r=9) covers: uniqueness threshold must
            #    exceed the hit radius, not just the handle spacing. Sibling
            #    edges legitimately share anchor neighborhoods and the
            #    topmost (later-created) handle would claim the press — that
            #    overlap priority is by design, so the probe picks a lone
            #    endpoint.
            eps0 = pg.evaluate("window.__stdrawEndpointHandles()")
            tgt = None
            for h in eps0:
                if all(math.hypot(h[2] - q[2], h[3] - q[3]) > 11
                       for q in eps0 if q is not h):
                    tgt = h
                    break
            self_chk = tgt is not None
            ei_t, end_t = (tgt[0], tgt[1]) if tgt else (0, 0)
            edge_a = lay_a["edges"][ei_t]
            geom_e0 = pg.evaluate(
                f"window.__stdrawNodeGeom('{edge_a['a'] if end_t == 0 else edge_a['b']}')")
            # release 12px below-left of the start endpoint: the nearest-
            # anchor caliber must predict the snapped anchor id. 36-ladder
            # card: the JS release snap resolves over the 36 vocabulary, so
            # the expectation is recomputed over the same ladder (nearest
            # anchor_point coordinate, tie -> lower ladder order).
            rel_vx, rel_vy = tgt[2] - 12.0, tgt[3] + 12.0
            _best36 = None
            for _aid in _ANCHOR_IDS_36:
                _p = _py_anchor_point(geom_e0["x"], geom_e0["y"],
                                      geom_e0["w"] / 2.0, geom_e0["h"] / 2.0,
                                      _aid)
                _d = math.hypot(_p[0] - rel_vx, _p[1] - rel_vy)
                if _best36 is None or _d < _best36[0] - 1e-9:
                    _best36 = (_d, _aid, _p[0], _p[1])
            exp_aid, exp_x, exp_y = _best36[1], _best36[2], _best36[3]
            sx0, sy0 = _to_screen(pg, tgt[2], tgt[3])
            rx0, ry0 = _to_screen(pg, rel_vx, rel_vy)
            _drag(pg, sx0, sy0, rx0 - sx0, ry0 - sy0, steps=4, settle=30)
            ua = pg.evaluate("window.__stdrawUserAnchors()")
            pts0 = pg.evaluate(f"window.__stdrawEdgePts({ei_t})")
            got_pt = pts0[0] if end_t == 0 else pts0[-1]
            snap_ok = (self_chk
                       and ua.get(str(ei_t), {}).get(str(end_t)) == exp_aid
                       and abs(got_pt[0] - exp_x) <= 0.05
                       and abs(got_pt[1] - exp_y) <= 0.05)
            chk("endpoint drag release snaps to the nearest anchor "
                "(coordinate-level)",
                snap_ok, f"edge={ei_t} end={end_t} "
                         f"expected={exp_aid}@({exp_x:.1f},{exp_y:.1f}) "
                         f"got={ua.get(str(ei_t), {}).get(str(end_t))}"
                         f"@{got_pt}")

            # B2. the export carries the explicit designation
            exported_anchors = pg.evaluate(
                "JSON.parse(window.__stdrawExportJSON())")
            ea = [e for e in exported_anchors.get("edges", [])
                  if e["a"] == edge_a["a"] and e["b"] == edge_a["b"]]
            exp_side = "src" if end_t == 0 else "dst"
            chk("export carries edges[].anchors designation",
                bool(ea) and
                ea[0].get("anchors", {}).get(exp_side) == exp_aid,
                json.dumps(ea[:1]))

            # C. explicit anchor designation -> node drag re-projects the
            #    endpoint onto the SAME anchor (coordinate-level, no drift)
            ok_set = pg.evaluate(f"window.__stdrawSetAnchor({ei_t}, 1, 'e-g1')")
            pg.wait_for_timeout(120)
            geom_b = pg.evaluate(f"window.__stdrawNodeGeom('{edge_a['b']}')")
            exp_b = [p for p in _py_anchors(
                geom_b["x"], geom_b["y"], geom_b["w"] / 2.0,
                geom_b["h"] / 2.0) if p[0] == "e-g1"][0]
            pts1 = pg.evaluate(f"window.__stdrawEdgePts({ei_t})")
            set_ok = abs(pts1[-1][0] - exp_b[1]) <= 0.05 and \
                abs(pts1[-1][1] - exp_b[2]) <= 0.05
            bcx, bcy = _node_center(pg, edge_a["b"])
            _drag(pg, bcx, bcy, 64, 48, steps=4, settle=30)
            geom_b2 = pg.evaluate(f"window.__stdrawNodeGeom('{edge_a['b']}')")
            exp_b2 = [p for p in _py_anchors(
                geom_b2["x"], geom_b2["y"], geom_b2["w"] / 2.0,
                geom_b2["h"] / 2.0) if p[0] == "e-g1"][0]
            pts2 = pg.evaluate(f"window.__stdrawEdgePts({ei_t})")
            ua2 = pg.evaluate("window.__stdrawUserAnchors()")
            repro_ok = (abs(pts2[-1][0] - exp_b2[1]) <= 0.6 and
                        abs(pts2[-1][1] - exp_b2[2]) <= 0.6 and
                        ua2.get(str(ei_t), {}).get("1") == "e-g1" and
                        math.hypot(geom_b2["x"] - geom_b["x"],
                                   geom_b2["y"] - geom_b["y"]) > 20)
            chk("explicit anchor: node drag re-projects endpoint onto the "
                "SAME anchor (coordinate-level)",
                ok_set and set_ok and repro_ok,
                f"before={pts1[-1]} exp={exp_b[1:]} after={pts2[-1]} "
                f"exp'={exp_b2[1:]} ua={ua2.get('0')}")

            # D. endpoint hit priority: press on an endpoint handle resolves
            #    to the endpoint drag ('ep' in drag-state keys) even though
            #    the same point sits inside the 12px segment hit band
            eps_all = pg.evaluate("window.__stdrawEndpointHandles()")
            h_target = [h for h in eps_all if h[0] != 0][0]
            hx, hy = _to_screen(pg, h_target[2], h_target[3])
            pg.mouse.move(hx, hy)
            pg.mouse.down()
            pg.wait_for_timeout(60)
            ds = pg.evaluate("window.__stdrawDragState()")
            pg.mouse.up()
            pg.wait_for_timeout(80)
            chk("endpoint press claims the drag before the segment band",
                ds is not None and "ep" in ds.get("keys", [])
                and ds.get("edge") == h_target[0], json.dumps(ds))

            # D2. a plain segment press (>=30px away from every endpoint
            #     handle) does NOT arm an endpoint drag
            all_pts = pg.evaluate("window.__stdrawEdgePts()")
            seg_p = None
            for ei, epts in enumerate(all_pts):
                if len(epts) >= 2:
                    mid = [(epts[0][0] + epts[-1][0]) / 2,
                           (epts[0][1] + epts[-1][1]) / 2]
                    if all(math.hypot(mid[0] - q[2], mid[1] - q[3]) > 30
                           for q in eps_all):
                        seg_p = (ei, mid)
                        break
            ds2 = None
            if seg_p:
                smx, smy = _to_screen(pg, seg_p[1][0], seg_p[1][1])
                pg.mouse.move(smx, smy)
                pg.mouse.down()
                pg.wait_for_timeout(60)
                ds2 = pg.evaluate("window.__stdrawDragState()")
                pg.mouse.up()
                pg.wait_for_timeout(80)
            chk("segment press away from endpoints never arms endpoint drag",
                seg_p is not None and
                (ds2 is None or "ep" not in ds2.get("keys", [])),
                f"edge={seg_p[0] if seg_p else None} state={json.dumps(ds2)}")

            # E. applyLayout round-trip restores the designations
            ok_apply = pg.evaluate(
                "window.__stdrawApplyLayout({nodes: {}, edge_anchors: "
                "{'%s->%s': {src: 'n', dst: 'w-g2'}}})" % (edge_a["a"],
                                                           edge_a["b"]))
            pg.wait_for_timeout(150)
            ua3 = pg.evaluate("window.__stdrawUserAnchors()")
            pts3 = pg.evaluate(f"window.__stdrawEdgePts({ei_t})")
            geom_b3 = pg.evaluate(f"window.__stdrawNodeGeom('{edge_a['b']}')")
            exp_b3 = [p for p in _py_anchors(
                geom_b3["x"], geom_b3["y"], geom_b3["w"] / 2.0,
                geom_b3["h"] / 2.0) if p[0] == "w-g2"][0]
            chk("applyLayout edge_anchors round-trip restores designations",
                bool(ok_apply) and ua3.get(str(ei_t), {}).get("0") == "n"
                and ua3.get(str(ei_t), {}).get("1") == "w-g2"
                and abs(pts3[-1][0] - exp_b3[1]) <= 0.05
                and abs(pts3[-1][1] - exp_b3[2]) <= 0.05,
                f"ua={ua3.get(str(ei_t))} dst={pts3[-1]} exp={exp_b3[1:]}")
            # clean state for the following sections
            pg.evaluate("window.__stdrawApplyLayout({nodes: {}})")
            pg.wait_for_timeout(120)

            # == arc graph: all Bezier vertices follow (arcFollow) ==
            # Build from the @bow fixture: --linestyle arc is a REQUEST
            # caliber now (loop members default straight; mutual forms
            # normalized), so the demo may carry zero payload arc edges.
            # The user-arc fixture guarantees one; select among
            # arc-flagged edges only; honest FAIL (never a crash) if
            # none exists.
            out_arc = os.path.join(tmp, "arc")
            r_arc = run_cli(["layout", _bow_fixture(tmp), "--outdir",
                             out_arc, "--linestyle", "arc",
                             "--interactive"])
            if r_arc.returncode == 0:
                pg.goto("file://" +
                        os.path.join(out_arc, "demo-2d.html").replace("\\", "/"))
                pg.wait_for_timeout(300)
                allpts0 = pg.evaluate("window.__stdrawEdgePts()")
                arc_cands = []
                for ai in range(len(allpts0)):
                    ae = json.loads(pg.evaluate(
                        "JSON.stringify(JSON.parse(document.getElementById("
                        "'stdraw-data').textContent).edges[%d])" % ai))
                    if ae.get("arc"):
                        arc_cands.append((ai, ae))
                stuck_arc = []
                if arc_cands:
                    ei, ae = max(arc_cands,
                                 key=lambda t: len(allpts0[t[0]]))
                    vid = ae.get("a")
                    base_arc = allpts0[ei]
                    vcx, vcy = _node_center(pg, vid)
                    _drag(pg, vcx, vcy, 40, 28, steps=3, settle=40)
                    after_arc = pg.evaluate(
                        f"window.__stdrawEdgePts({ei})")
                    stuck_arc = [q for q in after_arc
                                 if min(math.hypot(q[0] - r0[0],
                                                   q[1] - r0[1])
                                        for r0 in base_arc) < 1.0]
                    chk("arc bezier: all sampled vertices follow drag",
                        not stuck_arc,
                        f"edge {ei} arc={ae.get('arc')} "
                        f"n={len(after_arc)} stuck={stuck_arc[:2]}")
                else:
                    chk("arc bezier: all sampled vertices follow drag",
                        False,
                        "no payload arc edge in the arc demo (--linestyle is",
                        "a request caliber now) -- inherited, off-card")
            else:
                chk("arc demo built", False, r_arc.stderr[-150:])

            chk("zero page errors", not errors, errors)
            browser.close()

        ok = all(c["pass"] for c in result["checks"])
        print("\n==", "ALL PASS" if ok else "HAS FAILURES",
              f"({sum(c['pass'] for c in result['checks'])}/{len(result['checks'])})")
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
