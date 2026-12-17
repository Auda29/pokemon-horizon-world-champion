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
