#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ring-family placement-layer penalty (layout-layer CV/isolation + detour
feedback) unit tests.

Covers (ADR-0022 fixes 3+4, landed on the stdraw20 lesson "detour is the
compensation of a placement failure; routing feeds back into placement"):

  1. metrics.nn_center_cv is the SAME caliber as the delivered certificate's
     ``spacing_cv`` (single source, measured on delivered coordinates);
  2. the repro figure (shifting-the-burden shape with @pair/@delay): the
     delivered detour ratio is <= 1.1x for every edge, the global NN CV is
     <= 0.35 (the isolated ring vertex is gone), and the delivery still
     passes every geometry check (the feedback can never trade a gate for
     a shorter line);
  3. the adopted rotation is recorded honestly in meta
     (placement_penalty_feedback) with before/after detour numbers;
  4. determinism: the same input produces byte-identical layouts, pinned
     or ladder-selected;
  5. the ranking pass is disabled under _RING_LADDER_CTX False (the
     delivery-level evaluation must not recurse into another scan);
  6. _placement_penalty_score orders candidates by
     (hard-gate proxy fails, worst detour, global CV).

The integration tests below run the full auto pipeline on the repro
figure (a 5-node ring graph whose rot-0 delivery detours 1.46x), so they
cost real seconds by design -- this is the acceptance anchor.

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

from stdraw.dsl import parse
from stdraw.layout_auto import (_RING_LADDER_CTX, _RING_ROT_CTX,
                                RING_CV_PENALTY_TRIGGER,
                                RING_DETOUR_TRIGGER, _placement_penalty_score,
                                _ring_trial, layout, AutoConfig)
from stdraw.metrics import certificate_auto, nn_center_cv, scene_from_auto

REPRO_DSL = '''graph "转嫁负担·语义提示"

var symptom "问题症状"
var quick "症状解投入"
var fundamental "根本解投入"
var sideeffect "副作用累积"
var dependence "对症状解依赖"

symptom -> + quick @loops B1,R1,R2 @delay
quick -> - symptom @loops B1
symptom -> + fundamental @loops B2
fundamental -> - symptom @loops B2,R2
quick -> + sideeffect @loops R1
sideeffect -> + symptom @loops R1
quick -> + dependence @loops R2
dependence -> - fundamental @loops R2

loop R1 "副作用反噬" "R" [symptom, quick, sideeffect]
loop B1 "症状缓解" "B" [symptom, quick]
loop R2 "依赖侵蚀根本解" "R" [symptom, quick, dependence, fundamental]
loop B2 "根本治理" "B" [symptom, fundamental]
@main R1
@order R1,B1,R2,B2
@pair symptom,quick
'''


def _layout_json(v4):
    """Canonical layout dump minus the version field (golden-gate caliber)."""
    lay = json.loads(json.dumps(v4))
    lay.pop("engine_version", None)
    return json.dumps(lay, sort_keys=True, ensure_ascii=False)


def _detour_ratios(v4):
    out = {}
    for e in v4["edges"]:
        pts = e["route"]["points"]
        seg = sum(math.dist(pts[i], pts[i + 1])
                  for i in range(len(pts) - 1))
        d = math.dist(pts[0], pts[-1])
        out[(e["a"], e["b"])] = (seg / d) if d > 1e-9 else 1.0
    return out


# -- 1. single source: nn_center_cv == certificate spacing_cv ------------
def test_nn_center_cv_matches_certificate():
    v4 = layout(parse(REPRO_DSL))
    m = certificate_auto(scene_from_auto(v4))["metrics"]
    cen = {v: (p["x"], p["y"]) for v, p in v4["nodes"].items()}
    assert abs(nn_center_cv(cen) - m["spacing_cv"]) <= 5e-4, \
        "nn_center_cv must measure the same number as the certificate"


# -- 2/3. repro figure: detour <= 1.1x, CV <= 0.35, gates stay green ----
def test_repro_detour_feedback_delivery():
    v4 = layout(parse(REPRO_DSL))
    ratios = _detour_ratios(v4)
    worst = max(ratios.values())
    assert worst <= RING_DETOUR_TRIGGER + 0.02, \
        f"delivered worst detour {worst:.3f} above the 1.1x trigger"
    sq = ratios[("symptom", "quick")]
    assert sq <= RING_DETOUR_TRIGGER, \
        f"symptom->quick detour {sq:.3f} above 1.1x (was 1.464 before)"
    # global regularity entered the penalty: CV well under the old gate
    cen = {v: (p["x"], p["y"]) for v, p in v4["nodes"].items()}
    cv = nn_center_cv(cen)
    assert cv <= RING_CV_PENALTY_TRIGGER, \
        f"global NN CV {cv:.3f} above {RING_CV_PENALTY_TRIGGER} (was 0.382)"
    # the feedback can never trade a delivered gate for a shorter line
    from stdraw import check as _check
    rep = _check.auto_geometry_report(v4)
    assert rep["fail"] == 0, f"delivery regressed geometry checks: {rep}"
    # honest provenance record with before/after numbers
    rec = v4["meta"].get("placement_penalty_feedback")
    assert rec and rec["adopted_rot_deg"] != 0
    assert rec["detour_worst_before"] > RING_DETOUR_TRIGGER
    assert rec["detour_worst_after"] <= rec["detour_worst_before"]


# -- 4. determinism ------------------------------------------------------
def test_determinism_two_runs_identical():
    a = _layout_json(layout(parse(REPRO_DSL)))
    b = _layout_json(layout(parse(REPRO_DSL)))
    assert a == b, "ladder-selected delivery must be deterministic"


def test_pinned_rotation_deterministic():
    _t = _RING_ROT_CTX.set(125)
    try:
        a = _layout_json(layout(parse(REPRO_DSL)))
        b = _layout_json(layout(parse(REPRO_DSL)))
    finally:
        _RING_ROT_CTX.reset(_t)
    assert a == b, "pinned-rotation delivery must be deterministic"


# -- 5. ranking pass disabled under the delivery-level context -----------
def test_ranking_disabled_under_ctx():
    g = parse(REPRO_DSL)
    edges = tuple((e.a, e.b) for e in g.edges)
    from stdraw import ringlayout, textmetrics
    plan = ringlayout.detect_ring(g)
    cfg = AutoConfig()
    widths = {}
    for v in g.node_ids():
        nd = g.id2node()[v]
        w, _h = textmetrics.card_size(nd.label, nd.value, cfg.fs_title,
                                      cfg.fs_value, min_w=cfg.card_min_w,
                                      value_pad=cfg.value_pad_extra)
        widths[v] = w
    adj, _ = ringlayout._adjacency(edges)
    _t1 = _RING_LADDER_CTX.set(False)
    _t2 = _RING_ROT_CTX.set(0)
    try:
        p = _ring_trial(plan, g.node_ids(), widths, 44, cfg, edges)
    finally:
        _RING_LADDER_CTX.reset(_t1)
        _RING_ROT_CTX.reset(_t2)
    assert p is not None and p["penalty"]["detour_worst"] > RING_DETOUR_TRIGGER
    assert "feedback_candidates" not in p, \
        "ranking pass must be disabled while the delivery-level evaluation runs"


# -- 6. candidate score ordering ----------------------------------------
def test_placement_penalty_score_ordering():
    nodes = ["a", "b", "c", "d"]
    widths = {v: 96 for v in nodes}
    edges = [("a", "b"), ("c", "d")]
    cfg = AutoConfig()
    compact_xy = {"a": (100, 100), "b": (200, 100),
                  "c": (100, 200), "d": (200, 200)}
    scattered_xy = {"a": (100, 100), "b": (600, 100),
                    "c": (100, 700), "d": (900, 700)}
    compact = ({v: p[0] for v, p in compact_xy.items()},
               {v: p[1] for v, p in compact_xy.items()})
    scattered = ({v: p[0] for v, p in scattered_xy.items()},
                 {v: p[1] for v, p in scattered_xy.items()})
    s_c = _placement_penalty_score(compact[0], compact[1],
                                   nodes, widths, 44, cfg, edges)
    s_s = _placement_penalty_score(scattered[0], scattered[1],
                                   nodes, widths, 44, cfg, edges)
    assert s_c < s_s, f"compact placement {s_c} must score under scattered {s_s}"
    # the CV component reflects the NN-center caliber (isolated form loses)
    assert s_c[2] < s_s[2]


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
    print("All ring placement penalty tests passed.")
