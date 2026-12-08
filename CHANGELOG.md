# Changelog

Notable user-visible changes to **stdraw**. Entries before 0.8.0 are not
reproduced here; the engineering version history lives in
[AGENTS.md](AGENTS.md) ("Version" section) — pointer, not a copy.

## Unreleased

Manual-mode interaction pipeline + 30-graph corpus campaign (2026-11-25 →
2026-12-08). Release/version numbering intentionally not bumped yet — a
`__version__` change flows into every `certificate.json` and breaks the
corpus byte anchors; the bump ships together with the next re-blessing.

### Added

- **Manual interaction pipeline** (`--from-layout`): per-edge forced
  styles (`straight`/`arc` + exported arc ctrl), user waypoints
  (bend-handle export, T2 standard-anchor endpoints), user anchors
  (T1 slots, full-slot export = WYSIWYG replay), grid-form manual JSON
  (`{grid: {id: [col, row]}, pitch?}`), `--solve-grid CxR` seeded
  annealing placement, `--anchor-language auto|on|off` (T1 anchor
  derivation: H/V face midpoints, corner-to-corner, gold-point gate
  fallback), `--legend auto|tl|tr|bl|br` native polarity legend.
- **free-style straight preference**: an export edge styled `free`
  without waypoints now delivers as a forced straight (the router's free
  replan was not straight-preserving); free edges with waypoints keep
  the waypoint-path semantics.
- **Manual canvas balancing** for free-form deliveries.
- **Arrow midpoint caliber**: every arrowhead sits at the route's arc
  length midpoint with segment direction (render / viewer / routing
  share one implementation).
- **30-graph reference corpus** fully delivered through the manual
  protocol (dense 8 / typical 12 / sparse 10): BEST 23 +
  certified_b 7, zero uncertified; three in-band crossings verified
  placement-unavoidable (re-anchor ladder + arc-candidate ladders).

### Changed

- **Docs unfrozen to the grading contract**: README / README_zh-CN /
  AGENTS / SKILL now state the real auto-v2 tokens
  (`best` / `certified_b` / `uncertified`, caliber
  `v2-jladder+graded`) per docs/grading-contract.md.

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
