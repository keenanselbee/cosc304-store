// One server-timed cinematic. Reload/late arrival seeks to the current beat.
(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const scene = room.querySelector('.room-scene'), reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const paths = ['/static/images/auction/backgrounds/auction-room-dark.webp', '/static/images/auction/lanterns/hanging-lantern-unlit.webp'];
  let art;
  let active = null, timer, animations = [], nodes = [], lastStage = -1;
  let latest, options, muted = false, windSource, windGain;
  const done = new Set();
  try { const id = sessionStorage.getItem('gruk-finale-seen'); if (id) done.add(id); } catch (_) {}
  function preload() {
    if (!art) art = paths.map(src => {
      const image = new Image(); image.fetchPriority = 'low'; image.src = src;
      return image.decode().then(() => image, () => null);
    });
  }
  function sceneArt(index, className, parent = scene) {
    const node = add('img', className, parent); node.alt = '';
    art[index].then(image => {
      if (!image || !node.isConnected) return;
      node.src = image.src; node.classList.add('is-ready');
      if (index === 0) room.classList.add('has-finale-room-art');
      else parent.classList.add('has-finale-lantern-art');
    });
    return node;
  }
  function stopWind() { try { windSource?.stop(); } catch (_) {} windSource = null; windGain?.disconnect(); windGain = null; }
  function wind(elapsed) {
    if (muted || reduced.matches || windSource || elapsed >= 13500) return;
    const context = window.auctionAudio?.context();
    if (!context || context.state !== 'running') return;
    const buffer = context.createBuffer(1, context.sampleRate * 2, context.sampleRate), samples = buffer.getChannelData(0);
    let smooth = 0; for (let i = 0; i < samples.length; i++) { smooth = (smooth + (Math.random() * 2 - 1) * .08) / 1.08; samples[i] = smooth; }
    const source = context.createBufferSource(), filter = context.createBiquadFilter(), gain = context.createGain();
    source.buffer = buffer; source.loop = true; filter.type = 'lowpass'; filter.frequency.value = 850;
    source.connect(filter); filter.connect(gain); gain.connect(context.destination);
    gain.gain.setValueAtTime(0, context.currentTime); gain.gain.linearRampToValueAtTime(.35, context.currentTime + .6);
    gain.gain.linearRampToValueAtTime(0, context.currentTime + Math.max(.7, (14500 - elapsed) / 1000));
    source.onended = () => { filter.disconnect(); gain.disconnect(); }; source.start();
    windSource = source; windGain = gain;
  }
  function add(tag, className, parent = scene) { const node = document.createElement(tag); node.className = className; node.setAttribute('aria-hidden', 'true'); parent.append(node); nodes.push(node); return node; }
  function animate(node, frames, duration, elapsed, delay = 0, iterations = 1) {
    if (!node) return;
    const animation = node.animate(frames, {duration, delay, iterations, fill: 'both', easing: 'linear'});
    animation.currentTime = Math.max(0, elapsed); animations.push(animation);
  }
  function cleanup() {
    window.auctionFinaleArt?.setDark(false);
    clearTimeout(timer); stopWind(); animations.forEach(a => a.cancel()); animations = [];
    nodes.forEach(n => n.remove()); nodes = []; lastStage = -1;
    room.classList.remove('is-finale', 'is-finale-dark', 'is-finale-hiding', 'is-finale-evacuating', 'has-finale-room-art');
    room.querySelectorAll('.room-lantern').forEach(node => node.classList.remove('has-finale-lantern-art'));
    for (const node of room.querySelectorAll('.astral-prism > .auction-item-art,.prism-fragments,.annihilation-sphere')) node.style.removeProperty('opacity');
    if (active) window.auctionGruk?.play('waiting');
    active = null;
  }
  function finish() {
    if (!active) return;
    const id = active.cue_id; done.add(id);
    try { sessionStorage.setItem('gruk-finale-seen', id); sessionStorage.setItem('gruk-renovations', '1'); } catch (_) {}
    cleanup(); window.auctionAudio?.pause();
    if (window.auctionVisit) window.auctionVisit.close(id);
    else location.replace('/listprod#renovations');
  }
  function evacuation(elapsed) {
    const layer = add('div', 'finale-escape-layer'), bounds = scene.getBoundingClientRect();
    const people = [...scene.querySelectorAll('.audience-person')].slice(0, 100);
    // Read geometry together before inserting clones; no layout work per frame.
    const actors = people.map(el => el.querySelector('.audience-character-art')).filter(Boolean)
      .map(img => ({box: img.getBoundingClientRect(), img}));
    actors.forEach(({box, img}, i) => {
      const delay = 5800 + Math.floor(i / 12) * 420;
      if (elapsed >= delay + 2400) return;
      const clone = add('span', 'finale-escapee', layer), artwork = img.cloneNode();
      artwork.removeAttribute('style'); artwork.removeAttribute('class'); clone.append(artwork);
      const x = box.left - bounds.left, y = box.top - bounds.top;
      Object.assign(clone.style, {left: `${x / bounds.width * 100}%`, top: `${y / bounds.height * 100}%`, width: `${box.width / bounds.width * 100}%`, height: `${box.height / bounds.height * 100}%`});
      const aisle = bounds.width * .5 - x - box.width / 2, exit = bounds.height - y;
      animate(clone, [
        {transform: 'translate(0,0) rotate(0deg)', opacity: 1, offset: 0},
        {transform: `translate(${aisle * .45}px,8px) rotate(-9deg)`, opacity: 1, offset: .2},
        {transform: `translate(${aisle}px,20px) rotate(8deg)`, opacity: 1, offset: .4},
        {transform: `translate(${aisle}px,${exit * .55}px) rotate(-7deg) scale(1.15)`, opacity: 1, offset: .7},
        {transform: `translate(${aisle}px,${exit + box.height}px) rotate(5deg) scale(1.25)`, opacity: 0, offset: 1},
      ], 2400, elapsed, delay);
    });
  }
  function build(elapsed) {
    room.classList.add('is-finale'); preload();
    window.auctionFinaleArt?.prepare();
    sceneArt(0, 'finale-dark-room');
    for (const lantern of room.querySelectorAll('.room-lantern')) sceneArt(1, 'finale-unlit-lantern', lantern);
    const curtain = add('div', 'finale-curtain', room);
    const prism = room.querySelector('.astral-prism');
    if (!prism) return;
    const original = prism.querySelector('.auction-item-art'), fragments = prism.querySelector('.prism-fragments'), sphere = prism.querySelector('.annihilation-sphere');
    if (reduced.matches) {
      fragments.style.opacity = '0';
      return;
    }
    animate(original, [{opacity: 1}, {opacity: 1, offset: .1}, {opacity: 0, offset: .15}, {opacity: 0}], 15000, elapsed);
    animate(prism.querySelector('.prism-cracks'), [{opacity: 0}, {opacity: .9, offset: .12}, {opacity: .3, offset: .25}, {opacity: 0, offset: .38}, {opacity: 0}], 15000, elapsed);
    animate(fragments, [{opacity: 0}, {opacity: 1, offset: .1}, {opacity: 1, offset: .42}, {opacity: 0, offset: .48}, {opacity: 0}], 15000, elapsed);
    for (const [i, fragment] of [...fragments.children].entries()) {
      const angle = i * Math.PI / 3 - Math.PI / 2, x = Math.cos(angle) * 70, y = Math.sin(angle) * 70;
      animate(fragment, [{transform: 'translate(0,0) scale(1)'}, {transform: 'translate(0,0) scale(1)', offset: .1},
        {transform: `translate(${x}%,${y}%) rotate(${i % 2 ? 18 : -18}deg) scale(.9)`, offset: .3},
        {transform: `translate(${x * 1.1}%,${y * 1.1}%) rotate(${i % 2 ? 30 : -30}deg) scale(.9)`, offset: .4},
        {transform: 'translate(0,0) rotate(220deg) scale(0)', offset: .47}, {transform: 'scale(0)'}], 15000, elapsed);
    }
    animate(sphere, [{opacity: 0, transform: 'scale(.08)'}, {opacity: 0, transform: 'scale(.08)', offset: .1},
      {opacity: 1, transform: 'scale(.65)', offset: .25}, {opacity: 1, transform: 'scale(1.25)', offset: .47},
      {opacity: 1, transform: 'scale(1.7)', offset: .85}, {opacity: 1, transform: 'scale(2.2)'}], 15000, elapsed);
    for (const [i, el] of [...sphere.children].entries()) animate(el, [{transform: 'rotate(0deg)'}, {transform: `rotate(${i ? -720 : 1080}deg)`}], 15000, elapsed);
    const streaks = add('div', 'finale-wind');
    for (let i = 0; i < 12; i++) {
      const streak = add('i', '', streaks), x = i % 2 ? 90 : 2, y = 15 + i * 5;
      streak.style.left = `${x}%`; streak.style.top = `${y}%`;
      animate(streak, [{opacity: 0, transform: 'translate(0,0) scaleX(.3)'}, {opacity: .6, offset: .25},
        {opacity: 0, transform: `translate(${(56-x)*scene.clientWidth/100}px,${(29-y)*scene.clientHeight/100}px) scaleX(.1)`}], 900, elapsed, 4200+i*110, 10);
    }
    evacuation(elapsed);
    animate(curtain, [{opacity: 0}, {opacity: 1}], 1300, elapsed, 13700);
  }
  function tick() {
    if (!active || document.hidden) return;
    const elapsed = options.now() - active.post_sale_at;
    if (options.now() >= active.finale_ends_at) { finish(); return; }
    const stage = elapsed < 2000 ? 0 : elapsed < 4600 ? 1 : elapsed < 5800 ? 2 : 3;
    if (stage !== lastStage) {
      lastStage = stage;
      if (reduced.matches) {
        const prism = room.querySelector('.astral-prism');
        if (prism) {
          prism.querySelector('.auction-item-art').style.opacity = stage >= 1 ? '0' : '1';
          prism.querySelector('.annihilation-sphere').style.opacity = stage >= 1 ? '1' : '0';
        }
      }
      room.classList.toggle('is-finale-dark', stage >= 2);
      if (stage >= 2) window.auctionFinaleArt?.setDark(true);
      room.classList.toggle('is-finale-hiding', stage >= 3);
      room.classList.toggle('is-finale-evacuating', stage >= 3);
      if (stage >= 1) { const title = room.closest('.auction-panel')?.querySelector('.hud-item-group strong') || document.querySelector('.hud-item-group strong'); if (title) title.textContent = 'Sphere of Annihilation'; }
      if (stage === 1) { window.auctionGruk?.play('shocked'); if (elapsed < 2800) options.speak('That... should not open itself.', {id: 'prism-cracking', priority: 5}); }
      if (stage === 2 && elapsed < 4900) options.speak('Nobody touch the nothing!', {id: 'prism-panic', priority: 5});
      if (stage >= 2) wind(elapsed);
      if (stage >= 3) { window.auctionGruk?.play('hide'); window.auctionAudience?.stopForFinale(); }
    }
    timer = setTimeout(tick, 100);
  }
  function update(state, callbacks) {
    latest = state; options = callbacks;
    if (state.round?.item?.slug === 'astral-prism') { preload(); window.auctionFinaleArt?.prepare(); }
    const result = state.round?.result || state.result;
    if (!result?.finale_ends_at || result.item?.slug !== 'astral-prism' || result.outcome !== 'sold') {
      if (active && state.generation === active.generation && options.now() >= active.finale_ends_at) finish();
      else if (active) cleanup();
      return false;
    }
    if (done.has(result.cue_id)) return true;
    if (document.hidden || options.now() < result.post_sale_at) return true;
    if (!active || active.cue_id !== result.cue_id) {
      cleanup(); active = {...result, generation: state.generation};
      if (options.now() >= result.finale_ends_at) { finish(); return true; }
      build(Math.max(0, options.now()-result.post_sale_at)); tick();
    }
    return true;
  }
  document.addEventListener('visibilitychange', () => { cleanup(); if (!document.hidden && latest && options) update(latest, options); });
  reduced.addEventListener('change', () => { cleanup(); if (latest && options) update(latest, options); });
  window.addEventListener('pagehide', cleanup);
  window.auctionFinale = {update, clear: cleanup, setMuted(value) { muted = value; if (muted) stopWind(); }, active: () => Boolean(active)};
})();
