# -*- coding: utf-8 -*-
"""§21 B-veto-layer conformance baseline (decision input, NOT a deliverable fix).

Measures, per edge of a fixed corpus, whether the DELIVERED line shape
(layout.json route) matches the style that ``stdraw.edgestyle.decide()``
(the pure §21 decision table) would choose from the same facts.  The number
is the owner's input for ruling whether "B" (a table-driven veto layer at the
router's exit) is worth building; this script never changes engine behavior.

Caliber (deliberately aligned with the acceptance probe
``probe_table2.py`` -- same instruments, no second measurer):

  * axis: only engines listed in ``routing.AXIS_ENGINES`` can have an axis;
    the axis line = the most-populated x column of delivered node centres
    (>= 2 nodes); an edge is on-axis iff BOTH endpoints sit on that line
    within 0.5 px (probe_table2's caliber, using ``edges[].anchors``).
  * mutual: a<->b both directions exist in the delivered edge set.
  * loop_member / loop_chord: from the declared loops in graph.json
    (consecutive pair = member; co-members that skip >= 1 node = chord).
  * dense_hub: pure topology, ``routing.DENSE_MIN_DEG`` (max node degree
    >= 10), hub = max-degree node -- the engine's own dense predicate.
  * feasibility (straight_ok / arc_ok / poly_ok / rail_ok): the ENGINE'S OWN
    instruments only -- ``gates.edge_gate_check`` with the STRAIGHTEN policy
    against a ``gates.GateBaseline`` built from the delivered state (the
    exact acceptance check ``Router.straighten_degenerate_arcs`` branch 1
    uses), arc candidates on the engine's own curvature ladder
    (``routing.adaptive_arc_k`` + ``routing.ARC_KS``, ``quad_points``),
    polyline candidates from ``Router._candidates`` (the production
    candidate pool), rail geometry from ``edgestyle.rail_paths``; arc
    band/length via ``edgestyle.sag_ok`` / ``edgestyle.length_ok`` with the
    bulge measured by ``gates.arc_bulge`` (the same caliper as the
    certificate).
  * Consistency (what counts as a match): the delivered route is mapped to
    the table's style vocabulary.  Owner caliber 2026-12-02: an off-axis
    mutual pair is a lens ONLY while its delivered arc reaches the readable
    floor (sag >= MIN_ABS_SAG = 6px, the engine's MIN_READ_SAG); a flatter
    delivered arc or a delivered straight line on such a pair is the
    qualified lens-offset-pair form -> "rail" (not a degradation, no Y8).
    Non-mutual: line -> "line"; any polyline kind (vg / poly / lane /
    detour) -> "poly"; every other arc -> "arc".  A match means the
    canonical delivered style EQUALS ``Decision.style``.  lens vs arc is
    NOT a match (different §21 rows); rail vs line is NOT a match
    (different §21 rows).
  * template_style / user_style: populated ONLY for pairs the delivery
    itself froze (meta.mutual_lens status "frozen"): a *-construct engine
    shipped the pair's geometry as a construct template -> §1.6
    (template_style = the delivered canonical style); any other engine
    means the user froze the edges -> §0.1 (user_style).  Either row ships
    the delivered style as-is and is NOT held to §1.1's separation floor.
    All other edges carry None (registry #13.4 note 1: no template ships
    line geometry on its own; no user styles in .cld fixtures).
  * group_key / mirror_key / reference_chord: not populated -- they are
    inputs of ``apply_consistency`` (I1/I2), which ``decide()`` does not
    consume; this card's judgment is ``decide()`` per its text.
  * Y8 reading: a mismatched edge counts as "Y8-only" iff its Decision's
    yield list contains ``honest-fallback`` and nothing else; a mismatch
    with an EMPTY yield list (a clean table row contradicted by delivery)
    or with any other yield code is a non-Y8 divergence and is listed
    separately -- the hardest "table vs delivery" signal.

Usage:
    python scripts/conformance_baseline.py [--outdir DIR] [--only TAG]

Outputs (under --outdir, default %TMPDIR%/conformance-baseline):
    conformance_baseline.json   full per-edge rows + summaries
    conformance_baseline.md     human-readable per-edge table + summary
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from stdraw import gates as G            # noqa: E402
from stdraw import routing as R          # noqa: E402
from stdraw import edgestyle as es       # noqa: E402

PY = sys.executable

# -- corpus: 8 golden + WorkBuddy 4 + 2 fixtures from the same acceptance
# batch's 6-fixture legend list (probe_visual.py), chosen non-overlapping
# with the golden set.  WorkBuddy 4 = the only authoritative named list in
# the repo (docs/edge-placement-rules-v1.md §20.1 / drift registry #13/#14).
CORPUS = [
    # tag, relpath, extra CLI args
    ("golden__eroding-goals", "tests/golden/eroding-goals.cld", []),
    ("golden__escalation", "tests/golden/escalation.cld", []),
    ("golden__fixes-that-fail", "tests/golden/fixes-that-fail.cld", []),
    ("golden__growth-and-underinvestment",
     "tests/golden/growth-and-underinvestment.cld", ["--pitch", "96"]),
    ("golden__limits-to-growth", "tests/golden/limits-to-growth.cld", []),
    ("golden__shifting-the-burden", "tests/golden/shifting-the-burden.cld", []),
    ("golden__success-to-the-successful",
     "tests/golden/success-to-the-successful.cld", []),
    ("golden__tragedy-of-the-commons",
     "tests/golden/tragedy-of-the-commons.cld", []),
    # WorkBuddy 4 (named list: edge-placement-rules-v1.md §20.1)
    ("workbuddy__limits-to-growth",
     "benchmarks/corpus/classic/limits-to-growth.cld", []),
    ("workbuddy__bullwhip", "benchmarks/corpus/classic/bullwhip.cld", []),
    ("workbuddy__fixes-that-fail",
     "benchmarks/corpus/classic/fixes-that-fail.cld", []),
    ("workbuddy__shifting-the-burden",
     "benchmarks/corpus/classic/shifting-the-burden.cld", []),
    # 2 more from the acceptance batch's 6 legend fixtures
    # (probe_visual.py: zh-dense / en-dense), excluding the two that ARE
    # golden fixtures (zh-gau96 / en-golden) to keep 14 distinct graphs
    ("probe__classic-cld-growth-and-burden",
     "benchmarks/corpus/classic/classic-cld-growth-and-burden.cld", []),
    ("probe__hdd-supply-chain", "examples/hdd-supply-chain.cld", []),
]

CHORD_NSEG = 24      # quad_points segment count (engine default)


def render(tag, relpath, extra, outdir):
    od = os.path.join(outdir, "render", tag)
    os.makedirs(od, exist_ok=True)
    src = os.path.join(REPO, relpath)
    cmd = [PY, "-m", "stdraw", "layout", src, "--outdir", od] + list(extra)
    p = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    rec = {"tag": tag, "relpath": relpath, "rc": p.returncode,
           "extra_args": list(extra)}
    if p.returncode != 0:
        rec["stderr_tail"] = (p.stderr or "")[-500:]
        return rec, None
    out = {}
    for fn in ("layout.json", "graph.json", "certificate.json"):
        fp = os.path.join(od, fn)
        if os.path.exists(fp):
            with open(fp, encoding="utf-8") as f:
                out[fn] = json.load(f)
    return rec, out


def edge_pairs(edges):
    """graph.json edges -> [(a, b)] in file order (dict or list entries)."""
    out = []
    for e in edges:
        if isinstance(e, dict):
            out.append((e["a"], e["b"]))
        else:
            out.append((e[0], e[1]))
    return out


def loop_facts(graph, pair):
    """(loop_member, loop_chord) of edge (a,b) against declared loops."""
    a, b = pair
    member = False
    chord = False
    for lp in graph.get("loops") or []:
        seq = lp.get("nodes") or []
        if a not in seq or b not in seq:
            continue
        n = len(seq)
        adj = False
        for i in range(n):
            u, v = seq[i], seq[(i + 1) % n]
            if (u, v) == (a, b) or (v, u) == (a, b):
                adj = True
        if adj:
            member = True
        else:
            chord = True          # co-members skipping >= 1 node
    return member, chord


def dense_facts(pairs, nodes):
    """(graph_is_dense, hub) by routing.DENSE_MIN_DEG; then per-edge bool."""
    deg = {}
    for a, b in pairs:
        deg[a] = deg.get(a, 0) + 1
        deg[b] = deg.get(b, 0) + 1
    dmax = max(deg.values()) if deg else 0
    if dmax < R.DENSE_MIN_DEG:
        return None, dmax
    hub = sorted(deg, key=lambda v: (-deg[v], v))[0]
    return hub, dmax


def analyze(tag, relpath, data, outdir):
    lay = data["layout.json"]
    graph = data["graph.json"]
    cert = data.get("certificate.json") or {}
    meta = lay.get("meta") or {}
    engine = meta.get("position_engine")
    card_h = meta.get("cardH", 44)

    nodes = {v: (n["x"], n["y"], n["w"], n.get("h", card_h))
             for v, n in (lay.get("nodes") or {}).items()}
    pairs = edge_pairs(graph["edges"])
    lay_pairs = [(e["a"], e["b"]) for e in lay["edges"]]

    router = R.Router(nodes, pairs, R.CLEARANCE, meta.get("pitch", 80))

    # delivered routes keyed by the router's edge index
    routes = {}
    for e, pr in zip(lay["edges"], lay_pairs):
        i = router.eidx.get(pr)
        if i is None:
            raise RuntimeError("layout edge %s->%s not in graph edges" % pr)
        r = dict(e.get("route") or {})
        r.setdefault("kind", "line")
        r["points"] = [[float(p[0]), float(p[1])] for p in (r.get("points") or [])]
        if r.get("ctrl") is not None:
            r["ctrl"] = [float(r["ctrl"][0]), float(r["ctrl"][1])]
        routes[i] = r

    # -- axis (probe_table2 caliber) ----------------------------------------
    is_axis_engine = engine in R.AXIS_ENGINES
    axis_x = None
    if is_axis_engine:
        cols = {}
        for v, n in nodes.items():
            cols.setdefault(round(n[0], 1), []).append(v)
        if cols:
            (x0, mem), = sorted(cols.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:1]
            if len(mem) >= 2:
                axis_x = x0

    pairset = set(pairs)
    hub, dmax = dense_facts(pairs, nodes)

    # -- mutual-pair deliverable-lens statuses (the delivery's own pass) ----
    # The engine's mutual_lens_construct is the ONLY instrument that knows
    # whether a readable lens is deliverable for a pair: it reports one row
    # per pair (lens / slim / built / frozen / designated / tilt / claimed /
    # blocked).  "built" rows carry the constructed arcs in the returned
    # routes; every other non-closed status means delivery would keep the
    # straight form (the qualified lens-offset-pair fallback).
    import copy as _copy
    mut_status = {}
    built_routes = None
    # -- the delivery's OWN mutual-pair accounting (meta.mutual_lens) -------
    # Same instrument as the certificate: per-pair delivered status from the
    # delivery run.  "frozen" = the pair's geometry was frozen during
    # delivery (construct-template shipped or user-frozen edges) -- those
    # pairs are §1.6 / §0.1 rows, not §1.1 fallback products.
    _deliv_lens_status = {}
    for _row in ((lay.get("meta") or {}).get("mutual_lens") or {}).get("pairs") or []:
        _p = _row.get("pair") or []
        if len(_p) == 2:
            _deliv_lens_status[tuple(sorted(_p))] = _row.get("status")
    if any(p[0] < p[1] and (p[1], p[0]) in pairset for p in pairset):
        try:
            r2 = {i: _copy.deepcopy(r) for i, r in routes.items()}
            r2, mrep = router.mutual_lens_construct(r2)
            for row in (mrep.get("pairs") or []):
                _p = row.get("pair") or []
                if len(_p) == 2:
                    mut_status[tuple(sorted(_p))] = row.get("status")
            built_routes = r2
        except Exception as exc:      # honest: instrument failed
            print("[mutual-instrument] %s: %s" % (tag, exc))

    def baseline(i):
        return G.GateBaseline(
            stats={i: router._edge_stats(i, routes)},
            own={i: router._own_press(i, routes)},
            sib={i: router._sibling_cross(i, routes)},
            coi={i: router._coincide_max_span(i, routes)})

    def cand_ok(i, rdict, base):
        saved = routes[i]
        routes[i] = rdict
        try:
            return G.edge_gate_check(router, i, routes, base, G.STRAIGHTEN)
        finally:
            routes[i] = saved

    rows = []
    kind_census = {}
    for e in lay["edges"]:
        pr = (e["a"], e["b"])
        i = router.eidx[pr]
        r = routes[i]
        kind = r.get("kind")
        kind_census[kind] = kind_census.get(kind, 0) + 1
        mutual = pr in pairset and (pr[1], pr[0]) in pairset
        role = ""
        if mutual:
            role = "first" if router.eidx[pr] < router.eidx[(pr[1], pr[0])] \
                else "second"
        anc = e.get("anchors") or {}
        pa = (anc.get("a") or r["points"][0])
        pb = (anc.get("b") or r["points"][-1])
        on_axis = bool(axis_x is not None
                       and abs(pa[0] - axis_x) <= 0.5
                       and abs(pb[0] - axis_x) <= 0.5)
        loop_member, loop_chord = loop_facts(graph, pr)
        dense_edge = bool(hub and (pr[0] == hub or pr[1] == hub))

        pts = r["points"]
        pa_r, pb_r = pts[0], pts[-1]
        chord = math.dist(pa_r, pb_r)

        # -- feasibility, engine instruments only --------------------------
        base = baseline(i)
        straight_cand = {"kind": "line",
                         "points": [list(pa_r), list(pb_r)]}
        straight_ok = cand_ok(i, straight_cand, base) if chord > 0 else False

        # arc candidates.  Owner caliber 2026-12-02: for an off-axis mutual
        # pair the ONLY deliverable arc is the engine's own mutual-lens
        # geometry -- the delivered arc, or the arc mutual_lens_construct
        # builds when it rebuilds the pair.  The ideal ARC_KS ladder is NOT
        # deliverable for mutual pairs (measured phantom: probe classic-cld
        # quickfix->crowding ladder candidate sag 14.34px vs 3.00-3.01px
        # deliverable, a 4.7x over-report), so probing it here would judge
        # lens where delivery can never build one.  The readability floor
        # is the single shared threshold: MIN_ABS_SAG (6px) == the engine's
        # MIN_READ_SAG; the delivered-style classification below uses the
        # same threshold on the same caliper (gates.arc_bulge).
        dist = chord
        arc_ok = False
        arc_probe = None
        arc_ok_source = ""
        probe_list = []
        if mutual and not on_axis:
            st = mut_status.get(tuple(sorted(pr)))
            if kind == "arc" and r.get("ctrl") is not None:
                probe_list.append(("delivered", dict(r)))
            elif st == "built" and built_routes is not None:
                r2 = built_routes.get(i)
                if r2 is not None and r2.get("ctrl") is not None:
                    probe_list.append(("constructed", dict(r2)))
        else:
            if kind == "arc" and r.get("ctrl") is not None:
                probe_list.append(("delivered", dict(r)))
            ks = tuple(dict.fromkeys((R.adaptive_arc_k(dist),) + R.ARC_KS))
            ux, uy = (-(pb_r[1] - pa_r[1]) / dist, (pb_r[0] - pa_r[0]) / dist) \
                if dist > 1e-9 else (1.0, 0.0)
            mx, my = (pa_r[0] + pb_r[0]) / 2.0, (pa_r[1] + pb_r[1]) / 2.0
            for k in ks:
                for s in (1, -1):
                    ctrl = [mx + ux * k * dist * s, my + uy * k * dist * s]
                    apts = [[float(p[0]), float(p[1])]
                            for p in R.quad_points(pa_r, ctrl, pb_r, CHORD_NSEG)]
                    probe_list.append((("ladder", k, s),
                                       {"kind": "arc", "points": apts,
                                        "ctrl": list(ctrl)}))
        for pkey, rcand in probe_list:
                ok = cand_ok(i, rcand, base)
                if not ok:
                    continue
                cctrl = rcand.get("ctrl")
                apts = rcand["points"]
                ratio, _side = G.arc_bulge(apts, cctrl)
                sag = (ratio or 0.0) * chord
                alen = sum(math.dist(apts[j], apts[j + 1])
                           for j in range(len(apts) - 1))
                if mutual and not on_axis:
                    band = (sag >= es.MIN_ABS_SAG
                            and es.length_ok(alen, chord, style="arc",
                                             forced=not straight_ok))
                else:
                    band = (es.sag_ok(sag, chord, forced=not straight_ok)
                            and es.length_ok(alen, chord, style="arc",
                                             forced=not straight_ok))
                arc_probe = {"probe": pkey if not isinstance(pkey, tuple)
                             else list(pkey), "sag_px": round(sag, 2),
                             "band": band}
                if band:
                    arc_ok = True
                    arc_ok_source = (pkey if isinstance(pkey, str)
                                     else "ladder")
                    break

        # polyline candidates: the production candidate pool
        poly_ok = False
        poly_kinds = []
        try:
            cands = router._candidates(pr[0], pr[1], i)
        except Exception as exc:            # honest: pool generation failed
            cands = []
            poly_kinds.append("POOL-ERROR:%s" % exc)
        for c in cands:
            ck = c[0]
            if ck in ("line", "arc"):
                continue
            cpts = [[float(p[0]), float(p[1])] for p in c[1]]
            cctrl = list(c[4]) if (len(c) > 4 and c[4] is not None) else None
            rcand = {"kind": ck, "points": cpts}
            if cctrl is not None:
                rcand["ctrl"] = cctrl
            poly_kinds.append(ck)
            if cand_ok(i, rcand, base):
                poly_ok = True
                break

        # rail feasibility: the engine's rail geometry on the delivered chord
        rail_ok = False
        pair_sep_px = None
        if mutual and on_axis and chord > 0:
            left, right = es.rail_paths([list(pa_r), list(pb_r)])
            ok_l = cand_ok(i, {"kind": "line", "points": [list(p) for p in left]}, base)
            ok_r = cand_ok(i, {"kind": "line", "points": [list(p) for p in right]}, base)
            rail_ok = ok_l and ok_r
        elif mutual and straight_ok:
            _deliv_st = _deliv_lens_status.get(tuple(sorted(pr)))
            if _deliv_st == "frozen":
                # §1.6 / §0.1: the pair's offset geometry is construct-
                # template shipped or user-frozen (the delivery's OWN
                # accounting -- meta.mutual_lens status "frozen"; a
                # *-construct engine shipped it as a template, otherwise the
                # user froze the edges).  The shipped offset pair is the
                # authority; §1.1's separation floor is not its caliber.
                rail_ok = True
            else:
                # Unified caliber (owner ruling 2026-12-07): rail_ok = a
                # straight chord PAIR is actually deliverable -- BOTH
                # members' straight chords on the delivered endpoints clear
                # the gates (with no own-box press) AND keep the §1.1
                # separation floor.  The engine's own repair instrument,
                # NOT a measurement of whatever arcs happen to be delivered
                # (a readable lens's two arcs can sit far apart while every
                # straight chord is gate-blocked -- measuring the delivered
                # form would let the judge demand a straight line the
                # engine can never ship).
                _j = router.eidx.get((pr[1], pr[0]))
                if _j is not None and _j in routes:
                    _qa = [list(pa_r), list(pb_r)]
                    _qb_pts = routes[_j]["points"]
                    _qb = [list(_qb_pts[0]), list(_qb_pts[-1])]
                    pair_sep_px = R.min_pair_dist(
                        R.sample_polyline([[float(p[0]), float(p[1])] for p in _qa]),
                        R.sample_polyline([[float(p[0]), float(p[1])] for p in _qb]))
                    if pair_sep_px is not None \
                            and pair_sep_px >= es.LENS_PAIR_MIN_SEP - 1e-9:
                        _base_j = baseline(_j)
                        _saved_i, _saved_j = routes[i], routes[_j]
                        routes[i] = {"kind": "line", "points": _qa}
                        routes[_j] = {"kind": "line", "points": _qb}
                        try:
                            rail_ok = (
                                router._own_press(i, routes) == 0
                                and router._own_press(_j, routes) == 0
                                and G.edge_gate_check(router, i, routes, base,
                                                      G.STRAIGHTEN,
                                                      stats=router._edge_stats(i, routes))
                                and G.edge_gate_check(router, _j, routes, _base_j,
                                                      G.STRAIGHTEN,
                                                      stats=router._edge_stats(_j, routes)))
                        finally:
                            routes[i], routes[_j] = _saved_i, _saved_j
                    else:
                        rail_ok = False

        # -- delivered bulge (same caliper as the probe above) ---------------
        dbulge = None
        if kind == "arc" and r.get("ctrl") is not None:
            dratio, _dside = G.arc_bulge(r["points"], r["ctrl"])
            dbulge = {"ratio": round(dratio, 4) if dratio is not None else None,
                      "px": round((dratio or 0.0) * chord, 2)}

        # -- delivered canonical style --------------------------------------
        # Owner caliber 2026-12-02: an off-axis mutual pair is "lens" only
        # while its delivered arc reaches MIN_ABS_SAG (6px); a flatter arc
        # or a straight line on such a pair is the qualified
        # lens-offset-pair form -> "rail" (same threshold, same caliper as
        # the decision below -- classification can never say lens where the
        # decision says rail).
        if r.get("rail") or r.get("lens_form") == "offset-pair":
            dstyle = "rail"
        elif kind == "line":
            dstyle = "rail" if (mutual and not on_axis) else "line"
        elif kind == "arc":
            if mutual and not on_axis:
                dsag = (dbulge or {}).get("px")
                dstyle = ("lens" if dsag is not None
                          and dsag >= es.MIN_ABS_SAG else "rail")
            else:
                dstyle = "arc"
        else:
            dstyle = "poly"

        # -- §1.6 / §0.1 attribution (the delivery's own accounting) ---------
        # A pair whose delivered status is "frozen" had its geometry frozen
        # during delivery: a construct-template engine shipped the offset
        # pair as a template (§1.6), any other engine means the user froze
        # the edges (§0.1).  Either row ships the delivered canonical style
        # as-is and is NOT held to §1.1's separation floor.
        _template_style = None
        _user_style = None
        if mutual and _deliv_lens_status.get(tuple(sorted(pr))) == "frozen":
            if (engine or "").endswith("-construct"):
                _template_style = dstyle
            else:
                _user_style = dstyle

        facts = es.EdgeFacts(
            a=pr[0], b=pr[1],
            axis=on_axis, mutual=mutual, mutual_role=role,
            loop_member=loop_member, loop_chord=loop_chord,
            dense_hub=dense_edge,
            template_style=_template_style, user_style=_user_style,
            reference_chord=0.0, group_key=None, mirror_key=None,
            straight_ok=straight_ok, arc_ok=arc_ok,
            poly_ok=poly_ok, rail_ok=rail_ok)
        dec = es.decide(facts)

        match = (dstyle == dec.style)
        yields = list(dec.yielded)
        y8_only = bool(yields) and set(yields) <= {es.Y_FALLBACK}
        # -- delivered self-check (delivery-side facts for the registry) ---
        dst = router._edge_stats(i, routes)
        rows.append({
            "graph": tag, "edge": "%s->%s" % pr, "engine": engine,
            "delivered_kind": kind, "delivered_style": dstyle,
            "decision_style": dec.style, "decision_note": dec.note,
            "yielded": yields, "match": match, "y8_only": y8_only,
            "facts": {"axis": on_axis, "mutual": mutual, "role": role,
                      "loop_member": loop_member, "loop_chord": loop_chord,
                      "dense_hub": dense_edge,
                      "straight_ok": straight_ok, "arc_ok": arc_ok,
                      "poly_ok": poly_ok, "rail_ok": rail_ok,
                      "chord": round(chord, 1)},
            "detail": {"arc_probe": arc_probe,
                       "arc_ok_source": arc_ok_source,
                       "mutual_lens_status": (mut_status.get(tuple(sorted(pr)))
                                              if mutual else None),
                       "delivered_bulge": dbulge,
                       "delivered_stats": {
                           "press": dst[0], "min_clear": dst[1],
                           "ang": dst[2], "cross": dst[3], "msep": dst[4]},
                       "poly_kinds_seen": sorted(set(poly_kinds)),
                       "straightened_from": r.get("straightened_from"),
                       "lens_form": r.get("lens_form"),
                       "has_rail": bool(r.get("rail")),
                       "pair_sep_px": (round(pair_sep_px, 2)
                                       if pair_sep_px is not None else None),
                       "delivery_lens_status": _deliv_lens_status.get(
                           tuple(sorted(pr))) if mutual else None,
                       "attribution": ("template" if _template_style
                                       else "user" if _user_style else None)},
        })

    mism = [x for x in rows if not x["match"]]
    return {
        "tag": tag, "relpath": relpath, "engine": engine,
        "is_axis_engine": is_axis_engine, "axis_x": axis_x,
        "grade": cert.get("grade"), "gates_passed": cert.get("gates_passed"),
        "edges": rows,
        "kind_census": kind_census,
        "dense": {"hub": hub, "max_deg": dmax},
        "summary": {
            "total": len(rows),
            "match": len(rows) - len(mism),
            "mismatch": len(mism),
            "conformance": round((len(rows) - len(mism)) / len(rows), 4)
            if rows else None,
            "mismatch_yield_hist": _hist(mism),
            "non_y8_mismatches": [x["edge"] for x in mism if not x["y8_only"]],
        },
    }


def _hist(mism):
    h = {}
    for x in mism:
        key = ",".join(x["yielded"]) if x["yielded"] else "(clean)"
        h[key] = h.get(key, 0) + 1
    return h


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--outdir", default=os.path.join(
        os.environ.get("TMPDIR") or os.path.expanduser("~/AppData/Local/Temp"),
        "conformance-baseline"))
    ap.add_argument("--only", default=None,
                    help="restrict to one tag (smoke)")
    ap.add_argument("--min-match", type=int, default=None, metavar="N",
                    help="gate teeth (CI phase N): exit 1 unless every corpus "
                         "graph rendered AND the matched-edge count is >= N. "
                         "Default None = measurement only, no verdict.")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    graphs = []
    render_failures = []
    for tag, relpath, extra in CORPUS:
        if args.only and tag != args.only:
            continue
        rec, data = render(tag, relpath, extra, args.outdir)
        if data is None:
            render_failures.append(rec)
            print("[render-fail] %s rc=%s :: %s"
                  % (tag, rec["rc"], rec.get("stderr_tail", "")[:200]))
            continue
        g = analyze(tag, relpath, data, args.outdir)
        graphs.append(g)
        s = g["summary"]
        print("%-44s engine=%-16s grade=%-11s %d/%d match (%.1f%%) mism_yield=%s"
              % (tag, str(g["engine"]), str(g["grade"]), s["match"], s["total"],
                 100.0 * (s["conformance"] or 0), s["mismatch_yield_hist"]))

    total = sum(g["summary"]["total"] for g in graphs)
    match = sum(g["summary"]["match"] for g in graphs)
    mism = [x for g in graphs for x in g["edges"] if not x["match"]]
    non_y8 = [x for x in mism if not x["y8_only"]]
    overall = {
        "corpus": [{"tag": t, "relpath": p, "extra": e} for t, p, e in CORPUS],
        "graphs_measured": len(graphs),
        "render_failures": render_failures,
        "total_edges": total,
        "match": match,
        "mismatch": total - match,
        "conformance": round(match / total, 4) if total else None,
        "per_graph": {g["tag"]: g["summary"] for g in graphs},
        "mismatch_yield_hist": _hist(mism),
        "non_y8_mismatch_edges": [
            {"graph": x["graph"], "edge": x["edge"],
             "delivered": x["delivered_style"], "decision": x["decision_style"],
             "yielded": x["yielded"], "note": x["decision_note"]}
            for x in non_y8],
        "caliber": {
            "match": "delivered canonical style == Decision.style; "
                     "lens/arc and rail/line are DIFFERENT styles (no match)",
            "delivered_mapping": "line -> line, EXCEPT an off-axis mutual "
                                 "pair member delivered straight -> rail "
                                 "(qualified lens-offset-pair); arc -> arc, "
                                 "EXCEPT off-axis mutual: lens only when its "
                                 "sag >= MIN_ABS_SAG (6px), else rail; "
                                 "rail/lens_form offset-pair -> rail; "
                                 "vg/poly/lane/detour -> poly",
            "axis": "engine in routing.AXIS_ENGINES + most-populated x "
                    "column + both endpoints within 0.5px (probe_table2)",
            "feasibility": "gates.edge_gate_check(STRAIGHTEN) vs delivered "
                           "GateBaseline; off-axis mutual arcs measured on "
                           "the DELIVERABLE geometry only (the delivered "
                           "arc, or the arc Router.mutual_lens_construct "
                           "builds; the ideal ARC_KS ladder is NOT "
                           "deliverable for mutual pairs -- measured "
                           "phantom quickfix->crowding ladder 14.34px vs "
                           "3.00-3.01px deliverable), readability floor "
                           "MIN_ABS_SAG=6px (== routing.MIN_READ_SAG), "
                           "same threshold as the classification; "
                           "non-mutual arc candidates = adaptive_arc_k+"
                           "ARC_KS ladder on delivered endpoints UNION the "
                           "delivered arc itself with the sag_ok/length_ok "
                           "band; poly = Router._candidates non-line/arc "
                           "pool; rail = edgestyle.rail_paths both offsets "
                           "(axis) or straight_ok (off-axis fallback); "
                           "band = edgestyle.sag_ok/length_ok with "
                           "gates.arc_bulge",
            "y8": "mismatch counts Y8-only iff yielded == [honest-fallback]; "
                  "empty yield list or any other code = non-Y8 divergence",
        },
    }

    jpath = os.path.join(args.outdir, "conformance_baseline.json")
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump({"overall": overall, "graphs": graphs}, f,
                  ensure_ascii=False, indent=1)

    mpath = os.path.join(args.outdir, "conformance_baseline.md")
    with open(mpath, "w", encoding="utf-8") as f:
        f.write("# §21 conformance baseline (delivered vs edgestyle.decide)\n\n")
        f.write("engine main = %s; script = scripts/conformance_baseline.py\n\n"
                % subprocess.run(
                    [PY, "-m", "stdraw", "--version"], cwd=REPO,
                    capture_output=True, text=True,
                    encoding="utf-8", errors="replace").stdout.strip() or "n/a")
        f.write("## Per-graph conformance\n\n")
        f.write("| graph | engine | grade | edges | match | conformance | mismatch yield hist |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for g in graphs:
            s = g["summary"]
            f.write("| %s | %s | %s | %d | %d | %.1f%% | %s |\n"
                    % (g["tag"], g["engine"], g["grade"], s["total"],
                       s["match"], 100.0 * (s["conformance"] or 0),
                       json.dumps(s["mismatch_yield_hist"], ensure_ascii=False)))
        f.write("\n**Overall: %d/%d = %.2f%%** (render failures: %d, excluded "
                "from the denominator, listed in the JSON)\n\n"
                % (match, total, 100.0 * overall["conformance"],
                   len(render_failures)))
        f.write("## Per-edge table\n\n")
        f.write("| graph | edge | delivered | decision | yield | match | note |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for g in graphs:
            for x in g["edges"]:
                f.write("| %s | %s | %s | %s | %s | %s | %s |\n"
                        % (x["graph"], x["edge"], x["delivered_style"],
                           x["decision_style"],
                           ",".join(x["yielded"]) or "(clean)",
                           "Y" if x["match"] else "N", x["decision_note"]))
        f.write("\n## Non-Y8 mismatch edges (divergence the owner must see)\n\n")
        if not non_y8:
            f.write("(none)\n")
        for x in non_y8:
            f.write("- %s %s: delivered=%s decision=%s yield=%s note=%s\n"
                    % (x["graph"], x["edge"], x["delivered_style"],
                       x["decision_style"], x["yielded"], x["decision_note"]))
        f.write("\n## Mismatch yield histogram\n\n")
        f.write("```\n%s\n```\n" % json.dumps(overall["mismatch_yield_hist"],
                                               ensure_ascii=False, indent=1))

    print("\nOVERALL: %d/%d edges match = %.2f%% ; non-Y8 mismatches = %d"
          % (match, total, 100.0 * overall["conformance"], len(non_y8)))
    print("wrote", jpath)
    print("wrote", mpath)

    if args.min_match is not None:
        # The CI judgment (phase N): the measurement above is only the
        # instrument; this floor is the teeth.  A render failure shrinks the
        # denominator silently, so it fails the gate on its own -- the floor
        # must be earned over the FULL corpus.
        if render_failures:
            print("CONFORMANCE GATE FAIL: %d corpus graph(s) failed to render"
                  % len(render_failures))
            return 1
        if match < args.min_match:
            print("CONFORMANCE GATE FAIL: %d/%d match < floor %d"
                  % (match, total, args.min_match))
            return 1
        print("CONFORMANCE GATE PASS: %d/%d match >= floor %d over the full "
              "corpus (%d graphs)" % (match, total, args.min_match, len(graphs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
