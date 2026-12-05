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


def test_compact_single_row_no_title_no_box():
    # jacky 2026-12-05 second ruling: no "图 例" title, the two rows
    # merged into ONE ink row, no box -- minimal footprint
    svg = legend_svg(LIGHT, 10, 10)
    assert "<rect" not in svg
    assert "促进" in svg and "抑制" in svg
    assert svg.count('stroke="%s"' % LIGHT["edge_pos"]) == 1
    assert svg.count('stroke="%s"' % LIGHT["edge_neg"]) == 1
    # promoting swatch (edge_pos ink) comes first, then the inhibiting one
    assert svg.index('stroke="%s"' % LIGHT["edge_pos"]) \
        < svg.index('stroke="%s"' % LIGHT["edge_neg"])


def test_forward_arrowhead():
    svg = legend_svg(LIGHT, 10, 10)
    # mid-arrow caliber (jacky 2026-12-05: unify -- legend included): the
    # arrowhead sits at the swatch line's midpoint (x+15.5), not the right end
    assert svg.count('M %g %g' % (10 + 15.5, 10 + 9)) == 1
    assert svg.count('M %g %g' % (10 + 78 + 15.5, 10 + 9)) == 1
    # and nothing lingers at the old right-end placement
    assert svg.count('M %g %g' % (10 + 31, 10 + 9)) == 0


def test_auto_picks_header_strip_when_clear():
    # the default case: the header air is free -- no expansion at all
    spot = legend_placement(V4, "auto")
    assert spot == legend_placement(V4, "auto")          # deterministic
    x, y, expand = spot
    assert expand is None
    assert y == 5                                        # canvas head


def test_auto_slides_along_the_header():
    # a card sitting in the top-left pushes the row along the strip
    v4 = {"viewBox": [0, 0, 400, 200],
          "meta": {"cardH": 44},
          "nodes": {"a": {"x": 40, "y": 25, "w": 120}},
          "edges": [{"a": "a", "b": "a", "polarity": "+",
                     "route": {"kind": "straight",
                               "points": [[40, 40], [60, 45]]},
                     "arrow": [60, 45]}]}
    x, y, expand = legend_placement(v4, "auto")
    assert expand is None
    assert x > 14                                        # not the left slot


def test_forced_corners_honored():
    for corner in ("tl", "tr", "bl", "br"):
        x, y, expand = legend_placement(V4, corner)
        assert 0 <= x <= 400 and 0 <= y <= 200
        assert expand is None


def test_auto_yields_header_lines_when_strip_occupied():
    # jacky ruling 1+2: a legend never covers a card, and the header
    # yields a few lines when the strip is occupied -- a small TOP
    # expansion within the render-scale gate s >= 0.85
    w, h = 720.0, 750.0                  # s = min(1.778, 0.907) = 0.907
    v4 = {"viewBox": [0, 0, w, h],
          "meta": {"cardH": 44},
          "nodes": {"l": {"x": 60, "y": 25, "w": 96},
                    "c": {"x": 360, "y": 25, "w": 96},
                    "r": {"x": 650, "y": 25, "w": 96}},
          "edges": []}
    x, y, expand = legend_placement(v4, "auto")
    assert expand is not None, "occupied strip: must yield header lines"
    side, delta = expand
    assert side == "h"
    assert abs(delta - (18.0 + 14.0)) < 1e-9             # a few lines
    s_before = min(1280.0 / w, 680.0 / h)
    s_after = min(1280.0 / w, 680.0 / (h + delta))
    assert s_after >= 0.85, "the yield must stay inside the scale gate"


def test_render_applies_header_yield_to_viewbox():
    w, h = 720.0, 750.0
    v4 = {"viewBox": [0, 0, w, h],
          "meta": {"cardH": 44, "fs": [12.5, 14]},
          "nodes": {"l": {"x": 60, "y": 25, "w": 96},
                    "c": {"x": 360, "y": 25, "w": 96},
                    "r": {"x": 650, "y": 25, "w": 96}},
          "edges": [{"a": "l", "b": "c", "polarity": "+",
                     "route": {"kind": "straight",
                               "points": [[110, 25], [310, 25]]},
                     "arrow": [310, 25]}]}
    html = render_html(v4, "t", legend="auto")
    vb = html.split('viewBox="')[1].split('"')[0]
    x0, y0, W, H = (float(v) for v in vb.split())
    _, _, expand = legend_placement(v4, "auto")
    assert expand is not None
    side, delta = expand
    assert side == "h" and H == h + delta and W == w
    # content drawn inside a shifted group; the legend row stays absolute
    assert 'translate(0 %.1f)' % delta in html
    assert 'id="stdraw-legend"' in html
