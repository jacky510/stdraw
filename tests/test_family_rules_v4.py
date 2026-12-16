# -*- coding: utf-8 -*-
"""v4 rule-table unit tests: criteria, matcher, adoption bar, grid snap,
gate-set wiring, scene pass-through, golden-safe scope (card round-3)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__),
                                                "..")))

from stdraw import family_rules as fr                      # noqa: E402
from stdraw.dsl import parse as dsl_parse                  # noqa: E402
from stdraw.layout_auto import _fam_grid_snap              # noqa: E402
from stdraw import cert_gates as cg                        # noqa: E402
from stdraw import metrics as _metrics                     # noqa: E402

WB = os.environ.get(
    "STDRAW_WB_DIR",
    os.path.expanduser(os.path.join(
        "~", "WorkBuddy", "2026-12-03-19-46-25", "outputs", "stdraw-n10")))
CORPUS = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                      "..", "benchmarks", "corpus", "random"))


class _Cfg:
    min_gap = 16.0
    target_w = 900.0
    top = 40.0
    pitch = 56.0
    park_y = 40.0


def _match(path):
    graph = dsl_parse(open(path, encoding="utf-8").read())
    nodes = sorted(graph.node_ids())
    return fr.match(graph, nodes, {v: 140 for v in nodes}, 44, _Cfg())


@pytest.mark.skipif(not os.path.exists(os.path.join(WB, "tragedycloud-10.cld")),
                    reason="WorkBuddy trio not present on this machine")
def test_founder_hits_r1():
    m = _match(os.path.join(WB, "tragedycloud-10.cld"))
    assert m["rule"] == "R1" and m["family"] == "axial-web"
    assert m["criteria"]["Ax"] is not None and m["criteria"]["Ax"] <= 4.0
    assert m["criteria"]["Sym"] is not None and m["criteria"]["Sym"] <= fr.SYM_MAX
    assert m["version"] == fr.RULE_TABLE_VERSION


@pytest.mark.skipif(not os.path.exists(os.path.join(WB, "bullwhip-10.cld")),
                    reason="WorkBuddy trio not present on this machine")
def test_bullwhip_hits_r2():
    m = _match(os.path.join(WB, "bullwhip-10.cld"))
    assert m["rule"] == "R2" and m["family"] == "flow-grid"
    assert m["criteria"]["L_main"] >= fr.L_MAIN_MIN
    assert m["criteria"]["k_core"] >= fr.K_CORE_MIN


def test_golden_classics_stay_out_of_r1r2():
    """Golden-safe scope: every golden classic misses R1/R2 (measured
    L_main 3-7), so the tier-0 slot never preempts them and the golden
    gate stays byte-frozen."""
    gd = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                      "..", "tests", "golden"))
    for fn in sorted(os.listdir(gd)):
        if not fn.endswith(".cld"):
            continue
        m = _match(os.path.join(gd, fn))
        assert m["rule"] not in ("R1", "R2"), (fn, m["rule"], m["criteria"])


def test_match_is_deterministic():
    p = os.path.join(CORPUS, "random-n10-i00.cld")
    if not os.path.exists(p):
        pytest.skip("corpus random not present")
    a = _match(p)
    b = _match(p)
    assert a == b


def test_grid_snap_even_and_order_stable():
    pos = {"a": 107.4, "b": 240.0, "c": 508.6666}
    y = {"a": 235.2, "b": 236.0, "c": 92.0}
    p2, y2 = _fam_grid_snap(pos, y)
    for d in (p2, y2):
        for v in d:
            assert d[v] % 2 == 0
    # equal coordinates stay equal (mirror/axis property survives)
    assert p2["b"] == 240 and y2["b"] == 236


class _FakeST:
    def __init__(self, plan):
        self.plans = {"fam_flow": plan}
        self.mode_rules = []


def test_adoption_bar_refuses_nonzero_router_crossings():
    from stdraw.layout_auto import _family_adoption_bar
    st = _FakeST({"trial_stats": {"router_crossings": 1,
                                  "visual_crossings": 0}})
    assert _family_adoption_bar(st, "fam_flow", "family-rule R2") is False
    assert st.plans["fam_flow"] is None
    # no trace row on refusal (byte continuity for refused candidates)
    assert st.mode_rules == []


def test_adoption_bar_passes_zero():
    from stdraw.layout_auto import _family_adoption_bar
    st = _FakeST({"trial_stats": {"router_crossings": 0,
                                  "visual_crossings": 0}})
    assert _family_adoption_bar(st, "fam_flow", "family-rule R2") is True


def test_family_gate_sets_registered_before_layered():
    names = [s["mode"] for s in cg.MODE_GATE_SETS]
    assert names.index("flow-grid") < names.index("layered")
    assert names.index("axial-web") < names.index("layered")


def test_family_gate_builders_demote_mechanical_trio():
    class _C:
        flow_grid_mode = True
        axial_web_mode = True
        flow_grid = {"chain": ["a", "b"]}
        axial_web = {"axis": ["a", "b"]}
    # builder-level check without a full certificate context: the N/A keys
    # are literal in the builders
    import inspect
    src = inspect.getsource(cg._gates_flowgrid)
    for k in ("cv_le_035", "pitch_uniform", "column_snap24_ge_060"):
        assert '"%s": N_A' % k in src
    src = inspect.getsource(cg._gates_axialweb)
    for k in ("cv_le_035", "pitch_uniform", "column_snap24_ge_060"):
        assert '"%s": N_A' % k in src


def test_sym_max_calibrated_from_founder():
    """The draft 0.15 was pre-measurement; the founder measures 2/13."""
    assert fr.SYM_MAX == pytest.approx(0.16)
    assert 2.0 / 13.0 <= fr.SYM_MAX


def test_scene_from_auto_passes_family_meta():
    v4 = {"nodes": {}, "edges": [],
          "meta": {"flow_grid": {"chain": ["a"]},
                   "axial_web": {"axis": ["a", "b"]},
                   "family_rule": {"rule": "R1"}}}
    scene = _metrics.scene_from_auto(v4)
    assert scene["flow_grid"] == {"chain": ["a"]}
    assert scene["axial_web"] == {"axis": ["a", "b"]}
    assert scene["family_rule"] == {"rule": "R1"}
