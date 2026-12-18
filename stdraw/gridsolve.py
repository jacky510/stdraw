# -*- coding: utf-8 -*-
"""Grid placement solver + matrix regularizer -- the manual mode's default
placement behavior (engine card 2026-12-05, jacky ruling: 固化手动模式默认
行为; design source: docs/stdraw20-handoff-dense-levers.md §会话切换点 +
w0/tools/grid_solver.py + credit_manual_v13.py).

Stage ① solve: seeded simulated annealing on a C×R cell grid.  The cost
model is the one the accepted credit-cycle 9×9 run distilled
(w0/tools/grid_solver.py): H/V free, ±1±1 corner hop +2, longer diagonals
10 + 4·min(|dc|,|dr|), edge-box clearance <16 +80 / <24 +3, proper
edge-edge crossing +15 (shared-node pairs exempt), mild centering pull
0.06·(|c−c0|+|r−r0|).  The solver is a placement PROPOSER -- uniform-card
approximation; the engine's real gates arbitrate downstream (the manual
pipeline re-runs the full routing + certificate on the regularized
coordinates anyway).  Deterministic: same inputs + seed list, same
assignment (random.Random, fixed iteration schedule, strict-improvement
best tracking).

Stage ② regularize: a grid assignment or structure annotation
(row / col / half-col = float col c+0.5, the invest "0.5列" convention of
the accepted credit layouts) -> delivered x,y on the 2px grid.  Pitch
defaults: the PITCH-RULE derived default is the certified [210, 138]
(clamped by the FHD check-8 budgets; STDRAW_PITCH_RULE=0 restores the
legacy card-metrics derivation max width + 40 / card height + 80); an
explicit pitch/origin in the manual JSON always wins (E10/V5).  The
derived row pitch is clamped so the rendered height fits the scaling-gate
(check 8) budget (the credit v13c lesson: row pitch compressed 10% to
pass the same gate).

Zero-dep pure module: nothing here imports the routing stack; gridsolve
is consumed by layout_auto's manual path and by --solve-grid (CLI).
"""
import math
import os
import random

# Solver uniform-card model (the accepted credit 9×9 run's constants):
CELL_W = 144.0        # grid pitch x at solve time
CELL_H = 120.0        # grid pitch y at solve time
CARD_HW = 48.0        # uniform card half width
CARD_HH = 22.0        # uniform card half height
CLR = 16.0            # clearance threshold (the engine's hard gate)

# Regularizer defaults (delivered pitch): max card width + 40 gap, card
# height + 80 gap -- the accepted credit/groundwater matrices ran pitch
# gaps of 38-48 / 76-94 px.
GAP_X = 40.0
GAP_Y = 80.0
# Scaling-gate (check 8) budget: viewBox height <= 800 keeps
# s = min(1280/W, 680/H) >= 0.85; content + margins ~154px decides H.
VIEW_H_BUDGET = 800.0
VIEW_H_MARGINS = 154.0
VIEW_MARGIN_X = 48.0
VIEW_MARGIN_TOP = 48.0
# Minimum row pitch: card height + 40 keeps headroom for arrows + the
# 16px clearance gate even after the check-8 clamp.
PITCH_Y_MIN_GAP = 40.0

# PITCH-RULE derived defaults (pitch productization, 2026-12-18): the
# rasterized track's DERIVED pitch is the certified delivery parameter
# [210, 138] -- the sweep-measured winner that certified every dense
# board tried (climate BEST t0/v0, credit t2/v2, wef t2/v2, S2-wef
# t0/v0; the legacy derivation max_w+40 / card_h+80 delivered the same
# boards uncertified with mid-air fan crossings).  pitch_y 138 sits at
# the check-8 FHD row floor, pitch_x 210 is the x-scan winner.  The
# derived pitch is clamped by the FHD-era check-8 budgets (check.py:
# s = min(1920/W, 1080/H) >= 0.85 -> H <= 1270, W <= 2258); the legacy
# clamp below still carries the pre-FHD 800 budget and stays for the
# off-switch.  An explicit "pitch" in a manual JSON is the author's own
# caliber and is never touched (E10/V5 contract).  A/B switch:
# STDRAW_PITCH_RULE=0 restores the legacy derivation byte-for-byte.
PITCH_RULE_X = 210.0
PITCH_RULE_Y = 138.0
VIEW_W_BUDGET_FHD = 2258.0   # 1920 / 0.85, evened down
VIEW_H_BUDGET_FHD = 1270.0   # 1080 / 0.85, evened down


