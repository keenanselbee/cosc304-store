/* Read-only lineup preview. Reuses state polling; no requests, timers or animation. */
(() => {
  'use strict';
  function resolve(state, items) {
    const current = state.round?.item?.slug || state.upcoming_item?.slug || '';
    const bySlug = slug => items.find(item => item.slug === slug);
    // A deliberately unreachable advertised lot: Prism still ends the run.
    if (current === 'astral-prism') return {current, next: bySlug('big-friendly-greeting-device')?.slug || ''};
    // During gathering the queued choice is already the displayed item. Once a
    // round exists, the same choice instead means an override after that round.
    if ((!current || state.round) && bySlug(state.next_item_slug)) {
      return {current, next: state.next_item_slug};
    }
    if (current === 'big-friendly-greeting-device') return {current, next: bySlug('thundergrumble')?.slug || ''};
    let position = current ? (bySlug(current)?.position ?? state.lineup_position) + 1
      : state.lineup_position;
    if (state.demo_jump_pending) position = Math.max(position, bySlug('ronni-the-witch')?.position ?? position);
    return {current, next: items.find(item => !item.manual_only && item.position >= position &&
      (!state.demo_lineup || state.demo_lineup.includes(item.slug)))?.slug || ''};
  }
  function mount(root) {
    const nodes = Array.from(root.querySelectorAll('[data-slot]'));
    const items = JSON.parse(root.querySelector('.auction-lineup-catalogue').textContent)
      .sort((a, b) => a.position - b.position);
    let signature = '';
    root.addEventListener('click', event => {
      const node = event.target.closest('[data-slot]');
      if (node && nodes.includes(node)) node.focus(); // Tap tooltips, including Safari.
    });
    root.addEventListener('keydown', event => {
      if (event.key === 'Escape') { event.target.blur(); return; }
      const available = nodes.filter(node => !node.disabled);
      const index = available.indexOf(event.target);
      if (index < 0) return;
      let next;
      if (event.key === 'ArrowRight') next = (index + 1) % available.length;
      if (event.key === 'ArrowLeft') next = (index + available.length - 1) % available.length;
      if (event.key === 'Home') next = 0;
      if (event.key === 'End') next = available.length - 1;
      if (next !== undefined) { event.preventDefault(); available[next].focus(); }
    });
    return state => {
      const selected = resolve(state, items);
      const previous = state.previous_item_slug || '';
      const queued = Boolean(state.round && selected.next && selected.next === state.next_item_slug);
      const nextSignature = previous + '/' + selected.current + '/' + selected.next + '/' + queued;
      if (signature === nextSignature) return selected;
      signature = nextSignature;
      for (const node of nodes) {
        const role = node.dataset.slot;
        const slug = role === 'previous' ? previous : selected[role];
        const item = items.find(item => item.slug === slug);
        const caption = role === 'previous' ? (item ? 'Previous' : 'Start')
          : role === 'current' ? (item ? 'Current' : 'Waiting')
          : queued ? 'Queued next' : item ? 'Next' : 'End';
        const label = item ? `${caption}: ${item.name}` : role === 'previous' ? 'Start of lineup'
          : role === 'next' ? 'No next item' : 'Waiting for an item';
        node.dataset.slug = slug || '';
        node.disabled = !item;
        node.classList.toggle('is-empty', !item);
        if (role === 'current' && item) node.setAttribute('aria-current', 'true');
        else node.removeAttribute('aria-current');
        node.setAttribute('aria-label', label);
        const icon = node.querySelector('.auction-lineup-icon');
        icon.hidden = !item;
        if (item) icon.style.setProperty('--icon-position', `${item.icon * 100 / 10}%`);
        node.querySelector('.auction-lineup-label').textContent = caption;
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
