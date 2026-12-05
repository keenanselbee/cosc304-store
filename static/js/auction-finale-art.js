// Finale-only art: four concurrent decodes, one cached copy per unique sprite.
(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const loads = new Map(), queue = [], originals = new Map();
  let running = 0, prepared = false, dark = false;
  const selectors = '.audience-character-art,.gruk-pose,.finale-escapee img';
  function variant(source) {
    const url = new URL(source, location.href);
    if (url.origin !== location.origin || !/^\/static\/images\/auction\/(characters\/stylized|gruk)\/[^/]+\.webp$/.test(url.pathname)) return null;
    return url.pathname.replace(/\/([^/]+)$/, '/dark/$1');
  }
  function pump() {
    while (running < 4 && queue.length) {
      const {source, resolve} = queue.shift();
      running++;
      const image = new Image(); image.fetchPriority = 'low'; image.src = source;
      image.decode().then(() => resolve(image), () => resolve(null)).finally(() => { running--; pump(); });
    }
  }
  function load(source) {
    if (!loads.has(source)) loads.set(source, new Promise(resolve => { queue.push({source, resolve}); pump(); }));
    return loads.get(source);
  }
  function remember(image) {
    if (!originals.has(image)) {
      const source = image.getAttribute('src');
      if (!source || !variant(source)) return null;
      originals.set(image, {source, filter: image.style.filter, target: variant(source)});
    }
    return originals.get(image);
  }
  function apply(image) {
    if (dark && image.hasAttribute('data-finale-dark-art')) return;
    const original = remember(image);
    if (!original) return;
    // Fallback is immediate, including for a cold late arrival. Never blank a
    // visible sprite while downloading its replacement or change SQL timing.
    if (dark && !image.hasAttribute('data-finale-dark-art')) image.style.filter = 'brightness(.38) saturate(.35)';
    load(original.target).then(decoded => {
      if (!decoded || !dark || !image.isConnected || originals.get(image) !== original) return;
      image.src = decoded.src;
      image.style.filter = 'none';
      image.setAttribute('data-finale-dark-art', '');
    });
  }
  function refresh() {
    if (!prepared) return;
    room.querySelectorAll(selectors).forEach(apply);
  }
  function prepare() {
    if (!prepared) {
      prepared = true;
      // The shock pose returns to waiting before Gruk ducks behind the desk.
      for (const pose of ['shocked', 'waiting-a', 'waiting-b', 'duck-a']) load(`/static/images/auction/gruk/dark/${pose}.webp`);
    }
    refresh();
  }
  function setDark(value) {
    dark = value;
    if (value) { prepare(); return; }
    for (const [image, original] of originals) {
      image.setAttribute('src', original.source);
      image.style.filter = original.filter;
      image.removeAttribute('data-finale-dark-art');
    }
    originals.clear(); prepared = false;
  }
  room.addEventListener('gruk-pose-change', refresh);
  room.addEventListener('auction-audience-rendered', refresh);
  window.auctionFinaleArt = {prepare, refresh, setDark};
})();
