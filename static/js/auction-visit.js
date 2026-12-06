// A visit belongs to one tab/account. Polls cannot silently admit it to a new run.
(() => {
  'use strict';
  const node = document.querySelector('#auction-live-config');
  if (!node || !document.querySelector('#auction-room')) return;
  const config = JSON.parse(node.textContent);
  if (!config.visit) return;
  const key = 'gruk-auction-visit';
  let visit = {...config.visit, actor_id: config.actor_id}, closing = false;
  try {
    const saved = JSON.parse(sessionStorage.getItem(key));
    // Keep the original admission through reloads/disconnection. A shop visit
    // clears it; another tab and another account cannot renew this tab's visit.
    if (saved?.actor_id === visit.actor_id && saved.event_id === visit.event_id &&
        (saved.finale_id === null || typeof saved.finale_id === 'string')) visit = saved;
    sessionStorage.setItem(key, JSON.stringify(visit));
  } catch (_) { /* Without storage the current document still has a fixed visit. */ }
  function close(cueId, spell = null) {
    if (closing) return;
    closing = true;
    document.documentElement.classList.add('is-finale-leaving');
    window.auctionAudio?.pause();
    try {
      sessionStorage.setItem('gruk-finale-seen', cueId);
      sessionStorage.setItem('gruk-renovations', '1');
      sessionStorage.setItem('gruk-aftermath-caster', JSON.stringify({cue_id:cueId,
        name:typeof spell?.caster_name === 'string' ? spell.caster_name.slice(0,24) : null}));
    } catch (_) {}
    location.replace('/listprod#renovations');
  }
  window.auctionVisit = {
    finaleId: visit.finale_id,
    expired: state => state.event_id === visit.event_id && Boolean(state.completed_finale) &&
      state.completed_finale.cue_id !== visit.finale_id,
    close,
  };
})();
