(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const motion = document.querySelector('#room-motion');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  // Fill small vertical gaps with at most 10% extra height. Transform the whole
  // scene so sprite sizes, bowl contact and beam clipping follow the background.
  new ResizeObserver(([entry]) => {
    const {width, height} = entry.contentRect;
    if (!width || !height) return;
    const naturalHeight = Math.min(width * 941 / 1672, height);
    room.style.setProperty('--room-stretch', Math.min(1.1, height / naturalHeight));
  }).observe(room);
  let paused = false;
  try { paused = localStorage.getItem('gruk-room-paused') === 'true'; } catch (_) { /* Optional preference. */ }

  function updateMotion() {
    room.classList.toggle('is-paused', paused || document.hidden || reducedMotion.matches);
    motion.hidden = reducedMotion.matches;
    motion.setAttribute('aria-pressed', String(paused));
    motion.textContent = paused ? 'Resume motion' : 'Pause motion';
  }
  motion.addEventListener('click', () => {
    paused = !paused;
    try { localStorage.setItem('gruk-room-paused', String(paused)); } catch (_) { /* Optional preference. */ }
    updateMotion();
  });
  document.addEventListener('visibilitychange', updateMotion);
  reducedMotion.addEventListener('change', updateMotion);
  updateMotion();

  room.classList.add('is-loading');
  const images = Array.from(room.querySelectorAll('img'));
  let ready = false;
  function reveal() {
    if (ready) return;
    ready = true;
    room.classList.remove('is-loading');
    room.classList.add('is-ready');
  }
  const background = room.querySelector('.room-background');
  function imageFailed(image) {
    if (image === background) room.querySelector('.room-load-error').hidden = false;
    else image.hidden = true;
  }
  const loaded = images.map(image => {
    image.addEventListener('error', () => imageFailed(image), {once: true});
    return image.decode().catch(() => imageFailed(image));
  });
  // A slow optional overlay must never strand the visitor behind a black screen.
  const deadline = setTimeout(reveal, 3000);
  Promise.allSettled(loaded).then(() => { clearTimeout(deadline); reveal(); });
})();
