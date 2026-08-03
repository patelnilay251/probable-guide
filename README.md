# solar

A solar position instrument. Where the sun is, from anywhere, at any moment —
and the figure-eight it draws over a year if you look at the same time every day.

Built in [PRDX UI](#design-system): black canvas, one monospace face, label/value
pairs, colour only on the data.

## Run it

```
npm install
npm run dev       # http://127.0.0.1:5173
npm run verify    # the harness — 39 checks
npm run build
```

## What it computes

The NOAA implementation of Meeus' low-precision solar algorithm, in
`src/solar.ts`. Roughly ±0.01° in declination and ±0.1 min in the equation of
time across 1800–2200, which is well under the resolution of any readout here.

Two views over the same engine:

**Sun path** — an equidistant azimuthal projection. Zenith at the centre,
horizon as the bright ring, twilight carried out to −18° so the track visibly
dips instead of clipping flat at the edge. The three coloured arcs are the
solstices and the equinox; every other day of the year falls between them.

**Analemma** — the sun's position at one clock time on all 365 days. It is a
figure-eight rather than an oval because two unrelated things act at once: the
orbit is an ellipse, so the earth sweeps unevenly, and the axis is tilted, so
apparent motion runs oblique to the equator. Either cause alone draws a single
loop. The large loop is winter, where the equation of time swings hardest.

Sampled daily rather than weekly — the crossover is where the two lobes come
closest, and a coarse sample turns it into a false cusp.

## Verification

`test/solar.test.ts`. Two kinds of check, and the distinction is the point.

**External** — the value is fixed by something outside this codebase, so passing
means the algorithm is *right*:

| Check | Expected | Got |
|---|---|---|
| Mean obliquity at J2000.0 (IAU) | 23.439291° | 23.43929° |
| Nutation term at J2000.0 | −5.3″ | −5.29″ |
| Equation of time, annual max | +16.55 min, ~Nov 3 | +16.49, Nov 3 |
| Equation of time, annual min | −14.25 min, ~Feb 11 | −14.23, Feb 11 |
| Equation of time, May local max | +3.68 min, ~May 14 | +3.64, May 13 |
| Equation of time, July local min | −6.5 min, ~Jul 26 | −6.56, Jul 25 |
| Declination at solstices | ±23.44° | +23.438 / −23.438 |
| Perihelion distance | 0.98329 AU | 0.98330 |
| Aphelion distance | 1.01671 AU | 1.01670 |
| RMS vs Cooper 1969 | ~0.4° | 0.52° |

All four turning points of the equation of time are checked, not just the
extremes. The two secondary ones are what prove the obliquity term is present
*and* correctly weighted against eccentricity — a model with only one of the two
causes still reproduces a single max and min convincingly.

**Invariant** — the value is forced by geometry, so passing means the algorithm
is *consistent*: day length at the equator, rise/set symmetry about solar noon,
the analemma closing on itself, four zero crossings of the equation of time,
15° of longitude trading exactly against one hour of timezone, refraction never
lowering the sun, polar day and night above the Arctic Circle.

Invariants alone measure nothing. Two implementations of the same wrong idea
agree with each other perfectly, so the externals carry the weight and are
listed first in the output.

### Three findings the harness produced

**The obliquity check failed for a correct implementation.** It compared the
nutation-corrected obliquity against the IAU *mean* value. The −5.3″ gap was the
nutation term doing its job. Both are now checked separately.

**The Cooper cross-check needed the right statistic.** Max disagreement came in
at 0.92° against a 0.9° tolerance. Loosening the bound to pass would have been
the failure mode this harness exists to prevent, so the max bound is now set to
Cooper's actual documented accuracy (~1.5°, Duffie & Beckman) and an RMS check
with a tight bound does the discriminating. Systematic error shows up in RMS;
max error hides it.

**The live self-check was measuring the wrong epoch.** `solarNoon` is derived
from the equation of time at local noon, but the panel compared it against the
value at the *requested instant* — a real 0.77 s difference, since the equation
of time drifts within a day. The residual looked like a fault and was not one.
`eqTimeNoon` is now exposed so the identity closes exactly.

## Design system

`src/prdx-kit.tsx` and `src/prdx-tokens.css` are Alex's PRDX UI kit, vendored
unmodified. Updates should be re-pulled rather than edited here.

Components taken from the kit: `Panel`, `Row`, `Field`, `Input`, `Select`,
`TickSlider`, `TextTabs`, `StatRow`, `DataTable`, `Badge`, `HelperText`,
`Canvas`, `Column`.

Three plots are **derived** — there is no chart primitive in the kit, so
`SunDome`, `Analemma` and `EqTimeStrip` are drawn as SVG following the same
rules: hairline geometry, micro-caps labels, `--prdx-p1`–`p5` on the data only.
They should be checked against the real Figma file and folded back in.

Deliberate notes against the laws:

- **Colour encodes a variable, not decoration.** The declination ramp runs cold
  lavender at the December solstice → cream at the equinoxes → hot orange at
  June. `SeasonKey` uses a gradient, permitted because it is a data key.
- **No accent inside the plots.** The active tab already claims the accent in
  that panel, and law 4 allows one target per panel. The sun's current position
  is a *value*, so it is white, matching every other readout.
- **`--prdx-r-*` throughout**, no bare radii.

### One integration trap

`src/index.css` must import the token file *before* `tailwindcss`. The token file
opens with `@import url(...)` for the fonts, and CSS requires every `@import` to
precede all rules — with Tailwind inlined above it, the font import lands after
thousands of rules and the browser discards it as invalid. DM Mono then falls
back to Menlo with no error logged anywhere, which is a silent violation of law
2. `document.fonts.check()` does *not* catch this; it returns true for a fallback
match. Measuring rendered text width against `monospace` and `serif` does.
