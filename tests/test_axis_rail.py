"""Axis rail (§1.2): a mutual pair on the figure's axis is two parallel lines.

The rail is the owner's ruling for S7 (2026-11-29): the axis must stay straight,
so the two directions ride either side of it instead of forming a lens.  These
tests cover the three pieces -- the geometry helper, the routing pass that
decides the pair, and the renderer that draws it.
"""

import math

from stdraw import edgestyle as es
from stdraw.render import _edge_svg
from stdraw.routing import Router


def test_rail_paths_are_parallel_and_centred_on_the_chord():
    pts = [[0.0, 0.0], [100.0, 0.0]]
    left, right = es.rail_paths(pts, sep=6.0)
    assert [p[0] for p in left] == [0.0, 100.0]
    assert all(abs(p[1] - 3.0) < 1e-9 for p in left)
    assert all(abs(p[1] + 3.0) < 1e-9 for p in right)
    gap = abs(left[0][1] - right[0][1])
    assert gap == es.RAIL_SEP_MIN


def test_rail_paths_follow_the_chord_direction():
    pts = [[0.0, 0.0], [0.0, 50.0]]          # vertical chord, normal is horizontal
    left, right = es.rail_paths(pts, sep=6.0)
    assert all(abs(p[0] + 3.0) < 1e-9 for p in left)
    assert all(abs(p[0] - 3.0) < 1e-9 for p in right)


def test_axis_pair_requires_one_shared_centre_line():
    assert es.is_axis_pair((100.0, 0.0, 96.0, 40.0), (100.0, 200.0, 96.0, 40.0))
    assert not es.is_axis_pair((100.0, 0.0, 96.0, 40.0), (140.0, 200.0, 96.0, 40.0))


def _stacked_router():
    nodes = {"a": (240.0, 100.0, 96.0, 40.0), "b": (240.0, 260.0, 96.0, 40.0)}
    edges = [("a", "b"), ("b", "a")]
    return Router(nodes, edges)


def test_stacked_mutual_pair_becomes_a_rail():
    router = _stacked_router()
    routes = {0: {"kind": "line", "points": [[240.0, 120.0], [240.0, 240.0]]},
              1: {"kind": "line", "points": [[240.0, 240.0], [240.0, 120.0]]}}
    # mode="always" is the internal seam (no CLI); the delivered caliber is
    # on_failure, covered by the blocked/press cases below
    rec = router.apply_axis_rail(routes, mode="always")
    assert rec["railed"] == ["a<->b"] and not rec["yielded"]
    for i in (0, 1):
        assert routes[i]["kind"] == "line"          # a rail is two straight lines
        assert routes[i]["lens_form"] == "offset-pair"
        assert routes[i].get("rail")


def test_the_two_halves_land_on_opposite_sides():
    router = _stacked_router()
    routes = {0: {"kind": "line", "points": [[240.0, 120.0], [240.0, 240.0]]},
              1: {"kind": "line", "points": [[240.0, 240.0], [240.0, 120.0]]}}
    router.apply_axis_rail(routes, mode="always")
    xa = routes[0]["rail"][0][0]
    xb = routes[1]["rail"][0][0]
    assert xa != xb
    assert abs(xa - xb) >= es.RAIL_SEP_MIN - 1e-9


def test_off_axis_mutual_pair_is_left_to_the_lens():
    nodes = {"a": (100.0, 100.0, 96.0, 40.0), "b": (300.0, 130.0, 96.0, 40.0)}
    router = Router(nodes, [("a", "b"), ("b", "a")])
    routes = {0: {"kind": "arc", "points": [[148.0, 120.0], [252.0, 120.0]],
                  "ctrl": [200.0, 100.0]},
              1: {"kind": "arc", "points": [[252.0, 150.0], [148.0, 150.0]],
                  "ctrl": [200.0, 170.0]}}
    rec = router.apply_axis_rail(routes)
    assert rec["railed"] == [] and "rail" not in routes[0]


