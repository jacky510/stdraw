"""axial-web placement mode (line-first family, founder fixture:
benchmarks/manual/tragedycloud-manual-layout.json, round-2 spec v3 task C).

The owner's hand-drawn reading of the tragedy-of-the-commons 10-node figure
is a centrally symmetric "engineering drawing": a vertical spine axis through
the main cycle's opposite pair, cycle wing nodes mirrored left/right, band
groups sharing the axis nodes' rows, and on-line nodes sitting at the
midpoint of an axis-to-wing closing line.

Trigger (pre-layered fallback slot, evaluated ONLY when no structural mode
matched -- the same zero-drift-by-construction scoping as flow-grid):
the core graph has a shortest cycle of 4..6 nodes through its max-degree
node.  Construction from that cycle:

  - axis   = the cycle pair at cycle-distance floor(|C|/2) with the highest
             combined degree (tie: smallest ids), u above v;
  - wings  = the longer arc interior nodes alternate right/left by depth;
             shorter-arc nodes mirror the same-depth longer-arc node;
  - band groups = off-cycle nodes attach to their nearest cycle node (BFS)
             and share that node's row band, sides balanced (ties: right
             first); a degree-2 node whose in/out group edges point at the
             axis node extends the axis beyond it;
  - on-line = an axis-attached node with a wing neighbor sits at the
             midpoint of the axis node and that wing node (calibration:
             regulation at (505,510), fixture midpoint (507,513)).

Adoption is the trial gate's decision (same hard-gate caliber as the ring
trial); failure falls back to layered honestly.
"""

import collections
import math


def _adj(edges):
    adj = {}
    for a, b in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    return adj


def _shortest_cycle_via(x, a, adj):
    """Shortest cycle x-a-...-x forced through the edge (x, a): BFS from a
    back to x without reusing that edge.  Returns [x, ..., x] or None."""
    prev = {a: None}
    q = collections.deque([a])
    while q:
        v = q.popleft()
        for w in sorted(adj.get(v, ())):
            if w == x and v != a:
                path = [v]
                while prev[path[-1]] is not None:
                    path.append(prev[path[-1]])
                path.reverse()            # a ... v
                return [x] + path + [x]
            if w in prev or w == x:
                continue
            prev[w] = v
            q.append(w)
    return None


def _shortest_cycle_through(x, adj):
    """Shortest simple cycle through node x (BFS per neighbor); returns the
    cycle as [x, ..., x] (the node repeated at the close), or None."""
    for a in sorted(adj.get(x, ())):
        # BFS from a back to x without reusing edge (x, a)
        prev = {a: None}
        q = collections.deque([a])
        while q:
            v = q.popleft()
            for w in sorted(adj.get(v, ())):
                if w == x and v != a:
                    path = [v]
                    while prev[path[-1]] is not None:
                        path.append(prev[path[-1]])
                    path.reverse()            # a ... v
                    return [x] + path + [x]
                if w in prev or w == x:
                    continue
                prev[w] = v
                q.append(w)
    return None


def _cycles_through(x, adj, lo=4, hi=6, cap=64):
    """All simple cycles through x of length lo..hi edges (depth-limited
    DFS; dedup by frozenset; cap for determinism-bounded cost)."""
    found = []
    seen_sets = set()

    def _dfs(v, seen, path):
        # path = nodes from x to v inclusive; closing v->x yields a cycle
        # of len(path) edges
        if len(found) >= cap:
            return
        d = len(path)
        for w in sorted(adj.get(v, ())):
            if w == x:
                if lo <= d <= hi:
                    key = frozenset(path)
                    if key not in seen_sets:
                        seen_sets.add(key)
                        found.append(list(path) + [x])
                continue
            if w in seen or d >= hi:
                continue
            _dfs(w, seen | {w}, path + [w])

    _dfs(x, {x}, [x])
    return found


