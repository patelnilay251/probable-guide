/* The analemma — where the sun sits at the same clock time every day for a year.
   A figure-eight, and the reason it is a figure-eight rather than an oval is
   that two unrelated things are happening at once: the orbit is elliptical, so
   the earth sweeps unevenly, and the axis is tilted, so the sun's apparent
   motion is not parallel to the equator. Each cause alone gives one loop.

   Projected rectangularly rather than onto the dome, because the question is
   the shape of the curve, not where it sits in the sky.

   Derived component. */

import { useMemo } from 'react';
import { analemma, dayOfYear, daysInYear, dateFromDayOfYear, julianDay, solarDay, type AnalemmaPoint, type CivilDate, type Observer } from '../solar.ts';
import { declinationColor, SEASON } from './palette.ts';

const HAIRLINE = 'rgba(255,255,255,0.1)';
const BORDER = '#1c1c1f';

/** Azimuth is modular, so a curve straddling due north arrives as a 360° jump.
 *  Unwrap against the previous sample before doing any geometry. */
function unwrap(points: AnalemmaPoint[]) {
  let prev = points[0].azimuth;
  let offset = 0;
  return points.map((p) => {
    let d = p.azimuth - prev;
    if (d > 180) offset -= 360;
    else if (d < -180) offset += 360;
    prev = p.azimuth;
    return { ...p, x: p.azimuth + offset };
  });
}

const MARKERS = [
  { label: 'JUN 21', month: 6, day: 21 },
  { label: 'SEP 22', month: 9, day: 22 },
  { label: 'DEC 21', month: 12, day: 21 },
  { label: 'MAR 20', month: 3, day: 20 },
];

export function Analemma({
  year,
  minutes,
  observer,
  today,
}: {
  year: number;
  minutes: number;
  observer: Observer;
  today: CivilDate;
}) {
  const W = 460;
  const H = 300;
  const PAD = { l: 34, r: 14, t: 14, b: 24 };

  const pts = useMemo(() => unwrap(analemma(year, minutes, observer)), [year, minutes, observer]);

  const xs = pts.map((p) => p.x);
  const ys = pts.map((p) => p.altitude);
  const x0 = Math.min(...xs);
  const x1 = Math.max(...xs);
  const y0 = Math.min(...ys);
  const y1 = Math.max(...ys);
  // Pad the domain by 8% so the curve never touches the frame.
  const padX = (x1 - x0) * 0.08 || 1;
  const padY = (y1 - y0) * 0.08 || 1;
  const dx0 = x0 - padX;
  const dx1 = x1 + padX;
  const dy0 = y0 - padY;
  const dy1 = y1 + padY;

  const sx = (v: number) => PAD.l + ((v - dx0) / (dx1 - dx0)) * (W - PAD.l - PAD.r);
  const sy = (v: number) => H - PAD.b - ((v - dy0) / (dy1 - dy0)) * (H - PAD.t - PAD.b);

  const horizonInFrame = dy0 < 0 && dy1 > 0;

  const doyToday = dayOfYear(today);
  const cur = pts.find((p) => p.doy === doyToday) ?? pts[0];

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Analemma">
      <rect
        x={PAD.l}
        y={PAD.t}
        width={W - PAD.l - PAD.r}
        height={H - PAD.t - PAD.b}
        fill="none"
        stroke={BORDER}
      />
      {/* Altitude gridlines on multiples of 10°. */}
      {gridTicks(dy0, dy1, 10).map((v) => (
        <g key={`y${v}`}>
          <line x1={PAD.l} y1={sy(v)} x2={W - PAD.r} y2={sy(v)} stroke={HAIRLINE} strokeWidth={1} />
          <text x={PAD.l - 6} y={sy(v)} fill="var(--prdx-text-4)" fontSize={9} textAnchor="end" dominantBaseline="middle">
            {v}°
          </text>
        </g>
      ))}
      {/* Azimuth gridlines on multiples of 5°. */}
      {gridTicks(dx0, dx1, 5).map((v) => (
        <g key={`x${v}`}>
          <line x1={sx(v)} y1={PAD.t} x2={sx(v)} y2={H - PAD.b} stroke={HAIRLINE} strokeWidth={1} />
          <text x={sx(v)} y={H - PAD.b + 11} fill="var(--prdx-text-4)" fontSize={9} textAnchor="middle">
            {((v % 360) + 360) % 360}°
          </text>
        </g>
      ))}
      {horizonInFrame && (
        <>
          <line x1={PAD.l} y1={sy(0)} x2={W - PAD.r} y2={sy(0)} stroke="rgba(255,255,255,0.2)" strokeWidth={1} />
          <text x={W - PAD.r - 4} y={sy(0) - 4} fill="var(--prdx-text-3)" fontSize={9} textAnchor="end">
            HORIZON
          </text>
        </>
      )}

      {/* The curve, one short segment per day, coloured by declination. Drawing
          it per-day rather than as one stroke is what lets colour carry the
          season instead of a legend having to. */}
      {pts.slice(1).map((p, i) => {
        const a = pts[i];
        return (
          <line
            key={p.doy}
            x1={sx(a.x)}
            y1={sy(a.altitude)}
            x2={sx(p.x)}
            y2={sy(p.altitude)}
            stroke={declinationColor((a.declination + p.declination) / 2)}
            strokeWidth={1.75}
            strokeOpacity={p.below ? 0.3 : 1}
            strokeLinecap="round"
          />
        );
      })}

      {/* Solstices and equinoxes — the four dates that pin the shape. */}
      {MARKERS.map((m) => {
        const doy = dayOfYear({ year, month: m.month, day: m.day });
        const p = pts.find((q) => q.doy === doy);
        if (!p) return null;
        const px = sx(p.x);
        const py = sy(p.altitude);
        const right = px < W / 2;
        return (
          <g key={m.label}>
            <circle cx={px} cy={py} r={2} fill="var(--prdx-canvas)" stroke="rgba(255,255,255,0.55)" strokeWidth={1} />
            <text
              x={right ? px + 6 : px - 6}
              y={py}
              fill="var(--prdx-text-3)"
              fontSize={9}
              textAnchor={right ? 'start' : 'end'}
              dominantBaseline="middle"
            >
              {m.label}
            </text>
          </g>
        );
      })}

      {/* Today. White ring, matching the dome's sun marker. */}
      <circle cx={sx(cur.x)} cy={sy(cur.altitude)} r={5.5} fill="none" stroke="#ffffff" strokeWidth={1} strokeOpacity={0.6} />
      <circle cx={sx(cur.x)} cy={sy(cur.altitude)} r={2.2} fill="#ffffff" />
    </svg>
  );
}

