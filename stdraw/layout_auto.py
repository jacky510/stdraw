# -*- coding: utf-8 -*-
"""auto layout layer (② objective-function rework): layering + order/position optimization + crossing count in the objective + regularity terms.

Differences from the internal planar module (planar.py, plane-embedding
construction; formerly the retired ortho-v1 recipe):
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
import contextvars
import math
import os
import sys
import contextvars as _contextvars
from collections import defaultdict

from . import textmetrics
from . import routing as _routing
from . import timing as _timing
from .visibility import reset_caches as _reset_route_caches
from .anchors import ANCHOR_IDS, standard_anchors as _standard_anchors
from .anchors import is_anchor_id as _is_anchor_id
from .anchors import anchor_point as _anchor_point
from .anchors import rail_tip as _rail_tip
from .anchors import rounded_tip as _rounded_tip
from .routing import (Router, CLEARANCE, SIDE_MARGIN, PAIR_SEP_W,
                      ANCHOR_MIN_DEG, border_point, EvalCache)
from .anchors import nearest_anchor as _nearest_anchor
from . import anchor_designations as _anchor_designations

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

# Ring-family placement-layer penalty triggers (fixes 3+4, ADR-0022).
# RING_DETOUR_TRIGGER: a routed edge longer than 1.1x its direct endpoint
# distance counts as a detour (the acceptance caliber; detour = placement
# failure compensation, measured AFTER routing because x,y cannot predict
# anchor selection).  RING_CV_PENALTY_TRIGGER: the former global
# spacing-CV gate caliber (<= 0.35) -- ring mode must not wave a poor
# GLOBAL regularity through on its on-ring CV alone (the repro figure
# read on-ring CV 0.0023 vs global NN CV 0.382 with a 291px-isolated
# ring vertex).  Above either trigger the ring plan no longer auto-wins:
# the trial runs the rotation feedback ladder, and the layered candidate
# is compared (see _layout_candidates) with the penalty in the score.
RING_DETOUR_TRIGGER = 1.1
RING_CV_PENALTY_TRIGGER = 0.35
# Joint residual spacing balance trigger (placement-balance fix): a
# declared-loop ring whose greedy residual delivery lands above this global
# NN CV re-picks the residual combination jointly.  Band basis: the manual
# house baseline sits at CV 0.070 and the acceptance band of the corpus
# fixture is CV <= 0.15 -- the greedy pick's 0.25 floor is unreachable to
# the band under ANY ring radius or rotation (measured family sweep), so
# the balance must happen at the residual-combination level.
RING_CV_BALANCE_TRIGGER = 0.15
_RING_FEEDBACK_TOP_K = 3
# final-delivery repair (corridor nudge + corner-hit re-anchor) runs ONCE
# per outer layout() -- disabled inside the feedback ladder's recursive
# candidate pipelines (their outputs are compared pre-repair, and the
# winner is repaired exactly once after selection)
_NUDGE_CTX = contextvars.ContextVar("stdraw_nudge_ctx", default=True)      # delivery-level evaluations per triggering figure (full pipeline each; bounded cost; K=2 measured-insufficient: the trial-ordered top-2 can BOTH fail a delivered gate while the #3 is clean)
_RING_FEEDBACK_MIN_GAIN = 0.05   # a candidate must beat rot-0 by this much (worst ratio AND excess) to earn a full-pipeline evaluation

# Delivery-level candidate evaluation context (see _layout_pipeline):
# _RING_ROT_CTX pins the ring polygon rotation for the whole inner
# pipeline run; _RING_LADDER_CTX disables the ranking pass so the inner
# run cannot recurse into another candidate scan.
_RING_ROT_CTX = _contextvars.ContextVar("stdraw_ring_rot_pin", default=None)
_RING_LADDER_CTX = _contextvars.ContextVar("stdraw_ring_ladder_on", default=True)

# Reverse-form gate scope (owner ruling; docs/adr/ADR-0009; widened to
# spine-wing/ring-cycle once manual ground truth landed in
# benchmarks/manual): a structural form that was detected but abandoned
# (trial gate fail -> layered fallback) degrades the certificate
# (form_fallback meta -> metrics.py topology_form_fallback gate + grade
# uncertified) instead of falling back silently.
_FORM_FALLBACK_MODES = ("radial", "spine-wing", "ring-cycle")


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


def _resync_vg_points(routes):
    """Re-derive ``points`` of every vg route from its own corner/fillet
    parameters so the measured polyline IS the rendered ``path_d``.

    A vg route carries two geometries: the dense polyline ``points``
    (certificate metrics, ``edges[].anchors``, geometry check 13) and
    ``vg_corners`` + ``vg_fillets`` (the rendered ``path_d``).  The inline
    endpoint-relocation passes (midband / fan) edit ``points[0]`` /
    ``points[-1]`` in place without writing the corner back, so the two
    geometries drift apart by exactly that shift.  ``Router.anchor_snap``
    re-derives ``points`` from the corners whenever it moves a vg
    endpoint, so a DELIVERED snap aligns the two; when the snap probe is
    deferred or reverted the pre-snap routes are restored and the
    mismatch would ship as-is: the certificate then measures a polyline
    that is not the one drawn (check 13 catches it, 2.4-32 px on the
    random corpus).

    Resyncing on the restore path makes the measurement follow the
    rendering ("measure where you draw"): the midband endpoint shift of
    that route is dropped, the dense polyline IS the rendered path.  A vg
    route is created with ``points = dense_geometry(corner_pts, fillets)``
    and only anchor_snap ever edits corners/fillets (always together with
    points), so routes whose two geometries already agree are untouched
    (numerically identical -> zero byte effect).  Returns the number of
    routes whose points were rewritten."""
    from .visibility import dense_geometry
    changed = 0
    for rt in routes.values():
        if rt.get("kind") != "vg" or rt.get("vg_corners") is None:
            continue
        dense = [[px, py] for px, py in
                 dense_geometry(rt["vg_corners"], rt["vg_fillets"])]
        old = rt["points"]
        if (len(dense) == len(old)
                and all(abs(a[0] - q[0]) < 1e-9 and abs(a[1] - q[1]) < 1e-9
                        for a, q in zip(dense, old))):
            continue
        rt["points"] = dense
        changed += 1
    return changed


class AutoConfig:
    fs_title: float = 12.5
    fs_value: float = 14.0
    card_min_w: int = 96
    card_h: int = 44
    pitch: int = 80            # row pitch: card 44 + inter-row corridor 36 (the source of clearance for detour lanes)
    top: int = 92              # first-row center y (clearance from the parking strip >=18px: 28+22=50 -> 92-22=70)
    park_y: int = 28           # parking-strip center y for isolated nodes
    margin: int = 44
    min_gap: int = 18          # card gap (headroom over the >=16 gate)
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
    # T14 DSL semantic hints (all default empty = hints-free graphs keep
    # every downstream expression and its output bytes byte-for-byte):
    # - hints_main: loop ids declared via "@main" (record);
    # - hints_main_nodes: node ids of those loops (placement centering term);
    # - hints_pairs: (a, b) variable pairs declared via "@pair" (same-row
    #   pairs gain an adjacency term in the placement objective).
    column_order: list = None
    hub_side: dict = None
    hints_main: list = None
    hints_main_nodes: list = None
    hints_pairs: list = None
    target_w: int = 1280
    target_h: int = 680
    aspect_min: float = 1.5
    # anchors-as-prior S2: deterministic mirror-symmetry post-pass at the
    # END of stage 2 (routing).  DEFAULT OFF -- with the flag off, layout()
    # never enters symmetrize.apply_mirror_symmetry, so every byte-pinned
    # consumer (gate A, frozen baselines, STDRAW_PIN) is constructively
    # unaffected.  Opt in via CLI --mirror-symmetry.
    mirror_symmetry: bool = False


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


def _solve_positions(nodes, rows, widths, cfg: AutoConfig, linestyle, edges):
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
        snap = cfg.snap_regular if len(nodes) <= 10 else cfg.grid
        res, status = _cpsat_positions(nodes, rows, widths, cfg, einfo, max_x, snap,
                                       det_budget)
        if res is None and snap != cfg.grid:      # 24px snap infeasible -> fall back to the 8px grid
            res, status = _cpsat_positions(nodes, rows, widths, cfg, einfo, max_x,
                                           cfg.grid, det_budget)
        if res is not None:
            extra = {}
            if det_budget is not None:
                # only the budgeted path (n>10) writes meta: the small-graph path keeps historical output byte-for-byte unchanged
                extra = {"solver_status": status,
                         "solver_det_budget": det_budget}
            return res, "cp-sat", extra
    return _construct_positions(nodes, rows, widths, cfg, edges), "construct", {}


CP_SAT_DET_BUDGET = 8.0   # deterministic time budget (det units; measured on n20: ~=17s wall clock per 8 det)




def _cpsat_positions(nodes, rows, widths, cfg, einfo, max_x, grid, det_budget=None):
    """CP-SAT: decision variables = box-center x; objective = crossing count + sum(|dx|); constraints = clearance/grid/bounds.

    det_budget: deterministic time budget (max_deterministic_time, the
    operation-count caliber) - past budget, take the current best incumbent
    (FEASIBLE) and stop proving optimality. None = no budget (the historical
    behavior: solve to optimality). Returns (solution or None, "optimal"/"feasible").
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
    lens = []
    for a, b, _, _ in einfo:
        d = m.NewIntVar(0, max_x, "")
        m.AddAbsEquality(d, xs[a] - xs[b])
        lens.append(d)
    # T14 semantic hints (gated on hint presence — a hints-free graph keeps
    # the historical objective expression and its bytes byte-for-byte):
    # - @main: pull the main-loop nodes toward the canvas center
    # - @pair (same row): minimize the pair's horizontal distance (the
    #   clearance constraints floor it at the adjacent-packing distance)
    hint_terms = []
    main_nodes = [v for v in (getattr(cfg, "hints_main_nodes", None) or [])
                  if v in xs]
    if main_nodes:
        center = max_x // 2
        for v in main_nodes:
            dv = m.NewIntVar(0, max_x, "")
            m.AddAbsEquality(dv, xs[v] - center)
            hint_terms.append(2 * dv)
    for (a, b) in (getattr(cfg, "hints_pairs", None) or []):
        if a in xs and b in xs and row_of[a] == row_of[b]:
            dp = m.NewIntVar(0, max_x, "")
            m.AddAbsEquality(dp, xs[a] - xs[b])
            hint_terms.append(8 * dp)
    m.Minimize(60 * sum(cross_vars) + sum(lens) + sum(hint_terms))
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
    # T14 @pair (construct path): same-row pairs packed adjacently — b moves
    # right after a in its row order (gated on hint presence; hints-free
    # graphs keep the historical order expression and bytes)
    for (a, b) in (getattr(cfg, "hints_pairs", None) or []):
        if a in row_of and b in row_of and row_of[a] == row_of[b]:
            orow = order[row_of[a]]
            if a in orow and b in orow and orow.index(b) != orow.index(a) + 1:
                orow.remove(b)
                orow.insert(orow.index(a) + 1, b)
    for r, vs in enumerate(rows):
        xs, cursor = [], 0
        for v in order[r]:
            xs.append(cursor + widths[v] / 2 + cfg.min_gap)
            cursor += widths[v] + cfg.min_gap * 2
        total = xs[-1] + widths[vs[-1]] / 2 + cfg.min_gap
        shift = (max(0, _content_w(rows, widths, cfg)) - total) / 2
        for v, x in zip(vs, xs):
            pos[v] = int(round((x + shift) / cfg.grid)) * cfg.grid
    # T14 @main (construct path): rigid integer shift of the whole placement
    # so the main-loop node centroid lands on the content center (deterministic;
    # clamped to keep the left margin)
    main_nodes = [v for v in (getattr(cfg, "hints_main_nodes", None) or [])
                  if v in pos]
    if main_nodes:
        content_w = _content_w(rows, widths, cfg)
        target = content_w // 2
        centroid = sum(pos[v] for v in main_nodes) / len(main_nodes)
        delta = int(round((target - centroid) / cfg.grid)) * cfg.grid
        if delta:
            min_x = min(pos.values())
            if min_x + delta < cfg.margin:
                delta = (cfg.margin - min_x) // cfg.grid * cfg.grid
            if delta:
                for v in pos:
                    pos[v] += delta
    return pos


def _content_w(rows, widths, cfg):
    return max((sum(widths[v] for v in vs) + cfg.min_gap * (len(vs) + 1))
               for vs in rows) + 2 * cfg.margin


def _route_total(nodes_px, edges, cfg, hard_gates=False, quality=False,
                 eval_cache=None):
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
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch, quality=quality,
                    eval_cache=eval_cache)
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


GAP_TARGET = 36.0        # breathing room: card-gap target (hand-drawn sample set average +35.8px; docs/adr/ADR-0010)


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


def _polish(nodes, edges, rows, pos, y, widths, card_h, cfg, rounds=2,
            hard_gates=False, eval_cache=None):
    """Local search: per-node +/-24/+/-48 horizontal shifts (preserving same-row clearance), scored by routing ground-truth total cost.

    A supplementary refinement over CP-SAT global placement - it explicitly
    feeds "routing feasibility" back into the placement layer.
    Deterministic: fixed traversal order + fixed perturbation set.
    """
    def nodes_px(p):
        return {v: (p[v], y[v], widths[v], card_h) for v in nodes}

    best_pos = dict(pos)
    best_score, best_routes, _ = _route_total(nodes_px(best_pos), edges, cfg,
                                              hard_gates, quality=hard_gates,
                                              eval_cache=eval_cache)
    row_of = {v: r for r, vs in enumerate(rows) for v in vs}
    for _ in range(rounds):
        improved = False
        for v in sorted(nodes):
            row = [u for u in rows[row_of[v]] if u != v]
            for dx in (24, -24, 48, -48, 72, -72):
                nx = best_pos[v] + dx
                if any(abs(nx - best_pos[u]) <
                       (widths[v] + widths[u]) / 2 + cfg.min_gap for u in row):
                    continue
                if nx < cfg.margin or nx > _content_w(rows, widths, cfg) - cfg.margin:
                    continue
                cand = dict(best_pos)
                cand[v] = nx
                sc, routes, _ = _route_total(nodes_px(cand), edges, cfg,
                                             hard_gates, quality=hard_gates,
                                             eval_cache=eval_cache)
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
                                             hard_gates, quality=hard_gates,
                                             eval_cache=eval_cache)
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


def _manual_edge_styles(manual, edges):
    """--from-layout per-edge forced line styles (v0.7.7): {(a,b): style}.

    The export artifact of the demo-2d per-edge style cycle
    (auto/straight/arc/free). Validation mirrors _manual_waypoints: (a,b)
    must be a graph edge; style must be one of the four tokens; "auto"
    entries are dropped (engine default). "free" is carried by waypoints
    (kind=waypoints path), not by this dict.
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
        st = it.get("style")
        if st is None:
            continue
        if st not in ("auto", "straight", "arc", "free"):
            raise ValueError(f"unrecognized line style for edge {a}->{b}: {st!r}")
        if st in ("straight", "arc"):
            out[(a, b)] = st
    return out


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


def _manual_anchors(manual, edges):
    """--from-layout per-edge user anchor designations (T1): {(a,b): sel}.

    sel = {"src": aid | (absent), "dst": aid | (absent)} — the export
    artifact of the demo-2d endpoint drag / anchor click (edges[].anchors,
    viewer userAnchored semantics). Validation mirrors _manual_waypoints:
    (a,b) must be a graph edge and every anchor id must be in the
    anchors.py vocabulary (is_anchor_id: legacy 16-point set + numbered
    side slots g3..g7); entries with neither src nor dst are dropped.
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
            if not _is_anchor_id(aid):
                raise ValueError(f"unknown anchor id for edge {a}->{b} ({end_key}): {aid!r}")
            sel[end_key] = aid
        if sel:
            out[(a, b)] = sel
    return out


