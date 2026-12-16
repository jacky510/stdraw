"""Family rule table (v4, owner ruling 2026-12-16; plan of record
C:/Users/jacky/Documents/hermes-reports/stdraw-plan-v4-glm54.md).

ONE table, no exception lists (owner global red line): the layout family is
decided by computable topology criteria only.  Priority R1 > R2 > R3 > R4 >
R5; the criteria are mutually exclusive by construction (R1/R2 split on
Ax/Sym, R1-R2 vs R3 on L_main 9/8, R3 vs R4 on k_core 2/1, R5 = remainder).

Rule rows (v4 plan section 1.2, fixture-calibrated):

  R1  L_main >= 9 AND k_core >= 4 AND Ax <= 4px AND Sym <= 0.16  -> axial-web
      (founder calibration: tragedycloud manual fixture, axis adherence
      0.0px, mirror pairs 2-14px residual -> Sym 0 with on-line exemption)
  R2  L_main >= 9 AND k_core >= 4 (Ax > 4px or Sym > 0.15)       -> flow-grid
      (bullwhip-10 / growth-burden-10: single equidistant main-chain row)
  R3  L_main <= 8 AND k_core >= 2 AND ChainDom <= 0.5            -> ring
      (served by the existing structural chain -- ring-cycle mode, byte
      continuity)
  R4  Br >= 0.4 AND k_core <= 1                                  -> spine-wing
      (served by the existing structural chain)
  R5  remainder                                                  -> spine-wing
      single-wing (served by the existing layered fallback)

Ax is the ACHIEVED axis adherence of the axial-web construction (the
"attainable value" reading; measured, not prophesied), normalized to a
1024-wide canvas (v4 plan: Ax 按 1024 归一化).  Deviation from the GLM
draft's "p90 of node-to-axis distance" phrasing: the fixture-calibrated
order_reports.axis_adherence caliber (x-dispersion of the axis NODE group)
is the measure the owner approved (v3-B, default review 2026-12-15:
"以 fixture 为准回改判据").

Regression contract (v4 plan section 2): every corpus figure records
(family_rule_id, RULE_TABLE_VERSION) -> output hash; unchanged rule row +
version => byte-identical output; changed rule row => intentional-changes
registration (intentional_changes.md) with geometric invariants.
"""

import math

RULE_TABLE_VERSION = "v4-1"

# Thresholds (v4 plan section 1.2; fixture-calibrated)
L_MAIN_MIN = 9          # R1/R2 main-chain floor
K_CORE_MIN = 4          # R1/R2 cycle-rank floor
AX_MAX_PX = 4.0         # R1 axis adherence ceiling (1024-normalized px)
# Calibration note (default review rule "fixtures win over the drafted
# criteria"): the
# v4 draft's 0.15 was pre-measurement.  The founder's constructed mirror
# account measures 2/13 = 0.154 unpaired -- the two v-band cycle-closing
# chords (extraction->stock / scarcity->price) have no mirror twin (the
# cycle direction is inherently asymmetric on one side).  SYM_MAX is set
# to the founder measurement + margin.
SYM_MAX = 0.16          # R1 line-mirror unpaired-edge ratio ceiling
AXIS_NORM_W = 1024.0    # Ax normalization canvas width


def _adj(edges):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    return adj


def longest_simple_path(core, adj):
    """Longest simple path node count + path (exact DP for core <= 14,
    deterministic bounded DFS above).  Single source shared with the
    flow-grid detector (refactor of flowgridlayout's internal, pure move)."""
    core = sorted(core)
    if len(core) <= 14:
        idx = {v: i for i, v in enumerate(core)}
        dp = {}
        par = {}
        for v in core:
            m = 1 << idx[v]
            dp[(v, m)] = 1
            par[(v, m)] = None
        for mask in range(1 << len(core)):
            for v in core:
                cur = dp.get((v, mask))
                if cur is None:
                    continue
                for w in sorted(adj.get(v, ())):
                    if w in idx and not (mask >> idx[w]) & 1:
                        nm = mask | (1 << idx[w])
                        if dp.get((w, nm), 0) < cur + 1:
                            dp[(w, nm)] = cur + 1
                            par[(w, nm)] = (v, mask)
        if not dp:
            return 0, []
        end_key = max(dp, key=lambda kk: (dp[kk], -kk[1]))
        path = []
        k = end_key
        while k is not None:
            path.append(k[0])
            k = par[k]
        return dp[end_key], list(reversed(path))
    steps = [0]
    LIMIT = 40000
    best = []

    def _dfs(v, seen, path):
        steps[0] += 1
        if len(path) > len(best):
            best[:] = list(path)
        if steps[0] > LIMIT:
            return
        if len(path) + (len(core) - len(seen)) <= len(best):
            return
        for w in sorted(adj.get(v, ())):
            if w in seen:
                continue
            _dfs(w, seen | {w}, path + [w])

    for start in core:
        _dfs(start, {start}, [start])
        if steps[0] > LIMIT:
            break
    return len(best), list(best)


