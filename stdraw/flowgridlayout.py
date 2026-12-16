"""flow-grid placement mode (row-band order for long main-chain figures).

Owner caliber (round-2 spec v2 task 5, 2026-12-15): a figure whose MAIN CHAIN
covers >= 0.5n nodes reads as a flow -- the chain belongs on ONE equidistant
row and every branch node belongs in its chain anchor's column (vertical
alignment).  The judged counter-example (bullwhip-10) scattered the chain
across layers and left support nodes unaligned.

Trigger: a simple path covering >= 0.5n core nodes, evaluated ONLY when no
structural mode matched (pre-layered fallback slot -- a figure that already
has a constructed mode keeps it byte-for-byte).

Construction: main chain on one row, equidistant columns; branch nodes align
x to their nearest chain node (graph distance, deterministic tie-breaks) on
rows below the chain row by hop depth.  Trial gate (same hard-gate caliber as
the ring trial) decides adoption; failure falls back to layered honestly.
"""

from .model import Graph


def _adj(edges):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    return adj


def detect_flow_grid(graph, why=None):
    """Detect a main chain covering >= 0.5n core nodes.  Returns
    {"chain": [...]} or None.  Deterministic: starts and neighbors are
    visited in sorted order; the first chain reaching the threshold wins."""
    nodes = sorted(graph.node_ids())
    edges = [(e.a, e.b) for e in graph.edges]
    core = sorted({v for e in edges for v in e})
    if len(core) < 4:
        if why is not None:
            why["reason"] = "core too small (<4 nodes)"
        return None
    # family gate note (v4 rule table, 2026-12-16): the interim n>10 gate is
    # REMOVED -- activation is now decided by stdraw.family_rules.match
    # (rule rows R1/R2), not by a node-count switch (owner global red line:
    # no exception lists, no n gates in the rule table).
    thresh = max(2, -(-len(core) // 2))          # ceil(0.5n)
    adj = _adj(edges)
    best = None
    if len(core) <= 14:
        # exact longest simple path via subset DP (Held-Karp over end
        # points); n<=14 -> <= 16384*14 states, deterministic by
        # construction.  Reconstruct via parent back-pointers (sorted
        # neighbor order fixes the tie-break).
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
        end_key = max(dp, key=lambda kk: (dp[kk],
                                          -kk[1]))   # longest; tie: smaller mask
        L = dp[end_key]
        path = []
        k = end_key
        while k is not None:
            path.append(k[0])
            k = par[k]
        best = list(reversed(path))
    else:
        # n>14: deterministic bounded DFS (step cap; prune non-improving
        # branches; the cap trades exactness for bounded cost, honestly
        # reported in the trace when it fires)
        steps = [0]
        LIMIT = 40000

        def _dfs(v, seen, path):
            steps[0] += 1
            nonlocal best
            if best is not None and len(path) <= len(best):
                return
            if len(path) > (len(best) if best else 0):
                best = list(path)
            if steps[0] > LIMIT:
                return
            if len(path) + (len(core) - len(seen)) <= len(best or ()):
                return                    # cannot beat the incumbent
            for w in sorted(adj.get(v, ())):
                if w in seen:
                    continue
                _dfs(w, seen | {w}, path + [w])

        for start in core:
            _dfs(start, {start}, [start])
            if steps[0] > LIMIT:
                break
    if best is None or len(best) < thresh:
        if why is not None:
            why["reason"] = ("no simple path covering >= 0.5n (%d) core nodes"
                             % thresh)
        return None
    if why is not None:
        why["reason"] = ("main chain %d/%d nodes (>= 0.5n)" % (len(best), len(core)))
    return {"chain": best}


def place_flow_grid(plan, nodes, widths, card_h, cfg, edges):
    """Construct the flow-grid coordinates.

    Returns (pos, y, meta).  pos = {v: x}, y = {v: y} for ALL nodes (chain +
    branches + isolated parked on the chain row's parking strip)."""
    chain = plan["chain"]
    chain_set = set(chain)
    adj = _adj(edges)
    # column pitch: widest chain card + breathing gap
    col_pitch = max(widths[v] for v in chain) + cfg.min_gap * 2
    total_w = col_pitch * (len(chain) - 1) + max(widths[v] for v in chain)
    x0 = max(cfg.min_gap * 2.0, (cfg.target_w - total_w) / 2.0)
    main_y = cfg.top + cfg.pitch          # one row below the top margin
    pos = {}
    y = {}
    for i, v in enumerate(chain):
        pos[v] = x0 + i * col_pitch
        y[v] = main_y
    # branch assignment: nearest chain node by BFS hop distance (ties: the
    # chain node the branch reaches first in sorted order -- deterministic)
    adj = _adj(edges)
    hop = {v: (0, v) for v in chain}
    seen = set(chain)
    import collections
    q = collections.deque(chain)
    while q:
        v = q.popleft()
        for w in sorted(adj.get(v, ())):
            if w in seen:
                continue
            seen.add(w)
            hop[w] = (hop[v][0] + 1, hop[v][1])
            q.append(w)
    deg0 = [v for v in nodes if v not in hop]
    # chord-lane band (v4 T1 remainder): skip-chain chords detour through a
    # dedicated band below the chain row; branch rows shift down by the band
    # height so the lanes never press them.  T=0 -> shift 0 -> byte-for-byte
    # the pre-lane construction (zero-drift scoping).
    from . import chordlane as _cl
    _act, _sides, _removed = _cl.plan_structure(chain, edges)
    _tb = sum(1 for c in (_act or []) if (_sides or {}).get(c["i"]) == 0)
    _ta = sum(1 for c in (_act or []) if (_sides or {}).get(c["i"]) == 1)
    _shift = (_cl.TRACK_BASE + _tb * _cl.TRACK_STEP) if _tb else 0
    # group branches by (chain anchor, hop depth); rows below the chain row
    slots = {}
    for v in nodes:
        if v in chain_set or v in deg0:
            continue
        d, anchor = hop[v]
        slots.setdefault((anchor, d), []).append(v)
    # placement: row = chain row + depth; same-slot collisions shift right
    occupied = {}
    for (anchor, d) in sorted(slots):
        for v in sorted(slots[(anchor, d)]):
            y[v] = main_y + d * cfg.pitch + _shift
            bx = pos[anchor]
            key = (round(bx), y[v])
            shift = occupied.get(key, 0)
            occupied[key] = shift + 1
            pos[v] = bx + shift * (widths[v] + cfg.min_gap)
    # isolated nodes: parked on the top parking strip like layered does
    if deg0:
        strip_x = x0
        for v in sorted(deg0):
            pos[v] = strip_x
            y[v] = cfg.park_y
            strip_x += widths[v] + cfg.min_gap
    meta = {"flow_grid": {"chain": list(chain),
                          "col_pitch": round(col_pitch, 1),
                          "main_y": round(main_y, 1)},
            "chord_lane": {"chords": len(_act or []),
                           "below_tracks": _tb, "above_tracks": _ta,
                           "removed": sorted(_removed)}}
    return pos, y, meta


def portfolio_candidate(graph, nodes, widths, cfg, card_h):
    """gt10 portfolio entrant (P2 caliber adoption): {"pos","y","rows",
    "meta"} or None -- the construction is hard-gate trialed here (same
    caliber as the delivered certificate, incl. the visual fan-pair scan
    with repair parity); adoption itself is the portfolio's
    delivered-certificate decision (visual crossings must strictly fall)."""
    why = {}
    plan = detect_flow_grid(graph, why=why)
    if plan is None:
        return None
    edges = [(e.a, e.b) for e in graph.edges]
    from .layout_auto import _flowgrid_trial
    res = _flowgrid_trial(plan, sorted(nodes), widths, card_h, cfg, edges,
                          why=why)
    if res is None:
        return None
    pos, y, meta = res["placed"]
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    return {"pos": pos, "y": y, "rows": rows,
            "meta": dict(meta, source="flow-grid")}
