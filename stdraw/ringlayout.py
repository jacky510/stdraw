# -*- coding: utf-8 -*-
"""Loop-dominated ring placement (2026-11-05 product decision, ref-scrubbed).

> "When a balancing loop forms, a ring helps people understand the cycle
> better, and the figure is more beautiful too."

Trigger detection (graph-theoretic metrics, not feelings; fully
deterministic):
  1. Small graph: 3 <= n <= 12 (n includes isolated nodes);
  2. Main ring: a simple loop covering >= n-2 nodes exists; or ring
     edges (non-bridge edges) make up >= 0.9 of undirected edges;
  3. Pure ring (single connected component, all degree 2): take that
     ring directly (reusing the WS2 cycle regular-polygon slot
     construction; the construction itself unchanged).

Main-ring selection: candidates = declared loops (DSL loops that form
a simple loop, keeping the declared order — R/B polarity badges stay
readable around the ring) ∪ graph-theoretically enumerated simple
loops (canonical-form dedup). Among candidates covering >= n-2,
selection is deterministic by "zero chord crossings first -> most
coverage -> canonical-form lexicographic order".

Placement (place_ring):
  - Main-ring nodes go into regular-polygon slots in ring order
    (same-source construction as placement._place_cycle: evenly
    divided angles i·2π/k − π/2, quantized to the 2px grid; radius
    adapts to adjacent card-width needs, upper bound constrained by
    the check8 1280x800 rendering-ratio tier);
  - Residual nodes (chord tails / external variables): toward the
    centroid direction of ring neighbors, a fixed fractional in-ring
    candidate order; on card-gap conflicts fall back to the near side
    outside the ring; isolated nodes park in the top parking strip;
  - Radius need above the upper bound -> InfeasibleRing (the caller
    falls back to the existing layered path, byte-for-byte
    unchanged).

Routing/certificate: delegated to the existing Router and
certificate_auto; the ring-mode metric criteria (equal-spacing CV on
the ring + regular-polygon template fitting error, replacing row
alignment / column snapping) switch inside metrics/check on
meta.placement == "ring-cycle".
"""
import math
from collections import defaultdict

from .routing import CLEARANCE as _CLEARANCE

MAX_RING_N = 12            # trigger upper bound: small graphs

# Ring form battery manual band (2026-11-16 recalibration, kanban task on
# the silent-fallback audit): the former 0.05 gates were uncalibrated and
# REJECTED the operator's own hand-drawn good ring themselves --
# benchmarks/manual/brand-flywheel-manual-layout.json measures chord
# spacing CV 0.0802 and regular-polygon deviation 0.1197, and the
# migration fixture random-n10-i05 (hand-drawn ring reading of a
# ring-detected graph) measures CV 0.4626 / deviation 0.6922.  Same
# discipline as the radial battery (radellayout manual-band constants):
# thresholds = the fixtures' measured upper band, rounded up -- the band
# reads the ground truth, not the old engine's quantization floor.
RING_SPACING_CV_MAX = 0.50
RING_TEMPLATE_FIT_MAX = 0.70
COVER_SLACK = 2            # main ring covers >= n - 2
CYCLE_EDGE_RATIO = 0.90    # ring-edge (non-bridge) ratio threshold (OR branch)
DFS_STEP_CAP = 2_000_000   # simple-loop enumeration step cap (deterministic: operation-count criterion)
RADIUS_MIN = 150
RADIUS_MAX = 320           # radius upper bound for check8 rendering ratio >= 0.85 (2r+card+edge geometry <= ~780px)
ADJ_GAP = 60               # center-distance margin between adjacent ring cards (>= 16 gate + routing channel)


class InfeasibleRing(Exception):
    """Ring slot infeasible (radius need above the upper bound) — the caller falls back to the existing layered path."""


def _adjacency(edges):
    adj = defaultdict(set)
    pairs = set()
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
        pairs.add((a, b) if a < b else (b, a))
    return adj, pairs


def _canonical(seq):
    """Canonical form of a ring sequence: lexicographically smallest over all rotations x both directions (for dedup/ordering)."""
    best = None
    for s in (list(seq), list(seq)[::-1]):
        for i in range(len(s)):
            rot = s[i:] + s[:i]
            if best is None or rot < best:
                best = rot
    return tuple(best)


def _seg_cross(p1, p2, p3, p4):
    """Whether two segments properly cross (endpoint touching / collinear overlap excluded; straight-line proxy convention)."""

    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(v) < 1e-9:
            return 0
        return 1 if v > 0 else -1

    o1, o2 = orient(p1, p2, p3), orient(p1, p2, p4)
    o3, o4 = orient(p3, p4, p1), orient(p3, p4, p2)
    return o1 * o2 < 0 and o3 * o4 < 0


def _crossing_count(segments):
    """Count of proper pairwise crossings (segments: (p1, p2, endpoint_ids); shared endpoints skipped)."""
    n = len(segments)
    c = 0
    for i in range(n):
        for j in range(i + 1, n):
            a1, b1, e1 = segments[i]
            a2, b2, e2 = segments[j]
            if e1[0] in e2 or e1[1] in e2:
                continue
            if _seg_cross(a1, b1, a2, b2):
                c += 1
    return c