def _pitch_rule_on():
    return os.environ.get("STDRAW_PITCH_RULE", "1") != "0"


def _seg_rect_dist(s, t, bc, px=CELL_W, py=CELL_H, hw=CARD_HW, hh=CARD_HH):
    """Min distance between the cell-to-cell segment s->t and the uniform
    card box at bc (grid cells -> px coordinates).  0 when they touch."""
    sx, sy = s[0] * px, s[1] * py
    tx, ty = t[0] * px, t[1] * py
    bx, by = bc[0] * px, bc[1] * py
    x0, x1, y0, y1 = bx - hw, bx + hw, by - hh, by + hh
    if max(sx, tx) < x0 or min(sx, tx) > x1 or max(sy, ty) < y0 or min(sy, ty) > y1:
        dx = max(x0 - min(sx, tx), max(sx, tx) - x1, 0)
        dy = max(y0 - min(sy, ty), max(sy, ty) - y1, 0)
        if dx > 0 and dy > 0:
            return math.hypot(dx, dy)
    n = 8
    best = math.inf
    for k in range(n + 1):
        f = k / n
        x, y = sx + (tx - sx) * f, sy + (ty - sy) * f
        dx = max(abs(x - bx) - hw, 0.0)
        dy = max(abs(y - by) - hh, 0.0)
        best = min(best, math.hypot(dx, dy))
    return best


