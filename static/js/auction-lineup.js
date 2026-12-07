/* Read-only lineup preview. Reuses state polling; no requests, timers or animation. */
(() => {
  'use strict';
  function resolve(state, items) {
    const current = state.round?.item?.slug || state.upcoming_item?.slug || '';
    const bySlug = slug => items.find(item => item.slug === slug);
    if (current === 'astral-prism') return {current, next: ''};
    // During gathering the queued choice is already the displayed item. Once a
    // round exists, the same choice instead means an override after that round.
    if ((!current || state.round) && bySlug(state.next_item_slug)) {
      return {current, next: state.next_item_slug};
    }
    let position = current ? (bySlug(current)?.position ?? state.lineup_position) + 1
      : state.lineup_position;
    if (state.demo_jump_pending) position = Math.max(position, bySlug('ronni-the-witch')?.position ?? position);
    return {current, next: items.find(item => item.position >= position)?.slug || ''};
  }
  function mount(root) {
    const nodes = Array.from(root.querySelectorAll('[data-slug]'));
    const items = nodes.map(node => ({slug: node.dataset.slug, position: Number(node.dataset.position)}));
    let signature = '';
    root.addEventListener('click', event => {
      const node = event.target.closest('[data-slug]');
      if (node && nodes.includes(node)) node.focus(); // Tap tooltips, including Safari.
    });
    root.addEventListener('keydown', event => {
      if (event.key === 'Escape') { event.target.blur(); return; }
      const index = nodes.indexOf(event.target);
      if (index < 0) return;
      let next;
      if (event.key === 'ArrowRight') next = (index + 1) % nodes.length;
      if (event.key === 'ArrowLeft') next = (index + nodes.length - 1) % nodes.length;
      if (event.key === 'Home') next = 0;
      if (event.key === 'End') next = nodes.length - 1;
      if (next !== undefined) { event.preventDefault(); nodes[next].focus(); }
    });
    return state => {
      const selected = resolve(state, items);
      const nextSignature = selected.current + '/' + selected.next;
      if (signature === nextSignature) return selected;
      signature = nextSignature;
      for (const node of nodes) {
        const current = node.dataset.slug === selected.current;
        const next = node.dataset.slug === selected.next;
        const label = `${node.dataset.name}${current ? ' · Current item' : ''}${next ? ' · Up next' : ''}`;
        node.classList.toggle('is-current', current);
        node.classList.toggle('is-next', next);
        if (current) node.setAttribute('aria-current', 'true');
        else node.removeAttribute('aria-current');
        node.setAttribute('aria-label', label);
        node.querySelector('[role=tooltip]').textContent = label;
      }
      return selected;
    };
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = {resolve, mount};
  if (typeof document !== 'undefined') {
    const root = document.getElementById('auction-lineup');
    if (root) window.auctionLineup = {update: mount(root)};
  }
})();