class _CapExceeded(Exception):
    pass


def _enumerate_cycles(nodes, adj):
    """Enumerate all simple loops (canonical-form dedup; step-cap protection — stop at the cap and use what was found)."""
    steps = [0]
    found = {}

    def dfs(start, v, path, seen):
        steps[0] += 1
        if steps[0] > DFS_STEP_CAP:
            raise _CapExceeded
        for w in sorted(adj[v]):
            if w == start and len(path) >= 3:
                can = _canonical(path)
                if can not in found:
                    found[can] = can
            elif w not in seen:
                seen.add(w)
                dfs(start, w, path + [w], seen)
                seen.remove(w)

    try:
        for s in sorted(nodes):
            dfs(s, s, [s], {s})
    except _CapExceeded:
        pass
    return [list(c) for c in found.values()]


def _declared_loop_cycles(graph, adj):
    """Declared loops that form simple loops. Returns [(loop_id, kind, declared loop order)]."""
    out = []
    for lp in graph.loops:
        seq = list(lp.nodes)
        if len(seq) < 3 or len(set(seq)) != len(seq):
            continue
        if not all(seq[(i + 1) % len(seq)] in adj[seq[i]] for i in range(len(seq))):
            continue
        out.append((lp.id, getattr(lp, "kind", None), seq))
    return out


def _is_pure_cycle(nodes, adj):
    if len(nodes) < 3 or any(len(adj[v]) != 2 for v in nodes):
        return False
    seen, stack = {min(nodes)}, [min(nodes)]
    while stack:
        x = stack.pop()
        for w in adj[x]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    return len(seen) == len(nodes)


def _pure_cycle_order(nodes, adj):
    """Pure-ring order: smallest id as start, first step toward the smaller neighbor (deterministic)."""
    start = min(nodes)
    order = [start]
    prev, cur = None, start
    while True:
        nxts = sorted(w for w in adj[cur] if w != prev)
        if not nxts:
            return None
        step = nxts[0]
        if step == start:
            break
        order.append(step)
        prev, cur = cur, step
        if len(order) > len(nodes):
            return None
    return order if len(order) == len(nodes) else None


def _non_bridge_ratio(nodes, adj, pairs):
    """Ring-edge ratio = non-bridge edges / undirected edge count (a bridge = removing it increases the component count)."""
    def ncomp(adj2):
        seen, c = set(), 0
        for s in nodes:
            if s in seen:
                continue
            c += 1
            st = [s]
            seen.add(s)
            while st:
                x = st.pop()
                for y in adj2[x]:
                    if y not in seen:
                        seen.add(y)
                        st.append(y)
        return c

    base = ncomp(adj)
    nb = 0
    for e in sorted(pairs):
        adj2 = defaultdict(set)
        for v in nodes:
            for w in adj[v]:
                if ((v, w) if v < w else (w, v)) != e:
                    adj2[v].add(w)
                    adj2[w].add(v)
        if ncomp(adj2) == base:
            nb += 1
    return nb / len(pairs) if pairs else 0.0


def _chord_segments(ring, edges):
    """Unit-circle straight segments of in-ring chord edges (ring-ring non-ring edges) (crossing proxy)."""
    rset = set(ring)
    rpos = {v: (math.cos(2 * math.pi * i / len(ring) - math.pi / 2),
                math.sin(2 * math.pi * i / len(ring) - math.pi / 2))
            for i, v in enumerate(ring)}
    cyc_pairs = {(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))}
    cyc_pairs |= {(b, a) for a, b in cyc_pairs}
    segs, seen = [], set()
    for a, b in edges:
        if a not in rset or b not in rset:
            continue
        p = (a, b) if a < b else (b, a)
        if p in cyc_pairs or p in seen:
            continue
        seen.add(p)
        segs.append((rpos[a], rpos[b], (a, b)))
    return segs


