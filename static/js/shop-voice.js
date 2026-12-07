// Optional local Gruk speech. Captions and server-owned entry decisions work without it.
(() => {
  if (!document.querySelector('#gruk-quote')) return;
  let ctx, active, run = 0, unlocked = false, muted = false, bank = [], decoded, unlocking;
  try { muted = localStorage.getItem('gruk-auction-muted') === 'true'; } catch (_) {}
  const bytes = new Map();
  async function fetchFile(url, json = false) {
    const abort = new AbortController(), timer = setTimeout(() => abort.abort(), 8000);
    try {
      const response = await fetch(url, {signal: abort.signal});
      if (!response.ok) throw Error('Voice unavailable');
      return json ? await response.json() : await response.arrayBuffer();
    } finally { clearTimeout(timer); }
  }
  const ready = fetchFile('/static/audio/shop/browser-manifest.json', true).then(async data => {
    bank = data.bank;
    const queue = [...bank];
    await Promise.all(Array.from({length: 4}, async () => {
      while (queue.length) {
        const clip = queue.shift();
        if (!clip.url.startsWith('/static/audio/shop/')) throw Error('Invalid voice URL');
        bytes.set(clip.id, await fetchFile(clip.url));
      }
    }));
    return true;
  }).catch(() => false);
  function stop() {
    run++;
    if (active) { try { active.stop(); } catch (_) {} active.disconnect(); active = null; }
  }
  function soundState() { document.dispatchEvent(new Event('shop-voice-state')); }
  async function unlock() {
    if (muted || document.hidden) return false;
    try {
      const Audio = window.AudioContext || window.webkitAudioContext;
      if (!ctx) {
        ctx = new Audio();
        ctx.addEventListener('statechange', soundState);
      }
      await ctx.resume(); unlocked = ctx.state === 'running';
      if (unlocked) try { sessionStorage.setItem('gruk-sound-unlocked', 'true'); } catch (_) {}
      return unlocked;
    } catch (_) { return false; }
    finally { soundState(); }
  }
  function plan(text, intent = 'casual') {
    if (intent === 'tired' && text === 'Somewhere else. Not today.' && bank.length) {
      // A weary farewell using the approved voice bank, with deliberate pauses
      // between Somewhere / else / Not / today. Captions stay unchanged.
      const byId = new Map(bank.map(clip => [clip.id, clip]));
      const words = text.split(' '), events = [], wordEvents = [];
      const phrases = [
        {clips: ['long', 'soft'], rate: .85, gain: .80, pause: .60},
        {clips: ['low'], rate: .82, gain: .74, pause: .80},
        {clips: ['soft'], rate: .80, gain: .70, pause: .55},
        {clips: ['long', 'fall'], rate: .80, gain: .66, pause: .25},
      ];
      let time = .08;
      phrases.forEach((phrase, index) => {
        wordEvents.push({at: time, index, word: words[index]});
        phrase.clips.forEach(suffix => {
          const id = `gruk-${suffix}`, duration = byId.get(id).seconds / phrase.rate;
          events.push({at: time, id, gain: phrase.gain, playbackRate: phrase.rate, duration, wordIndex: index});
          time += duration + .035;
        });
        time += phrase.pause;
      });
      return {text, intent, events, wordEvents, duration: time};
    }
    return window.GrukSpeech && bank.length ? window.GrukSpeech.plan(text, bank,
      {intent, intensity: .6, seed: 17, pace: 1}) : null;
  }
  async function speak(text, intent = 'casual') {
    stop(); const token = run, started = performance.now();
    if (!ctx || muted || document.hidden) return;
    await unlocking;
    if (!unlocked || token !== run || muted || document.hidden) return;
    if (!await ready || token !== run) return;
    decoded ||= Promise.all(bank.map(async c => [c.id, await ctx.decodeAudioData(bytes.get(c.id).slice(0))]))
      .then(entries => new Map(entries)).catch(() => null);
    const samples = await decoded, speech = plan(text, intent);
    if (!samples || !speech || token !== run || muted || document.hidden ||
        ctx.state !== 'running' || performance.now() - started > 700) return;
    // One bounded mono buffer prevents overlapping lines and supports dynamic names
    // without sending account text to a service. Same interpolation as the auction export.
    const rate = 24000, buffer = ctx.createBuffer(1, Math.ceil(speech.duration * rate), rate);
    const output = buffer.getChannelData(0);
    for (const event of speech.events) {
      const sample = samples.get(event.id), input = sample.getChannelData(0);
      const speed = (event.playbackRate || 1) * sample.sampleRate / rate, at = Math.round(event.at * rate);
      for (let i = 0; i < input.length / speed && at + i < output.length; i++) {
        const position = i * speed, n = Math.floor(position), blend = position - n;
        if (n + 1 < input.length) output[at + i] += (input[n] * (1 - blend) + input[n + 1] * blend) * event.gain;
      }
    }
    let peak = 0;
    for (const x of output) peak = Math.max(peak, Math.abs(x));
    const gain = Math.min(1, .56 / (peak || 1)) * .85;
    for (let i = 0; i < output.length; i++) output[i] *= gain * Math.min(1, i / 120, (output.length - 1 - i) / 180);
    active = ctx.createBufferSource(); active.buffer = buffer; active.connect(ctx.destination);
    const source = active;
    source.onended = () => { source.disconnect(); if (active === source) active = null; };
    source.start();
  }
  function prime(event) {
    if (event?.target instanceof Element && event.target.closest('[data-sound-toggle]')) return;
    unlocking = unlock();
  }
  function setMuted(value) {
    if (muted === value) return;
    muted = value; stop(); if (!muted && ctx) prime(); soundState();
  }
  window.shopVoice = {speak, stop, plan, setMuted, unlock: prime,
    duration: (text, intent) => (plan(text, intent)?.duration || 0) * 1000,
    snapshot: () => ({unlocked, running: unlocked && ctx?.state === 'running', muted, speaking: Boolean(active), samples: bytes.size})};
  // Capture runs before click handlers request their first line.
  document.addEventListener('pointerdown', prime, {capture: true, passive: true});
  document.addEventListener('keydown', event => { if (['Enter', ' '].includes(event.key)) prime(event); }, true);
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  window.addEventListener('pagehide', stop);
  window.addEventListener('storage', event => { if (event.key === 'gruk-auction-muted') setMuted(event.newValue === 'true'); });
  // Resume a choice already made in this tab; browser autoplay policy still wins.
  try { if (sessionStorage.getItem('gruk-sound-unlocked') === 'true' && !muted) prime(); } catch (_) {}
})();
