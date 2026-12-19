# -*- coding: utf-8 -*-
"""R-B lane pass regression (jacky 2026-12-19, credit-cycle acceptance grid).

Guards against the silent-dead-code regression caught on 12-19: a refactor
left `rows`/`left`/`right` undefined inside _rb_lane_entries, so the whole
lane pass crashed (UnboundLocalError) and every STDRAW_RB_LANE=1 run
delivered T1-derived anchors instead -- fidelity fell from the designed
values without any error surfacing.  These tests call the transform
directly, so a crash here is loud.
"""
import unittest

from stdraw.layout_auto import _rb_lane_entries

_P = 210.0          # grid pitch x (delivery parameter, check-8 floor)
_Q = 138.0          # grid pitch y


def _nodes():
    """credit-cycle acceptance grid (post R-A swap), 3 cols x 7 rows."""

    def n4(x, y):
        return (x, y, 96.0, 52.0)

    return {
        "capital": n4(0, 0), "npl": n4(2 * _P, 0),
        "invest": n4(0, _Q), "profit": n4(_P, _Q),
        "default": n4(2 * _P, _Q),
        "gdp": n4(0, 2 * _Q), "saving": n4(_P, 2 * _Q),
        "conf": n4(2 * _P, 2 * _Q),
        "rate": n4(0, 3 * _Q), "asset": n4(_P, 3 * _Q),
        "risk": n4(2 * _P, 3 * _Q),
        "collat": n4(_P, 4 * _Q), "lever": n4(2 * _P, 5 * _Q),
        "credit": n4(0, 6 * _Q), "regul": n4(2 * _P, 6 * _Q),
    }


_EDGES = [
    ("profit", "invest"), ("profit", "default"), ("gdp", "profit"),
    ("invest", "gdp"), ("default", "npl"), ("npl", "capital"),
    ("conf", "saving"), ("saving", "gdp"), ("gdp", "rate"),
    ("rate", "asset"), ("asset", "collat"), ("asset", "conf"),
    ("conf", "risk"), ("risk", "credit"), ("collat", "credit"),
    ("capital", "credit"), ("rate", "credit"), ("credit", "asset"),
    ("credit", "invest"), ("credit", "lever"), ("lever", "default"),
    ("lever", "regul"), ("regul", "credit"), ("npl", "regul"),
    ("default", "conf"),
]


def _entries():
    nodes = _nodes()
    grid = {k: (round(v[0] / _P), round(v[1] / _Q))
            for k, v in nodes.items()}
    return _rb_lane_entries(grid, _EDGES, nodes, _Q)


class TestRBLaneEntries(unittest.TestCase):
    def test_runs_and_covers_columns_rows_diagonals(self):
        ents = _entries()
        self.assertGreater(len(ents), 0)
        got = {(e["a"], e["b"]): (e["anchors"]["src"], e["anchors"]["dst"])
               for e in ents}
        # same-column outer lanes, jacky's rank system (corner rank 0,
        # inner golden rank 1, MID for shorter hops), both mirror sides
        self.assertEqual(got[("capital", "credit")], ("sw", "nw"))
        self.assertEqual(got[("credit", "invest")], ("n-g1", "s-g2"))
        self.assertEqual(got[("rate", "credit")], ("s", "n"))
        self.assertEqual(got[("npl", "regul")], ("se", "ne"))
        self.assertEqual(got[("lever", "default")], ("n-g2", "s-g1"))
        self.assertEqual(got[("conf", "risk")], ("s", "n"))
        # lane arcs carry style=arc for the outer two ranks only
        styles = {(e["a"], e["b"]): e.get("style") for e in ents}
        self.assertEqual(styles[("capital", "credit")], "arc")
        self.assertEqual(styles[("credit", "invest")], "arc")
        self.assertEqual(styles[("rate", "credit")], "auto")
        # diagonals: golden-biased departure when vertical-dominant
        # (credit->asset ratio 2.0), travel-face MID otherwise
        # (asset->conf 1:1, risk->credit ~square down-left)
        self.assertEqual(got[("credit", "asset")], ("n-g2", "sw"))
        self.assertEqual(got[("asset", "conf")], ("n", "sw"))
        self.assertEqual(got[("risk", "credit")], ("s", "ne"))
        # round-5 refinements (jacky r2): horizontal-dominant diagonal
        # rides the travel face (credit->lever), shared-face golden
        # upgrade (credit's e face: lever e-g1 upper, regul e-g2 lower),
        # corner-arrival rotation (collat->credit ne taken by
        # risk->credit -> s-g1, departure s-g2 west bias)
        self.assertEqual(got[("credit", "lever")], ("e-g1", "w"))
        self.assertEqual(got[("regul", "credit")], ("w", "e-g2"))
        self.assertEqual(got[("collat", "credit")], ("s-g2", "s-g1"))
        # same-row horizontals ride facing-face MID pairs
        self.assertEqual(got[("npl", "capital")], ("w", "e"))
        self.assertEqual(got[("rate", "asset")], ("e", "w"))

    def test_middle_column_edges_untouched(self):
        ents = _entries()
        got = {(e["a"], e["b"]) for e in ents}
        # asset->collat is a middle-column hop; the lane pass defers
        # middle columns to T1 derivation
        self.assertNotIn(("asset", "collat"), got)

    def test_deterministic(self):
        self.assertEqual(_entries(), _entries())


if __name__ == "__main__":
    unittest.main()
