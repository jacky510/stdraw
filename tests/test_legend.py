#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Corner legend: wording, language, geometry, gate and CLI face.

Coverage:
  1. wording: exactly two entries (R reinforcing / B balancing), Chinese names
     for a CJK drawing, English names otherwise; the CJK class is pinned to
     the repo language gate's class (one definition, no parallel mechanism);
  2. size: frozen-table widths only (a fontless checkout must deliver the
     same bytes as a machine with the font);
  3. placement: corners are tried in the fixed order TL, TR, BL, BR and the
     first corner that clears every card / line / annotation wins; a drawing
     with no free corner keeps the largest-clearance corner and records the
     measured clearance;
  4. gate: legend_clear is a live boolean -- the shipped rect passes, a rect
     pushed into a dense area fails, and the failure blocks the certificate;
  5. CLI face: a Chinese figure carries the Chinese names and no English
     ones (and vice versa); no per-loop pill is drawn any more.
"""
import io
import json
import os
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stdraw import legend as lg
from stdraw.dsl import parse
from stdraw.layout_auto import layout
from stdraw.metrics import certificate_auto, scene_from_auto

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ZH_CLD = os.path.join(HERE, "golden", "escalation.cld")
EN_CLD = os.path.join(ROOT, "demos", "debt-spiral-en.cld")


# ── 1. wording + language ────────────────────────────────────────────

def test_two_entries_only():
    assert lg.LEGEND_KINDS == ("R", "B")
    zh = lg.legend_texts("zh")
    en = lg.legend_texts("en")
    assert len(zh) == len(en) == 2
    assert zh == ("\u589e\u5f3a\u56de\u8def", "\u8c03\u8282\u56de\u8def")
    assert en == ("Reinforcing loop", "Balancing loop")


def test_language_follows_the_figure():
    assert lg.figure_lang(["\u91c7\u7eb3\u7387", "adoption"]) == "zh"
    assert lg.figure_lang(["adoption", "word of mouth"]) == "en"
    assert lg.figure_lang([]) == "en"


def test_cjk_class_matches_the_language_gate():
    """One CJK definition: the engine's class == the repo language gate's."""
    import importlib.util
    path = os.path.join(HERE, "check_language_policy.py")
    spec = importlib.util.spec_from_file_location("clp", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    samples = ["\u589e\u5f3a\u56de\u8def", "Reinforcing loop", "\uff0c", "a\u3000b",
               "\u4e00", "", "caf\u00e9"]
    for s in samples:
        assert lg.has_cjk(s) == bool(mod.CJK.search(s)), s


# ── 2. size ──────────────────────────────────────────────────────────

def test_legend_size_is_font_independent(monkeypatch):
    import stdraw.textmetrics as tm
    want = (lg.legend_size("zh"), lg.legend_size("en"),
            lg.entry_layout("zh"), lg.entry_layout("en"))
    monkeypatch.setattr(tm, "_load_font", lambda px: None)
    tm._cache.clear()
    try:
        got = (lg.legend_size("zh"), lg.legend_size("en"),
               lg.entry_layout("zh"), lg.entry_layout("en"))
    finally:
        monkeypatch.undo()
        tm._cache.clear()
    assert got == want
    # the rect always encloses every entry it draws
    for lang in ("zh", "en"):
        w, h = lg.legend_size(lang)
        assert w >= 2 * lg.SWATCH_LEN and h == lg.LEGEND_H


# ── 3. placement ─────────────────────────────────────────────────────

def _canvas():
    return 400, 300


def test_placement_takes_the_first_clear_corner():
    W, H = _canvas()
    w, h = lg.legend_size("zh")
    # a box sitting exactly on the top-left legend slot: TL must be rejected
    nodes = {"a": {"x": 30, "y": 20, "w": 40}}
    rec = lg.place_legend(nodes, [], 44, W, H, "zh")
    assert rec["corner"] == "tr"
    assert (rec["x"], rec["y"]) == (W - lg.EDGE_INSET - w, lg.EDGE_INSET)
    assert rec["min_gap"] >= lg.CLEAR_GAP
    # an empty drawing keeps the owner-approved top-left corner
    free = lg.place_legend({"a": {"x": 200, "y": 200, "w": 100}}, [], 44, W, H, "zh")
    assert free["corner"] == "tl"
    assert (free["x"], free["y"]) == (lg.EDGE_INSET, lg.EDGE_INSET)


def test_placement_is_deterministic():
    W, H = _canvas()
    nodes = {"a": {"x": 60, "y": 60, "w": 80}, "b": {"x": 340, "y": 260, "w": 80}}
    polys = [[(100.0, 60.0), (340.0, 60.0)]]
    r1 = lg.place_legend(nodes, polys, 44, W, H, "en")
    r2 = lg.place_legend(nodes, polys, 44, W, H, "en")
    assert r1 == r2


def test_fallback_keeps_the_largest_clearance_corner():
    W, H = 300, 200
    # boxes parked on all four corner slots: no corner can clear 8px
    nodes = {
        "tl": {"x": 40, "y": 20, "w": 60},
        "tr": {"x": W - 40, "y": 20, "w": 60},
        "bl": {"x": 40, "y": H - 20, "w": 60},
        "br": {"x": W - 40, "y": H - 20, "w": 60},
        "mid": {"x": W / 2, "y": H / 2, "w": 60},
    }
    rec = lg.place_legend(nodes, [], 44, W, H, "en")
    ok, problems, min_gap = lg.legend_clear(nodes, [], rec, 44, W, H)
    assert not ok
    assert rec["min_gap"] is not None and rec["min_gap"] == min_gap
    assert any("clearance" in p or "outside" in p for p in problems)


# ── 4. gate ──────────────────────────────────────────────────────────

def test_gate_positive_and_negative():
    W, H = 400, 300
    nodes = {"a": {"x": 200, "y": 200, "w": 120}}
    rec = lg.place_legend(nodes, [], 44, W, H, "zh")
    ok, problems, gap = lg.legend_clear(nodes, [], rec, 44, W, H)
    assert ok and problems == [] and gap >= lg.CLEAR_GAP
    # push the same rect onto the card -> the gate must refuse it
    bad = dict(rec, x=200, y=200)
    ok2, problems2, gap2 = lg.legend_clear(nodes, [], bad, 44, W, H)
    assert not ok2 and gap2 == 0.0 and problems2
    # and a rect that leaves the canvas inset is refused as well
    out = dict(rec, x=0, y=0)
    ok3, problems3, _ = lg.legend_clear(nodes, [], out, 44, W, H)
    assert not ok3 and any("inset" in p for p in problems3)


def test_certificate_gate_blocks_a_tampered_legend():
    with io.open(ZH_CLD, encoding="utf-8") as fh:
        v4 = layout(parse(fh.read()))
    good = certificate_auto(scene_from_auto(v4), graph_name="g")
    assert good["gates"]["legend_clear"] is True
    assert good["gates"]["loop_labels_clear"] == "N/A"
    assert "annotation layer replaced by legend" in " ".join(good["honest_notes"])
    # move the shipped rect onto a card: the certificate must refuse to grade
    v4_bad = json.loads(json.dumps(v4))
    node = next(iter(v4_bad["nodes"].values()))
    lgr = v4_bad["annotations"]["legend"]
    lgr["x"], lgr["y"] = int(node["x"]), int(node["y"])
    bad = certificate_auto(scene_from_auto(v4_bad), graph_name="g")
    assert bad["gates"]["legend_clear"] is False
    assert "legend_clear" in bad["blocking_gates"]
    assert bad["grade"] != "best"


# ── 5. CLI face ──────────────────────────────────────────────────────

def _cli(cld, outdir, *extra):
    return subprocess.run([sys.executable, "-m", "stdraw", "layout", cld,
                           "--outdir", outdir, *extra],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _html(d):
    with io.open(os.path.join(d, "demo-2d.html"), encoding="utf-8") as fh:
        return fh.read()


def test_cli_language_face_and_no_pills():
    zh = lg.legend_texts("zh")
    en = lg.legend_texts("en")
    with tempfile.TemporaryDirectory() as tmp:
        for cld, want, other in ((ZH_CLD, zh, en), (EN_CLD, en, zh)):
            d = os.path.join(tmp, os.path.basename(cld))
            r = _cli(cld, d)
            assert r.returncode == 0, r.stderr[-800:]
            html = _html(d)
            assert 'id="stdraw-legend"' in html
            for t in want:
                assert t in html, (cld, t)
            for t in other:
                assert t not in html, (cld, t)
            # the retired pill layer never reaches the delivered face
            assert 'class="stdraw-looplabel"' not in html
            assert '"loops":[' not in html
            with io.open(os.path.join(d, "layout.json"), encoding="utf-8") as fh:
                lay = json.load(fh)
            lgr = lay["annotations"]["legend"]
            assert lgr["corner"] == "tl"
            assert lgr["lang"] == ("zh" if cld == ZH_CLD else "en")
            assert {"corner", "x", "y", "w", "h", "lang"} <= set(lgr)


def test_no_loop_labels_flag_is_an_accepted_noop():
    """The retired switch is accepted (exit 0) and changes nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        a = os.path.join(tmp, "a")
        b = os.path.join(tmp, "b")
        r1 = _cli(ZH_CLD, a)
        r2 = _cli(ZH_CLD, b, "--no-loop-labels")
        assert r1.returncode == 0 and r2.returncode == 0, (r1.stderr, r2.stderr)
        for name in ("layout.json", "certificate.json", "geometry_report.json",
                     "demo-2d.html", "loops_audit.json"):
            with io.open(os.path.join(a, name), "rb") as f1, \
                    io.open(os.path.join(b, name), "rb") as f2:
                assert f1.read() == f2.read(), name


def test_help_text_marks_the_switch_deprecated():
    r = subprocess.run([sys.executable, "-m", "stdraw", "layout", "--help"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    text = " ".join(r.stdout.split())
    assert "--no-loop-labels" in text
    assert "DEPRECATED" in text and "0.11.0" in text
