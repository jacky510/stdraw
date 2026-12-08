# Changelog

Notable user-visible changes to **stdraw**. Entries before 0.8.0 are not
reproduced here; the engineering version history lives in
[AGENTS.md](AGENTS.md) ("Version" section) — pointer, not a copy.

## 1.0.0 — 2026-12-09

**First independent major version** (jacky ruling: this fork does not
follow upstream stdraw's numbering).  1.0.0 = the 30-graph reference
corpus fully delivered through the manual interaction protocol —
**BEST 23 + certified_b 7, zero uncertified** (dense 8/8 · typical
12/12 · sparse 10/10) — with the graded ladder, manual pipeline and
release surfaces all current.  Historical 0.8.0-era archives remain a
separate era; certificates produced before this bump carry 0.8.0.

### Added / Changed

- everything listed under **Unreleased** above (manual interaction
  pipeline, free-straight preference, docs unfrozen), now released.
- table §1.1 revised (owner taste rulings beer/fc/hm): off-axis mutual
  pairs deliver as straight parallel rails first; the lens remains only
  when the rail cannot separate.  §3.3 voluntary-arc floor revised
  10% → 6% (the delivered corpus bows 6.8–8.7%).  Conformance of the
  final 30 deliveries: **match 577 → 612 / 624 (98.1%)**, all 12
  remaining divergences disclosed hand-taste or router-decided forms.

## 0.8.0 — 2026-11-11

UI-A theme baseline (drawing-office style, spec:
[docs/ui-theme-spec-a.md](docs/ui-theme-spec-a.md)) — a declared
major-version visual baseline. Engine behavior (parsing, placement,
routing, certificates, gates) is unchanged by this release; what changes
is the delivered look, in both tiers:

### 2D

- **Light tier redefined — "tracing paper"**: parchment page ground with a
  dotted canvas grid and ink-line cards, replacing the amber-carded look;
  the amber / sky-blue polarity inks remain the only two chromatic accents
  on the canvas.
- **Dark tier redefined — "midnight ink"**: faint blue-black ground with
  neutral steel-gray containers and grid, replacing the slate look; the
  polarity inks stay the sole color carriers.
- **Card corner radius 14** (large step of the three-step corner scale).
- **Canvas grid backdrop**: dotted grid rendered under the diagram
  (render-layer only; the edge hit layer remains un-occluded).
- **Certificate as engineering title block**: the quality-certificate
  panel is styled as a drawing title block and deliberately keeps square
  corners (it does not follow the card radius).

### 3D

- **Light stage added**: first light theme for the 3D layer — structure
  and placement unchanged, colors derived from the A light tokens.
- **Dark tier frozen**: the existing dark 3D values are frozen
  byte-for-byte — zero changes.

No routing, placement, certificate-gate or API changes are included in
this entry.
