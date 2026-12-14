#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""36-ladder interactive-layer probe (card: anchor vocabulary 16->36 + fan
endpoint legalization, ADR-0018 alignment).

Acceptance chain, on real demo-2d pages (headless Chromium/Edge):

  A. initial identity: after load, every edge's rendered endpoints equal the
     engine layout.json / stdraw-data payload endpoints EXACTLY (no
     interaction, zero drift). This proves the fan-endpoint legalization
     caliber: loading a figure never force-snaps endpoints onto the
     16/36-vocabulary.
  B. fan endpoints off-vocabulary at load (i10-style figures): the engine's
     auto fan_spread endpoints sit OUTSIDE the 36-slot vocabulary (>0.75px)
     before any interaction.
  C. ladder audit: JS stdAnchors(v) == stdraw.anchors per id (36/36 via
     anchor_point; first 16 also == standard_anchors order+coords).
  D. manual designation over the ladder with REAL pointer events on the
     widest fan node: endpoint-drag release onto a slot (nearest-anchor snap
     records the exact slot id) for g1/g5/g7, click-to-assign hit-chain leg,
     and a setAnchor final enforcement for g3 (whose coordinates coincide
     with the side midpoint, so a drag release resolves the tie to the
     midpoint id by design — same as the legacy 16-set caliber).
     Click-to-assign resolution rule (interactive layer, 2026-12-13
     rework): among the anchors within ANCHOR_CLICK_TOL (10px) of the
     press the NEAREST one wins (tie -> lower ANCHOR_IDS index, so the
     g3 coordinates still resolve to the midpoint id). The probe predicts
     exactly that nearest-within-tolerance id, asserts every pressed slot
     records its own id (real-pointer hit chain over inner g-slots), and
     reports the model-based clickability rate over the 36-slot ladder.
  E. separation + ledger/export: the four fan endpoints land exactly on
     four distinct slot coordinates; edges[].anchors carries the ids.
  F. replay closure: the exported manual layout feeds the CLI
     --from-layout; designated endpoints reproduce on the replayed page's
     own geometry and their ids are carried in layout.json anchor_ids
     (full-figure byte identity requires the engine fan_spread ladder
     drop = method A, out of scope on this card by owner ruling).
  G. 200% zoom leg (first graph only): document zoom = 2, one slot assigned
     by a real pointer click with getScreenCTM-based coordinates; the hit
     resolves to exactly the pressed (nearest-within-tolerance) ladder id
     (scale-invariant).

Usage:
  python tests/probe_anchor_ladder36.py [outdir ...]

  Each outdir (optional) must contain demo-2d.html + layout.json + graph.cld;
  default = freshly built random-n10 i10 / i12 / i15 from benchmarks/corpus.

