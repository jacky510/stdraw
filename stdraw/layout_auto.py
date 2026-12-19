# -*- coding: utf-8 -*-
"""auto layout layer (② objective-function rework): layering + order/position optimization + crossing count in the objective + regularity terms.

Differences from the retired ortho-v1 (plane-embedding visibility
representation — all-vertical wires, retired 2026-11):
  - No planarity requirement: any CLD can be laid out, and the crossing count
    is explicitly minimized as a **first-class term of the objective function**;
  - Objective = crossing count (weight 60) + sum(|dx|) edge-length term
    (regularity/compactness) + grid snapping (regularity);
  - Placement can be refined with OR-Tools CP-SAT (`pip install stdraw[solver]`);
    when not installed it degrades gracefully
    to the deterministic constructive method (barycenter order + even
    placement) - full functionality, quality falls back to the constructive tier;
  - Routing is delegated to routing.Router (straight/arc first-class, boxes do
    not press lines, 16px clearance hard gate).

Determinism: CP-SAT fixed at num_workers=1 + random_seed; the constructive
method has no RNG. Same input, same output.
"""
import math
import os
import sys
from collections import defaultdict

from . import textmetrics
from . import timing as _timing
from .visibility import reset_caches as _reset_route_caches
from .anchors import ANCHOR_IDS, standard_anchors as _standard_anchors
from .routing import (Router, CLEARANCE, SIDE_MARGIN, PAIR_SEP_W,
                      ANCHOR_MIN_DEG, border_point, ARC_PREF_MIN_CHORD,
                      sample_polyline as _sample_polyline,
                      dist_point_rect as _dist_point_rect,
                      PRESS_MARGIN as _PRESS_MARGIN)
from .anchors import nearest_anchor as _nearest_anchor
from .delivered import (count_crossing_pairs as _delivered_crossing_pairs,
                        q as _dq)

# ref-scrubbed finalize (approved 2026-11-09): edge/node density at or
# above which anchor_snap's revert probe also counts unplaceable endpoints
# as a regression (whole-snap deferral, recorded on the certificate).  Below
# the threshold the probe still reverts on a measured crossings/coincidence
# worsening (T5, all densities), but endpoint failures neither revert nor
# defer -- see the snap block in layout().
# Measured basis: random n10 corpus E/N = 1.60 (dense; n10-i05
# regresses: crossings 0->2 / coincidence / 1 endpoint unanchored), classic
# corpus <= 1.62 (classic-cld snaps clean) -- the probe keeps snapping any
# dense graph that passes the hard gates with zero regressions.
ANCHOR_SNAP_DENSE_E_OVER_N = 1.6
ANCHOR_SNAP_COINCIDE_BUDGET = 0    # W9 trade RETIRED (jacky 2026-11-24 grade
                                   # ladder: line coincidence sits in the
                                   # J0/J1 floor -- trading it for anchor
                                   # membership buys an uncertified grade;
                                   # J1 is never compensated by J4)
ANCHOR_SNAP_CROSS_BUDGET = 2       # W9 anchor-for-crossing trade: the snap
                                    # may add up to this many router-pair
                                    # crossings without the outer probe
                                    # reverting (anchors_standard is a hard
                                    # gate; a few crossings is the honest
                                    # cost of anchor membership)


def _clone_route(rt):
    """Deep copy of one route dict (points/ctrl/vg_corners/vg_fillets only --
    the fields anchor_snap mutates; used by the probe revert path)."""
    c = dict(rt)
    c["points"] = [list(p) for p in rt["points"]]
    if rt.get("ua_ends") is not None:
        c["ua_ends"] = dict(rt["ua_ends"])
    if rt.get("ctrl") is not None:
        c["ctrl"] = list(rt["ctrl"])
    if rt.get("vg_corners") is not None:
        c["vg_corners"] = [list(q) for q in rt["vg_corners"]]
    if rt.get("vg_fillets") is not None:
        c["vg_fillets"] = [dict(f) for f in rt["vg_fillets"]]
    return c


# stdraw20 spread parameters (jacky 2026-11-15 calibration): applied ONLY to
# n > 10 layouts.  n <= 10 (the classic domain, already at the 100% human
# level with all-best grades) keeps the historical parameters byte-for-byte —
# applying the spread there regressed the classic corpus to 15/20 best.
SPREAD_MIN_GAP = 48            # jacky: spread nodes for straight/diagonal lines
SPREAD_PITCH = 120             # jacky: 114-218px nearest-neighbor spacing
SPREAD_CROSS_WEIGHT = 6000     # CP-SAT crossing objective weight (n>10 only;
                               # historical 60 stays for n<=10)
HISTORICAL_CROSS_WEIGHT = 60


class AutoConfig:
    fs_title: float = 12.5
    fs_value: float = 14.0
    card_min_w: int = 96
    card_h: int = 44
    pitch: int = 80            # row pitch: historical value.  n>10 layouts
                                # override to 120 (jacky calibration) inside
                                # layout(); see SPREAD_PARAMS.
    top: int = 92              # first-row center y (clearance from the parking strip >=18px: 28+22=50 -> 92-22=70)
    park_y: int = 28           # parking-strip center y for isolated nodes
    margin: int = 44
    min_gap: int = 18          # card gap: historical value.  n>10 layouts
                                # override to 48 (jacky calibration); see
                                # SPREAD_PARAMS.
    clearance: int = 16        # edge-box clearance hard gate (fed into router scoring)
    grid: int = 8
    snap_regular: int = 24     # regular snap for simple graphs (<=10 nodes)
    # v0.7.7: extra per-side padding for the value (second) text line.
    # Default None = historical behavior (pad-4 baseline) byte-for-byte;
    # opt in for long ticker/price value strings via CLI --value-pad.
    value_pad_extra: float = None
    # v0.7.11 deterministic layout constraints (comb-bilateral; both default
    # None = engine-decided order/side byte-for-byte, the deterministic
    # initial-render contract is untouched):
    # - column_order: explicit node-id list fixing the source-column internal
    #   order (top -> bottom). Hard constraint applied at component level:
    #   components are ordered by the best (smallest) rank of their members,
    #   intra-component DFS order is preserved (pendant trees stay contiguous),
    #   unlisted column nodes keep engine order after the listed ones.
    # - hub_side: {node_id: "left"|"right"} for the comb's bilateral hubs;
    #   a single explicit side is enough to fix the assignment, contradicting
    #   specs degrade deterministically (first left wins, then first right).
    column_order: list = None
    hub_side: dict = None
    target_w: int = 1280
    # routing-exit veto of the joint decision table (edgestyle §21): a
    # delivered shape that contradicts the table on an owner-ruled row is
    # re-served when the table's shape passes every hard gate on the final
    # canvas; False = historical behavior (the veto never runs).
    table_veto: bool = True
    # Anchor language T1 on the manual path (engine card 2026-12-05):
    # edges the manual JSON leaves unannotated get the anchorlang
    # derivation (R1 H/V face midpoints, R2 corner-to-corner, R3
    # gold-point gate fallback) and join the frozen set -- every edge
    # T1-pinned (the dense anchor_snap trap).  User-touched edges stay
    # exactly as exported.  DEFAULT FALSE: an x,y --from-layout replay
    # may carry auto-delivered positions (the round-trip contract pins
    # its geometry byte-for-byte), where language pinning would change
    # router-chosen anchors.  The interaction protocol turns it on as
    # its default -- --solve-grid, the grid-form manual JSON, or an
    # explicit --anchor-language on (CLI) / this field (API).
    manual_anchor_language: bool = False
    target_h: int = 680
    aspect_min: float = 1.5
    # same_rank hints (GLM-5.4 closure-verdict card, 2026-12-13 approved with
    # modifications): declarative horizontal-chain groups.  Each inner list
    # is one group; list order = left-to-right placement order (hard
    # constraint, m4); group members share one row (rank pin); non-members
    # are unconstrained.  None = no hints (byte-for-byte historical path).
    # Validation fails fast on unknown ids and overlapping groups (m2).
    # m9: hints are PLACEMENT-level hard constraints and are never
    # auto-relaxed -- post-placement machinery (routing, repair chain,
    # polish/anneal) moves routes only, never node positions, so no code
    # path can silently drop or widen a hint.  Trade-off disclosure
    # (GLM-5.4 fourth review): hints do not guarantee monotone improvement
    # over no-hint auto (credit regressed 2->6).
    same_rank: list = None


def _cycle_break(nodes, edges):
    """DFS cycle breaking (deterministic via declaration order). Returns (set of edges reversed to point backward, DAG edge list)."""
    adj = defaultdict(list)
    for i, (a, b) in enumerate(edges):
        adj[a].append((b, i))
    state = {}
    reversed_idx = set()
    def dfs(v):
        state[v] = 1
        for w, i in adj[v]:
            if state.get(w, 0) == 0:
                dfs(w)
            elif state.get(w, 0) == 1:
                reversed_idx.add(i)   # back edge: treated as w->v during layering
        state[v] = 2
    for v in nodes:
        if state.get(v, 0) == 0:
            dfs(v)
    dag = []
    for i, (a, b) in enumerate(edges):
        dag.append((b, a) if i in reversed_idx else (a, b))
    return reversed_idx, dag


def _layers(nodes, dag):
    """DAG longest-path layering + empty-layer compression."""
    preds = defaultdict(list)
    outs = defaultdict(list)
    for a, b in dag:
        preds[b].append(a)
        outs[a].append(b)
    layer = {}
    def calc(v):
        if v in layer:
            return layer[v]
        layer[v] = 0                      # cycle guard (theoretically acyclic, just in case)
        lv = 0 if not preds[v] else 1 + max(calc(u) for u in preds[v])
        layer[v] = lv
        return lv
    for v in nodes:
        calc(v)
    return layer


def _has_solver():
    try:
        from ortools.sat.python import cp_model  # noqa: F401
        return True
    except Exception:
        return False


def _solve_positions(nodes, rows, widths, cfg: AutoConfig, linestyle, edges,
                     same_rank_chains=None):
    """Placement solver: CP-SAT available -> crossing-count + edge-length + regularity objective; otherwise the constructive method.

    Returns ({v: x_px}, engine, extra_meta) (box centers). y is decided by rows.
    """
    row_of = {v: r for r, vs in enumerate(rows) for v in vs}
    # minimal total width per row -> content width
    row_w = {r: sum(widths[v] for v in vs) + cfg.min_gap * (len(vs) + 1)
             for r, vs in enumerate(rows)}
    content_w = max(row_w.values()) + 2 * cfg.margin
    max_x = int(content_w)

    # edge endpoint row numbers (comparing crossings on the original y order would need real y; row numbers suffice)
    einfo = []
    for (a, b) in edges:
        einfo.append((a, b, row_of[a], row_of[b]))

    # WS5 scalability: proving CP-SAT global optimality does not scale to large graphs (after O(m^2) booleanization of crossing pairs, proof
    # time explodes with n - measured on n20: 5min+ without completing the proof). Switched to a **deterministic time budget**
    # (max_deterministic_time, OR-Tools' dedicated reproducibility caliber: counts operations instead of wall clock, so the same version
    # and input reach the same incumbent on any machine). The budget is generous: small graphs (<=10 nodes, the entire classic domain)
    # still prove OPTIMAL within budget, output byte-for-byte identical to the unbudgeted version; only the new n>10 domain is budget-bound
    # (FEASIBLE labeled honestly, never passed off as optimal).
    det_budget = CP_SAT_DET_BUDGET if len(nodes) > 10 else None

    if _has_solver():
        snap = cfg.snap_regular
        res, status = _cpsat_positions(nodes, rows, widths, cfg, einfo, max_x, snap,
                                       det_budget, same_rank_chains)
        if res is None and snap != cfg.grid:      # 24px snap infeasible -> fall back to the 8px grid
            res, status = _cpsat_positions(nodes, rows, widths, cfg, einfo, max_x,
                                           cfg.grid, det_budget, same_rank_chains)
        if res is not None:
            extra = {}
            if det_budget is not None:
                # only the budgeted path (n>10) writes meta: the small-graph path keeps historical output byte-for-byte unchanged
                extra = {"solver_status": status,
                         "solver_det_budget": det_budget}
            return res, "cp-sat", extra
    return _construct_positions(nodes, rows, widths, cfg, edges), "construct", {}


CP_SAT_DET_BUDGET = 8.0   # deterministic time budget (det units; measured on n20: ~=17s wall clock per 8 det)




def _cpsat_positions(nodes, rows, widths, cfg, einfo, max_x, grid,
                     det_budget=None, same_rank_chains=None):
    """CP-SAT: decision variables = box-center x; objective = crossing count + sum(|dx|); constraints = clearance/grid/bounds.

    det_budget: deterministic time budget (max_deterministic_time, the
    operation-count caliber) - past budget, take the current best incumbent
    (FEASIBLE) and stop proving optimality. None = no budget (the historical
    behavior: solve to optimality). Returns (solution or None, "optimal"/"feasible").
    same_rank_chains: consecutive member pairs of each same_rank hint group
    (card m4): list order = left-to-right within the shared row (directed;
    implied by the unordered clearance constraints below, which it must
    additionally satisfy).
    """
    try:
        from ortools.sat.python import cp_model
    except Exception:
        return None, "no-solver"
    m = cp_model.CpModel()
    row_of = {v: r for r, vs in enumerate(rows) for v in vs}
    xs = {v: m.NewIntVar(cfg.margin, max_x - cfg.margin, f"x_{v}") for v in nodes}
    for v in nodes:
        m.AddModuloEquality(0, xs[v], grid)
    # same-row clearance (center distance >= half the summed widths + gap)
    for vs in rows:
        for i in range(len(vs)):
            for j in range(i + 1, len(vs)):
                u, w = vs[i], vs[j]
                need = int(math.ceil((widths[u] + widths[w]) / 2.0) + cfg.min_gap)
                d = m.NewIntVar(0, max_x, "")
                m.AddAbsEquality(d, xs[u] - xs[w])
                m.Add(d >= need)
    # same_rank order chains (card m4): list order = left-to-right within
    # the shared row (directed clearance; implies the unordered constraint)
    if same_rank_chains:
        for (u, v) in same_rank_chains:
            need = int(math.ceil((widths[u] + widths[v]) / 2.0)
                       + cfg.min_gap)
            m.Add(xs[u] + need <= xs[v])
    # crossing objective: two independent edges with interleaved row intervals -> reversed endpoint order means a crossing (conservative: close proximity not counted)
    cross_vars = []
    for i in range(len(einfo)):
        a1, b1, r11, r12 = einfo[i]
        for j in range(i + 1, len(einfo)):
            a2, b2, r21, r22 = einfo[j]
            if {a1, b1} & {a2, b2}:
                continue
            lo1, hi1 = min(r11, r12), max(r11, r12)
            lo2, hi2 = min(r21, r22), max(r21, r22)
            if min(hi1, hi2) - max(lo1, lo2) < 1:
                continue
            # compare the relative order of the two endpoints (at the lowest/highest row of each side)
            top_e = a1 if r11 < r12 else b1
            bot_e = b1 if r11 < r12 else a1
            top_f = a2 if r21 < r22 else b2
            bot_f = b2 if r21 < r22 else a2
            if row_of[top_e] == row_of[top_f] or row_of[bot_e] == row_of[bot_f]:
                continue
            p = m.NewBoolVar("")
            q = m.NewBoolVar("")
            m.Add(xs[top_e] <= xs[top_f] - 4).OnlyEnforceIf(p)
            m.Add(xs[top_e] >= xs[top_f]).OnlyEnforceIf(p.Not())
            m.Add(xs[bot_e] <= xs[bot_f] - 4).OnlyEnforceIf(q)
            m.Add(xs[bot_e] >= xs[bot_f]).OnlyEnforceIf(q.Not())
            c = m.NewBoolVar("")
            m.Add(p + q == 1).OnlyEnforceIf(c)
            m.Add(p + q != 1).OnlyEnforceIf(c.Not())
            cross_vars.append(c)
    # edge-length term |dx|
    # jacky 2026-11-15 calibration: the old 60:1 ratio let the length term
    # dominate by ~20x on n>=13 graphs (sum|dx| ~6000 vs 60*3=180), pulling
    # nodes into tight grids.  The correct design pattern (jacky's hand-
    # pulled references): maximize canvas area, straight/diagonal lines,
    # spread nodes -- edge LENGTH is not the enemy, CROSSINGS are.
    # New ratio 600:0.1 = 6000:1 -- the solver now strongly prefers
    # avoiding one crossing over shortening 600px of total edge length.
    lens = []
    for a, b, _, _ in einfo:
        d = m.NewIntVar(0, max_x, "")
        m.AddAbsEquality(d, xs[a] - xs[b])
        lens.append(d)
    # crossing weight: SPREAD_CROSS_WEIGHT for n>10 (jacky calibration),
    # historical 60 for n<=10 (classic domain byte-stability)
    _cw = SPREAD_CROSS_WEIGHT if len(nodes) > 10 else HISTORICAL_CROSS_WEIGHT
    m.Minimize(_cw * sum(cross_vars) + sum(lens))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1        # determinism iron rule
    solver.parameters.random_seed = 42
    # A wall-clock limit drifts with machine load (breaking determinism) - the budget uses only the deterministic-time caliber;
    # no budget = solve to optimality (historical behavior; small graphs were fast anyway)
    if det_budget is not None:
        solver.parameters.max_deterministic_time = det_budget
    st = solver.Solve(m)
    if st == cp_model.OPTIMAL:
        return {v: int(solver.Value(xs[v])) for v in nodes}, "optimal"
    if st == cp_model.FEASIBLE:
        return {v: int(solver.Value(xs[v])) for v in nodes}, "feasible"
    return None, "no-solution"


def _construct_positions(nodes, rows, widths, cfg, edges):
    """Constructive method: barycenter order + even in-row placement + row centering (deterministic)."""
    pos = {}
    order = {}
    for r, vs in enumerate(rows):
        order[r] = sorted(vs)
    # simple barycenter sweeps (3 rounds, alternating up/down)
    row_of = {v: r for r, vs in enumerate(rows) for v in vs}
    neigh = defaultdict(list)
    for (a, b) in edges:
        neigh[a].append(b)
        neigh[b].append(a)
    for _ in range(3):
        for r in list(range(len(rows))) + list(range(len(rows) - 1, -1, -1)):
            vs = rows[r]
            key = {}
            for v in vs:
                ups = [order[row_of[u]].index(u) if u in order[row_of[u]] else 0
                       for u in neigh[v]]
                key[v] = (sum(ups) / len(ups)) if ups else order[r].index(v)
            order[r] = sorted(vs, key=lambda v: (key[v], v))
    for r, vs in enumerate(rows):
        xs, cursor = [], 0
        for v in order[r]:
            xs.append(cursor + widths[v] / 2 + cfg.min_gap)
            cursor += widths[v] + cfg.min_gap * 2
        total = xs[-1] + widths[vs[-1]] / 2 + cfg.min_gap
        shift = (max(0, _content_w(rows, widths, cfg)) - total) / 2
        for v, x in zip(vs, xs):
            pos[v] = int(round((x + shift) / cfg.grid)) * cfg.grid
    return pos


def _content_w(rows, widths, cfg):
    return max((sum(widths[v] for v in vs) + cfg.min_gap * (len(vs) + 1))
               for vs in rows) + 2 * cfg.margin


def _route_total(nodes_px, edges, cfg, hard_gates=False, quality=False):
    """Routing ground-truth total cost: a weighted sum of press/clearance/crossing/coincidence/edge length (the layout layer's true objective function).

    hard_gates: hard clearance/anchor penalties (1500 per violation). Default
    False - the historical scoring caliber stays unchanged
    (polish trajectories of the classic domain and existing passing cases stay
    byte-for-byte); enabled only on the gated reorder path of routing-quality
    rework. quality: the Router expands the stair candidate pool, likewise
    gated path only.
    ref-scrubbed breathing room (14 hand-drawn samples: min_card_gap averaged
    +35.8px): adds a soft penalty targeting a 36px
    card gap (penalized 8x by the shortfall), raising the gap weight to the
    first tier;
    no hard gate (crowding is caught by the existing clearance gate).
    """
    from .metrics import rect_gap
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch, quality=quality)
    routes = router.route_all()
    eset = set(edges)
    total = 0.0
    clr_hard = 0
    ang_hard = 0
    for i, info in routes.items():
        a, b = edges[i]
        clr = info.get("min_clear")
        clr_pen = (30 * max(0.0, cfg.clearance - clr)) if clr is not None else 30 * cfg.clearance
        if (b, a) in eset:      # F1: tightened mutual-pair clearance, same caliber as _evaluate
            clr_pen += 120 * (max(0.0, cfg.clearance - clr) if clr is not None
                              else cfg.clearance)
        if hard_gates and clr is not None and clr < cfg.clearance - 1e-6:
            clr_hard += 1
        if hard_gates and min(info.get("ang_a", ANCHOR_MIN_DEG),
                              info.get("ang_b", ANCHOR_MIN_DEG)) < ANCHOR_MIN_DEG - 1e-9:
            ang_hard += 1
        total += (4000 * info.get("press", 0) + 40 * info.get("cross", 0) +
                  PAIR_SEP_W * info.get("sep_def", 0.0) +
                  (200.0 if info.get("kind") == "wrap" else 0.0) +
                  clr_pen +
                  0.01 * sum(math.dist(info["points"][k], info["points"][k + 1])
                             for k in range(len(info["points"]) - 1)))
    # CI hard-gate feedback: heavy penalty when crossing pairs > 2 (certificate gate: crossings <= 2)
    total += 1500.0 * max(0, router.final_crossing_pairs(routes) - 2)
    total += 1500.0 * clr_hard
    total += 1500.0 * ang_hard
    # ref-scrubbed breathing room: card gap >=36px target (soft penalty, first tier)
    ids = list(nodes_px)
    if len(ids) > 1:
        mg = min(rect_gap(*nodes_px[u], *nodes_px[v])
                 for i2, u in enumerate(ids) for v in ids[i2 + 1:])
        total += 8.0 * max(0.0, GAP_TARGET - mg)
    return total, routes, router


GAP_TARGET = 36.0        # breathing room: card-gap target (jacky's 14 hand-drawn samples averaged +35.8px)


def _interleave_count(edges, order):
    """Topological interleaving-pair count (a proxy for the crossing lower bound that routing cannot avoid under a fixed row assignment).

    Two independent edges (no shared endpoint) whose row intervals overlap by
    >=1 row and whose in-row orders are reversed at both endpoints ->
    an interleaving pair. Equal in-row order (same column) is not counted.
    O(m^2) pure arithmetic, deterministic.
    """
    pos, row_of = {}, {}
    for r, vs in enumerate(order):
        for k, v in enumerate(vs):
            pos[v] = k
            row_of[v] = r
    f = 0
    for i in range(len(edges)):
        a1, b1 = edges[i]
        for j in range(i + 1, len(edges)):
            a2, b2 = edges[j]
            if {a1, b1} & {a2, b2}:
                continue
            r11, r12 = row_of[a1], row_of[b1]
            r21, r22 = row_of[a2], row_of[b2]
            lo1, hi1 = min(r11, r12), max(r11, r12)
            lo2, hi2 = min(r21, r22), max(r21, r22)
            if min(hi1, hi2) - max(lo1, lo2) < 1:
                continue
            t1 = a1 if r11 < r12 else b1
            q1 = b1 if r11 < r12 else a1
            t2 = a2 if r21 < r22 else b2
            q2 = b2 if r21 < r22 else a2
            if pos[t1] == pos[t2] or pos[q1] == pos[q2]:
                continue
            if (pos[t1] > pos[t2]) != (pos[q1] > pos[q2]):
                f += 1
    return f


def _order_score(edges, order):
    """Reorder objective: interleaving pairs primary, row-distance*column-distance edge length secondary (keeps things compact on ties)."""
    pos, row_of = {}, {}
    for r, vs in enumerate(order):
        for k, v in enumerate(vs):
            pos[v] = k
            row_of[v] = r
    lensum = 0
    for a, b in edges:
        lensum += abs(pos[a] - pos[b]) + abs(row_of[a] - row_of[b])
    return _interleave_count(edges, order) * 1000.0 + lensum


def _reorder_rows(edges, rows):
    """Deterministic (row, in-row order) local search: minimizes topological interleaving pairs (routing-quality rework).

    Neighborhood = all same-row swaps + all single-node cross-row moves
    (keeping >=1 node per row).
    Steepest descent to a local optimum; then a deterministic perturbation
    (take the best non-improving neighbor) and descend again,
    REORDER_CYCLES rounds in total, tracking the global best throughout.
    No RNG; same input, same output.
    """
    REORDER_CYCLES = 16
    order = [list(vs) for vs in rows]

    def neighbors(cur):
        out = []
        for r, vs in enumerate(cur):
            for i in range(len(vs)):
                for j in range(i + 1, len(vs)):
                    c2 = [list(v) for v in cur]
                    c2[r][i], c2[r][j] = c2[r][j], c2[r][i]
                    out.append(c2)
        for r, vs in enumerate(cur):
            for i, v in enumerate(vs):
                for r2, vs2 in enumerate(cur):
                    if r2 == r or len(cur[r]) < 2:
                        continue
                    for p in range(len(vs2) + 1):
                        c2 = [list(v) for v in cur]
                        c2[r].pop(i)
                        c2[r2].insert(p, v)
                        out.append(c2)
        return out

    def descend(cur):
        cur_sc = _order_score(edges, cur)
        while True:
            best, best_sc = None, cur_sc
            for cand in neighbors(cur):
                sc = _order_score(edges, cand)
                if sc < best_sc - 1e-9:
                    best, best_sc = cand, sc
            if best is None:
                return cur, cur_sc
            cur, cur_sc = best, best_sc

    best, best_sc = descend(order)
    cur = order
    for _ in range(REORDER_CYCLES):
        # deterministic perturbation: the lowest-scoring non-improving neighbor of the current solution (first one on ties)
        cur_sc = _order_score(edges, cur)
        best_n, best_nsc = None, None
        for cand in neighbors(cur):
            sc = _order_score(edges, cand)
            if best_n is None or sc < best_nsc - 1e-9:
                best_n, best_nsc = cand, sc
        if best_n is None:
            break
        cur, cur_sc = descend(best_n)
        if cur_sc < best_sc - 1e-9:
            best, best_sc = cur, cur_sc
    return best


def _repack_x(order, widths, cfg):
    """Repack x in the reordered in-row order (24px snap, same caliber as construct, deterministic)."""
    snap = cfg.snap_regular
    pos = {}
    for vs in order:
        xs, cursor = [], 0
        for v in vs:
            xs.append(cursor + widths[v] / 2 + cfg.min_gap)
            cursor += widths[v] + cfg.min_gap * 2
        total = xs[-1] + widths[vs[-1]] / 2 + cfg.min_gap
        shift = (max(0, _content_w(order, widths, cfg)) - total) / 2
        for v, x in zip(vs, xs):
            pos[v] = int(round((x + shift) / snap)) * snap
    return pos


def _column_clusters(pos, cfg):
    """Cluster near-aligned column x values (gap <= 2*snap).  Returns
    (clusters, counts-by-x); empty clusters list when already one column."""
    snap = cfg.snap_regular
    xs = sorted({p[0] for p in pos.values()})
    if len(xs) < 2:
        return [], {}
    clusters = [[xs[0]]]
    for x in xs[1:]:
        if x - clusters[-1][-1] <= 2 * snap:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    counts = {}
    for p in pos.values():
        counts[p[0]] = counts.get(p[0], 0) + 1
    return clusters, counts


def _column_snap(pos, clusters, reps):
    """Snap each cluster to its chosen representative x (pos unchanged
    when every cluster already sits on its representative)."""
    rep = {}
    for cl, r in zip(clusters, reps):
        for x in cl:
            rep[x] = r
    return {v: (rep[p[0]], p[1]) for v, p in pos.items()}


