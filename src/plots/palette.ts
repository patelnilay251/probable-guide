/* Palette mapping for the plots.
   Law 6: P1–P5 belong to the content, never to the chrome. The sun's track is
   content, so it is the one thing here allowed colour — and the colour is a
   variable, not decoration: it encodes declination, which is the same thing as
   season. Cold lavender at the December solstice, cream at the equinoxes, hot
   orange at June. */

const P = {
  p1: [0xff, 0x5a, 0x1f], // hot   — June solstice
  p2: [0xc9, 0xa9, 0xf5], // cold  — December solstice
  p3: [0xf5, 0xe7, 0xd3], // cream — equinox
  p4: [0xe4, 0xd5, 0xf7],
  p5: [0xff, 0x8a, 0x50],
} as const;

const mix = (a: readonly number[], b: readonly number[], k: number) =>
  `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * k)).join(' ')})`;

/** Declination in [-23.44, +23.44] → a colour on the cold–cream–hot ramp. */
export function declinationColor(dec: number): string {
  const k = Math.max(-1, Math.min(1, dec / 23.44));
  return k < 0 ? mix(P.p3, P.p2, -k) : mix(P.p3, P.p1, k);
}

export const SEASON = {
  june: `rgb(${P.p1.join(' ')})`,
  december: `rgb(${P.p2.join(' ')})`,
  equinox: `rgb(${P.p3.join(' ')})`,
  shoulder: `rgb(${P.p5.join(' ')})`,
  soft: `rgb(${P.p4.join(' ')})`,
};

/** Split a series into runs that stay inside the plotted domain, so a track
 *  that leaves the frame breaks rather than smearing along the edge. */
export function segments<T>(points: T[], keep: (p: T) => boolean): T[][] {
  const out: T[][] = [];
  let run: T[] = [];
  for (const p of points) {
    if (keep(p)) run.push(p);
    else if (run.length) {
      out.push(run);
      run = [];
    }
  }
  if (run.length) out.push(run);
  return out;
}
