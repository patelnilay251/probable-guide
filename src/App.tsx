import { useMemo, useState } from 'react';
import {
  Badge,
  Canvas,
  Column,
  DataTable,
  Field,
  HelperText,
  Input,
  Panel,
  Row,
  Select,
  StatRow,
  TextTabs,
  TickSlider,
} from './prdx-kit.tsx';
import {
  analemma,
  compass,
  dateFromDayOfYear,
  dayOfYear,
  daysInYear,
  hhmm,
  hoursMinutes,
  signedMinSec,
  solarPosition,
  type CivilDate,
  type Observer,
} from './solar.ts';
import SunDome from './plots/SunDome.tsx';
import { Analemma, EqTimeStrip, SeasonKey } from './plots/Analemma.tsx';

/* Standard offsets, no daylight saving. The timezone is a field the operator
   sets, not something inferred — an instrument should not quietly apply a
   political rule to a physical measurement. */
const STATIONS = [
  { name: 'BOSTON', latitude: 42.3601, longitude: -71.0589, tzHours: -5 },
  { name: 'LONDON', latitude: 51.5074, longitude: -0.1278, tzHours: 0 },
  { name: 'REYKJAVÍK', latitude: 64.1466, longitude: -21.9426, tzHours: 0 },
  { name: 'LONGYEARBYEN', latitude: 78.2232, longitude: 15.6267, tzHours: 1 },
  { name: 'QUITO', latitude: -0.1807, longitude: -78.4678, tzHours: -5 },
  { name: 'SINGAPORE', latitude: 1.3521, longitude: 103.8198, tzHours: 8 },
  { name: 'SYDNEY', latitude: -33.8688, longitude: 151.2093, tzHours: 10 },
];

