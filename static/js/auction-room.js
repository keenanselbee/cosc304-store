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
  let assetsReady = false;
  let liveReady = room.dataset.live !== 'true';
  function reveal() {
    if (ready || !assetsReady || !liveReady || room.classList.contains('is-result')) return;
    ready = true;
    room.classList.remove('is-loading');
    room.classList.add('is-ready');
  }
  // The static room and live state must agree before the first reveal. The
  // live renderer owns the current lot; no initial catalogue guess is shown.
  window.auctionRoom = {
    holdLot() { liveReady = false; },
    lotReady() { liveReady = true; reveal(); },
    phaseChanged: reveal,
  };
  function assetsLoaded() { assetsReady = true; reveal(); }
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
  const deadline = setTimeout(assetsLoaded, 3000);
  Promise.allSettled([...loaded, window.auctionGruk?.ready]).then(() => { clearTimeout(deadline); assetsLoaded(); });
})();
