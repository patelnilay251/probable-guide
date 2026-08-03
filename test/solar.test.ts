/* Verification harness for src/solar.ts
 *
 * Two kinds of check, and both are needed.
 *
 *   External — the value is fixed by something outside this codebase: the IAU
 *   obliquity constant, the published extremes of the equation of time, the
 *   perihelion distance. If these pass, the algorithm is right.
 *
 *   Invariant — the value is forced by geometry: day length at the equator,
 *   symmetry of rise and set about solar noon, the analemma closing on itself.
 *   These cannot confirm the algorithm is right, only that it is consistent.
 *
 * A harness with only the second kind measures nothing, which is the trap the
 * ditherwall crosshatch fell into: two implementations agreed with each other
 * and were both wrong by a third of the tonal range. So the externals come
 * first here, and they carry the weight.
 */

import {
  solarDay,
  solarPosition,
  julianDay,
  analemma,
  dateFromDayOfYear,
  daysInYear,
  type Observer,
} from '../src/solar.ts';

let pass = 0;
let fail = 0;
const failures: string[] = [];

function check(kind: 'ext' | 'inv', name: string, got: number, want: number, tol: number, unit = '') {
  const err = Math.abs(got - want);
  const ok = err <= tol;
  const line = `${ok ? 'ok  ' : 'FAIL'}  ${kind}  ${name.padEnd(46)} got ${got.toFixed(5).padStart(12)}${unit}  want ${want.toFixed(5)}±${tol}${unit}`;
  console.log(line);
  if (ok) pass++;
  else {
    fail++;
    failures.push(line);
  }
}

function assert(kind: 'ext' | 'inv', name: string, cond: boolean, detail = '') {
  const line = `${cond ? 'ok  ' : 'FAIL'}  ${kind}  ${name}${detail ? '  — ' + detail : ''}`;
  console.log(line);
  if (cond) pass++;
  else {
    fail++;
    failures.push(line);
  }
}

/* Find the day of year where f is extremal, plus the value there. */
function extremum(year: number, f: (doy: number) => number, dir: 'max' | 'min') {
  let bestDoy = 1;
  let bestVal = dir === 'max' ? -Infinity : Infinity;
  for (let doy = 1; doy <= daysInYear(year); doy++) {
    const v = f(doy);
    if (dir === 'max' ? v > bestVal : v < bestVal) {
      bestVal = v;
      bestDoy = doy;
    }
  }
  return { doy: bestDoy, value: bestVal };
}

const YEAR = 2025;
const eotOn = (doy: number) => solarDay(julianDay(dateFromDayOfYear(YEAR, doy)) + 0.5).eqTime;
const decOn = (doy: number) => solarDay(julianDay(dateFromDayOfYear(YEAR, doy)) + 0.5).declination;
const distOn = (doy: number) => solarDay(julianDay(dateFromDayOfYear(YEAR, doy)) + 0.5).distanceAU;
const doyOf = (m: number, d: number) =>
  Math.round(julianDay({ year: YEAR, month: m, day: d }) - julianDay({ year: YEAR, month: 1, day: 1 })) + 1;

console.log('\n─── EXTERNAL: values fixed outside this codebase ───\n');

// IAU mean obliquity at J2000.0 is 23° 26′ 21.448″ = 23.439291°. The corrected
// obliquity that declination actually uses differs by the nutation term,
// 0.00256·cos(125.04°) = −5.3″ at this epoch, so both are checked separately —
// comparing the corrected value against the constant would fail for a correct
// implementation.
check('ext', 'mean obliquity at J2000.0', solarDay(2451545.0).meanObliquity, 23.439291, 0.0005, '°');
check('ext', 'nutation term at J2000.0', (solarDay(2451545.0).obliquity - solarDay(2451545.0).meanObliquity) * 3600, -5.3, 0.3, '″');

// Published extremes of the equation of time. All four turning points, because
// the two secondary ones are what prove the obliquity term is present and
// correctly weighted against the eccentricity term — a solver with only one of
// the two causes still reproduces a single max and min.
const eotMax = extremum(YEAR, eotOn, 'max');
const eotMin = extremum(YEAR, eotOn, 'min');
check('ext', 'equation of time, annual max', eotMax.value, 16.55, 0.6, ' min');
check('ext', 'equation of time, annual max date (doy)', eotMax.doy, doyOf(11, 3), 3, ' d');
check('ext', 'equation of time, annual min', eotMin.value, -14.25, 0.6, ' min');
check('ext', 'equation of time, annual min date (doy)', eotMin.doy, doyOf(2, 11), 3, ' d');

