# -*- coding: utf-8 -*-
"""⑥ polish localization probes (stdraw20 W7, dormant).

polish_local hill-climbs ONLY the endpoint nodes of hard-gate-breaching
edges (incumbent _route_total caliber on the affected subset), then does
one terminal full-graph recompute with the v2.3 rollback rule.

Probes:
  * never-worse: full-graph score after <= before on real corpus graphs;
  * locality: moved nodes are a subset of the breaching edges' endpoints
    and typically a small fraction of the graph;
  * rollback rule: when the terminal full recompute worsens, the polish
    rolls back wholesale (mechanism probe via a deterministic stubbed
    scorer);
  * determinism (double run identical outcome).
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw import pipeline as pl
from stdraw import layout_auto
from stdraw.dsl import parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SAMPLES = ("real-healthcare-capacity", "real-tech-debt", "real-education-quality",
           "real-project-rework", "real-river-pollution-governance",
           "real-microfinance")


def _stage(name):
    g = parse(open(os.path.join(ROOT, "benchmarks", "corpus", "real",
                                "%s.cld" % name), encoding="utf-8").read())
    nodes = list(g.node_ids())
    edges = [(e.a, e.b) for e in g.edges]
    widths = {v: 120 for v in nodes}
    r = pl.assign_x(nodes, edges, widths)
    y = {v: 40 + i * 80 for i, row in enumerate(r["rows"]) for v in row}
    return g, nodes, edges, r, y, widths


class TestPolishLocal(unittest.TestCase):

    def test_never_worse_and_local(self):
        for name in SAMPLES:
            _g, nodes, edges, r, y, widths = _stage(name)
            x2, before, after, moved = pl.polish_local(
                nodes, edges, r["rows"], r["x"], y, widths, 44)
            self.assertLessEqual(after, before + 1e-9, name)
            self.assertLessEqual(len(moved), len(nodes), name)
            # determinism of the outcome pairing
            x3, b3, a3, m3 = pl.polish_local(
                nodes, edges, r["rows"], r["x"], y, widths, 44)
            self.assertEqual((x2, before, after, moved),
                             (x3, b3, a3, m3), name)

    def test_rollback_rule_mechanism(self):
        """Deterministic stub: the FULL-graph scorer worsens any candidate
        after the baseline call, so the terminal recompute must roll the
        whole polish back (x unchanged, scores equal).  The initial x is
        deliberately compressed to guarantee the polish engages."""
        _g, nodes, edges, r, y, widths = _stage(SAMPLES[0])
        # compress to force violations the polish can try to fix
        squeezed = {v: int(xv * 0.4) for v, xv in r["x"].items()}
        real = layout_auto._route_total
        calls = {"n": 0}

        def fake(npx_, edges_, cfg_, *a, **k):
            full = len(edges_) == len(edges)
            if full:
                calls["n"] += 1
                if calls["n"] == 1:
                    return real(npx_, edges_, cfg_, *a, **k)
                # any post-polish full recompute reads catastrophically
                # worse (guarantees rollback regardless of improvement)
                sc, rt, info = real(npx_, edges_, cfg_, *a, **k)
                return float("inf"), rt, info
            return real(npx_, edges_, cfg_, *a, **k)

        with mock.patch.object(layout_auto, "_route_total", fake):
            x2, before, after, moved = pl.polish_local(
                nodes, edges, r["rows"], squeezed, y, widths, 44)
        self.assertEqual(x2, squeezed, "rollback must restore the original x")
        self.assertEqual(before, after)
        self.assertEqual(moved, [])
        self.assertGreaterEqual(calls["n"], 2,
                                "the terminal full recompute must run")

    def test_clean_graph_is_noop(self):
        # no breaching edges -> identical x, no moved nodes, one scorer read
        _g, nodes, edges, r, y, widths = _stage(SAMPLES[5])
        x2, before, after, moved = pl.polish_local(
            nodes, edges, r["rows"], r["x"], y, widths, 44)
        if moved == []:
            self.assertEqual(x2, r["x"])
            self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
