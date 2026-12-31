import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import worker from './worker.mjs';

const site = 'https://matheming.github.io';
const hefei = { country: 'CN', regionCode: 'AH', city: 'Hefei', latitude: '31.82', longitude: '117.23' };

function fixture() {
  const sql = new DatabaseSync(':memory:');
  sql.exec(`CREATE TABLE daily_visits (
    day TEXT NOT NULL, country_code TEXT NOT NULL DEFAULT '',
    region_code TEXT NOT NULL DEFAULT '', city TEXT NOT NULL DEFAULT '',
    latitude REAL, longitude REAL, visits INTEGER NOT NULL DEFAULT 1 CHECK (visits > 0),
    PRIMARY KEY(day, country_code, region_code, city)
  )`);
  const DB = {
    prepare(query) {
      const stmt = sql.prepare(query);
      return {
        all: () => ({ results: stmt.all() }),
        bind: (...args) => ({ run: () => stmt.run(...args) })
      };
    }
  };
  globalThis.caches = { default: { match: () => undefined, put: () => {} } };
  function call(path, options, cf) {
    const request = new Request('https://example.org' + path, options);
    request.cf = cf;
    return worker.fetch(request, { DB }, { waitUntil() {} });
  }
  const visit = (cf, headers) => call('/visit', {
    method: 'POST', headers: { Origin: site, 'User-Agent': 'Mozilla/5.0', ...headers }
  }, cf);
  const stats = async () => (await (await call('/stats')).json()).periods;
  return { sql, call, visit, stats };
}

test('read-only health, empty periods, failed binding', async () => {
  const { sql, call, stats } = fixture();
  assert.deepEqual(await (await call('/health')).json(), { ok: true });
  assert.equal((await call('/visit')).status, 404);
  for (const p of await stats()) {
    assert.deepEqual(p, { visits: 0, countries: 0, cities: 0, points: [] });
  }
  sql.close();
  assert.equal((await call('/health')).status, 503);
});

test('local, opt-out and bot requests do not increment visits', async () => {
  const { visit, stats } = fixture();
  assert.equal((await visit(hefei, { Origin: 'http://127.0.0.1:4000' })).status, 403);
  await visit(hefei, { DNT: '1' });
  await visit(hefei, { 'Sec-GPC': '1' });
  await visit(hefei, { 'User-Agent': 'Googlebot' });
  await visit({ ...hefei, botManagement: { verifiedBot: true } });
  assert.equal((await stats())[2].visits, 0);
});

test('atomic increments, missing locations and minimum for public city points', async () => {
  const { visit, stats, sql } = fixture();
  const result = await visit(hefei);
  assert.equal(result.status, 204);
  assert.equal(result.headers.get('Access-Control-Allow-Origin'), site);
  await visit(hefei);
  await visit({ country: 'US' });
  await visit({});
  await visit({ ...hefei, regionCode: 'ZZ' });
  assert.deepEqual((await stats())[2], { visits: 5, countries: 2, cities: 2, points: [] });
  await visit(hefei);
  assert.equal(sql.prepare('SELECT count(*) AS n FROM daily_visits').get().n, 4);
  assert.deepEqual((await stats())[2].points, [
    { name: 'Hefei', region: 'AH', country: 'CN', lat: 31.8, lon: 117.2, count: 3 }
  ]);
});

test('UTC dates are inclusive and the disclosure threshold applies per period', async () => {
  const { sql, stats } = fixture();
  for (const days of [0, 6, 7, 29, 30]) {
    sql.prepare(`INSERT INTO daily_visits VALUES (date('now', ?), 'GB', '', 'London', 51.5, 0, 1)`)
      .run('-' + days + ' days');
  }
  const periods = await stats();
  assert.deepEqual(periods.map(p => p.visits), [2, 4, 5]);
  assert.deepEqual(periods.map(p => p.points.length), [0, 1, 1]);
});

test('page navigation extends a session and only production can count', async () => {
  const code = readFileSync(new URL('../_includes/record-visit.js', import.meta.url), 'utf8');
  let visits = 0;
  let online = true;
  const storage = new Map();
  const win = {};
  win.top = win;
  function page(minute, origin = site, navigator = {}) {
    vm.runInNewContext(code, {
      location: { origin }, window: win, navigator,
      document: {
        addEventListener() {}, removeEventListener() {}, visibilityState: 'visible' },
      localStorage: { getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value),
        removeItem: key => storage.delete(key) },
      Date: { now: () => 1735689600000 + minute * 60000 },
      fetch: async () => { visits++; return { ok: online }; }
    });
    return win.jwVisit;
  }
  page(0, 'http://127.0.0.1:4000');
  page(0, site, { globalPrivacyControl: true });
  assert.equal(visits, 0);
  for (const minute of [0, 0, 29, 55, 84]) await page(minute);
  assert.equal(visits, 1);
  await page(114);
  assert.equal(visits, 2);
  online = false;
  await page(144);
  online = true;
  await page(145, site, { locks: { request: async (_, fn) => fn() } });
  assert.equal(visits, 4);
});