def _manual_bows(manual, edges):
    """--from-layout per-edge requested arc curvature (edges[].bow):
    {(a, b): ratio}.

    ratio = sag/chord (apex perpendicular offset off the chord / chord
    length; signed values flip the bow side).  User explicit override
    layer (docs/adr/ADR-0021): the edge is delivered as an arc with
    EXACTLY this sag -- the engine's voluntary curvature band does not
    clamp it (forced semantics).  Validation mirrors _manual_arc_ctrls:
    (a,b) must be a graph edge; the value must be a finite nonzero
    number; an entry that also pins style "straight" is a contradictory
    intent and rejected (input surface).  Deterministic: same input,
    same output.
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
        bow = it.get("bow")
        if bow is None:
            continue
        if (not isinstance(bow, (int, float)) or isinstance(bow, bool)
                or not math.isfinite(float(bow)) or float(bow) == 0.0):
            raise ValueError(f"bow of edge {a}->{b} must be a finite nonzero sag/chord ratio")
        st = it.get("style")
        if st is not None and st not in ("auto", "arc"):
            raise ValueError(f"edge {a}->{b} pins style {st!r} together with bow -- "
                             "bow requests an arc; drop the style or use 'arc'")
        out[(a, b)] = float(bow)
    return out


# Manual-mode mutual-pair separation floor: same caliber as geometry check 12 /
# metrics mutual_pairs_separated (a lens pair closer than this reads as merged).
MANUAL_PAIR_SEP_MIN = 4.0


def _manual_gate_fallback(nodes_px, edges, routes, styled, clearance):
    """Hard-gate evaluation of manual-injected user-styled routes.

    For every edge whose route was replaced by the manual injection (user
    style and/or user anchor designation -- the ``styled`` key set), scores
    the DELIVERED geometry with the same accounting as the geometry gates:

      1. box press (1px margin; own-box samples within 6px of either
         endpoint are exempt -- the attachment zone, identical to check 2);
      2. edge-box clearance (foreign boxes, >= clearance px);
      3. mutual-pair separation (both directions user-styled and closer
         than MANUAL_PAIR_SEP_MIN -> the pair reads as one merged line).

    Returns ``{edge_index: reason}`` for breaching edges (mutual-pair
    breaches are recorded on both directions).  Deterministic; pure
    (routes are only read).
    """
    from .routing import PRESS_MARGIN, dist_point_rect, min_pair_dist, sample_polyline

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


def _bow_arc_route(nodes_px, a, b, bow):
    """Deterministic requested-curvature arc (user bow override layer,
    docs/adr/ADR-0021).

    Anchors = the facing box borders (same rule as _forced_arc_route);
    sag = bow * chord exactly -- the ctrl sits at 2x the requested sag off
    the chord midpoint (the quadratic apex lands at half the ctrl offset),
    on the side the sign picks (positive bows to the right of the a->b
    direction).  No curvature band is consulted: the user value IS the
    delivery.  Deterministic; pure.  Returns (points, ctrl).
    """
    from .routing import border_point, quad_points
    A, B = nodes_px[a], nodes_px[b]
    pa = border_point(A[0], A[1], A[2] / 2.0, A[3] / 2.0,
                      B[0] - A[0], B[1] - A[1])
    pb = border_point(B[0], B[1], B[2] / 2.0, B[3] / 2.0,
                      A[0] - B[0], A[1] - B[1])
    vx, vy = pb[0] - pa[0], pb[1] - pa[1]
    dist = math.hypot(vx, vy)
    n = max(dist, 1e-6)
    nx, ny = vy / n, -vx / n              # right-side unit normal of a->b
    ctrl = [(pa[0] + pb[0]) / 2.0 + nx * 2.0 * bow * dist,
            (pa[1] + pb[1]) / 2.0 + ny * 2.0 * bow * dist]
    return quad_points(pa, ctrl, pb), ctrl


def _ring_detour_worst(routes, edges):
    """Worst routed-detour ratio over all edges: polyline length / direct
    endpoint distance (trial-Router caliber).  The x,y placement layer
    cannot predict anchor selection, so detour is only measurable AFTER
    routing -- this is the feedback measure, not a placement proxy."""
    worst = 1.0
    for i in range(len(edges)):
        pts = routes[i]["points"]
        seg = sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
        d = math.dist(pts[0], pts[-1])
        if d > 1e-9 and seg / d > worst:
            worst = seg / d
    return worst


def _ring_detour_excess(routes, edges):
    """Total detour excess above the trigger (sum of max(0, ratio - 1.1)):
    the ladder's primary key -- one catastrophic edge loses to many
    marginal ones under worst-only ordering."""
    total = 0.0
    for i in range(len(edges)):
        pts = routes[i]["points"]
        seg = sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
        d = math.dist(pts[0], pts[-1])
        if d > 1e-9:
            total += max(0.0, seg / d - RING_DETOUR_TRIGGER)
    return total


def _ring_regularity_penalty(pos, y):
    """(global NN-center CV, isolation) on a ring placement -- the global
    CV is the certificate ``spacing_cv`` caliber (metrics.nn_center_cv,
    single source); isolation = max NN / median NN (the repro figure's
    isolated ring vertex measured NN 291px vs ~134px for the rest)."""
    from . import metrics as _metrics
    cen = {v: (pos[v], y[v]) for v in pos}
    cv = _metrics.nn_center_cv(cen)
    iso = 0.0
    if len(cen) > 1:
        nns = sorted(min(math.dist(cen[a], cen[b]) for b in cen if b != a)
                     for a in cen)
        med = nns[len(nns) // 2]
        if med:
            iso = nns[-1] / med
    return cv, iso


def _placement_penalty_score(pos, y, nodes, widths, card_h, cfg, edges):
    """Candidate comparison score for the ring demotion decision (fix 3):
    (hard-gate proxy fails, worst routed detour, global NN-center CV) --
    lower lexicographic wins.  Both candidates are measured with the SAME
    calibers (trial Router + metrics.nn_center_cv), so the comparison and
    the delivered certificate cannot disagree."""
    from . import metrics as _metrics
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    fails = 0
    if router.final_crossing_pairs(routes) > 2:
        fails += 1
    for _i, _info in routes.items():
        if _info.get("press", 0):
            fails += 1
        _clr = _info.get("min_clear")
        if _clr is None or _clr < cfg.clearance:
            fails += 1
    return (fails,
            round(_ring_detour_worst(routes, edges), 4),
            round(_metrics.nn_center_cv({v: (pos[v], y[v]) for v in pos}), 4))


def _ring_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """Ring placement + routing trial: adopted only if every hard-gate proxy passes; otherwise None (fall back to layered, byte-for-byte unchanged).

    why: optional dict — receives the trial-gate outcome reason (mode
    decision trace).

    The proxy caliber shares its source with the delivered certificate:
    crossings (router theory) <=2, box press=0, edge-box clearance>=clearance,
    mutual-pair separation >=4px, card gap >=16, anchor smoothing >=20deg.
    The final word is certificate_auto's recheck on delivered coordinates (this
    layer is only the deterministic adopt/fallback trial gate).

    Post-routing placement feedback (stdraw20 line landed on main): the
    routed detour ratio is measured after the gate passes; above the
    trigger a bounded deterministic rotation ladder re-places + re-gates
    + re-routes and adopts the best candidate (detour excess, worst,
    global CV).  Every candidate clears the SAME gate, so adoption can
    never trade a hard gate for a shorter line.
    """
    from . import ringlayout
    from .routing import (min_pair_dist, sample_polyline, ANCHOR_MIN_DEG)

    def _why(reason):
        if why is not None:
            why["reason"] = reason
        return None
    adj, _ = ringlayout._adjacency(edges)
    _rot_pin = _RING_ROT_CTX.get()
    try:
        pos, y, meta = ringlayout.place_ring(plan, widths, card_h, cfg, adj,
                                             edges,
                                             rot_deg=(_rot_pin or 0.0),
                                             balance_cv_trigger=(
                                                 RING_CV_BALANCE_TRIGGER))
    except ringlayout.InfeasibleRing:
        return _why("trial: constructed placement infeasible (InfeasibleRing)")
    # n<=10 stdraw20 alignment (2026-12-10): generic-ring plain-key rescue.
    # If the default (ADR-0022-key) pick fails the gate below and the ring
    # is topology-detected (no declared loop), retry ONCE with stdraw20's
    # plain candidate key before falling back to layered.  The default
    # pick is byte-identical on every figure whose trial already passes;
    # the rescue only fires on the trial-failed cascade figures (measured:
    # a random-n10 figure steered onto a chord-hugging residual, edge-box
    # clearance 5.5 < 16).  On success the rescue is recorded in the ring
    # meta (mode decision trace can show it); on failure the original
    # gate reason is kept verbatim.
    _plain_rescue = False

    def _gates_routes(pos, y):
        """The trial gate (same caliber as the delivered certificate).
        Returns (routes, None) on pass, (None, reason) on fail."""
        nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
        # card gap >=16 (place_ring places at 18; a pairwise recheck is the backstop)
        vs = sorted(nodes)
        for i in range(len(vs)):
            for j in range(i + 1, len(vs)):
                a, b = vs[i], vs[j]
                gap_x = abs(pos[a] - pos[b]) - (widths[a] + widths[b]) / 2
                gap_y = abs(y[a] - y[b]) - card_h
                if max(gap_x, gap_y) < cfg.min_gap - 2:      # rect_gap caliber (>=16 gate)
                    return None, "trial gate: card gap < 16 (rect_gap caliber)"
        router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
        routes = router.route_all()
        if router.final_crossing_pairs(routes) > 2:
            return None, "trial gate: router-theory crossings > 2"
        for i, info in routes.items():
            if info.get("press", 0):
                return None, "trial gate: box press != 0"
            clr = info.get("min_clear")
            if clr is None or clr < cfg.clearance:
                return None, "trial gate: edge-box clearance < 16px"
            # anchor smoothing proxy (same caliber as check item 4)
            pts = info["points"]
            for v, p_idx, n_idx in ((edges[i][0], 0, 1),
                                    (edges[i][1], len(pts) - 1, len(pts) - 2)):
                p = nodes_px[v]
                a0 = pts[p_idx]
                if (abs(abs(a0[0] - p[0]) - p[2] / 2) > abs(abs(a0[1] - p[1]) - p[3] / 2) + 1e-9
                        and abs(abs(a0[1] - p[1]) - p[3] / 2) > 0.75):
                    return None, "trial gate: anchor not on the box edge"
                dx, dy = pts[n_idx][0] - a0[0], pts[n_idx][1] - a0[1]
                n = math.hypot(dx, dy)
                if n < 1e-9:
                    return None, "trial gate: degenerate anchor segment"
                on_x = abs(abs(a0[0] - p[0]) - p[2] / 2) <= abs(abs(a0[1] - p[1]) - p[3] / 2)
                tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
                c = abs(dx * tx + dy * ty) / n
                if math.degrees(math.acos(max(0.0, min(1.0, c)))) < ANCHOR_MIN_DEG:
                    return None, "trial gate: anchor smoothing < 20deg"
        # mutual-pair separation >=4px (F1 caliber)
        for i in range(len(edges)):
            for j in range(i + 1, len(edges)):
                if edges[i] != (edges[j][1], edges[j][0]):
                    continue
                md = min_pair_dist(sample_polyline(routes[i]["points"]),
                                   sample_polyline(routes[j]["points"]))
                if md is None or md < 4.0:
                    return None, "trial gate: mutual-pair separation < 4px"
        return routes, None

    routes, gate_err = _gates_routes(pos, y)
    if gate_err and ((meta.get("ring") or {}).get("balance")):
        # the joint balance must never cost the ring its trial gate: fall
        # back to the historical greedy placement (which the gate accepted
        # before the balance existed) -- the balance optimises spacing, it
        # is not allowed to flip the whole figure off the ring engine
        try:
            pos, y, meta = ringlayout.place_ring(plan, widths, card_h, cfg,
                                                 adj, edges,
                                                 rot_deg=(_rot_pin or 0.0))
        except ringlayout.InfeasibleRing:
            return _why("trial: constructed placement infeasible (InfeasibleRing)")
        routes, gate_err = _gates_routes(pos, y)
    if gate_err and not plan.get("declared_loop"):
        # n<=10 stdraw20 alignment (2026-12-10): generic-ring plain-key
        # rescue (see the note at the top of this trial).  One retry with
        # stdraw20's plain candidate key; adopted only when it clears the
        # SAME gate.  Figures whose default pick already passed keep their
        # bytes; on double failure the original gate reason is returned
        # verbatim (trace bytes unchanged).
        try:
            _rpos, _ry, _rmeta = ringlayout.place_ring(
                plan, widths, card_h, cfg, adj, edges,
                rot_deg=(_rot_pin or 0.0), plain_key=True)
        except ringlayout.InfeasibleRing:
            _rpos = None
        if _rpos is not None:
            _rroutes, _rerr = _gates_routes(_rpos, _ry)
            if _rerr is None:
                pos, y, meta = _rpos, _ry, _rmeta
                _ring_meta = meta.setdefault("ring", {})
                if isinstance(_ring_meta, dict):
                    _ring_meta["plain_key_rescue"] = True
                routes, gate_err = _rroutes, None
                _plain_rescue = True
    if gate_err:
        return _why(gate_err)

    plan0 = plan
    plan = dict(plan)
    # adopted joint balance picks (rot invariant; see _score_rot)
    _balance_picks = ((meta.get("ring") or {}).get("balance") or {}).get("picks")
    cv0, iso0 = _ring_regularity_penalty(pos, y)
    det0 = _ring_detour_worst(routes, edges)
    plan["penalty"] = {"spacing_cv": round(cv0, 4),
                       "isolation": round(iso0, 3),
                       "detour_worst": round(det0, 3),
                       "detour_trigger": RING_DETOUR_TRIGGER,
                       "cv_trigger": RING_CV_PENALTY_TRIGGER,
                       # scope record: the expensive feedback (ranking scan +
                       # delivery-level ladder + layered comparison) is
                       # confined to DECLARED-loop figures -- the ring
                       # family's product surface (burden-shift-style CLDs).
                       # Generic topology-detected rings keep the penalty as
                       # an honest report item only (measured cost: a
                       # non-declared ring+chord fixture paid ~4x layout
                       # wall time for marginal delivered-gate-safe gains).
                       "feedback_scope": ("declared-loop"
                                          if plan0.get("declared_loop")
                                          else "report-only")}
    if (det0 > RING_DETOUR_TRIGGER and _RING_LADDER_CTX.get()
            and plan0.get("declared_loop")):
        # Ranking pass only (cheap trial-Router caliber): the actual
        # adoption happens at DELIVERY level (_layout_pipeline), where the
        # full pipeline (anchor presets / snap / rails / delay marks) is
        # re-run per candidate and the delivered certificate decides --
        # trial-proxy geometry alone can miss delivery-layer artifacts
        # (measured: a trial-clean rotation regressed the delay-mark and
        # line-coincidence gates on the delivered figure).  The scan stays
        # a FLAT 5 deg grid (measured: the clean corridor windows are
        # ~10 deg wide and INVISIBLE on a 15 deg coarse grid -- every
        # coarse neighbor of the best window scores badly -- so
        # coarse-to-fine around the coarse best misses them entirely).
        def _score_rot(rot):
            # the balance combo is a rot invariant (the residual candidate
            # angles rotate with the ring), so the family is enumerated ONCE
            # at rot 0 and the scan re-plays the adopted picks via the forced
            # channel -- a 64-combo recursion per rot would multiply the
            # scan cost ~64x for a metric that cannot change (measured:
            # ranking scan >180s with per-rot balance vs seconds with the
            # forced replay)
            try:
                rpos, ry, rmeta = ringlayout.place_ring(
                    plan0, widths, card_h, cfg, adj, edges, rot_deg=rot,
                    forced_residual_picks=_balance_picks or None)
            except ringlayout.InfeasibleRing:
                return None
            rr, err = _gates_routes(rpos, ry)
            if err is not None:
                return None
            d_r = _ring_detour_worst(rr, edges)
            cv_r, _ = _ring_regularity_penalty(rpos, ry)
            return (round(_ring_detour_excess(rr, edges), 4),
                    round(d_r, 4), round(cv_r, 4), rot)
        ranked = []
        for rot in range(5, 360, 5):
            if _RING_ROT_CTX.get() is not None:
                break            # rot pinned for delivery-level evaluation
            s = _score_rot(rot)
            if s is not None:
                ranked.append(s)
        ranked.sort()
        # marginal-gain gate: a candidate earns a full-pipeline evaluation
        # only when it beats rot-0 by a real margin on BOTH the worst
        # ratio and the total excess (measured: marginal candidates burned
        # four full pipelines on figures that stay near the trigger)
        gate = (_ring_detour_excess(routes, edges) - _RING_FEEDBACK_MIN_GAIN,
                _ring_detour_worst(routes, edges) - _RING_FEEDBACK_MIN_GAIN)
        ranked = [r for r in ranked if (r[0], r[1]) < gate]
        plan["feedback_candidates"] = [r[3] for r in ranked[:_RING_FEEDBACK_TOP_K]]
        if why is not None:
            why["reason"] = ("trial gate passed (detour %.3f > %.1f at rot 0 "
                             "-- %d gate-clean rotations ranked, top %d go to "
                             "delivery-level evaluation)"
                             % (det0, RING_DETOUR_TRIGGER, len(ranked),
                                min(len(ranked), _RING_FEEDBACK_TOP_K)))
    if why is not None:
        why.setdefault("reason", "trial gate passed")
    plan["placed"] = (pos, y, meta)
    return plan


def _radial_trial(plan, nodes, widths, card_h, cfg, edges, why=None,
                  dense_hub=None):
    """Radial (hub-centered spokes) placement + routing trial gate: adopted
    only if the gate passes; otherwise None (fall back to layered,
    byte-for-byte unchanged).

    why: optional dict — receives the trial-gate outcome reason (mode
    decision trace). Contract: every hub spoke must deliver as a straight
    line (the radial reading); the unified hard-gate proxy reviews the
    routed geometry like any other constructed placement.
    dense_hub: dense-mode node id or None — the trial router and gate
    proxy read the dense branches (slot grid + straight-spoke preference
    + the 12 deg hub-end angle floor) and the dense ring knobs, dense
    card form-correctness gate.

    Radius-bump ladder (manual calibration 2026-11-15): the placement
    delivers the minimal box-aware radius; if the routing gate proxy
    still fails (a spoke clearance / anchor-smoothness corner case), the
    radius is retried +2px on the grid up to RADIAL_BUMP_STEPS times
    before the trial concedes.  Deterministic ladder, no RNG.
    """
    from . import radellayout
    adj, _ = radellayout._adjacency(edges)
    last_reason = None
    for bump in range(radellayout.RADIAL_BUMP_STEPS + 1):
        try:
            pos, y, meta = radellayout.place_radial(plan, widths, card_h,
                                                    cfg, adj, edges,
                                                    dense_hub=dense_hub,
                                                    radius_floor=2.0 * bump)
        except radellayout.InfeasibleRadial:
            if why is not None:
                why["reason"] = ("trial: constructed placement infeasible "
                                 "(InfeasibleRadial)")
            return None
        nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
        router = Router(nodes_px, edges, cfg.clearance, cfg.pitch,
                        dense_hub=dense_hub)
        routes = router.route_all()
        hub = plan["hub"]
        straight_ok = True
        for i, (a, b) in enumerate(edges):
            if hub in (a, b) and routes[i].get("kind") != "line":
                straight_ok = False
                last_reason = ("trial gate: hub spoke not a straight line "
                               f"({routes[i].get('kind')}) — radial contract "
                               "broken")
                break
        if straight_ok and _constructed_gates(nodes_px, edges, routes, cfg,
                                              {}, dense_hub=dense_hub,
                                              min_gap_override=(
                                                  radellayout.RADIAL_MIN_PAIR_GAP
                                                  + 2.0)):
            if why is not None:
                why["reason"] = ("trial gate passed"
                                 + (f" (radius bump x{bump})"
                                    if bump else ""))
            plan = dict(plan)
            plan["placed"] = (pos, y, meta)
            return plan
        if straight_ok and last_reason is None:
            last_reason = ("trial gate: hard-gate proxy failed "
                           "(crossings<=2 / press=0 / clearance>=16 / "
                           "smooth anchors / mutual separation / card gap)")
    if why is not None:
        why["reason"] = last_reason or "trial gate failed (radius ladder exhausted)"
    return None


def _constructed_gates(nodes_px, edges, routes, cfg, constructed,
                       dense_hub=None, min_gap_override=None,
                       anchor_band=None):
    """Unified hard-gate proxy over constructed routes (closed arcs / mirror-symmetry arcs) and routed routes (ref-scrubbed).

    Same caliber as _ring_trial: press=0, edge-box clearance>=clearance,
    anchors on box edges with smoothing
    >=ANCHOR_MIN_DEG (dense-mode hub ends: DENSE_ANCHOR_MIN_DEG), card gap >= min_gap-2, mutual-pair separation >=4px,
    crossings <=2.
    min_gap_override: radial form-family caliber (manual-calibrated
    2026-11-15) -- the hand-drawn fan fixtures pack to a 6px rect-gap
    minimum (benchmarks/manual), so the radial trial passes
    RADIAL_MIN_PAIR_GAP + 2 and the card-gap leg reviews that floor
    instead of cfg.min_gap; every other caller keeps cfg.min_gap
    verbatim.
    anchor_band: border-band tolerance for the on-edge leg (px inside the
    box border).  None keeps the historical 0.75 (constructed arcs sit on
    the border line); the lens-chain trial passes 3.75 = the certificate
    anchors_standard band (standard 16-anchor set, inset 3px + 0.75
    tolerance), the same caliber the delivered figure is graded against.
    Returns True = gate passed.
    """
    from .routing import (dist_point_rect, min_pair_dist, sample_polyline,
                          ANCHOR_MIN_DEG, DENSE_ANCHOR_MIN_DEG)
    # card gap (rect_gap caliber, >= min_gap-2; radial form family: the
    # manual pack floor)
    gap_floor = ((min_gap_override if min_gap_override is not None
                  else cfg.min_gap) - 2)
    vs = sorted(nodes_px)
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            a, b = vs[i], vs[j]
            ax, ay, aw, ah = nodes_px[a]
            bx, by, bw, bh = nodes_px[b]
            gap_x = abs(ax - bx) - (aw + bw) / 2
            gap_y = abs(ay - by) - (ah + bh) / 2
            if max(gap_x, gap_y) < gap_floor:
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
            if anchor_band is not None:
                # certificate anchors_standard caliber: the anchor sits in
                # the border band (standard 16-anchor set, inset + tol)
                _ox = abs(abs(a0[0] - cx) - w / 2)
                _oy = abs(abs(a0[1] - cy) - h / 2)
                if min(_ox, _oy) > anchor_band:
                    return False
            elif (abs(abs(a0[0] - cx) - w / 2) > abs(abs(a0[1] - cy) - h / 2) + 1e-9
                    and abs(abs(a0[1] - cy) - h / 2) > 0.75):
                return False
            dx, dy = pts[n_idx][0] - a0[0], pts[n_idx][1] - a0[1]
            n = math.hypot(dx, dy)
            if n < 1e-9:
                return False
            on_x = abs(abs(a0[0] - cx) - w / 2) <= abs(abs(a0[1] - cy) - h / 2)
            tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
            c = abs(dx * tx + dy * ty) / n
            _ang_floor = (DENSE_ANCHOR_MIN_DEG
                          if dense_hub is not None and v == dense_hub
                          else ANCHOR_MIN_DEG)
            if math.degrees(math.acos(max(0.0, min(1.0, c)))) < _ang_floor:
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


# Trial rotation offsets (degrees) for the ring re-fit of the single-node
# zero-crossing reposition post-processing. Fixed ladder, deterministic;
# 0.0 first so an unrotated re-fit is always tried before rotated ones.
REPOSITION_ROT_DEG = (0.0, 8.0, -8.0, 16.0, -16.0, 24.0, -24.0,
                      32.0, -32.0, 40.0, -40.0)


def _delivery_chain_probe(nodes_px, edges, cfg, engine="ring-construct"):
    """The main delivery chain replicated for reposition trial evaluation
    (ring engine: er_presets is always None there, constructed always empty).

    Keep in sync with the routing/repair sequence in layout(): coincide ->
    midband (legacy band) -> fan_spread -> arrival flip -> anchor_snap
    (density-gated revert / deferral) -> lens joint reassign + enhanced
    arrival flip -> mutual lens construct. Inputs are only read; returned
    routes are fresh objects.
    """
    density = len(edges) / max(len(nodes_px), 1)
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    routes = router.coincide_reroute(routes, frozen=set())
    routes = router.midband_reanchor(routes, frozen=set(), enhanced=False)
    routes = router.fan_spread(routes, frozen=set())
    routes = router.mutual_arrival_flip(routes, frozen=set())
    pre_pairs = router.final_crossing_pairs(routes)
    pre_coincide = len(router._route_coincide_pairs(routes))
    pre_routes = {i: _clone_route(routes[i]) for i in routes}
    snap = router.anchor_snap(routes)
    regress = False
    if router.final_crossing_pairs(routes) > pre_pairs:
        regress = True
    if len(router._route_coincide_pairs(routes)) > pre_coincide:
        regress = True
    if (snap is not None and snap.get("failures")
            and density >= ANCHOR_SNAP_DENSE_E_OVER_N):
        regress = True      # dense caliber: unplaceable endpoints defer the snap
    if regress:
        routes = pre_routes
        snap = None         # reverted / deferred: the post-snap flip is skipped
        # same restore path as layout(): the probe's gate evaluation must
        # score the geometry that would actually be rendered
        _resync_vg_points(routes)
    if snap is not None:
        routes = router.lens_joint_reassign(routes,
                                            snap.get("lens_pairs", []))
        routes = router.mutual_arrival_flip(routes, enhanced_gates=True)
    # closed-ring rebuild of mutual pairs (same last repair as layout())
    routes, _mutual_lens_rec = router.mutual_lens_construct(routes, frozen=set())
    # kept for the rail fallback: a pair the construct refused (blocked /
    # claimed) is delivered as plain parallel lines today; table 1.2 upgrades
    # that to a deliberate, accounted rail instead of an unaccounted shape
    router.mutual_lens_report = _mutual_lens_rec
    # delivery-fidelity tail (gate blind-spot card A4 follow-up): the real
    # delivery chain runs four more passes after the lens channel -- the row
    # 3.0 terminal recheck, group consistency, axis straight and the axis
    # rail fallback.  Without them the probe scored geometry the delivery
    # would reshape (measured: a probed-clean residual pick delivered a
    # coincident pair).  Same instruments, same order, frozen sets empty
    # (the probe has no user-authority edges).
    _ap = getattr(router, "arc_pref", None) or {}
    _loop_members = set()
    if _ap:
        _ax = router.axis_column(engine)
        for _i, (_ea, _eb) in enumerate(edges):
            if _i not in _ap:
                continue
            if (_ax is not None and abs(router.N[_ea][0] - _ax) <= 0.5
                    and abs(router.N[_eb][0] - _ax) <= 0.5):
                continue
            _loop_members.add(_i)
    router.straighten_degenerate_arcs(routes, frozen=set(),
                                      loop_members=_loop_members)
    router.apply_group_consistency(routes, frozen=set())
    router.apply_axis_straight(routes, engine=engine, frozen=set())
    _rail_rec = router.apply_axis_rail(routes, lens_pairs=(),
                                       frozen=set(), mode="on_failure")
    router.rail_report = _rail_rec
    # R0 final reseat parity (v4 T3): the probe must score the geometry
    # the delivery would render (the main chain reseats after
    # mutual_form_normalize; probe chain has no lens channel, tail = rail)
    router.reseat_report = router.anchor_alloc_reseat(routes, frozen=set())
    router.joint_report = router.anchor_alloc_joint_recovery(
        routes, frozen=set())
    return router, routes, snap


def _off_standard_anchors(nodes_px, routes, edges):
    """Delivered endpoints NOT on their box's 16 standard anchor set
    (the certificate anchors_standard caliber, evaluated directly on the
    delivered geometry -- independent of whether anchor_snap applied,
    reverted or deferred)."""
    from .anchors import standard_anchors as _std
    bad = 0
    for i, (a, b) in enumerate(edges):
        pts = routes[i]["points"]
        for v, p in ((a, pts[0]), (b, pts[-1])):
            A = nodes_px[v]
            std = [(x, y) for _, x, y in
                   _std(A[0], A[1], A[2] / 2.0, A[3] / 2.0)]
            if not any(abs(p[0] - x) < 0.5 and abs(p[1] - y) < 0.5
                       for x, y in std):
                bad += 1
    return bad


def _reposition_gate_eval(router, routes, nodes_px, edges, cfg):
    """Hard-gate accounting over delivered probe geometry (adoption caliber
    of the reposition post-processing; same source calibers as the trial
    gates and the certificate: dense-sampled press/clearance, anchor angle,
    mutual-pair separation, card gap, both crossing calibers -- crossings
    (graph-theory, shared endpoints exempt) AND visual crossings (all pairs
    including fan pairs) -- line-line coincidence and 16-anchor membership
    via the snap report). Returns a flat dict of counts/values."""
    from .routing import (dist_point_rect, min_pair_dist, sample_polyline,
                          seg_cross, ANCHOR_MIN_DEG, PRESS_MARGIN)
    boxes = {v: (xy[0], xy[1], xy[2] / 2.0, xy[3] / 2.0)
             for v, xy in nodes_px.items()}
    dense = {i: sample_polyline([tuple(p) for p in routes[i]["points"]],
                                step=4.0)
             for i in sorted(routes)}
    dense_bb = {i: (min(p[0] for p in dense[i]), min(p[1] for p in dense[i]),
                    max(p[0] for p in dense[i]), max(p[1] for p in dense[i]))
                for i in sorted(routes)}
    idxs = sorted(routes)
    pairs = router.final_crossing_pairs(routes)
    vis = 0
    for a in range(len(idxs)):
        ia = idxs[a]
        for b in range(a + 1, len(idxs)):
            ib = idxs[b]
            # exact bbox-disjoint reject: strictly disjoint dense-sampled
            # bboxes cannot produce a seg_cross hit (precedent:
            # routing._poly_cross_world)
            abx, aby, abh, abv = dense_bb[ia]
            bbx, bby, bbh, bbv = dense_bb[ib]
            if (abx > bbh or bbx > abh or aby > bbv or bby > abv):
                continue
            hit = False
            pa, pb = dense[ia], dense[ib]
            for s1 in zip(pa[:-1], pa[1:]):
                for s2 in zip(pb[:-1], pb[1:]):
                    if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                        hit = True
                        break
                else:
                    continue
                break
            if hit:
                vis += 1
    coincide = len(router._route_coincide_pairs(routes))
    clr_bad = 0
    own_press = 0
    ang_bad = 0
    corner_hit = 0
    ep_body_bad = 0
    min_clear = None
    for i, (a, b) in enumerate(edges):
        pts = dense[i]
        raw = routes[i]["points"]
        q0, q1 = raw[0], raw[-1]
        il_, ih_ = dense_bb[i][0], dense_bb[i][2]
        jl_, jh_ = dense_bb[i][1], dense_bb[i][3]
        for v, (cx, cy, hw, hh) in boxes.items():
            if v in (a, b):
                continue
            # exact bbox lower bound (WS5 caliber): when the dense-sampled
            # bbox is farther than the gate threshold from the box, no
            # sample can violate the clearance and min_clear cannot be
            # refreshed -- skip without touching either value.
            gx = cx - hw - ih_
            g = il_ - cx - hw
            if g > gx:
                gx = g
            gy = cy - hh - jh_
            g = jl_ - cy - hh
            if g > gy:
                gy = g
            thr = (None if min_clear is None
                   else max(min_clear, cfg.clearance))
            if thr is not None:
                lb2 = 0.0
                if gx > 0.0:
                    lb2 = gx * gx
                if gy > 0.0:
                    lb2 += gy * gy
                # skip only when the box can neither violate the clearance
                # (dd >= clearance) nor refresh min_clear (dd >= max(min_clear,
                # clearance) keeps the gate dict's min_clear output value
                # intact -- it feeds the adoption ranking key)
                if lb2 >= (thr + 1e-6) ** 2:
                    continue
            dd = min(dist_point_rect(px, py, cx, cy, hw, hh)
                     for px, py in pts)
            min_clear = dd if min_clear is None else min(min_clear, dd)
            if dd < cfg.clearance:
                clr_bad += 1
        # own-box body press (attachment zone exempt, check-2 caliber)
        for v in (a, b):
            cx, cy, hw, hh = boxes[v]
            body = False
            for px, py in pts:
                if ((px - q0[0]) ** 2 + (py - q0[1]) ** 2 <= 36.0 or
                        (px - q1[0]) ** 2 + (py - q1[1]) ** 2 <= 36.0):
                    continue
                if dist_point_rect(px, py, cx, cy,
                                   hw + PRESS_MARGIN, hh + PRESS_MARGIN) <= 0:
                    body = True
                    break
            if body:
                own_press += 1
        info = routes[i]
        ang = min(info.get("ang_a", ANCHOR_MIN_DEG),
                  info.get("ang_b", ANCHOR_MIN_DEG))
        if ang < ANCHOR_MIN_DEG - 1e-9:
            ang_bad += 1
        # gate blind spots A1/A2 (owner ruling 2026-12-05): same delivery
        # calibers as the certificate -- corner-hit tips and endpoint-box
        # body clearance (non-final segments; arcs form-exempt)
        _raw = info["points"]
        from .anchors import rounded_tip as _rtip
        _card_r = 14.0
        _pb = boxes[b]
        _tip = _rtip(_raw[-2], _raw[-1], _pb[0], _pb[1], _pb[2], _pb[3],
                     _card_r)
        if (abs(_tip[0] - _pb[0]) > _pb[2] - _card_r
                and abs(_tip[1] - _pb[1]) > _pb[3] - _card_r
                and dist_point_rect(_tip[0], _tip[1], _pb[0], _pb[1],
                                    _pb[2], _pb[3]) <= 0.5):
            _ccx = _pb[0] + (_pb[2] - _card_r) * (1.0 if _tip[0] >= _pb[0] else -1.0)
            _ccy = _pb[1] + (_pb[3] - _card_r) * (1.0 if _tip[1] >= _pb[1] else -1.0)
            if math.hypot(_tip[0] - _ccx, _tip[1] - _ccy) <= _card_r + 0.5:
                corner_hit += 1
        # endpoint-box body clearance -- SAME SOURCE as the certificate
        # caliber (metrics._cert_press_clear_scan): vg (fillet) routes
        # derive their segments from the raw corners, and the exemption
        # is the attachment cone (a sample closer to its own endpoint
        # than to the box face is attachment-inherent), not a flat 6px.
        _vgc = info.get("vg_corners")
        if info.get("ctrl") is None and _vgc:
            _corners = _vgc
            _q0, _q1 = _corners[0], _corners[-1]
            _segs2 = [(_corners[k], _corners[k + 1])
                      for k in range(1, len(_corners) - 2)]
        elif info.get("ctrl") is None and len(_raw) >= 3:
            _q0, _q1 = _raw[0], _raw[-1]
            _segs2 = [(_raw[_k], _raw[_k + 1])
                      for _k in range(1, len(_raw) - 2)]
        else:
            _segs2 = []
        for _sa, _sb in _segs2:
            _n = max(2, int(math.hypot(_sb[0] - _sa[0], _sb[1] - _sa[1]) / 4.0) + 1)
            _sp = [(_sa[0] + (_sb[0] - _sa[0]) * t / _n,
                    _sa[1] + (_sb[1] - _sa[1]) * t / _n)
                   for t in range(_n + 1)]
            _sp = [q for q in _sp
                   if (q[0] - _q0[0]) ** 2 + (q[1] - _q0[1]) ** 2 > 36.0
                   and (q[0] - _q1[0]) ** 2 + (q[1] - _q1[1]) ** 2 > 36.0]
            for v in (a, b):
                _cx, _cy, _hw, _hh = boxes[v]
                _dmin = min((dist_point_rect(q[0], q[1], _cx, _cy, _hw, _hh)
                             for q in _sp), default=1e9)
                if _dmin < cfg.clearance:
                    ep_body_bad += 1
                    break
    mut_bad = 0
    for i, (a, b) in enumerate(edges):
        for j, (c, d) in enumerate(edges):
            if j <= i or (a, b) != (d, c):
                continue
            md = min_pair_dist(dense[i], dense[j])
            if md is None or md < 4.0:
                mut_bad += 1
    vs = sorted(nodes_px)
    gap_bad = 0
    min_gap = None
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            a, b = vs[i], vs[j]
            ax, ay, aw, ah = nodes_px[a]
            bx, by, bw, bh = nodes_px[b]
            g = max(abs(ax - bx) - (aw + bw) / 2,
                    abs(ay - by) - (ah + bh) / 2)
            min_gap = g if min_gap is None else min(min_gap, g)
            if g < cfg.min_gap - 2:
                gap_bad += 1
    snap_fail = _off_standard_anchors(nodes_px, routes, edges)
    # wedge mutual pairs (gate blind spot B/C caliber, owner ruling
    # 2026-12-05): the two delivered chords of a mutual pair must be
    # parallel within 1 deg
    wedge_bad = 0
    for i, (a, b) in enumerate(edges):
        for j, (c, d) in enumerate(edges):
            if j <= i or (a, b) != (d, c):
                continue
            pa, pb = routes[i]["points"][0], routes[i]["points"][-1]
            pc, pd = routes[j]["points"][0], routes[j]["points"][-1]

            def _tilt(u, v):
                return math.degrees(math.atan2(abs(v[1] - u[1]),
                                               abs(v[0] - u[0])))
            if abs(_tilt(pa, pb) - _tilt(pc, pd)) > 1.0 + 1e-9:
                wedge_bad += 1
    return {"pairs": int(pairs), "vis": int(vis), "coincide": int(coincide),
            "clr_bad": clr_bad, "own_press": own_press, "ang_bad": ang_bad,
            "mut_bad": mut_bad, "gap_bad": gap_bad, "snap_fail": snap_fail,
            "corner_hit": int(corner_hit), "ep_body_bad": int(ep_body_bad),
            "wedge_bad": int(wedge_bad),
            "min_clear": (round(min_clear, 3)
                          if min_clear is not None else 0.0),
            "min_gap": (round(min_gap, 3) if min_gap is not None else 0.0)}


def _reposition_clean(g):
    """True when the gate dict shows zero hard-gate breaches (crossing
    calibers are judged separately -- adoption requires 0 on BOTH)."""
    return (g["coincide"] == 0 and g["clr_bad"] == 0 and g["own_press"] == 0
            and g["ang_bad"] == 0 and g["mut_bad"] == 0 and g["gap_bad"] == 0
            and g["snap_fail"] == 0)


def _refine_clean(g):
    """Residual-refine cleanliness: the hard gates above plus the gate
    blind-spot calibers (corner-hit A1 / endpoint-box body clearance A2 /
    wedge mutual pairs B-C) -- a candidate must be clean on all of them."""
    return (_reposition_clean(g) and g.get("corner_hit", 0) == 0
            and g.get("ep_body_bad", 0) == 0 and g.get("wedge_bad", 0) == 0)


RING_GLOBAL_CV_TRIGGER = 0.35   # the retired global gate value: hard breach signal
RESIDUAL_CV_SEEK = 0.15         # manual-baseline caliber (card corpus gate): seek a better pick below it
RESIDUAL_DETOUR_TRIGGER = 1.25
RESIDUAL_REFINE_MAX_COMBOS = 25


def _global_nn_cv(nodes_px):
    """Global nearest-neighbour-centre CV over the delivered slots --
    a thin wrapper over ``metrics.nn_center_cv`` (the certificate
    ``spacing_cv`` single source, ADR-0022): the refine pass must measure
    the same number the certificate reports.

    The regularity caliber the ring equal-spacing CV cannot see (gate
    blind spot A3, owner ruling 2026-12-05): an on-ring residual stranded
    far from every neighbour reads CV 0.0023 on the ring while the global
    figure is 0.382."""
    from . import metrics as _metrics
    return _metrics.nn_center_cv(
        {v: (nodes_px[v][0], nodes_px[v][1]) for v in nodes_px})


def _worst_detour(routes):
    """Worst delivered detour ratio: polyline length over the endpoint
    chord (gate blind spot A4: a detour is a placement failure's
    compensation -- measured after routing, fed back to the placement,
    since the x,y layer cannot predict the anchor choice)."""
    worst = 1.0
    for i in sorted(routes):
        pts = routes[i]["points"]
        length = sum(math.hypot(pts[k + 1][0] - pts[k][0],
                                pts[k + 1][1] - pts[k][1])
                     for k in range(len(pts) - 1))
        chord = math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1])
        if chord > 1e-9:
            worst = max(worst, length / chord)
    return worst


def _residual_refine(nodes, edges, widths, card_h, cfg, adj, ring_plan,
                     pos, y):
    """Delivery-aware residual re-pick post-processing (ring-cycle).

    Gate blind spots A3/A4 (owner ruling 2026-12-05): the placement-layer
    proxy scores (straight-proxy crossings + global-CV isolation +
    corridor occupancy) cannot see the delivered route forms -- an arc
    bulge coincidence, a residual stranded from every neighbour, or a
    wrapped detour appear only after routing. This pass measures the
    routed delivery of the trial-passed placement; when it shows a hard
    breach, a stranded morphology (global NN CV above the 0.35 gate the
    ring equal-spacing CV replaced -- here it acts on the placement, not
    only on the report) or a detour above RESIDUAL_DETOUR_TRIGGER, it
    re-runs place_ring over the deterministic residual candidate
    combinations and adopts the first fully clean candidate that improves
    the (global NN CV, worst detour, clearance) key. An already clean,
    compact, direct delivery is a no-op by construction.

    Returns (pos, y, meta, record) for the adopted candidate, or None.
    Deterministic: fixed candidate order, fixed combination budget.
    """
    from . import ringlayout
    from .ringlayout import InfeasibleRing

    def _probe(posx, yx):
        npx = {v: (posx[v], yx[v], widths[v], card_h) for v in nodes}
        router, routes, _ = _delivery_chain_probe(npx, edges, cfg)
        g = _reposition_gate_eval(router, routes, npx, edges, cfg)
        return g, _global_nn_cv(npx), _worst_detour(routes)

    g0, cv0, det0 = _probe(pos, y)
    clean0 = (g0["pairs"] == 0 and g0["vis"] == 0 and _refine_clean(g0))
    # Default OFF (measured this card): with the pass on, the two
    # burden-shift test files alone ran past 12 minutes (each triggered
    # figure pays the residual re-pick combinatorics -- up to
    # RESIDUAL_REFINE_MAX_COMBOS full-chain probes), which would blow the
    # full-suite and sweep budgets several times over.  The probe DOES
    # replicate the full delivery chain (parity), and the v4-level final
    # nudge + corner-hit repair heal residual probe-invisible artifacts
    # on every delivery regardless.  STDRAW_REFINE=1 enables the pass
    # (diagnosis / acceptance-band work).
    if not os.environ.get("STDRAW_REFINE"):
        return None
    if os.environ.get("STDRAW_REFINE_DEBUG"):
        print(f"[refine] baseline clean={clean0} cv={cv0:.4f} det={det0:.3f} "
              f"gates={ {k: g0[k] for k in ('pairs','vis','coincide','clr_bad','own_press','ang_bad','mut_bad','gap_bad','snap_fail','corner_hit','ep_body_bad','wedge_bad')} }",
              file=sys.stderr)
    if (clean0 and cv0 <= RESIDUAL_CV_SEEK
            and det0 <= RESIDUAL_DETOUR_TRIGGER):
        return None
    trials = {}
    try:
        ringlayout.place_ring(ring_plan, widths, card_h, cfg, adj, edges,
                              residual_candidates_out=trials)
    except InfeasibleRing:
        return None
    if not trials:
        return None
    combos = [[]]
    for v in sorted(trials):
        combos = [c + [k] for c in combos for k in range(len(trials[v]))]
    combos = combos[:RESIDUAL_REFINE_MAX_COMBOS]
    best = None
    for combo in combos:
        if all(k == 0 for k in combo):
            continue        # the delivered default pick, already measured
        try:
            pos2, y2, meta2 = ringlayout.place_ring(
                ring_plan, widths, card_h, cfg, adj, edges,
                forced_residual_picks=combo)
        except InfeasibleRing:
            continue
        g2, cv2, det2 = _probe(pos2, y2)
        if not (g2["pairs"] == 0 and g2["vis"] == 0
                and _refine_clean(g2)):
            continue
        key = (round(cv2, 4), round(det2, 3), -g2["min_clear"], combo)
        if best is None or key < best[0]:
            best = (key, pos2, y2, meta2, combo, g2, cv2, det2)
    if best is None:
        return None
    _, pos2, y2, meta2, combo, g2, cv2, det2 = best
    if clean0 and not (round(cv2, 4) < round(cv0, 4)
                       or round(det2, 3) < round(det0, 3)):
        return None
    rec = {
        "triggered": True,
        "baseline": {"global_nn_cv": round(cv0, 4),
                     "worst_detour": round(det0, 3),
                     "clean": clean0,
                     "breaches": {k: g0[k] for k in
                                  ("pairs", "vis", "coincide", "clr_bad",
                                   "own_press", "ang_bad", "mut_bad",
                                   "gap_bad", "snap_fail") if g0[k]}},
        "picks": combo,
        "global_nn_cv": round(cv2, 4),
        "worst_detour": round(det2, 3),
    }
    return pos2, y2, meta2, rec


def _ring_reposition(nodes, edges, widths, card_h, cfg, adj, ring_plan,
                     pos, y):
    """Single-node zero-crossing neighborhood reposition post-processing
    (ring-cycle placement).

    Triggered only when the selected ring still carries chord crossings
    under the frozen selection key. Neighborhood = demote exactly one ring
    node to an in-ring residual and re-fit the remaining k-1 nodes onto the
    regular (k-1)-gon (radius adapts inside place_ring; slot-angle rotation
    offsets are the second trial dimension). Every candidate is evaluated
    through the full delivery-chain probe and adopted ONLY when both
    crossing calibers reach 0 AND every hard gate still passes; several
    qualifiers are ranked by (edge-box clearance, card gap, candidate order)
    -- strictly zero-crossing-or-nothing, never a partial improvement.

    Returns (pos, y, pos_meta, record) for the adopted candidate, or None
    (original coordinates stand; callers treat that as a byte-for-byte
    no-op). Deterministic: fixed candidate order, fixed rotation ladder,
    no RNG.
    """
    from . import ringlayout
    from .ringlayout import _chord_segments, _crossing_count, InfeasibleRing
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    r0, rt0, _ = _delivery_chain_probe(nodes_px, edges, cfg)
    g0 = _reposition_gate_eval(r0, rt0, nodes_px, edges, cfg)
    if g0["pairs"] == 0 and g0["vis"] == 0 and _reposition_clean(g0):
        return None        # chord proxy over-counted; the delivery is already clean
    ring = list(ring_plan["ring"])
    cands = []
    for i, v in enumerate(ring):
        ring2 = [u for u in ring if u != v]
        if len(ring2) < 3:
            continue
        plan2 = dict(ring_plan)
        plan2["ring"] = ring2
        plan2["k"] = len(ring2)
        plan2["residuals"] = list(ring_plan["residuals"]) + [v]
        plan2["chord_crossings"] = _crossing_count(
            _chord_segments(ring2, edges))
        cands.append((plan2["chord_crossings"], i, v, plan2))
    cands.sort(key=lambda t: (t[0], t[1]))
    best = None
    for chord2, i, v, plan2 in cands:
        for ri, rot in enumerate(REPOSITION_ROT_DEG):
            try:
                pos2, y2, meta2 = ringlayout.place_ring(
                    plan2, widths, card_h, cfg, adj, edges, rot_deg=rot)
            except InfeasibleRing:
                continue   # collision landscape is rotation-dependent
            npx2 = {u: (pos2[u], y2[u], widths[u], card_h) for u in nodes}
            r2, rt2, _ = _delivery_chain_probe(npx2, edges, cfg)
            g2 = _reposition_gate_eval(r2, rt2, npx2, edges, cfg)
            if g2["pairs"] == 0 and g2["vis"] == 0 and _reposition_clean(g2):
                key = (-g2["min_clear"], -g2["min_gap"], i, ri)
                if best is None or key < best[0]:
                    best = (key, pos2, y2, meta2, v, rot, g2)
                break      # first qualifying rotation per demotion candidate
    if best is None:
        print("[stdraw] ring reposition: no fully-qualified zero-crossing "
              "candidate (%d demotion candidates scanned) -- original "
              "placement kept" % len(cands), file=sys.stderr)
        return None
    _, pos2, y2, meta2, v, rot, g2 = best
    moved = [u for u in sorted(nodes)
             if pos2[u] != pos[u] or y2[u] != y[u]]
    rec = {
        "triggered": True,
        "node": v,
        "delta_xy": [int(pos2[v] - pos[v]), int(y2[v] - y[v])],
        "rotation_deg": rot,
        "ring_k_before": len(ring),
        "ring_k_after": len(ring) - 1,
        "crossings_before": g0["pairs"],
        "crossings_after": g2["pairs"],
        "visual_crossings_before": g0["vis"],
        "visual_crossings_after": g2["vis"],
        "moved_nodes": moved,
        "reason": ("one ring node demoted to an in-ring residual; the ring "
                   "re-fits onto the rotated (k-1)-gon; both crossing "
                   "calibers reach 0 and every hard gate still passes"),
    }
    return pos2, y2, meta2, rec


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
    family, benchmarked on hand-drawn samples) -> bowtie-vertex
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
    (the classic-cld-growth-and-burden family, benchmarked on hand-drawn
    samples); spine edges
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
    Geometric ground truth = the hand-pulled HDD supply-chain layout
    (docs/adr/ADR-0004).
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


def _lens_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """Lens-chain placement + routing trial gate (pure 2-cycle figures:
    every loop is a mutual pair, simple graph a forest).

    Adopted only if the lens contract holds -- each mutual pair is a
    constructed Q-arc pair bowing to opposite sides of its chord (one
    closed ring per 2-node loop), every non-lens edge is a constructed
    straight segment between facing standard anchors -- AND the unified
    hard-gate proxy passes AND the certificate-grade regularity proxies
    hold (spacing CV <= 0.35, 24px column snap >= 0.6, uniform row pitch).
    Any failure returns None and the figure falls back to the existing
    layered path, byte-for-byte unchanged (docs/layout-modes.md, section
    lens-chain).  Figures with isolated (parked) nodes are left to the
    layered path: the certificate spacing CV counts parked nodes while
    this gate's regularity proxy excludes them.
    """
    from . import lenslayout
    if plan["deg0"]:
        if why is not None:
            why["reason"] = ("trial: isolated node(s) parked -- "
                             "no lens template (layered path kept)")
        return None
    try:
        pos, y, meta, constructed = lenslayout.place_lens_chain(
            plan, widths, card_h, cfg)
    except lenslayout.InfeasibleLensChain as exc:
        if why is not None:
            why["reason"] = (f"trial: constructed placement infeasible "
                             f"({exc})")
        return None
    deg0 = list(plan["deg0"])
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    # every edge rides the generic constructed-route injection channel
    # (same as comb tier-1 / symmetric arcs): lens pairs as Q-arc pairs,
    # links as single straight segments; the unified hard gates below
    # review the injected geometry like any route
    idx = {e: i for i, e in enumerate(edges)}
    for key, cr in constructed.items():
        i = idx.get(key)
        if i is None:
            continue
        info = {"kind": cr["kind"],
                "points": [list(p) for p in cr["points"]],
                "press": 0, "min_clear": None, "cross": 0,
                "cross_edges": 0, "ang_a": 90.0, "ang_b": 90.0}
        if cr.get("ctrl") is not None:
            info["ctrl"] = list(cr["ctrl"])
        routes[i] = info
    for key, i in idx.items():
        cr = constructed.get(key)
        if cr is None:
            if why is not None:
                why["reason"] = (f"trial gate: lens contract broken — "
                                 f"edge {key[0]}->{key[1]} not constructed")
            return None
    if not _constructed_gates(nodes_px, edges, routes, cfg, constructed,
                              anchor_band=3.75):
        if why is not None:
            why["reason"] = ("trial gate: hard-gate proxy failed "
                             "(crossings<=2 / press=0 / clearance>=16 / "
                             "smooth anchors / mutual separation / card gap)")
        return None
    cv, snap, pitch_ok = lenslayout.regularity(pos, y, nodes, deg0)
    if cv > lenslayout.CV_MAX or snap < lenslayout.SNAP_MIN or not pitch_ok:
        if why is not None:
            why["reason"] = (f"trial gate: regularity proxies failed "
                             f"(spacing CV {cv:.3f} > {lenslayout.CV_MAX} / "
                             f"24px snap {snap:.2f} < {lenslayout.SNAP_MIN} / "
                             f"pitch uniform {pitch_ok})")
        return None
    if why is not None:
        why["reason"] = ("trial gate passed (lens contract held: every "
                         "pair a closed arc ring, links straight)")
    plan = dict(plan)
    plan["placed"] = (pos, y, meta)
    plan["constructed"] = {k: dict(v) for k, v in constructed.items()}
    plan["deg0"] = deg0
    return plan


def _place_sym(st):
    """Place: symmetric (shared-edge bowtie) plan consumption (pure move)."""
    nodes, adj = st.nodes, st.adj
    sym_plan = st.plans['sym']
    spos, sy, smeta, sconstructed = sym_plan["placed"]
    pos, y = spos, sy
    deg0 = list(sym_plan["deg0"])
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    engine = "sym-construct"
    pos_meta = smeta
    constructed = sconstructed
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = engine, pos_meta
    st.constructed = constructed


def _place_bw(st):
    """Place: bowtie-vertex plan consumption (pure move)."""
    nodes, adj = st.nodes, st.adj
    bw_plan = st.plans['bw']
    bpos, by, bmeta, bconstructed = bw_plan["placed"]
    pos, y = bpos, by
    deg0 = list(bw_plan["deg0"])
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    engine = "bowtie-construct"
    pos_meta = bmeta
    constructed = bconstructed
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = engine, pos_meta
    st.constructed = constructed


def _place_sw(st):
    """Place: spine-wing plan consumption (pure move)."""
    nodes, adj = st.nodes, st.adj
    sw_plan = st.plans['sw']
    wpos, wy, wmeta, wconstructed = sw_plan["placed"]
    pos, y = wpos, wy
    deg0 = list(sw_plan["deg0"])
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    engine = "spine-construct"
    pos_meta = wmeta
    constructed = wconstructed
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = engine, pos_meta
    st.constructed = constructed


def _place_comb(st):
    """Place: comb-bilateral plan consumption (pure move)."""
    nodes, adj = st.nodes, st.adj
    comb_plan = st.plans['comb']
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
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = engine, pos_meta
    st.constructed = constructed


def _place_column(st):
    """Place: column-chain plan consumption (pure move)."""
    nodes, adj = st.nodes, st.adj
    column_plan = st.plans['column']
    cpos, cy, cmeta, cconstructed = column_plan["placed"]
    pos, y = cpos, cy
    deg0 = list(column_plan["deg0"])
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    engine = "column-construct"
    pos_meta = cmeta
    constructed = cconstructed
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = engine, pos_meta
    st.constructed = constructed


def _place_ring(st):
    """Place: ring-cycle plan consumption (pure move)."""
    nodes, adj = st.nodes, st.adj
    ring_plan = st.plans['ring']
    rpos, ry, rmeta = ring_plan["placed"]
    pos, y = rpos, ry
    deg0 = list(ring_plan["deg0"])
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    engine = "ring-construct"
    pos_meta = rmeta
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = engine, pos_meta


def _place_radial(st):
    """Place: radial plan consumption (pure move)."""
    nodes, adj = st.nodes, st.adj
    radial_plan = st.plans['radial']
    dpos, dyy, dmeta = radial_plan["placed"]
    pos, y = dpos, dyy
    deg0 = list(radial_plan["deg0"])
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    engine = "radial-construct"
    pos_meta = dmeta
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = engine, pos_meta


def _place_lens(st):
    """Place: lens-chain plan consumption (pure move)."""
    nodes, adj = st.nodes, st.adj
    lens_plan = st.plans['lens']
    lpos, ly, lmeta = lens_plan["placed"]
    pos, y = lpos, ly
    deg0 = list(lens_plan["deg0"])
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    engine = "lens-construct"
    pos_meta = lmeta
    # lens arcs ride the generic constructed-route injection channel
    # (frozen out of coincide/midband/fan_spread; the trial already
    # rechecked the unified hard gates on the injected geometry)
    constructed = lens_plan.get("constructed") or {}
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = engine, pos_meta
    st.constructed = constructed


# splice: flow-grid + axial-web pre-layered constructed modes (trial/place)
# inserted after _place_lens, before _place_layered; registry wiring in
# mode_registry.py.  Anchor: the _place_layered def line (must be unique).

def _constructed_trial(pos, y, nodes, widths, card_h, cfg, edges, why=None,
                       stats=None, constructed=None):
    """Shared trial gate for the pre-layered constructed modes (flow-grid /
    axial-web).  SAME hard-gate caliber as _ring_trial's gate: pairwise card
    gap >= min_gap-2, router-theory crossings <= 2, box press = 0, edge-box
    clearance >= cfg.clearance, anchor smoothing >= ANCHOR_MIN_DEG,
    mutual-pair separation >= 4px, DELIVERED visual crossings == 0 (fan-pair
    caliber, after repair-chain parity).  Returns the repair-parity routes
    on pass, None on fail (with why['reason'] set) -- the fallback stays
    byte-for-byte.  stats (optional dict) records router_crossings /
    visual_crossings for the family adoption bar (v4: R1/R2 质量门 0 交叉)."""
    from .routing import min_pair_dist, sample_polyline, ANCHOR_MIN_DEG
    vs = sorted(nodes)
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            a, b = vs[i], vs[j]
            gap_x = abs(pos[a] - pos[b]) - (widths[a] + widths[b]) / 2
            gap_y = abs(y[a] - y[b]) - card_h
            if max(gap_x, gap_y) < cfg.min_gap - 2:
                if why is not None:
                    why["reason"] = "trial gate: card gap < 16 (rect_gap caliber)"
                return None
    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch)
    routes = router.route_all()
    # chord-lane injection (flow-grid only): the skip-chain chords deliver
    # as constructed lane polylines; the router arcs for these edges are
    # replaced BEFORE the repair chain, and the lanes join the frozen set so
    # the trial measures (and returns) exactly what the delivery will
    # re-inject (stage 2c) and freeze (stage 2d).
    if constructed:
        from .routing import sample_polyline, dist_point_rect
        _eidx = {e: i for i, e in enumerate(edges)}
        for key, cr in constructed.items():
            i = _eidx.get(key)
            if i is None:
                continue        # mirrored direction key absent from the
                                # declared edge list — nothing to replace
            pts = [tuple(p) for p in cr["points"]]
            dense = sample_polyline(pts, step=4.0)
            _press = 0
            _clear = None
            ea, eb = edges[i]
            for v, (cx, cy, w, h) in nodes_px.items():
                if v in (ea, eb):
                    continue
                for px, py in dense:
                    d = dist_point_rect(px, py, cx, cy, w / 2, h / 2)
                    if d < 0:
                        _press = 1
                    if _clear is None or d < _clear:
                        _clear = d
            routes[i] = {"kind": cr["kind"],
                         "points": [list(p) for p in cr["points"]],
                         "press": _press, "min_clear": _clear,
                         "cross": 0, "cross_edges": 0,
                         "ang_a": 90.0, "ang_b": 90.0}
        constructed_keys = tuple(_eidx[key] for key in constructed
                                 if key in _eidx)
    else:
        constructed_keys = ()
    _xc = router.final_crossing_pairs(routes)
    if stats is not None:
        stats["router_crossings"] = _xc
    if _xc > 2:
        if why is not None:
            why["reason"] = "trial gate: router-theory crossings > 2"
        return None
    # delivered hard-gate caliber (round-2): the certificate counts pairwise
    # segment intersections INCLUDING fan pairs -- the trial gate enforces
    # the SAME bar (router-theory crossings cannot see fan Xs on a
    # single-row construction).  v4 fix (T1 root cause): this scan ran DEAD
    # under the ">2 -> return None" branch since round-2 -- measured: a
    # single-row construction routes clean but fans out under repair, and
    # the trial passed while the delivery carried fan Xs.  Un-nested and
    # paired with repair-chain parity: the returned routes ARE the
    # repair-chain output, so the gate measures what gets delivered.
    from .metrics import _cert_visual_crossing_scan as _vcs
    _trial_einfos = [{"a": a, "b": b} for a, b in edges]
    # delivery-parity: the delivery repair chain (coincide / midband /
    # fan_spread, no freeze on these engines) runs AFTER this trial --
    # replicate it here so the gate measures (and returns) what will
    # actually be delivered.  Constructed lane routes join the frozen set
    # exactly as the delivery's stage-2d freeze does.
    routes = router.coincide_reroute(routes, frozen=constructed_keys)
    routes = router.midband_reanchor(routes, frozen=constructed_keys)
    routes = router.fan_spread(routes, frozen=constructed_keys)
    _trial_polys = {i: [tuple(p) for p in info["points"]]
                    for i, info in routes.items()}
    _vis = _vcs(_trial_einfos, _trial_polys)
    if stats is not None:
        stats["visual_crossings"] = len(_vis)
    if len(_vis) > 0:
        if why is not None:
            why["reason"] = ("trial gate: delivered visual "
                             "crossings > 0 (fan-pair caliber)")
        return None
    for i, info in routes.items():
        if info.get("press", 0):
            if why is not None:
                why["reason"] = "trial gate: box press != 0"
            return None
        clr = info.get("min_clear")
        if clr is None or clr < cfg.clearance:
            if why is not None:
                why["reason"] = "trial gate: edge-box clearance < 16px"
            return None
        pts = info["points"]
        p = nodes_px[edges[i][0]]
        a0 = pts[0]
        dx, dy = pts[1][0] - a0[0], pts[1][1] - a0[1]
        n = math.hypot(dx, dy)
        if n < 1e-9:
            if why is not None:
                why["reason"] = "trial gate: degenerate anchor segment"
            return None
        on_x = abs(abs(a0[0] - p[0]) - p[2] / 2) <= abs(abs(a0[1] - p[1]) - p[3] / 2)
        tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
        c = abs(dx * tx + dy * ty) / n
        if math.degrees(math.acos(max(0.0, min(1.0, c)))) < ANCHOR_MIN_DEG:
            if why is not None:
                why["reason"] = "trial gate: anchor smoothing < 20deg"
            return None
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            if edges[i] != (edges[j][1], edges[j][0]):
                continue
            md = min_pair_dist(sample_polyline(routes[i]["points"]),
                               sample_polyline(routes[j]["points"]))
            if md is None or md < 4.0:
                if why is not None:
                    why["reason"] = "trial gate: mutual-pair separation < 4px"
                return None
    return routes


def _flowgrid_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """flow-grid placement + trial: construct, gate, adopt or honestly
    fall back (plan["placed"] = (pos, y, meta) on success, None on fail)."""
    from . import flowgridlayout as _fg
    from . import chordlane as _cl
    try:
        pos, y, meta = _fg.place_flow_grid(plan, nodes, widths, card_h,
                                           cfg, edges)
    except Exception as _exc:                      # construction failure is
        if why is not None:                        # recorded, never silent
            why["reason"] = "trial: construction failed (%s)" % type(_exc).__name__
        return None
    _stats = {}
    # snap BEFORE lane construction: the delivered placement is the 2px-grid
    # snapped one (delivery re-snaps idempotently), so the lane legs must
    # anchor on the snapped geometry to stay delivery-parity exact
    pos, y = _fam_grid_snap(pos, y)
    # chord-lane construction (v4 T1 remainder): route first (the lane band
    # base must clear the router arcs that share its side), then build the
    # lane polylines and hand them to the trial as constructed routes.
    _lanes = None
    _lane_info = None
    try:
        _probe = Router({v: (pos[v], y[v], widths[v], card_h) for v in nodes},
                        edges, cfg.clearance, cfg.pitch)
        _lanes, _lane_info = _cl.place_lanes(plan["chain"], edges,
                                             _probe.route_all(), pos, y,
                                             widths, card_h)
    except Exception:
        _lanes, _lane_info = None, None            # honest fallback: no lanes
    if _lanes:
        for _cr in _lanes.values():
            _cr["points"] = [[int(2 * round(px / 2.0)),
                              int(2 * round(py / 2.0))]
                             for px, py in _cr["points"]]
    if _lane_info is not None:
        meta = dict(meta)
        meta["chord_lane"] = dict(meta.get("chord_lane") or {}, **_lane_info)
    _routes = _constructed_trial(pos, y, nodes, widths, card_h, cfg,
                                 edges, why=why, stats=_stats,
                                 constructed=_lanes)
    if _routes is None:
        return None
    plan["placed"] = (pos, y, meta)
    plan["routes"] = _routes
    plan["constructed"] = _lanes or {}
    plan["trial_stats"] = _stats
    return plan


def _axial_trial(plan, nodes, widths, card_h, cfg, edges, why=None):
    """axial-web placement + trial (same caliber as _flowgrid_trial)."""
    from . import axialweblayout as _aw
    try:
        pos, y, meta = _aw.place_axial_web(plan, nodes, widths, card_h,
                                           cfg, edges)
    except Exception as _exc:
        if why is not None:
            why["reason"] = "trial: construction failed (%s)" % type(_exc).__name__
        return None
    _stats = {}
    _routes = _constructed_trial(pos, y, nodes, widths, card_h, cfg,
                                 edges, why=why, stats=_stats)
    if _routes is None:
        return None
    plan["placed"] = (pos, y, meta)
    plan["routes"] = _routes
    plan["trial_stats"] = _stats
    return plan


def _family_adoption_bar(st, key, rule_label):
    """v4 R1/R2 质量门 adoption bar (v4 plan T5 invariant "0 交叉"): the
    trial already enforces hard gates + delivered visual == 0; adoption
    additionally requires
      (a) 0 router-theory crossings -- a family delivery must never grade
          worse than best on crossings, and
      (b) the 1280x800 render scale of the family canvas >= 0.85 (the
          same caliber as geometry check 8: a family adoption that
          overflows the product canvas would fail the delivery gate;
          measured: epidemic-feedback flow-grid 1536x944 -> s=0.720).
    A refused adoption keeps the figure byte-for-byte on the existing
    chain AND leaves no trace row (the rule row is unchanged, so the
    rule-table state anchoring requires identical bytes; refusals are
    auditable deterministically via tools/rule_table_crosscheck.py)."""
    plan = st.plans[key]
    if plan is None:
        return False
    ts = plan.get("trial_stats") or {}
    if ts.get("router_crossings", 0) != 0:
        st.plans[key] = None
        return False
    pos, y, _meta = plan.get("placed") or (None, None, None)
    if pos is not None:
        from .candidate_pipeline import _bbox as _cp_bbox
        vb = _cp_bbox({v: (pos[v], y[v]) for v in pos}, st.widths,
                      st.card_h, st.cfg.margin)
        s = min(1280.0 / max(vb[2], 1), 680.0 / max(vb[3], 1))
        ts["render_scale"] = round(s, 3)
        if s < 0.85:
            st.plans[key] = None
            return False
    return True


# module flag: the delivery-stage canvas-tier refusal re-runs the pipeline
# with the family slot disabled (see the check after _portfolio_delivery)
_FAMILY_SLOT_DISABLED = False


def _family_rule_slot(st):
    """Family rule table slot (v4 rule table, tier 0): ONE table decides
    the layout family by computable criteria (stdraw.family_rules.match);
    R1 -> axial-web, R2 -> flow-grid, both trial-gated (hard gates +
    delivered visual == 0 + the 0-crossing adoption bar).  R3/R4/R5 keep
    the existing structural chain.  Trace rows land ONLY on adoption: a
    refused candidate keeps every delivered byte (rule row unchanged ->
    rule-table state anchoring requires identical output); adoption is the
    registered intentional change."""
    if _FAMILY_SLOT_DISABLED:
        st.family_rule = None
        return
    from . import family_rules as _fr
    m = _fr.match(st.graph, st.nodes, st.widths, st.card_h, st.cfg)
    st.family_rule = m
    _fwhy = {"reason": m["why"]}
    if m["family"] == "axial-web":
        st.plans["fam_axial"] = _axial_trial(dict(m["plan"]), st.nodes,
                                             st.widths, st.card_h, st.cfg,
                                             st.edges, why={})
        if _family_adoption_bar(st, "fam_axial", "family-rule R1 axial-web"):
            st.rule_hit("family-rule R1 axial-web", 0, True,
                        st.plans["fam_axial"], _fwhy, {})
    elif m["family"] == "flow-grid":
        st.plans["fam_flow"] = _flowgrid_trial(dict(m["plan"]), st.nodes,
                                               st.widths, st.card_h, st.cfg,
                                               st.edges, why={})
        if _family_adoption_bar(st, "fam_flow", "family-rule R2 flow-grid"):
            st.rule_hit("family-rule R2 flow-grid", 0, True,
                        st.plans["fam_flow"], _fwhy, {})


def _fam_grid_snap(pos, y):
    """2px even-grid snap (delivery contract: all coordinates integer, on
    the 2px grid) -- the two constructed modes emit fractional band
    positions (depth interpolation); snapping keeps axis/mirror properties
    (equal coordinates stay equal under symmetric rounding)."""
    pos = {v: int(2 * round(xx / 2.0)) for v, xx in pos.items()}
    y = {v: int(2 * round(vv / 2.0)) for v, vv in y.items()}
    return pos, y


def _place_fam_axial(st):
    """Place: family-rule R1 axial-web plan consumption (mirror of
    _place_lens; family_rule record rides pos_meta -> scene/meta)."""
    plan = st.plans["fam_axial"]
    pos, y, meta = plan["placed"]
    pos, y = _fam_grid_snap(pos, y)
    deg0 = [v for v in st.nodes if not st.adj.get(v)]
    rows = [[v for v in st.nodes if y[v] == yy]
            for yy in sorted({y[v] for v in st.nodes})]
    pos_meta = dict(meta)
    pos_meta["family_rule"] = dict(st.family_rule["criteria"],
                                   rule=st.family_rule["rule"],
                                   family=st.family_rule["family"],
                                   version=st.family_rule["version"],
                                   why=st.family_rule["why"], adopted=True)
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = "axialweb-construct", pos_meta


def _place_fam_flow(st):
    """Place: family-rule R2 flow-grid plan consumption (mirror of
    _place_fam_axial)."""
    plan = st.plans["fam_flow"]
    pos, y, meta = plan["placed"]
    pos, y = _fam_grid_snap(pos, y)
    deg0 = [v for v in st.nodes if not st.adj.get(v)]
    rows = [[v for v in st.nodes if y[v] == yy]
            for yy in sorted({y[v] for v in st.nodes})]
    pos_meta = dict(meta)
    pos_meta["family_rule"] = dict(st.family_rule["criteria"],
                                   rule=st.family_rule["rule"],
                                   family=st.family_rule["family"],
                                   version=st.family_rule["version"],
                                   why=st.family_rule["why"], adopted=True)
    st.pos, st.y, st.deg0, st.rows = pos, y, deg0, rows
    st.engine, st.pos_meta = "flowgrid-construct", pos_meta
    # chord-lane constructed routes ride the generic constructed-route
    # injection channel (stage 2c re-injects the trial-reviewed geometry;
    # stage 2d freezes it out of the repair chain)
    st.constructed = plan.get("constructed") or {}


def _place_layered(st):

    """Place: layered fallback (layering + cp-sat/construct placement
    + polish + gated reorder). Pure move; also routes the gated
    reorder result back via st.routes_final."""
    nodes, adj = st.nodes, st.adj
    core, linestyle = st.core, st.linestyle
    widths, card_h, cfg, edges = st.widths, st.card_h, st.cfg, st.edges
    deg0 = st.deg0
    _routes_final = st.routes_final
    # ② layering (cycle breaking + longest path + empty-layer compression)
    _, dag = _cycle_break(core, edges)
    layer = _layers(core, dag)
    nrow = max(layer.values()) + 1 if core else 1
    rows = [[v for v in core if layer[v] == r] for r in range(nrow)]
    rows = [r for r in rows if r]
    _timing.mark("layering")

    # ③ placement
    pos, engine, pos_meta = _solve_positions(core, rows, widths, cfg, linestyle, edges)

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
    _timing.mark("placement_cp_sat")

    # ③b local polish (small graphs <=10 nodes): hill-climbing horizontal shifts on routing ground-truth total cost, explicitly
    # feeding routing feasibility (press/clearance/crossings) back into the placement layer
    if len(core) <= 10:
        # placement-feedback caliber (T3 rework round 3): the polish
        # routing-cost hill-climb and the gated-reorder trigger /
        # candidate gate tuples measure the LEGACY routing hard
        # gates; the R0 construction filter is suspended here (it
        # poisoned the placement objective: i04 polish walk-away
        # + repack, crossings 2->4 with ZERO override records) and
        # stays enforced at the delivery chain exit (fresh route_all,
        # anchor_snap R0 gates, anchor_alloc_reseat, joint recovery).
        _routing.ROUTING_LEGACY_CALIBER = True
        try:
            # exact-memo cache shared by both polish passes and the
            # gated-block routers (fresh per layout call; with it the
            # delivered bytes are identical, construction-guaranteed)
            _ec = EvalCache()
            pos, _sc, _rt = _polish(core, edges, rows, pos, y,
                                    widths, card_h, cfg, eval_cache=_ec)
            # -- WS3 routing-quality rework (random dense graphs: check1 crossings>2 / check3 clearance<16): when a routing hard gate fails, the
            #    layout bottleneck is not the router (the graph is planar but the placement pushes topological interleaving pairs to 3+, and greedy
            #    routing can only dodge some of them) but the "row assignment + in-row order". Trigger a deterministic (row, order) reorder -> 24px
            #    repack -> hard-gate polish, and pick the better of it and the original placement under the same evaluation caliber (never worse
            #    than the baseline). Gated trigger: layouts whose hard gates already pass (the entire classic domain, existing passing cases) get
            #    zero perturbation, output byte-for-byte unchanged.
            _r0 = Router({v: (pos[v], y[v], widths[v], card_h) for v in nodes},
                         edges, cfg.clearance, cfg.pitch, eval_cache=_ec)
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
                             edges, cfg.clearance, cfg.pitch, quality=True,
                             eval_cache=_ec)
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
                                            hard_gates=True, eval_cache=_ec)
                # ref-scrubbed: isolated nodes are not in rows (delivered on the top parking strip); the gated reorder reorders only core -
                # parking-strip coordinates are carried back as-is, so the Router's all-node keys stay complete (legacy gap: on graphs
                # with isolated nodes the gated path raised KeyError on first trigger)
                for _v in deg0:
                    _pos2.setdefault(_v, pos[_v])
                _r2 = Router({v: (_pos2[v], _y2[v], widths[v], card_h)
                              for v in nodes}, edges, cfg.clearance, cfg.pitch,
                             quality=True, eval_cache=_ec)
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
                    _routes_final = _best[4]      # placement unchanged but the routes were swapped for better ones
                elif _best[0] < _gate0:
                    pos, y, rows = _best[1], _best[2], _best[3]
                    _routes_final = _best[4]
        finally:
            _routing.ROUTING_LEGACY_CALIBER = False

    _timing.mark("polish_gated_reorder")
    st.pos, st.y, st.rows = pos, y, rows
    st.engine, st.pos_meta = engine, pos_meta
    st.routes_final = _routes_final


def _layout_candidates(graph, cfg, edges, linestyle, manual):
    """layout() stage 1 -- candidate generation: card metrics, dense verdict,
    mode priority chain + trial gates, placement (manual / constructed /
    layered), ring reposition.

    Pure code motion out of layout() (byte-equivalent refactor): every
    statement below is the original body verbatim.  The planarized-L1 early
    exit returns (payload, None) so layout() can return it directly.

    Returns (l1_payload, cand): cand carries the shared state consumed by
    the routing optimization loop and the delivery assembly."""
    # planarization degrade ladder (docs/planarization-degrade-contract.md,
    # @ 4e0cdec): L0 = planar core -> untouched path below (zero drift by
    # construction); L1 = witness-marked planarized drawing (returned
    # directly); L2 = generic path + honest planarization_deferred record
    # attached to meta.  Manual (--from-layout) coordinates are never
    # planarized (user intent wins).
    _pl_defer = None
    if manual is None:
        from .planarized_layout import planarized_entry
        _pl_mode, _pl_payload = planarized_entry(graph, cfg, linestyle)
        if _pl_mode == "L1":
            # @anchors accounting: the planarized L1 drawing is built by the
            # planarization ladder, not by the routing stage -- it never looks
            # at the designations, so say exactly that instead of leaving the
            # caller to infer it from a missing field (anchor-free graphs are
            # untouched: no records, no meta key)
            _pl_recs = _anchor_designations.records_not_consumed(
                graph, edges, "planarized-l1",
                "the planarized L1 delivery (witness-marked crossing layout) "
                "is built by the planarization ladder and does not consume "
                "anchor designations")
            if _pl_recs:
                _pl_payload.setdefault("meta", {})[
                    "anchor_designations"] = _pl_recs
            # @bow requests: same honesty caliber -- the planarized L1
            # delivery never consumes them (manual layouts are never
            # planarized, so every request here comes from the DSL)
            _bow_recs = [{"edge": f"{_e.a}->{_e.b}",
                          "requested": float(_e.bow), "source": "dsl",
                          "status": "fallback",
                          "reason": "planarized-l1: the planarized L1 "
                                    "delivery (witness-marked crossing "
                                    "layout) is built by the planarization "
                                    "ladder and does not consume bow "
                                    "requests"}
                         for _e in graph.edges
                         if getattr(_e, "bow", None) is not None]
            if _bow_recs:
                _pl_payload.setdefault("meta", {})["bow_requests"] = _bow_recs
            _timing.mark("planarized_l1")
            _timing.finish()
            return _pl_payload, None
        if _pl_mode == "L2":
            _pl_defer = _pl_payload
            print(f"[stdraw] planarization L2: "
                  f"{'; '.join(_pl_defer['deferred']['reason'])} -- generic "
                  "auto-v2 path kept (honest downgrade)", file=sys.stderr)
    nodes = graph.node_ids()
    adj = graph.adj_undirected()
    core = [v for v in nodes if adj[v]]
    deg0 = [v for v in nodes if not adj[v]]

    # ① box-boundary ground truth (layout side): real font metrics + conservative padding
    widths, heights = {}, {}
    for v in nodes:
        nd = graph.id2node()[v]
        w, h = textmetrics.card_size(nd.label, nd.value, cfg.fs_title, cfg.fs_value,
                                     min_w=cfg.card_min_w,
                                     value_pad=cfg.value_pad_extra)
        widths[v], heights[v] = w, h
    widths = textmetrics.uniform_card_widths(widths)
    card_h = max(heights.values()) if heights else cfg.card_h
    _timing.mark("card_metrics")

    # dense-mode determination (dense card, Q1): pure topology, evaluated
    # BEFORE any placement — dense := the graph's max node degree >=
    # routing.DENSE_MIN_DEG.  The A-tier corpus family tops out at
    # max_deg = 8, so every corpus graph is a constructive non-hit (zero
    # drift by construction).  Manual layouts keep user intent over
    # endpoints: dense branches stay inert there (same precedent as the
    # planarization entry).
    _dense_hub = None
    _dense_deg_max = 0
    if manual is None and nodes:
        from .routing import DENSE_MIN_DEG as _DENSE_MIN_DEG
        _dense_deg_max = max(len(adj[v]) for v in nodes)
        if _dense_deg_max >= _DENSE_MIN_DEG:
            # the dense hub = the max-degree node; ties fall back to the
            # canonical id order (same convention as the radial detector)
            _dense_hub = sorted(nodes, key=lambda v: (-len(adj[v]), v))[0]
            print(f"[stdraw] dense mode: max_deg={_dense_deg_max} >= "
                  f"{_DENSE_MIN_DEG}, hub={_dense_hub} — slot grid + "
                  "controlled sharing armed (dense-only branch)",
                  file=sys.stderr)

    # ②③ placement: --from-layout manual coordinates, or automatic layering + placement
    _routes_final = None
    _ring_fb_rots = []   # delivery-level rot candidates (auto path only)
    _reposition_rec = None
    _residual_refine_rec = None
    constructed = {}
    from_meta = None
    # ref-scrubbed mode decision trace: every rule evaluation in the deterministic
    # priority chain is recorded (rule, tier, triggered, reason, trial gate) so
    # the certificate can show WHY a placement mode was picked (review report
    # item 5: reduce the trigger-template black-box feel). Recording only — the
    # decision logic below is untouched, so non-hit paths stay byte-identical.
    _mode_rules = []
    # reverse-form gate record (scope: _FORM_FALLBACK_MODES; see the mode
    # chain below) --
    # initialized here so the manual path (which skips the whole mode
    # chain) still reaches the meta assembly safely
    _form_fallbacks = []
    if manual is not None:
        pos, y, rows, from_meta = _manual_positions(nodes, widths, manual)
        deg0 = []
        engine, pos_meta = "manual", {}
        _timing.mark("manual_positions")
    else:
        # ②'' layout aesthetics v2 (ref-scrubbed, owner direction for the whole graph;
        # docs/adr/ADR-0002): mode priority =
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
                # reverse-form gate: the form was detected, attempted, and
                # abandoned -> the layered fallback must carry a cost
                # (certificate degrade; see the form_fallback meta block).
                # Widened 2026-11-16 to spine-wing/ring-cycle on manual
                # ground truth (benchmarks/manual): the affected graphs
                # measure grade=uncertified already, so the widening flips
                # bytes (form_fallback meta + the topology_form_fallback
                # gate row), not grades; the artifact regeneration face is
                # registered and concentrated at the version closure.
                if name in _FORM_FALLBACK_MODES:
                    _form_fallbacks.append({"mode": name,
                                            "reason": ((trial_why or {}).get("reason")
                                                       or "trial gate failed")})
            elif plan is not None:
                entry["trial_gate"] = "pass"
            else:
                entry["trial_gate"] = None
            _mode_rules.append(entry)
            return plan

        # -- mode priority chain: registry-driven (T17 refactor, pure move)
        # The historical inline if/elif steps now live as data in
        # stdraw/mode_registry.py -- MODE_CHAIN order = the old evaluation
        # order, trace entries appended in the same sequence (trace bytes
        # unchanged).  Each mode carries detect / place references; the
        # gate side is stdraw/cert_gates.MODE_GATE_SETS (same vocabulary).
        # Extension points reserved (design-only, card T17): layout-family
        # output on detect, routing-feedback hook before place, multi-slot
        # anchor vocabulary (n/s/e/w x 1..k, src/dst split).
        from .mode_registry import ChainState
        _chain_cap = len(nodes) <= 12
        _st = ChainState(graph=graph, nodes=nodes, adj=adj,
                          widths=widths, card_h=card_h, cfg=cfg, edges=edges,
                          cap=_chain_cap, dense_hub=_dense_hub,
                          linestyle=linestyle,
                          core=[v for v in nodes if adj[v]],
                          deg0=deg0,
                          mode_rules=_mode_rules,
                          form_fallbacks=_form_fallbacks,
                          rule_hit=_rule_hit)
        from .mode_registry import run_mode_chain, apply_place_chain
        run_mode_chain(_st)

        # -- placement consumption: registry-driven (T17, order unchanged;
        # layered = the fallback place)
        _timing.mark("mode_detection_trials")
        _st.constructed = {}
        apply_place_chain(_st)

        sym_plan = _st.plans["sym"]
        bw_plan = _st.plans["bw"]
        sw_plan = _st.plans["sw"]
        comb_plan = _st.plans["comb"]
        column_plan = _st.plans["column"]
        ring_plan = _st.plans["ring"]
        radial_plan = _st.plans["radial"]
        lens_plan = _st.plans["lens"]
        pos, y, rows = _st.pos, _st.y, _st.rows
        deg0 = _st.deg0
        engine = _st.engine
        pos_meta = _st.pos_meta
        constructed = _st.constructed
        _routes_final = _st.routes_final

        # ---- ring-family placement-layer penalty comparison (fix 3):
        # the on-ring gates cannot see a globally irregular ring delivery
        # (the repro figure passed with on-ring CV 0.0023 while its global
        # NN CV read 0.382 and one ring vertex sat 291px from its nearest
        # neighbor).  When the ring plan STILL carries a severe penalty
        # after the trial's detour-feedback ladder, the layered candidate
        # is constructed and BOTH are scored with the same calibers
        # (hard-gate proxy fails, worst routed detour, global CV); the
        # penalty decides, and the decision trace records the numbers.
        if engine == "ring-construct" and ring_plan is not None:
            _pen = ring_plan.get("penalty") or {}
            if (_pen.get("feedback_scope") == "declared-loop"
                    and (_pen.get("spacing_cv", 0.0) > RING_CV_PENALTY_TRIGGER
                         or _pen.get("detour_worst", 0.0) > RING_DETOUR_TRIGGER)):
                _ring_cand = (pos, y, rows, engine, pos_meta, deg0,
                              _routes_final, constructed)
                _place_layered(_st)
                _lay_cand = (_st.pos, _st.y, _st.rows, _st.engine,
                             _st.pos_meta, _st.deg0, _st.routes_final,
                             _st.constructed)
                _rs = _placement_penalty_score(pos, y, nodes, widths,
                                               card_h, cfg, edges)
                _ls = _placement_penalty_score(_lay_cand[0], _lay_cand[1],
                                               nodes, widths, card_h,
                                               cfg, edges)
                # @main hint is an explicit author instruction (T14): a
                # hint-forced ring keeps its placement unless it carries
                # hard-gate proxy FAILS -- a detour/cv loss alone must not
                # flip the author's engine choice (placement-balance caliber:
                # the balance buys CV and may cost detour on hint-forced
                # figures; the layered fallback must not win on that alone)
                _hint_forced = bool(ring_plan.get("hint_main"))
                if _ls < _rs and not (_hint_forced and _rs[0] == 0):
                    pos, y, rows, engine, pos_meta, deg0 = _lay_cand[:6]
                    _routes_final, constructed = _lay_cand[6], _lay_cand[7]
                    _st.pos, _st.y, _st.rows = pos, y, rows
                    _st.engine, _st.pos_meta = engine, pos_meta
                    _st.deg0 = deg0
                    _st.routes_final, _st.constructed = _routes_final, constructed
                    _mode_rules.append({
                        "tier": 4, "rule": "ring-cycle", "triggered": True,
                        "reason": ("detected + trial passed, but DEMOTED by "
                                   "the placement-layer penalty comparison: "
                                   "ring (fails %d, detour %.3f, cv %.3f) "
                                   "loses to layered (fails %d, detour "
                                   "%.3f, cv %.3f)"
                                   % (_rs + _ls)),
                        "trial_gate": "pass"})
                else:
                    # restore the ring candidate onto the chain state (the
                    # layered probe overwrote it; the ring placement stays
                    # the delivery input)
                    (_st.pos, _st.y, _st.rows, _st.engine, _st.pos_meta,
                     _st.deg0, _st.routes_final, _st.constructed) = _ring_cand
                    _mode_rules.append({
                        "tier": 4, "rule": "ring-cycle", "triggered": True,
                        "reason": ("kept after the placement-layer penalty "
                                   "comparison: ring (fails %d, detour %.3f, "
                                   "cv %.3f) not worse than layered (fails "
                                   "%d, detour %.3f, cv %.3f)" % (_rs + _ls)),
                        "trial_gate": "pass"})
                _ring_fb_rots = list(ring_plan.get("feedback_candidates") or [])

    # ref-scrubbed improvement ticket: single-node zero-crossing
        # neighborhood reposition post-processing (ring-cycle placement).
        # Free trigger (combinatorial): the selected ring still carries chord
        # crossings under the frozen selection key (the D3 selection key is
        # NOT touched here). The acceptance-side hard gate demands
        # visual_crossings == 0 while the generation side stops at <= 2, so
        # a 1-crossing ring delivery reads "acceptable" here and
        # "uncertified" on the certificate. The neighborhood = demote exactly
        # one ring node to an in-ring residual and re-fit the remaining
        # k-1 nodes onto the regular (k-1)-gon. Adoption is strictly gated
        # (both crossing calibers 0 + every hard gate pass); anything else
        # returns None and the coordinates above stand byte-for-byte, so
        # every already-passing figure is a no-op by construction.
        if (engine == "ring-construct" and ring_plan is not None
                and ring_plan.get("chord_crossings", 0) > 0
                and len(ring_plan["ring"]) >= 4):
            _rep = _ring_reposition(nodes, edges, widths, card_h, cfg, adj,
                                    ring_plan, pos, y)
            if _rep is not None:
                pos, y = _rep[0], _rep[1]
                pos_meta = _rep[2]
                _reposition_rec = _rep[3]
                rows = [[v for v in nodes if y[v] == yy]
                        for yy in sorted({y[v] for v in nodes})]
                _timing.mark("ring_reposition")
        # gate blind spots A3/A4 (owner ruling 2026-12-05): delivery-aware
        # residual re-pick -- global NN CV / detour act on the placement
        # after routing, not only on the report. Free trigger: an already
        # clean, compact, direct delivery is a no-op by construction.
        if (engine == "ring-construct" and ring_plan is not None
                and ring_plan.get("residuals")):
            _rr = _residual_refine(nodes, edges, widths, card_h, cfg, adj,
                                   ring_plan, pos, y)
            if _rr is not None:
                pos, y = _rr[0], _rr[1]
                pos_meta = _rr[2]
                _residual_refine_rec = _rr[3]
                rows = [[v for v in nodes if y[v] == yy]
                        for yy in sorted({y[v] for v in nodes})]
                _timing.mark("residual_refine")
    return None, {
        "nodes": nodes, "deg0": deg0, "widths": widths, "card_h": card_h,
        "_pl_defer": _pl_defer, "_dense_hub": _dense_hub,
        "_dense_deg_max": _dense_deg_max, "_routes_final": _routes_final,
        "_reposition_rec": _reposition_rec, "_residual_refine_rec": _residual_refine_rec,
        "constructed": constructed,
        "from_meta": from_meta, "engine": engine, "pos_meta": pos_meta,
        "pos": pos, "y": y, "rows": rows,
        "_mode_rules": _mode_rules, "_form_fallbacks": _form_fallbacks,
        "_ring_feedback_rots": _ring_fb_rots,
    }


def _layout_optimize_routes(cfg, graph, manual, edges, cand):
    """layout() stage 2 -- routing optimization loop: anchor presets
    (edgerules) + final routing + the deterministic repair chain
    (coincide / midband / fan / mutual / arrival-flip / anchor-snap).

    Pure code motion out of layout() (byte-equivalent refactor): every
    Every stage helper body is the original body verbatim;
    the stages run in the original order."""
    nodes = cand["nodes"]
    # DSL-designated anchors (@anchors): the same user-authority/gate-fallback
    # accounting as --from-layout (breaching designations fall back to the
    # engine's own delivery)
    _has_dsl_anchors = any(getattr(_e, "anchors", None) for _e in graph.edges)
    _has_dsl_bow = any(getattr(_e, "bow", None) is not None for _e in graph.edges)
    pos = cand["pos"]
    y = cand["y"]
    widths = cand["widths"]
    card_h = cand["card_h"]
    engine = cand["engine"]
    constructed = cand["constructed"]
    _dense_hub = cand["_dense_hub"]
    _routes_final = cand["_routes_final"]
    from_meta = cand["from_meta"]

    nodes_px = {v: (pos[v], y[v], widths[v], card_h) for v in nodes}
    er_kinds, er_presets, er_report = _route_stage_presets(
        cfg, graph, manual, edges, nodes_px, engine, _dense_hub)
    router, routes, er_presets, er_report, _manual_base = \
        _route_stage_primary(
            cfg, graph, edges, nodes_px, manual, er_kinds, er_presets,
            er_report, _dense_hub, constructed, _routes_final,
            _has_dsl_anchors, _has_dsl_bow)
    routes, manual_wps, manual_styles, manual_anchors, _dsl_recs, bow_recs = \
        _route_stage_manual(
            cfg, graph, manual, edges, nodes_px, routes, constructed,
            from_meta, _manual_base)
    cand["bow_recs"] = bow_recs
    routes, _frozen = _route_stage_repair(
        engine, edges, routes, router, constructed, er_presets,
        manual_wps, manual_styles, manual_anchors)
    # registry-24 (constructed-route freeze): on the comb engine the
    # tier-1 fan edges are delivered with the constructed geometry the
    # trial gate rechecked -- the snap must not re-seat their endpoints.
    # flowgrid-construct: same caliber for the chord-lane polylines (their
    # endpoints ARE standard anchors by construction).
    _snap_skip = (_frozen if engine in ("comb-construct", "flowgrid-construct")
                  else ())
    routes, _snap_report, _snap_deferred, _snap_reverted = \
        _route_stage_anchor_snap(router, routes, engine, er_presets,
                                 edges, nodes, skip_edges=_snap_skip)
    routes, router_pairs = _route_stage_lens_post(
        router, routes, engine, er_presets, _snap_report, _snap_deferred,
        _snap_reverted, _frozen)
    # last routing word: a requested arc (template / B rule) compressed
    # below the readable-arc
    # floor (routing.DEGENERATE_ARC_SAG) is delivered as the straight chord
    # between its endpoints -- the owner's line-type ladder (docs/
    # edge-placement-rules-v1.md section 21.4 row 3.0: loop members deliver
    # a straight chord; an arc is only a hard-gate fallback).  Runs after every
    # endpoint-moving repair so the sag measured here is the delivered one;
    # anchors are untouched, only the line shape changes.  Manual layouts
    # keep user authority over styles (not applied there).
    if manual is None:
        # user-authority edges keep their delivered shape: waypoint exports,
        # forced styles and user-designated anchors are never re-styled here
        # (constructed mode-template arcs ARE in scope -- a symmetric /
        # column template arc that the geometry ladder flattened is the same
        # unreadable wobble as a router arc)
        _user_frozen = set()
        for _i, (_ea, _eb) in enumerate(edges):
            if (manual_wps.get((_ea, _eb)) or manual_styles.get((_ea, _eb))
                    or manual_anchors.get((_ea, _eb))):
                _user_frozen.add(_i)
        _loop_members = set()
        _ap = getattr(router, "arc_pref", None) or {}
        if _ap:
            # row 3.0 terminal recheck scope (owner ruling 2026-11-30,
            # rules-v1 sections 21.4 / 21.8; registry #18.5): declared-loop
            # adjacent members only -- not mutual pairs (arc_pref already
            # excludes them; the lens contract is untouched), not axis edges
            # (row 1.3 / apply_axis_straight own those).  Constructed
            # mode-template arcs ARE in scope, exactly as in this pass's
            # degenerate branch: a symmetric template arc whose terminal
            # chord is gate-clean has no reader-visible reason to stay an
            # arc (measured: workbuddy fixes-that-fail fix->relief /
            # fix->consequence, registry #18.4 F2).  Same instruments, no
            # second geometry: the pass reuses the straighten branch-1 gate
            # check on the FINAL routes.
            _ax = router.axis_column(engine)
            for _i, (ea, eb) in enumerate(edges):
                if _i not in _ap:
                    continue
                if (_ax is not None and abs(router.N[ea][0] - _ax) <= 0.5
                        and abs(router.N[eb][0] - _ax) <= 0.5):
                    continue
                _loop_members.add(_i)
        _straight_rec = router.straighten_degenerate_arcs(routes,
                                                          frozen=_user_frozen,
                                                          loop_members=_loop_members)
        _timing.mark("repair:straighten_degenerate_arcs")
        if (_straight_rec["straightened"] or _straight_rec["raised"]
                or _straight_rec["blocked"]):
            print("[stdraw] degenerate arcs: straightened %d (%s); raised %d (%s)"
                  % (len(_straight_rec["straightened"]),
                     ", ".join("%s sag=%.2f" % (q["edge"], q["sag"])
                               for q in _straight_rec["straightened"]),
                     len(_straight_rec["raised"]),
                     ", ".join("%s sag %.2f->%.2f" % (q["edge"], q["from_sag"],
                                                      q["to_sag"])
                               for q in _straight_rec["raised"])),
                  file=sys.stderr)
        if _straight_rec["straightened"] or _straight_rec["raised"]:
            router_pairs = router.final_crossing_pairs(routes)
        # table I2: edges that leave the same box by the same face and span a
        # similar distance must share one line type.  Runs after the arc pass
        # so it sees the delivered shapes and the real gate verdicts.
        _group_rec = router.apply_group_consistency(routes, frozen=_user_frozen)
        _timing.mark("repair:group_consistency")
        if _group_rec["unified"] or _group_rec["yielded"]:
            print("[stdraw] group consistency: unified %d group(s) (%s); yielded %d (%s)"
                  % (len(_group_rec["unified"]),
                     ", ".join("%s/%s:%d" % (g["box"], g["face"], len(g["edges"]))
                               for g in _group_rec["unified"]),
                     len(_group_rec["yielded"]),
                     ", ".join("%s/%s blocked=%s" % (g["box"], g["face"],
                                                     ",".join(g["blocked"]))
                               for g in _group_rec["yielded"])),
                  file=sys.stderr)
            if _group_rec["unified"]:
                router_pairs = router.final_crossing_pairs(routes)
        router.group_report = _group_rec
        # table 1.2: a mutual pair that sits on the figure's axis is a rail
        # (two parallel lines), never a lens -- a lens would bend the spine.
        # table 1.3: an edge on the axis is a straight line; the axis is the
        # figure's skeleton and bending it breaks the mirror.  Runs before the
        # rail so a mutual pair on the axis is decided once (rail), and a
        # single axis edge is decided once (straight).
        _axis_rec = router.apply_axis_straight(routes, engine=engine,
                                               frozen=_user_frozen)
        _timing.mark("repair:axis_straight")
        if _axis_rec["straightened"] or _axis_rec["yielded"]:
            print("[stdraw] axis straight (x=%.1f): %d straightened (%s); "
                  "%d yielded (%s)"
                  % (_axis_rec["axis_x"], len(_axis_rec["straightened"]),
                     ", ".join(_axis_rec["straightened"]),
                     len(_axis_rec["yielded"]), ", ".join(_axis_rec["yielded"])),
                  file=sys.stderr)
            router_pairs = router.final_crossing_pairs(routes)
        router.axis_report = _axis_rec
        # table 1.2 + owner ruling 2026-11-29: the rail is the fallback shape,
        # never a style choice -- there is no switch (§1.2 axis pairs keep
        # their own +-sep/2 form; §1.1 off-axis pairs the lens construct
        # refused, or that sit below the readable-arc floor, degrade to the
        # rail; H1/H2/H10' outrank the ring in every case).
        _lens_meta = (getattr(graph, "meta", None) or {}).get("lens") or {}
        _rail_rec = router.apply_axis_rail(
            routes, lens_pairs=_lens_meta.get("pairs") or (),
            frozen=_user_frozen,
            mode="on_failure")
        _timing.mark("repair:axis_rail")
        if _rail_rec["railed"] or _rail_rec["yielded"]:
            print("[stdraw] axis rail: %d pair(s) (%s); yielded %d (%s)"
                  % (len(_rail_rec["railed"]), ", ".join(_rail_rec["railed"]),
                     len(_rail_rec["yielded"]), ", ".join(_rail_rec["yielded"])),
                  file=sys.stderr)
        router.rail_report = _rail_rec
        # terminal mutual-pair delivery-form caliber (owner ruling
        # 2026-12-07): no sub-readable nominal arc ships -- every mutual
        # pair leaves with a straight-rail / lens-double-arc / forced-arc
        # form and a measured reason in the lens report (meta.mutual_lens).
        _form_rec = (router.mutual_form_normalize(routes, frozen=_user_frozen)
                     if engine != "lens-construct" else {"pairs": []})
        _timing.mark("repair:mutual_form_normalize")
        if _form_rec.get("pairs"):
            print("[stdraw] mutual forms: %s"
                  % "; ".join("%s<->%s=%s" % (r["pair"][0], r["pair"][1],
                                              r.get("delivered_form"))
                              for r in _form_rec["pairs"]),
                  file=sys.stderr)
        # R0 anchor-allocation final reseat (v4 plan T3): violation-
        # triggered last-stage enforcement; a compliant delivery is
        # untouched (byte identical).
        _reseat = router.anchor_alloc_reseat(routes, frozen=_user_frozen)
        router.reseat_report = _reseat
        _timing.mark("repair:anchor_alloc_reseat")
        # R0 ruling 2026-12-17 (3): whole-side joint rearrangement --
        # quality recovery for construction-filtered edges (violation-
        # triggered; a clean delivery is untouched, byte identical)
        _joint = router.anchor_alloc_joint_recovery(routes,
                                                    frozen=_user_frozen)
        router.joint_report = _joint
        _timing.mark("repair:anchor_alloc_joint_recovery")
        # vg geometry identity guard (rework round 3): a repair pass
        # that updates a vg route's points without its corners/fillets
        # breaks the path_d/verify identity (measured i11 20.4px) --
        # re-plan inconsistent vg routes from their border-exact
        # endpoints under the whole-edge gate
        router.repair_vg_consistency(routes, frozen=_user_frozen)
        if _joint["recovered"] or _joint["moved"] or _joint["failures"]:
            print("[stdraw] anchor alloc joint: %d edge(s) recovered, "
                  "%d neighbour move(s)%s"
                  % (len(_joint["recovered"]), _joint["moved"],
                     ("; %d refused" % len(_joint["failures"]))
                     if _joint["failures"] else ""), file=sys.stderr)
        if _reseat["reseated"] or _reseat["failures"]:
            print("[stdraw] anchor alloc reseat: %d endpoint(s) reseated%s"
                  % (_reseat["reseated"],
                     ("; %d gate-refused" % len(_reseat["failures"]))
                     if _reseat["failures"] else ""), file=sys.stderr)
    return (routes, router, router_pairs, er_report, _snap_deferred,
            _dsl_recs)


def _route_stage_presets(cfg, graph, manual, edges, nodes_px, engine,
                         _dense_hub):
    """Stage 2a -- edgerules anchor presets (auto + layered engines only).

    Returns `(er_kinds, er_presets, er_report)`; all three stay None on
    the manual path and on the constructed-placement engines.
    """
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
        er_presets, er_report = _er.assign(nodes_px, edges, er_kinds,
                                           dense_hub=_dense_hub,
                                           loop_arcs=getattr(graph, "loops", None))
        # spec §4: hard gates rank above the rules — presets whose fixed
        # chord would make a hard gate unachievable (tangential exit /
        # un-detourable press) fall back to the legacy candidate pool with
        # an honest violation record.
        _er_drop = _er.validate_presets(nodes_px, edges, er_presets,
                                        cfg.clearance, dense_hub=_dense_hub)
        if _er_drop:
            for _i in sorted(_er_drop):
                er_report["violations"].append(
                    {"edge": "%s->%s" % (edges[_i][0], edges[_i][1]), "rule": 0,
                     "detail": "hard-gate precedence: preset dropped, legacy pool used"})
                er_presets.pop(_i, None)
    return er_kinds, er_presets, er_report


def _route_stage_primary(cfg, graph, edges, nodes_px, manual, er_kinds,
                         er_presets, er_report, _dense_hub, constructed,
                         _routes_final, _has_dsl_anchors, _has_dsl_bow=False):
    """Stage 2b -- primary routing: Router + route_all, the manual
    pre-injection snapshot, the bounded preset re-enumeration rounds and
    the graph-level legacy-exemption comparison.

    Returns `(router, routes, er_presets, er_report, _manual_base)`.
    """
    router = Router(nodes_px, edges, cfg.clearance, cfg.pitch, presets=er_presets,
                    dense_hub=_dense_hub)
    routes = router.route_all()
    # manual mode: snapshot the engine's own delivery BEFORE the user-style /
    # user-anchor injection below replaces routes.  Injected routes that breach
    # a hard gate (box press / clearance / mutual-pair separation) fall back to
    # this snapshot deterministically (see _manual_gate_fallback); gate-clean
    # user styles are honored untouched, so benign manual layouts stay
    # byte-for-byte identical.
    _manual_base = ({i: _clone_route(r) for i, r in routes.items()}
                    if (manual is not None or _has_dsl_anchors
                        or _has_dsl_bow)
                    else None)
    if er_presets is not None:
        from . import edgerules as _er
        # spec §5 step 7: bounded deterministic local re-enumeration for
        # edges still involved in crossings (<= 3 rounds; each round's
        # candidate pool includes the joint_reroute fallback machinery).
        _er_best = (_er_gate_tuple(cfg, router, routes), er_presets, routes)
        for _er_round in (1, 2, 3):
            _er_inv = _er_involved_edges(router, _er_best[2])
            if not _er_inv:
                break
            from . import edgerules as _er
            _er_alts = _er.alternate_presets(nodes_px, edges, er_kinds,
                                             _er_best[1], _er_inv, _er_round,
                                             dense_hub=_dense_hub,
                                             loop_arcs=getattr(graph, "loops", None))
            if _er_alts is None:
                break
            _r2 = Router(nodes_px, edges, cfg.clearance, cfg.pitch,
                         presets=_er_alts)
            _rt2 = _r2.joint_reroute(_r2.route_all())
            if _er_gate_tuple(cfg, _r2, _rt2) < _er_best[0]:
                _er_best = (_er_gate_tuple(cfg, _r2, _rt2), _er_alts, _rt2)
        er_presets, routes = _er_best[1], _er_best[2]
        er_report = dict(er_report, violations=er_report["violations"] + _er.audit_delivery(er_presets, routes, edges))
        # spec §4 (graph level): honest comparison against the FULL legacy
        # delivery (route_all + repair chain).  The legacy repair passes are
        # what historically fix press/clearance after route_all, so a bare
        # route_all comparison would misjudge.  Probe replicates the chain;
        # on fallback the main repair section re-runs the real chain from
        # scratch (probe result discarded -> legacy bytes stay identical).
        _router_lg = Router(nodes_px, edges, cfg.clearance, cfg.pitch,
                            dense_hub=_dense_hub)
        _rt_lg = _router_lg.route_all()
        if _routes_final is not None:
            # gated reorder won at placement time: the honest legacy baseline
            # is ITS delivery (deep-copied — the probe passes mutate routes)
            _rt_lg = {_i: _clone_route(_r) for _i, _r in _routes_final.items()}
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
        if _er_gate_tuple(cfg, _router_lg, _rt_lg) < _er_gate_tuple(cfg, router, routes):
            er_report["exempt"] = True
            er_report["violations"].append(
                {"edge": "*", "rule": 0,
                 "detail": "graph-level exemption: legacy delivery wins the hard-gate tuple"})
            er_presets = None
            router = Router(nodes_px, edges, cfg.clearance, cfg.pitch,
                            dense_hub=_dense_hub)
            routes = router.route_all()
            if _routes_final is not None:
                routes = _routes_final
    elif _routes_final is not None:
        routes = _routes_final
    _timing.mark("route_final")
    return router, routes, er_presets, er_report, _manual_base


def _route_stage_manual(cfg, graph, manual, edges, nodes_px, routes,
                        constructed, from_meta, _manual_base):
    """Stage 2c -- manual injection: constructed-route freeze, waypoint /
    style / user-anchor overrides (manual export and DSL @anchors) and
    the hard-gate fallback.

    Returns `(routes, manual_wps, manual_styles, manual_anchors,
    dsl_records, bow_records)` -- the fallback pops breaching entries out
    of those dicts, so the caller sees the same post-fallback state the
    historical body did; ``dsl_records`` is the DSL ``@anchors`` designation
    accounting and ``bow_records`` the ``@bow`` / edges[].bow
    delivered-status accounting (both empty without the respective request;
    see anchor_designations.py / docs/adr/ADR-0021).
    """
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
        # T2 caliber (plan A, owner-approved; docs/adr/ADR-0008): endpoint = the standard anchor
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
    # the deterministic forced-arc rule (_forced_arc_route). "free" is
    # carried by waypoints above. These edges skip the candidate pool; the
    # geometry/certificate recheck scores them honestly (no leniency).
    manual_styles = {}
    arc_ctrls = {}
    if manual is not None:
        manual_styles = _manual_edge_styles(manual, edges)
        arc_ctrls = _manual_arc_ctrls(manual, edges)
    # @bow / edges[].bow: user explicit arc-curvature override layer
    # (docs/adr/ADR-0021) -- the SAME user-authority channel as the manual
    # styles above (--from-layout wins over the DSL tag on conflict, the
    # more specific intent).  A bow edge is a forced arc: it skips the
    # candidate pool, joins the frozen set (via the manual_styles entry
    # injected here) and the hard-gate fallback applies unchanged.  The
    # voluntary curvature band (edgestyle MIN/MAX_REL_SAG) does not clamp
    # it; only the readable-arc floor speaks, and through the certificate
    # (degenerate-arc), never through a silent clamp.
    bows = _manual_bows(manual, edges) if manual is not None else {}
    _bow_layout_src = set(bows)
    for _e in graph.edges:
        _b = getattr(_e, "bow", None)
        if _b is not None:
            bows.setdefault((_e.a, _e.b), float(_b))
    _bow_src = {k: ("layout" if k in _bow_layout_src else "dsl")
                for k in bows}
    for (a, b) in bows:
        manual_styles.setdefault((a, b), "arc")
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
                if bows.get((a, b)) is not None:
                    # exported alongside the final-form ctrl: the viewer
                    # computed it FROM the live geometry, so the delivered
                    # sag matches the request and the certificate gate
                    # verifies that on the sampled points
                    routes[i]["bow"] = bows[(a, b)]
            else:
                bow_req = bows.get((a, b))
                if bow_req is not None:
                    # requested curvature: sag = bow * chord exactly; the
                    # ctrl sits at 2x the sag off the chord midpoint (the
                    # quadratic apex lands at half the ctrl offset), on
                    # the side the sign picks (positive = right of a->b).
                    pts, ctrl = _bow_arc_route(nodes_px, a, b, bow_req)
                else:
                    pts, ctrl = _forced_arc_route(nodes_px, a, b, cfg.clearance)
                routes[i] = {"kind": "arc", "points": [list(p) for p in pts],
                             "press": 0, "min_clear": None, "cross": 0,
                             "cross_edges": 0, "ang_a": 0.0, "ang_b": 0.0,
                             "ctrl": list(ctrl)}
                if bow_req is not None:
                    # requested echo: the certificate measures the DELIVERED
                    # sampled points against it (never trusts this number)
                    routes[i]["bow"] = bow_req
    if manual_styles and from_meta is not None:
        from_meta["styled_edges"] = len(manual_styles)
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
    # edges already claimed by the --from-layout export BEFORE the DSL merge
    # below (the more specific intent wins; the losing DSL hint is reported
    # as fallback/manual-override in the certificate accounting)
    _pre_merger_keys = set(manual_anchors)
    # DSL-designated anchors (@anchors src=..,dst=..): the same vocabulary
    # and the same user-designation channel as the manual-layout export.
    # --from-layout entries win on conflict (the more specific intent).
    for _e in graph.edges:
        _ua = getattr(_e, "anchors", None)
        if _ua:
            manual_anchors.setdefault((_e.a, _e.b),
                                      {k: v for k, v in _ua.items() if v})
    if manual_anchors:
        from .routing import quad_points as _quad_points

        def _anchor_xy(A, aid):
            p = _anchor_point(A[0], A[1], A[2] / 2.0, A[3] / 2.0, aid)
            if p is None:
                raise ValueError(f"anchor id not resolvable: {aid!r}")   # guarded by _manual_anchors / DSL validation
            return p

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
        from_meta["user_anchors"] = {f"{a}->{b}": dict(sel)
                                     for (a, b), sel in sorted(manual_anchors.items())}
    # Manual-mode hard-gate fallback (user authority ends where hard gates
    # begin): score every user-styled / user-anchored route with the same
    # accounting as the geometry gates; breaching routes fall back to the
    # engine's own delivery (snapshot taken before the injection) so the
    # router's mutual-pair lens offset / press avoidance / clearance
    # machinery delivers gate-clean geometry.  Gate-clean user styles are
    # honored untouched -- benign manual layouts stay byte-identical.
    _fb = {}
    if _manual_base is not None:
        _styled = {(a, b) for (a, b) in edges
                   if (manual_styles.get((a, b)) or manual_anchors.get((a, b)))
                   and not manual_wps.get((a, b))}
        if _styled:
            _fb = _manual_gate_fallback(nodes_px, edges, routes, _styled,
                                        cfg.clearance)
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
                    if bows.get((a, b)) is not None:
                        rec["bow"] = bows[(a, b)]
                    manual_styles.pop((a, b), None)
                    manual_anchors.pop((a, b), None)
                    arc_ctrls.pop((a, b), None)
                    routes[i] = _clone_route(_manual_base[i])
                    _fb_edges.append(rec)
                if from_meta is not None:
                    from_meta["manual_fallback"] = _fb_edges
                    # Machine-readable rejection receipt (additive; key
                    # absent when nothing was rejected): every rejected
                    # user anchor, one row per designated side, same
                    # vocabulary as the certificate's
                    # from_layout.manual_fallback (edge / side / designated
                    # id / reason phrase).  Callers read the artifact, not
                    # transient stderr.
                    _anchor_rej = [
                        {"edge": rec["edge"], "side": side, "anchor": aid,
                         "reason": rec["reason"]}
                        for rec in _fb_edges
                        for side, aid in sorted((rec.get("user_anchors") or {}).items())
                    ]
                    if _anchor_rej:
                        from_meta["anchor_rejected"] = _anchor_rej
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
                      "; ".join(
                          f"{e['edge']} ({e['reason']})"
                          + (f" anchors={e['user_anchors']}"
                             if e.get("user_anchors") else "")
                          for e in _fb_edges),
                      file=sys.stderr)
    # DSL @anchors designation accounting (0.10.1): the engine's own verdict
    # per declared edge -- applied, or fallback with a reason code.  Empty
    # list on graphs without @anchors (no record may be invented).
    _dsl_recs = _anchor_designations.records(
        graph, edges, _pre_merger_keys, _fb, manual_anchors)
    # @bow delivered-status accounting (same honesty caliber as the
    # @anchors records above): every requested bow edge reports applied
    # (arc delivered with the requested sag echo) or fallback / overridden
    # with a reason code.  Empty list on graphs without bow requests
    # (no record may be invented).
    bow_recs = []
    for i, (a, b) in enumerate(edges):
        req = bows.get((a, b))
        if req is None:
            continue
        r = routes[i]
        rec = {"edge": f"{a}->{b}", "requested": req,
               "source": _bow_src[(a, b)]}
        if r.get("kind") == "arc" and r.get("bow") is not None:
            rec["status"] = "applied"
        elif _fb.get(i):
            rec["status"] = "fallback"
            rec["reason"] = _fb[i]
        elif manual_styles.get((a, b)) == "straight":
            rec["status"] = "overridden"
            rec["reason"] = "manual layout pins style straight on the same edge"
        else:
            rec["status"] = "fallback"
            rec["reason"] = "not delivered as an arc"
        bow_recs.append(rec)
    _timing.mark("manual_injection")
    return routes, manual_wps, manual_styles, manual_anchors, _dsl_recs, bow_recs


def _route_stage_repair(engine, edges, routes, router, constructed,
                        er_presets, manual_wps, manual_styles,
                        manual_anchors):
    """Stage 2d -- first repair chain: frozen set + coincide reroute,
    midband reanchor, fan spread, mutual-straight (spine only) and the
    pre-snap arrival flip.

    Returns `(routes, _frozen)` (the freeze set feeds the later stages).
    """
    # ref-scrubbed: directed rerouting for line-line visual coincidence - a backstop fix for fan-out edges hugging the same corridor (stair/lane
    # shared lanes). Constructed routes and user-anchored waypoint edges are untouched; only edges involved in coincident pairs are rerouted,
    # on the condition that the hard gates do not regress (press/clearance/anchor/crossing count).
    _frozen = set()
    for i, (a, b) in enumerate(edges):
        if constructed.get((a, b)) is not None or manual_wps.get((a, b)) \
                or manual_styles.get((a, b)) or manual_anchors.get((a, b)):
            _frozen.add(i)
    routes = router.coincide_reroute(routes, frozen=_frozen)
    _timing.mark("repair:coincide")
    if er_presets is None:
        # ref-scrubbed connection-point caliber: delivery-layer anchors are clamped to the edge-midpoint +/-1/4 band (corners excluded, per-edge
        # hard-gate recheck); multiple anchors on the same side of the same node are then evenly spread by incidence angle (no stacking).
        # ref-scrubbed: the enhanced channel (ctrl-following stair + in-band local rerouting of mutual pairs) is enabled only for spine-wing
        # placement - the ring/bowtie baselines have registered out-of-band anchors (mutual-pair baseline fallback), and the fix would change
        # their delivered bytes (including the viewBox dx shift knock-on), conflicting with this card's "the other 18 graphs byte-for-byte zero
        # drift" hard gate -> this card fixes only spine-wing (classic-cld); the other engines get their CI anchor gate locked to the v0.7.2
        # baseline ratio against regression, and out-of-band fixes go to a later card.
        routes = router.midband_reanchor(routes, frozen=_frozen,
                                         enhanced=(engine == "spine-construct"))
        _timing.mark("repair:midband")
        routes = router.fan_spread(routes, frozen=_frozen)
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
        routes = router.mutual_straight_reroute(routes, frozen=_frozen)
        _timing.mark("repair:mutual_straight")
    # ref-scrubbed: mutual-pair lens arrival channel -- flip the pair's shared
    # arc bulge when that turns both arrows into near-normal arrivals
    # (gate-guarded; untouched routes returned byte-for-byte otherwise).
    routes = router.mutual_arrival_flip(routes, frozen=_frozen)
    _timing.mark("repair:arrival_flip_pre")
    return routes, _frozen


def _route_stage_anchor_snap(router, routes, engine, er_presets, edges,
                             nodes, skip_edges=()):
    """Stage 2e -- endpoint snap to the standard anchor vocabulary with
    the density-gated probe / revert accounting.

    ``skip_edges`` (registry-24): edge indexes the snap must not touch --
    the comb engine's constructed tier-1 fan (frozen-route caliber; the
    trial gate already rechecked the injected geometry).

    Returns `(routes, _snap_report, _snap_deferred, _snap_reverted)`.
    """
    # ref-scrubbed: default endpoint snapping to the 16 standard per-box anchor
    # set (anchors.py caliber; docs/adr/ADR-0001) -- the standard connection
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
    _density = len(edges) / max(len(nodes), 1)
    _snap_deferred = None
    _snap_reverted = False
    if er_presets is not None or engine == "lens-construct":
        # edge placement rules v1: endpoints are already on the standard
        # 16-anchor set BY CONSTRUCTION (rules 1-9 assigned them before
        # routing) -- anchor_snap has nothing left to move (spec §8:
        # "delete the snap pass, keep at most the check"; the
        # anchors_standard gate still
        # verifies membership honestly on delivered coordinates).
        # lens-chain constructed arcs: same by-construction caliber -- the
        # lens anchors ARE standard anchors (corner set / golden set picked
        # per lens direction so adjacent lenses at a shared node never
        # compete for one corner); the lens-pair joint snap would re-seat
        # the corner pair onto the golden pair and collide with the
        # neighbouring lens (measured: visual crossing under the shared
        # corner), so the snap pass is skipped for that engine as well.
        _snap_report = {"moved": 0, "failures": [], "lens_pairs": []}
        _timing.mark("anchor_snap.edgerules_by_construction")
    elif _density >= ANCHOR_SNAP_DENSE_E_OVER_N:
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
        _snap_report = router.anchor_snap(routes, skip=skip_edges)
        _timing.mark("anchor_snap.snap")
        # gate regressions = crossings / line-line coincidence worsening
        # ONLY (placement-balance caliber, aligned with the low-density
        # branch below): endpoint snap failures alone no longer revert the
        # whole snap.  The former all-or-nothing revert also discarded the
        # mutual-pair joint mirror pass, leaving a side-mismatched pair
        # delivered with its chords tilted apart (the wedge the manual
        # baseline measures 0) even though every other endpoint had snapped
        # clean -- the unanchored endpoints keep being reported honestly by
        # the certificate's anchors_standard gate, which is measured on the
        # delivered coordinates either way.
        _regress = []
        _post_pairs = router.final_crossing_pairs(routes)
        if _post_pairs > _pre_pairs:
            _regress.append(f"crossings {_pre_pairs}->{_post_pairs}")
        _post_coincide = len(router._route_coincide_pairs(routes))
        if _post_coincide > _pre_coincide:
            _regress.append(f"line_coincidence {_pre_coincide}->{_post_coincide}")
        if _snap_report["failures"]:
            _regress.append(f"{len(_snap_report['failures'])} endpoint(s) unanchored")
        _timing.mark("anchor_snap.gate_eval_post")
        if _regress:
            routes = _pre_routes
            _vg_resync = _resync_vg_points(routes)
            _snap_deferred = {"density_en": round(_density, 2),
                              "reason": _regress,
                              "moved_before_revert": _snap_report["moved"]}
            if _vg_resync:
                # measured = rendered: the pre-snap vg polylines were
                # re-derived from the corners the path_d is drawn from
                _snap_deferred["vg_resynced"] = _vg_resync
            print(f"[stdraw] anchor_snap DEFERRED (dense, E/N={_density:.2f}): "
                  f"{'; '.join(_regress)} -- pre-snap routes kept"
                  + (f"; {_vg_resync} vg polyline(s) resynced to rendered corners"
                     if _vg_resync else ""), file=sys.stderr)
        else:
            print(f"[stdraw] anchor_snap: {_snap_report['moved']} endpoints snapped "
                  f"(dense probe, E/N={_density:.2f}, zero gate regressions)",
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
        _snap_report = router.anchor_snap(routes, skip=skip_edges)
        _timing.mark("anchor_snap.snap")
        _regress = []
        _post_pairs = router.final_crossing_pairs(routes)
        if _post_pairs > _pre_pairs:
            _regress.append(f"crossings {_pre_pairs}->{_post_pairs}")
        _post_coincide = len(router._route_coincide_pairs(routes))
        if _post_coincide > _pre_coincide:
            _regress.append(f"line_coincidence {_pre_coincide}->{_post_coincide}")
        _timing.mark("anchor_snap.gate_eval_post")
        if _regress:
            routes = _pre_routes
            _vg_resync = _resync_vg_points(routes)
            _snap_reverted = True
            print(f"[stdraw] anchor_snap REVERTED (E/N={_density:.2f}): "
                  f"{'; '.join(_regress)} -- pre-snap routes kept"
                  + (f"; {_vg_resync} vg polyline(s) resynced to rendered corners"
                     if _vg_resync else ""), file=sys.stderr)
        else:
            if _snap_report["failures"]:
                print(f"[stdraw] anchor_snap: {_snap_report['moved']} endpoints snapped, "
                      f"{len(_snap_report['failures'])} endpoint(s) could not be placed "
                      f"on a standard anchor: {_snap_report['failures'][:5]}",
                      file=sys.stderr)
    return routes, _snap_report, _snap_deferred, _snap_reverted


def _route_stage_lens_post(router, routes, engine, er_presets,
                           _snap_report, _snap_deferred, _snap_reverted,
                           _frozen):
    """Stage 2f -- post-snap lens channel (joint re-assignment + enhanced
    arrival flip), the closed-ring mutual-pair construction and the
    fan-slot swap (the last endpoint-moving repair).

    Returns `(routes, router_pairs)`.
    """
    # ref-scrubbed: re-run the lens arrival channel AFTER snapping -- snap moves
    # lens arc endpoints/ctrl, so the arrival-normal caliber (<=10 deg) and the
    # pair separation may degrade.  The flip re-derives ctrl only (endpoints
    # stay on their anchors -> anchors_standard membership preserved) and is
    # strict-improvement + hard-gate guarded; enhanced_gates switches to the
    # anchor-snap gate accounting (see Router.mutual_arrival_flip).  Skipped
    # on deferral (dense) or revert (any density): the restored routes already
    # passed the pre-snap flip above, and re-flipping unsnapped routes under
    # the enhanced accounting would perturb the honest pre-snap state.
    if (er_presets is None and _snap_deferred is None and not _snap_reverted
            and engine != "lens-construct"):
        # lens-chain constructed arcs are by-design (eye shape on corner
        # anchors, trial-gate reviewed); the arrival channel re-derives
        # ctrl toward the border normal, which flattens the vertical lens
        # into two near-straight tangential lines (measured: 5-7 deg
        # tangent departure, anchors_smooth fails) -- skipped for that
        # engine only, every other engine keeps the channel verbatim
        # ref-scrubbed: joint anchor re-assignment for lens pairs whose
        # post-snap flip still exceeds the arrival target (non-mirrored
        # joint assignments; strict improvement only, else untouched).
        routes = router.lens_joint_reassign(
            routes, _snap_report.get("lens_pairs", []))
        _timing.mark("repair:lens_joint_reassign")
        routes = router.mutual_arrival_flip(routes, enhanced_gates=True)
        _timing.mark("repair:arrival_flip_post")
    # closed-ring caliber for mutual pairs on every non-lens engine (B2/B4):
    # the generic routing + arrival flip leave a mutual pair as two
    # near-parallel lines (measured: limits-to-growth R1 width/chord 0.10,
    # fixes-that-fail lines 4.5-7.3px apart); the last repair re-derives such
    # pairs as the lens-chain double arc, gate-checked per pair (a blocked
    # candidate keeps the delivered lines byte-for-byte).  The per-pair
    # report rides on the router into meta.mutual_lens for the certificate.
    if er_presets is None and engine != "lens-construct":
        routes, _lens_report = router.mutual_lens_construct(
            routes, frozen=_frozen)
        if _lens_report.get("pairs"):
            router.lens_report = _lens_report
        _timing.mark("repair:mutual_lens_construct")
    # fan slot competition by SWAP (departure-azimuth φ key; owner ruling
    # 2026-11-26, stdraw20 lesson §4; docs/adr/ADR-0018): last endpoint-moving repair, so the
    # dual crossing accounting below includes its effect.  Groups without
    # near-segment crossings are skipped byte-for-byte.
    if er_presets is None and engine != "lens-construct":
        routes = router.fan_slot_reorder(routes, frozen=_frozen)
        _timing.mark("repair:fan_slot_reorder")
    # steal-holder terminal recheck, FINAL state (placement-balance caliber):
    # the lens claim steal (inside mutual_lens_construct above) displaces
    # holders into the vg family and straighten_degenerate_arcs re-checks
    # their plain chord -- but at THAT point later repairs (joint snap /
    # arrival flip / lens rebuild) had not yet run, and their endpoint moves
    # can free the holder's corridor (measured: workbuddy limits-to-growth
    # potential->rate and probe classic-cld potential->rate /
    # sideeffect->crowding delivered as vg while the final-state straight
    # chord clears gates.STRAIGHTEN).  One more gate-checked pass on the
    # final routes converts exactly those holders; an already-converted or
    # still-blocked holder is a byte-for-byte no-op (fixed ladders, no
    # threshold relaxed).
    if er_presets is None:
        router.straighten_degenerate_arcs(routes, frozen=set(),
                                          loop_members=())
        _timing.mark("repair:steal_holder_final_recheck")
    router_pairs = router.final_crossing_pairs(routes)
    return routes, router_pairs


def _er_gate_tuple(cfg, rt_obj, rts):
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




def _layout_assemble_delivery(cfg, graph, manual, edges, linestyle,
                              routes, router, router_pairs, er_report,
                              _snap_deferred, _dsl_recs, cand):
    """layout() stage 3 -- delivery assembly: loop coloring, edges_out,
    viewBox + dx/dy shift, mode trace, v4 dict + coordinate stamping.

    Pure code motion out of layout() (byte-equivalent refactor): every
    statement below is the original body verbatim."""
    nodes = cand["nodes"]
    pos = cand["pos"]
    y = cand["y"]
    widths = cand["widths"]
    card_h = cand["card_h"]
    engine = cand["engine"]
    pos_meta = cand["pos_meta"]
    deg0 = cand["deg0"]
    rows = cand["rows"]
    _mode_rules = cand["_mode_rules"]
    _form_fallbacks = cand["_form_fallbacks"]
    _reposition_rec = cand["_reposition_rec"]
    _residual_refine_rec = cand.get("_residual_refine_rec")
    from_meta = cand["from_meta"]
    _pl_defer = cand["_pl_defer"]
    _dense_hub = cand["_dense_hub"]
    _dense_deg_max = cand["_dense_deg_max"]
    constructed = cand["constructed"]
    # loop-member straight default audit (owner ruling 2026-11-30,
    # rules-v1 sections 21.4 / 21.8): honest record of which loop-member
    # lines were delivered as straight chords and, for every other one
    # (forced arc / template geometry / detour), the measured reason; rides
    # layout.json meta + the certificate as "loop_arcs" (key absent when no
    # loop-member line is in scope -- bytes unchanged).  The manual path
    # never applied the default, so it is never audited.
    _loop_arc_rec = _routing.loop_arc_audit(
        {v: (pos[v], y[v], widths[v], card_h) for v in nodes}, edges,
        getattr(graph, "loops", None) if manual is None else None,
        routes, cfg.clearance, cfg.pitch,
        templated=[i for i, (a, b) in enumerate(edges)
                   if constructed.get((a, b)) is not None],
        straightened=(getattr(router, "straighten_report", None) or {}
                      ).get("by_index") or None,
        raised=(getattr(router, "straighten_report", None) or {}
                ).get("raised_by_index") or None,
        blocked=(getattr(router, "straighten_report", None) or {}
                 ).get("blocked_by_index") or None)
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
    # frame corner radius the arrowhead tip is projected onto (anchors.rounded_tip)
    from . import annotations as _ann
    from .themes import DEFAULT_STATIC_THEME as _THEME_STATIC, get as _theme_get
    _CARD_RADIUS = float(_theme_get(_THEME_STATIC)["card_radius"])

    edges_out = []
    for i, (a, b) in enumerate(edges):
        info = routes[i]
        kinds = sorted(_edge_loops.get((a, b), ()))
        loop_color = (_LOOP_COLORS[kinds[0]] if len(set(kinds)) == 1
                      else None)
        # arrowhead pose: the PATH MIDPOINT (owner rule 2026-12-06) -- the
        # arrival-end tip used to bury 3px into the target card body and
        # stayed occluded under it during drags; the midpoint pose carries
        # direction by heading alone.  Route points / anchors stay as routed
        # (certificate caliber untouched); the pose rides edge.arrow /
        # edge.arrow_angle for the renderer and the interactive layer
        # (single source stdraw.annotations.edge_arrow_pose).
        _pts_i = info["points"]
        if info.get("rail"):
            # a railed edge draws the offset rail, not the centre chord
            _pose = _ann.edge_arrow_pose(info["rail"])
        elif info["kind"] == "arc":
            _pose = _ann.edge_arrow_pose(_pts_i, info.get("ctrl"))
        else:
            _pose = _ann.edge_arrow_pose(_pts_i)
        if _pose is None:
            # degenerate route: keep the historical arrival-end projection
            # so the edge never loses its arrow
            if info.get("rail"):
                _tip = _rail_tip(info["rail"][-2], info["rail"][-1], pos[b], y[b],
                                 widths[b] / 2.0, card_h / 2.0, _CARD_RADIUS)
                _pose = (_tip[0], _tip[1], 0.0)
            else:
                _tip = _rounded_tip(_pts_i[-2], _pts_i[-1], pos[b], y[b],
                                    widths[b] / 2.0, card_h / 2.0, _CARD_RADIUS)
                _dx, _dy = _pts_i[-1][0] - _pts_i[-2][0], _pts_i[-1][1] - _pts_i[-2][1]
                _pose = (_tip[0], _tip[1], math.degrees(math.atan2(_dy, _dx)))
        e = {"a": a, "b": b, "polarity": getattr(graph.edges[i], "polarity", "+"),
             "loop_kinds": kinds,
             "loop_color": loop_color,
             "route": {"kind": info["kind"],
                       "points": [[round(px, 1), round(py, 1)]
                                  for px, py in info["points"]]},
             "anchors": {"a": list(info["points"][0]), "b": list(info["points"][-1])},
             "arrow": [round(_pose[0], 1), round(_pose[1], 1)],
             "arrow_angle": round(_pose[2], 1),
             "route_cross_edges": int(info.get("cross_edges", 0))}  # diagnostic value from the evaluation period
        # schema sync (multi-slot anchor vocabulary): an edge DELIVERED on a
        # user-designated anchor (DSL @anchors or --from-layout edges[].anchors;
        # gate fallback removes the marker when the engine took over) exports
        # the ids alongside the coordinates. Absent otherwise (bytes unchanged).
        _ua = info.get("ua_ends")
        if _ua:
            e["anchor_ids"] = {("src" if k == 0 else "dst"): v
                               for k, v in sorted(_ua.items())}
        if getattr(graph.edges[i], "delay", False):
            e["delay"] = True   # @delay link: the render layer draws the || mark at the arc-length midpoint
        if info.get("rail"):
            # table 1.2 rail: the delivered polyline this edge actually draws
            # (offset to its own side of the axis) -- the centre line above
            # stays the canonical route for metrics and gates
            e["route"]["rail"] = [[round(px, 1), round(py, 1)]
                                  for px, py in info["rail"]]
        if info.get("lens_form"):
            e["route"]["lens_form"] = info["lens_form"]
        if info["kind"] == "arc":
            e["route"]["arc"] = True
            e["route"]["ctrl"] = [round(c, 1) for c in info.get("ctrl", info["points"][len(info["points"]) // 2])]
        if info.get("bow") is not None:
            # requested bow echo (user override layer): rides the delivered
            # route so --from-layout replay consumes the same value again
            # (export -> replay -> re-export byte stable)
            e["route"]["bow"] = info["bow"]
        # degenerate-arc fallback (routing.DEGENERATE_ARC_SAG): the delivered
        # shape is the straight chord, but the record keeps the provenance so
        # an agent can tell this line from a rule-3 straight line
        if info.get("straightened_from"):
            e["route"]["straightened_from"] = info["straightened_from"]
            e["route"]["straightened_sag"] = info["straightened_sag"]
        if info.get("arc_raised_from") is not None:
            # degenerate arc kept as an arc (its chord was not gate-clean) but
            # re-fitted up to the readable floor: the record carries the
            # measured before/after sag
            e["route"]["arc_raised_from"] = info["arc_raised_from"]
            e["route"]["arc_raised_sag"] = info["arc_raised_sag"]
        if info["kind"] == "vg":
            # stash raw corner/arc parameters; the SVG path is generated after the dx shift (see finalize below)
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
            if "rail" in e["route"]:      # the drawn rail rides the same shift
                e["route"]["rail"] = [[px + dx, py + dy]
                                      for px, py in e["route"]["rail"]]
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
            # radial: the hub/ring center shifts in sync with the translation
            if isinstance(pos_meta.get("radial"), dict):
                _rc = pos_meta["radial"].get("center")
                if isinstance(_rc, list) and len(_rc) == 2:
                    _rc[0] += dx
                    _rc[1] += dy

    # W/H must be taken on the final post-shift coordinates. bugfix (a v0.2.0 leftover exposed by CI): the original implementation computed
    # W from the pre-shift xs_all; with dx>0 the content overflowed the viewBox after the right shift (analytic box widths are narrower
    # without fonts -> the min left edge violates and triggers a large dx -> the right edge spills). F3 rework addendum: max also includes
    # edge geometry, so arc/vg bulges must not cross the right/bottom edges.
    xs_all = [pos[v] - widths[v] / 2 for v in nodes] + [pos[v] + widths[v] / 2 for v in nodes]
    ys_all = [y[v] - card_h / 2 for v in nodes] + [y[v] + card_h / 2 for v in nodes]
    exs1, eys1 = _edge_geom_bounds()
    # gate blind spot D (owner ruling 2026-12-05): uniform padding -- the
    # viewBox fits the CONTENT bounding box with equal padding on all four
    # sides (historically the left/top side kept whatever min_x/min_y the
    # placement produced -- measured 12/12 left/top vs 44/50 right/bottom).
    # The dx/dy shift above stays alignment-locked (24px / 8px, column snap
    # and grid untouched); the canvas edge is then set symmetrically to the
    # actual left/top pad, so right/bottom match within the 8px rounding.
    _left_pad = min(xs_all + exs1)          # post-shift: distance from x=0
    _top_pad = min(ys_all + eys1)
    W = int(math.ceil(max(xs_all + exs1) + _left_pad))
    H = int(math.ceil(max(ys_all + eys1) + _top_pad))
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
            e["route"]["via"] = [[round(px, 1), round(py, 1)] for px, py in corners]
        wp = e.pop("_wp", None)
        if wp:
            # ref-scrubbed: user-anchored bends enter delivery (post-shift coordinates; rendering draws a polyline)
            e["route"]["via"] = [[round(p[0] + dx, 1), round(p[1] + dy, 1)]
                                 for p in wp[1:-1]]

    if manual is not None:
        row_y_out = [yy + dy for yy in sorted({y[v] for v in nodes})]
        pitch_out = None
    elif engine == "lens-construct":
        # lens rows: y already carries the delivery shift in place (the
        # shift loop above updates y[v]); record the actual row centers,
        # pitch does not apply (uniform by construction at
        # card_h + LENS_GAP, reported through the lens meta block)
        row_y_out = sorted({y[v] for v in nodes})
        pitch_out = None
    elif engine in ("ring-construct", "comb-construct", "radial-construct"):
        # ring/comb/radial placement have no uniform-row semantics: rowY
        # records the deduplicated order of actual y values; pitch does not
        # apply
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
                         "radial-construct": "radial",
                         "lens-construct": "lens-chain",
                         "flowgrid-construct": "flow-grid",
                         "axialweb-construct": "axial-web",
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
            "rules": _mode_rules,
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
        # ref-scrubbed improvement ticket: the single-node zero-crossing
        # reposition post-processing records its decision ONLY when it fired
        # (triggered + adopted); when absent, layout.json/certificate bytes
        # stay identical to the pre-feature engine -- a no-op never writes.
        if _reposition_rec is not None:
            _mode_trace["post_layout_reposition"] = _reposition_rec
        if _residual_refine_rec is not None:
            _mode_trace["post_residual_refine"] = _residual_refine_rec
    # corner legend (single source stdraw/legend.py): the two-entry loop-kind
    # key that replaced the per-loop pills.  Its rect is computed ONCE here on
    # the delivered geometry and shipped in layout.json under
    # "annotations" -> "legend" -- the export draws the shipped rect verbatim,
    # the interactive layer re-places it on drag, and the self-check +
    # certificate re-read it (check.py / metrics.py; geometry hard gate).
    # Placement is a real 4-corner search (TL, TR, BL, BR) against the
    # delivered boxes, lines and other annotations; no corner-scan shortcut,
    # no hard-coded position.
    from . import annotations as _ann
    from . import legend as _legend
    _legend_others = []
    for _e in edges_out:
        if _e.get("delay"):
            _mk = _ann.delay_mark(_e["route"]["points"])
            if _mk:
                _xs = [s[0] for s in _mk] + [s[2] for s in _mk]
                _ys = [s[1] for s in _mk] + [s[3] for s in _mk]
                _legend_others.append((min(_xs), min(_ys), max(_xs), max(_ys)))
    _legend_lang = _legend.figure_lang(
        [str(getattr(_n, "label", "") or "") for _n in graph.nodes] +
        [str(getattr(_n, "value", "") or "") for _n in graph.nodes])
    # A legend wider/taller than the canvas minus the 12px inset cannot be
    # delivered at any corner without either breaking the contract or failing
    # the gate on a tiny figure.  Grow the canvas by exactly the shortfall
    # (right/bottom only -- content coordinates are untouched, so nothing
    # re-routes), and record the growth honestly on the shipped record.  A
    # canvas that already fits keeps its bytes.
    _lg_w, _lg_h = _legend.legend_size(_legend_lang)
    _grown = [0.0, 0.0]
    if W < _lg_w + 2 * _legend.EDGE_INSET:
        _grown[0] = round(_lg_w + 2 * _legend.EDGE_INSET - W, 1)
        W = round(W + _grown[0], 1)
    if H < _lg_h + 2 * _legend.EDGE_INSET:
        _grown[1] = round(_lg_h + 2 * _legend.EDGE_INSET - H, 1)
        H = round(H + _grown[1], 1)
    _legend_rec = _legend.place_legend(
        {v: {"x": pos[v], "y": y[v], "w": widths[v]} for v in nodes},
        [[tuple(p) for p in e["route"]["points"]] for e in edges_out],
        card_h, W, H, _legend_lang, others=_legend_others)
    if _grown[0] or _grown[1]:
        _legend_rec["canvas_grown"] = _grown
    v4 = {
        "viewBox": [0, 0, W, H],
        "nodes": {v: {"x": pos[v], "y": y[v], "w": widths[v]} for v in nodes},
        "edges": edges_out,
        "bars": {},
        # the corner legend rides the layout (always present: the two-color
        # key describes the loop ink of every drawing)
        "annotations": {"legend": _legend_rec},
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
            # flow-grid / axial-web only (round-2): the certificate
            # reads the mode label from here; every existing engine
            # keeps meta byte-for-byte (key absent -> zero drift)
            **({"placement": _final_placement}
               if engine in ("flowgrid-construct", "axialweb-construct")
               else {}),

            # flow-grid / axial-web only (round-2): the certificate
            # reads the mode label from here; every existing engine
            # keeps meta byte-for-byte (key absent -> zero drift)
            **({"placement": _final_placement}
               if engine in ("flowgrid-construct", "axialweb-construct")
               else {}),

            # ref-scrubbed: deterministic mode-decision audit trail (which rule
            # hit, why, trial gate, legacy band exemption) — see the certificate
            # field of the same name.
            "mode_decision_trace": _mode_trace,
            # --from-layout metadata (written only on the manual path; the auto path is byte-for-byte unchanged)
            **({} if from_meta is None else {"from_layout": from_meta}),
            # candidate-source display label (portfolio replay path only):
            # position_engine stays inside the check-10 whitelist ("manual"),
            # while the rendered H1 names where the positions came from so
            # "manual" is not misread as a user layout (review round-1
            # non-blocking item).  Key absent elsewhere: zero drift.
            **({} if not (manual is not None and isinstance(manual, dict)
                          and manual.get("source"))
               else {"position_engine_source": manual["source"]}),
            # DSL @anchors designation accounting (0.10.1): per-edge request
            # + delivered status + fallback reason code -- the certificate
            # copies it as "anchor_designations" and re-checks every applied
            # claim against the delivered artifact.  Key absent on graphs
            # without @anchors (anchor-free figures keep their bytes).
            **({} if not _dsl_recs else {"anchor_designations": _dsl_recs}),
            # @bow / edges[].bow delivered-status accounting (user bow
            # override layer, docs/adr/ADR-0021): per-edge request + source
            # + status; key absent on graphs without bow requests (bytes
            # unchanged).
            **({} if not cand.get("bow_recs")
               else {"bow_requests": cand["bow_recs"]}),
            "clearance": CLEARANCE,
            "router_cross_pairs": router_pairs,
            # ref-scrubbed finalize: honest dense-snap deferral record (None
            # when snap applied) -- certificate annotates the gate with it.
            "anchor_snap_deferred": _snap_deferred,
            # closed-ring rebuild record for mutual pairs on non-lens engines
            # (Router.mutual_lens_construct): per-pair delivered status --
            # the certificate's mutual_pairs_closed gate reads it (absent
            # when the graph has no mutual pair).
            **({"mutual_lens": router.lens_report}
               if getattr(router, "lens_report", None) else {}),
            # edge placement rules v1 certificate block (spec §6): rule
            # violations recorded honestly; v1 does NOT enter the grading.
            "edge_rules": er_report,
            # loop-direction arc default record (absent when no loop-member
            # line is in scope): preferred / delivered counts + measured
            # fallback reasons (certificate copies it, report item only)
            **({"loop_arcs": _loop_arc_rec} if _loop_arc_rec else {}),
            "solver_available": _has_solver(),
            **pos_meta,
            "routing_math": ("visibility-graph Dijkstra shortest path (clearance-"
                             "inflated obstacles) + tangent-arc fillet smoothing "
                             "(G1, clearance-verified); crossing dual-caliber: "
                             "router theory vs Liang-Barsky delivered geometry"),
            # planarization L2 honest downgrade record (None on L0; the
            # certificate annotates the gate with it — same transport as
            # anchor_snap_deferred)
            **({"planarization": _pl_defer} if _pl_defer else {}),
            # dense-mode audit meta (dense card, Q3): meta pass-through
            # only — the certificate face does NOT display it (a face
            # change needs its own acceptance).  Absent on non-dense
            # graphs (trigger writes the key — corpus bytes stay
            # identical).
            **({"dense_mode": {
                    "triggered": True, "rule_hit": "max_deg>=10",
                    "deg_max": _dense_deg_max, "hub": _dense_hub,
                    **({"degrade": router.dense_degrade}
                       if router.dense_degrade else {})}}
              if _dense_hub is not None else {}),
            # R0 anchor-allocation construction records (v4 plan T3, owner
            # ruling 2026-12-16): meta pass-through only (same transport
            # as dense_mode).  Absent when the constraint never overrode
            # a legacy choice and never degraded (untouched figures stay
            # byte-identical).
            **({"anchor_alloc_construction": {
                "rewritten": len(router.r0_records),
                "degraded": len(router.r0_degrade),
                **({"records": router.r0_records}
                   if router.r0_records else {}),
                **({"degrade": router.r0_degrade}
                   if router.r0_degrade else {}),
                **({"reseat": router.reseat_report}
                   if getattr(router, "reseat_report", None)
                   and (router.reseat_report.get("reseated")
                        or router.reseat_report.get("failures")) else {}),
                **({"joint": router.joint_report}
                   if getattr(router, "joint_report", None)
                   and (router.joint_report.get("recovered")
                        or router.joint_report.get("moved")
                        or router.joint_report.get("failures")) else {})}}
              if (getattr(router, "r0_records", None)
                  or getattr(router, "r0_degrade", None)
                  or (getattr(router, "reseat_report", None)
                      and (router.reseat_report.get("reseated")
                           or router.reseat_report.get("failures")))
                  or (getattr(router, "joint_report", None)
                      and (router.joint_report.get("recovered")
                           or router.joint_report.get("moved")
                           or router.joint_report.get("failures"))))
              else {}),
            # reverse-form gate (owner ruling; docs/adr/ADR-0009): a detected-
            # but-abandoned structural reading degrades the certificate
            # (metrics.py: grade uncertified + topology_form_fallback
            # gate).  Absent when every attempted form either delivered
            # or was never detected (trigger writes the key — corpus
            # bytes stay identical).
            **({"form_fallback": _form_fallbacks} if _form_fallbacks else {}),
            # placement alignment report (owner ruling 2026-12-07): the
            # near-aligned row/column snap.  Absent when nothing moved
            # (trigger writes the key — untouched figures stay byte-
            # identical).
            **({"placement_alignment": cand.get("_align_report")}
               if cand.get("_align_report") else {}),
            # delivery-safety revert record (owner ruling 2026-12-07): the
            # aligned delivery showed a visual crossing and the figure was
            # re-delivered on the unaligned placement.  Absent when the
            # revert leg never fired (trigger writes the key).
            **({"align_reverted": cand.get("align_reverted")}
               if cand.get("align_reverted") else {}),
            "method": ("layered + crossing-minimization (CP-SAT if available) "
                       "with straight/arc first-class routing and visibility-graph "
                       "detour; hard gates: box-over-line=0, edge-box clearance>=16px"),
        },
    }
    from .delivery import stamp_coordinates_only
    _timing.mark("delivery")
    _timing.finish()
    return stamp_coordinates_only(v4)


def layout(graph, config: AutoConfig = None, linestyle: str = "straight",
           manual: dict = None):
    """auto recipe entry point: graph -> a v4-compatible layout dict (with polyline/arc routing + metadata).

    manual: a --from-layout manual layout ({nodes: {id: x,y}, viewBox, source}).
    When given, layering/placement/polish are skipped and the manual
    coordinates go through the same routing + delivery pipeline (hard-gate
    caliber unchanged, scored honestly). With manual=None (default) the code
    path is byte-for-byte identical to history.

    Loop-direction arc default (CLD drawing quality T10): the automatic
    path of a graph with declared loops runs inside the loop-arc scope, so
    every Router of the pipeline -- placement trials, polish worlds, final
    routing, repair passes -- prefers, for each loop-member line that is
    not a mutual pair, an arc bulging away from its loop centroid; straight
    / polyline are scored fallbacks.  A graph without declared loops and
    the manual path never enter the scope: bytes unchanged.

    ref-scrubbed loop-dominant ring placement: with manual=None the deterministic
    trigger detection (ringlayout.detect_ring) runs first;
    a hit whose routing trial passes the gate -> regular-polygon slots for the
    main ring;
    no hit / trial failure -> the existing layered path (byte-for-byte
    unchanged).
    """
    cfg = config or AutoConfig()
    # T14 semantic hints: reorder loops per @order (reading order — the
    # loop-arc scope below and every downstream consumer follow this
    # sequence) and copy the hint node sets onto the config. The caller's
    # AutoConfig is never mutated (shallow replace); hints-free graphs skip
    # all hinted paths (bytes byte-for-byte). The manual path consumes no
    # hints (coordinates are given); hints still ride on the caller's graph
    # for the certificate record.
    if manual is None:
        from copy import copy as _copy
        from .hints import apply_hints, has_hints
        if has_hints(graph):
            graph, _applied = apply_hints(graph)
            _id2loop = {lp.id: lp for lp in graph.loops}
            _main_nodes = []
            for _hid in (graph.hints.main or []):
                _lp = _id2loop.get(_hid)
                if _lp:
                    _main_nodes.extend(_lp.nodes)
            cfg = _copy(cfg)          # shallow copy: caller's config untouched
            cfg.hints_main = list(dict.fromkeys(graph.hints.main))
            if _main_nodes:
                cfg.hints_main_nodes = list(dict.fromkeys(_main_nodes))
            if graph.hints.pairs:
                cfg.hints_pairs = list(graph.hints.pairs)
    if manual is not None or not getattr(graph, "loops", None):
        return _layout_pipeline(graph, cfg, linestyle, manual)
    with _routing.loop_arc_context(graph.loops):
        return _layout_pipeline(graph, cfg, linestyle, manual)


def _nudge_v4_body(v4, cfg, graph=None):
    """Final-delivery corridor coordination + corner-hit re-anchor
    (gate blind spots 5 / A1, meter-homogeneity card).

    Runs ONCE on the final delivery -- every candidate / rotation
    comparison upstream measures the un-nudged routes, so the selection
    semantics (ring ladder, ring-vs-layered guard tuples) stay coherent;
    this is pure delivered-geometry healing.

    Two repair families, applied move-batch then accepted at
    CERTIFICATE level (the delivered certificate is recomputed; the
    family is rolled back unless the fail set does not grow -- measured:
    a naive corner-hit re-anchor healed anchors_standard but tripped
    mutual_pairs_separated / lines_no_coincidence / delay_marks_clear):
      1. corridor nudge: a multi-segment (poly / wrap) route whose
         MIDDLE segment hugs an endpoint box closer than CLEARANCE has
         its bounding via corners moved along the segment normal away
         from the box by the deficit + 2px;
      2. corner-hit re-anchor: a 2-point line end whose arrival tip
         lands on the rounded corner arc of its target box is re-anchored
         onto standard anchors of the same box (joint both-end candidates
         when both ends are implicated).
    Safety pre-checks per family: no new crossing, no box press,
    attachment angles >= ANCHOR_MIN_DEG, A2 endpoint-body clean,
    endpoints only land on standard anchors / never move (anchor
    membership preserved by construction).  Routes without breaches are
    byte-for-byte untouched.  Deterministic: fixed order, fixed rules,
    no RNG."""
    from .routing import (dist_point_rect, seg_cross, sample_polyline,
                          ANCHOR_MIN_DEG)
    from .anchors import rounded_tip as _rtip, standard_anchors as _std
    nodes = v4.get("nodes") or {}
    edges = v4.get("edges") or ()
    if not nodes or not edges:
        return v4
    cl = float(cfg.clearance)
    _ch = float((v4.get("meta") or {}).get("cardH", 44))
    card_r = 14.0
    dense = {}
    for i, e in enumerate(edges):
        dense[i] = sample_polyline([tuple(p) for p in e["route"]["points"]],
                                   step=4.0)

    def _count_cross(pa, pb):
        c = 0
        for s1 in zip(pa[:-1], pa[1:]):
            for s2 in zip(pb[:-1], pb[1:]):
                if seg_cross(s1[0], s1[1], s2[0], s2[1]):
                    c += 1
        return c

    def _angle_ok(pts_, e_):
        for (end_idx, v) in ((0, e_["a"]), (len(pts_) - 1, e_["b"])):
            n = nodes.get(v)
            if not n:
                continue
            end = pts_[end_idx]
            via = pts_[1] if end_idx == 0 else pts_[-2]
            dx0, dy0 = via[0] - end[0], via[1] - end[1]
            Ln = math.hypot(dx0, dy0)
            if Ln <= 1e-6:
                return False
            on_x = (abs(abs(end[0] - n["x"]) - n["w"] / 2)
                    <= abs(abs(end[1] - n["y"]) - _ch / 2))
            tx, ty = (0.0, 1.0) if on_x else (1.0, 0.0)
            c = abs((dx0 / Ln) * tx + (dy0 / Ln) * ty)
            if math.degrees(math.acos(max(0.0, min(1.0, c)))) < ANCHOR_MIN_DEG - 1e-9:
                return False
        return True

    def _body_ok(pts_, e_):
        """A2 endpoint-body caliber on MIDDLE segments only (the
        departure / approach segments are the attachment; 3px-inset
        anchors make every exit cross the box face)."""
        q0, q1 = pts_[0], pts_[-1]
        for vv in (e_["a"], e_["b"]):
            p = nodes[vv]
            for k in range(1, len(pts_) - 2):
                sa, sb = pts_[k], pts_[k + 1]
                L = math.hypot(sb[0] - sa[0], sb[1] - sa[1])
                nn = max(2, int(L / 4.0) + 1)
                smp = [(sa[0] + (sb[0] - sa[0]) * t / nn,
                        sa[1] + (sb[1] - sa[1]) * t / nn)
                       for t in range(nn + 1)]
                smp = [q for q in smp
                       if math.hypot(q[0] - q0[0], q[1] - q0[1]) > 6.0
                       and math.hypot(q[0] - q1[0], q[1] - q1[1]) > 6.0]
                d = min((dist_point_rect(q[0], q[1], p["x"], p["y"],
                                         p["w"] / 2, _ch / 2)
                         for q in smp), default=1e9)
                if d < cl - 1e-6:
                    return False
        return True

    def _cross_ok(i_, trial_dense):
        before = sum(_count_cross(dense[i_], dense[j])
                     for j in dense if j != i_)
        after = sum(_count_cross(trial_dense, dense[j])
                    for j in dense if j != i_)
        return after <= before

    def _press_ok(trial_dense, e_):
        for q in trial_dense:
            for vv, p in nodes.items():
                if vv in (e_["a"], e_["b"]):
                    continue
                if dist_point_rect(q[0], q[1], p["x"], p["y"],
                                   p["w"] / 2, _ch / 2) <= 0:
                    return False
        return True

    _cert_budget = {"n": 0}
    _CERT_MAX = 8       # bounded runtime: beyond 8 certificate evaluations
                        # in one delivery the remaining families roll back

    def _gate_key(v4_):
        _cert_budget["n"] += 1
        if _cert_budget["n"] > _CERT_MAX:
            return (1, 999, frozenset(("__budget__",)))
        from .metrics import certificate_auto as _cert, scene_from_auto as _scene
        _c = _cert(_scene(v4_), graph_name="", graph=graph)
        _fails = frozenset(k for k, v in (_c.get("gates") or {}).items()
                           if v is False)
        return (1 if _c.get("grade") != "best" else 0, len(_fails), _fails)

    base_key = _gate_key(v4)

    def _family_accept():
        return _gate_key(v4) <= base_key

    # ---- family 1: corridor nudge ------------------------------------
    batch = []       # (route, old_points, old_via_or_None)
    nudged = 0
    for i, e in enumerate(edges):
        r = e["route"]
        if r.get("ctrl") is not None or r.get("ua_ends"):
            continue
        if r.get("kind") not in ("poly", "wrap"):
            continue            # vg needs a path_d regeneration
        corners = [list(q) for q in r["points"]]
        if len(corners) < 4:
            continue
        a, b = e["a"], e["b"]
        na, nb = nodes.get(a), nodes.get(b)
        if not na or not nb:
            continue
        q0, q1 = corners[0], corners[-1]
        breaches = []
        for k in range(1, len(corners) - 2):
            sa, sb = corners[k], corners[k + 1]
            L = math.hypot(sb[0] - sa[0], sb[1] - sa[1])
            if L <= 1e-6:
                continue
            nn = max(2, int(L / 4.0) + 1)
            pts = [(sa[0] + (sb[0] - sa[0]) * t / nn,
                    sa[1] + (sb[1] - sa[1]) * t / nn) for t in range(nn + 1)]
            pts = [q for q in pts
                   if math.hypot(q[0] - q0[0], q[1] - q0[1]) > 6.0
                   and math.hypot(q[0] - q1[0], q[1] - q1[1]) > 6.0]
            for v in (a, b):
                p = nodes[v]
                d = min((dist_point_rect(q[0], q[1], p["x"], p["y"],
                                         p["w"] / 2, _ch / 2)
                         for q in pts), default=1e9)
                if d < cl - 1e-6:
                    nx, ny = -(sb[1] - sa[1]) / L, (sb[0] - sa[0]) / L
                    mx, my = (sa[0] + sb[0]) / 2.0, (sa[1] + sb[1]) / 2.0
                    if nx * (p["x"] - mx) + ny * (p["y"] - my) > 0:
                        nx, ny = -nx, -ny     # point away from the box
                    breaches.append((k, nx, ny, cl + 2.0 - d))
        if not breaches:
            continue
        disp = {}
        for (k, nx, ny, dk) in breaches:
            for idx in (k, k + 1):
                disp[idx] = (disp.get(idx, (0.0, 0.0))[0] + nx * dk,
                             disp.get(idx, (0.0, 0.0))[1] + ny * dk)
        newc = [list(q) for q in corners]
        for idx, (ddx, ddy) in disp.items():
            newc[idx] = [newc[idx][0] + ddx, newc[idx][1] + ddy]
        trial_pts = [tuple(q) for q in newc]
        tdense = sample_polyline(trial_pts, step=4.0)
        if not _cross_ok(i, tdense) or not _press_ok(tdense, e) \
                or not _angle_ok(newc, e) or not _body_ok(newc, e):
            continue
        batch.append((r, [list(q) for q in r["points"]],
                      [list(q) for q in r["via"]] if r.get("via") else None))
        r["points"] = [list(q) for q in newc]
        if r.get("via"):
            r["via"] = [list(q) for q in newc]
        dense[i] = tdense
        nudged += 1
    if batch and not _family_accept():
        for (r_b, old_pts, old_via) in batch:
            r_b["points"] = old_pts
            if old_via is not None:
                r_b["via"] = old_via
        nudged -= len(batch)

    # ---- R0 anchor-allocation compatibility (v4 T3, owner ruling
    # 2026-12-17): family 2's corner-hit re-anchor must not manufacture
    # same-side cap/spacing violations that family 3 would have to
    # repair (measured: i12/i15 N05/N01 W 10.5px rows from an unfiltered
    # re-anchor).  Candidate anchors that would violate R0 are skipped;
    # mutual-pair unit caliber: a pair's same-side endpoints are ONE
    # unit, the intra-pair rail track gap is exempt.
    _r0f_pairs = set()
    _r0f_dirset = {(e2["a"], e2["b"]) for e2 in edges}
    for e2 in edges:
        _k = (min(e2["a"], e2["b"]), max(e2["a"], e2["b"]))
        if _k[0] != _k[1] and _k in _r0f_dirset \
                and (_k[1], _k[0]) in _r0f_dirset:
            _r0f_pairs.add(_k)

    def _r0f_unit(i_):
        e2 = edges[i_]
        _k = (min(e2["a"], e2["b"]), max(e2["a"], e2["b"]))
        return _k if _k in _r0f_pairs else ("solo", i_)

    def _r0f_classify(p_, n_):
        dx = abs(abs(p_[0] - n_["x"]) - n_["w"] / 2.0)
        dy = abs(abs(p_[1] - n_["y"]) - _ch / 2.0)
        if dx <= dy:
            return ("E" if p_[0] >= n_["x"] else "W"), \
                p_[1] - n_["y"]
        return ("S" if p_[1] >= n_["y"] else "N"), p_[0] - n_["x"]

    def _r0f_scan(skip=None):
        occ = {}
        for j_, e3 in enumerate(edges):
            p3 = e3["route"]["points"]
            for e_3, vv in ((0, e3["a"]), (1, e3["b"])):
                if skip is not None and (j_, e_3) == skip:
                    continue
                n_ = nodes.get(vv)
                if n_ is None:
                    continue
                q4 = p3[0] if e_3 == 0 else p3[-1]
                s_, t_ = _r0f_classify(q4, n_)
                occ.setdefault((vv, s_), []).append((t_, j_))
        return occ

    def _r0f_free(q_, v_, i_self, end_self):
        """Would re-anchoring edge i_self's end to q_ keep R0 on (v_)?"""
        n_ = nodes[v_]
        s_, t_ = _r0f_classify(q_, n_)
        occ = _r0f_scan(skip=(i_self, end_self))
        lst = occ.get((v_, s_), [])
        units = set(_r0f_unit(j_) for _t, j_ in lst)
        pk = _r0f_unit(i_self)
        if pk in units:
            if len(units) > 4:
                return False
        elif len(units) >= 4:
            return False
        for _t, j_ in lst:
            if _r0f_unit(j_) == pk:
                continue  # intra-pair rail track gap: exempt
            if abs(t_ - _t) < 12.0 - 1e-9:
                return False
        return True

    # ---- family 2: corner-hit re-anchor -------------------------------
    _occ = []
    for j, e2 in enumerate(edges):
        p2 = e2["route"]["points"]
        _occ.append((tuple(p2[0]), j, 0))
        _occ.append((tuple(p2[-1]), j, 1))

    def _corner_hit(end, via, n):
        hw, hh = n["w"] / 2.0, _ch / 2.0
        tip = _rtip(via, end, n["x"], n["y"], hw, hh, card_r)
        dx, dy = abs(tip[0] - n["x"]), abs(tip[1] - n["y"])
        if not (dx > hw - card_r and dy > hh - card_r
                and dist_point_rect(tip[0], tip[1], n["x"], n["y"],
                                    hw, hh) <= 0.5):
            return False
        ccx = n["x"] + (hw - card_r) * (1.0 if tip[0] >= n["x"] else -1.0)
        ccy = n["y"] + (hh - card_r) * (1.0 if tip[1] >= n["y"] else -1.0)
        return math.hypot(tip[0] - ccx, tip[1] - ccy) <= card_r + 0.5

    batch2 = []
    for i, e in enumerate(edges):
        r = e["route"]
        if r.get("ctrl") is not None or r.get("kind") not in ("line", None):
            continue
        pts = [list(q) for q in r["points"]]
        if len(pts) != 2:
            continue
        ends = [(0, e["a"]), (1, e["b"])]
        if not all(nodes.get(vv) for (_ei, vv) in ends):
            continue
        hits = [(ei, vv) for (ei, vv) in ends
                if _corner_hit(pts[ei], pts[1 - ei], nodes[vv])]
        if not hits:
            continue
        dense_i0 = dense[i]
        cand_map = {}
        for (end_idx, v) in hits:
            n = nodes[v]
            hw, hh = n["w"] / 2.0, _ch / 2.0
            lst = [(pts[end_idx][0], pts[end_idx][1])]
            for (aid, ax, ay) in _std(n["x"], n["y"], hw, hh):
                if aid in ("ne", "se", "sw", "nw"):
                    continue
                if any(abs(ax - o[0]) < 1.0 and abs(ay - o[1]) < 1.0
                       for (o, jj, ee) in _occ
                       if not (jj == i and ee == end_idx)):
                    continue
                if len(nodes) >= 10 and \
                        not _r0f_free((ax, ay), v, i, end_idx):
                    # R0 filter: the re-anchor must not manufacture a
                    # same-side cap/spacing violation (ruling 2026-12-17)
                    continue
                lst.append((ax, ay))
            lst.sort(key=lambda q: math.hypot(q[0] - pts[end_idx][0],
                                              q[1] - pts[end_idx][1]))
            cand_map[end_idx] = lst[:5]
        trials = []
        if len(cand_map) == 2:
            for q in cand_map[1][1:]:
                trials.append({1: q})
            for q in cand_map[0][1:]:
                trials.append({0: q})
            for bq in cand_map[1][1:4]:
                for aq in cand_map[0][1:4]:
                    trials.append({0: aq, 1: bq})
        else:
            (end_idx, _v) = hits[0]
            for q in cand_map[end_idx][1:]:
                trials.append({end_idx: q})
        for moves in trials:
            trial_pts = [list(q) for q in pts]
            for end_idx, q in moves.items():
                trial_pts[end_idx] = [q[0], q[1]]
            if any(_corner_hit(trial_pts[ei], trial_pts[1 - ei], nodes[vv])
                   for (ei, vv) in ends):
                continue
            tdense = sample_polyline([tuple(q) for q in trial_pts], step=4.0)
            if not _cross_ok(i, tdense) or not _press_ok(tdense, e) \
                    or not _angle_ok(trial_pts, e) or not _body_ok(trial_pts, e):
                continue
            batch2.append((r, [list(q) for q in r["points"]]))
            r["points"] = [list(q) for q in trial_pts]
            dense[i] = tdense
            for k2, (o, jj, ee) in enumerate(_occ):
                if jj == i:
                    _occ[k2] = (tuple(trial_pts[ee]), jj, ee)
            nudged += 1
            break
    if batch2 and not _family_accept():
        for (r_b, old_pts) in batch2:
            r_b["points"] = old_pts
        nudged -= len(batch2)

    # ---- family 3: R0 anchor-allocation reseat (v4 T3, owner ruling
    # 2026-12-17) ------------------------------------------------------
    # the corridor nudge / corner-hit re-anchor can move an endpoint into
    # an R0-violating same-side allocation (measured: growth-burden-10
    # word W 9.5px after a corner-hit re-anchor); the same 2px ladder
    # runs here with the per-move trial checks and the family-level
    # certificate acceptance (fail set must not grow).  Mutual-pair unit
    # caliber: a pair's same-side endpoints are ONE unit and the
    # intra-pair rail track gap is exempt (ruling 2026-12-17 (1)).
    _r0_pairs = set()
    _r0_dirset = {(e2["a"], e2["b"]) for e2 in edges}
    for e2 in edges:
        _k = (min(e2["a"], e2["b"]), max(e2["a"], e2["b"]))
        if _k[0] != _k[1] and _k in _r0_dirset \
                and (_k[1], _k[0]) in _r0_dirset:
            _r0_pairs.add(_k)

    def _r0_unit(i_):
        e2 = edges[i_]
        _k = (min(e2["a"], e2["b"]), max(e2["a"], e2["b"]))
        return _k if _k in _r0_pairs else ("solo", i_)

    def _r0_side_of(p_, n_):
        dx = abs(abs(p_[0] - n_["x"]) - n_["w"] / 2.0)
        dy = abs(abs(p_[1] - n_["y"]) - _ch / 2.0)
        if dx <= dy:
            return "E" if p_[0] >= n_["x"] else "W"
        return "S" if p_[1] >= n_["y"] else "N"

    def _r0_scan():
        occ = {}
        for i_, e2 in enumerate(edges):
            p2 = e2["route"]["points"]
            for end_, vv in ((0, e2["a"]), (1, e2["b"])):
                n_ = nodes.get(vv)
                if n_ is None:
                    continue
                p_ = p2[0] if end_ == 0 else p2[-1]
                s_ = _r0_side_of(p_, n_)
                t_ = (p_[0] - n_["x"]) if s_ in ("N", "S") \
                    else (p_[1] - n_["y"])
                occ.setdefault((vv, s_), []).append((t_, i_, end_))
        return occ

    def _r0_violations(occ):
        out_ = []
        for (vv, s_) in sorted(occ):
            lst = sorted(occ[(vv, s_)])
            units_ = []
            for t_, i_, _e in lst:
                u_ = _r0_unit(i_)
                if u_ not in units_:
                    units_.append(u_)
            if len(units_) > 4:
                for u_ in units_[4:]:
                    for t_, i_, e_ in lst:
                        if _r0_unit(i_) == u_:
                            out_.append(("cap", vv, s_, i_, e_))
            for (t1, i1, e1), (t2, i2, e2) in zip(lst, lst[1:]):
                if abs(t2 - t1) < 12.0 - 1e-9:
                    u1, u2 = _r0_unit(i1), _r0_unit(i2)
                    if i1 != i2 and u1 == u2 and u1 in _r0_pairs:
                        continue  # intra-pair rail track gap: exempt
                    give = (i2, e2) if (i2, e2) > (i1, e1) else (i1, e1)
                    out_.append(("spacing", vv, s_, give[0], give[1]))
        return out_

    batch3 = []
    for _sweep in range(6):
        # golden-safe scope: n < 10 keeps the frozen golden-8 caliber
        _sp = [v for v in _r0_violations(_r0_scan())
               if v[0] == "spacing"] if len(nodes) >= 10 else []
        if not _sp:
            break
        _kind, vv, s_, gi, ge = _sp[0]
        r3 = edges[gi]["route"]
        if r3.get("ctrl") is not None \
                or r3.get("kind") not in ("line", None):
            break  # family 3 moves straight 2-point ends only
        pts3 = r3["points"]
        if len(pts3) != 2:
            break
        p3 = pts3[ge]
        n3 = nodes[vv]
        t3 = (p3[0] - n3["x"]) if s_ in ("N", "S") else (p3[1] - n3["y"])
        lim_ = (n3["w"] if s_ in ("N", "S") else _ch) / 2.0 - 3.0
        occ3 = _r0_scan()
        others3 = [(t_, i_, e_) for (t_, i_, e_) in occ3.get((vv, s_), [])
                   if not (i_ == gi and e_ == ge)]
        units3 = []
        for t_, i_, _e in others3:
            u_ = _r0_unit(i_)
            if u_ not in units3:
                units3.append(u_)
        own_u = _r0_unit(gi)
        if own_u in units3:
            if len(units3) > 4:
                break  # cap: same-side ladder cannot fix, honest report row
        elif len(units3) >= 4:
            break
        moved3 = False
        for dt3 in sorted(range(-int(lim_), int(lim_) + 1, 2),
                          key=lambda d_: (abs(d_ - t3), d_)):
            tt = float(dt3)
            if abs(tt - t3) < 1e-9:
                continue
            if any(abs(tt - t_) < 12.0 - 1e-9
                   for t_, i_, _e in others3
                   if _r0_unit(i_) != own_u):
                continue
            if s_ in ("N", "S"):
                q3 = [n3["x"] + tt,
                      n3["y"] - _ch / 2.0 if s_ == "N"
                      else n3["y"] + _ch / 2.0]
            else:
                q3 = [n3["x"] - n3["w"] / 2.0 if s_ == "W"
                      else n3["x"] + n3["w"] / 2.0, n3["y"] + tt]
            trial3 = [list(q) for q in pts3]
            trial3[ge] = [q3[0], q3[1]]
            tdense3 = sample_polyline([tuple(q) for q in trial3], step=4.0)
            if not _cross_ok(gi, tdense3) \
                    or not _press_ok(tdense3, edges[gi]) \
                    or not _angle_ok(trial3, edges[gi]) \
                    or not _body_ok(trial3, edges[gi]):
                continue
            batch3.append((gi, r3, [list(q) for q in pts3]))
            r3["points"] = trial3
            dense[gi] = tdense3
            moved3 = True
            break
        if not moved3:
            break  # honest: the violation stays in the report row
    if batch3:
        if not _family_accept():
            for (gi, r_b, old_pts) in batch3:
                r_b["points"] = old_pts
            for gi, _r, _o in batch3:
                dense[gi] = sample_polyline(
                    [tuple(q) for q in edges[gi]["route"]["points"]],
                    step=4.0)
        else:
            nudged += len(batch3)
    if nudged:
        v4.setdefault("meta", {})["final_delivery_repair"] = {
            "nudged": nudged,
            "note": "corridor coordination + corner-hit re-anchor on the "
                    "final delivery; candidate comparisons measured the "
                    "un-nudged routes; certificate fail set verified "
                    "non-growing"}
    return v4


