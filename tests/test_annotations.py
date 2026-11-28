#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""@delay DSL + the annotation face (delay marks, retired loop-label layer).

Coverage:
  1. DSL: @delay parses on an edge line in either order with @loops, the
     canonical dump order, parse(dumps(g)) == g, malformed tokens rejected;
  2. graph JSON: the delay key is written only when set and round-trips;
  3. layout(): layout.json carries annotations.legend and per-edge delay; the
     retired per-loop label key is gone from the layout;
  4. gates: the loop-label criterion is an EXPLICIT "N/A" slot with the
     replaced-by-legend note (never silently deleted), delay_marks_clear is a
     live boolean on the delivered coordinates, the mark is two perpendicular
     ticks at the arc-length midpoint, a mark touching a card fails the gate;
  5. CLI end-to-end on the delayed fixture: grade best, geometry fail=0, the
     demo carries the corner legend and the delay ticks but no loop-label pill.
"""
import json
import os
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw import annotations as ann
from stdraw.dsl import dumps, parse
from stdraw.layout_auto import layout
from stdraw.model import Graph

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LTG4D = os.path.join(HERE, "data", "limits-to-growth-4n-delay.cld")
NO_LOOP = 'graph "p"\nvar a "A"\nvar b "B"\na -> + b\n'

DSL = ('graph "d"\nvar a "A"\nvar b "B"\nvar c "C"\nvar x "X"\n'
       'a -> + b @loops R1 @delay\nb -> + c @delay\nc -> - a @loops R1\n'
       'x -> + a @delay @loops R1\nloop R1 "g" "R" [a, b, c]\n')


def test_delay_dsl_roundtrip():
    g = parse(DSL)
    assert [e.delay for e in g.edges] == [True, True, False, True]
    text = dumps(g)
    assert "@loops R1 @delay" in text and "@delay @loops" not in text
    assert parse(text) == g
    assert "@delay" not in dumps(parse(NO_LOOP))


def test_delay_dsl_rejects_malformed():
    head = 'graph "d"\nvar a "A"\nvar b "B"\n'
    for tail in ("a -> + b @delayy\n", "a -> + b @delay @delay\n",
                 "a -> + b @delay extra\n"):
        with pytest.raises(Exception) as ei:
            parse(head + tail)
        assert "DSL" in str(ei.value), tail


def test_graph_json_delay_key_only_when_set():
    g = parse(DSL)
    d = g.to_dict()
    assert [e.get("delay") for e in d["edges"]] == [True, True, None, True]
    assert Graph.from_dict(json.loads(json.dumps(d))) == g
    d0 = parse(NO_LOOP).to_dict()
    assert all("delay" not in e for e in d0["edges"])


def test_layout_ships_legend_and_delay_keys():
    with open(LTG4D, encoding="utf-8") as fh:
        g = parse(fh.read())
    v4 = layout(g)
    lg = v4["annotations"]["legend"]
    assert set(("corner", "x", "y", "w", "h", "lang")) <= set(lg)
    assert lg["corner"] in ("tl", "tr", "bl", "br")
    from stdraw import legend as _lg
    assert lg["lang"] == _lg.figure_lang(
        [n.label for n in g.nodes] + [n.value for n in g.nodes])
    # the retired per-loop pill layer no longer ships in the layout
    assert "loop_labels" not in v4["annotations"]
    assert [e.get("delay", False) for e in v4["edges"]] == [False, True, False, True, False]
    v0 = layout(parse(NO_LOOP))
    # the legend is always present (it describes the loop ink of the drawing)
    assert v0["annotations"]["legend"]["corner"] in ("tl", "tr", "bl", "br")
    assert all("delay" not in e for e in v0["edges"])


def test_delay_mark_is_two_perpendicular_ticks_at_the_midpoint():
    marks = ann.delay_mark([(0.0, 0.0), (10.0, 0.0)])
    assert len(marks) == 2
    xs = sorted({round(m[0], 3) for m in marks})
    assert xs == [3.0, 7.0]                      # midpoint 5, +/- DELAY_TICK_GAP
    for x1, y1, x2, y2 in marks:
        assert x1 == x2 and round(abs(y2 - y1), 3) == 2 * ann.DELAY_TICK_HALF
    assert ann.delay_mark([(5.0, 5.0), (5.0, 5.0)]) is None   # degenerate route
    assert ann.delay_mark_d([(0.0, 0.0), (10.0, 0.0)]) == (
        "M 3.0 -5.0 L 3.0 5.0 M 7.0 -5.0 L 7.0 5.0")


def test_delay_gate_clearance_from_every_box():
    card_h = 44
    nodes = {"a": {"x": 30, "y": 22, "w": 60}, "b": {"x": 330, "y": 22, "w": 60}}
    poly = [(60.0, 22.0), (300.0, 22.0)]
    ok, problems, dist = ann.delays_clear(nodes, [poly], [0], ["a->b"], card_h)
    assert ok and problems == [] and dist is not None and dist >= 16
    blocked = dict(nodes, c={"x": 180, "y": 22, "w": 24})   # a box sitting on the line
    ok2, problems2, dist2 = ann.delays_clear(blocked, [poly], [0], ["a->b"], card_h)
    assert not ok2 and dist2 < 16 and any("box c" in p for p in problems2)
    assert ann.delays_clear(nodes, [poly], [], ["a->b"], card_h) == (True, [], None)


def test_cli_delayed_fixture_end_to_end():
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.run([sys.executable, "-m", "stdraw", "layout", LTG4D,
                               "--outdir", tmp], cwd=ROOT, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr[-800:]
        with open(os.path.join(tmp, "certificate.json"), encoding="utf-8") as fh:
            cert = json.load(fh)
        with open(os.path.join(tmp, "geometry_report.json"), encoding="utf-8") as fh:
            geo = json.load(fh)
        with open(os.path.join(tmp, "layout.json"), encoding="utf-8") as fh:
            lay = json.load(fh)
        assert cert["grade"] == "best", cert["gates"]
        # the retired loop-label criterion is an explicit N/A slot, never gone
        assert cert["gates"]["loop_labels_clear"] == "N/A"
        assert cert["gates"]["legend_clear"] is True
        assert cert["gates"]["delay_marks_clear"] is True
        assert "annotation layer replaced by legend" in " ".join(cert["honest_notes"])
        assert cert["metrics"]["delay_mark_count"] == 2
        assert "loop_labels" not in cert["metrics"]
        assert geo["summary"]["fail"] == 0
        texts = " | ".join(c.get("check", "") for c in geo["checks"])
        assert "legend" in texts and "delay" in texts
        assert lay["annotations"]["legend"]["lang"] in ("zh", "en")
        with open(os.path.join(tmp, "demo-2d.html"), encoding="utf-8") as fh:
            html = fh.read()
        assert html.count('class="stdraw-delay"') == 2
        assert 'id="stdraw-legend"' in html
        assert 'class="stdraw-looplabel"' not in html
        # Default CLI page is static (no toolbar): the annotation elements
        # themselves are static SVG and must still be present; the toolbar
        # Loops toggle ships with the --interactive opt-in only.
        assert "stdraw-toolbar" not in html
        proc2 = subprocess.run([sys.executable, "-m", "stdraw", "layout", LTG4D,
                                "--outdir", os.path.join(tmp, "interactive"),
                                "--interactive"], cwd=ROOT,
                               capture_output=True, text=True)
        assert proc2.returncode == 0, proc2.stderr[-800:]
        with open(os.path.join(tmp, "interactive", "demo-2d.html"),
                  encoding="utf-8") as fh:
            html2 = fh.read()
        assert "stdraw-loops-toggle" in html2
        assert 'id="stdraw-legend"' in html2
