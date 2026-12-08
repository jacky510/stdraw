#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""free-style straight-preference semantics (jacky ruling 2026-12-08).

pa/et rounds: an export edge with style "free" (no user waypoints) was
re-planned by the router into an ARC -- pa adopt->potential bowed into its
straight partner (separation 9px eaten to 4.9), et renew->curtail got an
outward arc unlike the hand-drawn corner-to-corner diagonal. The ruling:
a free edge WITHOUT waypoints delivers as a forced straight (the honest
manual_fallback path still covers any gate breach); a free edge WITH
waypoints keeps the waypoint-path semantics.

Covers _manual_edge_styles mapping + one end-to-end replay asserting the
delivered route kind.
"""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from stdraw.layout_auto import _manual_edge_styles  # noqa: E402

EDGES = [("a", "b"), ("c", "d"), ("e", "f")]


def styles(manual, wps=None):
    out, free = _manual_edge_styles(manual, EDGES, wps=wps)
    return out, free


def test_free_without_waypoints_maps_to_straight():
    manual = {"edges": [{"a": "a", "b": "b", "style": "free"}]}
    out, free = styles(manual)
    assert out == {("a", "b"): "straight"} and free == {("a", "b")}


def test_free_with_waypoints_keeps_waypoint_semantics():
    manual = {"edges": [{"a": "a", "b": "b", "style": "free"}]}
    wps = {("a", "b"): [[300, 200], [300, 300]]}
    out, free = styles(manual, wps=wps)
    assert out == {} and free == set()


def test_explicit_straight_and_arc_unchanged():
    manual = {"edges": [{"a": "a", "b": "b", "style": "straight"},
                        {"a": "c", "b": "d", "style": "arc"}]}
    out, free = styles(manual)
    assert out == {("a", "b"): "straight", ("c", "d"): "arc"} and free == set()


def test_auto_dropped():
    manual = {"edges": [{"a": "a", "b": "b", "style": "auto"}]}
    out, free = styles(manual)
    assert out == {} and free == set()


def test_mixed_free_and_waypoint_siblings():
    manual = {"edges": [{"a": "a", "b": "b", "style": "free"},
                        {"a": "c", "b": "d", "style": "free"}]}
    wps = {("c", "d"): [[500, 100]]}
    out, free = styles(manual, wps=wps)
    assert out == {("a", "b"): "straight"} and free == {("a", "b")}


@pytest.mark.parametrize("bad", [
    {"edges": [{"a": "a", "b": "xx", "style": "free"}]},
    {"edges": [{"a": "a", "b": "b", "style": "diagonal"}]},
    {"edges": "nope"},
])
def test_validation_unchanged(bad):
    with pytest.raises(ValueError):
        styles(bad)


def test_end_to_end_free_delivers_straight():
    """End-to-end: an export whose styled edge is free-without-waypoints
    delivers kind=line (the pa/et v1->v2 fix, now automatic)."""
    import subprocess
    import tempfile
    ex = os.path.join(ROOT, "examples", "classic-cld-growth-and-burden.cld")
    with tempfile.TemporaryDirectory() as td:
        man = os.path.join(td, "manual.json")
        # adopters->word styled free (a real graph edge; the two cards sit
        # diagonal so the straight chord is gate-clean like the pa/et cases)
        manual = {
            "nodes": {"adopters": {"x": 400, "y": 120},
                      "word": {"x": 560, "y": 240},
                      "rate": {"x": 96, "y": 72},
                      "potential": {"x": 244, "y": 72},
                      "crowding": {"x": 96, "y": 320},
                      "quickfix": {"x": 244, "y": 320},
                      "fundamental": {"x": 392, "y": 320},
                      "sideeffect": {"x": 540, "y": 320}},
            "edges": [{"a": "adopters", "b": "word", "style": "free"}],
        }
        json.dump(manual, open(man, "w", encoding="utf-8"),
                  indent=1, ensure_ascii=False)
        r = subprocess.run([sys.executable, "-m", "stdraw", "layout", ex,
                            "--from-layout", man, "--outdir", td,
                            "--skip-3d", "--anchor-language", "on"],
                           capture_output=True, text=True, cwd=ROOT)
        assert r.returncode in (0, 1), r.stdout[-500:] + r.stderr[-500:]
        lay = json.load(open(os.path.join(td, "layout.json"),
                             encoding="utf-8"))
        kinds = {e["a"] + "->" + e["b"]: e["route"]["kind"]
                 for e in lay["edges"]}
        assert kinds.get("adopters->word") == "line", kinds
