/* Solar position — NOAA's implementation of the Meeus low-precision algorithm.
   Accurate to roughly ±0.01° in declination and ±0.1 min in the equation of
   time over 1800–2200, which is far below the resolution of any readout here.

   Angles are degrees at the boundary and radians only inside the trig, because
   mixing the two is the single most common way this algorithm goes wrong. */

const RAD = Math.PI / 180;
const DEG = 180 / Math.PI;

const sin = (d: number) => Math.sin(d * RAD);
const cos = (d: number) => Math.cos(d * RAD);
const tan = (d: number) => Math.tan(d * RAD);
const asin = (x: number) => Math.asin(x) * DEG;
const acos = (x: number) => Math.acos(Math.min(1, Math.max(-1, x))) * DEG;

/** Positive modulo — JS `%` keeps the sign of the dividend, which breaks
 *  longitude wrapping for dates before J2000. */
const mod = (x: number, m: number) => ((x % m) + m) % m;

export interface CivilDate {
  year: number;
  month: number; // 1-12
  day: number;   // 1-31
}

/** Julian Day at 00:00 UT on a Gregorian calendar date. Ends in .5 because JD
 *  epochs at noon, not midnight. */
export function julianDay({ year, month, day }: CivilDate): number {
  let y = year;
  let m = month;
  if (m <= 2) {
    y -= 1;
    m += 12;
  }
  const A = Math.floor(y / 100);
  const B = 2 - A + Math.floor(A / 4);
  return (
    Math.floor(365.25 * (y + 4716)) +
    Math.floor(30.6001 * (m + 1)) +
    day +
    B -
    1524.5
  );
}

/** Julian centuries since J2000.0. Every series below is expanded in this. */
const julianCentury = (jd: number) => (jd - 2451545.0) / 36525;

/* ---- orbital elements, all functions of Julian century ---- */

const geomMeanLongSun = (t: number) =>
  mod(280.46646 + t * (36000.76983 + t * 0.0003032), 360);

const geomMeanAnomalySun = (t: number) =>
  357.52911 + t * (35999.05029 - 0.0001537 * t);

const eccentricity = (t: number) =>
  0.016708634 - t * (0.000042037 + 0.0000001267 * t);

/** Equation of the centre — the correction from mean to true anomaly that
 *  exists because the orbit is an ellipse, not a circle. One of the two causes
 *  of the analemma. */
const eqOfCentre = (t: number, M: number) =>
  sin(M) * (1.914602 - t * (0.004817 + 0.000014 * t)) +
  sin(2 * M) * (0.019993 - 0.000101 * t) +
  sin(3 * M) * 0.000289;

/** Mean obliquity of the ecliptic — the axial tilt. The other cause of the
 *  analemma, and the reason declination swings at all. */
const meanObliquity = (t: number) =>
  23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60;

const obliquityCorrected = (t: number) =>
  meanObliquity(t) + 0.00256 * cos(125.04 - 1934.136 * t);

export interface SolarDay {
  /** Sun declination, degrees. Positive north. */
  declination: number;
  /** Equation of time, minutes. Positive when a sundial runs ahead of a clock. */
  eqTime: number;
  /** Earth–Sun distance, AU. */
  distanceAU: number;
  /** Apparent ecliptic longitude, degrees. */
  apparentLongitude: number;
  /** Obliquity including the nutation term. This is what declination uses. */
  obliquity: number;
  /** Mean obliquity, before nutation. Equals the IAU constant at J2000.0. */
  meanObliquity: number;
}

/** The quantities that depend only on the date, evaluated at a given JD. */
export function solarDay(jd: number): SolarDay {
  const t = julianCentury(jd);
  const L0 = geomMeanLongSun(t);
  const M = geomMeanAnomalySun(t);
  const e = eccentricity(t);
  const C = eqOfCentre(t, M);

  const trueLong = L0 + C;
  const trueAnomaly = M + C;
  const distanceAU =
    (1.000001018 * (1 - e * e)) / (1 + e * cos(trueAnomaly));

  // Apparent longitude folds in nutation and aberration.
  const appLong = trueLong - 0.00569 - 0.00478 * sin(125.04 - 1934.136 * t);
  const obliq = obliquityCorrected(t);

  const declination = asin(sin(obliq) * sin(appLong));

  // Equation of time, via the small-angle expansion NOAA uses. varY is
  // tan²(ε/2), the obliquity's contribution.
  const varY = tan(obliq / 2) * tan(obliq / 2);
  const eqTime =
    4 *
    DEG *
    (varY * sin(2 * L0) -
      2 * e * sin(M) +
      4 * e * varY * sin(M) * cos(2 * L0) -
      0.5 * varY * varY * sin(4 * L0) -
      1.25 * e * e * sin(2 * M));

  return {
    declination,
    eqTime,
    distanceAU,
    apparentLongitude: appLong,
    obliquity: obliq,
    meanObliquity: meanObliquity(t),
  };
}

