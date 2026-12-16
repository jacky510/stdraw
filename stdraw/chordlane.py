# -*- coding: utf-8 -*-
"""Chord lane routing for the flow-grid family (v4 plan T1 remainder).

Defect closed here (parent round-3 measurement): on an adopted flow-grid the
skip-chain chords (both endpoints on the main-chain row, index distance >= 2)
interweave below the row -- measured on bullwhip-10: 4 delivered visual
crossings among {orders->backlog, backlog->production, orders->production,
inventory->orders}.  The router's free-form detours (lens arcs + one vg hug)
have no shared lane discipline, so interlocking chords cross.

Caliber (one table, no hidden switches -- owner red line):

1.  A CHORD = an edge whose endpoints are both main-chain row nodes with
    index distance >= 2 (span >= 2).  Adjacent chain edges (span 1) stay
    straight lines.
2.  SIDES: two chords that interlock on the row (a1 < a2 < b1 < b2, no
    shared endpoint) cannot both detour on the same side of the row without
    crossing -- that is a one-line planarity fact.  The interlock graph is
    2-colored (BFS, deterministic); color 0 = the lane band BELOW the chain
    row, color 1 = the band ABOVE it.  Non-bipartite interlock (three
    mutually interlocking chords) means two bands cannot hold the figure:
    no lanes are built and the trial falls back honestly.
    Chords without any interlock default to the below band.
3.  Mutual-pair members are lanes TOGETHER (a rail pair on two parallel
    tracks, 20px apart): a lane member left to the router would be re-arced
    on the same side as its lane partner and re-create the defect.
4.  SLOT CAPACITY: every lane leg lands on the per-side standard anchor
    pool (midpoint + 2 golden points = 3 slots per horizontal side --
    corners are banned by the anchor mid-band gate).  A (node, side) group
    with more than 3 legs drops its shortest-span chord; a chord with an
    active mutual partner drops BOTH members (a half-laned pair re-arcs on
    the lane's side).  Iterated to a fixpoint.
5.  TRACKS: one chord per track; within a side the tracks stack equidistant
    (TRACK_STEP = 20px), ordered by span ascending (shortest chord nearest
    the row, longest chord deepest).  The band base clears every same-side
    router arc whose x-extent overlaps the lane extent by >= 16px, so the
    lane never grazes a partner arc.
6.  SLOT ORDER (nesting rule): a deeper chord's leg must sit outside every
    shallower chord's horizontal extent at a shared border side -- along
    the border axis, relative to a shallower chord d with remote direction
    sign(dir_d): pos(deeper) * dir_d < pos(d) * dir_d.  With <= 3 slots the
    assignment is solved by a deterministic permutation search (first
    lexicographic assignment satisfying every pair).
7.  GEOMETRY: each chord delivers a U-shaped polyline: bottom/top border
    anchor -> vertical leg -> horizontal track run -> vertical leg -> the
    partner border anchor.  The reader-visible reason is the detour itself
    (the intermediate chain cards block the direct path) -- owner line-type
    caliber, docs/chord-lane-v1.md.

All inputs are deterministic (sorted iteration, fixed tie-breaks); no RNG.
"""

from .anchors import standard_anchors

LANE_CLEAR = 16          # min gap between a track and any card edge
TRACK_STEP = 20          # equidistant track pitch inside a lane band
TRACK_BASE = 28          # nearest track offset from the row border
SLOT_POOL = 3            # horizontal-side anchor pool: mid + 2 golden


# ---------------------------------------------------------------- structure

def chain_index(chain):
    return {v: i for i, v in enumerate(chain)}


def detect_chords(chain, edges):
    """Lane candidates: both endpoints on the chain row, span >= 2.

    Returns a list of dicts sorted by edge index:
    {i, a, b, ia, ib, lo, hi, span, partner}.
    """
    ci = chain_index(chain)
    out = []
    for i, (a, b) in enumerate(edges):
        ia, ib = ci.get(a), ci.get(b)
        if ia is None or ib is None or abs(ia - ib) < 2:
            continue
        out.append({"i": i, "a": a, "b": b, "ia": ia, "ib": ib,
                    "lo": min(ia, ib), "hi": max(ia, ib),
                    "span": abs(ia - ib), "partner": None})
    by_pair = {(c["a"], c["b"]): c for c in out}
    for c in out:
        rev = by_pair.get((c["b"], c["a"]))
        if rev is not None:
            c["partner"] = rev["i"]
    return out


