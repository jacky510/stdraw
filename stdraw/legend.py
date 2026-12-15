# -*- coding: utf-8 -*-
"""Corner polarity legend -- the two-entry key that replaced the per-loop pills.

The two entries name the two edge polarities (the positive link and the
negative link), because that is what the two inks encode (ADR-0005); they do
not name loop families -- a drawing carries no per-loop numbering.

Single source for four consumers: the layout pipeline (the rect is computed
once here and shipped in layout.json under ``annotations.legend``), the static
export (draws the shipped rect verbatim), the interactive layer (its JS port
re-places the same rect after a drag) and the two verification channels
(check.py geometry report + metrics certificate), which re-read the shipped
rect and re-test it against the delivered boxes and lines -- never recompute
it from a different model.

Contract (owner-frozen):

* exactly two entries, no explanatory phrases, no icon metaphors: the two
  entries name the two edge polarities -- the positive link (+) and the
  negative link (-) -- because that is what the two inks actually encode
  (ADR-0005: an ink is keyed to the edge's own sign, not to a loop family);
  the drawing carries no per-loop numbering, so a loop's type is read from
  its loop arcs and the number of negative edges it contains;
* the line sample is 22px long, 2.6px thick and carries the main-edge
  arrowhead; its ink is the theme's ``loop_r`` / ``loop_b`` token -- a
  historical alias pair whose hexes are identical to ``edge_pos`` /
  ``edge_neg``, i.e. the very inks the signed edges are drawn in, so the key
  describes the drawing it sits on;
* the wording follows the figure: a drawing whose visible text contains CJK
  gets the Chinese names, everything else the English ones.  There is no
  language flag in the DSL and none is added here -- ``has_cjk`` uses the
  same CJK class the repo language gate (tests/check_language_policy.py)
  enforces, and tests/test_legend.py pins the two definitions together;
* the rect sits in a canvas corner (candidates tried in the fixed order
  TL, TR, BL, BR), keeps >= ``EDGE_INSET`` from the canvas edges, and holds
  zero overlap plus >= ``CLEAR_GAP`` of clearance against every card, every
  delivered line and every other annotation.  When no corner qualifies the
  largest-clearance corner is used and its measured clearance is recorded --
  the certificate gate then reports the truth instead of hiding it.

All widths come from the frozen calibration table (``rendered_ink_extent``),
never from a live font read: the delivered bytes must not depend on which
fonts the generating machine happens to have.
"""
import math

from .textmetrics import rendered_ink_extent

# ── geometry ──
LEGEND_FS = 11.0          # legend text size (px) -- the annotation-layer size
SWATCH_LEN = 22.0         # line-sample length (px)
SWATCH_W = 2.6            # line-sample stroke width (px)
SWATCH_TEXT_GAP = 6.0     # sample end -> text ink start
ENTRY_GAP = 16.0          # first text block -> second sample
EDGE_INSET = 12.0         # the rect keeps >= this from the viewBox edges
CLEAR_GAP = 8.0           # required clearance against cards / lines / annotations
LEGEND_H = 18.0           # rect height (one text line box + hair)
CORNERS = ("tl", "tr", "bl", "br")

# ── wording ──
# The Chinese names are spelled with \u escapes on purpose: stdraw/*.py is the
# EN face of the repo and the language gate forbids literal CJK in code (the
# same pattern stdraw/aesthetic_score.py uses for its Chinese shape names).
# The wording states what the two inks actually encode (ADR-0005): each edge
# is inked by its own sign, + or -, so the two entries name the positive and
# the negative link.  They deliberately do NOT name a loop family: a drawing
# carries no per-loop numbering, and the same colour appears on edges of
# different loop types, so a loop's type is read from its loop arcs and the
# number of negative edges it contains.
LEGEND_TEXT = {
    "zh": ("\u6b63\u5411\u56e0\u679c\uff08+\uff09",
           "\u8d1f\u5411\u56e0\u679c\uff08\u2212\uff09"),
    "en": ("Positive link (+)", "Negative link (−)"),
}
# Entry kinds parallel to the LEGEND_TEXT entries.  The R / B ids are the
# historical loop-family labels; they are kept only as the structural
# selector that picks which theme ink each entry's line sample is drawn in
# (R -> the '+' ink, B -> the '-' ink), not as a claim that the colour means
# a loop type.
LEGEND_KINDS = ("R", "B")

# The repo language gate's CJK class (tests/check_language_policy.py):
# CJK punctuation, CJK ideographs, fullwidth forms.  Kept as code-point ranges
# so this EN-face module stays free of literal CJK.
CJK_RANGES = ((0x3000, 0x303F), (0x4E00, 0x9FFF), (0xFF01, 0xFF5E))


# ═══════════════════════════ language ═══════════════════════════

def has_cjk(text):
    """True when the string carries a character of the repo's CJK class."""
    for ch in str(text or ""):
        o = ord(ch)
        for lo, hi in CJK_RANGES:
            if lo <= o <= hi:
                return True
    return False


