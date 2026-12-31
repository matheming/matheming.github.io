// Cloudflare Worker, ES module. Bind the existing D1 database as DB.
const SITE = 'https://matheming.github.io';
const MIN_VISITS = 3;
const BOT = /bot|crawler|spider|slurp|headless|preview|lighthouse|curl\/|wget\//i;

function coordinate(value, limit) {
  if (value == null || value === '') return null;
  const n = Number(value);
  return Math.abs(n) <= limit ? Math.round(n * 10) / 10 : null;
}

async function record(request, db) {
  // Only accept browser submissions from the published site. Origin is not authentication.
  if (request.headers.get('Origin') !== SITE || Number(request.headers.get('Content-Length')) > 0 ||
      request.headers.has('Transfer-Encoding')) {
    return new Response(null, { status: 403 });
  }
  const headers = { 'Access-Control-Allow-Origin': SITE, 'Cache-Control': 'no-store' };
  const agent = request.headers.get('User-Agent');
  const cf = request.cf || {};
  if (!agent || BOT.test(agent) || cf.botManagement?.verifiedBot ||
      request.headers.get('DNT') === '1' || request.headers.get('Sec-GPC') === '1') {
    return new Response(null, { status: 204, headers });
  }

  // Never take a location, date or count from the caller. Use UTC calendar days.
  const country = /^[A-Z]{2}$/.test(cf.country) && cf.country !== 'XX' ? cf.country : '';
  const city = country ? (cf.city || '').trim() : '';
  const lat = city ? coordinate(cf.latitude, 90) : null;
  const lon = city ? coordinate(cf.longitude, 180) : null;
  await db.prepare(`
    INSERT INTO daily_visits (day, country_code, region_code, city, latitude, longitude)
    VALUES (date('now'), ?, ?, ?, ?, ?)
    ON CONFLICT(day, country_code, region_code, city) DO UPDATE SET
      visits = daily_visits.visits + 1,
      latitude = COALESCE(daily_visits.latitude, excluded.latitude),
      longitude = COALESCE(daily_visits.longitude, excluded.longitude)
  `).bind(country, city ? cf.regionCode || '' : '', city, lat, lon).run();
  return new Response(null, { status: 204, headers });
}

async function statistics(db) {
  const { results } = await db.prepare(`
    SELECT country_code, region_code, city, AVG(latitude) AS lat, AVG(longitude) AS lon,
      SUM(CASE WHEN day >= date('now', '-6 days') THEN visits ELSE 0 END) AS week,
      SUM(CASE WHEN day >= date('now', '-29 days') THEN visits ELSE 0 END) AS month,
      SUM(visits) AS total
    FROM daily_visits
    GROUP BY country_code, region_code, city
  `).all();
  const periods = ['week', 'month', 'total'].map(key => {
    let visits = 0;
    let cities = 0;
    const countries = new Set();
    const points = [];
    for (const row of results) {
      const count = row[key];
      if (!count) continue;
      visits += count;
      if (row.country_code) countries.add(row.country_code);
      if (!row.city) continue;
      cities++;
      if (count < MIN_VISITS || row.lat == null || row.lon == null) continue;
      points.push({
        name: row.city, country: row.country_code, region: row.region_code, count,
        lat: coordinate(row.lat, 90), lon: coordinate(row.lon, 180)
      });
    }
    return { visits, countries: countries.size, cities, points };
  });
  return { periods, minVisits: MIN_VISITS };
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const path = url.pathname;
    try {
      if (request.method === 'GET' && (path === '/health' || path === '/')) {
        await env.DB.prepare('SELECT day, country_code, region_code, city, latitude, longitude, visits FROM daily_visits LIMIT 0').all();
        return Response.json({ ok: true }, { headers: { 'Cache-Control': 'no-store' } });
      }
      if (request.method === 'POST' && path === '/visit') {
        return await record(request, env.DB);
      }
      if (request.method === 'GET' && path === '/stats') {
        // Cache only the public aggregates, with one key for all query strings.
        const key = new Request(url.origin + '/stats');
        const cached = await caches.default.match(key);
        if (cached) return cached;
        const response = Response.json(await statistics(env.DB), { headers: {
          'Access-Control-Allow-Origin': '*',
          'Cache-Control': 'public, max-age=60, s-maxage=300'
        } });
        ctx.waitUntil(caches.default.put(key, response.clone()));
        return response;
      }
      return new Response(null, { status: 404 });
    } catch {
      return Response.json({ ok: false }, { status: 503, headers: { 'Cache-Control': 'no-store' } });
    }
  }
};
