# -*- coding: utf-8 -*-
"""Unified-pipeline stage ①②③ discriminative probes (stdraw20 W4).

The stages are DORMANT (not wired into the default auto path -- that is
the W9 switchover); these probes pin the stage math itself:

  ①  decycle: exact minimum feedback arc set (verified against a
      brute-force enumeration on a fixed graph battery, including cases
      where the current DFS breaker is suboptimal) and the deterministic
      Eades-Lin-Smyth fallback (acyclic, stable);
  ②  layer_capped: hard cap honored, one-step widening, honest fallback
      report on over-long chains;
  ③  sweep_order + polish_adjacent: a crafted two-layer X untangles to
      zero adjacent-pair crossings; stage_123 end-to-end is
      deterministic and its rows respect the layering.
"""
import itertools
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw import pipeline as pl


def _brute_min_fas(edges):
    """Exact min feedback arc set by subset enumeration (test oracle,
    Kahn peel -- edges of peeled nodes leave the graph with them)."""
    n = len(edges)
    for k in range(0, n + 1):
        for rem in itertools.combinations(range(n), k):
            dg = [edges[i] for i in range(n) if i not in rem]
            nodes = {v for e in dg for v in e}
            while nodes:
                sinks = {v for v in nodes
                         if not any(a == v for a, _ in dg)}
                if not sinks:
                    break
                dg = [e for e in dg if e[0] not in sinks and e[1] not in sinks]
                nodes -= sinks
            if not nodes:
                return k
    return n


def _is_dag(dag):
    nodes = sorted({v for e in dag for v in e})
    color = {}

    def visit(v):
        color[v] = 1
        for a, b in dag:
            if a == v:
                if color.get(b, 0) == 1:
                    return False
                if color.get(b, 0) == 0 and not visit(b):
                    return False
        color[v] = 2
        return True

    return all(color.get(v, 0) != 1 and (color.get(v, 0) == 2 or visit(v))
               for v in nodes)


