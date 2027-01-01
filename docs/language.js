'use strict';

const languageLinks = document.querySelectorAll('[data-language-link]');
const syncLanguageLinks = () => {
  for (const link of languageLinks) {
    const target = new URL(link.href);
    target.hash = window.location.hash;
    link.href = target.href;
  }
};

syncLanguageLinks();
window.addEventListener('hashchange', syncLanguageLinks);

// A translation is a new document. Keep files in this tab only, including
// while the patcher is reading them or displaying a rejected selection.
const patcher = document.querySelector('#patcher');
if (patcher) {
  // Only use early events until the patcher owns selection state, including resets.
  const markEarlySelection = () => { patcher.dataset.hasSelection ??= 'true'; };
  document.addEventListener('change', event => {
    if (event.target.type === 'file' && event.target.files.length) markEarlySelection();
  }, true);
  document.querySelector('#rom-slots').addEventListener('drop', markEarlySelection);
  for (const link of languageLinks) {
    link.addEventListener('click', event => {
      const hasSelection = patcher.dataset.hasSelection === 'true';
      if (!hasSelection || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
      const message = document.documentElement.lang === 'de'
        ? 'Beim Sprachwechsel gehen die Dateiauswahl und alle Prüfergebnisse auf dieser Seite verloren. Trotzdem wechseln?'
        : 'Switching languages will clear your selected files and all results on this page. Switch anyway?';
      if (link.hasAttribute('aria-current') || !window.confirm(message)) event.preventDefault();
    });
  }
}
