/* Sun path dome — equidistant azimuthal projection.
   Zenith at the centre, horizon as the strong ring, and twilight carried out to
   −18° so the track visibly dips instead of being clipped flat at the edge.

   Derived component: there is no plot in the kit. Structure follows the laws —
   hairline geometry, micro-caps labels, and colour only on the data. */

import { useMemo } from 'react';
import { dayTrack, solarPosition, type CivilDate, type Observer } from '../solar.ts';
import { SEASON, segments } from './palette.ts';

const SIZE = 460;
const R = 196;
const CX = SIZE / 2;
const CY = SIZE / 2;

/** Altitude floor of the projection. −18° is astronomical twilight: the point
 *  where the sky is as dark as it gets. */
const FLOOR = -18;
const rFor = (alt: number) => ((90 - alt) / (90 - FLOOR)) * R;

const project = (az: number, alt: number) => {
  const r = rFor(alt);
  const t = (az - 90) * (Math.PI / 180);
  return [CX + r * Math.cos(t), CY + r * Math.sin(t)] as const;
};

const path = (pts: { azimuth: number; altitude: number }[]) =>
  pts.map((p, i) => `${i ? 'L' : 'M'}${project(p.azimuth, p.altitude).map((n) => n.toFixed(2)).join(',')}`).join('');

const HAIRLINE = 'rgba(255,255,255,0.1)';
const BORDER = '#1c1c1f';

/** The three dates that define the envelope every other day falls inside. */
const REFERENCE = [
  { label: 'JUN 21', date: { month: 6, day: 21 }, color: SEASON.june },
  { label: 'MAR 20', date: { month: 3, day: 20 }, color: SEASON.equinox },
  { label: 'DEC 21', date: { month: 12, day: 21 }, color: SEASON.december },
];

export default function SunDome({
  date,
  minutes,
  observer,
}: {
  date: CivilDate;
  minutes: number;
  observer: Observer;
}) {
  const today = useMemo(() => dayTrack(date, observer, 4), [date, observer]);
  const refs = useMemo(
    () =>
      REFERENCE.map((r) => ({
        ...r,
        track: dayTrack({ year: date.year, ...r.date }, observer, 6),
      })),
    [date.year, observer]
  );
  const now = useMemo(() => solarPosition(date, minutes, observer), [date, minutes, observer]);

  const inFrame = (p: { altitude: number }) => p.altitude >= FLOOR;
  const above = (p: { altitude: number }) => p.altitude >= 0;

  const rHorizon = rFor(0);
  const sunVisible = now.altitude >= FLOOR;
  const [sx, sy] = project(now.azimuth, Math.max(now.altitude, FLOOR));

  return (
    <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="w-full" role="img" aria-label="Sun path dome">
      {/* Twilight rings, drawn before the horizon so the horizon reads on top. */}
      {[-6, -12, -18].map((a) => (
        <circle key={a} cx={CX} cy={CY} r={rFor(a)} fill="none" stroke={BORDER} strokeWidth={1} />
      ))}
      {/* No ground fill. An earlier version tinted the below-horizon annulus,
          which read as a large soft disc competing with the tracks for
          attention — the twilight rings already say where the horizon is. */}

      {/* Altitude rings every 15°, labelled on the meridian. */}
      {[15, 30, 45, 60, 75].map((a) => (
        <circle key={a} cx={CX} cy={CY} r={rFor(a)} fill="none" stroke={HAIRLINE} strokeWidth={1} />
      ))}
      {/* Azimuth spokes every 30°. */}
      {Array.from({ length: 12 }, (_, i) => i * 30).map((az) => {
        const [x1, y1] = project(az, 90);
        const [x2, y2] = project(az, FLOOR);
        return <line key={az} x1={x1} y1={y1} x2={x2} y2={y2} stroke={HAIRLINE} strokeWidth={1} />;
      })}
      {/* Horizon — the one line that carries structure. */}
      <circle cx={CX} cy={CY} r={rHorizon} fill="none" stroke="rgba(255,255,255,0.2)" strokeWidth={1} />

      {/* Reference days: the envelope of the sun's whole year. Split above and
          below the horizon rather than dashing a whole segment, so the daylight
          part of each arc stays solid and legible. */}
      {refs.map((r) => (
        <g key={r.label}>
          {segments(r.track, above).map((seg, i) => (
            <path key={`a${i}`} d={path(seg)} fill="none" stroke={r.color} strokeWidth={1.25} strokeOpacity={0.85} />
          ))}
          {segments(r.track, (p) => inFrame(p) && p.altitude < 0).map((seg, i) => (
            <path
              key={`b${i}`}
              d={path(seg)}
              fill="none"
              stroke={r.color}
              strokeWidth={1}
              strokeOpacity={0.28}
              strokeDasharray="2 3"
            />
          ))}
        </g>
      ))}

      {/* Today. White, because it is the value being read — not a series. */}
      {segments(today, inFrame).map((seg, i) => (
        <g key={i}>
          <path d={path(seg.filter(above))} fill="none" stroke="#ffffff" strokeWidth={1.5} />
          {segments(seg, (p) => p.altitude < 0).map((s, j) => (
            <path key={j} d={path(s)} fill="none" stroke="#ffffff" strokeOpacity={0.22} strokeWidth={1} strokeDasharray="2 3" />
          ))}
        </g>
      ))}

      {/* Hour marks along today's track, on the hour. */}
      {today
        .filter((p) => p.minutes % 60 === 0 && p.altitude >= 0)
        .map((p) => {
          const [x, y] = project(p.azimuth, p.altitude);
          return <circle key={p.minutes} cx={x} cy={y} r={1.4} fill="rgba(255,255,255,0.45)" />;
        })}

      {/* The sun now. A ring plus a dot — geometry, not an icon. */}
      {sunVisible && (
        <>
          <circle cx={sx} cy={sy} r={6.5} fill="none" stroke="#ffffff" strokeWidth={1} strokeOpacity={now.altitude >= 0 ? 0.55 : 0.25} />
          <circle cx={sx} cy={sy} r={2.6} fill="#ffffff" fillOpacity={now.altitude >= 0 ? 1 : 0.35} />
        </>
      )}

      {/* Cardinals. Text, per law 8. */}
      {[
        ['N', 0],
        ['E', 90],
        ['S', 180],
        ['W', 270],
      ].map(([label, az]) => {
        const [x, y] = project(az as number, FLOOR);
        const k = 1 + 15 / rFor(FLOOR);
        return (
          <text
            key={label}
            x={CX + (x - CX) * k}
            y={CY + (y - CY) * k}
            fill="var(--prdx-text-3)"
            fontSize={10}
            fontWeight={500}
            textAnchor="middle"
            dominantBaseline="middle"
          >
            {label}
          </text>
        );
      })}
      {/* Altitude ring labels, stacked up the north meridian. */}
      {[30, 60].map((a) => (
        <text key={a} x={CX + 4} y={CY - rFor(a)} fill="var(--prdx-text-4)" fontSize={9} dominantBaseline="middle">
          {a}°
        </text>
      ))}
    </svg>
  );
}
