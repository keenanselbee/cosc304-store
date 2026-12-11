// Original deterministic synthesis. Workshop only; no auction state.
(() => {
  'use strict';
  const rate = 24000;
  const styles = [
    {id: 'wood', name: 'Desk knock', seconds: .28, copy: 'A firm wooden tap with a crisp edge. Grounded and restrained; compare carefully against the low voice.'},
    {id: 'clink', name: 'Counter clink', seconds: .38, copy: 'A bright metallic tick over a small counter knock. The recommended starting point for hearing offers through speech.'},
    {id: 'rune', name: 'Rune snap', seconds: .32, copy: 'A sharp magical click with a short rising tone. More playful and electronic; check whether repetition suits the room.'}
  ];
  const samples = new Map();
  function synth(style, variant) {
    const pcm = new Float32Array(Math.ceil(style.seconds * rate));
    let seed = 7123 + variant * 97, phase = 0, low = 0, energy = 0, peak = 0;
    const shift = [.975, 1, 1.025][variant];
    for (let i = 0; i < pcm.length; i++) {
      const t = i / rate;
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      const noise = seed / 2147483648 - 1;
      low += .2 * (noise - low);
      const attack = Math.min(1, t / .0015), tail = Math.min(1, (pcm.length - 1 - i) / 240);
      const knock = Math.sin(2 * Math.PI * 185 * shift * t) * Math.exp(-t * 38)
        + .55 * Math.sin(2 * Math.PI * 730 * shift * t) * Math.exp(-t * 65);
      let x;
      if (style.id === 'wood') x = knock + .9 * (noise - low) * Math.exp(-t * 105);
      else if (style.id === 'clink') x = .4 * knock + Math.exp(-t * 23) * (
        Math.sin(2 * Math.PI * 1550 * shift * t) + .4 * Math.sin(2 * Math.PI * 2430 * shift * t))
        + .3 * (noise - low) * Math.exp(-t * 110);
      else {
        phase += 2 * Math.PI * (650 + 1050 * Math.min(1, t / .12)) * shift / rate;
        x = Math.sin(phase) * Math.exp(-t * 27) + .55 * (noise - low) * Math.exp(-t * 95);
      }
      pcm[i] = x * attack * tail; peak = Math.max(peak, Math.abs(pcm[i])); energy += pcm[i] ** 2;
    }
    const gain = Math.min(.65 / peak, .13 / Math.sqrt(energy / pcm.length));
    pcm.forEach((x, i) => pcm[i] = x * gain);
    return pcm;
  }
  for (const style of styles) for (let v = 0; v < 3; v++) samples.set(style.id + '-' + v, synth(style, v));
  let ctx, master, speech, run = 0, active = [], timers = [], voiceBytes, variant = 0;
  const status = text => document.querySelector('#status').textContent = text;
  function stop() {
    run++; timers.forEach(clearTimeout); timers = [];
    for (const node of [...active, speech].filter(Boolean)) { try { node.stop(); } catch (_) {} node.disconnect(); }
    active = []; speech = null;
  }
  async function unlock() {
    ctx ||= new AudioContext();
    if (!master) { master = ctx.createGain(); master.gain.value = .65; master.connect(ctx.destination); }
    await ctx.resume();
  }
  function source(buffer, gain) {
    const node = ctx.createBufferSource(), level = ctx.createGain();
    node.buffer = buffer; level.gain.value = gain; node.connect(level); level.connect(master);
    node.onended = () => { node.disconnect(); level.disconnect(); active = active.filter(n => n !== node); if (speech === node) speech = null; };
    node.start(); return node;
  }
  function bid(style) {
    if (document.hidden || document.querySelector('#mute').checked) return;
    if (active.length >= 3) { const oldest = active.shift(); oldest.stop(); }
    const pcm = samples.get(style.id + '-' + variant++ % 3), buffer = ctx.createBuffer(1, pcm.length, rate);
    buffer.copyToChannel(pcm, 0);
    active.push(source(buffer, .42 * Number(document.querySelector('#bid-level').value)));
  }
  async function preview(style, mode) {
    stop(); const token = run;
    if (document.querySelector('#mute').checked) { status('Unmute to audition.'); return; }
    try {
      await unlock();
      let voice;
      if (mode !== 'solo') {
        status('Preparing the comparison voice...');
        if (!voiceBytes) {
          const response = await fetch('audio/dragon-balls/juice-wish.wav', {signal: AbortSignal.timeout(8000)});
          if (!response.ok) throw Error('Comparison voice unavailable. Solo bids still work.');
          voiceBytes = await response.arrayBuffer();
        }
        voice = await ctx.decodeAudioData(voiceBytes.slice(0));
      }
      if (token !== run || document.hidden || document.querySelector('#mute').checked) return;
      if (voice) speech = source(voice, .45 * Number(document.querySelector('#voice-level').value));
      const times = mode === 'burst' ? [.25, .47, .69, .91, 1.13, 1.35] : mode === 'speech' ? [.65] : [0];
      for (const at of times) timers.push(setTimeout(() => { if (run === token) bid(style); }, at * 1000));
      status(style.name + ': ' + (mode === 'solo' ? 'single bid.' : mode === 'speech' ? 'bid over Gruk, without interrupting him.' : 'six rapid bids over Gruk.'));
    } catch (error) { if (token === run) status(error.message || 'Audio unavailable. Try again.'); }
  }
  function download(style) {
    const pcm = samples.get(style.id + '-1'), bytes = new ArrayBuffer(44 + pcm.length * 2), d = new DataView(bytes);
    const text = (at, s) => [...s].forEach((c, i) => d.setUint8(at + i, c.charCodeAt(0)));
    text(0, 'RIFF'); d.setUint32(4, bytes.byteLength - 8, true); text(8, 'WAVEfmt ');
    d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
    d.setUint32(24, rate, true); d.setUint32(28, rate * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true);
    text(36, 'data'); d.setUint32(40, pcm.length * 2, true); pcm.forEach((x, i) => d.setInt16(44 + i * 2, Math.round(x * 32767), true));
    const url = URL.createObjectURL(new Blob([bytes], {type: 'audio/wav'})), a = document.createElement('a');
    a.href = url; a.download = 'gruk-bid-' + style.id + '.wav'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  for (const style of styles) {
    const card = document.createElement('article'); card.className = 'card';
    const title = document.createElement('h2'); title.textContent = style.name;
    const copy = document.createElement('p'); copy.textContent = style.copy;
    const actions = document.createElement('div'); actions.className = 'actions';
    for (const [mode, label] of [['solo', 'Play bid'], ['speech', 'Over Gruk'], ['burst', 'Rapid bids'], ['download', 'Download WAV']]) {
      const button = document.createElement('button'); button.textContent = label;
      button.addEventListener('click', () => mode === 'download' ? download(style) : preview(style, mode)); actions.append(button);
    }
    card.append(title, copy, actions); document.querySelector('#cards').append(card);
  }
  document.querySelector('#stop').onclick = () => { stop(); status('Stopped.'); };
  document.querySelector('#mute').onchange = () => { stop(); status(document.querySelector('#mute').checked ? 'Muted.' : 'Ready.'); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { stop(); status('Stopped.'); } });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  window.addEventListener('pagehide', stop);
  window.bidAudition = {snapshot: () => ({active: active.length, speech: Boolean(speech)}),
    measurements: () => [...samples].map(([id, pcm]) => ({id, seconds: pcm.length / rate,
      peak: pcm.reduce((p, x) => Math.max(p, Math.abs(x)), 0), rms: Math.sqrt(pcm.reduce((s, x) => s + x * x, 0) / pcm.length)}))};
})();
