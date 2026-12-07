// Shop chatter and the customer's preset conversation share Gruk's speech bubble.
(() => {
  if (document.documentElement.classList.contains('is-renovations')) return;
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
  // Ordinary conversation is local display state. Only backroom hands off to
  // the existing server-validated entrance; these replies never grant access.
  const conversations = {
    gear: {line: 'Axe for problems. Shield for problems with friends.', choices: [
      ['weapons', 'Something sharp.', 'gear'], ['protection', 'Something to keep me alive.', 'shield'], ['potions', 'What about your potions?', 'potion']]},
    weapons: {line: 'Bigger Argument has two blades. Saves time explaining twice.', choices: [
      ['protection', 'And if they argue back?', 'shield'], ['potions', 'Anything less heavy?', 'potion']]},
    protection: {line: 'Dented shield already knows where attacks go. Very experienced.', choices: [
      ['weapons', 'I prefer to hit first.', 'gear'], ['potions', 'And if the shield misses?', 'potion']]},
    potions: {line: 'Red one for courage. Blue one for thinking. Gruk keeps them apart.', choices: [
      ['weapons', 'An axe sounds safer.', 'gear'], ['stock', 'Where do you find this stuff?', 'shop']]},
    elves: {line: 'Elf called Gruk uncultured. Then asked for discount.', choices: [
      ['insult', 'Uncultured? You?', 'question'], ['discount', 'Did he get the discount?', 'coins'], ['forgive', 'Would you ever forgive him?', 'ear']]},
    insult: {line: 'Gruk owns three spoons. One for special occasions. Very cultured.', choices: [
      ['discount', 'So, about that discount...', 'coins'], ['forgive', 'Perhaps he was having a bad day?', 'ear']]},
    discount: {line: 'Gruk doubled price. Then offered half off. Elf very pleased.', choices: [
      ['forgive', 'Does that make you even?', 'ear'], ['gear', 'What do you recommend for me?', 'gear']]},
    forgive: {line: 'Gruk willing to forgive. Written apology. Full price. In that order.', choices: [
      ['place', 'Tell me about your shop instead.', 'shop'], ['gear', 'Let us talk equipment.', 'gear']]},
    place: {line: 'Good gear in front. Interesting business in back. Mind the shelves.', choices: [
      ['gruk', 'How did you become a merchant?', 'question'], ['stock', 'Where do you get your stock?', 'shop'], ['backroom', 'What is in the back room?', 'auction']]},
    gruk: {line: 'Gruk carried too much loot. Opened shop. Now customers carry it.', choices: [
      ['stock', 'Where does the loot come from?', 'shop'], ['gear', 'Help me choose some.', 'gear']]},
    stock: {line: 'Previous owners very generous. Some knew about it.', choices: [
      ['worried', 'Should I be worried?', 'question'], ['gear', 'Show me your recommendations.', 'gear']]},
    worried: {line: 'Only if shelf whispers your name. Then fetch Gruk. Do not answer.', choices: [
      ['potions', 'Perhaps I will stick to potions.', 'potion'], ['backroom', 'And the back room?', 'auction']]}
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
    if (greeted || greetingTimer !== null || document.hidden || entryBusy()) return;
    // Navigation/search should not begin a greeting on the page being left.
    const target = event?.target;
    if (target instanceof Element && target.closest('a[href], .shop-filters') &&
        !target.closest('#talk-to-gruk')) return;
    greetingTimer = setTimeout(() => {
      greetingTimer = null;
      // Entry may start during this delay. Never greet over the shutter/footsteps.
      if (greeted || document.hidden || entryBusy()) return;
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
    if (entryBusy()) return;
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
    if (greeted && !conversationOpen && !reducedMotion.matches && !document.hidden && !entryBusy()) {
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
    if (entryBusy() || !greeted || Date.now() < greetingUntil || window.shopVoice?.snapshot().speaking ||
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
  function showConversation(topic) {
    if (topic === 'main') {
      document.dispatchEvent(new Event('gruk:reset'));
      reply('What else you want to know?');
      dialogue.querySelector('[data-dialogue-step=main] button')?.focus({preventScroll: true});
      return;
    }
    const node = conversations[topic];
    if (!node) return;
    const group = dialogue.querySelector('[data-dialogue-step=conversation]');
    const template = document.querySelector('#gruk-dialogue-option');
    group.replaceChildren();
    for (const [next, text, icon] of [...node.choices, ['main', 'Something else...', 'back']]) {
      const button = template.content.firstElementChild.cloneNode(true);
      button.dataset.grukTopic = next;
      button.querySelector('use').setAttribute('href', `#gruk-icon-${icon}`);
      button.querySelector('.dialogue-option-label').textContent = text;
      group.append(button);
    }
    dialogue.querySelectorAll('[data-dialogue-step]').forEach(step => { step.hidden = step !== group; });
    reply(node.line);
    group.querySelector('button')?.focus({preventScroll: true});
  }
  dialogue.addEventListener('click', event => {
    if (entryBusy()) return;
    const choice = event.target.closest('[data-gruk-topic]');
    if (!choice || choice.disabled) return;
    if (choice.dataset.grukTopic === 'backroom') document.dispatchEvent(new Event('gruk:backroom'));
    else showConversation(choice.dataset.grukTopic);
  });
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
