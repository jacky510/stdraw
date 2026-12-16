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


class P2CrossingCaliberTests(unittest.TestCase):
    """Owner ruling 2026-12-15 (P2 caliber revision): adoption requires the
    challenger's delivered visual crossings to STRICTLY decrease; a tie or
    an increase keeps the layered delivery regardless of the tuple."""

    def _tups(self, chal_vc, inc_vc=9, chal_geo=1, inc_geo=2):
        base = [0] * 14
        inc = list(base)
        inc[0] = inc_geo
        inc[5] = inc_vc
        chal = list(base)
        chal[0] = chal_geo
        chal[5] = chal_vc
        return tuple(chal), tuple(inc)

    def test_predicate_semantics(self):
        from stdraw.candidate_pipeline import (GUARD_TUPLE_LEN,
                                               GUARD_VC_IDX,
                                               vc_strictly_falls)
        self.assertEqual(GUARD_VC_IDX, 5)
        self.assertEqual(GUARD_TUPLE_LEN, 14)
        chal, inc = self._tups(chal_vc=8)
        self.assertTrue(vc_strictly_falls(chal, inc))
        chal, inc = self._tups(chal_vc=9)      # tie on crossings
        self.assertFalse(vc_strictly_falls(chal, inc))
        chal, inc = self._tups(chal_vc=10)     # crossing increase
        self.assertFalse(vc_strictly_falls(chal, inc))
        # a lexicographic improvement elsewhere never overrides the gate
        chal, inc = self._tups(chal_vc=9, chal_geo=0)
        self.assertLess(chal, inc)
        self.assertFalse(vc_strictly_falls(chal, inc))

    def _run_portfolio(self, lay_tup, chal_tup):
        import stdraw.candidate_pipeline as cp
        import stdraw.layout_auto as la

        n = 14
        g = _synth(n, 18)
        g.loops = ["loop"]          # declared-loops arm forces evaluation
        nodes = sorted(g.node_ids())
        widths = {v: 120 for v in nodes}
        card_h = 44
        pos = {v: 60.0 + 140.0 * i for i, v in enumerate(nodes)}
        yv = {v: 100.0 + 80.0 * (i % 2) for i, v in enumerate(nodes)}
        cand = {"engine": "cp-sat", "pos": dict(pos), "y": dict(yv),
                "widths": widths, "card_h": card_h, "nodes": nodes}
        v4 = {"meta": {}}
        fake_chal_v4 = {"meta": {}}
        scripted = {"layered": tuple(lay_tup), "challenger": tuple(chal_tup)}

        def fake_cg(v4_obj, cfg):
            if v4_obj is fake_chal_v4:
                return scripted["challenger"], {}
            return scripted["layered"], {}

        with mock.patch.object(la, "_layout_pipeline",
                               return_value=fake_chal_v4), \
             mock.patch.object(cp, "_cert_guard", fake_cg), \
             mock.patch.object(cl, "graphviz_candidate", return_value=None), \
             mock.patch.object(cl, "topology_candidate", return_value=None), \
             mock.patch.object(cl, "stress_candidate",
                               return_value={"pos": dict(pos),
                                             "y": dict(yv)}):
            out = la._portfolio_delivery(g, la.AutoConfig(), "straight",
                                         None, v4, cand)
        return out, v4, fake_chal_v4

    def test_tuple_improvement_with_rising_crossings_is_blocked(self):
        # challenger wins the tuple (geo 2->1) but crossings RISE 5->18:
        # the real-corpus climate-policy shape -- must keep layered
        lay = [2, 0, 0, 0, 0, 5] + [0] * 8
        chal = [1, 0, 0, 0, 0, 18] + [0] * 8
        self.assertLess(tuple(chal), tuple(lay))
        out, v4, fake = self._run_portfolio(lay, chal)
        self.assertIs(out, v4)
        pf = v4["meta"]["portfolio"]
        self.assertFalse(pf["adopted"])
        self.assertEqual(pf["portfolio_winner"], "layered")
        self.assertIn("visual crossings", pf["reason"])

    def test_tuple_improvement_with_tied_crossings_is_blocked(self):
        lay = [2, 0, 0, 0, 0, 5] + [0] * 8
        chal = [1, 0, 0, 0, 0, 5] + [0] * 8
        out, v4, fake = self._run_portfolio(lay, chal)
        self.assertIs(out, v4)
        pf = v4["meta"]["portfolio"]
        self.assertFalse(pf["adopted"])
        self.assertEqual(pf["portfolio_winner"], "layered")
        self.assertIn("visual crossings", pf["reason"])

    def test_strict_crossing_decrease_still_adopts(self):
        # control leg: crossings strictly decrease 5->2 -> adoption stands
        lay = [2, 0, 0, 0, 0, 5] + [0] * 8
        chal = [1, 0, 0, 0, 0, 2] + [0] * 8
        out, v4, fake = self._run_portfolio(lay, chal)
        self.assertIs(out, fake)
        pf = fake["meta"]["portfolio"]
        self.assertTrue(pf["adopted"])
        self.assertEqual(pf["portfolio_winner"], "stress")

    def test_adoption_sites_use_the_predicate(self):
        # wiring guard: both adoption sites must go through the shared
        # P2 predicate (source-level, catches silent removal)
        import inspect
        import stdraw.candidate_pipeline as cp
        import stdraw.layout_auto as la
        self.assertIn("vc_strictly_falls(tup, incumbent_tup)",
                      inspect.getsource(cp.layout))
        self.assertIn("_vc_falls(_g, _lay_guard)",
                      inspect.getsource(la._portfolio_delivery))


