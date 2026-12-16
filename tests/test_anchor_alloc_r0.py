# -*- coding: utf-8 -*-
"""R0 anchor-allocation construction constraint (v4 plan T3) unit tests.

Covers: report threshold caliber (cap 4 / min 12), construction-time
occupancy in route_all (<=4 per side), side-split candidate generation,
reseat stage fixing a synthetic violation, and the n>=10 golden-safe
scope.  Red on the pre-T3 tree for the new-capability family (the old
code has no occupancy / split / reseat machinery at all).
"""
import math
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                "..")))
from stdraw.routing import Router, ANCHOR_SIDE_MAX, ANCHOR_SIDE_MIN_PX  # noqa
from stdraw.order_reports import anchor_alloc_report  # noqa


def _hub_graph(hx=0.0, hy=0.0, k=9, ring_r=200.0):
    """A hub with k spokes: guaranteed multi-anchor crowding on one side
    when unconstrained."""
    nodes = {"hub": (hx, hy, 96.0, 44.0)}
    edges = []
    for i in range(k):
        ang = math.pi * (0.45 + 0.025 * i)   # all spokes head south-ish
        v = "s%02d" % i
        nodes[v] = (hx + ring_r * math.sin(ang),
                    hy + ring_r * math.cos(ang) * 0.5 + 120.0, 96.0, 44.0)
        edges.append(("hub", v))
    return nodes, edges


class TestR0Construction:
    def test_constants_single_source(self):
        assert ANCHOR_SIDE_MAX == 4
        assert ANCHOR_SIDE_MIN_PX == 12.0

    def test_route_all_hub_no_side_over_cap(self):
        nodes, edges = _hub_graph()
        r = Router(nodes, edges, 16.0, 80)
        out = r.route_all()
        # delivered allocation: <= 4 endpoints per (box, side)
        per = {}
        for i, (a, b) in enumerate(edges):
            pts = out[i]["points"]
            for v, p in ((a, pts[0]), (b, pts[-1])):
                cx, cy, hw, hh = r.N[v]
                on_x = abs(abs(p[0] - cx) - hw) <= abs(abs(p[1] - cy) - hh)
                if on_x:
                    s = "E" if p[0] >= cx else "W"
                    t = p[1] - cy
                else:
                    s = "S" if p[1] >= cy else "N"
                    t = p[0] - cx
                per.setdefault((v, s), []).append(t)
        for (v, s), ts in per.items():
            assert len(ts) <= ANCHOR_SIDE_MAX, \
                "side over cap: %s %s n=%d" % (v, s, len(ts))

    def test_route_all_records_or_degrades(self):
        nodes, edges = _hub_graph()
        r = Router(nodes, edges, 16.0, 80)
        r.route_all()
        # every crowded hub edge is either rewritten (records) or honestly
        # degraded -- the constraint machinery engaged at all
        assert r.r0_records or r.r0_degrade, "constraint did not engage"

    def test_split_candidates_have_distinct_slots(self):
        nodes, edges = _hub_graph()
        r = Router(nodes, edges, 16.0, 80)
        r.route_all()
        occ = r._r0_occ_from_routed({0: [list(p) for p in
                                         list(r.route_all().__getitem__(0)
                                             ["points"])]}, skip=set())
        cands = r._r0_split_candidates("hub", "s00", occ)
        # every generated candidate's anchors sit on their box border
        for cand in cands:
            pa, pb = cand[2], cand[3]
            for v, p in ((("hub"), pa), ("s00", pb)):
                cx, cy, hw, hh = r.N[v]
                dx = abs(abs(p[0] - cx) - hw)
                dy = abs(abs(p[1] - cy) - hh)
                assert min(dx, dy) <= 0.75 + 1e-6, \
                    "split anchor off-border: %s %s" % (v, p)