def detect_axial_web(graph, why=None):
    edges = [(e.a, e.b) for e in graph.edges]
    core = sorted({v for e in edges for v in e})
    if len(core) < 4:
        if why is not None:
            why["reason"] = "core too small (<4 nodes)"
        return None
    if len(core) <= 10:
        # INTERIM family gate (round-2): n>10 only -- same measured
        # conflict as flow-grid (corpus random-n10 figures carry k=4..6
        # cycles through their max-degree node just like the founder
        # fixture); n=10 activation awaits the owner ruling.
        if why is not None:
            why["reason"] = "n<=10: below the interim axial-web family gate"
        return None
    adj = _adj(edges)
    deg = {v: len(adj.get(v, ())) for v in core}
    # seed node: max degree, tie smallest id
    seed = sorted(core, key=lambda v: (-deg[v], v))[0]
    # candidate cycles: ALL 4..6-edge simple cycles through the seed;
    # score = member degree sum desc (the fixture reading picks the
    # constraint loop, i.e. the cycle through the graph's central nodes),
    # then the axis pair's combined degree desc, then shorter cycle, then
    # smallest member-id tuple
    cand = []
    for cyc in _cycles_through(seed, adj):
        k = len(cyc) - 1
        half = k // 2
        bp, bs = None, None
        for i in range(k):
            uu, vv = cyc[i], cyc[(i + half) % k]
            sc = (-(deg[uu] + deg[vv]), uu, vv)
            if bs is None or sc < bs:
                bs, bp = sc, (uu, vv)
        cand.append((-(sum(deg[m] for m in cyc[:-1]) / float(k)),
                     -(deg[bp[0]] + deg[bp[1]]), k,
                     tuple(sorted(cyc[:-1])), cyc, bp))
    if not cand:
        if why is not None:
            why["reason"] = ("no 4..6-node cycle through the max-degree node")
        return None
    cand.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
    _, _, k, _, cyc, pair = cand[0]
    # orient the axis pair along the cycle order: u = the earlier position,
    # v = the later one (arc slicing depends on it)
    if cyc.index(pair[0]) > cyc.index(pair[1]):
        pair = (pair[1], pair[0])
    u, v = pair
    # arcs between u and v in cycle order
    iu, iv = cyc.index(u), cyc.index(v)
    arc1 = [cyc[j % k] for j in range(iu + 1, iv)]
    arc2 = [cyc[j % k] for j in range(iv + 1, iu + k)]
    # arcA = the longer arc (tie: first node larger degree, then smaller id)
    def _arc_key(arc):
        if not arc:
            return (0, 0, "")
        return (-deg[arc[0]], arc[0])
    if len(arc1) > len(arc2) or (len(arc1) == len(arc2) and
                                 _arc_key(arc1) <= _arc_key(arc2)):
        arcA, arcB = arc1, arc2
    else:
        arcA, arcB = arc2, arc1
    if why is not None:
        why["reason"] = ("main cycle k=%d through %s; axis pair %s-%s "
                         "(cycle distance %d)" % (k, seed, u, v, half))
    return {"cycle": cyc[:-1], "axis": (u, v), "arcA": arcA, "arcB": arcB}


