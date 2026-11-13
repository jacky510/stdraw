# -*- coding: utf-8 -*-
"""Unified-pipeline stage ④ probes (stdraw20 W5, dormant).

assign_x = stage_123 + Brandes–Köpf priority start + grid snap + CP-SAT
x-refinement with the long-edge pressure term.  Invariants pinned on
hand instances AND on real corpus graphs end-to-end:

  * the long-edge spine case: a chain plus its chord edge keeps every
    spine node on one x (the pressure term's design intent);
  * every x sits on the 8px grid; within-row separations honor the
    widths + 16px gap; within-row order is preserved;
  * the refinement has gravity: a single edge pulls its endpoints to
    exactly the minimal separation;
  * end-to-end determinism (double run byte-equal dicts).

Honest finding (measured, not hidden): on every tension instance tried,
the sweep order + BK start already align the long edges, so toggling
LONG_EDGE_PRESSURE off did not change the solution -- the term acts as
a guarantee inside the objective, demonstrated by the spine case, not
as a measured win on the searched instances.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw import pipeline as pl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _corpus_graph(rel):
    from stdraw.dsl import parse
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        g = parse(f.read())
    return list(g.node_ids()), [(e.a, e.b) for e in g.edges]


class TestAssignX(unittest.TestCase):

    def test_long_edge_spine_stays_straight(self):
        # chain a->c->d->e plus the chord a->e (span 3): the spine must
        # land on one x -- the long-edge pressure design intent
        nodes = ["a", "b", "c", "d", "e", "f"]
        edges = [("a", "c"), ("b", "c"), ("c", "d"), ("d", "e"),
                 ("b", "f"), ("a", "e")]
        widths = {v: 120 for v in nodes}
        r = pl.assign_x(nodes, edges, widths)
        spine = ["a", "c", "d", "e"]
        xs = {r["x"][v] for v in spine}
        self.assertEqual(len(xs), 1, (r["x"], r["rows"]))
        self.assertEqual(abs(r["x"]["a"] - r["x"]["e"]), 0)

    def test_gravity_single_edge_packs_to_separation(self):
        # one row, one edge: the refinement pulls the pair to exactly
        # the minimal separation (nothing else resists)
        widths = {"u": 120, "w": 120}
        by_layer = {0: ["u", "w"]}
        start = {"u": 60, "w": 900}
        x, st = pl.refine_x(by_layer, widths, start, [("u", "w", 1)])
        self.assertEqual(st, "optimal")
        self.assertEqual(x["w"] - x["u"], pl._sep_x("u", "w", widths))

    def _invariants(self, r, widths):
        for v, xv in r["x"].items():
            self.assertEqual(xv % pl.X_GRID, 0, v)
        for row in r["rows"]:
            for i in range(len(row) - 1):
                u, w = row[i], row[i + 1]
                self.assertGreaterEqual(r["x"][w] - r["x"][u],
                                        pl._sep_x(u, w, widths),
                                        (u, w))

    def test_invariants_on_real_corpus(self):
        for rel in ("benchmarks/corpus/real/real-climate-policy.cld",
                    "benchmarks/corpus/real/real-tech-debt.cld",
                    "benchmarks/corpus/random/../random/random-n20-i11.cld"):
            nodes, edges = _corpus_graph(
                rel.replace("random/../random/", "random/"))
            widths = {v: 120 for v in nodes}
            r = pl.assign_x(nodes, edges, widths)
            self._invariants(r, widths)
            self.assertEqual(sorted(r["x"]), sorted(nodes))

    def test_deterministic_double_run(self):
        nodes, edges = _corpus_graph("benchmarks/corpus/real/"
                                     "real-emergency-dept.cld")
        widths = {v: 120 for v in nodes}
        r1 = pl.assign_x(nodes, edges, widths)
        r2 = pl.assign_x(nodes, edges, widths)
        self.assertEqual(r1["x"], r2["x"])
        self.assertEqual(r1["rows"], r2["rows"])
        self.assertEqual(r1["by_layer"], r2["by_layer"])

    def test_virtual_channel_positions_reported(self):
        nodes, edges = _corpus_graph("benchmarks/corpus/real/"
                                     "real-world-mini.cld")
        widths = {v: 120 for v in nodes}
        r = pl.assign_x(nodes, edges, widths)
        virt = r["x_report"]["virtual_x"]
        self.assertTrue(any(str(v).startswith("__v") for v in virt))
        for v, xv in virt.items():
            self.assertEqual(xv % pl.X_GRID, 0, v)


if __name__ == "__main__":
    unittest.main()
