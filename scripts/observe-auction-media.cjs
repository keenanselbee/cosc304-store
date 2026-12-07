// Injected only by optional stress diagnostics. No instrumentation ships to users.
module.exports = function observeAuctionMedia() {
  const decoded = new WeakMap(), urls = new Set(), decode = HTMLImageElement.prototype.decode;
  HTMLImageElement.prototype.decode = function (...args) {
    return decode.apply(this, args).then(value => {
      decoded.set(this, performance.now()); urls.add(this.currentSrc || this.src); return value;
    });
  };
  let saved;
  try {saved=JSON.parse(sessionStorage.getItem('arrival-readiness'));} catch (_) {}
  const evidence = window.arrivalReadiness = saved || {voices: [], items: [], finale: null, cancelled:[], characterIds:[], winner: {due:null, opened:null, ready:null, award:null}};
  window.arrivalWinner=evidence.winner;window.arrivalVoices=evidence.voices;
  window.addEventListener('pagehide', () => sessionStorage.setItem('arrival-readiness',JSON.stringify(evidence)));
  const nativeFetch = window.fetch;
  window.fetch = function (...args) {
    const signal = args[1]?.signal;
    signal?.addEventListener('abort', () => {
      if (['obsolete-preload', 'presentation-paused'].includes(signal.reason)) evidence.cancelled.push(new URL(args[0], location.href).pathname);
    }, {once:true});
    return nativeFetch.apply(this, args).then(response => {
      if (/\/auction\/live\/(state|presence|action)(\?|$)/.test(response.url) && response.ok) {
        const received = performance.now();
        response.clone().json().then(body => {
          const state = body.state || body, result = state.round?.result || state.result;
          if (state.phase === 'results' && result?.award_id && result.winner_id === state.me?.id && result.outcome === 'sold') {
            if (evidence.winner.due === null) { evidence.winner.due = received; evidence.winner.award = result.award_id; }
          }
        }).catch(() => {});
      }
      return response;
    });
  };
  function tableReady() {
    const item = document.querySelector('#auction-stage .auction-item');
    const images = [...(item?.querySelectorAll('.auction-item-art,.auction-item-head') || [])]
      .filter(image => image.getAttribute('src'));
    const slug = item?.dataset.itemSlug || null;
    const cssImage = !images.length && document.getElementById(`auction-lot-${slug}`)?.dataset.itemImage;
    return {slug: item?.dataset.slug || item?.dataset.itemSlug || null,
      ready: cssImage ? urls.has(new URL(cssImage, location.href).href) : images.length > 0 && images.every(image => image.complete && image.naturalWidth > 0 && (decoded.has(image) || urls.has(image.currentSrc || image.src))),
      images: images.length, cssImage:cssImage || null};
  }
  document.addEventListener('auction-cue', event => {
    const cue = event.detail;
    if (cue.type !== 'dialogue') return;
    const entry = {text:cue.text, slug:cue.item_slug, at:performance.now(),
      ...window.auctionAudio?.readiness?.(cue.text, cue.item_slug, cue.speaker), art:tableReady()};
    evidence.voices.push(entry);
    setTimeout(() => {entry.playingId = window.auctionAudio?.snapshot().voiceId || null;}, 150);
  });
  const visible = node => node && !node.hidden && node.getBoundingClientRect().width > 0 &&
    getComputedStyle(node).visibility !== 'hidden' && Number(getComputedStyle(node).opacity) > 0;
  function sample() {
    const room = document.querySelector('#auction-room');
    const people = [...document.querySelectorAll('.audience-person')].map(person=>person.dataset.person);
    if (people.length > evidence.characterIds.length) evidence.characterIds=people;
    if (room?.classList.contains('is-dialogue-ready')) {
      const art = tableReady();
      if (art.slug && !evidence.items.some(item => item.slug === art.slug)) evidence.items.push({...art, at:performance.now()});
    }
    if (!evidence.finale && room?.classList.contains('is-finale-dark')) {
      const images = [...document.querySelectorAll('[data-finale-dark-art]')];
      evidence.finale = {at:performance.now(), audio:window.auctionFinale?.snapshot(),
        darkSprites:images.length, spritesDecoded:images.every(image=>urls.has(image.currentSrc || image.src))};
    }
    const popup = document.querySelector('#auction-result[open]'), image = popup?.querySelector('.auction-award-preview');
    if (visible(popup) && image) {
      if (evidence.winner.opened === null) evidence.winner.opened = performance.now();
      if (evidence.winner.ready === null && visible(image) && image.complete && image.naturalWidth && decoded.has(image)) evidence.winner.ready = performance.now();
    }
    requestAnimationFrame(sample);
  }
  requestAnimationFrame(sample);
};