class PortfolioEndToEndTests(unittest.TestCase):

    def test_n14_canvas_overflow_refusal_keeps_portfolio_record(self):
        # v4 (2026-12-16) + canvas-tier refusal: a long-chain synth
        # (L_main=14 >= 9 -> R2 flow-grid) produces a 2400px-class
        # single-row canvas whose 1280x800 render scale is far below 0.85
        # (geometry check 8 caliber).  The delivery-stage refusal re-runs
        # the pipeline with the family slot disabled: the fallback
        # delivery is the historical layered chain WITH the full
        # portfolio record (byte-continuity with the pre-v4 baseline),
        # and no family_rule meta survives in the delivered bytes.
        from stdraw.layout_auto import layout
        g = _synth(14, 18)
        v4 = layout(g, AutoConfig(), "straight")
        meta = v4.get("meta") or {}
        self.assertIsNone(meta.get("family_rule"))
        self.assertNotEqual(meta.get("placement"), "flow-grid")
        pf = meta.get("portfolio")
        self.assertIsNotNone(pf)
        self.assertIn("reason", pf)
        self.assertIn("finalists", pf)
        self.assertIn("candidate_errors", pf)
        self.assertTrue(pf.get("quick_trace") or
                        pf.get("portfolio_winner") == "layered",
                        pf.get("portfolio_winner"))

    def test_n14_short_chain_keeps_layered_portfolio_record(self):
        # short-chain counterpart (L_main = 8 < 9: misses R1/R2): the
        # historical portfolio caliber is unchanged -- a full record with
        # one of the historical arms.
        from stdraw.layout_auto import layout

        def _short_synth():
            ids = ["n%02d" % i for i in range(12)]
            edges = [Edge(a=ids[i], b=ids[i + 1], polarity="+")
                     for i in range(7)]
            edges += [Edge(a=ids[i], b=ids[i + 2], polarity="+")
                      for i in (0, 2, 4)]
            edges += [Edge(a=ids[8], b=ids[9], polarity="+"),
                      Edge(a=ids[9], b=ids[10], polarity="+"),
                      Edge(a=ids[10], b=ids[11], polarity="+"),
                      Edge(a=ids[11], b=ids[8], polarity="+")]
            return Graph(name="synth-short",
                         nodes=[Node(id=v, label=v) for v in ids],
                         edges=edges)
        v4 = layout(_short_synth(), AutoConfig(), "straight")
        pf = (v4.get("meta") or {}).get("portfolio")
        self.assertIsNotNone(pf)
        self.assertTrue(pf.get("quick_trace"))
        winner = pf.get("portfolio_winner") or ""
        self.assertTrue(
            winner == "layered"
            or winner in ("graphviz-dot", "graphviz-neato", "topology",
                          "stress", "family-rule")
            or winner.startswith("maneuver-"), winner)
        self.assertIn("reason", pf)
        self.assertIn("finalists", pf)
        self.assertIsInstance(pf.get("candidate_errors"), dict)


if __name__ == "__main__":
    unittest.main()
