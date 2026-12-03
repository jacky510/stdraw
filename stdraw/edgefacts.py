# -*- coding: utf-8 -*-
"""Joint decision-table facts measured on a delivered canvas.

One instrument for the conformance probe and the routing-exit veto
(``layout_auto._table_veto``): the feasibility of the three shapes, the
canonical delivered style and the table verdict of one edge are computed
here, on the canvas as delivered, so the two cannot drift apart.  Nothing
here mutates the router or the routes.

Node convention: ``nodes`` maps id -> (x, y, w, h) with (x, y) the box
CENTRE and the FULL size (the Router convention; layout.json nodes carry
the same centre coordinates).

Caliber:
  * sag = bulge of the quadratic Bezier at t = 0.5 = half the distance from
    the control point to the chord midpoint (the middle sampled point lies
    ON the curve and is not a control point);
  * the straight and the arc shape are SERVABLE on a canvas when the
    routing-exit veto would accept one of their candidates there
    (``veto_gate``: both endpoints on the 16 standard anchors, the router's
    evaluation in honest mode, the table's hard gates read absolutely --
    box press 0, crossings 0 in the router's, the sibling and the visual
    caliber, clearance, departure angle, pair separation -- and own-box
    intrusion / line coincidence not above the delivered route).  The
    table's feasibility facts are exactly that, so a verdict on an
    owner-ruled row is servable by construction and ``servable_style``
    hands the veto the very candidates the facts were measured on.  Line and arc candidates are the DELIVERABLE
    ones (``serve_candidates``: on the delivered endpoints while those sit
    on the standard anchors, then on the boxes' standard connection points
    -- never an anchor another edge claims); the raw production pool
    attaches on the box border, cannot pass the certificate's
    anchors_standard gate, and does not count (measured: six loop-member
    arcs were judged "straight is feasible" only through +-20px pool
    offsets, where the 16-anchor set offers 0 and +-10.6px on a 96px side);
  * the detour shape is the exception -- the veto serves no detour, so
    ``poly_ok`` only says that some candidate of the production pool clears
    the four absolute gates (``poly_feasible``); a detour verdict is
    registered, never enforced;
  * arc band: non-mutual arcs obey the table's curvature band (with the
    forced exemption when no straight chord clears the gates); an off-axis
    mutual pair obeys the readable floor only (``MIN_ABS_SAG``);
  * axis = the most-populated x column of node centres (>= 2 nodes within
    0.5px); an edge is on-axis when both boxes sit on it;
  * dense hub = pure topology, max node degree >= DENSE_MIN_DEG.
"""
from __future__ import annotations

import math

from . import edgestyle as _TABLE
from .gates import TABLE_VETO, GateBaseline, edge_gate_check
from .routing import ARC_KS, adaptive_arc_k, quad_points

DENSE_MIN_DEG = 10
LINE_KINDS = ("line", "straight")
POLY_KINDS = {"vg", "poly", "lane", "detour", "waypoints", "wrap"}


def style_of_kind(kind):
    """Canonical table style of a route / candidate kind."""
    if kind in LINE_KINDS:
        return "line"
    if kind == "arc":
        return "arc"
    return "poly"


def axis_column(nodes):
    """Most-populated x column of node centres (>= 2 nodes, 0.5px)."""
    cols = {}
    for v, p in nodes.items():
        cx = p[0]
        hit = None
        for cx0 in cols:
            if abs(cx0 - cx) <= 0.5:
                hit = cx0
                break
        if hit is None:
            cols[cx] = 1
        else:
            cols[hit] += 1
    best, n = None, 1
    for cx0, k in cols.items():
        if k >= 2 and k > n:
            best, n = cx0, k
    return best


def on_axis(nodes, v, axis_x, tol=0.5):
    return axis_x is not None and abs(nodes[v][0] - axis_x) <= tol


def loop_facts(loops, a, b):
    """(member, chord): is the edge a member of a declared loop, and do both
    ends sit inside one loop while skipping >= 1 node of it?"""
    member, chord = False, False
    for lp in loops:
        seq = list(lp.nodes)
        for k in range(len(seq)):
            u, v = seq[k], seq[(k + 1) % len(seq)]
            if {a, b} == {u, v}:
                member = True
        members = set(seq)
        if a in members and b in members and not member:
            gap = abs(seq.index(a) - seq.index(b)) if a in seq and b in seq else 99
            if gap >= 2:
                chord = True
    return member, chord