def _interlocks(c1, c2):
    """Strict interleave on the chain row, no shared endpoint."""
    return (c1["lo"] < c2["lo"] < c1["hi"] < c2["hi"]
            or c2["lo"] < c1["lo"] < c2["hi"] < c1["hi"])


def assign_sides(chords):
    """2-color the interlock graph.  Returns {i: 0(below)/1(above)} or
    None when the graph is not bipartite (two bands cannot hold it)."""
    idxs = [c["i"] for c in chords]
    by_i = {c["i"]: c for c in chords}
    adj = {i: [] for i in idxs}
    for a in range(len(chords)):
        for b in range(a + 1, len(chords)):
            if _interlocks(chords[a], chords[b]):
                adj[chords[a]["i"]].append(chords[b]["i"])
                adj[chords[b]["i"]].append(chords[a]["i"])
    color = {}
    for start in idxs:                      # idxs sorted -> deterministic
        if start in color:
            continue
        color[start] = 0
        queue = [start]
        while queue:
            v = queue.pop(0)
            for w in sorted(adj[v]):
                if w not in color:
                    color[w] = 1 - color[v]
                    queue.append(w)
                elif color[w] == color[v]:
                    return None
    return color


def plan_structure(chain, edges):
    """Chord selection up to slot capacity (routes-independent part).

    Returns (active_chords, sides, removed) or (None, None, []) when the
    figure carries no chords / a non-bipartite interlock graph.
    active_chords: list of chord dicts; sides: {edge_idx: 0/1}.
    """
    chords = detect_chords(chain, edges)
    if not chords:
        return None, None, []
    sides = assign_sides(chords)
    if sides is None:
        return None, None, []
    ci = chain_index(chain)
    active = {c["i"]: c for c in chords}
    removed = []
    while True:
        groups = {}
        for i, c in sorted(active.items()):
            side = sides[i]
            for v in (c["a"], c["b"]):
                groups.setdefault((v, side), []).append(c)
        full = [(len(g), key) for key, g in groups.items() if len(g) > SLOT_POOL]
        if not full:
            break
        _, key = max(full)                  # largest group; tie: (v, side) desc
        victim = sorted(groups[key],
                        key=lambda c: (c["span"], c["lo"], c["hi"], c["i"]))[0]
        drop = {victim["i"]}
        if victim["partner"] in active:
            drop.add(victim["partner"])
        for i in sorted(drop):
            removed.append(active.pop(i)["i"])
    out = [active[i] for i in sorted(active)]
    return out, sides, removed


# ---------------------------------------------------------------- geometry

def _side_anchors(pos_v, y_v, w, card_h, side):
    """The 3 horizontal-side standard anchors, x-ascending."""
    an = standard_anchors(pos_v, y_v, w / 2.0, card_h / 2.0)
    ids = ("s-g2", "s", "s-g1") if side == 0 else ("n-g1", "n", "n-g2")
    pts = {p[0]: (p[1], p[2]) for p in an}
    return [(pts[i][0], pts[i][1], i) for i in ids]


def _arc_extents(routes, edges, laneset):
    """x/y extents of the routed arcs that are NOT lane members."""
    out = []
    for i, info in routes.items():
        if i in laneset or info.get("kind") != "arc":
            continue
        pts = info["points"]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        out.append((min(xs), max(xs), min(ys), max(ys)))
    return out