def detect_ring(graph, why=None):
    """Trigger detection + main-ring selection. Returns a ring plan dict or
    None (no trigger).

    plan = {"ring": [ring order], "k": int, "declared_loop": id|None,
            "polarity": "R"|"B"|None, "trigger": "pure-cycle"|"cover"|"ratio",
            "residuals": [non-ring non-isolated nodes], "deg0": [isolated nodes],
            "chord_crossings": int}

    why: optional dict — receives a deterministic one-line reason for the
    outcome (mode decision trace, certificate mode_decision_trace field).
    """
    nodes = list(graph.node_ids())
    n = len(nodes)
    if n < 3 or n > MAX_RING_N:
        if why is not None:
            why["reason"] = (f"n={n} (need 3..{MAX_RING_N})")
        return None
    edges = [(e.a, e.b) for e in graph.edges]
    adj, pairs = _adjacency(edges)
    # _adjacency keys derive from edges only: isolated nodes (degree 0, in no
    # edge) would KeyError below. Detection runs on every auto-layout graph
    # (probe precedes the hit test), so adj must cover ALL nodes.
    for v in nodes:
        adj.setdefault(v, set())
    core = [v for v in nodes if adj[v]]
    deg0 = [v for v in nodes if not adj[v]]

    if _is_pure_cycle(core, adj):
        seq = _pure_cycle_order(core, adj)
        if seq:
            if why is not None:
                why["reason"] = f"pure cycle, all degree-2, k=n={n}"
            return {"ring": seq, "k": len(seq), "declared_loop": None,
                    "polarity": None, "trigger": "pure-cycle",
                    "residuals": [], "deg0": deg0,
                    "chord_crossings": 0}

    cands = []                                        # [(ring order, loop_id, kind)]
    for lid, kind, seq in _declared_loop_cycles(graph, adj):
        cands.append((seq, lid, kind))
    for seq in _enumerate_cycles(core, adj):
        cands.append((seq, None, None))
    if not cands:
        if why is not None:
            why["reason"] = ("no simple loop (declared or enumerated) — "
                             "not loop-dominated")
        return None

    ratio = _non_bridge_ratio(nodes, adj, pairs)
    cover_ok = any(len(s) >= n - COVER_SLACK for s, _, _ in cands)
    if not (cover_ok or ratio >= CYCLE_EDGE_RATIO):
        if why is not None:
            why["reason"] = (f"not loop-dominated: main-ring coverage < "
                             f"n-{COVER_SLACK} and non-bridge edge ratio "
                             f"{ratio:.2f} < {CYCLE_EDGE_RATIO}")
        return None

    eligible = [(s, lid, pol) for s, lid, pol in cands
                if len(s) >= n - COVER_SLACK] or cands
    if not cover_ok:
        # v0.7.7 ratio-branch guard (K_{m,2} misfire): a high non-bridge
        # ratio whose best ring is only k=4 is the bilateral-comb signature
        # (two hubs + two sources forming a 4-cycle, everything else hanging
        # off it) — that family belongs to comb-bilateral placement, not
        # ring. Non-comb graphs keep the historical ratio behavior (e.g.
        # classic-cld: ratio trigger with k=4 is legitimate). Probe with the
        # comb detector to draw the line structurally, not by k alone.
        kmax = max(len(s) for s, _, _ in eligible)
        if kmax <= 4:
            from .comblayout import detect_comb
            if detect_comb(graph) is not None:
                if why is not None:
                    why["reason"] = ("ratio branch with best ring k<=4 and "
                                     "the bilateral-comb signature — that "
                                     "family belongs to comb-bilateral")
                return None
    best = None
    cand_rows = []                    # D3 observability probe (S2-1)
    # T14 @main: the declared main loop forces the main-ring selection when
    # its cycle is among the eligible candidates (intent overrides the
    # coverage ranking; the caller's trial gate still re-checks the hard
    # gates and falls back honestly). Gated on hint presence — hints-free
    # graphs keep the historical ranking byte-for-byte.
    _hint = getattr(graph, "hints", None)
    _hint_pick = None                 # (seq, hid, pol)
    if _hint is not None and getattr(_hint, "main", None):
        _id2loop = {lp.id: lp for lp in graph.loops}
        for _hid in _hint.main:
            _lp = _id2loop.get(_hid)
            if not _lp:
                continue
            _want = set(_lp.nodes)
            for seq, _lid2, _pol2 in eligible:
                if set(seq) == _want:
                    _hint_pick = (seq, _hid, _pol2)
                    break
            if _hint_pick:
                break
    for seq, lid, pol in eligible:
        cross = _crossing_count(_chord_segments(seq, edges))
        # Main ring = max-coverage ring (the truly dominant loop); same coverage: zero chord crossings first -> lexicographic
        key = (-len(seq), cross, _canonical(seq))
        cand_rows.append({"k": len(seq), "chord_crossings": cross,
                          "declared_loop": lid, "ring": list(seq)})
        if _hint_pick is not None:
            continue                  # selection is hint-forced below
        if best is None or key < best[0]:
            best = (key, seq, lid, pol, cross)
    if _hint_pick is not None:
        _seq, _hid, _pol = _hint_pick
        ring, lid, pol = list(_seq), _hid, _pol
        cross = _crossing_count(_chord_segments(ring, edges))
    else:
        _, ring, lid, pol, cross = best
    # T14 @pair: rotate the ring so the hinted variable pair occupies
    # adjacent (consecutive) ring slots (deterministic rotation; only when
    # the pair is on the ring and not already adjacent)
    if _hint is not None and getattr(_hint, "pairs", None) and len(ring) >= 3:
        for (_pa, _pb) in _hint.pairs:
            if _pa in ring and _pb in ring:
                _i, _j, _k = ring.index(_pa), ring.index(_pb), len(ring)
                if (_j + 1) % _k != _i and (_i + 1) % _k != _j:
                    _r = (_j - _i - 1) % _k
                    ring = ring[_r:] + ring[:_r]
                break
    residuals = [v for v in core if v not in set(ring)]
    if why is not None:
        for row in cand_rows:
            row["selected"] = (row["ring"] == list(ring))
        why["candidates"] = cand_rows
        why["reason"] = ((f"@main {_hid} forced the main ring; "
                          if _hint_pick is not None else "")
                         + f"loop-dominated (trigger="
                         f"{'cover' if cover_ok else 'ratio'}), main ring "
                         f"k={len(ring)}, chord crossings={cross}")
    plan = {"ring": list(ring), "k": len(ring), "declared_loop": lid,
            "polarity": pol, "trigger": "cover" if cover_ok else "ratio",
            "residuals": residuals, "deg0": deg0, "chord_crossings": cross}
    if _hint_pick is not None:
        plan["hint_main"] = _hid
    return plan


