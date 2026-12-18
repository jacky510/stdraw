# -*- coding: utf-8 -*-
"""Grid placement solver + matrix regularizer (stdraw.gridsolve) -- the
manual mode's default placement behavior (engine card 2026-12-05).

Pins:
  cost   the accepted credit 9x9 cost model (H/V free, corner +2, long
         diagonals 10+4*min(|dc|,|dr|), clearance +80/+3, crossing +15)
  solve  deterministic per seed list; finds a planar (0-crossing) grid
         placement on the credit-cycle edge set shape
  regularize  half-col convention, explicit pitch/origin, 2px grid,
         check-8 height budget clamp; real card metrics pitch default
  solve_and_regularize  the manual-layout dict contract for layout()
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw import gridsolve as gs  # noqa: E402

# the accepted credit-cycle skeleton (w0/tools/grid_solver.py EDGES)
CREDIT_EDGES = [
    ("credit", "asset"), ("asset", "collat"), ("collat", "credit"),
    ("credit", "invest"), ("invest", "gdp"), ("gdp", "profit"),
    ("profit", "default"), ("default", "npl"), ("npl", "capital"),
    ("capital", "credit"), ("credit", "lever"), ("lever", "default"),
    ("asset", "conf"), ("conf", "risk"), ("risk", "credit"),
    ("conf", "saving"), ("saving", "gdp"), ("gdp", "rate"),
    ("rate", "credit"), ("rate", "asset"), ("lever", "regul"),
    ("regul", "credit"), ("npl", "regul"), ("default", "conf"),
    ("profit", "invest"),
]


def _count_grid_crossings(assign, edges):
    segs = {e: (assign[e[0]], assign[e[1]]) for e in edges}

    def to_px(p):
        return (p[0] * gs.CELL_W, p[1] * gs.CELL_H)

    n = 0
    keys = list(edges)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            if a[0] in b or a[1] in b:
                continue
            if gs._seg_x(to_px(segs[a][0]), to_px(segs[a][1]),
                         to_px(segs[b][0]), to_px(segs[b][1])):
                n += 1
    return n


class Cost(unittest.TestCase):
    def test_hv_free_corner_two(self):
        pos = {"a": (0, 0), "b": (2, 0)}
        self.assertEqual(gs.edge_cost(pos, "a", "b")[0], 0.0)
        pos = {"a": (0, 0), "b": (1, 1)}
        self.assertEqual(gs.edge_cost(pos, "a", "b")[1], "CORNER")
        self.assertEqual(gs.edge_cost(pos, "a", "b")[0], 2.0)

    def test_long_diag_steeper(self):
        pos = {"a": (0, 0), "b": (3, 0), "c": (0, 0), "d": (3, 2)}
        long_shallow = gs.edge_cost(pos, "a", "b")
        diag = gs.edge_cost(pos, "c", "d")
        self.assertEqual(diag[1], "DIAG")
        self.assertGreater(diag[0], long_shallow[0])

    def test_crossing_penalized(self):
        e = [("a", "b"), ("c", "d")]
        flat = {"a": (0, 0), "b": (2, 0), "c": (0, 2), "d": (2, 2)}
        crossed = {"a": (0, 0), "b": (2, 2), "c": (0, 2), "d": (2, 0)}
        self.assertLess(gs.cost(flat, e), gs.cost(crossed, e))

    def test_collision_infinite(self):
        e = [("a", "b")]
        self.assertEqual(gs.cost({"a": (0, 0), "b": (0, 0)}, e), float("inf"))


class Solve(unittest.TestCase):
    def test_deterministic(self):
        ids = ["n%d" % i for i in range(8)]
        e = [("n0", "n1"), ("n1", "n2"), ("n2", "n3"), ("n3", "n0")]
        a1, c1 = gs.solve_grid(e, ids, cols=5, rows=5, seeds=(7, 3))
        a2, c2 = gs.solve_grid(e, ids, cols=5, rows=5, seeds=(7, 3))
        self.assertEqual(a1, a2)
        self.assertEqual(c1, c2)

    def test_finds_planar_embedding(self):
        # the solver's headline fact on a small planar instance: it reaches
        # a 0-crossing placement (the full credit 9x9 run at the accepted
        # protocol -- 10 seeds x 60000 iters -- is an acceptance-script
        # job, not a unit test; see w0/tools/card_acceptance.py)
        ids = ["n%d" % i for i in range(6)]
        e = [("n0", "n1"), ("n1", "n2"), ("n2", "n0"),      # triangle
             ("n3", "n4"), ("n4", "n5"), ("n5", "n3"),      # triangle
             ("n0", "n3")]
        best, cost = gs.solve_grid(e, ids, cols=4, rows=4,
                                   seeds=(7, 3, 1), iters=3000)
        self.assertLessEqual(_count_grid_crossings(best, e), 0,
                             "solver failed to reach a planar grid placement")
        self.assertLess(cost, float("inf"))


class Regularize(unittest.TestCase):
    def test_explicit_pitch_origin_and_2px(self):
        widths = {"a": 96, "b": 96}
        pos, y, vb, pitch = gs.regularize({"a": (0, 0), "b": (1, 1)},
                                          widths, 44, pitch=(202, 124),
                                          origin=(60, 80))
        self.assertEqual(pos["a"], 60)
        self.assertEqual(y["a"], 80)
        self.assertEqual((pos["b"], y["b"]), (60 + 202, 80 + 124))
        self.assertEqual(pitch, (202, 124))
        for v in list(pos.values()) + list(y.values()):
            self.assertEqual(v % 2, 0, "delivered coordinates must be even")

    def test_half_col_offset(self):
        widths = {"a": 96, "b": 96}
        pos, _y, _vb, (px, _py) = gs.regularize({"a": (1.0, 0.0),
                                                 "b": (1.5, 0.0)},
                                                widths, 44)
        # half-col maps linearly to px/2 then lands on the 2px manual
        # caliber (the snap can pull the half offset by 1px when px/2 is
        # odd -- the rule pitch 210 puts it at 105 -> snapped 104)
        half = 48 + px / 2.0
        snapped = int(round(half / 2.0)) * 2
        self.assertEqual(pos["b"] - pos["a"], snapped - 48)

    def test_pitch_default_from_card_metrics(self):
        # legacy derivation (the pitch rule's off-switch): max width +
        # gap / card height + gap
        os.environ["STDRAW_PITCH_RULE"] = "0"
        try:
            widths = {"a": 120, "b": 96}
            _pos, _y, _vb, (px, py) = gs.regularize({"a": (0, 0),
                                                     "b": (1, 0)},
                                                    widths, 44)
            self.assertEqual(px, 160)          # max width 120 + gap 40
            self.assertEqual(py, 124)          # card 44 + gap 80
        finally:
            del os.environ["STDRAW_PITCH_RULE"]

    def test_pitch_rule_default(self):
        # pitch rule (2026-12-18 productization): the DERIVED pitch is
        # the certified [210, 138]; an explicit pitch still wins
        widths = {"a": 120, "b": 96}
        _pos, _y, _vb, (px, py) = gs.regularize({"a": (0, 0), "b": (1, 0)},
                                                widths, 44)
        self.assertEqual(px, 210)
        self.assertEqual(py, 138)
        _pos, _y, _vb, (px, py) = gs.regularize({"a": (0, 0), "b": (1, 0)},
                                                widths, 44, pitch=(150, 130))
        self.assertEqual((px, py), (150, 130))


class SolveAndRegularize(unittest.TestCase):
    def test_manual_dict_contract(self):
        from stdraw.dsl import parse
        from stdraw.layout_auto import AutoConfig, manual_from_solver
        g = parse('graph "t"\nvar a "甲"\nvar b "乙"\nvar c "丙"\n'
                  "a -> + b\nb -> + c\n")
        m = manual_from_solver(g, AutoConfig(), cols=4, rows=4,
                               seeds=(7,), iters=200)
        self.assertEqual(set(m["nodes"]), {"a", "b", "c"})
        for v in m["nodes"].values():
            self.assertEqual(v["x"] % 2, 0)
            self.assertEqual(v["y"] % 2, 0)
        self.assertEqual(len(m["grid"]), 3)
        self.assertLessEqual(m["viewBox"][3], 800)
        self.assertIn("solve-grid", m["source"])
        # the produced manual dict runs through the manual pipeline
        from stdraw.layout_auto import layout
        v4 = layout(g, AutoConfig(), "straight", manual=m)
        self.assertEqual(v4["meta"]["position_engine"], "manual")


if __name__ == "__main__":
    unittest.main()
