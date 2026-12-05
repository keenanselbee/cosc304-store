(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

  function updateMotion() {
    room.classList.toggle('is-paused', document.hidden || reducedMotion.matches);
  }
  document.addEventListener('visibilitychange', updateMotion);
  reducedMotion.addEventListener('change', updateMotion);
  updateMotion();

  // The server renders is-loading so the scene is hidden before any scripts run.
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
  Promise.allSettled([...loaded, window.auctionGruk?.ready]).then(() => { clearTimeout(deadline); reveal(); });
})();
