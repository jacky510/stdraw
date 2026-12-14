"""Row-by-row tests for the joint anchor+style table (§21 of the rules doc).

Each test names the row it covers, so a table edit that is not mirrored in the
code (or vice versa) fails here first.
"""

from stdraw import edgestyle as es
from stdraw.edgestyle import EdgeFacts


def facts(**kw):
    base = dict(a="a", b="b", straight_ok=True, arc_ok=True, poly_ok=True,
                rail_ok=True, reference_chord=100.0)
    base.update(kw)
    return EdgeFacts(**base)


# ── §0.1 user authority ────────────────────────────────────────────────────
def test_user_style_wins_when_feasible():
    d = es.decide(facts(user_style=es.ARC))
    assert d.style == es.ARC and d.note == "user"


def test_user_style_infeasible_is_recorded_not_silently_swapped():
    d = es.decide(facts(user_style=es.ARC, arc_ok=False))
    assert d.style == es.LINE
    assert es.Y_FALLBACK in d.yielded


# ── §1.1 unified caliber (owner ruling 2026-12-07): straight first, lens ───
# only when no straight line is reachable; sub-readable nominal arcs abolished.
def test_mutual_pair_off_axis_straight_first_when_both_reachable():
    # Both a straight pair and a readable lens are reachable: the unified
    # caliber delivers STRAIGHT (the 2026-12-02 lens-first preference is
    # superseded -- truly straight or truly bent, no middle state).
    d = es.decide(facts(mutual=True, axis=False))
    assert d.style == es.RAIL
    assert es.LENS_OFFSET_PAIR in d.yielded
    assert es.Y_FALLBACK not in d.yielded


def test_mutual_pair_lens_only_without_a_reachable_straight():
    # Straight unreachable, readable lens deliverable: lens is allowed and
    # stays a qualified form (no Y8).
    d = es.decide(facts(mutual=True, axis=False, rail_ok=False,
                        straight_ok=False))
    assert d.style == es.LENS


def test_lens_requires_arcs():
    d = es.decide(facts(mutual=True, axis=False, arc_ok=False))
    assert d.style != es.LENS


def test_mutual_pair_without_readable_lens_falls_back_to_a_qualified_rail():
    # lens-offset-pair is a QUALIFIED form: no Y8, not a degradation.
    d = es.decide(facts(mutual=True, axis=False, arc_ok=False))
    assert d.style == es.RAIL
    assert es.LENS_OFFSET_PAIR in d.yielded
    assert es.Y_FALLBACK not in d.yielded


def test_mutual_pair_without_lens_nor_rail_falls_to_the_forced_ladder():
    d = es.decide(facts(mutual=True, axis=False, arc_ok=False, rail_ok=False,
                        straight_ok=False))
    assert d.style != es.LENS and d.style != es.RAIL


# ── §1.2 axis mutual pair: rail, never an arc ─────────────────────────────
def test_axis_mutual_pair_is_a_rail_and_never_an_arc():
    d = es.decide(facts(mutual=True, axis=True))
    assert d.style == es.RAIL
    assert es.LENS_OFFSET_PAIR in d.yielded
    assert d.style != es.ARC


def test_axis_mutual_pair_without_rail_keeps_one_half_on_the_axis():
    d = es.decide(facts(mutual=True, axis=True, rail_ok=False, mutual_role="first"))
    assert d.style == es.LINE
    assert es.Y_AXIS in d.yielded


def test_axis_mutual_pair_without_rail_sends_the_other_half_off_axis():
    d = es.decide(facts(mutual=True, axis=True, rail_ok=False, mutual_role="second"))
    assert d.style == es.ARC
    assert es.Y_AXIS in d.yielded and es.Y_MIRROR in d.yielded


def test_the_two_halves_never_both_claim_the_centre_line():
    first = es.decide(facts(mutual=True, axis=True, rail_ok=False, mutual_role="first"))
    second = es.decide(facts(mutual=True, axis=True, rail_ok=False, mutual_role="second"))
    assert {first.style, second.style} != {es.LINE}


# ── §1.3 axis single edge ──────────────────────────────────────────────────
def test_axis_single_edge_is_straight():
    d = es.decide(facts(axis=True))
    assert d.style == es.LINE


def test_axis_edge_never_becomes_an_arc_even_when_straight_is_blocked():
    d = es.decide(facts(axis=True, straight_ok=False))
    assert d.style == es.POLY
    assert es.Y_AXIS in d.yielded


# ── §1.6 template ──────────────────────────────────────────────────────────
def test_template_geometry_ships_when_feasible():
    d = es.decide(facts(template_style=es.ARC))
    assert d.style == es.ARC and d.note == "template"


def test_template_yields_to_axis():
    d = es.decide(facts(axis=True, template_style=es.ARC))
    assert d.style == es.LINE


# ── §1.5 dense hub ─────────────────────────────────────────────────────────
def test_dense_hub_spoke_is_straight():
    d = es.decide(facts(dense_hub=True))
    assert d.style == es.LINE


def test_dense_hub_spoke_turns_into_an_arc_when_no_straight_slot_exists():
    d = es.decide(facts(dense_hub=True, straight_ok=False))
    assert d.style == es.ARC


