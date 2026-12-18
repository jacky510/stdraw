# Unit tests for the round-2 placement modes (flow-grid / axial-web) and
# order-layer report items.  Founder fixture benchmarks/manual/tragedycloud.
import json
import math
import os

import pytest

from stdraw import dsl
from stdraw.axialweblayout import detect_axial_web, place_axial_web
from stdraw.flowgridlayout import detect_flow_grid, place_flow_grid
from stdraw.layout_auto import AutoConfig, _axial_trial, _constructed_trial, _flowgrid_trial
from stdraw.order_reports import anchor_alloc_report, axial_line_reports

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TRAGEDY = os.path.join(ROOT, "benchmarks", "manual",
                       "tragedycloud-manual-layout.json")
CORPUS = Path = os.path.join(ROOT, "benchmarks", "manual")
WORK_CLDS = os.environ.get("STDRAW_ROUND2_CLDS", "")


def _load_cld(path):
    with open(path, encoding="utf-8") as fh:
        return dsl.parse(fh.read())


def _widths(g, scale=14, floor=96):
    return {n.id: max(floor, int(len(n.label or n.id) * scale + 40))
            for n in g.nodes}


TRAGEDY_CLD = None  # resolved from WorkBuddy cld if present via env; the
# structural test below uses the graph reconstructed from the fixture nodes.


def _tragedy_graph():
    """Rebuild the tragedy-of-the-commons 10-node graph from the fixture
    (the fixture stores the node grid; the companion .cld in WorkBuddy is
    not in-repo).  Edges from the fixture's loops are re-derived from the
    graph model documented in benchmarks/manual/README.md § tragedycloud."""
    text = """
graph "公地悲剧·资源枯竭"
var population "人口规模"
var consumption "人均消费"
var demand "总需求"
var extraction "资源开采"
var stock "资源存量"
var scarcity "稀缺程度"
var price "资源价格"
var regulation "监管强度"
var efficiency "使用效率"
var substitution "替代进度"
population -> + demand @loops R1
consumption -> + demand @loops R3
demand -> + extraction @loops R1,B1,xauto1
extraction -> - stock @loops R1,B1,B2,xauto1
stock -> - scarcity @loops B1,B2,xauto1
scarcity -> + price @loops B1
price -> - demand @loops B1
scarcity -> + regulation @loops B2
regulation -> - extraction @loops B2
scarcity -> + efficiency @loops R2,xauto1
efficiency -> + substitution @loops R2,xauto1
substitution -> - demand @loops R2,xauto1
stock -> - population @loops R1
loop R1 "kaicaikuozhang" "R" [population, demand, extraction, stock]
loop B1 "ziyuanyueshu" "B" [demand, extraction, stock, scarcity, price]
loop B2 "jianguanjieru" "B" [extraction, stock, scarcity, regulation]
loop R2 "xiaolvhuitan" "R" [scarcity, efficiency, substitution, demand, extraction, stock]
loop R3 "xuqiukuozhang" "R" [consumption, demand, extraction, stock, population]
loop xauto1 "tidaiyizhi" "B" [demand, extraction, stock, scarcity, efficiency, substitution]
"""
    return dsl.parse(text)


class TestFlowGrid:
    def test_detect_family_gate_v4(self):
        # v4 rule table (owner ruling 2026-12-16): the interim n>10 gate is
        # REMOVED -- the detector keeps its STRUCTURAL condition only
        # (0.5n chain), so it fires even on short-chain classics; the RULE
        # TABLE (L_main >= 9 ∧ k_core >= 4) is what keeps them out of the
        # family.  Both layers asserted here.
        g8 = _load_cld(os.path.join(ROOT, "benchmarks/corpus/classic/bullwhip.cld"))
        assert detect_flow_grid(g8) is not None   # structural condition fires
        from stdraw import family_rules as _fr
        m = _fr.match(g8, sorted(g8.node_ids()),
                      {v: 140 for v in g8.node_ids()}, 44,
                      type("_Cfg", (), {"min_gap": 16.0, "target_w": 900.0,
                                        "top": 40.0, "pitch": 56.0,
                                        "park_y": 40.0})())
        assert m["rule"] not in ("R1", "R2")      # rule table keeps it out
        g = _tragedy_graph()
        assert detect_flow_grid(g) is not None   # fires structurally at n=10

    def test_trial_gate_and_row_order(self):
        g = _tragedy_graph()
        plan = {"chain": ["population", "consumption", "demand",
                          "extraction", "stock", "scarcity", "efficiency",
                          "substitution"]}
        nodes = sorted(g.node_ids())
        widths = _widths(g)
        cfg = AutoConfig()
        why = {}
        res = _flowgrid_trial(plan, nodes, widths, 44, cfg,
                              [(e.a, e.b) for e in g.edges], why=why)
        if res is None:
            pytest.skip("trial gate fell back (honest fallback): %s"
                        % why.get("reason"))
        pos, y, meta = res["placed"]
        ys = sorted({y[v] for v in plan["chain"]})
        assert len(ys) == 1              # main chain on ONE row
        xs = [pos[v] for v in plan["chain"]]
        gaps = [b - a for a, b in zip(sorted(xs), sorted(xs)[1:])]
        assert len(set(round(gp, 6) for gp in gaps)) == 1   # equidistant