def test_lens_chain_pair_keeps_its_ring():
    router = _stacked_router()
    routes = {0: {"kind": "arc", "points": [[240.0, 120.0], [240.0, 240.0]],
                  "ctrl": [226.0, 180.0]},
              1: {"kind": "arc", "points": [[240.0, 240.0], [240.0, 120.0]],
                  "ctrl": [254.0, 180.0]}}
    rec = router.apply_axis_rail(routes, lens_pairs=[("a", "b")])
    assert rec["railed"] == [] and not routes[0].get("rail")


def _theme():
    return {"edge_pos": "#f0a", "edge_neg": "#0af", "neutral": "#999",
            "text": "#fff", "muted": "#888", "card": "#111", "card_stroke": "#333",
            "bg": "#000", "accent": "#fa0"}


def test_renderer_draws_the_rail_line_only():
    edge = {"route": {"kind": "line", "points": [[240.0, 120.0], [240.0, 240.0]],
                      "rail": [[243.0, 120.0], [243.0, 240.0]],
                      "lens_form": "offset-pair"},
            "polarity": "+", "arrow": (243.0, 120.0)}
    svg = _edge_svg(edge, {}, {}, _theme())
    assert 'M 243.0 120.0 L 243.0 240.0' in svg
    assert "translate(243.0 120.0)" in svg
    # the centre line (240, ...) must not be drawn on top of the rail line
    assert 'M 240.0 120.0 L 240.0 240.0' not in svg


def test_on_failure_mode_rails_a_pair_the_lens_could_not_build():
    router = _stacked_router()
    router.mutual_lens_report = {"pairs": [{"pair": ["a", "b"],
                                            "status": "blocked"}]}
    routes = {0: {"kind": "line", "points": [[240.0, 120.0], [240.0, 240.0]]},
              1: {"kind": "line", "points": [[240.0, 240.0], [240.0, 120.0]]}}
    rec = router.apply_axis_rail(routes, mode="on_failure")
    assert rec["railed"] == ["a<->b"]


def test_on_failure_mode_keeps_a_ring_the_lens_built():
    router = _stacked_router()
    router.mutual_lens_report = {"pairs": [{"pair": ["a", "b"],
                                            "status": "built"}]}
    routes = {0: {"kind": "arc", "points": [[240.0, 120.0], [240.0, 240.0]],
                  "ctrl": [226.0, 180.0]},
              1: {"kind": "arc", "points": [[240.0, 240.0], [240.0, 120.0]],
                  "ctrl": [254.0, 180.0]}}
    rec = router.apply_axis_rail(routes, mode="on_failure")
    assert rec["railed"] == [] and not routes[0].get("rail")


def test_always_mode_overrides_a_built_ring():
    router = _stacked_router()
    router.mutual_lens_report = {"pairs": [{"pair": ["a", "b"],
                                            "status": "built"}]}
    routes = {0: {"kind": "arc", "points": [[240.0, 120.0], [240.0, 240.0]],
                  "ctrl": [226.0, 180.0]},
              1: {"kind": "arc", "points": [[240.0, 240.0], [240.0, 120.0]],
                  "ctrl": [254.0, 180.0]}}
    rec = router.apply_axis_rail(routes, mode="always")
    assert rec["railed"] == ["a<->b"]


# ── table 1.3: the axis never arcs ─────────────────────────────────────────
def test_axis_edge_is_straightened():
    router = Router({"a": (240.0, 100.0, 96.0, 40.0),
                     "b": (240.0, 260.0, 96.0, 40.0)}, [("a", "b")])
    routes = {0: {"kind": "arc", "points": [[240.0, 120.0], [240.0, 240.0]],
                  "ctrl": [254.0, 180.0]}}
    rec = router.apply_axis_straight(routes, engine="column-construct")
    assert rec["straightened"] == ["a->b"] and not rec["yielded"]
    assert routes[0]["kind"] == "line"
    assert routes[0]["straightened_from"] == "axis"


