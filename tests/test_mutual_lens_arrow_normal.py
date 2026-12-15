# -*- coding: utf-8 -*-
"""ref-scrubbed: mutual-pair lens arrows must not be twisted.

Background: the classic-cld crowding<->fundamental mutual pair regressed
when fan_spread (ref-scrubbed mid-band scaling) slid the pair's arc ANCHORS
onto the uniform fan slots (519.3 -> 508.0) while the arc body kept the
shape it was built for. The delivered lens therefore arrived 19-30 deg off
the border normal and the pair's two lines converged from 12.0px to 7.3px
("mutual_pair_min_sep").

Two engine channels are guarded here:
  1. fan_spread must NOT slot-slide arc-kind routes (their anchors are
     occupied positions instead) -- sliding an arc anchor without
     re-deriving the curve is what twisted the arrows;
  2. the mutual-lens arrow-normal channel must land both arrows within
     ARRIVAL_TARGET_DEG of the border normal, keep the pair's separation,
     and keep the lens mirror-symmetric.

2026-12-07 mutual form normalization (owner ruling, sub-readable nominal
arcs abolished): this file's pair (crowding<->fundamental on classic-cld)
now delivers an offset-pair rail whenever its straight chords are
reachable -- the arrival / separation guards stay, the lens mirror test
became the offset-pair rail test, and true-lens coverage moved to
test_mutual_lens_rebuild (fixes-that-fail / growth-and-underinvestment
still deliver real double arcs).
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw.dsl import parse
from stdraw.layout_auto import layout
from stdraw.routing import (ARRIVAL_TARGET_DEG, MIN_FROZEN_ANCHOR_SEP,
                            Router, min_pair_dist, sample_polyline)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(ROOT, "examples", "classic-cld-growth-and-burden.cld")

PAIR = ("crowding", "fundamental")
SEP_FLOOR = 12.0            # pre-regression level (d568f54^ measured 12.0)


def _border_normal(node_box, pt):
    """Outward normal of the border the anchor sits on."""
    cx, cy, hw, hh = node_box
    on_x = abs(abs(pt[0] - cx) - hw) <= abs(abs(pt[1] - cy) - hh)
    if on_x:
        return (1.0, 0.0) if pt[0] > cx else (-1.0, 0.0)
    return (0.0, 1.0) if pt[1] > cy else (0.0, -1.0)


class TestMutualLensArrowNormal(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open(EXAMPLE, encoding="utf-8") as f:
            dsl = f.read()
        cls.lay = layout(parse(dsl))
        cls.edges = cls.lay["edges"]
        cls.by_pair = {(e["a"], e["b"]): e for e in cls.edges}
        cls.nodes = cls.lay["nodes"]
        n = cls.nodes["crowding"]
        cls.crowding_box = (n["x"], n["y"], n["w"] / 2.0, n["h"] / 2.0) \
            if "h" in n else (n["x"], n["y"], n["w"] / 2.0, 22.0)

    def _route(self, pair):
        return self.by_pair[pair]["route"]

    def _arrival_dev(self, pair):
        """Deviation (deg) between the arrow tangent and the border normal."""
        r = self._route(pair)
        pts = r["points"]
        node = self.nodes[pair[1]]
        box = (node["x"], node["y"], node["w"] / 2.0, node["h"] / 2.0) \
            if "h" in node else (node["x"], node["y"], node["w"] / 2.0, 22.0)
        end = pts[-1]
        nx, ny = _border_normal(box, end)
        # 2026-12-07 mutual form normalization: arrows ship from the rail
        # lines on an offset-pair delivery (layout_auto's final pose ladder:
        # rail -> arc ctrl -> points); measure the tangent accordingly.
        if r.get("rail"):
            seg = r["rail"][-2:]
            tx, ty = seg[1][0] - seg[0][0], seg[1][1] - seg[0][1]
        elif r.get("ctrl") is not None:
            ctrl = r["ctrl"]
            tx, ty = end[0] - ctrl[0], end[1] - ctrl[1]
        else:
            seg = pts[-2:]
            tx, ty = seg[1][0] - seg[0][0], seg[1][1] - seg[0][1]
        n = math.hypot(tx, ty)
        self.assertGreater(n, 1e-9, f"{pair}: degenerate arrival tangent")
        c = abs(tx * nx + ty * ny) / n
        return math.degrees(math.acos(max(0.0, min(1.0, c))))

    def test_pair_separation_restored(self):
        r1 = self._route(PAIR)
        r2 = self._route((PAIR[1], PAIR[0]))
        sep = min_pair_dist(sample_polyline(r1["points"], step=2),
                            sample_polyline(r2["points"], step=2))
        self.assertGreaterEqual(
            sep, SEP_FLOOR,
            f"mutual pair separation {sep:.2f}px < {SEP_FLOOR}px "
            "(regression to the ref-scrubbed fan-slide defect)")

    # ref-scrubbed joint re-assignment: the 16-anchor quantization on the
    # MIRRORED golden pair forces one chord tilt to 13.8 deg (24px box-center
    # offset +- the 5.9px mirror offset over a 122px chord) and the ctrl-only
    # flip bottoms out at 14.4 deg delivered.  The joint pass
    # (Router.lens_joint_reassign) re-enumerates NON-mirrored anchor
    # assignments jointly for both arcs: the delivered assignment
    # (crowding s-g2 -> fundamental n for arc 1, fundamental n-g1 -> crowding
    # s-g1 for arc 2) gives chord tilts 6.27 / 8.44 deg and arrival devs
    # 2.8 / 0.9 deg with separation 16.5px -- the pre-anchor <=10 deg target
    # is RESTORED (this assertion pins it again; the 15 deg anchor-caliber
    # ceiling of ref-scrubbed is retired).
    ANCHOR_CALIBER_ARRIVAL_FLOOR = 0.0

    def test_arrow_arrival_within_target(self):
        target = max(ARRIVAL_TARGET_DEG, self.ANCHOR_CALIBER_ARRIVAL_FLOOR)
        for pair in (PAIR, (PAIR[1], PAIR[0])):
            dev = self._arrival_dev(pair)
            self.assertLessEqual(
                dev, target + 1e-6,
                f"{pair}: arrow arrives {dev:.2f}deg off the border normal "
                f"(anchor-caliber target <= {target}deg; pre-anchor target "
                f"was {ARRIVAL_TARGET_DEG}deg)")

    def test_pair_delivers_offset_pair_rails(self):
        # 2026-12-07 mutual form normalization (straight-first): this pair's
        # readable lens converts to an offset-pair rail because a straight
        # line is reachable -- the delivered routes are line-kind, carry the
        # +-sep/2 rail lines the arrows ship from, and keep the pair
        # separation floor on the RAILS (the delivered geometry).
        r1 = self._route(PAIR)
        r2 = self._route((PAIR[1], PAIR[0]))
        for r in (r1, r2):
            self.assertEqual(r.get("kind"), "line", "not a straight delivery")
            self.assertIn("rail", r, "offset-pair rail missing")
            self.assertEqual(r.get("lens_form"), "offset-pair")
        sep = min_pair_dist(sample_polyline(r1["rail"], step=2),
                            sample_polyline(r2["rail"], step=2))
        self.assertGreaterEqual(
            sep, SEP_FLOOR,
            f"rail separation {sep:.2f}px < {SEP_FLOOR}px")

    def test_fan_spread_does_not_slide_arc_anchors(self):
        # Direct unit guard on the root cause, built from the REAL
        # classic-cld crowding-bottom fan (pre-fan_spread anchors + the
        # delivered ctrls + the real box geometry): fan_spread must leave
        # arc-kind routes' anchors untouched (their anchors occupy the slot
        # instead) and keep the straight-line fan slots clear of them.
        # On the pre-fix engine this scenario slides the lens anchors
        # (519.3 -> 508.0) -- the regression this card fixes.
        nodes = {0: (516.0, 232.0, 48.0, 22.0),      # crowding
                 1: (540.0, 392.0, 73.0, 22.0),      # fundamental
                 2: (384.0, 392.0, 48.0, 22.0),      # rate
                 3: (672.0, 312.0, 80.0, 22.0)}      # sideeffect
        edges = [(0, 1), (1, 0), (0, 2), (3, 0)]
        router = Router(nodes, edges, 16.0, 56)
        routes = {
            0: {"kind": "arc",
                "points": [[519.3, 254.0], [519.9, 260.2], [520.7, 267.0],
                           [521.6, 274.4], [522.5, 289.1], [530.0, 330.0],
                           [536.7, 370.0]],
                "ctrl": [522.5, 289.1]},
            1: {"kind": "arc",
                "points": [[548.7, 370.0], [545.0, 330.0], [541.0, 290.0],
                           [536.0, 262.0], [531.3, 254.0]],
                "ctrl": [545.5, 334.9]},
            2: {"kind": "line",
                "points": [[497.8, 254.0], [430.0, 320.0], [384.0, 392.0]]},
            3: {"kind": "line",
                "points": [[540.0, 254.0], [600.0, 290.0], [672.0, 312.0]]},
        }
        before = {i: [list(p) for p in routes[i]["points"]] for i in routes}
        out = router.fan_spread(routes, frozen=())
        for i in (0, 1):
            self.assertEqual(out[i]["points"][0], before[i][0],
                             f"fan_spread slid an arc anchor (edge {i}; arc "
                             "bodies are shaped for their anchors)")
            self.assertEqual(out[i]["points"][-1], before[i][-1],
                             f"fan_spread slid an arc anchor (edge {i}; arc "
                             "bodies are shaped for their anchors)")
        # the straight lines' fan slots must keep clear of the arc anchors
        arc_pts = [before[0][0], before[1][-1]]
        for i in (2, 3):
            anchor = out[i]["points"][0]
            d = min(math.hypot(anchor[0] - p[0], anchor[1] - p[1])
                    for p in arc_pts)
            self.assertGreaterEqual(d, MIN_FROZEN_ANCHOR_SEP,
                                    f"fan slot {i} landed on an arc anchor "
                                    f"(distance {d:.2f}px)")


if __name__ == "__main__":
    unittest.main()