def figure_lang(texts):
    """'zh' when the drawing's visible text carries CJK, else 'en'.

    ``texts`` = the drawn strings (node labels / values).  The figure's own
    content decides -- exactly how the repo already splits its classic
    corpus (Chinese labels) from the English demo source.
    """
    for t in texts or ():
        if has_cjk(t):
            return "zh"
    return "en"


def legend_texts(lang):
    return LEGEND_TEXT.get(lang) or LEGEND_TEXT["en"]


# ═══════════════════════════ geometry ═══════════════════════════

def _entry_width(text):
    """(width, ink_left, ink_right) of one name at the legend font size."""
    tl, tr = rendered_ink_extent([(text, False)], LEGEND_FS)
    return (SWATCH_LEN + SWATCH_TEXT_GAP + (tr - tl)), tl, tr


def legend_size(lang):
    """(w, h) of the legend rect -- frozen-table widths, font-independent."""
    texts = legend_texts(lang)
    w = 0.0
    for i, t in enumerate(texts):
        ew, _tl, _tr = _entry_width(t)
        if i:
            w += ENTRY_GAP
        w += ew
    return int(math.ceil(w)), int(LEGEND_H)


def entry_layout(lang):
    """[(kind, text, sample_x0, sample_x1, text_anchor_x)] in rect coordinates."""
    out = []
    x = 0.0
    for i, (kind, t) in enumerate(zip(LEGEND_KINDS, legend_texts(lang))):
        if i:
            x += ENTRY_GAP
        ew, tl, _tr = _entry_width(t)
        sx0 = x
        sx1 = x + SWATCH_LEN
        out.append((kind, t, sx0, sx1, sx1 + SWATCH_TEXT_GAP - tl))
        x += ew
    return out


def corner_xy(corner, w, h, W, H):
    """Top-left of the legend rect anchored at that canvas corner."""
    if corner == "tl":
        return EDGE_INSET, EDGE_INSET
    if corner == "tr":
        return W - EDGE_INSET - w, EDGE_INSET
    if corner == "bl":
        return EDGE_INSET, H - EDGE_INSET - h
    return W - EDGE_INSET - w, H - EDGE_INSET - h


def _rect_rect_dist(a, b):
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    return math.hypot(dx, dy)


def _point_seg_dist(px, py, x1, y1, x2, y2):
    vx, vy = x2 - x1, y2 - y1
    L2 = vx * vx + vy * vy
    if L2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * vx + (py - y1) * vy) / L2
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (x1 + vx * t), py - (y1 + vy * t))


def _point_rect_dist(px, py, r):
    dx = max(r[0] - px, 0.0, px - r[2])
    dy = max(r[1] - py, 0.0, py - r[3])
    return math.hypot(dx, dy)


def _seg_hits_rect(x1, y1, x2, y2, r):
    """True when the closed segment touches or crosses the closed rect.

    Liang-Barsky parametric clipping: keep the sub-interval of t inside each
    of the four half-planes (x >= x0, x <= x1, y >= y0, y <= y1); an empty
    interval means the two shapes are disjoint.  This is the case the
    endpoint/corner minima below cannot see: a segment crossing the rect
    leaves on the side opposite its entry, so both endpoints are outside and
    every corner is farther than 0 from the segment, yet the ink runs through
    the rect.  Reporting that positive gap would let the clearance gate pass
    a legend a delivered line runs straight through.
    """
    dx, dy = x2 - x1, y2 - y1
    lo, hi = 0.0, 1.0
    for p, q in ((-dx, x1 - r[0]), (dx, r[2] - x1),
                 (-dy, y1 - r[1]), (dy, r[3] - y1)):
        if p == 0.0:
            if q < 0.0:
                return False        # parallel to this side and outside it
            continue
        t = q / p
        if p < 0.0:
            lo = max(lo, t)
        else:
            hi = min(hi, t)
        if lo > hi:
            return False
    return True


def _seg_rect_dist(x1, y1, x2, y2, r):
    """Exact distance between a segment and an axis-aligned rect (0 = touch)."""
    # a crossing touches the rect exactly like an endpoint inside it does
    if _seg_hits_rect(x1, y1, x2, y2, r):
        return 0.0
    # both concrete shapes are convex and now disjoint: the minimum is
    # attained at a vertex of one against an edge of the other
    d = min(_point_rect_dist(x1, y1, r), _point_rect_dist(x2, y2, r))
    for cx, cy in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])):
        d = min(d, _point_seg_dist(cx, cy, x1, y1, x2, y2))
    return d


