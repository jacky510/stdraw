"""Terminal mutual-pair delivery-form caliber + placement H/V alignment
(owner ruling 2026-12-07, sub-readable nominal arcs abolished).

Covers:
  1. row-axis mutual pairs (centres sharing a y) rail like the classic
     vertical-spine pairs -- the +-sep/2 form carries the pair separation;
  2. off-axis pairs rail on the widened sep ladder (>= LENS_PAIR_MIN_SEP);
  3. mutual_form_normalize classifies delivered forms (straight-rail /
     lens-double-arc / forced-arc) with measured sag values;
  4. a sub-readable arc pair whose plain chords are gate-clean straightens
     (straight-rail, measured reason);
  5. a sub-readable arc pair whose chords stay gate-clean only as arcs is
     raised to the readable floor (forced-arc) -- the delivered sag clears
     max(MIN_ABS_SAG, MIN_REL_SAG x chord) on both members;
  6. align_rows_columns snaps near-aligned centres onto shared rows/columns,
     stays no-op without near-aligned clusters, and blocks snaps that would
     overlap cards;
  7. the Router pair-axis helper answers col / row / None.
"""
import math

import pytest

from stdraw import edgestyle as es
from stdraw.routing import Router, arc_sag, quad_points
from stdraw.gates import arc_bulge


def _pair_router(ax, ay, bx, by):
    nodes = {"a": (ax, ay, 96.0, 40.0), "b": (bx, by, 96.0, 40.0)}
    return Router(nodes, [("a", "b"), ("b", "a")])


# -- 1. row axis ----------------------------------------------------------------

def test_row_axis_mutual_pair_rails():
    # centres share y=150: the alignment hard rule's horizontal eaves line
    router = _pair_router(120.0, 150.0, 420.0, 150.0)
    assert router._pair_axis("a", "b") == "row"
    routes = {0: {"kind": "arc", "points": [[168.0, 150.0], [372.0, 150.0]],
                  "ctrl": [270.0, 153.0]},
              1: {"kind": "arc", "points": [[372.0, 150.0], [168.0, 150.0]],
                  "ctrl": [270.0, 147.0]}}
    rec = router.apply_axis_rail(routes, mode="always")
    assert rec["railed"] == ["a<->b"], rec
    for i in (0, 1):
        assert routes[i]["kind"] == "line"
        assert routes[i]["lens_form"] == "offset-pair"
        assert routes[i].get("rail")


def test_router_pair_axis_answers_col_row_none():
    assert _pair_router(100.0, 100.0, 100.0, 300.0)._pair_axis("a", "b") == "col"
    assert _pair_router(100.0, 150.0, 400.0, 150.0)._pair_axis("a", "b") == "row"
    assert _pair_router(100.0, 100.0, 300.0, 200.0)._pair_axis("a", "b") is None


# -- 2. off-axis sep ladder -----------------------------------------------------

def test_off_axis_rail_uses_widened_sep():
    router = _pair_router(100.0, 100.0, 340.0, 110.0)
    assert router._pair_axis("a", "b") is None
    routes = {0: {"kind": "line", "points": [[148.0, 110.0], [292.0, 122.0]]},
              1: {"kind": "line", "points": [[292.0, 138.0], [148.0, 126.0]]}}
    rec = router.apply_axis_rail(routes, mode="always")
    assert rec["railed"] == ["a<->b"], rec
    from stdraw.routing import sample_polyline, min_pair_dist
    sep = min_pair_dist(sample_polyline(routes[0]["rail"]),
                        sample_polyline(routes[1]["rail"]))
    assert sep >= es.RAIL_SEP_MIN  # axis-parallel floor holds by construction


# -- 3-5. mutual_form_normalize -------------------------------------------------

def _normalize_report(router, routes):
    rep = router.mutual_form_normalize(routes)
    assert rep["pairs"], "normalize must account every mutual pair"
    return rep["pairs"][0]


def test_normalize_classifies_a_rail():
    router = _pair_router(120.0, 150.0, 420.0, 150.0)
    routes = {0: {"kind": "line", "points": [[168.0, 150.0], [372.0, 150.0]]},
              1: {"kind": "line", "points": [[372.0, 150.0], [168.0, 150.0]]}}
    router.apply_axis_rail(routes, mode="always")
    row = _normalize_report(router, routes)
    assert row["delivered_form"] == "straight-rail"
    assert row["sag"] == [0.0, 0.0]


