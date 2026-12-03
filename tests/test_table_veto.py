# -*- coding: utf-8 -*-
"""Routing-exit veto of the joint decision table (layout_auto._table_veto)
and the shared facts instrument (stdraw.edgefacts).

The table's feasibility facts ARE the veto's acceptance: a straight or arc
shape is feasible exactly when the veto would serve one of its candidates
on that canvas.  So a verdict on an owner-ruled row is servable by
construction, and any other canvas comes back untouched.
"""
import copy
import json
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw import edgefacts as ef  # noqa: E402
from stdraw.layout_auto import AutoConfig, _table_veto  # noqa: E402
from stdraw.routing import Router  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SQUARE = {"a": (100, 100, 120, 44), "b": (300, 100, 120, 44),
          "c": (100, 260, 120, 44), "d": (300, 260, 120, 44)}


def _square(edges):
    """Four boxes on a square; returns (router, routes after route_all)."""
    r = Router(SQUARE, list(edges), 16.0, 80)
    return r, r.route_all()


def _veto(r, out):
    return _table_veto(r, out, types.SimpleNamespace(loops=[]))


def _measure(r, out, i):
    ctx = ef.canvas_context(SQUARE, r.edges)
    return ef.measure_edge(r, out, i, [], ctx, SQUARE)


def _targets(r, out):
    """The edges the table rules in a served shape (line / arc) against the
    delivery, on a row that recorded no yield."""
    hit = set()
    for i in sorted(out):
        _facts, dec, dl = _measure(r, out, i)
        if dec.style != dl and not dec.yielded \
                and dec.style in ("line", "arc"):
            hit.add("%s->%s" % r.edges[i])
    return hit


def _first_feasible(r, i, style):
    """First candidate of ``style`` from the production pool that the router
    evaluates cleanly on an otherwise empty canvas."""
    a, b = r.edges[i]
    for cand in ef.style_candidates(ef.pool_candidates(r, i), style):
        _sc, info = r._evaluate(cand, a, b, {}, None)
        if info is None or info.get("press", 1):
            continue
        mc = info.get("min_clear")
        if mc is None or mc >= r.cl - 1e-6:
            return info
    return None


