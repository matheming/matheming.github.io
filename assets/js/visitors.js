(() => {
  const section = document.querySelector('#visitors');
  if (!section) return;

  const example = section.querySelector('#visitor-sample');
  const preview = example && new URLSearchParams(location.search).get('visitors') === 'live';
  const simulated = example && !preview;

  function sampleData() {
    const rows = JSON.parse(example.textContent);
    const periods = [0, 1, 2].map(index => {
      const points = rows.map(([name, country, lon, lat, ...counts]) =>
        ({ name, country, lon, lat, count: counts[index] })).filter(p => p.count);
      return {
        visits: points.reduce((sum, p) => sum + p.count, 0),
        countries: new Set(points.map(p => p.country)).size, cities: points.length, points
      };
    });
    return { periods };
  }

  // Same polynomial projection and viewBox as visitor-land.svg.
  function position(lon, lat) {
    const q = (lat * Math.PI / 180) ** 2;
    const b = q * q;
    const x = .8707 - .131979*q + b*b*(-.013791 + b*(.003971*q - .001529*b));
    const y = 1.007226 + q*(.015085 + b*(-.044475 + .028874*q - .005916*b));
    return [(480 + lon*x*2.96) / 960, (254 - lat*y*2.96) / 448];
  }

  const map = section.querySelector('.visitor-map');
  const points = section.querySelector('.map-points');
  const caption = section.querySelector('.map-caption');
  const stats = section.querySelectorAll('dd');
  const list = section.querySelector('ol');
  const more = section.querySelector('.city-header button');
  const toggle = section.querySelector('.map-toggle');
  const body = section.querySelector('#visitor-body');
  const periods = section.querySelectorAll('.visitor-period button');
  const note = section.querySelector('.visit-note');
  const unit = simulated ? 'visitor' : 'visit';
  const names = typeof Intl.DisplayNames === 'function' ?
    new Intl.DisplayNames('en', { type: 'region' }) : null;
  const format = n => n.toLocaleString('en-US');
  const diameter = n => Math.min(36, Math.max(5, Math.sqrt(n) * 1.62)) + 'px';
  const labelCount = n => format(n) + ' ' + unit + (n === 1 ? '' : 's');
  let data;
  let cities = [];
  let pinned;
  let highlighted;

  function highlight(city) {
    if (highlighted === city) return;
    if (highlighted) {
      highlighted.dot.classList.remove('active');
      highlighted.row.classList.remove('active');
    }
    highlighted = city;
    caption.hidden = !city;
    if (!city) return;
    city.dot.classList.add('active');
    city.row.classList.add('active');
    caption.querySelector('strong').textContent = city.name;
    caption.querySelector('span').textContent = city.country + ' · ' + labelCount(city.count);
    const half = caption.offsetWidth / 2;
    const left = Math.max(half, Math.min(city.x * map.clientWidth, map.clientWidth - half));
    caption.style.left = left + 'px';
    caption.style.top = city.y * 100 + '%';
    caption.classList.toggle('below', city.y * map.clientHeight < caption.offsetHeight + 24);
  }

  function pin(city) {
    if (pinned) pinned.row.setAttribute('aria-pressed', 'false');
    pinned = city;
    if (pinned) pinned.row.setAttribute('aria-pressed', 'true');
    highlight(pinned);
  }

  function render(index) {
    pin(null);
    periods.forEach((button, i) => button.setAttribute('aria-pressed', i === index));
    const period = data.periods[index];
    cities = period.points.map(({ name, country, region, lon, lat, count }) => {
      const [x, y] = position(lon, lat);
      const place = !simulated && names ? names.of(country) : country;
      return { name, country: region ? region + ', ' + place : place, x, y, count };
    }).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
    stats[0].textContent = format(period.visits);
    stats[1].textContent = format(period.countries);
    stats[2].textContent = format(period.cities);
    section.querySelector('.visitor-total').textContent = labelCount(period.visits);
    more.hidden = cities.length <= 5;
    if (more.hidden) expand(false);
    note.hidden = simulated;
    note.textContent = period.visits
      ? 'Map: cities with coordinates and at least ' + data.minVisits + ' visits. Totals include all visits.'
      : 'No visits recorded for this period.';
    points.replaceChildren();
    list.replaceChildren();
    list.scrollTop = 0;

    for (const city of cities) {
      const dot = city.dot = document.createElement('span');
      dot.style.left = city.x * 100 + '%';
      dot.style.top = city.y * 100 + '%';
      dot.style.setProperty('--diameter', diameter(city.count));
      points.append(dot);

      const item = document.createElement('li');
      const row = city.row = document.createElement('button');
      row.type = 'button';
      row.setAttribute('aria-pressed', 'false');
      row.setAttribute('aria-label', city.name + ', ' + city.country + ': ' + city.count);
      const label = document.createElement('span');
      label.textContent = city.name;
      const bar = document.createElement('i');
      bar.style.width = 100 * city.count / cities[0].count + '%';
      row.append(label, bar, format(city.count));
      item.append(row);
      list.append(item);

      row.addEventListener('pointerenter', e => {
        if (e.pointerType === 'mouse') highlight(city);
      });
      row.addEventListener('pointerleave', () => highlight(pinned));
      row.addEventListener('click', () => pin(pinned === city ? null : city));
      row.addEventListener('focus', () => highlight(city));
      row.addEventListener('blur', () => highlight(pinned));
    }
  }

  // In dense regions the nearest city wins, regardless of drawing order.
  function nearest(event) {
    const rect = map.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    let distance = event.pointerType === 'touch' ? 20 : 13;
    let closest = null;
    for (const city of cities) {
      const d = Math.hypot(x - city.x * rect.width, y - city.y * rect.height);
      if (d < distance) {
        distance = d;
        closest = city;
      }
    }
    return closest;
  }

  map.addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse') return;
    const city = nearest(e);
    map.style.cursor = city ? 'pointer' : '';
    highlight(city || pinned);
  });
  map.addEventListener('pointerleave', () => highlight(pinned));
  map.addEventListener('click', e => {
    const city = nearest(e);
    pin(city === pinned ? null : city);
  });
  for (const mark of section.querySelectorAll('.map-legend i')) {
    mark.style.setProperty('--diameter', diameter(Number(mark.dataset.count)));
  }
  periods.forEach((button, index) => button.addEventListener('click', () => render(index)));
  function expand(expanded) {
    pin(null);
    list.classList.toggle('expanded', expanded);
    list.scrollTop = 0;
    more.setAttribute('aria-expanded', expanded);
    more.textContent = expanded ? 'Top 5' : 'All cities';
    section.querySelector('.city-header h3').textContent = expanded ? 'All cities' : 'Top cities';
  }
  more.addEventListener('click', () => expand(!list.classList.contains('expanded')));
  toggle.addEventListener('click', () => {
    pin(null);
    body.hidden = !body.hidden;
    toggle.setAttribute('aria-expanded', !body.hidden);
    toggle.querySelector('span').textContent = body.hidden ? 'Show map' : 'Hide map';
    section.querySelector('.visitor-total').hidden = !body.hidden;
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') pin(null);
  });
  document.addEventListener('pointerdown', e => {
    if (highlighted && !e.target.closest('.visitor-map, #visitor-cities button')) pin(null);
  });
  window.addEventListener('resize', () => pin(null));
  async function load() {
    if (simulated) {
      for (const label of section.querySelectorAll('.visit-unit')) label.textContent = 'Visitors';
      data = sampleData();
    } else {
      if (preview) section.querySelector('.sample-label').textContent = 'Live data (read only)';
      // Let the first visit reach D1 before the first uncached stats request.
      if (window.jwVisit) {
        await Promise.race([window.jwVisit, new Promise(resolve => setTimeout(resolve, 2500))]);
      }
      const response = await fetch(section.dataset.api + '/stats', {
        credentials: 'omit', referrerPolicy: 'no-referrer', signal: AbortSignal.timeout(8000)
      });
      if (!response.ok) throw new Error('Statistics unavailable');
      data = await response.json();
      if (data.periods?.length !== 3 || !data.periods.every(p =>
        Number.isInteger(p.visits) && Number.isInteger(p.countries) &&
        Number.isInteger(p.cities) && Array.isArray(p.points))) throw new Error('Invalid statistics');
    }
    render(2);
    section.hidden = false;
    if (!simulated && location.hash === '#visitors') section.scrollIntoView();
  }

  load().catch(() => {
    const message = document.createElement('p');
    message.className = 'visit-note';
    message.textContent = 'Visit statistics are temporarily unavailable.';
    section.replaceChildren(message);
    section.hidden = false;
  });
})();
