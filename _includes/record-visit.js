(() => {
  if (location.origin !== 'https://matheming.github.io' || window.top !== window ||
      navigator.doNotTrack === '1' || navigator.globalPrivacyControl || navigator.webdriver) return;

  const url = '{{ site.data.visitors.api }}/visit';
  const key = 'jw:last-page';
  const interval = 30 * 60 * 1000;

  // Only the last page time is stored locally. Send no visitor ID or page path.
  function count() {
    const now = Date.now();
    const last = Number(localStorage.getItem(key));
    localStorage.setItem(key, String(now));
    if (last > 0 && now >= last && now - last < interval) return;
    return fetch(url, {
      method: 'POST', credentials: 'omit', referrerPolicy: 'origin', keepalive: true
    }).then(response => {
      if (!response.ok) throw new Error('Visit not recorded');
    }).catch(() => {
      // Do not suppress a later page load when the first request failed.
      if (localStorage.getItem(key) === String(now)) localStorage.removeItem(key);
    });
  }

  async function start() {
    if (document.visibilityState !== 'visible') return;
    document.removeEventListener('visibilitychange', start);
    try {
      // Only the synchronous storage update needs to be locked across tabs.
      let pending;
      if (navigator.locks) await navigator.locks.request(key, () => { pending = count(); });
      else pending = count();
      await pending;
    } catch {
      // Skip measurement if storage or the endpoint is unavailable.
    }
  }
  document.addEventListener('visibilitychange', start);
  window.jwVisit = start();
})();
