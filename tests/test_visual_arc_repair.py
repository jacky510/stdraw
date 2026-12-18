# -*- coding: utf-8 -*-
"""visual_arc_repair unit tests (fan blind-spot arc replan).

final_crossing_pairs exempts pairs sharing an endpoint node, so an arc
that strictly crosses one of its own fan siblings scores 0 there while
the certificate visual_crossings_zero hard gate still fails.  The
repair replans only such arcs from the 12 non-corner standard anchors of
both endpoint boxes and accepts a replacement only when every hard gate
on the arc is clean, it has 0 strict crossings with every other edge,
no line coincidence, and R0 anchor allocation is compliant (freeing
conflicting same-side neighbour slots by minimal gated moves when
needed).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw.anchors import standard_anchors  # noqa: E402
from stdraw.routing import Router, quad_points  # noqa: E402

# Regression fixture: the random-n10-i03 box centres and delivered
# edge endpoints (pre-repair state, ring-cycle placement).  The
# N05->N06 arc bows up over the top and crosses three fan siblings.
_NODES = {
    "N00": (316, 238), "N01": (366, 70), "N02": (332, 306),
    "N03": (630, 400), "N04": (454, 410), "N05": (102, 400),
    "N06": (578, 172), "N07": (154, 172), "N08": (484, 584),
    "N09": (248, 584),
}
_ENDS = {
    ("N00", "N05"): ((276.9382716049383, 260.0), (111.0, 378.0)),
    ("N00", "N06"): ((364.0, 227.0), (530.0, 181.0)),
    ("N01", "N06"): ((375.0, 92.0), (532.2745098039215, 150.0)),
    ("N01", "N07"): ((357.0, 92.0), (199.72549019607843, 150.0)),
    ("N02", "N05"): ((284.0, 317.0), (150.0, 389.0)),
    ("N02", "N06"): ((380.0, 295.0), (560.0, 194.0)),
    ("N03", "N06"): ((624.9824561403509, 378.0), (596.0, 194.0)),
    ("N03", "N08"): ((639.0, 422.0), (501.45652173913044, 562.0)),
    ("N03", "N09"): ((621.0, 422.0), (266.0, 562.0)),
    ("N04", "N06"): ((465.4621848739496, 388.0), (578.0, 194.0)),
    ("N04", "N09"): ((430.0, 432.0), (248.0, 562.0)),
    ("N05", "N07"): ((93.0, 378.0), (148.98245614035088, 194.0)),
    ("N05", "N09"): ((119.45652173913044, 422.0), (230.0, 562.0)),
    ("N06", "N07"): ((530.0, 163.0), (202.0, 161.0)),
    ("N08", "N09"): ((436.0, 584.0), (296.0, 584.0)),
}
_BAD_ARC = ((147.9298245614035, 378.0), (532.0701754385965, 194.0),
            (238.8, 74.72280701754386))


def _i03_fixture():
    # corpus edge order: N05->N06 sits between N04->N09 and N05->N07
    # (index 11)
    edges = [("N00", "N05"), ("N00", "N06"), ("N01", "N06"),
             ("N01", "N07"), ("N02", "N05"), ("N02", "N06"),
             ("N03", "N06"), ("N03", "N08"), ("N03", "N09"),
             ("N04", "N06"), ("N04", "N09"), ("N05", "N06"),
             ("N05", "N07"), ("N05", "N09"), ("N06", "N07"),
             ("N08", "N09")]
    nodes_px = {v: (x, y, 96, 44) for v, (x, y) in _NODES.items()}
    router = Router(nodes_px, edges, 16.0, 56)
    routes = {}
    for i, (a, b) in enumerate(edges):
        if (a, b) == ("N05", "N06"):
            pa, pb, ctrl = _BAD_ARC
            routes[i] = {
                "kind": "arc", "points": quad_points(pa, ctrl, pb),
                "ctrl": list(ctrl), "press": 0, "min_clear": 17.9,
                "cross": 2, "cross_edges": 2, "ang_a": 72.1, "ang_b": 20.9,
            }
        else:
            pa, pb = _ENDS[(a, b)]
            routes[i] = {
                "kind": "line", "points": [list(pa), list(pb)],
                "press": 0, "min_clear": 50.0, "cross": 0,
                "cross_edges": 0, "ang_a": 80.0, "ang_b": 80.0,
            }
    return router, routes


def test_fan_scan_flags_only_the_arc_in_a_fan_visual_crossing():
    router, routes = _i03_fixture()
    assert router._fan_visual_crossed_arcs(routes) == [11]
    assert router._visual_crossing_pairs(routes) == 3

    # same geometry but swap the fan crossing to line-vs-line: the scan
    # must not flag a non-arc edge
    routes2 = {i: dict(r) for i, r in routes.items()}
    routes2[11] = dict(routes[11], kind="line",
                       points=[list(routes[11]["points"][0]),
                               list(routes[11]["points"][-1])])
    # the straight chord crosses no sibling -> clean
    assert router._fan_visual_crossed_arcs(routes2) == []


def test_i03_fan_arc_is_replanned_to_zero_visual_crossings():
    router, routes = _i03_fixture()
    rep = router.visual_arc_repair(routes)
    assert rep["repaired"], "the fan-crossed arc must be replanned"
    assert rep["repaired"][0]["edge"] == "N05->N06"
    assert router._visual_crossing_pairs(routes) == 0
    assert router._fan_visual_crossed_arcs(routes) == []

    arc = routes[11]
    assert arc["kind"] == "arc"
    assert arc["press"] == 0
    assert arc["min_clear"] >= 16.0 - 1e-6
    assert min(arc["ang_a"], arc["ang_b"]) >= 20.0 - 1e-9
    assert arc["cross"] == 0

    # the delivered endpoints sit on the 16-point standard anchor set
    # of N05 / N06
    for v, p in (("N05", arc["points"][0]), ("N06", arc["points"][-1])):
        cx, cy = _NODES[v]
        std = standard_anchors(cx, cy, 48.0, 22.0)
        assert any(abs(ax - p[0]) <= 0.05 and abs(ay - p[1]) <= 0.05
                   for _aid, ax, ay in std), (v, p)

    # R0 allocation on the two touched sides: <=4 anchors and >=12px
    # same-side spacing
    assert _r0_side_ok(router, routes, "N05")
    assert _r0_side_ok(router, routes, "N06")

    # idempotent: a clean delivery is a no-op
    again = router.visual_arc_repair(routes)
    assert again["repaired"] == [] and again["tried"] == 0


def _r0_side_ok(router, routes, node):
    groups = {}
    for i, info in routes.items():
        for v, pt in ((router.edges[i][0], info["points"][0]),
                      (router.edges[i][1], info["points"][-1])):
            if v != node:
                continue
            side, t = router._endpoint_side(v, pt)
            groups.setdefault(side, []).append(t)
    for side, ts in groups.items():
        assert len(ts) <= 4, (node, side, ts)
        ts = sorted(ts)
        for a, b in zip(ts, ts[1:]):
            assert b - a >= 12.0 - 1e-9, (node, side, a, b)
    return True


def test_clean_routes_are_untouched_byte_for_byte():
    router, routes = _i03_fixture()
    # replace the bad arc with the straight chord: no fan crossing
    routes[11] = dict(routes[11], kind="line",
                      points=[list(routes[11]["points"][0]),
                              list(routes[11]["points"][-1])])
    before = {i: [list(p) for p in r["points"]] for i, r in routes.items()}
    rep = router.visual_arc_repair(routes)
    assert rep["repaired"] == [] and rep["tried"] == 0
    after = {i: [list(p) for p in r["points"]] for i, r in routes.items()}
    assert before == after