class TestEdgeFacts(unittest.TestCase):
    def test_axis_column_groups_by_centre_regardless_of_width(self):
        nodes = {"a": (100, 100, 96, 44), "b": (100, 260, 160, 44),
                 "c": (300, 180, 120, 44)}
        self.assertEqual(ef.axis_column(nodes), 100)
        self.assertTrue(ef.on_axis(nodes, "a", 100))
        self.assertTrue(ef.on_axis(nodes, "b", 100))
        self.assertFalse(ef.on_axis(nodes, "c", 100))
        self.assertIsNone(ef.axis_column({"x": (10, 10, 96, 44)}))

    def test_sag_comes_from_the_control_point(self):
        pts = [[0.0, 0.0], [50.0, 10.0], [100.0, 0.0]]
        self.assertAlmostEqual(ef.sag(pts, [50.0, 20.0]), 10.0)
        self.assertAlmostEqual(ef.sag(pts, None), 10.0)

    def test_delivered_style_vocabulary(self):
        self.assertEqual(ef.delivered_style({"kind": "line"}), "line")
        self.assertEqual(ef.delivered_style({"kind": "line"}, True), "rail")
        self.assertEqual(ef.delivered_style({"kind": "wrap"}), "poly")
        self.assertEqual(ef.delivered_style({"kind": "vg"}), "poly")
        self.assertEqual(ef.delivered_style({"kind": "arc"}), "arc")
        flat = {"kind": "arc", "points": [[0, 0], [50, 2], [100, 0]],
                "ctrl": [50, 4]}
        self.assertEqual(ef.delivered_style(flat, True), "rail")
        full = {"kind": "arc", "points": [[0, 0], [50, 8], [100, 0]],
                "ctrl": [50, 16]}
        self.assertEqual(ef.delivered_style(full, True), "lens")

    def test_on_standard_anchor_is_the_certificate_caliber(self):
        n = (100, 100, 60, 22)
        self.assertTrue(ef.on_standard_anchor(n, [157.0, 100.0]))
        self.assertTrue(ef.on_standard_anchor(n, [157.4, 100.6]))
        self.assertFalse(ef.on_standard_anchor(n, [158.0, 100.0]))   # border
        self.assertFalse(ef.on_standard_anchor(n, [130.0, 100.0]))

    def test_delivered_endpoint_candidates_keep_the_anchors(self):
        route = {"kind": "arc", "points": [[10.0, 20.0], [30.0, 25.0],
                                           [50.0, 20.0]]}
        line = ef.delivered_endpoint_candidates(route, "line")
        self.assertEqual(line, [("line", [[10.0, 20.0], [50.0, 20.0]],
                                 [10.0, 20.0], [50.0, 20.0])])
        arcs = ef.delivered_endpoint_candidates(route, "arc")
        self.assertTrue(arcs)
        for cand in arcs:
            self.assertEqual((cand[2], cand[3]),
                             ([10.0, 20.0], [50.0, 20.0]))
            self.assertEqual(cand[1][0], [10.0, 20.0])
            self.assertEqual(cand[1][-1], [50.0, 20.0])
        self.assertEqual(ef.delivered_endpoint_candidates(route, "poly"), [])

    def test_serve_candidates_sit_on_standard_anchors_only(self):
        # delivered endpoints ON the standard anchors: the delivered-endpoint
        # candidates lead, then the free standard connection points.
        r, out = _square([("a", "b")])
        r.anchor_snap(out)
        both = ef.serve_candidates(r, out, 0, r.edges, "line")
        self.assertEqual(len(both), 1 + 9)
        self.assertEqual(both[0][2], out[0]["points"][0])
        # delivered endpoints OFF the standard anchors: nothing is built on
        # them -- it could not pass the certificate's anchors_standard gate.
        out[0]["points"][0][1] += 9.0               # clear of the golden anchor too
        off = ef.serve_candidates(r, out, 0, r.edges, "line")
        self.assertEqual(len(off), 9)
        for cand in off:
            self.assertTrue(ef.on_standard_anchor(r.N["a"], cand[2]))
            self.assertTrue(ef.on_standard_anchor(r.N["b"], cand[3]))
        self.assertEqual(ef.serve_candidates(r, out, 0, r.edges, "poly"), [])

    def test_facing_side_follows_rule_1(self):
        a, b, below = (100, 100, 60, 22), (300, 100, 60, 22), (100, 260, 60, 22)
        self.assertEqual(ef.facing_side(a, b), "e")
        self.assertEqual(ef.facing_side(b, a), "w")
        self.assertEqual(ef.facing_side(a, below), "s")
        self.assertEqual(ef.facing_side(a, (108, 108, 60, 22)), "s")   # 10% tie

    def test_standard_anchor_candidates_midpoint_first_and_occupancy(self):
        a, b = (100, 100, 60, 22), (300, 100, 60, 22)
        lines = ef.standard_anchor_candidates(a, b, "line")
        self.assertEqual(len(lines), 9)                 # 3 anchors per end
        self.assertEqual((lines[0][2], lines[0][3]),
                         ([157.0, 100.0], [243.0, 100.0]))
        for cand in lines:
            self.assertEqual(cand[0], "line")
            self.assertTrue(ef.on_standard_anchor(a, cand[2]))
            self.assertTrue(ef.on_standard_anchor(b, cand[3]))
        taken = ef.standard_anchor_candidates(
            a, b, "line", free_a=lambda aid: aid != "e")
        self.assertEqual(len(taken), 6)
        self.assertTrue(all(cand[2] != [157.0, 100.0] for cand in taken))
        self.assertEqual(ef.standard_anchor_candidates(a, b, "poly"), [])
        arcs = ef.standard_anchor_candidates(a, b, "arc")
        self.assertGreaterEqual(len(arcs), 9 * 2 * 5)   # the ladder per pair
        self.assertTrue(all(cand[0] == "arc" and len(cand) == 5
                            for cand in arcs))


