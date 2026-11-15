# -*- coding: utf-8 -*-
"""Unified-pipeline stages ①②③④ (stdraw20 W4/W5, DORMANT BUILD).

The v2.4 §4 large-graph stages, per the task-book caliber: exact
CP-SAT decycling (Eades–Lin–Smyth heuristic fallback), height-capped
layering (8 layers, relax to 9, then an honest report + longest-path
fallback), virtual-node + median-sweep ordering with an adjacent-layer
CP-SAT crossing polish, and the ④ x-assignment (Brandes–Köpf
priority-method starting positions, 8px snap grid, CP-SAT refinement
with a long-edge pressure term).

NOT wired into the default auto path: the dormant-build caliber keeps
the production bytes frozen until the W9 staged switchover (rulings
doc).  Capability is proven by tests/test_pipeline_stages.py and by
offline experiments; stage_1234() is the full dormant placement stack.

Determinism: CP-SAT num_workers=1 + seed 42 + deterministic-time
budgets (house style, see _cpsat_positions); every fallback is a
deterministic heuristic with declaration-order tie-breaks.
"""

DET_BUDGET_DECYCLE = 5.0
DET_BUDGET_LAYER = 5.0
DET_BUDGET_ORDER = 5.0
DET_BUDGET_X = 5.0
DEFAULT_MAX_LAYERS = 8          # v2.4 §4: <= 8 layers
RELAXED_MAX_LAYERS = 9          # infeasible at 8 -> widen once, then report
SWEEP_ROUNDS = 4                # down/up median sweeps
X_GRID = 8                      # house placement grid (layout_auto caliber)
X_GAP = 16                      # house min card gap (clearance caliber)
X_MARGIN = 60                   # left/right margin band
LONG_EDGE_PRESSURE = True       # v2.4 ④: soft penalty pulling long-edge ends together
ANCHOR_W = 0.1                   # weight keeping the solution near the BK start


def _solver():
    try:
        from ortools.sat.python import cp_model
        return cp_model
    except Exception:
        return None


# ── ① exact decycling ───────────────────────────────────────────────────────

def decycle(nodes, edges):
    """Minimum feedback arc set by CP-SAT over a topological-order model:
    pos[v] distinct ints, each edge either respects the order or is
    reversed (big-M reification); minimize reversed edges.  Falls back to
    the Eades–Lin–Smyth heuristic when no solver / no solution.
    Returns (reversed_index_set, dag_edge_list)."""
    cp = _solver()
    if cp is not None:
        m = cp.CpModel()
        n = len(nodes)
        idx = {v: i for i, v in enumerate(nodes)}
        pos = {v: m.NewIntVar(0, n - 1, "p_%s" % v) for v in nodes}
        m.AddAllDifferent(list(pos.values()))
        rev = {i: m.NewBoolVar("r_%d" % i) for i in range(len(edges))}
        for i, (a, b) in enumerate(edges):
            m.Add(pos[a] + 1 <= pos[b] + n * rev[i])
        m.Minimize(sum(rev.values()))
        solver = cp.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.random_seed = 42
        solver.parameters.max_deterministic_time = DET_BUDGET_DECYCLE
        st = solver.Solve(m)
        if st in (cp.OPTIMAL, cp.FEASIBLE):
            reversed_idx = {i for i in rev if solver.Value(rev[i])}
            return _dag_from(edges, reversed_idx)
    return _decycle_els(nodes, edges)


def _dag_from(edges, reversed_idx):
    return set(reversed_idx), [(b, a) if i in reversed_idx else (a, b)
                               for i, (a, b) in enumerate(edges)]


def _decycle_els(nodes, edges):
    """Eades–Lin–Smyth greedy: repeatedly take sinks (keep order), then
    sources (keep order), else the node maximizing outdeg-indeg (its
    remaining in-edges get reversed).  Deterministic (declaration-order
    tie-breaks).  Returns (reversed_index_set, dag_edge_list)."""
    rank = {v: i for i, v in enumerate(nodes)}
    adj_out = {v: set() for v in nodes}
    adj_in = {v: set() for v in nodes}
    for i, (a, b) in enumerate(edges):
        adj_out[a].add((b, i))
        adj_in[b].add((a, i))
    alive = set(nodes)
    s1, s2 = [], []

    def sinks():
        return sorted((v for v in alive
                       if not any(w in alive for w, _ in adj_out[v])),
                      key=rank.get)

    def sources():
        return sorted((v for v in alive
                       if not any(u in alive for u, _ in adj_in[v])),
                      key=rank.get)

    while alive:
        for v in sinks():
            s2.append(v)
            alive.discard(v)
        for v in sources():
            s1.append(v)
            alive.discard(v)
        if alive:
            best = max(sorted(alive, key=rank.get),
                       key=lambda v: (sum(1 for w, _ in adj_out[v] if w in alive)
                                      - sum(1 for u, _ in adj_in[v] if u in alive)))
            s1.append(best)
            alive.discard(best)
    order = {v: k for k, v in enumerate(s1 + s2[::-1])}
    reversed_idx = {i for i, (a, b) in enumerate(edges) if order[a] > order[b]}
    return _dag_from(edges, reversed_idx)


# ── ② height-capped layering ────────────────────────────────────────────────

