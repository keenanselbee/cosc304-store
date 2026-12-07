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
  const hiddenOffset = 17 * figureScale;
  const peekOffset = 8 * figureScale;
  // About 28 source pixels of lowering: beyond this, his head is still tucked
  // behind the desktop. Keep the name hidden through the low duck/peek poses.
  const nameClearance = 3;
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
  // Keep the host outside the replaceable lot stage. Summoned scenery has its
  // own background depth; audience and light overlays stay in the foreground.
  scene.querySelector('.room-background').after(layer, desk);
  const images = new Map(), loads = new Map();
  let ready = false;
  function loadPose(id, priority = 'low') {
    if (loads.has(id)) return loads.get(id);
    const promise = decodePose(id, priority);
    loads.set(id, promise);
    return promise;
  }
  async function decodePose(id, priority) {
    const pose = poses[id];
    const image = new Image();
    image.fetchPriority = priority;
    image.className = 'gruk-pose'; image.alt = ''; image.draggable = false;
    image.width = 1254; image.height = 1254;
    const scale = pose.scale * figureScale;
    image.style.cssText = `left:${(deskContact.x - pose.x * scale) / 1672 * 100}%;top:${(deskContact.y - pose.y * scale) / 941 * 100}%;width:${1254 * scale / 1672 * 100}%`;
    // Waiting sources are already matched and display without filters.
    // Other poses keep fixed corrections; duck poses include desk shadow.
    // Apply once to the small sprite; no light sampling or filter animation.
    image.style.filter = (pose.brightness === undefined ? ''
      : `brightness(${pose.brightness}) contrast(${pose.contrast}) `)
      + 'drop-shadow(0 0 var(--gruk-bid-glow, 0px) var(--gruk-glow-color, #efd67b))';
    image.src = `/static/images/auction/gruk/${(pose.file || id + '.png').replace(/\.png$/, '.webp')}`;
    try { await image.decode(); images.set(id, image); }
    catch { /* Other decoded poses remain usable if one file is unavailable. */ }
  }
  // Only the waiting/entrance pair gates the room reveal. Warm the remaining
  // poses in small batches afterwards; requesting a pose starts its load early.
  const entrance = ['waiting-a', 'presenting-a'];
  const loaded = Promise.all(entrance.map(id => loadPose(id, 'high')));
  async function warmPoses() {
    const remaining = Object.keys(poses).filter(id => !entrance.includes(id));
    for (let i = 0; i < remaining.length; i += 2) await Promise.all(remaining.slice(i, i + 2).map(id => loadPose(id)));
  }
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
    room.querySelector('.auction-host-name')?.getAnimations().forEach(animation => animation.cancel());
    motion.style.transform = '';
  }
  function show(id) {
    if (poses[id] && !images.has(id)) loadPose(id, 'high');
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
    room.querySelector('.auction-host-name')?.getAnimations().forEach(animation => animation.cancel());
    show(variant('waiting'));
    if (!reduced.matches && !document.hidden) {
      motion.classList.add('is-idle');
      later(5000, nextIdlePose);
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
    const start = document.timeline.currentTime;
    const height = scene.getBoundingClientRect().height;
    // Gruk's percentages refer to the whole scene, not the much smaller label.
    // Share the pixel displacement and timeline without replacing label centering.
    for (const element of [motion, room.querySelector('.auction-host-name')].filter(Boolean)) {
      element.getAnimations().forEach(animation => animation.cancel());
      let tracked = frames;
      if (element !== motion) {
        tracked = [];
        frames.forEach((frame, i) => {
          const offset = frame.offset ?? i / (frames.length - 1);
          const opacity = frame.y <= nameClearance ? 1 : 0;
          const previous = tracked.at(-1);
          if (previous && previous.opacity !== opacity) {
            const crossing = previous.offset + (offset - previous.offset)
              * (nameClearance - previous.y) / (frame.y - previous.y);
            // Duplicate offsets switch visibility exactly at desk clearance,
            // without fading the name over the desk or changing its movement.
            tracked.push({y: nameClearance, offset: crossing, opacity: previous.opacity},
              {y: nameClearance, offset: crossing, opacity});
          }
          tracked.push({...frame, offset, opacity});
        });
      }
      const positions = tracked.map(({y, ...frame}) => ({...frame, ...(element === motion
        ? {transform: `translateY(${y}%)`} : {translate: `-50% calc(-100% + ${height * y / 100}px)`})}));
      const animation = element.animate(positions, {duration, easing: 'ease-in-out', fill: 'forwards'});
      animation.startTime = start;
    }
  }
  function play(action, side, onComplete, onImpact) {
    if (!ready) return;
    reset();
    if (!images.size) return;
    if (action === 'waiting') { idle(); return; }
    if (action === 'hide') {
      show('duck-a');
      if (reduced.matches) motion.style.transform = `translateY(${hiddenOffset}%)`;
      else move([{y: 0}, {y: hiddenOffset}], 550);
      return true;
    }
    if (action === 'entrance') {
      show(variant('presenting'));
      if (!reduced.matches) move([
        {y: hiddenOffset, offset: 0},
        {y: -.6, offset: .75},
        {y: 0, offset: 1},
      ], 700);
      later(reduced.matches ? 0 : 700, () => { onComplete?.(); later(1700, idle); });
      return true;
    }
    // Held until the item sequence explicitly returns the glass or resets.
    if (action === 'juice-reach' || action === 'juice-drink') { show(action); return; }
    // A directed line holds the pointing pose until its sequence releases it.
    if (action === 'point') { show(side === 'left' ? 'bid-left' : 'bid-right'); return; }
    if (action === 'shocked' || action === 'shocked-hold') {
      show('shocked');
      if (action === 'shocked') later(2600, idle);
      return;
    }
    // Existing frightened cutout, held above the desk without the hiding motion.
    if (action === 'scared-hold') { show('duck-a'); return; }
    if (action === 'presenting' || action === 'final-call') {
      show(variant(action));
      if (action === 'presenting') later(2400, idle);
      return;
    }
    if (action === 'bid' || action === 'host-bid') {
      if (action === 'host-bid') {
        // Keep his current waiting variant; his own offer needs no pointing.
        show(motion.dataset.pose?.startsWith('waiting-') ? motion.dataset.pose : lastVariant.get('waiting'));
      } else show(side === 'left' ? 'bid-left' : 'bid-right');
      if (!reduced.matches) {
        const rise = action === 'host-bid' ? -.65 : .2;
        move([{y: 0}, {y: rise}, {y: 0}], 400);
      }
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
        move([{y: -.4}, {y: .2}, {y: 0}], 200);
      });
      // The hand reaches the downward peak halfway through the desk thump.
      later(550, () => onImpact?.());
      later(900, () => { show('duck-a'); });
      later(1150, () => move([{y: 0}, {y: hiddenOffset}], 280));
      later(1850, () => {
        show('duck-b');
        move([{y: hiddenOffset}, {y: peekOffset}], 420);
      });
      later(2550, () => move([{y: peekOffset}, {y: 0}], 400));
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
    if (room.classList.contains('is-ready')) warmPoses();
    else room.addEventListener('auction-room-ready', warmPoses, {once: true});
  });
})();