def topo_criteria(graph):
    """Graph-only criteria: L_main, k_core, Br, ChainDom (+ the winning
    chain).  k_core = cycle rank E - V + C over the edge-touching core."""
    edges = [(e.a, e.b) for e in graph.edges]
    core = sorted({v for e in edges for v in e})
    if not core:
        return {"L_main": 0, "k_core": 0, "Br": 0.0, "ChainDom": 0.0,
                "chain": [], "n": 0}
    adj = _adj(edges)
    comps = 0
    seen = set()
    for v in core:
        if v in seen:
            continue
        comps += 1
        stack = [v]
        seen.add(v)
        while stack:
            u = stack.pop()
            for w in adj.get(u, ()):
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
    l_main, chain = longest_simple_path(core, adj)
    deg1 = sum(1 for v in core if len(adj.get(v, ())) == 1)
    n_all = len(list(graph.node_ids()))
    return {
        "L_main": l_main,
        "k_core": len(edges) - len(core) + comps,
        "Br": round(deg1 / float(len(core)), 4) if core else 0.0,
        "ChainDom": round(l_main / float(len(core)), 4) if core else 0.0,
        "chain": chain,
        "n": n_all,
        "core": len(core),
    }


def axis_adherence_px(pos, y, axis_pair, widths):
    """Achieved axis adherence (order_reports caliber): x-dispersion of the
    axis node group (axis pair + any node sharing the axis column within
    6px), normalized to the 1024 canvas.  Returns (norm_px, raw_px)."""
    ax = (pos[axis_pair[0]] + pos[axis_pair[1]]) / 2.0
    cluster = [x for x in pos.values() if abs(x - ax) <= 6.0]
    if len(cluster) < 2:
        return float("inf"), float("inf")
    raw = max(abs(x - ax) for x in cluster)
    xs = list(pos.values())
    bbox_w = max(xs) - min(xs)
    norm = raw * AXIS_NORM_W / bbox_w if bbox_w > 0 else raw
    return norm, raw


def _node_mirror_map(pos, y, axis_x, x_tol=16.0, y_tol=8.0):
    """Deterministic mirror map about the vertical axis: on-axis nodes
    (|x - axis| <= 6px) map to themselves; others to the unique nearest
    mirrored counterpart within tolerances (tie: smaller id), else None."""
    ids = sorted(pos)
    on_axis = {v for v in ids if abs(pos[v] - axis_x) <= 6.0}
    mapping = {}
    for v in ids:
        if v in on_axis:
            mapping[v] = v
            continue
        best = None
        for w in ids:
            if w == v or w in on_axis:
                continue
            if abs((pos[v] + pos[w]) / 2.0 - axis_x) > x_tol:
                continue
            if abs(y[v] - y[w]) > y_tol:
                continue
            d = abs((pos[v] + pos[w]) / 2.0 - axis_x)
            key = (round(d, 3), w)
            if best is None or key < best[0]:
                best = (key, w)
        mapping[v] = best[1] if best else None
    return mapping, on_axis


