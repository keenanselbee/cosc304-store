(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const poses = ['left', 'middle', 'front'];
  let art, heads, listeners, timer, current = 'left', requested = 'left', automatic = false;

  function ready(pose) {
    const image = heads?.[pose];
    return Boolean(image?.complete && image.naturalWidth);
  }
  function show(pose) {
    current = pose;
    art?.classList.toggle('is-facing-middle', pose === 'middle');
    art?.classList.toggle('is-facing-front', pose === 'front');
  }
  function face(pose, options = {}) {
    if (!art || !poses.includes(pose)) return;
    requested = pose;
    automatic = Boolean(options.automatic);
    clearTimeout(timer);
    const target = automatic && reduced.matches ? 'left' : pose;
    // Keep the loaded pose if an image is still loading or has failed.
    // Its load listener will fulfil the most recent request, never an old turn.
    if (!ready(target)) return;
    if (options.immediate || document.hidden || reduced.matches || !ready('middle')) {
      show(target);
      return;
    }
    function step() {
      if (current === target) return;
      const next = poses[poses.indexOf(current) + Math.sign(poses.indexOf(target) - poses.indexOf(current))];
      show(next);
      if (current !== target) timer = setTimeout(step, 140);
    }
    // Two 140ms steps give a short articulated-doll turn, without fading faces.
    if (current !== target) timer = setTimeout(step, 140);
  }
  function reset() {
    clearTimeout(timer);
    requested = 'left';
    automatic = false;
    show('left');
  }
  function mount() {
    reset();
    listeners?.abort();
    art = room.querySelector('.auction-item[data-item-slug="ronni-the-witch"]');
    heads = {
      left: art?.querySelector('.auction-item-art'),
      middle: art?.querySelector('[data-ronni-pose="middle"]'),
      front: art?.querySelector('[data-ronni-pose="front"]')
    };
    listeners = new AbortController();
    for (const image of Object.values(heads)) {
      image?.addEventListener('load', () => face(requested, {automatic, immediate: true}), {signal: listeners.signal});
    }
  }
  reduced.addEventListener('change', () => face(requested, {automatic, immediate: true}));
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) face(requested, {automatic, immediate: true});
  });
  window.addEventListener('pagehide', reset);
  window.auctionRonni = {face, reset, mount};
  mount();
})();