def _v4_detour_worst(v4):
    """Worst routed-detour ratio on DELIVERED coordinates (same caliber
    as the trial measure: polyline length / direct endpoint distance)."""
    worst = 1.0
    for _e in v4.get("edges", ()):
        _pts = _e["route"]["points"]
        _seg = sum(math.dist(_pts[i], _pts[i + 1])
                   for i in range(len(_pts) - 1))
        _d = math.dist(_pts[0], _pts[-1])
        if _d > 1e-9 and _seg / _d > worst:
            worst = _seg / _d
    return worst


def _ring_feedback_delivery(graph, cfg, linestyle, manual, v4, rots):
    """Delivery-faithful detour-feedback selection (fix 4 adoption): the
    top-K trial-ranked rotations are each pushed through the FULL
    pipeline (anchor presets / snap / rails / delay marks / repair
    chain), and the delivered result wins only if it is strictly better
    than the rot-0 incumbent on (certificate guard tuple, worst detour) --
    the guard tuple leads with the geometry-report fail count, so a
    candidate that regresses ANY delivered gate can never be adopted,
    and on an exact tie the incumbent (historical bytes) stays."""
    from .candidate_pipeline import _cert_guard as _cg
    best_v4 = v4
    best_key = (_cg(v4, cfg)[0], round(_v4_detour_worst(v4), 4))
    adopted = None
    _t3 = _NUDGE_CTX.set(False)
    try:
        for _rot in rots:
            _t1 = _RING_ROT_CTX.set(_rot)
            _t2 = _RING_LADDER_CTX.set(False)
            try:
                _v4 = _layout_pipeline(graph, cfg, linestyle, manual)
            except Exception:
                continue        # a candidate that cannot deliver is skipped
            finally:
                _RING_ROT_CTX.reset(_t1)
                _RING_LADDER_CTX.reset(_t2)
            _key = (_cg(_v4, cfg)[0], round(_v4_detour_worst(_v4), 4))
            if _key < best_key:
                best_v4, best_key, adopted = _v4, _key, _rot
    finally:
        _NUDGE_CTX.reset(_t3)
    # the winner is repaired exactly once, here (post-selection)
    best_v4 = _nudge_v4_body(best_v4, cfg, graph)
    if adopted is not None:
        best_v4.setdefault("meta", {})[
            "placement_penalty_feedback"] = {
                "trigger": "ring detour above %.1fx at rot 0 (post-routing "
                           "measure; feedback = rotation ladder, delivered "
                           "certificate decides)" % RING_DETOUR_TRIGGER,
                "adopted_rot_deg": adopted,
                "evaluated": list(rots),
                "detour_worst_before": round(_v4_detour_worst(v4), 4),
                "detour_worst_after": round(_v4_detour_worst(best_v4), 4),
            }
    return best_v4


