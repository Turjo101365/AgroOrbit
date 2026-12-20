// Run: npm test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fetchForecast, heavyDays, parse, weekday } from '../src/weather.ts';

const reply = (rain: (number | null)[]) => ({
  daily: {
    time: ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'],
    precipitation_sum: rain,
    relative_humidity_2m_mean: [79, 80, 90, 85, 70],
    wind_speed_10m_max: [4, 12.5, 20, 8, 6],
  },
});

test('dry week: five days parsed, no heavy-rain day', () => {
  const days = parse(reply([0, 0, 1.2, 0, 0]))!;
  assert.equal(days.length, 5);
  assert.deepEqual(days[2], { date: '2026-12-22', rain: 1.2, hum: 90, wind: 20 });
  assert.deepEqual(heavyDays(days), []);
});

test('wet week: only the days reaching 20 mm are flagged', () => {
  const days = parse(reply([0, 38, 19.9, 20, 3]))!;
  assert.deepEqual(heavyDays(days).map(d => d.date), ['2026-12-21', '2026-12-23']);
});

test('a missing value or a short reply makes the whole forecast unavailable', () => {
  assert.equal(parse(reply([0, null, 0, 0, 0])), null);
  assert.equal(parse({ daily: { ...reply([0, 0, 0, 0, 0]).daily, time: ['2026-12-20'] } }), null);
  assert.equal(parse({}), null);
  assert.equal(parse(null), null);
});

test('failed request or bad status gives null, never example numbers', async () => {
  assert.equal(await fetchForecast(async () => { throw new Error('offline'); }), null);
  assert.equal(await fetchForecast(async () => new Response('{}', { status: 500 })), null);
});

test('a good request gives the days and the time it was fetched', async () => {
  const f = await fetchForecast(async () => new Response(JSON.stringify(reply([0, 25, 0, 0, 0]))), () => 1000);
  assert.equal(f!.days.length, 5);
  assert.equal(f!.at, 1000);
});

test('real day names in English and Bangla, in Bangladesh time', () => {
  assert.equal(weekday('2026-12-20', 'en'), 'Sun');
  assert.equal(weekday('2026-12-20', 'bn'), 'রবি');
});

// --- Saved-copy fallback when Open-Meteo fails ---
const mem = (v: string | null, broken = false) => Object.defineProperty(globalThis, 'localStorage', {
  configurable: true, writable: true,
  value: { getItem: () => { if (broken) throw new Error('blocked'); return v; }, setItem: (_k: string, x: string) => { if (broken) throw new Error('blocked'); v = x; } },
});
const DAYS = parse(reply([0, 25, 0, 0, 0]))!; // 20 to 24 Dec 2026
const fail = async () => { throw new Error('offline'); };
const H = 3600e3;
const NOON_20 = Date.parse('2026-12-20T06:00:00Z'); // 12:00 in Dhaka on 20 Dec

test('live works: fresh forecast, not marked as saved', async () => {
  mem(null);
  const f = await fetchForecast(async () => new Response(JSON.stringify(reply([0, 0, 0, 0, 0]))), () => NOON_20);
  assert.equal(f!.saved, undefined);
  assert.equal(f!.days.length, 5);
});

test('live fails with a 2 hour old copy: saved copy shown, marked saved', async () => {
  mem(JSON.stringify({ at: NOON_20 - 2 * H, days: DAYS }));
  const f = await fetchForecast(fail, () => NOON_20, true);
  assert.equal(f!.saved, true);
  assert.equal(f!.at, NOON_20 - 2 * H);
  assert.equal(f!.days.length, 5);
});

test('copy from yesterday: past days removed (Dhaka dates), advice only on what is left', async () => {
  mem(JSON.stringify({ at: NOON_20, days: DAYS }));
  const f = await fetchForecast(fail, () => NOON_20 + 20 * H, true); // 08:00 Dhaka, 21 Dec
  assert.deepEqual(f!.days.map(d => d.date), ['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24']);
  assert.deepEqual(heavyDays(f!.days).map(d => d.date), ['2026-12-21']);
});

test('copy over 24 hours old, or from the future: Forecast unavailable', async () => {
  mem(JSON.stringify({ at: NOON_20 - 25 * H, days: DAYS }));
  assert.equal(await fetchForecast(fail, () => NOON_20, true), null);
  mem(JSON.stringify({ at: NOON_20 + H, days: DAYS }));
  assert.equal(await fetchForecast(fail, () => NOON_20, true), null);
});

test('broken or blocked storage: Forecast unavailable, no crash', async () => {
  mem('{broken');
  assert.equal(await fetchForecast(fail, () => NOON_20), null);
  mem(JSON.stringify({ at: NOON_20 - H, days: DAYS.slice(0, 3) }));
  assert.equal(await fetchForecast(fail, () => NOON_20), null);
  mem(null, true);
  assert.equal(await fetchForecast(fail, () => NOON_20), null);
});
