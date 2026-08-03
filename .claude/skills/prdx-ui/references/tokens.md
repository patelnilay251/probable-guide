# PRDX tokens

Values below are the normalized system. The right-hand column records what the
Figma export actually emitted, so anything can be traced back.

## Why normalization was needed

The Figma frame was assembled from panels drawn at different scales and then
resized on the canvas. The export shows it: borders come out as `0.62px`,
`0.69px` and `0.74px` in three different panels, and the type ladder runs
`7.38 / 7.64 / 8.06 / 8.11 / 8.33 / 8.68 / 8.85 / 9.30 / 9.78 / 9.92 / 12`,
which is eleven sizes doing the work of four.

Those fractions are artifacts of scaling, not design intent. Shipping them would
mean sub-pixel borders that render inconsistently across browsers and a type
scale nobody can hold in their head. The normalized ladder below preserves the
*relationships* — what is smaller than what, what is brighter than what — at
whole-pixel values.

If the Figma file is ever rebuilt at 1x, these are the numbers to draw at.

## Color

| Token | Value | From the export |
|---|---|---|
| `--prdx-canvas` | `#000000` | `bg-black` |
| `--prdx-sunken` | `#0a0a0a` | `bg-stone-950` |
| `--prdx-surface` | `#171717` | `bg-neutral-900` / `bg-zinc-900` |
| `--prdx-raised` | `#262626` | `bg-neutral-800` |
| `--prdx-border` | `#1c1c1f` | `outline-zinc-900` |
| `--prdx-border-strong` | `rgba(255,255,255,.2)` | `outline-white/20` |
| `--prdx-hairline` | `rgba(255,255,255,.1)` | grid lines, swatch dot rings |
| `--prdx-text` | `#ffffff` | `text-white` |
| `--prdx-text-2` | `#a3a3a3` | `text-neutral-400` |
| `--prdx-text-3` | `#737373` | `text-neutral-500` |
| `--prdx-text-4` | `#525252` | `text-neutral-600` |
| `--prdx-accent` | `#a5b4fc` | `bg-indigo-300` |
| `--prdx-accent-ink` | `#1e1b4b` | `text-blue-950` |
| `--prdx-track` | `#27272a` | `bg-zinc-800` |
| `--prdx-fill` | `#ffffff` | `bg-white` |

The accent appears in five places in the source and only ever means *active*:
the selected tool row, the current text tab, the ON badge, the value readout on
the wave slider, and the primary button pair.

## Content palette

| Token | Value | Slot |
|---|---|---|
| `--prdx-p1` | `#ff5a1f` | P1 |
| `--prdx-p2` | `#c9a9f5` | P2 |
| `--prdx-p3` | `#f5e7d3` | P3 |
| `--prdx-p4` | `#e4d5f7` | P4 |
| `--prdx-p5` | `#ff8a50` | P5 |

Gradient presets in the source: Thermal (yellow to orange), Ice (periwinkle to
white), Acid (green to white), Orchid (pink to white), Mono (white to black).
All run left to right and appear only as `Chip` samples.

## Type

One family, DM Mono, at 400 and 500. Azeret Mono appears once, on the media
card caption, where the wider letterforms separate a file name from the
interface around it.

| Role | Size | Weight | Case | Color |
|---|---|---|---|---|
| Micro label | 10px | 500 | upper | `--prdx-text-3` |
| Micro value | 10px | 500 | as-is | `--prdx-text` |
| Panel title | 11px | 500 | upper | `--prdx-text-3` |
| Row label | 11px | 500 | upper | `--prdx-text-3` |
| Data | 12px | 500 | as-is | `--prdx-text` |
| Action | 12px | 500 | as-is | contextual |
| Helper | 10px | 400 | sentence | `--prdx-text-4` |

Nothing in the system is larger than 12px. Hierarchy is carried by color and
weight, not size — which is why adding a 24px heading breaks it so visibly.

## Radius

| Token | Value | Applies to |
|---|---|---|
| `--prdx-r-sm` | 4px | keycaps, badges |
| `--prdx-r-md` | 8px | rows, wells, chips, inputs |
| `--prdx-r-lg` | 12px | panels, media |
| `--prdx-r-xl` | 16px | segment tiles, wave slider |
| `--prdx-r-pill` | 999px | buttons, swatch dots |

Swatch rows sit at 10px in the export, between md and lg. Kept as a literal
because the row is visually distinct from both.

## Spacing

- Panel padding: 16px
- Gap inside a panel: 14px
- Gap between panels: 24px
- Row padding: 12px horizontal, 8px vertical
- Well padding: 8px horizontal, 6px vertical
- Tick gap: 3px
- Column width: 240px

## Meters

Ticks are 1px wide with a 3px gap. Linear sliders use 28 ticks at 8px tall,
filled white and empty at `--prdx-track`. The bipolar slider uses 25 ticks with
every third one at 14px instead of 10px, plus a 24px accent needle at the
current position.

## Shadow

One, on floating panels: `0 8px 16px rgba(0,0,0,.5)`. The export also carries
`0 28px 84px rgba(0,0,0,.25)` on the canvas blur handles, which is artwork
rather than chrome.
