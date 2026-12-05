# -*- coding: utf-8 -*-
"""Anchor language T1 (stdraw.anchorlang) -- the manual mode's default
anchor derivation (engine card 2026-12-05).

Pins:
  R1  same row / column -> face midpoints (the forced-midpoint rule).
  R2  diagonal -> the quadrant's facing corner pair.
  R3  a corner that fails the delivered-precision arrival-angle gate
      (>= 20 deg, certificate caliber) falls back to the
      travel-perpendicular face's golden points.
  merge  user-touched edges (explicit anchors, or style/waypoint keys)
      stay exactly as exported; the language derives only for edges with
      no customization at all (per-EDGE granularity -- archived partial
      specs must replay byte-for-byte).
  integration  the derivation joins the T1 frozen set (ua_ends) and is
      recorded honestly in from_layout meta, separate from user anchors.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw import anchorlang as al  # noqa: E402

W, H = 96.0, 44.0          # default card size (min_w 96, card_h 44)


def _n(x, y):
    return (float(x), float(y), W, H)


class Rule1HV(unittest.TestCase):
    def test_same_row_ew(self):
        got = al.derive_edge_anchors("a", "b", _n(100, 100), _n(300, 100))
        self.assertEqual(got, {"src": "e", "dst": "w"})

    def test_same_col_sn(self):
        got = al.derive_edge_anchors("a", "b", _n(100, 100), _n(100, 300))
        self.assertEqual(got, {"src": "s", "dst": "n"})

    def test_same_col_up(self):
        got = al.derive_edge_anchors("a", "b", _n(100, 300), _n(100, 100))
        self.assertEqual(got, {"src": "n", "dst": "s"})

    def test_coincident_frames_derive_nothing(self):
        self.assertIsNone(al.derive_edge_anchors("a", "b", _n(100, 100),
                                                 _n(100, 100)))


class Rule2Corners(unittest.TestCase):
    def test_four_quadrants(self):
        # screen coordinates (y grows DOWN): dr > 0 = the target sits below
        pairs = {
            (300, -100): ("ne", "sw"),     # up-right travel
            (300, 100): ("se", "nw"),      # down-right
            (-100, 100): ("sw", "ne"),     # down-left
            (-100, -100): ("nw", "se"),    # up-left
        }
        for dxy, want in pairs.items():
            got = al.derive_edge_anchors("a", "b", _n(200, 200),
                                         _n(200 + dxy[0], 200 + dxy[1]))
            self.assertEqual(got, {"src": want[0], "dst": want[1]},
                             "quadrant %s" % (dxy,))

    def test_long_shallow_diagonal_stays_corner(self):
        # the accepted groundwater/credit long shallow diagonals
        # (capital->credit at ~17 deg incidence): corner pair, gate passes
        got = al.derive_edge_anchors("a", "b", _n(1022, 720), _n(584, 584))
        self.assertEqual(got, {"src": "nw", "dst": "se"})


class Rule3GoldFallback(unittest.TestCase):
    def test_steep_line_falls_to_gold(self):
        # 78.7 deg steep: the corner measures 11.3 deg against its vertical
        # border face (< 20 deg gate) -> perpendicular-face gold pair
        got = al.derive_edge_anchors("a", "b", _n(100, 100), _n(160, 400))
        self.assertEqual(got, {"src": "s-g1", "dst": "n-g2"})

    def test_steep_up(self):
        # mirror of test_steep_line_falls_to_gold (dc < 0): the g1/g2
        # direction flips with the travel side (credit_pipeline mapping)
        got = al.derive_edge_anchors("a", "b", _n(160, 400), _n(100, 100))
        self.assertEqual(got, {"src": "n-g1", "dst": "s-g2"})


class Merge(unittest.TestCase):
    EDGES = [("a", "b"), ("b", "c"), ("a", "c")]

    def _nodes(self):
        return {"a": _n(100, 100), "b": _n(300, 100), "c": _n(300, 300)}

    def test_explicit_edge_untouched(self):
        explicit = {("a", "b"): {"src": "n-g1", "dst": "s-g2"}}
        merged, src = al.merge_language_anchors(explicit, self.EDGES,
                                                self._nodes())
        self.assertEqual(merged[("a", "b")],
                         {"src": "n-g1", "dst": "s-g2"})
        self.assertEqual(src[("a", "b")], "user")
        self.assertEqual(src[("b", "c")], "language")

    def test_style_touched_edge_skipped(self):
        merged, src = al.merge_language_anchors(
            {}, self.EDGES, self._nodes(), skip={("a", "b")})
        self.assertNotIn(("a", "b"), merged)      # engine's own calibers
        self.assertEqual(src[("b", "c")], "language")

    def test_derived_rest(self):
        merged, src = al.merge_language_anchors({}, self.EDGES,
                                                self._nodes())
        self.assertEqual(merged[("a", "b")], {"src": "e", "dst": "w"})
        self.assertEqual(merged[("b", "c")], {"src": "s", "dst": "n"})
        self.assertEqual(merged[("a", "c")], {"src": "se", "dst": "nw"})
        self.assertEqual(set(src.values()), {"language"})

    def test_deterministic(self):
        m1, s1 = al.merge_language_anchors({}, self.EDGES, self._nodes())
        m2, s2 = al.merge_language_anchors({}, self.EDGES, self._nodes())
        self.assertEqual(m1, m2)
        self.assertEqual(s1, s2)


class Integration(unittest.TestCase):
    """layout(manual=...) end-to-end: derivation lands on the 16-set and
    joins the frozen set; meta records the two sources separately.  The
    feature is OPT-IN at the config level (default False: an x,y replay
    may carry auto-delivered positions under the round-trip contract);
    the interaction pipeline turns it on (--solve-grid / grid form /
    explicit --anchor-language on)."""

    def test_manual_path_pins_and_records(self):
        from stdraw.dsl import parse
        from stdraw.layout_auto import AutoConfig, layout
        g = parse('graph "t"\nvar a "甲"\nvar b "乙"\nvar c "丙"\n'
                  "a -> + b\nb -> + c\n")
        manual = {"nodes": {"a": {"x": 100, "y": 100},
                            "b": {"x": 300, "y": 100},
                            "c": {"x": 300, "y": 300}},
                  "source": "test"}
        cfg = AutoConfig()
        cfg.manual_anchor_language = True
        v4 = layout(g, cfg, "straight", manual=manual)
        fm = v4["meta"]["from_layout"]
        self.assertEqual(fm["anchor_sources"],
                         {"user_edges": 0, "language_edges": 2})
        self.assertEqual(fm["anchor_edges"], 2)
        self.assertNotIn("user_anchors", fm)
        la = fm["language_anchors"]
        self.assertEqual(la["a->b"], {"src": "e", "dst": "w"})
        self.assertEqual(la["b->c"], {"src": "s", "dst": "n"})
        # delivered endpoints sit EXACTLY on the standard anchors (relative
        # to the delivered node coordinates -- the assembly may translate
        # the whole canvas, so absolutes are not asserted)
        by_key = {(e["a"], e["b"]): e for e in v4["edges"]}
        A, B = v4["nodes"]["a"], v4["nodes"]["b"]
        pts = by_key[("a", "b")]["route"]["points"]
        self.assertEqual(pts[0], [A["x"] + A["w"] / 2.0 - 3.0, A["y"]])
        self.assertEqual(pts[-1], [B["x"] - B["w"] / 2.0 + 3.0, B["y"]])

    def test_explicit_and_bare_auto_mix(self):
        # the viewer complete-export shape: a user-designated edge next to
        # untouched bare-auto entries -- the designated edge stays as
        # exported, the bare-auto entry gets the language
        from stdraw.dsl import parse
        from stdraw.layout_auto import AutoConfig, layout
        g = parse('graph "t"\nvar a "甲"\nvar b "乙"\nvar c "丙"\n'
                  "a -> + b\nb -> + c\n")
        manual = {"nodes": {"a": {"x": 100, "y": 100},
                            "b": {"x": 300, "y": 100},
                            "c": {"x": 300, "y": 300}},
                  "edges": [{"a": "a", "b": "b",
                             "anchors": {"src": "e", "dst": "w"}},
                            {"a": "b", "b": "c", "style": "auto"}],
                  "source": "test"}
        cfg = AutoConfig()
        cfg.manual_anchor_language = True
        v4 = layout(g, cfg, "straight", manual=manual)
        fm = v4["meta"]["from_layout"]
        self.assertEqual(fm["anchor_sources"],
                         {"user_edges": 1, "language_edges": 1})
        self.assertEqual(fm["user_anchors"]["a->b"],
                         {"src": "e", "dst": "w"})
        self.assertEqual(fm["language_anchors"]["b->c"],
                         {"src": "s", "dst": "n"})

    def test_default_off_keeps_historical_replay(self):
        # default config: NO language, NO anchor meta -- the round-trip
        # contract (auto positions replayed verbatim) stays byte-frozen
        from stdraw.dsl import parse
        from stdraw.layout_auto import AutoConfig, layout
        g = parse('graph "t"\nvar a "甲"\nvar b "乙"\nvar c "丙"\n'
                  "a -> + b\nb -> + c\n")
        manual = {"nodes": {"a": {"x": 100, "y": 100},
                            "b": {"x": 300, "y": 100},
                            "c": {"x": 300, "y": 300}},
                  "source": "test"}
        v4 = layout(g, AutoConfig(), "straight", manual=manual)
        fm = v4["meta"]["from_layout"]
        self.assertNotIn("anchor_sources", fm)
        self.assertNotIn("anchor_edges", fm)
        self.assertNotIn("language_anchors", fm)


class GridForm(unittest.TestCase):
    """--from-layout grid form (solver product / structure annotation)."""

    def test_grid_regularizes(self):
        from stdraw.dsl import parse
        from stdraw.layout_auto import AutoConfig, layout
        g = parse('graph "t"\nvar a "甲"\nvar b "乙"\nvar c "丙"\n'
                  "a -> + b\nb -> + c\n")
        manual = {"grid": {"a": [0, 0], "b": [1, 0], "c": [2, 1]},
                  "pitch": [202, 124], "source": "grid-form"}
        cfg = AutoConfig()
        cfg.manual_anchor_language = True   # the grid form's CLI default
        v4 = layout(g, cfg, "straight", manual=manual)
        nodes = v4["nodes"]
        # relative deltas carry the matrix (the delivery assembly may
        # translate the canvas; absolutes are not asserted)
        self.assertEqual([nodes["b"]["x"] - nodes["a"]["x"],
                          nodes["b"]["y"] - nodes["a"]["y"]], [202, 0])
        self.assertEqual([nodes["c"]["x"] - nodes["a"]["x"],
                          nodes["c"]["y"] - nodes["a"]["y"]], [404, 124])
        self.assertEqual(v4["meta"]["from_layout"]["source"], "grid-form")

    def test_half_col(self):
        from stdraw.gridsolve import regularize
        widths = {"a": 96, "b": 96}
        pos, _y, _vb, (px, _py) = regularize({"a": (1.0, 0.0),
                                              "b": (1.5, 0.0)},
                                             widths, 44, pitch=(200, 124))
        self.assertEqual(pos["b"] - pos["a"], 100)     # the half step
        self.assertEqual(px, 200)

    def test_pitch_clamped_to_scaling_gate(self):
        # 8 rows at the default pitch would blow the check-8 budget
        from stdraw.gridsolve import regularize
        widths = {"n%d" % i: 96 for i in range(8)}
        grid = {"n%d" % i: (0, i) for i in range(8)}
        _pos, _y, vb, (_px, py) = regularize(grid, widths, 44)
        self.assertLessEqual(vb[3], 800, "viewBox height over the gate")
        self.assertGreaterEqual(py, 44 + 40)   # never below the floor


if __name__ == "__main__":
    unittest.main()
