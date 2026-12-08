// Run before the shop markup so old auction links cannot jump to the hidden bubble.
(() => {
  try { sessionStorage.removeItem('gruk-auction-visit'); } catch (_) {}
  let renovations = location.hash === '#renovations';
  try { renovations ||= sessionStorage.getItem('gruk-renovations') === '1'; sessionStorage.removeItem('gruk-renovations'); } catch (_) {}
  if (!renovations) try { sessionStorage.removeItem('gruk-aftermath-caster'); } catch (_) {}
  if (renovations) {
    document.documentElement.classList.add('is-renovations', 'is-renovations-loading');
    // This script runs before CSS/markup. Cover the first paint as well as slow
    // image loads; the normal shop must never flash during the handoff.
    const cover = document.createElement('style');
    cover.textContent = 'html.is-renovations-loading::after,html.is-finale-leaving::after{content:"";position:fixed;inset:0;background:#000;z-index:20000;pointer-events:auto}';
    document.head.append(cover);
    // Count loading toward the quiet beat, rather than adding a delay after it.
    const quietBeat = new Promise(resolve => setTimeout(resolve, Math.max(0, 2000 - performance.now())));
    const artwork = new Image(); artwork.fetchPriority = 'high';
    artwork.src = '/static/images/shop-aftermath.webp';
    const ready = Promise.race([artwork.decode().catch(() => null), new Promise(resolve => setTimeout(resolve, 4000))]);
    if (location.hash === '#renovations') history.replaceState(history.state, '', location.pathname + location.search);
    document.addEventListener('DOMContentLoaded', async () => {
      // Inert on normal visits: damaged artwork downloads only after the finale.
      const stock = document.querySelector('#shop-aftermath-stock');
      if (stock) stock.replaceWith(stock.content.cloneNode(true));
      const filters = document.querySelector('.shop-filters');
      const damaged = document.querySelector('.renovation-message');
      if (filters && damaged) {
        filters.after(damaged);
        const cards = [...damaged.querySelectorAll('.aftermath-card')];
        const search = filters.querySelector('[name=productName]');
        const categories = [...filters.querySelectorAll('.category-button')];
        let category = categories.find(button => button.classList.contains('selected'))?.value || '';
        let clear = filters.querySelector('.reset-search');
        if (!clear) {
          clear = document.createElement('a'); clear.className = 'reset-search';
          clear.href = '/listprod'; clear.textContent = 'Clear';
          filters.querySelector('.category-buttons').after(clear);
        }
        const apply = () => {
          const term = search.value.trim().toLocaleLowerCase();
          let visible = 0;
          for (const card of cards) {
            card.hidden = Boolean((category && card.dataset.category !== category) || !card.dataset.name.toLocaleLowerCase().includes(term));
            if (!card.hidden) visible++;
          }
          for (const button of categories) {
            const selected = button.value === category;
            button.classList.toggle('selected', selected); button.setAttribute('aria-pressed', String(selected));
          }
          clear.hidden = !term && !category;
          damaged.querySelector('.aftermath-empty').hidden = visible > 0;
        };
        filters.addEventListener('submit', event => {
          event.preventDefault();
          if (event.submitter?.classList.contains('category-button')) category = event.submitter.value;
          apply();
        });
        clear.addEventListener('click', event => { event.preventDefault(); search.value = ''; category = ''; apply(); search.focus(); });
        apply();
      }
      const link = document.querySelector('[data-gruk-auction]');
      link?.setAttribute('aria-disabled', 'true'); link?.setAttribute('aria-label', 'Auction closed for renovations');
      link?.removeAttribute('href');
      document.querySelector('#shop-shutter')?.setAttribute('aria-hidden', 'false');
      await Promise.all([quietBeat, ready, window.shopAftermath?.prepare()]);
      const root = document.documentElement;
      // Establish open shutter + blackout styles before starting the reveal.
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      cover.remove(); root.classList.remove('is-renovations-loading');
      window.shopAftermath?.start();
    }, {once: true});
    document.addEventListener('click', event => { if (event.target.closest('[data-gruk-auction]')) { event.preventDefault(); event.stopImmediatePropagation(); } }, true);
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
