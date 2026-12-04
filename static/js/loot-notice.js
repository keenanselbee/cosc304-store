(() => {
  'use strict';
  const node = document.querySelector('#loot-notice-config');
  const link = document.querySelector('[data-loot-link]');
  if (!node || !link) return;
  const config = JSON.parse(node.textContent);
  const sequence = award => award.award_id ?? award.round_id;
  // Cosmetic preference only. Ownership and award identity always come from the server.
  const key = `gruk-loot-notice:${config.scope}:${config.actor_id}`;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let saved = {latest: 0, visited: false}, timer, active = true;
  let initialLatest = config.latest, pendingLatest = 0, pendingAttention = false;
  const awardPopups = [...document.querySelectorAll('#auction-result, #auction-grant-result')];
  const parse = value => {
    try {
      const data = JSON.parse(value);
      return {latest: Number.isSafeInteger(data?.latest) && data.latest >= 0 ? data.latest : 0,
        visited: data?.visited === true};
    } catch (_) { return {latest: 0, visited: false}; }
  };
  try { saved = parse(localStorage.getItem(key)); } catch (_) { /* Memory-only fallback. */ }
  function paint() {
    link.classList.toggle('loot-unseen', saved.latest > 0 && !saved.visited);
  }
  function persist() {
    try { localStorage.setItem(key, JSON.stringify(saved)); } catch (_) { /* Navigation still works. */ }
  }
  function acknowledge() {
    if (!saved.latest) return;
    saved.visited = true;
    persist(); paint();
  }
  function attention() {
    if (awardPopups.some(dialog => dialog.open)) { pendingAttention = true; return; }
    pendingAttention = false;
    clearTimeout(timer);
    link.classList.remove('loot-attention');
    void link.offsetWidth;
    link.classList.add('loot-attention');
    const announcement = document.querySelector('[data-loot-announcement]');
    if (announcement) announcement.textContent = 'New auction winnings in Loot.';
    // Reduced motion keeps a brief static highlight instead of scaling the link.
    timer = setTimeout(() => link.classList.remove('loot-attention'), reduced.matches ? 3000 : 2550);
  }
  function receive(latest) {
    if (!Number.isSafeInteger(latest) || latest <= saved.latest) return;
    // Another tab may already have acknowledged Loot since this page loaded.
    try {
      const other = parse(localStorage.getItem(key));
      saved.visited ||= other.visited;
      saved.latest = Math.max(saved.latest, other.latest);
    } catch (_) { /* Keep the in-memory preference. */ }
    if (latest <= saved.latest) { paint(); return; }
    saved.latest = latest;
    if (link.getAttribute('aria-current') === 'page') saved.visited = true;
    persist(); paint(); attention();
  }
  window.auctionLoot = {
    restore(currentAward) {
      // A refreshed live room may still be about to show this award's popup.
      // Older saved winnings can notify immediately; the current award waits.
      if (initialLatest && !(currentAward?.outcome === 'sold' &&
          currentAward.winner_id === config.actor_id && sequence(currentAward) === initialLatest)) receive(initialLatest);
      initialLatest = 0;
    },
    notify(award) {
      if (!active || award?.outcome !== 'sold' || award.winner_id !== config.actor_id) return;
      if (awardPopups.some(dialog => dialog.open)) pendingLatest = Math.max(pendingLatest, sequence(award));
      else receive(sequence(award));
    },
    stop() {
      active = false;
      initialLatest = pendingLatest = 0;
      pendingAttention = false;
      clearTimeout(timer);
      link.classList.remove('loot-unseen', 'loot-attention');
      const announcement = document.querySelector('[data-loot-announcement]');
      if (announcement) announcement.textContent = '';
    },
  };
  awardPopups.forEach(dialog => dialog.addEventListener('close', () => {
    if (!active || awardPopups.some(popup => popup.open)) return;
    if (pendingLatest) receive(pendingLatest);
    pendingLatest = 0;
    if (pendingAttention) attention();
  }));
  link.addEventListener('click', acknowledge);
  window.addEventListener('storage', event => {
    if (!active || event.key !== key || !event.newValue) return;
    const other = parse(event.newValue);
    const fresh = other.latest > saved.latest;
    saved.latest = Math.max(saved.latest, other.latest);
    saved.visited ||= other.visited;
    if (link.getAttribute('aria-current') === 'page') acknowledge();
    paint();
    if (fresh) attention();
  });
  if (!document.querySelector('#auction-room')) window.auctionLoot.restore(null);
  if (link.getAttribute('aria-current') === 'page') acknowledge();
  paint();
})();
