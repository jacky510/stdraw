# ADR-0023: Mutual-pair unified delivery-form caliber — sub-readable nominal arcs abolished; placement aligns to shared rows/columns

- **Status**: Accepted 2026-12-07 (owner ruling with screenshot adjudication; placement addendum same day; landed 2026-12-08)

## Context

The burden-shift calibration figure delivered both directions of the
`quick<->symptom` mutual pair as arcs whose bow measured 0.31 / 3.88 px on a
298 px chord (< 2% of chord — visually straight lines shipped with an arc
ledger entry). The same pattern existed on classic-cld
(`crowding<->fundamental`, sag 0.55 px on a 122 px chord). The root causes
sat one layer below the routing ladder: placements were not axis-aligned
(no readable row/column structure) and card widths were uneven, so mutual
pairs never ran on horizontal / vertical / parallel chords where the
straight-line forms (rail / plain chord pair) are reachable, and the
routing ladder kept "selling" the wobble as an arc.

## Decision (rule in force)

1. **Unified caliber (rows 1.1 / 1.2, merged with the 2026-12-06 interior-
   lines rule in §21.11.2 as a single statement)**: a mutual pair delivers
   straight whenever a straight line is reachable (rail / plain chord
   pair, qualified forms, no Y8); an arc is allowed only when no straight
   line is reachable (box press / wedge / net-gap gate) AND the bow
   reaches the readable floor `max(MIN_ABS_SAG 6px, MIN_REL_SAG x chord)`.
   A `0 < sag < floor` nominal arc is forbidden as a delivery form —
   truly straight or truly bent, no middle state. Enforcement channel:
   the terminal `Router.mutual_form_normalize` pass; every pair is
   classified `straight-rail / lens-double-arc / forced-arc /
   sub-readable-arc-kept` with measured sag + reason, ledgered in
   `meta.mutual_lens` and mirrored onto the certificate's per-pair rows.
2. **Placement H/V alignment hard rule (§21.11.4)**: node placement
   aligns to shared rows / columns (near-aligned <= 8px clusters snap
   onto the shared coordinate) so mutual pairs, spine lines and rails run
   vertical / horizontal / parallel by construction; the snap carries a
   delivery-safety revert (an aligned delivery that shows a visual
   crossing re-delivers on the unaligned placement).
3. **Uniform card widths** (2026-12-05 rule, restated): median width,
   over-long labels keep their own; height card_h = 44.

## Consequences

- Arcs have no guaranteed quota on a figure; the lasting contract is the
  per-pair form ledger plus "no sub-readable arc ships".
- Axis-parallel semantics generalize: centres sharing x (vertical spine)
  or y (horizontal line) both count as axis-parallel pairs, and the
  +-sep/2 rail form carries the pair separation (the 12px floor binds
  off-axis pairs only; off-axis rails ladder sep 12/18/24 with side
  combos so offset chords' rails cannot converge).
- Byte drift on mutual-pair graphs and the golden corpus is an authorized
  consequence, recorded in the A-tier drift registry with per-graph
  grade/crossing verification.
