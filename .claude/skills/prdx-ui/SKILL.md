---
name: prdx-ui
description: Rebuild any interface in PRDX UI, Alex's dark monospace design system, as React and Tailwind components. Use this skill whenever the user shares a screenshot, mockup, URL or existing code and asks to redesign it, restyle it, upgrade it, clean it up, make it look better, or make it theirs, and whenever they mention PRDX, their design system, their UI kit or their components. Also use it when building any new interface for this user from scratch, since new UI should be born in the system rather than converted into it afterwards. Reach for it even when the request just says "make this nicer" and never names the system.
---

# PRDX UI

Take an interface that exists in some other visual language and rebuild it in PRDX. Input is usually a screenshot. Output is always React plus Tailwind, composed from the kit in `assets/`.

## What this system is

An instrument panel, not a website. Everything is set in one monospace face on pure black, packed tight, with borders so faint they read as seams rather than boxes. Labels are small uppercase gray; the numbers they describe are white and sit at the far end of the same line. A single periwinkle accent marks whatever is currently active, and nothing else. Color from the palette belongs to the work being done, never to the tool doing it.

The feel to aim for is a well-made piece of hardware: dense, legible, quiet, slightly clinical. If a rebuild looks like a SaaS dashboard with a dark theme switched on, it has failed even if every token is correct.

## Setup

Copy both files into the project and import the CSS once at the root:

- `assets/prdx-tokens.css` — variables and font loading
- `assets/prdx-kit.tsx` — components

The kit reads CSS variables through Tailwind arbitrary values, so no `tailwind.config` changes are needed. Fonts are DM Mono for the interface and Azeret Mono for media captions, both pulled from Google Fonts by the token file.

## Workflow

### 1. Inventory the source by function

Look at the input and list what each element *does*, not what it looks like. A card with a big number and a green arrow is a readout with a trend, not a card. A blue rounded rectangle is a primary action. This matters because the mapping in step 2 is functional, and describing the source in visual terms drags the old design's decisions into the new one.

Write the inventory out before building. It is short and it prevents the most common failure, which is transliterating decoration.

### 2. Map to primitives

| Source element | PRDX |
|---|---|
| Card, section, widget | `Panel` |
| Sidebar nav, menu, tool list | `Panel` of `Row` |
| Tab bar | `TextTabs`, or `SegmentGroup` if the options are short and fixed |
| Range input, progress bar | `TickSlider` |
| Bipolar adjustment, -/+ control | `WaveSlider` |
| Text field, search | `Field` + `Input` |
| Dropdown, picker | `Field` + `Select` |
| Checkbox, switch | `Toggle` |
| Primary CTA | `Button variant="primary"` |
| Secondary CTA | `Button variant="secondary"` |
| Tertiary or paired actions inside a panel | `Button variant="ghost"` |
| Status pill, tag, count | `Badge` |
| Filter, preset, category | `Chip` |
| Metric, KPI, stat block | `StatRow` inside a `Panel` |
| Table, list of records | `DataTable` |
| Dialog, drawer, sheet | `Modal` |
| Image, upload, asset tile | `GlassCard` |
| Zero state | `EmptyState` |
| Tooltip, caption, description | `HelperText` |

### 3. Choose fidelity

Default to a **reskin**: preserve the source's layout, order and hierarchy, swap each element for its PRDX equivalent. Predictable, and the user can compare before and after directly.

Escalate to a **rethink** only when the source's structure cannot survive the swap. The usual triggers are a marketing hero with display type, a layout built on large images or heavy whitespace, or content organized as free-floating cards on a light page. In those cases regroup the content into panels and columns, and say in one line what was moved and why.

When unsure, reskin and mention the alternative rather than stopping to ask.

### 4. Build

Compose from the kit. Reach for raw divs only for content that has no equivalent, and when you do, use the token variables rather than Tailwind's palette so it stays retheme-able.

Layout convention: `Canvas` wraps everything, `Column` holds a 240px stack of panels with 24px gaps, and the main content area sits between columns. Two flanking columns with a central subject is the house layout, but a single column or a full-width content area are both fine when the content calls for it.

If the source has a component with no kit equivalent, follow the derivation rules below.

### 5. Audit

Before delivering, check the output against the laws. Most failures are additive — something got a shadow, a gradient, a second accent color — so read the result looking for what to remove.

## The laws

These are what make the system recognizable. Breaking one should be a deliberate decision the user is told about.

1. **Black canvas.** `#000000`, never a dark gray, never a light mode. The dot field is the only background texture.
2. **One typeface.** DM Mono throughout, including body copy and numbers. No sans-serif anywhere in the interface.
3. **Label / value pairing.** Labels are 10px uppercase in `--prdx-text-3`. Their values are white, same size, right-aligned on the same line. This single pattern carries most of the system's character.
4. **One accent, one target.** `--prdx-accent` marks the active item in a group and nothing else. Two accented things in one panel means one of them is wrong.
5. **Borders, not shadows.** Structure comes from 1px lines at `--prdx-border`, low enough contrast to feel like a seam. The one permitted shadow is on a floating panel.
6. **Palette belongs to content.** P1 through P5 appear in swatches, gradients, artwork and data series. They never color a button, a border or a heading.
7. **Density is the point.** Tight padding, small type, packed columns. Do not add whitespace to make something breathe — that is a different design system.
8. **No icon libraries.** Text labels, keycaps, and geometry drawn in divs. A caret is a rotated border, a close is a `×`, a crosshair is two lines.
9. **Nothing sharp.** Chrome is 8–16px, pills are fully round, small elements are 4px.
10. **Meters are tick arrays.** Sliders, progress and levels are drawn as arrays of ticks in a sunken well. There is no track-and-thumb control anywhere.

## Anti-patterns

Each of these is a plausible-looking move that quietly destroys the system:

- Gradient fills on buttons or panels. Gradients are content, and live in `Chip` samples or artwork.
- Glass and blur applied to chrome. Translucency needs an image beneath it, so it belongs to `GlassCard` and nowhere else.
- Green and red for status. Status is carried by `Badge` tone and label text. There is no semantic color layer.
- Drop shadows to imply elevation. Use the surface stack: sunken, surface, raised.
- A sans-serif for "readability" in body copy or helper text.
- Large display type. The biggest type in the system is 12px.
- Emoji, illustration, or stock imagery.
- Hover effects that move, scale or glow. Hovers change color, nothing else.
- Accent color used decoratively — on a border, a heading, a divider.

## When a component doesn't exist

Derive it rather than importing a foreign pattern. The derivation is usually obvious once the primitive is identified:

- **Anything with a value that fills** → tick array in a sunken well. Progress bars, meters, gauges, ratings.
- **Anything selectable from a set** → `Row` for vertical lists, `SegmentGroup` for short horizontal sets, `Chip` for wrapping tag sets.
- **Anything that overlays** → lifted `Panel` on a plain black scrim.
- **Anything tabular** → hairline rules, micro-caps header, numerics right-aligned in white.
- **Anything with a shortcut, unit or suffix** → `Keycap` at the end of the row.

State clearly which components in a delivery were derived rather than taken from the kit, so they can be checked against the real Figma file and folded back in.

## Reference

- `references/tokens.md` — the full token table with the values read off the Figma export, and notes on what was normalized
- `assets/prdx-kit.tsx` — component source, with primitives and derived components marked separately
