/** Live 5-day forecast from Open-Meteo (https://open-meteo.com), fetched by the browser so it works while our server sleeps. */
export const FORECAST_URL = 'https://api.open-meteo.com/v1/forecast?latitude=25.07&longitude=91.40'
  + '&daily=precipitation_sum,relative_humidity_2m_mean,wind_speed_10m_max&timezone=Asia%2FDhaka&forecast_days=5';
export const HEAVY_MM = 20; // the existing simple rule: 20 mm of rain in a day
const TIMEOUT_MS = 8000;
const CACHE_MS = 30 * 60 * 1000;
const CACHE_KEY = 'forecast';
const SAVED_MS = 24 * 3600 * 1000; // a saved copy older than this is never shown

export interface Day { date: string; rain: number; hum: number; wind: number }
/** saved: true when Open-Meteo failed and this is the last real forecast kept in this browser. */
export interface Forecast { at: number; days: Day[]; saved?: true }

const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);

/** Five complete days, or null if anything is missing: a partial forecast is never shown. */
export function parse(json: unknown): Day[] | null {
  const d = (json as { daily?: Record<string, unknown[]> } | null)?.daily;
  if (!d) return null;
  const { time, precipitation_sum: rain, relative_humidity_2m_mean: hum, wind_speed_10m_max: wind } = d;
  if (![time, rain, hum, wind].every(a => Array.isArray(a) && a.length === 5)) return null;
  const days = time.map((t, i) => ({ date: t as string, rain: rain[i] as number, hum: hum[i] as number, wind: wind[i] as number }));
  return days.every(x => typeof x.date === 'string' && num(x.rain) && num(x.hum) && num(x.wind)) ? days : null;
}

export const heavyDays = (days: Day[]): Day[] => days.filter(d => d.rain >= HEAVY_MM);

/** Short weekday name for an Open-Meteo date (already a Bangladesh date). */
export const weekday = (date: string, lang: 'en' | 'bn'): string =>
  new Date(`${date}T06:00:00Z`).toLocaleDateString(lang === 'bn' ? 'bn-BD' : 'en-GB', { weekday: 'short', timeZone: 'Asia/Dhaka' });

const toDaily = (days: unknown) => Array.isArray(days) && days.length === 5 ? {
  time: days.map(d => d?.date), precipitation_sum: days.map(d => d?.rain),
  relative_humidity_2m_mean: days.map(d => d?.hum), wind_speed_10m_max: days.map(d => d?.wind),
} : undefined;

function cached(now: number, maxAge = CACHE_MS): Forecast | null {
  try {
    const f = JSON.parse(localStorage.getItem(CACHE_KEY) ?? 'null') as Forecast | null;
    return f && num(f.at) && f.at <= now && now - f.at < maxAge && parse({ daily: toDaily(f.days) }) ? { at: f.at, days: f.days } : null;
  } catch { return null; } // storage blocked, missing or broken
}

/** The last real forecast if under 24 hours old, without days already past in Dhaka; null if none is left. */
function savedCopy(now: number): Forecast | null {
  const f = cached(now, SAVED_MS);
  const today = new Date(now).toLocaleDateString('en-CA', { timeZone: 'Asia/Dhaka' }); // YYYY-MM-DD
  const days = f?.days.filter(d => d.date >= today) ?? [];
  return f && days.length ? { at: f.at, days, saved: true } : null;
}

/** The forecast, from a fresh cache or Open-Meteo; if that fails, a saved copy under 24 hours old; else null. */
export async function fetchForecast(fetchFn: typeof fetch = fetch, now: () => number = Date.now, fresh = false): Promise<Forecast | null> {
  const hit = fresh ? null : cached(now());
  if (hit) return hit;
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), TIMEOUT_MS);
  try {
    const r = await fetchFn(FORECAST_URL, { signal: stop.signal });
    if (!r.ok) return savedCopy(now());
    const days = parse(await r.json());
    if (!days) return savedCopy(now());
    const f = { at: now(), days };
    try { localStorage.setItem(CACHE_KEY, JSON.stringify(f)); } catch { /* storage blocked: no cache */ }
    return f;
  } catch {
    return savedCopy(now());
  } finally {
    clearTimeout(timer);
  }
}