def measure(nodes, polys, rec, card_h, W, H, others=None):
    """Minimum distance from the legend rect to anything it must not touch.

    Returns (min_gap, inside, problems).  ``nodes`` = {id: {x, y, w}} card
    centres; ``polys`` = one delivered point list per edge; ``others`` =
    additional annotation rects (x0, y0, x1, y1).
    """
    r = (float(rec["x"]), float(rec["y"]),
         float(rec["x"]) + float(rec["w"]), float(rec["y"]) + float(rec["h"]))
    problems = []
    inside = (r[0] >= EDGE_INSET - 1e-9 and r[1] >= EDGE_INSET - 1e-9 and
              r[2] <= W - EDGE_INSET + 1e-9 and r[3] <= H - EDGE_INSET + 1e-9)
    if not inside:
        problems.append("outside the canvas inset")
    gap = None
    for v, p in (nodes or {}).items():
        c = (float(p["x"]) - float(p["w"]) / 2.0, float(p["y"]) - card_h / 2.0,
             float(p["x"]) + float(p["w"]) / 2.0, float(p["y"]) + card_h / 2.0)
        d = _rect_rect_dist(r, c)
        gap = d if gap is None else min(gap, d)
    for poly in polys or []:
        for (x1, y1), (x2, y2) in zip(poly[:-1], poly[1:]):
            d = _seg_rect_dist(float(x1), float(y1), float(x2), float(y2), r)
            gap = d if gap is None else min(gap, d)
    for o in others or []:
        d = _rect_rect_dist(r, tuple(float(c) for c in o))
        gap = d if gap is None else min(gap, d)
    return (float("inf") if gap is None else gap), inside, problems


def legend_clear(nodes, polys, rec, card_h, W, H, others=None):
    """Independent re-verification of a shipped legend rect.

    The certificate gate and the geometry report both call THIS -- the shipped
    coordinates are re-read, never recomputed from a different model.
    Returns (ok, problems, measured min gap rounded to 0.1px).
    """
    if not rec:
        return True, [], None
    gap, inside, problems = measure(nodes, polys, rec, card_h, W, H, others)
    if gap < CLEAR_GAP - 1e-9:
        problems.append("clearance %.1fpx < %gpx" % (gap, CLEAR_GAP))
    mg = None if gap == float("inf") else round(gap, 1)
    return (not problems), problems, mg


def place_legend(nodes, polys, card_h, W, H, lang, others=None):
    """Pick the legend corner; returns the shipped record.

    Corners are tried in the fixed order TL, TR, BL, BR; the first one with
    zero overlap and >= CLEAR_GAP clearance wins.  When none qualifies the
    corner with the largest measured clearance is used (its measured gap is
    kept on the record, so the certificate can report it honestly).
    """
    lw, lh = legend_size(lang)
    best = None
    for corner in CORNERS:
        x, y = corner_xy(corner, lw, lh, W, H)
        rec = {"corner": corner, "x": int(round(x)), "y": int(round(y)),
               "w": lw, "h": lh, "lang": lang}
        ok, problems, mg = legend_clear(nodes, polys, rec, card_h, W, H, others)
        rec["min_gap"] = mg
        if ok:
            return rec
        if best is None or (mg is not None and (best.get("min_gap") is None or
                                                mg > best["min_gap"])):
            best = rec
    return best if best is not None else {
        "corner": "tl", "x": int(EDGE_INSET), "y": int(EDGE_INSET),
        "w": lw, "h": lh, "lang": lang, "min_gap": None}


# ═══════════════════════════ drawing ═══════════════════════════

def legend_svg(rec, T):
    """Static-export SVG for the corner legend (one group, drawn last)."""
    import html as _html
    w, h = rec["w"], rec["h"]
    lang = rec.get("lang") or "en"
    cy = h / 2.0
    out = [f'<g id="stdraw-legend" class="stdraw-legend"'
           f' transform="translate({rec["x"]} {rec["y"]})"'
           f' pointer-events="none">',
           f'<rect x="0" y="0" width="{w}" height="{h}" rx="6"'
           f' fill="{T["card_fill"]}" fill-opacity="0.92"/>']
    for kind, text, sx0, sx1, tx in entry_layout(lang):
        ink = T["loop_r"] if kind == "R" else T["loop_b"]
        out.append(f'<path d="M {sx0:.1f} {cy:.1f} L {sx1:.1f} {cy:.1f}"'
                   f' fill="none" stroke="{ink}" stroke-width="{SWATCH_W:g}"/>')
        # the main-edge arrowhead shape at the sample's MIDPOINT (owner rule
        # 2026-12-06: arrows sit on the segment midpoint, direction by
        # heading; the legend sample reads the same convention as the edges)
        _smx = (sx0 + sx1) / 2.0
        out.append(f'<path d="M 0 0 L -7 -3 L -7 3 Z" fill="{ink}"'
                   f' transform="translate({_smx:.1f} {cy:.1f})"/>')
        out.append(f'<text x="{tx:.1f}" y="{cy:.1f}" text-anchor="start"'
                   f' dominant-baseline="middle" font-size="{LEGEND_FS:g}"'
                   f' fill="{ink}">{_html.escape(text)}</text>')
    out.append('</g>')
    return "".join(out)
