// One server-timed cinematic. Reload/late arrival seeks to the current beat.
(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const scene = room.querySelector('.room-scene'), reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const paths = ['/static/images/auction/backgrounds/auction-room-dark.webp', '/static/images/auction/lanterns/hanging-lantern-unlit.webp', '/static/images/shop-aftermath.webp', '/static/images/auction/items/annihilation-vortex.webp'];
  let art;
  let active = null, timer, animations = [], nodes = [], lastStage = -1;
  let latest, options, muted = false, windSource, windGain, soundBytes, soundBuffer, decoding, leaving = false;
  const done = new Set();
  try { const id = sessionStorage.getItem('gruk-finale-seen'); if (id) done.add(id); } catch (_) {}
  function preload() {
    if (!soundBytes) soundBytes = fetch('/static/audio/auction/annihilation-storm.wav')
      .then(response => response.ok ? response.arrayBuffer() : null).catch(() => null);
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
    if (muted || document.hidden || windSource || elapsed >= 13500 || leaving) return;
    const context = window.auctionAudio?.context();
    if (!context || context.state !== 'running' || !window.auctionAudio?.snapshot().unlocked) return;
    if (!soundBuffer) {
      if (!decoding) decoding = soundBytes.then(bytes => bytes ? context.decodeAudioData(bytes.slice(0)) : null)
        .then(buffer => { soundBuffer = buffer; }).catch(() => {});
      return;
    }
    const source = context.createBufferSource(), gain = context.createGain();
    source.buffer = soundBuffer; source.connect(gain); gain.connect(context.destination);
    // One pre-rendered stereo track; seek the server clock, never replay impact
    // on reconnect. Independent of the dialogue bus: no wind ducking.
    gain.gain.setValueAtTime(0, context.currentTime);
    gain.gain.linearRampToValueAtTime(.85, context.currentTime + .06);
    source.onended = () => { source.disconnect(); gain.disconnect(); if (windSource === source) windSource = null; };
    source.start(0, Math.max(0, elapsed / 1000));
    windSource = source; windGain = gain;
  }
  function add(tag, className, parent = scene) { const node = document.createElement(tag); node.className = className; node.setAttribute('aria-hidden', 'true'); parent.append(node); nodes.push(node); return node; }
  function animate(node, frames, duration, elapsed, delay = 0, iterations = 1) {
    if (!node) return;
    const animation = node.animate(frames, {duration, delay, iterations, fill: 'both', easing: 'linear'});
    animation.currentTime = Math.max(0, elapsed); animations.push(animation);
    return animation;
  }
  function retire(animation, node) {
    animation.onfinish = () => {
      node.remove(); animation.cancel();
      animations = animations.filter(value => value !== animation);
      nodes = nodes.filter(value => value !== node);
    };
  }
  function cleanup() {
    if (leaving) return;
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
    if (!active || leaving) return;
    leaving = true;
    const id = active.cue_id; done.add(id);
    try { sessionStorage.setItem('gruk-finale-seen', id); sessionStorage.setItem('gruk-renovations', '1'); } catch (_) {}
    document.documentElement.classList.add('is-finale-leaving');
    clearTimeout(timer); stopWind(); window.auctionAudio?.pause();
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
      const delay = 6500 + Math.floor(i / 12) * 350 + i % 12 * 12;
      const duration = 3400 + (i % 5 - 2) * 110;
      if (elapsed >= delay + duration) return;
      const clone = add('span', 'finale-escapee', layer), artwork = img.cloneNode();
      artwork.removeAttribute('style'); artwork.removeAttribute('class'); clone.append(artwork);
      const x = box.left - bounds.left, y = box.top - bounds.top;
      Object.assign(clone.style, {left: `${x / bounds.width * 100}%`, top: `${y / bounds.height * 100}%`, width: `${box.width / bounds.width * 100}%`, height: `${box.height / bounds.height * 100}%`});
      const lane = (i % 2 ? 1 : -1) * bounds.width * .012;
      const aisle = bounds.width * .5 + lane - x - box.width / 2, exit = bounds.height - y;
      const lean = aisle > 0 ? 1 : -1, lift = Math.min(20, box.height * .09);
      retire(animate(clone, [
        {transform: 'translate(0,0)', opacity: 1, offset: 0},
        {transform: `translate(${-lean * 4}px,${-lift * .3}px) rotate(${-lean * 6}deg)`, offset: .07},
        {transform: `translate(${aisle * .12}px,${-lift}px) rotate(${lean * 4}deg)`, offset: .16},
        {transform: `translate(${aisle * .36}px,${-lift * .4}px) rotate(${-lean * 3}deg)`, offset: .3},
        {transform: `translate(${aisle * .72}px,${-lift * .7}px) rotate(${lean * 3}deg)`, offset: .42},
        {transform: `translate(${aisle}px,12px) rotate(${-lean * 2}deg)`, offset: .53, easing: 'ease-in'},
        {transform: `translate(${aisle + 5}px,${exit * .22}px) rotate(4deg) scale(1.05)`, offset: .66},
        {transform: `translate(${aisle - 5}px,${exit * .48}px) rotate(-4deg) scale(1.12)`, offset: .78},
        {transform: `translate(${aisle + 3}px,${exit * .8}px) rotate(3deg) scale(1.2)`, opacity: 1, offset: .9},
        {transform: `translate(${aisle}px,${exit + box.height}px) rotate(-2deg) scale(1.25)`, opacity: 0, offset: 1},
      ], duration, elapsed, delay), clone);
    });
  }
  function roomReaction(elapsed, bounds, target) {
    window.auctionRoomEffects?.clear();
    for (const lantern of room.querySelectorAll('.room-lantern')) {
      const box = lantern.getBoundingClientRect();
      const pull = box.left + box.width / 2 < bounds.left + target.x ? -1 : 1;
      animate(lantern, [
        {rotate: '0deg'}, {rotate: `${pull * 2}deg`, offset: .12},
        {rotate: `${pull * 10}deg`, offset: .286}, {rotate: `${-pull * 2}deg`, offset: .31},
        {rotate: `${pull * 8}deg`, offset: .37}, {rotate: `${pull * 5}deg`, offset: .52},
        {rotate: `${pull * 9}deg`, offset: .7}, {rotate: `${pull * 7}deg`, offset: .84},
        {rotate: `${pull * 13}deg`},
      ], 15000, elapsed);
    }
    for (const flame of room.querySelectorAll('.brazier-fire')) {
      const box = flame.getBoundingClientRect(), pull = box.left < bounds.left + target.x ? 1 : -1;
      animate(flame, [{transform: 'rotate(0deg) scale(1)'},
        {transform: `rotate(${pull * 8}deg) scale(1,1.15)`, offset: .6},
        {transform: `rotate(${pull * 28}deg) scale(.8,1.35)`, offset: .94},
        {transform: `rotate(${pull * 38}deg) scale(.4,.2)`}], 4600, elapsed);
    }
    // Only the room moves; the controls stay anchored. No repeating camera shake.
    if (elapsed < 5020) animate(scene, [
      {translate: '0px 0px'}, {translate: '5px -3px', offset: .12},
      {translate: '-4px 2px', offset: .3}, {translate: '2px -1px', offset: .52},
      {translate: '-1px 0px', offset: .75}, {translate: '0px 0px'},
    ], 420, elapsed, 4600);
  }
  function suction(elapsed, bounds, target) {
    const field = add('div', 'finale-wind');
    animate(field, [{opacity: .3}, {opacity: .55, offset: .55}, {opacity: 1}], 15000, elapsed);
    for (let i = 0; i < 10; i++) {
      const duration = 950 + i % 3 * 110, delay = 4200 + i * 100;
      const iterations = Math.max(1, Math.floor((14000 - delay) / duration));
      if (elapsed >= delay + duration * iterations) continue;
      const streak = add('i', 'finale-wind-streak', field);
      const x = bounds.width * (i % 2 ? .94 : .04), y = bounds.height * (.24 + i * .062);
      const dx = target.x - x, dy = target.y - y, angle = Math.atan2(dy, dx) * 180 / Math.PI;
      Object.assign(streak.style, {left: `${x}px`, top: `${y}px`});
      retire(animate(streak, [
        {opacity: 0, transform: `translate(0,0) rotate(${angle - 10}deg) scale(.65)`},
        {opacity: .7, transform: `translate(${dx * .3}px,${dy * .12}px) rotate(${angle - 5}deg) scale(.8)`, offset: .32},
        {opacity: .8, transform: `translate(${dx * .68}px,${dy * .55}px) rotate(${angle}deg) scale(.45)`, offset: .7},
        {opacity: 0, transform: `translate(${dx}px,${dy}px) rotate(${angle + 12}deg) scale(.02)`},
      ], duration, elapsed, delay, iterations), streak);
    }
    const debris = add('div', 'finale-debris');
    for (let i = 0; i < 18; i++) {
      const delay = 5100 + i * 330, duration = 1650 + i % 3 * 140;
      if (elapsed >= delay + duration) continue;
      const piece = add('i', `finale-debris-piece debris-${i % 3}`, debris);
      const x = bounds.width * (.1 + ((i * 37) % 81) / 100), y = bounds.height * (.36 + ((i * 13) % 45) / 100);
      const dx = target.x - x, dy = target.y - y;
      Object.assign(piece.style, {left: `${x}px`, top: `${y}px`, width: `${5 + i % 5}px`, height: `${3 + i % 4}px`});
      retire(animate(piece, [
        {opacity: 0, transform: 'translate(0,0) rotate(0deg)'},
        {opacity: 1, transform: `translate(${dx * -.02}px,-8px) rotate(${i * 17}deg)`, offset: .12},
        {opacity: 1, transform: `translate(${dx * .25}px,${dy * .2 - 24}px) rotate(${120 + i * 17}deg) scale(.85)`, offset: .5},
        {opacity: .9, transform: `translate(${dx * .7}px,${dy * .68 - 16}px) rotate(${280 + i * 17}deg) scale(.4)`, offset: .8},
        {opacity: 0, transform: `translate(${dx}px,${dy}px) rotate(${450 + i * 17}deg) scale(.02)`},
      ], duration, elapsed, delay), piece);
    }
  }
  function build(elapsed) {
    const floater = room.querySelector('.auction-item-float');
    const hover = floater ? getComputedStyle(floater).transform : 'none';
    room.classList.add('is-finale'); preload();
    if (floater && elapsed < 400 && !reduced.matches) animate(floater, [{transform: hover}, {transform: 'none'}], 400, elapsed);
    window.auctionFinaleArt?.prepare();
    sceneArt(0, 'finale-dark-room');
    for (const lantern of room.querySelectorAll('.room-lantern')) sceneArt(1, 'finale-unlit-lantern', lantern);
    const curtain = add('div', 'finale-curtain', document.body);
    animate(curtain, [{opacity: 0}, {opacity: 1}], reduced.matches ? 500 : 1300, elapsed, reduced.matches ? 14500 : 13700);
    const prism = room.querySelector('.astral-prism');
    if (!prism) return;
    const original = prism.querySelector('.auction-item-art'), fragments = prism.querySelector('.prism-fragments'), sphere = prism.querySelector('.annihilation-sphere');
    if (reduced.matches) {
      fragments.style.opacity = '0';
      return;
    }
    const flash = add('div', 'finale-flash', document.body);
    animate(flash, [{opacity: 0}, {opacity: .88, offset: .12}, {opacity: 0}], 450, elapsed, 4550);
    animate(original, [{opacity: 1}, {opacity: 1, offset: .073}, {opacity: 0, offset: .087}, {opacity: 0}], 15000, elapsed);
    animate(prism.querySelector('.prism-cracks'), [{opacity: 0}, {opacity: .35, offset: .035}, {opacity: 1, offset: .073}, {opacity: 0, offset: .14}, {opacity: 0}], 15000, elapsed);
    animate(fragments, [{opacity: 0}, {opacity: 1, offset: .073}, {opacity: 1, offset: .3}, {opacity: 0, offset: .31}, {opacity: 0}], 15000, elapsed);
    for (const [i, fragment] of [...fragments.children].entries()) {
      const angle = i * Math.PI / 3 - Math.PI / 2, x = Math.cos(angle) * 70, y = Math.sin(angle) * 70;
      animate(fragment, [{transform: 'translate(0,0) scale(1)'}, {transform: 'translate(0,0) scale(1)', offset: .087, easing: 'ease-out'},
        {transform: `translate(${x}%,${y}%) rotate(${i % 2 ? 18 : -18}deg) scale(.95)`, offset: .21},
        {transform: `translate(${x * 1.06}%,${y * 1.06}%) rotate(${i % 2 ? 21 : -21}deg) scale(.95)`, offset: .277},
        {transform: `translate(${x * 1.15}%,${y * 1.15}%) rotate(${i % 2 ? 24 : -24}deg) scale(.95)`, offset: .287, easing: 'cubic-bezier(.7,0,1,1)'},
        {transform: 'translate(0,0) rotate(150deg) scale(0)', offset: .307}, {transform: 'scale(0)'}], 15000, elapsed);
    }
    animate(sphere, [{opacity: 0, transform: 'scale(.05)'}, {opacity: .2, transform: 'scale(.12)', offset: .08},
      {opacity: 1, transform: 'scale(.5)', offset: .2}, {transform: 'scale(.56)', offset: .277},
      {transform: 'scale(.24)', offset: .307}, {transform: 'scale(1.12)', offset: .32},
      {transform: 'scale(1.22)', offset: .4}, {transform: 'scale(1.4)', offset: .6},
      {transform: 'scale(1.62)', offset: .733}, {transform: 'scale(1.85)', offset: .847},
      {transform: 'scale(1.65)', offset: .88, easing: 'ease-in'},
      {transform: 'scale(2)', offset: .913, easing: 'ease-in'}, {opacity: 1, transform: 'scale(3.8)'}], 15000, elapsed);
    animate(sphere.querySelector('.sphere-vortex'), [{transform: 'rotate(0deg)'}, {transform: 'rotate(-90deg)', offset: .3},
      {transform: 'rotate(-400deg)', offset: .65}, {transform: 'rotate(-1150deg)'}], 15000, elapsed);
    animate(sphere.querySelector('.sphere-rim'), [{transform: 'rotate(15deg) scale(.98)'}, {transform: 'rotate(155deg) scale(1.05)'}], 15000, elapsed);
    for (const [i, angle] of [12, 73, 148, 206, 251, 323].entries()) {
      const delay = 4800 + i * 130, duration = 1000 + i % 3 * 160;
      const iterations = Math.floor((14000 - delay) / duration);
      if (elapsed >= delay + duration * iterations) continue;
      const fleck = add('i', 'sphere-infall', sphere), radians = angle * Math.PI / 180;
      const x = Math.cos(radians) * 38, y = Math.sin(radians) * 38;
      Object.assign(fleck.style, {left: `${50 + x}%`, top: `${50 + y}%`});
      retire(animate(fleck, [{opacity: 0, transform: `rotate(${angle + 120}deg) scale(1)`},
        {opacity: .8, offset: .2},
        {opacity: 0, transform: `translate(${-x / 6 * 100}%,${-y * 100}%) rotate(${angle + 185}deg) scale(.05)`}],
      duration, elapsed, delay, iterations), fleck);
    }
    const bounds = scene.getBoundingClientRect(), box = prism.getBoundingClientRect();
    const target = {x: box.left + box.width / 2 - bounds.left, y: box.top + box.height / 2 - bounds.top};
    roomReaction(elapsed, bounds, target); suction(elapsed, bounds, target);
    evacuation(elapsed);
  }
  function tick() {
    if (!active || document.hidden || leaving) return;
    const elapsed = options.now() - active.post_sale_at;
    if (options.now() >= active.finale_ends_at) { finish(); return; }
    const stage = elapsed < 2000 ? 0 : elapsed < 4600 ? 1 : elapsed < 6500 ? 2 : elapsed < 7800 ? 3 : 4;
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
      room.classList.toggle('is-finale-hiding', stage >= 4);
      room.classList.toggle('is-finale-evacuating', stage >= 3);
      if (stage >= 1) { const title = room.closest('.auction-panel')?.querySelector('.hud-item-group strong') || document.querySelector('.hud-item-group strong'); if (title) title.textContent = 'Sphere of Annihilation'; }
      if (stage === 1) window.auctionGruk?.play('shocked');
      if (stage >= 3) window.auctionAudience?.stopForFinale();
      if (stage >= 4) window.auctionGruk?.play('hide');
    }
    wind(elapsed);
    if (elapsed >= 400 && elapsed < 1200 && !active.openingSpoken) {
      active.openingSpoken = true; window.auctionGruk?.play('shocked');
      options.speak('No. No opening. Gruk specifically paid for sealed.', {id: 'prism-cracking', priority: 5});
    }
    if (elapsed >= 5250 && elapsed < 5550 && !active.panicSpoken) {
      active.panicSpoken = true; options.speak('Nobody touch the nothing!', {id: 'prism-panic', priority: 5});
    }
    if (elapsed >= 6350 && elapsed < 6650 && !active.departureSpoken) {
      active.departureSpoken = true; options.speak('Gruk outta here!', {id: 'prism-departure', priority: 5});
    }
    timer = setTimeout(tick, 100);
  }
  function update(state, callbacks) {
    if (leaving) return true;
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
  window.auctionFinale = {update, clear: cleanup, setMuted(value) { muted = value; if (muted) stopWind(); }, active: () => Boolean(active),
    snapshot: () => ({playing: Boolean(windSource), decoded: Boolean(soundBuffer), gain: windGain?.gain.value ?? 0,
      elapsed: active && options ? options.now() - active.post_sale_at : null, leaving})};
})();
