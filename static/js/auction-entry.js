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
  function showChoices(offers) {
    selectedChoice = null;
    quickChoices.replaceChildren();
    for (const offer of offers || []) {
      const button = document.createElement('button'); button.type = 'button';
      button.className = 'quick-character'; button.setAttribute('aria-pressed', 'false');
      const portrait = document.createElement('span'); portrait.className = `quick-portrait portrait-${offer.race}`; portrait.setAttribute('aria-hidden', 'true');
      const text = document.createElement('span'), name = document.createElement('strong'), race = document.createElement('small');
      name.textContent = offer.name; race.textContent = offer.race;
      text.append(name, race); button.append(portrait, text);
      button.addEventListener('click', () => {
        selectedChoice = offer;
        quickChoices.querySelectorAll('button').forEach(item => item.setAttribute('aria-pressed', String(item === button)));
        quickJoin.textContent = `Join as ${offer.name}`; quickJoin.disabled = false;
      });
      quickChoices.append(button);
    }
    quickJoin.textContent = 'Choose a character'; quickJoin.disabled = true;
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
  const shutter = document.querySelector('#shop-shutter');
  const nav = document.querySelector('[data-gruk-auction]');
  const transition = document.querySelector('#auction-transition');
  const transitionError = document.querySelector('#transition-error');
  const muteButtons = document.querySelectorAll('[data-sound-toggle]');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let pending = false;
  let terminal = false;
  let navigating = false;
  let entryScheduled = false;
  let autoEntryTimer;
  let transitionId = 0;
  let audioContext;
  let masterGain;
  let shutterBuffer;
  let decodingShutter;
  // Measured onset of the impact in Keenan's mix, not its later peak or end.
  const shutterImpact = 1.915;
  const shutterAudio = fetch('/static/audio/shutter-close.wav')
    .then(response => response.ok ? response.arrayBuffer() : null).catch(() => null);
  let muted = false;
  try { muted = localStorage.getItem('gruk-auction-muted') === 'true'; } catch (_) { /* Optional preference. */ }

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
        say(data.speech);
        nameError.textContent = data.field_error;
        nameError.hidden = false;
        input.setAttribute('aria-invalid', 'true');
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
        password.value = '';
        if (dialog.open) dialog.close();
        say(data.speech);
        const boardWasLocked = nav.dataset.unlocked !== 'true';
        revealAuction();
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
      if (dialog.open) input.focus({preventScroll: true});
      else if (!terminal && nav.dataset.unlocked !== 'true') {
        document.querySelector('[data-dialogue-step]:not([hidden]) button')?.focus({preventScroll: true});
      }
    }
  }

  function renderSound() {
    const silent = muted || !window.shopVoice?.snapshot().running;
    muteButtons.forEach(button => {
      button.setAttribute('aria-pressed', String(silent));
      button.title = silent ? 'Enable sound' : 'Mute sound';
      button.setAttribute('aria-label', button.title);
    });
  }
  function updateMute() {
    window.shopVoice?.setMuted(muted);
    renderSound();
    if (masterGain && audioContext) masterGain.gain.setValueAtTime(muted ? 0 : .6, audioContext.currentTime);
  }
  function stopAudio() {
    if (audioContext) audioContext.close().catch(() => {});
    audioContext = undefined;
    masterGain = undefined;
    shutterBuffer = undefined;
    decodingShutter = undefined;
  }
  function prepareAudio() {
    // Created inside the user's click gesture; sound failure never blocks navigation.
    try {
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (!audioContext) {
        audioContext = new Audio();
        masterGain = audioContext.createGain();
        masterGain.connect(audioContext.destination);
      }
      updateMute();
      audioContext.resume().catch(() => {});
      if (!decodingShutter) {
        const context = audioContext;
        decodingShutter = shutterAudio.then(bytes => bytes ? context.decodeAudioData(bytes.slice(0)) : null)
          .then(buffer => { if (audioContext === context) shutterBuffer = buffer; }).catch(() => {});
      }
    } catch (_) { stopAudio(); }
  }
  async function closeShutter() {
    window.shopVoice?.stop();
    // A slow/missing sound file must never trap a visitor in the entrance.
    if (decodingShutter && !shutterBuffer) await Promise.race([decodingShutter, wait(200)]);
    const instant = reducedMotion.matches;
    const lead = instant ? 0 : .05;
    let soundDuration = 0;
    if (shutterBuffer && audioContext?.state === 'running' && masterGain) {
      try {
        const sound = audioContext.createBufferSource();
        sound.buffer = shutterBuffer;
        sound.connect(masterGain);
        // Instant closure uses only the impact/tail, without a detached sliding sound.
        sound.start(audioContext.currentTime + lead, instant ? shutterImpact : 0);
        soundDuration = shutterBuffer.duration - (instant ? shutterImpact : 0);
        sound.onended = () => sound.disconnect();
      } catch (_) { /* Visual closure still works if audio is unavailable. */ }
    }
    shutter.style.transition = 'none';
    shutter.classList.add('is-closed');
    if (!instant) {
      const animation = shutter.animate([{transform: 'translateY(-103%)'}, {transform: 'translateY(0)'}], {
        duration: shutterImpact * 1000, delay: lead * 1000,
        easing: 'cubic-bezier(.45,0,.75,1)', fill: 'backwards'
      });
      await Promise.race([animation.finished.catch(() => {}), wait((shutterImpact + lead) * 1000 + 150)]);
      if (!reducedMotion.matches && !document.hidden) {
        frame.classList.add('shutter-impact');
        setTimeout(() => frame.classList.remove('shutter-impact'), 200);
      }
    }
    return Math.max(0, soundDuration - (instant ? 0 : shutterImpact));
  }
  function footsteps() {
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
      const response = await fetch(nav.dataset.auctionUrl, {cache: 'no-store', signal: controller.signal});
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
    document.querySelector('#skip-auction-transition').focus();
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
  muteButtons.forEach(button => button.addEventListener('click', () => {
    muted = !muted && Boolean(window.shopVoice?.snapshot().running);
    prepareAudio();
    updateMute();
    if (!muted) window.shopVoice?.unlock();
    try { localStorage.setItem('gruk-auction-muted', String(muted)); } catch (_) { /* Optional preference. */ }
  }));
  document.querySelector('#shop-sound-toggle').hidden = false;
  document.addEventListener('shop-voice-state', renderSound);
  window.addEventListener('storage', event => {
    if (event.key === 'gruk-auction-muted') { muted = event.newValue === 'true'; updateMute(); }
  });
  updateMute();
  window.addEventListener('pagehide', () => { clearTimeout(autoEntryTimer); stopAudio(); });
  window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
})();