/** Equation of time across the year — the horizontal cause of the figure-eight,
 *  shown on its own axis so the two lobes can be read off it directly. */
export function EqTimeStrip({ year, today }: { year: number; today: CivilDate }) {
  const W = 460;
  const H = 96;
  const PAD = { l: 34, r: 14, t: 10, b: 18 };

  const series = useMemo(() => {
    const n = daysInYear(year);
    return Array.from({ length: n }, (_, i) => {
      const doy = i + 1;
      const d = solarDay(julianDay(dateFromDayOfYear(year, doy)) + 0.5);
      return { doy, eqTime: d.eqTime, declination: d.declination };
    });
  }, [year]);

  const n = series.length;
  // ±20 rather than ±17: the November maximum reaches +16.5 and touching the
  // frame reads as clipping.
  const lim = 20;
  const sx = (doy: number) => PAD.l + ((doy - 1) / (n - 1)) * (W - PAD.l - PAD.r);
  const sy = (v: number) => H - PAD.b - ((v + lim) / (2 * lim)) * (H - PAD.t - PAD.b);

  const doyToday = dayOfYear(today);
  const cur = series[Math.min(doyToday, n) - 1];

  const MONTHS = ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'];

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Equation of time">
      <rect x={PAD.l} y={PAD.t} width={W - PAD.l - PAD.r} height={H - PAD.t - PAD.b} fill="none" stroke={BORDER} />
      {[-15, 0, 15].map((v) => (
        <g key={v}>
          <line
            x1={PAD.l}
            y1={sy(v)}
            x2={W - PAD.r}
            y2={sy(v)}
            stroke={v === 0 ? 'rgba(255,255,255,0.2)' : HAIRLINE}
            strokeWidth={1}
          />
          <text x={PAD.l - 6} y={sy(v)} fill="var(--prdx-text-4)" fontSize={9} textAnchor="end" dominantBaseline="middle">
            {v > 0 ? `+${v}` : v}
          </text>
        </g>
      ))}
      {MONTHS.map((m, i) => {
        const doy = dayOfYear({ year, month: i + 1, day: 1 });
        return (
          <g key={i}>
            <line x1={sx(doy)} y1={PAD.t} x2={sx(doy)} y2={H - PAD.b} stroke={HAIRLINE} strokeWidth={1} />
            <text x={sx(doy) + 2} y={H - PAD.b + 10} fill="var(--prdx-text-4)" fontSize={8}>
              {m}
            </text>
          </g>
        );
      })}
      {series.slice(1).map((p, i) => {
        const a = series[i];
        return (
          <line
            key={p.doy}
            x1={sx(a.doy)}
            y1={sy(a.eqTime)}
            x2={sx(p.doy)}
            y2={sy(p.eqTime)}
            stroke={declinationColor((a.declination + p.declination) / 2)}
            strokeWidth={1.6}
            strokeLinecap="round"
          />
        );
      })}
      <circle cx={sx(cur.doy)} cy={sy(cur.eqTime)} r={2.2} fill="#ffffff" />
      {/* No axis caption. It collided with the November maximum at one corner
          and the February minimum at the other, and the helper text under the
          panel already says the axis is minutes of sundial ahead of clock —
          density is the point, redundancy is not. */}
    </svg>
  );
}

/** Legend for the declination ramp. A gradient is permitted here because it is
 *  a data key, not chrome. */
export function SeasonKey() {
  return (
    <div className="flex items-center gap-2">
      <span className="text-[9px] uppercase text-[var(--prdx-text-4)]">DEC</span>
      <span
        className="h-1.5 flex-1 rounded-full"
        style={{ background: `linear-gradient(90deg, ${SEASON.december}, ${SEASON.equinox}, ${SEASON.june})` }}
      />
      <span className="text-[9px] uppercase text-[var(--prdx-text-4)]">JUN</span>
    </div>
  );
}

/** Nice round tick values inside a domain. */
function gridTicks(lo: number, hi: number, step: number) {
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(Math.round(v * 100) / 100);
  return out;
}