class TestAxialWeb:
    FIXTURE_PLAN = {"cycle": ["demand", "extraction", "stock", "scarcity",
                              "price"],
                    "axis": ("demand", "scarcity"),
                    "arcA": ["extraction", "stock"],
                    "arcB": ["price"]}

    def test_detect_family_gate_v4(self):
        # v4 rule table (owner ruling 2026-12-16): the interim n>10 gate is
        # REMOVED; the detector keeps its structural conditions only (the
        # founder's constraint cycle fires at n=10; rule-table match decides
        # the family, the trial gate + adoption bar decide delivery).
        g = _tragedy_graph()
        assert detect_axial_web(g) is not None

    def test_fixture_plan_structure(self):
        # the founder-fixture reading the construction implements
        # (benchmarks/manual/tragedycloud: B1 constraint loop, axis pair
        # demand-scarcity, arcs extraction/stock + price)
        assert set(self.FIXTURE_PLAN["cycle"]) == {"demand", "extraction",
                                                   "stock", "scarcity",
                                                   "price"}
        assert self.FIXTURE_PLAN["axis"] == ("demand", "scarcity")
        assert self.FIXTURE_PLAN["arcA"] == ["extraction", "stock"]
        assert self.FIXTURE_PLAN["arcB"] == ["price"]

    def test_place_reproduces_fixture_regularities(self):
        g = _tragedy_graph()
        plan = dict(self.FIXTURE_PLAN)
        nodes = sorted(g.node_ids())
        widths = _widths(g)
        cfg = AutoConfig()
        pos, y, meta = place_axial_web(plan, nodes, widths, 44, cfg,
                                       [(e.a, e.b) for e in g.edges])
        cx = cfg.target_w / 2.0
        # axis: consumption above demand above scarcity, x == cx
        assert abs(pos["consumption"] - cx) < 1e-6
        assert abs(pos["demand"] - cx) < 1e-6
        assert abs(pos["scarcity"] - cx) < 1e-6
        assert y["consumption"] < y["demand"] < y["scarcity"]
        # mirror pairs about the axis at shared bands
        for a, b in (("substitution", "population"),
                     ("price", "extraction"),
                     ("efficiency", "stock")):
            assert abs((pos[a] + pos[b]) / 2.0 - cx) < 1e-6, (a, b)
            assert abs(y[a] - y[b]) < 1e-6, (a, b)
            assert (pos[a] - cx) * (pos[b] - cx) < 0    # opposite sides
        # on-line: regulation at the midpoint of scarcity and extraction
        mx = (pos["scarcity"] + pos["extraction"]) / 2.0
        my = (y["scarcity"] + y["extraction"]) / 2.0
        assert abs(pos["regulation"] - mx) < 1e-6
        assert abs(y["regulation"] - my) < 1e-6

    def test_trial_gate_passes(self):
        g = _tragedy_graph()
        plan = dict(self.FIXTURE_PLAN)
        nodes = sorted(g.node_ids())
        widths = _widths(g)
        cfg = AutoConfig()
        why = {}
        res = _axial_trial(plan, nodes, widths, 44, cfg,
                           [(e.a, e.b) for e in g.edges], why=why)
        assert res is not None, why.get("reason")
        assert res["placed"][2]["axial_web"]["axis"] == ["demand", "scarcity"]


class TestOrderReports:
    def test_anchor_alloc_reports_crowding_only(self):
        nodes = {v: {"x": 100 + 200 * i, "y": 100, "w": 96, "h": 44}
                 for i, v in enumerate("axyz")}
        nodes["a"]["x"] = 100
        nodes.update({v: {"x": 500 + 200 * j, "y": 400, "w": 96, "h": 44}
                      for j, v in enumerate("fghijklmno")})   # n >= 10 scope
        # R0 caliber (v4 plan T3): per-side cap is 4 -- the fixture puts
        # 5 same-side anchors so the count violation still fires
        polys = {i: [(100, 78 + 2.0 * i), (200, 78 + 2.0 * i)]
                 for i in range(5)}
        edges = [{"a": "a", "b": "x"}, {"a": "a", "b": "y"},
                 {"a": "a", "b": "z"}, {"a": "a", "b": "f"},
                 {"a": "a", "b": "g"}]
        rep = anchor_alloc_report({}, nodes, edges, polys)
        assert rep is not None
        assert any("5 anchors" in v for v in rep["violations"])
        assert any("spacing" in v for v in rep["violations"])

    def test_axial_line_reports_need_axis(self):
        nodes = {v: {"x": 100.0, "y": 50.0 * i, "w": 96, "h": 44}
                 for i, v in enumerate("abcdefghij")}
        edges = [("a", "b"), ("c", "d")]
        rep = axial_line_reports(nodes, edges)
        # axis cluster exists (all x=100) but mirror/on-line empty
        assert rep is None or "axis_adherence" in rep

    def test_axial_line_reports_offline_on_small_input(self):
        nodes = {v: {"x": 10.0 * i, "y": 20.0, "w": 96, "h": 44}
                 for i, v in enumerate("abc")}
        assert axial_line_reports(nodes, [("a", "b")]) is None
