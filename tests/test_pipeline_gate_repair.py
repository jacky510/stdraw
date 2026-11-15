# -*- coding: utf-8 -*-
"""⑥.5 gate-repair probes (stdraw20 W8, dormant).

gate_repair scans the delivered routes for residual hard-gate breaches
(press / clearance), retries each breaching edge over the inflation
ladder 16 -> 20 -> 24px with a visibility detour between STANDARD-ANCHOR
endpoints, freezes accepted repairs as waypoints-kind routes (endpoints
on the 16-anchor set by construction, only the middle fold points
frozen -- the K3 caliber), gives an edge up honestly after the ladder,
and applies the terminal recompute + rollback rule (gate picture worse
-> the whole repair rolls back, including unfreezing).
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw import pipeline as pl
from stdraw.anchors import standard_anchors
from stdraw.dsl import parse
from stdraw.routing import Router

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _pressing_routes():
    """Three boxes in a row; the a->c chord presses the foreign box b."""
    nodes_px = {"a": (100, 100, 120, 44), "b": (300, 100, 120, 44),
                "c": (500, 100, 120, 44)}
    edges = [("a", "b"), ("b", "c"), ("a", "c")]
    routes = Router(nodes_px, edges, 16.0, 80).route_all()
    routes[2] = {"kind": "line", "points": [[160.0, 100.0], [440.0, 100.0]],
                 "press": 1, "min_clear": 0.0, "cross": 0, "cross_edges": 0,
                 "ang_a": 90.0, "ang_b": 90.0}
    return nodes_px, edges, routes


class _G:
    loops = []


class TestGateRepair(unittest.TestCase):

    def test_pressing_edge_repaired_with_anchor_endpoints(self):
        nodes_px, edges, routes = _pressing_routes()
        fixed, ledger = pl.gate_repair(nodes_px, edges, routes, _G())
        self.assertEqual(len(ledger["repaired"]), 1)
        self.assertFalse(ledger["rolled_back"])
        r = fixed[2]
        self.assertEqual(r["kind"], "waypoints")
        self.assertGreaterEqual(len(r["points"]), 3)   # frozen midpoints
        for v, p in (("a", r["points"][0]), ("c", r["points"][-1])):
            A = nodes_px[v]
            self.assertTrue(any(abs(p[0] - q[1]) < 1e-9
                                and abs(p[1] - q[2]) < 1e-9
                                for q in standard_anchors(A[0], A[1],
                                                          A[2] / 2, A[3] / 2)))
        self.assertEqual(r.get("press", 0), 0)

    def test_unrepairable_edge_given_up_honestly(self):
        """Mechanism probe: with the detour planner failing on every rung
        (its internal no-path caliber), the edge is given up honestly and
        its route is restored untouched.  (Geometric note: with a finite
        rect set the planner can almost always circumvent, so the honest
        give-up branch is reachable mainly through planner failure --
        recorded here as the caliber, not hidden.)"""
        nodes_px, edges, routes = _pressing_routes()
        pre = dict(routes[2])
        from stdraw import visibility as vis
        with mock.patch.object(vis, "plan_route", return_value=None):
            fixed, ledger = pl.gate_repair(nodes_px, edges, routes, _G())
        self.assertEqual(ledger["repaired"], [])
        self.assertEqual(len(ledger["given_up"]), 1)
        self.assertEqual(fixed[2]["points"], pre["points"])

    def test_terminal_rollback_including_unfreeze(self):
        nodes_px, edges, routes = _pressing_routes()
        real = pl._breach_tuple

        def fake(router, rts, clearance):
            # distinguish by object identity (evaluation order of the
            # comparison operands is an implementation detail): the
            # post-repair delivery is the SAME dict object gate_repair
            # received and mutated; the pre-repair snapshot is a fresh dict.
            #
            # The post picture must be worse in the LEXICOGRAPHIC tuple
            # sense: press still violated (position 0 equal with pre) and
            # crossings over budget (position 3 flips False -> True).  A
            # stub that only raises crossings while FIXING press would
            # compare BETTER (press False < True dominates), correctly
            # producing no rollback.
            t = real(router, rts, clearance)
            if rts is routes:
                return (True, True, False, True, 1, 1, 0,
                        t[7] + 3)             # post picture: strictly worse
            return t                          # pre picture: honest

        with mock.patch.object(pl, "_breach_tuple", fake):
            fixed, ledger = pl.gate_repair(nodes_px, edges, routes, _G())
        self.assertTrue(ledger["rolled_back"])
        self.assertEqual(ledger["repaired"], [])
        self.assertEqual(fixed[2]["kind"], "line")    # unfrozen
        self.assertEqual(fixed[2]["points"],
                         [[160.0, 100.0], [440.0, 100.0]])

    def test_deterministic_and_corpus_end_to_end(self):
        g = parse(open(os.path.join(ROOT, "benchmarks", "corpus", "real",
                                    "real-healthcare-capacity.cld"),
                       encoding="utf-8").read())
        nodes = list(g.node_ids())
        edges = [(e.a, e.b) for e in g.edges]
        widths = {v: 120 for v in nodes}
        r = pl.assign_x(nodes, edges, widths)
        y = {v: 40 + i * 80 for i, row in enumerate(r["rows"]) for v in row}
        nodes_px = {v: (r["x"][v], y[v], widths[v], 44) for v in nodes}
        from stdraw.layout_auto import _plan_routes, AutoConfig
        _npx, router, routes, _k, _p, _rep = _plan_routes(
            g, nodes, edges, r["x"], y, widths, 44, "cp-sat", {}, None,
            None, AutoConfig())
        r1, l1 = pl.gate_repair(nodes_px, edges, dict(routes), g)
        r2, l2 = pl.gate_repair(nodes_px, edges, dict(routes), g)
        self.assertEqual(l1, l2)
        self.assertEqual(
            {i: rt["points"] for i, rt in r1.items()},
            {i: rt["points"] for i, rt in r2.items()})


if __name__ == "__main__":
    unittest.main()