def _seg_x(p1, p2, p3, p4):
    """Strict segment intersection (shared-endpoint pairs never reach here)."""
    d1 = (p2[0] - p1[0], p2[1] - p1[1])
    d2 = (p4[0] - p3[0], p4[1] - p3[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9:
        return False
    t = ((p3[0] - p1[0]) * d2[1] - (p3[1] - p1[1]) * d2[0]) / den
    u = ((p3[0] - p1[0]) * d1[1] - (p3[1] - p1[1]) * d1[0]) / den
    return 1e-9 < t < 1 - 1e-9 and 1e-9 < u < 1 - 1e-9


def edge_cost(pos, a, b, px=CELL_W, py=CELL_H, hw=CARD_HW, hh=CARD_HH,
              clr=CLR):
    """One edge's grid cost: (cost, tag, worst_clearance).

    tag in H/V/CORNER/DIAG/SAME -- the anchor-language input classes."""
    p, q = pos[a], pos[b]
    dc, dr = q[0] - p[0], q[1] - p[1]
    if dc == 0 and dr == 0:
        return math.inf, 'SAME', math.inf
    adc, adr = abs(dc), abs(dr)
    if adc == 0 or adr == 0:
        tag = 'H' if adr == 0 else 'V'
    elif adc == 1 and adr == 1:
        tag = 'CORNER'
    else:
        tag = 'DIAG'
    worst = math.inf
    for n, cell in pos.items():
        if n in (a, b):
            continue
        d = _seg_rect_dist(p, q, cell, px, py, hw, hh)
        if d < worst:
            worst = d
    base = 0.0
    if tag == 'CORNER':
        base = 2.0
    elif tag == 'DIAG':
        base = 10.0 + 4.0 * min(adc, adr)
    if worst < clr:
        base += 80.0
    elif worst < 24.0:
        base += 3.0
    return base, tag, worst


def cost(assign, edges, px=CELL_W, py=CELL_H, hw=CARD_HW, hh=CARD_HH,
         clr=CLR, c0=None, r0=None):
    """Total grid cost of an assignment {node: (c, r)}; inf on collisions."""
    pos = {n: assign[n] for n in assign}
    if len(set(pos.values())) < len(pos):
        return math.inf
    segs = {}
    total = 0.0
    for a, b in edges:
        c, _tag, _w = edge_cost(pos, a, b, px, py, hw, hh, clr)
        if c == math.inf:
            return math.inf
        total += c
        segs[(a, b)] = (pos[a], pos[b])
    keys = list(edges)
    for i in range(len(keys)):
        a1, b1 = keys[i]
        for j in range(i + 1, len(keys)):
            a2, b2 = keys[j]
            if a1 in (a2, b2) or b1 in (a2, b2):
                continue
            if _seg_x(segs[(a1, b1)][0], segs[(a1, b1)][1],
                      segs[(a2, b2)][0], segs[(a2, b2)][1]):
                total += 15.0
    if c0 is None:
        cs = [c for (c, _r) in pos.values()]
        c0 = (min(cs) + max(cs)) / 2.0
    if r0 is None:
        rs = [r for (_c, r) in pos.values()]
        r0 = (min(rs) + max(rs)) / 2.0
    for n, (c, r) in pos.items():
        total += 0.06 * (abs(c - c0) + abs(r - r0))
    return total


def anneal(edges, node_ids, cols, rows, seed=7, iters=60000, start=None,
           px=CELL_W, py=CELL_H, hw=CARD_HW, hh=CARD_HH, clr=CLR):
    """One annealing run.  Returns (assignment {node: (c, r)}, cost).

    Deterministic for fixed inputs + seed."""
    rnd = random.Random(seed)
    cells = [(c, r) for r in range(rows) for c in range(cols)]
    ns = list(node_ids)
    if len(set(ns)) > len(cells):
        raise ValueError("grid too small for %d nodes" % len(ns))
    assign = dict(start) if start else {n: cells[i] for i, n in enumerate(ns)}
    cur = cost(assign, edges, px, py, hw, hh, clr)
    best, bestc = dict(assign), cur
    for it in range(iters):
        t = max(0.05, 10.0 * (1 - it / iters))
        cand = dict(assign)
        if rnd.random() < 0.5:
            n = rnd.choice(ns)
            cand[n] = rnd.choice(cells)
        else:
            pair = rnd.sample(ns, 2)
            cand[pair[0]], cand[pair[1]] = cand[pair[1]], cand[pair[0]]
        c = cost(cand, edges, px, py, hw, hh, clr)
        if c < cur or rnd.random() < math.exp(-(c - cur) / t):
            assign, cur = cand, c
            if c < bestc:
                best, bestc = dict(assign), c
    return best, bestc


def solve_grid(edges, node_ids, cols=9, rows=9, seeds=(7, 1, 2, 3, 5, 7, 11,
                                                          13, 17, 19),
               iters=60000, start=None, px=CELL_W, py=CELL_H, hw=CARD_HW,
               hh=CARD_HH, clr=CLR):
    """Best-of-restarts grid assignment {node: (c, r)}.  Deterministic:
    the seed list is fixed by default and every run is seeded."""
    best, bestc = None, math.inf
    for si, seed in enumerate(seeds):
        s = start if (si == 0 and start) else None
        a, c = anneal(edges, node_ids, cols, rows, seed, iters, s,
                      px, py, hw, hh, clr)
        if c < bestc:
            best, bestc = a, c
    return best, bestc


# ── stage ②: matrix regularizer ──────────────────────────────────────────

def regularize(grid, widths, card_h, pitch=None, origin=None,
               cols_present=None, rows_present=None):
    """Grid/structure annotation -> delivered coordinates.

    grid: {node: (col, row)} -- col may carry a half-step (float x.5, the
      invest "0.5列" convention; +px/2 offset).
    pitch: explicit (px, py) in px (from the manual JSON's "pitch"); None
      = derive from card metrics.
    origin: explicit (x0, y0) top-left content origin in px; None = derive
      (VIEW_MARGIN_X / VIEW_MARGIN_TOP).
    cols_present / rows_present: explicit ordered unique col/row values
      (for sparse matrices the pitch divides by the ACTUAL extent, not the
      cell index range).

    Returns (pos {n: x}, y {n: y}, viewBox [x, y, w, h], pitch (px, py)).
    All coordinates land on the 2px grid (the manual-path caliber).
    """
    max_w = max(widths[v] for v in grid)
    _rule = pitch is None and _pitch_rule_on()
    if pitch:
        px, py = pitch[0], pitch[1]
    elif _rule:
        # PITCH-RULE derived defaults (module docstring): the certified
        # [210, 138]; the clamps below bound it by the FHD check-8
        # budgets and the legacy minimums.
        px, py = PITCH_RULE_X, PITCH_RULE_Y
    else:
        px, py = max_w + GAP_X, card_h + GAP_Y
    # check-8 budget clamp: content height + margins <= budget (row-pitch
    # compression, the credit v13c lesson).  Never below card_h + 40.
    # E10 (GLM-5.4 verdict R11, 2026-12-16): the clamp applies only to the
    # DERIVED pitch.  An explicit "pitch" in a manual JSON is the author's
    # own caliber -- a hand-drawn layout is not a mechanical grid
    # (jacky manual-caliber rulings); compressing it silently distorts
    # replay geometry vs the structure the author (or the rasterized
    # track) actually specified (V5/e3: wef k11/k15 dropped certified_b
    # at the clamped ~86px vs true 120).
    if rows_present is not None and len(rows_present) > 1:
        extent_rows = max(rows_present) - min(rows_present)
    else:
        extent_rows = max((r for (_c, r) in grid.values())) - \
            min((r for (_c, r) in grid.values()))
    if cols_present is not None and len(cols_present) > 1:
        extent_cols = max(cols_present) - min(cols_present)
    else:
        extent_cols = max((c for (c, _r) in grid.values())) - \
            min((c for (c, _r) in grid.values()))
    if pitch is None and extent_rows > 0:
        _h_cap = VIEW_H_BUDGET_FHD if _rule else VIEW_H_BUDGET
        budget = (_h_cap - VIEW_H_MARGINS - card_h) / extent_rows
        py = max(card_h + PITCH_Y_MIN_GAP, min(py, budget))
    if _rule and extent_cols > 0:
        # Width clamp (rule arm only -- the legacy derivation has no
        # width clamp and must stay byte-identical): the delivered width
        # extent*px + max_w + 2*VIEW_MARGIN_X stays inside the FHD
        # check-8 budget; never below the legacy minimum spacing.
        w_budget = (VIEW_W_BUDGET_FHD - 2 * VIEW_MARGIN_X - max_w) / \
            extent_cols
        px = max(max_w + GAP_X, min(px, w_budget))
    px = _even(px)
    py = _even(py)
    if cols_present is not None:
        cs = sorted(set(cols_present))
    else:
        cs = sorted({c for (c, _r) in grid.values()})
    rs = sorted(set(rows_present)) if rows_present is not None \
        else sorted({r for (_c, r) in grid.values()})
    # extent-based mapping: cell index -> px via the ACTUAL col/row values
    # present (sparse matrices keep their shape; half-cols map linearly).
    cmin, rmin = cs[0], rs[0]
    x0 = origin[0] if origin else VIEW_MARGIN_X
    y0 = origin[1] if origin else VIEW_MARGIN_TOP
    pos, y = {}, {}
    for n, (c, r) in grid.items():
        x = x0 + (c - cmin) * px
        yy = y0 + (r - rmin) * py
        pos[n] = int(_even(x))
        y[n] = int(_even(yy))
    # viewBox: content bbox + margins, [0,0]-anchored (provenance only --
    # the delivery assembly recomputes the final viewBox from content
    # bounds); height honors the check-8 budget
    min_x = min(pos[v] - widths[v] / 2.0 for v in pos)
    max_x = max(pos[v] + widths[v] / 2.0 for v in pos)
    min_y = min(y[v] - card_h / 2.0 for v in y)
    max_y = max(y[v] + card_h / 2.0 for v in y)
    vw = int(_even((max_x - min_x) + 2 * VIEW_MARGIN_X))
    vh = int(_even(min((max_y - min_y) + VIEW_H_MARGINS, VIEW_H_BUDGET)))
    return pos, y, [0, 0, vw, vh], (px, py)


def _even(v):
    """2px-grid snap (the manual-path caliber: even integers)."""
    v = int(round(v / 2.0)) * 2
    return v


def solve_and_regularize(graph, widths, card_h, cols=9, rows=9,
                         pitch=None, origin=None, seeds=None, iters=60000):
    """①+②: solve the grid for a graph, regularize to delivered x,y.

    Returns the manual-layout dict for layout(manual=...) plus the grid
    assignment for provenance / the editor loop:
    {"nodes": {id: {"x": .., "y": ..}}, "viewBox": [...], "grid": {id:
    [c, r]}, "pitch": [px, py], "source": "solve-grid CxR"}.
    """
    edges = tuple(sorted((e.a, e.b) for e in graph.edges))
    node_ids = list(graph.node_ids())
    kw = {}
    if seeds:
        kw["seeds"] = tuple(seeds)
    assign, bestc = solve_grid(edges, node_ids, cols, rows, iters=iters, **kw)
    grid = {n: [c, r] for n, (c, r) in assign.items()}
    pos, y, vb, (px, py) = regularize(grid, widths, card_h, pitch=pitch)
    return {
        "nodes": {n: {"x": pos[n], "y": y[n]} for n in pos},
        "viewBox": vb,
        "grid": grid,
        "pitch": [px, py],
        "source": "solve-grid %dx%d (cost %.1f)" % (cols, rows, bestc),
    }