def line_mirror_sym(pos, y, edges, axis_pair, on_line=()):
    """Line-mirror unpaired-edge ratio Sym (v4 1.1): mirror-match every
    edge about the axis; Sym = unmatched / E.  Edges incident to on-line
    nodes are exempt (they are the closing-line content, not web strands;
    founder caliber: regulation rides the scarcity-extraction diagonal).
    Returns (sym, unmatched_count, e_count)."""
    axis_x = (pos[axis_pair[0]] + pos[axis_pair[1]]) / 2.0
    mapping, on_axis = _node_mirror_map(pos, y, axis_x)
    eset = {frozenset(e) for e in edges}
    onl = set(on_line)
    matched = 0
    exempt = 0
    for e in eset:
        a, b = tuple(e)
        if a in onl or b in onl:
            exempt += 1
            continue
        ma, mb = mapping.get(a), mapping.get(b)
        if ma is None or mb is None:
            continue
        if frozenset((ma, mb)) in eset:
            matched += 1
    total = len(eset)
    unmatched = total - matched - exempt
    return (unmatched / float(total) if total else 0.0), unmatched, total


def match(graph, nodes, widths, card_h, cfg):
    """Evaluate the rule table.  Returns
    {"rule": "R1".."R5", "family": str|None, "criteria": {...},
     "plan": axial_plan|flow_plan|None, "why": str}
    family is None for R3/R4/R5 (served by the existing structural chain).
    The axial-web construction runs HERE (cheap, deterministic) to MEASURE
    Ax/Sym -- the "attainable value" reading of the v4 criteria."""
    topo = topo_criteria(graph)
    crit = {k: topo[k] for k in ("L_main", "k_core", "Br", "ChainDom", "n")}
    edges = [(e.a, e.b) for e in graph.edges]
    out = {"criteria": crit, "plan": None, "why": "", "rule": None,
           "family": None, "version": RULE_TABLE_VERSION}
    if crit["L_main"] < L_MAIN_MIN or crit["k_core"] < K_CORE_MIN:
        # R3/R4/R5 domain: mutually exclusive by L_main/k_core against R1/R2
        if crit["k_core"] <= 1 and crit["Br"] >= 0.4:
            out["rule"], out["family"] = "R4", "spine-wing"
            out["why"] = ("Br=%.2f >= 0.4, k_core=%d <= 1" %
                          (crit["Br"], crit["k_core"]))
        elif crit["k_core"] >= 2 and crit["ChainDom"] <= 0.5:
            out["rule"], out["family"] = "R3", "ring"
            out["why"] = ("L_main=%d <= 8, k_core=%d, ChainDom=%.2f" %
                          (crit["L_main"], crit["k_core"], crit["ChainDom"]))
        else:
            out["rule"], out["family"] = "R5", "spine-wing"
            out["why"] = ("remainder: L_main=%d, k_core=%d, Br=%.2f" %
                          (crit["L_main"], crit["k_core"], crit["Br"]))
        return out
    # R1/R2 domain: measure the axial-web construction
    from . import axialweblayout as _aw
    why = {}
    plan = _aw.detect_axial_web(graph, why=why)
    ax_norm = None
    sym = None
    on_line = []
    if plan is not None:
        try:
            sorted_nodes = sorted(graph.node_ids())
            pos, y, meta = _aw.place_axial_web(plan, sorted_nodes, widths,
                                               card_h, cfg, edges)
            ax_norm, _raw = axis_adherence_px(pos, y, plan["axis"], widths)
            on_line = list(meta.get("axial_web", {}).get("on_line") or [])
            sym, _un, _tot = line_mirror_sym(pos, y, edges, plan["axis"],
                                             on_line=on_line)
        except Exception:
            plan = None
            ax_norm = None
            sym = None
    if plan is not None and ax_norm is not None and ax_norm <= AX_MAX_PX \
            and sym is not None and sym <= SYM_MAX:
        out["rule"], out["family"] = "R1", "axial-web"
        out["plan"] = plan
        out["why"] = ("L_main=%d k_core=%d Ax=%.1fpx Sym=%.3f" %
                      (crit["L_main"], crit["k_core"], ax_norm, sym))
    else:
        out["rule"], out["family"] = "R2", "flow-grid"
        out["plan"] = {"chain": topo["chain"]}
        out["why"] = ("L_main=%d k_core=%d; " % (crit["L_main"], crit["k_core"])
                      + ("axial rejected: Ax=%s Sym=%s" %
                         (("%.1fpx" % ax_norm) if ax_norm is not None
                          else "n/a", ("%.3f" % sym) if sym is not None
                          else "n/a")))
    crit["Ax"] = round(ax_norm, 2) if ax_norm is not None else None
    crit["Sym"] = round(sym, 4) if sym is not None else None
    return out
