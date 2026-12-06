// One visit's epilogue. Never changes account, inventory or auction state.
(() => {
  if (!document.documentElement.classList.contains('is-renovations')) return;
  const root = document.documentElement, scene = document.querySelector('.shop-scene');
  const quote = document.querySelector('#gruk-quote'), bubble = quote.closest('.speech-bubble');
  const talk = document.querySelector('#talk-to-gruk'), menu = document.querySelector('#gruk-dialogue');
  const announcement = document.querySelector('#gruk-announcement');
  const choices = [
    ['Are you all right?', 'Gruk taking inventory. Two arms. Two legs. No ceiling. Could be worse.'],
    ['What happened?', 'The event. We calling it the event. Less paperwork.'],
    ['Can I get a refund?', 'Look around. Even the refunds gone.'],
    ['When will you reopen?', 'When inside stays inside.'],
    ['I will leave you to it.', null],
  ];
  let actor, prepared, busy = false, closed = false, answers = 0, idle, generation = 0;
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  function setMenu(open) {
    root.classList.toggle('is-aftermath-conversing', open);
    document.body.classList.toggle('is-conversing', open);
    menu.hidden = !open; talk.setAttribute('aria-expanded', String(open));
    if (open) menu.querySelector('button:not(:disabled)')?.focus();
  }
  function armIdle() {
    clearTimeout(idle);
    // A visible menu is an active choice, not an invitation to close on a reader.
    if (!busy && !closed && menu.hidden && !document.hidden) idle = setTimeout(close, 30000);
  }
  async function say(text, intent = 'casual', grin = true) {
    const token = generation;
    actor.classList.toggle('is-speaking', grin);
    bubble.classList.add('has-interacted'); quote.textContent = text;
    announcement.textContent = text; window.shopVoice?.speak(text, intent);
    await wait(Math.max(2400, 650 + text.split(/\s+/).length * 260, (window.shopVoice?.duration(text) || 0) + 400));
    if (token !== generation) return false;
    actor.classList.remove('is-speaking'); await wait(550);
    return token === generation;
  }
  async function close() {
    if (closed || busy || document.hidden) return;
    busy = true; clearTimeout(idle); setMenu(false); talk.disabled = true;
    if (!await say('Gruk looks forward to serving you again.', 'pleased')) return;
    if (!await say('Somewhere else. Not today.', 'dismissive', false)) return;
    bubble.classList.remove('has-interacted'); await window.shopShutter.close();
    closed = true; busy = false; root.classList.add('is-renovations-closed');
    actor.classList.add('is-finished'); talk.hidden = true;
    announcement.textContent = 'Closed for renovations. Shopping is temporarily suspended following the event.';
    if (menu.contains(document.activeElement) || document.activeElement === talk) {
      const notice = document.querySelector('.renovation-notice'); notice.tabIndex = -1; notice.focus({preventScroll:true});
    }
  }
  async function answer(button, text) {
    if (busy || closed) return;
    if (!text) { await close(); return; }
    busy = true; clearTimeout(idle); setMenu(false); talk.disabled = true;
    button.disabled = true; answers++;
    if (!await say(text, text.startsWith('Look around') ? 'dismissive' : 'casual')) return;
    busy = false; talk.disabled = false;
    if (answers >= 3) await close(); else setMenu(true);
  }
  function prepare() {
    if (prepared) return prepared;
    actor = document.createElement('div'); actor.className = 'aftermath-gruk';
    const images = ['resting', 'speaking'].map(pose => {
      const image = new Image(); image.className = `aftermath-gruk-${pose}`;
      image.alt = pose === 'resting' ? 'Gruk, exhausted and soot-covered, slumped against the shop wall' : '';
      image.src = `/static/images/gruk-aftermath-${pose}.webp`; image.decoding = 'async';
      actor.append(image); return image;
    });
    scene.append(actor); menu.replaceChildren();
    document.querySelector('.shop-filters').after(menu);
    const heading = document.createElement('h2'); heading.className = 'sr-only'; heading.textContent = 'Ask Gruk about the event'; menu.append(heading);
    const options = document.createElement('div'); options.className = 'dialogue-options'; menu.append(options);
    for (const [question, reply] of choices) {
      const button = document.createElement('button'); button.type = 'button'; button.className = 'dialogue-option';
      button.textContent = question; button.addEventListener('click', () => answer(button, reply)); options.append(button);
    }
    const back = document.createElement('button'); back.type = 'button'; back.className = 'dialogue-return'; back.textContent = 'Back to what is left';
    back.addEventListener('click', () => {setMenu(false); talk.focus(); armIdle();}); menu.append(back);
    talk.addEventListener('click', () => {
      if (busy || closed) return;
      clearTimeout(idle); setMenu(menu.hidden); armIdle();
      if (!menu.hidden) menu.scrollIntoView({block:'nearest', behavior:'instant'});
    });
    menu.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !busy) {setMenu(false); talk.focus(); armIdle();}
    });
    for (const type of ['pointerdown', 'keydown', 'focusin']) document.addEventListener(type, armIdle, {passive:true});
    document.addEventListener('visibilitychange', () => {
      actor.classList.toggle('is-suspended', document.hidden); clearTimeout(idle);
      if (!document.hidden) armIdle();
    });
    window.addEventListener('pagehide', () => {generation++; clearTimeout(idle); window.shopVoice?.stop();});
    prepared = Promise.race([Promise.all(images.map(image => image.decode().catch(() => null))), wait(4000)]);
    return prepared;
  }
  async function start() {
    await prepare(); busy = true; talk.hidden = false; talk.disabled = true; await wait(650);
    if (!await say("Thank you for attending another successful session of Gruk's Secret Auction!", 'boastful')) return;
    if (!await say('Everything sold. Some things no longer exist. Very efficient.', 'pleased')) return;
    busy = false; talk.disabled = false; armIdle();
  }
  window.shopAftermath = {prepare, start, snapshot: () => ({busy, closed, answers, menuOpen: !menu.hidden})};
})();