const mayMax = extremum(YEAR, (d) => (d > doyOf(4, 1) && d < doyOf(6, 15) ? eotOn(d) : -Infinity), 'max');
const julMin = extremum(YEAR, (d) => (d > doyOf(6, 15) && d < doyOf(9, 1) ? eotOn(d) : Infinity), 'min');
check('ext', 'equation of time, May local max', mayMax.value, 3.68, 0.6, ' min');
check('ext', 'equation of time, May local max date (doy)', mayMax.doy, doyOf(5, 14), 4, ' d');
check('ext', 'equation of time, July local min', julMin.value, -6.5, 0.6, ' min');
check('ext', 'equation of time, July local min date (doy)', julMin.doy, doyOf(7, 26), 4, ' d');

// Axial tilt read off the solstices.
const decMax = extremum(YEAR, decOn, 'max');
const decMin = extremum(YEAR, decOn, 'min');
check('ext', 'declination at June solstice', decMax.value, 23.44, 0.03, '°');
check('ext', 'declination at December solstice', decMin.value, -23.44, 0.03, '°');
check('ext', 'June solstice date (doy)', decMax.doy, doyOf(6, 21), 1.5, ' d');
check('ext', 'December solstice date (doy)', decMin.doy, doyOf(12, 21), 1.5, ' d');

// Orbital distance at perihelion and aphelion, in AU.
const peri = extremum(YEAR, distOn, 'min');
const aphe = extremum(YEAR, distOn, 'max');
check('ext', 'perihelion distance', peri.value, 0.98329, 0.0004, ' AU');
check('ext', 'aphelion distance', aphe.value, 1.01671, 0.0004, ' AU');
check('ext', 'perihelion in early January (doy)', peri.doy, 3.5, 3.5, ' d');
check('ext', 'aphelion in early July (doy)', aphe.doy, 185, 4, ' d');

// Independent cross-check: Cooper's 1969 declination approximation is an
// unrelated formula — a single sine that ignores the equation of centre
// entirely. Duffie & Beckman put its accuracy at roughly ±1.5°, so the max-error
// bound is deliberately loose and only catches gross faults: a sign flip, a
// phase error, a factor of two.
//
// RMS is the check with actual discriminating power. Cooper's error is
// systematic rather than random, so a correct implementation lands near 0.4°;
// anything structurally wrong pushes this well past 1°, while max error could
// still look acceptable.
let worstCooper = 0;
let sumSq = 0;
for (let doy = 1; doy <= 365; doy++) {
  const cooper = 23.45 * Math.sin((((284 + doy) * 360) / 365) * (Math.PI / 180));
  const err = cooper - decOn(doy);
  worstCooper = Math.max(worstCooper, Math.abs(err));
  sumSq += err * err;
}
check('ext', 'max disagreement vs Cooper 1969', worstCooper, 0, 1.6, '°');
check('ext', 'RMS disagreement vs Cooper 1969', Math.sqrt(sumSq / 365), 0.4, 0.25, '°');

console.log('\n─── INVARIANT: forced by geometry ───\n');

const equator: Observer = { latitude: 0, longitude: 0, tzHours: 0 };
const london: Observer = { latitude: 51.4779, longitude: -0.0015, tzHours: 0 };
const svalbard: Observer = { latitude: 78.22, longitude: 15.63, tzHours: 1 };

// Solar noon at the prime meridian is 12:00 offset by exactly the equation of
// time. This is the definition, so it checks the plumbing rather than the model.
{
  const d = { year: YEAR, month: 3, day: 20 };
  const p = solarPosition(d, 720, equator);
  check('inv', 'solar noon at 0°E equals 720 − eqTime', p.solarNoon, 720 - p.eqTime, 0.02, ' min');
}

// Day length at the equator is ~12h all year. Refraction and the solar
// semi-diameter push it a few minutes over, uniformly.
{
  let min = Infinity;
  let max = -Infinity;
  for (let doy = 1; doy <= 365; doy++) {
    const len = solarPosition(dateFromDayOfYear(YEAR, doy), 720, equator).dayLength;
    min = Math.min(min, len);
    max = Math.max(max, len);
  }
  check('inv', 'equator day length, annual min', min, 727, 4, ' min');
  check('inv', 'equator day length, annual max', max, 729, 4, ' min');
  assert('inv', 'equator day length varies by under 5 min all year', max - min < 5, `${(max - min).toFixed(2)} min`);
}

// At the equinox the noon sun is overhead at the equator.
{
  const track = Array.from({ length: 1441 }, (_, m) => solarPosition({ year: YEAR, month: 3, day: 20 }, m, equator).altitudeGeometric);
  check('inv', 'peak altitude at equator on March equinox', Math.max(...track), 90, 0.5, '°');
}

