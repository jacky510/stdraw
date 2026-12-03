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
  * a shape is feasible when some candidate of that family passes the
    absolute hard gates on the delivered canvas (other routes fixed): box
    press 0, no crossing, edge-box clearance >= router.cl, anchor angle
    >= 20 degrees;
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
from .routing import ARC_KS, adaptive_arc_k, quad_points

DENSE_MIN_DEG = 10
LINE_KINDS = ("line", "straight")
POLY_KINDS = {"vg", "poly", "lane", "detour", "waypoints", "wrap"}
STYLES = ("line", "arc", "poly")     # generic shapes; lens / rail are pair forms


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


def feasible(router, i, routes, cand_iter, chord, band, forced, table=None):
    """Any candidate of this shape family that passes the hard-gate summary
    on the delivered canvas (other routes fixed); returns its style or None.

    ``band`` selects the curvature caliber of an arc candidate: "arc" = the
    table's curvature band (relative band + absolute floor), "lens" = the
    readable floor only, "none" = no band (line / poly)."""
    table = table or _TABLE
    for cand in cand_iter:
        kind, pts = cand[0], cand[1]
        style = style_of_kind(kind)
        sandbox = dict(routes)
        sandbox[i] = {"points": [list(p) for p in pts], "kind": kind}
        press, min_clr, ang_min, cross, _msep = router._edge_stats(i, sandbox)
        if press or cross:
            continue
        if min_clr is not None and min_clr < router.cl - 1e-6:
            continue
        if ang_min < 20.0:
            continue
        if style == "arc" and band != "none":
            sv = sag(pts, cand[4] if len(cand) > 4 else None)
            if band == "lens":
                if sv < table.MIN_ABS_SAG:
                    continue
            elif not table.sag_ok(sv, chord, forced=forced):
                continue
            length = sum(math.dist(pts[k], pts[k + 1])
                         for k in range(len(pts) - 1))
            if not table.length_ok(length, chord, style="arc", forced=forced):
                continue
        return style
    return None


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


def measure_edge(router, routes, i, loops, ctx, nodes, cands, table=None):
    """Facts, table verdict and canonical delivered style of edge i."""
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

    def is_line(c):
        return c[0] in LINE_KINDS

    def is_arc(c):
        return c[0] == "arc"

    straight_ok = feasible(router, i, routes,
                           (c for c in cands if is_line(c)),
                           chord_len, "none", False, table) is not None
    forced = not straight_ok
    arc_ok = feasible(router, i, routes,
                      (c for c in cands if is_arc(c)), chord_len,
                      "lens" if off_axis_pair else "arc", forced,
                      table) is not None
    poly_ok = feasible(router, i, routes,
                       (c for c in cands if not is_line(c) and not is_arc(c)),
                       chord_len, "none", False, table) is not None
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
