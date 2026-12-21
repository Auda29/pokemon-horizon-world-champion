'use strict';

const german = document.documentElement.lang === 'de';
const lightbox = document.querySelector('[data-lightbox]');
const allImages = Array.from(document.querySelectorAll('[data-gallery]'));

if (lightbox && allImages.length && typeof lightbox.showModal === 'function') {
  const fullImage = lightbox.querySelector('img');
  const caption = lightbox.querySelector('[data-caption]');
  const position = lightbox.querySelector('[data-position]');
  const count = lightbox.querySelector('[data-count]');
  const closeButton = lightbox.querySelector('[data-close]');
  const zoomButton = lightbox.querySelector('[data-zoom]');
  const viewport = lightbox.querySelector('#lightbox-view');
  let gallery;
  let current = 0;
  let opener;

  function setZoom(zoomed) {
    zoomButton.setAttribute('aria-pressed', String(zoomed));
    viewport.dataset.zoomed = String(zoomed);
    viewport.scrollTop = viewport.scrollLeft = 0;
  }

  function show(index) {
    setZoom(false);
    lightbox.scrollTop = 0;
    current = (index + gallery.length) % gallery.length;
    const link = gallery[current];
    fullImage.src = link.href;
    fullImage.alt = link.querySelector('img').alt;
    count.textContent = `${current + 1} / ${gallery.length}`;
    position.textContent = german
      ? `Bild ${current + 1} von ${gallery.length}. `
      : `Image ${current + 1} of ${gallery.length}. `;
    caption.textContent = link.dataset.caption || link.closest('figure').querySelector('figcaption').textContent.trim();
  }

  for (const link of allImages) {
    link.setAttribute('aria-haspopup', 'dialog');
    link.addEventListener('click', event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      // Rebuild on every open. A disclosure may have been closed since the last visit.
      gallery = allImages.filter(item => !item.closest('details:not([open])'));
      const index = gallery.findIndex(item => item.href === link.href);
      if (index < 0) return;
      event.preventDefault();
      opener = link;
      show(index);
      lightbox.showModal();
      closeButton.focus();
    });
  }

  lightbox.querySelector('[data-previous]').addEventListener('click', () => show(current - 1));
  lightbox.querySelector('[data-next]').addEventListener('click', () => show(current + 1));
  zoomButton.addEventListener('click', () => {
    const zoomed = viewport.dataset.zoomed !== 'true';
    setZoom(zoomed);
    if (zoomed) viewport.focus();
  });
  closeButton.addEventListener('click', () => lightbox.close());
  lightbox.addEventListener('close', () => {
    fullImage.removeAttribute('src');
    fullImage.alt = caption.textContent = position.textContent = count.textContent = '';
    opener?.focus();
    opener = undefined;
  });
  lightbox.addEventListener('keydown', event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (event.target === viewport && viewport.dataset.zoomed === 'true') return; // Pan with the arrow keys.
    switch (event.key) {
      case 'ArrowLeft': show(current - 1); break;
      case 'ArrowRight': show(current + 1); break;
      case 'Home': show(0); break;
      case 'End': show(gallery.length - 1); break;
      default: return; // Native dialog handles Escape and Tab.
    }
    event.preventDefault();
  });
  lightbox.addEventListener('click', event => {
    if (event.target !== lightbox) return;
    const bounds = lightbox.getBoundingClientRect();
    if (event.clientX < bounds.left || event.clientX > bounds.right ||
        event.clientY < bounds.top || event.clientY > bounds.bottom) lightbox.close();
  });
}

const tracker = document.querySelector('[data-tracker]');
if (tracker) {
  // Both translations share the same nine checkbox values. No game files are read.
  const key = 'horizon.mythicals';
  const boxes = Array.from(tracker.querySelectorAll('input[type="checkbox"]'));
  const total = tracker.querySelector('[data-total]');
  const note = tracker.querySelector('[data-storage]');

  let persistent = true;
  note.textContent = german
    ? 'Deine Häkchen bleiben in diesem Browser erhalten. Dein Spielstand bleibt unverändert.'
    : 'Your checks stay in this browser. Your game save stays unchanged.';

  function temporary() {
    persistent = false;
    note.textContent = german
      ? 'Speichern im Browser ist gesperrt. Deine Häkchen gelten nur für diese Seite.'
      : 'Browser storage is unavailable. Your checks last only on this page.';
  }

  function sync(changed) {
    if (persistent) {
      try {
        // A change can arrive before another tab's storage event. Keep only
        // the user's new choice here and refresh every other box from storage.
        const saved = new Set((localStorage.getItem(key) || '').split(','));
        for (const box of boxes) {
          if (box !== changed) box.checked = saved.has(box.value);
        }
      } catch {
        temporary();
      }
    }
    const checked = boxes.filter(box => box.checked).map(box => box.value);
    total.textContent = german ? `${checked.length} von ${boxes.length}` : `${checked.length} of ${boxes.length}`;
    if (changed && persistent) {
      try {
        if (checked.length) localStorage.setItem(key, checked.join(','));
        else localStorage.removeItem(key);
      } catch {
        temporary();
      }
    }
  }

  sync();
  tracker.addEventListener('change', event => {
    if (boxes.includes(event.target)) sync(event.target);
  });
  window.addEventListener('storage', event => {
    if (event.key === key || event.key === null) sync();
  });
  window.addEventListener('pageshow', () => sync());
}
