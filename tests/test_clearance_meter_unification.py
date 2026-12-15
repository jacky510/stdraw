#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Geometry-report check 3 reads the certificate's rounding caliber.

Meter-homogeneity card: the certificate gate ``edge_box_clear_ge_16``
compares the 1-decimal ROUNDED minimum (``metrics.edge_box_min_clear``)
against CLEARANCE; geometry-report check 3 must reach the same verdict on
the same raw measurement, otherwise one physical quantity (raw 15.99px)
reads FAIL in the report while the certificate says PASS.

Covers the rounding boundary from both sides (raw 15.99 -> 16.0 passes,
raw 15.89 -> 15.9 fails) and asserts check 3's verdict equals the
certificate expression ``round(raw, 1) >= CLEARANCE`` over a boundary
sweep.  Calls the pure per-check helper directly; stdlib only.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw.check import _agr_03_edge_box_clearance  # noqa: E402
from stdraw.routing import CLEARANCE  # noqa: E402


def _verdict(raw_gap):
    """Run check 3 with one foreign card exactly ``raw_gap`` below the route."""
    # foreign card centered so the horizontal route sits exactly raw_gap
    # above the card's top border (half-height = CARD_H/2 = 22)
    nodes = {"C": {"x": 100.0, "y": -(22.0 + raw_gap)}}
    pts = [(0.0, 0.0), (50.0, 0.0), (100.0, 0.0), (150.0, 0.0), (200.0, 0.0)]
    P = [(pts, {"a": "A", "b": "B"})]
    checks = []

    def chk(name, ok, detail=""):
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    _agr_03_edge_box_clearance(P, nodes, {"C": 120.0}, 44.0, chk)
    return checks[-1]["pass"], checks[-1]["detail"]


def test_rounding_boundary_matches_certificate():
    # raw 15.99 rounds to 16.0: pass, identical to the certificate gate
    ok, detail = _verdict(15.99)
    assert ok is True, detail
    assert "16.0px" in detail, detail
    # raw 15.89 rounds to 15.9: fail on both instruments
    ok, detail = _verdict(15.89)
    assert ok is False, detail
    # raw well clear of the gate: pass
    ok, _ = _verdict(24.0)
    assert ok is True
    # raw touching (violating) the gate: fail
    ok, _ = _verdict(8.0)
    assert ok is False


def test_verdict_equals_certificate_expression():
    # note: exact .x5 decimal boundaries are excluded from the sweep -- the
    # float representation of e.g. 15.95 sits below/above the decimal
    # depending on the arithmetic path, so the certificate expression
    # (computed on the literal) and check 3 (computed on the measured
    # distance) can legitimately differ by one ulp there; both instruments
    # read the SAME measured float in production, which is the contract.
    for raw in (15.949, 15.96, 15.99, 16.0, 16.04, 15.5, 15.86, 20.0):
        ok, _ = _verdict(raw)
        assert ok == (round(raw, 1) >= CLEARANCE), raw


if __name__ == "__main__":
    test_rounding_boundary_matches_certificate()
    test_verdict_equals_certificate_expression()
    print("PASS: clearance meter unification")
