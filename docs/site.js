'use strict';

const lightbox = document.querySelector('[data-lightbox]');
const allImages = Array.from(document.querySelectorAll('[data-gallery]'));

if (lightbox && allImages.length && typeof lightbox.showModal === 'function') {
  const fullImage = lightbox.querySelector('img');
  const caption = lightbox.querySelector('figcaption');
  const count = lightbox.querySelector('[data-count]');
  const closeButton = lightbox.querySelector('[data-close]');
  let gallery;
  let current = 0;
  let opener;

  function show(index) {
    current = (index + gallery.length) % gallery.length;
    const link = gallery[current];
    fullImage.src = link.href;
    fullImage.alt = link.querySelector('img').alt;
    caption.textContent = link.closest('figure').querySelector('figcaption').textContent.trim();
    count.textContent = `${current + 1} / ${gallery.length}`;
  }

  for (const link of document.querySelectorAll('[data-gallery], [data-gallery-open]')) {
    link.addEventListener('click', event => {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      gallery = allImages.filter(item => !item.closest("details:not([open])"));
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
  closeButton.addEventListener('click', () => lightbox.close());
  lightbox.addEventListener('close', () => opener?.focus());
  lightbox.addEventListener('keydown', event => {
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      show(current + (event.key === 'ArrowLeft' ? -1 : 1));
    }
  });
  lightbox.addEventListener('click', event => {
    if (event.target !== lightbox) return;
    const bounds = lightbox.getBoundingClientRect();
    if (event.clientX < bounds.left || event.clientX > bounds.right ||
        event.clientY < bounds.top || event.clientY > bounds.bottom) lightbox.close();
  });
}

if ('IntersectionObserver' in window && window.matchMedia('(prefers-reduced-motion: no-preference)').matches) {
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add('arrive');
      observer.unobserve(entry.target);
    }
  }, { threshold: .12 });

  document.querySelectorAll('.section-head > *, .route li, .section-copy > *, .feature-photo, .steps li, .guide-content h2, .guide-photo')
    .forEach(element => observer.observe(element));
}