export interface SolarPosition extends SolarDay {
  /** Degrees above the horizon, corrected for atmospheric refraction. */
  altitude: number;
  /** Degrees above the horizon, geometric. Differs by ~34' at the horizon. */
  altitudeGeometric: number;
  /** Degrees clockwise from true north. */
  azimuth: number;
  /** Hour angle, degrees. Negative before local solar noon. */
  hourAngle: number;
  /** Minutes after local midnight. */
  solarNoon: number;
  /** The equation of time at local solar noon, which is the value solarNoon,
   *  sunrise and sunset were derived from. `eqTime` is the value at the
   *  requested instant instead, and the two differ by up to a second or so
   *  across a day — enough to make a naive identity check look broken. */
  eqTimeNoon: number;
  /** Minutes after local midnight, or null on a polar day/night. */
  sunrise: number | null;
  sunset: number | null;
  /** Minutes. 1440 on a polar day, 0 on a polar night. */
  dayLength: number;
}

/** Atmospheric refraction, arcminutes → degrees. Bennett-style piecewise fit;
 *  this is why the sun is visibly up when it is geometrically below. */
function refraction(elev: number): number {
  if (elev > 85) return 0;
  const te = tan(elev);
  let arcsec: number;
  if (elev > 5) {
    arcsec = 58.1 / te - 0.07 / te ** 3 + 0.000086 / te ** 5;
  } else if (elev > -0.575) {
    arcsec = 1735 + elev * (-518.2 + elev * (103.4 + elev * (-12.79 + elev * 0.711)));
  } else {
    arcsec = -20.772 / te;
  }
  return arcsec / 3600;
}

/** Zenith of the sun's upper limb at apparent rise/set: 90° plus refraction at
 *  the horizon plus semi-diameter. The standard 90.833°. */
const RISE_SET_ZENITH = 90.833;

export interface Observer {
  latitude: number;   // degrees, positive north
  longitude: number;  // degrees, positive east
  tzHours: number;    // offset from UT
}

/**
 * Full solar position for an observer at a local clock time.
 * @param minutes minutes after local midnight
 */
export function solarPosition(
  date: CivilDate,
  minutes: number,
  obs: Observer
): SolarPosition {
  const { latitude: lat, longitude: lon, tzHours: tz } = obs;
  const jd0 = julianDay(date);

  // Date-dependent terms are evaluated at local solar noon rather than at the
  // requested instant, which is what makes sunrise and sunset consistent with
  // each other across the day instead of drifting by a few seconds.
  const noonJd = jd0 + 0.5 - lon / 360 - tz / 24;
  const day = solarDay(noonJd);

  const solarNoon = 720 - 4 * lon - day.eqTime + tz * 60;

  // Hour angle at rise/set. Out of domain means the sun never crosses the
  // horizon on this date at this latitude.
  const cosH =
    cos(RISE_SET_ZENITH) / (cos(lat) * cos(day.declination)) -
    tan(lat) * tan(day.declination);

  let sunrise: number | null = null;
  let sunset: number | null = null;
  let dayLength: number;
  if (cosH >= -1 && cosH <= 1) {
    const h = acos(cosH);
    sunrise = solarNoon - h * 4;
    sunset = solarNoon + h * 4;
    dayLength = h * 8;
  } else {
    // cosH < -1 → sun always up; cosH > 1 → always down.
    dayLength = cosH < -1 ? 1440 : 0;
  }

  // Position at the requested instant.
  const jd = jd0 + minutes / 1440 - tz / 24;
  const inst = solarDay(jd);

  const trueSolarTime = mod(minutes + inst.eqTime + 4 * lon - 60 * tz, 1440);
  let hourAngle = trueSolarTime / 4 - 180;
  if (hourAngle < -180) hourAngle += 360;

  const zenith = acos(
    sin(lat) * sin(inst.declination) +
      cos(lat) * cos(inst.declination) * cos(hourAngle)
  );
  const altitudeGeometric = 90 - zenith;
  const altitude = altitudeGeometric + refraction(altitudeGeometric);

  // Azimuth is undefined at the poles of the horizon system; clamp keeps it
  // finite when the sun is exactly overhead.
  const denom = cos(lat) * sin(zenith);
  let azimuth: number;
  if (Math.abs(denom) < 1e-9) {
    azimuth = inst.declination > lat ? 0 : 180;
  } else {
    const a = acos((sin(lat) * cos(zenith) - sin(inst.declination)) / denom);
    azimuth = hourAngle > 0 ? mod(a + 180, 360) : mod(540 - a, 360);
  }

  return {
    ...inst,
    altitude,
    altitudeGeometric,
    azimuth,
    hourAngle,
    solarNoon,
    eqTimeNoon: day.eqTime,
    sunrise,
    sunset,
    dayLength,
  };
}

