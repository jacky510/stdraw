# tests/test_bow_param.py
"""User bow override layer (@bow / edges[].bow) -- acceptance tests.

Covers: DSL parse/dumps round trip and errors; the 0.10/0.30/0.55
delivery band (delivered sampled sag vs request, 2px tolerance); the
degenerate-arc report (below the 6px readable floor the arc is delivered
as requested but the gate fails with the straight-line suggestion); the
no-request zero-key guarantee; determinism; the manual-layout JSON
round trip (export -> replay -> re-export byte stable); validation of
manual entries; and the anchor_snap exemption (the requested chord is
the facing-border chord, endpoints never snapped).
"""
import contextlib
import io
import json
import math
import sys

from stdraw.dsl import parse, dumps, DSLParseError
from stdraw import layout_auto as la
from stdraw.gates import arc_bulge
from stdraw.metrics import certificate_auto, scene_from_auto
from stdraw.routing import MIN_READ_SAG, border_point

CFG = la.AutoConfig()

TOL_PX = 2.0

SRC = (
    'graph "bow test"\n'
    'var A "Alpha"\n'
    'var B "Beta"\n'
    'var C "Gamma"\n'
    'var D "Delta"\n'
    "A -> + B\n"
    "B -> - C @bow {bow}\n"
    "C -> + D\n"
)

SRC_PLAIN = SRC.replace(" @bow {bow}", "")

ALL_NODES = {"A": [60, 60], "B": [60, 200], "C": [60, 340], "D": [60, 480]}


def _deliver(text, manual=None):
    g = parse(text)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        v4 = la.layout(g, CFG, "straight", manual=manual)
        cert = certificate_auto(scene_from_auto(v4), graph_name=g.name, layer="2D")
    return g, v4, cert


def _raises(exc_type, fn):
    try:
        fn()
    except exc_type:
        return
    except Exception as exc:  # noqa: BLE001
        raise AssertionError(f"wrong exception {type(exc).__name__}: {exc}")
    raise AssertionError(f"did not raise {exc_type.__name__}")


def _edge(v4, a, b):
    for e in v4["edges"]:
        if e["a"] == a and e["b"] == b:
            return e
    raise AssertionError(f"edge {a}->{b} not found")


def _sag_px(route):
    poly = route["points"]
    chord = math.hypot(poly[-1][0] - poly[0][0], poly[-1][1] - poly[0][1])
    ratio, _ = arc_bulge(poly)
    return chord, (ratio or 0.0) * chord


# -- DSL parse / dumps --------------------------------------------------

def test_dsl_parse_positive_and_negative():
    g = parse(SRC.format(bow="0.35"))
    assert g.edges[1].bow == 0.35
    g2 = parse(SRC.format(bow="-0.20"))
    assert g2.edges[1].bow == -0.20
    assert parse(SRC_PLAIN).edges[1].bow is None


def test_dsl_rejects_second_bow_tag():
    _raises(DSLParseError, lambda: parse(SRC.format(bow="0.30 @bow 0.40")))


def test_dsl_rejects_invalid_value():
    for bad in ("abc", "0", "-0"):
        _raises(DSLParseError, lambda bad=bad: parse(SRC.format(bow=bad)))


def test_dsl_dumps_round_trip_and_canonical_order():
    g = parse(SRC.format(bow="0.35"))
    text = dumps(g)
    # canonical tag order: @loops ... @anchors ... @bow ... @delay -- the
    # bow tag lands after @anchors (none here) and before @delay (none)
    assert " @bow 0.35" in text
    g2 = parse(text)
    assert g2.edges[1].bow == g.edges[1].bow
    assert dumps(g2) == text


def test_model_round_trip_and_absent_key():
    from stdraw.model import Graph
    g = parse(SRC.format(bow="0.35"))
    d = g.to_dict()
    assert d["edges"][1]["bow"] == 0.35
    assert "bow" not in d["edges"][0]          # omit-if-absent caliber
    g3 = Graph.from_dict(d)
    assert g3.edges[1].bow == 0.35
    plain = parse(SRC_PLAIN).to_dict()
    assert all("bow" not in e for e in plain["edges"])   # bytes unchanged


