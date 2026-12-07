// One shutter recording and closure for entry, rejection and the Prism aftermath.
(() => {
  const shutter = document.querySelector('#shop-shutter');
  if (!shutter) return;
  const frame = document.querySelector('.store-frame');
  const muteButtons = document.querySelectorAll('[data-sound-toggle]');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const wait = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
  let audioContext;
  let masterGain;
  let shutterBuffer;
  let decodingShutter;
  // Measured onset of the impact in Keenan's mix, not its later peak or end.
  const shutterImpact = 1.915;
  const shutterAudio = fetch('/static/audio/shutter-close.mp3')
    .then(response => response.ok ? response.arrayBuffer() : null).catch(() => null);
  let muted = false;
  try { muted = localStorage.getItem('gruk-auction-muted') === 'true'; } catch (_) { /* Optional preference. */ }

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
    if (masterGain && audioContext) masterGain.gain.setValueAtTime(muted || document.hidden ? 0 : .6, audioContext.currentTime);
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
      const resumed = audioContext.resume().catch(() => {});
      if (!decodingShutter) {
        const context = audioContext;
        decodingShutter = shutterAudio.then(bytes => bytes ? context.decodeAudioData(bytes.slice(0)) : null)
          .then(buffer => { if (audioContext === context) shutterBuffer = buffer; }).catch(() => {});
      }
      return Promise.all([resumed, decodingShutter]);
    } catch (_) { stopAudio(); return Promise.resolve(); }
  }
  async function closeShutter() {
    window.shopVoice?.stop();
    // A slow/missing sound file must never trap a visitor in the entrance.
    if (!muted && !document.hidden) await Promise.race([prepareAudio(), wait(1000)]);
    const instant = reducedMotion.matches;
    const lead = instant ? 0 : .05;
    let soundDuration = 0;
    if (!muted && !document.hidden && shutterBuffer && audioContext?.state === 'running' && masterGain) {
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

  window.shopShutter = {close: closeShutter, prepareAudio, stopAudio,
    get context() { return audioContext; }, get gain() { return masterGain; }};
  window.addEventListener('pagehide', stopAudio);
  document.addEventListener('visibilitychange', updateMute);
  // Prime during the first shop interaction, before a quick unlocked entry.
  const prime = () => { if (!muted && !document.hidden) prepareAudio(); };
  document.addEventListener('pointerdown', prime, {capture: true, passive: true});
  document.addEventListener('keydown', event => { if (['Enter', ' '].includes(event.key)) prime(); }, true);
  // Restore the tab's audio choice after the finale's full-page navigation.
  // Autoplay restrictions never trap navigation or replay a missed sound.
  if (document.documentElement.classList.contains('is-renovations')) {
    try { if (sessionStorage.getItem('gruk-sound-unlocked') === 'true') prime(); } catch (_) {}
  }
})();