# ── §1.4 forced bend ───────────────────────────────────────────────────────
def test_forced_bend_is_an_arc():
    d = es.decide(facts(straight_ok=False))
    assert d.style == es.ARC


def test_forced_bend_falls_to_a_detour_then_to_an_honest_fallback():
    assert es.decide(facts(straight_ok=False, poly_ok=True, arc_ok=False)).style == es.POLY
    d = es.decide(facts(straight_ok=False, poly_ok=False, arc_ok=False))
    assert d.style == es.LINE and es.Y_FALLBACK in d.yielded


# ── §3.1 loop chord / §F default ───────────────────────────────────────────
def test_loop_chord_is_straight():
    # owner ruling 2026-12-02: chords deliver the straight chord; the
    # 2026-11-25 "voluntary arc" default is repealed.
    d = es.decide(facts(loop_chord=True))
    assert d.style == es.LINE
    assert d.note == "loop chord straight"


def test_loop_chord_with_blocked_straight_falls_to_the_forced_arc():
    d = es.decide(facts(loop_chord=True, straight_ok=False))
    assert d.style == es.ARC
    assert d.note == "forced bend"


def test_default_is_straight():
    assert es.decide(facts()).style == es.LINE


# ── §3.3 curvature band ────────────────────────────────────────────────────
def test_sag_band():
    assert not es.sag_ok(4.0, 100.0, forced=False)      # below the 10% floor
    assert es.sag_ok(10.0, 100.0, forced=False)
    assert es.sag_ok(60.0, 100.0, forced=False)
    assert not es.sag_ok(70.0, 100.0, forced=False)     # above the 60% band
    assert es.sag_ok(70.0, 100.0, forced=True)          # forced arcs: no upper bound
    assert not es.sag_ok(5.9, 1000.0, forced=True)      # absolute floor still applies


# ── §3.4 length budget ─────────────────────────────────────────────────────
def test_length_budget():
    assert es.length_ok(200.0, 100.0, style=es.ARC, forced=False)
    assert not es.length_ok(290.0, 100.0, style=es.ARC, forced=False)
    assert es.length_ok(290.0, 100.0, style=es.ARC, forced=True)
    assert not es.length_ok(360.0, 100.0, style=es.ARC, forced=True)
    assert es.length_ok(240.0, 100.0, style=es.POLY, forced=False)
    assert es.length_ok(390.0, 100.0, style=es.POLY, forced=True)


# ── I1 mirror ──────────────────────────────────────────────────────────────
def test_mirror_pair_is_unified_and_records_the_yield():
    f = {0: facts(mirror_key="m1", arc_ok=False),
         1: facts(a="c", b="d", mirror_key="m1", arc_ok=False)}
    d = es.decide(f[0])
    assert d.style == es.LINE
    out = es.apply_consistency({0: es.Decision(es.LINE), 1: es.Decision(es.ARC)}, f)
    assert out[0].style == out[1].style == es.LINE
    assert es.Y_MIRROR in out[1].yielded


def test_mirror_pair_without_a_common_shape_records_the_break():
    f = {0: facts(mirror_key="m2", rail_ok=False),
         1: facts(a="c", b="d", mirror_key="m2", straight_ok=False)}
    out = es.apply_consistency({0: es.Decision(es.LINE), 1: es.Decision(es.ARC)}, f)
    assert es.Y_MIRROR in out[0].yielded and es.Y_MIRROR in out[1].yielded


# ── I2 group ───────────────────────────────────────────────────────────────
def test_group_with_similar_reference_chords_is_unified():
    f = {0: facts(group_key=("n", "e"), reference_chord=100.0),
         1: facts(a="c", b="d", group_key=("n", "e"), reference_chord=110.0)}
    out = es.apply_consistency({0: es.Decision(es.ARC), 1: es.Decision(es.LINE)}, f)
    assert out[0].style == out[1].style == es.LINE
    assert es.Y_GROUP in out[0].yielded


def test_group_with_dissimilar_chords_is_not_forced():
    f = {0: facts(group_key=("n", "w"), reference_chord=100.0),
         1: facts(a="c", b="d", group_key=("n", "w"), reference_chord=200.0)}
    out = es.apply_consistency({0: es.Decision(es.ARC), 1: es.Decision(es.LINE)}, f)
    assert out[0].style == es.ARC and out[1].style == es.LINE


def test_group_never_absorbs_a_mutual_pair_member():
    f = {0: facts(group_key=("n", "e"), reference_chord=100.0),
         1: facts(a="c", b="d", group_key=("n", "e"), reference_chord=105.0,
                  mutual=True)}
    out = es.apply_consistency({0: es.Decision(es.ARC), 1: es.Decision(es.LENS)}, f)
    assert out[1].style == es.LENS


def test_consistency_never_promotes_plain_edges_to_a_rail_or_lens():
    f = {0: facts(mirror_key="m3"), 1: facts(a="c", b="d", mirror_key="m3")}
    out = es.apply_consistency({0: es.Decision(es.LINE), 1: es.Decision(es.ARC)}, f)
    assert {out[0].style, out[1].style} == {es.LINE}
    assert all(d.style not in (es.RAIL, es.LENS) for d in out.values())
