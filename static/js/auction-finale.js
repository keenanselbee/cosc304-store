// One server-timed cinematic. Reload/late arrival seeks to the current beat.
(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const scene = room.querySelector('.room-scene'), reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const paths = ['/static/images/auction/backgrounds/auction-room-dark.webp', '/static/images/auction/lanterns/hanging-lantern-unlit.webp', '/static/images/shop-aftermath.webp',
    ...['annihilation-mass-sheet', 'annihilation-ribbons-sheet', 'prism-seam-glow', 'prism-electricity-sheet', 'prism-fragments-sheet', 'prism-tethers-sheet'].map(name => `/static/images/auction/items/${name}.webp`),
    '/static/images/gruk-aftermath-resting.webp', '/static/images/gruk-aftermath-speaking.webp'];
  let art;
  let tendrilFrame = null;
  let active = null, timer, animations = [], nodes = [], lastStage = -1;
  let latest, options, muted = false, windSource, windGain, soundBytes, soundBuffer, decoding, leaving = false;
  const done = new Set();
  let drifting = null, driftSide = null;
  function followBid(state) {
    const prism = room.querySelector('.astral-prism');
    if (!prism) { drifting = null; driftSide = null; return; }
    // One small table-local offset; the inner hover keeps its original phase.
    // Accepted SQL leadership includes human and NPC bids. Gruk stays central.
    const side = !reduced.matches && state.phase === 'bidding'
      ? window.auctionAudience?.sideFor(state.round?.leader?.id) : null;
    if (prism !== drifting || side !== driftSide) {
      prism.style.translate = `${side === 'left' ? -18 : side === 'right' ? 18 : 0}% 0`;
      drifting = prism; driftSide = side;
    }
  }
  try { const id = sessionStorage.getItem('gruk-finale-seen'); if (id) done.add(id); } catch (_) {}
  function preload() {
    if (!soundBytes) soundBytes = fetch('/static/audio/auction/annihilation-storm.mp3')
      .then(response => response.ok ? response.arrayBuffer() : null).catch(() => null);
    if (!art) art = paths.map(src => {
      const image = new Image(); image.fetchPriority = 'low'; image.src = src;
      return image.decode().then(() => image, () => null);
    });
    prepareWind();
  }
  function prepareWind() {
    if (soundBuffer || decoding || !soundBytes || muted || document.hidden ||
        !window.auctionAudio?.snapshot?.().unlocked) return;
    const context = window.auctionAudio.context();
    if (context) decoding = soundBytes.then(bytes => bytes ? context.decodeAudioData(bytes.slice(0)) : null)
      .then(buffer => { soundBuffer = buffer; }).catch(() => {});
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
    if (elapsed < 0 || muted || document.hidden || windSource || elapsed >= 15000 || leaving) return;
    const context = window.auctionAudio?.context();
    if (!context || context.state !== 'running' || !window.auctionAudio?.snapshot().unlocked) return;
    if (!soundBuffer) {
      prepareWind();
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
  function sheet(node, elapsed, duration = 1600, delay = 0, iterations = 10) {
    const frames = Array.from({length: 17}, (_, i) => ({
      transform: `translate(${-((i % 16) % 4) * 25}%,${-Math.floor((i % 16) / 4) * 25}%)`,
      offset: i / 16, easing: 'steps(1, end)',
    }));
    return animate(node, frames, duration, elapsed, delay, iterations);
  }
  function cleanup() {
    if (leaving) return;
    window.auctionFinaleArt?.setDark(false);
    clearTimeout(timer); stopWind(); animations.forEach(a => a.cancel()); animations = [];
    if (tendrilFrame !== null) cancelAnimationFrame(tendrilFrame);
    tendrilFrame = null;
    nodes.forEach(n => n.remove()); nodes = []; lastStage = -1;
    room.classList.remove('is-finale', 'is-finale-dark', 'is-finale-hiding', 'is-finale-evacuating', 'has-finale-room-art', 'is-spell-breaking', 'is-spell-unmaking');
    document.querySelector('#auction-curse-speech')?.setAttribute('hidden', '');
    room.querySelectorAll('.room-lantern').forEach(node => node.classList.remove('has-finale-lantern-art'));
    room.querySelectorAll('.is-finale-consumed').forEach(node => node.classList.remove('is-finale-consumed'));
    for (const node of room.querySelectorAll('.astral-prism > .auction-item-art,.prism-fragments,.annihilation-sphere')) node.style.removeProperty('opacity');
    for (const node of room.querySelectorAll('.prism-fragment')) {
      node.style.removeProperty('transform'); node.style.removeProperty('opacity');
    }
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
    if (window.auctionVisit) window.auctionVisit.close(id, active.spell);
    else location.replace('/listprod#renovations');
  }
  function evacuation(elapsed) {
    const layer = add('div', 'finale-escape-layer'), bounds = scene.getBoundingClientRect();
    const people = [...scene.querySelectorAll('.audience-person')].slice(0, 100);
    // Read geometry together before inserting clones; no layout work per frame.
    const actors = people.map(el => el.querySelector('.audience-character-art')).filter(Boolean)
      .map(img => ({box: img.getBoundingClientRect(), img}))
      .sort((a, b) => b.box.bottom - a.box.bottom || a.box.left - b.box.left);
    actors.forEach(({box, img}, i) => {
      const delay = 6500 + Math.floor(i / 12) * 350 + i % 12 * 12;
      const duration = 3400 + (i % 5 - 2) * 110;
      if (elapsed >= delay + duration) return;
      const clone = add('span', 'finale-escapee', layer), artwork = img.cloneNode();
      artwork.removeAttribute('style'); artwork.removeAttribute('class'); clone.append(artwork);
      const x = box.left - bounds.left, y = box.top - bounds.top;
      Object.assign(clone.style, {left: `${x / bounds.width * 100}%`, top: `${y / bounds.height * 100}%`, width: `${box.width / bounds.width * 100}%`, height: `${box.height / bounds.height * 100}%`});
      const lane = (i % 4 - 1.5) * bounds.width * .013;
      const aisle = bounds.width * .5 + lane - x - box.width / 2, exit = bounds.height - y;
      const lean = aisle > 0 ? 1 : -1, lift = Math.min(20, box.height * .09);
      retire(animate(clone, [
        {transform: 'translate(0,0)', clipPath: 'inset(0 0 11% 0)', opacity: 1, offset: 0},
        {transform: `translate(${-lean * 4}px,${-lift * .3}px) rotate(${-lean * 6}deg)`, offset: .07},
        {transform: `translate(${aisle * .12}px,${-lift}px) rotate(${lean * 4}deg)`, offset: .16},
        {transform: `translate(${aisle * .36}px,${-lift * .4}px) rotate(${-lean * 3}deg)`, offset: .3},
        {transform: `translate(${aisle * .72}px,${-lift * .7}px) rotate(${lean * 3}deg)`, clipPath: 'inset(0 0 11% 0)', offset: .42},
        {transform: `translate(${aisle}px,12px) rotate(${-lean * 2}deg)`, clipPath: 'inset(0 0 0% 0)', offset: .53, easing: 'ease-in'},
        {transform: `translate(${aisle + 5}px,${exit * .22}px) rotate(4deg) scale(1.05)`, offset: .66},
        {transform: `translate(${aisle - 5}px,${exit * .48}px) rotate(-4deg) scale(1.12)`, offset: .78},
        {transform: `translate(${aisle + 3}px,${exit * .8}px) rotate(3deg) scale(1.2)`, opacity: 1, offset: .9},
        {transform: `translate(${aisle}px,${exit + box.height}px) rotate(-2deg) scale(1.25)`, clipPath: 'inset(0 0 0% 0)', opacity: 0, offset: 1},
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
    animate(field, [{opacity: .2}, {opacity: .45, offset: .55}, {opacity: .85}], 15000, elapsed);
    for (let i = 0; i < 20; i++) {
      // Offset the second pass in space and time instead of stacking identical streams.
      const lane = i % 10, second = i >= 10;
      const duration = lane < 6 ? 1700 + lane % 3 * 230 : 1050 + lane % 3 * 170;
      const delay = (lane < 6 ? 4200 + [0, 730, 260, 1150, 530, 1510][lane] : 8200 + (lane - 6) * 410) + (second ? 310 : 0);
      const iterations = Math.max(1, Math.floor((14800 - delay) / duration));
      if (elapsed >= delay + duration * iterations) continue;
      const streak = add('span', 'finale-wind-streak', field);
      const clip = add('span', 'prism-sheet', streak), image = add('img', '', clip);
      image.src = paths[4]; image.alt = '';
      sheet(image, elapsed, duration, delay, iterations);
      const [startX, startY] = [[.12,.31],[.88,.40],[.18,.65],[.82,.72],[.32,.88],[.73,.52],[.06,.55],[.94,.65],[.38,.93],[.68,.90]][lane];
      const x = bounds.width * (startX + (second ? (lane % 2 ? -.035 : .035) : 0));
      const y = bounds.height * (startY - (second ? .055 : 0));
      const dx = target.x - x, dy = target.y - y, angle = Math.atan2(dy, dx) * 180 / Math.PI;
      const bend = (i % 2 ? 1 : -1) * bounds.height * .06;
      Object.assign(streak.style, {left: `${x - bounds.width * .09}px`, top: `${y - bounds.height * .05}px`});
      retire(animate(streak, [
        {opacity: 0, transform: `translate(0,0) rotate(${angle - 16}deg) scale(.7,.6)`},
        {opacity: .42, transform: `translate(${dx * .12}px,${dy * .1 + bend}px) rotate(${angle - 8}deg) scale(.95,.65)`, offset: .4},
        {opacity: .6, transform: `translate(${dx * .5}px,${dy * .44 + bend*.6}px) rotate(${angle + 4}deg) scale(1.2,.45)`, offset: .73},
        {opacity: .35, transform: `translate(${dx * .85}px,${dy * .83}px) rotate(${angle + 12}deg) scale(.65,.18)`, offset: .9},
        {opacity: 0, transform: `translate(${dx}px,${dy}px) rotate(${angle + 18}deg) scale(.08,.03)`},
      ], duration, elapsed, delay, iterations), streak);
    }
    const debris = add('div', 'finale-debris');
    for (let i = 0; i < 72; i++) {
      // A denser, faster late wave keeps feeding the growing mass until blackout.
      const slot = Math.floor(i / 2);
      const delay = (slot < 18 ? 5100 + slot * 350 : 9000 + (slot - 18) * 225) + i % 2 * 110;
      const duration = Math.min(slot < 18 ? 1650 + i % 3 * 140 : 1300 + i % 3 * 140, 14400 - delay);
      if (elapsed >= delay + duration) continue;
      const piece = add('i', 'finale-debris-piece', debris), frame = 8 + i % 8;
      const x = bounds.width * (.1 + ((i * 37) % 81) / 100), y = bounds.height * (.36 + ((i * 13) % 45) / 100);
      const dx = target.x - x, dy = target.y - y;
      Object.assign(piece.style, {left: `${x}px`, top: `${y}px`, width: `${12 + i % 5 * 2}px`, height: `${12 + i % 5 * 2}px`});
      piece.style.setProperty('--fragment-x', `${frame % 4 * 100 / 3}%`);
      piece.style.setProperty('--fragment-y', `${Math.floor(frame / 4) * 100 / 3}%`);
      retire(animate(piece, [
        {opacity: 0, transform: 'translate(0,0) rotate(0deg)'},
        {opacity: 1, transform: `translate(${dx * -.02}px,-8px) rotate(${i * 17}deg)`, offset: .12},
        {opacity: 1, transform: `translate(${dx * .25}px,${dy * .2 - 24}px) rotate(${120 + i * 17}deg) scale(.85)`, offset: .5},
        {opacity: .9, transform: `translate(${dx * .7}px,${dy * .68 - 16}px) rotate(${280 + i * 17}deg) scale(.4)`, offset: .8},
        {opacity: 0, transform: `translate(${dx}px,${dy}px) rotate(${450 + i * 17}deg) scale(.02)`},
      ], duration, elapsed, delay), piece);
    }
    // Consume recognizable loose props too. This is visual only; SQL owns their
    // lifetime and still clears the run normally. Wall stains stay attached.
    const props = [...room.querySelectorAll('.stage-remnant:not(.is-stain):not(.stage-remnant--wall)')].slice(0, 8)
      .map(node => ({node, box: node.getBoundingClientRect()}));
    props.forEach(({node, box}, i) => {
      node.classList.add('is-finale-consumed');
      const delay = 6500 + i * 550, duration = 2100;
      if (elapsed >= delay + duration) return;
      const clone = add('span', 'finale-loose-prop', debris);
      clone.append(node.querySelector('img').cloneNode());
      Object.assign(clone.style, {left: `${box.left-bounds.left}px`, top: `${box.top-bounds.top}px`, width: `${box.width}px`, height: `${box.height}px`});
      const dx = target.x - (box.left-bounds.left) - box.width/2, dy = target.y - (box.top-bounds.top) - box.height/2;
      retire(animate(clone, [{transform: 'translate(0,0)', opacity: 1},
        {transform: 'translate(-3px,-8px) rotate(-10deg)', offset: .2},
        {transform: `translate(${dx*.25}px,${dy*.25-20}px) rotate(45deg) scale(.9)`, offset: .5},
        {transform: `translate(${dx*.7}px,${dy*.7}px) rotate(180deg) scale(.45)`, opacity: 1, offset: .8},
        {transform: `translate(${dx}px,${dy}px) rotate(310deg) scale(0)`, opacity: 0}], duration, elapsed, delay), clone);
    });
  }
  // One coordinate system drives the metal and the attached energy endpoints.
  // All distances are normalized to the shell's original 60px presentation size.
  function plateMotion(index, elapsed) {
    const spread = [[-21,-75],[24,-63],[54,-27],[47,10],[11,30],[-29,22],[-56,-7],[-60,-49]];
    const clamp = value => Math.max(0, Math.min(1, value));
    const smooth = value => { value = clamp(value); return value * value * (3 - 2 * value); };
    const [x,y] = spread[index], order = [0,4,1,5,2,6,3,7][index];
    const open = smooth((elapsed - 1305) / (1245 + index % 3 * 270));
    const progress = clamp((elapsed - 4140 - order * 17) / 360), pull = progress ** 3;
    const angle = Math.atan2(y,x) + pull * 1.65;
    const distance = Math.hypot(x,y) * (.12 + .88 * open) * (1 - pull);
    return {x: Math.cos(angle) * distance + Math.sin(elapsed / 560 + index) * 1.4 * open * (1-pull),
      y: Math.sin(angle) * distance + Math.cos(elapsed / 670 + index) * 1.2 * open * (1-pull),
      scale: (.8 + .15 * open) * (1-pull), rotation: (index % 2 ? 18 : -18) * open + pull * 170,
      alpha: smooth((elapsed-1305)/180) * (1-smooth((progress-.8)/.2)), open, pull};
  }
  function tendrilPoint(index, plate, u, elapsed) {
    const time = elapsed / 1000, length = Math.hypot(plate.x,plate.y) || 1;
    const envelope = Math.sin(Math.PI*u), tight = 1 - Math.max(0,Math.min(1,(elapsed-3800)/700))*.7;
    const bend = ((Math.sin(u*9-time*3.5+index*1.7)*7 + Math.sin(u*15+time*1.7+index)*2.4)*tight
      + 5*Math.sin(time*.8+index)) * envelope * plate.open;
    return {x:plate.x*(1-u)-plate.y/length*bend, y:plate.y*(1-u)+plate.x/length*bend};
  }
  function openingTendrils(prism, fragments, elapsed) {
    if (elapsed >= 4650) return;
    const canvas = add('canvas','prism-tendrils',fragments), context = canvas.getContext('2d');
    if (!context) { canvas.remove(); return; }
    const unit = prism.getBoundingClientRect().width, scale = Math.min(2,Math.max(1,unit/60*(window.devicePixelRatio||1)));
    canvas.width = canvas.height = Math.ceil(240*scale);
    context.setTransform(canvas.width/240,0,0,canvas.height/240,canvas.width/2,canvas.height/2);
    const plates = [...fragments.querySelectorAll('.prism-fragment')];
    let energy = null, last = -Infinity;
    // Resolve by filename: the former numeric index selected the metal atlas.
    const source = paths.findIndex(path => path.endsWith('/prism-tethers-sheet.webp'));
    art[source].then(image => { if (canvas.isConnected) energy = image; });
    function draw(now) {
      tendrilFrame = null;
      if (!canvas.isConnected || document.hidden || reduced.matches || !active) return;
      const elapsed = Math.max(0,options.now()-(active.collapse_at??active.post_sale_at));
      if (now-last >= 1000/30 || elapsed >= 4650) {
        last = now; context.clearRect(-120,-120,240,240);
        for (const [i,node] of plates.entries()) {
          const p = plateMotion(i,elapsed);
          node.style.transform = `translate(${p.x*unit/60}px,${p.y*unit/60}px) rotate(${p.rotation}deg) scale(${p.scale})`;
          node.style.opacity = String(p.alpha);
          if (!energy || p.alpha <= .01) continue;
          const frame = (Math.floor(elapsed/62.5)+i*2)%16, cell = energy.width/4;
          context.globalAlpha = p.alpha*.93;
          // Reuse narrow slices of the generated sprite along the moving curve.
          // 8 strands x 28 slices, only until the plates disappear at 4.65s.
          for (let j=0;j<28;j++) {
            const u=j/28,a=tendrilPoint(i,p,u,elapsed),b=tendrilPoint(i,p,(j+1)/28,elapsed);
            const width=(6.4+Math.sin(u*Math.PI)*3)*(1-p.pull*.45);
            context.save(); context.translate(a.x,a.y); context.rotate(Math.atan2(b.y-a.y,b.x-a.x));
            context.drawImage(energy,(frame%4+(9+u*108)/128)*cell,Math.floor(frame/4)*cell,
              (108/28+1)/128*cell,cell,-.2,-width/2,Math.hypot(b.x-a.x,b.y-a.y)+.6,width);
            context.restore();
          }
        }
      }
      if (elapsed < 4650) tendrilFrame = requestAnimationFrame(draw);
      else canvas.remove();
    }
    draw(0);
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
    animate(fragments, [{opacity: 0}, {opacity: 1, offset: .073}, {opacity: 1, offset: .3}, {opacity: 0, offset: .31}, {opacity: 0}], 15000, elapsed);
    openingTendrils(prism,fragments,elapsed);
    animate(sphere, [{opacity: 0, transform: 'scale(.05)'}, {opacity: .2, transform: 'scale(.12)', offset: .08},
      {opacity: 1, transform: 'scale(.5)', offset: .2}, {transform: 'scale(.56)', offset: .277},
      {transform: 'scale(.24)', offset: .307}, {transform: 'scale(1.12)', offset: .32},
      {transform: 'scale(1.22)', offset: .4}, {transform: 'scale(1.4)', offset: .6},
      {transform: 'scale(1.62)', offset: .733}, {transform: 'scale(1.85)', offset: .847},
      {transform: 'scale(1.65)', offset: .88, easing: 'ease-in'},
      {transform: 'scale(2)', offset: .913, easing: 'ease-in'}, {opacity: 1, transform: 'scale(3.8)'}], 15000, elapsed);
    // The atlas supplies deformation and internal turbulence, not a spinning disc.
    sheet(sphere.querySelector('.sphere-vortex img'), elapsed, 1280, 0, 12);
    animate(sphere.querySelector('.sphere-vortex'), [
      {transform: 'rotate(-8deg) scale(1)'}, {transform: 'rotate(3deg) scale(1.03,.98)', offset: .3},
      {transform: 'rotate(-5deg) scale(.98,1.04)', offset: .6},
      {transform: 'rotate(7deg) scale(1.06,.96)', offset: .82}, {transform: 'rotate(-10deg) scale(1)'}], 15000, elapsed);
    const bounds = scene.getBoundingClientRect(), box = prism.getBoundingClientRect();
    const target = {x: box.left + box.width / 2 - bounds.left, y: box.top + box.height / 2 - bounds.top};
    roomReaction(elapsed, bounds, target); suction(elapsed, bounds, target);
    evacuation(elapsed);
  }
  function tick() {
    if (!active || document.hidden || leaving) return;
    const elapsed = options.now() - (active.collapse_at ?? active.post_sale_at);
    const spell = active.spell, now = options.now();
    if (now < active.post_sale_at) { timer = setTimeout(tick, 100); return; }
    if (spell && elapsed < 0) {
      room.classList.toggle('is-spell-breaking', now >= spell.break_at);
      room.classList.toggle('is-spell-unmaking', now >= spell.unmake_at);
      for (const [word, at] of [['BREAK.', spell.break_at], ['UNMAKE.', spell.unmake_at]]) {
        const key = `spell:${word}`;
        if (now >= at && now < at + 700 && !active[key]) {
          active[key] = true;
          options.speak(word, {id: `${active.cue_id}:${key}`, priority: 5, spell,
            speaker: spell.speaker,
            voiceWindow: (word === 'BREAK.' ? spell.unmake_at + 250 : active.collapse_at + 350) - now});
        }
      }
      timer = setTimeout(tick, 100); return;
    }
    if (!active.built) {
      active.built = true;
      document.querySelector('#auction-curse-speech')?.setAttribute('hidden', '');
      room.classList.remove('is-spell-breaking', 'is-spell-unmaking');
      build(Math.max(0, elapsed));
    }
    if (options.now() >= active.finale_ends_at) { finish(); return; }
    const stage = elapsed < 2000 ? 0 : elapsed < 4600 ? 1 : elapsed < 6500 ? 2 : elapsed < 9800 ? 3 : 4;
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
      // Hold through the departure line; ordinary shock returns to idle after 2.6s.
      // Apply on late arrival too, then explicitly release into the hiding pose.
      if (stage >= 1 && stage < 4) window.auctionGruk?.play('shocked-hold');
      if (stage >= 3) window.auctionAudience?.stopForFinale();
      if (stage >= 4) window.auctionGruk?.play('hide');
    }
    wind(elapsed);
    if (elapsed >= 400 && elapsed < 800 && !active.openingSpoken) {
      active.openingSpoken = true; window.auctionGruk?.play('shocked');
      options.speak('No. No opening. Gruk specifically paid for sealed.', {id: 'prism-cracking', priority: 5});
    }
    if (elapsed >= 5800 && elapsed < 6000 && !active.departureSpoken) {
      active.departureSpoken = true; options.speak('Oh, that bad. EVERY ORC FOR THEMSELF! Gruk outta here!', {id: 'prism-departure', priority: 5});
    }
    timer = setTimeout(tick, 100);
  }
  function update(state, callbacks) {
    if (leaving) return true;
    latest = state; options = callbacks;
    followBid(state);
    if ((state.round?.item || state.upcoming_item)?.slug === 'astral-prism' || state.effective_next_slug === 'astral-prism' || state.next_item_slug === 'astral-prism') { preload(); window.auctionFinaleArt?.prepare(); }
    const result = state.round?.result || state.result;
    if (!result?.finale_ends_at || result.item?.slug !== 'astral-prism' || result.outcome !== 'sold') {
      if (active && state.generation === active.generation && options.now() >= active.finale_ends_at) finish();
      else if (active) cleanup();
      return false;
    }
    if (done.has(result.cue_id)) return true;
    if (document.hidden) return true;
    // Arm from the sale snapshot, before post_sale_at. Waiting for another
    // one-second poll can miss BREAK's entire 700 ms presentation window.
    if (!active || active.cue_id !== result.cue_id) {
      cleanup(); active = {...result, generation: state.generation};
      if (options.now() >= result.finale_ends_at) { finish(); return true; }
      tick();
    }
    return true;
  }
  document.addEventListener('visibilitychange', () => { cleanup(); if (!document.hidden && latest && options) update(latest, options); });
  reduced.addEventListener('change', () => { cleanup(); if (latest && options) update(latest, options); });
  window.addEventListener('pagehide', cleanup);
  window.auctionFinale = {update, clear: cleanup, setMuted(value) { muted = value; if (muted) stopWind(); }, active: () => Boolean(active),
    snapshot: () => ({playing: Boolean(windSource), decoded: Boolean(soundBuffer), gain: windGain?.gain.value ?? 0,
      elapsed: active && options ? options.now() - (active.collapse_at ?? active.post_sale_at) : null, leaving})};
})();
