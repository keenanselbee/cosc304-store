// Private presentation of a server-awarded gift. No balance mutation requests.
(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  const balance = document.querySelector('.hud-balance');
  if (!room || !balance) return;
  const hud = balance.closest('.auction-hud');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const panel = document.createElement('aside');
  panel.id = 'auction-patron'; panel.hidden = true;
  panel.innerHTML = `<div class="patron-note"><strong>An Interested Party</strong><p>“Psst. Bid up the next lot.”</p>
    <div class="patron-gift" aria-hidden="true"><b>+0</b><img src="/static/images/elf-ear-bloody.webp" alt=""></div>
    <small class="patron-caption">A purse for your next bid</small></div>
    <div class="patron-stream" aria-hidden="true">${[0, 1, 2].map(i => `<img style="--i:${i}" src="/static/images/elf-ear-bloody.webp" alt="">`).join('')}</div>`;
  const announcement = document.createElement('p'); announcement.className = 'sr-only'; announcement.setAttribute('role', 'status');
  document.body.append(panel, announcement);
  // The HUD's isolated stack places the cloak beneath its timber and iron frame.
  const figure = document.createElement('img');
  figure.className = 'patron-figure'; figure.alt = ''; figure.hidden = true;
  figure.src = '/static/images/auction/patron/shadow-patron-v2.webp';
  hud.append(figure);
  let state, clock, showBalance, cue, frame = null, eventId = '', animate = false, sounded = false, announced = '', transferStart = null;
  const seen = new Set();
  const inWindow = (s, time) => s?.phase === 'results' && s.patron &&
    ['scheduled', 'granted'].includes(s.patron.status) && time >= s.patron.starts_at && time < s.patron.ends_at;
  function hide() {
    panel.hidden = true; figure.hidden = true; panel.classList.remove('is-transferring');
    window.auctionAudio?.stopPatron();
  }
  function draw() {
    frame = null;
    if (!state || document.hidden || !inWindow(state, clock())) {
      hide();
      if (state) showBalance(state.me.balance);
      // Wait for a scheduled midpoint without creating a separate timer.
      if (state?.phase === 'results' && state.patron?.status === 'scheduled' && clock() < state.patron.ends_at && !document.hidden)
        frame = requestAnimationFrame(draw);
      return;
    }
    const event = state.patron, result = document.querySelector('#auction-result');
    if (result?.lootAward || document.querySelector('dialog[open]:not(#auction-result)')) { hide(); return; }
    if (result?.open) {
      // Let the observer's result sound finish as the stranger takes its place.
      result.preserveNoticeOnClose = true;
      result.close();
    }
    if (eventId !== event.id) {
      eventId = event.id; sounded = false; transferStart = null;
      let remembered = false;
      try { remembered = sessionStorage.getItem('gruk-patron-seen') === event.id; } catch (_) {}
      animate = !remembered && !seen.has(event.id);
    }
    panel.hidden = false; figure.hidden = false;
    const target = balance.getBoundingClientRect(), bounds = panel.getBoundingClientRect();
    const note = panel.querySelector('.patron-note');
    const left = Math.max(12, Math.min(innerWidth - bounds.width - 12,
      target.left + target.width / 2 - note.offsetLeft - note.offsetWidth / 2));
    const hudBounds = hud.getBoundingClientRect();
    const top = Math.max(12, hudBounds.top - bounds.height - 12);
    panel.style.left = `${left}px`; panel.style.top = `${top}px`;
    figure.style.left = `${Math.max(12, left - 114) - hudBounds.left}px`;
    const granted = event.status === 'granted';
    if (granted && transferStart === null) transferStart = Math.max(event.starts_at + 250, clock());
    const start = transferStart ?? event.starts_at + 250;
    const end = Math.max(start + 1, event.ends_at - 250);
    const progress = granted ? (!animate || reduced.matches || state.me.balance !== event.after ? 1 :
      Math.max(0, Math.min(1, (clock() - start) / (end - start)))) : 0;
    const remaining = granted ? event.amount - Math.floor(event.amount * progress) : event.amount;
    panel.querySelector('.patron-gift b').textContent = `+${remaining}`;
    panel.querySelector('.patron-caption').textContent = !granted ? 'A purse for your next bid' : remaining ? 'Slipping into your purse...' : 'Added to your purse';
    panel.classList.toggle('is-transferring', granted && progress > 0 && progress < 1 && !reduced.matches);
    if (granted) {
      showBalance(state.me.balance - remaining);
      const gift = panel.querySelector('.patron-gift').getBoundingClientRect();
      const stream = panel.querySelector('.patron-stream');
      stream.style.left = `${gift.left + gift.width / 2 - left}px`;
      stream.style.top = `${gift.bottom - top}px`;
      stream.style.setProperty('--fall-x', `${target.left + target.width / 2 - gift.left - gift.width / 2}px`);
      stream.style.setProperty('--fall-y', `${target.bottom - 10 - gift.bottom}px`);
      if (!sounded) {
        sounded = true; seen.add(event.id); if (seen.size > 100) seen.delete(seen.values().next().value);
        try { sessionStorage.setItem('gruk-patron-seen', event.id); } catch (_) {}
        if (animate && !reduced.matches && clock() < end)
          cue(`${event.id}:transfer`, 'patron_transfer', {duration_ms: end - clock()});
      }
      if (announced !== event.id) {
        announced = event.id;
        announcement.textContent = `An interested party gave you ${event.amount} ears. Your balance is ${event.after} ears.`;
      }
    }
    frame = requestAnimationFrame(draw);
  }
  window.auctionPatron = {
    replacesResult: inWindow,
    update(next, serverClock, renderBalance, emitCue) {
      state = next; clock = serverClock; showBalance = renderBalance; cue = emitCue;
      if (frame !== null) cancelAnimationFrame(frame);
      draw();
    },
    clear() {
      if (frame !== null) cancelAnimationFrame(frame);
      frame = null; state = null; announcement.textContent = ''; hide();
    },
  };
  document.addEventListener('visibilitychange', () => { if (document.hidden) { animate = false; hide(); } });
  window.addEventListener('pagehide', () => window.auctionPatron.clear());
})();
