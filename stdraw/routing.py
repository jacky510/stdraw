# -*- coding: utf-8 -*-
"""Routing layer (line-style layer 3): anchor planning + straight/arc/detour candidates + obstacle-avoidance validation.

Hard-gate geometric accounting (v0.2 quality rework):
    - box press = 0: no edge at any angle may enter the interior rectangle of a box (incl. 1px margin);
        endpoints may only attach to the **own** box border (planned anchors); any contact with other boxes is forbidden;
    - edge-box clearance >= CLEARANCE px (non-endpoint boxes; minimum distance over polyline/arc sample points);
    - anchor smoothness: the edge attaches at a planned anchor on the box border; the departure direction vs the border tangent must form an angle >= ANCHOR_MIN_DEG;
    - mutual pairs (a<->b bidirectional edges) must separate into a lens-shaped pair of arcs (one arc one arrow); the two lines coinciding is forbidden;
        scoring includes a coincidence penalty (PAIR_SEP_MIN/PAIR_SEP_W); vg/detour candidates use tangential anchor offsets.

All candidates are enumerated in fixed order and picked by fixed scoring -- no RNG, same graph yields same output.
"""
import math
import os
import sys
import itertools
from collections import defaultdict

from . import visibility as _vis
from . import gates as _gates
from .anchors import standard_anchors as _std_anchors
from .delivered import q as _dq   # M2-A.2: gate measurements on delivered
# coordinates (delivered.py imports routing.seg_cross lazily inside its
# function body, so this module-level import is cycle-free)

CLEARANCE = 16          # minimum edge-box clearance (v0.2 hard-gate accounting)
PRESS_MARGIN = 1        # box-press detection margin px
ANCHOR_MIN_DEG = 20     # minimum angle between the departure direction and the box-border tangent
SAMPLE_STEP = 4         # candidate validation sampling step px
ARC_KS = (0.14, 0.24, 0.36, 0.55, 0.75)   # arc curvature coefficient x distance (enumeration ladder)
ARC_BULGE_BASE = 6.0    # ref-scrubbed arc-curvature parameterization: minimum bulge px (small bends for short edges)
ARC_BULGE_SLOPE = 0.06  # bulge grows linearly with chord length (typical chord 130px -> k~=0.21 ~= the old-look tier)
ARC_BULGE_MAX = 40.0    # bulge cap for long edges
ARC_K_MIN = 0.12
ARC_K_MAX = 0.50


def _dbg(msg_fn):
    """Central STDRAW_SNAP_DEBUG stderr printer.

    Env switch checked dynamically at call time; msg_fn is a callable so
    lazily-built messages (and any routing stats they need) cost nothing
    when the switch is off. All snap-stage debug prints go through this
    one place.
    """
    if os.environ.get("STDRAW_SNAP_DEBUG"):
        print(msg_fn(), file=sys.stderr)


def adaptive_arc_k(dist):
    """Chord-length-adaptive arc curvature coefficient (ref-scrubbed aesthetics v3).

        Bulge (half the ctrl offset at t=0.5) = min(8 + 0.12*chord, 40) px: gentle bends for short edges,
        capped for long ones; k = 2*bulge/chord, clamped to [0.12, 0.50]. The first arc candidate tier uses this value
        (the ladder is kept as a feasibility fallback); arc-curvature consistency within a loop is achieved by constructed arcs uniformly taking the median chord tier.
    """
    bulge = min(ARC_BULGE_BASE + ARC_BULGE_SLOPE * dist, ARC_BULGE_MAX)
    k = 2.0 * bulge / max(dist, 1e-6)
    return max(ARC_K_MIN, min(ARC_K_MAX, k))


def analytic_bulge_of(k, dist):
    """Bulge (px) of an arc candidate whose ctrl offset is k * dist."""
    return k * dist / 2.0


