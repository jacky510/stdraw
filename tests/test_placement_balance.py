#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Placement-balance card features: joint residual ring spacing balance,
arrowhead-at-midpoint delivery, and the certificate's same-source re-check.

Covered:
  1. annotations.edge_arrow_pose -- the single arrow-pose source: quadratic
     Bezier midpoint/tangent for arcs, polyline arc-length midpoint for
     everything else;
  2. the delivered burden figure (declared-loop ring): grade best, global
     NN CV <= RING_CV_BALANCE_TRIGGER, meta.ring.balance provenance present,
     every arrow pose == the route midpoint recomputed with the SAME source
     function, and the certificate reports arrows_at_midpoint true;
  3. determinism: the balanced delivery is reproducible;
  4. an already-balanced ring placement is a byte no-op (no balance record).

Standard pytest test functions; a direct-run shim stays at the bottom
because tests/ci_checks.py phases execute files with plain python.
"""
import json
import math
import os
import sys

try:
    import pytest
except ImportError:          # direct-run shim mode (ci_checks: no pytest)
    pytest = None

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw.annotations import edge_arrow_pose
from stdraw.dsl import parse
from stdraw.layout_auto import (RING_CV_BALANCE_TRIGGER, layout)
from stdraw.metrics import certificate_auto, scene_from_auto

REPRO_PATH = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "tests", "data", "burden-shift.cld")


def _jsonable(v4):
    lay = json.loads(json.dumps(v4))
    lay.pop("engine_version", None)
    return json.dumps(lay, sort_keys=True, ensure_ascii=False)


def _nn_cv(pos, y):
    pts = [(pos[v], y[v]) for v in pos]
    nns = [min(math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
               for j in range(len(pts)) if j != i) for i in range(len(pts))]
    m = sum(nns) / len(nns)
    return math.sqrt(sum((d - m) ** 2 for d in nns) / len(nns)) / m


# -- 1. arrow pose source -------------------------------------------------
def test_arrow_pose_arc_exact_midpoint():
    p0, c, p1 = [0.0, 0.0], [10.0, 10.0], [20.0, 0.0]
    mx, my, ang = edge_arrow_pose([p0, p1], c)
    assert abs(mx - 10.0) < 1e-9 and abs(my - 5.0) < 1e-9
    assert abs(ang) < 1e-9          # chord direction p1 - p0


def test_arrow_pose_polyline_midpoint():
    # L path: (0,0) -> (40,0) -> (40,30): arclength midpoint at 35px falls
    # ON THE FIRST segment -> (35, 0), tangent = +x
    mx, my, ang = edge_arrow_pose([[0, 0], [40, 0], [40, 30]])
    assert abs(mx - 35.0) < 1e-9 and abs(my) < 1e-9
    assert abs(ang) < 1e-6


# -- 2. delivered figure --------------------------------------------------
def test_delivered_figure_balanced_and_midpoint_arrows():
    g = parse(open(REPRO_PATH, encoding="utf-8").read())
    v4 = layout(g)
    cert = certificate_auto(scene_from_auto(v4))
    assert cert["grade"] == "best", cert["grade"]
    assert not cert["blocking_gates"], cert["blocking_gates"]
    # joint residual balance adopted: the greedy CV floor (0.25) is beaten
    cv = _nn_cv({v: p["x"] for v, p in v4["nodes"].items()},
                {v: p["y"] for v, p in v4["nodes"].items()})
    assert cv <= RING_CV_BALANCE_TRIGGER, cv
    bal = ((v4["meta"].get("ring") or {}).get("balance"))
    assert bal and bal["cv_after"] < bal["cv_before"], bal
    # every delivered arrow pose == the route midpoint (same-source)
    # recomputed through the SAME branch ladder the engine ships with
    # (layout_auto final re-derivation: rail -> arc ctrl -> points), so a
    # mutual rail (offset-pair) measures on its rail lines, not the chord.
    for e in v4["edges"]:
        r = e["route"]
        if r.get("rail"):
            pose = edge_arrow_pose(r["rail"])
        elif r.get("kind") == "arc" and r.get("ctrl") is not None:
            pose = edge_arrow_pose(r["points"], r.get("ctrl"))
        else:
            pose = edge_arrow_pose(r.get("points") or [])
        assert pose is not None
        assert math.hypot(pose[0] - e["arrow"][0],
                          pose[1] - e["arrow"][1]) <= 0.11, (e["a"], e["b"])
        assert abs((pose[2] - e["arrow_angle"] + 180.0) % 360.0 - 180.0) <= 0.11
    # the certificate re-measures with the same source
    assert cert["reports"]["arrows_at_midpoint"] is True


# -- 3. determinism --------------------------------------------------------
def test_balance_deterministic():
    g = parse(open(REPRO_PATH, encoding="utf-8").read())
    assert _jsonable(layout(g)) == _jsonable(layout(g))


# -- 4. already-balanced placement is a byte no-op -------------------------
def test_balanced_ring_has_no_balance_record():
    # a pure 4-cycle ring covers every node: no residuals -> no balance
    dsl = ('graph "ring4"\n'
           'var a "a"\nvar b "b"\nvar c "c"\nvar d "d"\n'
           'a -> + b @loops R1\nb -> + c @loops R1\nc -> + d @loops R1\n'
           'd -> + a @loops R1\n'
           'loop R1 "loop" "R" [a, b, c, d]\n')
    g = parse(dsl)
    v4 = layout(g)
    ring = v4["meta"].get("ring") or {}
    assert "balance" not in ring, ring.get("balance")
    assert not ring.get("residuals"), ring.get("residuals")


if __name__ == "__main__":
    failed = []
    for name, fn in sorted(list(globals().items())):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as exc:  # noqa: BLE001 - shim reports and exits
                failed.append(name)
                print(f"FAIL {name}: {exc!r}")
    if failed:
        print(f"{len(failed)} FAILURES:", *failed, sep="\n - ")
        sys.exit(1)
    print("All placement-balance tests passed.")