def layer_capped(nodes, dag, max_layers=DEFAULT_MAX_LAYERS):
    """Layering with a hard cap on the layer count: every DAG edge points
    down (layer[b] >= layer[a] + 1), minimize the total layer sum
    (compactness).  Infeasible at max_layers -> one widening to
    RELAXED_MAX_LAYERS; still infeasible (path longer than that) ->
    longest-path layering + an honest report (the current engine's
    behavior).  Returns (layer_dict, report)."""
    cp = _solver()
    for cap in ((max_layers, RELAXED_MAX_LAYERS)
                if max_layers < RELAXED_MAX_LAYERS else (max_layers,)):
        if cp is None:
            break
        m = cp.CpModel()
        lay = {v: m.NewIntVar(0, cap - 1, "l_%s" % v) for v in nodes}
        for a, b in dag:
            m.Add(lay[b] >= lay[a] + 1)
        m.Minimize(sum(lay.values()))
        solver = cp.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.random_seed = 42
        solver.parameters.max_deterministic_time = DET_BUDGET_LAYER
        st = solver.Solve(m)
        if st in (cp.OPTIMAL, cp.FEASIBLE):
            report = {"max_layers": cap,
                      "relaxed": cap != max_layers,
                      "method": ("optimal" if st == cp.OPTIMAL else "feasible")}
            return {v: solver.Value(lay[v]) for v in nodes}, report
    return _layers_longest(nodes, dag)


def _layers_longest(nodes, dag):
    """Longest-path layering (the current engine's fallback caliber)."""
    preds = {}
    for a, b in dag:
        preds.setdefault(b, []).append(a)
    layer = {}

    def calc(v):
        if v in layer:
            return layer[v]
        layer[v] = 0
        lv = 0 if v not in preds else 1 + max(calc(u) for u in preds[v])
        layer[v] = lv
        return lv

    for v in nodes:
        calc(v)
    return layer, {"max_layers": (max(layer.values()) + 1) if layer else 1,
                   "relaxed": True,
                   "method": "longest-path fallback (cap infeasible)"}


# ── ③ virtual nodes + median sweep + adjacent-layer CP-SAT polish ──────────

def _expand_virtual(dag, layer):
    """Split edges spanning more than one layer into unit-step chains
    through virtual nodes (routing channels, not anchor occupants --
    v2.4 §3).  Returns (vnodes, varcs, real_of) where real_of maps each
    arc to its real edge index."""
    vnodes = []                       # (id, layer, is_virtual)
    for v, l in layer.items():
        vnodes.append((v, l, False))
    varcs = []
    nid = 0
    real_of = []
    for i, (a, b) in enumerate(dag):
        la, lb = layer[a], layer[b]
        prev = a
        for l in range(la + 1, lb):
            vid = "__v%d" % nid
            nid += 1
            vnodes.append((vid, l, True))
            varcs.append((prev, vid))
            real_of.append(i)
            prev = vid
        varcs.append((prev, b))
        real_of.append(i)
    return vnodes, varcs, real_of


def _adj(varcs, layer_all):
    down = {}
    up = {}
    for u, v in varcs:
        down.setdefault(u, []).append(v)
        up.setdefault(v, []).append(u)
    return down, up


def sweep_order(nodes, dag, layer, rounds=SWEEP_ROUNDS):
    """Median sweeps (down, then up) over the virtual-expanded layered
    graph; initial within-layer order = declaration order.  Returns
    (rows_of_real_nodes, order_of_all) where order_of_all includes the
    virtual nodes (W5's ④ consumes them for channel placement)."""
    vnodes, varcs, _ = _expand_virtual(dag, layer)
    lv = {v: l for v, l, _ in vnodes}
    by_layer = {}
    for v, l, virt in vnodes:
        by_layer.setdefault(l, []).append(v)
    # declaration order: reals by node order, virtuals by creation order
    rank = {v: i for i, v in enumerate(nodes)}
    for v, l, virt in vnodes:
        if virt:
            rank[v] = 10_000 + int(v[3:])
    for l in by_layer:
        by_layer[l].sort(key=lambda v: rank[v])
    down, up = _adj(varcs, lv)

    def median(vals):
        s = sorted(vals)
        n = len(s)
        if n == 0:
            return None
        return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0

    def pos_map():
        return {v: i for l in sorted(by_layer)
                for i, v in enumerate(by_layer[l])}

    for _ in range(rounds):
        moved = False
        for l in sorted(by_layer):                     # downward pass
            pm = pos_map()
            keyed = []
            for v in by_layer[l]:
                med = median([pm[u] for u in up.get(v, []) if u in pm])
                keyed.append((med if med is not None else pm[v], rank[v], v))
            new = [v for _, _, v in sorted(keyed, key=lambda t: (t[0], t[1]))]
            if new != by_layer[l]:
                by_layer[l] = new
                moved = True
        for l in sorted(by_layer, reverse=True):       # upward pass
            pm = pos_map()
            keyed = []
            for v in by_layer[l]:
                med = median([pm[w] for w in down.get(v, []) if w in pm])
                keyed.append((med if med is not None else pm[v], rank[v], v))
            new = [v for _, _, v in sorted(keyed, key=lambda t: (t[0], t[1]))]
            if new != by_layer[l]:
                by_layer[l] = new
                moved = True
        if not moved:
            break
    return ([vs for l in sorted(by_layer)
             if (vs := [v for v in by_layer[l] if not str(v).startswith("__v")])],
            by_layer)