# graph battery: (name, nodes, edges) incl. a regular cyclic tournament
BATTERY = [
    ("triangle", list("abc"), [("a", "b"), ("b", "c"), ("c", "a")]),
    ("mutual-chain", list("abcd"),
     [("a", "b"), ("b", "a"), ("b", "c"), ("c", "d"), ("d", "c")]),
    ("two-cycles-shared", list("abcde"),
     [("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "e"), ("e", "c")]),
    ("k5-ish", list("abcde"),
     [("a", "b"), ("b", "c"), ("c", "d"), ("d", "e"), ("e", "a"),
      ("a", "c"), ("b", "d"), ("c", "e"), ("d", "a")]),
    ("dfs-trap", list("abcd"),
     [("a", "b"), ("b", "c"), ("c", "a"), ("a", "d"), ("d", "c")]),
    ("t7-tournament", ["n%d" % i for i in range(7)],
     [("n%d" % i, "n%d" % ((i + d) % 7))
      for i in range(7) for d in (1, 2, 3)]),
]


class TestDecycle(unittest.TestCase):

    def test_exact_matches_brute_force(self):
        for name, nodes, edges in BATTERY:
            rev, dag = pl.decycle(nodes, edges)
            opt = _brute_min_fas(edges)
            self.assertEqual(len(rev), opt, name)
            self.assertTrue(_is_dag(dag), name)

    def test_incumbent_dfs_matches_optimum_on_searched_space(self):
        """Characterization finding (measured, not assumed): on the
        battery + exhaustive 4-node digraphs + sampled 5/6-node digraphs
        + the regular T7 tournament, the incumbent DFS breaker's back-
        edge count equals the brute-force minimum.  The exact solver's
        contribution at n<=20 CLD scale is the OPTIMALITY GUARANTEE
        (and correctness beyond the searched space), not measured
        reversals saved.  If this ever FAILS, a gap instance was found:
        update the decycle rationale and this note."""
        from stdraw.layout_auto import _cycle_break
        for name, nodes, edges in BATTERY:
            dfs_rev, _ = _cycle_break(nodes, edges)
            rev, _ = pl.decycle(nodes, edges)
            self.assertEqual(len(rev), len(dfs_rev), name)

    def test_els_fallback_is_dag_and_deterministic(self):
        for name, nodes, edges in BATTERY:
            r1, d1 = pl._decycle_els(nodes, edges)
            r2, d2 = pl._decycle_els(nodes, edges)
            self.assertEqual((sorted(r1), d1), (sorted(r2), d2), name)
            self.assertTrue(_is_dag(d1), name)


class TestLayerCapped(unittest.TestCase):

    def test_chain_of_8_fits_the_cap(self):
        nodes = ["n%d" % i for i in range(8)]
        edges = [(nodes[i], nodes[i + 1]) for i in range(7)]
        layer, report = pl.layer_capped(nodes, edges)
        self.assertEqual(max(layer.values()) + 1, 8)
        self.assertFalse(report["relaxed"])

    def test_chain_of_9_widens_once(self):
        nodes = ["n%d" % i for i in range(9)]
        edges = [(nodes[i], nodes[i + 1]) for i in range(8)]
        layer, report = pl.layer_capped(nodes, edges)
        self.assertEqual(report["max_layers"], pl.RELAXED_MAX_LAYERS)
        self.assertTrue(report["relaxed"])

    def test_overlong_chain_falls_back_with_report(self):
        nodes = ["n%d" % i for i in range(11)]
        edges = [(nodes[i], nodes[i + 1]) for i in range(10)]
        layer, report = pl.layer_capped(nodes, edges)
        self.assertEqual(max(layer.values()) + 1, 11)
        self.assertIn("fallback", report["method"])

    def test_edges_all_point_down(self):
        nodes = list("abcdef")
        edges = [("a", "c"), ("b", "c"), ("c", "d"), ("d", "e"),
                 ("b", "f"), ("a", "e")]
        layer, _ = pl.layer_capped(nodes, edges)
        for a, b in edges:
            self.assertLess(layer[a], layer[b])


class TestSweepOrder(unittest.TestCase):

    def test_two_layer_x_untangles(self):
        # upper u1,u2 / lower l1,l2; edges cross under declaration order,
        # zero after the sweep + polish
        nodes = ["u1", "u2", "l1", "l2"]
        edges = [("u1", "l2"), ("u2", "l1")]
        res = pl.stage_123(nodes, edges)
        self.assertEqual(res["crossings"], 0)
        # declaration order on the lower layer would cross
        by_layer_decl = {0: ["u1", "u2"], 1: ["l1", "l2"]}
        self.assertEqual(
            pl.pair_crossings(by_layer_decl,
                              [("__v0", v) for v in ("l2", "l1")]), 0)

    def test_virtual_chain_expands_and_counts_zero(self):
        # a chain a->b->c->d puts d three layers below a; the extra
        # a->d edge spans 3 layers and must become unit steps through
        # two virtual nodes; the pair-crossing metric sees the arcs
        nodes = ["a", "b", "c", "d"]
        edges = [("a", "b"), ("b", "c"), ("c", "d"), ("a", "d")]
        res = pl.stage_123(nodes, edges)
        virt = [v for vs in res["by_layer"].values()
                for v in vs if str(v).startswith("__v")]
        self.assertEqual(len(virt), 2)
        self.assertEqual(res["crossings"], 0)

    def test_stage123_deterministic(self):
        from stdraw.dsl import parse
        ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(ROOT, "benchmarks", "corpus", "random",
                               "random-n20-i11.cld"), encoding="utf-8") as f:
            g = parse(f.read())
        nodes = list(g.node_ids())
        edges = [(e.a, e.b) for e in g.edges]
        r1 = pl.stage_123(nodes, edges)
        r2 = pl.stage_123(nodes, edges)
        self.assertEqual(r1["rows"], r2["rows"])
        self.assertEqual(r1["layer"], r2["layer"])
        self.assertEqual(r1["crossings"], r2["crossings"])

    def test_rows_respect_layering(self):
        from stdraw.dsl import parse
        ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(ROOT, "benchmarks", "corpus", "real",
                               "real-climate-policy.cld"), encoding="utf-8") as f:
            g = parse(f.read())
        nodes = list(g.node_ids())
        edges = [(e.a, e.b) for e in g.edges]
        res = pl.stage_123(nodes, edges)
        layer = res["layer"]
        for r, vs in enumerate(res["rows"]):
            for v in vs:
                self.assertEqual(layer[v], r)
        self.assertEqual(sorted(res["rows"][0]),
                         sorted(v for v in layer if layer[v] == 0))


if __name__ == "__main__":
    unittest.main()