/* ---- helpers the interface needs ---- */

export const dayOfYear = ({ year, month, day }: CivilDate) =>
  Math.round(julianDay({ year, month, day }) - julianDay({ year, month: 1, day: 1 })) + 1;

export function dateFromDayOfYear(year: number, doy: number): CivilDate {
  const d = new Date(Date.UTC(year, 0, 1));
  d.setUTCDate(doy);
  return { year: d.getUTCFullYear(), month: d.getUTCMonth() + 1, day: d.getUTCDate() };
}

export const isLeap = (y: number) => (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
export const daysInYear = (y: number) => (isLeap(y) ? 366 : 365);

/** Minutes after midnight → HH:MM. Null renders as a dash, not "00:00", so a
 *  polar night is never mistaken for midnight. */
export function hhmm(min: number | null): string {
  if (min === null || !Number.isFinite(min)) return '——:——';
  const m = mod(Math.round(min), 1440);
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
}

export function hoursMinutes(min: number): string {
  const m = Math.round(min);
  return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}m`;
}

/** Signed minutes → +MM:SS, for the equation of time. */
export function signedMinSec(minutes: number): string {
  const sign = minutes < 0 ? '−' : '+';
  const total = Math.round(Math.abs(minutes) * 60);
  return `${sign}${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
}

/** Compass point for an azimuth. 16 points is the most a 10px readout can
 *  carry without becoming noise. */
const POINTS = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
export const compass = (az: number) => POINTS[Math.round(mod(az, 360) / 22.5) % 16];

/** One analemma sample: where the sun sits at the same clock time each day. */
export interface AnalemmaPoint {
  doy: number;
  date: CivilDate;
  azimuth: number;
  altitude: number;
  declination: number;
  eqTime: number;
  /** True when the sun is below the horizon at this clock time. */
  below: boolean;
}

/** The figure-eight. Sampling every day rather than every few days matters:
 *  the crossover point is where the two lobes are closest and a coarse sample
 *  makes it look like a cusp. */
export function analemma(year: number, minutes: number, obs: Observer): AnalemmaPoint[] {
  const out: AnalemmaPoint[] = [];
  for (let doy = 1; doy <= daysInYear(year); doy++) {
    const date = dateFromDayOfYear(year, doy);
    const p = solarPosition(date, minutes, obs);
    out.push({
      doy,
      date,
      azimuth: p.azimuth,
      altitude: p.altitude,
      declination: p.declination,
      eqTime: p.eqTime,
      below: p.altitude < 0,
    });
  }
  return out;
}

/** The sun's track across one day, for the dome plot. */
export function dayTrack(date: CivilDate, obs: Observer, stepMinutes = 4) {
  const out: { minutes: number; azimuth: number; altitude: number }[] = [];
  for (let m = 0; m <= 1440; m += stepMinutes) {
    const p = solarPosition(date, m, obs);
    out.push({ minutes: m, azimuth: p.azimuth, altitude: p.altitude });
  }
  return out;
}
