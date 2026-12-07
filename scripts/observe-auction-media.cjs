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
  evidence.artFallbacks ||= [];
  window.arrivalWinner=evidence.winner;window.arrivalVoices=evidence.voices;
  window.addEventListener('pagehide', () => {
    evidence.departure={finale:document.documentElement.classList.contains('is-finale-leaving')};
    if (location.pathname === '/') evidence.shopDeparture={path:location.pathname,at:Date.now()};
    sessionStorage.setItem('arrival-readiness',JSON.stringify(evidence));
  });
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
      images: images.length, cssImage:cssImage || null,
      sources:images.map(image=>({url:new URL(image.currentSrc || image.src,location.href).pathname,
        complete:image.complete, width:image.naturalWidth, decodedAt:decoded.get(image) ?? null,
        sourceDecoded:urls.has(image.currentSrc || image.src)}))};
  }
  document.addEventListener('auction-cue', event => {
    const cue = event.detail;
    if (cue.type !== 'dialogue') return;
    const entry = {text:cue.text, slug:cue.item_slug, at:performance.now(),
      ...window.auctionAudio?.readiness?.(cue.text, cue.item_slug, cue.speaker), art:tableReady()};
    evidence.voices.push(entry);
    setTimeout(() => {entry.playingId = window.auctionAudio?.snapshot().voiceId || null;}, 150);
  });
  const visible = node => node && !node.hidden && (node.getBoundingClientRect().width > 0 || getComputedStyle(node).display === 'contents') &&
    getComputedStyle(node).visibility !== 'hidden' && Number(getComputedStyle(node).opacity) > 0;
  const revealedItems = new WeakMap();
  const fallbackItems = new WeakSet();
  function sample() {
    const room = document.querySelector('#auction-room');
    const people = [...document.querySelectorAll('.audience-person')].map(person=>person.dataset.person);
    if (people.length > evidence.characterIds.length) evidence.characterIds=people;
    const stage = document.querySelector('#auction-stage'), item = stage?.querySelector('.auction-item');
    if (item && room.classList.contains('is-item-unavailable') && !fallbackItems.has(item)) {
      fallbackItems.add(item); evidence.artFallbacks.push({slug:item.dataset.itemSlug,at:performance.now()});
    }
    // Speech readiness can briefly remain set after replacing a lot. Measure
    // the actual visible table, including its loading and blackout ancestors.
    if (room?.classList.contains('is-ready') && item && visible(stage) && visible(item) &&
        visible(room.querySelector('.room-scene')) &&
        !['is-loading','is-item-loading','is-item-blackout','is-awaiting-lot','is-result'].some(name=>room.classList.contains(name))) {
      const art = tableReady();
      let entry = revealedItems.get(item);
      if (art.slug && !entry) {
        entry = {...art, at:performance.now(), readyAt:null, lateReadyMs:null};
        evidence.items.push(entry); revealedItems.set(item,entry);
      }
      if (entry && art.ready && entry.readyAt === null) {
        entry.readyAt=performance.now();entry.lateReadyMs=entry.readyAt-entry.at;
      }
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

// Runner-only: a proven finale redirect cancels now-obsolete room requests.
// Neither generic navigation nor timeout/network failures receive this exemption.
module.exports.expectedFinaleAbort = (failure, observer) => Boolean(
  observer.snapshot?.readiness?.finale && observer.snapshot.readiness.departure?.finale &&
  Number.isFinite(observer.finaleNavigation_ms) &&
  Math.abs(failure.at_ms-observer.finaleNavigation_ms)<=1000 &&
  failure.aborted?.includes('ERR_ABORTED') &&
  /^\/(auction\/live\/|static\/images\/auction\/)/.test(failure.url)
);

// Only the quick-account fixture's proven shop -> owned room navigation may
// cancel obsolete shop media. Room assets and ordinary network errors still fail.
module.exports.expectedShopAbort = (failure, observer) => Boolean(
  observer.shopEntry?.actor && observer.roomActor === observer.shopEntry.actor &&
  observer.snapshot?.readiness?.shopDeparture?.path === '/' &&
  Number.isFinite(observer.auctionNavigation_ms) &&
  Math.abs(observer.snapshot.readiness.shopDeparture.at-observer.auctionNavigationUtcMs)<=1000 &&
  Math.abs(failure.at_ms-observer.auctionNavigation_ms)<=1000 &&
  failure.documentPath === '/' && failure.origin === observer.shopEntry.origin &&
  failure.aborted?.includes('ERR_ABORTED') &&
  /^\/static\/(images\/products\/|audio\/shop\/)/.test(failure.url)
);