def _ring_radius(k, ring_widths, n_residuals=0):
    """Regular k-gon radius: adjacent card center distance >= (w_u+w_v)/2 +
    ADJ_GAP; above the upper bound is infeasible.

    With n_residuals > 0 the radius is raised to make room inside the
    ring (+40px per residual node, within the upper bound).
    """
    need = 0.0
    for i in range(k):
        wu = ring_widths.get(i, 96)
        wv = ring_widths.get((i + 1) % k, 96)
        need = max(need, (wu + wv) / 2 + ADJ_GAP)
    r = need / (2 * math.sin(math.pi / k))
    r = max(r, RADIUS_MIN + 40 * n_residuals)
    if r > RADIUS_MAX:
        raise InfeasibleRing(f"radius requirement {r:.0f}px exceeds the upper bound {RADIUS_MAX}")
    return max(RADIUS_MIN, int(math.ceil(r / 2) * 2))


# Deterministic residual candidate family: in-ring fractions x angle offsets (fixed order: near-center first, zero offset first)
_INNER_FS = (0.42, 0.34, 0.50, 0.26, 0.58, 0.18, 0.66)
_ANGLE_DS = (0.0, 20.0, -20.0, 40.0, -40.0, 60.0, -60.0, 90.0, -90.0, 120.0, -120.0)
# cap on the per-residual feasible candidate list handed to the
# delivery-aware residual refine (layout_auto._residual_refine); bounds the
# re-pick combinatorics deterministically
RESIDUAL_TRIAL_CAP = 5

# Joint residual balance caps (placement-balance fix): per-residual feasible
# candidates entering the joint combo family, and the total combo budget --
# deterministic bounds, the family is enumerated in fixed product order.
_BALANCE_PER_RESIDUAL_CAP = 8
_BALANCE_COMBO_CAP = 64

# Fixed-order product (import kept module-level-light: itertools.product bound
# once at import time)
from itertools import product as _it_product

# Content-keyed memo of the adopted balance picks: the combo is a pure
# function of (ring, residuals, widths, card_h, rot) -- the delivery-level
# feedback ladder re-runs the trial with the same key once per candidate,
# so without the memo the 64-combo family is enumerated repeatedly for an
# identical answer.  Content key => batch-order independent (same
# discipline as the exact-layer memoization); stores picks only, never
# positions.
_BALANCE_MEMO = {}


