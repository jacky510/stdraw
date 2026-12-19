# -*- coding: utf-8 -*-
"""R-A triangle-misplacement detection (jacky 2026-12-18, credit BEST case).

Pins:
  - a two-neighbor node inside a 3-clique's bounding box with an outside
    neighbor is a misplacement candidate;
  - an inside node whose neighbors are all clique members is inside-legal
    (collat-type) and never a candidate;
  - the candidate set includes the swap and the swap+relocation joint that
    reproduced credit's BEST (risk (2,3), collat (1,4));
  - half-step/odd grid cells degrade to no candidates (quiet skip).
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw.layout_auto import _ra_tri_candidates  # noqa: E402

# the credit-cycle swap case: clique {rate(0,3), asset(1,3), credit(0,6)},
# risk(0,4) inside with the outside neighbor conf, collat(2,3) inside-legal.
GRID = {
    "capital": [0, 0], "npl": [2, 0],
    "invest": [0, 1], "profit": [1, 1], "default": [2, 1],
    "gdp": [0, 2], "saving": [1, 2], "conf": [2, 2],
    "rate": [0, 3], "asset": [1, 3], "risk": [0, 4],
    "collat": [2, 3],
    "lever": [2, 5], "credit": [0, 6], "regul": [2, 6],
}
EDGES = [
    ("credit", "asset"), ("asset", "collat"), ("collat", "credit"),
    ("credit", "invest"), ("invest", "gdp"), ("gdp", "profit"),
    ("profit", "default"), ("default", "npl"), ("npl", "capital"),
    ("capital", "credit"), ("credit", "lever"), ("lever", "default"),
    ("asset", "conf"), ("conf", "risk"), ("risk", "credit"),
    ("conf", "saving"), ("saving", "gdp"), ("gdp", "rate"),
    ("rate", "credit"), ("rate", "asset"), ("lever", "regul"),
]


class TestRaTriCandidates(unittest.TestCase):
    def test_credit_case_candidates(self):
        cands = _ra_tri_candidates(GRID, EDGES)
        # the (0,5) relocation is excluded by the corridor filter (it sits
        # on the rate->credit same-column corridor, rows 4-5 at col 0) --
        # 4 candidates: the pure swap + 3 off-corridor relocations
        self.assertEqual(len(cands), 4)
        # the promoted BEST combination must be among the candidates:
        # risk -> (2,3) (collat's old cell), collat -> (1,4) (inside the
        # triangle, directly below asset)
        want = {v: (c[0], c[1]) for v, c in GRID.items()}
        want["risk"] = (2, 3)
        want["collat"] = (1, 4)
        self.assertTrue(any(c == want for c in cands),
                        "BEST joint candidate missing from %r" % (cands,))
        # the pure swap must also be present
        swap = {v: (c[0], c[1]) for v, c in GRID.items()}
        swap["risk"] = (2, 3)
        swap["collat"] = (0, 4)
        self.assertTrue(any(c == swap for c in cands))

    def test_inside_legal_node_not_candidate(self):
        # collat itself (inside-legal: neighbors asset+credit are both
        # clique members) placed INSIDE the hull is not a candidate
        g2 = dict(GRID)
        g2["collat"] = [1, 4]          # inside the hull
        g2["risk"] = [2, 3]            # outside
        self.assertEqual(_ra_tri_candidates(g2, EDGES), [])

    def test_odd_cells_quiet_skip(self):
        g3 = {v: [c, r] for v, (c, r) in
              {k: (v[0], v[1]) for k, v in GRID.items()}.items()}
        g3["rate"] = [0.5, 3]          # half-step cell
        self.assertEqual(_ra_tri_candidates(g3, EDGES), [])


if __name__ == "__main__":
    unittest.main()