# ---- n>10 multi-candidate placement portfolio (stdraw20 P0 port) ----
# Domain gates: only the layered fallback path, n>10 (the n<=10 domain is
# already at the human level; its 24px column-snap gate would reject
# graphviz candidates quantized to the 8px grid -- measured on stdraw20:
# B2 random-n10 regularity 0.50 < 0.60), and up to the engine's declared
# capability ceiling n<=20 (docs/validation-tiers.md): above it the gate
# skips honestly instead of claiming capability.
PORTFOLIO_MIN_N = 10
PORTFOLIO_MAX_N = 20


def _portfolio_delivery(graph, cfg, linestyle, manual, v4, cand):
    """Cheap quick-score filters a finalist; the full delivery pipeline's
    certificate guard tuple decides.

    ENGINEERING INVARIANT (stdraw20 campaign, measured): the quick-score
    is a FINALIST FILTER ONLY and never decides adoption across families
    -- sweep-hybrid won the cheap score on 4 graphs and delivered WORSE
    final grades (groundwater best->uncertified, healthcare cb->c) because
    each family's routes interact differently with the downstream repair
    chain.  Here the adoption guard is candidate_pipeline._cert_guard on
    the DELIVERED pipeline output (certificate-caliber tuple led by the
    geometry-report fail count): a challenger is adopted only on STRICT
    improvement; an exact tie keeps the layered delivery (byte-stable for
    every currently-winning layered graph).

    P2 HARD CONSTRAINT (owner ruling 2026-12-15): strict tuple improvement
    alone is NOT sufficient -- the challenger's DELIVERED visual crossings
    (guard component 5) must STRICTLY DECREASE; a tie or an increase keeps
    the layered delivery no matter how the remaining components compare
    (candidate_pipeline.vc_strictly_falls).  The lexicographic tuple alone
    allowed trading more crossings for better geometry gates, which the
    owner visually rejected on the real corpus (climate-policy 5->18,
    education-quality 1->4, healthcare-capacity 0->9 crossings).

    Cost gate (stdraw20 measured): when the cheap winner is the layered
    baseline AND the graph declares no loops (no loop-arc arm on layered
    positions), the finalist evaluation is skipped entirely -- the stable
    majority pays nothing.  A challenger winning the cheap score OR any
    declared loop pays the evaluation.  M1-A generator-gap arm (stdraw20):
    a DENSE graph (E/N >= 1.6) whose layered incumbent already breaches
    the crossing band on the cheap score (router pairs > 2) also pays it
    -- cheap scores are not comparable across families, so a dense
    incumbent in breach gets a delivered-canvas verdict.  meta["portfolio"]
    ["arm"] records which rule armed or skipped the evaluation.

    Cache hygiene (stdraw20 measured: stale visibility caches collapsed a
    25-point detour to a 5-point pressing shortcut): route caches are
    reset before the quick-score batch; each finalist replay resets them
    again at pipeline entry (see _layout_pipeline).

    Honest fallback: when every generator fails or no challenger strictly
    improves, the layered delivery is kept and the meta["portfolio"]
    record states who won and why.  No-op (returns v4 unchanged) for
    manual layouts, template engines, hinted graphs (the challenger
    generators are hint-blind; the layered path keeps user-hint
    authority), and outside the (10, 20] domain gate.
    """
    if manual is not None:
        return v4
    # family rule table (v4 plan section 2): when the R1/R2 slot adopted
    # the delivery in-chain, the portfolio must not flip the family -- the
    # rule-table state anchoring keys the regression on the delivered
    # family.  Recorded honestly, no silent skip.  NOTE: this check must
    # precede the engine whitelist below -- a family-adopted delivery's
    # engine is flowgrid-construct / axialweb-construct, which the
    # whitelist alone would silently reject without any record.
    if ((v4.get("meta") or {}).get("family_rule") or {}).get("adopted"):
        v4.setdefault("meta", {})["portfolio"] = {
            "portfolio_winner": "family-rule",
            "adopted": False,
            "n_nodes": len(list(graph.node_ids())),
            "arm": "family-rule-skip",
            "quick_trace": [],
            "finalists": {},
            "candidate_errors": {},
            "reason": ("family rule table adopted the delivery in-chain; "
                       "rule-table state anchoring keeps the family "
                       "delivery (v4 plan section 2)"),
        }
        return v4
    nodes = sorted(graph.node_ids())
    n = len(nodes)
    if not (PORTFOLIO_MIN_N < n <= PORTFOLIO_MAX_N):
        return v4
    if cand.get("engine") not in ("cp-sat", "construct"):
        return v4
    if (getattr(cfg, "hints_main", None) or getattr(cfg, "hints_main_nodes", None)
            or getattr(cfg, "hints_pairs", None)):
        return v4
    nodes = sorted(graph.node_ids())
    widths, card_h = cand["widths"], cand["card_h"]
    edges = list((e.a, e.b) for e in graph.edges)

    # ---- candidate generation (each failure skips that candidate and is
    # RECORDED -- a silent drop would hide nondeterministic behavior) ----
    cands = []
    _errors = {}
    try:
        from . import candidate_layouts as _cl
    except Exception:
        _cl = None
        _errors["candidate_layouts"] = "import failed"
    if _cl is not None:
        sizes = {v: (widths[v], card_h) for v in nodes}
        for _prog, _tag in (("dot", "graphviz-dot"), ("neato", "graphviz-neato")):
            try:
                _c = _cl.graphviz_candidate(graph, nodes, sizes, cfg, _prog)
            except Exception as _exc:
                _c = None
                _errors[_tag] = "%s: %s" % (type(_exc).__name__, str(_exc)[:120])
                if os.environ.get("STDRAW_PORTFOLIO_DEBUG"):
                    print("[portfolio] %s generation failed: %s: %s"
                          % (_tag, type(_exc).__name__, _exc),
                          file=sys.stderr)
            if _c:
                cands.append(dict(_c, name=_tag))
            else:
                _errors.setdefault(_tag, "generator returned None")
                if os.environ.get("STDRAW_PORTFOLIO_DEBUG"):
                    print("[portfolio] %s candidate unavailable" % _tag,
                          file=sys.stderr)
        try:
            _c = _cl.topology_candidate(graph, nodes, widths, cfg, card_h)
        except Exception as _exc:
            _c = None
            _errors["topology"] = "%s: %s" % (type(_exc).__name__,
                                              str(_exc)[:120])
        if _c:
            cands.append(dict(_c, name="topology"))
        else:
            _errors.setdefault("topology", "generator returned None")
        try:
            _c = _cl.stress_candidate(graph, nodes, widths, cfg)
        except Exception as _exc:
            _c = None
            _errors["stress"] = "%s: %s" % (type(_exc).__name__,
                                            str(_exc)[:120])
        if _c:
            cands.append(dict(_c, name="stress"))
        else:
            _errors.setdefault("stress", "generator returned None")
        # round-2 placement modes as portfolio entrants (P2 caliber): the
        # flow-grid (main-chain row) and axial-web (founder-fixture
        # line-first) constructions -- each already hard-gate trialed; the
        # delivered certificate replays decide adoption (visual crossings
        # must strictly fall).
        for _mod, _tag in (("flowgridlayout", "flow-grid"),
                           ("axialweblayout", "axial-web")):
            try:
                import importlib as _imp
                _pc = getattr(_imp.import_module("stdraw." + _mod),
                              "portfolio_candidate")(graph, nodes, widths,
                                                     cfg, card_h)
            except Exception as _exc:
                _pc = None
                _errors[_tag] = "%s: %s" % (type(_exc).__name__,
                                            str(_exc)[:120])
            if _pc:
                cands.append(dict(_pc, name=_tag))
            else:
                _errors.setdefault(_tag, "generator returned None")
        try:
            _mlist = _cl.maneuver_candidates(graph, nodes, widths, cfg,
                                             card_h)
        except Exception as _exc:
            _mlist = []
            _errors["maneuver"] = "%s: %s" % (type(_exc).__name__,
                                              str(_exc)[:120])
        # top-k emission (review round-1 item 1a): each ranked construction
        # is a separate portfolio candidate -- cheap construction-layer
        # scores cannot rank constructions against DELIVERED anchor routing,
        # so the certificate replays decide which one can actually deliver
        # its 0-crossing construction (MANEUVER_TOP_K caps the cost).
        for _mi, _mc in enumerate(_mlist):
            cands.append(dict(_mc, name="maneuver-%d" % _mi))
        if not _mlist:
            _errors.setdefault("maneuver", "generator returned None")
    if not cands:
        v4.setdefault("meta", {})["portfolio"] = {
            "portfolio_winner": "layered", "adopted": False,
            "n_nodes": n,
            "candidate_errors": _errors,
            "reason": "no challenger candidate generated",
        }
        return v4

    # ---- cheap quick-score (finalist filter ONLY -- see invariant) ----
    _reset_route_caches()

    def _quick_score(px, py):
        _r = Router({v: (px[v], py[v], widths[v], card_h) for v in nodes},
                    edges, cfg.clearance, cfg.pitch)
        _rt = _r.route_all()
        _press = sum(1 for _i in _rt.values() if _i.get("press"))
        _clr = sum(1 for _i in _rt.values()
                   if _i.get("min_clear") is not None
                   and _i["min_clear"] < cfg.clearance - 1e-6)
        # stdraw's final_crossing_pairs returns the pair COUNT (int),
        # unlike the stdraw20 list-returning variant.
        return (_press, _clr, _r.final_crossing_pairs(_rt))

    _scored = []
    _trace = []
    _lay_xy = (cand["pos"], cand["y"])
    try:
        _sc = _quick_score(_lay_xy[0], _lay_xy[1])
        _scored.append((_sc, "layered", None))
        _trace.append("layered=(p%d,c%d,x%d)" % _sc)
    except Exception:
        _sc = None
    _best_name, _best_c = None, None
    for _c in cands:
        try:
            _sc2 = _quick_score(_c["pos"], _c["y"])
        except Exception as _exc:
            _errors[_c["name"]] = "quick-score %s: %s" % (
                type(_exc).__name__, str(_exc)[:120])
            if os.environ.get("STDRAW_PORTFOLIO_DEBUG"):
                print("[portfolio] %s quick-score failed: %s: %s"
                      % (_c["name"], type(_exc).__name__, _exc),
                      file=sys.stderr)
            continue
        _trace.append("%s=(p%d,c%d,x%d)"
                      % (_c["name"], _sc2[0], _sc2[1], _sc2[2]))
        _scored.append((_sc2, _c["name"], _c))
        if _best_c is None or _sc2 < min(s for s, nm, _ in _scored
                                         if nm == _best_name):
            _best_name, _best_c = _c["name"], _c
    # ---- evaluation arms (stdraw20 cost gate + M1-A generator-gap arm) ----
    # The best cheap challenger is kept even when the layered baseline won
    # the cheap score: the arms below may still arm its evaluation, because
    # cheap scores are NOT comparable across families (see the invariant).
    _chal = _best_c
    _lay_sc = min((s for s, nm, _ in _scored if nm == "layered"), default=None)
    _chal_sc = (min(s for s, nm, _ in _scored if nm == _best_name)
                if _best_name is not None else None)
    _chal_won_cheap = (_lay_sc is not None and _chal_sc is not None
                       and _chal_sc < _lay_sc)
    _has_loops = bool(getattr(graph, "loops", None))
    # M1-A generator-gap arm: on a DENSE graph (E/N >= 1.6, the corpus
    # dense definition) whose layered incumbent ALREADY breaches the
    # crossing band on the cheap real-geometry score (router pairs > 2),
    # the placement vocabulary itself is the suspect -- force the
    # full-pipeline finalist evaluation so the delivered canvas decides.
    # The cheap pairs value is already computed above: no extra route.
    _dense_profile = bool(nodes) and len(edges) / float(len(nodes)) >= 1.6
    _lay_pairs = _lay_sc[2] if _lay_sc is not None else None
    _dense_breach = bool(_dense_profile and _lay_pairs is not None
                         and _lay_pairs > 2)
    _eval_needed = _chal_won_cheap or _has_loops or _dense_breach
    if _chal_won_cheap:
        _arm = "challenger-won-cheap"
    elif _has_loops:
        _arm = "declared-loops"
    elif _dense_breach:
        _arm = "dense-cheap-breach"
    else:
        _arm = "cost-gate-skip"

    from .candidate_pipeline import _cert_guard as _cg
    from .candidate_pipeline import _bbox as _cp_bbox
    from .candidate_pipeline import vc_strictly_falls as _vc_falls

    _lay_guard = _cg(v4, cfg)[0]
    _winner_v4 = None
    _winner_name = None
    _finalists = {"layered": list(_lay_guard)}
    _reason = None

    if _eval_needed and _chal is not None:
        # evaluation set (deterministic): the WHOLE maneuver family when the
        # best challenger is one of its constructions (top-k emission,
        # review round-1 item 1a -- the cheap score cannot rank constructions
        # against delivered anchor routing, so each emitted construction pays
        # the full-pipeline replay and the delivered certificate picks),
        # else the best challenger only (unchanged cost for the other arms).
        if _chal["name"].startswith("maneuver"):
            _eval_set = [_c for _c in cands
                         if _c["name"].startswith("maneuver")]
        else:
            _eval_set = [_chal]
        _best_g = None
        for _ec in _eval_set:
            _manual = {
                "nodes": {v: {"x": int(_ec["pos"][v]), "y": int(_ec["y"][v])}
                          for v in nodes},
                "viewBox": _cp_bbox({v: (_ec["pos"][v], _ec["y"][v])
                                     for v in nodes},
                                    widths, card_h, cfg.margin),
                "source": "portfolio/%s" % _ec["name"],
            }
            _t_nudge = _NUDGE_CTX.set(False)
            try:
                _reset_route_caches()
                _v4c = _layout_pipeline(graph, cfg, linestyle, manual=_manual)
            except Exception as _exc:
                _reason = ("challenger %s delivery failed: %s"
                           % (_ec["name"], type(_exc).__name__))
                _v4c = None
            finally:
                _NUDGE_CTX.reset(_t_nudge)
            if _v4c is None:
                continue
            try:
                _g = _cg(_v4c, cfg)[0]
            except Exception:
                continue
            _finalists[_ec["name"]] = list(_g)
            if (_g < _lay_guard and _vc_falls(_g, _lay_guard)
                    and (_best_g is None or _g < _best_g)):
                _winner_v4, _winner_name, _best_g = _v4c, _ec["name"], _g
        if _winner_v4 is not None:
            _reason = ("strict improvement on the delivered certificate "
                       "guard tuple with visual crossings strictly "
                       "decreased (%s won; %d challenger(s) evaluated)"
                       % (_winner_name, len(_eval_set)))
        elif _eval_set:
            # honest non-adoption bookkeeping: distinguish a P2 tie (the
            # tuple improved but vc did not strictly fall) from a plain
            # tie-or-worse; the delivered vc vs the planar target is
            # recorded in the meta below (review round-1 item 2).
            _improved = [nm for nm, g in _finalists.items()
                         if nm != "layered" and list(g) < list(_lay_guard)]
            if _improved:
                _reason = ("guard tuple improved but visual crossings "
                           "did not strictly decrease (P2 caliber, "
                           "owner ruling 2026-12-15); layered kept")
            else:
                _reason = ("tie or worse on the delivered certificate "
                           "guard tuple; layered kept")
    elif _eval_needed:
        _reason = ("evaluation armed (%s) but no challenger candidate "
                   "exists" % _arm)
    else:
        _reason = ("cost gate: layered won the quick score, no loop arcs "
                   "arm, not a dense cheap breach")

    _target = _winner_v4 if _winner_v4 is not None else v4
    _has_maneuver = any(_c["name"].startswith("maneuver") for _c in cands)
    _final_vc = (_finalists[_winner_name][5] if _winner_name is not None
                 else _lay_guard[5])
    _target.setdefault("meta", {})["portfolio"] = {
        "portfolio_winner": _winner_name or "layered",
        "adopted": _winner_v4 is not None,
        "n_nodes": n,
        "arm": _arm,
        "quick_trace": list(_trace),
        "finalists": _finalists,
        "candidate_errors": _errors,
        "reason": _reason or "no challenger strictly improved the layered "
                             "delivery",
        # delivery record vs the held-out planar target (docs/maneuver-
        # grammar.md §6; review round-1 item 2): delivery records must
        # state met/unmet against the stated target -- never an
        # unqualified "adopted".  Present only when the maneuver arm
        # entered (planarity signature held), since the target is the
        # planar lower bound of that signature.
        **({"delivered_visual_crossings": int(_final_vc),
            "target_vc": 0,
            "target_met": bool(int(_final_vc) == 0)}
           if _has_maneuver else {}),
    }
    return _target


