#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""same_rank hints: m2 validation fail-fast unit tests (card R3, partial).

Covers the three rejection classes of _validate_same_rank; the happy path
is covered by the S1/S2 experiments (see handoff 2026-12-14).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from stdraw.dsl import parse  # noqa: E402
from stdraw.layout_auto import _validate_same_rank  # noqa: E402

GRAPH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "benchmarks", "corpus", "real", "real-credit-cycle.cld")


def _graph_parts():
    g = parse(open(GRAPH, encoding="utf-8").read())
    ids = [n.id for n in g.nodes]
    edges = [(e.a, e.b) for e in g.edges]
    deg0 = [v for v in ids if all(v not in e for e in edges)]
    return ids, edges, deg0


def test_unknown_node_rejected():
    ids, edges, deg0 = _graph_parts()
    with pytest.raises(ValueError, match="unknown node id"):
        _validate_same_rank(ids, edges, deg0, [["nobody", ids[0]]])


def test_overlapping_groups_rejected():
    ids, edges, deg0 = _graph_parts()
    a, b = ids[0], ids[1]
    with pytest.raises(ValueError, match="already in group"):
        _validate_same_rank(ids, edges, deg0, [[a, b], [b]])


def test_parking_strip_member_rejected():
    ids, edges, deg0 = _graph_parts()
    if not deg0:
        pytest.skip("graph has no isolated nodes")
    with pytest.raises(ValueError, match="parking-strip"):
        _validate_same_rank(ids, edges, deg0, [[deg0[0], ids[0]]])


def test_valid_groups_pass():
    ids, edges, deg0 = _graph_parts()
    non_deg0 = [v for v in ids if v not in deg0]
    if len(non_deg0) < 3:
        pytest.skip("graph too small")
    _validate_same_rank(ids, edges, deg0,
                        [[non_deg0[0], non_deg0[1]], [non_deg0[2]]])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