def test_figure_without_an_axis_is_left_alone():
    router = Router({"a": (240.0, 100.0, 96.0, 40.0),
                     "b": (240.0, 260.0, 96.0, 40.0)}, [("a", "b")])
    routes = {0: {"kind": "arc", "points": [[240.0, 120.0], [240.0, 240.0]],
                  "ctrl": [254.0, 180.0]}}
    rec = router.apply_axis_straight(routes, engine="ring-cycle")
    assert rec["axis_x"] is None and routes[0]["kind"] == "arc"


def test_edge_that_merely_joins_two_column_boxes_is_not_the_axis():
    # endpoints swing outside the column: this is a wrap-around arm, not the
    # skeleton, and straightening it would be a false positive
    router = Router({"a": (240.0, 100.0, 96.0, 40.0),
                     "b": (240.0, 260.0, 96.0, 40.0)}, [("a", "b")])
    routes = {0: {"kind": "arc", "points": [[270.0, 120.0], [270.0, 240.0]],
                  "ctrl": [300.0, 180.0]}}
    rec = router.apply_axis_straight(routes, engine="column-construct")
    assert rec["straightened"] == [] and routes[0]["kind"] == "arc"


def test_on_failure_mode_refuses_a_rail_whose_body_presses_its_own_box():
    """The certificate's own-box body caliber applies to the drawn rail too:
    the +-sep/2 offset can push the rail BODY (beyond the 6px attachment
    stub) into a box's 1px-inflated rect on a diagonal chord (measured:
    brand-flywheel awareness->ad_effect).  A rail that presses its own box
    is refused and the pair is returned byte-for-byte."""
    nodes = {"a": (96.0, 156.0, 96.0, 44.0), "b": (244.0, 70.0, 124.0, 44.0)}
    router = Router(nodes, [("a", "b"), ("b", "a")])
    router.mutual_lens_report = {"pairs": [{"pair": ["a", "b"],
                                            "status": "tilt"}]}
    routes = {0: {"kind": "line", "points": [[141.0, 137.0], [230.1, 89.0]]},
              1: {"kind": "line", "points": [[230.1, 89.0], [141.0, 137.0]]}}
    saved = {0: list(routes[0]["points"]), 1: list(routes[1]["points"])}
    rec = router.apply_axis_rail(routes, mode="on_failure")
    assert rec["railed"] == [] and rec["yielded"] == ["a<->b"]
    for i in (0, 1):
        assert routes[i].get("rail") is None
        assert routes[i]["kind"] == "line"
        assert routes[i]["points"] == saved[i]      # byte-for-byte return


def test_on_failure_mode_rails_a_ring_that_presses_a_box():
    """H1 outranks the ring: a lens arc that runs into a third box degrades.

    The pair sits on the axis (a above b), the ring bulges left towards a box
    that stands in the way, and the delivered arc really does intersect it --
    so the pass must not keep the ring just because it is a ring.
    """
    nodes = {"a": (240.0, 100.0, 96.0, 40.0),
             "b": (240.0, 260.0, 96.0, 40.0),
             "c": (152.0, 190.0, 96.0, 40.0)}     # 104..200 x 170..210
    router = Router(nodes, [("a", "b"), ("b", "a")])
    # left-bulging ring: apex around x=190, i.e. inside c.  The delivered
    # points must carry the sampled curve (the gates measure the polyline, not
    # the control point).
    from stdraw.routing import quad_points
    ctrl0, ctrl1 = [150.0, 180.0], [330.0, 180.0]
    routes = {0: {"kind": "arc",
                  "points": [[float(q[0]), float(q[1])] for q in quad_points(
                      [240.0, 120.0], ctrl0, [240.0, 240.0], 16)],
                  "ctrl": ctrl0},
              1: {"kind": "arc",
                  "points": [[float(q[0]), float(q[1])] for q in quad_points(
                      [240.0, 240.0], ctrl1, [240.0, 120.0], 16)],
                  "ctrl": ctrl1}}
    press_before = router._edge_stats(0, routes)[0]
    assert press_before > 0, "the fixture must actually press c"
    rec = router.apply_axis_rail(routes, mode="on_failure")
    assert rec["railed"] == ["a<->b"]
    assert routes[0]["lens_form"] == "offset-pair" and routes[0].get("rail")
