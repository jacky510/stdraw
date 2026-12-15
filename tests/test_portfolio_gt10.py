# -*- coding: utf-8 -*-
"""n>10 multi-candidate placement portfolio tests (stdraw20 P0 port).

Scope guards baked in:
  - domain gates: manual layouts, n<=10, above the n<=20 capability
    ceiling, template engines and hinted graphs never enter the portfolio
    (the n<=10 delivery domain stays byte-identical by construction);
  - the Router-compatibility quantization contract of _quantize_rows;
  - generator determinism and clean degradation (no graphviz binaries ->
    graphviz candidates skip; no declared loops -> topology skips);
  - large synthetic graphs (n>20, the retired capability domain) never
    crash the generator functions -- static-level verification only, no
    rendering (the CLI refuses those sizes by design);
  - end-to-end: an n>10 layered delivery carries the meta["portfolio"]
    record with a non-empty quick trace and a legal winner.
"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from stdraw.layout_auto import AutoConfig, _portfolio_delivery
from stdraw.layout_auto import (PORTFOLIO_MIN_N, PORTFOLIO_MAX_N)
from stdraw import candidate_layouts as cl
from stdraw.dsl import parse
from stdraw.model import Edge, Graph, Node

LIMITS = os.path.join(ROOT, "tests", "data", "limits.cld")


def _synth(n_nodes, n_edges, seed_edges=True):
    """Deterministic synthetic graph: chain spine + fan extras."""
    ids = ["n%02d" % i for i in range(n_nodes)]
    edges = [Edge(a=ids[i], b=ids[i + 1], polarity="+")
             for i in range(n_nodes - 1)]
    k = 0
    for i in range(0, n_nodes - 2, 2):
        edges.append(Edge(a=ids[i], b=ids[i + 2], polarity="+"))
        k += 1
        if k * 2 + n_nodes >= n_edges * 2:
            break
    return Graph(name="synth", nodes=[Node(id=v, label=v) for v in ids],
                 edges=edges[:max(n_edges, 1)])


def _gate_cand(engine="cp-sat"):
    return {"engine": engine, "pos": {}, "y": {}, "widths": {},
            "card_h": 44, "nodes": []}


class PortfolioGateTests(unittest.TestCase):
    """The portfolio must be invisible outside its declared domain."""

    def test_manual_layout_untouched(self):
        v4 = {"meta": {}}
        out = _portfolio_delivery(None, AutoConfig(), "straight",
                                  {"nodes": {}}, v4, _gate_cand())
        self.assertIs(out, v4)
        self.assertNotIn("portfolio", v4.get("meta", {}))

    def test_n_below_min_untouched(self):
        g = _synth(PORTFOLIO_MIN_N, 9)
        v4 = {"meta": {}}
        out = _portfolio_delivery(g, AutoConfig(), "straight", None,
                                  v4, _gate_cand())
        self.assertIs(out, v4)
        self.assertNotIn("portfolio", v4.get("meta", {}))

    def test_n_above_ceiling_skips(self):
        # beyond the declared capability ceiling the gate skips honestly
        # (static-level: no rendering, the generator functions are
        # exercised separately below)
        g = _synth(PORTFOLIO_MAX_N + 5, 30)
        v4 = {"meta": {}}
        out = _portfolio_delivery(g, AutoConfig(), "straight", None,
                                  v4, _gate_cand())
        self.assertIs(out, v4)
        self.assertNotIn("portfolio", v4.get("meta", {}))

    def test_template_engine_untouched(self):
        g = _synth(14, 16)
        v4 = {"meta": {}}
        out = _portfolio_delivery(g, AutoConfig(), "straight", None,
                                  v4, _gate_cand(engine="ring-construct"))
        self.assertIs(out, v4)
        self.assertNotIn("portfolio", v4.get("meta", {}))

    def test_hinted_graph_untouched(self):
        g = _synth(14, 16)
        cfg = AutoConfig()
        cfg.hints_main = ["l1"]
        v4 = {"meta": {}}
        out = _portfolio_delivery(g, cfg, "straight", None,
                                  v4, _gate_cand())
        self.assertIs(out, v4)
        self.assertNotIn("portfolio", v4.get("meta", {}))


class QuantizeContractTests(unittest.TestCase):
    """_quantize_rows: the Router-compatibility placement contract."""

    def _cfg(self):
        return AutoConfig()

    def test_y_on_pitch_multiples_and_min_gap(self):
        cfg = self._cfg()
        nodes = ["a", "b", "c", "d"]
        widths = {v: 120 for v in nodes}
        xy = {"a": (100, 95), "b": (260, 101),      # cluster -> one row
              "c": (150, 253), "d": (420, 249)}     # cluster -> another row
        pos, yv, rows = cl._quantize_rows(nodes, widths, xy, cfg)
        for v in nodes:
            self.assertEqual(yv[v] % cfg.pitch, 0)
        self.assertEqual(len(rows), 2)
        # in-row x order preserved
        r0 = sorted(rows[0], key=lambda v: pos[v])
        self.assertEqual(r0, ["a", "b"])
        # in-row spacing >= width + min_gap
        self.assertGreaterEqual(pos["b"] - pos["a"],
                                widths["a"] + cfg.min_gap - cfg.grid)

    def test_distinct_clusters_stay_distinct(self):
        cfg = self._cfg()
        nodes = ["a", "b"]
        widths = {v: 120 for v in nodes}
        # two raw clusters (pitch/2 apart) that snap to the SAME pitch
        # multiple must be shifted apart, not merged
        xy = {"a": (100, 50), "b": (300, 110)}
        pos, yv, rows = cl._quantize_rows(nodes, widths, xy, cfg)
        self.assertNotEqual(yv["a"], yv["b"])
        self.assertEqual(len(rows), 2)


class GeneratorTests(unittest.TestCase):

    def setUp(self):
        self.cfg = AutoConfig()
        self.g = _synth(14, 18)
        self.nodes = sorted(self.g.node_ids())
        self.widths = {v: 120 for v in self.nodes}

    def test_stress_deterministic(self):
        c1 = cl.stress_candidate(self.g, self.nodes, self.widths, self.cfg)
        c2 = cl.stress_candidate(self.g, self.nodes, self.widths, self.cfg)
        self.assertIsNotNone(c1)
        self.assertEqual(c1["pos"], c2["pos"])
        self.assertEqual(c1["y"], c2["y"])

    def test_stress_covers_all_nodes_quantized(self):
        c = cl.stress_candidate(self.g, self.nodes, self.widths, self.cfg)
        for v in self.nodes:
            self.assertIn(v, c["pos"])
            self.assertEqual(c["y"][v] % self.cfg.pitch, 0)

    def test_topology_without_loops_is_none(self):
        self.assertIsNone(
            cl.topology_candidate(self.g, self.nodes, self.widths, self.cfg,
                                  self.cfg.card_h))

    def test_graphviz_skips_when_binaries_missing(self):
        with mock.patch.object(cl, "_GV_BIN", ""):
            sizes = {v: (self.widths[v], self.cfg.card_h)
                     for v in self.nodes}
            self.assertIsNone(
                cl.graphviz_candidate(self.g, self.nodes, sizes, self.cfg,
                                      "dot"))
            self.assertIsNone(
                cl.graphviz_candidate(self.g, self.nodes, sizes, self.cfg,
                                      "neato"))

    def test_generators_do_not_crash_above_capability_ceiling(self):
        # static-level verification for the retired domain (n 21..45): the
        # candidate FUNCTIONS must not crash on synthetic large graphs;
        # delivery itself refuses those sizes (see PortfolioGateTests).
        for n in (21, 30, 45):
            g = _synth(n, n + 4)
            nodes = sorted(g.node_ids())
            widths = {v: 120 for v in nodes}
            c = cl.stress_candidate(g, nodes, widths, self.cfg)
            self.assertIsNotNone(c)
            self.assertEqual(len(c["pos"]), n)
            # topology: loopless -> None (not a crash)
            self.assertIsNone(
                cl.topology_candidate(g, nodes, widths, self.cfg,
                                      self.cfg.card_h))


class PortfolioEndToEndTests(unittest.TestCase):

    def test_n14_layered_delivery_carries_portfolio_record(self):
        from stdraw.layout_auto import layout
        g = _synth(14, 18)
        v4 = layout(g, AutoConfig(), "straight")
        pf = (v4.get("meta") or {}).get("portfolio")
        self.assertIsNotNone(pf)
        self.assertTrue(pf.get("quick_trace"))
        self.assertIn(pf.get("portfolio_winner"),
                      ("layered", "graphviz-dot", "graphviz-neato",
                       "topology", "stress"))
        self.assertIn("reason", pf)
        self.assertIn("finalists", pf)
        self.assertIn(pf.get("arm"),
                      ("challenger-won-cheap", "declared-loops",
                       "dense-cheap-breach", "cost-gate-skip"))
        self.assertIsInstance(pf.get("candidate_errors"), dict)


if __name__ == "__main__":
    unittest.main()