def place_lanes(chain, edges, routes, pos, y, widths, card_h):
    """Build the lane routes.  Returns (constructed, info) -- constructed
    maps edge index -> route dict (kind 'poly'); info carries the band
    summary for the certificate confession.  (None, None) = no lanes.
    """
    active, sides, removed = plan_structure(chain, edges)
    if not active:
        return None, None
    ci = chain_index(chain)
    laneset = {c["i"] for c in active}
    by_i = {c["i"]: c for c in active}
    # per-side base offset: clear same-side router arcs with overlapping x
    extents = _arc_extents(routes, edges, laneset)
    row_y = y[chain[0]] if chain else 0.0
    base = {0: TRACK_BASE, 1: TRACK_BASE}
    for side in (0, 1):
        lane_ext = []
        for c in active:
            if sides[c["i"]] != side:
                continue
            xa = min(pos[c["a"]], pos[c["b"]])
            xb = max(pos[c["a"]], pos[c["b"]])
            lane_ext.append((xa, xb))
        for (ax0, ax1, ay0, ay1) in extents:
            hit = any(ax0 <= lx1 and lx0 <= ax1 for (lx0, lx1) in lane_ext)
            if not hit:
                continue
            if side == 0:
                dip = ay1 - (row_y + card_h / 2.0)
                base[side] = max(base[side], dip + LANE_CLEAR)
            else:
                rise = (row_y - card_h / 2.0) - ay0
                base[side] = max(base[side], rise + LANE_CLEAR)
    # track rank per side: span ASC (shortest nearest the row); ties:
    # (lo, hi, edge idx) -- one chord per track, equidistant
    rank = {}
    for side in (0, 1):
        members = sorted((c for c in active if sides[c["i"]] == side),
                         key=lambda c: (c["span"], c["lo"], c["hi"], c["i"]))
        for r, c in enumerate(members):
            rank[c["i"]] = r
    # track y per chord
    track_y = {}
    for c in active:
        side = sides[c["i"]]
        anchor_v = c["a"]
        ry = y[anchor_v]
        if side == 0:
            track_y[c["i"]] = ry + card_h / 2.0 + base[side] + rank[c["i"]] * TRACK_STEP
        else:
            track_y[c["i"]] = ry - card_h / 2.0 - base[side] - rank[c["i"]] * TRACK_STEP
    # slot assignment per (node, side)
    groups = {}
    for c in active:
        side = sides[c["i"]]
        for v in (c["a"], c["b"]):
            groups.setdefault((v, side), []).append(c)
    slot_of = {}                          # (edge idx, node) -> (x, y, aid)
    for (v, side), members in sorted(groups.items()):
        slots = _side_anchors(pos[v], y[v], widths[v], card_h, side)
        other = {}
        for c in members:
            o = c["b"] if c["a"] == v else c["a"]
            other[c["i"]] = ci[o] - ci[v]
        ranked = sorted(members, key=lambda c: (rank[c["i"]], c["i"]))
        # deeper chord (larger rank) must sit, along the border axis, on the
        # side of a shallower chord's leg that points AWAY from that
        # chord's extent: (pos_c - pos_d) * dir_d < 0
        import itertools
        placed = None
        for perm in itertools.permutations(range(len(slots))):
            assign = list(zip(ranked, perm))
            ok = True
            for a in range(len(assign)):
                for b in range(len(assign)):
                    ca, pa = assign[a]
                    cb, pb = assign[b]
                    if rank[ca["i"]] <= rank[cb["i"]]:
                        continue
                    d = other[cb["i"]]
                    if d == 0:
                        continue
                    if (slots[pa][0] - slots[pb][0]) * (1 if d > 0 else -1) >= 0:
                        ok = False
                        break
                if not ok:
                    break
            if ok:
                placed = assign
                break
        if placed is None:
            return None, None
        for c, pi in placed:
            slot_of[(c["i"], v)] = slots[pi]
    # U-shaped polylines (keyed by the directed edge tuple -- the delivery
    # injection channel looks up constructed.get((a, b)))
    constructed = {}
    for c in active:
        sa = slot_of[(c["i"], c["a"])]
        sb = slot_of[(c["i"], c["b"])]
        yt = track_y[c["i"]]
        pts = [[sa[0], sa[1]], [sa[0], yt], [sb[0], yt], [sb[0], sb[1]]]
        constructed[(c["a"], c["b"])] = {"kind": "poly", "points": pts}
    info = {"chords": len(active),
            "below_tracks": sum(1 for c in active if sides[c["i"]] == 0),
            "above_tracks": sum(1 for c in active if sides[c["i"]] == 1),
            "base_below": round(base[0], 1), "base_above": round(base[1], 1),
            "track_step": TRACK_STEP, "removed": sorted(removed)}
    return constructed, info