// Rise and set straddle solar noon symmetrically.
{
  const p = solarPosition({ year: YEAR, month: 6, day: 21 }, 720, london);
  const mid = ((p.sunrise as number) + (p.sunset as number)) / 2;
  check('inv', 'London: midpoint of rise/set equals solar noon', mid, p.solarNoon, 0.02, ' min');
  check('inv', 'London: day length equals set − rise', p.dayLength, (p.sunset as number) - (p.sunrise as number), 0.02, ' min');
}

// Northern hemisphere, solar noon: the sun bears due south.
{
  const p = solarPosition({ year: YEAR, month: 6, day: 21 }, 720, london);
  const atNoon = solarPosition({ year: YEAR, month: 6, day: 21 }, p.solarNoon, london);
  check('inv', 'London: azimuth at solar noon is due south', atNoon.azimuth, 180, 0.3, '°');
  assert('inv', 'London: hour angle ≈ 0 at solar noon', Math.abs(atNoon.hourAngle) < 0.1, `${atNoon.hourAngle.toFixed(4)}°`);
}

// Polar day and polar night, above the Arctic Circle.
{
  const midwinter = solarPosition({ year: YEAR, month: 12, day: 21 }, 720, svalbard);
  const midsummer = solarPosition({ year: YEAR, month: 6, day: 21 }, 720, svalbard);
  assert('inv', 'Svalbard: polar night in December', midwinter.dayLength === 0 && midwinter.sunrise === null);
  assert('inv', 'Svalbard: midnight sun in June', midsummer.dayLength === 1440 && midsummer.sunrise === null);
  assert('inv', 'Svalbard: sun stays up all June solstice',
    Array.from({ length: 145 }, (_, i) => solarPosition({ year: YEAR, month: 6, day: 21 }, i * 10, svalbard).altitude).every((a) => a > 0));
}

// Refraction lifts the sun; it can never lower it.
{
  let ok = true;
  let maxLift = 0;
  for (let m = 0; m <= 1440; m += 5) {
    const p = solarPosition({ year: YEAR, month: 3, day: 20 }, m, london);
    if (p.altitude < p.altitudeGeometric - 1e-9) ok = false;
    maxLift = Math.max(maxLift, p.altitude - p.altitudeGeometric);
  }
  assert('inv', 'refraction never lowers the sun', ok);
  check('inv', 'max refraction lift near horizon', maxLift * 60, 29, 8, ' arcmin');
}

// The analemma is a closed curve: 1 Jan and 31 Dec land in nearly the same
// place. If the year did not close, a term would be accumulating drift.
{
  const a = analemma(YEAR, 720, london);
  const first = a[0];
  const last = a[a.length - 1];
  const gap = Math.hypot(first.azimuth - last.azimuth, first.altitude - last.altitude);
  check('inv', 'analemma closes (1 Jan vs 31 Dec separation)', gap, 0, 0.45, '°');

  // Four zero crossings of the equation of time, which is what makes it a
  // figure-eight rather than an oval.
  let crossings = 0;
  for (let i = 1; i < a.length; i++) {
    if (Math.sign(a[i].eqTime) !== Math.sign(a[i - 1].eqTime)) crossings++;
  }
  assert('inv', 'equation of time has 4 zero crossings per year', crossings === 4, `found ${crossings}`);

  // The crossover sits where the small lobe meets the large one. Its existence
  // is the qualitative signature of the two-cause model.
  const alts = a.map((p) => p.altitude);
  assert('inv', 'analemma spans a real altitude range', Math.max(...alts) - Math.min(...alts) > 40,
    `${(Math.max(...alts) - Math.min(...alts)).toFixed(2)}°`);
}

// Longitude and timezone trade off exactly: 15° of longitude is one hour.
{
  const a = solarPosition({ year: YEAR, month: 8, day: 3 }, 720, { latitude: 40, longitude: 0, tzHours: 0 });
  const b = solarPosition({ year: YEAR, month: 8, day: 3 }, 720, { latitude: 40, longitude: -15, tzHours: -1 });
  check('inv', '15° longitude = 1h timezone (altitude match)', a.altitude, b.altitude, 0.02, '°');
  check('inv', '15° longitude = 1h timezone (azimuth match)', a.azimuth, b.azimuth, 0.02, '°');
}

console.log('\n───────────────────────────────────────────────────');
console.log(`${pass} passed, ${fail} failed`);
if (fail) {
  console.log('\nfailures:');
  failures.forEach((f) => console.log('  ' + f));
  process.exit(1);
}
console.log('all checks passed\n');