const fmtDate = ({ year, month, day }: CivilDate) =>
  `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;

const parseDate = (s: string): CivilDate | null => {
  const m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s.trim());
  if (!m) return null;
  const [year, month, day] = [Number(m[1]), Number(m[2]), Number(m[3])];
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  return { year, month, day };
};

/** UT offset is a discrete choice from a fixed set, so it is a picker rather
 *  than a slider. A tick array would imply the value is continuous. */
const TZ_OPTIONS = Array.from({ length: 27 }, (_, i) => i - 12);
const tzLabel = (h: number) => `UTC${h < 0 ? '−' : '+'}${String(Math.abs(h)).padStart(2, '0')}:00`;

const CARDINAL_DATES = [
  { label: 'MAR 20', month: 3, day: 20 },
  { label: 'JUN 21', month: 6, day: 21 },
  { label: 'SEP 22', month: 9, day: 22 },
  { label: 'DEC 21', month: 12, day: 21 },
];

export default function App() {
  const [station, setStation] = useState<string | null>('BOSTON');
  const [observer, setObserver] = useState<Observer>({
    latitude: 42.3601,
    longitude: -71.0589,
    tzHours: -5,
  });
  const [date, setDate] = useState<CivilDate>({ year: 2025, month: 8, day: 3 });
  const [dateText, setDateText] = useState('2025-08-03');
  const [minutes, setMinutes] = useState(13 * 60 + 20);
  const [view, setView] = useState('DOME');

  const sun = useMemo(() => solarPosition(date, minutes, observer), [date, minutes, observer]);

  const selectStation = (s: (typeof STATIONS)[number]) => {
    setStation(s.name);
    setObserver({ latitude: s.latitude, longitude: s.longitude, tzHours: s.tzHours });
  };

  /** Editing a coordinate by hand detaches from the preset, so the accent stops
   *  claiming a station the numbers no longer describe. */
  const editObserver = (patch: Partial<Observer>) => {
    setObserver((o) => ({ ...o, ...patch }));
    setStation(null);
  };

  const setDoy = (doy: number) => {
    const d = dateFromDayOfYear(date.year, Math.max(1, Math.min(daysInYear(date.year), doy)));
    setDate(d);
    setDateText(fmtDate(d));
  };

  /* Live self-check. Three identities that must hold for any input; shown as
     residuals rather than a green tick, because a number you can watch drift is
     worth more than a boolean. */
  const checks = useMemo(() => {
    // Uses eqTimeNoon, the epoch solarNoon was actually derived from. Checking
    // against sun.eqTime — the value at the requested instant — leaves a
    // residual of up to a second that looks like a fault and is not one.
    const noonIdentity = Math.abs(sun.solarNoon - (720 - 4 * observer.longitude - sun.eqTimeNoon + observer.tzHours * 60)) * 60;
    const symmetry =
      sun.sunrise !== null && sun.sunset !== null
        ? Math.abs((sun.sunrise + sun.sunset) / 2 - sun.solarNoon) * 60
        : 0;
    const a = analemma(date.year, minutes, observer);
    const closure = Math.hypot(a[0].azimuth - a[a.length - 1].azimuth, a[0].altitude - a[a.length - 1].altitude);
    return {
      noonIdentity,
      symmetry,
      closure,
      ok: noonIdentity < 1 && symmetry < 1 && closure < 0.5,
    };
  }, [sun, observer, date.year, minutes]);

  const cardinal = useMemo(
    () =>
      CARDINAL_DATES.map((c) => {
        const d = { year: date.year, month: c.month, day: c.day };
        const noon = solarPosition(d, 720, observer);
        const peak = solarPosition(d, noon.solarNoon, observer);
        return [
          c.label,
          `${peak.altitude.toFixed(1)}°`,
          noon.dayLength === 1440 ? '24h' : noon.dayLength === 0 ? '0h' : hoursMinutes(noon.dayLength),
        ];
      }),
    [date.year, observer]
  );

  const polar = sun.sunrise === null;

  return (
    <Canvas className="flex justify-center p-6">
      <div className="flex gap-6">
        {/* ── controls ────────────────────────────────────────────── */}
        <Column>
          <Panel title="Station" meta={station ? undefined : 'custom'}>
            <div className="flex flex-col gap-1.5">
              {STATIONS.map((s) => (
                <Row key={s.name} label={s.name} active={station === s.name} onClick={() => selectStation(s)} />
              ))}
            </div>
          </Panel>

          <Panel title="Observer">
            <Field label="Latitude" hint="°N">
              <Input
                value={String(observer.latitude)}
                onChange={(v) => {
                  const n = Number(v);
                  if (Number.isFinite(n) && Math.abs(n) <= 90) editObserver({ latitude: n });
                }}
              />
            </Field>
            <Field label="Longitude" hint="°E">
              <Input
                value={String(observer.longitude)}
                onChange={(v) => {
                  const n = Number(v);
                  if (Number.isFinite(n) && Math.abs(n) <= 180) editObserver({ longitude: n });
                }}
              />
            </Field>
            <Field label="UT offset">
              <Select
                value={tzLabel(observer.tzHours)}
                options={TZ_OPTIONS.map(tzLabel)}
                onChange={(v) => editObserver({ tzHours: TZ_OPTIONS[TZ_OPTIONS.map(tzLabel).indexOf(v)] })}
              />
            </Field>
            <HelperText>Standard offset. No daylight saving is applied.</HelperText>
          </Panel>

          <Panel title="Instant">
            <Field label="Date" hint="yyyy-mm-dd">
              <Input
                value={dateText}
                onChange={(v) => {
                  setDateText(v);
                  const d = parseDate(v);
                  if (d) setDate(d);
                }}
              />
            </Field>
            <TickSlider
              label="Day of year"
              value={dayOfYear(date)}
              max={daysInYear(date.year)}
              ticks={44}
              display={`${dayOfYear(date)} / ${daysInYear(date.year)}`}
              onChange={setDoy}
            />
            <TickSlider
              label="Local clock"
              value={minutes}
              max={1439}
              ticks={44}
              display={hhmm(minutes)}
              onChange={setMinutes}
            />
          </Panel>
        </Column>

        {/* ── the sky ─────────────────────────────────────────────── */}
        <div className="flex w-[492px] shrink-0 flex-col gap-6">
          <Panel
            title={view === 'DOME' ? 'Sun path' : 'Analemma'}
            meta={view === 'DOME' ? fmtDate(date) : `${date.year} · ${hhmm(minutes)}`}
          >
            {/* TextTabs justifies its options apart across the full width, which
                with two of them lands one at each edge. Constrained so they read
                as a pair. */}
            <div className="-ml-4 w-32">
              <TextTabs options={['DOME', 'YEAR']} value={view} onChange={setView} />
            </div>
            {view === 'DOME' ? (
              <>
                <SunDome date={date} minutes={minutes} observer={observer} />
                <HelperText>
                  Zenith at centre, horizon the bright ring, twilight carried to −18°. Dashed runs are below the
                  horizon. Dots mark each hour. The three coloured arcs are the solstices and the equinox — every
                  other day of the year falls between them.
                </HelperText>
              </>
            ) : (
              <>
                <Analemma year={date.year} minutes={minutes} observer={observer} today={date} />
                <SeasonKey />
                <HelperText>
                  The sun's position at {hhmm(minutes)} on every day of {date.year}. It is a figure-eight and not an
                  oval because two independent things act at once: the orbit is an ellipse, so the earth sweeps
                  unevenly, and the axis is tilted, so apparent motion runs oblique to the equator. Either cause
                  alone would draw a single loop.
                </HelperText>
              </>
            )}
          </Panel>

          {/* Kept out of the YEAR tab and given its own panel: it explains the
              analemma's horizontal axis, and it is worth reading while looking
              at the dome too. */}
          <Panel title="Equation of time" meta={signedMinSec(sun.eqTime)}>
            <EqTimeStrip year={date.year} today={date} />
            <HelperText>
              How far a sundial runs ahead of a clock across the year. The two lobes are the two causes: the wide
              swing is the tilted axis, the narrower one the elliptical orbit. Its four zero crossings are why the
              analemma closes into a figure-eight.
            </HelperText>
          </Panel>

          {/* Grouped with the other year-scale content rather than with the
              instant readouts on the right, which also evens the columns. */}
          <Panel title="Year" meta="at solar noon">
            <DataTable columns={['Date', 'Peak altitude', 'Day length']} rows={cardinal} align={['left', 'right', 'right']} />
          </Panel>
        </div>

        {/* ── readouts ────────────────────────────────────────────── */}
        <Column>
          <Panel title="Position" meta={sun.altitude >= 0 ? 'up' : 'down'}>
            <div className="flex flex-col">
              <StatRow label="Altitude" value={`${sun.altitude.toFixed(2)}°`} />
              <StatRow label="Azimuth" value={`${sun.azimuth.toFixed(2)}°`} />
              <StatRow label="Bearing" value={compass(sun.azimuth)} />
              <StatRow label="Hour angle" value={`${sun.hourAngle.toFixed(2)}°`} />
              <StatRow label="Refraction" value={`${((sun.altitude - sun.altitudeGeometric) * 60).toFixed(1)}′`} />
            </div>
          </Panel>

          <Panel title="Ephemeris">
            <div className="flex flex-col">
              <StatRow label="Declination" value={`${sun.declination.toFixed(3)}°`} />
              <StatRow label="Eq. of time" value={signedMinSec(sun.eqTime)} />
              <StatRow label="Distance" value={`${sun.distanceAU.toFixed(5)} AU`} />
              <StatRow label="Obliquity" value={`${sun.obliquity.toFixed(4)}°`} />
            </div>
          </Panel>

          <Panel title="Day" meta={polar ? (sun.dayLength ? 'midnight sun' : 'polar night') : undefined}>
            <div className="flex flex-col">
              <StatRow label="Sunrise" value={hhmm(sun.sunrise)} />
              <StatRow label="Solar noon" value={hhmm(sun.solarNoon)} />
              <StatRow label="Sunset" value={hhmm(sun.sunset)} />
              <StatRow
                label="Day length"
                value={sun.dayLength === 1440 ? '24h 00m' : sun.dayLength === 0 ? '0h 00m' : hoursMinutes(sun.dayLength)}
              />
            </div>
          </Panel>

          <Panel title="Self-check" meta={<Badge tone={checks.ok ? 'accent' : 'muted'}>{checks.ok ? 'pass' : 'drift'}</Badge>}>
            <div className="flex flex-col">
              <StatRow label="Noon identity" value={`${checks.noonIdentity.toFixed(3)} s`} />
              <StatRow label="Rise/set symmetry" value={`${checks.symmetry.toFixed(3)} s`} />
              <StatRow label="Analemma closure" value={`${checks.closure.toFixed(3)}°`} />
            </div>
            <HelperText>
              Three identities recomputed on every input. Residuals, not a tick — a number you can watch drift is
              worth more than a boolean. The full harness of 39 checks, twenty of them against published values,
              runs offline.
            </HelperText>
          </Panel>
        </Column>
      </div>
    </Canvas>
  );
}