def sag(pts, ctrl):
    """Bulge of a quadratic Bezier at t = 0.5."""
    mid = ((pts[0][0] + pts[-1][0]) / 2.0, (pts[0][1] + pts[-1][1]) / 2.0)
    if ctrl is None:
        # no control point at hand: the middle sampled point lies ON the curve
        return math.dist(pts[len(pts) // 2], mid)
    return math.dist(ctrl, mid) / 2.0


def delivered_style(route, off_axis_pair=False, table=None):
    """Canonical delivered style in the table's vocabulary.

    Owner caliber 2026-12-02: line -> "line", EXCEPT an off-axis mutual pair
    member delivered straight -> "rail" (qualified lens-offset-pair); arc ->
    "arc", EXCEPT off-axis mutual: "lens" only while its sag reaches
    MIN_ABS_SAG, else "rail"; any polyline kind -> "poly"."""
    table = table or _TABLE
    kind = route.get("kind", "line")
    if kind in LINE_KINDS:
        return "rail" if off_axis_pair else "line"
    if kind == "arc":
        if off_axis_pair:
            sv = sag(route.get("points") or [], route.get("ctrl"))
            return "lens" if sv >= table.MIN_ABS_SAG else "rail"
        return "arc"
    if kind in POLY_KINDS:
        return "poly"
    if kind.startswith("lens"):
        return "lens"
    return kind


def on_standard_anchor(n, pt, tol=0.75):
    """Does ``pt`` sit on one of the box's 16 standard connection points?
    Same caliber as the certificate's anchors_standard gate (0.75px);
    ``n`` is the Router's (cx, cy, half_w, half_h)."""
    from .anchors import standard_anchors
    for _aid, ax, ay in standard_anchors(n[0], n[1], n[2], n[3]):
        if abs(ax - pt[0]) <= tol and abs(ay - pt[1]) <= tol:
            return True
    return False


def claimed_anchors(n, pts, tol=0.75):
    """Ids of the box's standard anchors that any of ``pts`` sits on (the
    endpoints other edges attach with); such an anchor is not free."""
    from .anchors import standard_anchors
    out = set()
    for aid, ax, ay in standard_anchors(n[0], n[1], n[2], n[3]):
        for p in pts:
            if abs(ax - p[0]) <= tol and abs(ay - p[1]) <= tol:
                out.add(aid)
                break
    return out


def edge_endpoints(edges, routes, i):
    """(ends_a, ends_b): the endpoints the OTHER edges attach to the two
    boxes of edge i with."""
    a, b = edges[i]
    ends_a, ends_b = [], []
    for k, o in routes.items():
        if k == i:
            continue
        x, y = edges[k]
        if x == a:
            ends_a.append(o["points"][0])
        elif y == a:
            ends_a.append(o["points"][-1])
        if x == b:
            ends_b.append(o["points"][0])
        elif y == b:
            ends_b.append(o["points"][-1])
    return ends_a, ends_b


def serve_candidates(router, routes, i, edges, style, mutual=False):
    """DELIVERABLE candidates of ``style`` for edge i: on the delivered
    endpoints first (no anchor move; only while those sit on the 16 standard
    anchors), then on the boxes' standard connection points -- the facing
    side's midpoint and golden points, never an anchor another edge already
    claims.  Everything here sits on the standard anchors, so it can pass
    the certificate's anchors_standard gate; the raw production pool cannot
    (its anchors sit on the box border), which is why the facts and the
    veto both draw their line / arc candidates from here.  Empty for any
    other style."""
    if style not in ("line", "arc"):
        return []
    a, b = edges[i]
    ends_a, ends_b = edge_endpoints(edges, routes, i)
    occ_a = claimed_anchors(router.N[a], ends_a)
    occ_b = claimed_anchors(router.N[b], ends_b)
    pts = routes[i].get("points") or []
    on_std = (len(pts) >= 2
              and on_standard_anchor(router.N[a], pts[0])
              and on_standard_anchor(router.N[b], pts[-1]))
    return (delivered_endpoint_candidates(routes[i], style, mutual) if on_std
            else []) + standard_anchor_candidates(
                router.N[a], router.N[b], style, mutual,
                free_a=lambda aid: aid not in occ_a,
                free_b=lambda aid: aid not in occ_b)


def canvas_context(nodes, edges):
    """Per-canvas facts: the axis column and the dense-hub topology."""
    axis_x = axis_column(nodes)
    deg = {v: 0 for v in nodes}
    for a, b in edges:
        if a in deg:
            deg[a] += 1
        if b in deg:
            deg[b] += 1
    hub = max(deg, key=deg.get) if deg else None
    return {"axis_x": axis_x, "hub": hub,
            "dense": bool(deg) and max(deg.values()) >= DENSE_MIN_DEG}


def pool_candidates(router, i):
    """The production candidate pool of edge i (legacy path: no presets)."""
    a, b = router.edges[i]
    return list(router._candidates(a, b, i))


def visual_crossings(router, routes, i):
    """Visual crossings (the certificate's caliber, Router._poly_cross) that
    involve edge i: strict intersections with every other route,
    shared-endpoint pairs included.  With every other route fixed this is
    one edge's sweep instead of the canvas-wide pair loop."""
    pts = routes[i]["points"]
    return sum(1 for k, o in routes.items()
               if k != i and router._poly_cross(pts, o["points"]))


def veto_gate(router, routes, i):
    """The routing-exit veto's acceptance test for candidates of edge i
    against the canvas as it stands (every other route fixed): returns
    ``accept(cand) -> (score, info)`` when the candidate passes every gate,
    None otherwise.  Gates, in order: both endpoints on the 16 standard
    anchors (the certificate's anchors_standard caliber); the router
    evaluates the candidate in honest mode (the standard anchors sit 3px
    inside the border, which the legacy outright rejection would refuse --
    the own-box gates below keep the line body out of the box); the gates
    of gates.TABLE_VETO with the table's hard gates read ABSOLUTELY -- box
    press 0, crossings 0 (the router's count capped at 0 and sibling
    crossings at 0: a shape is feasible only on a clean slot, never "no
    worse than the delivered route"), edge-box clearance, departure angle,
    mutual-pair separation, certificate departure angle -- and the two
    readability measures read against the delivered route (own-box
    intrusion and line-line coincidence not up); and 0 visual crossings on
    the edge (the certificate's caliber, shared-endpoint pairs included)."""
    a, b = router.edges[i]
    base = {}
    for k, o in routes.items():
        if k == i:
            continue
        s = list(zip(o["points"][:-1], o["points"][1:]))
        bb = [(min(p[0], q[0]), min(p[1], q[1]),
               max(p[0], q[0]), max(p[1], q[1])) for p, q in s]
        base[k] = (s, bb)
    bl = GateBaseline(stats={i: router._edge_stats(i, routes)},
                      own={i: router._own_press(i, routes)},
                      sib={i: 0},              # zero, not the delivered count
                      coi={i: router._coincide_max_span(i, routes)},
                      cross_cap={i: 0})        # ditto

    def accept(cand):
        if not (on_standard_anchor(router.N[a], cand[2])
                and on_standard_anchor(router.N[b], cand[3])):
            return None
        sc, info = router._evaluate(cand, a, b, base, None, True)
        if info is None:
            return None
        trial = dict(routes)
        trial[i] = info
        if not edge_gate_check(router, i, trial, bl, TABLE_VETO):
            return None
        if visual_crossings(router, trial, i):
            return None
        return sc, info

    return accept


def in_band(cand, chord, band, forced, table):
    """Does an arc candidate obey the curvature band ``band``?  "arc" = the
    table's band (relative band + absolute floor, the forced exemption
    from the upper bound), "lens" = the readable floor only, "none" = no
    band (line candidates)."""
    if band == "none":
        return True
    pts = cand[1]
    sv = sag(pts, cand[4] if len(cand) > 4 else None)
    if band == "lens":
        return sv >= table.MIN_ABS_SAG
    length = sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
    return (table.sag_ok(sv, chord, forced=forced)
            and table.length_ok(length, chord, style="arc", forced=forced))


def shape_servable(router, routes, i, style, mutual, off_axis_pair,
                   chord_len, straight_ok, table=None, first=False):
    """[(score, info)] of the candidates of one shape (line / arc) the veto
    accepts for edge i, in candidate order -- the table's feasibility facts
    are "is this list non-empty".  ``straight_ok`` is the straight fact
    (it decides the arc band's forced exemption); ``first`` stops at the
    first accepted candidate, which is all the facts need, while the veto
    collects them all to pick the first minimum score."""
    table = table or _TABLE
    band = {"line": "none", "arc": "lens" if off_axis_pair else "arc"}[style]
    return servable(veto_gate(router, routes, i),
                    serve_candidates(router, routes, i, router.edges, style,
                                     mutual),
                    chord_len, band, not straight_ok, table, first=first)


def servable(accept, cand_iter, chord, band, forced, table=None,
             first=False):
    """The accepted candidates of ``cand_iter`` under ``accept``
    (``veto_gate``'s test); an arc candidate must obey the curvature band
    ``band`` as well (``in_band``)."""
    table = table or _TABLE
    out = []
    for cand in cand_iter:
        if cand[0] == "arc" and not in_band(cand, chord, band, forced, table):
            continue
        ok = accept(cand)
        if ok is not None:
            out.append(ok)
            if first:
                break
    return out


def servable_style(router, routes, i, facts, style, table=None):
    """The veto's pool: every candidate of the table's ``style`` the veto
    accepts for edge i -- the facts' own generator, band and forced flag,
    so the verdict stays servable by construction; [] for a detour or a
    pair form."""
    if style not in ("line", "arc"):
        return []
    na, nb = router.N[facts.a], router.N[facts.b]
    return shape_servable(
        router, routes, i, style, facts.mutual,
        facts.mutual and not facts.axis,
        math.hypot(nb[0] - na[0], nb[1] - na[1]), facts.straight_ok,
        table)


def poly_feasible(router, i, routes, cands):
    """Does some detour of the production pool clear the four absolute hard
    gates on the canvas (other routes fixed): box press 0, no crossing,
    edge-box clearance >= router.cl, anchor angle >= 20 degrees?  Raw pool
    only -- the veto serves no detour (a detour's anchors sit on the box
    border and fail the certificate's anchors_standard gate), so this fact
    registers a detour verdict; none gets enforced."""
    for cand in cands:
        if style_of_kind(cand[0]) != "poly":
            continue
        sandbox = dict(routes)
        sandbox[i] = {"points": [list(p) for p in cand[1]], "kind": cand[0]}
        press, min_clr, ang_min, cross, _msep = router._edge_stats(i, sandbox)
        if press or cross:
            continue
        if min_clr is not None and min_clr < router.cl - 1e-6:
            continue
        if ang_min < 20.0:
            continue
        return True
    return False


def measure_edge(router, routes, i, loops, ctx, nodes, cands=None, table=None):
    """Facts, table verdict and canonical delivered style of edge i.  The
    straight and arc facts are ``shape_servable`` (non-empty) on the canvas
    as it stands; the veto then draws its pool from ``servable_style``.
    The detour fact needs the production pool; without ``cands`` the pool
    is generated only when the table consults the detour at all -- after
    the straight chord failed (the veto's path; on a straight-servable edge
    the detour fact then reads False, unused)."""
    table = table or _TABLE
    a, b = router.edges[i]
    mutual = router.eidx.get((b, a)) is not None
    member, chord = loop_facts(loops, a, b)
    ax = bool(on_axis(nodes, a, ctx["axis_x"])
              and on_axis(nodes, b, ctx["axis_x"]))
    off_axis_pair = mutual and not ax
    hub_edge = ctx["dense"] and (a == ctx["hub"] or b == ctx["hub"])
    chord_len = math.hypot(nodes[b][0] - nodes[a][0],
                           nodes[b][1] - nodes[a][1])

    def serv(style, straight_ok):
        return shape_servable(router, routes, i, style, mutual,
                              off_axis_pair, chord_len, straight_ok, table,
                              first=True)

    straight_ok = bool(serv("line", False))
    arc_ok = bool(serv("arc", straight_ok))
    if straight_ok and cands is None:
        poly_ok = False
    else:
        poly_ok = poly_feasible(router, i, routes,
                                cands if cands is not None
                                else pool_candidates(router, i))
    facts = table.EdgeFacts(a=a, b=b, axis=ax, mutual=mutual,
                            mutual_role="first", loop_member=member,
                            loop_chord=chord, dense_hub=hub_edge,
                            straight_ok=straight_ok, arc_ok=arc_ok,
                            poly_ok=poly_ok,
                            rail_ok=bool(off_axis_pair and straight_ok))
    return facts, table.decide(facts), delivered_style(routes[i], off_axis_pair,
                                                       table)


def style_candidates(cands, style):
    """The candidates of one canonical style, in pool order."""
    return [c for c in cands if style_of_kind(c[0]) == style]


def _arc_ladder(p0, p1, mutual):
    """The engine's curvature ladder bulging from p0 to p1 (adaptive k +
    ARC_KS), both sides; a mutual pair takes the engine's single side."""
    dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    if dist <= 1e-9:
        return []
    ux, uy = -(p1[1] - p0[1]) / dist, (p1[0] - p0[0]) / dist
    mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
    out = []
    for k in tuple(dict.fromkeys((adaptive_arc_k(dist),) + ARC_KS)):
        for s in ((1,) if mutual else (1, -1)):
            ctrl = [mx + ux * k * dist * s, my + uy * k * dist * s]
            out.append(("arc", quad_points(p0, ctrl, p1), p0, p1, ctrl))
    return out


def delivered_endpoint_candidates(route, style, mutual=False):
    """Style candidates on the DELIVERED endpoints: the straight chord, or
    the curvature ladder bulging from them (the engine's own ladder and
    side convention).  Their anchors are the delivered ones, so the
    16-anchor membership of the delivery carries over unchanged."""
    pts = route.get("points") or []
    if len(pts) < 2:
        return []
    p0, p1 = [float(pts[0][0]), float(pts[0][1])], \
        [float(pts[-1][0]), float(pts[-1][1])]
    if style == "line":
        return [("line", [p0, p1], p0, p1)]
    if style != "arc":
        return []
    return _arc_ladder(p0, p1, mutual)


def facing_side(na, nb):
    """The side of box ``a`` facing box ``b`` (edge placement rules v1,
    rule 1): the vertical sides when |dy| >= |dx|, the horizontal ones
    otherwise; a 10% tie goes vertical.  ``na`` / ``nb`` are the Router's
    (cx, cy, half_w, half_h)."""
    dx, dy = nb[0] - na[0], nb[1] - na[1]
    adx, ady = abs(dx), abs(dy)
    tie = adx and ady and abs(adx - ady) <= 0.10 * max(adx, ady)
    if tie or ady >= adx:
        return "s" if dy >= 0 else "n"
    return "e" if dx >= 0 else "w"


def side_anchors(n, side):
    """[(id, (x, y))] of one side's midpoint and golden points (the
    standard 16-anchor set), in ANCHOR_IDS order."""
    from .anchors import standard_anchors
    by = {p[0]: (p[1], p[2])
          for p in standard_anchors(n[0], n[1], n[2], n[3])}
    return [(aid, by[aid]) for aid in (side, side + "-g1", side + "-g2")]


def standard_anchor_candidates(na, nb, style, mutual=False,
                               free_a=None, free_b=None):
    """Style candidates on the boxes' standard connection points: the
    facing side's midpoint and golden points at each end (rules 1 + 2 of
    the edge placement rules), midpoint first.  This is the anchor choice
    the table implies -- a straight line wants the midpoint slot, an arc a
    slot it can bulge from -- so a served line does not have to live on
    the arc's anchors.  ``free_a`` / ``free_b`` receive an anchor id and
    tell whether this edge may claim it (occupancy); None = every anchor."""
    if style not in ("line", "arc"):
        return []
    take = lambda t, free: free is None or free(t[0])
    sa = [t for t in side_anchors(na, facing_side(na, nb))
          if take(t, free_a)]
    sb = [t for t in side_anchors(nb, facing_side(nb, na))
          if take(t, free_b)]
    out = []
    for _ida, pa in sa:
        for _idb, pb in sb:
            pa, pb = [float(pa[0]), float(pa[1])], \
                [float(pb[0]), float(pb[1])]
            if style == "line":
                out.append(("line", [pa, pb], pa, pb))
            else:
                out.extend(_arc_ladder(pa, pb, mutual))
    return out