# Owner ruling 2026-12-07 (alignment hard rule, card scope addendum): node
# placement aligns to shared rows / columns so the figure shows a readable
# row/column structure -- eaves share a y, pillars share an x.  Two centres
# within this tolerance of a shared coordinate are one row / column; the
# snap keeps the placement's own non-overlap constraints (min-gap on the
# separating axis) and reverts the cluster otherwise.  Conservative by
# design: it only fires on NEAR-aligned coordinates, so registered band
# ratios / ring polygons stay byte-for-byte untouched.
ALIGN_SNAP_TOL = 8.0


def align_rows_columns(nodes, pos, y, widths, card_h, cfg, deg0=()):
    """Snap near-aligned node centres onto shared rows (same y) and columns
    (same x).  Auto path only; deterministic; constraint-guarded.

    Returns (pos, y, report); report is None when nothing moved (callers
    keep the meta key out so untouched figures stay byte-identical).
    """
    move = [v for v in nodes if v not in set(deg0)]
    if len(move) < 2:
        return pos, y, None

    def _pairs_clean(nx, ny):
        vs = list(nodes)
        for i in range(len(vs)):
            for j in range(i + 1, len(vs)):
                a, b = vs[i], vs[j]
                dx = abs(nx[a] - nx[b])
                dy = abs(ny[a] - ny[b])
                if dx < (widths[a] + widths[b]) / 2.0 + cfg.min_gap \
                        and dy < card_h + cfg.min_gap:
                    return False
        return True

    report = {"rows": [], "cols": [], "tol": ALIGN_SNAP_TOL}
    ny = dict(y)
    nx = dict(pos)
    # rows: cluster the y coordinates (single-linkage chain, span <= tol)
    order = sorted(move, key=lambda v: (y[v], v))
    cl = [order[0]]
    chains = []
    for v in order[1:]:
        if y[v] - max(y[u] for u in cl) <= ALIGN_SNAP_TOL \
                and y[v] - min(y[u] for u in cl) <= ALIGN_SNAP_TOL:
            cl.append(v)
        else:
            chains.append(cl)
            cl = [v]
    chains.append(cl)
    for cl in chains:
        if len(cl) < 2:
            continue
        vals = sorted(y[v] for v in cl)
        target = vals[len(vals) // 2]
        if all(abs(ny[v] - target) <= 1e-9 for v in cl):
            continue
        trial = dict(ny)
        for v in cl:
            trial[v] = target
        if _pairs_clean(nx, trial):
            ny = trial
            report["rows"].append(sorted(cl))
        else:
            report.setdefault("rows_blocked", []).append(sorted(cl))
    # columns: same on x
    order = sorted(move, key=lambda v: (pos[v], v))
    cl = [order[0]]
    chains = [cl]
    for v in order[1:]:
        if pos[v] - max(pos[u] for u in chains[-1]) <= ALIGN_SNAP_TOL \
                and pos[v] - min(pos[u] for u in chains[-1]) <= ALIGN_SNAP_TOL:
            chains[-1].append(v)
        else:
            chains.append([v])
    for cl in chains:
        if len(cl) < 2:
            continue
        vals = sorted(pos[v] for v in cl)
        target = vals[len(vals) // 2]
        if all(abs(nx[v] - target) <= 1e-9 for v in cl):
            continue
        trial = dict(nx)
        for v in cl:
            trial[v] = target
        if _pairs_clean(trial, ny):
            nx = trial
            report["cols"].append(sorted(cl))
        else:
            report.setdefault("cols_blocked", []).append(sorted(cl))
    if not report["rows"] and not report["cols"] \
            and not report.get("rows_blocked") and not report.get("cols_blocked"):
        return pos, y, None
    return nx, ny, report


def _visual_arc_repair_v4(v4, cfg):
    """Fan blind-spot arc repair on the delivered v4 geometry.

    Runs after _nudge_v4_body so that the nudge family's own candidate
    trials keep seeing the pre-repair geometry (byte-identical on every
    other figure).  Trigger: an ARC edge whose delivered polyline
    strictly crosses a fan sibling (shared endpoint node) -- invisible to
    final_crossing_pairs (shared-endpoint exemption) but counted by the
    certificate visual_crossings_zero hard gate.  Clean figures are a
    no-op (no route dict rebuild beyond the cheap scan).
    """
    from .routing import Router
    nodes = v4.get("nodes") or {}
    edges = v4.get("edges") or []
    if not nodes or not edges:
        return v4
    ch = float((v4.get("meta") or {}).get("cardH", 44))
    nodes_px = {v: (n["x"], n["y"], n["w"], ch) for v, n in nodes.items()}
    epairs = [(e["a"], e["b"]) for e in edges]
    router = Router(nodes_px, epairs, cfg.clearance, cfg.pitch)
    routes = {}
    for i, e in enumerate(edges):
        rt = e.get("route") or {}
        pts = [[float(p[0]), float(p[1])] for p in rt.get("points") or []]
        if not pts:
            continue
        info = {"kind": rt.get("kind"), "points": pts, "press": 0,
                "min_clear": None, "cross": 0, "cross_edges": 0,
                "ang_a": 90.0, "ang_b": 90.0}
        if rt.get("ctrl") is not None:
            info["ctrl"] = [float(rt["ctrl"][0]), float(rt["ctrl"][1])]
        routes[i] = info
    if not router._fan_visual_crossed_arcs(routes):
        return v4
    before = {i: [[p[0], p[1]] for p in r["points"]]
              for i, r in routes.items()}
    rep = router.visual_arc_repair(routes)
    if not rep["repaired"]:
        return v4
    changed = [i for i, r in routes.items()
               if r["points"] != before.get(i)]
    # only plain geometry kinds can be written back without path_d
    # regeneration; anything exotic aborts the whole repair cleanly
    if any((edges[i].get("route") or {}).get("kind")
           not in ("line", "arc", "poly", "wrap") for i in changed):
        return v4
    for i in changed:
        info = routes[i]
        e = edges[i]
        rt = e["route"]
        rt["points"] = [[round(px, 1), round(py, 1)]
                        for px, py in info["points"]]
        e["anchors"] = {
            "a": [float(info["points"][0][0]), float(info["points"][0][1])],
            "b": [float(info["points"][-1][0]),
                  float(info["points"][-1][1])],
        }
        if info.get("kind") == "arc":
            rt["kind"] = "arc"
            rt["arc"] = True
            rt["ctrl"] = [round(c, 1) for c in info["ctrl"]]
    print("[stdraw] visual arc repair: %d arc(s) replanned (%s)"
          % (len(rep["repaired"]),
             ", ".join(r["edge"] for r in rep["repaired"])),
          file=sys.stderr)
    return v4


def _layout_pipeline(graph, cfg, linestyle, manual):
    """The three verbatim-equivalent stages of layout() (see the stage
    docstrings); split out only so layout() can wrap them in the loop-arc
    scope without re-indenting the stage calls."""
    edges = tuple((e.a, e.b) for e in graph.edges)
    # Cache lifecycle: module-level route/corner caches must never carry
    # state across layouts (rounded-key aliasing would make batch results
    # order-dependent); Router caches are instance-scoped, fresh per call.
    _reset_route_caches()
    # T3: observational stage timing. No-op unless STDRAW_TIMING=1; the
    # report at the end goes to stderr only and never touches layout.json
    # (zero-behavior-change, ci_checks mark() style).
    _timing.start()
    # stage 1 -- candidate generation (extracted verbatim; see
    # _layout_candidates): planarization ladder, card metrics, dense
    # verdict, mode priority chain + trials, placement, reposition
    _l1_payload, cand = _layout_candidates(graph, cfg, edges, linestyle, manual)
    if _l1_payload is not None:
        return _l1_payload
    # owner ruling 2026-12-07 (alignment hard rule): snap near-aligned
    # centres onto shared rows / columns BEFORE routing, so mutual pairs,
    # spine lines and rails run on horizontal / vertical / parallel chords.
    # Auto path only; report None = nothing moved = zero drift.
    cand["_align_report"] = None
    # true pre-snap coordinates -- the delivery-safety revert must be able
    # to re-deliver on the UNALIGNED placement, so they are captured BEFORE
    # the snap mutates cand (a post-snap copy would make the revert leg run
    # on the aligned placement: a no-op second leg).
    _orig_pos, _orig_y = dict(cand["pos"]), dict(cand["y"])
    if manual is None:
        _npos, _ny, _al_rep = align_rows_columns(
            cand["nodes"], cand["pos"], cand["y"], cand["widths"],
            cand["card_h"], cfg, deg0=cand.get("deg0") or ())
        if _al_rep is not None and (_al_rep.get("rows") or _al_rep.get("cols")):
            cand["pos"], cand["y"] = _npos, _ny
            cand["_align_report"] = _al_rep
            _timing.mark("placement:align_rows_columns")
    # stage 2 -- routing optimization loop (extracted verbatim; see
    # _layout_optimize_routes): edgerules presets, final routing,
    # deterministic repair chain, anchor snap
    _al_saved = cand.get("_align_report")
    _npos_saved, _ny_saved = dict(cand["pos"]), dict(cand["y"])
    routes, router, router_pairs, er_report, _snap_deferred, _dsl_recs = \
        _layout_optimize_routes(cfg, graph, manual, edges, cand)
    # delivery-safety revert for the alignment snap (owner hard rule with
    # the corpus zero-cert-loss gate): the snap is a placement courtesy --
    # if the aligned delivery shows a visual crossing (the certificate's
    # own instrument), re-deliver on the unaligned placement and keep
    # whichever has fewer crossings (tie -> unaligned, closer to the
    # registered bytes).  Only snaps that actually moved something can
    # trigger the second leg; clean placements pay nothing.
    if _al_saved is not None and manual is None:
        from .metrics import _cert_visual_crossing_scan as _vcs
        _einfos = [{"a": a, "b": b} for a, b in edges]
        _polys = {i: [tuple(p) for p in r["points"]] for i, r in routes.items()}
        _vis = len(_vcs(_einfos, _polys))
        if _vis > 0:
            cand["pos"], cand["y"] = _orig_pos, _orig_y
            cand["_align_report"] = None
            routes2, router2, router_pairs2, er_report2, _snap_deferred2, \
                _dsl_recs2 = _layout_optimize_routes(cfg, graph, manual,
                                                     edges, cand)
            _polys2 = {i: [tuple(p) for p in r["points"]]
                       for i, r in routes2.items()}
            _vis2 = len(_vcs(_einfos, _polys2))
            if _vis2 <= _vis:
                routes, router = routes2, router2
                router_pairs = router_pairs2
                er_report = er_report2
                _snap_deferred = _snap_deferred2
                _dsl_recs = _dsl_recs2
                cand["align_reverted"] = {
                    "reason": "aligned delivery showed %d visual crossing(s); "
                              "re-delivered on the unaligned placement (%d)"
                              % (_vis, _vis2)}
            else:
                cand["pos"], cand["y"] = _npos_saved, _ny_saved
                cand["_align_report"] = _al_saved
    # S2 mirror-symmetry post-pass (opt-in; DEFAULT OFF = this branch never
    # runs and the output is byte-identical to history).  Auto-path only:
    # manual (--from-layout) coordinates keep user authority over endpoints.
    mirror_report = None
    if getattr(cfg, "mirror_symmetry", False) and manual is None:
        from .symmetrize import apply_mirror_symmetry
        routes, mirror_report = apply_mirror_symmetry(cfg, cand, routes,
                                                      router, edges)
        if router_pairs is not None:
            router_pairs = router.final_crossing_pairs(routes)
    # stage 3 -- delivery assembly (extracted verbatim; see
    # _layout_assemble_delivery): loop coloring, edges_out, viewBox
    # shift, mode trace, v4 + stamp
    v4 = _layout_assemble_delivery(cfg, graph, manual, edges, linestyle,
                                   routes, router, router_pairs,
                                   er_report, _snap_deferred, _dsl_recs, cand)
    if mirror_report is not None:
        v4.setdefault("meta", {})["mirror_symmetry"] = mirror_report
    # ---- n>10 multi-candidate placement portfolio (stdraw20 P0 port):
    # cheap quick-score filters a finalist, the full delivery pipeline's
    # certificate guard tuple decides, strict improvement adopts, ties
    # keep the layered delivery.  No-op (fast gate) for manual layouts,
    # n<=10, template engines, hinted graphs, and above the n<=20
    # capability ceiling.
    v4 = _portfolio_delivery(graph, cfg, linestyle, manual, v4, cand)
    # family-rule delivery-stage canvas-tier refusal (v4): the adoption
    # bar estimates the canvas from construction geometry, but the
    # delivery assembly can expand it (measured: epidemic-feedback
    # flow-grid constructed 1449x238 -> delivered 1536x944, scale
    # 0.720 < 0.85 = geometry check 8 FAIL).  When an adopted family
    # delivery overflows the product canvas, re-run the pipeline with the
    # family slot disabled: the fallback delivery is byte-identical to
    # the pre-v4 chain (no trace row, no family_rule meta -- the refusal
    # is registered in the card evidence and auditable via
    # tools/rule_table_crosscheck.py).
    if ((v4.get("meta") or {}).get("family_rule") or {}).get("adopted"):
        _vb = v4.get("viewBox") or [0, 0, 1, 1]
        if min(1280.0 / max(_vb[2], 1), 680.0 / max(_vb[3], 1)) < 0.85:
            global _FAMILY_SLOT_DISABLED
            _prev = _FAMILY_SLOT_DISABLED
            _FAMILY_SLOT_DISABLED = True
            try:
                _reset_route_caches()
                v4 = _layout_pipeline(graph, cfg, linestyle, manual)
            finally:
                _FAMILY_SLOT_DISABLED = _prev
    # ---- ring-family detour feedback: delivery-faithful candidate
    # selection (fixes 3+4 adoption; fires only when the trial ranked
    # rotations, i.e. the rot-0 figure carries a detour above the
    # trigger).  Empty list = no trigger = this line is a no-op.
    _rots = (cand or {}).get("_ring_feedback_rots") or []
    if _rots:
        v4 = _ring_feedback_delivery(graph, cfg, linestyle, manual,
                                     v4, _rots)
    if _NUDGE_CTX.get():
        v4 = _nudge_v4_body(v4, cfg, graph)
        if manual is None:
            v4 = _visual_arc_repair_v4(v4, cfg)
    # arrow pose re-derived on the FINAL delivered geometry (measured ==
    # drawn; placement-balance caliber): post-assembly mutators (the corridor
    # nudge / corner-hit re-anchor above, the §21.11 loop-member vg
    # terminal recheck's re-anchored chords) change route points without
    # touching the pose computed at first derivation -- a stale midpath
    # arrow must never ship (measured: probe classic-cld sideeffect->crowding,
    # pose 9.24px off the delivered chord).  Same single source
    # annotations.edge_arrow_pose, same rail/arc/line branches; for an
    # unmutated edge this is the same function on the same points --
    # byte-identical.  A pose that cannot be recomputed keeps the first one.
    from . import annotations as _ann_final
    for _e in (v4.get("edges") or ()):
        _rt = _e.get("route") or {}
        if _rt.get("rail"):
            _rp = _ann_final.edge_arrow_pose(_rt["rail"])
        elif _rt.get("kind") == "arc" and _rt.get("ctrl") is not None:
            _rp = _ann_final.edge_arrow_pose(_rt["points"], _rt.get("ctrl"))
        else:
            _rp = _ann_final.edge_arrow_pose(_rt.get("points") or [])
        if _rp is not None:
            _e["arrow"] = [round(_rp[0], 1), round(_rp[1], 1)]
            _e["arrow_angle"] = round(_rp[2], 1)
    return v4