Exit codes: 0 = all pass, 1 = failures, 2 = skip (playwright unavailable).
"""
import json
import math
import os
import subprocess
import sys
import tempfile

try:
    from playwright.sync_api import sync_playwright
except Exception:
    print("SKIP  probe_anchor_ladder36: playwright unavailable (optional layer)")
    sys.exit(2)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
CORPUS = os.path.join(ROOT, "benchmarks", "corpus", "random")
DEFAULT_GRAPHS = ["random-n10-i10", "random-n10-i12", "random-n10-i15"]
SLOTS = ["g1", "g3", "g5", "g7"]
DRAG_SLOTS = ["g1", "g5", "g7"]          # unique coordinates (g3 == midpoint)
ANCHOR_CLICK_TOL = 10.0
# Real-pointer click-to-assign slots for the D0 hit chain: deep inner slots
# (g4/g6) that the retired first-in-order resolution could never reach, plus
# g1/g7 near the corners. g5 is covered by the G 200% zoom leg.
CLICK_SLOTS = ["g1", "g4", "g6", "g7"]

# Replay drop accounting (rewritten 2026-12-13, round 2, per the
# reviewer's independent measurement on the delivered tree): a
# --from-layout designation drop is NOT a defect when the engine's H hard
# gate rejects the route (the designated anchor would press the node's OWN
# box; docs section 21.4 row 0.1 "anchor-rejected" fallback, measured:
# isolated src=e-g1 drops on 7/16 i10 edges -- geometry, not edges).
# Such reverts are ACCOUNTED in certificate.from_layout.manual_fallback
# (edge + reason + user_anchors); the stderr channel does not print them
# and layout.json anchor_ids omit reverted ends -- both by design, not
# silence. The F2 tripwire below therefore checks the LEDGER, not slot
# signatures: every drop must have a manual_fallback record for the same
# edge carrying the dropped user_anchors; an unaccounted drop is a real
# engine defect (follow-up card spawned).

# JS ANCHOR_IDS order mirror (legacy 16 first, then g3..g7 per side)
LADDER_36 = ("n", "e", "s", "w", "ne", "se", "sw", "nw",
             "n-g1", "n-g2", "e-g1", "e-g2", "s-g1", "s-g2", "w-g1", "w-g2",
             "n-g3", "n-g4", "n-g5", "n-g6", "n-g7",
             "e-g3", "e-g4", "e-g5", "e-g6", "e-g7",
             "s-g3", "s-g4", "s-g5", "s-g6", "s-g7",
             "w-g3", "w-g4", "w-g5", "w-g6", "w-g7")


def _pin_local_stdraw():
    """Same-tree self-check (mirror of probe_interactive): force imports from
    this tree, never the site-packages editable install."""
    if not os.path.isfile(os.path.join(ROOT, "stdraw", "__init__.py")):
        print("SKIP  probe_anchor_ladder36: stdraw package not in this tree")
        sys.exit(2)
    for f in [m for m in sys.meta_path
              if "__editable__" in str(getattr(m, "__module__", ""))]:
        sys.meta_path.remove(f)
    for m in list(sys.modules):
        if m == "stdraw" or m.startswith("stdraw."):
            del sys.modules[m]
    sys.path.insert(0, ROOT)
    import stdraw  # noqa: F401
    if os.path.realpath(os.path.dirname(stdraw.__file__)) != \
            os.path.realpath(os.path.join(ROOT, "stdraw")):
        print("SKIP  probe_anchor_ladder36: stdraw not loaded from this tree")
        sys.exit(2)


_pin_local_stdraw()

from stdraw.anchors import anchor_point as _py_anchor_point          # noqa: E402
from stdraw.anchors import standard_anchors as _py_std_anchors       # noqa: E402

result = {"checks": []}


def chk(name, ok, detail=""):
    result["checks"].append({"check": name, "pass": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + "  " + str(detail)[:220])


def run_cli(args):
    return subprocess.run([PY, "-m", "stdraw"] + args,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)


def r6(v):
    return round(v + 0.0, 6)


def py_anchor(geom, aid):
    return _py_anchor_point(geom["x"], geom["y"], geom["w"] / 2.0,
                            geom["h"] / 2.0, aid)


def js_to_screen(pg, vx, vy):
    """viewBox -> screen px via the LIVE getScreenCTM (zoom-safe)."""
    return pg.evaluate(
        "([vx,vy]) => { const s=document.getElementById('stdraw-svg');"
        " const m=s.getScreenCTM(); const p=new DOMPoint(vx,vy).matrixTransform(m);"
        " return [p.x, p.y]; }", [vx, vy])


def payload_of(demo_path):
    html = open(demo_path, encoding="utf-8").read()
    blob = html.split('<script id="stdraw-data" type="application/json">')[1] \
               .split("</script>")[0].replace("<\\/", "</")
    return json.loads(blob)


def endpoints_dump(pts_list):
    """Byte-identical metric: 6-decimal JSON dump of per-edge [first,last].

    pts_list: per-edge list of [first_pt, last_pt] (each pt = [x, y]).
    """
    return json.dumps([[[r6(q[0]), r6(q[1])] for q in pair]
                       for pair in pts_list], separators=(",", ":"))


def drag(pg, sx, sy, tx, ty, steps=5, settle=30):
    pg.mouse.move(sx, sy)
    pg.mouse.down()
    for k in range(1, steps + 1):
        pg.mouse.move(sx + (tx - sx) * k / steps, sy + (ty - sy) * k / steps,
                      steps=1)
        pg.wait_for_timeout(settle)
    pg.mouse.up()
    pg.wait_for_timeout(150)


def find_fan(payload, nodes_geom):
    """Find the fan apex node: the box with the most incident edges (tie ->
    payload order). Returns (vid, side, [(edge_idx, end), ...]) where side is
    the side line (inset-caliber x=cx-a+3 style NOT required: strict 1.5px
    membership) holding the most endpoints; ties resolve w, e, n, s (the
    card names N06.w, which on the current main i10 layout holds 2 of the 4
    incident endpoints exactly, the other 2 on the south line)."""
    counts = {}
    order = []
    for i, e in enumerate(payload["edges"]):
        for end, v in ((0, e["a"]), (1, e["b"])):
            if v not in counts:
                counts[v] = 0
                order.append(v)
            counts[v] += 1
    if not counts:
        return None
    vid = max(order, key=lambda v: counts[v])
    g = nodes_geom[vid]
    a, b = g["w"] / 2.0, g["h"] / 2.0
    side_hits = {}
    for side, line, horiz in (("w", g["x"] - a, True), ("e", g["x"] + a, True),
                              ("n", g["y"] - b, False), ("s", g["y"] + b, False)):
        hits = []
        for i, e in enumerate(payload["edges"]):
            for end, p in ((0, e["pts"][0]), (1, e["pts"][-1])):
                v = e["a"] if end == 0 else e["b"]
                if v != vid:
                    continue
                d = abs(p[0] - line) if horiz else abs(p[1] - line)
                if d <= 1.5:
                    hits.append((i, end))
        side_hits[side] = hits
    side = max(["w", "e", "n", "s"], key=lambda s: len(side_hits[s]))
    incident = []
    for i, e in enumerate(payload["edges"]):
        for end, v in ((0, e["a"]), (1, e["b"])):
            if v == vid:
                incident.append((i, end))
    return vid, side, incident


def main():
    tmp = tempfile.mkdtemp(prefix="stdraw-ladder36-")
    browser = None
    srcs = []
    try:
        if len(sys.argv) > 1:
            srcs = [os.path.abspath(a) for a in sys.argv[1:]]
        else:
            for name in DEFAULT_GRAPHS:
                out = os.path.join(tmp, name)
                r = run_cli(["layout", os.path.join(CORPUS, name + ".cld"),
                             "--outdir", out, "--interactive"])
                if r.returncode not in (0, 1):
                    print("FAIL self-built demo failed for %s: %s"
                          % (name, r.stderr[-300:]))
                    return 1
                srcs.append(out)

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="msedge", headless=True)
            except Exception:
                browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1600, "height": 1500})
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))

            replay_evidence = None
            for gi, src in enumerate(srcs):
                gname = os.path.basename(src.rstrip("/\\"))
                demo = os.path.join(src, "demo-2d.html")
                payload = payload_of(demo)
                vid_of = [n["id"] for n in payload["nodes"]]

                # ── A. initial identity (engine endpoints, zero drift) ──
                pg.goto("file://" + demo.replace("\\", "/"))
                pg.wait_for_timeout(300)
                js_pts = pg.evaluate("window.__stdrawEdgePts()")
                exp_endpoints = [[e["pts"][0], e["pts"][-1]]
                                 for e in payload["edges"]]
                got_endpoints = [[pp[0], pp[-1]] for pp in js_pts]
                a_ok = (endpoints_dump(got_endpoints)
                        == endpoints_dump(exp_endpoints))
                chk("[%s] A initial identity: rendered endpoints == engine "
                    "layout endpoints (byte-identical)" % gname, a_ok,
                    "" if a_ok else "got=%s exp=%s" % (
                        endpoints_dump(got_endpoints)[:160],
                        endpoints_dump(exp_endpoints)[:160]))

                # ── B. fan endpoints off-vocabulary at load ──
                nodes_geom = {v: pg.evaluate(
                    f"window.__stdrawNodeGeom('{v}')") for v in vid_of}
                off = 0
                off_detail = []
                for i, e in enumerate(payload["edges"]):
                    for end, pt in ((0, e["pts"][0]), (1, e["pts"][-1])):
                        v = e["a"] if end == 0 else e["b"]
                        g = nodes_geom[v]
                        dmin = min(math.hypot(pt[0] - ax, pt[1] - ay)
                                   for aid in LADDER_36
                                   for ax, ay in [py_anchor(g, aid)])
                        if dmin > 0.75:
                            off += 1
                            off_detail.append([i, end, v, round(dmin, 2)])
                chk("[%s] B load keeps engine fan endpoints OFF the 36-slot "
                    "vocabulary (no force-snap)" % gname,
                    off > 0 if gname.endswith("i10") else True,
                    "off=%d worst=%s"
                    % (off, sorted(off_detail, key=lambda x: -x[3])[:3]))

                # ── C. ladder audit (live geometry vs Python per id) ──
                vid_c = vid_of[0]
                js_a = pg.evaluate(f"window.__stdrawAnchors('{vid_c}')")
                geom_c = nodes_geom[vid_c]
                py16 = _py_std_anchors(geom_c["x"], geom_c["y"],
                                       geom_c["w"] / 2.0, geom_c["h"] / 2.0)
                mism16 = [1 for j, q in zip(js_a[:16], py16)
                          if j[0] != q[0] or abs(j[1] - q[1]) > 0.02
                          or abs(j[2] - q[2]) > 0.02]
                mism36 = []
                for j in js_a:
                    pp = py_anchor(geom_c, j[0])
                    if pp is None or abs(pp[0] - j[1]) > 0.02 \
                            or abs(pp[1] - j[2]) > 0.02:
                        mism36.append([j[0], pp])
                c_ok = (len(js_a) == 36 and not mism16 and not mism36)
                chk("[%s] C JS 36-anchor vocabulary == anchors.anchor_point "
                    "per id (36/36, first-16 byte-stable)" % gname, c_ok,
                    f"node={vid_c} n={len(js_a)} mism16={len(mism16)} "
                    f"mism36={mism36[:2]}")

                # ── D. manual designation via REAL pointer events ──
                fan = find_fan(payload, nodes_geom)
                if fan is None:
                    chk("[%s] D fan apex node found" % gname, False, "none")
                    continue
                vid_f, side, incident = fan
                anchors_js = {pp[0]: [pp[1], pp[2]] for pp in pg.evaluate(
                    f"window.__stdrawAnchors('{vid_f}')")}
                live_pts = pg.evaluate("window.__stdrawEdgePts()")
                end_pos = {}
                for (i, end) in incident:
                    pts = live_pts[i]
                    end_pos[(i, end)] = pts[0] if end == 0 else pts[-1]
                # greedy pairing: nearest free endpoint per slot
                pairing = {}
                used = set()
                for slot in SLOTS:
                    aid = side + "-" + slot
                    coord = anchors_js[aid]
                    cand = sorted(
                        ((math.hypot(coord[0] - p[0], coord[1] - p[1]), k)
                         for k, p in end_pos.items() if k not in used),
                        key=lambda t: t[0])
                    if cand:
                        pairing[aid] = cand[0][1]
                        used.add(cand[0][1])
                chk("[%s] D fan apex %s.%s: greedy pairing of %d incident "
                    "ends to %s distinct" % (gname, vid_f, side,
                                             len(incident), SLOTS),
                    len(pairing) == 4 and len(set(pairing.values())) == 4,
                    json.dumps({"%s->e%d.end%d" % (k, v[0], v[1]):
                                None for k, v in pairing.items()}))

                def ep_handle_screen(i, end):
                    pts = pg.evaluate(f"window.__stdrawEdgePts({i})")
                    p = pts[0] if end == 0 else pts[-1]
                    return js_to_screen(pg, p[0], p[1])

                # D0. click-to-assign hit-chain legs (100% zoom): real-pointer
                # presses at inner slot dots. Resolution model (mirrored from
                # the interactive layer, 2026-12-13 rework): the NEAREST
                # anchor within 10px wins, tie -> lower ANCHOR_IDS index.
                # The press may be claimed EITHER by the endpoint-handle hit
                # circle (fan endpoints hug the dots on a fan side -> release
                # snap) OR by the dot click-to-assign -- both channels must
                # record the PRESSED slot id.
                def _pred_res(order, px_, py_):
                    rid_, rd_ = None, None
                    for a_ in order:
                        dd_ = math.hypot(a_[1] - px_, a_[2] - py_)
                        if dd_ <= ANCHOR_CLICK_TOL and (rd_ is None
                                                        or dd_ < rd_ - 1e-9):
                            rid_, rd_ = a_[0], dd_
                    return rid_

                geom_f = pg.evaluate(f"window.__stdrawNodeGeom('{vid_f}')")
                anchors_py_order = []
                for aid in LADDER_36:
                    pp = _py_anchor_point(geom_f["x"], geom_f["y"],
                                          geom_f["w"] / 2.0, geom_f["h"] / 2.0,
                                          aid)
                    anchors_py_order.append([aid, pp[0], pp[1]])
                # model clickability: a slot is individually clickable iff
                # the nearest-within-tol resolution of its own coordinates
                # is its own id. Only the g3 slots (coords == side midpoint)
                # resolve to the midpoint id instead.
                clickable = [a[0] for a in anchors_py_order
                             if _pred_res(anchors_py_order, a[1], a[2]) == a[0]]
                expect_clickable = sorted(a for a in LADDER_36
                                          if not a.endswith("-g3"))
                chk("[%s] D0 model: %d/36 slots resolve to their own id "
                    "(only the g3==midpoint ties resolve to the midpoint)"
                    % (gname, len(clickable)),
                    sorted(clickable) == expect_clickable,
                    "not-self=%s" % sorted(set(LADDER_36) - set(clickable)))
                pg.evaluate("window.__stdrawSetAnchorToggle(true)")
                pg.locator(f'g[data-node="{vid_f}"]').hover()
                pg.wait_for_timeout(120)
                dots = pg.evaluate("window.__stdrawAnchorDots()")
                chk("[%s] D0 hover shows 36 anchor dots" % gname,
                    len(dots) == 36, f"dots={len(dots)}")
                pressed_log = []
                for slot_id in CLICK_SLOTS:
                    aid_click = side + "-" + slot_id
                    coord_click = anchors_js[aid_click]
                    ua_before = pg.evaluate("window.__stdrawUserAnchors()")
                    sx, sy = js_to_screen(pg, coord_click[0], coord_click[1])
                    pg.mouse.move(sx, sy)
                    pg.wait_for_timeout(60)
                    pg.mouse.down()
                    pg.wait_for_timeout(60)
                    pg.mouse.up()
                    pg.wait_for_timeout(150)
                    ua_after = pg.evaluate("window.__stdrawUserAnchors()")
                    changed = [v for k, rec in ua_after.items()
                               for k2, v in rec.items()
                               if ua_before.get(k, {}).get(k2) != v]
                    got_click = changed[0] if len(changed) == 1 else None
                    pressed_log.append([aid_click, got_click,
                                        got_click == aid_click])
                hit_cnt = sum(1 for _, _, hit in pressed_log if hit)
                chk("[%s] D0 real-pointer presses record the PRESSED slot "
                    "(nearest-wins, %d/%d inner slots incl. deep g4/g6 that "
                    "the retired first-in-order rule could not reach)"
                    % (gname, hit_cnt, len(CLICK_SLOTS)),
                    hit_cnt == len(CLICK_SLOTS), json.dumps(pressed_log))
                pg.evaluate("window.__stdrawSetAnchorToggle(false)")
                # reload: D0 pinned fan endpoints onto ladder slots; the
                # designation/separation/replay legs below must start from
                # the pristine engine state (same initial state => the
                # greedy pairing computed above stays valid).
                pg.goto("file://" + demo.replace("\\", "/"))
                pg.wait_for_timeout(300)

                # D1. endpoint-drag release onto exact slot coordinates
                # (real pointer chain: the nearest-anchor snap records the
                # exact slot id) for the uniquely-coordinated slots.
                for slot in DRAG_SLOTS:
                    aid = side + "-" + slot
                    i, end = pairing[aid]
                    coord = anchors_js[aid]
                    hsx, hsy = ep_handle_screen(i, end)
                    tx, ty = js_to_screen(pg, coord[0], coord[1])
                    drag(pg, hsx, hsy, tx, ty)
                    ua = pg.evaluate("window.__stdrawUserAnchors()")
                    got = ua.get(str(i), {}).get(str(end))
                    pts_d = pg.evaluate(f"window.__stdrawEdgePts({i})")
                    got_pt = pts_d[0] if end == 0 else pts_d[-1]
                    ok_d = (got == aid
                            and abs(got_pt[0] - coord[0]) <= 0.05
                            and abs(got_pt[1] - coord[1]) <= 0.05)
                    chk("[%s] D1 endpoint drag -> release snaps to %s "
                        "(real pointer, ledger + coords)" % (gname, aid),
                        ok_d, f"got={got} pt={got_pt} slot={coord}")

                # D2. final enforcement for g3 (coords == side midpoint; a
                # drag release there resolves the tie to the midpoint id by
                # design, so the explicit designation goes through the
                # same programmatic channel endpoint-drag/applyLayout use).
                aid_g3 = side + "-g3"
                i3, end3 = pairing[aid_g3]
                ok_set = pg.evaluate(
                    f"window.__stdrawSetAnchor({i3}, {end3}, '{aid_g3}')")
                pg.wait_for_timeout(150)
                ua = pg.evaluate("window.__stdrawUserAnchors()")
                got_g3 = ua.get(str(i3), {}).get(str(end3))
                chk("[%s] D2 explicit designation %s recorded (setAnchor "
                    "channel)" % (gname, aid_g3),
                    bool(ok_set) and got_g3 == aid_g3, f"got={got_g3}")

                # ── E. separation + export ledger ──
                pts_e = pg.evaluate("window.__stdrawEdgePts()")
                sep_ok, e_detail, coords_used = True, [], []
                for aid, (i, end) in pairing.items():
                    gl = pg.evaluate(f"window.__stdrawNodeGeom('{vid_f}')")
                    exp = _py_anchor_point(gl["x"], gl["y"], gl["w"] / 2.0,
                                           gl["h"] / 2.0, aid)
                    got = pts_e[i][0] if end == 0 else pts_e[i][-1]
                    hit = (abs(got[0] - exp[0]) <= 0.05
                           and abs(got[1] - exp[1]) <= 0.05)
                    sep_ok = sep_ok and hit
                    coords_used.append(tuple(exp))
                    e_detail.append([aid, "e%d.end%d" % (i, end), hit])
                sep_ok = sep_ok and len(set(coords_used)) == 4
                chk("[%s] E four fan endpoints land on four DISTINCT ladder "
                    "slots (%s separation)" % (gname, "/".join(SLOTS)),
                    sep_ok, json.dumps(e_detail))
                exported = pg.evaluate(
                    "JSON.parse(window.__stdrawExportJSON())")
                exp_map = {(e["a"], e["b"]): e.get("anchors", {})
                           for e in exported.get("edges", [])}
                led_ok = True
                led_detail = {}
                for aid, (i, end) in pairing.items():
                    e0 = payload["edges"][i]
                    key = (e0["a"], e0["b"])
                    side_key = "src" if end == 0 else "dst"
                    ok_k = exp_map.get(key, {}).get(side_key) == aid
                    led_ok = led_ok and ok_k
                    led_detail["%s->%s.%s" % (key[0], key[1], side_key)] = \
                        exp_map.get(key, {}).get(side_key)
                chk("[%s] E export carries edges[].anchors ladder ids"
                    % gname, led_ok, json.dumps(led_detail))

                # preview endpoints snapshot for the replay comparison
                preview_dump = endpoints_dump(
                    [[p[0], p[-1]] for p in pts_e])

                # ── F. replay closure via CLI --from-layout ──
                # Caliber note (36-ladder card): the manual-layout channel
                # recomputes routes from nodes + explicit anchors, and the
                # engine's anchor_snap pass snaps UNdesignated endpoints onto
                # the ladder (observed: "26 endpoints snapped" on i10) -- the
                # preview channel instead preserves engine fan positions
                # until interaction (method B: engine untouched).
                # Byte-identity therefore holds for the DESIGNATED endpoints
                # (the user intent channel); full-figure byte-identity is
                # method A scope (owner ruling: not this card).
                mp = os.path.join(tmp, gname + "-manual.json")
                with open(mp, "w", encoding="utf-8") as f:
                    json.dump(exported, f, ensure_ascii=False)
                out_r = os.path.join(tmp, gname + "-replay")
                r = run_cli(["layout", os.path.join(src, "graph.cld"),
                             "--outdir", out_r, "--from-layout", mp,
                             "--interactive"])
                combined_out = (r.stdout or "") + "\n" + (r.stderr or "")
                snap_lines = [ln for ln in combined_out.splitlines()
                              if "anchor_snap" in ln]
                if r.returncode not in (0, 1):
                    chk("[%s] F CLI --from-layout replay ran" % gname, False,
                        r.stderr[-200:])
                else:
                    demo_r = os.path.join(out_r, "demo-2d.html")
                    pay_r = payload_of(demo_r)
                    lay_r = json.load(open(os.path.join(out_r, "layout.json"),
                                           encoding="utf-8"))
                    ids_r = {(e["a"], e["b"]): e.get("anchor_ids") or {}
                             for e in lay_r["edges"]}
                    # accepted = designations the engine channel carried
                    dropped, accepted = [], []
                    for aid, (i, end) in pairing.items():
                        e0 = payload["edges"][i]
                        key = (e0["a"], e0["b"])
                        end_key = "src" if end == 0 else "dst"
                        got_ids = ids_r.get(key) or {}
                        if got_ids.get(end_key) == aid:
                            accepted.append((aid, i, end, key, end_key))
                        else:
                            dropped.append([aid, "%s->%s.%s"
                                            % (key[0], key[1], end_key)])
                    # replayed page: designated endpoints sit on the SAME
                    # slot coordinates of the replayed page's own geometry
                    pg.goto("file://" + demo_r.replace("\\", "/"))
                    pg.wait_for_timeout(300)
                    acc_ok, acc_detail = True, []
                    for aid, i, end, key, end_key in accepted:
                        e_r = next(e1 for e1 in pay_r["edges"]
                                   if e1["a"] == key[0] and e1["b"] == key[1])
                        pe = e_r["pts"][0] if end == 0 else e_r["pts"][-1]
                        vn = key[0] if end == 0 else key[1]
                        gl = pg.evaluate(f"window.__stdrawNodeGeom('{vn}')")
                        exp = _py_anchor_point(gl["x"], gl["y"],
                                               gl["w"] / 2.0, gl["h"] / 2.0,
                                               aid)
                        ok_a = (abs(pe[0] - exp[0]) <= 0.05
                                and abs(pe[1] - exp[1]) <= 0.05)
                        acc_ok = acc_ok and ok_a
                        acc_detail.append([aid, ok_a])
                    chk("[%s] F1 replay reproduces %d/%d designations "
                        "(acceptance rate %d/%d): anchor_ids carried + "
                        "endpoints exactly on the designated slots"
                        % (gname, len(accepted), len(pairing),
                           len(accepted), len(pairing)),
                        acc_ok and bool(accepted), json.dumps(acc_detail))
                    print("F1 acceptance rate [%s]: %d/%d designations "
                          "carried by the replay channel"
                          % (gname, len(accepted), len(pairing)))
                    # F2 fallback-ledger tripwire (rewritten 2026-12-13
                    # round 2 per the reviewer's independent measurement
                    # on the delivered tree bc39878; the round-1 slot
                    # signatures -- edge-specific N00->N02, outer-slot
                    # competition -- were both falsified: an isolated
                    # src=e-g1 drops on 7/16 i10 edges (geometry, not
                    # edges), and outer slots carry fine under same-side
                    # competition. Real mechanism: a designation whose
                    # route would press the node's OWN box violates the H
                    # hard gate; the engine reverts that edge to engine
                    # delivery per docs section 21.4 row 0.1 and ACCOUNTS
                    # for it in certificate.from_layout.manual_fallback
                    # (edge + reason + user_anchors). stderr does not
                    # print fallbacks and anchor_ids omit reverted ends --
                    # both by design, not silence. Tripwire = the ledger:
                    # every drop must have a manual_fallback record for
                    # the same edge carrying the dropped user_anchors; an
                    # unaccounted drop is a real engine defect. If an
                    # engine fix lands, the drops disappear and F1
                    # already covers full acceptance.)
                    with open(os.path.join(out_r, "certificate.json"),
                              encoding="utf-8") as f:
                        cert_r = json.load(f)
                    fb = (cert_r.get("from_layout") or {}).get(
                        "manual_fallback") or []
                    fb_map = {}
                    for rec in fb:
                        fb_map.setdefault(
                            tuple(str(rec.get("edge", "")).split("->")),
                            []).append(rec)
                    bad_drops = []
                    for aid, tag in dropped:
                        ekey = tuple(tag.rsplit(".", 1)[0].split("->"))
                        endk = tag.rsplit(".", 1)[-1]
                        hit = any((rec.get("user_anchors") or {}).get(endk)
                                  == aid for rec in fb_map.get(ekey, []))
                        if not hit:
                            bad_drops.append([aid, tag])
                    chk("[%s] F2 every designation drop is accounted in "
                        "certificate.from_layout.manual_fallback (same "
                        "edge + the dropped user_anchors; H hard-gate "
                        "box-press reverts are by-design); an "
                        "unaccounted drop is a real defect" % gname,
                        not bad_drops,
                        "dropped=%s bad_drops=%s fallback_edges=%s"
                        % (json.dumps(dropped), json.dumps(bad_drops),
                           json.dumps(sorted(str(rec.get("edge"))
                                             for rec in fb))))
                    if dropped:
                        print("FALLBACK evidence [%s]: %d/%d designations "
                              "reverted by the H hard gate, accounted in "
                              "certificate.from_layout.manual_fallback: %s"
                              % (gname, len(dropped), len(pairing),
                                 json.dumps(sorted(rec.get("edge")
                                                   for rec in fb))))
                    if gi == 0:
                        replay_evidence = {
                            "manual_json": mp, "replay_dir": out_r,
                            "anchor_snap_lines": snap_lines,
                            "cli_rc": r.returncode,
                            "dropped": dropped}

            # ── G. 200% zoom leg on the first graph ──
            demo0 = os.path.join(srcs[0], "demo-2d.html")
            payload0 = payload_of(demo0)
            pg.goto("file://" + demo0.replace("\\", "/"))
            pg.wait_for_timeout(300)
            pg.evaluate("document.documentElement.style.zoom = '2'")
            pg.wait_for_timeout(300)
            nodes_geom0 = {n["id"]: pg.evaluate(
                f"window.__stdrawNodeGeom('{n['id']}')")
                for n in payload0["nodes"]}
            fan0 = find_fan(payload0, nodes_geom0)
            g_ok = fan0 is not None
            if g_ok:
                vid_g, side_g, _inc0 = fan0
                aid_g = side_g + "-g5"
                anchors_g = {pp[0]: [pp[1], pp[2]] for pp in pg.evaluate(
                    f"window.__stdrawAnchors('{vid_g}')")}
                coord_g = anchors_g[aid_g]
                geom_g = nodes_geom0[vid_g]
                order_g = []
                for aid in LADDER_36:
                    pp = _py_anchor_point(geom_g["x"], geom_g["y"],
                                          geom_g["w"] / 2.0, geom_g["h"] / 2.0,
                                          aid)
                    order_g.append([aid, pp[0], pp[1]])
                pred_g, pred_gd = None, None
                for a in order_g:
                    dd = math.hypot(a[1] - coord_g[0], a[2] - coord_g[1])
                    if dd <= ANCHOR_CLICK_TOL and (pred_gd is None
                                                   or dd < pred_gd - 1e-9):
                        pred_gd, pred_g = dd, a[0]
                # nearest incident end (prediction of assignAnchor)
                live0 = pg.evaluate("window.__stdrawEdgePts()")
                pred_end = None
                for i, e in enumerate(payload0["edges"]):
                    for end, v in ((0, e["a"]), (1, e["b"])):
                        if v != vid_g:
                            continue
                        p = live0[i][0] if end == 0 else live0[i][-1]
                        d = math.hypot(p[0] - coord_g[0], p[1] - coord_g[1])
                        if pred_end is None or d < pred_end[0] - 1e-9:
                            pred_end = (d, i, end)
                pg.evaluate("window.__stdrawSetAnchorToggle(true)")
                pg.locator(f'g[data-node="{vid_g}"]').hover()
                pg.wait_for_timeout(120)
                sx, sy = js_to_screen(pg, coord_g[0], coord_g[1])
                pg.mouse.move(sx, sy)
                pg.wait_for_timeout(80)
                pg.mouse.down()
                pg.wait_for_timeout(80)
                pg.mouse.up()
                pg.wait_for_timeout(180)
                ua = pg.evaluate("window.__stdrawUserAnchors()")
                got_g = ua.get(str(pred_end[1]), {}).get(str(pred_end[2]))
                gl2 = pg.evaluate(f"window.__stdrawNodeGeom('{vid_g}')")
                exp_g = _py_anchor_point(gl2["x"], gl2["y"], gl2["w"] / 2.0,
                                         gl2["h"] / 2.0, pred_g) if pred_g else None
                # G hit criterion (2026-12-13 rework, same rule as D0): the
                # press must resolve to exactly the PRESSED slot (nearest
                # within the click tolerance of the press point); the
                # endpoint lands on it.
                pts_g = pg.evaluate("window.__stdrawEdgePts()")
                got_pt = (pts_g[pred_end[1]][0] if pred_end[2] == 0
                          else pts_g[pred_end[1]][-1])
                exp_g = py_anchor(nodes_geom0[vid_g], got_g) if got_g else None
                zoom = pg.evaluate(
                    "window.getComputedStyle(document.documentElement).zoom")
                g_ok = (got_g == aid_g and exp_g is not None
                        and abs(got_pt[0] - exp_g[0]) <= 0.05
                        and abs(got_pt[1] - exp_g[1]) <= 0.05
                        and abs(float(zoom or 1) - 2.0) < 1e-6)
                chk("[i10] G 200%% zoom real-pointer click-to-assign hits the "
                    "pressed slot %s (nearest-wins, getScreenCTM coordinates)"
                    % aid_g, g_ok,
                    f"zoom={zoom} got={got_g} pt={got_pt} exp={exp_g}")
            else:
                chk("[i10] G 200% zoom leg ran", False, "no fan apex")

            chk("zero page errors across all legs", not errors,
                "; ".join(errors[:3]))

            out_json = os.path.join(tmp, "ladder36-result.json")
            with open(out_json, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=1)
            n_fail = sum(1 for c in result["checks"] if not c["pass"])
            print("SUMMARY %d checks, fail=%d -> %s"
                  % (len(result["checks"]), n_fail, out_json))
            if replay_evidence:
                print("REPLAY-EVIDENCE " + json.dumps(replay_evidence,
                                                      ensure_ascii=False,
                                                      default=str))
            return 0 if n_fail == 0 else 1
    finally:
        try:
            browser.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
