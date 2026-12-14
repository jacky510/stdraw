# stdraw Edge Placement Rules v1 (English edition)

> Canonical edition: [edge-placement-rules-v1.md](edge-placement-rules-v1.md)
> (Chinese, jacky's verbal spec engineered). This is the English companion
> per the repo's bilingual publishing-face convention; on any divergence the
> Chinese edition wins.

## 0. Purpose and principles

Move "which side + which anchor a line leaves a box from, and whether it is
drawn straight or as an arc" out of the post-routing repair passes into **one
rule table decided BEFORE routing**.

Principles: (1) anchors first, then lines; (2) replace, don't stack — the
repair passes this ruleset takes over are retired (§15); (3) hard gates are
not relaxed (zero crossings, no box press, clearance ≥ 16px); (4)
determinism — same input, byte-identical output; (5) unmet rules are
recorded honestly in the certificate, never silently dropped.

## 1. Terms

**Line kinds** (existing loop-coloring caliber): **R** reinforcing (edge only
in R loops), **B** balancing (only in B loops), **N** neutral (mixed / no
loop). Edge polarity (+/−) is NOT used for classification.

**Box sides & anchors**: 4 sides (n/e/s/w) × standard 16-anchor set
(`anchors.py`): edge midpoints, two golden-section points per edge (0.382 /
0.618), corners. All anchors sit 3px inside the border. **v1 uses midpoints
and golden points only** — corners stay reserved for manual designation.

**Usable anchors** (§1.3): on one side, two used anchors must be ≥
`SLOT_SEP_MIN` (10px) apart. With the real card size this gives the n/s sides
3 usable anchors (midpoint + two goldens) and the e/w sides only the
midpoint — computed per actual box size, never hard-coded.

**Adjacent vs remote**: adjacent = a straight line between the facing
midpoints touches no other box (after 16px clearance inflation); otherwise
remote. **Mutual pair** = A→B and B→A both exist.

## 2. Position in the pipeline

```text
node placement (existing, unchanged)
      ↓
【new】edge rules: per edge end -> side + anchor + line kind
      ↓
routing: adjacent boxes connect directly; remote boxes use the existing
visibility-graph routing, endpoints fixed at the assigned anchors
      ↓
retained checks and fallbacks (§15)
      ↓
certificate
```

## 3. Rules

1. **Side choice** (per end): |dy| ≥ |dx| → vertical sides (facing one);
   otherwise horizontal. Within 10% tie → the side group with more usable
   slots; still tied → vertical.
2. **Slot pattern** (per side, by line count/type mix): placement order
   R, N, B. Single non-B → midpoint, straight. Single B → a golden point,
   arc. 1 non-B + B(s) → non-B midpoint, B on goldens. 2/3 R → midpoint +
   golden points (all straight — golden points ARE the "secondary slots",
   decision D1-A). Capacity overflow spills (rule 6).
3. **Line kind**: R/N straight, B arc (`adaptive_arc_k` curvature). The arc
   bulges AWAY from the midpoint line (or, when no midpoint line exists,
   away from the center-to-center line). **Loop-member lines are straight
   by default since 2026-11-30** (owner ruling "the straight line is
   right"; the 2026-11-25 "default to a loop-side arc" caliber was
   repealed by section 21.8 and the verdict-table row is section 21.4 row
   3.0 of the Chinese master document) — an arc is drawn only where the
   straight chord fails the hard gates. Since 2026-11-29 an arc whose
   delivered sag falls under `DEGENERATE_ARC_SAG` (6px — too flat to
   read, too curved to be a line) is treated as an infeasible arc: the
   straight chord is delivered when it clears the hard gates, otherwise
   the bulge is raised to the floor on the same anchors, and if neither
   branch clears, the compressed arc stays and the certificate records
   `degenerate-arc blocked (sag=… < 6px)`. Mutual pairs (the lens
   contract) and user-authority edges are exempt. Full rationale, the
   2-D semantics × geometry table and the owner's four criteria mapped to
   mechanical tests: section 20.1 of the Chinese master document
   (historical — the section-20 arc default is repealed, see the banner
   there).
4. **B golden-pair choice**: pick the pair whose arc vertex (t = 0.5) has
   the LARGER perpendicular distance to the midpoint line (far side, rule 9
   mirror pairing keeps both ends on the same global side). Near side only
   as an audited rule-4 violation. Ties (< 0.5px) → rule 10.
5. **On-side order matches target-direction order** (left-to-right along
   the edge = left-to-right of the targets). Order wins over the type
   pattern; a yielding R records a rule-5 violation.
6. **Spill**: overflow moves to ADJACENT sides only, never the opposite
   side. B leaves first, then N, then R; the adjacent side's NEAR-side
   golden point first, then the adjacent midpoint, chosen by target
   direction.
7. **Remote boxes**: endpoints still follow rules 1–6; the middle path is
   the existing visibility-graph router, unchanged.
8. **Mutual pairs**: mixed non-B + B → straight midpoint + arc golden
   (rule 4 side). Same-type pairs keep the lens double-arc (D2-A): midpoint
   chord + golden chord, each bulging away from the other's chord.
9. **Both ends together**: the two ends of one line are assigned jointly;
   the golden-pair mirror mapping keeps B chords parallel to the midpoint
   line.
10. **Determinism**: every tie falls back to `ANCHOR_IDS` index order, then
   the (source, target) id lexicographic order.

## 4. Priority order (lexicographic)

1. zero crossings (hard gate) · 2. no box press, clearance ≥ 16px · 3.
on-side anchor spacing ≥ 10px · 4. correct line kinds · 5. on-side order ·
6. B far side · 7. midpoint priority (R/N) · 8. load balance · 9. rule-10
tie-breaks.

## 5. Algorithm (deterministic)

Classify kinds → compute usable slots → choose sides (rule 1) → spill
overflow (rule 6) → per-side slot pattern (rules 2/5) → resolve symbolic
goldens (rules 4/9) → line kinds and bulge sides (rules 3/8) → route →
audit delivery (§6) → bounded local re-enumeration (≤ 3 rounds) for edges
still involved in crossings (spec §5 step 7). Per-side enumeration is ≤ 6
arrangements; total cost is negligible.

## 6. Certificate

`certificate.json` / `layout.json meta` gain an `edge_rules` block:
`{version: "v1", edges_total, violations[], overflow_to_adjacent_side,
lens_pairs}`. **Rule violations are recorded, not graded** (D4-A): grade
logic is unchanged, so re-bless grade changes come purely from geometry.

## 7–12. Anchors, taken-over passes, examples, engineering, decisions

- Endpoints land only on standard anchors → the `anchors_standard` gate
  passes by construction (still measured honestly on delivered bytes).
- Taken-over repair passes on the auto path (see the Chinese edition §15
  for the full table): `fan_spread`, `anchor_snap`, `midband_reanchor`,
  `lens_joint_reassign`, `mutual_straight_reroute` and the post-snap
  enhanced arrival flip are retired; `coincide_reroute` and the legacy
  `mutual_arrival_flip` stay as fallbacks; `joint_reroute` lives inside the
  bounded re-enumeration channel. Repair passes on the auto path: 3 ≤ 4 ✓.
  The manual path keeps the full legacy pipeline (user authority over
  endpoints).
- **Scope (measured ruling)**: v1 governs the LAYERED engine path only
  (placement engines `cp-sat` / `construct`).  The constructed placement
  engines (ring / column / comb / spine-wing / symmetric / bowtie-vertex)
  deliver their own disciplined geometry with registered anchor calibers
  locked by CI — measured: generic presets there dropped 18/19 classic
  images to uncertified.  They are exempt in v1, byte-identical behavior;
  extending rules 1–6 to them is a v2 question.
- §9 paper-walk examples (vertical/horizontal mutual R+B, 3×R fan, 2R+2B
  spill, neutral lines) are all pinned in `tests/test_edge_rules_v1.py`.
- Decisions D1–D4 all resolved **A** (see the Chinese edition §13).

## Implementation mapping

`stdraw/edgerules.py` (pure-function decision layer) + `Router(presets=…)`
candidate channel (rule geometry first, honest fixed penalties 25/60 for
bending off the rule, vg/lane fallbacks from the fixed endpoints) +
`layout_auto` wiring (auto path only). See the Chinese edition §14 for the
line-by-line mapping from jacky's verbal rules to code.

## Joint anchor and line-style table (section 21, 2026-11-29)

The anchor pair and the line type are decided TOGETHER: an arc needs a golden
point so its bulge has room, a straight line wants the face midpoint. Deciding
them apart is what produced "same box, same condition, one arc one line". The
table below is the single criterion; nothing outside it may change a shape.

Code: `stdraw/edgestyle.py` (pure decision layer) plus four post-routing passes
on `Router` -- `straighten_degenerate_arcs`, `apply_group_consistency` (I2),
`apply_axis_straight` (1.3) and `apply_axis_rail` (1.2).

Loop-member lines (non-mutual, non-axis, non-template, non-chord) deliver a
**straight chord** by default (2026-11-30 owner ruling; row 3.0): an arc is
drawn only where the straight chord fails the hard gates (outward arc 35 ->
polyline 40 -> inward arc 55 in the candidate scoring), and the certificate
`loop_arcs` block records every forced arc with the measured straight-chord
defects. Loop chords (section 21.4 row 3.1) deliver the straight chord too
(2026-12-02 owner ruling: "the first set takes straight lines"); the arc
default for chords — and the ">= 10% sag" band that sized it — is repealed;
an arc appears only where the straight chord fails the hard gates, as a
forced fallback like row 3.0. Mutual pairs deliver the lens double arc while
each deliverable arc reaches the readable floor (6px); where no readable
lens is deliverable the parallel straight pair (`lens-offset-pair`) is a
QUALIFIED form (2026-12-02 owner ruling: "parallel straight lines are
acceptable"), not a degradation. The
row-by-row verdict table lives in the Chinese canonical edition, section
21.4; this file is a companion summary and the Chinese text prevails.

### Premises

| id | premise |
|---|---|
| A0 | colour carries the edge sign only (ADR-0005); the table alone decides shape |
| A1 | self loops and duplicate same-direction edges are illegal |
| A2 | everything is deterministic: no wall clock, no RNG |
| A3 | fewer than 2 edges: the table does not apply |
| B0 | the LAYOUT comes first; the same graph may differ between engines |
| B1 | template anchors (column closing arc, bowtie axis edge, symmetry spread) belong to the template |

### Axis membership (section 21.2)

The axis comes from the layout, never from the anchors: a column / bowtie /
symmetry / spine family holds its spine in one x column, and an edge is an axis
edge when BOTH its endpoints sit on that line. A wrap-around arm that merely
joins two boxes of the column is not the skeleton.

### Hard gates

| id | gate | value |
|---|---|---|
| H1 | no box press | >= 16px to any non-endpoint box |
| H2 | no crossings | 0 |
| H3 | no coincidence | parallel < 1px over > 8px forbidden |
| H4 | no own-box intrusion | except the 3px anchor inset band |
| H5 | departure angle | >= 20 deg (dense hub >= 12) |
| H6 | slot separation on one face | >= 10px (dense >= 6) |
| H7 | separation from a frozen anchor | >= 8px |
| H8 | anchor on the 16-anchor set | required |
| H9 | inside the canvas | grow the canvas or move the layout |
| H10 | annotation clearance (post check) | >= 8px, else legend-crowded |

### Decision rows (first match wins)

| level | condition | anchor | line |
|---|---|---|---|
| 0.1 | `--from-layout`, waypoint, `@anchors`, `@bow`, explicit style | user | user |
| 1.1 | mutual pair, NOT on the axis | facing corners (horizontal) or golden points (vertical) | lens, each arc >= 6px sag (closed lens still checked at 15% of chord); QUALIFIED fallback (2026-12-02 owner ruling, not a degradation, no Y8): when the deliverable arcs cannot reach the readable floor or the arc candidates fail the hard gates, parallel straight lines (`lens-offset-pair`, >= 12px apart, sep ladder 12/18/24px) are acceptable -- a mechanical predicate, no "depends" clause; a feasible lens is still judged lens. UNIFIED CALIBER (2026-12-07 owner ruling, sub-readable nominal arcs abolished): when a straight line is reachable the pair always delivers straight (rail / plain chord pair); an arc is allowed only when no straight line is reachable (box press / wedge / net-gap gate) and its bow reaches the readable floor `max(MIN_ABS_SAG 6px, MIN_REL_SAG x chord)` -- a `0 < sag < floor` nominal arc is forbidden as a delivery form (truly straight or truly bent, no middle state). Delivery channel: the terminal `Router.mutual_form_normalize` classifies every pair as `straight-rail / lens-double-arc / forced-arc` and arcs carry a measured reason into `meta.mutual_lens` -> the certificate mutual rows (gate-homogeneous) |
| 1.2 | mutual pair ON the axis (axis semantics generalized 2026-12-07: centres sharing an x (vertical spine) or sharing a y (horizontal line, the H/V alignment hard rule's product) are both axis-parallel pairs) | symmetric golden pair on one face | rail: two parallel straight lines in the +-sep/2 form, >= 6px apart (the +-sep/2 form carries its own pair separation, so 1.1's 12px floor does not apply), never an arc |
| 1.3 | single axis edge | axis-collinear anchors only | straight (a polyline when the chord is blocked) |
| 1.4 | forced bend: no allocated anchor pair gives a clean chord | cheapest allocated pair | arc, >= 10% sag, length <= 3.5 x chord |
| 1.5 | dense hub spoke with a clean straight slot | dense anchors | straight |
| 1.6 | construct template member | template anchors | template shape |
| I1 | mirror pair | anchors, style and route mirrored together | same |
| I2 | same box + same exit face + reference chords within 20% | same anchor pattern | same style |
| I3 | slot budget exceeded | spill to the adjacent face | -- |
| 3.0 | loop member (adjacent pair inside a declared loop of >= 3 nodes; not a mutual pair, not on the axis, not a template member, not a loop chord -- a chord is captured by 3.1 first) | midpoint | straight (2026-11-30 owner ruling "the straight line is right"; the 2026-11-25 "default arc" is repealed by section 21.8); only when the straight chord fails the hard gates it falls back to an outward arc -> polyline -> change the layout -> Y8, with the certificate recording the forced reason |
| 3.1 | loop chord | midpoint | straight (2026-12-02 owner ruling "the first set takes straight lines"; the old "arc, >= 10% sag" caliber is repealed with the arc -- the 8.7% < 10% measurement shows the 10% band was never a real gate; the band itself is a separate owner item); only when the straight chord fails the hard gates it falls back to an outward arc -> polyline -> change the layout -> Y8, with the certificate recording the forced reason |
| 3.2 | arcs inside one loop bow the same way | -- | same direction, tie-break only (before T); never overrides I1/I2 |
| 3.3 | sag band | -- | 10%..60% of the chord for voluntary arcs; forced arcs are exempt from the ceiling only |
| 3.4 | length budget | -- | arc 2.0 voluntary / 3.5 forced; polyline 2.5 / 4.0 |
| F | nothing matched | midpoint | straight |
| T | tie | anchor id order, then edge id | straight first |

The I2 reference chord is measured between the two facing face midpoints, so
the grouping never depends on the shape it is about to change.

### Rail usage (owner ruling, 2026-11-29)

The rail is OFF by default: the lens ring keeps the pair. It is the H-gated
degradation -- when the ring cannot be built (blocked, claimed, tilt) or when
it presses a box, crosses an edge or crowds an annotation, the pair becomes a
rail instead of a broken figure. The precedence is H > rail > ring, with the
honest fallback (Y8) only when the rail fails the gates too. There is no
switch: the rail is a fallback shape, never a style choice, and a CLI flag would
read as "you may pick how this is drawn".

### Yield codes

| code | meaning |
|---|---|
| `anchor-rejected` | a user or DSL anchor breaks a hard gate |
| `snap-rejected` | every snap variant breaks a hard gate |
| `lens-anchor-fallback` | corner anchors unavailable, fell back to goldens |
| `lens-offset-pair` | mutual pair delivered as parallel straight lines -- the axis rail (1.2) or the off-axis qualified fallback when no readable lens is deliverable (1.1, 2026-12-02 owner ruling; a legal shape, not a degrade) |
| `axis-yielded` (Y1) | the axis had to bend (always with Y2) |
| `mirror-broken` (Y2) | no shape both mirror halves can deliver |
| `group-yielded` (Y3) | a same-box group could not be unified |
| `legend-crowded` (Y4) | the legend fits in no corner |
| `spilled` (Y5) | slots overflowed to the adjacent face |
| `contract-overridden` (Y6) | the user overrode the lens contract |
| `template-yielded` (Y7) | a template shape lost to 1.3 / 1.4 / a gate |
| `honest-fallback` (Y8) | the feasible set was empty |

### Where the table is enforced today

| row | status |
|---|---|
| 1.2 rail | landed (`apply_axis_rail`, degradation only, no CLI switch) |
| 1.3 axis straight | landed (`axis_column` + `apply_axis_straight`) |
| 1.4 forced bend | landed as the degenerate-arc pass (sag floor + raise ladder) |
| I2 grouping | landed (`apply_group_consistency`) |
| 1.1 / 1.6 anchors | no new code: `routing._LENS_ANCHORS` and the template engines already follow the table |
| 1.4 / 1.5 as the router's own authority | NOT yet: the router still picks styles in its candidate scoring; the table is enforced by the four post-passes above |

### 2026-12-06 owner rules (arrow midpoint / interior lines straight / ring spacing balance)

1. **Arrowheads always sit on the segment midpoint (default behavior)**; direction is carried by the heading alone -- the arrival-end tip is no longer projected onto the rounded frame (the old caliber buried the tip ~3px in the card body, where drags occluded it). Single decision source `stdraw/annotations.edge_arrow_pose` (arc = quadratic Bezier point at t=0.5 + chord direction; polyline = arc-length midpoint + the hosting segment's tangent); the static export, the interactive viewer and the legend sample share it. Delivery record: `edge.arrow` + `edge.arrow_angle`; the certificate report item `arrows_at_midpoint` re-measures the delivered coordinates with the same function. `@delay` marks stay at the arc-length midpoint (annotations caliber unchanged).
2. **Interior edges deliver straight lines by default; arcs survive only on the perimeter / main-ring outline, on a mutual pair's true double arc (above the readable floor), or when a straight line is unreachable (box press / crossing), with the certificate recording the reason** -- the same direction as rows 3.0 / 3.1 ("the straight line is right"), extended from loop members to every interior edge. The mutual-pair unified caliber (2026-12-07 owner ruling: sub-readable nominal arcs abolished; straight lines first, double arcs only when no straight line is reachable and the bow reaches the readable floor) is merged into this item as a single statement; the decision rows are 1.1 / 1.2 and `Router.mutual_form_normalize` -- do not keep two statements. Delivery channel: the row-3.0 loop-member terminal recheck (the straighten terminal pass) extends from arc kind to the polyline family (vg / poly / lane / detour) -- a declared-loop member delivered as a polyline whose terminal straight chord clears the `gates.STRAIGHTEN` gate (including the anchor-variant ladder) is straightened at the terminal state (`straightened_from = "loop-member-recheck"`, sag 0.0); a member whose chord does not clear the gate keeps its polyline verbatim (honest fallback, `loop_arc_audit` measures the straight-chord defects). Non-member vg detours are out of scope for this channel (their retention reason rides the certificate's own blocks).
3. **Ring template spacing balance (engine level)**: when a declared-loop ring's greedy residual delivery lands above a global NN CV of 0.15 (`RING_CV_BALANCE_TRIGGER`; the manual baseline sits at 0.070, the corpus acceptance band is <= 0.15), the joint residual combination family (deterministic caps `_BALANCE_PER_RESIDUAL_CAP` x `_BALANCE_COMBO_CAP`) is adopted only on a strictly better (straight-proxy crossings, global CV) key, recorded in `meta.ring.balance`. Already-balanced placements stay byte-identical; independent of refine (`STDRAW_REFINE=1` opt-in).
4. **Placement H/V alignment + uniform card widths (2026-12-07 owner rule; the root-cause cure for sub-readable arcs)**: sub-readable arcs come from misaligned, differently-sized boxes. (1) Alignment hard rule: node placement aligns to shared rows / columns (centre alignment, a readable row/column structure; near-aligned clusters within 8px snap onto the shared coordinate), so mutual pairs, spine lines and rails run vertical / horizontal / parallel by construction; the snap carries a delivery-safety revert -- if the aligned delivery shows a visual crossing, the layout re-delivers on the unaligned placement (the same instrument as the certificate gate), recorded in `meta.placement_alignment` / `align_reverted`. (2) Uniform widths: `textmetrics.uniform_card_widths` (2026-12-05 rule: median width, over-long labels keep their own; height card_h=44 already uniform) -- already landed; this item is the specification.
