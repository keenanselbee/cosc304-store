// Run before the shop markup so old auction links cannot jump to the hidden bubble.
(() => {
  try { sessionStorage.removeItem('gruk-auction-visit'); } catch (_) {}
  let renovations = location.hash === '#renovations';
  try { renovations ||= sessionStorage.getItem('gruk-renovations') === '1'; sessionStorage.removeItem('gruk-renovations'); } catch (_) {}
  if (renovations) {
    document.documentElement.classList.add('is-renovations');
    if (location.hash === '#renovations') history.replaceState(history.state, '', location.pathname + location.search);
    document.addEventListener('DOMContentLoaded', () => {
      const link = document.querySelector('[data-gruk-auction]');
      link?.setAttribute('aria-disabled', 'true'); link?.setAttribute('aria-label', 'Auction closed for renovations');
      link?.removeAttribute('href');
      document.querySelector('#shop-shutter')?.setAttribute('aria-hidden', 'false');
    }, {once: true});
    document.addEventListener('click', event => { if (event.target.closest('[data-gruk-auction],#talk-to-gruk')) { event.preventDefault(); event.stopImmediatePropagation(); } }, true);
  }
  window.addEventListener('hashchange', () => {
    if (location.hash !== '#gruk-quote') return;
    const target = new URL(location.href);
    target.hash = '';
    history.replaceState(history.state, '', target);
    window.scrollTo({top: 0, behavior: 'instant'});
  });
  if (location.hash !== '#gruk-quote') return;
  const url = new URL(location.href);
  url.hash = '';
  history.replaceState(history.state, '', url);
  // Correct a reload of an old anchored URL, but keep Back/Forward restoration.
  if (performance.getEntriesByType('navigation')[0]?.type === 'back_forward') return;
  const restoration = history.scrollRestoration;
  history.scrollRestoration = 'manual';
  window.addEventListener('pageshow', () => {
    // Browser restoration can finish after pageshow; restore the normal policy
    // on the next task, after correcting this one legacy navigation.
    setTimeout(() => {
      window.scrollTo({top: 0, behavior: 'instant'});
      history.scrollRestoration = restoration;
    }, 0);
  }, {once: true});
})();