# -- delivery band (acceptance 1) ---------------------------------------

def test_delivery_band_matches_request_within_2px():
    for bow in ("0.10", "0.30", "0.55"):
        _, v4, cert = _deliver(SRC.format(bow=bow))
        route = _edge(v4, "B", "C")["route"]
        assert route["kind"] == "arc"
        assert route["bow"] == float(bow)
        chord, sag = _sag_px(route)
        req = float(bow) * chord
        assert abs(sag - req) <= TOL_PX, (bow, sag, req)
        assert cert["gates"]["bow_delivered"] is (req >= MIN_READ_SAG)


def test_degenerate_arc_reported_and_gate_fails():
    _, v4, cert = _deliver(SRC.format(bow="0.02"))
    route = _edge(v4, "B", "C")["route"]
    assert route["kind"] == "arc"              # delivered as requested
    chord, sag = _sag_px(route)
    assert sag < MIN_READ_SAG
    assert cert["gates"]["bow_delivered"] is False
    assert cert["grade"] != "best"
    row = cert["metrics"]["bow_delivery"][0]
    assert row["degenerate_arc"] is True
    assert "straight" in row["suggestion"]
    notes = cert.get("honest_notes") or cert.get("notes") or []
    assert any("degenerate-arc" in n for n in notes)


def test_signed_bow_flips_the_side():
    _, vp, _ = _deliver(SRC.format(bow="0.30"))
    _, vn, _ = _deliver(SRC.format(bow="-0.30"))
    cp_ = _edge(vp, "B", "C")["route"]["ctrl"]
    cn_ = _edge(vn, "B", "C")["route"]["ctrl"]
    assert cp_ != cn_                          # mirrored ctrl, same chord
    pts = _edge(vp, "B", "C")["route"]["points"]
    mid = [(pts[0][0] + pts[-1][0]) / 2.0, (pts[0][1] + pts[-1][1]) / 2.0]
    mid_c = [(cp_[0] + cn_[0]) / 2.0, (cp_[1] + cn_[1]) / 2.0]
    assert abs(mid_c[0] - mid[0]) < 0.5 and abs(mid_c[1] - mid[1]) < 0.5


# -- zero-request guarantee / determinism -------------------------------

def test_no_bow_graph_has_zero_new_keys():
    _, v4, cert = _deliver(SRC_PLAIN)
    assert "bow_delivered" not in cert["gates"]
    assert "bow_requests" not in cert
    assert "bow_requests" not in v4["meta"]
    assert all("bow" not in e["route"] for e in v4["edges"])


def test_same_input_same_output():
    _, va, _ = _deliver(SRC.format(bow="0.35"))
    _, vb, _ = _deliver(SRC.format(bow="0.35"))
    assert json.dumps(va["edges"], sort_keys=True) == \
        json.dumps(vb["edges"], sort_keys=True)


def test_bow_arc_endpoints_are_facing_borders_not_snapped():
    # the requested chord is the facing-border chord: anchor_snap must not
    # move the endpoints of a bow edge (the user override layer outranks
    # the default attachment caliber)
    _, v4, _ = _deliver(SRC.format(bow="0.35"))
    route = _edge(v4, "B", "C")["route"]
    nodes = v4["nodes"]
    pa = border_point(nodes["B"]["x"], nodes["B"]["y"],
                      nodes["B"]["w"] / 2.0, 22.0,
                      nodes["C"]["x"] - nodes["B"]["x"],
                      nodes["C"]["y"] - nodes["B"]["y"])
    pb = border_point(nodes["C"]["x"], nodes["C"]["y"],
                      nodes["C"]["w"] / 2.0, 22.0,
                      nodes["B"]["x"] - nodes["C"]["x"],
                      nodes["B"]["y"] - nodes["C"]["y"])
    assert route["points"][0] == [round(pa[0], 1), round(pa[1], 1)]
    assert route["points"][-1] == [round(pb[0], 1), round(pb[1], 1)]