def _column_rep_candidates(clusters, counts):
    """Per-cluster representative options, modal first (jacky: the
    busiest x anchors the column), then median, then the extremes --
    the call site scans these when the all-modal snap breaks a routing
    gate (i01: the modal snap squeezed N01->N09 clearance to 14.5)."""
    out = []
    for cl in clusters:
        mid = cl[len(cl) // 2]
        modal = max(cl, key=lambda x: (counts.get(x, 0), -abs(x - mid)))
        opts = [modal]
        for x in (cl + [mid]):
            if x not in opts:
                opts.append(x)
        out.append(opts)
    return out


POLISH_PAIRS_CAP = 8             # despair cap: skip crossing polish when the
                                 # initial VISUAL (fan-inclusive) defect count
                                 # exceeds this -- those graphs cannot reach
                                 # the <=2 budget this pass, and polish is the
                                 # most expensive stage on dense graphs.
                                 # MEASURED 2026-11-25 (lever L2): widening to
                                 # 16 was a WASH -- platform regressed
                                 # (final 6 -> 8) while its stage canvas
                                 # "improved" 9 -> 4: the polish stage-canvas
                                 # count does not transfer to the final
                                 # canvas, the moved placement lands in a
                                 # different downstream basin.  Adoption must
                                 # be finalist-comparison-based (lever L3:
                                 # polished placement as a finalist), not
                                 # unconditional.  Burnout -1 / credit 0 did
                                 # not justify platform +2.
POLISH_FAN_NEAR_MISS = 64        # budget for near-miss graphs (defects <= 3):
                                 # one fan X from certified_b deserves a
                                 # wider search


def _fan_x_between(info_a, info_b, shared_xy):
    """True when two shared-endpoint polylines cross at a point farther
    than 24px from the shared node -- the fan X caliber (matches the
    certificate's fan_pair criterion geometrically)."""
    pa, pb = info_a["points"], info_b["points"]
    for i in range(len(pa) - 1):
        x1, y1 = pa[i]
        x2, y2 = pa[i + 1]
        for j in range(len(pb) - 1):
            x3, y3 = pb[j]
            x4, y4 = pb[j + 1]
            d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
            if abs(d) < 1e-9:
                continue
            t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d
            u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
            if 0.02 < t < 0.98 and 0.02 < u < 0.98:
                px = x1 + t * (x2 - x1)
                py = y1 + t * (y2 - y1)
                if math.hypot(px - shared_xy[0], py - shared_xy[1]) > 24.0:
                    return True
    return False


def _crossing_polish(nodes, edges, rows, pos, y, widths, card_h, cfg,
                     budget=24):
    """n>10 crossing-driven polish (stdraw20 Phase 2, fan-inclusive caliber):
    moves ONLY the endpoint nodes of defective edges (disjoint crossing
    pairs AND fan X pairs), scored by the REAL router visual + fan counts
    (route_all on the moved positions, no proxy).

    Objective = (fan, visual) lexicographic: a fan X blocks certified_b
    even when visual crossings are within budget, so fan reduction is the
    first priority.  Moves: in-row adjacent swaps + bounded crossing-over
    shifts; greedy descent; deterministic; eval-count budget.  Near-miss
    graphs (defects <= 3) get double budget.

    Returns (pos, y, before_defects, after_defects) -- unchanged input
    when no improvement found.
    """
    if budget <= 0:
        return pos, y, None, None
    spent = [0]
    nodes_px = {v: (pos[v], y[v], widths.get(v, 120), card_h) for v in nodes}

    def _count(px, py):
        """(gate_ok, fan, visual, involved); None when budget spent.
        gate_ok dominates: a move that fixes crossings by introducing a
        press / clearance violation is a regression (c -> uncertified)."""
        if spent[0] >= budget:
            return None
        spent[0] += 1
        _r = Router({v: (px[v], py[v], widths.get(v, 120), card_h)
                     for v in nodes},
                    edges, cfg.clearance, cfg.pitch)
        _rt = _r.route_all()
        _press = sum(1 for _i in _rt.values() if _i.get("press", 0))
        _clr = sum(1 for _i in _rt.values()
                   if _i.get("min_clear") is not None
                   and _i["min_clear"] < cfg.clearance - 1e-6)
        gate_ok = _press == 0 and _clr == 0
        _items = sorted(_rt.items())
        vis = fan = 0
        involved = set()
        for _a in range(len(_items)):
            for _b in range(_a + 1, len(_items)):
                ia, info_a = _items[_a]
                ib, info_b = _items[_b]
                ea, eb = edges[ia], edges[ib]
                shared = set(ea) & set(eb)
                if not shared:
                    if _r._poly_cross(info_a["points"], info_b["points"]):
                        vis += 1
                        involved.update((ea[0], ea[1], eb[0], eb[1]))
                else:
                    sv = next(iter(shared))
                    if _fan_x_between(info_a, info_b,
                                      (px[sv], py[sv])):
                        fan += 1
                        involved.update((ea[0], ea[1], eb[0], eb[1]))
        return (0 if gate_ok else 1), fan, vis, involved

    pre = _count(pos, y)
    if pre is None:
        return pos, y, None, None
    gate0, fan0, vis0, involved0 = pre
    defects0 = fan0 + vis0
    if gate0 and defects0 == 0:
        return pos, y, 0, 0                     # already clean (best)
    if defects0 > POLISH_PAIRS_CAP:
        return pos, y, None, None               # despair cap
    if not gate0 and defects0 > 4:
        return pos, y, None, None               # gate-broken AND crossing-heavy
    if defects0 <= 3:
        budget = POLISH_FAN_NEAR_MISS

    row_of = {v: r for r, vs in enumerate(rows) for v in vs}
    best_pos, best_y = dict(pos), dict(y)
    best_score = (gate0, fan0, vis0)
    best_inv = involved0
    for _round in range(2):
        improved = False
        for vs in rows:
            movable = [v for v in vs if v in best_inv]
            for i in range(len(movable) - 1):
                u, w = movable[i], movable[i + 1]
                cand = dict(best_pos)
                cand[u], cand[w] = best_pos[w], best_pos[u]
                r = _count(cand, best_y)
                if r is None:
                    break
                g1, f1, v1, inv1 = r
                sc = (g1, f1, v1)
                if sc < best_score:
                    best_pos, best_score = cand, sc
                    best_inv = inv1 | best_inv
                    improved = True
        for v in sorted(best_inv):
            row = [u for u in rows[row_of[v]] if u != v]
            for dx in (96, -96, 160, -160):
                nx = best_pos[v] + dx
                if any(abs(nx - best_pos[u]) <
                       (widths[v] + widths[u]) / 2 + cfg.min_gap for u in row):
                    continue
                cand = dict(best_pos)
                cand[v] = nx
                r = _count(cand, best_y)
                if r is None:
                    break
                g1, f1, v1, inv1 = r
                sc = (g1, f1, v1)
                if sc < best_score:
                    best_pos, best_score = cand, sc
                    best_inv = inv1 | best_inv
                    improved = True
        if not improved or spent[0] >= budget:
            break
    gf, ff, vf = best_score
    if gf == 0 and ff == 0 and vf == 0:
        return best_pos, best_y, 0, 0
    if (gf, ff, vf) >= (gate0, fan0, vis0):
        return pos, y, gate0, fan0 + vis0
    return best_pos, best_y, fan0 + vis0, ff + vf


# ── Phase B: deterministic simulated annealing on the real router signal ──

ANNEAL_BUDGET = 48               # real-route evaluations (bounded; the most
                                 # expensive stage on dense graphs)
ANNEAL_T0 = 2.0                  # initial temperature (crossing units)
ANNEAL_ALPHA = 0.90              # geometric cooling per iteration
ANNEAL_GOLDEN = 0.618033988749895  # deterministic pseudo-random sequence


def _anneal_crossings(nodes, edges, rows, pos, y, widths, card_h, cfg,
                      fan0=0, vis0=0, budget=ANNEAL_BUDGET):
    """Phase B (stdraw20): deterministic simulated annealing on the REAL
    router visual-crossing count.  Extends the greedy polish with:

      * row moves -- a node to an adjacent row (crossing topology in a
        layered drawing is set by row assignment + in-row order; the
        greedy polish only reorders, never re-rows);
      * Metropolis acceptance with a deterministic temperature schedule --
        escapes the local optima the greedy descent gets stuck in.

    Objective (lexicographic tuple): (gate_penalty, fan, visual).
    Deterministic: fixed move enumeration, fixed fractional pseudo-random
    sequence (k * golden ratio), geometric cooling.  Eval-count budget.

    Returns (pos, y, rows, before_defects, after_defects) -- unchanged
    inputs when no improvement.
    """
    if budget <= 0:
        return pos, y, rows, fan0 + vis0, fan0 + vis0
    spent = [0]
    phi = ANNEAL_GOLDEN

    def _count(px, py):
        if spent[0] >= budget:
            return None
        spent[0] += 1
        _r = Router({v: (px[v], py[v], widths.get(v, 120), card_h)
                     for v in nodes},
                    edges, cfg.clearance, cfg.pitch)
        _rt = _r.route_all()
        _press = sum(1 for _i in _rt.values() if _i.get("press", 0))
        _clr = sum(1 for _i in _rt.values()
                   if _i.get("min_clear") is not None
                   and _i["min_clear"] < cfg.clearance - 1e-6)
        gate = 0 if (_press == 0 and _clr == 0) else 1
        _items = sorted(_rt.items())
        vis = fan = 0
        for _a in range(len(_items)):
            for _b in range(_a + 1, len(_items)):
                ia, info_a = _items[_a]
                ib, info_b = _items[_b]
                ea, eb = edges[ia], edges[ib]
                shared = set(ea) & set(eb)
                if not shared:
                    if _r._poly_cross(info_a["points"], info_b["points"]):
                        vis += 1
                else:
                    sv = next(iter(shared))
                    if _fan_x_between(info_a, info_b,
                                      (px[sv], py[sv])):
                        fan += 1
        return gate, fan, vis

    rows = [list(r) for r in rows]
    row_of = {v: r for r, vs in enumerate(rows) for v in vs}

    def _set_row(v, r_new):
        rows[row_of[v]].remove(v)
        rows[r_new].append(v)
        rows[r_new].sort(key=lambda u: pos[u])
        row_of[v] = r_new

    cur = _count(pos, y)
    if cur is None:
        return pos, y, rows, fan0 + vis0, fan0 + vis0
    best = cur
    best_state = (dict(pos), dict(y), [list(r) for r in rows])
    k = 0
    T = ANNEAL_T0
    while spent[0] < budget and T > 0.05:
        k += 1
        T = ANNEAL_T0 * (ANNEAL_ALPHA ** k)
        # enumerate one candidate move deterministically (cycle through
        # moves for node k mod n)
        v = nodes[k % len(nodes)]
        r_cur = row_of[v]
        row = rows[r_cur]
        idx = row.index(v)
        move_kind = k % 3
        cand_pos, cand_y = dict(pos), dict(y)
        cand_rows = None
        if move_kind == 0:                      # x-shift
            dx = (48, -48, 96, -96)[(k // 3) % 4]
            cand_pos[v] = pos[v] + dx
            row = [u for u in row if u != v]
            if any(abs(cand_pos[v] - pos[u]) <
                   (widths[v] + widths[u]) / 2 + cfg.min_gap for u in row):
                continue
        elif move_kind == 1 and 0 < idx < len(row) - 1:
            u = row[idx + 1]                    # in-row swap with right
            cand_pos[v], cand_pos[u] = pos[u], pos[v]
        elif row_of[v] > 0:                     # row move up
            r_new = row_of[v] - 1
            cand_y[v] = cfg.top + r_new * cfg.pitch
            cand_pos[v] = pos[v]
            cand_rows = [list(r) for r in rows]
            cand_rows[r_cur].remove(v)
            cand_rows[r_new].append(v)
            cand_rows[r_new].sort(key=lambda u: cand_pos[u])
        elif len(rows) > 1:                     # row move down (new row)
            r_new = row_of[v] + 1
            if r_new < len(rows):
                cand_y[v] = cfg.top + r_new * cfg.pitch
                cand_pos[v] = pos[v]
                cand_rows = [list(r) for r in rows]
                cand_rows[r_cur].remove(v)
                cand_rows[r_new].append(v)
                cand_rows[r_new].sort(key=lambda u: cand_pos[u])
            else:
                continue
        else:
            continue
        # collision check for row moves
        if cand_rows is not None:
            r_new = row_of[v] - 1 if cand_y[v] < y[v] else (
                row_of[v] + 1 if cand_y[v] > y[v] else row_of[v])
            new_row = [u for u in cand_rows[min(r_new, len(cand_rows) - 1)]
                       if u != v]
            if any(abs(cand_pos[v] - cand_pos[u]) <
                   (widths[v] + widths[u]) / 2 + cfg.min_gap
                   for u in new_row if u in cand_pos):
                continue
        nxt = _count(cand_pos, cand_y)
        if nxt is None:
            continue
        delta = (nxt[0] * 10000 + nxt[1] * 100 + nxt[2]) - \
                (cur[0] * 10000 + cur[1] * 100 + cur[2])
        frac = (k * phi) % 1.0
        if delta <= 0 or frac < math.exp(-delta / max(T, 0.01)):
            pos, y = cand_pos, cand_y
            if cand_rows is not None:
                rows = cand_rows
                row_of = {u: r for r, vs_ in enumerate(rows) for u in vs_}
            cur = nxt
            if cur < best:
                best = cur
                best_state = (dict(pos), dict(y), [list(r) for r in rows])

    bpos, by, brows = best_state
    defects_before = fan0 + vis0
    defects_after = best[1] + best[2]
    return bpos, by, brows, defects_before, defects_after


def _polish(nodes, edges, rows, pos, y, widths, card_h, cfg, rounds=2,
            hard_gates=False):
    """Local search: per-node horizontal moves to EXISTING column slots
    (preserving same-row clearance), scored by routing ground-truth total
    cost + an alignment tie-break.

    A supplementary refinement over CP-SAT global placement - it explicitly
    feeds "routing feasibility" back into the placement layer.
    Deterministic: fixed traversal order + fixed perturbation set.

    jacky aesthetic 12-19 (twice-flagged: b2-after "方框互相不对齐" +
    random-n10-i01 "为什么排列不整齐"): moves now target the existing
    distinct column x values -- the search cannot invent new column
    offsets, so the distinct-x count never grows and equal-cost moves
    prefer merging columns (lambda * column count in the score; lambda
    0.5 is a pure tie-break against 30/px clearance and 40/crossing
    terms).  Free-x shifts were what made random boards deliver with
    every box on its own +-24px offset.
    """
    ALIGN_W = 0.5
    # EXPERIMENT (default off): lattice moves changed the placement core's
    # search space -- measured 12-19 on random-n10: i00 6->4 xs, i01 6->2 xs
    # (+ one gate failure fixed), i04 7->4 / i05 7->5 but BOTH gained an
    # anchors_standard failure.  Until the dual-variant finalist (free-x vs
    # lattice, certificate-level arbitration) lands with a full corpus run,
    # this stays flag-gated and the default path keeps the free-x moves.
    _lattice = os.environ.get("STDRAW_LATTICE_POLISH", "0") == "1"

    def nodes_px(p):
        return {v: (p[v], y[v], widths[v], card_h) for v in nodes}

    def _score(p, sc):
        return sc + ALIGN_W * len(set(p.values()))

    best_pos = dict(pos)
    best_score, best_routes, _ = _route_total(nodes_px(best_pos), edges, cfg,
                                              hard_gates, quality=hard_gates)
    best_score = _score(best_pos, best_score)
    row_of = {v: r for r, vs in enumerate(rows) for v in vs}
    for _ in range(rounds):
        improved = False
        for v in sorted(nodes):
            row = [u for u in rows[row_of[v]] if u != v]
            _targets = (sorted({x for x in best_pos.values()})
                        if _lattice else
                        [best_pos[v] + d for d in (24, -24, 48, -48, 72, -72)])
            for nx in _targets:
                if nx == best_pos[v]:
                    continue
                if any(abs(nx - best_pos[u]) <
                       (widths[v] + widths[u]) / 2 + cfg.min_gap for u in row):
                    continue
                if nx < cfg.margin or nx > _content_w(rows, widths, cfg) - cfg.margin:
                    continue
                cand = dict(best_pos)
                cand[v] = nx
                sc, routes, _ = _route_total(nodes_px(cand), edges, cfg,
                                             hard_gates, quality=hard_gates)
                sc = _score(cand, sc)
                if sc < best_score - 1e-6:
                    best_pos, best_score, best_routes = cand, sc, routes
                    improved = True
        # adjacent in-row swaps (mechanizing the "a human can see a better spot" class of moves)
        for vs in rows:
            for i in range(len(vs) - 1):
                u, w = vs[i], vs[i + 1]
                cand = dict(best_pos)
                cand[u], cand[w] = best_pos[w], best_pos[u]
                sc, routes, _ = _route_total(nodes_px(cand), edges, cfg,
                                             hard_gates, quality=hard_gates)
                if sc < best_score - 1e-6:
                    best_pos, best_score, best_routes = cand, sc, routes
                    improved = True
        if not improved:
            break
    return best_pos, best_score, best_routes


def _manual_waypoints(manual, edges):
    """--from-layout per-edge waypoints (ref-scrubbed): {(a,b): [[x,y],...]}.

    The export artifact of the demo-2d bend handles ("user anchoring").
    Validation: (a,b) must be an edge of the graph and
    every point a pair of numbers; coordinates are rounded (same caliber as
    nodes); consecutive duplicate points <0.5px apart are
    deduplicated; if empty after dedup it counts as not anchored.
    Deterministic: same input, same output.
    """
    out = {}
    raw = manual.get("edges")
    if raw is None:
        return out
    if not isinstance(raw, list):
        raise ValueError("manual layout edges must be a [{a,b,waypoints}] list")
    eset = set(edges)
    for it in raw:
        if not isinstance(it, dict):
            raise ValueError(f"unrecognized manual layout edge entry: {it!r}")
        a, b = it.get("a"), it.get("b")
        if (a, b) not in eset:
            raise ValueError(f"manual layout waypoints reference an edge not in the graph: {a}->{b}")
        wps = it.get("waypoints")
        if wps is None:
            continue
        if not isinstance(wps, list):
            raise ValueError(f"waypoints of edge {a}->{b} must be a [[x,y],...] list")
        pts = []
        for p in wps:
            if not isinstance(p, (list, tuple)) or len(p) < 2:
                raise ValueError(f"unrecognized waypoint format for edge {a}->{b}: {p!r}")
            try:
                x, y = float(p[0]), float(p[1])
            except (TypeError, ValueError):
                raise ValueError(f"waypoint coordinates of edge {a}->{b} are not numeric: {p!r}")
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"waypoint coordinates of edge {a}->{b} are not finite: {p!r}")
            q = (int(round(x)), int(round(y)))
            if not pts or math.dist(pts[-1], q) > 0.5:
                pts.append(q)
        if pts:
            out[(a, b)] = pts
    return out


def _manual_align_assist(pos, y, nodes, tol=14.0, min_cluster=3,
                         near_tol=28.0):
    """Manual-alignment assist (rules doc 1.1/1.3): the viewer's aim
    precision leaves hand-placed columns/rows slightly ragged -- jacky's
    traffic column spanned x=401..410 by hand.  Snap near-aligned
    clusters (>= min_cluster nodes whose consecutive x/y gaps are within
    tol) to the cluster mean so a hand column reads TRUE vertical and the
    connecting lines align naturally.  Single-linkage clustering on the
    sorted coordinate; deterministic; manual path only.

    Second tier (jacky 2026-11-23, roads verdict: a node 24px off the
    hand column should sit ON it): a node outside every multi-node
    cluster whose gap to a >=min_cluster cluster is within near_tol is
    pulled to that cluster's mean too -- a deliberate separate column
    never sits this close, so the offset reads as placement error, not
    intent."""
    for axis in (0, 1):
        arr = {v: (pos if axis == 0 else y)[v] for v in nodes}
        order = sorted(arr, key=lambda v: arr[v])
        if not order:
            continue
        clusters = [[order[0]]]
        for v in order[1:]:
            if arr[v] - arr[clusters[-1][-1]] <= tol:
                clusters[-1].append(v)
            else:
                clusters.append([v])
        big = [cl for cl in clusters if len(cl) >= min_cluster]
        means = {id(cl): sum(arr[v] for v in cl) / len(cl) for cl in big}
        for cl in clusters:
            if len(cl) >= min_cluster:
                targets = {v: means[id(cl)] for v in cl}
            else:
                # near-column tier: each stray node snaps to the nearest
                # big cluster within near_tol (gap from the cluster's
                # nearest member)
                targets = {}
                for v in cl:
                    best, bgap = None, None
                    for bcl in big:
                        gap = min(abs(arr[v] - arr[u]) for u in bcl)
                        if bgap is None or gap < bgap:
                            best, bgap = bcl, gap
                    if best is not None and bgap <= near_tol:
                        targets[v] = means[id(best)]
            if not targets:
                continue
            for v, mean in targets.items():
                target = round(mean / 2.0) * 2.0
                if axis == 0:
                    pos[v] = target
                else:
                    y[v] = target


def _ra_tri_candidates(grid, edges):
    """R-A triangle-misplacement detection + bounded repair candidates
    (jacky 2026-12-18, credit-cycle BEST case).

    Rule: a node X whose grid cell sits inside the bounding box of a
    3-clique {A, B, C} while X has neighbors OUTSIDE that clique is a
    misplacement candidate -- wires from outside must cross the clique's
    boundary edges to reach it (measured: credit-cycle risk pinned inside
    the rate/asset/credit triangle forced conf->risk through it; moving
    it out + letting the inside-legal collat take the slot took the board
    certified_b t2/v2 -> BEST t0/v0).  A clique member M all of whose
    neighbors are clique members is inside-legal (collat-type) and can
    trade places with X.

    Candidates per (X, M) pair, deterministic order, capped at 8:
      1. swap(X, M)
      2. swap(X, M) with M moved to each free bounding-box cell (the
         collat->r4c1 refinement)

    Pure structure -- no geometry.  The caller validates every candidate
    through the full manual pipeline and adopts only strict certificate
    improvement."""
    pos = {}
    for v, cell in grid.items():
        try:
            cc, rr = float(cell[0]), float(cell[1])
        except (TypeError, ValueError, IndexError):
            return []                      # unparseable cell: skip quietly
        if abs(cc - round(cc)) > 1e-6 or abs(rr - round(rr)) > 1e-6:
            continue                       # half-step cell: node skipped
        pos[v] = (int(round(cc)), int(round(rr)))
    adj = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    seen = set()
    cands = []
    occupied = set(pos.values())
    # corridor-blocked cells (R-B convergence, jacky 12-19): a cell on the
    # straight vertical corridor BETWEEN the endpoints of a same-column
    # edge must not host a relocated card -- the edge's wire runs through
    # it (measured: the credit swap+collat->(0,5) candidate put collat on
    # the rate->credit corridor; the MID designation then pressed the
    # card and cascaded fallbacks, while jacky's (1,4) choice cleared it).
    blocked = set()
    for (a, b) in edges:
        if a in pos and b in pos:
            (ca, ra), (cb, rb) = pos[a], pos[b]
            if ca == cb and abs(rb - ra) > 1:
                for rr in range(min(ra, rb) + 1, max(ra, rb)):
                    blocked.add((ca, rr))
    for (a, b) in sorted(edges):
        if a not in pos or b not in pos:
            continue
        common = adj.get(a, set()) & adj.get(b, set())
        for c in sorted(common):
            if c not in pos:
                continue
            key = frozenset((a, b, c))
            if key in seen:
                continue
            seen.add(key)
            members = {a, b, c}
            cells = [pos[m] for m in members]
            c0 = min(p[0] for p in cells)
            c1 = max(p[0] for p in cells)
            r0 = min(p[1] for p in cells)
            r1 = max(p[1] for p in cells)
            members_set = set(members)
            # swap partners: inside-legal nodes (ALL their neighbors are
            # clique members -- collat-type).  They may sit outside the
            # hull today (collat at col 2); trading places with X gives
            # them the inside spot they are legal for, and X the exit.
            # Nearest-to-hull first, deterministic.
            inside_legal = []
            for v in sorted(pos):
                if v in members_set:
                    continue
                if not adj.get(v, set()) or not adj[v] <= members_set:
                    continue
                vc, vr = pos[v]
                d = max(c0 - vc, vc - c1, r0 - vr, vr - r1, 0)
                inside_legal.append((d, v))
            inside_legal.sort()
            for x_id, (cx, rx) in sorted(pos.items()):
                if x_id in members_set:
                    continue
                if not (c0 <= cx <= c1 and r0 <= rx <= r1):
                    continue
                if set(adj.get(x_id, set())) <= members_set:
                    continue               # inside-legal (collat-type)
                free = [(cc, rr) for cc in range(c0, c1 + 1)
                        for rr in range(r0, r1 + 1)
                        if (cc, rr) not in occupied and (cc, rr) != (cx, rx)
                        and (cc, rr) not in blocked]
                for _d, m in inside_legal:
                    if m == x_id:
                        continue
                    mc = pos[m]
                    cand = dict(pos)
                    cand[x_id] = mc
                    cand[m] = (cx, rx)
                    if cand not in cands:
                        cands.append(cand)
                    for f in free:
                        if f == mc:
                            continue
                        cand2 = dict(pos)
                        cand2[x_id] = mc
                        cand2[m] = f
                        if cand2 not in cands:
                            cands.append(cand2)
    return cands[:8]


def _ra_triangle_repair(graph, config, linestyle, manual):
    """R-A repair harness: evaluate _ra_tri_candidates through the FULL
    manual pipeline (layout re-entry + certificate), adopt the best
    strictly-improving candidate.  Candidates must hold the hard gates
    (box press 0 / anchor violations 0) -- crossings are never traded
    for gate breaks.  Deterministic: fixed candidate order, ties keep
    the original grid."""
    from .metrics import certificate_auto, scene_from_auto

    def _floor_of(m):
        # inner runs skip the anchor-language slow path: the RA floor
        # compares grid GEOMETRY candidates, and the lane designations are
        # applied once after adoption -- paying the per-candidate slow
        # path multiplied RA's cost ~6x (measured: >10 min on credit).
        import copy as _copy
        cfg2 = _copy.copy(config)
        cfg2.manual_anchor_language = False
        v4 = layout(graph, cfg2, linestyle, manual=m, _ra_inner=True)
        cert = certificate_auto(scene_from_auto(v4), layer="2D", graph=graph)
        mm = cert["metrics"]
        return (mm.get("crossings") or 0, mm.get("visual_crossings") or 0,
                mm.get("box_press_1px") or 0,
                mm.get("line_line_coincident_pairs") or 0,
                mm.get("anchor_violations") or 0)

    base_floor = _floor_of(manual)
    cands = _ra_tri_candidates(manual["grid"],
                               tuple((e.a, e.b) for e in graph.edges))
    best = None
    for cand in cands:
        m2 = dict(manual)
        m2["grid"] = {v: [c, r] for v, (c, r) in cand.items()}
        try:
            floor2 = _floor_of(m2)
        except Exception:
            continue
        if floor2[2] or floor2[4]:
            continue                   # hard-gate hold: never trade gates
        if floor2 < base_floor and (best is None or floor2 < best[0]):
            best = (floor2, m2)
    if best is None:
        return {"adopted": False, "floor_before": base_floor,
                "candidates": len(cands)}
    return {"adopted": True, "manual": best[1], "floor_before": base_floor,
            "floor_after": best[0], "candidates": len(cands)}


def _manual_from_grid(manual, widths, card_h):
    """Grid-form manual layout -> the x,y form _manual_positions consumes.

    manual["grid"]: {id: [col, row]} -- col may carry a half-step
    (float x.5, the invest "0.5列" convention); manual["pitch"] /
    manual["origin"]: optional explicit [px, py] / [x0, y0].  Coordinates
    come from gridsolve.regularize (matrix regularizer, engine card
    2026-12-05); edges / source / viewBox passthrough."""
    from .gridsolve import regularize
    grid = {}
    for n, entry in manual["grid"].items():
        if isinstance(entry, dict):
            c, r = entry.get("c"), entry.get("r")
            if entry.get("half"):
                c = float(c) + 0.5
        else:
            c, r = entry[0], entry[1]
        grid[n] = (float(c), float(r))
    pitch = manual.get("pitch")
    origin = manual.get("origin")
    pos, y, vb, _pitch = regularize(grid, widths, card_h,
                                    pitch=tuple(pitch) if pitch else None,
                                    origin=tuple(origin) if origin else None)
    out = {"nodes": {n: {"x": pos[n], "y": y[n]} for n in pos},
           "viewBox": manual.get("viewBox") or vb,
           "source": manual.get("source") or "grid-form manual layout",
           "edges": manual.get("edges"),
           "grid": manual["grid"]}
    if pitch:
        out["pitch"] = list(pitch)
    return out


def _manual_positions(nodes, widths, manual):
    """--from-layout: consume a manual layout (a layout.json-compatible subset), returns (pos, y, rows, meta).

    Manual coordinates are rounded and aligned to the 2px grid (matching the
    geometry self-check 6b caliber; snap effects are recorded honestly);
    card widths are recomputed from labels via textmetrics (same caliber as the
    automatic pipeline). The id set must match the graph exactly
    (missing/extra nodes -> ValueError, which the CLI turns into an honest error).
    """
    mn = manual.get("nodes") or {}
    if not isinstance(mn, dict) or not mn:
        raise ValueError("manual layout is missing nodes (node id -> x,y)")
    def _xy(entry):
        if isinstance(entry, dict):
            return entry.get("x"), entry.get("y")
        if isinstance(entry, (list, tuple)) and len(entry) >= 2:
            return entry[0], entry[1]
        raise ValueError(f"unrecognized manual layout node format: {entry!r}")
    missing = [v for v in nodes if v not in mn]
    extra = [v for v in mn if v not in set(nodes)]
    if missing or extra:
        raise ValueError(f"manual layout node set does not match the graph: missing {missing}, extra {extra}")
    pos, y, snapped = {}, {}, []
    for v in nodes:
        xv, yv = _xy(mn[v])
        try:
            xi, yi = int(round(float(xv))), int(round(float(yv)))
        except (TypeError, ValueError):
            raise ValueError(f"manual layout node {v} coordinates are not numeric: {xv!r},{yv!r}")
        if xi % 2 or yi % 2:
            snapped.append(v)
        pos[v] = xi - (xi % 2)      # align to the 2px grid (geometry self-check 6b caliber)
        y[v] = yi - (yi % 2)
    rows = [[v for v in nodes if y[v] == yy] for yy in sorted({y[v] for v in nodes})]
    meta = {"source": manual.get("source"),
            "manual_viewBox": manual.get("viewBox"),
            "snapped_to_2px": sorted(snapped)}
    return pos, y, rows, meta


def _straight_clear(pa, pb, nodes_px, a, b, clearance):
    """True when the open segment pa->pb keeps `clearance` px from every
    FOREIGN node box (a/b's own boxes are exempt -- the segment runs
    between their facing borders).  Gate for the short-arc replay
    downgrade: a short user arc is only downgraded to the straight line
    when the straight chord is actually clean; an obstructed chord keeps
    the user's arc (jacky's ladder: straight first, arc when straight is
    infeasible -- 2026-11-23 traffic verdicts 1+2)."""
    from .visibility import seg_rect_distance as _srd
    for v, (cx, cy, hw2, hh2) in nodes_px.items():
        if v in (a, b):
            continue
        if _srd(pa, pb, (cx, cy, hw2, hh2)) < clearance - 1e-6:
            return False
    return True


def _manual_edge_styles(manual, edges, wps=None):
    """--from-layout per-edge forced line styles (v0.7.7): {(a,b): style}.

    The export artifact of the demo-2d per-edge style cycle
    (auto/straight/arc/free). Validation mirrors _manual_waypoints: (a,b)
    must be a graph edge; style must be one of the four tokens; "auto"
    entries are dropped (engine default).

    "free" semantics (jacky ruling 2026-12-08, pa/et rounds): a free edge
    WITHOUT user waypoints delivers as a forced straight -- the router's
    free replan is not straight-preserving (pa adopt->potential bowed into
    its straight partner; et renew->curtail got an outward arc unlike the
    hand-drawn corner-to-corner diagonal), so the export's free token maps
    to "straight" here and the honest manual_fallback path still covers any
    gate breach -- INCLUDING the crossing-free admission (a free-derived
    straight that crosses any other delivered route falls back to the
    router's own collision-free form; see _manual_gate_fallback).
    Returns (styles, free_derived): the forced-style dict plus the set of
    (a, b) keys whose straight came from a free token.
    """
    out = {}
    free_derived = set()
    raw = manual.get("edges")
    if raw is None:
        return out, free_derived
    if not isinstance(raw, list):
        raise ValueError("manual layout edges must be a [{a,b,style}] list")
    eset = set(edges)
    for it in raw:
        if not isinstance(it, dict):
            raise ValueError(f"unrecognized manual layout edge entry: {it!r}")
        a, b = it.get("a"), it.get("b")
        if (a, b) not in eset:
            raise ValueError(f"manual layout styles reference an edge not in the graph: {a}->{b}")
        st = it.get("style")
        if st is None:
            continue
        if st not in ("auto", "straight", "arc", "free"):
            raise ValueError(f"unrecognized line style for edge {a}->{b}: {st!r}")
        if st in ("straight", "arc"):
            out[(a, b)] = st
        elif st == "free" and not (wps and (a, b) in wps):
            out[(a, b)] = "straight"
            free_derived.add((a, b))
    return out, free_derived


def _manual_arc_ctrls(manual, edges):
    """--from-layout final-form arc ctrl (export edges[].ctrl): {(a,b): [x,y]}.

    Only meaningful together with style "arc": the exported ctrl is the
    viewer's LIVE arc control point (already endpoint-translated to final
    form), so the replay uses it as-is instead of re-deriving a forced arc
    (the forced-arc family cannot clear an interposed box on a short chord
    that the baseline lens/adaptive arc clears). Validation mirrors
    _manual_edge_styles; entries without a valid [x, y] are dropped.
    Deterministic: same input, same output.
    """
    out = {}
    raw = manual.get("edges")
    if raw is None:
        return out
    if not isinstance(raw, list):
        raise ValueError("manual layout edges must be a [{a,b,style}] list")
    eset = set(edges)
    for it in raw:
        if not isinstance(it, dict):
            raise ValueError(f"unrecognized manual layout edge entry: {it!r}")
        a, b = it.get("a"), it.get("b")
        if (a, b) not in eset:
            raise ValueError(f"manual layout styles reference an edge not in the graph: {a}->{b}")
        if it.get("style") != "arc":
            continue
        ctrl = it.get("ctrl")
        if ctrl is None:
            continue
        if (not isinstance(ctrl, (list, tuple)) or len(ctrl) != 2
                or not all(isinstance(v, (int, float)) and math.isfinite(v)
                           for v in ctrl)):
            raise ValueError(f"ctrl of edge {a}->{b} must be an [x, y] pair of finite numbers")
        out[(a, b)] = [float(ctrl[0]), float(ctrl[1])]
    return out


def _rb_lane_designations(nodes_px, edges, manual_anchors, pitch):
    """R-B lane packing (jacky 2026-12-18, credit/climate anchor exports):
    auto-designate anchors for UNANNOTATED same-column edges whose px span
    >= 3*pitch, per column, by descending span:

      rank 0 (longest) -> corner lane, on the column's outer side
        (leftmost column: sw->nw ; rightmost: se->ne -- mirror symmetry)
      rank 1           -> inner golden lane (west: s-g2/n-g1 ; east: s-g1/n-g2)
      rank >= 2        -> mid lane (s/n)

    Upward edges flip the pair (n-side departure, s-side arrival).
    User-annotated edges and middle columns are not touched.  Pure
    structure over nodes_px; deterministic."""
    if not nodes_px:
        return {}, {}
    colxs = sorted({round(A[0]) for A in nodes_px.values()})
    if len(colxs) < 2:
        return {}, {}
    left, right = colxs[0], colxs[-1]
    thr = 3.0 * max(pitch, 60.0)
    annotated = set(manual_anchors.keys())
    cols = {}
    for a, b in edges:
        if (a, b) in annotated or (b, a) in annotated:
            continue
        A, B = nodes_px.get(a), nodes_px.get(b)
        if not A or not B:
            continue
        if abs(A[0] - B[0]) > 1.0:
            continue                          # not same column
        span = abs(B[1] - A[1])
        cx = round(A[0])
        cols.setdefault(cx, []).append((span, a, b))
    out = {}
    styles = {}
    for cx, group in sorted(cols.items()):
        if cx not in (left, right):
            continue                          # middle columns: defer
        east = (cx == right)
        # long spans (>= thr) take the outer lanes by descending span:
        # rank 0 = corner (hugs the board edge, left/right mirror),
        # rank 1 = inner golden; everything shorter rides MID (short
        # hops are cleanest straight down the border midpoint).
        longs = sorted((t for t in group if t[0] >= thr),
                       key=lambda t: (-t[0], t[1], t[2]))
        taken = set()
        for rank, (span, a, b) in enumerate(longs):
            A, B = nodes_px[a], nodes_px[b]
            down = B[1] > A[1]
            if rank == 0:
                pair = ("se", "ne") if east else ("sw", "nw")
            elif rank == 1:
                pair = ("s-g1", "n-g2") if east else ("s-g2", "n-g1")
            else:
                pair = ("s", "n")
            src, dst = pair if down else (pair[1], pair[0])
            out[(a, b)] = {"src": src, "dst": dst}
            taken.add(a)
            taken.add(b)
            # jacky line-type rule: same-column long lanes ride as arcs
            # (corner + inner-golden lanes bow away from the mid bus --
            # measured: straight golden lane ran 10px from the MID bus,
            # clearance 9.6 < 16, and the fallback cascade re-bent
            # rate->credit; the arc's west bow clears the corridor).
            if rank <= 1:
                styles[(a, b)] = "arc"
        for span, a, b in group:
            if a in taken or b in taken:
                continue
            A, B = nodes_px[a], nodes_px[b]
            down = B[1] > A[1]
            src, dst = ("s", "n") if down else ("n", "s")
            out[(a, b)] = {"src": src, "dst": dst}
    return out, styles


def _rb_lane_entries(grid, edges, nodes_px, pitch):
    """R-B lane packing -- manual["edges"] entry generator (the
    pre-delivery transform consumed by _manual_anchors / _manual_edge_styles
    / _manual_arc_ctrls, i.e. the proven user-designation path).  Rule set
    (jacky 2026-12-18 interactive designs, credit BEST + climate BEST):

      same-column edges on the leftmost/rightmost columns, by descending
      span: rank 0 = corner anchors + arc (ctrl offset 188 from the chord,
      apex hugs the board edge), rank 1 = inner golden anchors + arc
      (ctrl offset 222 -> apex 17px further in than the corner lane, so
      parallel arcs never merge mid-span), shorter hops = MID/MID straight.
      Mirror between left (sw/nw, s-g2/n-g1) and right (se/ne, s-g1/n-g2)
      columns.  Only USER-designated edges (already in manual["edges"])
      block; T1-derived anchors are what the rules replace."""
    from .anchors import standard_anchors as _std_anchors

    pos = {}
    for v, cell in grid.items():
        try:
            cc, rr = float(cell[0]), float(cell[1])
        except (TypeError, ValueError, IndexError):
            return []
        if abs(cc - round(cc)) > 1e-6 or abs(rr - round(rr)) > 1e-6:
            continue
        pos[v] = (int(round(cc)), int(round(rr)))
    adj = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    colxs = sorted({A[0] for A in nodes_px.values()})
    if len(colxs) < 2:
        return []
    left, right = colxs[0], colxs[-1]
    thr = 3.0 * max(pitch, 60.0)
    cols = {}
    rows = {}
    diag = {}
    for a, b in edges:
        if a not in pos or b not in pos or a not in nodes_px or b not in nodes_px:
            continue
        A, B = nodes_px[a], nodes_px[b]
        dx, dy = B[0] - A[0], B[1] - A[1]
        if abs(dx) <= 1.0:
            # same column
            cx = round(A[0])
            cols.setdefault(cx, []).append((abs(dy), a, b))
        elif abs(dy) <= 1.0:
            # same row (horizontal): E/W mid pairs, fan separates multiples
            ry = round(A[1])
            rows.setdefault(ry, []).append((abs(dx), a, b))
        elif abs(dx) > 1.0 and abs(dy) > 1.0:
            # diagonal travel (cross-column): rank by span desc per column
            diag.setdefault(round(A[0]), []).append(
                (abs(dy), abs(dx), a, b))
    # mutual pairs (jacky rule 3, climate r2: temp/ice, clean/tech,
    # damage/adapt -- 6/6 samples): both directions present -> symmetric
    # golden lanes, forward rides the g2 side, reverse the g1 side
    # (vertical pair: forward s-g2->n-g1 / reverse n-g2->s-g1;
    #  horizontal pair: forward e-g2->w-g1 / reverse w-g2->e-g1).
    eset = set(edges)
    mutual = {}
    for a, b in edges:
        if (b, a) not in eset or (b, a) in mutual:
            continue
        if a not in pos or b not in pos:
            continue
        ca, ra = pos[a]                  # pos entries are (col, row)
        cb, rb = pos[b]
        if ca == cb:
            mutual[(a, b)] = ("s-g2", "n-g1") if ra < rb else ("n-g2", "s-g1")
            mutual[(b, a)] = ("n-g2", "s-g1") if ra < rb else ("s-g2", "n-g1")
        elif ra == rb:
            mutual[(a, b)] = ("e-g2", "w-g1") if ca < cb else ("w-g2", "e-g1")
            mutual[(b, a)] = ("w-g2", "e-g1") if ca < cb else ("e-g2", "w-g1")
    claims = {}      # node -> set of anchor ids claimed by lane entries

    def _claim(node, aid):
        claims.setdefault(node, set()).add(aid)

    out = []
    for (a, b), (src, dst) in sorted(mutual.items()):
        out.append({"a": a, "b": b, "style": "auto", "_sp": 0.0,
                    "anchors": {"src": src, "dst": dst}})
        _claim(a, src)
        _claim(b, dst)
    for cx, group in sorted(cols.items()):
        if cx not in (left, right):
            continue
        east = (cx == right)
        group = [t for t in group
                 if (t[1], t[2]) not in mutual
                 and (t[2], t[1]) not in mutual]
        group.sort(key=lambda t: (-t[0], t[1], t[2]))
        for rank, (span, a, b) in enumerate(group):
            A, B = nodes_px[a], nodes_px[b]
            down = B[1] > A[1]
            # corridor-blocked SHORT hop (climate: temp->perma under
            # ice, temp->damage over adapt): a straight golden/MID lane
            # cannot pass an occupant -- swing the outside corner pair.
            # Lane-class arcs (span >= 3*pitch: credit->invest bows
            # around gdp/rate) survive blocking -- they leave the column
            if rank >= 1 and span <= 2.0 * max(pitch, 60.0):
                ra_, rb_ = pos[a][1], pos[b][1]
                blocked = any(row != a and row != b
                              for row, (c, r) in pos.items()
                              if c == pos[a][0]
                              and min(ra_, rb_) < r < max(ra_, rb_))
                if blocked:
                    pair = ("se", "ne") if east else ("sw", "nw")
                    src, dst = pair if down else (pair[1], pair[0])
                    ent = {"a": a, "b": b, "style": "auto", "_sp": span,
                           "anchors": {"src": src, "dst": dst}}
                    out.append(ent)
                    _claim(a, src)
                    _claim(b, dst)
                    continue
            if rank == 0:
                pair = ("se", "ne") if east else ("sw", "nw")
                off = 188.0
            elif rank == 1:
                pair = ("s-g1", "n-g2") if east else ("s-g2", "n-g1")
                off = 222.0
            else:
                pair = ("s", "n")
                off = 0.0
            src, dst = pair if down else (pair[1], pair[0])
            ent = {"a": a, "b": b, "style": "auto", "_sp": span,
                   "anchors": {"src": src, "dst": dst}}
            if off:
                def _ax(node, aid_):
                    x, y, w, h = node
                    for pid, px, py in _std_anchors(x, y, w / 2.0, h / 2.0):
                        if pid == aid_:
                            return px
                    return x
                ya = A[1] + (B[1] - A[1]) / 2.0
                mx = (_ax(A, src) + _ax(B, dst)) / 2.0
                sign = 1.0 if east else -1.0
                ent["style"] = "arc"
                ent["ctrl"] = [round(mx + sign * off, 1), round(ya, 1)]
            out.append(ent)
            _claim(a, src)
            _claim(b, dst)
    # same-row horizontal edges: departure E/W mid toward the target,
    # arrival at the target's facing-face mid (fan_spread separates
    # multi-line faces into goldens at delivery time).  Only edges NOT
    # already designated above (their lanes own these faces).
    for ry, group in sorted(rows.items()):
        group.sort(key=lambda t: (-t[0], t[1], t[2]))
        for hsp, a, b in group:
            if (a, b) in mutual or (b, a) in mutual:
                continue
            A, B = nodes_px[a], nodes_px[b]
            right = B[0] > A[0]
            src, dst = ("e", "w") if right else ("w", "e")
            out.append({"a": a, "b": b, "style": "auto", "_sp": hsp,
                        "anchors": {"src": src, "dst": dst}})
            _claim(a, src)
            _claim(b, dst)
    # diagonal long spans: departure from the along-travel face golden
    # (biased toward the target side) + arrival at the source-facing
    # corner of the target (jacky: credit->asset n-g2/sw,
    # gdp->profit ne/sw).  One per source column, longest first.
    for cx0, group in sorted(diag.items()):
        group.sort(key=lambda t: (-(t[0] + t[1]), t[2], t[3]))
        for rank, (vsp, hsp, a, b) in enumerate(group[:2]):
            if (a, b) in mutual or (b, a) in mutual:
                continue
            A, B = nodes_px[a], nodes_px[b]
            up = B[1] < A[1]
            right = B[0] > A[0]
            # vertical-dominant diagonal (ratio >= 1.5): the departure
            # face golden biased toward the target side rides the travel
            # direction (credit->asset ratio 1.97 -> n-g2, jacky).
            # horizontal-dominant (ratio >= 2 the other way): the line
            # rides the horizontal travel face (credit->lever e->w,
            # jacky).  Near-square: plain MID departure, corner arrival.
            vertical_dominant = vsp >= 1.5 * max(hsp, 60.0)
            horizontal_dominant = hsp >= 2.0 * max(vsp, 60.0)
            # up-travel arrival (climate co2->temp s-g2, jacky): the
            # source-facing south face biased golden WHEN that face
            # already hosts a golden lane claim; plain corner otherwise
            # (credit asset->conf / gdp->profit corners preserved -- their
            # arrival faces host MIDs or nothing, never goldens)
            up_golden_arrival = (up and vsp > hsp
                                 and any(a_.startswith("s-g")
                                         for a_ in claims.get(b, ())))
            if up and right:
                dst = "w" if horizontal_dominant else (
                    "s-g2" if up_golden_arrival else "sw")
                src = ("n-g2" if vertical_dominant else
                       ("e" if horizontal_dominant else "n"))
            elif up:                      # up-left: mirror of up-right
                dst = "e" if horizontal_dominant else (
                    "s-g1" if up_golden_arrival else "se")
                src = ("n-g1" if vertical_dominant else
                       ("w" if horizontal_dominant else "n"))
            elif right:                   # down-right: mirror of up-left
                dst = "w" if horizontal_dominant else "nw"
                src = ("s-g1" if vertical_dominant else
                       ("e" if horizontal_dominant else "s"))
            else:                         # down-left: flip of up-right
                # short down-left arrival rides the target's north MID
                # when free (climate temp->ocean n, fossil->emission n);
                # claimed north -> natural corner (credit collat->credit
                # keeps ne -> rotation)
                dst = "ne"
                if (hsp <= 2.0 * max(pitch, 60.0) and vsp < hsp
                        and vsp <= 2.0 * max(pitch, 60.0)):
                    nface = [x for x in claims.get(b, ())
                             if x in ("n", "n-g1", "n-g2")]
                    if not nface:
                        dst = "n"
                # graze swing: an occupant directly below the source
                # (climate fossil->emission over energy) pushes the
                # departure to the swing-side corner
                src = ("s-g2" if vertical_dominant else
                       ("w" if horizontal_dominant else "s"))
                if src == "s" and (pos[a][0], pos[a][1] + 1) in \
                        {(v[0], v[1]) for k, v in pos.items() if k not in (a, b)}:
                    src = "sw"
                    dst = "n" if dst == "ne" else dst
            out.append({"a": a, "b": b, "style": "auto", "_sp": vsp + hsp,
                        "anchors": {"src": src, "dst": dst}})
            _claim(a, src)
            _claim(b, dst)
    # face-full departure promotion (climate temp->ocean: temp's south
    # face is fully claimed by the mutual goldens -> the MID departure
    # promotes to the direction-biased corner)
    _face_slots = {"n": ("n", "n-g1", "n-g2"), "e": ("e", "e-g1", "e-g2"),
                   "s": ("s", "s-g1", "s-g2"), "w": ("w", "w-g1", "w-g2")}
    for ent in out:
        src = ent["anchors"]["src"]
        if src not in ("n", "e", "s", "w"):
            continue
        node = ent["a"]
        # face-full = two OTHER claims on this face (one golden + own
        # MID is jacky's MID+golden coexistence, not fullness)
        others = claims.get(node, set()) - {src}
        if sum(1 for x in others if x in _face_slots[src]) >= 2:
            A, B = nodes_px[ent["a"]], nodes_px[ent["b"]]
            dx, dy = B[0] - A[0], B[1] - A[1]
            if src == "s":
                want = "sw" if dx < 0 else "se"
            elif src == "n":
                want = "nw" if dx < 0 else "ne"
            elif src == "w":
                want = "sw" if dy > 0 else "nw"
            else:
                want = "se" if dy > 0 else "ne"
            ent["anchors"]["src"] = want
    out = _rb_lane_refine(out, nodes_px, pitch)
    for ent in out:
        ent.pop("_sp", None)
    return out


# clockwise ring of the 16 standard anchors (screen coords, y down):
# down the east face, under the south, up the west, over the north.
_RB_RING = ["ne", "e-g1", "e", "e-g2", "se", "s-g1", "s", "s-g2",
            "sw", "w-g1", "w", "w-g2", "nw", "n-g1", "n", "n-g2"]


def _rb_lane_refine(entries, nodes_px, pitch):
    """Round-5 anchor-refinement passes over the lane entries (jacky's
    r2 design, reverse-engineered from rb-acceptance-credit.json).  Fixed
    order -- each pass sees the previous pass's occupancy:

      R5-2 horizontal-dominant diagonals ride the travel face with a
          facing-face MID arrival (credit->lever e->w, ratio 3.0) --
          applied inline in the diagonal branch above
      R5-1 shared-face golden: a face hosting 2+ MID anchors upgrades
          them to the free golden slots in geometry order
          (credit's e face: lever upper -> e-g1, regul lower -> e-g2;
          credit's n face stays n-g1/n-g2/n -- no free golden, the
          straight bus keeps MID)
      R5-3 arrival rotation: two arrivals into the same corner rotate
          the later (shorter) one clockwise to the first free face
          slot, skipping corners and full faces; its MID departure then
          takes the direction-biased golden of the travel face
          (collat->credit: ne taken by risk->credit -> s-g1; departure
          s-g2, west bias for the down-left travel)
    """
    face_of = {"n": "n", "e": "e", "s": "s", "w": "w",
               "n-g1": "n", "n-g2": "n", "e-g1": "e", "e-g2": "e",
               "s-g1": "s", "s-g2": "s", "w-g1": "w", "w-g2": "w"}
    mids = ("n", "e", "s", "w")
    claims = {}      # node -> set of claimed anchor ids

    def _claim(node, aid):
        claims.setdefault(node, set()).add(aid)

    for ent in entries:
        _claim(ent["a"], ent["anchors"]["src"])
        _claim(ent["b"], ent["anchors"]["dst"])

    def _face_full(node, f):
        return sum(1 for a in claims.get(node, ())
                   if face_of.get(a) == f) >= 2

    # ---- R5-1: shared-face golden upgrades (run twice: before R5-3 as
    # the primary upgrade pass, and again after it -- rotations create
    # golden claims that can complete a face for a waiting MID, climate
    # co2->temp src n -> n-g2 once forest->co2 rotated to n-g1) --------
    g_order = {"n": ("n-g1", "n-g2"),     # g1 = west slot
               "s": ("s-g2", "s-g1"),     # g1 = east slot
               "e": ("e-g1", "e-g2"),     # g1 = north slot
               "w": ("w-g2", "w-g1")}     # g1 = north slot

    def _shared_face_golden():
        claims = {}
        for ent in entries:
            claims.setdefault(ent["a"], set()).add(ent["anchors"]["src"])
            claims.setdefault(ent["b"], set()).add(ent["anchors"]["dst"])
        faces = {}
        for ent in entries:
            for ek in ("src", "dst"):
                f = face_of.get(ent["anchors"][ek])
                if f:
                    node = ent["a"] if ek == "src" else ent["b"]
                    faces.setdefault((node, f), []).append((ent, ek))
        hop = 2.0 * max(pitch, 60.0)
        for (node, f), members in sorted(faces.items()):
            if len(members) < 2:
                continue
            # short hops keep their MID even when a lane golden shares
            # the face (jacky: credit->invest arrives s-g2 while
            # invest->gdp departs s MID -- MID+golden coexistence);
            # only substantial lines (span >= 2*pitch) upgrade
            upgrades = [(e, k) for e, k in members
                        if e["anchors"][k] in mids
                        and e.get("_sp", 0.0) >= hop]
            if not upgrades:
                continue
            free = [g for g in g_order[f] if g not in claims.get(node, ())]
            if not free:
                continue

            def other(e, _node=node):
                p = nodes_px.get(e["b"] if e["a"] == _node else e["a"],
                                 (0.0, 0.0, 0.0, 0.0))
                return (p[0], p[1])

            if f in ("n", "s"):
                upgrades.sort(key=lambda m: other(m[0])[0])  # west first
            else:
                upgrades.sort(key=lambda m: other(m[0])[1])  # north first
            for e, k in upgrades:
                if not free:
                    break
                e["anchors"][k] = free.pop(0)

    _shared_face_golden()

    # ---- R5-3: corner-arrival rotation ---------------------------------
    claims = {}          # rebuild: R5-1 upgraded anchors in place
    for ent in entries:
        _claim(ent["a"], ent["anchors"]["src"])
        _claim(ent["b"], ent["anchors"]["dst"])
    arrivals = {}
    for ent in entries:
        arrivals.setdefault((ent["b"], ent["anchors"]["dst"]), []).append(ent)
    for (node, aid), group in sorted(arrivals.items()):
        if len(group) < 2 or aid not in ("ne", "se", "sw", "nw"):
            continue
        group.sort(key=lambda e: (-e.get("_sp", 0.0), e["a"], e["b"]))
        for e in group[1:]:
            start = _RB_RING.index(aid)
            rotated = 0
            for step in range(1, len(_RB_RING)):
                cand = _RB_RING[(start + step) % len(_RB_RING)]
                if cand in ("ne", "se", "sw", "nw"):
                    continue              # rotate onto face slots only
                f = face_of[cand]
                if _face_full(node, f):
                    continue              # face already hosts two lines
                e["anchors"]["dst"] = cand
                claims.setdefault(node, set()).add(cand)
                rotated = step
                break
            # departure: MID -> direction-biased golden of its face,
            # but only for a FAR rotation (collat->credit wrapped 5 ring
            # steps to s-g1 and takes the golden bias; forest->co2 moved
            # 1 step to the adjacent n-g1 and keeps its MID departure)
            if rotated < 3:
                continue
            A, B = nodes_px.get(e["a"]), nodes_px.get(e["b"])
            if not A or not B:
                continue
            src = e["anchors"]["src"]
            if src not in mids or e.get("_sp", 0.0) < 2.0 * max(pitch, 60.0):
                continue
            dx, dy = B[0] - A[0], B[1] - A[1]
            if src == "n":
                want = "n-g1" if dx < 0 else "n-g2"
            elif src == "s":
                want = "s-g2" if dx < 0 else "s-g1"
            elif src == "w":
                want = "w-g2" if dy < 0 else "w-g1"
            else:
                want = "e-g1" if dy < 0 else "e-g2"
            if (want not in claims.get(e["a"], ())
                    and not _face_full(e["a"], face_of[want])):
                e["anchors"]["src"] = want
                _claim(e["a"], want)
    # ---- R5-1 (second pass): R5-3 rotations create new golden claims
    # (forest->co2 nw -> n-g1) that can complete a shared face for a MID
    # still waiting on it (climate co2->temp src n -> n-g2, jacky)
    _shared_face_golden()
    return entries


def _manual_anchors(manual, edges):
    """--from-layout per-edge user anchor designations (T1): {(a,b): sel}.

    sel = {"src": aid | (absent), "dst": aid | (absent)} — the export
    artifact of the demo-2d endpoint drag / anchor click (edges[].anchors,
    viewer userAnchored semantics). Validation mirrors _manual_waypoints:
    (a,b) must be a graph edge and every anchor id must be in
    anchors.ANCHOR_IDS; entries with neither src nor dst are dropped.
    Deterministic: same input, same output.
    """
    out = {}
    raw = manual.get("edges")
    if raw is None:
        return out
    if not isinstance(raw, list):
        raise ValueError("manual layout edges must be a [{a,b,anchors}] list")
    eset = set(edges)
    for it in raw:
        if not isinstance(it, dict):
            raise ValueError(f"unrecognized manual layout edge entry: {it!r}")
        a, b = it.get("a"), it.get("b")
        if (a, b) not in eset:
            raise ValueError(f"manual layout anchors reference an edge not in the graph: {a}->{b}")
        anc = it.get("anchors")
        if anc is None:
            continue
        if not isinstance(anc, dict):
            raise ValueError(f"anchors of edge {a}->{b} must be an object {{src, dst}}")
        sel = {}
        for end_key in ("src", "dst"):
            aid = anc.get(end_key)
            if aid is None:
                continue
            if aid not in ANCHOR_IDS:
                raise ValueError(f"unknown anchor id for edge {a}->{b} ({end_key}): {aid!r}")
            sel[end_key] = aid
        if sel:
            out[(a, b)] = sel
    return out


# Manual-mode mutual-pair separation floor: same caliber as geometry check 12 /
# metrics mutual_pairs_separated (a lens pair closer than this reads as merged).
MANUAL_PAIR_SEP_MIN = 4.0


# stdraw20 priority model (jacky 2026-11-22): readability first -- a line
# must not cross or occlude; a user's anchor/shape choice is a constraint
# at its own layer and is relaxed only when no readable variant exists.
MANUAL_ARC_NEAR_THR = 12.0     # px: two lines running parallel closer than
                               # this read as "hugging" (jacky: arcs too near)
MANUAL_ARC_NEAR_SPAN = 16.0    # px: hugging run length that counts
MANUAL_ARC_KS = tuple(round(0.10 + 0.02 * s, 2) for s in range(46))
                               # bow/chord ladder 0.10..1.00, step 0.02: the
                               # readable window can be narrow (measured on
                               # traffic: k=0.30 hugs the neighbouring arc
                               # for 36px, k=0.33 is clear).  Per anchor
                               # pair and side the sweep stops at the first
                               # clean non-hugging bow, so the finer ladder
                               # costs nothing in the common case.
MANUAL_ARC_GUARD = 0.05        # px / deg: a candidate sitting ON a gate
                               # boundary is rejected.  Measured: a bow whose
                               # sample lay exactly on the 1px-inflated own
                               # box border passed the pre-shift check and
                               # was flagged by the post-shift certificate
                               # (the two differ by float noise only).


def _arc_readable(nodes_px, edges, routes, i, pts, clearance, canvas=None,
                  prepared=None, hug_always=False):
    """Readability accounting (the top tier) for ONE candidate polyline of
    edge i against the canvas, in the certificate's own calibers:

      press       own-box body intrusion (1px margin, 6px attachment zone
                  exempt); foreign-box clearance >= clearance px
      crossings   strict intersections with EVERY other edge, fan pairs
                  INCLUDED (the certificate's visual_crossings caliber --
                  the router caliber exempts fan pairs, the picture does
                  not)
      angle       arrival angle >= ANCHOR_MIN_DEG at both ends
      hug         the longest run the candidate stays within
                  MANUAL_ARC_NEAR_THR of another line (near-parallel
                  hugging: not a crossing, but two lines the eye cannot
                  separate)

    `canvas` (optional): the routes of the OTHER edges to measure against
    -- pass their delivered-state geometry when `routes` still holds raw
    pre-repair routes (see _manual_arc_repair).  A candidate sits ON a gate
    boundary is rejected (MANUAL_ARC_GUARD).

    `prepared` (optional): {j: (segments, seg_grid)} per other edge --
    segment lists and exact acceleration grids built ONCE by the caller
    when sweeping many candidates against a fixed canvas (12-15 perf fix:
    the 71-minute replay spent 99.9% rebuilding these per candidate).
    Values are bit-identical to the unprepared path (the grid invariant is
    documented on build_seg_grid).

    `hug_always` (optional): compute the hug scan even when an earlier
    gate already failed.  Record-producing callers (the `before` snapshot)
    pass True; sweep callers leave False -- they discard info on gate
    failure, so the hug scan (90% of the old cost) is skipped there.

    Returns (ok, info).  Deterministic; pure (routes are only read).
    """
    from .metrics import _anchor_tangent_angle, _coincidence_span
    from .routing import (ANCHOR_MIN_DEG, PRESS_MARGIN, build_seg_grid,
                          dist_point_rect, sample_polyline, seg_cross,
                          span_one_way_segs_grid)
    a, b = edges[i]
    dense = sample_polyline([(float(p[0]), float(p[1])) for p in pts])
    worst = None
    for v, (cx, cy, w, h) in nodes_px.items():
        if v in (a, b):
            continue
        for (px, py) in dense:
            dd = dist_point_rect(px, py, cx, cy, w / 2.0, h / 2.0)
            if worst is None or dd < worst:
                worst = dd
    q0, q1 = pts[0], pts[-1]
    press = 0
    for v in (a, b):
        cx, cy, w, h = nodes_px[v]
        for (px, py) in dense[1:-1]:
            if ((px - q0[0]) ** 2 + (py - q0[1]) ** 2 <= 36.0 or
                    (px - q1[0]) ** 2 + (py - q1[1]) ** 2 <= 36.0):
                continue
            if dist_point_rect(px, py, cx, cy, w / 2.0 + PRESS_MARGIN,
                               h / 2.0 + PRESS_MARGIN) <= MANUAL_ARC_GUARD:
                press += 1
                break
    if press and not hug_always:
        # sweep fast-fail (12-15 perf fix): the sweep caller discards info
        # on a failed gate, so the cross+hug scans (~90% of sweep cost,
        # 1.4e9 _pt_seg_dist calls in the 71-minute profile) are skipped.
        # Record callers pass hug_always=True and take the full path --
        # their records stay byte-identical.
        return False, {"press": press, "cross": None, "clear": None,
                       "angles": [], "hug": 0.0}
    # other edges as they will be DELIVERED.  `canvas` is the probe canvas
    # (the other routes after a trial run of the repair chain); without it
    # the raw pre-chain routes are used -- measured: raw detours of column
    # edges "crossed" every right-side candidate and the repair gave up on
    # 34 readable arcs that exist on the delivered canvas.
    others = routes if canvas is None else canvas
    cross = None
    s1 = list(zip(pts[:-1], pts[1:]))
    for j, r2 in others.items():
        if j == i:
            continue
        if prepared is not None and j in prepared:
            s2 = prepared[j][0]        # cached segments (constant canvas)
        else:
            s2 = list(zip(r2["points"][:-1], r2["points"][1:]))
        hit = False
        for u1 in s1:
            for u2 in s2:
                if seg_cross(u1[0], u1[1], u2[0], u2[1]):
                    hit = True
                    break
            if hit:
                break
        if hit:
            cross = j
            break
    angles = []
    for v, p_anch, p_next in ((a, dense[0], dense[1]),
                              (b, dense[-1], dense[-2])):
        dx, dy = p_next[0] - p_anch[0], p_next[1] - p_anch[1]
        n = math.hypot(dx, dy)
        if n < 1e-9:
            angles.append(0.0)
            continue
        cx, cy, w, h = nodes_px[v]
        angles.append(_anchor_tangent_angle(
            {"x": cx, "y": cy, "w": w, "h": h}, p_anch, (dx / n, dy / n)))
    own4 = sample_polyline([(float(p[0]), float(p[1])) for p in pts], step=4)
    if prepared is not None:
        # exact acceleration grids for BOTH directions of _coincidence_span's
        # max(span(own->other), span(other->own)) -- bit-identical membership
        # accounting (see build_seg_grid's invariant).  dir 1 queries own4's
        # samples against the CACHED per-other-edge grid; dir 2 queries the
        # other edge's points against a per-candidate grid over own4's own
        # segments (rebuilt here: own4 is the side that varies).
        own4_segs = list(zip(own4[:-1], own4[1:]))
        own4_grid = build_seg_grid(own4_segs)
        hugs = []
        for j, r2 in others.items():
            if j == i:
                continue
            segs_j, grid_j = prepared[j]
            d1 = span_one_way_segs_grid(own4, segs_j, grid_j, 4,
                                        MANUAL_ARC_NEAR_THR)
            d2 = span_one_way_segs_grid(r2["points"], own4_segs, own4_grid,
                                        4, MANUAL_ARC_NEAR_THR)
            hugs.append(max(d1, d2))
    else:
        hugs = [_coincidence_span(own4, r2["points"], 4, MANUAL_ARC_NEAR_THR)
                for j, r2 in others.items() if j != i]
    hug = max(hugs) if hugs else 0.0
    ok = (press == 0 and cross is None and worst is not None
          and worst >= clearance + MANUAL_ARC_GUARD
          and min(angles) >= ANCHOR_MIN_DEG + MANUAL_ARC_GUARD)
    return ok, {"press": press, "cross": cross,
                "clear": None if worst is None else round(worst, 1),
                "angles": [round(x, 1) for x in angles],
                "hug": round(hug, 1)}


def _manual_arc_repair(nodes_px, edges, routes, manual_styles, manual_anchors,
                       clearance, canvas=None):
    """Manual-assist, priority model in action: BEFORE the gate fallback may
    replace a USER arc with the engine's own route, look for a readable
    variant of the user's own arc.  Covers every user arc -- with or without
    designated anchors (a viewer-bent arc carries only a control point).

    Measured (jacky 2026-11-22, traffic): his roads->congest se->ne arc came
    back as a vg detour crossing congest->cost.  Cause: the replay kept a
    translated control point whose bow was too small, the arc grazed the
    neighbouring box, failed the clearance gate, and the fallback -- which
    checks press/clearance but NOT crossings -- swapped in a detour that
    crosses.  His anchors were right; only the bow was wrong (a clean bow
    exists at k=0.40: zero crossings, zero line-hugging).

    Stage 1 keeps the endpoints and sweeps the bow (both sides, ascending
    curvature): a designated anchor stays, an undesignated end moves to the
    standard anchor nearest its current point (the certificate's anchor
    caliber).  Stage 2 runs only when stage 1 finds nothing and relaxes the
    anchors to any standard pair.  A candidate is accepted only if it passes
    every readability gate against the current canvas; among clean candidates
    no-hugging first, then the least bow (line quality outranks anchor
    fidelity, which only breaks ties).  Arcs that are already readable are
    never touched (byte-stable).

    Returns {edge_index: record} for repaired edges -- and, for arcs with
    no readable variant, a record saying so (a residual is never
    disguised).
    """
    from .routing import quad_points, build_seg_grid
    out = {}
    # 12-15 perf fix: the sweep canvas is FIXED for the whole repair, so
    # every other edge's segment list + exact acceleration grid is built
    # ONCE here instead of per candidate (the 71-minute profile: 116,708
    # candidates x ~25 others rebuilding both from scratch -- 99.9% of
    # wall time).  Values bit-identical; see _arc_readable.
    _canvas_src = canvas if canvas is not None else routes
    prepared = {}
    for j, r2 in _canvas_src.items():
        _s2 = list(zip(r2["points"][:-1], r2["points"][1:]))
        prepared[j] = (_s2, build_seg_grid(_s2))
    for i, (a, b) in enumerate(edges):
        sel = manual_anchors.get((a, b)) or {}
        r = routes.get(i)
        if r is None or r.get("kind") != "arc":
            continue
        if not sel and manual_styles.get((a, b)) != "arc":
            continue            # an engine arc, not a user's: not ours to touch
        pts = r["points"]
        ok, before = _arc_readable(nodes_px, edges, routes, i, pts, clearance,
                                   canvas, hug_always=True)
        if ok:
            continue
        anc = {}
        for v in (a, b):
            cx, cy, w, h = nodes_px[v]
            anc[v] = {p[0]: (p[1], p[2])
                      for p in _standard_anchors(cx, cy, w / 2.0, h / 2.0)}

        def _nearest_aid(v, p):
            best = None
            for aid in sorted(anc[v]):
                xy = anc[v][aid]
                d = math.hypot(xy[0] - p[0], xy[1] - p[1])
                if best is None or d < best[0]:
                    best = (d, aid)
            return best[1]

        des_a, des_b = sel.get("src"), sel.get("dst")
        id_a = des_a or _nearest_aid(a, pts[0])
        id_b = des_b or _nearest_aid(b, pts[-1])
        stage1 = [((id_a, anc[a][id_a]), (id_b, anc[b][id_b]))]
        stage2 = [((ida, pa), (idb, pb)) for ida, pa in anc[a].items()
                  for idb, pb in anc[b].items()]
        placed = None
        # An exported control point fixes the SIDE of the bow too: among
        # equally clean, equally bent candidates the user's side wins.
        user_side = None
        uc = r.get("ctrl")
        if uc:
            p0, p1 = pts[0], pts[-1]
            cr = ((p1[0] - p0[0]) * (uc[1] - (p0[1] + p1[1]) / 2.0)
                  - (p1[1] - p0[1]) * (uc[0] - (p0[0] + p1[0]) / 2.0))
            user_side = 1 if cr > 0 else -1
        for stage, pairs in ((1, stage1), (2, stage2)):
            clean = []
            for (ida, pa), (idb, pb) in pairs:
                d = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
                if d < 40.0:
                    continue
                ux, uy = -(pb[1] - pa[1]) / d, (pb[0] - pa[0]) / d
                mx, my = (pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0
                n = max(len(pts) - 1, 2)
                for side in (1, -1):
                    # best clean candidate of THIS pair and side: no hugging
                    # first, then the least bow.  The ladder ascends, so the
                    # first clean non-hugging bow cannot be beaten here --
                    # stop as soon as it appears.
                    best_ps = None
                    for k in MANUAL_ARC_KS:
                        ctrl = [mx + ux * k * d * side,
                                my + uy * k * d * side]
                        cand = [[float(x), float(y)]
                                for x, y in quad_points(pa, ctrl, pb, n)]
                        ok2, info = _arc_readable(nodes_px, edges, routes,
                                                  i, cand, clearance, canvas,
                                                  prepared=prepared)
                        if not ok2:
                            continue
                        key = (1 if info["hug"] >= MANUAL_ARC_NEAR_SPAN
                               else 0, k * d / 2.0,
                               0 if user_side in (None, side) else 1,
                               info["hug"])
                        if best_ps is None or key < best_ps[0]:
                            best_ps = (key, ida, idb, cand, ctrl, info)
                        if key[0] == 0:
                            break
                    if best_ps is not None:
                        clean.append(best_ps)
            if clean:
                clean.sort(key=lambda c: c[0])
                placed = clean[0]
                break
        # the user's ask travels with the record (same honesty as the
        # fallback record: what was requested, what was served instead)
        asked = {"a": a, "b": b, "user_style": "arc",
                 "user_ctrl": None if uc is None else [float(uc[0]), float(uc[1])],
                 "user_anchors": [des_a, des_b]}
        if placed is None:
            out[i] = dict(asked, repaired=False, before=before)
            continue
        _key, ida, idb, cand, ctrl, info = placed
        r["points"] = cand
        r["ctrl"] = [float(ctrl[0]), float(ctrl[1])]
        r["ctrl_final"] = True
        ua = r.setdefault("ua_ends", {})
        if ida is not None:
            ua[0] = ida
        if idb is not None:
            ua[1] = idb
        out[i] = dict(asked, repaired=True, stage=stage,
                      bow_px=round(_key[1], 1), anchors=[ida, idb],
                      after=info, before=before)
    return out


def _manual_arc_promotion(nodes_px, edges, routes, manual_styles,
                          manual_anchors, manual_wps, clearance,
                          canvas=None):
    """Manual-mode J3 ladder completion (jacky 2026-11-23 verdicts 2/4/5):
    when the ENGINE detours an unstyled edge around blocked boxes it
    currently reaches for the polyline family (vg / poly lanes).  The
    priority model orders the line tier straight > ARC > polyline, so the
    detour ladder owes the edge an arc attempt FIRST: sweep the fine bow
    ladder over the standard anchor pairs (both sides), readability
    accounting identical to _manual_arc_repair, and serve the smallest
    clean bow when one exists.  The measured trigger (traffic replay):
    trips->congest needs an apex offset of 198px on a 502px chord --
    k~=0.79 -- while the router's own arc ladder tops out at k=0.75 AND
    the nearest-neighbour geometry eats the margin, so every router arc
    died and a vg thread won; the same edge also carried jacky's '改成
    大弧线' verdict.  service->trips (verdict 4: '不要用折线，用弧线')
    and the skip-over bow family he asked to generalize (verdict 5) are
    served by the same sweep.

    Scope guards (manual path only; zero reach elsewhere):
      - only ENGINE detours: route kind vg or poly;
      - never a user-styled / user-anchored / user-waypoint edge (the
        repair pass and the frozen routes own those);
      - never a mutual-pair direction (the lens machinery pairs them).
    """
    from .routing import quad_points, build_seg_grid
    out = {}
    # 12-15 perf fix: same fixed-canvas preparation as _manual_arc_repair
    _canvas_src = canvas if canvas is not None else routes
    prepared = {}
    for j, r2 in _canvas_src.items():
        _s2 = list(zip(r2["points"][:-1], r2["points"][1:]))
        prepared[j] = (_s2, build_seg_grid(_s2))
    _eset = set(edges)
    _mutual = {(x, y) for (x, y) in edges if (y, x) in _eset}
    for i, (a, b) in enumerate(edges):
        if manual_styles.get((a, b)) or manual_anchors.get((a, b)) \
                or manual_wps.get((a, b)):
            continue
        if (a, b) in _mutual or (b, a) in _mutual:
            continue
        r = routes.get(i)
        if r is None or r.get("kind") not in ("vg", "poly"):
            continue
        pts = r["points"]
        anc = {}
        for v in (a, b):
            cx, cy, w, h = nodes_px[v]
            anc[v] = {p[0]: (p[1], p[2])
                      for p in _standard_anchors(cx, cy, w / 2.0, h / 2.0)}

        def _nearest_aid(v, p):
            best = None
            for aid in sorted(anc[v]):
                xy = anc[v][aid]
                d = math.hypot(xy[0] - p[0], xy[1] - p[1])
                if best is None or d < best[0]:
                    best = (d, aid)
            return best[1]

        pairs = [(((_nearest_aid(a, pts[0]), anc[a][_nearest_aid(a, pts[0])]),
                   (_nearest_aid(b, pts[-1]), anc[b][_nearest_aid(b, pts[-1])])))]
        pairs.append([((ida, pa), (idb, pb)) for ida, pa in anc[a].items()
                      for idb, pb in anc[b].items()])
        placed = None
        for stage, prs in ((1, pairs[:1]), (2, pairs[1])):
            clean = []
            for (ida, pa), (idb, pb) in prs:
                d = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
                if d < 40.0:
                    continue
                ux, uy = -(pb[1] - pa[1]) / d, (pb[0] - pa[0]) / d
                mx, my = (pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0
                n = max(len(pts) - 1, 2)
                for side in (1, -1):
                    best_ps = None
                    for k in MANUAL_ARC_KS:
                        ctrl = [mx + ux * k * d * side,
                                my + uy * k * d * side]
                        cand = [[float(x), float(y)]
                                for x, y in quad_points(pa, ctrl, pb, n)]
                        ok2, info = _arc_readable(nodes_px, edges, routes,
                                                  i, cand, clearance, canvas,
                                                  prepared=prepared)
                        if not ok2:
                            continue
                        key = (1 if info["hug"] >= MANUAL_ARC_NEAR_SPAN
                               else 0, k * d / 2.0, info["hug"])
                        if best_ps is None or key < best_ps[0]:
                            best_ps = (key, ida, idb, cand, ctrl, info)
                        if key[0] == 0:
                            break
                    if best_ps is not None:
                        clean.append(best_ps)
            if clean:
                clean.sort(key=lambda c: c[0])
                placed = clean[0]
                break
        if placed is None:
            continue
        _key, ida, idb, cand, ctrl, info = placed
        before_kind = r.get("kind")
        # a fresh dict: vg/poly route dicts carry detour-specific keys
        # (dense corridors, lane records) an arc route must not inherit
        routes[i] = {"kind": "arc", "points": cand,
                     "ctrl": [float(ctrl[0]), float(ctrl[1])],
                     "ctrl_final": True,
                     "ua_ends": ({0: ida} if ida else {}) |
                                ({1: idb} if idb else {})}
        out[i] = {"edge": "%s->%s" % (a, b), "from_kind": before_kind,
                  "bow_px": round(_key[1], 1), "anchors": [ida, idb],
                  "after": info}
    return out

def _manual_gate_fallback(nodes_px, edges, routes, styled, clearance,
                          crossing_free=None):
    """Hard-gate evaluation of manual-injected user-styled routes.

    For every edge whose route was replaced by the manual injection (user
    style and/or user anchor designation -- the ``styled`` key set), scores
    the DELIVERED geometry with the same accounting as the geometry gates:

      1. box press (1px margin; own-box samples within 6px of either
         endpoint are exempt -- the attachment zone, identical to check 2);
      2. edge-box clearance (foreign boxes, >= clearance px);
      3. mutual-pair separation (both directions user-styled and closer
         than MANUAL_PAIR_SEP_MIN -> the pair reads as one merged line);
      4. crossing-free (edges in ``crossing_free`` -- free-derived
         straights, jacky ruling 2026-12-08 -- must not cross ANY other
         delivered route; a forced straight that crosses falls back to the
         router's own form, which was collision-free by construction).

    Returns ``{edge_index: reason}`` for breaching edges (mutual-pair
    breaches are recorded on both directions).  Deterministic; pure
    (routes are only read).
    """
    from .routing import (PRESS_MARGIN, dist_point_rect, min_pair_dist,
                          sample_polyline, seg_cross)

    breaches = {}
    dense = {}
    # nodes_px values are (cx, cy, full_width, full_height) -- the Router
    # divides by 2 internally; this evaluator does the same here.
    boxes = {v: (xy[0], xy[1], xy[2] / 2.0, xy[3] / 2.0)
             for v, xy in nodes_px.items()}
    for i, (a, b) in enumerate(edges):
        if (a, b) not in styled:
            continue
        pts = routes[i]["points"]
        d = sample_polyline([(float(p[0]), float(p[1])) for p in pts])
        dense[i] = d
        q0, q1 = pts[0], pts[-1]
        hit = None
        for v, (cx, cy, hw, hh) in boxes.items():
            own = v in (a, b)
            for (px, py) in d[1:-1]:
                if own and (((px - q0[0]) ** 2 + (py - q0[1]) ** 2) <= 36.0 or
                            ((px - q1[0]) ** 2 + (py - q1[1]) ** 2) <= 36.0):
                    continue
                if dist_point_rect(px, py, cx, cy,
                                   hw + PRESS_MARGIN, hh + PRESS_MARGIN) <= 0:
                    hit = f"box press {v} ({'own' if own else 'foreign'})"
                    break
            if hit:
                break
        if hit:
            breaches[i] = hit
    for i, (a, b) in enumerate(edges):
        if i in breaches or (a, b) not in styled:
            continue
        worst = None
        for v, (cx, cy, hw, hh) in boxes.items():
            if v in (a, b):
                continue
            for (px, py) in dense[i]:
                dd = dist_point_rect(px, py, cx, cy, hw, hh)
                if worst is None or dd < worst:
                    worst = dd
        if worst is not None and worst < clearance - 1e-6:
            breaches[i] = f"clearance {worst:.1f}px < {clearance:g}px"
    idx = {(a, b): i for i, (a, b) in enumerate(edges)}
    seen_pairs = set()
    for (a, b) in styled:
        key = (min(a, b), max(a, b))
        if key in seen_pairs or (b, a) not in styled:
            continue
        seen_pairs.add(key)
        i, j = idx[(a, b)], idx[(b, a)]
        if i not in dense or j not in dense:
            continue
        md = min_pair_dist(dense[i], dense[j])
        if md is None or md < MANUAL_PAIR_SEP_MIN:
            why = ("mutual-pair separation "
                   f"{0.0 if md is None else round(md, 1)}px < {MANUAL_PAIR_SEP_MIN:g}px"
                   if md is not None else "mutual-pair separation unknown")
            breaches.setdefault(i, why)
            breaches.setdefault(j, why)
    # crossing-free admission (jacky ruling 2026-12-08): free-derived
    # straights must not cross ANY other delivered route -- a forced
    # straight that crosses falls back to the router's own form (which was
    # collision-free by construction).  Strict seg_cross accounting, the
    # same caliber as the visual-crossing gate.
    if crossing_free:
        alldense = {}
        for j2, (a2, b2) in enumerate(edges):
            alldense[j2] = sample_polyline(
                [(float(p[0]), float(p[1])) for p in routes[j2]["points"]])
        for i, (a, b) in enumerate(edges):
            if i in breaches or (a, b) not in crossing_free:
                continue
            hit = None
            for j2, (a2, b2) in enumerate(edges):
                if j2 == i:
                    continue
                share = len({a, b} & {a2, b2})
                p_i, p_j = dense[i], alldense[j2]
                for s1 in range(len(p_i) - 1):
                    for s2 in range(len(p_j) - 1):
                        if seg_cross(p_i[s1], p_i[s1 + 1],
                                     p_j[s2], p_j[s2 + 1]):
                            # attachment-zone tolerance: intersections
                            # within 9px of the SHARED node's anchor are
                            # fan convergence, not a crossing
                            ix = p_i[s1 + 1]
                            near_shared = False
                            if share:
                                for ep in (p_i[0], p_i[-1], p_j[0], p_j[-1]):
                                    if math.dist(ix, ep) <= 9.0:
                                        near_shared = True
                                        break
                            if not near_shared:
                                hit = (f"crossings (free straight crosses "
                                       f"{a2}->{b2})")
                            break
                    if hit:
                        break
                if hit:
                    break
            if hit:
                breaches[i] = hit
    return breaches


def _forced_arc_route(nodes_px, a, b, clearance):
    """Deterministic forced-arc geometry (v0.7.7 style replay, Python side).

    Same rule as the demo-2d drag layer: anchors = box borders facing each
    other; curvature = chord-adaptive k (routing.adaptive_arc_k); side = the
    sign whose sampled arc keeps more distance from unrelated boxes (tie ->
    +1). Returns (points, ctrl)."""
    from .routing import border_point, quad_points, adaptive_arc_k, dist_point_rect
    A, B = nodes_px[a], nodes_px[b]
    pa = border_point(A[0], A[1], A[2] / 2.0, A[3] / 2.0, B[0] - A[0], B[1] - A[1])
    pb = border_point(B[0], B[1], B[2] / 2.0, B[3] / 2.0, A[0] - B[0], A[1] - B[1])
    vx, vy = pb[0] - pa[0], pb[1] - pa[1]
    dist = math.hypot(vx, vy)
    k = adaptive_arc_k(dist)
    n = max(dist, 1e-6)
    ux, uy = -vy / n, vx / n
    best = None
    for s in (1, -1):
        ctrl = [(pa[0] + pb[0]) / 2 + ux * k * dist * s,
                (pa[1] + pb[1]) / 2 + uy * k * dist * s]
        pts = quad_points(pa, ctrl, pb)
        mclr = None
        for v, rect in nodes_px.items():
            if v in (a, b):
                continue
            for (px, py) in pts:
                d = dist_point_rect(px, py, rect[0], rect[1],
                                    rect[2] / 2.0, rect[3] / 2.0)
                mclr = d if mclr is None else min(mclr, d)
        key = (-(mclr if mclr is not None else 1e9), s)
        if best is None or key < best[0]:
            best = (key, pts, ctrl)
    return best[1], best[2]


def _ring_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """Ring placement + routing trial: adopted only if every hard-gate proxy passes; otherwise None (fall back to layered, byte-for-byte unchanged).

    why: optional dict — receives the trial-gate outcome reason (mode
    decision trace).

    The proxy caliber shares its source with the delivered certificate:
    crossings (router theory) <=2, box press=0, edge-box clearance>=clearance,
    mutual-pair separation >=4px, card gap >=16, anchor smoothing >=20deg.
    The final word is certificate_auto's recheck on delivered coordinates (this
    layer is only the deterministic adopt/fallback trial gate).
    """
    from . import ringlayout
    from .routing import (min_pair_dist, sample_polyline, ANCHOR_MIN_DEG)

    def _why(reason):
        if why is not None:
            why["reason"] = reason
        return None
    adj, _ = ringlayout._adjacency(edges)
    try:
        pos, y, meta = ringlayout.place_ring(plan, widths, card_h, cfg, adj,
                                             edges)
    except ringlayout.InfeasibleRing:
        return _why("trial: constructed placement infeasible (InfeasibleRing)")
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    # card gap >=16 (place_ring places at 18; a pairwise recheck is the backstop)
    vs = sorted(nodes)
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            a, b = vs[i], vs[j]
            gap_x = abs(pos[a] - pos[b]) - (widths[a] + widths[b]) / 2
            gap_y = abs(y[a] - y[b]) - card_h
            if max(gap_x, gap_y) < cfg.min_gap - 2:      # rect_gap caliber (>=16 gate)
                return _why("trial gate: card gap < 16 (rect_gap caliber)")
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    if router.final_crossing_pairs(routes) > 2:
        return _why("trial gate: router-theory crossings > 2")
    eset = set(edges)
    for i, info in routes.items():
        if info.get("press", 0):
            return _why("trial gate: box press != 0")
        clr = info.get("min_clear")
        if clr is None or clr < cfg.clearance:
            return _why("trial gate: edge-box clearance < 16px")
        # anchor smoothing proxy (same caliber as check item 4)
        pts = info["points"]
        for v, p_idx, n_idx in ((edges[i][0], 0, 1),
                                (edges[i][1], len(pts) - 1, len(pts) - 2)):
            p = nodes_px[v]
            a0 = pts[p_idx]
            if (abs(abs(a0[0] - p[0]) - p[2] / 2) > abs(abs(a0[1] - p[1]) - p[3] / 2) + 1e-9
                    and abs(abs(a0[1] - p[1]) - p[3] / 2) > 0.75):
                return _why("trial gate: anchor not on the box edge")
            dx, dy = pts[n_idx][0] - a0[0], pts[n_idx][1] - a0[1]
            n = math.hypot(dx, dy)
            if n < 1e-9:
                return _why("trial gate: degenerate anchor segment")
            on_x = abs(abs(a0[0] - p[0]) - p[2] / 2) <= abs(abs(a0[1] - p[1]) - p[3] / 2)
            tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
            c = abs(dx * tx + dy * ty) / n
            if math.degrees(math.acos(max(0.0, min(1.0, c)))) < ANCHOR_MIN_DEG:
                return _why("trial gate: anchor smoothing < 20deg")
    # mutual-pair separation >=4px (F1 caliber)
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            if edges[i] != (edges[j][1], edges[j][0]):
                continue
            md = min_pair_dist(sample_polyline(routes[i]["points"]),
                               sample_polyline(routes[j]["points"]))
            if md is None or md < 4.0:
                return _why("trial gate: mutual-pair separation < 4px")
    if why is not None:
        why["reason"] = "trial gate passed"
    plan = dict(plan)
    plan["placed"] = (pos, y, meta)
    return plan


def _constructed_gates(nodes_px, edges, routes, cfg, constructed):
    """Unified hard-gate proxy over constructed routes (closed arcs / mirror-symmetry arcs) and routed routes (ref-scrubbed).

    Same caliber as _ring_trial: press=0, edge-box clearance>=clearance,
    anchors on box edges with smoothing
    >=ANCHOR_MIN_DEG, card gap >= min_gap-2, mutual-pair separation >=4px,
    crossings <=2.
    Returns True = gate passed.
    """
    from .routing import (dist_point_rect, min_pair_dist, sample_polyline,
                          ANCHOR_MIN_DEG)
    # card gap (rect_gap caliber, >= min_gap-2)
    vs = sorted(nodes_px)
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            a, b = vs[i], vs[j]
            ax, ay, aw, ah = nodes_px[a]
            bx, by, bw, bh = nodes_px[b]
            gap_x = abs(ax - bx) - (aw + bw) / 2
            gap_y = abs(ay - by) - (ah + bh) / 2
            if max(gap_x, gap_y) < cfg.min_gap - 2:
                return False
    if _final_pairs(nodes_px, edges, routes, cfg) > 2:
        return False
    for i, info in routes.items():
        a, b = edges[i]
        pts = info["points"]
        # same caliber as check3: dense-sampled clearance recheck (a backstop for chord effects)
        dense = sample_polyline([tuple(p) for p in pts], step=4.0)
        for v, (cx, cy, w, h) in nodes_px.items():
            if v in (a, b):
                continue
            for px, py in dense:
                if dist_point_rect(px, py, cx, cy, w / 2, h / 2) < cfg.clearance:
                    return False
        # anchor on box edge + smoothing
        for v, p_idx, n_idx in ((a, 0, 1), (b, len(pts) - 1, len(pts) - 2)):
            cx, cy, w, h = nodes_px[v]
            a0 = pts[p_idx]
            if (abs(abs(a0[0] - cx) - w / 2) > abs(abs(a0[1] - cy) - h / 2) + 1e-9
                    and abs(abs(a0[1] - cy) - h / 2) > 0.75):
                return False
            dx, dy = pts[n_idx][0] - a0[0], pts[n_idx][1] - a0[1]
            n = math.hypot(dx, dy)
            if n < 1e-9:
                return False
            on_x = abs(abs(a0[0] - cx) - w / 2) <= abs(abs(a0[1] - cy) - h / 2)
            tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
            c = abs(dx * tx + dy * ty) / n
            if math.degrees(math.acos(max(0.0, min(1.0, c)))) < ANCHOR_MIN_DEG:
                return False
    # mutual-pair separation >=4px
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            if edges[i] != (edges[j][1], edges[j][0]):
                continue
            md = min_pair_dist(sample_polyline(routes[i]["points"]),
                               sample_polyline(routes[j]["points"]))
            if md is None or md < 4.0:
                return False
    return True


def _final_pairs(nodes_px, edges, routes, cfg):
    """Crossing edge-pair count after merging constructed routes (same caliber as Router.final_crossing_pairs)."""
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    return router.final_crossing_pairs(routes)


def _sym_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """Bowtie-pair symmetric placement + routing trial gate: adopted only if the gate passes; otherwise None (fallback, byte-for-byte unchanged).

    why: optional dict — receives the trial-gate outcome reason (mode
    decision trace).
    """
    from . import symlayout
    try:
        pos, y, meta, constructed = symlayout.place_bowtie(plan, widths,
                                                           card_h, cfg, edges)
    except symlayout.InfeasibleBowtie:
        if why is not None:
            why["reason"] = ("trial: constructed placement infeasible "
                             "(InfeasibleBowtie)")
        return None
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    for i, (a, b) in enumerate(edges):
        cr = constructed.get((a, b))
        if cr is not None:
            routes[i] = dict(cr)
    # line-style consistency hard rule: no vg/poly polylines inside the symmetric structure (arc > straight > polyline)
    for i, info in routes.items():
        if info["kind"] in ("vg", "poly", "wrap"):
            if why is not None:
                why["reason"] = ("trial gate: polyline route inside the "
                                 "symmetric structure (line-type consistency "
                                 "hard rule)")
            return None
    if not _constructed_gates(nodes_px, edges, routes, cfg, constructed):
        if why is not None:
            why["reason"] = ("trial gate: hard-gate proxy failed "
                             "(crossings<=2 / press=0 / clearance>=16 / "
                             "smooth anchors / mutual separation / card gap)")
        return None
    if why is not None:
        why["reason"] = "trial gate passed"
    return {"placed": (pos, y, meta, constructed), "deg0": plan["deg0"]}


def _bowtie_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """Bowtie-vertex symmetric placement + routing trial gate: adopted only if the gate passes; otherwise None (fallback, byte-for-byte unchanged).

    why: optional dict — receives the trial-gate outcome reason (mode
    decision trace).

    ref-scrubbed (aesthetics v3): graphs with exactly 2 simple loops sharing
    exactly 1 node (the wage-price-spiral
    family, benchmarked on jacky's hand-drawn samples) -> bowtie-vertex
    symmetric placement; all-straight-line construction,
    line-style consistency hard rule same as symmetric (vg/poly/wrap polylines
    forbidden).
    """
    from . import bowtielayout
    try:
        pos, y, meta, constructed = bowtielayout.place_bowtie_vertex(
            plan, widths, card_h, cfg, edges)
    except bowtielayout.InfeasibleBowtieVertex:
        if why is not None:
            why["reason"] = ("trial: constructed placement infeasible "
                             "(InfeasibleBowtieVertex)")
        return None
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    for i, (a, b) in enumerate(edges):
        cr = constructed.get((a, b))
        if cr is not None:
            routes[i] = dict(cr)
    # line-style consistency hard rule: no vg/poly polylines inside the symmetric structure (arc > straight > polyline)
    for i, info in routes.items():
        if info["kind"] in ("vg", "poly", "wrap"):
            if why is not None:
                why["reason"] = ("trial gate: polyline route inside the "
                                 "symmetric structure (line-type consistency "
                                 "hard rule)")
            return None
    if not _constructed_gates(nodes_px, edges, routes, cfg, constructed):
        if why is not None:
            why["reason"] = ("trial gate: hard-gate proxy failed "
                             "(crossings<=2 / press=0 / clearance>=16 / "
                             "smooth anchors / mutual separation / card gap)")
        return None
    if why is not None:
        why["reason"] = "trial gate passed"
    return {"placed": (pos, y, meta, constructed), "deg0": plan["deg0"]}


def _spine_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """Spine-wing placement + routing trial gate: adopted only if the gate passes; otherwise None (fallback, byte-for-byte unchanged).

    why: optional dict — receives the trial-gate outcome reason (mode
    decision trace).

    ref-scrubbed (v0.7.1): hub pair on the spine + midline wing band + mirrored
    clusters beyond the wings
    (the classic-cld-growth-and-burden family, benchmarked on jacky's
    hand-drawn samples); spine edges
    are injected as constructed vertical straight lines, the rest go through
    the Router candidate pool.
    """
    from . import spinewinglayout
    try:
        pos, y, meta, constructed = spinewinglayout.place_spine_wing(
            plan, widths, card_h, cfg, edges)
    except spinewinglayout.InfeasibleSpineWing:
        if why is not None:
            why["reason"] = ("trial: constructed placement infeasible "
                             "(InfeasibleSpineWing)")
        return None
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    for i, (a, b) in enumerate(edges):
        cr = constructed.get((a, b))
        if cr is not None:
            routes[i] = dict(cr)
    if not _constructed_gates(nodes_px, edges, routes, cfg, constructed):
        if why is not None:
            why["reason"] = ("trial gate: hard-gate proxy failed "
                             "(crossings<=2 / press=0 / clearance>=16 / "
                             "smooth anchors / mutual separation / card gap)")
        return None
    if why is not None:
        why["reason"] = "trial gate passed"
    return {"placed": (pos, y, meta, constructed), "deg0": plan["deg0"]}


def _comb_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """Comb-bilateral placement + routing trial gate: adopted only if every
    route is a straight line (the comb contract: column spine vertical +
    hub fan straight) AND the unified hard-gate proxy passes; otherwise None
    (fall back to the next tier, byte-for-byte unchanged).

    v0.7.7 (ref-scrubbed): K_{m,2} bilateral family — two non-adjacent hubs,
    every source connected to both, pendant trees on the source side.
    Geometric ground truth = jacky's hand-pulled HDD supply-chain layout.
    """
    from . import comblayout
    try:
        pos, y, meta, constructed = comblayout.place_comb(plan, widths,
                                                          card_h, cfg)
    except comblayout.InfeasibleComb:
        if why is not None:
            why["reason"] = ("trial: constructed placement infeasible "
                             "(InfeasibleComb — both fan tiers exhausted)")
        return None
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    # v0.7.8 tier-1 wide-card fan: hub edges constructed between
    # facing-vertical-border anchors replace the routed candidates here (the
    # same injection channel the delivery layer uses); the contract check
    # and the unified hard gates below then review the injected geometry
    # like any other route.
    if constructed:
        idx = {e: i for i, e in enumerate(edges)}
        for key, cr in constructed.items():
            i = idx.get(key)
            if i is None:
                continue        # mirrored direction key absent from the
                                # declared edge list — nothing to replace
            routes[i] = {"kind": cr["kind"],
                         "points": [list(p) for p in cr["points"]],
                         "press": 0, "min_clear": None, "cross": 0,
                         "cross_edges": 0, "ang_a": 90.0, "ang_b": 90.0}
    for i, info in routes.items():
        if info["kind"] != "line":
            if why is not None:
                why["reason"] = ("trial gate: comb contract broken — "
                                 f"non-straight route ({info['kind']}) in "
                                 "the hub fan")
            return None                      # comb contract: all-straight fan
    if not _constructed_gates(nodes_px, edges, routes, cfg, {}):
        if why is not None:
            why["reason"] = ("trial gate: hard-gate proxy failed "
                             "(crossings<=2 / press=0 / clearance>=16 / "
                             "smooth anchors / mutual separation / card gap)")
        return None
    if why is not None:
        why["reason"] = "trial gate passed (all-straight fan contract held)"
    plan = dict(plan)
    plan["placed"] = (pos, y, meta)
    plan["constructed"] = {k: dict(v) for k, v in constructed.items()}
    return plan


def _column_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """Column placement + routing trial gate: adopted only if the gate passes; otherwise None (fall back to layered, byte-for-byte unchanged).

    why: optional dict — receives the trial-gate outcome reason (mode
    decision trace).
    """
    from . import columnlayout
    from .routing import min_pair_dist, sample_polyline
    adj = columnlayout._adjacency(edges)
    try:
        pos, y, meta, constructed = columnlayout.place_column(
            plan, widths, card_h, cfg, adj, edges)
    except columnlayout.InfeasibleColumn:
        if why is not None:
            why["reason"] = ("trial: constructed placement infeasible "
                             "(InfeasibleColumn)")
        return None
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    for i, (a, b) in enumerate(edges):
        cr = constructed.get((a, b))
        if cr is not None:
            routes[i] = dict(cr)
    if not _constructed_gates(nodes_px, edges, routes, cfg, constructed):
        if why is not None:
            why["reason"] = ("trial gate: hard-gate proxy failed "
                             "(crossings<=2 / press=0 / clearance>=16 / "
                             "smooth anchors / mutual separation / card gap)")
        return None
    if why is not None:
        why["reason"] = "trial gate passed"
    return {"placed": (pos, y, meta, constructed), "deg0": plan["deg0"]}


def _detect_mode(graph, nodes, adj, core, edges, deg0, widths, card_h,
                 linestyle, cfg: AutoConfig):
    """②'' mode priority chain (layout aesthetics v2) + plan adoption.
    Returns (pos, y, rows, deg0, engine, pos_meta, constructed, mode_rules,
    routes_final); no structural plan hit -> the layered default path
    (engine "layered", with the ③b polish + gated-reorder block)."""
    mode_rules = []
    routes_final = None
    # ②'' layout aesthetics v2 (ref-scrubbed, jacky's 2026-11-05 direction for the whole graph): mode priority =
    #  symmetric (shared-edge bowtie, the learning-flywheel family) -> bowtie-vertex (two loops sharing one node)
    #  -> spine-wing (hub pair + wings) -> comb-bilateral (bilateral hubs, tier 2 via the salience rule)
    #  -> column (long chains / few loops, main ring <=4) -> ring (loop-dominant small graphs, ref-scrubbed)
    #  -> the existing layered path.
    #  Every new mode carries a trial gate: silent fallback when the gate fails, and the fallback path is byte-for-byte unchanged.
    def _rule_hit(name, tier, det_ok, plan, det_why, trial_why=None):
        """Record one priority-chain rule evaluation (trace only)."""
        entry = {"tier": tier, "rule": name,
                 "triggered": plan is not None,
                 "reason": (det_why or {}).get("reason")}
        if det_ok and plan is None and trial_why is not None:
            entry["trial_gate"] = "fail"
            entry["reason"] = (entry["reason"] + " — " +
                               (trial_why or {}).get("reason", ""))
        elif plan is not None:
            entry["trial_gate"] = "pass"
        else:
            entry["trial_gate"] = None
        mode_rules.append(entry)
        return plan

    sym_plan = None
    bw_plan = None
    sw_plan = None
    comb_plan = None
    column_plan = None
    ring_plan = None
    _why_sym, _why_bw, _why_sw = {}, {}, {}
    _why_comb, _why_col, _why_ring = {}, {}, {}
    _tw_sym, _tw_bw, _tw_sw = {}, {}, {}
    _tw_comb, _tw_col, _tw_ring = {}, {}, {}
    _chain_cap = len(nodes) <= 12
    if not _chain_cap:
        _cap_reason = (f"n={len(nodes)} > 12 — structural modes cap at "
                       "12 nodes")
        for _nm in ("symmetric (shared-edge bowtie)", "bowtie-vertex",
                    "spine-wing", "column-chain", "comb-bilateral",
                    "ring-cycle"):
            mode_rules.append({"tier": 0, "rule": _nm,
                                "triggered": False,
                                "reason": f"not evaluated: {_cap_reason}",
                                "trial_gate": None})
    if _chain_cap:
        from . import symlayout as _symlayout
        _sym = _symlayout.detect_bowtie(graph, why=_why_sym)
        if _sym is not None:
            sym_plan = _sym_trial(_sym, nodes, widths, card_h, cfg, edges,
                                  why=_tw_sym)
        _rule_hit("symmetric (shared-edge bowtie)", 1, _sym is not None,
                  sym_plan, _why_sym, _tw_sym)
    # ref-scrubbed (aesthetics v3) bowtie-vertex (two loops sharing a single node): topologically mutually exclusive with the shared-edge bowtie
    # (symmetric) and tied with it at the top tier; detection enumerates simple loops (the declared table mixes in 2-node pseudo-loops
    # and misses derived loops, so it is unusable).
    if sym_plan is None and _chain_cap:
        from . import bowtielayout as _bowtielayout
        _bw = _bowtielayout.detect_bowtie_vertex(graph, why=_why_bw)
        if _bw is not None:
            bw_plan = _bowtie_trial(_bw, nodes, widths, card_h, cfg, edges,
                                    why=_tw_bw)
        _rule_hit("bowtie-vertex", 1, _bw is not None, bw_plan,
                  _why_bw, _tw_bw)
    if bw_plan is None and sym_plan is None and _chain_cap:
        from . import spinewinglayout as _spinewinglayout
        _sw = _spinewinglayout.detect_spine_wing(graph, why=_why_sw)
        if _sw is not None:
            sw_plan = _spine_trial(_sw, nodes, widths, card_h, cfg, edges,
                                   why=_tw_sw)
        _rule_hit("spine-wing", 2, _sw is not None, sw_plan,
                  _why_sw, _tw_sw)
    if (bw_plan is None and sym_plan is None and sw_plan is None
            and _chain_cap):
        from . import ringlayout as _ringlayout
        from . import columnlayout as _columnlayout
        from . import comblayout as _comblayout
        _ring_detect = _ringlayout.detect_ring(graph, why=_why_ring)
        # column is detected only when ring would not take the pure-cycle/ratio branch (cover-triggered graphs with a main ring <=4 go
        # to column; large rings with k>=5 still go to ring)
        if _ring_detect is None or _ring_detect["trigger"] == "cover":
            _col = _columnlayout.detect_column(graph, why=_why_col)
            if _col is not None:
                column_plan = _column_trial(_col, nodes, widths, card_h,
                                            cfg, edges, why=_tw_col)
            _rule_hit("column-chain", 3, _col is not None, column_plan,
                      _why_col, _tw_col)
        else:
            mode_rules.append({
                "tier": 3, "rule": "column-chain", "triggered": False,
                "reason": ("not evaluated: ring detection would take the "
                           f"{_ring_detect['trigger']} branch "
                           "(pure-cycle/ratio graphs go to ring-cycle)"),
                "trial_gate": None})
        # v0.7.7 comb-bilateral (K_{m,2} bilateral hubs) sits between
        # column and ring (preempts ring: these graphs score a high
        # non-bridge ratio with a 4-cycle "main ring" and historically
        # misfired the ring ratio branch). Against column it applies a
        # salience rule: the bilateral reading wins only when the source
        # column is strictly longer than the best column spine (in the
        # established column-chain families the spine weaves
        # hub-source-hub-source and is at least as salient — zero drift).
        _comb = _comblayout.detect_comb(graph, why=_why_comb)
        if _comb is not None and _col is not None \
                and len(_comb["column"]) <= len(_col.get("spine") or ()):
            mode_rules.append({
                "tier": 2, "rule": "comb-bilateral", "triggered": False,
                "reason": ("detected, but not adopted: the comb source "
                           "column is not strictly longer than the best "
                           "column spine (salience rule — the column "
                           "reading wins)"),
                "trial_gate": None})
            _comb = None
        if _comb is not None:
            comb_plan = _comb_trial(_comb, nodes, widths, card_h, cfg, edges,
                                    why=_tw_comb)
            _rule_hit("comb-bilateral", 2, True, comb_plan,
                      _why_comb, _tw_comb)
        if column_plan is None and comb_plan is None and _ring_detect is not None:
            ring_plan = _ring_trial(_ring_detect, nodes, widths, card_h,
                                    cfg, edges, why=_tw_ring)
            _rule_hit("ring-cycle", 4, True, ring_plan,
                      _why_ring, _tw_ring)
        elif _ring_detect is None:
            mode_rules.append({"tier": 4, "rule": "ring-cycle",
                                "triggered": False,
                                "reason": _why_ring.get("reason"),
                                "trial_gate": None})
        elif column_plan is not None or comb_plan is not None:
            mode_rules.append({"tier": 4, "rule": "ring-cycle",
                                "triggered": False,
                                "reason": ("detected, but a higher-tier "
                                           "plan was adopted — trial not "
                                           "run"),
                                "trial_gate": None})
    if not any(p is not None for p in (sym_plan, bw_plan, sw_plan,
                                       comb_plan, column_plan,
                                       ring_plan)):
        # stdraw20 V2: topology-driven layout CANDIDATE (competes with
        # layered, not replaces).  Stored as a candidate; the layered path
        # runs first, then both are routed and the better delivery wins.
        topo_candidate = None
        try:
            from .topology_layout import topology_positions
            topo_res, topo_meta = topology_positions(graph, widths, card_h, cfg)
            if topo_res is not None:
                y_vals = sorted(set(y for _, y in topo_res.values()))
                y_map = {yy: r for r, yy in enumerate(y_vals)}
                t_rows = [[] for _ in y_vals]
                for v in nodes:
                    if v in topo_res:
                        t_rows[y_map[topo_res[v][1]]].append(v)
                t_rows = [r for r in t_rows if r]
                if t_rows:
                    topo_candidate = {
                        "pos": {v: topo_res[v][0] for v in topo_res},
                        "y": {v: topo_res[v][1] for v in topo_res},
                        "rows": t_rows,
                        "meta": topo_meta,
                    }
        except Exception:
            topo_candidate = None
        mode_rules.append({"tier": 5, "rule": "layered (existing path)",
                            "triggered": True,
                            "reason": ("fallback: no structural mode "
                                       "triggered — layered layering + "
                                       "placement (byte-stable default)"),
                            "trial_gate": None})
    _timing.mark("mode_detection_trials")
    constructed = {}
    if sym_plan is not None:
        spos, sy, smeta, sconstructed = sym_plan["placed"]
        pos, y = spos, sy
        deg0 = list(sym_plan["deg0"])
        rows = [[v for v in nodes if y[v] == yy]
                for yy in sorted({y[v] for v in nodes})]
        engine = "sym-construct"
        pos_meta = smeta
        constructed = sconstructed
    elif bw_plan is not None:
        bpos, by, bmeta, bconstructed = bw_plan["placed"]
        pos, y = bpos, by
        deg0 = list(bw_plan["deg0"])
        rows = [[v for v in nodes if y[v] == yy]
                for yy in sorted({y[v] for v in nodes})]
        engine = "bowtie-construct"
        pos_meta = bmeta
        constructed = bconstructed
    elif sw_plan is not None:
        wpos, wy, wmeta, wconstructed = sw_plan["placed"]
        pos, y = wpos, wy
        deg0 = list(sw_plan["deg0"])
        rows = [[v for v in nodes if y[v] == yy]
                for yy in sorted({y[v] for v in nodes})]
        engine = "spine-construct"
        pos_meta = wmeta
        constructed = wconstructed
    elif comb_plan is not None:
        cpos, cy, cmeta = comb_plan["placed"]
        pos, y = cpos, cy
        deg0 = list(comb_plan["deg0"]) if "deg0" in comb_plan else \
            [v for v in nodes if not adj[v]]
        rows = [[v for v in nodes if y[v] == yy]
                for yy in sorted({y[v] for v in nodes})]
        engine = "comb-construct"
        pos_meta = cmeta
        # v0.7.8: tier-1 fan lines ride the generic constructed-route
        # injection channel (frozen out of coincide/midband/fan_spread,
        # hard gates already rechecked by the trial)
        constructed = comb_plan.get("constructed") or {}
    elif column_plan is not None:
        cpos, cy, cmeta, cconstructed = column_plan["placed"]
        pos, y = cpos, cy
        deg0 = list(column_plan["deg0"])
        rows = [[v for v in nodes if y[v] == yy]
                for yy in sorted({y[v] for v in nodes})]
        engine = "column-construct"
        pos_meta = cmeta
        constructed = cconstructed
    elif ring_plan is not None:
        rpos, ry, rmeta = ring_plan["placed"]
        pos, y = rpos, ry
        deg0 = list(ring_plan["deg0"])
        rows = [[v for v in nodes if y[v] == yy]
                for yy in sorted({y[v] for v in nodes})]
        engine = "ring-construct"
        pos_meta = rmeta
    else:
        # ② layering + ③ placement (the layered default path)
        pos, y, rows, engine, pos_meta = _layered_placement(
            core, nodes, edges, deg0, widths, cfg, linestyle)
        # stdraw20 V2 Phase 1: MULTI-CANDIDATE PORTFOLIO with real-geometry
        # selection.  n > 10 ONLY: the n <= 10 domain is already at the
        # human level (all-best classic corpus) and its 24px column-snap
        # gate would reject graphviz candidates quantized to the 8px grid
        # (measured: B2 random-n10 regularity 0.50 < 0.60).  Candidates:
        # layered (CP-SAT), graphviz dot, graphviz neato (y-quantized),
        # declared-loop topology.  Each is quick-scored on the REAL Router
        # output INCLUDING the repair chain; lexicographic
        # (press, clearance, crossings); ties keep the layered baseline.
        if len(nodes) > 10:
            try:
                from .candidate_layouts import (graphviz_candidate,
                                                topology_candidate as _topo_cand,
                                                stress_candidate)

                def _quick_score(px, py):
                    # Real-geometry evaluation INCLUDING the repair chain AND
                    # gate repair: the chain's anchor_snap (shared + forced
                    # tiers) can introduce crossings after a clean route_all,
                    # and gate_repair's inflation ladder fixes residual press
                    # that would otherwise disqualify a candidate that could
                    # reach the <=2 crossing budget (measured: 3 of the 5
                    # portfolio-hard graphs reach certified_b ONLY after
                    # gate repair -- education/fisheries/product-adoption).
                    _r = Router({v: (px[v], py[v], widths.get(v, 120), card_h)
                                 for v in nodes},
                                edges, cfg.clearance, cfg.pitch)
                    _rt = _r.route_all()
                    _rt, _sd = _repair_chain(
                        _r, _rt, None, "cp-sat", cfg, nodes, edges,
                        {}, {}, {}, {})
                    from .pipeline import gate_repair as _gr
                    _rt, _gl = _gr({v: (px[v], py[v], widths.get(v, 120),
                                        card_h) for v in nodes},
                                   edges, _rt, graph)
                    _press = sum(1 for _i in _rt.values() if _i.get("press", 0))
                    _clr = sum(1 for _i in _rt.values()
                               if _i.get("min_clear") is not None
                               and _i["min_clear"] < cfg.clearance - 1e-6)
                    _pairs = _r.final_crossing_pairs(_rt)
                    return (_press, _clr, _pairs), _rt

                cands = [{"name": "layered-cpsat",
                          "pos": dict(pos), "y": dict(y),
                          "rows": [list(r) for r in rows]}]
                # card m6: with same_rank hints present, only the CP-SAT
                # layered path honors them (m1 v1 scope) -- the hint-blind
                # challenger engines are disabled so the delivered winner
                # cannot violate user hints.
                if not cfg.same_rank:
                    _gv_dot = graphviz_candidate(graph, nodes, widths, cfg, card_h,
                                                 "dot")
                    if _gv_dot:
                        cands.append(dict(_gv_dot, name="graphviz-dot"))
                    _gv_neato = graphviz_candidate(graph, nodes, widths, cfg,
                                                   card_h, "neato")
                    if _gv_neato:
                        cands.append(dict(_gv_neato, name="graphviz-neato"))
                    if topo_candidate is not None:
                        cands.append(dict(topo_candidate, name="topology"))
                    _stress = stress_candidate(graph, nodes, widths, cfg, card_h)
                    if _stress:
                        cands.append(dict(_stress, name="stress"))
                # sweep-hybrid candidate REMOVED from the portfolio (measured:
                # it won the quick-score on 4 graphs but delivered WORSE
                # final grades -- groundwater best->uncertified, healthcare
                # cb->c.  Cross-family quick-scores are not comparable: each
                # candidate family's routes interact differently with the
                # downstream repair chain.  Full-pipeline-per-candidate is
                # the correct architecture but costs 5x polish+anneal.)

                best_c, best_score = None, None
                _portfolio_trace = []
                _scored = []
                for _c in cands:
                    try:
                        _sc, _rt = _quick_score(_c["pos"], _c["y"])
                        _portfolio_trace.append("%s=(p%d,c%d,x%d)"
                                                % (_c["name"], _sc[0], _sc[1],
                                                   _sc[2]))
                        _scored.append((_sc, _c["name"], _c))
                        if best_score is None or _sc < best_score:
                            best_c, best_score = _c, _sc
                    except Exception:
                        continue
                # stdraw20 Phase B: FULL-PIPELINE FINALISTS (card B v1) --
                # the cheap score already runs route_all + repair chain +
                # gate repair, but the delivered outcome also depends on
                # crossing polish + anneal, and quick-scores are not
                # comparable ACROSS families (campaign §7: sweep-hybrid won
                # the cheap score on 4 graphs and delivered worse).  So the
                # layered baseline and the best cheap challenger go through
                # the remaining downstream (polish + anneal) and are
                # compared on DELIVERED-caliber defects (visual crossings =
                # world pairs + sibling fan pairs, strict segment count).
                # The challenger is adopted only on STRICT improvement;
                # ties keep layered (byte-stable for every currently-
                # winning layered graph).
                _layered_c = next((_c for _s, _n, _c in _scored
                                   if _n == "layered-cpsat"), None)
                _chal = min((_s, _n, _c) for _s, _n, _c in _scored
                            if _n != "layered-cpsat")[-1] if any(
                    _n != "layered-cpsat" for _s, _n, _c in _scored) else None
                # cost gate: the 4-finalist evaluation runs 4 full delivery
                # pipelines (plan_routes+repair are the heavy stages) --
                # skip it entirely when the cheap winner is layered AND no
                # loop arcs arm on layered positions (the stable majority:
                # their delivered outcome is the with-arm layered delivery,
                # byte-stable).  A challenger winning the cheap score OR
                # arcs arming on layered pays the evaluation.
                _chal_won_cheap = (best_c is not None and
                                   best_c["name"] != "layered-cpsat")
                _las_layered = _loop_arc_sides(
                    {v: (_layered_c["pos"][v], _layered_c["y"][v],
                         widths.get(v, 120), card_h) for v in nodes},
                    edges, getattr(graph, "loops", [])) \
                    if _layered_c is not None else {}
                _eval_needed = _chal_won_cheap or bool(_las_layered)
                # M1-A generator-gap arm (lazy, part 1): when the layered
                # incumbent's CHEAP real-geometry score already breaches
                # the crossing band (router pairs > CERTIFIED_B_MAX_VISUAL)
                # on a DENSE-profile graph, the placement vocabulary itself
                # is the suspect -- force the full-pipeline finalist
                # evaluation so the delivered canvas can decide.  The
                # dense profile (E/N >= 1.6, the corpus dense definition)
                # is part of the arm: measured on the W2 corpus, typical
                # graphs rescued by joint_reroute (groundwater E/N 1.38,
                # product-adoption 1.46, urban-growth 1.50) armed on the
                # cheap signal alone and adopted a planarized candidate
                # whose delivered canvas broke anchors_standard /
                # pitch_uniform / column_snap24 -- a non-dense regression.
                # Certified-bound incumbents (cheap pairs <= 2) always
                # keep the exact historical path.  The cheap pairs value
                # is ALREADY computed by the portfolio quick-score above
                # -- no extra route_all is paid here.
                _dense_profile = bool(nodes) and \
                    len(edges) / len(nodes) >= 1.6
                _lay_quick_pairs = next((_s[2] for _s, _n, _c in _scored
                                         if _n == "layered-cpsat"), None)
                if (_dense_profile and _lay_quick_pairs is not None
                        and _lay_quick_pairs > 2):
                    _eval_needed = True

                def _delivered_defects(_pos, _y, _rows, _arc_mode="arc",
                                       _skip_placement_search=False):
                    # CACHE HYGIENE: the evaluator runs mid-process after
                    # the main path's routing; stale visibility caches
                    # poisoned its vg detour generation (measured:
                    # traffic parking->trips collapsed to a 5-point
                    # pressing shortcut while the true delivery detours
                    # in 25 points).  Fresh caches per finalist.
                    _reset_route_caches()
                    if _skip_placement_search:
                        # M1-A.2: embedding-bearing families (planarized)
                        # deliver their placement AS GENERATED -- polish /
                        # anneal are row-vocabulary placement searches and
                        # would erase the planar embedding the generator
                        # emitted (measured: climate-policy planarized
                        # probed at 0 crossings pre-polish but the polished
                        # finalist canvas showed 9; the delivered path
                        # never re-polishes an adopted finalist, so the
                        # no-search measurement IS the delivery-honest
                        # one).  The downstream stages (plan_routes /
                        # repair chain / gate repair / joint_reroute /
                        # hotspot) still run below, exactly as delivery.
                        _p2, _y2 = dict(_pos), dict(_y)
                        _rws = [list(r) for r in _rows]
                    else:
                        _p2, _y2, _cpb, _cpa = _crossing_polish(
                            nodes, edges, [list(r) for r in _rows],
                            dict(_pos), dict(_y), widths, card_h, cfg)
                        _adef = (_cpb if _cpb is not None
                                 else _cpa if _cpa is not None else 99)
                        _rws = [list(r) for r in _rows]
                        if 1 <= _adef <= POLISH_PAIRS_CAP:
                            _p2, _y2, _rws, _ab, _aa = _anneal_crossings(
                                nodes, edges, _rws, _p2, _y2, widths,
                                card_h, cfg, fan0=0, vis0=_adef)
                    # THE REAL DELIVERY PIPELINE, not a re-implementation:
                    # _plan_routes (edge placement rules v1 / lane machinery
                    # / er_presets) + repair chain + gate repair.  The
                    # earlier hand-rolled route_all+repair shortcut skipped
                    # the er assignment and evaluated challengers on a
                    # DIFFERENT pipeline than they would actually deliver
                    # with (measured: groundwater's neato challenger
                    # evaluated worse than it delivers -- best/0/0 in
                    # with-arm -- and the veto then kept a worse layered).
                    _apo = {} if _arc_mode == "off" else None
                    _npx, _r, _rt, _ek, _erp, _err = _plan_routes(
                        graph, nodes, edges, _p2, _y2, widths, card_h,
                        "cp-sat", {}, None, None, cfg,
                        arc_pref_override=_apo)
                    _rt, _ = _repair_chain(
                        _r, _rt, _erp, "cp-sat", cfg, nodes, edges,
                        {}, {}, {}, {})
                    from .pipeline import gate_repair as _gr2
                    _rt, _ = _gr2(_npx, edges, _rt, graph)

                    def _measure(_router, _rts):
                        # ASSEMBLE + CERTIFICATE: zero-drift measurement.
                        # Every proxy caliber (sampled press, sibling
                        # counting, router pairs) drifted from the
                        # delivered certificate at least once (education
                        # own-box press, groundwater eval-4/delivered-5) --
                        # so the finalist is measured by the exact dict
                        # and the exact gate accounting it would deliver.
                        _v4 = _assemble_v4(
                            graph, nodes, edges, _rts, _p2, _y2, widths,
                            card_h, deg0, _rws, engine, {}, None, None,
                            [], _router.final_crossing_pairs(_rts),
                            None, _erp, cfg, linestyle)
                        from .metrics import certificate_auto, \
                            scene_from_auto
                        _cert = certificate_auto(scene_from_auto(_v4),
                                                 layer="2D", graph=graph)
                        _m = _cert["metrics"]
                        return (_m["box_press_1px"],
                                _m["anchor_violations"],
                                0 if _cert["gates"].get(
                                    "edge_box_clear_ge_16") else 1,
                                _m["visual_crossings"],
                                _m["fan_visual_crossings"])
                    _def = _measure(_r, _rt)
                    # F2 / replan H6 (exclusion audit 2026-12-18): the
                    # finals caliber now INCLUDES the delivery-time
                    # joint_reroute stage.  H6 measured exactly the gap the
                    # old "NO joint_reroute here" comment papered over:
                    # credit's finalists scored 5/6/7 crossings in this
                    # caliber while the delivered canvas got 3 -- the
                    # difference was the gated-path joint_reroute
                    # (quality=True stair pool) that only the ADOPTED
                    # candidate ever received at delivery, so the comparison
                    # pipeline was not the delivery pipeline.  Fidelity arm,
                    # not a blanket sweep: it fires ONLY when this finalist's
                    # delivered defects breach the hard gates (same spirit
                    # as the delivery-time gated re-layout trigger), so
                    # clean finalists keep the exact historical path
                    # byte-for-byte.  The cost that got the stage removed
                    # (real-beer-supply-chain exceeding the 900s corpus
                    # timeout on 4 finalists x quality-router sweeps of an
                    # already-clean graph) cannot recur: a clean finalist
                    # never arms.  Ties keep the pre-joint measurement
                    # (strict improvement only, same as adoption).
                    # The delivery-time gated re-layout (and therefore its
                    # quality=True joint_reroute) only runs for core <= 10
                    # layouts -- simulating the stage on larger graphs is
                    # NOT fidelity, it models machinery the delivery would
                    # never apply (measured: the unbounded arm cost the n20
                    # scalability probe +350s vs the pre-arm engine, 738s
                    # vs 389s, without any correctness change).
                    if (len(core) <= 10 and
                            (_def[0] or _def[1] or _def[2] or _def[3] > 2)):
                        try:
                            _rq2 = Router(
                                {v: (_p2[v], _y2[v], widths[v], card_h)
                                 for v in nodes},
                                edges, cfg.clearance, cfg.pitch,
                                quality=True)
                            _rtj = _rq2.joint_reroute(dict(_rt))
                            if any(_rtj[k] is not _rt[k] for k in _rtj):
                                _dj = _measure(_rq2, _rtj)
                                if _dj < _def:
                                    _def = _dj
                        except Exception:
                            pass
                    return (_def, None)

                # FOUR finalists (card B v1.1): layered / challenger, each
                # in the arc-mode ("arc" = loop edges bow outward) and the
                # no-arc mode.  The arc rule is a PREFERENCE; when arcs
                # break a candidate's delivery (measured: groundwater's
                # only best-capable challenger neato delivered press=1
                # with arcs but best/0/0 without) the straight variant
                # wins on delivered defects -- both jacky rulings hold
                # (feasible arc > straight; a clean delivery beats a
                # decorated one).
                _finalists = []
                if _eval_needed:
                    for _label, _cand, _mode in (
                            ("layered-arc", _layered_c, "arc"),
                            ("layered-noarc", _layered_c, "off"),
                            ("chal-arc", _chal, "arc"),
                            ("chal-noarc", _chal, "off")):
                        if _cand is None:
                            continue
                        try:
                            _d, _ = _delivered_defects(
                                _cand["pos"], _cand["y"], _cand["rows"],
                                _mode)
                            _finalists.append((_d, _label, _cand, _mode))
                        except Exception:
                            continue
                    # M1-A generator-gap arm (lazy, part 2 -- the honest
                    # signal is DELIVERED, not cheap: the §7.2 lesson that
                    # cheap scores are not comparable across families).
                    # When the layered family's best delivered outcome
                    # cannot certify (visual crossings > the band-2
                    # ceiling), the planarization generator joins the
                    # comparison.  Adoption stays strict-improvement via
                    # the shared defect-tuple sort below -- a worse
                    # planarized canvas (measured: water-energy +2,
                    # credit +4, emergency +1 on the quick probe) loses
                    # and costs nothing but its own pipeline.
                    _lay_vis = min((_f[0][3] for _f in _finalists
                                    if _f[1].startswith("layered")),
                                   default=99)
                    if _dense_profile and _finalists and _lay_vis > 2:
                        try:
                            from .planarized import run_planarized
                            _pc = run_planarized(graph, widths, card_h,
                                                 cfg, relax_protected=True)
                        except Exception:
                            _pc = []
                        for _pi, _pcand in enumerate(_pc[:2]):
                            _pc2 = dict(_pcand,
                                        name="planarized:%d" % _pi)
                            for _pmode in ("arc", "off"):
                                try:
                                    # M1-A.2: no placement search for
                                    # embedding-bearing candidates (see
                                    # _delivered_defects docstring) --
                                    # delivery-honest by construction.
                                    _pd, _ = _delivered_defects(
                                        _pc2["pos"], _pc2["y"],
                                        _pc2["rows"], _pmode,
                                        _skip_placement_search=True)
                                    _finalists.append(
                                        (_pd, "planar%d-%s" % (_pi, _pmode),
                                         _pc2, _pmode))
                                except Exception:
                                    continue
                # adoption = the comparison's decision; ties keep
                # layered-arc (byte-stable for currently-winning layered
                # graphs).  layered-noarc is only reachable when it is
                # STRICTLY cleaner than layered-arc.
                _winner_label = _winner_cand = _winner_mode = None
                if _finalists:
                    _finalists.sort(key=lambda t: t[0])
                    for _d, _label, _cand, _mode in _finalists:
                        if _label == "layered-arc":
                            _winner_label, _winner_cand, _winner_mode = \
                                _label, None, "arc"
                            break
                        if _label == "layered-noarc":
                            _winner_label, _winner_cand, _winner_mode = \
                                _label, None, "off"
                            break
                        _winner_label, _winner_cand, _winner_mode = \
                            _label, _cand, _mode
                        break
                if _winner_cand is not None and \
                        _winner_cand["name"] != "layered-cpsat":
                    pos = dict(_winner_cand["pos"])
                    y = dict(_winner_cand["y"])
                    rows = [list(r) for r in _winner_cand["rows"]]
                    # keep the layered solve's solver meta (test_scalability
                    # asserts it; it also documents the baseline solve that
                    # lost the portfolio) and record the winner honestly
                    pos_meta = dict(pos_meta)
                    pos_meta["portfolio_winner"] = _winner_cand["name"]
                    if _winner_mode == "off":
                        pos_meta["arc_mode"] = "off"
                    pos_meta.update(_winner_cand.get("meta", {}))
                    mode_rules.append({
                        "tier": 5, "rule": "portfolio:%s" % _winner_cand["name"],
                        "triggered": True,
                        "reason": ("full-pipeline finalists: " +
                                   " ".join(_portfolio_trace) + " | " +
                                   " ".join("%s=%s" % (lb, d)
                                            for d, lb, _c, _m in _finalists)),
                        "trial_gate": "pass"})
                elif _winner_mode == "off":
                    # layered-noarc won: keep layered positions, deliver
                    # without loop arcs
                    pos_meta = dict(pos_meta)
                    pos_meta["arc_mode"] = "off"
                    mode_rules.append({
                        "tier": 5, "rule": "portfolio:layered-noarc",
                        "triggered": True,
                        "reason": ("full-pipeline finalists: " +
                                   " ".join(_portfolio_trace) + " | " +
                                   " ".join("%s=%s" % (lb, d)
                                            for d, lb, _c, _m in _finalists)),
                        "trial_gate": "pass"})
            except Exception:
                pass
        _timing.mark("placement_cp_sat")
        # ③b local polish (small graphs <=10 nodes): hill-climbing horizontal shifts on routing ground-truth total cost, explicitly
        # feeding routing feasibility (press/clearance/crossings) back into the placement layer
        if len(core) <= 10:
            pos, _sc, _rt = _polish(core, edges, rows, pos, y,
                                    widths, card_h, cfg)
            # -- WS3 routing-quality rework (random dense graphs: check1 crossings>2 / check3 clearance<16): when a routing hard gate fails, the
            #    layout bottleneck is not the router (the graph is planar but the placement pushes topological interleaving pairs to 3+, and greedy
            #    routing can only dodge some of them) but the "row assignment + in-row order". Trigger a deterministic (row, order) reorder -> 24px
            #    repack -> hard-gate polish, and pick the better of it and the original placement under the same evaluation caliber (never worse
            #    than the baseline). Gated trigger: layouts whose hard gates already pass (the entire classic domain, existing passing cases) get
            #    zero perturbation, output byte-for-byte unchanged.
            _r0 = Router({v: (pos[v], y[v], widths[v], card_h) for v in nodes},
                         edges, cfg.clearance, cfg.pitch)
            _routes0 = _r0.route_all()
            _pairs0 = _r0.final_crossing_pairs(_routes0)
            _clrbad0 = sum(1 for _i in _routes0.values()
                           if _i.get("min_clear") is not None
                           and _i["min_clear"] < cfg.clearance - 1e-6)
            _angbad0 = sum(1 for _i in _routes0.values()
                           if min(_i.get("ang_a", ANCHOR_MIN_DEG),
                                  _i.get("ang_b", ANCHOR_MIN_DEG)) < ANCHOR_MIN_DEG - 1e-9)
            _pressbad0 = sum(1 for _i in _routes0.values() if _i.get("press", 0))
            if _pairs0 > 2 or _clrbad0 or _angbad0 or _pressbad0:
                # The router layer's second move: joint rerouting of crossing pairs (breaks the mutual-local-optimum deadlock). quality=True is what
                # expands the stair candidate pool - gated path only; the normal path (including polish's _route_total) keeps the historical
                # candidate pool, zero perturbation for passing cases.
                _rq = Router({v: (pos[v], y[v], widths[v], card_h) for v in nodes},
                             edges, cfg.clearance, cfg.pitch, quality=True)
                _routesA = _rq.joint_reroute(dict(_routes0))
                _pairsA = _rq.final_crossing_pairs(_routesA)
                _clrbadA = sum(1 for _i in _routesA.values()
                               if _i.get("min_clear") is not None
                               and _i["min_clear"] < cfg.clearance - 1e-6)
                _angbadA = sum(1 for _i in _routesA.values()
                               if min(_i.get("ang_a", ANCHOR_MIN_DEG),
                                      _i.get("ang_b", ANCHOR_MIN_DEG)) < ANCHOR_MIN_DEG - 1e-9)
                _pressbadA = sum(1 for _i in _routesA.values() if _i.get("press", 0))
                _gate0 = (_pairs0, _clrbad0, _angbad0, _pressbad0)
                _best = (_gate0, None, None, None, _routes0)
                if (_pairsA, _clrbadA, _angbadA, _pressbadA) < _best[0]:
                    _best = ((_pairsA, _clrbadA, _angbadA, _pressbadA), pos, y, rows, _routesA)
                # The layout layer's second move: deterministic (row, order) reorder -> 24px repack -> hard-gate polish
                # -> routing -> joint reroute
                _order2 = _reorder_rows(edges, rows)
                _pos2 = _repack_x(_order2, widths, cfg)
                _y2 = dict(y)
                for _r, _vs in enumerate(_order2):
                    for _v in _vs:
                        _y2[_v] = cfg.top + _r * cfg.pitch
                _pos2, _sc2, _rt2 = _polish(core, edges, _order2, _pos2,
                                            _y2, widths, card_h, cfg,
                                            hard_gates=True)
                # ref-scrubbed: isolated nodes are not in rows (delivered on the top parking strip); the gated reorder reorders only core -
                # parking-strip coordinates are carried back as-is, so the Router's all-node keys stay complete (legacy gap: on graphs
                # with isolated nodes the gated path raised KeyError on first trigger)
                for _v in deg0:
                    _pos2.setdefault(_v, pos[_v])
                _r2 = Router({v: (_pos2[v], _y2[v], widths[v], card_h)
                              for v in nodes}, edges, cfg.clearance, cfg.pitch,
                             quality=True)
                _rt2 = _r2.route_all()
                _rt2 = _r2.joint_reroute(dict(_rt2))
                _pairs2 = _r2.final_crossing_pairs(_rt2)
                _clrbad2 = sum(1 for _i in _rt2.values()
                               if _i.get("min_clear") is not None
                               and _i["min_clear"] < cfg.clearance - 1e-6)
                _angbad2 = sum(1 for _i in _rt2.values()
                               if min(_i.get("ang_a", ANCHOR_MIN_DEG),
                                      _i.get("ang_b", ANCHOR_MIN_DEG)) < ANCHOR_MIN_DEG - 1e-9)
                _pressbad2 = sum(1 for _i in _rt2.values() if _i.get("press", 0))
                if (_pairs2, _clrbad2, _angbad2, _pressbad2) < _best[0]:
                    _best = ((_pairs2, _clrbad2, _angbad2, _pressbad2),
                             _pos2, _y2, _order2, _rt2)
                if _best[1] is None:
                    routes_final = _best[4]      # placement unchanged but the routes were swapped for better ones
                elif _best[0] < _gate0:
                    pos, y, rows = _best[1], _best[2], _best[3]
                    routes_final = _best[4]
        # stdraw20 Phase 2 + B: crossing-driven polish for n > 10 -- moves
        # only the endpoint nodes of defective edges (in-row swaps + bounded
        # shifts), scored by the REAL router crossing-pair count.  Skipped
        # when pairs <= 2 (best/certified_b candidates stay byte-stable).
        # routes_final is discarded when positions move (stale geometry).
        if len(nodes) > 10:
            try:
                pos, y, _cp_before, _cp_after = _crossing_polish(
                    nodes, edges, rows, pos, y, widths, card_h, cfg)
                if _cp_after is not None and _cp_after < _cp_before:
                    routes_final = None      # positions moved: re-route below
                    mode_rules.append({
                        "tier": 5, "rule": "crossing-polish",
                        "triggered": True,
                        "reason": (f"crossing pairs {_cp_before} -> "
                                   f"{_cp_after}"),
                        "trial_gate": "pass"})
                # Phase B: deterministic annealing from the polish optimum
                # -- row moves + Metropolis acceptance escape the greedy
                # local optima (measured: polish converges by round 2 on
                # all c-grade graphs).  Runs for every non-clean graph
                # within the despair cap (the near-miss 1-2-defect graphs
                # are exactly the ones closest to certified_b).
                _adef_b = (_cp_before if _cp_before is not None
                           else _cp_after if _cp_after is not None else 99)
                if 1 <= _adef_b <= POLISH_PAIRS_CAP:
                    pos, y, rows, _ab, _aa = _anneal_crossings(
                        nodes, edges, rows, pos, y, widths, card_h, cfg,
                        fan0=0, vis0=_adef_b)
                    if _aa < _ab:
                        routes_final = None
                        mode_rules.append({
                            "tier": 5, "rule": "anneal",
                            "triggered": True,
                            "reason": (f"defects {_ab} -> {_aa}"),
                            "trial_gate": "pass"})
            except Exception:
                pass
        # column unification (jacky aesthetic 12-19, twice-flagged:
        # b2-after "方框互相不对齐" + random-n10-i01 "为什么排列不整齐").
        # Candidate scan: all-modal snap first, then per-cluster
        # representative alternates (one cluster deviating at a time) --
        # adopt the most-unified variant whose routing ground-truth
        # gates are not worse than the incumbent; already-aligned boards
        # are a byte-stable no-op.
        try:
            _cls, _cnt = _column_clusters(pos, cfg)
            if _cls and len(_cls) > 1:

                def _gates(_p):
                    _r = Router({v: (_p[v][0], _p[v][1], widths[v], card_h)
                                 for v in nodes}, edges, cfg.clearance,
                                cfg.pitch, quality=True)
                    _rt = _r.joint_reroute(dict(_r.route_all()))
                    return (_r.final_crossing_pairs(_rt),
                            sum(1 for _i in _rt.values()
                                if _i.get("min_clear") is not None
                                and _i["min_clear"] < cfg.clearance - 1e-6),
                            sum(1 for _i in _rt.values()
                                if min(_i.get("ang_a", ANCHOR_MIN_DEG),
                                       _i.get("ang_b", ANCHOR_MIN_DEG))
                                < ANCHOR_MIN_DEG - 1e-9),
                            sum(1 for _i in _rt.values()
                                if _i.get("press", 0))), _rt

                _opts = _column_rep_candidates(_cls, _cnt)
                _gateC, _rtC = _gates(pos)
                _best = None                     # (|reps|=unified cols, gate, pos, rt)
                _tried = 0
                _modal = [o[0] for o in _opts]
                _scan = [tuple(_modal)]
                for ci in range(len(_cls)):
                    for alt in _opts[ci][1:]:
                        _v = list(_modal)
                        _v[ci] = alt
                        _scan.append(tuple(_v))
                for _reps in _scan:
                    if _tried >= 24:
                        break
                    _tried += 1
                    _pU = _column_snap(pos, _cls, list(_reps))
                    _xsU = len({p[0] for p in _pU.values()})
                    if _xsU >= len({p[0] for p in pos.values()}):
                        continue                 # not an alignment gain
                    _gateU, _rtU = _gates(_pU)
                    if _gateU <= _gateC and (
                            _best is None or (_xsU, _gateU) < _best[0]):
                        _best = ((_xsU, _gateU), _pU, _rtU)
                    if _gateU == _gateC and _xsU == len(_cls):
                        break                    # fully unified and clean
                if _best is not None:
                    _xs_before = len({p[0] for p in pos.values()})
                    pos = _best[1]
                    routes_final = _best[2]
                    mode_rules.append({
                        "tier": 5, "rule": "column-unify",
                        "triggered": True,
                        "reason": ("distinct xs %d -> %d (gate %s -> %s)"
                                   % (_xs_before, _best[0][0],
                                      _gateC, _best[0][1])),
                        "trial_gate": "pass"})
        except Exception:
            pass
        _timing.mark("polish_gated_reorder")

    return (pos, y, rows, deg0, engine, pos_meta, constructed, mode_rules,
            routes_final)


def _card_metrics(graph, nodes, cfg: AutoConfig):
    """① box-boundary ground truth (layout side): real font metrics +
    conservative padding.  Returns (widths, card_h); card_h is the uniform
    card height (max over nodes, cfg fallback on an empty graph)."""
    widths, heights = {}, {}
    for v in nodes:
        nd = graph.id2node()[v]
        w, h = textmetrics.card_size(nd.label, nd.value, cfg.fs_title, cfg.fs_value,
                                     min_w=cfg.card_min_w,
                                     value_pad=cfg.value_pad_extra)
        widths[v], heights[v] = w, h
    card_h = max(heights.values()) if heights else cfg.card_h
    return widths, card_h


def _validate_same_rank(nodes, edges, deg0, same_rank):
    """same_rank hint validation (card m2, fail fast): unknown ids,
    overlapping groups, members without edges (the parking strip cannot
    honor a rank pin).  Raises ValueError with the conflict path."""
    known = set(nodes)
    owner = {}
    for gi, grp in enumerate(same_rank):
        if not grp:
            raise ValueError(f"same_rank group #{gi} is empty")
        for v in grp:
            if v not in known:
                raise ValueError(f"same_rank group #{gi}: unknown node id "
                                 f"{v!r}")
            if v in deg0:
                raise ValueError(f"same_rank group #{gi}: node {v!r} has no "
                                 f"edges (parking-strip nodes cannot take a "
                                 f"rank pin)")
            if v in owner:
                raise ValueError(
                    f"same_rank group #{gi}: node {v!r} is already in group "
                    f"#{owner[v]} (overlapping groups); conflict path: "
                    f"{same_rank[owner[v]]} vs {grp}")
            owner[v] = gi


def _same_rank_contract(core, edges, same_rank):
    """Contract same_rank groups for layering (card m1): each group is
    represented by its first member; intra-group edges are dropped (they
    become flat same-row edges at routing, which the router handles);
    cross-group edges redirect to representatives.  Returns
    (core2, edges2, rep_of, order_chains) where order_chains are the
    consecutive member pairs encoding left-to-right placement (m4)."""
    rep_of = {}
    order_chains = []
    members_of = {}
    # m5 written caliber (GLM-5.4 fourth review, mandatory): the CP-SAT
    # abstract model does NOT count flat-edge crossings -- intra-group edges
    # are dropped from the layering edge list below, so they never enter
    # einfo/cross_vars.  Consequence: hinted placements optimize interleaved
    # (strictly-cross-layer) pairs only; flat-edge conflicts are handled by
    # the router's same-row channels (proven by the human-board replays).
    # The S1 regression (chain hints, 2/3 boards worse) is consistent with
    # this caliber; see handoff 2026-12-14 for the probe data.
    for grp in same_rank:
        rep = grp[0]
        members_of[rep] = list(grp)
        for v in grp:
            rep_of[v] = rep
        for i in range(len(grp) - 1):
            order_chains.append((grp[i], grp[i + 1]))
    seen = set()
    core2 = []
    for v in core:
        r = rep_of.get(v, v)
        if r not in seen:
            seen.add(r)
            core2.append(r)
    edges2 = []
    seen_e = set()
    for (a, b) in edges:
        ra, rb = rep_of.get(a, a), rep_of.get(b, b)
        if ra == rb:
            continue          # intra-group flat edge: layering drops it
        if (ra, rb) in seen_e:
            continue          # parallel redirects collapse (deterministic)
        seen_e.add((ra, rb))
        edges2.append((ra, rb))
    # expand representatives back into core list position order
    core2 = []
    seen = set()
    for v in core:
        r = rep_of.get(v, v)
        if r in seen:
            continue
        seen.add(r)
        core2.append(r)
        for m in members_of.get(r, []):
            if m != r and m not in seen:
                seen.add(m)
                core2.append(m)
    return core2, edges2, rep_of, order_chains, members_of


def _layered_placement(core, nodes, edges, deg0, widths, cfg: AutoConfig,
                       linestyle):
    """② layering (cycle breaking + longest path + empty-layer compression)
    + ③ placement (CP-SAT/construct x positions + even-row y + the isolated
    node parking strip).  The default layered path of the mode chain."""
    chains = None
    members_of = None
    if cfg.same_rank:
        # same_rank hints (card m1/m2): contract groups for layering, then
        # expand members back at their representative's layer.  Intra-group
        # edges drop out of the layering (they become flat same-row edges
        # at routing).
        _validate_same_rank(nodes, edges, deg0, cfg.same_rank)
        core_l, edges_l, rep_of, chains, members_of = _same_rank_contract(
            core, edges, cfg.same_rank)
        _, dag = _cycle_break(core_l, edges_l)
        layer = _layers(core_l, dag)
        for rep, ms in members_of.items():
            for m in ms:
                layer[m] = layer[rep]
        nrow = max(layer.values()) + 1 if core_l else 1
        rows = [[v for v in core if layer.get(v, 0) == r]
                for r in range(nrow)]
    else:
        _, dag = _cycle_break(core, edges)
        layer = _layers(core, dag)
        nrow = max(layer.values()) + 1 if core else 1
        rows = [[v for v in core if layer[v] == r] for r in range(nrow)]
    rows = [r for r in rows if r]
    _timing.mark("layering")

    pos, engine, pos_meta = _solve_positions(core, rows, widths, cfg,
                                             linestyle, edges,
                                             same_rank_chains=chains)
    # card m3 (verification record): same_rank hint satisfaction measured on
    # the solved positions -- group members share one row (y) and follow the
    # hint list's left-to-right order (x).  Written into pos_meta so the
    # delivery certificate can verify; hints absent -> key absent.
    if cfg.same_rank:
        _sat, _viol = True, []
        for grp in cfg.same_rank:
            ys = {round(y[v], 1) for v in grp if v in y}
            if len(ys) > 1:
                _sat = False
                _viol.append(f"{'/'.join(grp)}: y spread {sorted(ys)}")
            for i in range(len(grp) - 1):
                u, v = grp[i], grp[i + 1]
                if u in pos and v in pos and pos[u][0] > pos[v][0]:
                    _sat = False
                    _viol.append(f"{u}->{v}: x-order violated "
                                 f"({pos[u][0]:.0f} > {pos[v][0]:.0f})")
        if isinstance(pos_meta, dict):
            pos_meta["same_rank_verification"] = {
                "satisfied": _sat, "violations": _viol[:10],
                "groups": [list(g) for g in cfg.same_rank]}

    # y coordinates (even rows -> the foundation of the regularity gate)
    y = {v: cfg.top + r * cfg.pitch for r, vs in enumerate(rows) for v in vs}
    # parking strip for isolated nodes: evenly laid out at the top (24px column snap for small graphs, consistent with the regularity gate)
    if deg0:
        total = sum(widths[v] for v in deg0) + cfg.min_gap * (len(deg0) + 1)
        cw = _content_w(rows, widths, cfg)
        cur = max(cfg.margin, (cw - total) / 2)
        snap = cfg.snap_regular if len(nodes) <= 10 else cfg.grid
        for v in deg0:
            pos[v] = int(round((cur + widths[v] / 2) / snap)) * snap
            y[v] = cfg.park_y
            cur += widths[v] + cfg.min_gap
    return pos, y, rows, engine, pos_meta


def _loop_arc_sides(nodes_px, edges, loops):
    """stdraw20 line-style ruling (jacky 2026-11-21): LOOP edges bow
    OUTWARD as arcs -- an irregular loop-dominant graph then reads as a
    circle -- everything else stays straight (concise, short).
    Returns {edge_idx: (+1|-1)} (+1 = left of a->b, the router's arc-side
    convention) for loop edges whose outward side agrees across every
    declared loop containing them; conflicting loops get no preference.
    Aesthetic rule §2.4: same-loop edges bulging outward consistently
    close the loop visually."""
    sides = {}
    if not loops:
        return sides
    eidx = {}
    for i, (a, b) in enumerate(edges):
        eidx[(a, b)] = i
        eidx[(b, a)] = i
    for lp in loops:
        seq = [v for v in lp.nodes if v in nodes_px]
        n = len(seq)
        if n < 3:
            continue
        cx = sum(nodes_px[v][0] for v in seq) / n
        cy = sum(nodes_px[v][1] for v in seq) / n
        for k in range(n):
            x, y = seq[k], seq[(k + 1) % n]
            i = eidx.get((x, y))
            if i is None:
                continue
            ax, ay = nodes_px[x][0], nodes_px[x][1]
            bx, by = nodes_px[y][0], nodes_px[y][1]
            # side of the loop centroid relative to the a->b chord
            cr = (bx - ax) * ((ay + by) / 2.0 - cy) - \
                 (by - ay) * ((ax + bx) / 2.0 - cx)
            side = 1 if cr > 0 else -1
            if sides.get(i) not in (None, side):
                sides[i] = None          # two loops disagree: no preference
            else:
                sides[i] = side
    return {i: s for i, s in sides.items() if s is not None}


def _route_edges(graph, nodes, edges, pos, y, widths, card_h, engine,
                 constructed, routes_final, manual, cfg: AutoConfig,
                 arc_pref_override="__compute__"):
    """Thin delegator (W6): the ④ routing stage body lives in _plan_routes
    so the dormant pipeline layer can reuse the SAME delivery machinery
    (candidate pool on preset endpoints + bounded re-enumeration + the
    graph-level legacy probe) without duplication."""
    return _plan_routes(graph, nodes, edges, pos, y, widths, card_h, engine,
                        constructed, routes_final, manual, cfg,
                        arc_pref_override=arc_pref_override)


def _plan_routes(graph, nodes, edges, pos, y, widths, card_h, engine,
                  constructed, routes_final, manual, cfg: AutoConfig,
                 arc_pref_override="__compute__"):
    """④ routing: candidate-pool planning + the edge placement rules v1
    wiring (assign/validate, bounded re-enumeration, the graph-level
    legacy probe).  Returns (nodes_px, router, routes, er_kinds,
    er_presets, er_report).
    """
    # ④ routing (straight/arc first-class, boxes do not press lines) + WS3 theoretical caliber (final-route crossing pairs)
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    # Edge placement rules v1 (docs/edge-placement-rules-v1.md): on the
    # AUTO path (manual=None) every endpoint is pre-assigned to a standard
    # anchor by the edgerules decision layer BEFORE routing (spec §2:
    # first the anchors, then the lines).  Manual layouts keep the legacy
    # routing (user authority over endpoints).
    er_kinds = None
    er_presets = None
    er_report = None
    # Scope: v1 governs the LAYERED engine path only ("cp-sat" / "construct"
    # placements).  The constructed placement engines (ring / column / comb /
    # spine / symmetric / bowtie) deliver their own disciplined geometry with
    # registered anchor calibers and CI-frozen behavior -- pre-assigning
    # generic anchors there fights the construction and breaks the frozen
    # gates (measured: whole classic corpus uncertified).  Their exemption is
    # documented in docs/edge-placement-rules-v1.md §14/§15.
    if manual is None and engine in ("cp-sat", "construct"):
        from . import edgerules as _er
        er_kinds = _er.loop_edge_kinds(getattr(graph, "loops", []), edges)
        er_presets, er_report = _er.assign(nodes_px, edges, er_kinds)
        # spec §4: hard gates rank above the rules — presets whose fixed
        # chord would make a hard gate unachievable (tangential exit /
        # un-detourable press) fall back to the legacy candidate pool with
        # an honest violation record.
        _er_drop = _er.validate_presets(nodes_px, edges, er_presets, cfg.clearance)
        if _er_drop:
            for _i in sorted(_er_drop):
                er_report["violations"].append(
                    {"edge": "%s->%s" % (edges[_i][0], edges[_i][1]), "rule": 0,
                     "detail": "hard-gate precedence: preset dropped, legacy pool used"})
                er_presets.pop(_i, None)

    def _er_gate_tuple(rt_obj, rts):
        """Hard-gate tuple used to compare deliveries honestly: hard-gate
        BREACHES are absolute (press / clearance / anchor-angle / crossings
        over budget) and rank above the raw counts (spec §4: all hard gates
        are equal-rank; any breach dominates a breach-free delivery).
        Breach COUNTS rank above the raw crossing count -- ordering the raw
        crossings first let a delivery with fewer crossings but strictly
        worse breach counts (press 8 / angle 12 vs 3 / 6, measured on
        random-n20-i00) win the comparison, so the graph-level exemption
        could never fire."""
        from .routing import ANCHOR_MIN_DEG
        prs = rt_obj.final_crossing_pairs(rts)
        clrbad = sum(1 for _i in rts.values()
                     if _i.get("min_clear") is not None
                     and _i["min_clear"] < cfg.clearance - 1e-6)
        angbad = sum(1 for _i in rts.values()
                     if min(_i.get("ang_a", ANCHOR_MIN_DEG),
                            _i.get("ang_b", ANCHOR_MIN_DEG)) < ANCHOR_MIN_DEG - 1e-9)
        pressbad = sum(1 for _i in rts.values() if _i.get("press", 0))
        return (pressbad > 0, clrbad > 0, angbad > 0, prs > 2,
                pressbad, clrbad, angbad, prs)

    def _er_involved_edges(rt_obj, rts):
        """Edge indices involved in final crossing pairs (spec §5 step 7)."""
        items = sorted(rts.items())
        inv = set()
        for a in range(len(items)):
            ia, info_a = items[a]
            ea = rt_obj.edges[ia]
            for b in range(a + 1, len(items)):
                ib, info_b = items[b]
                eb = rt_obj.edges[ib]
                if ea[0] in eb or ea[1] in eb:
                    continue
                if rt_obj._poly_cross(info_a["points"], info_b["points"]):
                    inv.add(ia)
                    inv.add(ib)
        return sorted(inv)

    # stdraw20 line-style ruling: loop edges bow outward (n > 10; the
    # n <= 10 domain is frozen at the human level).  arc_pref_override
    # (from the portfolio's arc_mode decision): None = compute; {} =
    # disabled (the no-arc finalist won); non-empty dict = use as-is.
    if isinstance(arc_pref_override, dict):
        _arc_pref = arc_pref_override or None
    else:
        _arc_pref = _loop_arc_sides(nodes_px, edges,
                                    getattr(graph, "loops", [])) \
            if len(nodes) > 10 else None
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch, presets=er_presets,
                    arc_pref=_arc_pref, analytic_arcs=manual is not None)
    routes = router.route_all()
    if er_presets is not None:
        # spec §5 step 7: bounded deterministic local re-enumeration for
        # edges still involved in crossings (<= 3 rounds; each round's
        # candidate pool includes the joint_reroute fallback machinery).
        _er_best = (_er_gate_tuple(router, routes), er_presets, routes)
        for _er_round in (1, 2, 3):
            _er_inv = _er_involved_edges(router, _er_best[2])
            if not _er_inv:
                break
            from . import edgerules as _er
            _er_alts = _er.alternate_presets(nodes_px, edges, er_kinds,
                                             _er_best[1], _er_inv, _er_round)
            if _er_alts is None:
                break
            _r2 = Router(nodes_px, edges, cfg.clearance, cfg.pitch,
                         presets=_er_alts)
            _rt2 = _r2.joint_reroute(_r2.route_all())
            if _er_gate_tuple(_r2, _rt2) < _er_best[0]:
                _er_best = (_er_gate_tuple(_r2, _rt2), _er_alts, _rt2)
        er_presets, routes = _er_best[1], _er_best[2]
        er_report = dict(er_report, violations=er_report["violations"] + _er.audit_delivery(er_presets, routes, edges))
        # spec §4 (graph level): honest comparison against the FULL legacy
        # delivery (route_all + repair chain).  The legacy repair passes are
        # what historically fix press/clearance after route_all, so a bare
        # route_all comparison would misjudge.  Probe replicates the chain;
        # on fallback the main repair section re-runs the real chain from
        # scratch (probe result discarded -> legacy bytes stay identical).
        _router_lg = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
        _rt_lg = _router_lg.route_all()
        if routes_final is not None:
            # gated reorder won at placement time: the honest legacy baseline
            # is ITS delivery (deep-copied — the probe passes mutate routes)
            _rt_lg = {_i: _clone_route(_r) for _i, _r in routes_final.items()}
        _frz = set()
        for _i, (_ea, _eb) in enumerate(edges):
            if constructed.get((_ea, _eb)) is not None:
                _frz.add(_i)
        _rt_lg = _router_lg.coincide_reroute(_rt_lg, frozen=_frz)
        _rt_lg = _router_lg.midband_reanchor(_rt_lg, frozen=_frz)
        _rt_lg = _router_lg.fan_spread(_rt_lg, frozen=_frz)
        _rt_lg = _router_lg.mutual_arrival_flip(_rt_lg, frozen=_frz)
        _snap_rep = _router_lg.anchor_snap(_rt_lg)
        if _snap_rep is not None:
            _rt_lg = _router_lg.lens_joint_reassign(
                _rt_lg, _snap_rep.get("lens_pairs", []))
            _rt_lg = _router_lg.mutual_arrival_flip(_rt_lg, enhanced_gates=True)
        if _er_gate_tuple(_router_lg, _rt_lg) < _er_gate_tuple(router, routes):
            er_report["exempt"] = True
            er_report["violations"].append(
                {"edge": "*", "rule": 0,
                 "detail": "graph-level exemption: legacy delivery wins the hard-gate tuple"})
            er_presets = None
            router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
            routes = router.route_all()
            if routes_final is not None:
                routes = routes_final
    elif routes_final is not None:
        routes = routes_final
    return nodes_px, router, routes, er_kinds, er_presets, er_report


def _table_veto(router, routes, graph, skip=()):
    """Routing-exit veto of the joint decision table (edgestyle §21).

    On the final canvas, every edge whose delivered line shape contradicts
    the table -- on a row that recorded no yield -- is re-served in the
    table's shape when that shape is deliverable here.  "Deliverable" is
    one instrument, stdraw.edgefacts: the table's feasibility facts ARE the
    veto's acceptance (both endpoints on the 16 standard anchors -- the
    certificate's anchors_standard gate; the router's evaluation in honest
    mode, the standard anchors sitting 3px inside the border; the table's
    hard gates read absolutely -- box press 0, crossings 0 in the router's,
    the sibling and the visual caliber, raw-border clearance, certificate
    departure angle, mutual-pair separation -- and, against the delivered
    route, own-box body intrusion and line-line coincidence not up), so a
    verdict on an owner-ruled row is
    servable by construction and the veto picks the first minimum score
    among the very candidates the facts were measured on (the same
    generator, band and forced flag).  When nothing is servable the canvas
    stays byte-identical.  Served shapes: line and arc.  Not served, by
    design: yielded rows (the axis family and honest fallbacks), the
    mutual-pair forms (lens / rail) and detour verdicts (no candidate
    generator puts a detour on the standard anchors).  Edges are visited
    in index order, each measured on the canvas as it stands then.
    Deterministic: fixed edge order, candidate order, first minimum score.
    Returns the served records.
    """
    from . import edgefacts as ef
    nodes = {v: (p[0], p[1], p[2] * 2.0, p[3] * 2.0)
             for v, p in router.N.items()}
    edges = router.edges
    ctx = ef.canvas_context(nodes, edges)
    loops = getattr(graph, "loops", [])
    served = []
    for i in sorted(routes):
        if i in skip:
            continue
        a, b = edges[i]
        facts, dec, dl = ef.measure_edge(router, routes, i, loops, ctx,
                                         nodes)
        if dec.style == dl or dec.yielded:
            continue
        ok = ef.servable_style(router, routes, i, facts, dec.style)
        if not ok:
            continue          # a detour verdict, a pair form, nothing servable
        _score, info = min(ok, key=lambda t: t[0])
        routes[i] = info
        served.append({"edge": "%s->%s" % (a, b), "from": dl,
                       "to": dec.style, "note": dec.note})
    return served


def _visual_hotspot_reroute(router, routes, edges, clearance, skip=(),
                            max_rounds=8):
    """Certificate-caliber hotspot reroute (stdraw20 dense frontier,
    2026-11-24): count every edge's VISUAL crossings on the final canvas
    (metrics 1a caliber -- fan pairs included, shared-endpoint touches
    exempt) and re-route the worst edge against the FULL canvas; a
    candidate is served only when it STRICTLY reduces the total visual
    crossing count without breaking a floor gate (box press / clearance /
    anchor angles / mutual-pair separation).  Bounded rounds,
    deterministic candidate order; an already-optimal canvas stays
    byte-identical (no reducing candidate -> no change).

    Measured feasibility (water-energy-food pop->enerdem): no candidate
    removes its 5 crossings without pressing a box -- the pass converges
    there and the residual belongs to the placement layer; the target
    shape is climate-policy (one edge x 2 crossings at the band
    boundary).  Returns (before, after)."""
    from .routing import (ANCHOR_MIN_DEG, PRESS_MARGIN, dist_point_rect,
                          sample_polyline, seg_cross)
    total0 = len(router.visual_crossing_pairs(routes))
    total = total0
    for _round in range(max_rounds):
        pairs = router.visual_crossing_pairs(routes)
        if not pairs:
            break
        cnt = {}
        for i, j in pairs:
            cnt[i] = cnt.get(i, 0) + 1
            cnt[j] = cnt.get(j, 0) + 1
        improved = False
        order = sorted(cnt.items(), key=lambda t: (-t[1], t[0]))
        for i, _c in order:
            if i in skip:
                continue
            a, b = edges[i]
            base = {}
            for k, o in routes.items():
                if k == i:
                    continue
                s = list(zip(o["points"][:-1], o["points"][1:]))
                bb = [(min(p[0], q[0]), min(p[1], q[1]),
                       max(p[0], q[0]), max(p[1], q[1])) for p, q in s]
                base[k] = (s, bb)
            cur_total = len(router.visual_crossing_pairs(routes))
            best = None
            # the reroute-channel pool is a SUPERSET of _candidates (adds
            # the mutual vg separation variants) -- the S3-wef water->desal
            # wrap had gate-clean separations there that the base pool
            # lacked.
            for cand in router._reroute_candidates(a, b, i):
                sc, info = router._evaluate(cand, a, b, base, None)
                if info is None or info.get("press", 1):
                    continue
                mc = info.get("min_clear")
                if mc is not None and mc < clearance - 1e-6:
                    continue
                if min(info.get("ang_a", ANCHOR_MIN_DEG),
                       info.get("ang_b", ANCHOR_MIN_DEG)) \
                        < ANCHOR_MIN_DEG - 1e-9:
                    continue
                # mutual-pair floor (same caliber as the sweeps)
                j = router.eidx.get((b, a))
                if j is not None and j in routes and j != i:
                    from .routing import min_pair_dist
                    md = min_pair_dist(sample_polyline(info["points"], step=4),
                                       sample_polyline(routes[j]["points"],
                                                       step=4))
                    if md is not None and md < 4.0:
                        continue
                trial = dict(routes)
                trial[i] = info
                new_total = len(router.visual_crossing_pairs(trial))
                if new_total >= cur_total:
                    continue
                key = (new_total, sc)
                if best is None or key < best[0]:
                    best = (key, i, info)
            if best is not None:
                routes[best[1]] = best[2]
                total = best[0][0]
                improved = True
                break
        if not improved:
            break
    return (total0, total)


def _p3_face_slot_pass(nodes_px, widths, card_h, edges, routes, router,
                       from_meta=None):
    """P3-0 (GLM-5.4 verdict 2026-12-16 §3.2, jacky GO): face-slot
    allocation + anchor-membership guarantee on the hint/manual path.

    Scans delivered endpoints off their box's 16-standard-anchor set
    (metrics accounting: 0.75px per-axis, anchors.py caliber), clusters
    them per node, and for each cluster -- in fixed budget order --
    tries standard-anchor candidates (nearest-first, deterministic ties
    by ANCHOR_IDS order).  A candidate allocation is accepted only when
    the delivered-canvas FLOOR TUPLE does not regress (own-box + other-box
    press incl. 1px margin / edge-box clearance / departure smoothness /
    line coincidence / crossing count -- the same accounting the
    certificate measures) while the canvas-wide membership violation
    count strictly decreases.  Line and arc routes only; other kinds
    (vg / poly / waypoints) are recorded honestly and skipped.  Budget =
    the number of violating clusters at pass start (fixed, no retry) --
    the round-5 short-card discipline.

    Runs only on the manual/hint path (call site gates on `manual is
    not None`); a canvas with no violations returns byte-identical.
    """
    from .metrics import (_anchor_tangent_angle, _coincidence_span,
                          COINCIDE_SPAN as _COINCIDE_SPAN)
    from .routing import quad_points as _qp, seg_cross as _seg_cross

    def coin_delivered():
        """Line-coincidence pairs on DELIVERED (2px-quantized) geometry --
        the certificate caliber.  The router's own counter runs unquantized:
        two lines 0.5px apart read non-coincident pre-quantization but
        collapse onto the same grid line post-quantization (measured on
        climate k23: every re-slot read coin=1 under the router guard while
        the certificate saw the delivered coincidence)."""
        n = 0
        items = sorted(routes.keys())
        P = {i: [(_dq(px), _dq(py))
                 for px, py in _sample_polyline(routes[i]["points"])]
             for i in items}
        for a in range(len(items)):
            sa = P[items[a]]
            for b in range(a + 1, len(items)):
                sb = P[items[b]]
                if _coincidence_span(sa, sb, 4.0) > _COINCIDE_SPAN:
                    n += 1
        return n

    def boxes():
        # nodes_px entries are (x, y, w, h) -- center + full extents
        out = {}
        for v, (x, y, w, h) in nodes_px.items():
            out[v] = (x, y, w / 2.0, h / 2.0)
        return out

    BOX = boxes()

    def on_set(v, p):
        cx, cy, hw, hh = BOX[v]
        return any(abs(ax - p[0]) <= 0.75 and abs(ay - p[1]) <= 0.75
                   for _aid, ax, ay in _standard_anchors(cx, cy, hw, hh))

    # -- scan violations (canvas-wide membership) --------------------
    # line/arc endpoints move in place; vg/poly routes take a short lead-in
    # segment (new anchor -> old point -> rest unchanged) so the router's
    # orthogonal body stays intact; "waypoints" deliver ON the set by
    # construction and are skipped.
    MOVE_KINDS = ("line", "arc", "vg", "poly")
    clusters = {}                      # node -> [(edge_idx, end, dist)]
    for i, (a, b) in enumerate(edges):
        r = routes.get(i)
        if r is None or r.get("kind") not in MOVE_KINDS:
            continue
        for end, v in (("a", a), ("b", b)):
            p0 = r["points"][0] if end == "a" else r["points"][-1]
            if on_set(v, p0):
                continue
            cx, cy, hw, hh = BOX[v]
            _aid, ax, ay = _nearest_anchor(cx, cy, hw, hh, p0[0], p0[1])
            clusters.setdefault(v, []).append(
                (i, end, math.hypot(ax - p0[0], ay - p0[1])))
    # (no early return: phase 2 runs even when membership is clean)

    # -- floor probe (single-edge incremental, certificate accounting) --
    # Visual-pair guard mirrors the certificate's VISUAL counter: all pairs
    # incl. shared-endpoint fan pairs, strict seg_cross, 2px-quantized
    # delivered sampling.  Router-theory pairs and the graph-theory counter
    # both miss fan crossings (measured on k00: v 1->2 slipped through both
    # guards).  Per-move cost is one edge against the canvas with bbox
    # prefiltering; press/clear/smooth are that edge's own accounting
    # (earlier accepted moves keep their verified geometry -- only the
    # moved edge changes).
    S = {}                              # edge idx -> quantized samples

    def samples(i):
        if i not in S:
            S[i] = [(_dq(px), _dq(py))
                    for px, py in _sample_polyline(routes[i]["points"])]
        return S[i]

    def bbox_of(i):
        pts = samples(i)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))

    BB = {}

    def pairs_of(i):
        """Visual crossing pairs involving edge i (fan pairs included),
        polyline-bbox prefiltered."""
        bi = bbox_of(i)
        pi = samples(i)
        segs_i = list(zip(pi[:-1], pi[1:]))
        n = 0
        for j in routes:
            if j == i:
                continue
            bj = bbox_of(j)
            if bi[2] < bj[0] or bj[2] < bi[0] or bi[3] < bj[1] or bj[3] < bi[1]:
                continue
            pj = samples(j)
            hit = False
            for s1 in segs_i:
                for s2 in zip(pj[:-1], pj[1:]):
                    if _seg_cross(s1[0], s1[1], s2[0], s2[1]):
                        hit = True
                        break
                if hit:
                    break
            if hit:
                n += 1
        return n

    def edge_floor(i):
        """Press / own-box / clearance / smoothness for one edge."""
        a, b = edges[i]
        r = routes[i]
        pts = samples(i)
        press = 0
        min_clear = None
        smooth_bad = 0
        for v, (cx, cy, hw, hh) in BOX.items():
            if v in (a, b):
                continue
            dmin = min(_dist_point_rect(px, py, cx, cy, hw, hh)
                       for (px, py) in pts)
            if dmin <= 0:
                press += 1
                break
            dmin1 = min(_dist_point_rect(px, py, cx, cy,
                                         hw + _PRESS_MARGIN,
                                         hh + _PRESS_MARGIN)
                        for (px, py) in pts)
            if dmin1 <= 0:
                press += 1
                break
            min_clear = dmin if min_clear is None else min(min_clear, dmin)
        for v, end_key in ((a, "a"), (b, "b")):
            cx, cy, hw, hh = BOX[v]
            qi = r["points"][0] if end_key == "a" else r["points"][-1]
            if _dist_point_rect(qi[0], qi[1], cx, cy, hw, hh) > 0.75:
                continue
            q0, q1 = pts[0], pts[-1]
            qn = pts[1] if end_key == "a" else pts[-2]
            dep = (qn[0] - qi[0], qn[1] - qi[1])
            dn = math.hypot(*dep)
            if dn < 1e-9:
                smooth_bad += 1
                continue
            interior = any(
                _dist_point_rect(px, py, cx, cy, hw + _PRESS_MARGIN,
                                 hh + _PRESS_MARGIN) <= 0
                and (px - qi[0]) * dep[0] + (py - qi[1]) * dep[1] <= 0.0
                for (px, py) in pts[1:-1]
                if math.hypot(px - q0[0], py - q0[1]) > 6.0 and
                math.hypot(px - q1[0], py - q1[1]) > 6.0)
            if interior:
                press += 1
            ang = _anchor_tangent_angle(
                {"x": cx, "y": cy, "w": 2 * hw, "h": 2 * hh}, qi,
                (dep[0] / dn, dep[1] / dn))
            if ang < ANCHOR_MIN_DEG:
                smooth_bad += 1
        return press, min_clear, smooth_bad

    def viol_count():
        n = 0
        for i, (a, b) in enumerate(edges):
            r = routes.get(i)
            if r is None:
                continue
            for end, v in (("a", a), ("b", b)):
                p0 = r["points"][0] if end == "a" else r["points"][-1]
                if not on_set(v, p0):
                    n += 1
        return n

    viol_before = viol_count()
    base_coin = coin_delivered()

    # -- phase 1: membership clusters ---------------------------------
    recs = []
    for v in sorted(clusters):
        ends = clusters[v]
        cx, cy, hw, hh = BOX[v]
        cands_all = _standard_anchors(cx, cy, hw, hh)
        records = []
        accepted = 0
        for (i, end, dist) in sorted(ends, key=lambda t: (-t[2], t[0])):
            p0 = routes[i]["points"][0] if end == "a" else \
                routes[i]["points"][-1]
            pre_pairs = pairs_of(i)
            cands = sorted(cands_all,
                           key=lambda p: (math.hypot(p[1] - p0[0],
                                                     p[2] - p0[1]),
                                          ANCHOR_IDS.index(p[0])))
            done = False
            for _aid, ax, ay in cands[:8]:
                if abs(ax - p0[0]) <= 0.75 and abs(ay - p0[1]) <= 0.75:
                    continue                      # already there
                old_pts = list(routes[i]["points"])
                kind = routes[i]["kind"]
                pa = [float(ax), float(ay)]
                if kind == "arc" and routes[i].get("ctrl"):
                    if end == "a":
                        routes[i]["points"] = [
                            [float(x), float(y)]
                            for x, y in _qp(pa, routes[i]["ctrl"],
                                            old_pts[-1],
                                            max(len(old_pts) - 1, 2))]
                    else:
                        routes[i]["points"] = [
                            [float(x), float(y)]
                            for x, y in _qp(old_pts[0], routes[i]["ctrl"],
                                            pa,
                                            max(len(old_pts) - 1, 2))]
                elif kind in ("vg", "poly"):
                    # lead-in: new anchor -> old point -> unchanged body
                    if end == "a":
                        routes[i]["points"] = [pa, list(p0)] + old_pts[1:]
                    else:
                        routes[i]["points"] = old_pts[:-1] + [list(p0), pa]
                elif end == "a":
                    routes[i]["points"][0] = pa
                else:
                    routes[i]["points"][-1] = pa
                S.pop(i, None)
                BB.clear()
                post_press, post_clear, post_smooth = edge_floor(i)
                post_pairs = pairs_of(i)
                better = (post_press == 0 and post_smooth == 0
                          and (post_clear is None or post_clear >= 16.0)
                          and post_pairs <= pre_pairs
                          and coin_delivered() <= base_coin
                          and viol_count() < viol_before)
                if better:
                    accepted += 1
                    done = True
                    records.append({"edge": f"{edges[i][0]}->{edges[i][1]}",
                                    "end": end,
                                    "from": [round(p0[0], 1), round(p0[1], 1)],
                                    "to": [_aid, round(ax, 1), round(ay, 1)]})
                    break
                # revert this candidate
                routes[i]["points"] = old_pts
                S.pop(i, None)
                BB.clear()
            if not done:
                records.append({"edge": f"{edges[i][0]}->{edges[i][1]}",
                                "end": end, "unresolved": True,
                                "dist": round(dist, 1)})
        recs.append({"node": v, "ends": len(ends), "accepted": accepted,
                     "moves": records})

    # -- phase 2: coincidence-driven slot re-assignment ----------------
    # A line-coincidence pair whose endpoints are ALL on the 16-anchor set
    # (membership phase done) is resolved by moving ONE endpoint of the
    # pair to a DIFFERENT standard anchor of its own box: membership is
    # preserved by construction, the two lines separate, and the floor
    # guards (press/smooth/clear/visual-pairs/viol) hold.  Budget = the
    # number of coincident pairs at phase start (fixed, no retry).
    recs_coin = []
    moved_coin = 0
    base_coin2 = coin_delivered()
    coin_pairs = [(ci, cj) for (ci, cj, _s) in
                  router._route_coincide_pairs(routes)]
    pre_pairs_snap = {}

    def pre_pairs_snapshot(i):
        if i not in pre_pairs_snap:
            pre_pairs_snap[i] = pairs_of(i)
        return pre_pairs_snap[i]
    for (ci, cj) in coin_pairs:
        fixed = False

        def apply_end(i, end, pa, old_pts):
            kind = routes[i]["kind"]
            if kind == "arc" and routes[i].get("ctrl"):
                if end == "a":
                    routes[i]["points"] = [
                        [float(x), float(y)]
                        for x, y in _qp(pa, routes[i]["ctrl"],
                                        old_pts[-1],
                                        max(len(old_pts) - 1, 2))]
                else:
                    routes[i]["points"] = [
                        [float(x), float(y)]
                        for x, y in _qp(old_pts[0], routes[i]["ctrl"],
                                        pa,
                                        max(len(old_pts) - 1, 2))]
            elif kind in ("vg", "poly"):
                p0 = old_pts[0] if end == "a" else old_pts[-1]
                if end == "a":
                    routes[i]["points"] = [pa, list(p0)] + old_pts[1:]
                else:
                    routes[i]["points"] = old_pts[:-1] + [list(p0), pa]
            elif end == "a":
                routes[i]["points"][0] = pa
            else:
                routes[i]["points"][-1] = pa

        # joint fan-slot search first: when the pair shares a node, move
        # BOTH shared-node ends together (single-end moves just migrate the
        # coincidence to the neighboring fan pair -- measured on k23's
        # 6-degree temp fan).  Enumerate distinct anchor pairs, guards on
        # both edges.
        shared_v = None
        ea, eb = edges[ci], edges[cj]
        for vv in (ea[0], ea[1]):
            if vv in (eb[0], eb[1]):
                shared_v = vv
                break
        if shared_v is not None:
            ends_v = []
            for i, end in ((ci, "a"), (ci, "b"), (cj, "a"), (cj, "b")):
                if edges[i][0 if end == "a" else 1] == shared_v:
                    ends_v.append((i, end))
            if len(ends_v) == 2:
                cx, cy, hw, hh = BOX[shared_v]
                allc = _standard_anchors(cx, cy, hw, hh)
                (i1, e1), (i2, e2) = ends_v
                p01 = routes[i1]["points"][0 if e1 == "a" else -1]
                p02 = routes[i2]["points"][0 if e2 == "a" else -1]
                o1, o2 = list(routes[i1]["points"]), list(routes[i2]["points"])
                snaps1 = S.pop(i1, None)
                snaps2 = S.pop(i2, None)
                done = False
                for a1 in allc:
                    for a2 in allc:
                        if a1[0] == a2[0]:
                            continue
                        if abs(a1[1] - p01[0]) <= 0.75 and                                 abs(a1[2] - p01[1]) <= 0.75:
                            continue
                        if abs(a2[1] - p02[0]) <= 0.75 and                                 abs(a2[2] - p02[1]) <= 0.75:
                            continue
                        apply_end(i1, e1, [float(a1[1]), float(a1[2])], o1)
                        apply_end(i2, e2, [float(a2[1]), float(a2[2])], o2)
                        S.pop(i1, None)
                        S.pop(i2, None)
                        BB.clear()
                        f1 = edge_floor(i1)
                        f2 = edge_floor(i2)
                        ok = (f1[0] == 0 and f1[2] == 0
                              and (f1[1] is None or f1[1] >= 16.0)
                              and f2[0] == 0 and f2[2] == 0
                              and (f2[1] is None or f2[1] >= 16.0)
                              and pairs_of(i1) <= pre_pairs_snapshot(i1)
                              and pairs_of(i2) <= pre_pairs_snapshot(i2)
                              and coin_delivered() < base_coin2)
                        if ok:
                            moved_coin += 1
                            fixed = True
                            base_coin2 = coin_delivered()
                            recs_coin.append(
                                {"pair": [f"{ea[0]}->{ea[1]}",
                                          f"{eb[0]}->{eb[1]}"],
                                 "joint": [[f"{edges[i1][0]}->{edges[i1][1]}", e1,
                                            a1[0]],
                                           [f"{edges[i2][0]}->{edges[i2][1]}", e2,
                                            a2[0]]]})
                            done = True
                            break
                    if done:
                        break
                if not done:
                    routes[i1]["points"] = o1
                    routes[i2]["points"] = o2
                    S.pop(i1, None)
                    S.pop(i2, None)
                    BB.clear()
                if fixed:
                    continue

        ends_try = []
        for i in (ci, cj):
            for end, v in (("a", edges[i][0]), ("b", edges[i][1])):
                r = routes.get(i)
                if r is None or r.get("kind") not in ("line", "arc", "vg",
                                                      "poly"):
                    continue
                p0 = r["points"][0] if end == "a" else r["points"][-1]
                if not on_set(v, p0):
                    continue                      # membership phase's job
                ends_try.append((i, end, v, p0))
        for (i, end, v, p0) in ends_try:
            pre_pairs_i = pairs_of(i)
            cx, cy, hw, hh = BOX[v]
            cands = [p for p in _standard_anchors(cx, cy, hw, hh)
                     if abs(p[1] - p0[0]) > 0.75 or abs(p[2] - p0[1]) > 0.75]
            cands.sort(key=lambda p: (math.hypot(p[1] - p0[0],
                                                 p[2] - p0[1]),
                                      ANCHOR_IDS.index(p[0])))
            old_pts = list(routes[i]["points"])
            _why = []
            for _aid, ax, ay in cands[:16]:
                _cur_end = (end, i)
                pa = [float(ax), float(ay)]
                kind = routes[i]["kind"]
                if kind == "arc" and routes[i].get("ctrl"):
                    if end == "a":
                        routes[i]["points"] = [
                            [float(x), float(y)]
                            for x, y in _qp(pa, routes[i]["ctrl"],
                                            old_pts[-1],
                                            max(len(old_pts) - 1, 2))]
                    else:
                        routes[i]["points"] = [
                            [float(x), float(y)]
                            for x, y in _qp(old_pts[0], routes[i]["ctrl"],
                                            pa,
                                            max(len(old_pts) - 1, 2))]
                elif kind in ("vg", "poly"):
                    if end == "a":
                        routes[i]["points"] = [pa, list(p0)] + old_pts[1:]
                    else:
                        routes[i]["points"] = old_pts[:-1] + [list(p0), pa]
                elif end == "a":
                    routes[i]["points"][0] = pa
                else:
                    routes[i]["points"][-1] = pa
                S.pop(i, None)
                BB.clear()
                post_press, post_clear, post_smooth = edge_floor(i)
                _coin_now = coin_delivered()
                better = (post_press == 0 and post_smooth == 0
                          and (post_clear is None or post_clear >= 16.0)
                          and pairs_of(i) <= pre_pairs_i
                          and on_set(v, pa)
                          and _coin_now < base_coin2)
                if not better:
                    _why.append({"end": end, "edge": f"{edges[i][0]}->{edges[i][1]}",
                                 "to": _aid,
                                 "why": [w for w, bad in (
                                     ("press", post_press),
                                     ("smooth", post_smooth),
                                     ("clear", post_clear is not None
                                      and post_clear < 16.0),
                                     ("cross", pairs_of(i) > pre_pairs_i),
                                     ("coin", _coin_now >= base_coin2))
                                     if bad]})
                if better:
                    moved_coin += 1
                    fixed = True
                    recs_coin.append({"pair": [f"{edges[ci][0]}->{edges[ci][1]}",
                                               f"{edges[cj][0]}->{edges[cj][1]}"],
                                      "moved": {"edge": f"{edges[i][0]}->{edges[i][1]}",
                                                "end": end,
                                                "to": [_aid, round(ax, 1),
                                                       round(ay, 1)]}})
                    base_coin2 = coin_delivered()
                    break
                routes[i]["points"] = old_pts
                S.pop(i, None)
                BB.clear()
            if fixed:
                break
        if not fixed:
            recs_coin.append({"pair": [f"{edges[ci][0]}->{edges[ci][1]}",
                                       f"{edges[cj][0]}->{edges[cj][1]}"],
                              "unresolved": True, "why": _why})
    out = {"clusters": recs,
           "moved": sum(r["accepted"] for r in recs),
           "coin_pairs_before": base_coin2 + moved_coin,
           "coin_fixed": moved_coin,
           "coin_moves": recs_coin,
           "viol_before": viol_before,
           "viol_after": viol_count()}
    if from_meta is not None:
        from_meta["p3_face_slot"] = out
    if out["moved"]:
        print("[stdraw] p3 face-slot pass: %d endpoint(s) moved onto the "
              "16-anchor set across %d cluster(s)" %
              (out["moved"], len(recs)))
    return routes, out


def _repair_chain(router, routes, er_presets, engine, cfg: AutoConfig,
                    nodes, edges, constructed, manual_wps, manual_styles,
                    manual_anchors, extra_frozen=()):
    """⑤⑥ router repair chain + anchor_snap: frozen-set assembly,
    coincide_reroute, the legacy midband/fan_spread passes (er_presets
    is None), arrival flips, the three-way anchor_snap (v1 by-
    construction skip / dense probe with deferral / low-density probe
    with revert) and the post-snap lens channel.  Returns (routes,
    snap_deferred).
    """
    # ref-scrubbed: directed rerouting for line-line visual coincidence - a backstop fix for fan-out edges hugging the same corridor (stair/lane
    # shared lanes). Constructed routes and user-anchored waypoint edges are untouched; only edges involved in coincident pairs are rerouted,
    # on the condition that the hard gates do not regress (press/clearance/anchor/crossing count).
    frozen = set(extra_frozen)
    for i, (a, b) in enumerate(edges):
        if constructed.get((a, b)) is not None or manual_wps.get((a, b)) \
                or manual_styles.get((a, b)) or manual_anchors.get((a, b)):
            frozen.add(i)
    routes = router.coincide_reroute(routes, frozen=frozen)
    _timing.mark("repair:coincide")
    if er_presets is None:
        # ref-scrubbed connection-point caliber: delivery-layer anchors are clamped to the edge-midpoint +/-1/4 band (corners excluded, per-edge
        # hard-gate recheck); multiple anchors on the same side of the same node are then evenly spread by incidence angle (no stacking).
        # ref-scrubbed: the enhanced channel (ctrl-following stair + in-band local rerouting of mutual pairs) is enabled only for spine-wing
        # placement - the ring/bowtie baselines have registered out-of-band anchors (mutual-pair baseline fallback), and the fix would change
        # their delivered bytes (including the viewBox dx shift knock-on), conflicting with this card's "the other 18 graphs byte-for-byte zero
        # drift" hard gate -> this card fixes only spine-wing (classic-cld); the other engines get their CI anchor gate locked to the v0.7.2
        # baseline ratio against regression, and out-of-band fixes go to a later card.
        routes = router.midband_reanchor(routes, frozen=frozen,
                                         enhanced=(engine == "spine-construct"))
        _timing.mark("repair:midband")
        routes = router.fan_spread(routes, frozen=frozen)
        _timing.mark("repair:fan_spread")
    else:
        # edge placement rules v1: on-side multi-line distribution is
        # decided by rules 2/5/6 BEFORE routing (spec §8 retirement).
        _timing.mark("repair:edgerules_retired_midband_fan")
    # ref-scrubbed rework (1): mutual-pair "straight-feasible" candidates join the cost allocation (§WS3 polyline = last resort - when a
    # straight line is feasible the polyline does not steal the score). The poly side lanes produced by the in-band backstop
    # (_reroute_pair_band) are rechecked here: if a straight candidate among the 4 edge-midpoint anchors of the two boxes is feasible and
    # scores better overall, replace it (quickfix->crowding measured: a 298px polyline -> a 101px natural straight line).
    # Enabled only in the spine-construct domain (classic-cld the only hit): the other engines never enter the new code path, output
    # byte-for-byte unchanged (structural zero drift).
    if engine == "spine-construct" and er_presets is None:
        routes = router.mutual_straight_reroute(routes, frozen=frozen)
        _timing.mark("repair:mutual_straight")
    # ref-scrubbed: mutual-pair lens arrival channel -- flip the pair's shared
    # arc bulge when that turns both arrows into near-normal arrivals
    # (gate-guarded; untouched routes returned byte-for-byte otherwise).
    routes = router.mutual_arrival_flip(routes, frozen=frozen)
    _timing.mark("repair:arrival_flip_pre")
    # ref-scrubbed: default endpoint snapping to the 16 standard per-box anchor
    # set (anchors.py caliber) -- jacky 2026-11-09: the standard connection
    # points are the DEFAULT attachment caliber of every rendered endpoint,
    # not only the interactive layer.  Gate-checked nearest-anchor assignment
    # with per-(node, anchor) occupancy + fixpoint sweeps (see
    # Router.anchor_snap for the algorithm path); runs across every auto
    # engine -- a static render may not show any off-grid endpoint.
    # Waypoint-kind edges (bend-handle exports) deliver their endpoints ON
    # the 16-anchor set by construction (snap-to-nearest-anchor caliber
    # shared with the JS preview layer), so anchor_snap has nothing to move
    # on them: they are neither re-anchored nor counted as snap failures
    # (their anchored state is the documented waypoints caliber).
    density = len(edges) / max(len(nodes), 1)
    snap_deferred = None
    snap_reverted = False
    if er_presets is not None:
        # edge placement rules v1: endpoints are already on the standard
        # 16-anchor set BY CONSTRUCTION (rules 1-9 assigned them before
        # routing) -- anchor_snap has nothing left to move (spec §8:
        # "delete the snap pass, keep at most the check"; the
        # anchors_standard gate still
        # verifies membership honestly on delivered coordinates).
        snap_report = {"moved": 0, "failures": [], "lens_pairs": []}
        _timing.mark("anchor_snap.edgerules_by_construction")
    elif density >= ANCHOR_SNAP_DENSE_E_OVER_N:
        # ref-scrubbed finalize (approved 2026-11-09): density-gated
        # snap probe.  A static scalar density threshold cannot separate the
        # classic corpus (classic-cld E/N = 13/8 = 1.62, snaps clean -- 21/21
        # green) from the random dense n10 corpus (E/N = 16/10 = 1.60, snap
        # conflicts with the detour-poly routing: measured on n10-i05
        # visual_crossings 4 / 1 endpoint unanchored / line-line coincidence),
        # and the failing case's max degree (4) is LOWER than classic-cld's
        # (7).  So the density threshold switches snap into PROBE mode: apply
        # the snap on a working copy, re-evaluate the hard gates (visual
        # crossings + line-line coincidence + full anchor membership); keep
        # the snapped routes only at zero regressions, otherwise revert to
        # the pre-snap routes and record an honest deferral (the certificate
        # reports the deferral with its measured reason and the gate stays
        # measured -- no gate fudging; dense-snap specialization is a
        # follow-up card).  Low-density graphs run the same probe with a
        # lighter accounting: crossings / coincidence worsening still reverts,
        # but endpoint failures neither revert nor defer (see the else branch
        # below -- the deferral semantics stay dense-only).
        _pre_pairs = router.final_crossing_pairs(routes)
        _pre_coincide = len(router._route_coincide_pairs(routes))
        _pre_routes = {i: _clone_route(routes[i]) for i in routes}
        _timing.mark("anchor_snap.gate_eval_pre")
        snap_report = router.anchor_snap(routes)
        _timing.mark("anchor_snap.snap")
        _regress = []
        _post_pairs = router.final_crossing_pairs(routes)
        # stdraw20: anchor-for-crossing trade (jacky 2026-11-14) --
        # the snap may add up to ANCHOR_SNAP_CROSS_BUDGET router-pair
        # crossings without reverting; anchors_standard is a hard gate
        # that no crossing count can compensate for.  The forced tier-3
        # snap inside Router.anchor_snap guarantees anchor membership;
        # this outer probe must not undo that work by reverting on
        # every crossing increase.
        if _post_pairs > _pre_pairs + ANCHOR_SNAP_CROSS_BUDGET:
            _regress.append(f"crossings {_pre_pairs}->{_post_pairs} "
                            f"(budget +{ANCHOR_SNAP_CROSS_BUDGET})")
        _post_coincide = len(router._route_coincide_pairs(routes))
        if _post_coincide > _pre_coincide + ANCHOR_SNAP_COINCIDE_BUDGET:
            _regress.append(f"line_coincidence {_pre_coincide}->{_post_coincide}")
        if snap_report["failures"]:
            _regress.append(f"{len(snap_report['failures'])} endpoint(s) unanchored")
        _timing.mark("anchor_snap.gate_eval_post")
        if _regress:
            routes = _pre_routes
            snap_deferred = {"density_en": round(density, 2),
                              "reason": _regress,
                              "moved_before_revert": snap_report["moved"]}
            print(f"[stdraw] anchor_snap DEFERRED (dense, E/N={density:.2f}): "
                  f"{'; '.join(_regress)} -- pre-snap routes kept", file=sys.stderr)
        else:
            _forced = len(snap_report.get("forced", []))
            print(f"[stdraw] anchor_snap: {snap_report['moved']} endpoints snapped "
                  f"(dense probe, E/N={density:.2f}, cross-budget "
                  f"+{ANCHOR_SNAP_CROSS_BUDGET}, {_forced} forced)",
                  file=sys.stderr)
    else:
        # T5 (ref-scrubbed card): the degradation-revert probe now covers
        # EVERY density, not only E/N >= 1.6.  The low-density snap keeps its
        # unconditional character (same candidate ladder, same gates), but it
        # is no longer blind: crossings / line-line coincidence are recounted
        # on the snapped routes and any worsening reverts to the pre-snap
        # routes (measured reason on stderr).  Endpoint snap failures alone
        # do NOT trigger a revert or a deferral here: "unplaceable endpoints
        # defer the whole snap" stays a dense-only behavior (an honest
        # unanchored endpoint keeps being reported by the certificate's
        # anchors_standard gate instead).
        _pre_pairs = router.final_crossing_pairs(routes)
        _pre_coincide = len(router._route_coincide_pairs(routes))
        _pre_routes = {i: _clone_route(routes[i]) for i in routes}
        _timing.mark("anchor_snap.gate_eval_pre")
        snap_report = router.anchor_snap(routes)
        _timing.mark("anchor_snap.snap")
        _regress = []
        _post_pairs = router.final_crossing_pairs(routes)
        # W9 anchor-for-crossing trade (same caliber as the dense branch)
        if _post_pairs > _pre_pairs + ANCHOR_SNAP_CROSS_BUDGET:
            _regress.append(f"crossings {_pre_pairs}->{_post_pairs} "
                            f"(budget +{ANCHOR_SNAP_CROSS_BUDGET})")
        _post_coincide = len(router._route_coincide_pairs(routes))
        if _post_coincide > _pre_coincide + ANCHOR_SNAP_COINCIDE_BUDGET:
            _regress.append(f"line_coincidence {_pre_coincide}->{_post_coincide}")
        _timing.mark("anchor_snap.gate_eval_post")
        if _regress:
            routes = _pre_routes
            snap_reverted = True
            print(f"[stdraw] anchor_snap REVERTED (E/N={density:.2f}): "
                  f"{'; '.join(_regress)} -- pre-snap routes kept", file=sys.stderr)
        else:
            if snap_report["failures"]:
                print(f"[stdraw] anchor_snap: {snap_report['moved']} endpoints snapped, "
                      f"{len(snap_report['failures'])} endpoint(s) could not be placed "
                      f"on a standard anchor: {snap_report['failures'][:5]}",
                      file=sys.stderr)
    # ref-scrubbed: re-run the lens arrival channel AFTER snapping -- snap moves
    # lens arc endpoints/ctrl, so the arrival-normal caliber (<=10 deg) and the
    # pair separation may degrade.  The flip re-derives ctrl only (endpoints
    # stay on their anchors -> anchors_standard membership preserved) and is
    # strict-improvement + hard-gate guarded; enhanced_gates switches to the
    # anchor-snap gate accounting (see Router.mutual_arrival_flip).  Skipped
    # on deferral (dense) or revert (any density): the restored routes already
    # passed the pre-snap flip above, and re-flipping unsnapped routes under
    # the enhanced accounting would perturb the honest pre-snap state.
    if er_presets is None and snap_deferred is None and not snap_reverted:
        # ref-scrubbed: joint anchor re-assignment for lens pairs whose
        # post-snap flip still exceeds the arrival target (non-mirrored
        # joint assignments; strict improvement only, else untouched).
        routes = router.lens_joint_reassign(
            routes, snap_report.get("lens_pairs", []))
        _timing.mark("repair:lens_joint_reassign")
        routes = router.mutual_arrival_flip(routes, enhanced_gates=True)
        _timing.mark("repair:arrival_flip_post")
    # stdraw20 Phase B refinement: fan slot reorder -- at a shared node the
    # anchors along one border may be owned by edges whose far endpoints sit
    # in the OPPOSITE order (slot order inversion); the lines twist around
    # each other leaving v.  Reassign the slots azimuth-monotone (same slot
    # set, reordered owners), measured-acceptance.  Runs BEFORE the pairwise
    # swap: reorder fixes the systematic order, swap mops up any residual
    # pair.  n > 10 only (the n <= 10 domain is frozen at the human level).
    if len(nodes) > 10:
        if router.fan_slot_reorder(routes, frozen=()):
            _timing.mark("repair:fan_slot_reorder")
    # fan_coincide_split (coinciding-anchor mouth-X split) was wired here
    # 2026-11-21 and REVERTED the same day: 2/5 MOUTH graphs flat, 3/5
    # broke delivered gates (box_press via sampled-press blind spot,
    # lines_no_coincidence via path-adherence not endpoint coincidence,
    # anchors_smooth via the corner-anchor angle caliber gap, plus a
    # column_snap24 cascade) -- the §8 lesson again: local gates cannot
    # fully mirror the certificate, and repair-path cascades are not
    # locally predictable.  Router.fan_coincide_split is kept as an
    # experiment record; revisit under per-candidate full-pipeline
    # evaluation, where delivered defects are scored directly.
    # stdraw20 Phase B refinement: fan slot swap -- two edges sharing node v
    # that cross away from v hold each other's wrong slot; swapping their
    # v-side anchors untangles the fan.  Deterministic pairwise enumeration,
    # gate-checked acceptance (press/clearance no-worse).  n > 10 only (the
    # n <= 10 domain is frozen at the human level).
    if len(nodes) > 10:
        if router.fan_slot_swap(routes, frozen=()):
            _timing.mark("repair:fan_slot_swap")
    return routes, snap_deferred


def _assemble_v4(graph, nodes, edges, routes, pos, y, widths, card_h,
                  deg0, rows, engine, pos_meta, from_meta, manual,
                  mode_rules, router_pairs, snap_deferred, er_report,
                  cfg: AutoConfig, linestyle):
    """⑦ delivery assembly: R/B loop coloring from theme tokens,
    edges_out construction, the 24px/8px-aligned viewBox shift (with
    the axis-metadata translation), vg path_d / waypoint via finalize,
    rowY/pitch caliber, the mode decision trace and the v4 metadata
    block.  Returns the unstamped v4 layout dict.
    """
    # ref-scrubbed R/B loop coloring: edge -> the set of declared-loop kinds it belongs to (deterministic rules in docs/layout-modes.md):
    # a single loop in a single color (R=amber/B=sky blue); multiple loops of the same color take that color; multiple loops of different
    # colors or no loop -> neutral (rendering layer slate); polarity (+/-) data unchanged.
    _eset_dir = {(e.a, e.b) for e in graph.edges}
    _edge_loops = defaultdict(set)
    for lp in getattr(graph, "loops", []):
        seq = list(lp.nodes)
        kind = getattr(lp, "kind", None)
        if not kind:
            continue
        for i in range(len(seq)):
            a, b = seq[i], seq[(i + 1) % len(seq)]
            if (a, b) in _eset_dir:
                _edge_loops[(a, b)].add(kind)
            elif (b, a) in _eset_dir:
                _edge_loops[(b, a)].add(kind)
    # R/B semantic colors now read from the theme tokens (UI-A re-wiring,
    # card ② of the token landing: rendered strokes and layout.json metadata
    # share one source again; light tier = vermilion / drafting blue).
    from .themes import LIGHT as _THEME_LIGHT
    _LOOP_COLORS = {"R": _THEME_LIGHT["loop_r"], "B": _THEME_LIGHT["loop_b"]}

    edges_out = []
    for i, (a, b) in enumerate(edges):
        info = routes[i]
        kinds = sorted(_edge_loops.get((a, b), ()))
        loop_color = (_LOOP_COLORS[kinds[0]] if len(set(kinds)) == 1
                      else None)
        # M2-A DeliveredGeometry: every delivered coordinate passes through
        # the single quantizer q (round(v, 1), -0.0 normalized) -- no call
        # site re-rolls its own rounding.  Byte-identical to the previous
        # inline round(px, 1) on the measured corpus (negative zero never
        # occurs: 0/30).
        #
        # M2-A.2 delivered-anchor contract (landed with the generator-side
        # fix, routing._anchor_angle measuring at delivered precision):
        # the delivered anchor IS the delivered route endpoint.  The raw
        # router anchor was a routing-stage artifact whose ~0.04px
        # divergence from the rounded endpoint is the registered
        # anchor-gate flip incident class (examples/limits-to-growth
        # potential->rate: raw 20.0048/20.0022 deg delivered 19.9991).
        # The router now rejects delivered-violating candidates itself,
        # so the file carries one truth per coordinate.
        _pts = [[_dq(px), _dq(py)] for px, py in info["points"]]
        # arrowhead caliber (jacky 2026-12-05: unify -- every arrow at the
        # line's arc-length midpoint, none at the endpoint; legend follows).
        # Mid arrows never sit on an endpoint card, so the occlusion class
        # ("箭头被方框的边沿挡住一部分") is gone by construction.  The local
        # travel direction travels with the data (arrow_dir), the dx/dy
        # canvas shift below moves arrow but never the direction.
        from .routing import poly_mid_and_dir as _pmid
        _amx, _amy, _aux, _auy = _pmid(_pts)
        e = {"a": a, "b": b, "polarity": getattr(graph.edges[i], "polarity", "+"),
             "loop_kinds": kinds,
             "loop_color": loop_color,
             "route": {"kind": info["kind"],
                       "points": _pts},
             "anchors": {"a": list(_pts[0]), "b": list(_pts[-1])},
             "arrow": [_dq(_amx), _dq(_amy)],
             "arrow_dir": [_dq(_aux), _dq(_auy)],
             "route_cross_edges": int(info.get("cross_edges", 0))}  # diagnostic value from the evaluation period
        if info["kind"] == "arc":
            e["route"]["arc"] = True
            e["route"]["ctrl"] = [_dq(c) for c in info.get("ctrl", info["points"][len(info["points"]) // 2])]
        if info["kind"] == "vg":
            # stash raw corner/arc parameters; the SVG path is generated after the dx shift (see finalize below)
            if "vg_corners" not in info:
                # reroute-channel vg variants carry no corner stash --
                # deliver their polyline as a plain "line" kind instead
                # (the delivered geometry is the point sequence either way)
                info["kind"] = "line"
            else:
                e["_vg"] = ([list(p) for p in info["vg_corners"]],
                            [dict(f) for f in info["vg_fillets"]])
        if info["kind"] == "waypoints":
            # ref-scrubbed: user-anchored bends (the via is generated on delivered coordinates after the dx/dy shift, see finalize below
            # - isomorphic to vg's _vg handling)
            e["_wp"] = [[float(px), float(py)] for px, py in info["points"]]
        edges_out.append(e)

    xs_all = [pos[v] - widths[v] / 2 for v in nodes] + [pos[v] + widths[v] / 2 for v in nodes]
    ys_all = [y[v] - card_h / 2 for v in nodes] + [y[v] + card_h / 2 for v in nodes]

    # F3 rework (ref-scrubbed, bullwhip check7 fail): an arc bulge can cross the node-box outer envelope (measured: inventory->forecast
    # bulged 7.5px left past the viewBox left edge, while since v0.2 the viewBox is computed from node boxes only). Edge geometry (sampled
    # points plus arc ctrl - a quadratic-Bezier convex-hull upper bound, conservative) must enter the shift amounts and the W/H
    # computation together with the node boxes; routing-layer decisions are untouched, the viewBox is only widened at the delivery layer,
    # constructively consistent with check7's "all content inside the viewBox" validation caliber (which reads the delivered route.points
    # directly).
    def _edge_geom_bounds():
        exs, eys = [], []
        for e in edges_out:
            for px, py in e["route"]["points"]:
                exs.append(px)
                eys.append(py)
            c = e["route"].get("ctrl")
            if c:
                exs.append(c[0])
                eys.append(c[1])
        return exs, eys

    exs0, eys0 = _edge_geom_bounds()
    min_x = min(xs_all + exs0) - cfg.margin / 2
    dx = max(0, int(math.ceil(cfg.margin / 2 - min_x)))
    dx = ((dx + 23) // 24) * 24          # shift aligned to 24px, keeping the column snap/grid unchanged
    min_y = min(ys_all + eys0) - cfg.margin / 2
    dy = max(0, int(math.ceil(cfg.margin / 2 - min_y)))
    dy = ((dy + 7) // 8) * 8             # 8px alignment: keeps the 2px grid and the H rounding caliber
    if dx or dy:
        for e in edges_out:
            e["route"]["points"] = [[px + dx, py + dy] for px, py in e["route"]["points"]]
            e["anchors"] = {"a": [e["anchors"]["a"][0] + dx, e["anchors"]["a"][1] + dy],
                            "b": [e["anchors"]["b"][0] + dx, e["anchors"]["b"][1] + dy]}
            e["arrow"][0] += dx
            e["arrow"][1] += dy
            if "ctrl" in e["route"]:      # bugfix: arc control points must shift with dx/dy
                e["route"]["ctrl"][0] += dx
                e["route"]["ctrl"][1] += dy
        for v in nodes:
            pos[v] += dx
            y[v] += dy
        # ref-scrubbed: absolute axis coordinates in the placement metadata shift in sync (symmetry axis / column axis)
        if isinstance(pos_meta, dict):
            if isinstance(pos_meta.get("symmetry"), dict):
                pos_meta["symmetry"]["axis_x"] = \
                    pos_meta["symmetry"].get("axis_x", 0) + dx
                pos_meta["symmetry"]["axis_y"] = \
                    pos_meta["symmetry"].get("axis_y", 0) + dy
            if isinstance(pos_meta.get("column"), dict):
                pos_meta["column"]["axis_x"] = \
                    pos_meta["column"].get("axis_x", 0) + dx
            # ref-scrubbed spine-wing: the vertical axis / midline axis shift in sync with the translation
            if isinstance(pos_meta.get("spine_wing"), dict):
                pos_meta["spine_wing"]["axis_x"] = \
                    pos_meta["spine_wing"].get("axis_x", 0) + dx
                pos_meta["spine_wing"]["axis_y"] = \
                    pos_meta["spine_wing"].get("axis_y", 0) + dy
            # v0.7.7 comb-bilateral: the column axis / hub row shift in sync
            if isinstance(pos_meta.get("comb"), dict):
                pos_meta["comb"]["axis_x"] = \
                    pos_meta["comb"].get("axis_x", 0) + dx
                pos_meta["comb"]["hub_y"] = \
                    pos_meta["comb"].get("hub_y", 0) + dy

    # W/H must be taken on the final post-shift coordinates. bugfix (a v0.2.0 leftover exposed by CI): the original implementation computed
    # W from the pre-shift xs_all; with dx>0 the content overflowed the viewBox after the right shift (analytic box widths are narrower
    # without fonts -> the min left edge violates and triggers a large dx -> the right edge spills). F3 rework addendum: max also includes
    # edge geometry, so arc/vg bulges must not cross the right/bottom edges.
    xs_all = [pos[v] - widths[v] / 2 for v in nodes] + [pos[v] + widths[v] / 2 for v in nodes]
    ys_all = [y[v] - card_h / 2 for v in nodes] + [y[v] + card_h / 2 for v in nodes]
    exs1, eys1 = _edge_geom_bounds()
    W = int(math.ceil(max(xs_all + exs1))) + cfg.margin
    H = int(math.ceil(max(ys_all + eys1))) + cfg.margin
    W = ((W + 7) // 8) * 8
    H = ((H + 7) // 8) * 8

    # WS3 finalize: vg routes generate the exact SVG path (L+A commands) on the delivered post-shift coordinates
    from .visibility import route_svg_d as _route_svg_d
    for e in edges_out:
        vg = e.pop("_vg", None)
        if vg:
            corners, fillets = vg
            corners = [[p[0] + dx, p[1] + dy] for p in corners]
            fillets = [dict(f, ta=[f["ta"][0] + dx, f["ta"][1] + dy],
                            tb=[f["tb"][0] + dx, f["tb"][1] + dy],
                            center=[f["center"][0] + dx, f["center"][1] + dy])
                       for f in fillets]
            e["route"]["path_d"] = _route_svg_d(corners, fillets)
            e["route"]["via"] = [[_dq(px), _dq(py)] for px, py in corners]
        wp = e.pop("_wp", None)
        if wp:
            # ref-scrubbed: user-anchored bends enter delivery (post-shift coordinates; rendering draws a polyline)
            e["route"]["via"] = [[_dq(p[0] + dx), _dq(p[1] + dy)]
                                 for p in wp[1:-1]]

    if manual is not None:
        row_y_out = [yy + dy for yy in sorted({y[v] for v in nodes})]
        pitch_out = None
    elif engine in ("ring-construct", "comb-construct"):
        # ring/comb placement have no uniform-row semantics: rowY records the
        # deduplicated order of actual y values; pitch does not apply
        row_y_out = [yy + dy for yy in sorted({y[v] for v in nodes})]
        pitch_out = None
    else:
        row_y_out = [dy + cfg.top + r * cfg.pitch for r in range(len(rows))]
        pitch_out = cfg.pitch
    # ref-scrubbed: assemble the mode decision trace (certificate mode_decision_trace).
    # The anchor-band legacy exemption (v0.7.3 registered baselines): the
    # enhanced mid-band re-anchor + mutual-straight reroute channels run only
    # for spine-wing; every other engine keeps its registered v0.7.2 baseline
    # in-band ratio (CI BASELINE_BAND lock) instead of the enhanced fix — that
    # registered exemption is disclosed here rather than silently applied.
    _engine_placement = {"sym-construct": "symmetric",
                         "bowtie-construct": "bowtie-vertex",
                         "spine-construct": "spine-wing",
                         "comb-construct": "comb-bilateral",
                         "column-construct": "column-chain",
                         "ring-construct": "ring-cycle",
                         "manual": "manual"}
    _final_placement = ((pos_meta.get("placement")
                         if isinstance(pos_meta, dict) else None)
                        or _engine_placement.get(engine, "layered"))
    if engine == "manual":
        _mode_trace = {"engine": "manual", "placement": None, "manual": True,
                       "rules": [],
                       "fallback": {"used": False, "reason": None},
                       "legacy_band_exemption": {
                           "triggered": False,
                           "detail": ("manual layout: the auto mode chain did "
                                      "not run; routing hard gates still "
                                      "apply, graded honestly")}}
    else:
        _legacy = engine != "spine-construct"
        _mode_trace = {
            "engine": engine, "placement": _final_placement, "manual": False,
            "rules": mode_rules,
            "fallback": {"used": engine not in _engine_placement,
                         "reason": ("no structural mode triggered — layered "
                                    "path" if engine not in _engine_placement
                                    else None)},
            "legacy_band_exemption": {
                "triggered": _legacy,
                "detail": (f"{_final_placement}: keeps the registered v0.7.2 "
                           "anchor-band baseline ratios (CI BASELINE_BAND "
                           "lock); the enhanced mid-band re-anchor + "
                           "mutual-straight reroute channels are spine-wing "
                           "only"
                           if _legacy else
                           "spine-wing: 100% in-band enforced (enhanced "
                           "re-anchor channel active, no legacy exemption)")},
        }
    # Manual-mode canvas centering (jacky 2026-12-05: "整体的位置需要往画布
    # 中间平移一些" -- hand compositions carry arbitrary offsets because the
    # drag workflow is convenience-first; balance the leftover air on BOTH
    # axes by windowing the viewBox, not by moving the delivered geometry).
    # The dx/dy pass above only guarantees min margins; whatever air remains
    # pools on one side (cp: 260px left vs 44px right).  Auto deliveries are
    # regularized to the fixed margins and keep viewBox [0, 0, W, H]
    # byte-for-byte; manual boards get the balanced window.  Content stays
    # inside (check 7 reads content vs this window), gates read coordinates
    # that did not move, and negative origins are fine for the svg/viewer.
    _vb_x0, _vb_y0 = 0, 0
    if manual is not None:
        _bx = [pos[v] - widths[v] / 2 for v in nodes] + \
              [pos[v] + widths[v] / 2 for v in nodes]
        _by = [y[v] - card_h / 2 for v in nodes] + \
              [y[v] + card_h / 2 for v in nodes]
        for _e in edges_out:
            for _p in _e["route"]["points"]:
                _bx.append(_p[0]); _by.append(_p[1])
        _cmin_x, _cmax_x = min(_bx), max(_bx)
        _cmin_y, _cmax_y = min(_by), max(_by)
        _vb_x0 = round(((_cmin_x) - (W - _cmax_x)) / 2.0, 1)
        _vb_y0 = round(((_cmin_y) - (H - _cmax_y)) / 2.0, 1)
    v4 = {
        "viewBox": [_vb_x0, _vb_y0, W, H],
        "nodes": {v: {"x": pos[v], "y": y[v], "w": widths[v]} for v in nodes},
        "edges": edges_out,
        "bars": {},
        "meta": {
            "rows": len(row_y_out),
            "rowY": row_y_out,
            "pitch": pitch_out,
            "deg0": deg0,
            "cardH": card_h,
            "fs": [cfg.fs_title, cfg.fs_value],
            "recipe": "auto-v2",
            "line_style": linestyle,
            "position_engine": engine,
            # ref-scrubbed: deterministic mode-decision audit trail (which rule
            # hit, why, trial gate, legacy band exemption) — see the certificate
            # field of the same name.
            "mode_decision_trace": _mode_trace,
            # --from-layout metadata (written only on the manual path; the auto path is byte-for-byte unchanged)
            **({} if from_meta is None else {"from_layout": from_meta}),
            "clearance": CLEARANCE,
            "router_cross_pairs": router_pairs,
            # ref-scrubbed finalize: honest dense-snap deferral record (None
            # when snap applied) -- certificate annotates the gate with it.
            "anchor_snap_deferred": snap_deferred,
            # edge placement rules v1 certificate block (spec §6): rule
            # violations recorded honestly; v1 does NOT enter the grading.
            "edge_rules": er_report,
            "solver_available": _has_solver(),
            **pos_meta,
            "routing_math": ("visibility-graph Dijkstra shortest path (clearance-"
                             "inflated obstacles) + tangent-arc fillet smoothing "
                             "(G1, clearance-verified); crossing dual-caliber: "
                             "router theory vs Liang-Barsky delivered geometry"),
            "method": ("layered + crossing-minimization (CP-SAT if available) "
                       "with straight/arc first-class routing and visibility-graph "
                       "detour; hard gates: box-over-line=0, edge-box clearance>=16px"),
        },
    }
    from .delivery import stamp_coordinates_only
    return v4


def manual_from_solver(graph, config: AutoConfig = None, cols: int = 9,
                       rows: int = 9, seeds=None, iters: int = 60000):
    """--solve-grid: the ①+② manual-mode default placement
    (gridsolve.solve_and_regularize on the graph's real card metrics).

    Returns the manual-layout dict for layout(manual=...) -- nodes x,y +
    viewBox + grid/pitch provenance.  The anchor language then runs
    inside layout() (config.manual_anchor_language), completing the
    default pipeline: solve -> regularize -> anchors -> verification."""
    cfg = config or AutoConfig()
    widths, card_h = _card_metrics(graph, graph.node_ids(), cfg)
    from .gridsolve import solve_and_regularize
    return solve_and_regularize(graph, widths, card_h, cols=cols, rows=rows,
                                seeds=seeds, iters=iters)


def layout(graph, config: AutoConfig = None, linestyle: str = "straight",
           manual: dict = None, _ra_inner: bool = False):
    """auto recipe entry point: graph -> a v4-compatible layout dict (with polyline/arc routing + metadata).

    manual: a --from-layout manual layout ({nodes: {id: x,y}, viewBox, source}).
    When given, layering/placement/polish are skipped and the manual
    coordinates go through the same routing + delivery pipeline (hard-gate
    caliber unchanged, scored honestly). With manual=None (default) the code
    path is byte-for-byte identical to history.

    ref-scrubbed loop-dominant ring placement: with manual=None the deterministic
    trigger detection (ringlayout.detect_ring) runs first;
    a hit whose routing trial passes the gate -> regular-polygon slots for the
    main ring;
    no hit / trial failure -> the existing layered path (byte-for-byte
    unchanged).
    """
    cfg = config or AutoConfig()
    # stdraw20 spread parameters: n>10 layouts get jacky-calibrated spacing
    # (SPREAD_*); n<=10 keeps historical values byte-for-byte (the classic
    # domain is already at the 100% human level -- do not perturb it).
    if len(graph.nodes) > 10:
        cfg.min_gap = SPREAD_MIN_GAP
        cfg.pitch = SPREAD_PITCH
    edges = tuple((e.a, e.b) for e in graph.edges)
    # Cache lifecycle: module-level route/corner caches must never carry
    # state across layouts (rounded-key aliasing would make batch results
    # order-dependent); Router caches are instance-scoped, fresh per call.
    _reset_route_caches()
    # T3: observational stage timing. No-op unless STDRAW_TIMING=1; the
    # report at the end goes to stderr only and never touches layout.json
    # (zero-behavior-change, ci_checks mark() style).
    _timing.start()
    nodes = graph.node_ids()
    adj = graph.adj_undirected()
    core = [v for v in nodes if adj[v]]
    deg0 = [v for v in nodes if not adj[v]]

    # ① box-boundary ground truth (layout side): real font metrics + conservative padding
    widths, card_h = _card_metrics(graph, nodes, cfg)
    _timing.mark("card_metrics")

    # ②③ placement: --from-layout manual coordinates, or automatic layering + placement
    _routes_final = None
    _mode_rules = []      # manual path keeps []; the auto path overwrites via _detect_mode
    constructed = {}
    from_meta = None
    # ref-scrubbed mode decision trace: every rule evaluation in the deterministic
    # priority chain is recorded (rule, tier, triggered, reason, trial gate) so
    # the certificate can show WHY a placement mode was picked (review report
    # item 5: reduce the trigger-template black-box feel). Recording only — the
    # decision logic below is untouched, so non-hit paths stay byte-identical.
    if manual is not None:
        # R-A triangle repair (jacky 2026-12-18, credit BEST case): on
        # grid-form manuals, detect nodes pinned inside a 3-clique hull
        # with neighbors outside it and try the bounded swap/relocation
        # candidates through the full pipeline; adopt only strict
        # certificate improvement with the hard gates held.  STDRAW_RA_TRI=0
        # disables; the inner re-runs pass _ra_inner so this fires once.
        _ra_trace = None
        if (manual.get("nodes") is None and manual.get("grid")
                and not _ra_inner
                and os.environ.get("STDRAW_RA_TRI", "1") != "0"):
            try:
                _ra_trace = _ra_triangle_repair(graph, config, linestyle,
                                                manual)
            except Exception as _e:
                import sys as _sys
                import traceback as _tb
                _tb.print_exc()
                print("RA-TRI-ERR:", repr(_e), file=_sys.stderr)
                _ra_trace = None
            if _ra_trace and _ra_trace.get("adopted"):
                manual = _ra_trace["manual"]
        # grid form (solver product / structure annotation): {id: [col,
        # row]} (+ optional pitch/origin) -> regularized x,y.  Explicit
        # nodes take precedence when both are present.
        if manual.get("nodes") is None and manual.get("grid"):
            manual = _manual_from_grid(manual, widths, card_h)
        pos, y, rows, from_meta = _manual_positions(nodes, widths, manual)
        if _ra_trace:
            from_meta["ra_triangle"] = {
                k: v for k, v in _ra_trace.items() if k != "manual"}
        # Manual-alignment assist (jacky 2026-11-22: precision errors should
        # be CORRECTED, not preserved -- imitating human placement jitter has
        # no value): snap near-aligned hand columns/rows to their cluster
        # mean so the arrangement reads true-vertical/true-horizontal.
        _manual_align_assist(pos, y, nodes)
        deg0 = []
        engine, pos_meta = "manual", {}
        _timing.mark("manual_positions")
    else:
        (pos, y, rows, deg0, engine, pos_meta, constructed,
         _mode_rules, _routes_final) = _detect_mode(
            graph, nodes, adj, core, edges, deg0, widths, card_h, linestyle, cfg)


    # ④ routing (straight/arc first-class, boxes do not press lines) + WS3 theoretical caliber (final-route crossing pairs)
    (nodes_px, router, routes, er_kinds,
     er_presets, er_report) = _route_edges(
        graph, nodes, edges, pos, y, widths, card_h, engine,
        constructed, _routes_final, manual, cfg,
        arc_pref_override={} if (manual is not None or pos_meta.get("arc_mode") == "off") else None)
    # manual round-trip: the viewer session had no arc rule -- the auto
    # edges must replay as the straight lines the user saw (jacky
    # 2026-11-22: the manual render turned his straight lines into arcs)
    _timing.mark("route_final")
    # manual mode: snapshot the engine's own delivery BEFORE the user-style /
    # user-anchor injections below replace routes.  Injected routes that
    # breach a hard gate (box press / clearance / mutual-pair separation)
    # fall back to this snapshot deterministically (see
    # _manual_gate_fallback); gate-clean user styles are honored untouched,
    # so benign manual layouts stay byte-for-byte identical.  (Placement
    # note: upstream snapshots right after route_all; on the manual path no
    # re-enumeration/probe rewrite happens in between, so this position is
    # semantically identical.)
    _manual_base = ({i: _clone_route(r) for i, r in routes.items()}
                    if manual is not None else None)
    # ref-scrubbed constructed-route injection (column closed arcs / bowtie mirror-symmetry arcs): these edges skip the candidate pool and are
    # delivered with the constructed geometry (the trial gate has already rechecked the hard gates); the injection must happen before
    # final_crossing_pairs so the dual crossing accounting (check11) includes the constructed routes.
    for i, (a, b) in enumerate(edges):
        cr = constructed.get((a, b))
        if cr is None:
            continue
        info = {"kind": cr["kind"], "points": [list(p) for p in cr["points"]],
                "press": 0, "min_clear": None, "cross": 0, "cross_edges": 0,
                "ang_a": 90.0, "ang_b": 90.0}
        if cr.get("ctrl") is not None:
            info["ctrl"] = list(cr["ctrl"])
        routes[i] = info
    # ref-scrubbed: user-anchored waypoint override (demo-2d bend-handle export) - these edges skip the candidate pool; the delivered route is
    # built as "endpoint = standard anchor nearest to the border point aimed at the first/last waypoint + waypoints as-is" (the anchors_standard
    # hard gate holds by construction), and the geometry/certificate recheck scores the same points honestly (no leniency). The override must
    # happen before final_crossing_pairs, so the dual crossing accounting (check11) includes the waypoints.
    manual_wps = {}
    if manual is not None:
        manual_wps = _manual_waypoints(manual, edges)
    for i, (a, b) in enumerate(edges):
        wps = manual_wps.get((a, b))
        if not wps:
            continue
        A, B = nodes_px[a], nodes_px[b]
        # T2 caliber (plan A, jacky-approved): endpoint = the standard anchor
        # nearest to the border point aimed at the first/last waypoint
        # (anchors.py 16-point set). If a sibling edge needs the same anchor,
        # anchor_snap's give-way machinery moves the waypoint endpoint along
        # the same 16-set ladder -- so the delivered endpoint is always the
        # nearest FEASIBLE member of the set and the anchors_standard hard
        # gate holds wherever the drag is uncontested. The JS preview mirrors
        # the SAME rule for the common case (reanchorFree / pinEdge /
        # applyUserWps via stdAnchorToward: nearest standard anchor not
        # already held by another edge's endpoint), so preview and CLI
        # deliver identical endpoints on uncontested drags.
        pa_bp = border_point(A[0], A[1], A[2] / 2.0, A[3] / 2.0,
                             wps[0][0] - A[0], wps[0][1] - A[1])
        pa = _nearest_anchor(A[0], A[1], A[2] / 2.0, A[3] / 2.0,
                             pa_bp[0], pa_bp[1])[1:]
        pb_bp = border_point(B[0], B[1], B[2] / 2.0, B[3] / 2.0,
                             wps[-1][0] - B[0], wps[-1][1] - B[1])
        pb = _nearest_anchor(B[0], B[1], B[2] / 2.0, B[3] / 2.0,
                             pb_bp[0], pb_bp[1])[1:]
        pts = [list(pa)] + [[float(px), float(py)] for px, py in wps] + [list(pb)]
        dedup = [pts[0]]
        for q in pts[1:]:
            if math.dist(dedup[-1], q) > 0.5:
                dedup.append(q)
        routes[i] = {"kind": "waypoints", "points": dedup, "press": 0,
                     "min_clear": None, "cross": 0, "cross_edges": 0,
                     "ang_a": 0.0, "ang_b": 0.0}
    if manual_wps and from_meta is not None:
        from_meta["waypoint_edges"] = len(manual_wps)
    # v0.7.7 per-edge forced styles (demo-2d style cycle export): "straight"
    # = direct line between box-border anchors facing each other; "arc" =
    # the deterministic forced-arc rule (_forced_arc_route). "free" without
    # waypoints maps to "straight" (jacky ruling 2026-12-08, see
    # _manual_edge_styles); "free" with waypoints is carried by the
    # waypoint path above. These edges skip the candidate pool; the
    # geometry/certificate recheck scores them honestly (no leniency).
    manual_styles = {}
    arc_ctrls = {}
    free_derived = set()
    if manual is not None:
        # R-B lane packing pre-delivery transform (jacky 2026-12-18, the
        # interactive-design workflow): on grid-form manuals, unannotated
        # same-column long edges get lane anchor designations + arc style
        # + NESTED bow ctrl, written into manual["edges"] so the whole
        # downstream consumes them through the proven user-designation
        # path (validated: anchor-language replay fidelity 25/25 + 29/29,
        # both BEST).  Lane rules: long spans (>= 3*pitch) rank by
        # descending span on the column's outer side -- rank 0 = corner
        # anchors (leftmost column sw/nw, rightmost se/ne -- mirror
        # symmetry), rank 1 = inner golden (s-g2/n-g1 west, s-g1/n-g2
        # east); shorter hops ride MID/MID.  Bow depths nest (corner ctrl
        # offset 188 -> apex 94; golden 222 -> apex 111, i.e. +17px apex
        # separation) so parallel arcs never merge mid-span.  Only
        # USER-designated edges block; T1-derived anchors are what the
        # rules replace.  STDRAW_RB_LANE=1 enables (default off while the
        # convergence loop is driven against rb-acceptance-*.json).
        if (manual.get("grid")
                and os.environ.get("STDRAW_RB_LANE", "0") == "1"
                and not _ra_inner):     # the inner flag is the layout()
                # parameter (line 1182), NOT a config attribute -- keying
                # the guard on cfg polluted every RA candidate evaluation
                # (floors and adoption measured with lane arcs active)
            # NOTE: the grid-form manual has been converted by
            # _manual_from_grid by this point (nodes now present, grid
            # preserved) -- keying on "nodes is None" here made the hook
            # unreachable for the very input class it targets (caught
            # 12-19: rb_lane absent from every combined acceptance run).
            _p = manual.get("pitch") or getattr(cfg, "pitch", None)
            _p = _p[1] if isinstance(_p, (list, tuple)) else (_p or 0.0)
            _rb_entries = _rb_lane_entries(manual["grid"], edges,
                                           nodes_px, _p)
            if _rb_entries:
                _edges_list = list(manual.get("edges") or [])
                _have = {(it.get("a"), it.get("b")) for it in _edges_list
                         if isinstance(it, dict)}
                for it in _rb_entries:
                    if (it["a"], it["b"]) not in _have:
                        _edges_list.append(it)
                manual["edges"] = _edges_list
                if from_meta is not None:
                    from_meta["rb_lane"] = {
                        "edges": len(_rb_entries),
                        "designations": {
                            "%s->%s" % (it["a"], it["b"]):
                                (it["anchors"]["src"], it["anchors"]["dst"])
                                for it in _rb_entries}}
    if manual is not None:
        manual_styles, free_derived = _manual_edge_styles(
            manual, edges, wps=manual_wps)
        arc_ctrls = _manual_arc_ctrls(manual, edges)
    _short_arc_downgrades = {}
    for i, (a, b) in enumerate(edges):
        if manual_wps.get((a, b)):
            continue
        st = manual_styles.get((a, b))
        if st == "straight":
            A, B = nodes_px[a], nodes_px[b]
            pa = border_point(A[0], A[1], A[2] / 2.0, A[3] / 2.0,
                              B[0] - A[0], B[1] - A[1])
            pb = border_point(B[0], B[1], B[2] / 2.0, B[3] / 2.0,
                              A[0] - B[0], A[1] - B[1])
            routes[i] = {"kind": "line", "points": [list(pa), list(pb)],
                         "press": 0, "min_clear": None, "cross": 0,
                         "cross_edges": 0, "ang_a": 0.0, "ang_b": 0.0}
        elif st == "arc":
            # jacky 2026-11-23 (congest->pressure verdict, same philosophy
            # as the 2026-11-22 ARC_PREF_MIN_CHORD ruling): an arc on a
            # short chord is noise.  The replay downgrades a user arc
            # whose EXPORTED BOW (ctrl) sits on a facing-border chord
            # below the chord gate to the straight line and records the
            # downgrade -- the engine never re-derives a big bow from a
            # small hand wiggle.  A bare style="arc" token (no ctrl) is
            # EXPLICIT intent, not jitter: it keeps the arc with an
            # engine-chosen modest bow (measured hdd-supply-chain
            # cloud->stx; the 11-12 replay contract test pins it).
            arc_ctrl_probe = arc_ctrls.get((a, b))
            if arc_ctrl_probe is not None:
                _A0, _B0 = nodes_px[a], nodes_px[b]
                _pa0 = border_point(_A0[0], _A0[1], _A0[2] / 2.0,
                                    _A0[3] / 2.0, _B0[0] - _A0[0],
                                    _B0[1] - _A0[1])
                _pb0 = border_point(_B0[0], _B0[1], _B0[2] / 2.0,
                                    _B0[3] / 2.0, _A0[0] - _B0[0],
                                    _A0[1] - _B0[1])
                if math.hypot(_pb0[0] - _pa0[0], _pb0[1] - _pa0[1]) \
                        < ARC_PREF_MIN_CHORD and _straight_clear(
                    _pa0, _pb0, nodes_px, a, b, cfg.clearance):
                    routes[i] = {"kind": "line",
                                 "points": [list(_pa0), list(_pb0)],
                                 "press": 0, "min_clear": None, "cross": 0,
                                 "cross_edges": 0, "ang_a": 0.0,
                                 "ang_b": 0.0}
                    _short_arc_downgrades[i] = round(math.hypot(
                        _pb0[0] - _pa0[0], _pb0[1] - _pa0[1]), 1)
                    continue
            arc_ctrl = arc_ctrls.get((a, b))
            if arc_ctrl is not None:
                # final-form exported ctrl: replay the viewer's live quad
                # verbatim on the facing-border chord (the T1 pass below
                # re-projects the endpoints onto their resolved anchors and
                # keeps this ctrl untouched -- no further translation)
                from .routing import quad_points as _qp_ctrl
                A, B = nodes_px[a], nodes_px[b]
                pa = border_point(A[0], A[1], A[2] / 2.0, A[3] / 2.0,
                                  B[0] - A[0], B[1] - A[1])
                pb = border_point(B[0], B[1], B[2] / 2.0, B[3] / 2.0,
                                  A[0] - B[0], A[1] - B[1])
                pts = _qp_ctrl(pa, arc_ctrl, pb)
                routes[i] = {"kind": "arc", "points": [list(p) for p in pts],
                             "ctrl": [float(arc_ctrl[0]), float(arc_ctrl[1])],
                             "ctrl_final": True,
                             "press": 0, "min_clear": None, "cross": 0,
                             "cross_edges": 0, "ang_a": 0.0, "ang_b": 0.0}
            else:
                pts, ctrl = _forced_arc_route(nodes_px, a, b, cfg.clearance)
                routes[i] = {"kind": "arc", "points": [list(p) for p in pts],
                             "press": 0, "min_clear": None, "cross": 0,
                             "cross_edges": 0, "ang_a": 0.0, "ang_b": 0.0,
                             "ctrl": list(ctrl)}
    if manual_styles and from_meta is not None:
        from_meta["styled_edges"] = len(manual_styles)
        if _short_arc_downgrades:
            from_meta["arc_downgrades"] = {
                "%s->%s" % (edges[i][0], edges[i][1]): ch
                for i, ch in sorted(_short_arc_downgrades.items())}
    # T1: user-specified standard anchors (demo-2d endpoint
    # drag / anchor click export, edges[].anchors). A designated endpoint is
    # placed EXACTLY on the standard anchor coordinate (anchors.py caliber)
    # and the edge joins the frozen set below (same family as the manual-
    # waypoint freeze) so the later repair passes leave it untouched.
    # Straight / arc / waypoint routes all honor the designation; an arc ctrl
    # translates with the mean endpoint delta (viewer arcEpPts caliber); the
    # unspecified end keeps its existing route endpoint (viewer endPt
    # fallback caliber). A designated endpoint on a vg polyline collapses the
    # route to the straight line between the (possibly moved) endpoints --
    # corner/fillet geometry would be stale after an endpoint move, and the
    # recheck grades the result honestly. Same geometry/certificate recheck,
    # no leniency.
    manual_anchors = {}
    if manual is not None:
        manual_anchors = _manual_anchors(manual, edges)
    _explicit_anchors, _language_anchors = {}, {}
    if manual is not None:
        _explicit_anchors = dict(manual_anchors)   # provenance: user designations
    if manual is not None and cfg.manual_anchor_language:
        # Anchor language T1 (engine card 2026-12-05): edges the manual
        # JSON leaves entirely unannotated get the derivation and join
        # the frozen set -- every edge T1-pinned is the manual mode's
        # default (the dense anchor_snap trap).  User-touched edges stay
        # exactly as exported.
        from .anchorlang import merge_language_anchors
        manual_anchors, _anchor_src = merge_language_anchors(
            manual_anchors, edges, nodes_px,
            skip=set(manual_wps) | set(manual_styles))
        _language_anchors = {k: v for k, v in manual_anchors.items()
                             if _anchor_src.get(k) == "language"}
        if from_meta is not None:
            from_meta["anchor_sources"] = {
                "user_edges": len(_explicit_anchors),
                "language_edges": len(_language_anchors)}
    if manual_anchors:
        from .routing import quad_points as _quad_points

        def _anchor_xy(A, aid):
            for p in _standard_anchors(A[0], A[1], A[2] / 2.0, A[3] / 2.0):
                if p[0] == aid:
                    return (p[1], p[2])
            raise ValueError(f"anchor id not resolvable: {aid!r}")   # guarded by _manual_anchors

        for i, (a, b) in enumerate(edges):
            sel = manual_anchors.get((a, b))
            if not sel:
                continue
            A, B = nodes_px[a], nodes_px[b]
            r = routes[i]
            # T1: per-end user designation marker -- anchor_snap / lens joint
            # passes treat these ends as frozen (never re-anchored, never
            # counted as snap failures), same family as waypoint-kind edges.
            _ua = {}
            if "src" in sel:
                _ua[0] = sel["src"]
            if "dst" in sel:
                _ua[1] = sel["dst"]
            r["ua_ends"] = _ua
            pts = r["points"]
            pa0, pb0 = list(pts[0]), list(pts[-1])
            # Caliber: the designated end lands EXACTLY on its standard
            # anchor; the unspecified sibling end snaps to the standard
            # anchor nearest to the border point aimed at the designated
            # end (same 16-set nearest-anchor family as the waypoint/free
            # endpoint override -- anchors_standard then holds by
            # construction even when the underlying route is a raw
            # border-point lane polyline). Contested slots are resolved
            # downstream by anchor_snap's give-way ladder.
            pa = list(_anchor_xy(A, sel["src"])) if "src" in sel else None
            pb = list(_anchor_xy(B, sel["dst"])) if "dst" in sel else None
            if pa is None:
                pa_bp = border_point(A[0], A[1], A[2] / 2.0, A[3] / 2.0,
                                     (pb or pb0)[0] - A[0], (pb or pb0)[1] - A[1])
                pa = list(_nearest_anchor(A[0], A[1], A[2] / 2.0, A[3] / 2.0,
                                          pa_bp[0], pa_bp[1])[1:])
            if pb is None:
                pb_bp = border_point(B[0], B[1], B[2] / 2.0, B[3] / 2.0,
                                     pa[0] - B[0], pa[1] - B[1])
                pb = list(_nearest_anchor(B[0], B[1], B[2] / 2.0, B[3] / 2.0,
                                          pb_bp[0], pb_bp[1])[1:])
            if r["kind"] == "arc":
                if r.get("ctrl_final"):
                    # exported final-form ctrl: the viewer's live quad is
                    # replayed verbatim on the resolved anchor endpoints --
                    # no further translation (that is the preview==rerender
                    # contract)
                    ctrl = [float(c) for c in r["ctrl"]]
                    n = max(len(pts) - 1, 2)
                    r["points"] = [[float(x), float(y)]
                                   for x, y in _quad_points(pa, ctrl, pb, n)]
                    r["ctrl"] = ctrl
                else:
                    ctrl0 = r.get("ctrl") or [(pa0[0] + pb0[0]) / 2.0,
                                              (pa0[1] + pb0[1]) / 2.0]
                    ctrl = [ctrl0[0] + ((pa[0] - pa0[0]) + (pb[0] - pb0[0])) / 2.0,
                            ctrl0[1] + ((pa[1] - pa0[1]) + (pb[1] - pb0[1])) / 2.0]
                    n = max(len(pts) - 1, 2)
                    r["points"] = [[float(x), float(y)]
                                   for x, y in _quad_points(pa, ctrl, pb, n)]
                    r["ctrl"] = ctrl
            else:
                if r["kind"] == "vg":
                    r.pop("vg_corners", None)
                    r.pop("vg_fillets", None)
                    r["kind"] = "line"
                pts[0] = [float(pa[0]), float(pa[1])]
                pts[-1] = [float(pb[0]), float(pb[1])]
                if r["kind"] == "waypoints":
                    dedup = [pts[0]]
                    for q in pts[1:]:
                        if math.dist(dedup[-1], q) > 0.5:
                            dedup.append(q)
                    r["points"] = dedup
    if manual_anchors and from_meta is not None:
        from_meta["anchor_edges"] = len(manual_anchors)
        if _explicit_anchors:
            from_meta["user_anchors"] = {f"{a}->{b}": dict(sel)
                                         for (a, b), sel in sorted(_explicit_anchors.items())}
        if _language_anchors:
            # honest provenance: the language-derived T1 pins, kept
            # separate from the user's own designations
            from_meta["language_anchors"] = {
                f"{a}->{b}": dict(sel)
                for (a, b), sel in sorted(_language_anchors.items())}
    # Readability first: look for a readable variant of each USER arc
    # (designated anchors or merely styled 'arc') BEFORE the gate fallback
    # may replace it with the engine's own route (_manual_arc_repair).
    # Residuals are recorded, never hidden.
    _arc_repairs = {}
    _promotions = {}
    _pre_promo = {}
    _user_arcs = [i for i, (a, b) in enumerate(edges)
                  if routes.get(i, {}).get("kind") == "arc"
                  and ((manual_anchors.get((a, b)) or {})
                       or manual_styles.get((a, b)) == "arc")]
    if _user_arcs:
        # Candidates are measured against the OTHER edges as they will be
        # delivered: a trial run of the repair chain on cloned routes gives
        # that canvas.  (Measured on traffic: against the raw pre-chain
        # routes, column detours "crossed" every right-side candidate and
        # the repair gave up on 34 arcs that are clean on delivery.)
        _probe = {k: _clone_route(r) for k, r in routes.items()}
        _probe, _ = _repair_chain(
            router, _probe, er_presets, engine, cfg, nodes, edges,
            constructed, manual_wps, manual_styles, manual_anchors)
        _arc_repairs = _manual_arc_repair(
            nodes_px, edges, routes, manual_styles, manual_anchors,
            cfg.clearance, canvas=_probe)
        if _arc_repairs and from_meta is not None:
            from_meta["arc_repairs"] = {
                "%s->%s" % (rec["a"], rec["b"]): rec
                for rec in _arc_repairs.values()}
        # J3 ladder completion on the SAME probe canvas: engine detours
        # (vg/poly) of unstyled edges owe the line tier an arc attempt
        # before the polyline family is served (jacky 2026-11-23 verdicts
        # 2/4/5 -- measured trigger: trips->congest's vg thread).
        _pre_promo = {k: _clone_route(r) for k, r in routes.items()}
        _promotions = _manual_arc_promotion(
            nodes_px, edges, routes, manual_styles, manual_anchors,
            manual_wps, cfg.clearance, canvas=_probe)
        if _promotions and from_meta is not None:
            from_meta["engine_arc_promotions"] = {
                rec["edge"]: {k: v for k, v in rec.items() if k != "edge"}
                for rec in _promotions.values()}
            print("[stdraw] manual arc promotion: engine detours served as "
                  "arcs where a clean bow exists: " +
                  "; ".join("%s (%s->arc, bow %.0fpx)" % (
                      rec["edge"], rec["from_kind"], rec["bow_px"])
                      for rec in _promotions.values()))
    # Manual-mode hard-gate fallback (user authority ends where hard gates
    # begin): score every user-styled / user-anchored route with the same
    # accounting as the geometry gates; breaching routes fall back to the
    # engine's own delivery (snapshot taken before the injection) so the
    # router's mutual-pair lens offset / press avoidance / clearance
    # machinery delivers gate-clean geometry.  Gate-clean user styles are
    # honored untouched -- benign manual layouts stay byte-identical.
    if manual is not None and _manual_base is not None:
        _styled = {(a, b) for (a, b) in edges
                   if (manual_styles.get((a, b)) or manual_anchors.get((a, b)))
                   and not manual_wps.get((a, b))}
        _crossing_free = {(a, b) for (a, b) in _styled
                          if (a, b) in free_derived}
        if _styled:
            _fb = _manual_gate_fallback(nodes_px, edges, routes, _styled,
                                        cfg.clearance,
                                        crossing_free=_crossing_free)
            if _fb:
                _fb_edges = []
                for i in sorted(_fb):
                    a, b = edges[i]
                    rec = {"edge": f"{a}->{b}", "reason": _fb[i]}
                    if manual_styles.get((a, b)):
                        rec["user_style"] = manual_styles[(a, b)]
                    if manual_anchors.get((a, b)):
                        rec["user_anchors"] = dict(manual_anchors[(a, b)])
                    if arc_ctrls.get((a, b)):
                        rec["user_ctrl"] = list(arc_ctrls[(a, b)])
                    manual_styles.pop((a, b), None)
                    manual_anchors.pop((a, b), None)
                    arc_ctrls.pop((a, b), None)
                    routes[i] = _clone_route(_manual_base[i])
                    _fb_edges.append(rec)
                if from_meta is not None:
                    from_meta["manual_fallback"] = _fb_edges
                    if "styled_edges" in from_meta:
                        from_meta["styled_edges"] = len(manual_styles)
                    if "anchor_edges" in from_meta:
                        from_meta["anchor_edges"] = len(manual_anchors)
                    if "user_anchors" in from_meta:
                        from_meta["user_anchors"] = {
                            f"{a}->{b}": dict(sel)
                            for (a, b), sel in sorted(manual_anchors.items())}
                print("[stdraw] manual fallback: user-styled routes breached "
                      "hard gates; engine routing took over: " +
                      "; ".join(f"{e['edge']} ({e['reason']})"
                                for e in _fb_edges))
    _timing.mark("manual_injection")
    # ⑤ repair chain: coincidence -> (legacy: midband + fan) -> arrival
    # -> anchor_snap (v1 skip / dense probe / low-density probe) -> lens post
    routes, _snap_deferred = _repair_chain(
        router, routes, er_presets, engine, cfg, nodes, edges,
        constructed, manual_wps, manual_styles, manual_anchors,
        extra_frozen=set(_promotions) if _promotions else ())
    # P3-2: nest sibling skip-arcs -- the analytic bow picks sides
    # independently, so two siblings from one node can cross mid-air
    # (measured on S3-wef: v 10->12, 7 fan pairs).  Mirror-flip one arc
    # per fan-crossing pair, delivered-caliber guarded.  User-designed
    # routes are frozen contracts (never reshaped).  Hint path only.
    if manual is not None and len(nodes) > 10             and os.environ.get("STDRAW_P3_SLOT", "1") != "0":
        _nest_frozen = {i for i, (a, b) in enumerate(edges)
                        if constructed.get((a, b)) is not None
                        or manual_wps.get((a, b))
                        or manual_styles.get((a, b))
                        or manual_anchors.get((a, b))}
        if router.fan_arc_nest(routes, frozen=_nest_frozen,
                               uncross_pairs=True):
            _timing.mark("repair:fan_arc_nest")
    # stdraw20: a repaired user arc must still be readable on the DELIVERED
    # canvas -- the chain may have moved other lines since the probe.  If
    # not, the engine's own route is served for that edge and the record
    # says so (the same restore the gate fallback performs).  Promoted
    # arcs get the same verification -- the chain's lens/arrival passes
    # move OTHER lines, and two promotions were staged against the probe
    # canvas (each other still in vg/poly form there), so a promoted pair
    # can only be trusted on the assembled canvas.
    if _arc_repairs and _manual_base is not None:
        for _i, _rec in _arc_repairs.items():
            if not _rec.get("repaired"):
                continue
            _ok, _info = _arc_readable(nodes_px, edges, routes, _i,
                                       routes[_i]["points"], cfg.clearance,
                                       hug_always=True)
            if not _ok:
                routes[_i] = _clone_route(_manual_base[_i])
                _rec["repaired"] = False
                _rec["lost_after_chain"] = _info
    if _promotions:
        for _i in sorted(_promotions):
            _ok, _info = _arc_readable(nodes_px, edges, routes, _i,
                                       routes[_i]["points"], cfg.clearance,
                                       hug_always=True)
            if not _ok:
                routes[_i] = _pre_promo[_i]
                rec = from_meta["engine_arc_promotions"].get(
                    "%s->%s" % edges[_i]) if from_meta is not None else None
                if rec is not None:
                    rec["lost_after_chain"] = _info
            else:
                # the delivered-canvas measurements (the probe canvas the
                # candidate was chosen on is exact for crossings/press/
                # clearance but only approximate for line hugging)
                _rec["delivered"] = _info
    # M2-A quantize-then-measure accounting boundary: the router-theory
    # crossing count is taken on DELIVERED-precision coordinates, so the
    # stored router_cross_pairs and the certificate's delivered-geometry
    # recount agree by construction (registered incident: ring-construct
    # tourism -- a float-only crossing vanished under delivery rounding
    # and the honest dual-caliber reconciliation refused the certificate).
    # Search-time float counts stay float; only this boundary quantizes.
    router_pairs = _delivered_crossing_pairs(
        [(edges[_i][0], edges[_i][1],
          [(_dq(px), _dq(py)) for px, py in routes[_i]["points"]])
         for _i in sorted(routes)])
    # constructed edges are frozen for both post-route passes below (the
    # hotspot reroute's belt-and-braces skip, the table veto).
    _cfrozen = set()
    for _i, (_a, _b) in enumerate(edges):
        if constructed.get((_a, _b)) is not None:
            _cfrozen.add(_i)
    # dense-frontier hotspot reroute (2026-11-24): certificate-caliber
    # single-edge elimination on the final canvas.  AUTO layered path
    # only, and NEVER on frozen edges -- the manual path's user routes
    # are frozen contracts, and CONSTRUCTED engines (ring / spine /
    # comb / ...-construct) deliver rule-built routes whose discipline
    # (anchor membership, form gates) a generic candidate reroute breaks
    # -- measured: ring-construct tourism re-routed to vis 1 -> 0 but the
    # marginal float crossing vanished under delivery rounding, the dual
    # accounting honestly refused (router 1 vs geometry 0), and
    # anchors_standard broke (certified_b -> uncertified).  The
    # constructed-dict skip stays as belt-and-braces.  Strict-improvement
    # acceptance keeps already-optimal layered canvases byte-identical.
    _hotspot = (None, None)
    _rerouted = False
    # P3-2 (2026-12-17): the hotspot reroute now also serves the HINT
    # path.  On the manual path the frozen set grows by the USER-DESIGNED
    # edges (style / anchors / waypoints -- those are contracts), but
    # ENGINE fallback routes (wrap / line / vg chosen by the router) are
    # the engine's own delivery and stay reroute-eligible: measured on
    # S3-wef, a single water->desal wrap crossed 4-5 sibling edges while
    # gate-clean vg separations existed in the pool.  Strict-improvement
    # acceptance is unchanged.
    if not str(engine).endswith("-construct"):
        if manual is not None:
            _cfrozen |= {i for i, (a, b) in enumerate(edges)
                         if manual_styles.get((a, b))
                         or manual_anchors.get((a, b))
                         or manual_wps.get((a, b))}
        _hotspot = _visual_hotspot_reroute(router, routes, edges,
                                           cfg.clearance, skip=_cfrozen)
        if _hotspot[1] < _hotspot[0]:
            _rerouted = True
            if from_meta is not None:
                from_meta["visual_hotspot_reroute"] = {
                    "before": _hotspot[0], "after": _hotspot[1]}
            print("[stdraw] visual hotspot reroute: %d -> %d crossing(s)"
                  % _hotspot)
    # P3-0 (GLM-5.4 verdict 2026-12-16 §3.2, jacky GO): face-slot
    # allocation + anchor-membership guarantee -- hint/manual path ONLY.
    # Runs AFTER the hotspot reroute: the hotspot moves edges onto
    # candidates whose endpoints may sit off the 16-anchor set (anchor_snap
    # has already run inside the chain), so membership is re-guaranteed
    # here, then the nest takes one more sweep at any fan pairs the
    # reroute created.  Fixed per-cluster budget, floor-tuple guarded
    # acceptance, honest unresolved records.
    if manual is not None and os.environ.get("STDRAW_P3_SLOT", "1") != "0":
        routes, _p3 = _p3_face_slot_pass(nodes_px, widths, card_h, edges,
                                         routes, router,
                                         from_meta=from_meta)
        if _rerouted and router.fan_arc_nest(routes, frozen=_cfrozen):
            _timing.mark("repair:fan_arc_nest_post")
        # P3-2: edge-local crossing-driven reroute -- the complement of
        # coincide_reroute.  Runs LAST (after the P3-0 membership pass and
        # the nest sweep): reroutes any edge still holding >= 2 delivered
        # visual crossing pairs (the water->desal wrap case) onto
        # gate-clean candidates, per-edge delta guarded.  Hint path only.
        if os.environ.get("STDRAW_P3_SLOT", "1") != "0":
            _cfrozen |= {i for i, (a, b) in enumerate(edges)
                         if manual_styles.get((a, b))
                         or manual_anchors.get((a, b))
                         or manual_wps.get((a, b))}
            if router.edge_local_reroute(routes, edges, frozen=_cfrozen):
                _timing.mark("repair:edge_local_reroute")

    # routing-exit veto of the joint decision table (edgestyle §21): a
    # delivered shape that contradicts the table on an owner-ruled row is
    # re-served in the table's shape when that shape passes every hard gate
    # on this canvas; otherwise the canvas stays byte-identical.  AUTO
    # layered path only -- never on manual routes or constructed engines
    # (the hotspot reroute's guard), never on frozen edges.  It runs AFTER
    # the hotspot reroute, the last pass that may change a route: placed
    # before it, the reroute ran on past the table's verdict and the
    # final canvas kept the overruled shape (measured on the corpus:
    # burnout-quality stayed byte-identical although its arc -> line
    # verdict is servable on the final canvas).
    _veto = []
    if cfg.table_veto and manual is None \
            and not str(engine).endswith("-construct"):
        _veto = _table_veto(router, routes, graph, skip=_cfrozen)
        if _veto:
            if from_meta is not None:
                from_meta["table_veto"] = _veto
            print("[stdraw] table veto: %d edge(s) re-served (%s)"
                  % (len(_veto), ", ".join(
                      "%s %s->%s" % (r["edge"], r["from"], r["to"])
                      for r in _veto[:6])))
    # Both passes above sit BELOW the M2-A accounting boundary: when either
    # changed a route, the stored crossing count is the pre-pass one.  Take
    # it again on the delivered routes -- the hotspot reroute only removes
    # crossings and the veto serves only crossing-free candidates, so the
    # count can only drop.  Measured on the corpus: on three graphs the
    # hotspot reroute removed a crossing and the certificate's
    # "routing_consistent" check refused the canvas on the stale count
    # ("routing theory 9 vs geometric recheck 7").
    if _rerouted or _veto:
        router_pairs = _delivered_crossing_pairs(
            [(edges[_i][0], edges[_i][1],
              [(_dq(px), _dq(py)) for px, py in routes[_i]["points"]])
             for _i in sorted(routes)])

    # ⑦ delivery assembly: R/B coloring, edges_out, viewBox shift,
    # vg/waypoint finalize, mode trace, v4 metadata
    v4 = _assemble_v4(graph, nodes, edges, routes, pos, y, widths, card_h,
                      deg0, rows, engine, pos_meta, from_meta, manual,
                      _mode_rules, router_pairs, _snap_deferred, er_report,
                      cfg, linestyle)
    from .delivery import stamp_coordinates_only
    _timing.mark("delivery")
    _timing.finish()
    return stamp_coordinates_only(v4)
