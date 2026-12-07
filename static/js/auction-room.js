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
  let backgroundReady = false;
  let backgroundFailed = false;
  const audienceLoads = new WeakSet(), audienceSettled = new WeakSet();
  const loadMessage = room.querySelector('.room-load-error');
  const audienceImages = () => Array.from(room.querySelectorAll('.audience-character-art'));
  function prepareAudience() {
    for (const image of audienceImages()) {
      if (audienceLoads.has(image)) continue;
      audienceLoads.add(image); image.fetchPriority = 'high';
      image.decode().catch(() => {}).then(() => { audienceSettled.add(image); reveal(); });
    }
  }
  let liveReady = room.dataset.live !== 'true';
  let initialLotPending = false;
  function reveal() {
    if (ready) return;
    prepareAudience();
    if (!assetsReady || !backgroundReady || !liveReady || initialLotPending || room.classList.contains('is-result') ||
        audienceImages().some(image => !audienceSettled.has(image))) return;
    ready = true;
    clearTimeout(deadline); loadMessage.hidden = true;
    room.classList.remove('is-loading');
    room.classList.add('is-ready');
    room.dispatchEvent(new CustomEvent('auction-room-ready'));
  }
  // The static room and live state must agree before the first reveal. The
  // live renderer owns the current lot; no initial catalogue guess is shown.
  window.auctionRoom = {
    holdLot() { liveReady = false; },
    lotReady() { liveReady = true; reveal(); },
    waitForInitialLot(waiting) { initialLotPending = waiting; reveal(); },
    phaseChanged: reveal,
  };
  room.addEventListener('auction-audience-rendered', reveal);
  function assetsLoaded() { assetsReady = true; reveal(); }
  const background = room.querySelector('.room-background');
  function imageFailed(image) {
    if (image === background) {
      backgroundFailed = true;
      loadMessage.textContent = 'The room artwork could not load. Reload the page or return to the shop.';
      loadMessage.hidden = false;
    }
    else image.hidden = true;
  }
  const loaded = images.map(image => {
    image.addEventListener('error', () => imageFailed(image), {once: true});
    return image.decode().then(() => { if (image === background) backgroundReady = true; })
      .catch(() => imageFailed(image));
  });
  // Never fade in a partial background or the initial crowd. A slow load gets
  // a visible explanation rather than a timer that exposes unfinished artwork.
  const deadline = setTimeout(() => {
    if (!ready && !backgroundFailed) {
      loadMessage.textContent = 'Preparing the room artwork. You can reload the page or return to the shop.';
      loadMessage.hidden = false;
    }
  }, 8000);
  Promise.allSettled([...loaded, window.auctionGruk?.ready]).then(assetsLoaded);
})();