def analytic_arc_ks(pa, pb, rects, cl=CLEARANCE, k_cap=2.6):
    """P3-1 (GLM-5.4 verdict 2026-12-16): minimal per-side arc curvature so
    the quad arc pa->pb clears every rect at >= cl px.  Bisection on k
    (~11 iterations x one sampled clearance check, obstacle bbox prefilter)
    replaces the fixed ladder's blind 0.75 cap: the human skip-arc family
    rides bows up to k ~ 2.0 (replan V14: measured k 0.93-1.99) that no
    ARC_KS tier reaches.  Returns {side: k} for the sides admitting a
    solution within k_cap; empty when neither side clears."""
    vx, vy = pb[0] - pa[0], pb[1] - pa[1]
    dist = math.hypot(vx, vy) or 1.0
    ux, uy = norm(-vy, vx)
    mx, my = (pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0
    # obstacles that can ever bind: chord bbox expanded by cl + max bulge
    reach = cl + k_cap * dist / 2.0
    bx0, bx1 = min(pa[0], pb[0]) - reach, max(pa[0], pb[0]) + reach
    by0, by1 = min(pa[1], pb[1]) - reach, max(pa[1], pb[1]) + reach
    near = [(cx, cy, hw, hh) for (cx, cy, hw, hh) in rects
            if cx + hw >= bx0 and cx - hw <= bx1
            and cy + hh >= by0 and cy - hh <= by1]
    if not near:
        return {}
    out = {}
    for s in (1, -1):
        def clear_at(k):
            ctrl = [mx + ux * k * dist * s, my + uy * k * dist * s]
            pts = sample_polyline(quad_points(pa, ctrl, pb))
            worst = None
            for (cx, cy, hw, hh) in near:
                d = min(dist_point_rect(px, py, cx, cy, hw, hh)
                        for (px, py) in pts)
                worst = d if worst is None else min(worst, d)
            return worst
        # clearance is NON-monotonic in k (a small bow grazes the near
        # obstacle, a big one swings into the far side -- measured on
        # climate k23: the feasible window sits BETWEEN ladder tiers
        # 0.14/0.24 and is only ~4px wide in bulge).  Scan in BULGE-PIXEL
        # space at 2px resolution (any window >= 2px is found), take the
        # smallest feasible bulge, convert back to k.
        b_max = k_cap * dist / 2.0
        b_step = 2.0
        found_b = None
        b = b_step
        while b <= b_max:
            if (clear_at(2.0 * b / dist) or 0.0) >= cl:
                found_b = b
                break
            b += b_step
        if found_b is not None:
            out[s] = max(2.0 * found_b / dist, ARC_K_MIN)
    return out


SIDE_MARGIN = 18.5                        # clearance between side channels and occluding boxes (16 + 1px margin + construction allowance)
VG_PAD = 1.5                              # WS3 visibility-graph build inflation allowance (fallback for the arc tangent-angle dip)

# F1 rework (2026-11-05): coincidence penalty and lens double-arc for mutual pairs (a<->b bidirectional edges)
PAIR_SEP_MIN = 10.0    # target minimum spacing between the two lines of a mutual pair (scoring accounting; DOM hard gate 4px + rounding margin)
PAIR_SEP_W = 600.0     # coincidence penalty weight (linear in the gap; full coincidence ~6000 >> single crossing 40)
PAIR_VG_OFF = 12       # tangential anchor offset for mutual-pair vg/detour candidates (opposite signs for the two directions -> parallel corridors)
ROUND_GUARD = 0.15     # conservative margin for delivery rounding (0.1px): border-hugging within <0.15px counts as a violation

# Line-line visual-coincidence targeted re-routing accounting (ref-scrubbed): the random n10 fan-out edges run through the same
# inter-row corridor candidates (stair/lane, y = row center +/- pitch/2) with per-segment <1px adherence. The authoritative accounting = this
# module's span_one_way_segs; the certificate side's metrics._coincidence_span delegates both directions to the same source.
COINCIDE_THR = 1.0          # distance <1px counts as adherence (same source as the certificate accounting)
COINCIDE_SPAN = 8.0         # accumulated adherence must exceed 8px to count as "visual coincidence" (endpoint meeting exempted)
FAN_STEP = 18.0             # uniform spread step for multiple anchors on the same node side (ref-scrubbed rule 3)
# Edge placement rules v1 (edgerules preset candidates): honest fixed
# penalties for bending away from the rule geometry -- arc on the
# non-rule side / straight where a B line wants its golden-point arc.
# Hard gates (press / crossings) still dominate via their own weights.
ARC_NEAR_PENALTY = 25.0
STRAIGHT_ON_B_PENALTY = 60.0
ARRIVAL_TARGET_DEG = 10.0   # ref-scrubbed: mutual-lens arrow-normal target (card-suggested; hard-gating pending owner decision)
MIN_FROZEN_ANCHOR_SEP = 8.0  # ref-scrubbed: fan slots must clear frozen anchors on the same side by at least this (px)
ARC_PREF_PENALTY = 0.5       # loop-edge line-style ruling, recalibrated per jacky's visual verdict
ARC_PREF_MIN_CHORD = 260.0   # short chords stay straight (a tiny arc on a
                             # short edge reads as a glitch, jacky 2026-11-22)
                             # (2026-11-22: the blanket 200 penalty forced arcs onto edges he wanted
                             # straight -- 'many lines became arcs', one huge-bow arc crossed
                             # others, climate grew a long detour).  At 0.5 the penalty is a
                             # TIE-BREAK: the outward arc wins only when it scores equal
                             # (clean space -> subtle circular feel), and straight wins whenever
                             # it is clearly better (shorter / fewer crossings).  Feasibility
                             # gates still dominate: a pressing arc never wins.
REANCHOR_STEP = 4.0         # ref-scrubbed midband_reanchor ladder-clamping step
ARC_CTRL_SCALE_LADDER = (1.0, 0.85, 1.15, 0.7, 1.3, 0.55, 1.45, 0.45, 1.6)
# ref-scrubbed anchor_snap: after snapping an arc endpoint, the departure angle
# vs the border tangent (>= ANCHOR_MIN_DEG) cannot always be met by ctrl
# lockstep translation alone (a long-tangent detour arc keeps its near-tangent
# departure).  The ladder rescales the ctrl offset around the new chord
# midpoint (preserving the detour side; gates recheck press/crossing/clearance)
# so the arc re-fits its shape to the anchored chord.  1.0 first = zero-shape-
# change preference.

EPS = 1e-9


# -- basic geometry ----------------------------------------------------
def norm(vx, vy):
    d = math.hypot(vx, vy)
    return (vx / d, vy / d) if d > EPS else (0.0, 0.0)


def border_point(cx, cy, hw, hh, dx, dy):
    """Intersection of the ray from the box center in direction (dx,dy) with the box border (planned anchor).

        ref-scrubbed layered accounting: the routing decision layer keeps the legacy exit geometry (candidate coverage unchanged, WS3 hard cases
        stay stable); the **delivery layer** has Router.midband_reanchor clamp anchors into the edge-midpoint +/- 1/4
        edge-length band (corners excluded, per-edge hard-gate recheck) -- see docs/layout-modes.md for the connection-point accounting.
    """
    if abs(dx) < EPS and abs(dy) < EPS:
        return [cx, cy]
    if abs(dx) < EPS:
        return [cx, cy + (hh if dy > 0 else -hh)]
    if abs(dy) < EPS:
        return [cx + (hw if dx > 0 else -hw), cy]
    t = min(hw / abs(dx), hh / abs(dy))
    return [cx + dx * t, cy + dy * t]


def dist_point_rect(px, py, cx, cy, hw, hh):
    """Minimum distance from a point to a rectangle (0 when inside)."""
    dx = max(abs(px - cx) - hw, 0.0)
    dy = max(abs(py - cy) - hh, 0.0)
    return math.hypot(dx, dy)


def sample_polyline(points, step=SAMPLE_STEP):
    """Densely sampled point sequence of a polyline (including arc discretization)."""
    out = []
    for i in range(len(points) - 1):
        (x1, y1), (x2, y2) = points[i], points[i + 1]
        d = math.hypot(x2 - x1, y2 - y1)
        n = max(1, int(d / step))
        for k in range(n):
            t = k / n
            out.append((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t))
    out.append(tuple(points[-1]))
    return out


def _pt_seg_dist(p, a, b):
    """Distance from a point to a segment (for line-line adherence tests)."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    l2 = vx * vx + vy * vy
    if l2 < EPS:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / l2))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def span_one_way_segs(samples, segs, step=SAMPLE_STEP, thr=COINCIDE_THR):
    """One-way adherence span (px) of a sampled point sequence against a segment set -- the authoritative line-line visual-coincidence accounting.

        metrics._coincidence_span (certificate side, takes the max over both directions) delegates to this function;
        on the routing side a candidate vs an already-routed line only needs the src->routed one-way direction (long-span parallel adherence is necessarily <thr both ways,
        and endpoint-meeting momentary contact yields only 1-2 sample steps in either direction, never crossing the 8px exemption gate).
    """
    total = 0.0
    for p in samples:
        dmin = float("inf")
        for s in segs:
            d = _pt_seg_dist(p, s[0], s[1])
            if d < dmin:
                dmin = d
                if dmin < thr:
                    break
        if dmin < thr:
            total += step
    return total


SEG_GRID_CELL = 16         # px, exact-acceleration grid cell for the coincide gate


def build_seg_grid(segs, cell=SEG_GRID_CELL):
    """Register each segment id into every grid cell its bbox touches.

        Exact-equivalence acceleration structure for span_one_way_segs_grid:
        a segment within COINCIDE_THR (1px) of a query point has its bbox
        intersecting that point's 3x3 cell neighborhood (cell >= 2px), so the
        neighborhood scan sees every segment the exact all-segments scan
        could score -- identical membership decisions, fewer
        _pt_seg_dist calls (the n20 wall-clock regression's inner loop).
    """
    grid = {}
    for si, (p, q) in enumerate(segs):
        cx1 = int(math.floor(min(p[0], q[0]) / cell))
        cx2 = int(math.floor(max(p[0], q[0]) / cell))
        cy1 = int(math.floor(min(p[1], q[1]) / cell))
        cy2 = int(math.floor(max(p[1], q[1]) / cell))
        for cx in range(cx1, cx2 + 1):
            for cy in range(cy1, cy2 + 1):
                grid.setdefault((cx, cy), []).append(si)
    return grid


def build_seg_grid_margin(segs, cell=SEG_GRID_CELL, margin=1):
    """build_seg_grid with a `margin`-cell halo around each segment bbox.

        Used by the crossing-accounting world (_edge_world): seg_cross carries
        an EPS (1e-9) tolerance (collinear-overlap / endpoint-EPS branches), so
        a "crossing" pair may effectively meet within EPS outside the strict
        bboxes -- the halo guarantees the opposing segment is registered even
        when the effective meeting point sits a sub-EPS step past a cell
        boundary (exact verdicts, no missed pairs).
    """
    grid = {}
    for si, (p, q) in enumerate(segs):
        cx1 = int(math.floor(min(p[0], q[0]) / cell)) - margin
        cx2 = int(math.floor(max(p[0], q[0]) / cell)) + margin
        cy1 = int(math.floor(min(p[1], q[1]) / cell)) - margin
        cy2 = int(math.floor(max(p[1], q[1]) / cell)) + margin
        for cx in range(cx1, cx2 + 1):
            for cy in range(cy1, cy2 + 1):
                grid.setdefault((cx, cy), []).append(si)
    return grid


def span_one_way_segs_grid(samples, segs, grid, step=SAMPLE_STEP,
                           thr=COINCIDE_THR, cell=SEG_GRID_CELL):
    """Grid-accelerated span_one_way_segs (bit-identical accounting).

        Per sample, dmin is taken over the segments registered in the 3x3
        cell neighborhood; every segment that could be within thr of the
        sample is registered there (build_seg_grid invariant), so the
        membership decision (min dist < thr) is identical and the
        accumulated span is bit-identical to span_one_way_segs.
    """
    total = 0.0
    for px, py in samples:
        cx = int(math.floor(px / cell))
        cy = int(math.floor(py / cell))
        hit = False
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                bucket = grid.get((gx, gy))
                if not bucket:
                    continue
                for si in bucket:
                    s = segs[si]
                    if _pt_seg_dist((px, py), s[0], s[1]) < thr:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                break
        if hit:
            total += step
    return total


def quad_points(p0, ctrl, p1, n=24):
    """Quadratic Bezier discretization (arcs)."""
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append([u * u * p0[0] + 2 * u * t * ctrl[0] + t * t * p1[0],
                    u * u * p0[1] + 2 * u * t * ctrl[1] + t * t * p1[1]])
    return pts


def poly_mid_and_dir(pts):
    """Arc-length midpoint of a sampled polyline + the local travel direction
    there, as (mx, my, ux, uy).

    The arrowhead caliber (jacky 2026-12-05: unify -- every arrow sits at the
    line's midpoint, none at the endpoint): the midpoint never touches an
    endpoint card, so the arrow renders clear of the frames by construction,
    and long/short lines read identically.  Static render, viewer live
    redraw and the delivered arrow data all run THIS one algorithm.
    """
    total = 0.0
    segs = []
    for i in range(1, len(pts)):
        L = math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
        segs.append(L)
        total += L
    if total <= 1e-9 or not segs:
        return pts[0][0], pts[0][1], 1.0, 0.0
    half = total / 2.0
    acc = 0.0
    for i, L in enumerate(segs):
        if acc + L >= half - 1e-9 and L > 1e-9:
            f = (half - acc) / L
            mx = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f
            my = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f
            ux = (pts[i + 1][0] - pts[i][0]) / L
            uy = (pts[i + 1][1] - pts[i][1]) / L
            return mx, my, ux, uy
        acc += L
    last = pts[-1]
    prev = pts[-2] if len(pts) >= 2 else last
    L = math.hypot(last[0] - prev[0], last[1] - prev[1]) or 1.0
    return last[0], last[1], (last[0] - prev[0]) / L, (last[1] - prev[1]) / L


def min_pair_dist(pts_a, pts_b, early_px=1.0):
    """Minimum point distance between two sampled point sequences (mutual-pair separation accounting).

        Early exit: once a pair < early_px is found, report 0 (coincidence penalty capped, ranking unaffected); deterministic.
    """
    best = float("inf")
    e2 = early_px * early_px
    for ax, ay in pts_a:
        for bx, by in pts_b:
            d2 = (ax - bx) ** 2 + (ay - by) ** 2
            if d2 < best:
                if d2 < e2:
                    return 0.0
                best = d2
    return math.sqrt(best) if best < float("inf") else None


def seg_cross(p1, p2, p3, p4):
    """Strict intersection test (includes collinear overlap; endpoint touching does not count). Same accounting as metrics."""
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) < EPS else (1 if v > 0 else -1)
    d1, d2 = orient(p3, p4, p1), orient(p3, p4, p2)
    d3, d4 = orient(p1, p2, p3), orient(p1, p2, p4)
    if d1 != d2 and d3 != d4 and d1 != 0 and d3 != 0:
        return True
    if d1 == 0 and d2 == 0 and d3 == 0 and d4 == 0:
        def on(a, b, c):
            return (min(a[0], b[0]) - EPS <= c[0] <= max(a[0], b[0]) + EPS and
                    min(a[1], b[1]) - EPS <= c[1] <= max(a[1], b[1]) + EPS)
        if on(p3, p4, p1) or on(p3, p4, p2) or on(p1, p2, p3) or on(p1, p2, p4):
            near = [q for q in (p3, p4) for p in (p1, p2)
                    if abs(q[0] - p[0]) < EPS and abs(q[1] - p[1]) < EPS]
            return len(near) < 1
    return False


# -- router ------------------------------------------------------------
class Router:
    """Plan a route for each edge from the node box positions on the canvas. Deterministic: fixed candidate order + fixed scoring."""

    def __init__(self, nodes: dict, edges: list, clearance=CLEARANCE, pitch=80,
                 quality=False, presets=None, arc_pref=None,
                 analytic_arcs=False):
        """nodes: {id: (x,y,w,h)} center + size; edges: [(a,b)] directed.

            quality=False (default): the legacy candidate pool, output byte-for-byte identical to v0.4.x;
            quality=True: WS3-Q routing-quality rework extends the candidate pool (multi-row stair) -- enabled only on
            the gated re-layout path after the layout-layer routing hard gate fails; never enters the normal layout path.
            presets: edge placement rules v1 (edgerules.assign) — {edge idx:
            preset}.  When present for an edge, candidates are generated
            ONLY between the pre-assigned standard-anchor endpoints
            (docs/edge-placement-rules-v1.md: anchors are decided before
            routing; the router still scores honestly between line / arc
            (rule side first) / vg / lane fallbacks).
            arc_pref: stdraw20 line-style ruling (jacky 2026-11-21) --
            {edge idx: (+1|-1)} for declared-LOOP edges: the arc bulging
            OUTWARD (+1 = left of a->b) is preferred over other shapes
            (an irregular loop-dominant graph then reads as a circle);
            everything else stays straight (concise, short).  Enforced as
            a deterministic score penalty in route_all (feasibility gates
            still dominate: an infeasible arc never wins).
        """
        self.N = {v: (p[0], p[1], p[2] / 2.0, p[3] / 2.0) for v, p in nodes.items()}
        self.edges = list(edges)
        self.cl = clearance
        self.pitch = pitch
        self.quality = quality
        self.presets = dict(presets) if presets else None
        self.arc_pref = dict(arc_pref) if arc_pref else None
        # P3-1: analytic-bow arc candidates in the pool (manual path only;
        # the auto path keeps the fixed ladder byte-for-byte)
        self.analytic_arcs = bool(analytic_arcs)
        self._lanes = None                 # lazy: P3-2 nested skip-arc lanes
        mutual = set()
        for a, b in edges:
            if (b, a) in set(edges) and a < b:
                mutual.add((a, b))
        self.mutual = mutual
        self.eidx = {(a, b): i for i, (a, b) in enumerate(edges)}
        # Routing order: edges spanning more rows are routed first (large spans decide the corridors), the rest by (a,b)
        self.order = sorted(range(len(edges)),
                            key=lambda i: (-self._span(edges[i]), edges[i][0], edges[i][1]))

    def _span(self, e):
        ya, yb = self.N[e[0]][1], self.N[e[1]][1]
        return abs(yb - ya)

    # -- anchors --
    def _band_clamp_pt(self, v, p):
        """ref-scrubbed anchor accounting: mutual-pair candidate anchors clamped into the edge-midpoint +/- 1/4 band.

                Only when departing from in-band anchors does the delivery-layer midband_reanchor have nothing out-of-band left to clamp --
                out-of-band anchors, once delivery-clamped, tend to send the arc tangent stabbing into the box and trigger a press fallback (classic-cld
                crowding<->quickfix measured: anchors falling back out-of-band = the root cause of the second-review rejection).
                Called only in the mutual-pair candidate layer; the decision-layer exit geometry of non-mutual edges is unchanged (zero drift).
        """
        cx, cy, hw, hh = self.N[v]
        on_x = abs(abs(p[0] - cx) - hw) <= abs(abs(p[1] - cy) - hh)
        if on_x:
            lim = hh / 2
            return [p[0], cy + max(-lim, min(lim, p[1] - cy))]
        lim = hw / 2
        return [cx + max(-lim, min(lim, p[0] - cx)), p[1]]

    def _anchors(self, a, b, side):
        """Planned anchors on box borders. side=0 is normal; side=+/-1 separates mutual pairs by tangential offset along the border."""
        ax, ay, ahw, ahh = self.N[a]
        bx, by, bhw, bhh = self.N[b]
        dx, dy = bx - ax, by - ay
        pa = border_point(ax, ay, ahw, ahh, dx, dy)
        pb = border_point(bx, by, bhw, bhh, -dx, -dy)
        if side:
            pa, pb = self._offset_anchors(a, b, pa, pb, side)
        return pa, pb

    def _offset_anchors(self, a, b, pa, pb, off):
        """Offset anchors by off px along each box's own border tangent (clamped inside the border segment, still border anchors)."""
        out = []
        for v, p, q in ((a, pa, pb), (b, pb, pa)):
            cx, cy, hw, hh = self.N[v]
            on_x = abs(abs(p[0] - cx) - hw) <= abs(abs(p[1] - cy) - hh)
            if on_x:   # vertical edge: tangent (0,1)
                t = max(-hh + 3, min(hh - 3, p[1] + off - cy))
                q2 = [p[0], cy + t]
            else:      # horizontal edge: tangent (1,0)
                t = max(-hw + 3, min(hw - 3, p[0] + off - cx))
                q2 = [cx + t, p[1]]
            out.append(q2)
        return out

    def _exterior_face_pair(self, a, b):
        """P3-2 port-first (2026-12-17): the exterior-face anchor pair for
        a mutual/skip edge -- both endpoints on the faces pointing to the
        canvas exterior side of the pair's columns, when that side is
        conflict-free (no boxes beyond the outermost occupied column
        within the pair's y-span).  The human 'chain on the edge, lane on
        the edge' route shape: the arc sweeps the exterior lane, crossing
        nothing.  Returns (pa, pb) or None."""
        na, nb = self.N[a], self.N[b]
        ax, ay, ahw, ahh = na
        bx, by, bhw, bhh = nb
        y_lo = min(ay - ahh, by - bhh)
        y_hi = max(ay + ahh, by + bhh)
        # east exterior: no boxes EAST of the outermost of the two columns
        # within the pair's y-span (the nodes' own boxes excluded)
        x_outer = max(ax, bx)
        east_free = all(not (cx - hw > x_outer + 1e-9
                             and cy + hh >= y_lo and cy - hh <= y_hi)
                        for (cx, cy, hw, hh) in self.N.values()
                        if (cx, cy) not in ((ax, ay), (bx, by)))
        west_free = all(not (cx + hw < min(ax, bx) - 1e-9
                             and cy + hh >= y_lo and cy - hh <= y_hi)
                        for (cx, cy, hw, hh) in self.N.values()
                        if (cx, cy) not in ((ax, ay), (bx, by)))
        if not (east_free or west_free):
            return None
        s_x = 1 if east_free else -1
        # each node's exterior-face standard anchor: the face pointing to
        # s_x (east face when s_x > 0)
        def face_anchor(nx, ny, hw, hh):
            pts = _std_anchors(nx, ny, hw, hh)
            east = [p for p in pts if p[0] == "e" or p[0].startswith("e-")]
            west = [p for p in pts if p[0] == "w" or p[0].startswith("w-")]
            pool = east if s_x > 0 else west
            return pool[0] if pool else None
        pa = face_anchor(ax, ay, ahw, ahh)
        pb = face_anchor(bx, by, bhw, bhh)
        if pa is None or pb is None:
            return None
        return ([pa[1], pa[2]], [pb[1], pb[2]])

    def _anchor_variants(self, a, b):
        """Anchor variants: midline anchors + +/-10/+/-20/+/-30 along the border (mutual pairs add opposite +/-12 separation)."""
        base = self._anchors(a, b, 0)
        variants = [base]
        key = (min(a, b), max(a, b))
        if key in self.mutual:
            for s in (1, -1):
                variants.append(self._offset_anchors(a, b, *base, s * 12))
        for off in (10, 20, 30):
            for s in (1, -1):
                variants.append(self._offset_anchors(a, b, *base, s * off))
        return variants

    def _band_anchor_variants(self, a, b):
        """ref-scrubbed in-band anchor variants (only as the fallback for mutual-pair local re-routing).

                All variants (midline + +/-12 separation + +/-10/20/+/-30 exploration) are pulled into the edge-midpoint
                +/- 1/4 band via _band_clamp_pt. Not in the regular candidate pool -- the decision-layer legacy exit geometry stays unchanged
                (zero drift on the other 18 graphs); enabled only in the mutual-pair local re-routing after delivery-layer midband_reanchor
                clamping fails -- the classic classic-cld lens double-arc being exactly this case.
        """
        base = self._anchors(a, b, 0)
        variants = [(self._band_clamp_pt(a, base[0]),
                     self._band_clamp_pt(b, base[1]))]
        for off in (12, 10, 20, 30):
            for s in (1, -1):
                pa, pb = self._offset_anchors(a, b, *base, s * off)
                variants.append((self._band_clamp_pt(a, pa),
                                 self._band_clamp_pt(b, pb)))
        return variants

    # -- candidate generation --
    def _candidates(self, a, b, idx):
        """Fixed-order candidates: straight -> arc (left/right x curvature) -> detour channels, x anchor variants."""
        if self.presets and idx in self.presets:
            return self._preset_candidates(a, b, idx)
        cands = []
        key = (min(a, b), max(a, b))
        # F1 lens double-arc: both directions of a mutual pair take the same arc side sign (their reference frames are opposite -> geometrically opposite arcs,
        # forming a lens; one arc one arrow per direction, no more double-headed-arrow look)
        mutual_side = 1 if key in self.mutual else None
        for pa, pb in self._anchor_variants(a, b):
            cands.append(("line", [pa, pb], pa, pb))
            vx, vy = pb[0] - pa[0], pb[1] - pa[1]
            dist = math.hypot(vx, vy)
            ux, uy = norm(-vy, vx)
            # ref-scrubbed arc-curvature parameterization: first tier = chord-adaptive k (small bends for short edges,
            # capped for long ones), the ladder kept as a feasibility fallback; order-preserving dedupe, determinism unchanged
            ks = tuple(dict.fromkeys((adaptive_arc_k(dist),) + ARC_KS))
            for k in ks:
                sides = (mutual_side,) if mutual_side else (1, -1)
                for s in sides:
                    ctrl = [(pa[0] + pb[0]) / 2 + ux * k * dist * s,
                            (pa[1] + pb[1]) / 2 + uy * k * dist * s]
                    cands.append(("arc", quad_points(pa, ctrl, pb), pa, pb, ctrl))
        # WS3 visibility-graph shortest-path candidates (mathematically optimal obstacle avoidance): generated only when the straight line is blocked (deterministic)
        # F1: mutual pairs build vg from several tangentially offset anchor sets x two inflation tiers -- mutually opposite shortest
        # corridors with the same inflation and same anchors hug the same obstacle corner and coincide point-by-point (0.0px), while the outer-ring
        # inflation (+PAIR_VG_OFF) corridor separates from the sibling edge by ~= the offset, preserving a "separated and clearance-compliant" candidate
        base_a, base_b = self._anchors(a, b, 0)
        rects = [n for v, n in self.N.items() if v not in (a, b)]
        if self.analytic_arcs and rects                 and (min(a, b), max(a, b)) in self.mutual:
            # P3-2 port-first: the exterior-face anchor pair -- both
            # endpoints on the faces pointing to the conflict-free
            # canvas-exterior lane (the human 'lane on the edge' shape for
            # mutual pairs whose facing-face corridors are saturated).
            ext_pair = self._exterior_face_pair(a, b)
            if ext_pair is not None:
                pav, pbv = ext_pair
                for s, ka in analytic_arc_ks(pav, pbv, rects).items():
                    vx2, vy2 = pbv[0] - pav[0], pbv[1] - pav[1]
                    d2 = math.hypot(vx2, vy2) or 1.0
                    u2x, u2y = norm(-vy2, vx2)
                    ctrl = [(pav[0] + pbv[0]) / 2 + u2x * ka * d2 * s,
                            (pav[1] + pbv[1]) / 2 + u2y * ka * d2 * s]
                    cands.append(("arc", quad_points(pav, ctrl, pbv),
                                  pav, pbv, ctrl))
                # the exterior LANE route: a visibility-graph path through
                # the lane (east lane up, cut west through the clear band)
                # -- a single quad arc cannot thread the re-entry gap
                # (measured: the water->desal east arcs pressed the column
                # band at the re-entry).  PORT EXIT STUBS: depart each face
                # ALONG ITS NORMAL (90deg to the tangent -- the raw vg path
                # runs along the face at 13deg and fails smoothness) into
                # the lane, then the lane path between the stub ends.  The
                # two mutual directions get nested stub depths (30/40px)
                # so their lane paths run parallel >=10px apart.
                c_vg = self.cl + VG_PAD
                for stub in (30.0, 40.0):
                    ex_a = [pav[0] + (1 if pav[0] >= self.N[a][0] else -1)
                            * stub, pav[1]]
                    ex_b = [pbv[0] + (1 if pbv[0] >= self.N[b][0] else -1)
                            * stub, pbv[1]]
                    rt = _vis.plan_route(ex_a, ex_b, rects, c_vg)
                    if rt:
                        dense = ([list(pav)] + [list(p) for p in rt["dense"]]
                                 + [list(pbv)])
                        corners = [list(p) for p in rt.get("corner_pts", [])]
                        info = {"kind": "vg", "points": dense,
                                "vg_corners": corners,
                                "corner_pts": corners,
                                "vg_fillets": rt.get("fillets", []),
                                "fillets": rt.get("fillets", []),
                                "pa": pav, "pb": pbv}
                        cands.append(("vg", dense, pav, pbv, info))
                cands.append(("line", [pav, pbv], pav, pbv))
        if self.analytic_arcs and rects:
            # P3-1: per-side minimal-curvature bows that clear every
            # obstacle at the clearance caliber -- the skip-arc family the
            # fixed ladder (cap 0.75) cannot serve.  Appended after the
            # ladder so legacy candidates keep their evaluation order.
            # Self-limiting: only edges whose STRAIGHT chord is actually
            # blocked (a rect within clearance of the chord) gain analytic
            # candidates -- clean edges keep the legacy pool byte-for-byte
            # (protects the no-regression set).
            base_a0, base_b0 = self._anchors(a, b, 0)
            chord_blocked = False
            chord_pts = sample_polyline([base_a0, base_b0])
            for (cx, cy, hw, hh) in rects:
                if min(dist_point_rect(px, py, cx, cy, hw, hh)
                       for (px, py) in chord_pts) < self.cl:
                    chord_blocked = True
                    break
            if chord_blocked:
                lanes = self._skip_lanes()
                for pav, pbv in self._anchor_variants(a, b):
                    offered = dict(analytic_arc_ks(pav, pbv, rects))
                    # P3-2 port-first nesting: family members take ranked
                    # lanes (longest sweep = outermost = largest bulge) on
                    # their assigned side, replacing the per-edge minimal
                    # side choice that made siblings cross (S3-wef v12).
                    # Mutual pairs are lens-constrained: side fixed (+1),
                    # only the bulge varies.
                    if (min(a, b), max(a, b)) in self.mutual:
                        offered = {s_: k_ for s_, k_ in offered.items()
                                   if s_ == 1}
                    if idx in lanes:
                        side, bulge = lanes[idx]
                        k_lane = 2.0 * bulge / max(
                            math.hypot(pbv[0] - pav[0], pbv[1] - pav[1]),
                            1.0)
                        offered = {side: k_lane}
                    for s, ka in offered.items():
                        vx2, vy2 = pbv[0] - pav[0], pbv[1] - pav[1]
                        d2 = math.hypot(vx2, vy2) or 1.0
                        u2x, u2y = norm(-vy2, vx2)
                        ctrl = [(pav[0] + pbv[0]) / 2 + u2x * ka * d2 * s,
                                (pav[1] + pbv[1]) / 2 + u2y * ka * d2 * s]
                        cands.append(("arc", quad_points(pav, ctrl, pbv),
                                      pav, pbv, ctrl))
        if rects:
            c_vg = self.cl + VG_PAD
            anchor_sets = [(base_a, base_b)]
            if key in self.mutual:
                d = 1 if (a, b) == key else -1
                for o in (PAIR_VG_OFF * d, -PAIR_VG_OFF * d):
                    anchor_sets.append(self._offset_anchors(a, b, base_a, base_b, o))
            for sa, sb in anchor_sets:
                blocked = any(_vis.seg_rect_distance(sa, sb, rect) < c_vg - 1e-6
                              for rect in rects)
                if not blocked:
                    continue
                infls = ((c_vg, c_vg + PAIR_VG_OFF) if key in self.mutual
                         else (c_vg,))
                for c in infls:
                    route = _vis.plan_route(sa, sb, rects, c)
                    if route:
                        cands.append(("vg", route["dense"], sa, sb, route))
        # Detour channels: horizontal inter-row lanes (base anchors; mutual pairs separate by picking different lanes/inflation rings via the coincidence penalty)
        pa0, pb0 = base_a, base_b
        ax, ay = pa0
        bx, by = pb0
        if abs(by - ay) > 4:
            lane = (ay + by) / 2
            for off in (0, -30, 30, -60, 60, -90, 90):
                mx = (pa0[0] + pb0[0]) / 2 + off
                cands.append(("poly", [pa0, [pa0[0], lane], [mx, lane],
                                       [pb0[0], lane], pb0], pa0, pb0))
            # Side channels (right/left): fallback for mid-column occlusion in the same column -- anchors switch to orthogonal side entry/exit
            acx, acy, ahw2, ahh2 = self.N[a]
            bcx, bcy, bhw2, bhh2 = self.N[b]
            lo, hi = min(acy, bcy), max(acy, bcy)
            between = [n for v, n in self.N.items() if v not in (a, b) and
                       not (n[1] + n[3] < lo or n[1] - n[3] > hi)]
            for s in (1, -1):
                if s > 0:
                    x_side = max([n[0] + n[2] for n in between] +
                                 [acx + ahw2, bcx + bhw2]) + SIDE_MARGIN
                    pa_s, pb_s = [acx + ahw2, acy], [bcx + bhw2, bcy]
                else:
                    x_side = min([n[0] - n[2] for n in between] +
                                 [acx - ahw2, bcx - bhw2]) - SIDE_MARGIN
                    pa_s, pb_s = [acx - ahw2, acy], [bcx - bhw2, bcy]
                cands.append(("poly", [pa_s, [x_side, acy], [x_side, bcy], pb_s],
                              pa_s, pb_s))
            # Out-of-row detour corridor: when same-row neighbors seal the side exits, detour outside via the bottom/top of this row
            acx, acy, ahw2, ahh2 = self.N[a]
            bcx, bcy, bhw2, bhh2 = self.N[b]
            all_bottom = max(n[1] + n[3] for n in self.N.values()) + SIDE_MARGIN
            all_top = min(n[1] - n[3] for n in self.N.values()) - SIDE_MARGIN
            others = [n for v, n in self.N.items() if v not in (a, b)]
            # W1-followup (2026-12-13, manual-replay crash card): pre-bind
            # side_opts so the `for xs in side_opts` consumer below cannot
            # raise UnboundLocalError when every `off` tier hits its
            # corridor `continue` (free-drag manual layouts reach this;
            # the 30-graph corpus never did -- every delivered graph had at
            # least one live tier, so behavior on them is byte-identical
            # by construction: the assignment overwrites this binding).
            # All tiers dead -> the corridor channel contributes no
            # candidate, which is what each tier's `continue` expresses.
            side_opts = []
            for off in (0, -24, 24):
                if a_below := (acy > bcy):
                    ex = acx + max(-(ahw2 - 6), min(ahw2 - 6, off))
                    pa_e = [ex, acy + ahh2]
                    y_out = all_bottom
                    y_mid = bcy + self.pitch / 2
                    if y_mid >= y_out - 4:
                        continue
                    side_opts = []
                    for s in (1, -1):
                        xs = (min([n[0] - n[2] for n in others] + [ex]) - SIDE_MARGIN if s < 0
                              else max([n[0] + n[2] for n in others] + [ex]) + SIDE_MARGIN)
                        side_opts.append(xs)
                else:
                    ex = acx + max(-(ahw2 - 6), min(ahw2 - 6, off))
                    pa_e = [ex, acy - ahh2]
                    y_out = all_top
                    y_mid = bcy - self.pitch / 2
                    if y_mid <= y_out + 4:
                        continue
                    side_opts = []
                    for s in (1, -1):
                        xs = (min([n[0] - n[2] for n in others] + [ex]) - SIDE_MARGIN if s < 0
                              else max([n[0] + n[2] for n in others] + [ex]) + SIDE_MARGIN)
                        side_opts.append(xs)
            for xs in side_opts:
                bx2 = bcx + max(-(bhw2 - 6), min(bhw2 - 6, ex - bcx))
                pb_e = [bx2, bcy - bhh2]
                pts_e = [pa_e, [ex, y_out], [xs, y_out], [xs, y_mid],
                         [bx2, y_mid], pb_e]
                cands.append(("poly", pts_e, pa_e, pb_e))
        # WS3-Q routing-quality rework: multi-row S-shape (stair). Single-lane candidates all sit on the midpoint row y;
        # horizontal connectors in the middle rows of dense graphs seal them all off (measured: i04 N02->N03 has cross>=1 on
        # every candidate). The stair runs in the inter-row corridors beside the a/b rows (y = row center +/- pitch/2, 18px from card
        # edges >= the 16px clearance gate); its mid vertical passes outside the side x_s of every card in the middle rows --
        # structurally it never enters any middle-row card band. Fixed variant order: side x
        # a exit (side anchor / top-bottom anchor x lateral offset), deterministic.
        _ca, _cb = self.N[a], self.N[b]
        if self.quality and abs(_cb[1] - _ca[1]) > self.pitch * 1.5:
            a_top = _cb[1] > _ca[1]    # b is below a
            band = [n for v, n in self.N.items() if v not in (a, b) and
                    (_ca[1] < n[1] < _cb[1] if a_top else _cb[1] < n[1] < _ca[1])]
            y_cor_b = (bcy - self.pitch / 2) if a_top else (bcy + self.pitch / 2)
            y_cor_a = (acy + self.pitch / 2) if a_top else (acy - self.pitch / 2)
            bx3 = bcx + (bhw2 - 6)
            for s in (1, -1):
                if band:
                    x_s = (max([n[0] + n[2] for n in band] +
                               [acx + ahw2, bcx + bhw2]) + SIDE_MARGIN if s > 0
                           else min([n[0] - n[2] for n in band] +
                                    [acx - ahw2, bcx - bhw2]) - SIDE_MARGIN)
                else:
                    x_s = (max(acx + ahw2, bcx + bhw2) + SIDE_MARGIN if s > 0
                           else min(acx - ahw2, bcx - bhw2) - SIDE_MARGIN)
                # Shape 1: a exits horizontally from its side -> vertical at x_s -> horizontal in the corridor beside b -> b enters vertically at top/bottom
                pa_s3 = [acx + s * ahw2, acy]
                # a_top (entering b from above) -> enter the top border (bcy-bhh); from below -> enter the bottom border
                pb_s3 = [bx3, bcy + (-bhh2 if a_top else bhh2)]
                cands.append(("poly", [pa_s3, [x_s, acy], [x_s, y_cor_b],
                                       [bx3, y_cor_b], pb_s3], pa_s3, pb_s3))
                # Shape 2: a exits vertically from a top/bottom anchor -> corridor beside a -> x_s -> corridor beside b -> b enters at top/bottom
                # (fallback when a's same-row neighbors seal the side anchor's horizontal exit; exit lateral offsets are a fixed enumeration)
                for off in (0, ahw2 - 6, -(ahw2 - 6)):
                    ex3 = acx + off
                    pa_s4 = [ex3, acy + (ahh2 if a_top else -ahh2)]
                    pb_s4 = pb_s3
                    cands.append(("poly", [pa_s4, [ex3, y_cor_a], [x_s, y_cor_a],
                                           [x_s, y_cor_b], [bx3, y_cor_b],
                                           pb_s4], pa_s4, pb_s4))
        # F1 mutual-pair outer detour: the inter-row channel = pitch - card height = 36px (16+16+4); with both lines in the same channel
        # each keeping 16px clearance, the separation ceiling is exactly 4px -- unreliable. When they cannot separate, detour wholesale
        # outside the rows: a exits its box at top/bottom -> global upper/lower corridor -> vertical outside the sides -> b enters
        # its box vertically via a top/bottom lane (both up and down directions are tried -- a's lower exit may be sealed by a box
        # further below; fixed variant order: direction x off x side x outer distance, deterministic).
        if key in self.mutual:
            acx2, acy2, ahw3, ahh3 = self.N[a]
            bcx2, bcy2, bhw3, bhh3 = self.N[b]
            y_below = max(n[1] + n[3] for n in self.N.values()) + SIDE_MARGIN
            y_above = min(n[1] - n[3] for n in self.N.values()) - SIDE_MARGIN
            x_right = max(n[0] + n[2] for n in self.N.values())
            x_left = min(n[0] - n[2] for n in self.N.values())
            for d in ("down", "up"):
                pa_y = acy2 + ahh3 if d == "down" else acy2 - ahh3
                for entry in ("bottom", "top"):
                    if entry == "bottom":
                        pb_y = bcy2 + bhh3
                    else:
                        pb_y = bcy2 - bhh3
                    for off in (0, ahw3 - 6, -(ahw3 - 6)):
                        ex2 = acx2 + off
                        for s in (1, -1):
                            for pad in (8.0, 20.0):
                                # The corridor y and the box-entry lane are staggered by the same pad -- the sibling edge's outer-ring
                                # corridor/lane sharing the same baseline would end up collinear segment by segment (sep=0)
                                if d == "down":
                                    y_out2 = y_below + pad
                                else:
                                    y_out2 = y_above - pad
                                if entry == "bottom":
                                    lane2 = bcy2 + bhh3 + 18.0 + pad
                                else:
                                    lane2 = bcy2 - bhh3 - 18.0 - pad
                                x_out2 = (x_right + SIDE_MARGIN + pad if s > 0
                                          else x_left - SIDE_MARGIN - pad)
                                bxf = bcx2 + s * (bhw3 - 6)
                                pa_w = [ex2, pa_y]
                                pb_w = [bxf, pb_y]
                                pts_w = [pa_w, [ex2, y_out2], [x_out2, y_out2],
                                         [x_out2, lane2], [bxf, lane2], pb_w]
                                cands.append(("wrap", pts_w, pa_w, pb_w))
        return cands

    def _preset_candidates(self, a, b, idx):
        """Edge placement rules v1 candidate pool: endpoints are FIXED to
        the pre-assigned standard anchors (edgerules preset); candidates
        differ only in geometry between them.  Fixed order, deterministic:
        rule geometry first (line / arc rule side, penalty 0), rule-bend
        fallbacks next (arc other side / straight where B wants an arc,
        honest fixed penalties), then the obstacle-avoidance machinery
        (vg from the fixed endpoints, horizontal lanes) as last resort.
        The 6th tuple element is a rule-preference penalty honored by
        _evaluate (legacy candidates carry no 6th element -> 0.0)."""
        p = self.presets[idx]
        pa, pb = list(p["pa"]), list(p["pb"])
        cands = []
        dist = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) or 1.0
        ux, uy = norm(-(pb[1] - pa[1]), pb[0] - pa[0])
        ks = tuple(dict.fromkeys((adaptive_arc_k(dist),) + ARC_KS))

        def arc(s, pen):
            for k in ks:
                ctrl = [(pa[0] + pb[0]) / 2 + ux * k * dist * s,
                        (pa[1] + pb[1]) / 2 + uy * k * dist * s]
                cands.append(("arc", quad_points(pa, ctrl, pb), pa, pb, ctrl, pen))

        arc_style = p["style"] in ("arc", "lens_a", "lens_b")
        if arc_style:
            arc(p["arc_side"], 0.0)
            arc(-p["arc_side"], ARC_NEAR_PENALTY)
            cands.append(("line", [pa, pb], pa, pb, None, STRAIGHT_ON_B_PENALTY))
        else:
            cands.append(("line", [pa, pb], pa, pb, None, 0.0))
            arc(1, ARC_NEAR_PENALTY)
            arc(-1, ARC_NEAR_PENALTY)
        # visibility-graph detours from the FIXED endpoints (only when the
        # straight chord is blocked -- same trigger as the legacy pool)
        rects = [n for v, n in self.N.items() if v not in (a, b)]
        if rects:
            c_vg = self.cl + VG_PAD
            blocked = any(_vis.seg_rect_distance(pa, pb, rect) < c_vg - 1e-6
                          for rect in rects)
            if blocked:
                route = _vis.plan_route(pa, pb, rects, c_vg)
                if route:
                    cands.append(("vg", route["dense"], pa, pb, route, 0.0))
        # horizontal inter-row lanes from the fixed endpoints (last resort)
        if abs(pb[1] - pa[1]) > 4:
            lane = (pa[1] + pb[1]) / 2
            for off in (0, -30, 30, -60, 60, -90, 90):
                mx = (pa[0] + pb[0]) / 2 + off
                cands.append(("poly", [pa, [pa[0], lane], [mx, lane],
                                       [pb[0], lane], pb], pa, pb, None, 0.0))
        return cands

    # -- candidate evaluation --
    def _cand_lb(self, cand, a, b):
        """Exact lower bound on a candidate's _evaluate score (Card B P1,
        upstream ref a0e2b55).

        score = 4000*press + 40*cross + 30*clr_def + 0.01*length +
                PAIR_SEP_W*sep_def + kind_pref + rule_pen + 2*ang_def
                (+1500 soft rejection); every term except kind_pref /
                rule_pen is non-negative, and kind_pref is -2.0 only for a
                mutual-pair arc.  The bound keeps exactly those three
                terms, so a candidate whose bound already loses to the
                incumbent can be skipped without evaluation -- the winner
                is the first candidate attaining the minimum under strict
                improvement (sc < best - EPS), and a skipped candidate can
                never attain a score below the incumbent at its own
                evaluation time, so the delivered choice is unchanged.
        """
        kind, pts = cand[0], cand[1]
        length = sum(math.dist(pts[i], pts[i + 1])
                     for i in range(len(pts) - 1))
        if kind == "arc":
            kp = -2.0 if (min(a, b), max(a, b)) in self.mutual else 0.0
        elif kind == "vg":
            kp = 120.0
        elif kind == "poly":
            kp = 40.0
        elif kind == "wrap":
            kp = 200.0
        else:
            kp = 0.0
        rp = cand[5] if len(cand) > 5 else 0.0
        return kp + rp + 0.01 * length

    def _evaluate(self, cand, a, b, routed_segs, sib_samples=None, honest=False):
        """Return (score, info); info carries press/clearance/crossing/anchor-angle/mutual-separation details.

                routed_segs: {j: (list of routed segments, list of per-segment bboxes)} (precomputed by route_all).
                F1: when the minimum spacing between a mutual pair (a<->b) and its already-routed sibling edge (b,a) is < PAIR_SEP_MIN,
                apply a heavy linear penalty (the shared-endpoint exemption no longer masks coincidence -- separation is measured directly on sampled point distances).
                honest=True (edge placement rules v1 preset pool): own-box interior clipping and inset off-border endpoints are
                scored honestly (press += 1 per clipped own box) instead of rejecting the candidate outright -- the rejection
                forced a hard-coded clean fallback (press=0 / ang=0.0) that blinded the hard-gate tuple (measured:
                random-n20-i00 delivered 25 presses / 4 grazing arrivals annotated as clean).
        """
        kind, pts, pa, pb = cand[0], cand[1], cand[2], cand[3]
        samples = sample_polyline(pts)
        # Delivery-side coordinates are rounded to 0.1px (worst case pushing a point 0.07px closer to a box) -- routing-side
        # checks add the ROUND_GUARD conservative margin to keep 0.0x-level border-hugging candidates from flipping into violations after rounding
        press, clr_def = 0, 0.0
        min_clr = 1e9
        # WS5 performance: lower bound on the distance between the candidate bbox and each node's (PRESS_MARGIN-inflated) bbox --
        # if the lower bound > ROUND_GUARD, press is impossible; if it >= the current min_clr, min_clr cannot be
        # refreshed. When both hold the whole node is skipped (exactly equivalent, changes no value).
        bxl = min(p[0] for p in pts)
        bxh = max(p[0] for p in pts)
        byl = min(p[1] for p in pts)
        byh = max(p[1] for p in pts)
        for v, (cx, cy, hw, hh) in self.N.items():
            if v in (a, b):
                continue
            mhw = hw + PRESS_MARGIN
            mhh = hh + PRESS_MARGIN
            gx = cx - mhw - bxh
            g = bxl - cx - mhw
            if g > gx:
                gx = g
            gy = cy - mhh - byh
            g = byl - cy - mhh
            if g > gy:
                gy = g
            if gx > ROUND_GUARD or gy > ROUND_GUARD:
                lb2 = 0.0
                if gx > 0.0:
                    lb2 = gx * gx
                if gy > 0.0:
                    lb2 += gy * gy
                if lb2 >= min_clr * min_clr:
                    continue          # press impossible, min_clr not refreshable
            for (px, py) in samples:
                d = dist_point_rect(px, py, cx, cy, hw + PRESS_MARGIN, hh + PRESS_MARGIN)
                if d <= ROUND_GUARD:
                    press += 1
                    break
                min_clr = min(min_clr, d)
        clr_def = max(0.0, self.cl - min_clr) if min_clr < 1e9 else 0.0
        # Own box: endpoints must land on the box border; all other sample points must stay out of the box interior (incl. 1px margin)
        # honest mode (v1 preset pool): inset endpoints are legal; own-box interior clipping is added to press (metrics counts
        # own-box presses in box_press_1px) instead of rejecting the candidate outright.
        for v, endp in ((a, pa), (b, pb)):
            cx, cy, hw, hh = self.N[v]
            if honest:
                for (px, py) in samples[1:-1]:
                    if dist_point_rect(px, py, cx, cy, hw + PRESS_MARGIN, hh + PRESS_MARGIN) <= ROUND_GUARD:
                        press += 1
                        break
                continue
            if dist_point_rect(endp[0], endp[1], cx, cy, hw, hh) > 0.75:
                return (1e9, None)
            interior = False
            for (px, py) in samples[1:-1]:
                if dist_point_rect(px, py, cx, cy, hw + PRESS_MARGIN, hh + PRESS_MARGIN) <= ROUND_GUARD:
                    interior = True
                    break
            if interior:
                return (1e9, None)
        # Crossings against already-routed routes (per-segment count cross + per-edge hit accounting cross_edges for the dual-accounting cross-check)
        # F1 performance fidelity: segment pairs go through a bbox-disjoint pre-filter first (disjoint bboxes => no intersection possible, exactly equivalent)
        cross = 0
        hit_edges = 0
        cand_segs = list(zip(pts[:-1], pts[1:]))
        cand_bb = [(min(a[0], b[0]), min(a[1], b[1]),
                    max(a[0], b[0]), max(a[1], b[1]))
                   for a, b in cand_segs]
        for j, (rsegs, rbb) in routed_segs.items():
            hit = False
            for si, s1 in enumerate(cand_segs):
                x1l, y1l, x1h, y1h = cand_bb[si]
                for k, s2 in enumerate(rsegs):
                    x2l, y2l, x2h, y2h = rbb[k]
                    if x1l > x2h or x2l > x1h or y1l > y2h or y2l > y1h:
                        continue
                    if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                        cross += 1
                        hit = True
            if hit:
                hit_edges += 1
        length = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        kind_pref = 0.0
        # F1: mutual-pair sibling-edge coincidence penalty (sib_samples precomputed by route_all at 12px coarse sampling)
        mutual_pair = (min(a, b), max(a, b)) in self.mutual
        pair_sep = None
        sep_def = 0.0
        if mutual_pair and sib_samples:
            pair_sep = min_pair_dist(sample_polyline(pts, step=12), sib_samples)
            if pair_sep is not None:
                sep_def = max(0.0, PAIR_SEP_MIN - pair_sep)
        if mutual_pair and kind == "arc":
            kind_pref = -2.0      # slight preference for the lens double-arc (avoids double straight lines winning on separation ties)
        # ref-scrubbed line-style hierarchy: arc > straight > polyline -- vg obstacle-avoidance bends and poly lane
        # polylines carry a fixed type cost, so when straight/arc are feasible they no longer compete with polylines on score (polyline = last resort)
        if kind == "vg":
            kind_pref += 120.0
        if kind == "poly":
            kind_pref += 40.0
        if kind == "wrap":
            # Fixed cost for the outer detour: only worth it to fix coincidence (600*gap), does not compete with short candidates on score
            kind_pref += 200.0
        if mutual_pair:
            # F1 tightened clearance: separation candidates must not sacrifice the edge-box clearance gate (total weight 150*gap)
            clr_def *= 5.0
        # Edge placement rules v1: preset candidates carry a 6th element =
        # rule-preference penalty (arc on the non-rule side / straight where
        # B wants an arc).  Added on TOP of the honest geometry scoring so
        # the hard gates (press / crossings) still dominate (spec §4 order).
        rule_pen = cand[5] if len(cand) > 5 else 0.0
        score = (4000 * press + 40 * cross + 30.0 * clr_def + 0.01 * length +
                 PAIR_SEP_W * sep_def + kind_pref + rule_pen)
        # Anchor smoothness: angle between the departure/entry direction and the box-border tangent
        ang_a = self._anchor_angle(a, pa, pts[0], pts[1])
        ang_b = self._anchor_angle(b, pb, pts[-1], pts[-2])
        ang_def = max(0.0, ANCHOR_MIN_DEG - ang_a) + max(0.0, ANCHOR_MIN_DEG - ang_b)
        score += 2.0 * ang_def
        if ang_def > 0.5:
            score += 1500.0     # soft rejection of tangent-anchor exits: not chosen when a smooth candidate exists (the hard gate preserves smoothness)
        info = {"kind": kind, "points": pts, "press": press,
                "min_clear": round(min_clr, 1) if min_clr < 1e9 else None,
                "cross": cross, "cross_edges": hit_edges,
                "ang_a": ang_a, "ang_b": ang_b,
                "pair_sep": round(pair_sep, 1) if pair_sep is not None else None,
                "sep_def": round(sep_def, 2)}
        if kind == "arc":
            info["ctrl"] = cand[4]
        if kind == "vg":
            info["vg_corners"] = [list(p) for p in cand[4]["corner_pts"]]
            info["vg_fillets"] = cand[4]["fillets"]
        return (score, info)

    def _anchor_angle(self, v, anchor, p_in, p_out):
        """Angle (degrees) between the route direction at the anchor and the box-border tangent.

            M2-A.2: measured at DELIVERED precision -- the three input
            points pass through the single quantizer q, matching exactly
            what the delivery will write.  Rationale: the certificate
            measures the delivered canvas; a candidate that would deliver
            < ANCHOR_MIN_DEG must lose here, not after adoption.  The
            LIMITS canary (examples/limits-to-growth potential->rate):
            anchors constructed at raw 20.0048 / 20.0022 deg delivered
            19.9991 deg and the honest certificate refused.  Byte-safety
            on the certified corpus is constructive: every chosen route
            had raw margin >= 0.05 deg (852-endpoint census, zero razor),
            and the angle enters the score only through the clamped
            deficit max(0, ANCHOR_MIN_DEG - ang) -- candidates with
            margin see no score change at all.
        """
        cx, cy, hw, hh = self.N[v]
        a0 = (_dq(anchor[0]), _dq(anchor[1]))
        p_in = (_dq(p_in[0]), _dq(p_in[1]))
        p_out = (_dq(p_out[0]), _dq(p_out[1]))
        dx, dy = norm(p_out[0] - p_in[0], p_out[1] - p_in[1])
        on_x = abs(abs(a0[0] - cx) - hw) < abs(abs(a0[1] - cy) - hh)
        # Box-border tangent: vertical edge -> (0,1); horizontal edge -> (1,0)
        tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
        c = abs(dx * tx + dy * ty)
        return math.degrees(math.acos(max(0.0, min(1.0, c))))

    # -- WS3 dual accounting: theoretical accounting --
    def final_crossing_pairs(self, out):
        """Number of crossing edge pairs among the final routes (unrounded float geometry).

                The per-edge counts taken during evaluation include stale crossings against old route snapshots and cannot serve as the
                theoretical accounting; this method recomputes all pairs over the final routes after route_all finishes (strict intersection, shared endpoints excluded).
        """
        items = sorted(out.items())
        total = 0
        for a in range(len(items)):
            ia, info_a = items[a]
            ea = self.edges[ia]
            for b in range(a + 1, len(items)):
                ib, info_b = items[b]
                eb = self.edges[ib]
                if ea[0] in eb or ea[1] in eb:
                    continue
                pa, pb = info_a["points"], info_b["points"]
                hit = False
                for s1 in zip(pa[:-1], pa[1:]):
                    for s2 in zip(pb[:-1], pb[1:]):
                        if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                            hit = True
                            break
                    if hit:
                        break
                if hit:
                    total += 1
        return total

    # -- WS3-Q routing-quality rework: joint re-routing of crossing pairs --
    def _poly_cross(self, pa, pb):
        """Whether two polylines strictly intersect (the shared-endpoint exemption is handled by the caller).

            W1 (2026-12-10): content-keyed result memo -- the delivery
            repair sweeps (visual_crossing_pairs / joint_reroute /
            coincide_reroute) re-interrogate the SAME pair contents across
            sweeps while at most 1-2 routes changed between them, so the
            memo collapses the repeats.  Pure acceleration: the verdict is
            a pure function of the two exact point sequences (symmetric,
            so the key is order-canonicalized for a higher hit rate); any
            route mutation misses naturally; bounded clear keeps memory
            flat (same caliber as _edge_world).
        """
        ka = tuple(map(tuple, pa))
        kb = tuple(map(tuple, pb))
        key = (ka, kb) if ka <= kb else (kb, ka)
        cache = getattr(self, "_xpair_cache", None)
        if cache is None:
            cache = self._xpair_cache = {}
        ent = cache.get(key)
        if ent is not None:
            return ent
        hit = False
        for s1 in zip(pa[:-1], pa[1:]):
            for s2 in zip(pb[:-1], pb[1:]):
                if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                    hit = True
                    break
            if hit:
                break
        if len(cache) >= 2048:
            cache.clear()
        cache[key] = hit
        return hit

    def _edge_world(self, j, pts):
        """Cached crossing-query world of edge j's polyline: (segs, grid, bbox).

            Content-keyed (exact point tuples), so any route mutation misses
            naturally; bounded clear keeps memory flat.  Pure acceleration:
            the segs are exactly zip(pts[:-1], pts[1:]) as _poly_cross walks
            them, and the grid registers every segment in the cells its bbox
            covers -- two segments intersect only at a point contained in
            both bboxes, so a grid lookup over one segment's bbox cells sees
            every opposing segment it could cross (identical verdicts).
        """
        cache = getattr(self, "_edge_world_cache", None)
        if cache is None:
            cache = self._edge_world_cache = {}
        key = (j, tuple(map(tuple, pts)))
        ent = cache.get(key)
        if ent is None:
            tp = [tuple(p) for p in pts]
            segs = list(zip(tp[:-1], tp[1:]))
            ent = (segs, build_seg_grid_margin(segs, 16),
                   (min(p[0] for p in tp), min(p[1] for p in tp)),
                   (max(p[0] for p in tp), max(p[1] for p in tp)))
            if len(cache) >= 2048:
                cache.clear()
            cache[key] = ent
        return ent

    def _poly_cross_world(self, pa, j, pb):
        """_poly_cross(pa, pb) with pb's segments behind a cached seg grid (exact-equivalent)."""
        segs_b, grid_b, bl, bh = self._edge_world(j, pb)
        ax_lo = min(p[0] for p in pa); ax_hi = max(p[0] for p in pa)
        ay_lo = min(p[1] for p in pa); ay_hi = max(p[1] for p in pa)
        # strict bbox disjointness => no intersection (exact reject)
        if ax_lo > bh[0] or bl[0] > ax_hi or ay_lo > bh[1] or bl[1] > ay_hi:
            return False
        for s1 in zip(pa[:-1], pa[1:]):
            (x1, y1), (x2, y2) = s1[0], s1[1]
            cx1 = int(math.floor(min(x1, x2) / 16)) - 1
            cx2 = int(math.floor(max(x1, x2) / 16)) + 1
            cy1 = int(math.floor(min(y1, y2) / 16)) - 1
            cy2 = int(math.floor(max(y1, y2) / 16)) + 1
            seen = None
            for cx in range(cx1, cx2 + 1):
                for cy in range(cy1, cy2 + 1):
                    bucket = grid_b.get((cx, cy))
                    if not bucket:
                        continue
                    if seen is None:
                        seen = set()
                    for sid in bucket:
                        if sid in seen:
                            continue
                        seen.add(sid)
                        s2 = segs_b[sid]
                        if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                            return True
        return False

    def joint_reroute(self, out, max_sweeps=3, top_k=25):
        """Joint re-routing of crossing pairs: breaks the "each is the other's optimum" deadlock of pass2 coordinate descent.

                For each currently crossing independent edge pair (i,j): first, against "the other routed lines (excluding i/j)",
                pre-evaluate all candidates of both sides separately, take each side's top top_k by (crossing count, score), then
                evaluate the combinations jointly and exactly (i vs rest+cj, j vs rest+ci); the whole pair is replaced only
                if the total score strictly decreases. Fixed traversal order + fixed truncation, no RNG, same graph yields same output.
        """
        idx = sorted(out.keys())
        for _ in range(max_sweeps):
            changed = False
            for ii in range(len(idx)):
                i = idx[ii]
                for jj in range(ii + 1, len(idx)):
                    j = idx[jj]
                    # 2026-11-24 dense-frontier rework: shared-endpoint
                    # (fan sibling) pairs are NO LONGER skipped -- a fan X
                    # mid-air is a visual crossing (the certificate's
                    # caliber, metrics 1a) and the pair is jointly
                    # re-routable exactly like an independent pair.
                    # Touching AT the shared node does not count
                    # (seg_cross excludes endpoint touches), so a
                    # well-slotted fan stays untouched.
                    pi, pj = out[i]["points"], out[j]["points"]
                    if not self._poly_cross(pi, pj):
                        continue

                    def base_segs():
                        d = {}
                        for k in idx:
                            if k in (i, j):
                                continue
                            pts = out[k]["points"]
                            segs = list(zip(pts[:-1], pts[1:]))
                            bb = [(min(p[0], q[0]), min(p[1], q[1]),
                                   max(p[0], q[0]), max(p[1], q[1]))
                                  for p, q in segs]
                            d[k] = (segs, bb)
                        return d

                    a, b = self.edges[i]
                    base = base_segs()
                    li = []
                    for cand in self._candidates(a, b, i):
                        sc, info = self._evaluate(cand, a, b, base, None)
                        if info is not None:
                            li.append((info["cross"], sc, cand, info))
                    lj = []
                    c, d = self.edges[j]
                    for cand in self._candidates(c, d, j):
                        sc, info = self._evaluate(cand, c, d, base, None)
                        if info is not None:
                            lj.append((info["cross"], sc, cand, info))
                    if not li or not lj:
                        continue
                    li.sort(key=lambda t: (t[0], t[1]))
                    lj.sort(key=lambda t: (t[0], t[1]))
                    best = None
                    for ci in li[:top_k]:
                        segs_j = list(zip(ci[3]["points"][:-1], ci[3]["points"][1:]))
                        bb_j = [(min(p[0], q[0]), min(p[1], q[1]),
                                 max(p[0], q[0]), max(p[1], q[1])) for p, q in segs_j]
                        base_ij = dict(base)
                        base_ij[j] = (segs_j, bb_j)
                        for cj in lj[:top_k]:
                            segs_i = list(zip(cj[3]["points"][:-1], cj[3]["points"][1:]))
                            bb_i = [(min(p[0], q[0]), min(p[1], q[1]),
                                     max(p[0], q[0]), max(p[1], q[1])) for p, q in segs_i]
                            base_ji = dict(base)
                            base_ji[i] = (segs_i, bb_i)
                            _, info_i = self._evaluate(ci[2], a, b,
                                                       base_ij, None)
                            _, info_j = self._evaluate(cj[2], c, d,
                                                       base_ji, None)
                            if info_i is None or info_j is None:
                                continue
                            tot = (self._joint_score(info_i) +
                                   self._joint_score(info_j))
                            if best is None or tot < best[0]:
                                best = (tot, info_i, info_j)
                    if best is None:
                        continue
                    cur_tot = (self._joint_score(out[i]) +
                               self._joint_score(out[j]))
                    if best[0] < cur_tot - 1e-9:
                        out[i], out[j] = best[1], best[2]
                        changed = True
            if not changed:
                break
        return out

    def visual_crossing_pairs(self, out):
        """All-edge-pair strict intersections -- the certificate's VISUAL
        caliber (metrics 1a): shared-endpoint pairs INCLUDED (a fan X
        mid-air counts; touching AT the shared node does not -- seg_cross
        excludes endpoint touches, same accounting both sides).  Distinct
        from final_crossing_pairs, the theory accounting shared with
        certificate check 11 (dual crossing accounting), which keeps the
        shared-endpoint exemption.  Returns [(ia, ib)] sorted by edge
        index; a zero-drift test pins the count to the certificate's.

        stdraw20 dense-frontier rework (2026-11-24): the router used to be
        fan-blind (graph-theory caliber) -- mid-air fan X's crossed the
        whole routing/joint/repair stack invisible; the visual caliber is
        now the elimination target."""
        items = sorted(out.items())
        pairs = []
        for a in range(len(items)):
            ia, info_a = items[a]
            pa = info_a["points"]
            for b in range(a + 1, len(items)):
                ib, info_b = items[b]
                if self._poly_cross(pa, info_b["points"]):
                    pairs.append((ia, ib))
        return pairs

    def _joint_score(self, info):
        """Score for joint evaluation (same weight accounting as _evaluate + the same anchor soft-rejection penalty)."""
        length = sum(math.dist(info["points"][k], info["points"][k + 1])
                     for k in range(len(info["points"]) - 1))
        clr = info.get("min_clear")
        clr_pen = (30.0 * max(0.0, self.cl - clr) if clr is not None
                   else 30.0 * self.cl)
        ang_pen = (1500.0 if min(info.get("ang_a", ANCHOR_MIN_DEG),
                                 info.get("ang_b", ANCHOR_MIN_DEG)) < ANCHOR_MIN_DEG
                   else 0.0)
        return (4000 * info.get("press", 0) + 40 * info.get("cross", 0) +
                clr_pen + ang_pen + 0.01 * length)

    # -- Line-line visual-coincidence targeted re-routing (ref-scrubbed) --
    def _pair_coincide_span(self, pts_a, pts_b):
        """Adherence span (px) between two polylines, max over both directions -- same source as the certificate's _coincidence_span.

            W1 (2026-12-10): content-keyed memo -- _route_coincide_pairs
            full-pair scans run per coincide_reroute sweep over routes that
            are mostly unchanged, so the per-pair span repeats.  Pure
            function of the two exact point sequences, symmetric value
            (max over both directions) -> order-canonicalized key; any
            route mutation misses naturally; bounded clear keeps memory
            flat (same caliber as _edge_world).
        """
        ka = tuple(map(tuple, pts_a))
        kb = tuple(map(tuple, pts_b))
        key = (ka, kb) if ka <= kb else (kb, ka)
        cache = getattr(self, "_span_cache", None)
        if cache is None:
            cache = self._span_cache = {}
        ent = cache.get(key)
        if ent is not None:
            return ent
        sa = sample_polyline(pts_a)
        sb = sample_polyline(pts_b)
        span = max(span_one_way_segs(sa, list(zip(sb[:-1], sb[1:]))),
                   span_one_way_segs(sb, list(zip(sa[:-1], sa[1:]))))
        if len(cache) >= 2048:
            cache.clear()
        cache[key] = span
        return span

    def _route_coincide_pairs(self, routes):
        """Edge pairs among the final routes whose adherence span exceeds COINCIDE_SPAN (deterministic ascending order)."""
        idx = sorted(routes.keys())
        out = []
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                ia, ib = idx[a], idx[b]
                span = self._pair_coincide_span(routes[ia]["points"],
                                                routes[ib]["points"])
                if span > COINCIDE_SPAN:
                    out.append((ia, ib, span))
        return out

    def _reroute_candidates(self, a, b, i):
        """Re-routing candidate pool: the legacy pool + anchor-variant vg separation variants (ref-scrubbed).

                Generalizes the F1 mutual-pair separation mechanism: fan-in/out sibling edges with the same inflation and same anchors have shortest
                paths hugging the same obstacle corner and coinciding point-by-point -- enumerate `_anchor_variants` border anchor positions x
                tangential offsets of +/-PAIR_VG_OFF to plan vg (anchors stay on the box border, so the check13 render/verification contract is
                unchanged, and own-box cut-ins are naturally rejected by _evaluate's endpoint/interior checks); corridors passing different
                obstacle corners separate naturally with the clearance gate still holding. Enabled only in this channel (coincidence targeted
                re-routing); the baseline candidate pool is untouched. Deterministic enumeration.
        """
        cands = list(self._candidates(a, b, i))
        rects = [n for v, n in self.N.items() if v not in (a, b)]
        if rects:
            c_vg = self.cl + VG_PAD
            for pa, pb in self._anchor_variants(a, b):
                for off in (0, PAIR_VG_OFF, -PAIR_VG_OFF):
                    sa, sb = ((pa, pb) if not off
                              else self._offset_anchors(a, b, pa, pb, off))
                    route = _vis.plan_route(sa, sb, rects, c_vg)
                    if route:
                        cands.append(("vg", route["dense"], sa, sb, route))
        return cands

    def coincide_reroute(self, routes, frozen=(), max_sweeps=3):
        """Targeted re-routing of edges counted as line-line visual coincidence (reduce adherence spans without regressing any hard gate).

                Only edges involved in coincidence pairs are touched (frozen: edges anchored by constructed routes / user waypoints stay put;
                mutual pairs go through their dedicated mechanism and are untouched here too). A replacement must satisfy all of: press=0,
                clearance >= clearance, anchor smoothness, no increase in crossing-edge count against the other routed lines, and a strictly
                decreasing adherence span against every other edge (leaving no new adherence pairs). Fixed traversal order + fixed candidate order, no RNG.
                Graphs with zero baseline coincidence (the whole classic domain) have no affected edges -- output byte-for-byte unchanged.
        """
        for _ in range(max_sweeps):
            pairs = self._route_coincide_pairs(routes)
            if not pairs:
                break
            affected = sorted({k for i, j, _s in pairs for k in (i, j)
                               if k not in frozen})
            changed = False
            for i in affected:
                a, b = self.edges[i]
                cur = routes[i]
                cands = self._reroute_candidates(a, b, i)
                base = {}       # j -> (segs, per-seg bb) (reused for crossing checks)
                base_pts = {}   # j -> polyline point sequence
                base_pbox = {}  # j -> whole-polyline bbox (adherence pre-filter)
                for j, info in routes.items():
                    if j == i:
                        continue
                    pts_j = info["points"]
                    segs = list(zip(pts_j[:-1], pts_j[1:]))
                    bb = [(min(p[0], q[0]), min(p[1], q[1]),
                           max(p[0], q[0]), max(p[1], q[1])) for p, q in segs]
                    base[j] = (segs, bb)
                    base_pts[j] = pts_j
                    base_pbox[j] = (min(x[0] for x in bb), min(x[1] for x in bb),
                                    max(x[2] for x in bb), max(x[3] for x in bb))

                def span_vs_routes(samples):
                    total = 0.0
                    for j, (jl, jt, jh, jb) in base_pbox.items():
                        if (jl - samples["_h"][0] > COINCIDE_THR or
                                samples["_l"][0] - jh > COINCIDE_THR or
                                jt - samples["_h"][1] > COINCIDE_THR or
                                samples["_l"][1] - jb > COINCIDE_THR):
                            continue
                        total = max(total, span_one_way_segs(
                            samples["pts"], base[j][0]))
                    return total

                cur_samples = sample_polyline(cur["points"])
                cur_s = {"pts": cur_samples,
                         "_l": (min(p[0] for p in cur_samples),
                                min(p[1] for p in cur_samples)),
                         "_h": (max(p[0] for p in cur_samples),
                                max(p[1] for p in cur_samples))}
                cur_span = span_vs_routes(cur_s)
                cur_cross = sum(1 for pts_j in base_pts.values()
                                if self._poly_cross(cur["points"], pts_j))
                best = None
                for cand in cands:
                    sc, info = self._evaluate(cand, a, b, base, None)
                    if info is None or info.get("press", 0):
                        continue
                    mc = info.get("min_clear")
                    if mc is not None and mc < self.cl - 1e-6:
                        continue          # hard gate: edge-box clearance
                    if min(info.get("ang_a", 0.0), info.get("ang_b", 0.0)) \
                            < ANCHOR_MIN_DEG:
                        continue          # hard gate: anchor smoothness
                    if (min(a, b), max(a, b)) in self.mutual:
                        continue          # mutual pairs go through their dedicated mechanism
                    pts_n = info["points"]
                    s_n = sample_polyline(pts_n)
                    s_ns = {"pts": s_n,
                            "_l": (min(p[0] for p in s_n),
                                   min(p[1] for p in s_n)),
                            "_h": (max(p[0] for p in s_n),
                                   max(p[1] for p in s_n))}
                    span = span_vs_routes(s_ns)
                    cross = sum(1 for pts_j in base_pts.values()
                                if self._poly_cross(pts_n, pts_j))
                    if cross > cur_cross:
                        continue          # crossing count must not increase
                    key = (span, cross, sc)
                    if best is None or key < best[0]:
                        best = (key, info)
                if best is not None and best[0][0] < cur_span - 1e-9:
                    routes[i] = best[1]
                    changed = True
            if not changed:
                break
        return routes

    def _pair_cross_vs_base(self, pts, base):
        """(kept for diagnostics) Crossing-edge count of one edge against a snapshot of the other routed lines."""
        n = 0
        for k, (segs, bb) in base.items():
            hit = False
            for s1 in zip(pts[:-1], pts[1:]):
                for s2 in segs:
                    if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                        hit = True
                        break
                if hit:
                    break
            if hit:
                n += 1
        return n

    # -- Uniform spread of multiple anchors on the same node side (ref-scrubbed connection-point accounting rule 3) --
    def _side_of(self, v, p):
        """Which border (r/l/b/t) of node v's box anchor p sits on."""
        cx, cy, hw, hh = self.N[v]
        on_x = abs(abs(p[0] - cx) - hw) <= abs(abs(p[1] - cy) - hh)
        if on_x:
            return "r" if p[0] > cx else "l"
        return "b" if p[1] > cy else "t"

    def _edge_stats(self, i, routes):
        """Hard-gate summary of edge i's current route: (press, min_clear, ang_min, cross, mutual_sep).

            W1 (2026-12-10): the press/clearance scan and the mutual-pair
            separation are memoized per exact route content (the gate
            ladder re-reads the same edge state many times per repair
            attempt; self.N / self.edges are fixed per router, so the
            scan is a pure function of edge i's own polyline, and msep
            of the two mutual polylines).  Content-keyed, any mutation
            misses naturally, bounded clear keeps memory flat (same
            caliber as _edge_world).  The crossing count stays on the
            _poly_cross_world seg grid.
        """
        a, b = self.edges[i]
        pts = routes[i]["points"]
        ck = tuple(map(tuple, pts))
        pcache = getattr(self, "_press_cache", None)
        if pcache is None:
            pcache = self._press_cache = {}
        pent = pcache.get((i, ck))
        if pent is not None:
            press, min_clr = pent
        else:
            samples = sample_polyline(pts)
            press, min_clr = 0, None
            for v, (cx, cy, hw, hh) in self.N.items():
                if v in (a, b):
                    continue
                for (px, py) in samples:
                    d = dist_point_rect(px, py, cx, cy, hw + PRESS_MARGIN,
                                        hh + PRESS_MARGIN)
                    if d <= ROUND_GUARD:
                        press += 1
                        break
                    min_clr = d if min_clr is None else min(min_clr, d)
            if len(pcache) >= 4096:
                pcache.clear()
            pcache[(i, ck)] = (press, min_clr)
        ang_min = min(self._anchor_angle(a, pts[0], pts[0], pts[1]),
                      self._anchor_angle(b, pts[-1], pts[-1], pts[-2]))
        cross = 0
        for j, o in routes.items():
            if j == i or self.edges[j][0] in self.edges[i] or \
                    self.edges[j][1] in self.edges[i]:
                continue
            if self._poly_cross_world(pts, j, o["points"]):
                cross += 1
        msep = None
        j = self.eidx.get((b, a))
        if j is not None and j in routes and j != i:
            pts_j = routes[j]["points"]
            ckj = tuple(map(tuple, pts_j))
            mcache = getattr(self, "_msep_cache", None)
            if mcache is None:
                mcache = self._msep_cache = {}
            ment = mcache.get((i, ck, ckj))
            if ment is not None:
                msep = ment
            else:
                msep = min_pair_dist(sample_polyline(pts, step=4),
                                     sample_polyline(pts_j, step=4))
                if len(mcache) >= 2048:
                    mcache.clear()
                mcache[(i, ck, ckj)] = msep
        return (press, min_clr, ang_min, cross, msep)

    def fan_spread(self, routes, frozen=()):
        """Same node side with >= 2 anchors: sort by the other endpoint's azimuth and spread symmetrically on both sides of the midpoint along the border tangent.

                2026-11-06 connection-point accounting hard rule 3 (jacky): multiple outgoing lines on the same node must not pile up at the
                same border midpoint -- spread uniformly with step FAN_STEP, clamped inside the border at +/-(half-3).
                2026-11-09 ref-scrubbed (jacky): slot ORDER is azimuth-monotone -- on t/b borders by the other box center's horizontal
                offset, on r/l borders by its vertical offset -- so anchor order along the border always matches the targets'
                left/right (top/bottom) positions (the former incidence-angle key could invert neighbours and produce a
                visible X crossing, classic-cld adopters box). After spreading, every
                edge rechecks the hard gates (press/clearance/anchor angle/no crossing increase/mutual separation >= 4px); on any violation
                the whole node falls back to border-midpoint anchors (deterministic: fixed traversal order + fixed step, no RNG).
                frozen edges (constructed routes / user waypoints) are untouched.

                ref-scrubbed: frozen edges' anchors on the same node side OCCUPY their
                position. A fan whose middle slot lands on a frozen anchor produced a
                V-shaped co-point at the border midpoint (classic-cld: the frozen spine
                rate->adopters leaves rate's top-border midpoint while the 3-slot fan
                held word->rate on the same midpoint; same pattern at adopters' bottom).
                On conflict the whole fan gives way: deterministic candidate shifts
                (+FAN_STEP/2 preferred, then -FAN_STEP/2, then whole steps), each
                candidate band-scaled as a whole (slot order and equal spacing
                preserved) and rechecked against the same hard gates; a candidate that
                still lands within MIN_FROZEN_ANCHOR_SEP of a frozen anchor is skipped.
                No frozen anchors / no conflict -> byte-for-byte the previous behavior.
        """
        # ref-scrubbed: index the frozen edges' anchors by (node, side) so the
        # fan slot assignment below can treat them as occupied positions.
        # Stored as (anchor point, other-endpoint node id) so the group loop
        # can also check azimuth monotonicity across the frozen anchors.
        frozen_side = {}
        for i2 in sorted(routes.keys()):
            if i2 not in frozen:
                continue
            pts2 = routes[i2]["points"]
            a2, b2 = self.edges[i2]
            for end2, p2 in (("a", pts2[0]), ("b", pts2[-1])):
                v2 = a2 if end2 == "a" else b2
                other2 = b2 if end2 == "a" else a2
                frozen_side.setdefault((v2, self._side_of(v2, p2)),
                                       []).append((tuple(p2), other2))
        # ref-scrubbed: arc-kind routes are NOT slot-slidable. Sliding only the
        # anchor endpoint of a smooth Q-arc leaves the curve (and its ctrl
        # point) shaped for the OLD anchor -- measured on classic-cld
        # crowding<->fundamental: the anchor slid 519.3->508.0 while the arc
        # body stayed, departure skew 5.3->33.4 deg, and the mutual pair's
        # two lines converged 12.0->7.3px (the lens "twisted arrow" defect).
        # Arc anchors therefore OCCUPY their position (same accounting as
        # frozen anchors below: MIN_FROZEN_ANCHOR_SEP clearance + merged
        # azimuth monotonicity) and the fan spreads only the
        # implicitly-reshaping routes (straight lines) around them.
        for i2 in sorted(routes.keys()):
            if i2 in frozen or routes[i2].get("kind") != "arc":
                continue
            pts2 = routes[i2]["points"]
            a2, b2 = self.edges[i2]
            for end2, p2 in (("a", pts2[0]), ("b", pts2[-1])):
                v2 = a2 if end2 == "a" else b2
                other2 = b2 if end2 == "a" else a2
                frozen_side.setdefault((v2, self._side_of(v2, p2)),
                                       []).append((tuple(p2), other2))
        groups = {}
        # R-B vertical guard (jacky 2026-12-18, credit BEST board): a
        # straight line whose two boxes share the same grid column x and
        # whose anchor sits on the top/bottom border midpoint is a clean
        # same-column vertical -- the ideal form.  Router already delivers
        # it vertical (measured: invest->gdp / conf->risk / rate->credit
        # all MID/MID from route_all); fanning it into a golden slot
        # produced the golden zigzag jacky flagged.  Such entries are
        # PINNED at offset 0: excluded from the slidable slots and
        # occupying the mid position (same clearance/azimuth accounting
        # as frozen anchors) so the rest of the fan spreads around them.
        # Groups with no pinned entry follow the historical path
        # byte-for-byte.
        pinned = set()
        for i in sorted(routes.keys()):
            if i in frozen or routes[i].get("kind") == "arc":
                continue
            pts = routes[i]["points"]
            a, b = self.edges[i]
            na, nb = self.N[a], self.N[b]
            if abs(na[0] - nb[0]) > 1.0:
                continue
            for end, p in (("a", pts[0]), ("b", pts[-1])):
                v = a if end == "a" else b
                side = self._side_of(v, p)
                if side not in ("t", "b"):
                    continue
                if abs(p[0] - self.N[v][0]) > 2.0:
                    continue
                pinned.add((i, end))
                frozen_side.setdefault((v, side), []).append(
                    (tuple(p), b if end == "a" else a))
        for i in sorted(routes.keys()):
            if i in frozen or routes[i].get("kind") == "arc":
                continue
            pts = routes[i]["points"]
            a, b = self.edges[i]
            for end, p in (("a", pts[0]), ("b", pts[-1])):
                if (i, end) in pinned:
                    continue
                v = a if end == "a" else b
                groups.setdefault((v, self._side_of(v, p)), []).append(
                    (i, end, tuple(p)))
        for (v, side), entries in sorted(groups.items()):
            # ref-scrubbed: single-entry groups join when frozen/arc anchors
            # occupy the same (node, side) -- the occupied-slot accounting
            # (clearance >= MIN_FROZEN_ANCHOR_SEP + merged azimuth
            # monotonicity) must also cover the 1-slidable + N-frozen case
            # (renewable-resource harvest box: the frozen lens arc and the
            # detour poly both landed on the border midpoint -> the poly's
            # final segment ran into the arc's arrival, a T-junction the
            # shared-endpoint exemption hides from the old caliber). Groups
            # with no frozen anchors on their side keep the >= 2 rule.
            if len(entries) < 2 and not frozen_side.get((v, side)):
                continue
            cx, cy, hw, hh = self.N[v]
            vertical = side in ("r", "l")
            half_len = (hh if vertical else hw) - 3

            def _azi_key(ent):
                # ref-scrubbed: slot order must be monotone with the other
                # endpoint's azimuth (not the route segment's incidence
                # angle): on a horizontal border (t/b) sort by the other
                # box center's horizontal offset, on a vertical border
                # (r/l) by its vertical offset, ascending = left-to-right /
                # top-to-bottom slot order. The incidence-angle key could
                # invert left/right neighbours (classic-cld adopters box:
                # word vs potential anchors swapped -> visible X crossing
                # under the box). Tie-break by edge index (deterministic).
                i2, end, _p = ent
                a2, b2 = self.edges[i2]
                ox, oy, _ow, _oh = self.N[b2 if end == "a" else a2]
                # ref-scrubbed: entry-side (target-end) tie-break -- when two
                # fan members' other-box azimuths tie (both boxes centered on
                # the border axis), the box-center key cannot order them and
                # the index tie-break inverted neighbours whose ROUTES
                # approach from opposite sides (population-logistic births
                # box: the detour poly arrives from the right, the direct
                # line from straight above -> visible X). Secondary key = the
                # approach point's projection (the polyline point just before
                # the anchor): for straight lines this is the other border
                # anchor (azimuth-consistent), for detour routes it is the
                # last via -- the direction the line actually comes from.
                pts2 = routes[i2]["points"]
                ap = pts2[1] if end == "a" else pts2[-2]
                proj = (ap[1] - cy) if vertical else (ap[0] - cx)
                return ((oy - cy) if vertical else (ox - cx)), proj, i2
            ents = sorted(entries, key=_azi_key)
            k = len(ents)
            # ref-scrubbed: keep the fan inside the ref-scrubbed mid-band
            # (+/- 1/4 of the owning box dimension, the CI in-band gate):
            # when the fan half-span exceeds the band, scale the whole fan
            # uniformly into it (monotone slot order and equal spacing are
            # preserved, no stacking; deterministic).
            band = (hh if vertical else hw) / 2.0
            # ref-scrubbed: frozen anchors on this same node side occupy their
            # tangent offset; the fan must not land on them (V co-point).
            frozen_offs = []
            for _pf, _of in frozen_side.get((v, side), ()):
                frozen_offs.append((_pf[1] - cy) if vertical
                                   else (_pf[0] - cx))
            _frozen_az = []
            for _pf, _of in frozen_side.get((v, side), ()):
                ox2, oy2, _ow2, _oh2 = self.N[_of]
                _frozen_az.append(((oy2 - cy) if vertical else (ox2 - cx),
                                   (_pf[1] - cy) if vertical
                                   else (_pf[0] - cx)))

            # its slot base is the CURRENT anchor position (not the border
            # midpoint): with no frozen conflict it must reproduce the
            # incoming position byte-for-byte (offs == [base] restores it),
            # and on conflict the candidate ladder shifts it off the frozen
            # anchor while staying clamped inside the border.
            k1_base = 0.0
            if k == 1:
                _p0 = ents[0][2]
                k1_base = (_p0[1] - cy) if vertical else (_p0[0] - cx)

            def _offs_for(shift):
                if k == 1:
                    return [max(-half_len, min(half_len, k1_base + shift))]
                raw = [(t2 - (k - 1) / 2.0) * FAN_STEP + shift
                       for t2 in range(k)]
                half_span = max(abs(o) for o in raw)
                if half_span > band:
                    raw = [o * band / half_span for o in raw]
                return raw

            def _frozen_conflict(offs):
                # (a) clearance: no slot within MIN_FROZEN_ANCHOR_SEP of a
                # frozen anchor (kills the V co-point);
                # (b) azimuth monotonicity ACROSS the frozen anchors (the
                # ref-scrubbed rule extended): slots that would move to the
                # opposite side of a frozen anchor from their target box
                # produce a line crossing that edge (its shared-endpoint
                # exemption hides it from _edge_stats), so merged
                # (position, other-box azimuth) must stay monotone.
                for o in offs:
                    for f in frozen_offs:
                        if abs(o - f) < MIN_FROZEN_ANCHOR_SEP:
                            return True
                merged = [(o, az) for o, az in
                          zip(offs, [(_azi_key(e)[0]) for e in ents])]
                merged += [(f, az) for az, f in _frozen_az]
                merged.sort()
                for m1, m2 in zip(merged, merged[1:]):
                    if m2[1] < m1[1] - 1e-9:
                        return True
                return False

            # ref-scrubbed: a single-slidable-entry fan is give-way-only --
            # and with NO frozen conflict at the current slot it is skipped
            # entirely: rewriting the anchor through offs == [base] would
            # flip the coordinate's int/float JSON face (limits-to-growth
            # word->rate measured: geometry identical, layout.json bytes
            # drifted). Only a real conflict enters the candidate ladder.
            if (k == 1
                    and not (frozen_offs
                             and _frozen_conflict(_offs_for(0.0)))):
                continue
            # candidate give-way shifts, deterministic: centered first, then
            # half-steps (right preferred), then whole steps. Shift 0 with no
            # frozen anchors / no conflict reproduces the previous offs
            # exactly (byte-for-byte zero drift for unaffected figures).
            cand_shifts = [0.0]
            if frozen_offs and _frozen_conflict(_offs_for(0.0)):
                cand_shifts += [FAN_STEP / 2.0, -FAN_STEP / 2.0,
                                FAN_STEP, -FAN_STEP,
                                1.5 * FAN_STEP, -1.5 * FAN_STEP]
            before = {i2: [list(p) for p in routes[i2]["points"]]
                      for i2, _e, _p in ents}
            stats_before = {i2: self._edge_stats(i2, routes)
                            for i2, _e, _p in ents}
            ok = False
            for shift in cand_shifts:
                offs = _offs_for(shift)
                if _frozen_conflict(offs):
                    continue
                for i2, pts_b in before.items():
                    routes[i2]["points"] = [list(p) for p in pts_b]
                for (i2, end, _p), off in zip(ents, offs):
                    pts2 = routes[i2]["points"]
                    idx = 0 if end == "a" else len(pts2) - 1
                    if vertical:
                        pts2[idx] = [pts2[idx][0],
                                     max(cy - half_len, min(cy + half_len,
                                                            cy + off))]
                    else:
                        pts2[idx] = [max(cx - half_len, min(cx + half_len,
                                                            cx + off)),
                                     pts2[idx][1]]
                ok = True
                for i2, _e, _p in ents:
                    # T4: unified delivery-gate caliber (docs/routing-gates.md G-FAN;
                    # no own-box check -- registered caliber gap)
                    if not _gates.edge_gate_check(
                            self, i2, routes,
                            _gates.GateBaseline(stats={i2: stats_before[i2]}),
                            _gates.FAN_SPREAD):
                        ok = False
                        break
                if ok:
                    break
            if not ok:
                for i2, pts_b in before.items():
                    routes[i2]["points"] = pts_b
        return routes

    def _pt_in_band(self, v, p):
        """Whether anchor p is already inside the border's +/- 1/4 band (and on the border)."""
        q = self._band_clamp_pt(v, p)
        return abs(q[0] - p[0]) <= 1e-6 and abs(q[1] - p[1]) <= 1e-6

    def _own_box_ok(self, i, routes):
        """No intrusion into the own box interior (ref-scrubbed): _edge_stats only counts other-box press,
                but after in-band anchor clamping + ctrl following, the arc tangent can dip into the own box (measured on classic-cld
                crowding->quickfix), so the delivery gate must add an own-box interior check -- the same
                accounting as _evaluate's own-box rule (interior sample points + PRESS_MARGIN/ROUND_GUARD)."""
        pts = routes[i]["points"]
        a, b = self.edges[i]
        samples = sample_polyline(pts)[1:-1]
        for v in (a, b):
            cx, cy, hw, hh = self.N[v]
            for (px, py) in samples:
                if dist_point_rect(px, py, cx, cy,
                                   hw + PRESS_MARGIN, hh + PRESS_MARGIN) \
                        <= ROUND_GUARD:
                    return False
        return True

    def _anchors_in_band(self, i, routes):
        pts = routes[i]["points"]
        for idx in (0, len(pts) - 1):
            v = self.edges[i][0] if idx == 0 else self.edges[i][1]
            if not self._pt_in_band(v, pts[idx]):
                return False
        return True

    def _band_candidates(self, a, b, idx):
        """ref-scrubbed mutual-pair in-band candidates.

                line/arc: for every anchor variant, first pull into the band via _band_clamp_pt, then recompute the geometry on the
                new chord (pure filtering is not enough -- under a narrow box's +/- 1/4 band almost all raw variants are out-of-band; on
                classic-cld crowding, band width 48px vs variant offsets 30-55px left only 2 candidates measured); arc takes both side
                signs (nested arcs = the mutual-separation escape hatch under in-band accounting; the north arc's tangent stabbing into the box
                is already sealed by the _own_box_ok hard gate). vg/poly/wrap corridor families: anchors are decided by the corridor structure,
                midpoints cannot be recomputed with the anchors, so only those whose anchors are naturally in-band are kept (side-margin
                midpoint poly etc.). Called only by _reroute_pair_band (the delivery clamping-failure fallback); not in the regular candidate pool.
        """
        out = []
        seen = set()
        mutual = (min(a, b), max(a, b)) in self.mutual
        for pa, pb in self._anchor_variants(a, b):
            pa2 = pa if self._pt_in_band(a, pa) else self._band_clamp_pt(a, pa)
            pb2 = pb if self._pt_in_band(b, pb) else self._band_clamp_pt(b, pb)
            cands = [("line", [pa2, pb2], pa2, pb2)]
            vx, vy = pb2[0] - pa2[0], pb2[1] - pa2[1]
            dist = math.hypot(vx, vy)
            if dist > EPS:
                ux, uy = norm(-vy, vx)
                ks = tuple(dict.fromkeys((adaptive_arc_k(dist),) + ARC_KS))
                for k in ks:
                    for s in (1, -1):
                        ctrl = [(pa2[0] + pb2[0]) / 2 + ux * k * dist * s,
                                (pa2[1] + pb2[1]) / 2 + uy * k * dist * s]
                        cands.append(("arc", quad_points(pa2, ctrl, pb2),
                                      pa2, pb2, ctrl))
                        if mutual:
                            ctrl_m = [(pa2[0] + pb2[0]) / 2 - ux * k * dist * s,
                                      (pa2[1] + pb2[1]) / 2 - uy * k * dist * s]
                            cands.append(("arc", quad_points(pa2, ctrl_m, pb2),
                                          pa2, pb2, ctrl_m))
            for cand in cands:
                key = (cand[0], tuple(map(tuple, cand[1])))
                if key not in seen:
                    seen.add(key)
                    out.append(cand)
        for cand in self._candidates(a, b, idx):
            if cand[0] in ("line", "arc"):
                continue
            if not (self._pt_in_band(a, cand[2]) and
                    self._pt_in_band(b, cand[3])):
                continue
            key = (cand[0], tuple(map(tuple, cand[1])))
            if key not in seen:
                seen.add(key)
                out.append(cand)
        return out

    def _reroute_pair_band(self, routes, i, j):
        """Delivery fallback: mutual-pair local re-routing on in-band anchors (ref-scrubbed).

                Enabled when every tier of the midband_reanchor ladder clamping fails (out-of-band anchors cannot be clamped past the hard
                gate -- the lens arc's tangent stabbing into the box falls back): only these two edges are rebuilt with in-band candidates,
                a greedy two passes (i fixed -> j fixed against the new i -> re-evaluate) picks the best combination; the hard gates match the
                delivery accounting (press/clearance/anchor angle/no crossing increase/mutual separation >= 4px), falling back to the
                original routes when unsolvable. Deterministic: fixed candidate order + fixed scoring, no RNG. Other edges are untouched (the structural guarantee of zero drift on the other 18 graphs).
        """
        a, b = self.edges[i]
        ctx = {}
        for k2, r in routes.items():
            if k2 in (i, j):
                continue
            segs = list(zip(r["points"][:-1], r["points"][1:]))
            bb = [(min(p[0], q[0]), min(p[1], q[1]),
                   max(p[0], q[0]), max(p[1], q[1])) for p, q in segs]
            ctx[k2] = (segs, bb)
        cands_i = self._band_candidates(a, b, i)
        cands_j = self._band_candidates(b, a, j)
        keep_i, keep_j = routes[i], routes[j]
        st_i0 = self._edge_stats(i, routes)
        st_j0 = self._edge_stats(j, routes)

        def gates_ok():
            # T4: unified delivery-gate caliber (docs/routing-gates.md G-PAIR-BAND)
            for k2, st0 in ((i, st_i0), (j, st_j0)):
                if not _gates.edge_gate_check(
                        self, k2, routes,
                        _gates.GateBaseline(stats={k2: st0}),
                        _gates.PAIR_BAND):
                    return False
            return True

        def pick(ii, aa, bb, cands, other):
            sib = sample_polyline(routes[other]["points"], step=12)
            best = None
            for cand in cands:
                # Card B P1: exact lower-bound prune (see _cand_lb) -- a
                # candidate whose bound already loses to the incumbent
                # cannot pass the strict-improvement test below, so
                # skipping it changes no outcome (the incumbent here only
                # holds gate-passing candidates; a skipped candidate that
                # would have passed gates still cannot beat it).
                if best is not None:
                    lb = self._cand_lb(cand, aa, bb)
                    if lb >= best[0] - EPS + 1e-6:
                        continue
                sc, info = self._evaluate(cand, aa, bb, ctx, sib)
                if info is None:
                    continue
                old = routes[ii]
                routes[ii] = info
                ok = gates_ok()
                routes[ii] = old
                if ok and (best is None or sc < best[0] - EPS):
                    best = (sc, info)
            return best

        done = False
        for _pass in (0, 1):
            r1 = pick(i, a, b, cands_i, j)
            if r1 is None:
                break
            routes[i] = r1[1]
            r2 = pick(j, b, a, cands_j, i)
            if r2 is None:
                routes[i] = keep_i
                break
            routes[j] = r2[1]
        else:
            done = routes[i] is not keep_i and routes[j] is not keep_j \
                and gates_ok()
        if not done:
            routes[i] = keep_i
            routes[j] = keep_j
        return done

    # -- ref-scrubbed rework 1: cost allocation admitting "straight-line feasible" candidates for mutual pairs --
    def mutual_straight_reroute(self, routes, frozen=()):
        """Mutual-pair straight-line reassignment (WS3: when a straight line is feasible the polyline must not win on score; polyline = last resort).

                In the v0.7.3 candidate pool, all line-family anchor variants hang on the baseline-direction borders (the direction exit
                border of _anchors x the peer's entry border, _offset_anchors only moves along the same border's tangent); cross-border
                anchor combinations (e.g. a's left-midpoint x b's top-midpoint) simply are not in the pool -- mutual pairs get pushed
                by PAIR_SEP_W into poly side-lane detours (measured on classic-cld quickfix->crowding: a 298px polyline vs a 101px
                natural straight line, with the polyline truly crossing already-routed lines). This channel is enabled only for
                mutual-pair edges whose current route is a polyline (poly/vg/wrap): enumerate the two boxes' four border-midpoint anchors x
                straight-line candidates (midpoints are naturally in the +/- 1/4 band); the replacement happens only if the delivery hard
                gates (press 0/clearance/anchor angle/no crossing increase/mutual separation >= 4/own box) all pass and the total score is
                strictly better than the current route; with no feasible straight line, return as-is (byte-for-byte unchanged). The sibling
                edge (reverse edge) is rechecked in the same batch -- the separation/crossing/clearance gates must not regress because this
                edge switched routes (rework 2 accounting). Deterministic: fixed edge order + fixed enumeration order, no RNG. Invoked only
                in the enhanced (spine-construct) domain; the other engines are structurally zero-drift.
        """
        for i in sorted(routes.keys()):
            if i in frozen:
                continue
            a, b = self.edges[i]
            if (min(a, b), max(a, b)) not in self.mutual:
                continue
            cur = routes[i]
            if cur.get("kind") not in ("poly", "vg", "wrap"):
                continue
            j = self.eidx.get((b, a))
            if j is None or j in frozen:
                continue
            # Evaluation context: the other routed segments + bboxes (for _evaluate crossing/press checks)
            ctx = {}
            for k2, r in routes.items():
                if k2 in (i, j):
                    continue
                segs = list(zip(r["points"][:-1], r["points"][1:]))
                bb = [(min(p[0], q[0]), min(p[1], q[1]),
                       max(p[0], q[0]), max(p[1], q[1])) for p, q in segs]
                ctx[k2] = (segs, bb)
            sib = sample_polyline(routes[j]["points"], step=12)
            # Reference score of the current route (same _evaluate weights; the vg corner/fillet fields
            # are padded as empty shells -- scoring only consumes kind/points)
            cur_cand = (cur.get("kind", "poly"), cur["points"],
                        cur["points"][0], cur["points"][-1],
                        {"corner_pts": [], "fillets": []})
            cur_sc, _ = self._evaluate(cur_cand, a, b, ctx, sib)
            cur_cross = cur.get("cross", 0)
            st_j0 = self._edge_stats(j, routes)

            def mids(v):
                cx, cy, hw, hh = self.N[v]
                return {"t": [cx, cy - hh], "b": [cx, cy + hh],
                        "l": [cx - hw, cy], "r": [cx + hw, cy]}

            ma, mb = mids(a), mids(b)
            best = None
            for sa in ("t", "b", "l", "r"):
                for sb in ("t", "b", "l", "r"):
                    pa, pb = ma[sa], mb[sb]
                    if abs(pa[0] - pb[0]) < EPS and abs(pa[1] - pb[1]) < EPS:
                        continue
                    cand = ("line", [pa, pb], pa, pb)
                    sc, info = self._evaluate(cand, a, b, ctx, sib)
                    if info is None or info.get("press", 0):
                        continue
                    mc = info.get("min_clear")
                    if mc is not None and mc < self.cl - 1e-6:
                        continue          # hard gate: edge-box clearance
                    if min(info.get("ang_a", 0.0),
                           info.get("ang_b", 0.0)) < ANCHOR_MIN_DEG:
                        continue          # hard gate: anchor smoothness
                    if sc >= cur_sc - EPS:
                        continue          # WS3: the total score must strictly beat the current route
                    old = routes[i]
                    routes[i] = info
                    # T4: unified delivery-gate caliber (docs/routing-gates.md
                    # G-MUTUAL-STRAIGHT): press==0 absolute; per-edge crossing cap
                    # (i: the replaced route's _evaluate cross; j: the pre-change
                    # _edge_stats cross -- two accountings, preserved verbatim).
                    ok = True
                    for k2 in (i, j):
                        if not _gates.edge_gate_check(
                                self, k2, routes,
                                _gates.GateBaseline(cross_cap={i: cur_cross,
                                                               j: st_j0[3]}),
                                _gates.MUTUAL_STRAIGHT):
                            ok = False
                            break
                    routes[i] = old
                    if ok and (best is None or sc < best[0] - EPS):
                        best = (sc, info)
            if best is not None:
                routes[i] = best[1]
        return routes

    def midband_reanchor(self, routes, frozen=(), enhanced=True):
        """Delivery-layer connection-point accounting (ref-scrubbed): anchors clamped into the edge-midpoint +/- 1/4 edge-length band.

                jacky: "the points where lines attach to boxes should also prefer each border's midpoint; avoid the corners
                possible." The routing decision layer keeps the legacy exit geometry (candidate coverage unchanged); before delivery, this channel
                clamps out-of-band anchors along their own border tangent into the +/- 1/4 band -- corners are excluded wholesale (in-band anchors
                can never hug a corner). Per-edge hard-gate recheck (press/clearance/anchor angle/no crossing increase/mutual separation >= 4px).

                ref-scrubbed rework (rejected in jacky's second review): three stages --
                Tier 0 "baseline accounting": the original v0.7.2 semantics (endpoint clamping, ctrl untouched, the original hard-gate set)
                runs first and delivers on success (the guarantee that the other 18 graphs stay byte-for-byte identical to v0.7.2);
                Tier 1 "enhanced ladder": enabled only on baseline failure / still out-of-band -- (1) for arcs (ctrl present), the ctrl
                translates in lockstep with anchor clamping (preserving the departure tangent) and dense points are re-discretized from the
                Bezier (the old version only moved the endpoint samples, leaving the arc geometry disconnected from ctrl); (2) step in a
                ladder along the border toward the border midpoint (REANCHOR_STEP=4px, capped at half the band), retrying tier by tier with
                the gate set augmented by the own-box interior check (_edge_stats only counts other-box press; after ctrl follows, the tangent
                can dip into the own box, measured on classic-cld); (3) all tiers failing -> mutual-pair in-band local re-routing
                (_reroute_pair_band). Deterministic: fixed edge order + fixed tier order, no RNG.
                frozen edges (constructed routes / waypoints) are untouched -- the symmetric-mode constructed arcs already carry their own
                chord-coordinate mapping accounting.
        """
        handled = set()
        for i in sorted(routes.keys()):
            if i in frozen or i in handled:
                continue
            before_pts = [list(p) for p in routes[i]["points"]]
            before = self._edge_stats(i, routes)
            ctrl0 = routes[i].get("ctrl")
            # -- Tier 0: baseline accounting (original v0.7.2 semantics, byte-identical on success) --
            baseline_done = False
            if self._anchors_in_band(i, routes):
                continue                     # already in band, no clamping needed
            pts = [list(p) for p in before_pts]
            changed = False
            for idx in (0, len(pts) - 1):
                v = self.edges[i][0] if idx == 0 else self.edges[i][1]
                cx, cy, hw, hh = self.N[v]
                p = pts[idx]
                dxo, dyo = p[0] - cx, p[1] - cy
                on_x = abs(abs(dxo) - hw) <= abs(abs(dyo) - hh)
                if on_x:
                    lim = hh / 2.0
                    np_ = [p[0], cy + max(-lim, min(lim, dyo))]
                else:
                    lim = hw / 2.0
                    np_ = [cx + max(-lim, min(lim, dxo)), p[1]]
                if abs(np_[0] - p[0]) > 1e-9 or abs(np_[1] - p[1]) > 1e-9:
                    pts[idx] = np_
                    changed = True
            if changed:
                routes[i]["points"] = pts
                # T4: unified delivery-gate caliber (docs/routing-gates.md
                # G-MIDBAND-T0; no own-box check -- registered caliber gap)
                ok = _gates.edge_gate_check(
                    self, i, routes,
                    _gates.GateBaseline(stats={i: before}),
                    _gates.MIDBAND_TIER0)
                if ok:
                    baseline_done = True
                else:
                    routes[i]["points"] = before_pts
            if baseline_done:
                continue
            if not enhanced:
                continue     # not spine-wing: stop at the baseline accounting (the other 18 graphs stay byte-identical)
            # -- Tier 1: enhanced ladder (ctrl follows + own_box gate) --
            for k in range(0, 9):
                pts = [list(p) for p in before_pts]
                changed = False
                for idx in (0, len(pts) - 1):
                    v = self.edges[i][0] if idx == 0 else self.edges[i][1]
                    cx, cy, hw, hh = self.N[v]
                    p = pts[idx]
                    dxo, dyo = p[0] - cx, p[1] - cy
                    on_x = abs(abs(dxo) - hw) <= abs(abs(dyo) - hh)
                    if on_x:
                        lim = hh / 2.0
                        np_ = [p[0], cy + max(-lim, min(lim, dyo))]
                        if k:
                            t = np_[1] - cy
                            step = max(-lim, min(lim,
                                                 t - (REANCHOR_STEP if t > 0
                                                      else -REANCHOR_STEP) * k))
                            np_[1] = cy + step
                    else:
                        lim = hw / 2.0
                        np_ = [cx + max(-lim, min(lim, dxo)), p[1]]
                        if k:
                            t = np_[0] - cx
                            step = max(-lim, min(lim,
                                                 t - (REANCHOR_STEP if t > 0
                                                      else -REANCHOR_STEP) * k))
                            np_[0] = cx + step
                    if abs(np_[0] - p[0]) > 1e-9 or abs(np_[1] - p[1]) > 1e-9:
                        pts[idx] = np_
                        changed = True
                if not changed:
                    if k == 0:
                        break            # already in band, no clamping needed
                    continue
                # Arcs: ctrl translates in lockstep (sum of the endpoint displacement vectors) + dense re-discretized, keeping the geometry consistent
                if ctrl0 is not None:
                    da = [pts[0][0] - before_pts[0][0],
                          pts[0][1] - before_pts[0][1]]
                    db = [pts[-1][0] - before_pts[-1][0],
                          pts[-1][1] - before_pts[-1][1]]
                    ctrl = [ctrl0[0] + da[0] + db[0], ctrl0[1] + da[1] + db[1]]
                    pts = quad_points(pts[0], ctrl, pts[-1])
                    routes[i]["ctrl"] = ctrl
                routes[i]["points"] = pts
                # T4: unified delivery-gate caliber (docs/routing-gates.md G-MIDBAND-T1)
                ok = _gates.edge_gate_check(
                    self, i, routes,
                    _gates.GateBaseline(stats={i: before}),
                    _gates.MIDBAND_CLAMP)
                if ok:
                    break
                routes[i]["points"] = before_pts
                if ctrl0 is not None:
                    routes[i]["ctrl"] = list(ctrl0)
            # Every ladder tier failed (final state still out-of-band) -> mutual-pair in-band local re-routing fallback
            if not self._anchors_in_band(i, routes):
                a_, b_ = self.edges[i]
                j = self.eidx.get((b_, a_))
                if j is not None and j not in frozen and j not in handled:
                    if self._reroute_pair_band(routes, i, j):
                        handled.add(j)
        return routes

    LANE_STEP = 24.0              # px between nested skip-arc lanes

    def _skip_lanes(self):
        """P3-2 port-first prototype: nested skip-arc lanes per (departure
        node, corridor axis) family of chord-blocked edges.  The LONGEST
        sweep takes the outermost lane (largest bulge); each member's bulge
        = family baseline (smallest member-feasible bulge on the family's
        majority side) + rank * LANE_STEP.  Deterministic; computed once."""
        if self._lanes is not None:
            return self._lanes
        fams = {}
        for i, (a, b) in enumerate(self.edges):
            rects = [n for v, n in self.N.items() if v not in (a, b)]
            pa, pb = self._anchors(a, b, 0)
            pts = sample_polyline([pa, pb])
            if not any(min(dist_point_rect(px, py, cx, cy, hw, hh)
                           for (px, py) in pts) < self.cl
                       for (cx, cy, hw, hh) in rects):
                continue
            aks = analytic_arc_ks(pa, pb, rects)
            if not aks:
                continue
            dist = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) or 1.0
            axis = "v" if abs(pb[0] - pa[0]) <= abs(pb[1] - pa[1]) else "h"
            fams.setdefault((a, axis), []).append((i, dist, aks, pa, pb))
        lanes = {}
        for (node, axis), members in fams.items():
            # mutual pairs are lens-constrained: the bow side is FIXED by
            # the lens convention (+1) and only the bulge may vary -- the
            # family nesting rule must not re-side them (measured:
            # water->desal was given a side -1 248px sweep that crossed
            # its whole water fan).
            members = [m for m in members
                       if (min(self.edges[m[0]]), max(self.edges[m[0]]))
                       not in self.mutual]
            for i, dist, aks, _pa, _pb in [m for m in members
                                           if (min(self.edges[m[0]]),
                                               max(self.edges[m[0]]))
                                           in self.mutual]:
                if 1 in aks:
                    lanes[i] = (1, analytic_bulge_of(aks[1], dist))
        for (node, axis), members in fams.items():
            if len(members) < 2:
                for i, _d, aks, _pa, _pb in members:
                    s = sorted(aks)[0]
                    lanes[i] = (s, analytic_bulge_of(aks[s], _d))
                continue
            members.sort(key=lambda t: -t[1])
            # P3-2 port-first, exterior-lane rule (the human skip-arc
            # insight): when the family sits in the OUTERMOST occupied
            # column, the canvas-exterior side is conflict-free by
            # construction (no crossing edge can ever enter it) -- prefer
            # it over the interior corridor where couplers live.
            pref = self._exterior_side(node, axis, members)
            majority = pref if (pref is not None
                                and sum(1 for _i, _d, aks, _pa, _pb in members
                                        if pref in aks) >= len(members) / 2.0) \
                else (1 if sum(1 for _i, _d, aks, _pa, _pb in members
                               if 1 in aks) >= len(members) / 2.0 else -1)
            usable = [m for m in members if majority in m[2]]
            if len(usable) < 2:
                for i, _d, aks, _pa, _pb in members:
                    s = sorted(aks)[0]
                    lanes[i] = (s, analytic_bulge_of(aks[s], _d))
                continue
            b_base = min(analytic_bulge_of(m[2][majority], m[1])
                         for m in usable)
            for rank, (i, dist, aks, _pa, _pb) in enumerate(usable):
                lanes[i] = (majority,
                            b_base + rank * self.LANE_STEP)
            for i, _d, aks, _pa, _pb in members:   # others: own side
                if i not in lanes:
                    s = sorted(aks)[0]
                    lanes[i] = (s, analytic_bulge_of(aks[s], _d))
        self._lanes = lanes
        return lanes

    def _exterior_side(self, node, axis, members):
        """(+1|-1|None): the canvas-exterior bow side for a family whose
        departure node is `node`.  For a vertical corridor: no boxes WEST
        of the node's column within the family's y-span => the west lane
        is exterior (nothing can ever cross it); likewise east."""
        if axis != "v":
            return None
        nx = self.N[node][0]
        y_lo, y_hi = math.inf, -math.inf
        for _i, _d, _aks, pa, pb in members:
            y_lo = min(y_lo, pa[1], pb[1])
            y_hi = max(y_hi, pa[1], pb[1])
        west = east = 0
        for (cx, cy, hw, hh) in self.N.values():
            if abs(cx - nx) <= hw + 1e-9:
                continue                      # the family's own column
            if cy + hh < y_lo or cy - hh > y_hi:
                continue                      # outside the family's y-span
            if cx < nx:
                west += 1
            elif cx > nx:
                east += 1
        if west == 0 and east > 0:
            x_dir = -1                        # exterior lane is WEST
        elif east == 0 and west > 0:
            x_dir = 1                         # exterior lane is EAST
        else:
            return None
        # map x-direction to a bow side: side s offsets the ctrl along
        # normal (ux, uy) = norm(-vy, vx); a vertical chord has ux = -sign(vy)
        _i, _d, aks, pa, pb = members[0]
        vy = pb[1] - pa[1]
        ux = -1.0 if vy > 0 else 1.0
        s = x_dir * ux
        if s in (-1, 1) and any(s in m[2] for m in members):
            return s
        return None


    def edge_local_reroute(self, routes, edges, frozen=(), sweeps=2):
        """P3-2 (2026-12-17): edge-local crossing-driven reroute -- the
        complement of coincide_reroute (which triggers on parallel
        adherence only).  For every edge holding >= 2 delivered visual
        crossing pairs (fan pairs included, the certificate caliber), try
        the reroute-channel candidates and accept the one with strictly
        fewer OWN visual pairs when its own delivered coincidence pairs do
        not increase.  Mutating a single edge changes only its own
        in/out-pairs, so the per-edge delta IS the canvas-total guard (no
        full-canvas recomputation needed).  Hard gates per candidate:
        press 0 / clearance >= cl / smooth >= 20deg.  User-frozen edges
        skipped; bounded by `sweeps` (2).  Returns the number of rerouted
        edges."""
        from .metrics import (_coincidence_span as _coin_span,
                              COINCIDE_SPAN as _COIN_SPAN)

        frozen_set = set(frozen)
        S = {}

        def qs(i):
            if i not in S:
                S[i] = [(float(int(round(px / 2.0)) * 2),
                         float(int(round(py / 2.0)) * 2))
                        for px, py in routes[i]["points"]]
            return S[i]

        def own_vis(i):
            pts_i = qs(i)
            bx0 = min(p[0] for p in pts_i)
            bx1 = max(p[0] for p in pts_i)
            by0 = min(p[1] for p in pts_i)
            by1 = max(p[1] for p in pts_i)
            n = 0
            for j in routes:
                if j == i:
                    continue
                pts_j = qs(j)
                if max(p[0] for p in pts_j) < bx0 \
                        or min(p[0] for p in pts_j) > bx1 \
                        or max(p[1] for p in pts_j) < by0 \
                        or min(p[1] for p in pts_j) > by1:
                    continue
                hit = False
                for s1 in zip(pts_i[:-1], pts_i[1:]):
                    for s2 in zip(pts_j[:-1], pts_j[1:]):
                        if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                            hit = True
                            break
                    if hit:
                        break
                if hit:
                    n += 1
            return n

        def coin_pairs_of(i):
            pts_i = qs(i)
            n = 0
            for j in routes:
                if j == i:
                    continue
                pts_j = qs(j)
                if _coin_span(pts_i, pts_j, 4.0) > _COIN_SPAN:
                    n += 1
            return n

        fixed = 0
        for _sweep in range(sweeps):
            own = {}
            for i in routes:
                own[i] = own_vis(i)
            improved = False
            for i, n_own in sorted(own.items(), key=lambda t: (-t[1], t[0])):
                if n_own < 2 or i in frozen_set:
                    continue
                a, b = self.edges[i]
                pre_coin = coin_pairs_of(i)
                pre_pts = list(routes[i]["points"])
                best = None
                for cand in self._reroute_candidates(a, b, i):
                    sc, info = self._evaluate(cand, a, b, {}, None)
                    if info is None or info.get("press", 0):
                        continue
                    mc = info.get("min_clear")
                    if mc is not None and mc < self.cl - 1e-6:
                        continue
                    if min(info.get("ang_a", 0.0),
                           info.get("ang_b", 0.0)) < ANCHOR_MIN_DEG - 1e-9:
                        continue
                    info["points"][0] = list(info["points"][0])
                    info["points"][-1] = list(info["points"][-1])
                    # P3-2: snap the candidate's endpoints to the nearest
                    # standard anchors of their boxes -- reroute-channel
                    # vg/line paths drift ~1px from the anchor variant
                    # (plan_route endpoint rounding) and the 0.75px
                    # membership tolerance rejects them (measured:
                    # water->desal [1129,890] vs n-g1 [1128,890])
                    for _v, _end in ((a, "a"), (b, "b")):
                        cx, cy, hw, hh = self.N[_v]
                        p_end = info["points"][0] if _end == "a"                             else info["points"][-1]
                        cands16 = _std_anchors(cx, cy, hw, hh)
                        _aid, ax, ay = min(
                            cands16,
                            key=lambda p: math.hypot(p[1] - p_end[0],
                                                     p[2] - p_end[1]))[0], 0, 0
                        _aid, ax, ay = min(
                            ((p[0], p[1], p[2]) for p in cands16),
                            key=lambda p: math.hypot(p[1] - p_end[0],
                                                     p[2] - p_end[1]))
                        if _end == "a":
                            info["points"][0] = [float(ax), float(ay)]
                        else:
                            info["points"][-1] = [float(ax), float(ay)]
                    S.pop(i, None)
                    own_n = own_vis(i)
                    coin_n = coin_pairs_of(i)
                    if own_n < n_own and coin_n <= pre_coin:
                        key = (own_n, sc)
                        if best is None or key < best[0]:
                            best = (key, info)
                    routes[i] = {"kind": routes[i]["kind"],
                                 "points": pre_pts}
                    S.pop(i, None)
                if best is not None:
                    info = best[1]
                    if info.get("kind") == "vg"                             and "vg_corners" not in info:
                        # reroute-channel vg variants carry no corner
                        # stash; deliver as a polyline ("line" kind) --
                        # the assembly requires vg_corners for kind vg
                        info = dict(info)
                        info["kind"] = "line"
                    routes[i] = info
                    S.pop(i, None)
                    fixed += 1
                    improved = True
            if not improved:
                break
        return fixed
    def fan_arc_nest(self, routes, frozen=(), budget=None,
                     uncross_pairs=False):
        """P3-2 (GLM-5.4 verdict 2026-12-16): sibling skip-arcs departing
        the same node must NEST (the cost table's non-nested same-side
        interleave = 100).  The analytic bow picks the minimal-k side per
        edge independently, so two siblings can bow into each other and
        cross mid-air -- measured on S3-wef (v 10->12, 7 fan pairs).

        For every fan-crossing pair of ARC routes sharing a node, try
        flipping one arc's bow side: first re-solve the analytic minimal-k
        for the mirrored side (feasibility re-checked per obstacle).
        Accepted only when the delivered-caliber accounting holds: box
        press 0 (incl 1px margin), clearance >= cl, smooth >= 20deg both
        ends, the edge's delivered visual-crossing pair count not
        increased, line coincidence not increased.  Deterministic order;
        budget = the fan-crossing pair count at pass start."""
        from .metrics import (_coincidence_span, COINCIDE_SPAN as _CS,
                              _anchor_tangent_angle)

        def q(pt):
            """Quantize a point [x, y] to the 2px delivery grid."""
            return (float(int(round(pt[0] / 2.0)) * 2),
                    float(int(round(pt[1] / 2.0)) * 2))

        def seg_hit(pts_i, pts_j):
            for s1 in zip(pts_i[:-1], pts_i[1:]):
                for s2 in zip(pts_j[:-1], pts_j[1:]):
                    if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                        return True
            return False

        def delivered_vis_pairs(i):
            pts_i = [q(p) for p in routes[i]["points"]]
            n = 0
            for j in routes:
                if j == i:
                    continue
                if seg_hit(pts_i, [q(p) for p in routes[j]["points"]]):
                    n += 1
            return n

        def coin_count():
            items = sorted(routes.keys())
            n = 0
            for a in range(len(items)):
                sa = [q(p) for p in sample_polyline(routes[items[a]]["points"])]
                for b in range(a + 1, len(items)):
                    sb = [q(p) for p in
                          sample_polyline(routes[items[b]]["points"])]
                    if _coincidence_span(sa, sb, 4.0) > _CS:
                        n += 1
            return n

        def floor_ok(i):
            a, b = self.edges[i]
            pts = [q(p) for p in sample_polyline(routes[i]["points"])]
            for v, (cx, cy, hw, hh) in self.N.items():
                if v in (a, b):
                    continue
                if min(dist_point_rect(px, py, cx, cy, hw, hh)
                       for (px, py) in pts) <= 0:
                    return False
                if min(dist_point_rect(px, py, cx, cy, hw + 1, hh + 1)
                       for (px, py) in pts) <= 0:
                    return False
            poly = [q(p) for p in routes[i]["points"]]
            for end_key in ("a", "b"):
                v = a if end_key == "a" else b
                cx, cy, hw, hh = self.N[v]
                p0 = poly[0] if end_key == "a" else poly[-1]
                qn = poly[1] if end_key == "a" else poly[-2]
                dep = (qn[0] - p0[0], qn[1] - p0[1])
                dn = math.hypot(*dep) or 1e-9
                ang = _anchor_tangent_angle(
                    {"x": cx, "y": cy, "w": 2 * hw, "h": 2 * hh}, p0,
                    (dep[0] / dn, dep[1] / dn))
                if ang < ANCHOR_MIN_DEG:
                    return False
            return True

        def solve_mirror(i, side_sign):
            """Analytic minimal-k bow on the mirrored side of edge i's
            chord, feasibility-checked.  Returns new ctrl or None."""
            ctrl = routes[i].get("ctrl")
            if not ctrl:
                return None
            pa = routes[i]["points"][0]
            pb = routes[i]["points"][-1]
            rects = [n for v, n in self.N.items()
                     if v not in (self.edges[i][0], self.edges[i][1])]
            aks = analytic_arc_ks(pa, pb, rects)
            if side_sign in aks:
                vx, vy = pb[0] - pa[0], pb[1] - pa[1]
                dist = math.hypot(vx, vy) or 1.0
                ux, uy = norm(-vy, vx)
                mx, my = (pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0
                return [mx + ux * aks[side_sign] * dist * side_sign,
                        my + uy * aks[side_sign] * dist * side_sign]
            return None

        items = sorted(routes.keys())
        frozen_set = set(frozen)
        arc_set = {i for i in items
                   if routes[i].get("kind") == "arc"
                   and i not in frozen_set}
        pairs = []
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                i, j = items[a], items[b]
                if i not in arc_set and j not in arc_set:
                    continue        # at least one flip-able arc per pair
                if seg_hit([q(p) for p in routes[i]["points"]],
                           [q(p) for p in routes[j]["points"]]):
                    pairs.append((i, j))
        fixed = 0
        base_coin = coin_count()

        def pair_crossed(i, j):
            return seg_hit([q(p) for p in routes[i]["points"]],
                           [q(p) for p in routes[j]["points"]])

        pre_vis_total = {}

        for (i, j) in pairs:
            # candidate flips: {single i, single j, both} (both = nest the
            # siblings to the opposite side together).  uncross_pairs mode
            # requires the PAIR to stop crossing (a flip that merely moves
            # the crossing elsewhere is rejected -- measured: neutral flips
            # kept v at 12 on S3-wef while t improved).
            plans = [{i}, {j}, {i, j}]
            for t_ in {x for f in plans for x in f}:
                pre_vis_total.setdefault(t_, delivered_vis_pairs(t_))
            done = False
            for flip_set in plans:
                saved = {}
                for t_ in flip_set:
                    saved[t_] = (list(routes[t_]["points"]),
                                 list(routes[t_].get("ctrl") or []))
                feasible = True
                for t_ in flip_set:
                    pa = routes[t_]["points"][0]
                    pb = routes[t_]["points"][-1]
                    ctrl = routes[t_].get("ctrl")
                    if not ctrl:
                        feasible = False
                        break
                    vx, vy = pb[0] - pa[0], pb[1] - pa[1]
                    ux, uy = norm(-vy, vx)
                    mx, my = (pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0
                    cur_off = (ctrl[0] - mx) * ux + (ctrl[1] - my) * uy
                    new_ctrl = solve_mirror(t_, -1 if cur_off >= 0 else 1)
                    if new_ctrl is None:
                        feasible = False
                        break
                    n_pts = max(len(routes[t_]["points"]) - 1, 2)
                    routes[t_]["points"] = [
                        [float(x), float(y)]
                        for x, y in quad_points(pa, new_ctrl, pb, n_pts)]
                    routes[t_]["ctrl"] = new_ctrl
                if not feasible:
                    for t_, (pts_, ctrl_) in saved.items():
                        routes[t_]["points"] = pts_
                        routes[t_]["ctrl"] = ctrl_
                    continue
                ok = True
                for t_ in flip_set:
                    # total delivered visual pairs of the flipped edge must
                    # not increase (anti-whack-a-mole: dodging pair X must
                    # not create crossings with anyone else)
                    if not floor_ok(t_) or                             delivered_vis_pairs(t_) > pre_vis_total[t_]:
                        ok = False
                        break
                if ok and uncross_pairs and pair_crossed(i, j):
                    ok = False                # the crossing must actually go
                if ok and coin_count() > base_coin:
                    ok = False
                if ok:
                    fixed += 1
                    done = True
                    break
                for t_, (pts_, ctrl_) in saved.items():
                    routes[t_]["points"] = pts_
                    routes[t_]["ctrl"] = ctrl_
            if done:
                continue
            # legacy single-end fallback (relaxes the uncross requirement):
            # flip one arc, accept when its own visual-pair count does not
            # increase (original behavior; mops up what the strict mode
            # could not uncross)
            for tgt in (i, j):
                pa = routes[tgt]["points"][0]
                pb = routes[tgt]["points"][-1]
                ctrl = routes[tgt].get("ctrl")
                if not ctrl:
                    continue
                vx, vy = pb[0] - pa[0], pb[1] - pa[1]
                ux, uy = norm(-vy, vx)
                mx, my = (pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0
                cur_off = (ctrl[0] - mx) * ux + (ctrl[1] - my) * uy
                cur_sign = 1 if cur_off >= 0 else -1
                old_pts = list(routes[tgt]["points"])
                old_ctrl = list(ctrl)
                pre_vis = delivered_vis_pairs(tgt)
                new_ctrl = solve_mirror(tgt, -cur_sign)
                if new_ctrl is None:
                    continue
                n_pts = max(len(old_pts) - 1, 2)
                routes[tgt]["points"] = [
                    [float(x), float(y)]
                    for x, y in quad_points(pa, new_ctrl, pb, n_pts)]
                routes[tgt]["ctrl"] = new_ctrl
                ok = (floor_ok(tgt)
                      and delivered_vis_pairs(tgt) <= pre_vis
                      and coin_count() <= base_coin)
                if ok:
                    fixed += 1
                    break
                routes[tgt]["points"] = old_pts
                routes[tgt]["ctrl"] = old_ctrl
        return fixed
    def mutual_arrival_flip(self, routes, frozen=(), enhanced_gates=False):
        """ref-scrubbed: mutual-lens arrow-normal channel (engine-wide).

        A Q-arc lens between vertically stacked but horizontally offset boxes
        has end tangents that trade off with the bulge: on classic-cld
        crowding<->fundamental the delivered lens (bulge 16.3px, ctrl at 0.5
        of the chord) made BOTH arrows arrive 24.1 deg off the border normal
        -- the "twisted arrow" look. Arrows are drawn along the arrival
        tangent, so the arrival deviation is the defect carrier.

        Feasibility (measured on this pair, chord tilt 8.6 deg): both ends
        <= ARRIVAL_TARGET_DEG requires a slim lens (bulge ~1-2px, ctrl at
        ~0.3 of the chord) -- the fat lens is geometrically incompatible with
        near-normal arrows on a tilted chord. This channel re-derives both
        arcs' ctrl from an (alpha along chord, outward bulge B) ladder,
        searching for the FULLEST lens that meets the arrival target
        (largest B first among meeting candidates); if none meets the
        target, the min-max-deviation candidate wins. Strict-improvement +
        hard-gate guarded (press / clearance / crossings / mutual separation
        no-regression / anchor angles / own-box); anchors are untouched, so
        the fan_spread occupied-slot accounting stays consistent. Routes are
        returned untouched (byte-for-byte) when no candidate improves.

        ref-scrubbed enhanced_gates=True (the post-anchor_snap second call):
        the gate accounting switches to the anchor-snap calibers --
        clearance at the CI raw accounting (>= CLEARANCE - PRESS_MARGIN on
        the inflated measure) and own-box intrusion comparative via
        _own_press (inset-3px anchors put attachment-zone samples inside the
        1px-inflated margin by construction, so the absolute _own_box_ok
        gate can never pass and would veto every candidate).  The first
        (pre-snap) call keeps the legacy gates byte-for-byte.
        """
        SideNorm = {"t": (0.0, -1.0), "b": (0.0, 1.0),
                    "r": (1.0, 0.0), "l": (-1.0, 0.0)}

        def _devs(inf, a, b):
            ctrl = inf.get("ctrl")
            if ctrl is None:
                return None
            pts = inf["points"]
            p0, p1 = pts[0], pts[-1]
            n0 = SideNorm[self._side_of(a, p0)]
            n1 = SideNorm[self._side_of(b, p1)]

            def _d(v, n):
                n_ = math.hypot(v[0], v[1])
                if n_ < 1e-9:
                    return None
                c = abs(v[0] * n[0] + v[1] * n[1]) / n_
                return math.degrees(math.acos(max(0.0, min(1.0, c))))

            dep = _d((ctrl[0] - p0[0], ctrl[1] - p0[1]), n0)
            arr = _d((p1[0] - ctrl[0], p1[1] - ctrl[1]), n1)
            if dep is None or arr is None:
                return None
            return dep, arr

        ALPHAS = (0.3, 0.4, 0.5, 0.6, 0.7)
        BULGES = (6.0, 5.0, 4.0, 3.0, 2.5, 2.0, 1.5, 1.0)
        if enhanced_gates:
            # ref-scrubbed: on the anchored mirror chords the box-center offset
            # (crowding/fundamental: 24px over 122px) puts one chord's tilt at
            # ~13.8 deg, so the arrival target (<=10 deg) is unreachable in
            # the fat-lens domain; the high-alpha tiers (ctrl near the arrival
            # end) let the flip re-fit the pair into a slim near-parallel
            # double line that meets the target on BOTH arrows.
            ALPHAS = ALPHAS + (0.8, 0.9, 0.95)

        for key in sorted(self.mutual):
            i1 = self.eidx.get((key[0], key[1]))
            i2 = self.eidx.get((key[1], key[0]))
            if i1 is None or i2 is None or i1 in frozen or i2 in frozen:
                continue
            inf1, inf2 = routes.get(i1), routes.get(i2)
            if not inf1 or not inf2:
                continue
            if inf1.get("kind") != "arc" or inf2.get("kind") != "arc":
                continue
            if inf1.get("ctrl") is None or inf2.get("ctrl") is None:
                continue
            geo = []
            ok_geo = True
            for i in (i1, i2):
                inf = routes[i]
                pts = inf["points"]
                dx, dy = pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]
                L = math.hypot(dx, dy)
                if L < 1e-9:
                    ok_geo = False
                    break
                ux, uy = dx / L, dy / L
                px, py = -uy, ux
                mid = (pts[0][0] + dx / 2.0, pts[0][1] + dy / 2.0)
                b_sign = ((inf["ctrl"][0] - mid[0]) * px
                          + (inf["ctrl"][1] - mid[1]) * py)
                geo.append((pts[0], dx, dy, (px, py),
                            1.0 if b_sign >= 0 else -1.0, abs(b_sign)))
            if not ok_geo:
                continue
            cur1 = _devs(inf1, *self.edges[i1])
            cur2 = _devs(inf2, *self.edges[i2])
            if cur1 is None or cur2 is None:
                continue
            cur_all = cur1 + cur2
            cur_m = (max(cur_all), max(cur1[1], cur2[1]))
            cands = []
            for alpha in ALPHAS:
                for B in BULGES:
                    c1 = (geo[0][0][0] + alpha * geo[0][1]
                          + geo[0][4] * B * geo[0][3][0],
                          geo[0][0][1] + alpha * geo[0][2]
                          + geo[0][4] * B * geo[0][3][1])
                    c2 = (geo[1][0][0] + alpha * geo[1][1]
                          + geo[1][4] * B * geo[1][3][0],
                          geo[1][0][1] + alpha * geo[1][2]
                          + geo[1][4] * B * geo[1][3][1])
                    t1 = _devs({"ctrl": c1, "points": inf1["points"]},
                               *self.edges[i1])
                    t2 = _devs({"ctrl": c2, "points": inf2["points"]},
                               *self.edges[i2])
                    if t1 is None or t2 is None:
                        continue
                    all_d = t1 + t2
                    m = (max(all_d), max(t1[1], t2[1]))
                    meets = m[0] <= ARRIVAL_TARGET_DEG + 1e-9
                    cands.append(((0 if meets else 1, -B, m[0], m[1]),
                                  alpha, B, m))
            cands.sort(key=lambda c: (c[0][0], c[0][2], -c[0][1])
                       if enhanced_gates else c[0])
            _dbg(lambda: f"  [flipdbg] pair={key} cur_m={cur_m} ncands={len(cands)} "
                         f"best_meet={next((c[0] for c in cands if c[0][0] == 0), None)}")
            stats_before = {i: self._edge_stats(i, routes)
                            for i in (i1, i2)}
            own_before = ({i: self._own_press(i, routes) for i in (i1, i2)}
                          if enhanced_gates else None)
            sep_floor = max(4.0, min(stats_before[i1][4]
                                     if stats_before[i1][4] is not None
                                     else 4.0,
                                     stats_before[i2][4]
                                     if stats_before[i2][4] is not None
                                     else 4.0) - 0.05)
            if enhanced_gates:
                # ref-scrubbed: post-snap the joint lens pass delivers a wide
                # mirrored attachment (separation ~21px); locking the floor to
                # that would veto every slim re-fit candidate -- the arrival
                # target needs a SLIM lens on the anchored chord.  The lens
                # floor returns to the ref-scrubbed caliber (>= 12px).
                sep_floor = max(12.0, min(sep_floor, 12.0))
            for _rk, alpha, B, m in cands:
                if not enhanced_gates:
                    # legacy strict improvement (pre-snap path, zero drift)
                    if not (m[0] < cur_m[0] - 1e-9
                            and m[1] < cur_m[1] - 1e-9):
                        continue
                # ref-scrubbed enhanced: no strict-improvement path dependence --
                # every candidate is gate-checked against the pre-flip state
                # (stats_before) below and the search naturally stops at the
                # best-scoring candidate via the sorted order + ok break.
                saved = {i: (routes[i]["points"], routes[i].get("ctrl"))
                         for i in (i1, i2)}
                for i, g in ((i1, geo[0]), (i2, geo[1])):
                    inf = routes[i]
                    cx = g[0][0] + alpha * g[1] + g[4] * B * g[3][0]
                    cy = g[0][1] + alpha * g[2] + g[4] * B * g[3][1]
                    inf["points"] = quad_points(inf["points"][0],
                                                [cx, cy], inf["points"][-1])
                    inf["ctrl"] = [cx, cy]
                # T4: unified delivery-gate caliber (docs/routing-gates.md
                # G-ARRIVAL): the legacy/enhanced clearance + own-box caliber
                # split is expressed by the policy pair below (no caliber change).
                _pol = (_gates.ARRIVAL_ENHANCED if enhanced_gates
                        else _gates.ARRIVAL_LEGACY)
                _base = _gates.GateBaseline(
                    stats=dict(stats_before),
                    own=dict(own_before) if own_before else {})
                ok = True
                for i in (i1, i2):
                    ok = _gates.edge_gate_check(
                        self, i, routes, _base, _pol, msep_floor=sep_floor)
                    def _flip_gate_msg():
                        pr, clr, ang, cross, msep = self._edge_stats(i, routes)
                        pr0, clr0, ang0, cross0, msep0 = stats_before[i]
                        return (f"  [flipdbg] {i} alpha={alpha} B={B} ok={ok} "
                                f"pr={pr}<={pr0} clr={clr} ang={ang:.1f} "
                                f"msep={msep}>={sep_floor:.1f} "
                                f"own={self._own_press(i, routes)}"
                                f"<={own_before[i] if own_before else '?'}")
                    _dbg(_flip_gate_msg)
                    if not ok:
                        break
                if ok:
                    break
                for i, (pts_b, ctrl_b) in saved.items():
                    routes[i]["points"] = pts_b
                    if ctrl_b is not None:
                        routes[i]["ctrl"] = ctrl_b
        return routes

    # -- ref-scrubbed: joint anchor re-assignment for lens pairs the flip cannot fix --
    def lens_joint_reassign(self, routes, lens_pairs, frozen=()):
        """Joint anchor re-assignment when the ctrl-only flip misses the target.

        ref-scrubbed's joint snap assigns each lens arc a MIRRORED anchor pair
        (golden first, corner fallback).  On classic-cld crowding<->fundamental
        the quantized mirror offsets (+-10.6px on crowding / +-16.5px on
        fundamental over a 24px box-center offset) force one chord tilt to
        13.8 deg, and the ctrl-only re-fit bottoms out at 14.4 deg delivered
        (per-arc floor ~11.5) -- the pre-anchor <=10 deg target is unreachable
        on that chord.  Enumeration over NON-mirrored joint assignments,
        however, finds slim near-parallel chords (both tilts < 9 deg) that
        meet the target on all four ends with every gate green (sep 16.5px).

        This pass (ref-scrubbed) runs at the anchor-snap call site right before
        the post-snap enhanced flip, ONLY for pairs the joint snap actually
        re-anchored (report["lens_pairs"]) AND whose simulated post-flip state
        still exceeds ARRIVAL_TARGET_DEG on any end.  For every ordered pair
        of distinct facing-border anchors (both boxes; anchors claimed by
        other edges excluded) it re-fits both arcs (lockstep ctrl translate +
        ARC_CTRL_SCALE_LADDER rescale, engine gates), simulates the caller's
        enhanced flip, and keeps the deterministic best assignment by
        (max arrival deviation, -separation).  The candidate is applied ONLY
        when it meets ARRIVAL_TARGET_DEG on all four ends (partial
        "improvements" that still miss the target are rejected -- a marginal
        deviation shave is not worth re-anchoring bytes; measured on
        soil-erosion: best enumeration 21.69 deg vs delivered 21.82 deg,
        correctly untouched); the caller's flip then reproduces the
        simulated final state exactly (the pass leaves the PRE-flip ladder
        geometry, the flip derives the delivered ctrl).
        Pairs whose post-flip state already meets the target are returned
        untouched -- byte-identical by construction.
        """
        SideNorm = {"t": (0.0, -1.0), "b": (0.0, 1.0),
                    "r": (1.0, 0.0), "l": (-1.0, 0.0)}

        def _four_devs(rs):
            out = []
            for i in (i1, i2):
                inf = rs[i]
                pts, ctrl = inf["points"], inf["ctrl"]
                for end, v in ((0, self.edges[i][0]), (1, self.edges[i][1])):
                    p = pts[0] if end == 0 else pts[-1]
                    n = SideNorm[self._side_of(v, p)]
                    t = ((ctrl[0] - p[0], ctrl[1] - p[1]) if end == 0
                         else (p[0] - ctrl[0], p[1] - ctrl[1]))
                    L = math.hypot(t[0], t[1])
                    if L < 1e-9:
                        return None
                    c = abs(t[0] * n[0] + t[1] * n[1]) / L
                    out.append(math.degrees(math.acos(max(0.0, min(1.0, c)))))
            return out

        for key in sorted(self.mutual):
            if (key[0], key[1]) not in lens_pairs:
                continue
            i1 = self.eidx.get((key[0], key[1]))
            i2 = self.eidx.get((key[1], key[0]))
            if i1 is None or i2 is None or i1 == i2:
                continue
            if i1 in frozen or i2 in frozen:
                continue
            r1, r2 = routes.get(i1), routes.get(i2)
            if not r1 or not r2:
                continue
            if r1.get("kind") != "arc" or r2.get("kind") != "arc":
                continue
            if r1.get("ctrl") is None or r2.get("ctrl") is None:
                continue
            if r1.get("ua_ends") or r2.get("ua_ends"):
                continue    # T1: designated ends never re-anchor
            ends = []
            for i, v in ((i1, key[0]), (i1, key[1]), (i2, key[0]), (i2, key[1])):
                e = self.edges[i]
                ends.append((i, 0 if e[0] == v else 1, v))
            end_of = {(i1, key[0]): ends[0][1], (i1, key[1]): ends[1][1],
                      (i2, key[0]): ends[2][1], (i2, key[1]): ends[3][1]}
            pidx = {(i, v): (0 if end == 0 else len(routes[i]["points"]) - 1)
                    for i, end, v in ends}
            s1 = self._side_of(key[0], routes[i1]["points"][pidx[(i1, key[0])]])
            s2 = self._side_of(key[1], routes[i1]["points"][pidx[(i1, key[1])]])
            s3 = self._side_of(key[0], routes[i2]["points"][pidx[(i2, key[0])]])
            s4 = self._side_of(key[1], routes[i2]["points"][pidx[(i2, key[1])]])
            if s1 != s3 or s2 != s4:
                continue
            # trigger: simulate the caller's post-snap enhanced flip; pairs it
            # already fixes are left untouched (zero drift)
            sim = {j: {"points": [list(p) for p in routes[j]["points"]],
                       "ctrl": (list(routes[j]["ctrl"])
                                if routes[j].get("ctrl") is not None else None),
                       "kind": routes[j].get("kind")}
                   for j in routes}
            self.mutual_arrival_flip(sim, frozen=frozen, enhanced_gates=True)
            cur_devs = _four_devs(sim)
            if cur_devs is None or max(cur_devs) <= ARRIVAL_TARGET_DEG + 1e-9:
                continue
            # facing-border anchors per box (engine order = deterministic)
            border = {}
            ok_plan = True
            for v, s in ((key[0], s1), (key[1], s2)):
                cx, cy, hw, hh = self.N[v]
                horiz = s in ("t", "b")
                bcoord = (cy + (hh - 3.0) if s == "b" else
                          cy - (hh - 3.0) if s == "t" else
                          cx + (hw - 3.0) if s == "r" else cx - (hw - 3.0))
                ancs = []
                for aid, ax, ay in self._box_anchors(v):
                    bc = ay if horiz else ax
                    if abs(bc - bcoord) <= 0.01:
                        ancs.append(aid)
                border[v] = ancs
                if len(ancs) < 2:
                    ok_plan = False
                    break
            if not ok_plan:
                continue
            # anchors claimed by OTHER edges keep their claims
            occ_local = {}
            for j in sorted(routes):
                if j in (i1, i2):
                    continue
                pj = routes[j]["points"]
                for end, v, p in ((0, self.edges[j][0], pj[0]),
                                  (1, self.edges[j][1], pj[-1])):
                    aid = self._anchor_at(v, p)
                    if aid is not None:
                        occ_local.setdefault((v, aid), set()).add((j, end))
            saved = {i: ([list(p) for p in routes[i]["points"]],
                         list(routes[i]["ctrl"])) for i in (i1, i2)}
            before_stats = {i: self._edge_stats(i, routes) for i in (i1, i2)}
            before_own = {i: self._own_press(i, routes) for i in (i1, i2)}
            before_sib = {i: self._sibling_cross(i, routes) for i in (i1, i2)}
            best = None   # ((maxdev, -sep), geo) -- geo is the PRE-flip ladder state
            for c_pair in itertools.permutations(border[key[0]], 2):
                for f_pair in itertools.permutations(border[key[1]], 2):
                    assign = [(i1, key[0], end_of[(i1, key[0])], c_pair[0]),
                              (i1, key[1], end_of[(i1, key[1])], f_pair[0]),
                              (i2, key[0], end_of[(i2, key[0])], c_pair[1]),
                              (i2, key[1], end_of[(i2, key[1])], f_pair[1])]
                    if any(occ_local.get((v, aid))
                           for _i, v, _e, aid in assign):
                        continue
                    applied = False
                    for f in ARC_CTRL_SCALE_LADDER:
                        geo = {}
                        for i in (i1, i2):
                            pts = [list(q) for q in saved[i][0]]
                            ctrl = list(saved[i][1])
                            p0, p1 = list(pts[0]), list(pts[-1])
                            for _i, v, end, aid in assign:
                                if _i != i:
                                    continue
                                cand = next(q for q in self._box_anchors(v)
                                            if q[0] == aid)
                                if end == 0:
                                    p0 = [cand[1], cand[2]]
                                else:
                                    p1 = [cand[1], cand[2]]
                            mid = [(p0[0] + p1[0]) / 2.0,
                                   (p0[1] + p1[1]) / 2.0]
                            tctrl = [ctrl[0] + (p0[0] - saved[i][0][0][0])
                                     + (p1[0] - saved[i][0][-1][0]),
                                     ctrl[1] + (p0[1] - saved[i][0][0][1])
                                     + (p1[1] - saved[i][0][-1][1])]
                            fctrl = [mid[0] + (tctrl[0] - mid[0]) * f,
                                     mid[1] + (tctrl[1] - mid[1]) * f]
                            geo[i] = ([list(q) for q in quad_points(p0, fctrl, p1)],
                                      fctrl)
                        for i in (i1, i2):
                            routes[i]["points"] = geo[i][0]
                            routes[i]["ctrl"] = geo[i][1]
                        sep = min_pair_dist(
                            sample_polyline(routes[i1]["points"], step=4),
                            sample_polyline(routes[i2]["points"], step=4))
                        if sep is None or sep < 12.0:
                            continue
                        # T4: unified delivery-gate caliber (docs/routing-gates.md G-LENS-JOINT)
                        ok = True
                        for i in (i1, i2):
                            if not _gates.edge_gate_check(
                                    self, i, routes,
                                    _gates.GateBaseline(stats=dict(before_stats),
                                                        own=dict(before_own),
                                                        sib=dict(before_sib)),
                                    _gates.LENS_JOINT):
                                ok = False
                                break
                        if ok:
                            applied = True
                            break
                    if not applied:
                        continue
                    # simulate the caller's enhanced flip on the candidate
                    flip_in = {j: {"points": [list(p) for p in routes[j]["points"]],
                                   "ctrl": (list(routes[j]["ctrl"])
                                            if routes[j].get("ctrl") is not None
                                            else None),
                                   "kind": routes[j].get("kind")}
                               for j in routes}
                    self.mutual_arrival_flip(flip_in, frozen=frozen,
                                             enhanced_gates=True)
                    devs = _four_devs(flip_in)
                    sep2 = min_pair_dist(
                        sample_polyline(flip_in[i1]["points"], step=4),
                        sample_polyline(flip_in[i2]["points"], step=4))
                    for i in (i1, i2):
                        st = self._edge_stats(i, flip_in)
                        if (st[0] > before_stats[i][0]
                                or st[3] > before_stats[i][3]
                                or (st[1] is not None and
                                    st[1] < self.cl - PRESS_MARGIN - 1e-6)
                                or st[2] < ANCHOR_MIN_DEG
                                or devs is None
                                or sep2 is None or sep2 < 12.0):
                            devs = None
                            break
                    if devs is None:
                        continue
                    score = (max(devs), -(sep2 if sep2 is not None else 0.0))
                    if best is None or score < best[0]:
                        best = (score, geo)
                    # restore the ladder-state candidate for the next iteration
                    for i in (i1, i2):
                        routes[i]["points"] = geo[i][0]
                        routes[i]["ctrl"] = geo[i][1]
                # restore the delivered state between c_pair iterations
                for i in (i1, i2):
                    routes[i]["points"] = [list(q) for q in saved[i][0]]
                    routes[i]["ctrl"] = list(saved[i][1])
            for i in (i1, i2):
                routes[i]["points"] = [list(q) for q in saved[i][0]]
                routes[i]["ctrl"] = list(saved[i][1])
            if best is not None and best[0][0] <= ARRIVAL_TARGET_DEG + 1e-9:
                for i in (i1, i2):
                    routes[i]["points"] = best[1][i][0]
                    routes[i]["ctrl"] = best[1][i][1]
        return routes

    # -- ref-scrubbed: default endpoint snapping to the 16 standard anchors --
    ANCHOR_SNAP_TOL = 0.51    # px: an endpoint within this of an anchor IS on that anchor (delivery rounds to 0.1px)

    def _box_anchors(self, v):
        """The 16 standard anchors of node v's box (anchors.py caliber; cached per layout)."""
        cache = getattr(self, "_anchor_cache", None)
        if cache is None:
            cache = self._anchor_cache = {}
        if v not in cache:
            cx, cy, hw, hh = self.N[v]
            cache[v] = _std_anchors(cx, cy, hw, hh)
        return cache[v]

    def _anchor_at(self, v, p):
        """Anchor id if endpoint p already sits on one of v's 16 standard anchors, else None.

            Deterministic tie-break: none needed -- the anchors are mutually
            far apart (>= ~18px), far beyond ANCHOR_SNAP_TOL.
        """
        for aid, ax, ay in self._box_anchors(v):
            if abs(ax - p[0]) <= self.ANCHOR_SNAP_TOL and \
                    abs(ay - p[1]) <= self.ANCHOR_SNAP_TOL:
                return aid
        return None

    def _own_press(self, i, routes):
        """Body-intrusion count of edge i against its OWN boxes (0 = clean).

            Comparative gate basis for anchor_snap: (a) several delivered
            vg/detour routes legitimately hug their own box border, so the
            ABSOLUTE own-box gate of _own_box_ok can never pass for them --
            the anchor move is accepted only when it does not ADD own-box
            intrusion vs the delivered state; (b) samples within 6px of an
            endpoint are excluded -- the attachment zone always grazes the
            inflated border by construction (the anchor sits ON the border,
            inset 3px), what the gate must catch is the arc/polyline BODY
            stabbing into the box, not the attachment stub.

            Anchor-plane caliber (jacky 2026-11-24 ruling, identical to the
            certificate's): a sample inside the inflated own box counts as
            press only when it sits on the INNER side of that endpoint's
            departure plane (normal = departure direction).  A shallow-angle
            departure legitimately runs ALONG the face -- outward side of
            the plane, exempt; the body folding BACK over the box crosses
            to the inner side and is caught.
        """
        pts = routes[i]["points"]
        a, b = self.edges[i]
        p0, p1 = pts[0], pts[-1]
        samples = [s for s in sample_polyline(pts)[1:-1]
                   if math.hypot(s[0] - p0[0], s[1] - p0[1]) > 6.0 and
                   math.hypot(s[0] - p1[0], s[1] - p1[1]) > 6.0]

        def _plane(idx, nxt):
            qi, qn = pts[idx], pts[nxt]
            dep = (qn[0] - qi[0], qn[1] - qi[1])
            dn = math.hypot(dep[0], dep[1])
            if dn < 1e-9:
                dep, dn = (1.0, 0.0), 1.0
            return dep[0] / dn, dep[1] / dn

        planes = ((0, 1), (len(pts) - 1, len(pts) - 2))
        n = 0
        for (v, (idx, nxt)) in zip((a, b), planes):
            cx, cy, hw, hh = self.N[v]
            ux, uy = _plane(idx, nxt)
            qi = pts[idx]
            for (px, py) in samples:
                if dist_point_rect(px, py, cx, cy, hw + PRESS_MARGIN,
                                   hh + PRESS_MARGIN) <= ROUND_GUARD and \
                        (px - qi[0]) * ux + (py - qi[1]) * uy <= 0.0:
                    n += 1
                    break
        return n

    def _cert_angle_ok(self, i, routes):
        """Anchor smoothness re-checked in the CERTIFICATE's border-side
        classification caliber (metrics._anchor_tangent_angle).

            At CORNER anchors the two accountings can classify the border side
            differently (metrics: the smaller |Δ| wins; router _anchor_angle:
            its own rule) -- measured on population-logistic population->births
            nw: router 50.2 deg vs certificate 0.0 deg.  A snap candidate is
            feasible only when BOTH accountings pass (the delivered gate is
            the certificate's).

            M2-A.2: the inputs are quantized first -- the certificate
            measures the delivered canvas, so the mirror check must too.
        """
        pts = [(_dq(px), _dq(py)) for px, py in routes[i]["points"]]
        for v, idx, nidx in ((self.edges[i][0], 0, 1),
                             (self.edges[i][1], len(pts) - 1, len(pts) - 2)):
            cx, cy, hw, hh = self.N[v]
            a0 = pts[idx]
            on_x = abs(abs(a0[0] - cx) - hw) <= abs(abs(a0[1] - cy) - hh)
            tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
            dx, dy = pts[nidx][0] - a0[0], pts[nidx][1] - a0[1]
            n = math.hypot(dx, dy)
            if n < 1e-9:
                return False
            c = abs(dx * tx + dy * ty) / n
            ang = math.degrees(math.acos(max(0.0, min(1.0, c))))
            if ang < ANCHOR_MIN_DEG:
                return False
        return True

    def _sibling_cross(self, i, routes):
        """Mid-air intersection count between edge i and edges SHARING an
        endpoint with it (fan pairs).

            Router._edge_stats exempts shared-endpoint pairs (graph-theory
            caliber), which misses fan lines visibly crossing mid-air under
            the same box (ref-scrubbed blind spot) -- the certificate's
            visual_crossings_zero gate counts them (metrics accounting:
            strict seg_cross over the dense points, endpoint touch exempt).
            The snap gate uses the same accounting so a candidate that folds
            a fan into an X is rejected.
        """
        a, b = self.edges[i]
        pts = routes[i]["points"]
        s1 = list(zip(pts[:-1], pts[1:]))
        n = 0
        for j, o in routes.items():
            if j == i:
                continue
            ea, eb = self.edges[j]
            if not ({a, b} & {ea, eb}):
                continue
            opts = o["points"]
            s2 = list(zip(opts[:-1], opts[1:]))
            hit = False
            for q1 in s1:
                for q2 in s2:
                    if seg_cross(q1[0], q1[1], q2[0], q2[1]):
                        hit = True
                        break
                if hit:
                    break
            if hit:
                n += 1
        return n

    LENS_OFFSET_PAIRS = "golden-first"   # ref-scrubbed: golden mirror pair before corner pair

    def _lens_pair_joint_snap(self, routes, occ, report):
        """Mutual-pair lens arcs: JOINT symmetric anchoring (ref-scrubbed).

            Per-endpoint nearest-first snapping breaks the lens geometry: the
            two arcs' attachments on a shared box stop being mirrored, the
            chord tilts and the arrows twist (classic-cld crowding<->fundamental
            measured: arrival 11.8 deg > target 10, separation 10.5 < 12).
            This pre-pass assigns BOTH arcs of a mutual arc pair to the SAME
            mirrored anchor-offset pair per box (golden mirror pair first,
            corner mirror pair as fallback), preserving the lens symmetry and
            keeping the chord tilt small.  Deterministic: fixed pair ladder,
            fixed sign assignment (arc with the lower current offset takes the
            lower anchor).  Gates match the delivery accounting on BOTH arcs
            (press / crossings / clearance at CI accounting / departure angles
            in both calibers / mutual separation >= 12px lens floor / own-box
            body intrusion / fan-sibling mid-air crossings).
        """
        for key in sorted(self.mutual):
            i1 = self.eidx.get((key[0], key[1]))
            i2 = self.eidx.get((key[1], key[0]))
            if i1 is None or i2 is None or i1 == i2:
                continue
            if i1 not in routes or i2 not in routes:
                continue
            r1, r2 = routes[i1], routes[i2]
            if r1.get("kind") != "arc" or r2.get("kind") != "arc":
                continue
            if r1.get("ctrl") is None or r2.get("ctrl") is None:
                continue
            if r1.get("ua_ends") or r2.get("ua_ends"):
                continue    # T1: a user-designated end keeps its anchor --
                            # the joint mirror re-anchoring would drift it
            # ends: (edge_idx, end_idx, box) for each arc on each box
            ends = []
            for i, v in ((i1, key[0]), (i1, key[1]), (i2, key[0]), (i2, key[1])):
                e = self.edges[i]
                ends.append((i, 0 if e[0] == v else 1, v))
            pidx = {}   # (edge_idx, box) -> point index (0 or len-1; arcs are dense)
            for i, end, v in ends:
                pidx[(i, v)] = 0 if end == 0 else len(routes[i]["points"]) - 1
            # both arcs must attach on the SAME border side per box (facing
            # borders; otherwise the lens pre-pass does not apply)
            s1 = self._side_of(ends[0][2], routes[i1]["points"][pidx[(i1, key[0])]])
            s2 = self._side_of(ends[1][2], routes[i1]["points"][pidx[(i1, key[1])]])
            s3 = self._side_of(ends[2][2], routes[i2]["points"][pidx[(i2, key[0])]])
            s4 = self._side_of(ends[3][2], routes[i2]["points"][pidx[(i2, key[1])]])
            _dbg(lambda: f"  [lensdbg] {key} s={s1}/{s2} vs {s3}/{s4} "
                         f"N0={self.N.get(key[0])} N1={self.N.get(key[1])} "
                         f"e{self.edges[i1]} e{self.edges[i2]} "
                         f"p1={routes[i1]['points'][pidx[(i1, key[0])]]} "
                         f"p3={routes[i2]['points'][pidx[(i2, key[0])]]}")
            if s1 != s3 or s2 != s4:
                continue
            sep_ok_floor = 12.0
            before_sep = min_pair_dist(
                sample_polyline(r1["points"], step=4),
                sample_polyline(r2["points"], step=4))
            if before_sep is None:
                continue
            sep_ok_floor = max(sep_ok_floor, before_sep - 0.05)
            # local occupancy: OTHER edges' endpoints already exactly on an
            # anchor keep their claim (the pair's own 4 ends are excluded --
            # they are what this pass re-assigns)
            occ_local = {}
            for j in sorted(routes):
                if j in (i1, i2):
                    continue
                pj = routes[j]["points"]
                for end, v, p in ((0, self.edges[j][0], pj[0]),
                                  (1, self.edges[j][1], pj[-1])):
                    aid = self._anchor_at(v, p)
                    if aid is not None:
                        occ_local.setdefault((v, aid), set()).add((j, end))
            saved = {i: ([list(p) for p in routes[i]["points"]],
                         list(routes[i]["ctrl"]))
                     for i in (i1, i2)}
            before_stats = {i: self._edge_stats(i, routes) for i in (i1, i2)}
            before_own = {i: self._own_press(i, routes) for i in (i1, i2)}
            before_sib = {i: self._sibling_cross(i, routes) for i in (i1, i2)}
            # mirrored offset pairs per box: golden pair first, corner pair last
            box_pairs = {}
            ok_plan = True
            for v, s in ((key[0], s1), (key[1], s2)):
                cx, cy, hw, hh = self.N[v]
                ancs = self._box_anchors(v)
                horiz = s in ("t", "b")
                # border coordinate of the chosen side (anchors of OTHER sides
                # share the tangential axis -- filter by the border coordinate)
                bcoord = (cy + (hh - 3.0) if s == "b" else
                          cy - (hh - 3.0) if s == "t" else
                          cx + (hw - 3.0) if s == "r" else
                          cx - (hw - 3.0))
                low = high = None
                lows, highs = [], []
                for aid, ax, ay in ancs:
                    bc = ay if horiz else ax   # t/b borders share y; r/l share x
                    if abs(bc - bcoord) > 0.01:
                        continue      # anchor on a different border side
                    off = (ax - cx) if horiz else (ay - cy)
                    if abs(off) < 1e-6:
                        continue      # midpoint: cannot host two arcs
                    (lows if off < 0 else highs).append((abs(off), aid))
                # golden mirror pair first: smallest |tangential offset|
                # (deterministic tie -> ANCHOR_IDS order); corners only remain
                # when no golden pair exists on this border
                if lows and highs:
                    low = min(lows)[1]
                    high = min(highs)[1]
                if low is None or high is None:
                    ok_plan = False
                    break
                box_pairs[v] = (low, high)
            if not ok_plan:
                _dbg(lambda: f"  [lensdbg] {key} ok_plan=False")
                continue
            # which arc is "low" per current offsets on box key[0]
            cx0, cy0, hw0, hh0 = self.N[key[0]]
            horiz0 = s1 in ("t", "b")
            p_a = routes[i1]["points"][pidx[(i1, key[0])]]
            p_b = routes[i2]["points"][pidx[(i2, key[0])]]
            off_a = (p_a[0] - cx0) if horiz0 else (p_a[1] - cy0)
            off_b = (p_b[0] - cx0) if horiz0 else (p_b[1] - cy0)
            arc_low, arc_high = ((i1, i2) if off_a <= off_b else (i2, i1))
            end_of = {(i1, key[0]): ends[0][1], (i1, key[1]): ends[1][1],
                      (i2, key[0]): ends[2][1], (i2, key[1]): ends[3][1]}
            golden = True
            while True:
                lo1, hi1 = box_pairs[key[0]] if golden else \
                    self._corner_pair(key[0], s1)
                lo2, hi2 = box_pairs[key[1]] if golden else \
                    self._corner_pair(key[1], s2)
                if lo1 is None or lo2 is None:
                    break
                assign = [(arc_low, key[0], end_of[(arc_low, key[0])], lo1),
                          (arc_low, key[1], end_of[(arc_low, key[1])], lo2),
                          (arc_high, key[0], end_of[(arc_high, key[0])], hi1),
                          (arc_high, key[1], end_of[(arc_high, key[1])], hi2)]
                # occupancy: mirrored pair must be free for this pair
                if any(occ_local.get((v, aid)) for _i, v, _e, aid in assign):
                    if golden:
                        golden = False
                        continue
                    break
                # apply: endpoint + ctrl lockstep per arc, then a ctrl-rescale
                # ladder around the new chord midpoint (same caliber as the
                # per-endpoint snap): the lockstep-translated arc body may dip
                # into its own box (own-press gate) -- the ladder re-fits the
                # bulge until the gates pass (the post-snap arrival flip then
                # restores the arrow-normal caliber).
                ladder = []
                for f in ARC_CTRL_SCALE_LADDER:
                    geo = {}
                    for i in (i1, i2):
                        pts = [list(q) for q in saved[i][0]]
                        ctrl = list(saved[i][1])
                        p0, p1 = list(pts[0]), list(pts[-1])
                        for _i, v, end, aid in assign:
                            if _i != i:
                                continue
                            idx = 0 if end == 0 else len(pts) - 1
                            cand = next(q for q in self._box_anchors(v)
                                        if q[0] == aid)
                            if end == 0:
                                p0 = [cand[1], cand[2]]
                            else:
                                p1 = [cand[1], cand[2]]
                        mid = [(p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0]
                        # translated ctrl = original ctrl + endpoint deltas
                        tctrl = [ctrl[0] + (p0[0] - saved[i][0][0][0])
                                 + (p1[0] - saved[i][0][-1][0]),
                                 ctrl[1] + (p0[1] - saved[i][0][0][1])
                                 + (p1[1] - saved[i][0][-1][1])]
                        fctrl = [mid[0] + (tctrl[0] - mid[0]) * f,
                                 mid[1] + (tctrl[1] - mid[1]) * f]
                        geo[i] = ([list(q) for q in quad_points(p0, fctrl, p1)],
                                  fctrl)
                    ladder.append(geo)
                ok = False
                seen = []
                for geo in ladder:
                    for i in (i1, i2):
                        routes[i]["points"] = geo[i][0]
                        routes[i]["ctrl"] = geo[i][1]
                    sep = min_pair_dist(
                        sample_polyline(routes[i1]["points"], step=4),
                        sample_polyline(routes[i2]["points"], step=4))
                    if sep is None or sep < sep_ok_floor:
                        continue
                    # T4: unified delivery-gate caliber (docs/routing-gates.md G-LENS-PAIR)
                    ok = True
                    for i in (i1, i2):
                        if not _gates.edge_gate_check(
                                self, i, routes,
                                _gates.GateBaseline(stats=dict(before_stats),
                                                    own=dict(before_own),
                                                    sib=dict(before_sib)),
                                _gates.LENS_PAIR):
                            if os.environ.get("STDRAW_SNAP_DEBUG"):
                                st = self._edge_stats(i, routes)
                                seen.append(
                                    f"e{i}:own{self._own_press(i, routes)}"
                                    f"/sib{self._sibling_cross(i, routes)}"
                                    f"/cert{self._cert_angle_ok(i, routes)}"
                                    f"/clr{None if st[1] is None else round(st[1],1)}"
                                    f"/ang{round(st[2],1)}")
                            ok = False
                            break
                    if ok:
                        break
                _dbg(lambda: f"  [lensdbg] {key} golden={golden} ok={ok} sep={sep} "
                             f"floor={sep_ok_floor:.2f} "
                             f"own1={self._own_press(i1, routes)}<={before_own[i1]} "
                             f"own2={self._own_press(i2, routes)}<={before_own[i2]} "
                             f"sib1={self._sibling_cross(i1, routes)}<={before_sib[i1]} "
                             f"sib2={self._sibling_cross(i2, routes)}<={before_sib[i2]} "
                             f"cert1={self._cert_angle_ok(i1, routes)} "
                             f"cert2={self._cert_angle_ok(i2, routes)} "
                             f"assign={assign} rejects={seen}")
                if ok:
                    for _i, v, end, aid in assign:
                        occ.setdefault((v, aid), set()).add(
                            (_i, 0 if end_of[(_i, v)] == 0 else 1))
                    report["moved"] += 4
                    report.setdefault("lens_pairs", []).append(
                        (key[0], key[1]))
                    _dbg(lambda: f"  [lensdbg] {key} APPLIED golden={golden} "
                                 f"assign={assign}")
                    break
                for i in (i1, i2):
                    routes[i]["points"] = [list(q) for q in saved[i][0]]
                    routes[i]["ctrl"] = list(saved[i][1])
                if golden:
                    golden = False    # next: corner mirror pair
                    continue
                break

    def _off_of(self, v, horiz, ancs, aid):
        cx, cy, hw, hh = self.N[v]
        for a, ax, ay in ancs:
            if a == aid:
                return (ax - cx) if horiz else (ay - cy)
        return 0.0

    def _corner_pair(self, v, s):
        """Low/high corner anchor ids on border side s of box v (or (None, None))."""
        cx, cy, hw, hh = self.N[v]
        horiz = s in ("t", "b")
        ancs = self._box_anchors(v)
        low = high = None
        best_lo = best_hi = None
        for aid, ax, ay in ancs:
            off = (ax - cx) if horiz else (ay - cy)
            is_corner = abs(abs(off) - ((hw if horiz else hh) - 3.0)) < 1e-6
            if not is_corner:
                continue
            if off < 0:
                low = aid
            else:
                high = aid
        return low, high

    def anchor_snap(self, routes, max_sweeps=4):
        """Delivery-layer endpoint snapping to the 16 standard per-box anchor set (card ref-scrubbed).

        jacky 2026-11-09: the 16 standard connection points (ref-scrubbed) must
        be the DEFAULT attachment caliber of every rendered edge endpoint --
        not only the interactive layer.  Algorithm path (joint selection, not
        blind post-hoc snapping):

          1. Occupancy: every endpoint already exactly on an anchor claims it
             (per (node, anchor) occupancy -- two endpoints never share one
             anchor point, so no V co-points can be created by this pass).
          2. Sweep loop (deterministic edge order, fixed candidate ladder):
             each off-anchor endpoint evaluates the 16 anchors NEAREST FIRST
             (tie-break = fixed ANCHOR_IDS order).  A candidate is applied
             only if the full delivery hard-gate set holds against the
             CURRENT routes (press no-worse / no new crossing vs any other
             edge / clearance >= CLEARANCE / departure angle >= ANCHOR_MIN_DEG
             / mutual separation >= 4px / own-box interior clean).  Arcs
             translate their ctrl in lockstep with the endpoint displacement
             and re-discretize the Bezier (same caliber as midband_reanchor
             tier 1).  Every applied move updates the shared geometry, so a
             later neighbour's gates see the already-snapped state -- the
             assignment is sequential-joint, crossings cannot be introduced
             by a move the mover's own gate did not count.
          3. Sweeps repeat (max max_sweeps) until no endpoint changes: an
             endpoint that failed against a neighbour's pre-snap geometry may
             become feasible after that neighbour settles.

        Endpoints for which no anchor passes the gates stay untouched and
        are reported in the returned report (honest degradation; the
        certificate's anchors_standard gate counts them).  Waypoint-kind
        edges are exempt from both: their endpoints already sit on the
        16-anchor set by construction (layout_auto override caliber) and
        are not counted as failures.  Deterministic:
        fixed order + fixed ladder, no RNG.
        """
        occ = {}
        report = {"anchored": 0, "moved": 0, "failures": []}
        # ref-scrubbed: the mutual-lens joint pass runs FIRST -- the generic
        # per-endpoint pass would grab the nearest anchors for the lens ends
        # independently and break the mirror symmetry.  Its occupancy only
        # counts OTHER edges' endpoints that already sit exactly on an anchor
        # (the rest of the graph is re-anchored afterwards, occupancy claims
        # from the joint pass are honoured in the main registration below).
        self._lens_pair_joint_snap(routes, occ, report)
        for i in sorted(routes):
            a, b = self.edges[i]
            pts = routes[i]["points"]
            for end, v, p in ((0, a, pts[0]), (1, b, pts[-1])):
                aid = self._anchor_at(v, p)
                if aid is not None:
                    occ.setdefault((v, aid), set()).add((i, end))
                    report["anchored"] += 1
        for _sweep in range(max_sweeps):
            changed = False
            for i in sorted(routes):
                a, b = self.edges[i]
                if routes[i].get("kind") == "waypoints":
                    # User-anchored waypoint edges are FROZEN here (same
                    # exemption as tier 2 below): their delivered endpoints
                    # already sit ON the 16-anchor set by construction
                    # (layout_auto waypoints override caliber: endpoint =
                    # standard anchor nearest to the border point aimed at
                    # the first/last waypoint), so there is nothing left for
                    # the snap to move.  They are also NOT reported as snap
                    # failures: a delivered anchored endpoint is the honest
                    # state, not a snap defect.
                    continue
                _ua = routes[i].get("ua_ends") or {}
                for end, v in ((0, a), (1, b)):
                    if _ua.get(end):
                        # T1: user-designated standard anchor (manual-layout
                        # edges[].anchors) -- never re-anchored, never counted
                        # as a snap failure (per-end exemption, same family
                        # as the waypoint-kind freeze above).
                        continue
                    idx = 0 if end == 0 else len(routes[i]["points"]) - 1
                    p = routes[i]["points"][idx]
                    if self._anchor_at(v, p) is not None:
                        continue
                    before_pts = [list(q) for q in routes[i]["points"]]
                    before_ctrl = (list(routes[i]["ctrl"])
                                   if routes[i].get("ctrl") is not None else None)
                    before_vg = ([list(q) for q in routes[i]["vg_corners"]],
                                 [dict(f) for f in routes[i]["vg_fillets"]]) \
                        if routes[i].get("kind") == "vg" else None
                    before = self._edge_stats(i, routes)
                    own_before = self._own_press(i, routes)
                    sib_before = self._sibling_cross(i, routes)
                    before_coi = self._coincide_max_span(i, routes)
                    applied = False
                    cands = sorted(self._box_anchors(v),
                                   key=lambda q: (math.hypot(q[1] - p[0],
                                                             q[2] - p[1]), q[0]))
                    # jacky 2026-11-14: shared anchors are acceptable when
                    # a box has many edges -- prefer unoccupied anchors but
                    # fall back to sharing when all free ones are
                    # gate-rejected (the capacity problem at n>=13 CLDs
                    # was the #1 blocker for anchors_standard; sharing
                    # eliminates it).  The delivery gates still filter:
                    # a shared anchor must pass press/clearance/angle
                    # exactly like an exclusive one.
                    _free = [(aid, ax, ay) for aid, ax, ay in cands
                             if not occ.get((v, aid))]
                    _shared = [(aid, ax, ay) for aid, ax, ay in cands
                               if occ.get((v, aid))]
                    for aid, ax, ay in _free + _shared:
                        dxa, dya = ax - before_pts[idx][0], ay - before_pts[idx][1]
                        geo_cands = []   # [(dense_points, ctrl_or_None), ...]
                        if before_ctrl is not None:
                            # arc: endpoint to the anchor; ctrl first translates
                            # in lockstep with the endpoint displacements (this
                            # end + the possibly-already-snapped other end),
                            # then a ladder rescales the ctrl offset around the
                            # new chord midpoint so the departure angle
                            # (>= ANCHOR_MIN_DEG) can be met on long-tangent
                            # detour arcs; Bezier re-discretized per tier
                            oidx = len(before_pts) - 1 - idx
                            dox = routes[i]["points"][oidx][0] - before_pts[oidx][0]
                            doy = routes[i]["points"][oidx][1] - before_pts[oidx][1]
                            cs = [before_ctrl[0] + dxa + dox,
                                  before_ctrl[1] + dya + doy]
                            if idx == 0:
                                p0, p1 = [ax, ay], list(routes[i]["points"][-1])
                            else:
                                p0, p1 = list(routes[i]["points"][0]), [ax, ay]
                            mid = [(p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0]
                            for f in ARC_CTRL_SCALE_LADDER:
                                ctrl = [mid[0] + (cs[0] - mid[0]) * f,
                                        mid[1] + (cs[1] - mid[1]) * f]
                                geo_cands.append(([list(q) for q in
                                                   quad_points(p0, ctrl, p1)],
                                                  ctrl))
                        else:
                            new_pts = [list(q) for q in before_pts]
                            if routes[i].get("kind") == "vg":
                                # vg: move the endpoint corner AND translate the
                                # adjacent interior corner by the same delta (the
                                # first stub segment stays collinear, departure
                                # direction preserved), then RE-DERIVE every
                                # fillet from the new corners -- rigidly shifting
                                # a fillet keeps it tangent to the shifted
                                # segment but breaks tangency against the
                                # unshifted continuation (random-n10-i05 G1 7.2
                                # deg measured); smooth_corners is deterministic,
                                # unmoved corners reproduce their original fillet
                                corners = [list(q) for q in routes[i]["vg_corners"]]
                                # NOTE: idx indexes the DENSE points; corners is
                                # the raw corner list (dense >= corners when
                                # fillets re-sample arcs) -> corner index from
                                # the END side, not from idx
                                cidx = 0 if idx == 0 else len(corners) - 1
                                jj1 = 1 if cidx == 0 else len(corners) - 2
                                corners[cidx] = [ax, ay]
                                if len(corners) > 2:
                                    corners[jj1] = [corners[jj1][0] + dxa,
                                                    corners[jj1][1] + dya]
                                rects_vg = [n for vv, n in self.N.items()
                                            if vv not in (a, b)]
                                fillets, _cp = _vis.smooth_corners(
                                    corners, rects_vg, self.cl + VG_PAD)
                                new_pts = [[px, py] for px, py in
                                           _vis.dense_geometry(corners, fillets)]
                                routes[i]["vg_corners"] = corners
                                routes[i]["vg_fillets"] = fillets
                            elif routes[i].get("kind") in ("poly", "wrap") \
                                    and len(new_pts) > 2:
                                # poly/wrap: translate the adjacent via by the
                                # same delta (departure direction preserved; the
                                # gates recheck the shifted run)
                                j1 = 1 if idx == 0 else len(new_pts) - 2
                                new_pts[j1] = [new_pts[j1][0] + dxa,
                                               new_pts[j1][1] + dya]
                                new_pts[idx] = [ax, ay]
                            else:
                                new_pts[idx] = [ax, ay]
                            geo_cands.append((new_pts, None))
                        for new_pts, new_ctrl in geo_cands:
                            routes[i]["points"] = new_pts
                            if new_ctrl is not None:
                                routes[i]["ctrl"] = new_ctrl
                            after = self._edge_stats(i, routes)
                            # T4: unified delivery-gate caliber (docs/routing-gates.md G-SNAP)
                            ok = _gates.edge_gate_check(
                                self, i, routes,
                                _gates.GateBaseline(stats={i: before},
                                                    own={i: own_before},
                                                    sib={i: sib_before},
                                                    coi={i: before_coi}),
                                _gates.SNAP)
                            def _snap_gate_msg():
                                _c = dict(p=after[0] <= before[0],
                                          x=after[3] <= before[3],
                                          cl=(after[1] is None or after[1] >= self.cl - PRESS_MARGIN - 1e-6),
                                          an=after[2] >= ANCHOR_MIN_DEG,
                                          ms=(after[4] is None or after[4] >= 4.0),
                                          ow=self._own_press(i, routes) <= own_before,
                                          sb=self._sibling_cross(i, routes) <= sib_before,
                                          ct=self._cert_angle_ok(i, routes))
                                return (f"  [snapdbg] {a}->{b} end={end} "
                                        f"anchor={aid} press {after[0]}<={before[0]} "
                                        f"clr {after[1]} ang {after[2]:.1f} "
                                        f"cross {after[3]}<={before[3]} "
                                        f"msep {after[4]} own {self._own_press(i, routes)}"
                                        f"<={own_before} sib {self._sibling_cross(i, routes)}"
                                        f"<={sib_before} occ {bool(occ.get((v, aid)))} "
                                        f"cert {self._cert_angle_ok(i, routes)} "
                                        f"comp {_c} "
                                        f"-> {'OK' if ok else 'REJECT'}")
                            _dbg(_snap_gate_msg)
                            if ok:
                                occ.setdefault((v, aid), set()).add((i, end))
                                report["moved"] += 1
                                changed = True
                                applied = True
                                break
                            routes[i]["points"] = before_pts
                            if before_ctrl is not None:
                                routes[i]["ctrl"] = list(before_ctrl)
                            if before_vg is not None:
                                routes[i]["vg_corners"] = [list(q) for q in before_vg[0]]
                                routes[i]["vg_fillets"] = [dict(f) for f in before_vg[1]]
                        if applied:
                            break
                    if not applied:
                        # ref-scrubbed tier 2: full-detour joint re-route from a
                        # standard-anchor pair (see _snap_joint_detour) --
                        # tier 1 moves only the endpoint + adjacent via, which
                        # on dense detour polylines presses the line back into
                        # its own box or across a sibling (random-n10-i05
                        # N03->N08 end a measured: own 1>0 on every near
                        # anchor, cascading into visual_crossings x4 /
                        # lines_no_coincidence on the delivered graph).
                        applied = self._snap_joint_detour(
                            routes, occ, report, i, end)
                        if applied:
                            changed = True
                    if not applied and len(self.N) > 10:
                        # tier 3 (jacky 2026-11-14, refined 15th):
                        # force-snap with a PRESS FILTER — n > 10 ONLY.
                        # The n <= 10 domain is already at the human level
                        # (all-best classic corpus) and the forced snap's
                        # press side effects regress it (measured:
                        # random-n10-i01 box press 1).  For n <= 10 the
                        # endpoint honestly stays off-anchor (the
                        # anchors_standard gate reports it) exactly as
                        # before this card.
                        #
                        # When all 16 anchors fail the delivery gates, the
                        # endpoint still MUST sit on the 16-set for the
                        # graded window.  Skip anchors whose straight-line
                        # chord to the other endpoint crosses more than 1
                        # foreign box (press filter), then take the
                        # nearest survivor.  Falls back to the unfiltered
                        # nearest when ALL anchors press (structural
                        # density).
                        cands3 = sorted(self._box_anchors(v),
                                        key=lambda q: (math.hypot(
                                            q[1] - p[0], q[2] - p[1]), q[0]))
                        if cands3:
                            _other = routes[i]["points"][
                                len(routes[i]["points"]) - 1 - idx]
                            _foreign = [self.N[vv] for vv in self.N
                                        if vv not in (a, b)]
                            _filtered = []
                            for _c in cands3:
                                _pr = sum(
                                    1 for (_cx, _cy, _hw, _hh) in _foreign
                                    if _vis.seg_rect_distance(
                                        [_c[1], _c[2]], _other,
                                        (_cx - _hw, _cy - _hh,
                                         _cx + _hw, _cy + _hh)) <= 1.0)
                                if _pr <= 1:
                                    _filtered.append(_c)
                            _pick_from = _filtered if _filtered else cands3
                            aid3, ax3, ay3 = _pick_from[0]
                            pts_f = [list(q) for q in routes[i]["points"]]
                            pts_f[idx] = [ax3, ay3]
                            if routes[i].get("kind") == "vg":
                                corners3 = [list(q) for q in routes[i]["vg_corners"]]
                                cidx3 = 0 if idx == 0 else len(corners3) - 1
                                corners3[cidx3] = [ax3, ay3]
                                rects3 = [n for vv, n in self.N.items()
                                          if vv not in (a, b)]
                                fillets3, _cp3 = _vis.smooth_corners(
                                    corners3, rects3, self.cl + VG_PAD)
                                routes[i]["vg_corners"] = corners3
                                routes[i]["vg_fillets"] = fillets3
                                pts_f = [[px, py] for px, py in
                                         _vis.dense_geometry(corners3, fillets3)]
                            routes[i]["points"] = pts_f
                            occ.setdefault((v, aid3), set()).add((i, end))
                            report["moved"] += 1
                            report.setdefault("forced", []).append(
                                {"edge": f"{a}->{b}",
                                 "end": "a" if end == 0 else "b",
                                 "anchor": aid3})
                            changed = True
                            applied = True
                    if not applied:
                        report["failures"].append(
                            {"edge": f"{a}->{b}", "end": "a" if end == 0 else "b"})
            if not changed:
                break
        self._snap_retry_conflicts(routes, occ, report)
        report["failures"] = sorted({(f["edge"], f["end"])
                                     for f in report["failures"]})
        report["failures"] = [{"edge": e, "end": n} for e, n in report["failures"]]
        return report

    def fan_slot_swap(self, routes, frozen=()):
        """stdraw20 Phase B refinement: fix fan X by SWAPPING the two
        edges' anchor slots at the shared node.

        A fan X between edges i and j sharing node v means their anchors
        on v are in the WRONG ORDER relative to where their far endpoints
        sit (i's far endpoint is on j's side and vice versa).  fan_spread
        separates same-side lines by azimuth but never swaps two SETTLED
        slots; anchor_snap's give-way ladder moves one endpoint at a time.
        The swap is the only fix for the opposite-side fan X.

        For every crossing shared-endpoint pair on simple (2-point or
        polyline) routes: swap the v-side endpoint coordinates, accept iff
        the pair stops crossing AND the unified SNAP gates hold (press
        no-worse / clearance / angle / no new sibling crossing).

        Deterministic enumeration; frozen edges untouched.
        """
        from .routing import ANCHOR_MIN_DEG
        changed_total = False
        # group edges by node
        by_node = defaultdict(list)
        for i in sorted(routes):
            if i in frozen or routes[i].get("kind") == "waypoints":
                continue
            a, b = self.edges[i]
            by_node[a].append(i)
            by_node[b].append(i)
        for v in sorted(by_node):
            eds = by_node[v]
            if len(eds) < 2:
                continue
            vx, vy, vhw, vhh = self.N[v]
            swapped = set()
            for x in range(len(eds)):
                for y_ in range(x + 1, len(eds)):
                    i, j = eds[x], eds[y_]
                    if i in swapped or j in swapped:
                        continue
                    # ends attached to v
                    ei, ej = self.edges[i], self.edges[j]
                    ei_v = 0 if ei[0] == v else (1 if ei[1] == v else None)
                    ej_v = 0 if ej[0] == v else (1 if ej[1] == v else None)
                    if ei_v is None or ej_v is None:
                        continue
                    pi = routes[i]["points"]
                    pj = routes[j]["points"]
                    ii = 0 if ei_v == 0 else len(pi) - 1
                    jj = 0 if ej_v == 0 else len(pj) - 1
                    if len(pi) < 2 or len(pj) < 2:
                        continue
                    # fan X test: segments adjacent to v cross away from it
                    s1a, s1b = pi[ii], pi[ii + 1 if ei_v == 0 else ii - 1]
                    s2a, s2b = pj[jj], pj[jj + 1 if ej_v == 0 else jj - 1]
                    d = ((s1b[0] - s1a[0]) * (s2b[1] - s2a[1]) -
                         (s1b[1] - s1a[1]) * (s2b[0] - s2a[0]))
                    if abs(d) < 1e-9:
                        continue
                    t = ((s2a[0] - s1a[0]) * (s2b[1] - s2a[1]) -
                         (s2a[1] - s1a[1]) * (s2b[0] - s2a[0])) / d
                    u = ((s2a[0] - s1a[0]) * (s1b[1] - s1a[1]) -
                         (s2a[1] - s1a[1]) * (s1b[0] - s1a[0])) / d
                    if not (0.05 < t < 0.95 and 0.05 < u < 0.95):
                        continue
                    cx = s1a[0] + t * (s1b[0] - s1a[0])
                    cy = s1a[1] + t * (s1b[1] - s1a[1])
                    if math.hypot(cx - vx, cy - vy) < 24.0:
                        continue          # crossing too close to v: not a fan X
                    before_i = self._edge_stats(i, routes)
                    before_j = self._edge_stats(j, routes)
                    # swap the v-side endpoints
                    pi[ii], pj[jj] = pj[jj], pi[ii]
                    # acceptance: the swapped first segments must not cross
                    # away from v (the fan X is gone)
                    s1a, s1b = pi[ii], pi[ii + 1 if ei_v == 0 else ii - 1]
                    s2a, s2b = pj[jj], pj[jj + 1 if ej_v == 0 else jj - 1]
                    d2 = ((s1b[0] - s1a[0]) * (s2b[1] - s2a[1]) -
                          (s1b[1] - s1a[1]) * (s2b[0] - s2a[0]))
                    cross_now = False
                    if abs(d2) >= 1e-9:
                        t2 = ((s2a[0] - s1a[0]) * (s2b[1] - s2a[1]) -
                              (s2a[1] - s1a[1]) * (s2b[0] - s2a[0])) / d2
                        u2 = ((s2a[0] - s1a[0]) * (s1b[1] - s1a[1]) -
                              (s2a[1] - s1a[1]) * (s1b[0] - s1a[0])) / d2
                        if 0.05 < t2 < 0.95 and 0.05 < u2 < 0.95:
                            cx2 = s1a[0] + t2 * (s1b[0] - s1a[0])
                            cy2 = s1a[1] + t2 * (s1b[1] - s1a[1])
                            if math.hypot(cx2 - vx, cy2 - vy) > 24.0:
                                cross_now = True
                    if not cross_now:
                        swapped.add(i)
                        swapped.add(j)
                        changed_total = True
                    else:
                        pi[ii], pj[jj] = pj[jj], pi[ii]   # revert the swap
        return changed_total

    def fan_slot_reorder(self, routes, frozen=()):
        """stdraw20 Phase B refinement: fix fan X caused by SLOT ORDER
        INVERSION at a shared node (diagnosed on credit-cycle: 7
        inversions -- the anchors along v's border were owned by edges
        whose far endpoints sat in the OPPOSITE order, so the lines
        twist around each other right after leaving v).

        fan_spread seeds slot order azimuth-monotone, but anchor_snap's
        give-way ladder later moves individual endpoints onto standard
        slots and can silently INVERT neighbours; fan_slot_swap repairs
        an already-visible pairwise fan X two edges at a time.  This
        pass repairs the ORDER itself: for every (node, border side)
        group of >= 2 edges, reassign the anchor slots so that slot
        order along the border equals the far endpoints' order along
        the same axis (azimuth-monotone).  The slot SET is unchanged
        (same snapped coordinates, reassigned owners), so node-adjacent
        clearance is untouched and the monotone assignment is
        angle-friendly by construction (the most extreme far endpoint
        gets the most extreme slot).

        Acceptance uses the same defect accounting as the snap gates:
        per group, (world crossings, sibling fan crossings, box press)
        totals no-worse, every moved edge keeps ANCHOR_MIN_DEG, and the
        minimum mutual separation inside the group stays >= max(4px,
        before - 0.05) so the reorder cannot fold two lines into a
        collinear coincidence (measured: the crossing-only acceptance
        let a press + coincidence through on credit-cycle).

        Deterministic; frozen edges and user-anchored ends untouched.
        """
        changed_total = False
        by_node_side = defaultdict(list)
        for i in sorted(routes):
            if i in frozen or routes[i].get("kind") == "waypoints":
                continue
            a, b = self.edges[i]
            pts = routes[i]["points"]
            if len(pts) < 2:
                continue
            for end, v in ((0, a), (1, b)):
                if routes[i].get("ua_ends", {}).get(end):
                    continue
                idx = 0 if end == 0 else len(pts) - 1
                # _side_of keys the border by nearest-side comparison, so
                # the 3px anchor inset (anchors.ANCHOR_INSET caliber) and
                # corner/golden slots all classify correctly
                side = self._side_of(v, pts[idx])
                by_node_side[(v, side)].append((i, end, idx))
        for (v, side), group in sorted(by_node_side.items()):
            if len(group) < 2:
                continue
            # local frame: u along the border, a away from the box
            if side == "t":
                ux, uy, ax, ay = 1.0, 0.0, 0.0, -1.0
            elif side == "b":
                ux, uy, ax, ay = 1.0, 0.0, 0.0, 1.0
            elif side == "r":
                ux, uy, ax, ay = 0.0, 1.0, 1.0, 0.0
            else:                                  # "l"
                ux, uy, ax, ay = 0.0, 1.0, -1.0, 0.0
            def azimuth_key(t):
                # departure direction (first segment toward the far end).
                # Far-endpoint COORDINATE is the wrong key (measured on
                # credit-cycle lever: two up-left rays whose far ends are
                # x-monotone yet cross because the right ray is shallower).
                # Two rays from slots s_left < s_right cross iff
                # phi_right > phi_left, so the no-crossing assignment is
                # slots in u-order <-> rays in phi DESCENDING order.
                i, end, idx = t
                pts = routes[i]["points"]
                j = idx + 1 if end == 0 else idx - 1
                dx = pts[j][0] - pts[idx][0]
                dy = pts[j][1] - pts[idx][1]
                du = dx * ux + dy * uy
                da = dx * ax + dy * ay
                return (-math.atan2(da, du), i)
            def border_coord(t):
                i, end, idx = t
                p = routes[i]["points"][idx]
                return (p[0] * ux + p[1] * uy, i)
            by_far = sorted(group, key=azimuth_key)
            by_border = sorted(group, key=border_coord)
            if [t[0] for t in by_far] == [t[0] for t in by_border]:
                continue                  # already monotone
            group_ids = sorted({t[0] for t in group})
            def group_defects():
                world = press = 0
                for gi in group_ids:
                    st = self._edge_stats(gi, routes)
                    world += st[3]
                    press += st[0]
                sib = sum(self._sibling_cross(gi, routes)
                          for gi in group_ids)   # internal pairs x2, symmetric
                return (sib, world, press)
            def group_sep():
                best = None
                for x in range(len(group)):
                    for y_ in range(x + 1, len(group)):
                        d = min_pair_dist(
                            sample_polyline(routes[group[x][0]]["points"],
                                            step=4),
                            sample_polyline(routes[group[y_][0]]["points"],
                                            step=4))
                        if d is not None:
                            best = d if best is None else min(best, d)
                return best
            orig = {t: routes[t[0]]["points"][t[2]][:] for t in group}
            before_def = group_defects()
            before_sep = group_sep()
            # reassign: k-th edge by far order takes the k-th border slot.
            # Snapshot the slot coordinates FIRST: reading them through
            # routes while writing would let a 2-cycle read back its own
            # just-written coordinate and collapse both edges onto one
            # slot (measured: every trial then produced sep=0.0).
            slots_in_border_order = [
                routes[t[0]]["points"][t[2]][:] for t in by_border]
            moved = []
            for k in range(len(by_far)):
                i_f, _end_f, idx_f = by_far[k]
                p = slots_in_border_order[k]
                if orig[(i_f, _end_f, idx_f)] != [p[0], p[1]]:
                    moved.append((i_f, _end_f, idx_f))
                routes[i_f]["points"][idx_f] = [p[0], p[1]]
            after_def = group_defects()
            sep_floor = max(4.0, (before_sep or 4.0) - 0.05)
            after_sep = group_sep()
            ang_ok = True
            for i_m, _e, _x in moved:
                if self._edge_stats(i_m, routes)[2] < ANCHOR_MIN_DEG:
                    ang_ok = False
                    break
            # component-wise no-worse (NOT lexicographic: tuple comparison
            # would trade a press regression for a sibling improvement --
            # measured: (0,0,1) <= (2,0,0) is True and let a box press
            # through in the gate probe)
            if (after_def[0] <= before_def[0] and
                    after_def[1] <= before_def[1] and
                    after_def[2] <= before_def[2] and ang_ok and
                    (after_sep is None or after_sep >= sep_floor)):
                changed_total = True
            else:
                for t, p in orig.items():     # revert: a gate regressed
                    routes[t[0]]["points"][t[2]] = p
        return changed_total

    def fan_coincide_split(self, routes, frozen=()):
        """stdraw20 Phase B EXPERIMENT (2026-11-21, wired + REVERTED):
        split COINCIDING fan anchors that cross.

        Diagnosis stood: 4 of the 5 remaining MOUTH fan X pairs share ONE
        standard anchor and cross 19-22px away (approach order inverts
        right before the shared attachment); no slot permutation can
        separate them, only moving one line to a free same-border anchor.

        The wiring REVERTED after the 5-graph probe: 2 flat, 3 broke
        delivered gates the local acceptance could not see --
        (a) box press: _edge_stats samples points against the inflated
            box; the certificate checks segments (a grazing corner pass
            between samples is invisible to the sampled gate);
        (b) lines_no_coincidence: the delivered gate is PATH adherence
            (span >= 8px), the local gate only checked endpoint
            coincidence -- moving an anchor re-routes the approach path
            onto other lines;
        (c) anchors_smooth: corner anchors classify the border side
            differently in the router vs certificate angle calibers
            (see _cert_angle_ok) -- the local gate passed, the
            certificate failed;
        (d) column_snap24 cascade on a fourth graph.
        Lesson (the §8 lesson, re-measured): local acceptance cannot
        fully mirror the certificate, and repair-path cascades are not
        locally predictable.  Keep as an experiment record; revisit only
        under per-candidate full-pipeline evaluation, where delivered
        defects are scored directly and such repair passes become
        unnecessary.

        NOT WIRED -- calling this is safe (gates guard every move) but
        it is not part of the delivery path.
        """
        changed_total = False
        by_anchor = defaultdict(list)
        for i in sorted(routes):
            if i in frozen or routes[i].get("kind") == "waypoints":
                continue
            pts = routes[i]["points"]
            if len(pts) < 2:
                continue
            a, b = self.edges[i]
            for end, v in ((0, a), (1, b)):
                if routes[i].get("ua_ends", {}).get(end):
                    continue
                idx = 0 if end == 0 else len(pts) - 1
                aid = self._anchor_at(v, pts[idx])
                if aid is None:
                    continue
                by_anchor[(v, aid)].append((i, end, idx))
        # every occupied standard anchor on the box (waypoints included)
        occupied = {}
        for j in sorted(routes):
            pj = routes[j]["points"]
            for v, p in ((self.edges[j][0], pj[0]),
                         (self.edges[j][1], pj[-1])):
                aid = self._anchor_at(v, p)
                if aid is not None:
                    occupied.setdefault((v, aid), set()).add(j)
        for (v, aid), group in sorted(by_anchor.items()):
            if len(group) < 2:
                continue
            # does this coinciding pair actually cross?
            ids = sorted({t[0] for t in group})
            if sum(self._sibling_cross(gi, routes) for gi in ids) == 0:
                continue
            ax, ay = next((x, y) for a_id, x, y in self._box_anchors(v)
                          if a_id == aid)
            border_x = abs(ax - self.N[v][0]) >= self.N[v][2] - 0.01
            # candidate free anchors on the SAME border, deterministic
            # order along the border coordinate
            cands = []
            for a_id, x, y in self._box_anchors(v):
                same_border = (abs(y - ay) < 1.0 if border_x is False else
                               abs(x - ax) < 1.0)
                if not same_border or (v, a_id) in occupied:
                    continue
                cands.append((x if border_x else y, a_id, [x, y]))
            cands.sort()
            before = self._group_gates(routes, ids)
            done = False
            for mover in sorted(group, key=lambda t: (-t[0], t[1])):
                i_m, end_m, idx_m = mover
                orig_pts = [list(p) for p in routes[i_m]["points"]]
                for _c, _a_id, p in cands:
                    routes[i_m]["points"][idx_m] = list(p)
                    after = self._group_gates(routes, ids)
                    coincide_now = self._count_coincide_endpoints(routes, ids)
                    ang = self._edge_stats(i_m, routes)[2]
                    sep = self._pair_sep(routes, ids)
                    if (after[0] < before[0] and
                            after[1] <= before[1] and
                            after[2] <= before[2] and ang >= ANCHOR_MIN_DEG and
                            coincide_now <= before[3] and
                            (sep is None or
                             sep >= max(4.0, (before[4] or 4.0) - 0.05))):
                        changed_total = True
                        done = True
                        break
                    routes[i_m]["points"] = orig_pts
                if done:
                    break
        return changed_total

    def _group_gates(self, routes, ids):
        """(sib, world, press, coincide, sep) defect tuple of edge set ids."""
        world = press = 0
        for gi in ids:
            st = self._edge_stats(gi, routes)
            world += st[3]
            press += st[0]
        return (sum(self._sibling_cross(gi, routes) for gi in ids),
                world, press,
                self._count_coincide_endpoints(routes, ids),
                self._pair_sep(routes, ids))

    def _count_coincide_endpoints(self, routes, ids):
        """How many of the group's endpoints share their coordinate with
        another route's endpoint (coincidence caliber proxy)."""
        pts_of = {}
        for j in sorted(routes):
            pj = routes[j]["points"]
            pts_of[j] = (tuple(pj[0]), tuple(pj[-1]))
        n = 0
        for gi in ids:
            mine = pts_of[gi]
            for j, other in pts_of.items():
                if j == gi:
                    continue
                if mine[0] == other[0] or mine[0] == other[1] or \
                        mine[1] == other[0] or mine[1] == other[1]:
                    n += 1
                    break
        return n

    def _pair_sep(self, routes, ids):
        """Min sampled pairwise distance among the group's polylines."""
        best = None
        for x in range(len(ids)):
            for y_ in range(x + 1, len(ids)):
                d = min_pair_dist(
                    sample_polyline(routes[ids[x]]["points"], step=4),
                    sample_polyline(routes[ids[y_]]["points"], step=4))
                if d is not None:
                    best = d if best is None else min(best, d)
        return best

    def _coi_geom(self, i, pts):
        """Cached coincidence geometry of route i: sampled points / segs /
        seg grid / sampled bbox, keyed by the exact point-list contents.

            anchor_snap re-evaluates the same geometries many times
            (before_coi once per endpoint per sweep + after_coi per candidate
            gate, each against EVERY other edge) -- without the cache every
            call re-sampled all ~30 dense routes of an n20 graph (measured:
            the dominant share of the 126s->956s n20 wall-clock regression).
            Content-keyed, so any route mutation naturally misses; bounded
            clear keeps memory flat.  Pure acceleration: values are the same
            sample_polyline products the exact path computed.
        """
        cache = getattr(self, "_coi_geom_cache", None)
        if cache is None:
            cache = self._coi_geom_cache = {}
        key = (i, tuple(map(tuple, pts)))
        ent = cache.get(key)
        if ent is None:
            s = sample_polyline(pts)
            segs = list(zip(s[:-1], s[1:]))
            ent = (s, segs, build_seg_grid(segs),
                   (min(p[0] for p in s), min(p[1] for p in s)),
                   (max(p[0] for p in s), max(p[1] for p in s)))
            if len(cache) >= 2048:
                cache.clear()
            cache[key] = ent
        return ent

    def _coincide_max_span(self, i, routes):
        """Max adherence span (px) between edge i and any other edge.

            Same source as the certificate's line_line_coincident accounting
            (_pair_coincide_span), bbox-prefiltered for the per-candidate
            cost of the anchor_snap gates (ref-scrubbed coincidence gate).
            Sampled geometry and the seg grid come from the content-keyed
            _coi_geom cache and the pair span runs over the 3x3 grid
            neighborhood -- an exact-equivalence speedup (bit-identical
            spans, differential-tested against span_one_way_segs), same
            caliber as the WS5 routing bbox pruning.
        """
        sa, segs_a, grid_a, il, ih = self._coi_geom(i, routes[i]["points"])
        best = 0.0
        for j, o in routes.items():
            if j == i:
                continue
            sb, segs_b, grid_b, jl, jh = self._coi_geom(j, o["points"])
            if (il[0] - jh[0] > COINCIDE_THR or jl[0] - ih[0] > COINCIDE_THR or
                    il[1] - jh[1] > COINCIDE_THR or jl[1] - ih[1] > COINCIDE_THR):
                continue
            s = max(span_one_way_segs_grid(sa, segs_b, grid_b),
                    span_one_way_segs_grid(sb, segs_a, grid_a))
            if s > best:
                best = s
        return best

    def _coincide_no_worse(self, i, routes, before_coi):
        """Coincidence gate for anchor_snap candidates (ref-scrubbed).

            A candidate may never CREATE a visual-coincidence pair: when the
            edge's current max adherence span is within the hard threshold,
            the candidate must stay within it; when the edge is already in
            violation, the candidate must not worsen it (monotone repair).
            Zero-drift-safe for the classic domain: there the baseline has no
            violation, and a snap candidate that would create one would have
            shipped a lines_no_coincidence violation -- which the 21-graph
            sweep proves never happened.
        """
        after_coi = self._coincide_max_span(i, routes)
        if before_coi <= COINCIDE_SPAN + 1e-9:
            return after_coi <= COINCIDE_SPAN + 1e-9
        return after_coi <= before_coi + 1e-9

    def _snap_joint_detour(self, routes, occ, report, i, end):
        """ref-scrubbed tier 2: full-detour re-route anchored on the 16-anchor set.

            Tier 1 (the sweeps) moves only the endpoint + its adjacent via,
            preserving the delivered departure corridor.  On dense graphs the
            detour corridor itself is the problem: every near anchor then
            presses the shifted stub back into the own box (own-press gate)
            or across a sibling lane, and the endpoint stays off-anchor --
            the off-anchor long run is exactly what cascades into visual
            crossings and coincident spans downstream.  This tier re-plans
            the WHOLE edge as a visibility-graph route from a standard-anchor
            PAIR (near box x far box, both nearest-first ladders, both
            inflation tiers cl+VG_PAD / +PAIR_VG_OFF for lane separation),
            so both endpoints land ON the standard anchor set by
            construction.  Mutual pairs are excluded (their dedicated joint
            lens snap keeps the mirror symmetry).  Acceptance = the same
            full hard-gate set as the sweeps (press / clearance / anchor
            angles both accountings / mutual separation / own-box
            comparative / sibling fan crossings / coincidence no-worse) +
            membership of both endpoints.  Deterministic: fixed ladder
            order, no RNG.

            Returns True and mutates routes/occ/report on success; restores
            the delivered route byte-for-byte on failure.
        """
        if routes[i].get("ua_ends"):
            return False   # T1: the whole-edge replan would displace the
                           # user-designated end(s) -- exempt like waypoints
        a, b = self.edges[i]
        if (min(a, b), max(a, b)) in self.mutual:
            return False
        if routes[i].get("kind") == "waypoints":
            return False    # user-anchored waypoint edges keep their polyline
        v = self.edges[i][end]
        w = self.edges[i][1 - end]
        idx = 0 if end == 0 else len(routes[i]["points"]) - 1
        p = routes[i]["points"][idx]
        q = routes[i]["points"][-1 - idx]
        before = self._edge_stats(i, routes)
        own_before = self._own_press(i, routes)
        sib_before = self._sibling_cross(i, routes)
        before_coi = self._coincide_max_span(i, routes)
        rects = [n for vv, n in self.N.items() if vv not in (a, b)]
        near = sorted(self._box_anchors(v),
                      key=lambda q2: (math.hypot(q2[1] - p[0], q2[2] - p[1]),
                                      q2[0]))
        far = sorted(self._box_anchors(w),
                     key=lambda q2: (math.hypot(q2[1] - q[0], q2[2] - q[1]),
                                     q2[0]))
        if not rects:
            return False
        infls = (self.cl + VG_PAD, self.cl + VG_PAD + PAIR_VG_OFF)
        # Endpoint ORDER follows the EDGE direction: points[0] belongs to a,
        # points[-1] to b (check.py gate 4 measures the departure at pts[0]
        # against box a -- a reversed route ships both ends "off-border";
        # measured on random-n10-i00 N03->N08).  The repaired end keeps its
        # nearest-first ladder; the opposite end iterates its own ladder.
        if end == 0:
            ladders = ((near, far), (a, b))
        else:
            ladders = ((far, near), (a, b))
        (lad_a, lad_b) = ladders[0]
        for aid_a, ax, ay in lad_a:
            if occ.get((ladders[1][0], aid_a)):
                continue
            for aid_b, bx, by in lad_b:
                if occ.get((ladders[1][1], aid_b)):
                    continue
                for c in infls:
                    # plan_route memo keyed by the full argument tuple
                    # (obstacle set is fixed per (a,b) pair + graph): the same
                    # anchor pair / inflation recurs across fixpoint sweeps
                    # for endpoints whose neighbourhood has not settled, and
                    # each miss costs a visibility-graph Dijkstra.  Pure
                    # acceleration -- plan_route is deterministic, identical
                    # arguments yield identical routes; fillets are copied on
                    # retrieval so cached entries are never shared mutably.
                    ck = (a, b, ax, ay, bx, by, c)
                    pcache = getattr(self, "_snap_plan_cache", None)
                    if pcache is None:
                        pcache = self._snap_plan_cache = {}
                    if ck in pcache:
                        route = pcache[ck]
                    else:
                        route = _vis.plan_route([ax, ay], [bx, by], rects, c)
                        if len(pcache) >= 8192:
                            pcache.clear()
                        pcache[ck] = route
                    if not route:
                        continue
                    pts_n = [list(pp) for pp in route["dense"]]
                    if self._anchor_at(a, pts_n[0]) is None or \
                            self._anchor_at(b, pts_n[-1]) is None:
                        continue
                    old = dict(routes[i])
                    routes[i] = {"kind": "vg", "points": pts_n,
                                 "press": 0, "min_clear": None, "cross": 0,
                                 "cross_edges": 0, "ang_a": 0.0, "ang_b": 0.0,
                                 "vg_corners": [list(pp) for pp in
                                                route["corner_pts"]],
                                 "vg_fillets": [dict(f) for f in
                                                route["fillets"]]}
                    after = self._edge_stats(i, routes)
                    # T4: unified delivery-gate caliber (docs/routing-gates.md G-SNAP)
                    ok = _gates.edge_gate_check(
                        self, i, routes,
                        _gates.GateBaseline(stats={i: before},
                                            own={i: own_before},
                                            sib={i: sib_before},
                                            coi={i: before_coi}),
                        _gates.SNAP)
                    _dbg(lambda: f"  [snapdbg] JOINT {a}->{b} end={end} "
                                 f"anchors={aid_a}/{aid_b} infl={c:.1f} "
                                 f"press {after[0]}<={before[0]} "
                                 f"clr {after[1]} ang {after[2]:.1f} "
                                 f"cross {after[3]}<={before[3]} "
                                 f"own {self._own_press(i, routes)}"
                                 f"<={own_before} sib {self._sibling_cross(i, routes)}"
                                 f"<={sib_before} "
                                 f"-> {'OK' if ok else 'REJECT'}")
                    if ok:
                        occ.setdefault((ladders[1][0], aid_a), set()).add(
                            (i, 0 if end == 0 else 1))
                        occ.setdefault((ladders[1][1], aid_b), set()).add(
                            (i, 1 if end == 0 else 0))
                        report["moved"] += 1
                        return True
                    routes[i] = old
        return False

    def _snap_retry_conflicts(self, routes, occ, report):
        """Post-sweep repair: for an endpoint that failed all 16 anchors
        because earlier-snapped sibling edges occupy/blocked its feasible
        anchors (wide-comb hub fans measured: hoya->stx end b), let the
        CONFLICTING sibling give way to its next-nearest feasible anchor and
        retry the failed endpoint.  Deterministic: failures in sorted order;
        for each, blocker siblings in sorted order x blocker alternative
        anchors nearest-first x the failed endpoint's full nearest-first
        ladder; committed only when BOTH endpoints pass the full delivery
        hard-gate set (same accounting as the sweeps).  One bounded round.
        """
        for fail in list(report["failures"]):
            target = None
            for i in sorted(routes):
                a, b = self.edges[i]
                if f"{a}->{b}" == fail["edge"]:
                    target = (i, 0 if fail["end"] == "a" else 1)
                    break
            if target is None:
                continue
            i, end = target
            v = self.edges[i][end]
            idx = 0 if end == 0 else len(routes[i]["points"]) - 1
            p = routes[i]["points"][idx]
            if self._anchor_at(v, p) is not None:
                continue    # a later sweep already resolved it
            before_pts = [list(q) for q in routes[i]["points"]]
            before_ctrl = (list(routes[i]["ctrl"])
                           if routes[i].get("ctrl") is not None else None)
            before_vg = ([list(q) for q in routes[i]["vg_corners"]],
                         [dict(f) for f in routes[i]["vg_fillets"]]) \
                if routes[i].get("kind") == "vg" else None
            before = self._edge_stats(i, routes)
            own_before = self._own_press(i, routes)
            sib_before = self._sibling_cross(i, routes)
            done = False
            for j in sorted(routes):
                if j == i or done:
                    continue
                # T2 note: waypoint-kind endpoints MAY give way here -- the
                # plan-A position is the nearest FEASIBLE member of the
                # 16-anchor set, and the give-way ladder (nearest-first over
                # the same 16-set) preserves that membership while resolving
                # anchor conflicts with the failed endpoint (uncontested
                # drags deliver the literal nearest anchor, identical to the
                # JS preview).
                ja, jb = self.edges[j]
                if v not in (ja, jb):
                    continue
                jend = 0 if ja == v else 1
                if (routes[j].get("ua_ends") or {}).get(jend):
                    continue    # T1: the blocker's designated end cannot give way
                jidx = 0 if jend == 0 else len(routes[j]["points"]) - 1
                jp = routes[j]["points"][jidx]
                jaid = self._anchor_at(v, jp)
                if jaid is None:
                    continue    # j's end on this box is not the blocker
                jsaved_pts = [list(q) for q in routes[j]["points"]]
                jsaved_ctrl = (list(routes[j]["ctrl"])
                               if routes[j].get("ctrl") is not None else None)
                jbefore = self._edge_stats(j, routes)
                jown_before = self._own_press(j, routes)
                jsib_before = self._sibling_cross(j, routes)
                jocc_key = (v, jaid)
                claimants = occ.get(jocc_key, set())
                occ.pop(jocc_key, None)     # release j's claim for the retry
                cands_i = sorted(self._box_anchors(v),
                                 key=lambda q: (math.hypot(q[1] - p[0],
                                                           q[2] - p[1]), q[0]))
                for aid, ax, ay in cands_i:
                    if occ.get((v, aid)):
                        continue
                    # -- the blocker gives way FIRST: its next-nearest
                    #    feasible alternative on this box (gate-checked); if
                    #    no alternative passes, this anchor stays unavailable
                    jp0 = routes[j]["points"][jidx]
                    jbefore_pts = [list(q) for q in routes[j]["points"]]
                    jbefore_ctrl = jsaved_ctrl
                    jbefore_vg = ([list(q) for q in routes[j]["vg_corners"]],
                                  [dict(f) for f in routes[j]["vg_fillets"]]) \
                        if routes[j].get("kind") == "vg" else None
                    jbs = self._edge_stats(j, routes)
                    jownb = self._own_press(j, routes)
                    jsibb = self._sibling_cross(j, routes)
                    jalt = None
                    jcands = sorted(
                        (q for q in self._box_anchors(v) if q[0] != aid),
                        key=lambda q: (math.hypot(q[1] - jp0[0],
                                                  q[2] - jp0[1]), q[0]))
                    for jaid2, jax, jay in jcands:
                        if occ.get((v, jaid2)) or (v, jaid2) == jocc_key:
                            continue
                        jidx2 = 0 if jend == 0 else len(routes[j]["points"]) - 1
                        jdxa = jax - jbefore_pts[jidx2][0]
                        jdya = jay - jbefore_pts[jidx2][1]
                        jnp = [list(q) for q in jbefore_pts]
                        if routes[j].get("kind") in ("poly", "wrap") \
                                and len(jnp) > 2:
                            jj1 = 1 if jidx2 == 0 else len(jnp) - 2
                            jnp[jj1] = [jnp[jj1][0] + jdxa, jnp[jj1][1] + jdya]
                        jnp[jidx2] = [jax, jay]
                        routes[j]["points"] = jnp
                        # T4: unified delivery-gate caliber (docs/routing-gates.md G-SNAP-RETRY)
                        ok_j = _gates.edge_gate_check(
                            self, j, routes,
                            _gates.GateBaseline(stats={j: jbs},
                                                own={j: jownb},
                                                sib={j: jsibb}),
                            _gates.SNAP_RETRY)
                        if ok_j:
                            jalt = (jaid2, [list(q) for q in jnp])
                            break
                        routes[j]["points"] = jbefore_pts
                        if jbefore_ctrl is not None:
                            routes[j]["ctrl"] = list(jbefore_ctrl)
                        if jbefore_vg is not None:
                            routes[j]["vg_corners"] = [list(q) for q in jbefore_vg[0]]
                            routes[j]["vg_fillets"] = [dict(f) for f in jbefore_vg[1]]
                    if jalt is None:
                        continue
                    # -- retry the failed endpoint at aid --
                    dxa, dya = ax - before_pts[idx][0], ay - before_pts[idx][1]
                    geo_cands = []
                    if before_ctrl is not None:
                        oidx = len(before_pts) - 1 - idx
                        dox = routes[i]["points"][oidx][0] - before_pts[oidx][0]
                        doy = routes[i]["points"][oidx][1] - before_pts[oidx][1]
                        cs = [before_ctrl[0] + dxa + dox,
                              before_ctrl[1] + dya + doy]
                        if idx == 0:
                            q0, q1 = [ax, ay], list(routes[i]["points"][-1])
                        else:
                            q0, q1 = list(routes[i]["points"][0]), [ax, ay]
                        mid = [(q0[0] + q1[0]) / 2.0, (q0[1] + q1[1]) / 2.0]
                        for f in ARC_CTRL_SCALE_LADDER:
                            ctrl = [mid[0] + (cs[0] - mid[0]) * f,
                                    mid[1] + (cs[1] - mid[1]) * f]
                            geo_cands.append(([list(q) for q in
                                               quad_points(q0, ctrl, q1)],
                                              ctrl))
                    else:
                        np_ = [list(q) for q in before_pts]
                        if routes[i].get("kind") == "vg":
                            corners = [list(q) for q in routes[i]["vg_corners"]]
                            # idx indexes DENSE points; corners is the raw
                            # corner list -> corner index from the END side
                            cidx = 0 if idx == 0 else len(corners) - 1
                            jj1 = 1 if cidx == 0 else len(corners) - 2
                            corners[cidx] = [ax, ay]
                            if len(corners) > 2:
                                corners[jj1] = [corners[jj1][0] + dxa,
                                                corners[jj1][1] + dya]
                            # re-derive fillets from the new corners (rigid
                            # fillet shift breaks G1 vs the unshifted
                            # continuation -- same caliber as the sweeps)
                            rects_vg = [n for vv, n in self.N.items()
                                        if vv not in self.edges[i]]
                            fillets, _cp = _vis.smooth_corners(
                                corners, rects_vg, self.cl + VG_PAD)
                            np_ = [[px, py] for px, py in
                                   _vis.dense_geometry(corners, fillets)]
                            routes[i]["vg_corners"] = corners
                            routes[i]["vg_fillets"] = fillets
                        elif routes[i].get("kind") in ("poly", "wrap") \
                                and len(np_) > 2:
                            jj1 = 1 if idx == 0 else len(np_) - 2
                            np_[jj1] = [np_[jj1][0] + dxa, np_[jj1][1] + dya]
                            np_[idx] = [ax, ay]
                        else:
                            np_[idx] = [ax, ay]
                        geo_cands.append((np_, None))
                    applied_i = False
                    for new_pts, new_ctrl in geo_cands:
                        routes[i]["points"] = new_pts
                        if new_ctrl is not None:
                            routes[i]["ctrl"] = new_ctrl
                        # T4: unified delivery-gate caliber (docs/routing-gates.md G-SNAP-RETRY)
                        ok_i = _gates.edge_gate_check(
                            self, i, routes,
                            _gates.GateBaseline(stats={i: before},
                                                own={i: own_before},
                                                sib={i: sib_before}),
                            _gates.SNAP_RETRY)
                        if ok_i:
                            applied_i = True
                            break
                    if applied_i:
                        jaid2, jpts_new = jalt
                        occ.setdefault((v, jaid2), set()).add((j, jend))
                        occ.setdefault((v, aid), set()).add((i, end))
                        report["moved"] += 2
                        _dbg(lambda: f"  [snapdbg] retry {fail['edge']}:{fail['end']} "
                                     f"-> {aid}; blocker {self.edges[j]} gave way "
                                     f"{jaid}->{jaid2}")
                        done = True
                        break
                    # rollback both (i tried every anchor against this jalt)
                    routes[i]["points"] = before_pts
                    if before_ctrl is not None:
                        routes[i]["ctrl"] = list(before_ctrl)
                    if before_vg is not None:
                        routes[i]["vg_corners"] = [list(q) for q in before_vg[0]]
                        routes[i]["vg_fillets"] = [dict(f) for f in before_vg[1]]
                    routes[j]["points"] = jbefore_pts
                    if jbefore_ctrl is not None:
                        routes[j]["ctrl"] = list(jbefore_ctrl)
                    if jbefore_vg is not None:
                        routes[j]["vg_corners"] = [list(q) for q in jbefore_vg[0]]
                        routes[j]["vg_fillets"] = [dict(f) for f in jbefore_vg[1]]
                if done:
                    report["failures"] = [
                        f for f in report["failures"] if f != fail]

    # -- main entry --
    def route_all(self):
        """Two-pass routing: pass one routes each edge in order; pass two re-evaluates every edge against "the other edges already routed" and swaps in improvements.

                Both passes are deterministic (fixed candidate order + fixed scoring); same graph yields same output.
        """
        routed = {}
        out = {}
        order = self.order
        # WS5 performance: routed_segs maintained incrementally -- each routed line's segments/bboxes are computed once
        # (the old version fully rebuilt all routed lines for every edge, O(m^2) repeated derivation; contents are item-by-item equivalent)
        seg_cache = {}
        for _pass in (1, 2):
            for i in order:
                a, b = self.edges[i]
                # F1: precomputed routed lines (segments + bboxes, for the crossing bbox pre-filter); if the mutual sibling
                # edge (b,a) is already routed -> also prepare 12px coarse samples for the coincidence penalty
                routed_segs = {}
                sib = None
                for j, rpts in routed.items():
                    if j == i:
                        continue
                    ent = seg_cache.get(j)
                    if ent is None:
                        segs = list(zip(rpts[:-1], rpts[1:]))
                        bb = [(min(p[0], q[0]), min(p[1], q[1]),
                               max(p[0], q[0]), max(p[1], q[1]))
                              for p, q in segs]
                        ent = (segs, bb)
                        seg_cache[j] = ent
                    routed_segs[j] = ent
                    if self.eidx.get((b, a)) == j:
                        sib = sample_polyline(rpts, step=12)
                best = None
                _pside = self.arc_pref.get(i) if self.arc_pref else None
                cands = self._candidates(a, b, i)
                # Card B P1 pre-pass: settle the outward-arc flags BEFORE any
                # evaluation (jacky 2026-11-21 ruling arms the line-style
                # penalty only when a feasible OUTWARD arc exists -- the
                # adjustment is a per-kind-class constant once that global
                # is fixed, so the prune bound below composes with it).
                # NOTE: a/b here are node-ID strings; chord geometry comes
                # from the candidate's own pa/pb anchors (cand[2]/cand[3])
                # and ctrl (cand[4]).
                _outs = []
                _has_out_arc = False
                for cand in cands:
                    _out = False
                    if _pside is not None and cand[0] == "arc" and \
                            len(cand) >= 5 and \
                            isinstance(cand[4], (list, tuple)) and \
                            len(cand[4]) == 2:
                        pa_c, pb_c, ctrl = cand[2], cand[3], cand[4]
                        cr = (pb_c[0] - pa_c[0]) * \
                             (ctrl[1] - (pa_c[1] + pb_c[1]) / 2.0) - \
                             (pb_c[1] - pa_c[1]) * \
                             (ctrl[0] - (pa_c[0] + pb_c[0]) / 2.0)
                        _out = (1 if cr > 0 else -1) == _pside
                        _d_ch = math.hypot(pb_c[0] - pa_c[0],
                                           pb_c[1] - pa_c[1])
                        _out = _out and _d_ch >= ARC_PREF_MIN_CHORD
                        _has_out_arc = _has_out_arc or _out
                    _outs.append(_out)
                _evald = []
                for cand, _out in zip(cands, _outs):
                    # Card B P1 exact branch-and-bound: every non-negative
                    # score term (press / crossings / clearance / pair
                    # separation / anchor angle) is dropped and only the
                    # three exactly-known terms (line-kind preference, rule
                    # penalty, 0.01 x polyline length) form a LOWER bound on
                    # the candidate's score; the arc_pref adjustment (a
                    # constant per kind class, fixed by the pre-pass) is
                    # added on both sides, so a skipped candidate can never
                    # attain an adjusted score below the incumbent at its
                    # own evaluation time and the delivered choice is
                    # bitwise unchanged (the 1e-6 absolute margin absorbs
                    # the association-order rounding of the bound).
                    _adj = 0.0
                    if _pside is not None and _has_out_arc:
                        _adj = (0 if _out else
                                (ARC_PREF_PENALTY / 2.0
                                 if cand[0] == "arc" else
                                 ARC_PREF_PENALTY))
                    if best is not None:
                        lb = self._cand_lb(cand, a, b)
                        if lb + _adj >= best[0] - EPS + 1e-6:
                            continue
                    sc, info = self._evaluate(cand, a, b, routed_segs, sib,
                                              honest=self.presets is not None)
                    if info is None:
                        continue
                    _evald.append((sc + _adj, cand, info, _out))
                    if best is None or sc + _adj < best[0] - EPS:
                        best = (sc + _adj, cand, info)
                for sc, cand, info, _o in _evald:
                    if best is None or sc < best[0] - EPS:
                        best = (sc, cand, info)
                if best is None:
                    cand = self._candidates(a, b, i)[0]
                    sc, info = self._evaluate(cand, a, b, routed_segs, sib)
                    best = (sc, cand,
                            info or {"kind": "line", "points": cand[1],
                                     "press": 0, "min_clear": None,
                                     "cross": 0, "cross_edges": 0,
                                     "ang_a": 0.0, "ang_b": 0.0})
                sc, cand, info = best
                routed[i] = info["points"]
                seg_cache.pop(i, None)   # this edge was re-routed: old cache invalidated
                out[i] = info
        return out