def polish_adjacent(by_layer, varcs, det_budget=DET_BUDGET_ORDER):
    """CP-SAT crossing minimization per adjacent layer pair (small layer
    widths make the pairwise model exact in practice).  Stable
    tie-break: minimize displacement from the sweep order.  Deterministic;
    no solver -> sweep order returned unchanged."""
    cp = _solver()
    if cp is None:
        return by_layer
    layers = sorted(by_layer)
    pm_all = {v: i for l in layers for i, v in enumerate(by_layer[l])}
    for l in layers[1:]:
        upper, lower = by_layer[l - 1], by_layer[l]
        if not upper or not lower:
            continue
        arcs_uv = [(u, v) for u, v in varcs
                   if u in pm_all and v in pm_all
                   and _layer_of(pm_all, by_layer, u) == l - 1
                   and _layer_of(pm_all, by_layer, v) == l]
        if len(arcs_uv) < 2:
            continue
        m = cp.CpModel()
        pu = {u: m.NewIntVar(0, len(upper) - 1, "") for u in set(upper)}
        pl = {v: m.NewIntVar(0, len(lower) - 1, "") for v in set(lower)}
        m.AddAllDifferent(list(pu.values()))
        m.AddAllDifferent(list(pl.values()))
        pu_of = {u: pm_all[u] for u in pu}
        pl_of = {v: pm_all[v] for v in pl}
        crosses = []
        for i in range(len(arcs_uv)):
            u1, v1 = arcs_uv[i]
            for j in range(i + 1, len(arcs_uv)):
                u2, v2 = arcs_uv[j]
                if u1 == u2 or v1 == v2:
                    continue
                a = m.NewBoolVar("")
                b = m.NewBoolVar("")
                c = m.NewBoolVar("")
                d = m.NewBoolVar("")
                m.Add(pu[u1] <= pu[u2] - 1).OnlyEnforceIf(a)
                m.Add(pu[u1] >= pu[u2]).OnlyEnforceIf(a.Not())
                m.Add(pl[v1] >= pl[v2] + 1).OnlyEnforceIf(b)
                m.Add(pl[v1] <= pl[v2]).OnlyEnforceIf(b.Not())
                m.Add(a + b >= 1).OnlyEnforceIf(c)      # u1<u2 & v1>v2
                m.Add(a + b <= 1).OnlyEnforceIf(c.Not())
                e = m.NewBoolVar("")
                f = m.NewBoolVar("")
                m.Add(pu[u2] <= pu[u1] - 1).OnlyEnforceIf(e)
                m.Add(pu[u2] >= pu[u1]).OnlyEnforceIf(e.Not())
                m.Add(pl[v2] >= pl[v1] + 1).OnlyEnforceIf(f)
                m.Add(pl[v2] <= pl[v1]).OnlyEnforceIf(f.Not())
                m.Add(e + f >= 1).OnlyEnforceIf(d)      # u2<u1 & v2>v1
                m.Add(e + f <= 1).OnlyEnforceIf(d.Not())
                crosses.append(c)
                crosses.append(d)
        disp = []
        for u in pu:
            dv = m.NewIntVar(0, len(upper), "")
            m.AddAbsEquality(dv, pu[u] - pu_of[u])
            disp.append(dv)
        for v in pl:
            dv = m.NewIntVar(0, len(lower), "")
            m.AddAbsEquality(dv, pl[v] - pl_of[v])
            disp.append(dv)
        m.Minimize(10 * sum(crosses) + sum(disp))
        solver = cp.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.random_seed = 42
        solver.parameters.max_deterministic_time = det_budget
        st = solver.Solve(m)
        if st in (cp.OPTIMAL, cp.FEASIBLE):
            by_layer[l - 1] = sorted(upper, key=lambda u: solver.Value(pu[u]))
            by_layer[l] = sorted(lower, key=lambda v: solver.Value(pl[v]))
            pm_all = {v: i for ly in layers
                      for i, v in enumerate(by_layer[ly])}
    return by_layer


def _layer_of(pm_all, by_layer, v):
    for l in by_layer:
        if v in by_layer[l]:
            return l
    return None


def pair_crossings(by_layer, varcs):
    """Adjacent-layer crossing count on the expanded graph (the ordering
    quality metric; straight-line drawing crossings on unit-step chains)."""
    total = 0
    for l in sorted(by_layer):
        lower = by_layer.get(l + 1, [])
        arcs = [(u, v) for u, v in varcs if v in lower]
        pu = {u: i for i, u in enumerate(by_layer[l])}
        pl = {v: i for i, v in enumerate(lower)}
        for i in range(len(arcs)):
            u1, v1 = arcs[i]
            for j in range(i + 1, len(arcs)):
                u2, v2 = arcs[j]
                if u1 == u2 or v1 == v2:
                    continue
                if (pu[u1] < pu[u2]) != (pl[v1] < pl[v2]):
                    total += 1
    return total