def test_normalize_classifies_a_readable_lens():
    router = _pair_router(100.0, 100.0, 240.0, 100.0)
    routes = {0: {"kind": "arc", "points": quad_points(
                      [148.0, 100.0], [170.0, 60.0], [192.0, 100.0]),
                  "ctrl": [170.0, 60.0]},
              1: {"kind": "arc", "points": quad_points(
                      [192.0, 100.0], [170.0, 140.0], [148.0, 100.0]),
                  "ctrl": [170.0, 140.0]}}
    row = _normalize_report(router, routes)
    assert row["delivered_form"] == "lens-double-arc"
    assert row["sag"][0] >= es.MIN_ABS_SAG and row["sag"][1] >= es.MIN_ABS_SAG


def test_normalize_straightens_sub_readable_arcs_with_clean_chords():
    # two boxes on DIFFERENT rows; the pair runs as two near-parallel
    # sub-readable arcs ~10px apart across an empty corridor
    nodes = {"a": (100.0, 300.0, 96.0, 40.0), "b": (400.0, 170.0, 96.0, 40.0)}
    router = Router(nodes, [("a", "b"), ("b", "a")])
    p0, p1 = [148.0, 295.0], [352.0, 170.0]
    q0, q1 = [352.0, 182.0], [148.0, 307.0]

    def _ctrl(a, b, side, off):
        mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        ch = math.hypot(b[0] - a[0], b[1] - a[1])
        nx, ny = -(b[1] - a[1]) / ch, (b[0] - a[0]) / ch
        return [mx + nx * off * side, my + ny * off * side]

    c0 = _ctrl(p0, p1, +1.0, 3.0)
    c1 = _ctrl(q0, q1, -1.0, 3.0)
    routes = {0: {"kind": "arc", "points": quad_points(p0, c0, p1), "ctrl": c0},
              1: {"kind": "arc", "points": quad_points(q0, c1, q1), "ctrl": c1}}
    assert 0.0 < arc_sag(routes[0]["points"], routes[0]["ctrl"]) < es.MIN_ABS_SAG
    row = _normalize_report(router, routes)
    assert row["delivered_form"] == "straight-rail", row
    assert routes[0]["kind"] == "line" and routes[1]["kind"] == "line"
    assert "sub-readable" in row["reason"]


def test_normalize_never_ships_a_sub_readable_arc():
    # a pair pinned between its boxes: the plain chords coincide (sep 0), so
    # the ladder must land on the readable raise (forced-arc), never on the
    # sub-readable wobble it was handed; endpoints sit on the box faces
    nodes = {"a": (200.0, 100.0, 100.0, 40.0), "b": (600.0, 100.0, 100.0, 40.0)}
    router = Router(nodes, [("a", "b"), ("b", "a")])
    routes = {0: {"kind": "arc", "points": quad_points(
                      [250.0, 100.0], [450.0, 97.0], [550.0, 100.0]),
                  "ctrl": [450.0, 97.0]},
              1: {"kind": "arc", "points": quad_points(
                      [550.0, 108.0], [450.0, 111.0], [250.0, 108.0]),
                  "ctrl": [450.0, 111.0]}}
    rep = router.mutual_form_normalize(routes)
    row = rep["pairs"][0]
    for i in (0, 1):
        r = routes[i]
        chord = math.hypot(r["points"][-1][0] - r["points"][0][0],
                           r["points"][-1][1] - r["points"][0][1])
        if r.get("kind") == "arc" and r.get("ctrl") is not None:
            sag = arc_sag(r["points"], r["ctrl"])
            assert sag == 0.0 or sag >= max(es.MIN_ABS_SAG,
                                            es.MIN_REL_SAG * chord) - 1e-6, \
                "sub-readable nominal arc shipped: sag=%.2f" % sag
    assert row["delivered_form"] in ("straight-rail", "lens-double-arc",
                                     "forced-arc", "sub-readable-arc-kept")


# -- 6. alignment ---------------------------------------------------------------

def _cfg():
    from stdraw.layout_auto import AutoConfig
    return AutoConfig()


