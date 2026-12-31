'use strict';

(() => {
  if (typeof window === 'undefined') return;
  const ENDPOINT = 'https://pokemon-horizon.goatcounter.com/count';
  const COUNTER_BASE = 'https://pokemon-horizon.goatcounter.com/counter/';
  const BUILD_EVENTS = ['event/rom-built-en', 'event/rom-built-de', 'event/rom-built-custom'];
  const MIN_VISIBLE_BUILDS = 50;
  const events = new Map([
    ['rom-built-en', 'ROM built (EN)'],
    ['rom-built-de', 'ROM built (DE)'],
    ['rom-built-custom', 'ROM built (Custom)'],
    ['save-checked', 'Horizon save checked'],
  ]);

  const canCount = () => window.location.hostname === 'auda29.github.io' && !navigator.webdriver;

  function send(params) {
    if (!canCount()) return;
    try {
      const query = new URLSearchParams(params);
      query.set('rnd', Math.random().toString(36).slice(2, 10));
      new Image().src = ENDPOINT + '?' + query.toString();
    } catch { /* Counting must never interrupt the patcher. */ }
  }

  window.horizonCountEvent = (eventName, title) => {
    if (!events.has(eventName) || !/^[a-z0-9-]+$/.test(eventName)) return;
    if (title && title !== events.get(eventName)) return;
    send({p: 'event/' + eventName, t: title || events.get(eventName), e: 'true'});
  };

  async function loadBuildCount(el) {
    const counts = await Promise.all(BUILD_EVENTS.map(async path => {
      try {
        const response = await fetch(COUNTER_BASE + encodeURIComponent(path) + '.json', {credentials: 'omit'});
        if (!response.ok) return 0;
        const data = await response.json();
        return Number(String(data?.count ?? '').replace(/\D/g, '')) || 0;
      } catch {
        return 0;
      }
    }));
    const total = counts.reduce((sum, count) => sum + count, 0);
    if (total < MIN_VISIBLE_BUILDS) return;
    const german = document.documentElement.lang === 'de';
    const formatted = new Intl.NumberFormat(german ? 'de-DE' : 'en-US').format(total);
    el.textContent = german ? `${formatted} Spiele gebaut` : `${formatted} games built`;
    el.hidden = false;
  }

  function pageview() {
    const params = {p: window.location.pathname, t: document.title};
    try {
      const referrer = document.referrer;
      if (referrer) {
        const refOrigin = new URL(referrer).origin;
        if (refOrigin !== 'null' && refOrigin !== window.location.origin) params.r = refOrigin;
      }
    } catch { /* Ignore malformed referrer strings. */ }
    send(params);
    if (typeof fetch === 'function') {
      const el = document.getElementById('build-count');
      if (el) loadBuildCount(el);
    }
  }

  if (!canCount()) return;
  if (document.visibilityState !== 'prerender' && !document.prerendering) return pageview();
  document.addEventListener('visibilitychange', function onVisible() {
    if (document.visibilityState !== 'visible') return;
    document.removeEventListener('visibilitychange', onVisible);
    pageview();
  });
})();