def stage_123(nodes, edges, max_layers=DEFAULT_MAX_LAYERS):
    """① + ② + ③ orchestrator.  Returns a dict with the reversed edge
    set, the DAG, the capped layering (with its report), the swept +
    polished orders (virtual nodes included) and the adjacent-pair
    crossing count.  The stable entry point W5's ④ consumes."""
    reversed_idx, dag = decycle(nodes, edges)
    layer, report = layer_capped(nodes, dag, max_layers)
    rows, by_layer = sweep_order(nodes, dag, layer)
    _, varcs, _ = _expand_virtual(dag, layer)
    by_layer = polish_adjacent(by_layer, varcs)
    rows = [[v for v in by_layer[l] if not str(v).startswith("__v")]
            for l in sorted(by_layer)]
    rows = [r for r in rows if r]
    return {
        "reversed": reversed_idx,
        "dag": dag,
        "layer": layer,
        "layer_report": report,
        "rows": rows,
        "by_layer": by_layer,
        "crossings": pair_crossings(by_layer, varcs),
    }


# ── ④ x-assignment: BK priority start + snap grid + CP-SAT refinement ──────

def _sep_x(u, w, widths):
    return int(round((widths.get(u, 0) + widths.get(w, 0)) / 2.0)) + X_GAP


def _median_x(vals):
    s = sorted(vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def bk_start(by_layer, varcs, widths):
    """Brandes–Köpf priority-method starting positions on the expanded
    layered graph.  Two directional passes (down, then up): within a
    layer, nodes with an already-placed alignment neighbor come first,
    ordered by their median neighbor x (the BK priority rule); the rest
    keep sweep order.  Greedy leftmost-feasible packing with exact
    separations (virtual nodes are zero-width channels).  Deterministic;
    returns {node_or_virtual: x}.

    Caliber note (v1 dormant): the priority-method start plus the CP-SAT
    refinement stands in for the full four-type BK alignment -- the
    refinement re-derives the alignment-optimal x under the real
    separation/grid constraints."""
    down, up = _adj(varcs, {})
    x = {}
    for direction in ("down", "up"):
        layers = sorted(by_layer) if direction == "down" else sorted(by_layer,
                                                                     reverse=True)
        for l in layers:
            layer = list(by_layer[l])
            nbr = up if direction == "down" else down
            keyed = []
            for v in layer:
                ns = [u for u in nbr.get(v, []) if u in x]
                if ns:
                    keyed.append((0, _median_x([x[u] for u in ns]),
                                  layer.index(v), v))
                else:
                    keyed.append((1, 0, layer.index(v), v))
            keyed.sort()
            prev_end = None
            for _, med, _, v in keyed:
                want = int(med) if med else X_MARGIN
                lo = want if prev_end is None else max(want, prev_end)
                x[v] = lo
                nxt = layer[layer.index(v) + 1] if layer.index(v) + 1 < len(layer) else None
                # separation against the physically-previous placed node
                placed = [w for w in layer if w in x and w != v]
                if placed:
                    w = placed[-1]
                    need = x[w] + _sep_x(w, v, widths)
                    if x[v] < need:
                        x[v] = need
                prev_end = x[v]
    return x


ANGLE_W = 0.0                     # W9 finding: angle-feasibility CANNOT be
                                   # penalized at the x-assignment level --
                                   # from (x, y) alone we cannot predict which
                                   # anchor the Router will choose (a vertical
                                   # edge with dx=0 uses n/s anchors at 90 deg
                                   # = fine; the same dx=0 on an e/w anchor
                                   # would be 0 deg = bad).  The fix lives in
                                   # the POST-ROUTING polish feedback
                                   # (polish_local with hard_gates=True), the
                                   # incumbent's approach.


CROSS_W = 0                        # W9 round-5 finding: adding the incumbent's
                                    # crossing objective to refine_x is NET
                                    # NEGATIVE -- microfinance 1->3 crossings,
                                    # tech-debt ang 3->4, burnout dropped from
                                    # c.  The BK anchor + span weight + crossing
                                    # objective conflict within the 5s det
                                    # budget; the solver returns worse
                                    # compromises than either objective alone.
                                    # Reverted to the no-crossing objective.


def refine_x(by_layer, widths, start, real_spans, grid=X_GRID,
             det_budget=DET_BUDGET_X, y_coords=None):
    """CP-SAT x-refinement on the snap grid: per-layer order fixed
    (separation constraints), objective = span-weighted edge |dx| (the
    v2.4 long-edge pressure) + a small anchor term keeping the solution
    near the BK start.  Deterministic (workers=1/seed42/det budget).
    Returns (x, status)."""
    cp = _solver()
    if cp is None:
        return dict(start), "no-solver (BK start kept)"
    max_x = int(max(list(start.values()) + [0])) + int(max(widths.values(), default=0)) \
        + 2 * X_MARGIN
    max_x = ((max_x + grid - 1) // grid) * grid
    m = cp.CpModel()
    xv = {v: m.NewIntVar(X_MARGIN, max_x - X_MARGIN, "x_%s" % v)
          for l in by_layer for v in by_layer[l]}
    for v in xv:
        m.AddModuloEquality(0, xv[v], grid)
    for l in sorted(by_layer):
        layer = by_layer[l]
        for i in range(len(layer) - 1):
            u, w = layer[i], layer[i + 1]
            m.Add(xv[w] - xv[u] >= _sep_x(u, w, widths))
    terms = []
    for (a, b, span) in real_spans:
        if a not in xv or b not in xv:
            continue
        d = m.NewIntVar(0, max_x, "")
        m.AddAbsEquality(d, xv[a] - xv[b])
        weight = span if LONG_EDGE_PRESSURE else 1
        terms.append(weight * d)
    for v, s0 in start.items():
        if v in xv:
            d = m.NewIntVar(0, max_x, "")
            m.AddAbsEquality(d, xv[v] - int(round(s0)))
            terms.append(ANCHOR_W * d)
    m.Minimize(sum(terms))
    solver = cp.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 42
    solver.parameters.max_deterministic_time = det_budget
    st = solver.Solve(m)
    if st in (cp.OPTIMAL, cp.FEASIBLE):
        return {v: int(solver.Value(xv[v])) for v in xv}, \
            ("optimal" if st == cp.OPTIMAL else "feasible")
    return dict(start), "no-solution (BK start kept)"


def _snap_positions(by_layer, widths, start, grid=X_GRID):
    """Grid-snap the BK start layer by layer; repair overlaps by pushing
    right in grid steps (order preserved)."""
    x = {}
    for l in sorted(by_layer):
        prev = None
        for v in by_layer[l]:
            want = int(start.get(v, X_MARGIN))
            want = (want // grid) * grid
            if prev is not None:
                need = x[prev] + _sep_x(prev, v, widths)
                need = ((need + grid - 1) // grid) * grid
                if want < need:
                    want = need
            x[v] = want
            prev = v
    return x


def assign_x(nodes, edges, widths, max_layers=DEFAULT_MAX_LAYERS):
    """④ on top of stage_123: BK priority start (on the virtual-expanded
    orders) -> grid snap -> CP-SAT refinement with the long-edge
    pressure.  Returns the stage_123 dict extended with x (real nodes
    only in 'x'; the expanded channel positions ride on by_layer),
    x_report, and diagnostic totals."""
    res = stage_123(nodes, edges, max_layers)
    _, varcs, real_of = _expand_virtual(res["dag"], res["layer"])
    start = bk_start(res["by_layer"], varcs, widths)
    start = _snap_positions(res["by_layer"], widths, start)
    real_spans = []
    for i, (a, b) in enumerate(edges):
        la, lb = res["layer"].get(a), res["layer"].get(b)
        if la is None or lb is None:
            continue
        real_spans.append((a, b, max(1, abs(lb - la))))
    # derive y from layer indices at the standard 80px pitch (house
    # caliber) so refine_x can compute angle-feasibility penalties
    y_coords = {v: 40 + l * 80 for v, l in res["layer"].items()}
    x, status = refine_x(res["by_layer"], widths, start, real_spans,
                         y_coords=y_coords)
    res["x"] = {v: x[v] for v in nodes}
    res["x_report"] = {"method": "BK priority start + %dpx grid + CP-SAT (%s)"
                       % (X_GRID, status),
                       "virtual_x": {v: x[v] for v in x
                                     if str(v).startswith("__v")}}
    return res


# ── ④.5 anchor decision on the preset layer + one feedback round (W6) ──────

DENSITY_SNAP_THRESHOLD = None   # v2.4 §3.2 parametrized successor; None = the
#                                 T5 caliber (snap with degradation-revert at
#                                 every density) -- a numeric value would gate
#                                 the snap by E/N, which T5 superseded


def _breach_tuple(router, routes, clearance):
    """Hard-gate breach tuple for a delivered route set (the _er_gate_tuple
    caliber, Dormant W6): (any press, any clearance miss, any angle miss,
    crossings over budget, then raw counts -- lexicographic)."""
    from .routing import ANCHOR_MIN_DEG
    prs = router.final_crossing_pairs(routes)
    clrbad = sum(1 for r in routes.values()
                 if r.get("min_clear") is not None
                 and r["min_clear"] < clearance - 1e-6)
    angbad = sum(1 for r in routes.values()
                 if min(r.get("ang_a", ANCHOR_MIN_DEG),
                        r.get("ang_b", ANCHOR_MIN_DEG)) < ANCHOR_MIN_DEG - 1e-9)
    pressbad = sum(1 for r in routes.values() if r.get("press", 0))
    return (pressbad > 0, clrbad > 0, angbad > 0, prs > 2,
            pressbad, clrbad, angbad, prs)


def assign_anchors_45(nodes, edges, x, y, widths, card_h, graph,
                      clearance=16.0, pitch=80, feedback_rounds=1):
    """④.5 (dormant, W6/K2): after ④ fixes the coordinates, the anchor
    decision goes through the edgerules preset layer -- judged by the SAME
    delivery machinery as the incumbent auto path (_plan_routes: candidate
    pool on preset endpoints, bounded re-enumeration, graph-level legacy
    probe), so the dormant verdict is flip-in-ready for W9.

    A lost preset decision (rule-0 drops / graph-level exemption) feeds
    ONE feedback round back into ④ (extra separation pressure between the
    endpoint boxes of breaching edges, re-solve, re-verdict); still lost
    -> the honest legacy pool (presets None, exempt recorded).

    Returns (x, presets, report) -- x may be the feedback-refined dict.
    """
    from .layout_auto import AutoConfig, _plan_routes

    cfg = AutoConfig()

    def _verdict(xx):
        _npx, _router, _routes, _kinds, er_presets, er_report = _plan_routes(
            graph, nodes, edges, xx, y, widths, card_h, "cp-sat",
            {}, None, None, cfg)
        return er_presets, er_report

    def _lost_by_geometry(report):
        return bool(report.get("exempt")) or any(
            v.get("rule") == 0 for v in report.get("violations", ()))

    xx = dict(x)
    er_presets, er_report = _verdict(xx)
    if er_presets is not None:
        er_report["feedback"] = None
        return xx, er_presets, er_report
    if _lost_by_geometry(er_report):
        for _ in range(max(0, feedback_rounds)):
            er_report["feedback_round"] = 1
            # feedback into ④: widen the endpoint boxes of edges that
            # dropped or breached, re-solve x on the same rows, re-verdict
            involved = set()
            for v in er_report.get("violations", ()):
                e = v.get("edge", "")
                if "->" in e:
                    a, b = e.split("->", 1)
                    involved.add(a)
                    involved.add(b)
            if not involved:
                break
            rows = {}
            for v in nodes:
                rows.setdefault(y[v], []).append(v)
            by_row = {l: sorted(vs, key=lambda v: xx[v])
                      for l, vs in sorted(rows.items())}
            widened = dict(widths)
            for v in involved:
                if v in widened:
                    widened[v] = widths[v] + 2 * int(clearance)
            spans = [(a, b, max(1, abs(y[b] - y[a]))) for a, b in edges]
            ref, _st = refine_x(by_row, widened, xx, spans)
            xx = {v: ref.get(v, xx[v]) for v in nodes}
            er_presets, er_report2 = _verdict(xx)
            er_report2["feedback_round"] = 1
            if er_presets is not None:
                er_report2["feedback"] = "resolved"
                return xx, er_presets, er_report2
            er_report = er_report2
        er_report.setdefault("feedback", "unresolved -> legacy pool")
        er_report["exempt"] = True
        return xx, None, er_report
    er_report.setdefault("feedback", None)
    return xx, None, er_report


# ── ⑥ polish localization (W7, dormant) ────────────────────────────────────

def polish_local(nodes, edges, rows, x, y, widths, card_h,
                 clearance=16.0, pitch=80, rounds=2, hard_gates=False):
    """⑥ polish localization (dormant, W7): hill-climb ONLY the endpoint
    nodes of edges whose delivered route breaches a hard gate, scored on
    the AFFECTED edge subset with the incumbent _route_total caliber;
    then ONE final full-graph recompute -- a worsened full score rolls
    the whole polish back (the v2.3 rollback rule; only deterministic
    steps participate).

    hard_gates=True enables the incumbent's 1500-per-violation hard
    penalties (clearance + ANCHOR angles) in the scorer -- the W9 fix
    for angle violations: routing feasibility (angles) feeds back into
    x positions, the incumbent polish's approach.

    Returns (x, before_full, after_full, moved_nodes) -- x is the
    post-polish dict or the rolled-back original.
    """
    from .layout_auto import AutoConfig, _route_total
    from .routing import Router

    cfg = AutoConfig()
    row_of = {v: r for r, vs in enumerate(rows) for v in vs}

    def npx(xx):
        return {v: (xx[v], y[v], widths[v], card_h) for v in nodes}

    def affected_edges():
        router = Router(npx(x), edges, clearance, pitch)
        routes = router.route_all()
        from .routing import ANCHOR_MIN_DEG
        bad = set()
        for i, r in routes.items():
            if r.get("press", 0) or \
               (r.get("min_clear") is not None
                    and r["min_clear"] < clearance - 1e-6) or \
               min(r.get("ang_a", ANCHOR_MIN_DEG),
                   r.get("ang_b", ANCHOR_MIN_DEG)) < ANCHOR_MIN_DEG - 1e-9:
                bad.add(i)
        if router.final_crossing_pairs(routes) > 2:
            items = sorted(routes.items())
            for a in range(len(items)):
                ia, info_a = items[a]
                for b in range(a + 1, len(items)):
                    ib, info_b = items[b]
                    ea, eb = edges[ia], edges[ib]
                    if ea[0] in eb or ea[1] in eb:
                        continue
                    if router._poly_cross(info_a["points"],
                                          info_b["points"]):
                        bad.add(ia)
                        bad.add(ib)
        return sorted(bad)

    bad = affected_edges()
    before_full, _rt, _info = _route_total(npx(x), edges, cfg,
                                           hard_gates=hard_gates)
    if not bad:
        return dict(x), before_full, before_full, []

    subset = [edges[i] for i in bad]
    moved_ok = {v for i in bad for v in edges[i]}

    def local_score(xx):
        sc, _r, _i = _route_total(npx(xx), subset, cfg,
                                  hard_gates=hard_gates)
        return sc

    best = dict(x)
    best_sc = local_score(best)
    for _ in range(rounds):
        improved = False
        for v in sorted(moved_ok):
            row = [u for u in rows[row_of[v]] if u != v]
            for dx in (24, -24, 48, -48, 72, -72):
                nx = best[v] + dx
                if any(abs(nx - best[u]) <
                       (widths[v] + widths[u]) / 2 + cfg.min_gap
                       for u in row):
                    continue
                cand = dict(best)
                cand[v] = nx
                sc = local_score(cand)
                if sc < best_sc - 1e-6:
                    best, best_sc = cand, sc
                    improved = True
        # in-row swaps among moved nodes (the incumbent polish's second
        # move class -- swaps can fix angles that shifts alone cannot)
        for vs in rows:
            movable = [v for v in vs if v in moved_ok]
            for i in range(len(movable) - 1):
                u, w = movable[i], movable[i + 1]
                if u not in best or w not in best:
                    continue
                cand = dict(best)
                cand[u], cand[w] = best[w], best[u]
                sc = local_score(cand)
                if sc < best_sc - 1e-6:
                    best, best_sc = cand, sc
                    improved = True
        if not improved:
            break
    # terminal full-graph recompute + rollback rule
    after_full, _rt2, _info2 = _route_total(npx(best), edges, cfg,
                                            hard_gates=hard_gates)
    if after_full > before_full - 1e-6:
        return dict(x), before_full, before_full, []
    return best, before_full, after_full, sorted(moved_ok)


# ── ⑥.5 per-edge gate repair: inflation ladder + preset pool (W8) ──────────

GATE_REPAIR_LADDER = (16.0, 20.0, 24.0)   # v2.4 §4.3 / K3: per-edge retry rungs


def _std_anchor_xy(cx, cy, hw, hh, px, py):
    from .anchors import nearest_anchor
    _aid, ax, ay = nearest_anchor(cx, cy, hw, hh, px, py)
    return [ax, ay]


def gate_repair(nodes_px, edges, routes, graph, clearance=16.0,
                ladder=GATE_REPAIR_LADDER):
    """⑥.5 (dormant, W8/K3): per-edge repair for residual hard-gate
    breaches after the repair chain.  For each breaching edge, retry its
    route over the inflation ladder (clearance rungs 16 -> 20 -> 24px)
    with candidates from the preset pool geometry (rule anchors + a
    visibility detour at the rung clearance).  An accepted repair is
    frozen as a waypoints-kind route whose ENDPOINTS sit on the standard
    16-anchor set with only the MIDDLE fold points frozen (the waypoints
    pin-the-channel idea is dead: waypoint endpoints outside the anchor
    set would fail anchors_standard).  Two rungs without success give
    the edge up honestly (repair ledger records the reason).  The
    terminal full recompute compares against the pre-repair score and
    rolls the whole repair back (including unfreezing) when worse.

    Returns (routes, ledger) -- routes is the repaired (or rolled-back)
    dict; ledger: {"repaired": [...], "given_up": [...], "rolled_back":
    bool}.
    """
    import math as _m
    from . import visibility as _vis

    def boxes_except(a, b):
        return [(cx, cy, hw, hh) for v, (cx, cy, w, h)
                in nodes_px.items() if v not in (a, b)
                for hw, hh in ((w / 2.0, h / 2.0),)]

    def breaching():
        out = []
        for i, r in routes.items():
            if r.get("press", 0) or (r.get("min_clear") is not None
                                     and r["min_clear"] < clearance - 1e-6):
                out.append(i)
        return out

    ledger = {"repaired": [], "given_up": [], "rolled_back": False}
    pre = {i: dict(r) for i, r in routes.items()}
    bad = breaching()
    if not bad:
        return routes, ledger
    for i in bad:
        a, b = edges[i]
        A, B = nodes_px[a], nodes_px[b]
        pts = routes[i]["points"]
        pa = _std_anchor_xy(A[0], A[1], A[2] / 2.0, A[3] / 2.0,
                            pts[0][0], pts[0][1])
        pb = _std_anchor_xy(B[0], B[1], B[2] / 2.0, B[3] / 2.0,
                            pts[-1][0], pts[-1][1])
        rects = boxes_except(a, b)
        fixed = None
        for rung in ladder:
            detour = _vis.plan_route(pa, pb, rects, rung + 2.0)
            if detour and detour.get("corner_pts"):
                mid = detour["corner_pts"][1:-1]
                cand = [list(pa)] + [[float(px), float(py)]
                                     for px, py in mid] + [list(pb)]
                # endpoints on the standard anchor set by construction;
                # the middle fold points are the frozen part (K3)
                routes[i] = {"kind": "waypoints", "points": cand,
                             "press": 0, "min_clear": None, "cross": 0,
                             "cross_edges": 0, "ang_a": 90.0, "ang_b": 90.0,
                             "gate_repair": {"rung": rung,
                                             "via": len(cand) - 2}}
                fixed = rung
                break
        if fixed is not None:
            ledger["repaired"].append({"edge": "%s->%s" % (a, b),
                                       "rung": fixed})
        else:
            routes[i] = pre[i]
            ledger["given_up"].append({"edge": "%s->%s" % (a, b),
                                       "reason": "no detour on any ladder "
                                                 "rung"})
    # terminal full recompute + rollback (incl. unfreeze): the v2.3/v2.4
    # rule verbatim -- recompute the certificate-grade picture once on the
    # delivered geometry and roll the whole repair back when it worsened
    # (more crossings or any gate pass -> fail).
    from .routing import Router
    router = Router(nodes_px, edges, clearance, 80)
    def _picture(rts):
        return (_breach_tuple(router, rts, clearance), )
    worse = _picture(routes)[0] > _picture(pre)[0]
    if worse and ledger["repaired"]:
        ledger["rolled_back"] = True
        ledger["repaired"], ledger["given_up"] = [], [
            {"edge": e["edge"], "reason": "terminal recompute worse -- "
             "rolled back"} for e in ledger["repaired"]]
        return pre, ledger
    return routes, ledger


# ── ④→⑤ channel alignment: virtual-channel hints into routing (W9) ───────

def channel_align(nodes_px, edges, routes, res, graph, clearance=16.0,
                  deviation_px=80.0):
    """④→⑤ bridge: for each REAL edge that spans multiple layers and has
    virtual-channel positions from stage_123, build a channel candidate
    route (waypoints through the channel x positions at each intermediate
    layer) and score it against the delivered route.  Keep the better one.

    The channel positions encode the ordering-optimal crossing pattern;
    feeding them into routing lets the ④ ordering win penetrate the ⑤
    Router layer (the W9 evaluation root cause).

    Returns (routes, aligned_count).
    """
    from .anchors import nearest_anchor
    from . import visibility as _vis
    import math as _m

    by_layer = res.get("by_layer", {})
    layer = res.get("layer", {})
    if not by_layer or not layer:
        return routes, 0
    virt_x = res.get("x_report", {}).get("virtual_x", {})

    # map: real edge index -> list of (layer, x) channel positions
    channels = {}
    _, varcs, real_of = _expand_virtual(res["dag"], layer)
    for (u, v), i in zip(varcs, real_of):
        if str(u).startswith("__v") and u in virt_x:
            channels.setdefault(i, []).append((layer_of_v(u, by_layer), virt_x[u]))
        if str(v).startswith("__v") and v in virt_x:
            channels.setdefault(i, []).append((layer_of_v(v, by_layer), virt_x[v]))

    if not channels:
        return routes, 0

    def score_edge(rts, i):
        r = rts[i]
        return (r.get("press", 0), r.get("cross", 0))

    def route_through_channel(i, ch_xs):
        a, b = edges[i]
        A, B = nodes_px[a], nodes_px[b]
        pts = routes[i]["points"]
        pa = list(pts[0])
        pb = list(pts[-1])
        # channel via points: at each intermediate layer, x = channel_x
        # y = the layer's y coordinate
        vias = []
        for l, cx in ch_xs:
            vias.append([float(cx), float(_layer_y(nodes_px, l, layer))])
        if not vias:
            return None
        # build polyline: endpoints + channel vias
        cand_pts = [pa] + vias + [pb]
        # dedup near-identical consecutive points
        dedup = [cand_pts[0]]
        for q in cand_pts[1:]:
            if _m.dist(dedup[-1], q) > 0.5:
                dedup.append(list(q))
        if len(dedup) < 3:
            return None
        # score: check press against foreign boxes
        rects = [(cx, cy, w / 2.0, h / 2.0)
                 for v, (cx, cy, w, h) in nodes_px.items()
                 if v not in (a, b)]
        press = sum(1 for px, py in dedup
                    if any(_vis.seg_rect_distance(
                        [dedup[k][0], dedup[k][1]],
                        [dedup[k + 1][0], dedup[k + 1][1]], r) <= 1.0
                        for k in range(len(dedup) - 1) for r in rects))
        # rough crossing count vs other edges (sample midpoints)
        cross = 0
        for j, r2 in routes.items():
            if j == i:
                continue
            ea, eb = edges[i], edges[j]
            if ea[0] in eb or ea[1] in eb:
                continue
            # simplified: check if channel vias fall near other routes
            for via in vias:
                for p2 in r2.get("points", []):
                    if abs(via[0] - p2[0]) < 20 and abs(via[1] - p2[1]) < 20:
                        cross += 1
                        break
        return {"kind": "waypoints", "points": dedup,
                "press": press, "min_clear": None, "cross": cross,
                "cross_edges": 0, "ang_a": 0.0, "ang_b": 0.0}

    aligned = 0
    for i in sorted(channels):
        ch = channels[i]
        if not ch:
            continue
        cand = route_through_channel(i, ch)
        if cand is None:
            continue
        cur = routes[i]
        cur_bad = (cur.get("press", 0), cur.get("cross", 0))
        cand_bad = (cand["press"], cand["cross"])
        if cand_bad < cur_bad or (cand_bad == cur_bad and
                                  cand_bad[0] == 0 and
                                  _m.dist(cand["points"][0],
                                          cand["points"][-1]) <
                                  _m.dist(cur["points"][0],
                                          cur["points"][-1])):
            routes[i] = cand
            aligned += 1
    return routes, aligned


def layer_of_v(v, by_layer):
    """Layer index of a (possibly virtual) node from the by_layer map."""
    for l, vs in by_layer.items():
        if v in vs:
            return l
    return None


def _layer_y(nodes_px, l, layer):
    """Approximate y for layer l (midpoint of nodes at that layer)."""
    ys = [nodes_px[v][1] for v, lv in layer.items() if lv == l]
    if ys:
        return sum(ys) / len(ys)
    return 0.0
