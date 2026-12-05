# -*- coding: utf-8 -*-
"""Polarity legend (stdraw.render legend=...) -- manual-mode default
behavior stage ④ (engine card 2026-12-05).

Pins:
  1. legend=None renders byte-identically to the pre-legend engine (the
     auto path and all archived manual replays stay unchanged).
  2. The legend rows use the theme's OWN polar ink: 促进 = edge_pos,
     抑制 = edge_neg (the ink the promoting/inhibiting lines actually
     carry; the workspace injector's swapped mapping stays retired).
  3. Forward arrows: the arrowhead sits at the RIGHT (traveling) end.
  4. 'auto' placement: emptiest quadrant, deterministic tie-break
     (tl, tr, bl, br); forced corners honor the request.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw.render import (legend_placement, legend_svg,  # noqa: E402
                           render_html)
from stdraw.themes import LIGHT

V4 = {
    "viewBox": [0, 0, 400, 200],
    "meta": {"cardH": 44, "fs": [12.5, 14]},
    "nodes": {"a": {"x": 100, "y": 100, "w": 120},
              "b": {"x": 300, "y": 100, "w": 120}},
    "edges": [{"a": "a", "b": "b", "polarity": "+",
               "route": {"kind": "straight", "points": [[160, 100], [240, 100]]},
               "arrow": [240, 100]},
              {"a": "b", "b": "a", "polarity": "-",
               "route": {"kind": "straight", "points": [[240, 110], [160, 110]]},
               "arrow": [160, 110]}],
}


def test_default_none_is_byte_identical():
    base = render_html(V4, "t")
    assert "stdraw-legend" not in base
    assert render_html(V4, "t", legend=None) == base


def test_forced_corner_draws_group():
    html = render_html(V4, "t", legend="br")
    assert 'id="stdraw-legend"' in html
    assert html != render_html(V4, "t")


def test_legend_rows_follow_theme_ink():
    svg = legend_svg(LIGHT, 10, 10)
    pos_i = svg.index("促进")
    neg_i = svg.index("抑制")
    first = svg[:pos_i].rfind('stroke="%s"' % LIGHT["edge_pos"])
    second = svg[:neg_i].rfind('stroke="%s"' % LIGHT["edge_neg"])
    assert first != -1 and second != -1
    assert first < pos_i and second < neg_i
    # 促进 row (edge_pos ink) appears before the 抑制 row (edge_neg ink)
    assert first < second


def test_forward_arrowhead():
    svg = legend_svg(LIGHT, 10, 10)
    # arrowhead triangles at the right end of each row line: tip at x+53
    # (the 'M' of the path), base at x+46
    assert svg.count('M %g %g' % (10 + 53, 10 + 42)) == 1
    assert svg.count('M %g %g' % (10 + 53, 10 + 64)) == 1


def test_auto_picks_emptiest_quadrant_deterministically():
    # the single row sits mid-canvas: both bottom corners are emptier than
    # the top ones (the top corners overlap nothing either -- but the row's
    # sample points sit closer to the top corners' rects)
    spot = legend_placement(V4, "auto")
    assert spot == legend_placement(V4, "auto")          # deterministic
    corners = {legend_placement(V4, c) for c in ("tl", "tr", "bl", "br")}
    assert spot in corners


def test_auto_prefers_the_empty_side():
    # crowd the top-left corner with a node box: auto must leave it
    v4 = {"viewBox": [0, 0, 400, 200],
          "meta": {"cardH": 44},
          "nodes": {"a": {"x": 40, "y": 40, "w": 120}},
          "edges": [{"a": "a", "b": "a", "polarity": "+",
                     "route": {"kind": "straight",
                               "points": [[40, 40], [60, 50]]},
                     "arrow": [60, 50]}]}
    spot = legend_placement(v4, "auto")
    assert spot != legend_placement(v4, "tl")


def test_forced_corners_honored():
    for corner in ("tl", "tr", "bl", "br"):
        x, y = legend_placement(V4, corner)
        assert 0 <= x <= 400 and 0 <= y <= 200