class TestFactsAreTheVetoAcceptance(unittest.TestCase):
    def _check(self, r, out):
        """Every non-yielded line / arc verdict is served, nothing else is."""
        before = copy.deepcopy(out)
        targets = _targets(r, out)
        trial = copy.deepcopy(out)
        served = _veto(r, trial)
        self.assertEqual({s["edge"] for s in served}, targets)
        self.assertEqual(_targets(r, trial), set())     # fixed point
        # the facts and the veto's pool agree edge by edge
        for i in sorted(out):
            facts, _dec, _dl = _measure(r, out, i)
            for style in ("line", "arc"):
                self.assertEqual(bool(ef.servable_style(r, out, i, facts, style)),
                                 facts.straight_ok if style == "line"
                                 else facts.arc_ok, (r.edges[i], style))
        return trial, before

    def test_clean_canvases_are_untouched(self):
        for edges in ([("a", "d"), ("b", "c")],            # crossing diagonals
                      [("a", "b"), ("b", "d"), ("d", "c"), ("c", "a")],
                      [("a", "b"), ("a", "c"), ("a", "d")]):   # a fan
            for r, out in (_square(edges), self._delivered(edges)):
                trial, before = self._check(r, out)
                self.assertEqual(trial, before)

    @staticmethod
    def _delivered(edges):
        """route_all + the delivery layer's anchor snap: endpoints on the 16
        standard anchors (3px inside the border), as on a real canvas."""
        r, out = _square(edges)
        r.anchor_snap(out)
        return r, out

    def test_arc_is_served_straight_when_the_chord_is_clean(self):
        r, out = self._delivered([("a", "b")])
        self.assertEqual(out[0]["points"][0], [157.0, 100.0])   # anchor "e"
        a, b = r.edges[0]
        arc = None
        for cand in ef.delivered_endpoint_candidates(out[0], "arc"):
            _sc, info = r._evaluate(cand, a, b, {}, None, True)
            if info is None:
                continue
            trial = dict(out)
            trial[0] = info
            if r._edge_stats(0, trial)[0] == 0 and r._own_press(0, trial) == 0:
                arc = info
                break
        self.assertIsNotNone(arc)
        out[0] = arc
        trial, _before = self._check(r, out)
        self.assertEqual(out[0]["kind"], "arc")
        self.assertEqual(trial[0]["kind"], "line")
        self.assertEqual(trial[0]["points"][0], arc["points"][0])
        self.assertEqual(trial[0]["points"][-1], arc["points"][-1])

    def test_served_route_lands_on_standard_anchors(self):
        # the injected arc attaches where the centre ray leaves the box --
        # not a connection point.  The veto may still serve the table's
        # line, but only by moving both ends onto the 16 standard anchors.
        r, out = _square([("a", "d")])
        arc = _first_feasible(r, 0, "arc")
        self.assertIsNotNone(arc)
        out[0] = arc
        self.assertFalse(ef.on_standard_anchor(r.N["a"], arc["points"][0]))
        trial, _before = self._check(r, out)
        self.assertEqual(trial[0]["kind"], "line")
        self.assertTrue(ef.on_standard_anchor(r.N["a"], trial[0]["points"][0]))
        self.assertTrue(ef.on_standard_anchor(r.N["d"], trial[0]["points"][-1]))

    def test_sibling_crossing_is_not_a_clean_slot(self):
        # two edges out of "a" delivered crossing each other mid-air: the
        # chord of a->c IS its delivered route, yet no straight shape is
        # feasible -- the hard gate is ZERO sibling crossings, never "no
        # worse than the delivered route".
        edges = [("a", "c"), ("a", "d")]
        r = Router(SQUARE, edges, 16.0, 80)
        chord = ("line", [[157.0, 100.0], [100.0, 241.0]],
                 [157.0, 100.0], [100.0, 241.0])
        other = ("line", [[100.0, 119.0], [300.0, 241.0]],
                 [100.0, 119.0], [300.0, 241.0])
        _s0, i0 = r._evaluate(chord, "a", "c", {}, None, True)
        _s1, i1 = r._evaluate(other, "a", "d", {}, None, True)
        self.assertEqual((i0["kind"], i1["kind"]), ("line", "line"))
        out = {0: i0, 1: i1}
        self.assertGreater(r._sibling_cross(0, out), 0)
        self.assertEqual(r._edge_stats(0, out)[3], 0)    # the router's own count exempts siblings
        accept = ef.veto_gate(r, out, 0)
        self.assertIsNone(accept(chord))             # the delivered route itself
        # ... although the re-evaluated chord is exactly "no worse than
        # delivered" on the sibling count and clean on every other gate
        _sc, again = r._evaluate(chord, "a", "c", {}, None, True)
        trial = dict(out)
        trial[0] = again
        self.assertEqual(r._sibling_cross(0, trial), r._sibling_cross(0, out))
        st = r._edge_stats(0, trial)
        self.assertEqual((st[0], st[3]), (0, 0))
        self.assertTrue(r._cert_angle_ok(0, trial))

    def test_detour_fact_is_measured_only_when_consulted(self):
        r, out = self._delivered([("a", "b")])
        lazy, _dec, _dl = _measure(r, out, 0)             # straight servable
        self.assertTrue(lazy.straight_ok)
        self.assertFalse(lazy.poly_ok)                    # not consulted, not measured
        cands = ef.pool_candidates(r, 0)
        full, _dec, _dl = ef.measure_edge(r, out, 0, [], ef.canvas_context(
            SQUARE, r.edges), SQUARE, cands)
        self.assertEqual(full.poly_ok, ef.poly_feasible(r, 0, out, cands))
        self.assertEqual(ef.servable_style(r, out, 0, full, "poly"), [])


class TestTableVetoConfig(unittest.TestCase):
    def test_small_example_is_identical_with_the_veto_on_and_off(self):
        from stdraw.dsl import parse
        from stdraw.recipes import run as recipes_run
        g = parse(open(os.path.join(ROOT, "examples", "limits-to-growth.cld"),
                       encoding="utf-8").read())
        self.assertTrue(AutoConfig().table_veto)
        off = AutoConfig()
        off.table_veto = False
        on_v4 = recipes_run("auto-v2", g, AutoConfig(), "straight")
        off_v4 = recipes_run("auto-v2", g, off, "straight")
        self.assertEqual(json.dumps(on_v4, sort_keys=True),
                         json.dumps(off_v4, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
