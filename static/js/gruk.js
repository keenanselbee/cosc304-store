// Shop chatter and the customer's preset conversation share Gruk's speech bubble.
(() => {
  const quote = document.querySelector('#gruk-quote');
  if (!quote) return;
  const defaultQuote = quote.dataset.defaultQuote;
  const initialQuote = quote.textContent.trim();
  const quotes = [defaultQuote,
    'You bring ears. Gruk brings gear. Good arrangement.',
    'Browse all you want. Touch cursed shelf at own risk.',
    'That dent? Premium dent.',
    'Sharp end goes away from customer. Usually.',
    'Gruk tested the shield. Wall lost.',
    'No haggling. Gruk already argued with price tag.'];
  const pitches = {
    1: 'Slightly used. Other fellow barely got a turn.',
    2: 'Two blades. Finally, both sides of an argument.',
    3: 'Every dent is an attack you do not have to catch.',
    4: 'Protects head. Good ideas sold separately.',
    5: 'Run away faster. Gruk calls that a winning feature.',
    6: 'Warm feeling guaranteed. Eyebrows not guaranteed.',
    7: 'Two thoughts per bottle. Do not drink before bed.',
    8: 'Warning label costs extra. This one has it free.'};
  const pitchCooldown = 6000;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const bubble = quote.closest('.speech-bubble');
  const talk = document.querySelector('#talk-to-gruk');
  const dialogue = document.querySelector('#gruk-dialogue');
  const products = document.querySelector('#shop-products');
  const announcement = document.querySelector('#gruk-announcement');
  const choices = [...document.querySelectorAll('[data-gruk-topic]')];
  const replies = {
    gear: 'Axe for problems. Shield for problems with friends.',
    elves: 'Elf called Gruk uncultured. Then asked for discount.'
  };
  const goodbye = 'Browse away. Gruk will be here counting ears.';
  let timer;
  let pool = [];
  let current = defaultQuote;
  let typing = false;
  let nextPitchAt = 0;
  let conversationOpen = false;
  let holdingReply = false;
  let greeted = false;
  let greetingUntil = 0;
  let greetingTimer = null;

  function cancelGreeting() { clearTimeout(greetingTimer); greetingTimer = null; }

  function reveal() {
    cancelGreeting();
    greeted = true;
    bubble.classList.add('has-interacted');
    document.removeEventListener('pointerdown', greet, true);
    document.removeEventListener('keydown', greetingKey, true);
  }
  function greet(event) {
    if (greeted || greetingTimer !== null || document.hidden) return;
    // Navigation/search should not begin a greeting on the page being left.
    const target = event?.target;
    if (target instanceof Element && target.closest('a[href], .shop-filters') &&
        !target.closest('#talk-to-gruk')) return;
    greetingTimer = setTimeout(() => {
      greetingTimer = null;
      if (greeted || document.hidden) return;
      reveal();
      // Protect the actual opening, excluding its half-second startup delay.
      greetingUntil = Date.now() + Math.max(5000, (window.shopVoice?.duration(initialQuote) || 0) + 1000);
      show(initialQuote);
    }, 500);
  }
  function greetingKey(event) {
    if (['Enter', ' '].includes(event.key)) greet(event);
  }

  function stop() {
    clearTimeout(timer);
    typing = false;
    bubble.classList.add('paused');
    quote.querySelectorAll('.quote-letter').forEach(letter => letter.style.visibility = 'visible');
  }
  function nextQuote() {
    holdingReply = false;
    if (!pool.length) {
      pool = [...quotes];
      for (let i = pool.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [pool[i], pool[j]] = [pool[j], pool[i]];
      }
      if (pool[0] === current) [pool[0], pool[1]] = [pool[1], pool[0]];
    }
    show(pool.shift());
  }
  function schedule() {
    if (greeted && !conversationOpen && !reducedMotion.matches && !document.hidden) {
      bubble.classList.remove('paused');
      timer = setTimeout(nextQuote, 10000);
    }
  }
  function show(text) {
    clearTimeout(timer);
    window.shopVoice?.speak(text);
    typing = true;
    current = text;
    quote.replaceChildren();
    const accessible = document.createElement('span');
    accessible.className = 'sr-only';
    accessible.textContent = text;
    const visual = document.createElement('span');
    visual.setAttribute('aria-hidden', 'true');
    const letters = [];
    text.split(/(\s+)/).forEach(word => {
      if (/^\s+$/.test(word)) { visual.append(document.createTextNode(word)); return; }
      const group = document.createElement('span');
      group.className = 'quote-word';
      for (const character of word) {
        const letter = document.createElement('span');
        letter.className = 'quote-letter';
        letter.textContent = character;
        letter.style.visibility = 'hidden';
        letter.style.setProperty('--delay', `${-Math.random() * 700}ms`);
        group.append(letter);
        letters.push(letter);
      }
      visual.append(group);
    });
    quote.append(accessible, visual);
    bubble.classList.remove('paused');
    let index = 0;
    function type() {
      if (reducedMotion.matches || document.hidden) { stop(); return; }
      if (index < letters.length) {
        letters[index++].style.visibility = 'visible';
        timer = setTimeout(type, 25);
      } else {
        typing = false;
        schedule();
      }
    }
    type();
  }
  function motionChanged() {
    stop();
    if (!greeted) return;
    // Changing motion preferences must never replace an answer with idle chatter.
    const text = current;
    if (reducedMotion.matches) {
      current = text;
      quote.textContent = text;
    } else {
      show(text);
    }
  }
  function pitch(card) {
    if (!greeted || Date.now() < greetingUntil || window.shopVoice?.snapshot().speaking ||
        conversationOpen || holdingReply || typing || reducedMotion.matches || document.hidden || Date.now() < nextPitchAt) return;
    const text = card.dataset.grukPitch || pitches[card.dataset.productId];
    if (!text || text === current) return;
    nextPitchAt = Date.now() + pitchCooldown;
    show(text);
  }
  document.querySelectorAll('.product-card').forEach(card => {
    card.addEventListener('pointerenter', () => pitch(card));
    card.addEventListener('focusin', event => {
      if (!card.contains(event.relatedTarget)) pitch(card);
    });
  });
  function reply(text, instant = false) {
    // Deliberate conversation/entry responses retain priority over decoration.
    reveal();
    holdingReply = true;
    // Only deliberate conversation is announced, never the decorative idle quotes.
    announcement.textContent = text;
    const nameAnnouncement = document.querySelector('#auction-name-announcement');
    if (nameAnnouncement) nameAnnouncement.textContent = text;
    if (instant) {
      stop();
      window.shopVoice?.speak(text, 'dismissive');
      current = text;
      quote.textContent = text;
      schedule();
    } else show(text);
  }
  const entryBusy = () => document.body.dataset.entryBusy === 'true';
  function closeConversation() {
    if (entryBusy()) return;
    conversationOpen = false;
    document.body.classList.remove('is-conversing');
    dialogue.hidden = true;
    products.hidden = false;
    talk.setAttribute('aria-expanded', 'false');
    choices.forEach(choice => choice.setAttribute('aria-pressed', 'false'));
    document.dispatchEvent(new Event('gruk:reset'));
    talk.focus({preventScroll: true});
    reply(goodbye);
  }
  talk.hidden = false;
  const visitUrl = new URL(location.href);
  const resetVisit = visitUrl.searchParams.get('gruk') === 'reset';
  let talkedBefore = false;
  try {
    if (resetVisit) localStorage.removeItem('gruk-talk-seen');
    talkedBefore = localStorage.getItem('gruk-talk-seen') === 'true';
  } catch (_) { /* The invitation still works without persistent storage. */ }
  if (resetVisit) {
    visitUrl.searchParams.delete('gruk');
    history.replaceState(null, '', visitUrl.pathname + visitUrl.search + visitUrl.hash);
  }
  talk.classList.toggle('is-unseen', !talkedBefore);
  function openConversation(text = 'What you want to know?') {
    if (entryBusy()) return;
    talk.classList.remove('is-unseen');
    try { localStorage.setItem('gruk-talk-seen', 'true'); } catch (_) { /* Optional preference. */ }
    const wasOpen = conversationOpen;
    conversationOpen = true;
    document.body.classList.add('is-conversing');
    products.hidden = true;
    dialogue.hidden = false;
    talk.setAttribute('aria-expanded', 'true');
    if (!wasOpen) document.dispatchEvent(new Event('gruk:reset'));
    reply(text);
    if (!wasOpen) window.scrollTo({top: 0, behavior: 'instant'});
    dialogue.querySelector('[data-dialogue-step]:not([hidden]) button')?.focus({preventScroll: true});
  }
  talk.addEventListener('click', () => {
    if (conversationOpen) closeConversation(); else openConversation();
  });
  document.addEventListener('gruk:locked', () => openConversation('Not sure Gruk trust you yet.'));
  if (visitUrl.searchParams.get('gruk') === 'auction') {
    visitUrl.searchParams.delete('gruk');
    history.replaceState(null, '', visitUrl.pathname + visitUrl.search);
    openConversation('Not sure Gruk trust you yet.');
  }
  choices.forEach(choice => choice.addEventListener('click', () => {
    if (entryBusy()) return;
    choices.forEach(button => button.setAttribute('aria-pressed', String(button === choice)));
    if (choice.dataset.grukTopic === 'backroom') document.dispatchEvent(new Event('gruk:backroom'));
    else reply(replies[choice.dataset.grukTopic]);
  }));
  document.querySelectorAll('[data-gruk-close]').forEach(button => {
    button.addEventListener('click', closeConversation);
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && conversationOpen && !document.querySelector('#auction-name-dialog[open]')) {
      event.preventDefault();
      closeConversation();
    }
  });
  document.addEventListener('gruk:reply', event => reply(event.detail.text, event.detail.instant));
  document.addEventListener('visibilitychange', () => { cancelGreeting(); stop(); if (!document.hidden) schedule(); });
  document.addEventListener('submit', cancelGreeting, true);
  window.addEventListener('pagehide', () => { cancelGreeting(); stop(); });
  reducedMotion.addEventListener('change', motionChanged);
  // shop-voice's capture listener unlocks audio before this first caption starts.
  document.addEventListener('pointerdown', greet, {capture: true, passive: true});
  document.addEventListener('keydown', greetingKey, true);
})();
