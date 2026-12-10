// Entry presentation only. Flask validates the choices and grants signed-session access.
(() => {
  if (document.documentElement.classList.contains('is-renovations')) return;
  const dialog = document.querySelector('#auction-name-dialog');
  if (!dialog) return;
  const form = document.querySelector('#auction-name-form');
  const input = document.querySelector('#auction-name');
  const password = document.querySelector('#auction-password');
  const accountMode = document.querySelector('#auction-account-mode');
  const quickChoices = document.querySelector('#quick-choices');
  const quickJoin = document.querySelector('#quick-join');
  let selectedChoice = null;
  function showChoices(offers, preferredRace = '') {
    selectedChoice = null;
    quickChoices.replaceChildren();
    for (const offer of offers || []) {
      const button = document.createElement('button'); button.type = 'button';
      button.className = 'quick-character'; button.setAttribute('aria-pressed', 'false');
      const portrait = document.createElement('span'); portrait.className = `quick-portrait portrait-${offer.race}`; portrait.setAttribute('aria-hidden', 'true');
      const text = document.createElement('span'), name = document.createElement('strong'), race = document.createElement('small');
      name.textContent = offer.name; race.textContent = offer.race;
      text.append(name, race); button.append(portrait, text);
      const select = () => {
        selectedChoice = offer;
        quickChoices.querySelectorAll('button').forEach(item => item.setAttribute('aria-pressed', String(item === button)));
        quickJoin.textContent = `Join as ${offer.name}`; quickJoin.disabled = false;
      };
      button.addEventListener('click', select);
      quickChoices.append(button);
      if (offer.race === preferredRace) select();
    }
    if (!selectedChoice) { quickJoin.textContent = 'Choose a character'; quickJoin.disabled = true; }
  }
  quickJoin.addEventListener('click', () => { if (selectedChoice) choose('name', null, 'guest'); });
  document.querySelector('#quick-roll').addEventListener('click', () => choose('suggest'));
  let mode = 'register';
  accountMode.addEventListener('click', () => {
    mode = mode === 'register' ? 'login' : 'register';
    document.querySelector('#auction-account-title').textContent = mode === 'register' ? 'Create your account' : 'Sign in';
    accountMode.textContent = mode === 'register' ? 'Already registered? Sign in' : 'New here? Create an account';
    password.autocomplete = mode === 'register' ? 'new-password' : 'current-password';
    document.querySelector('#auction-password-help').hidden = mode === 'login';
    nameError.hidden = true;
    positionNameDialog();
  });
  const nameError = document.querySelector('#auction-name-error');
  const flowError = document.querySelector('#entry-error');
  const dialogue = document.querySelector('#gruk-dialogue');
  const bubble = document.querySelector('.speech-bubble');
  const frame = document.querySelector('.store-frame');
  const nav = document.querySelector('[data-gruk-auction]');
  let backgroundWarmup = null;
  function prepareRoomBackground() {
    const source = nav.dataset.auctionBackground;
    if (!source || backgroundWarmup) return;
    backgroundWarmup = new Image(); backgroundWarmup.fetchPriority = 'low';
    backgroundWarmup.src = source;
    backgroundWarmup.decode().catch(() => {});
  }
  const transition = document.querySelector('#auction-transition');
  const transitionError = document.querySelector('#transition-error');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let pending = false;
  let terminal = false;
  let navigating = false;
  let entryScheduled = false;
  let autoEntryTimer;
  let transitionId = 0;
  const {prepareAudio, stopAudio, close: closeShutter} = window.shopShutter;

  const wait = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
  const say = (text, instant = false) => document.dispatchEvent(new CustomEvent('gruk:reply', {detail: {text, instant}}));
  function setBusy(value) {
    pending = value;
    document.body.dataset.entryBusy = String(value || terminal || entryScheduled);
    dialogue.setAttribute('aria-busy', String(value));
    document.querySelectorAll('#gruk-dialogue button, .shop-filters button, .shop-filters input, #auction-name-dialog button, #auction-name-dialog input').forEach(control => {
      control.disabled = value || entryScheduled;
    });
    quickJoin.disabled = value || entryScheduled || !selectedChoice;
  }
  function step(name, focus = true) {
    document.querySelectorAll('[data-dialogue-step]').forEach(group => {
      group.hidden = group.dataset.dialogueStep !== name;
    });
    flowError.hidden = true;
    const allowance = document.querySelector('#entry-allowance');
    if (allowance) allowance.hidden = true;
    if (focus) document.querySelector(`[data-dialogue-step="${name}"] button`)?.focus({preventScroll: true});
  }
  function positionNameDialog() {
    if (!dialog.open) return;
    // Center on the laptop viewport, moving down only enough to keep Gruk's bubble clear.
    const height = dialog.getBoundingClientRect().height;
    const top = Math.max((innerHeight - height) / 2, bubble.getBoundingClientRect().bottom + 18);
    dialog.style.setProperty('--name-dialog-top', `${Math.max(12, Math.min(top, innerHeight - height - 12))}px`);
  }
  function openNameDialog() {
    nameError.hidden = true;
    input.removeAttribute('aria-invalid');
    window.scrollTo({top: 0, behavior: 'instant'});
    dialog.showModal();
    positionNameDialog();
    input.focus({preventScroll: true});
  }
  function cancelName() {
    if (pending) return;
    dialog.close();
    step('main');
    say('No name, no entry. Gruk can wait.');
  }
  function revealAuction() {
    const newlyUnlocked = nav.dataset.unlocked !== 'true';
    nav.dataset.unlocked = 'true';
    nav.href = nav.dataset.auctionUrl;
    nav.setAttribute('aria-label', 'Auction');
    nav.classList.add('is-unlocked', 'auction-ready');
    if (newlyUnlocked && !reducedMotion.matches) {
      nav.classList.add('is-unlocking');
      setTimeout(() => nav.classList.remove('is-unlocking'), 900);
    }
    step('main', false);
    window.scrollTo({top: 0, behavior: 'instant'});
    nav.focus({preventScroll: true});
  }
  async function reject(speech) {
    terminal = true;
    document.body.dataset.entryBusy = 'true';
    if (dialog.open) dialog.close();
    say(speech, true);
    document.querySelector('#entry-announcement').textContent = speech;
    frame.inert = true;
    window.scrollTo({top: 0, behavior: 'instant'});
    await wait(Math.max(1700, Math.min(12000, (window.shopVoice?.duration(speech) || 0) + 300)));
    await closeShutter();
    document.querySelector('#shop-closed').hidden = false;
    document.querySelector('#reload-shop').focus();
  }
  async function choose(action, answer, accountType = mode) {
    if (pending || terminal || entryScheduled) return;
    prepareAudio(); // Unlock sound within the click, before the server request or reading pause.
    setBusy(true);
    let freshCharacter = false;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch(dialog.dataset.entryUrl, {
        method: 'POST', credentials: 'same-origin', signal: controller.signal,
        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': dialog.dataset.csrf},
        body: JSON.stringify(action === 'name' ? {action, name: input.value, password: password.value, mode: accountType, choice: selectedChoice?.token} : {action, answer})
      });
      const data = await response.json();
      if (data.csrf) dialog.dataset.csrf = data.csrf;
      if (response.status === 422 && data.field_error) {
        if (accountType === 'guest' && data.code === 'quick_name_taken' && data.choices?.length) {
          showChoices(data.choices, data.preferred_race);
          freshCharacter = Boolean(selectedChoice);
        }
        say(data.speech);
        nameError.textContent = data.field_error;
        nameError.hidden = false;
        if (accountType !== 'guest') input.setAttribute('aria-invalid', 'true');
        positionNameDialog();
        return;
      }
      if (!response.ok) throw new Error(data.error || 'Unable to check that answer. Try again.');
      if (data.choices) showChoices(data.choices);
      if (action === 'suggest') return;
      if (data.stage === 'rejected') { await reject(data.speech); return; }
      if (data.stage === 'name') {
        openNameDialog();
        say(data.speech);
      } else if (data.stage === 'accepted') {
        prepareRoomBackground();
        password.value = '';
        if (dialog.open) dialog.close();
        say(data.speech);
        const boardWasLocked = nav.dataset.unlocked !== 'true';
        revealAuction();
        const allowance = document.querySelector('#entry-allowance');
        if (allowance) {
          if (data.class_demo_bonus) step('accepted', false);
          allowance.hidden = !data.class_demo_bonus;
          allowance.textContent = data.class_demo_bonus
            ? `Class demo allowance: ${data.starting_ears} ears, including a ${data.class_demo_bonus}-ear bonus. Your balance: ${data.balance} ears.` : '';
        }
        if (data.enter) {
          entryScheduled = true;
          // Read the welcome for two seconds; allow another 850 ms only if the board falls.
          autoEntryTimer = setTimeout(enterAuction, Math.max(reducedMotion.matches || !boardWasLocked ? 2000 : 2850,
            Math.min(12000, (window.shopVoice?.duration(data.speech) || 0) + 300)));
        }
      } else if (data.stage === 'elf' || data.stage === 'count') {
        step(data.stage, false);
        say(data.speech);
      } else throw new Error('Unable to check that answer. Try again.');
    } catch (error) {
      const target = dialog.open ? nameError : flowError;
      target.textContent = error.name === 'AbortError' ? 'The request timed out. Try again.' :
        (error instanceof TypeError ? 'Connection lost. Check your connection and try again.' : error.message);
      target.hidden = false;
      positionNameDialog();
    } finally {
      clearTimeout(timeout);
      setBusy(false);
      if (dialog.open) (freshCharacter ? quickJoin : input).focus({preventScroll: true});
      else if (!terminal && nav.dataset.unlocked !== 'true') {
        document.querySelector('[data-dialogue-step]:not([hidden]) button')?.focus({preventScroll: true});
      }
    }
  }

  function footsteps() {
    const audioContext = window.shopShutter.context, masterGain = window.shopShutter.gain;
    if (!audioContext || !masterGain) return;
    // Heavy bootfalls: deeper bass, a wooden resonance and a short muted scuff.
    for (let i = 0; i < 6; i++) {
      const at = audioContext.currentTime + .1 + i * .5;
      const volume = audioContext.createGain();
      volume.gain.setValueAtTime(.0001, at);
      volume.gain.exponentialRampToValueAtTime((.56 - i * .03) * 1.5, at + .009);
      volume.gain.exponentialRampToValueAtTime(.0001, at + .36);
      volume.connect(masterGain);
      const thud = audioContext.createOscillator();
      thud.frequency.setValueAtTime(i % 2 ? 68 : 58, at);
      thud.frequency.exponentialRampToValueAtTime(28, at + .28);
      thud.connect(volume);
      thud.start(at); thud.stop(at + .37);
      // Low-mid body keeps the weight audible on laptop speakers, not just subwoofers.
      const wood = audioContext.createOscillator();
      const woodLevel = audioContext.createGain();
      wood.type = 'triangle';
      wood.frequency.setValueAtTime(i % 2 ? 145 : 125, at);
      wood.frequency.exponentialRampToValueAtTime(85, at + .18);
      woodLevel.gain.value = .22;
      wood.connect(woodLevel); woodLevel.connect(volume);
      wood.start(at); wood.stop(at + .3);
      const buffer = audioContext.createBuffer(1, Math.ceil(audioContext.sampleRate * .17), audioContext.sampleRate);
      const samples = buffer.getChannelData(0);
      for (let n = 0; n < samples.length; n++) samples[n] = (Math.random() * 2 - 1) * .35;
      const noise = audioContext.createBufferSource();
      const filter = audioContext.createBiquadFilter();
      filter.type = 'lowpass'; filter.frequency.value = 450;
      noise.buffer = buffer; noise.connect(filter); filter.connect(volume);
      noise.start(at); noise.stop(at + .17);
    }
  }
  async function navigateToAuction() {
    if (navigating) return;
    navigating = true;
    transitionId++;
    stopAudio();
    transitionError.hidden = true;
    document.querySelector('#transition-caption').textContent = 'Entering the auction…';
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch(nav.dataset.auctionUrl, {method: 'HEAD', cache: 'no-store', signal: controller.signal});
      if (!response.ok || response.redirected) throw new Error('Entry unavailable');
      window.location.assign(nav.dataset.auctionUrl);
    } catch (_) {
      navigating = false;
      document.querySelector('#transition-caption').textContent = 'Unable to enter the back room.';
      transitionError.hidden = false;
      document.querySelector('#retry-auction-entry').focus();
    } finally { clearTimeout(timeout); }
  }
  async function enterAuction() {
    if (pending || terminal) return;
    clearTimeout(autoEntryTimer);
    entryScheduled = false;
    terminal = true;
    document.body.dataset.entryBusy = 'true';
    const id = ++transitionId;
    prepareAudio();
    frame.inert = true;
    window.scrollTo({top: 0, behavior: 'instant'});
    const soundTail = await closeShutter();
    if (!reducedMotion.matches) await wait(300); // Give the landing a brief visual beat.
    document.querySelector('#transition-caption').textContent = 'The shutter settles…';
    transition.hidden = false;
    requestAnimationFrame(() => transition.classList.add('is-visible'));
    // Start at the transition region; Tab selects Skip with its keyboard outline.
    transition.focus({preventScroll: true});
    if (reducedMotion.matches) {
      await wait(soundTail * 1000);
      if (id === transitionId) navigateToAuction();
      return;
    }
    await wait(Math.max(350, soundTail * 1000 - 300));
    if (id !== transitionId) return;
    document.querySelector('#transition-caption').textContent = 'Heavy footsteps descend the stairs…';
    footsteps();
    await wait(3200);
    if (id === transitionId) navigateToAuction();
  }

  document.addEventListener('gruk:backroom', () => choose('start'));
  document.addEventListener('gruk:reset', () => step('main', false));
  document.querySelectorAll('[data-entry-action]').forEach(button => {
    button.addEventListener('click', () => choose(button.dataset.entryAction, button.dataset.answer));
  });
  form.addEventListener('submit', event => { event.preventDefault(); choose('name'); });
  document.querySelector('#cancel-auction-name').addEventListener('click', cancelName);
  dialog.addEventListener('cancel', event => { event.preventDefault(); cancelName(); });
  dialog.addEventListener('keydown', event => {
    if (event.key !== 'Tab') return;
    const controls = [...dialog.querySelectorAll('input:not(:disabled), button:not(:disabled)')]
      .filter(control => control.getClientRects().length);
    const first = controls[0], last = controls[controls.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault(); last?.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault(); first?.focus();
    }
  });
  window.addEventListener('resize', positionNameDialog);
  window.addEventListener('scroll', positionNameDialog, {passive: true});
  nav.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (pending || terminal) return;
    if (nav.dataset.unlocked === 'true') enterAuction();
    else { prepareAudio(); document.dispatchEvent(new Event('gruk:locked')); window.scrollTo({top: 0, behavior: 'instant'}); }
  });
  document.querySelector('#reload-shop').addEventListener('click', () => location.reload());
  document.querySelector('#skip-auction-transition').addEventListener('click', navigateToAuction);
  document.querySelector('#retry-auction-entry').addEventListener('click', navigateToAuction);
  document.querySelector('#return-from-transition').addEventListener('click', () => location.reload());
  window.addEventListener('pagehide', () => { clearTimeout(autoEntryTimer); stopAudio(); });
  window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
})();
