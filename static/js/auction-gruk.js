(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const scene = room.querySelector('.room-scene');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  // Shrink around the registered desktop, not around the image's centre.
  const figureScale = .5412;
  // Source-room pixels: the updated taller desk raises hand contact by 15px.
  // Share the anchor with clipping and breathing so every pose follows it.
  const deskContact = {x: 783, y: 300};
  scene.style.setProperty('--gruk-desk-x', `${deskContact.x / 1672 * 100}%`);
  scene.style.setProperty('--gruk-desk-y', `${deskContact.y / 941 * 100}%`);
  const hiddenTransform = `translateY(${17 * figureScale}%)`;
  const peekTransform = `translateY(${8 * figureScale}%)`;
  // Source pixels in the 1254px cutouts: torso centre and desktop contact.
  // One uniform scale preserves anatomy; registration avoids recentering on a
  // raised arm or an asymmetrical silhouette when the pose changes.
  const poses = {
    'waiting-a': {x: 627, y: 1010, scale: .16},
    'waiting-b': {x: 627, y: 1010, scale: .16},
    'shocked': {x: 627, y: 1010, scale: .16},
    // Padded cutout: match waiting-a's crown-to-desk height, not canvas width.
    'presenting-a': {x: 550, y: 963, scale: .1916, file: 'presenting-a-broad.png'},
    'presenting-b': {x: 555, y: 1010, scale: .16, brightness: .93, contrast: 1.02},
    'bid-left': {x: 680, y: 917, scale: .1762, file: 'bid-left-broad.png'},
    'bid-right': {x: 565, y: 973, scale: .1715, file: 'bid-right-broad.png'},
    'final-call-a': {x: 640, y: 1080, scale: .16, brightness: .95, contrast: 1},
    'final-call-b': {x: 630, y: 1030, scale: .16, brightness: .95, contrast: 1.01},
    'sold-a': {x: 640, y: 1010, scale: .16, brightness: .94, contrast: 1.01},
    'sold-b': {x: 640, y: 1040, scale: .16, brightness: .92, contrast: 1.02},
    'duck-a': {x: 610, y: 1050, scale: .16, brightness: .92, contrast: 1},
    'duck-b': {x: 620, y: 1050, scale: .16, brightness: .90, contrast: 1.01},
  };
  const layer = document.createElement('div');
  if (room.dataset.live === 'true' || room.querySelector('.wish-juice')) {
    poses['juice-reach'] = {x: 675, y: 1010, scale: .16};
    poses['juice-drink'] = {x: 627, y: 1010, scale: .16};
  }
  layer.className = 'gruk-layer';
  const motion = document.createElement('div');
  motion.className = 'gruk-motion';
  layer.append(motion);
  const desk = document.createElement('div');
  desk.className = 'gruk-desk-mask';
  // Keep Gruk and his desk beneath the audience and the existing light overlays.
  (scene.querySelector('.wish-summon-backdrop') || scene.querySelector('.room-background')).after(layer, desk);
  const images = new Map();
  let ready = false;
  const loaded = Promise.all(Object.entries(poses).map(async ([id, pose]) => {
    const image = new Image();
    image.className = 'gruk-pose'; image.alt = ''; image.draggable = false;
    image.width = 1254; image.height = 1254;
    const scale = pose.scale * figureScale;
    image.style.cssText = `left:${(deskContact.x - pose.x * scale) / 1672 * 100}%;top:${(deskContact.y - pose.y * scale) / 941 * 100}%;width:${1254 * scale / 1672 * 100}%`;
    // Waiting sources are already matched and display without filters.
    // Other poses keep fixed corrections; duck poses include desk shadow.
    // Apply once to the small sprite; no light sampling or filter animation.
    image.style.filter = pose.brightness === undefined ? 'none'
      : `brightness(${pose.brightness}) contrast(${pose.contrast})`;
    image.src = `/static/images/auction/gruk/${pose.file || id + '.png'}`;
    try { await image.decode(); images.set(id, image); }
    catch { /* Other decoded poses remain usable if one file is unavailable. */ }
  }));
  let run = 0;
  const timers = new Set();
  const lastVariant = new Map();
  function variant(group) {
    const choices = [`${group}-a`, `${group}-b`].filter(id => images.has(id));
    const unused = choices.filter(id => id !== lastVariant.get(group));
    const pool = unused.length ? unused : choices;
    const id = pool[Math.floor(Math.random() * pool.length)];
    lastVariant.set(group, id);
    return id;
  }
  function reset() {
    run++;
    timers.forEach(clearTimeout); timers.clear();
    motion.classList.remove('is-idle');
    motion.getAnimations().forEach(animation => animation.cancel());
    motion.style.transform = '';
  }
  function show(id) {
    const chosen = images.has(id) ? id : (images.has('waiting-a') ? 'waiting-a' : images.keys().next().value);
    if (!chosen) return false;
    motion.replaceChildren(images.get(chosen));
    motion.dataset.pose = chosen;
    room.dispatchEvent(new CustomEvent('gruk-pose-change', {detail: {pose: chosen}}));
    return true;
  }
  function idle() {
    motion.style.transform = '';
    motion.getAnimations().forEach(animation => animation.cancel());
    show(variant('waiting'));
    if (!reduced.matches && !document.hidden) {
      motion.classList.add('is-idle');
      if (images.has('waiting-a') && images.has('waiting-b')) later(5000, nextIdlePose);
    }
  }
  function nextIdlePose() {
    if (reduced.matches || document.hidden) return;
    show(variant('waiting'));
    // Use the same cancellable timers as reactions so idle never interrupts one.
    later(5000, nextIdlePose);
  }
  function later(delay, fn) {
    const token = run;
    const timer = setTimeout(() => {
      timers.delete(timer);
      if (run === token) fn();
    }, delay);
    timers.add(timer);
  }
  function move(frames, duration) {
    motion.getAnimations().forEach(animation => animation.cancel());
    motion.animate(frames, {duration, easing: 'ease-in-out', fill: 'forwards'});
  }
  function play(action, side, onComplete) {
    if (!ready) return;
    reset();
    if (!images.size) return;
    if (action === 'waiting') { idle(); return; }
    // Held until the item sequence explicitly returns the glass or resets.
    if (action === 'juice-reach' || action === 'juice-drink') { show(action); return; }
    if (action === 'shocked') {
      show('shocked');
      later(2600, idle);
      return;
    }
    if (action === 'presenting' || action === 'final-call') {
      show(variant(action));
      if (action === 'presenting') later(2400, idle);
      return;
    }
    if (action === 'bid') {
      show(side === 'left' ? 'bid-left' : 'bid-right');
      if (!reduced.matches) move([{transform: 'translateY(0)'}, {transform: 'translateY(.2%)'}, {transform: 'translateY(0)'}], 400);
      later(1300, idle);
      return;
    }
    if (action === 'sold') {
      if (reduced.matches) {
        show('sold-b');
        later(3000, () => { idle(); onComplete?.(); });
        return true;
      }
      show('sold-a');
      later(450, () => {
        show('sold-b');
        move([{transform: 'translateY(-.4%)'}, {transform: 'translateY(.2%)'}, {transform: 'translateY(0)'}], 200);
      });
      later(900, () => { show('duck-a'); });
      later(1150, () => move([{transform: 'translateY(0)'}, {transform: hiddenTransform}], 280));
      later(1850, () => {
        show('duck-b');
        move([{transform: hiddenTransform}, {transform: peekTransform}], 420);
      });
      later(2550, () => move([{transform: peekTransform}, {transform: 'translateY(0)'}], 400));
      later(3000, () => { idle(); onComplete?.(); });
      return true;
    }
  }
  window.auctionGruk = {play, ready: loaded, hasPose: id => images.has(id)};
  function stopMotion() {
    reset();
    if (images.size) idle();
  }
  document.addEventListener('visibilitychange', stopMotion);
  reduced.addEventListener('change', stopMotion);
  loaded.then(() => {
    ready = true;
    if (images.size) idle();
  });
})();