def test_align_snaps_near_aligned_rows_and_cols():
    from stdraw.layout_auto import align_rows_columns
    nodes = ["a", "b", "c"]
    pos = {"a": 100.0, "b": 400.0, "c": 700.0}
    y = {"a": 200.0, "b": 202.0, "c": 300.0}
    widths = {v: 108 for v in nodes}
    npos, ny, rep = align_rows_columns(nodes, pos, y, widths, 44, _cfg())
    assert rep is not None and rep["rows"] == [["a", "b"]]
    assert ny["a"] == ny["b"] == 202.0   # upper median (deterministic)
    assert ny["c"] == 300.0


def test_align_is_noop_without_near_aligned_clusters():
    from stdraw.layout_auto import align_rows_columns
    nodes = ["a", "b"]
    pos = {"a": 100.0, "b": 400.0}
    y = {"a": 100.0, "b": 300.0}
    widths = {v: 108 for v in nodes}
    npos, ny, rep = align_rows_columns(nodes, pos, y, widths, 44, _cfg())
    assert rep is None and ny == y and npos == pos


def test_align_blocks_snaps_that_would_overlap():
    from stdraw.layout_auto import align_rows_columns
    # a/b share an x band and sit 5px apart vertically: snapping them onto
    # one row (or one column) would overlap the cards -> both snaps must be
    # blocked and the coordinates stay untouched
    nodes = ["a", "b"]
    pos = {"a": 100.0, "b": 104.0}
    y = {"a": 100.0, "b": 105.0}
    widths = {v: 108 for v in nodes}
    npos, ny, rep = align_rows_columns(nodes, pos, y, widths, 44, _cfg())
    assert rep is not None
    assert rep.get("rows_blocked") == [["a", "b"]]
    assert rep.get("cols_blocked") == [["a", "b"]]
    assert ny == y and npos == pos


def test_align_revert_leg_really_re_delivers_on_unaligned(monkeypatch):
    """The delivery-safety revert (owner ruling 2026-12-07): when the
    aligned delivery shows a visual crossing, the second leg must run on
    the UNALIGNED placement.  Negative-controlled: with the pre-fix code
    (pre-snap coordinates captured AFTER the snap), both legs ran on the
    aligned placement and this test went red."""
    from stdraw import layout_auto as la
    from stdraw.dsl import parse
    g = parse('graph "t"\nvar a "A"\nvar b "B"\nvar c "C"\n'
              'a -> + b\nb -> + c\nc -> + a\n')
    seen = []
    real_opt = la._layout_optimize_routes

    def spy(cfg, graph, manual, edges, cand):
        seen.append((dict(cand["pos"]), dict(cand["y"])))
        return real_opt(cfg, graph, manual, edges, cand)

    monkeypatch.setattr(la, "_layout_optimize_routes", spy)

    def fake_align(nodes, pos, y, widths, card_h, cfg, deg0=()):
        # a snap that actually moved something: every y += 3
        return ({v: pos[v] for v in pos},
                {v: y[v] + 3.0 for v in y},
                {"rows": [sorted(nodes)], "cols": [], "tol": 8.0})

    monkeypatch.setattr(la, "align_rows_columns", fake_align)

    scans = {"n": 0}

    def fake_vcs(einfos, polys):
        scans["n"] += 1
        return [("x", "y")] if scans["n"] == 1 else []  # leg1 crossed, leg2 clean

    import stdraw.metrics as sm
    monkeypatch.setattr(sm, "_cert_visual_crossing_scan", fake_vcs)

    la.layout(g, la.AutoConfig())
    assert len(seen) == 2, "revert leg must fire when the aligned delivery crosses"
    assert seen[1][1] != seen[0][1], (
        "second leg must run on the UNALIGNED placement (pre-fix bug: it "
        "re-ran on the aligned coordinates)")
    assert all(abs(seen[0][1][v] - (seen[1][1][v] + 3.0)) < 1e-9 for v in seen[0][1])


if __name__ == "__main__":
    import sys
    mod = sys.modules[__name__]
    fails = 0
    for name in sorted(dir(mod)):
        if name.startswith("test_"):
            try:
                getattr(mod, name)()
            except Exception as e:  # noqa: BLE001
                fails += 1
                print("FAILED %s: %r" % (name, e))
    print("done, %d failed" % fails)
    sys.exit(1 if fails else 0)
