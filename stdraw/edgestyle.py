"""Joint anchor-and-line-style decision table (docs/edge-placement-rules-v1.md §21).

One decision = (anchor pair, line style) together: an arc needs a golden-point
slot for its bulge, a straight line wants the midpoint, so the two cannot be
decided apart.  This module is the pure decision layer: it takes the facts the
router/layout already knows about an edge and returns the style plus the names
of every rule that had to yield, so the certificate can record them.

The table is the single source of truth; anything not in it must not change a
line's shape.  Row numbers below match §21 of the rules document.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

# ── constants (table §P1/§P3; every number has a measured basis) ────────────
RAIL_SEP_MIN = 6.0            # axis mutual pair: two parallel lines, centre gap
MIN_REL_SAG = 0.10            # any voluntary arc must bow >= 10% of its chord
                              # (REVERTED 2026-12-09: an overnight 6% floor --
                              # aligning with the 4 delivered 6.8-8.7% arcs --
                              # changed veto/verdict decisions and REGRESSED
                              # 1.0.0 re-deliveries: burnout uncertified-3,
                              # pe certified_b-1.  The table is load-bearing;
                              # conformance divergences are disclosed taste
                              # overrides, not engine defects.)
MAX_REL_SAG = 0.60            # above this an arc reads as a circle -> polyline
MIN_ABS_SAG = 6.0             # ... and it must clear 6px in absolute terms
LEN_BUDGET_VOLUNTARY = 2.0    # arc length / chord, voluntary arc
LEN_BUDGET_FORCED = 3.5       # forced arc (measured max on the golden set: 2.90)
POLY_BUDGET_VOLUNTARY = 2.5
POLY_BUDGET_FORCED = 4.0
LENS_MIN_REL_SAG = 0.15       # mutual-pair lens contract (gates.LENS_BULGE_MIN)
LENS_PAIR_MIN_SEP = 12.0

SLOT_SEP_MIN = 10.0
DENSE_SLOT_SEP_MIN = 6.0
FROZEN_SEP_MIN = 8.0
ANCHOR_MIN_DEG = 20.0
DENSE_ANCHOR_MIN_DEG = 12.0
DENSE_MIN_DEG = 10

# ── yield codes (table §4) ──────────────────────────────────────────────────
Y_AXIS = "axis-yielded"
Y_MIRROR = "mirror-broken"
Y_GROUP = "group-yielded"
Y_SPILL = "spilled"
Y_TEMPLATE = "template-yielded"
Y_FALLBACK = "honest-fallback"
LENS_OFFSET_PAIR = "lens-offset-pair"

# Deterministic preference when several shapes are feasible for a whole group.
# LINE first (table T), then the two mutual-pair shapes, whose preconditions
# keep them out of ordinary groups anyway.
_PREFERENCE = ("line", "arc", "poly", "rail", "lens")

LINE = "line"
ARC = "arc"
POLY = "poly"
RAIL = "rail"
LENS = "lens"


@dataclass(frozen=True)
class EdgeFacts:
    """Everything the table needs to know about one edge."""

    a: str
    b: str
    axis: bool = False           # §0.5: given by the LAYOUT, never by anchors
    mutual: bool = False         # a<->b both directions exist
    mutual_role: str = ""        # "first" | "second": which half of the pair this
                                 # edge is (ordered by edge id); the axis-break
                                 # branch needs it, otherwise both halves would
                                 # claim the single centre line and overlap
    loop_member: bool = False
    loop_chord: bool = False     # skips >= 1 node inside a declared loop
    dense_hub: bool = False
    template_style: str | None = None   # §1.6 template geometry, when it ships
    user_style: str | None = None       # §0.1 explicit user/CLI style
    reference_chord: float = 0.0        # face-midpoint distance (I2 uses this)
    group_key: tuple | None = None      # same box + same exit side (I2)
    mirror_key: tuple | None = None     # mirror partner (I1)

    # feasibility of the three shapes, already filtered through the H gates
    straight_ok: bool = False
    arc_ok: bool = False
    poly_ok: bool = False
    rail_ok: bool = False


@dataclass
class Decision:
    style: str
    yielded: list[str] = field(default_factory=list)
    note: str = ""

    def as_tuple(self):
        return self.style, tuple(self.yielded)


def _ok(style: str, facts: EdgeFacts) -> bool:
    """Geometric feasibility AND the semantic precondition of the style.

    RAIL and LENS are not generic shapes: a rail exists only for an axis
    mutual pair (§1.2) and a lens only for an off-axis mutual pair (§1.1).
    Without the precondition the consistency passes could "unify" two ordinary
    edges into a rail, which is exactly the kind of implicit rule this table
    is meant to delete.
    """
    if style == LINE:
        return facts.straight_ok
    if style == ARC:
        return facts.arc_ok
    if style == POLY:
        return facts.poly_ok
    if style == RAIL:
        # rail = the axis form of a mutual pair (§1.2) OR the qualified
        # off-axis fallback (§1.1, owner ruling 2026-12-02) when no
        # readable lens is deliverable; the caller encodes which branch
        # produced the facts.
        return bool(facts.mutual and facts.rail_ok)
    if style == LENS:
        return bool(facts.mutual and not facts.axis and facts.arc_ok)
    return True


def decide(facts: EdgeFacts) -> Decision:
    """Apply §21 rows in order to ONE edge (pre-consistency).

    Rows are disjoint and ordered; the first row whose condition holds wins.
    Consistency (I1/I2) is applied afterwards by ``apply_consistency`` because
    it is a group property, not an edge property.
    """

    # §0.1 user authority — it may override a style, never the hard gates
    if facts.user_style:
        if _ok(facts.user_style, facts):
            return Decision(facts.user_style, note="user")
        return Decision(_fallback(facts), [Y_FALLBACK], note="user-style-infeasible")

    # §1.1 mutual pair off the axis -> lens while a DELIVERABLE arc reaches
    # the readable floor (arc_ok must be measured with the delivery's own
    # instruments, never with the ideal candidate ladder).  When no readable
    # lens is deliverable the parallel straight pair (lens-offset-pair) is a
    # QUALIFIED form (owner ruling 2026-12-02), not a degradation: rail, no
    # Y8.  This is a fallback only -- when the lens is feasible it is still
    # judged lens.
    #
    # REVERTED 2026-12-09: an overnight attempt to make RAIL preferred here
    # (owner taste rulings beer/fc/hm: straight parallels legal and
    # preferred) was REVERTED after the 1.0.0 re-delivery regressed two
    # graphs (burnout lens->rail produced a NEW crossing -> uncertified 3;
    # pe gained a crossing -> certified_b 1).  The owner taste is already
    # expressed through per-export user styles (§0.1), which is why the
    # accepted corpus delivers rails wherever the owner drew them; the
    # table-prescribed lens stays the no-user-style default.  The
    # conformance pair_form divergences are disclosed taste overrides, not
    # engine defects.  See conformance-final-2026-12-09-revised.json for
    # the measured regression evidence.
    if facts.mutual and not facts.axis:
        if facts.arc_ok:
            return Decision(LENS, note="mutual-pair lens")
        if facts.rail_ok:
            return Decision(RAIL, [LENS_OFFSET_PAIR],
                            note="mutual rail (no deliverable readable lens)")
        # no lens, no rail: fall through to the forced-bend ladder below

    # §1.2 axis mutual pair -> rail; never an arc on the axis
    if facts.mutual and facts.axis:
        if facts.rail_ok:
            return Decision(RAIL, [LENS_OFFSET_PAIR], note="axis rail")
        # No rail: one half keeps the centre line, the other one must leave it.
        # Without the role split both halves would return LINE and overlap (H3).
        if facts.mutual_role == "second":
            if facts.arc_ok:
                return Decision(ARC, [Y_AXIS, Y_MIRROR], note="axis rail infeasible, off-axis half")
            return Decision(_fallback(facts), [Y_AXIS, Y_MIRROR, Y_FALLBACK],
                            note="axis rail infeasible, off-axis half has no arc")
        if facts.straight_ok:
            return Decision(LINE, [Y_AXIS], note="axis rail infeasible, axis half")
        return Decision(_fallback(facts), [Y_AXIS, Y_MIRROR, Y_FALLBACK],
                        note="axis rail infeasible, axis half has no straight")

    # §1.3 axis single edge -> straight, never an arc
    if facts.axis and not facts.mutual:
        if facts.straight_ok:
            return Decision(LINE, note="axis")
        if facts.poly_ok:
            return Decision(POLY, [Y_AXIS], note="axis straight infeasible -> poly")
        return Decision(_fallback(facts), [Y_AXIS, Y_FALLBACK], note="axis blind")

    # §1.6 template geometry ships as-is unless §1.2/§1.3/H already decided
    if facts.template_style and _ok(facts.template_style, facts):
        return Decision(facts.template_style, note="template")

    # §1.5 dense hub spoke with a feasible straight slot
    if facts.dense_hub and facts.straight_ok:
        return Decision(LINE, note="dense hub spoke")

    # §1.4 forced bend: no straight chord clears H1-H4
    if not facts.straight_ok:
        if facts.arc_ok:
            return Decision(ARC, note="forced bend")
        if facts.poly_ok:
            return Decision(POLY, note="forced detour")
        return Decision(_fallback(facts), [Y_FALLBACK], note="no feasible shape")

    # §3.1 loop chord: STRAIGHT first (owner ruling 2026-12-02, same
    # direction as row 3.0; the 2026-11-25 "voluntary arc" default for
    # chords is repealed, together with the "sag/chord >= 10%" band that
    # only existed to size that default arc).  When the straight chord
    # fails the hard gates the §1.4 forced-bend ladder above already
    # yields arc -> poly -> honest fallback, so no arc branch lives here.
    if facts.loop_chord and facts.straight_ok:
        return Decision(LINE, note="loop chord straight")

    # §F default
    return Decision(LINE, note="default")


def _fallback(facts: EdgeFacts) -> str:
    """Last resort, deterministic: straight > arc > poly."""
    for style in (LINE, ARC, POLY):
        if _ok(style, facts):
            return style
    return LINE


def sag_ok(sag: float, chord: float, *, forced: bool) -> bool:
    """§3.3 curvature band: voluntary arcs obey both the relative band and the
    absolute floor; forced arcs are exempt from the upper bound only."""
    if chord <= 0:
        return False
    rel = sag / chord
    if sag < MIN_ABS_SAG or rel < MIN_REL_SAG:
        return False
    if not forced and rel > MAX_REL_SAG:
        return False
    return True


def length_ok(length: float, chord: float, *, style: str, forced: bool) -> bool:
    """§3.4 length budget, doubled for forced shapes (measured max 2.90)."""
    if chord <= 0:
        return False
    ratio = length / chord
    if style == ARC:
        return ratio <= (LEN_BUDGET_FORCED if forced else LEN_BUDGET_VOLUNTARY)
    if style == POLY:
        return ratio <= (POLY_BUDGET_FORCED if forced else POLY_BUDGET_VOLUNTARY)
    return True


def apply_consistency(decisions: Mapping[int, Decision],
                      facts: Mapping[int, EdgeFacts]) -> dict[int, Decision]:
    """§P2: mirror (I1) and same-box group (I2) consistency.

    A group yields to a member that a P1 row fixed (axis / forced / template),
    and records ``group-yielded`` / ``mirror-broken`` on the members it had to
    leave alone.  Both passes are deterministic (sorted keys).
    """
    out = {i: Decision(d.style, list(d.yielded), d.note) for i, d in decisions.items()}

    # I1 mirror: both members must share a style, or the pair is broken
    seen = set()
    for i in sorted(out):
        key = facts[i].mirror_key
        if key is None or key in seen:
            continue
        partners = [j for j in sorted(out) if facts[j].mirror_key == key]
        seen.add(key)
        styles = {out[j].style for j in partners}
        if len(styles) == 1:
            continue
        # prefer a style every partner can deliver; else keep the P1 decision
        common = [s for s in _PREFERENCE
                  if all(_ok(s, facts[j]) for j in partners)]
        if common:
            for j in partners:
                out[j] = Decision(common[0], out[j].yielded + [Y_MIRROR],
                                  "mirror-unified")
        else:
            for j in partners:
                if Y_MIRROR not in out[j].yielded:
                    out[j].yielded.append(Y_MIRROR)

    # I2 group: same box + same exit side + similar reference chord
    groups: dict[tuple, list[int]] = {}
    for i in sorted(out):
        key = facts[i].group_key
        if key is None:
            continue
        groups.setdefault(key, []).append(i)
    for key in sorted(groups):
        members = groups[key]
        if len(members) < 2:
            continue
        chords = [facts[i].reference_chord for i in members]
        if max(chords) - min(chords) > 0.20 * max(max(chords), 1e-9):
            continue                      # not similar enough to be a group
        if any(facts[i].mutual for i in members):
            continue                      # lens/rail members are never grouped
        styles = {out[i].style for i in members}
        if len(styles) == 1:
            continue
        common = [s for s in (LINE, ARC, POLY)
                  if all(_ok(s, facts[i]) for i in members)]
        if common:
            for i in members:
                if out[i].style != common[0]:
                    out[i] = Decision(common[0], out[i].yielded + [Y_GROUP],
                                      "group-unified")
        else:
            for i in members:
                if Y_GROUP not in out[i].yielded:
                    out[i].yielded.append(Y_GROUP)
    return out

def rail_paths(pts, sep: float = RAIL_SEP_MIN):
    """Two parallel polylines offset +-sep/2 from a straight chord (§1.2).

    The rail is the axis form of a mutual pair: the axis itself stays straight
    and the two directions ride either side of it, so the figure keeps its
    mirror even though two lines occupy the same corridor.  The caller keeps
    the centre line as the edge's canonical route (metrics and gates then see
    a straight line, which is what a rail is) and carries these two polylines
    for the renderer.
    """
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    d = math.hypot(x2 - x1, y2 - y1) or 1.0
    nx, ny = -(y2 - y1) / d, (x2 - x1) / d
    half = sep / 2.0
    left = [[p[0] + nx * half, p[1] + ny * half] for p in pts]
    right = [[p[0] - nx * half, p[1] - ny * half] for p in pts]
    return left, right


def is_axis_pair(node_a, node_b, tol: float = 0.5) -> bool:
    """Are two boxes stacked on one vertical axis (§1.2 proxy)?

    ``node_a`` / ``node_b`` are (x, y, w, h) rects in delivery coordinates.
    The axis is given by the layout: two boxes whose centres share an x are
    the figure's spine, and a mutual pair living there must be drawn as a
    rail -- never as a lens (which would bend the spine).
    """
    ca = node_a[0] + node_a[2] / 2.0
    cb = node_b[0] + node_b[2] / 2.0
    return abs(ca - cb) <= tol