class TestR0Reseat:
    def test_reseat_fixes_synthetic_violation(self):
        # two edges anchored 4px apart on the same side of a 10-node graph:
        # the reseat stage must separate them (>= 12px) or honestly fail
        nodes = {"a": (0.0, 0.0, 96.0, 44.0),
                 "b": (300.0, 0.0, 96.0, 44.0)}
        for i in range(8):
            nodes["f%02d" % i] = (-200.0 + 40.0 * i, -220.0, 96.0, 44.0)
        edges = [("a", "b")] + [("f%02d" % i, "a") for i in range(8)]
        r = Router(nodes, edges, 16.0, 80)
        routes = r.route_all()
        # force a violation: put both a-ends of two edges at the same spot
        i0 = r.eidx[("f00", "a")]
        i1 = r.eidx[("f01", "a")]
        routes[i0]["kind"] = "line"
        routes[i0]["points"] = [[-4.5, -22.0], [120.0, 60.0]]
        routes[i1]["kind"] = "line"
        routes[i1]["points"] = [[0.0, -22.0], [150.0, 60.0]]
        rep = r.anchor_alloc_reseat(routes, frozen=set())
        per = {}
        for j, (fa, fb) in enumerate(edges):
            pts = routes[j]["points"]
            for v, p in ((fa, pts[0]), (fb, pts[-1])):
                cx, cy, hw, hh = r.N[v]
                on_x = abs(abs(p[0] - cx) - hw) <= abs(abs(p[1] - cy) - hh)
                if on_x:
                    s = "E" if p[0] >= cx else "W"
                    t = p[1] - cy
                else:
                    s = "S" if p[1] >= cy else "N"
                    t = p[0] - cx
                per.setdefault((v, s), []).append(t)
        # a-side occupancy: the two forced anchors must no longer sit
        # 4px apart on the same side (either separated in place or
        # honestly reported as failures)
        ts = sorted(per.get(("a", "N"), []))
        if len(ts) >= 2 and not rep["failures"]:
            gaps = [b - a for a, b in zip(ts, ts[1:])]
            assert all(g >= ANCHOR_SIDE_MIN_PX - 1e-9 for g in gaps), \
                "violation survived without honest failure record"

    def test_reseat_scope_golden_safe(self):
        # n < 10: the stage is a no-op (golden-8 byte freeze)
        nodes = {"a": (0.0, 0.0, 96.0, 44.0), "b": (300.0, 0.0, 96.0, 44.0),
                 "c": (150.0, 200.0, 96.0, 44.0)}
        edges = [("a", "b"), ("b", "c"), ("c", "a")]
        r = Router(nodes, edges, 16.0, 80)
        routes = r.route_all()
        before = {i: list(routes[i]["points"]) for i in routes}
        rep = r.anchor_alloc_reseat(routes, frozen=set())
        assert rep["reseated"] == 0 and not rep["failures"]
        for i in routes:
            assert routes[i]["points"] == before[i]


class TestR0Report:
    def test_report_cap4_caliber(self):
        nodes = {v: {"x": 100 + 200 * i, "y": 100, "w": 96, "h": 44}
                 for i, v in enumerate("abcd")}
        nodes.update({v: {"x": 500 + 200 * j, "y": 400, "w": 96, "h": 44}
                      for j, v in enumerate("efghijklmn")})
        edges = [{"a": "a", "b": v} for v in "efgh"]
        # 4 anchors >= 12px apart ON THE N BORDER: NO violation at R0
        polys = {i: [(60.0 + 24.0 * i, 78.0), (200.0, 78.0 + 12.0 * i)]
                 for i in range(4)}
        assert anchor_alloc_report({}, nodes, edges, polys) is None
        # 5 anchors on the same side: count violation fires (cap 4)
        polys[4] = [(60.0 + 24.0 * 4, 78.0), (200.0, 78.0 + 48.0)]
        edges.append({"a": "a", "b": "i"})
        rep = anchor_alloc_report({}, nodes, edges, polys)
        assert rep is not None
        assert any("5 anchors" in v for v in rep["violations"])
