'use strict';

(() => {
  if (typeof window === 'undefined') return;
  const ENDPOINT = 'https://pokemon-horizon.goatcounter.com/count';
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

  function pageview() {
    const params = {p: window.location.pathname, t: document.title};
    try {
      const referrer = document.referrer;
      if (referrer && new URL(referrer).origin !== window.location.origin) params.r = referrer;
    } catch { /* Ignore malformed referrer strings. */ }
    send(params);
  }

  if (!canCount()) return;
  if (document.visibilityState !== 'prerender' && !document.prerendering) return pageview();
  document.addEventListener('visibilitychange', function onVisible() {
    if (document.visibilityState !== 'visible') return;
    document.removeEventListener('visibilitychange', onVisible);
    pageview();
  });
})();
