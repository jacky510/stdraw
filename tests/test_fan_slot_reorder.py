# -*- coding: utf-8 -*-
"""stdraw20 Phase B: fan_slot_reorder repairs slot order inversion at a
shared node.

Scene modeled on the credit-cycle lever pair (the diagnosed stubborn fan X):
two straight edges leave lever's top border up-left; the RIGHT slot holds the
shallower ray and the LEFT slot the steeper one, so the rays cross just left
of the slots even though their far endpoints are x-monotone (far-endpoint
coordinate is the wrong key -- departure azimuth is the right one: two rays
from slots s_left < s_right cross iff phi_right > phi_left, so the
no-crossing assignment pairs slots in u-order with rays in phi DESCENDING
order).

Probes:
  1. inverted assignment -> repaired (slots swapped, rays no longer cross)
  2. already azimuth-monotone -> untouched (returns False, no coordinate moves)
  3. repair that would press an unrelated box -> vetoed by the gates
     (returns False, coordinates byte-identical)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stdraw.routing import Router, seg_cross

# lever's top-border standard slots (center (960,432), hh=22, inset 3)
SLOT_L = [949.4, 413.0]
SLOT_R = [960.0, 413.0]
# far endpoints: default's / regul's top-border midpoint anchors
FAR_DEFAULT = [826.62, 331.0]
FAR_REGUL = [816.0, 91.0]

NODES = {
    "lever": (960.0, 432.0, 96, 44),
    "default": (826.62, 350.0, 96, 44),
    "regul": (816.0, 110.0, 96, 44),
}
EDGES = [("lever", "default"), ("lever", "regul")]


def _router(extra_nodes=None):
    nodes = dict(NODES)
    if extra_nodes:
        nodes.update(extra_nodes)
    return Router(nodes, list(EDGES))


def _routes_inverted():
    # default (shallow ray, phi~148 deg) on the RIGHT slot; regul (steep
    # ray, phi~112 deg) on the LEFT slot -> inverted -> the rays cross
    return {
        0: {"points": [list(SLOT_R), list(FAR_DEFAULT)]},
        1: {"points": [list(SLOT_L), list(FAR_REGUL)]},
    }


def _rays_cross(routes):
    p0 = routes[0]["points"]
    p1 = routes[1]["points"]
    return seg_cross(p0[0], p0[1], p1[0], p1[1])


class TestFanSlotReorder(unittest.TestCase):

    def test_inverted_slots_repaired(self):
        r = _router()
        routes = _routes_inverted()
        self.assertTrue(_rays_cross(routes),
                        "scene setup: the inverted rays must cross")
        self.assertTrue(r.fan_slot_reorder(routes))
        self.assertFalse(_rays_cross(routes),
                         "after reorder the rays must not cross")
        # the slot set is preserved: the two v-side endpoints are exactly
        # the two original slots, reassigned (default takes the left slot
        # -- larger departure azimuth from the top border)
        slots = sorted(tuple(routes[i]["points"][0]) for i in (0, 1))
        self.assertEqual(slots, [tuple(SLOT_L), tuple(SLOT_R)])
        # far endpoints untouched
        self.assertEqual(routes[0]["points"][1], FAR_DEFAULT)
        self.assertEqual(routes[1]["points"][1], FAR_REGUL)

    def test_monotone_untouched(self):
        r = _router()
        routes = {
            # default (shallow, phi~148) already on the LEFT slot,
            # regul (steep, phi~112) on the RIGHT slot: azimuth-descending
            0: {"points": [list(SLOT_L), list(FAR_DEFAULT)]},
            1: {"points": [list(SLOT_R), list(FAR_REGUL)]},
        }
        before = {i: [list(p) for p in routes[i]["points"]] for i in routes}
        self.assertFalse(r.fan_slot_reorder(routes))
        self.assertEqual({i: routes[i]["points"] for i in routes}, before)

    def test_press_veto(self):
        # unrelated box straddling the CORRECTED regul departure segment
        # (at y=400 the corrected segment passes x~954.2; the inverted one
        # x~944) -- the repair must be rejected, coordinates byte-identical
        blocker = {"watchdog": (956.0, 400.0, 8, 8)}
        r = _router(extra_nodes=blocker)
        routes = _routes_inverted()
        before = {i: [list(p) for p in routes[i]["points"]] for i in routes}
        self.assertFalse(r.fan_slot_reorder(routes))
        self.assertEqual({i: routes[i]["points"] for i in routes}, before)


if __name__ == "__main__":
    unittest.main()