def place_ring(plan, widths, card_h, cfg, adj, edges, rot_deg=0.0,
               residual_candidates_out=None, forced_residual_picks=None,
               balance_cv_trigger=None, plain_key=False):
    """Ring placement -> ({v: x}, {v: y}, meta). All-integer 2px grid,
    deterministic.

    rot_deg: global rotation offset of the polygon slot angles (trial
    dimension of the single-node zero-crossing reposition post-processing;
    0.0 = historical behavior, byte-for-byte identical). The regularity
    calibers (equal-spacing CV / template fit) are rotation invariant, so
    trial rotations only reshape the routing geometry, never the ring gates.

    plain_key: n<=10 stdraw20 alignment (2026-12-10).  When True, generic
    topology-detected rings rank residual candidates by stdraw20's plain
    key (cross, |d|, |f-0.42|) and adopt a crossing-free inner candidate
    directly -- no corridor-block / isolation-CV placement proxies.
    Used ONLY as the trial-gate rescue attempt (layout_auto._ring_trial)
    after the default pick failed: the default pick stays byte-identical
    on every figure whose ring trial already passes (measured: the
    ADR-0022 penalties are load-bearing on some generic rings too --
    without this gate two n10 figures regress best -> uncertified).
    Declared-loop figures ignore this flag (their ADR-0022 path is
    measured and frozen).

    residual_candidates_out: optional dict; when given it receives, per
    residual id, the feasible candidate list (proxy-key sorted, capped at
    RESIDUAL_TRIAL_CAP) -- the enumeration the delivery-aware residual
    refine pass re-picks from (layout_auto._residual_refine). The default
    pick is unchanged: index 0 of the same ordering.

    forced_residual_picks: optional list of ints, one per residual in
    sorted(plan['residuals']) order; residual i takes candidate
    forced[i] of its feasible list instead of index 0. Deterministic.

    balance_cv_trigger: optional float. When given AND the plan is a
    declared-loop figure AND the greedy residual delivery lands above the
    trigger on the global NN CV, the joint residual combos (capped family)
    are enumerated and the strictly better (crossings, CV) one adopted --
    see the balance block below. Default None = historical behavior,
    byte-for-byte.

    Residual assignment: candidates = in-ring fraction x angle offset
    (ring-neighbor centroid at 0°); each residual (id order) takes the
    collision-free candidate with "fewest new straight-proxy crossings
    -> smallest angle offset -> fraction closest to 0.42"; if all
    in-ring candidates collide, try the near side outside the ring;
    still none -> InfeasibleRing. edges: used for straight-proxy
    crossing scoring (ring edges + chords + spokes of already-placed
    residuals).
    """
    ring, k = plan["ring"], plan["k"]
    ring_widths = {i: widths.get(v, 96) for i, v in enumerate(ring)}
    r = _ring_radius(k, ring_widths, len(plan["residuals"]))
    rot = math.radians(rot_deg)
    cx = int(r // 2) * 2
    cy = int((r + card_h // 2 + 40) // 2) * 2
    pos, y, angles = {}, {}, {}
    for i, v in enumerate(ring):
        ang = 2 * math.pi * i / k - math.pi / 2 + rot
        angles[v] = ang
        pos[v] = int(round((cx + r * math.cos(ang)) / 2) * 2)
        y[v] = int(round((cy + r * math.sin(ang)) / 2) * 2)

    def _rect(v, px, py):
        w = widths.get(v, 96)
        return (px - w / 2, py - card_h / 2, px + w / 2, py + card_h / 2)

    placed = {v: _rect(v, pos[v], y[v]) for v in ring}

    def _free(v, px, py, gap=18):
        rx0, ry0, rx1, ry1 = _rect(v, px, py)
        for ux0, uy0, ux1, uy1 in placed.values():
            if rx0 < ux1 + gap and ux0 < rx1 + gap and ry0 < uy1 + gap and uy0 < ry1 + gap:
                return False
        return True

    # Straight-proxy segments (for crossing scoring): ring edges + in-ring chords
    segs = []
    rpos = {v: (pos[v], y[v]) for v in ring}
    for i in range(k):
        a, b = ring[i], ring[(i + 1) % k]
        segs.append((rpos[a], rpos[b], frozenset((a, b))))
    cyc_pairs = {(ring[i], ring[(i + 1) % k]) for i in range(k)}
    cyc_pairs |= {(b, a) for a, b in cyc_pairs}
    rset = set(ring)
    seen_e = set()
    for a, b in edges:
        if a in rset and b in rset:
            p = (a, b) if a < b else (b, a)
            if p not in cyc_pairs and p not in seen_e:
                seen_e.add(p)
                segs.append((rpos[a], rpos[b], frozenset((a, b))))

    def _seg_rect_dist(seg, rect):
        """Minimum distance between a segment and an axis-aligned rect
        (0 when they intersect).  Used by the residual scan's corridor
        penalty: a placed chord passing within CLEARANCE of a candidate
        rect means that chord would have to detour around the card."""
        (q1, q2) = seg
        rx0, ry0, rx1, ry1 = rect

        def _pt_seg(p, a, b):
            ax, ay = a; bx, by = b; px, py = p
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy
            t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
            return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

        def _seg_seg(a1, b1, a2, b2):
            d1 = (b1[0] - a1[0], b1[1] - a1[1])
            d2 = (b2[0] - a2[0], b2[1] - a2[1])
            denom = d1[0] * d2[1] - d1[1] * d2[0]
            if denom != 0:
                s = ((a2[0] - a1[0]) * d2[1] - (a2[1] - a1[1]) * d2[0]) / denom
                t = ((a2[0] - a1[0]) * d1[1] - (a2[1] - a1[1]) * d1[0]) / denom
                if 0 <= s <= 1 and 0 <= t <= 1:
                    return 0.0
            return min(_pt_seg(a1, a2, b2), _pt_seg(b1, a2, b2),
                       _pt_seg(a2, a1, b1), _pt_seg(b2, a1, b1))

        if (rx0 <= q1[0] <= rx1 and ry0 <= q1[1] <= ry1) or \
           (rx0 <= q2[0] <= rx1 and ry0 <= q2[1] <= ry1):
            return 0.0
        corners = ((rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1))
        return min(_seg_seg(q1, q2, corners[i], corners[(i + 1) % 4])
                   for i in range(4))

    def _add_blocked(px, py, v):
        """Corridor penalty (placement-side detour feedback): how many
        already-placed chords pass within CLEARANCE of the candidate
        rect -- each one is an edge the router would have to bend around
        this card (detour = placement failure compensation).  Chords
        incident to v are excluded (they terminate at v anyway)."""
        rect = _rect(v, px, py)
        c = 0
        for q1, q2, eids in segs:
            if v in eids:
                continue
            if _seg_rect_dist((q1, q2), rect) < _CLEARANCE:
                c += 1
        return c

    def _add_cross(px, py, v):
        """New straight-proxy crossings added by placing v at candidate (px,py) (against placed neighbors)."""
        c = 0
        for u in sorted(adj[v]):
            if u not in pos:
                continue
            seg = ((px, py), (pos[u], y[u]), frozenset((v, u)))
            for q1, q2, eids in segs:
                if v in eids or u in eids:
                    continue
                if _seg_cross(seg[0], seg[1], q1, q2):
                    c += 1
        return c

    def _iso_penalty(px, py):
        """Isolation penalty of a candidate: global nearest-neighbour CV
        over every placed node plus the candidate position.

        Owner ruling 2026-12-05 (gate blind spot A3): under the ring /
        circular placement family the on-ring equal-spacing CV no longer
        sees an in-ring residual stranded far from every other node
        (measured: on-ring CV 0.0023 while the global NN CV is 0.382 with
        one node 291px from its nearest neighbour). The global CV
        therefore ranks the placement candidates here -- a stranded
        morphology loses to a compact one instead of merely being
        reported. Deterministic: pure arithmetic on delivered slots.
        """
        pts = [(pos[u], y[u]) for u in pos] + [(px, py)]
        n = len(pts)
        if n < 2:
            return 0.0
        nns = []
        for i in range(n):
            best = None
            for j in range(n):
                if i == j:
                    continue
                d = math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
                if best is None or d < best:
                    best = d
            nns.append(best)
        mean = sum(nns) / n
        if mean <= 1e-9:
            return 0.0
        var = sum((d - mean) ** 2 for d in nns) / n
        return math.sqrt(var) / mean

    residual_pos = {}
    feasible_by_v = {}
    _forced = list(forced_residual_picks) if forced_residual_picks else None
    for _depth, v in enumerate(sorted(plan["residuals"])):
        nbrs = [angles[u] for u in sorted(adj[v]) if u in angles]
        ang0 = (math.atan2(sum(math.sin(a) for a in nbrs),
                           sum(math.cos(a) for a in nbrs))
                if nbrs else 0.0)
        feasible = []
        for zone in ("inner", "outer"):
            for f in (_INNER_FS if zone == "inner"
                      else (1.0 + (card_h / 2 + 40 + 40 * i) / r for i in range(3))):
                for d in _ANGLE_DS:
                    ang = ang0 + math.radians(d)
                    px = int(round((cx + f * r * math.cos(ang)) / 2) * 2)
                    py = int(round((cy + f * r * math.sin(ang)) / 2) * 2)
                    if not _free(v, px, py):
                        continue
                    cross = _add_cross(px, py, v)
                    if plain_key:
                        # n<=10 stdraw20 alignment (2026-12-10): stdraw20's
                        # plain candidate key -- the reconciled placement
                        # proxies below cannot see delivered routing
                        # clearance and steered a random-n10 figure onto a
                        # chord-hugging residual (edge-box clearance 5.5 <
                        # 16 -> ring trial fail -> layered fallback
                        # cascade).  Reached only as the trial-gate rescue
                        # attempt; see the plain_key docstring.
                        key = (cross, abs(d),
                               abs(f - 0.42) if zone == "inner" else 1.0 + abs(f - 1.3),
                               px, py)
                    else:
                        # reconciled placement penalty (ADR-0022 + gate blind
                        # spot A3): corridor-block count first (each blocked
                        # chord is a forced detour), then the global-CV
                        # isolation penalty, then the historical geometric
                        # preferences
                        blocked = _add_blocked(px, py, v)
                        iso = _iso_penalty(px, py)
                        key = (cross, blocked, round(iso, 6), abs(d),
                               abs(f - 0.42) if zone == "inner" else 1.0 + abs(f - 1.3),
                               px, py)
                    # 6th element = signed angle offset: the rot-invariant
                    # candidate identity (zone, d, f) used by the balance
                    # memo replay (+d/-d are distinct candidates, abs(d) in
                    # the sort key is not an identity)
                    feasible.append((key, px, py, zone, f, d))
        if not feasible:
            raise InfeasibleRing(f"residual node {v} has no collision-free candidate")
        feasible.sort(key=lambda t: t[0])
        if residual_candidates_out is not None:
            residual_candidates_out[v] = feasible[:RESIDUAL_TRIAL_CAP]
        feasible_by_v[v] = feasible
        # default pick = ADR-0022's scan semantics: the inner-zone best is
        # taken as-is only when it is crossing-free AND corridor-clean
        # (the historical early exit); otherwise the globally best-key
        # candidate over both zones wins. Identical result to the
        # best-tracking scan, no scan break needed.
        inner = [t for t in feasible if t[3] == "inner"]
        if _forced is not None and _depth < len(_forced):
            _idx = max(0, min(int(_forced[_depth]), len(feasible) - 1))
            best = feasible[_idx]
        elif inner and inner[0][0][0] == 0 and (plain_key
                                                 or inner[0][0][1] == 0):
            best = inner[0]
        else:
            best = feasible[0]
        _, px, py, zone, f, _dsign = best
        pos[v], y[v] = px, py
        placed[v] = _rect(v, px, py)
        residual_pos[v] = [zone, round(f, 3)]
        for u in sorted(adj[v]):
            if u in pos:
                segs.append(((px, py), (pos[u], y[u]), frozenset((v, u))))
    # ---- joint residual spacing balance (placement-balance engine fix) ----
    # The greedy per-residual pick minimises each residual's OWN key in id
    # order; the joint family can reach a globally uniform spacing the greedy
    # order cannot express (measured on the shifting-the-burden figure:
    # greedy CV 0.252 at every greedy pick, joint combos CV 0.000-0.002 --
    # the manual house baseline sits at CV 0.070, and 0.15 is unreachable
    # under the greedy pick at ANY ring radius, rotations included).  When
    # the greedy delivery lands above the trigger, the joint combos over the
    # capped per-residual feasible lists are enumerated (deterministic
    # product order) and adopted ONLY on a strictly better
    # (straight-proxy crossings, global NN CV) key -- an already balanced
    # placement is a byte-for-byte no-op.  Scoped to declared-loop figures
    # (the ring family's product surface, same scope as the detour
    # feedback); generic topology-detected rings keep the historical bytes.
    balance_rec = None
    if (balance_cv_trigger is not None and _forced is None
            and plan.get("declared_loop") and residual_pos
            and not plan.get("deg0")):

        def _cv_of(pts):
            n = len(pts)
            if n < 2:
                return 0.0
            nns = [min(math.hypot(pts[i][0] - pts[j][0],
                                  pts[i][1] - pts[j][1])
                       for j in range(n) if j != i) for i in range(n)]
            mean = sum(nns) / n
            if mean <= 1e-9:
                return 0.0
            var = sum((d - mean) ** 2 for d in nns) / n
            return math.sqrt(var) / mean

        def _joint_cross(pdict, ydict):
            """Straight-proxy crossings of a full placement: centre segments
            over edge pairs with disjoint endpoint sets (module _seg_cross)."""
            seen = set()
            segs2 = []
            for a, b in edges:
                key = (a, b) if a < b else (b, a)
                if key in seen or a not in pdict:
                    continue
                seen.add(key)
                segs2.append(((pdict[a], ydict[a]), (pdict[b], ydict[b]),
                              frozenset((a, b))))
            c = 0
            for i in range(len(segs2)):
                for j in range(i + 1, len(segs2)):
                    if segs2[i][2] & segs2[j][2]:
                        continue
                    if _seg_cross(segs2[i][0], segs2[i][1],
                                  segs2[j][0], segs2[j][1]):
                        c += 1
            return c

        _cv0 = _cv_of([(pos[u], y[u]) for u in pos])
        _memo_key = (tuple(ring), tuple(sorted(plan["residuals"])),
                     tuple(sorted((v, widths.get(v, 96)) for v in widths)),
                     card_h, bool(_forced))
        # NB: rot_deg is deliberately NOT in the key -- the candidate FEATURES
        # (zone, fraction, angle offset) are rot invariants (the whole
        # candidate family rotates with the ring).  Feasible-LIST INDICES are
        # NOT: collision geometry differs per rot, so the memo stores the
        # adopted feature tuples and the replay re-resolves them against the
        # current rot's feasible lists (measured: index replay across rots
        # silently re-picked the wrong candidates, CV 0.115 -> 0.259).
        if _cv0 > balance_cv_trigger and _memo_key in _BALANCE_MEMO:
            # direct reconstruction: rebuild each adopted residual position
            # from its rot-invariant feature (zone -> fraction, signed angle
            # offset) with the SAME arithmetic the candidate enumeration
            # uses, then re-verify collision-freedom at THIS rot's
            # grid-rounded coordinates.  (Feasible-list membership is only
            # approximately rot invariant -- 2px rounding makes a candidate
            # collision-free at rot 0 overlap a ring card at rot 115,
            # measured -- so list-index replay silently breaks; direct
            # reconstruction + an explicit _free-equivalent check degrades
            # to the enumeration below only on a real collision.)
            _feats = _BALANCE_MEMO[_memo_key]
            _rp, _ry = {}, {}
            _rrects = [_rect(u, pos[u], y[u]) for u in ring]
            _okall = True
            for v, (bzone, bdsign, bfrac) in zip(sorted(plan["residuals"]),
                                                 _feats):
                nbrs = [angles[u] for u in sorted(adj[v]) if u in angles]
                _ang0 = (math.atan2(sum(math.sin(a) for a in nbrs),
                                    sum(math.cos(a) for a in nbrs))
                         if nbrs else 0.0)
                _ang = _ang0 + math.radians(bdsign)
                px = int(round((cx + bfrac * r * math.cos(_ang)) / 2) * 2)
                py = int(round((cy + bfrac * r * math.sin(_ang)) / 2) * 2)
                rx0, ry0, rx1, ry1 = _rect(v, px, py)
                for ux0, uy0, ux1, uy1 in _rrects:
                    if (rx0 < ux1 + 18 and ux0 < rx1 + 18
                            and ry0 < uy1 + 18 and uy0 < ry1 + 18):
                        _okall = False
                        break
                if not _okall:
                    break
                _rp[v], _ry[v] = px, py
                _rrects.append((rx0, ry0, rx1, ry1))
            if _okall:
                _gpos, _gy = dict(pos), dict(y)
                _gcross = _joint_cross(_gpos, _gy)
                _jpos = dict(pos); _jpos.update(_rp)
                _jy = dict(y); _jy.update(_ry)
                _bcv = _cv_of([(_jpos[u], _jy[u]) for u in _jpos])
                _bcross = _joint_cross(_jpos, _jy)
                # the replayed combo must still beat THIS rot's greedy on the
                # adoption key (the other-rot memo is a hint, not a verdict);
                # anything worse falls through to the enumeration below
                if ((_bcross, round(_bcv, 6))
                        < (_gcross, round(_cv0, 6))):
                    pos.update(_rp)
                    y.update(_ry)
                    for _i, v in enumerate(sorted(plan["residuals"])):
                        residual_pos[v] = [_feats[_i][0], _feats[_i][2]]
                    balance_rec = {
                        "features": [list(f) for f in _feats],
                        "cv_before": round(_cv0, 4),
                        "cv_after": round(_bcv, 4),
                        "cross_before": int(_gcross),
                        "cross_after": int(_bcross),
                    }
        if (_cv0 > balance_cv_trigger and balance_rec is None):
            # first enumeration for this key, OR the memo replay failed to
            # resolve: the 2px grid rounding makes the feasible candidate set
            # only APPROXIMATELY rot invariant -- a candidate collision-free
            # at rot 0 can overlap a ring card at rot 115 (measured:
            # ('inner', 90.0, 0.18) free at rot 0, colliding at rot 115), so
            # a failed replay falls back to the full enumeration for THIS rot
            _vlist = sorted(feasible_by_v)
            _per = [range(min(len(feasible_by_v[v]),
                              _BALANCE_PER_RESIDUAL_CAP)) for v in _vlist]
            _n_combos = 1
            for _r in _per:
                _n_combos *= len(_r)
            if _n_combos <= _BALANCE_COMBO_CAP:
                _cross0 = _joint_cross(pos, y)
                best = None
                for combo in _it_product(*_per):
                    if all(k == 0 for k in combo):
                        continue    # the greedy delivery, already measured
                    try:
                        bpos, by, _bmeta = place_ring(
                            plan, widths, card_h, cfg, adj, edges,
                            rot_deg=rot_deg,
                            forced_residual_picks=list(combo))
                    except InfeasibleRing:
                        continue
                    bcv = _cv_of([(bpos[u], by[u]) for u in bpos])
                    bcross = _joint_cross(bpos, by)
                    key = (bcross, round(bcv, 6), combo)
                    if best is None or key < best[0]:
                        best = (key, bpos, by, bcv, bcross)
                if (best is not None
                        and (best[0][0], best[0][1])
                        < (_cross0, round(_cv0, 6))):
                    _key, bpos, by, bcv, bcross = best
                    pos, y = dict(bpos), dict(by)
                    _picks = list(best[0][2])
                    for _depth, v in enumerate(_vlist):
                        _f = feasible_by_v[v][_picks[_depth]]
                        residual_pos[v] = [_f[3], round(_f[4], 3)]
                    balance_rec = {
                        "picks": [int(k) for k in _picks],
                        "cv_before": round(_cv0, 4),
                        "cv_after": round(bcv, 4),
                        "cross_before": int(_cross0),
                        "cross_after": int(bcross),
                    }
                    _BALANCE_MEMO[_memo_key] = [
                        (feasible_by_v[v][_picks[_i]][3],
                         feasible_by_v[v][_picks[_i]][5],
                         round(feasible_by_v[v][_picks[_i]][4], 3))
                        for _i, v in enumerate(_vlist)]

    if plan["deg0"]:
        total = sum(widths[v] for v in plan["deg0"]) + 18 * (len(plan["deg0"]) + 1)
        cur = max(cfg.margin, cx - total / 2)
        for v in plan["deg0"]:
            pos[v] = int(round((cur + widths[v] / 2) / 2) * 2)
            y[v] = cfg.park_y
            cur += widths[v] + 18

    meta = {
        "placement": "ring-cycle",
        "ring": {
            "nodes": list(ring),
            "radius": r,
            "center": [cx, cy],
            "declared_loop": plan.get("declared_loop"),
            "polarity": plan.get("polarity"),
            "trigger": plan.get("trigger"),
            "chord_crossings": plan.get("chord_crossings", 0),
            "residuals": {v: info for v, info in residual_pos.items()},
            # placement balance provenance (absent when the greedy pick was
            # already balanced -- bytes unchanged for unaffected figures)
            **({"balance": balance_rec} if balance_rec else {}),
            # T14: the @main-forced ring selection record (absent when the
            # ranking picked the ring on its own — hints-free bytes unchanged)
            **({"hint_main": plan["hint_main"]}
               if plan.get("hint_main") else {}),
        },
    }
    return pos, y, meta