# -- manual layout round trip (acceptance 3) ----------------------------

def _export_subset(v4):
    nodes = {v: {"x": round(p["x"]), "y": round(p["y"])}
             for v, p in v4["nodes"].items()}
    edges = []
    for e in v4["edges"]:
        r = e["route"]
        if r.get("kind") == "arc":
            it = {"a": e["a"], "b": e["b"], "style": "arc",
                  "ctrl": [round(c * 10) / 10 for c in r["ctrl"]]}
            if r.get("bow") is not None:
                it["bow"] = r["bow"]
            edges.append(it)
    out = {"nodes": nodes, "viewBox": v4["viewBox"]}
    if edges:
        out["edges"] = edges
    return out


def test_manual_round_trip_byte_stable():
    _, v4, _ = _deliver(SRC.format(bow="0.35"))
    exp1 = json.dumps(_export_subset(v4), indent=1)
    _, vr, certr = _deliver(SRC_PLAIN, manual=json.loads(exp1))
    rec = certr["metrics"]["bow_delivery"][0]
    assert rec["status"] == "applied" and rec["ok"] is True
    assert certr["gates"]["bow_delivered"] is True
    route0 = _edge(v4, "B", "C")["route"]
    route1 = _edge(vr, "B", "C")["route"]
    assert route1["bow"] == route0["bow"]
    assert route1["ctrl"] == route0["ctrl"]
    chord0, sag0 = _sag_px(route0)
    chord1, sag1 = _sag_px(route1)
    assert abs(sag1 - sag0) <= TOL_PX and abs(chord1 - chord0) <= 1.0
    exp2 = json.dumps(_export_subset(vr), indent=1)
    assert exp1 == exp2
    # third cycle: still identical
    _, vr2, _ = _deliver(SRC_PLAIN, manual=json.loads(exp2))
    assert json.dumps(_export_subset(vr2), indent=1) == exp1


def test_manual_bow_without_ctrl_replays_the_request():
    # bow-only entry (no ctrl): the replay derives the ctrl from the ratio
    _, v4, _ = _deliver(SRC.format(bow="0.35"))
    manual = {"nodes": {v: {"x": round(p["x"]), "y": round(p["y"])}
                        for v, p in v4["nodes"].items()},
              "viewBox": v4["viewBox"],
              "edges": [{"a": "B", "b": "C", "bow": 0.35}]}
    _, vr, certr = _deliver(SRC_PLAIN, manual=manual)
    route0 = _edge(v4, "B", "C")["route"]
    route1 = _edge(vr, "B", "C")["route"]
    chord, sag = _sag_px(route1)
    assert abs(sag - 0.35 * chord) <= TOL_PX
    assert certr["gates"]["bow_delivered"] is True
    assert route1["ctrl"] == [round(c, 1) for c in route0["ctrl"]]


def test_manual_bow_plus_straight_style_rejected():
    manual = {"nodes": {v: {"x": xy[0], "y": xy[1]}
                        for v, xy in ALL_NODES.items()},
              "edges": [{"a": "B", "b": "C", "style": "straight", "bow": 0.3}]}
    _raises(ValueError, lambda: _deliver(SRC_PLAIN, manual=manual))


def test_manual_bow_unknown_edge_rejected():
    manual = {"nodes": {v: {"x": xy[0], "y": xy[1]}
                        for v, xy in ALL_NODES.items()},
              "edges": [{"a": "A", "b": "ZZ", "bow": 0.3}]}
    _raises(ValueError, lambda: _deliver(SRC_PLAIN, manual=manual))


# -- shim: ci_checks runs this file as a plain script (no pytest) -------

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items())
           if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("FAIL", fn.__name__, "->", exc)
    sys.exit(1 if failed else 0)