def place_axial_web(plan, nodes, widths, card_h, cfg, edges):
    cycle = plan["cycle"]
    u, v = plan["axis"]
    arcA, arcB = plan["arcA"], plan["arcB"]
    adj = _adj(edges)
    cyc_set = set(cycle)
    max_w = max(widths[c] for c in cycle)
    wing_dx = max_w + cfg.min_gap * 2.0
    cx = cfg.target_w / 2.0
    y_u = cfg.top + cfg.pitch
    y_v = y_u + 4.0 * cfg.pitch
    y_wing = (y_u + y_v) / 2.0             # depth-1 wing band
    pos, y = {}, {}
    pos[u], y[u] = cx, y_u
    pos[v], y[v] = cx, y_v
    k = max(len(arcA), len(arcB), 1)
    # wing slots: the two arcs carry FIXED sides -- the arc following the
    # cycle direction from u (arcA) sits RIGHT, the return arc (arcB) sits
    # LEFT (fixture: extraction/stock right, price left); depth d
    # interpolates y between the axis bands, the last arcA node sharing the
    # v band (fixture: stock at y=604 = scarcity's band)
    wing_slot = {}

    def _wing_xy(d, last):
        if last:
            return y_v
        return y_u + d * (y_v - y_u) / (k + 1.0)

    for d, w in enumerate(arcA, start=1):
        wing_slot[("A", d)] = ("R", _wing_xy(d, d == len(arcA)))
        pos[w] = cx + wing_dx
        y[w] = wing_slot[("A", d)][1]
    for d, w in enumerate(arcB, start=1):
        if ("A", d) in wing_slot:
            yy = wing_slot[("A", d)][1]
        else:
            yy = _wing_xy(d, d == len(arcB))
        wing_slot[("B", d)] = ("L", yy)
        pos[w] = cx - wing_dx
        y[w] = yy
    # off-cycle attachment groups (BFS nearest cycle node, deterministic)
    hop = {c: (0, c) for c in cycle}
    seen = set(cycle)
    q = collections.deque(sorted(cycle))
    while q:
        n_ = q.popleft()
        for w in sorted(adj.get(n_, ())):
            if w in seen:
                continue
            seen.add(w)
            hop[w] = (hop[n_][0] + 1, hop[n_][1])
            q.append(w)
    deg0 = [n_ for n_ in nodes if n_ not in hop]
    groups = {}
    for n_ in nodes:
        if n_ in cyc_set or n_ in deg0:
            continue
        groups.setdefault(hop[n_][1], []).append(n_)
    dir_in = {n_: set() for n_ in nodes}
    for a, b in edges:
        dir_in[b].add(a)

    def _on_axis_extension(x_, c):
        """Axis extension (fixture caliber): the node attaches to the axis
        node c and every OTHER neighbour is a non-cycle member of c's own
        attachment group (consumption: demand-only leaf pointing into the
        axis).  A node reaching outside the group (population -> stock,
        substitution -> efficiency) is a band member instead."""
        nb_all = adj.get(x_, set())
        if c not in nb_all or len(nb_all) > 2:
            return False
        for o in nb_all - {c}:
            if o in cyc_set:
                return False
            if hop.get(o, (99, None))[1] != c:
                return False
        into_c = x_ in dir_in.get(c, ())
        frm = all(o in dir_in.get(x_, ()) for o in nb_all - {c})
        return into_c and (frm or not (nb_all - {c}))

    side_count = {u: {"L": 0, "R": 0}, v: {"L": 0, "R": 0}}
    # band mirror-pair caliber (fixture): band members alternate sides as
    # mirror pairs; the starting side AVOIDS the arc side already occupying
    # that band (v band carries the last arcA node on the right -> v-band
    # members start left: efficiency/stock mirror pair)
    for _w in arcA + arcB:
        if abs(y[_w] - y[v]) < 1e-6:
            side_count[v]["R" if pos[_w] > cx else "L"] += 1
        elif abs(y[_w] - y[u]) < 1e-6:
            side_count[u]["R" if pos[_w] > cx else "L"] += 1
    for x_ in sorted(v_ for g_ in groups.values() for v_ in g_):
        c = hop[x_][1]
        if True:
            if _on_axis_extension(x_, c):
                y[x_] = (cfg.top if c == u
                         else y_v + cfg.pitch)
                pos[x_] = cx
                continue
            on_line_target = None
            if len(adj.get(x_, ())) == 2:
                # on-line (fixture caliber): a degree-2 node whose two
                # neighbours are an axis node and an arcA wing node, with an
                # OUT-edge into the wing (scarcity -> regulation ->
                # extraction), sits on the midpoint of the axis node and
                # that wing node (regulation at (505,510), fixture midpoint
                # (507,513)).  A node RECEIVING from the wing
                # (stock -> population) is a band member instead.
                _axis_nb = [w for w in sorted(adj.get(x_, ())) if w in (u, v)]
                _wing_nb = [w for w in sorted(adj.get(x_, ()))
                            if w in arcA and x_ in dir_in.get(w, ())]
                if _axis_nb and _wing_nb:
                    on_line_target = _wing_nb[0]
                    _axis_c = _axis_nb[0]
            if on_line_target is not None:
                pos[x_] = (cx + pos[on_line_target]) / 2.0
                y[x_] = (y[_axis_c] + y[on_line_target]) / 2.0
                continue
            # band member: share the anchor's row band, side balanced; an
            # edge to an already-placed off-cycle node adopts its side
            y[x_] = y[c]
            adopted = None
            for w in sorted(adj.get(x_, ())):
                if (w in pos and w not in cyc_set and w not in (u, v)
                        and abs(pos[w] - cx) > 1e-6):
                    adopted = "L" if pos[w] < cx else "R"
                    break
            if adopted is None:
                adopted = "R" if side_count[c]["R"] <= side_count[c]["L"] \
                    else "L"
            side_count[c][adopted] += 1
            slot = side_count[c]["L"] + side_count[c]["R"] - 1
            pos[x_] = cx + (wing_dx if adopted == "R" else -wing_dx) \
                + (0 if slot < 2 else (widths[x_] + cfg.min_gap)
                   * (1 if adopted == "R" else -1) * (slot // 2))
    # remaining off-cycle nodes (groups anchored on wing/arc cycle nodes):
    # share the anchor's row band, offset to the anchor's side, collision
    # shifts deterministic (never left unplaced -- the trial gate reads ALL
    # node coordinates)
    for n_ in nodes:
        if n_ in pos or n_ in deg0:
            continue
        anch = hop[n_][1]
        y[n_] = y[anch]
        side = "R" if pos[anch] > cx or (abs(pos[anch] - cx) < 1e-6
                                         and anch in arcA) else "L"
        if abs(pos[anch] - cx) < 1e-6:
            side = "L" if anch in arcB else "R"
        pos[n_] = pos[anch] + (widths[n_] + cfg.min_gap) * (1 if side == "R"
                                                            else -1)
    if deg0:
        strip_x = cfg.min_gap * 2.0
        for n_ in sorted(deg0):
            pos[n_] = strip_x
            y[n_] = cfg.park_y
            strip_x += widths[n_] + cfg.min_gap
    meta = {"axial_web": {"axis": [u, v], "cycle": list(cycle),
                          "arcA": list(arcA), "arcB": list(arcB)}}
    return pos, y, meta


def portfolio_candidate(graph, nodes, widths, cfg, card_h):
    """gt10 portfolio entrant (P2 caliber adoption): {"pos","y","rows",
    "meta"} or None -- the founder-fixture axial-web reading, hard-gate
    trialed here; adoption itself is the portfolio's delivered-certificate
    decision."""
    why = {}
    plan = detect_axial_web(graph, why=why)
    if plan is None:
        return None
    edges = [(e.a, e.b) for e in graph.edges]
    from .layout_auto import _axial_trial
    res = _axial_trial(plan, sorted(nodes), widths, card_h, cfg, edges,
                       why=why)
    if res is None:
        return None
    pos, y, meta = res["placed"]
    rows = [[v for v in nodes if y[v] == yy]
            for yy in sorted({y[v] for v in nodes})]
    return {"pos": pos, "y": y, "rows": rows,
            "meta": dict(meta, source="axial-web")}
