// A bounded visual response to the same desk-impact cue as the crowd outburst.
(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const seen = new Set();
  let animations = [], lanternAnimations = [], timer;
  function clearFire() {
    clearTimeout(timer);
    animations.forEach(animation => animation.cancel());
    animations = [];
    room.classList.remove('is-sale-outburst');
  }
  function clear() {
    clearFire();
    lanternAnimations.forEach(animation => animation.cancel());
    lanternAnimations = [];
  }
  function animate(element, frames, duration) {
    animations.push(element.animate(frames, {duration, easing: 'ease-out'}));
  }
  room.addEventListener('auction-cue', ({detail: cue}) => {
    if (cue.type === 'post_sale') { clearFire(); return; }
    if (cue.type !== 'sale_impact' || seen.has(cue.id)) return;
    seen.add(cue.id);
    if (seen.size > 100) seen.delete(seen.values().next().value);
    clear();
    const duration = Math.min(2450, Number(cue.duration_ms));
    if (document.hidden || reduced.matches || cue.reduced_motion || !Number.isFinite(duration) || duration <= 0) return;
    room.classList.add('is-sale-outburst');
    room.querySelectorAll('.room-lantern').forEach((lantern, index) => {
      const direction = index % 2 ? -1 : 1;
      const angles = [0, 13, -10, 7, -4.5, 2.6, -1.3, .5, -.12, 0];
      // Independent rotation layers over the uninterrupted CSS idle transform.
      // Settle to zero extra rotation, not a stale snapshot of the idle angle.
      const animation = lantern.animate(angles.map((angle, i) => ({
        rotate: `${angle * direction}deg`,
        offset: [0, .06, .18, .30, .42, .54, .66, .78, .90, 1][i],
        easing: 'ease-in-out',
      })), {duration: 4000, easing: 'linear'});
      lanternAnimations.push(animation);
      animation.onfinish = () => {
        lanternAnimations = lanternAnimations.filter(active => active !== animation);
        animation.cancel();
      };
    });
    room.querySelectorAll('.brazier-bed').forEach(bed => animate(bed, [
      {transform: 'scale(1)', offset: 0},
      {transform: 'scale(1.25, 1.65)', offset: .12},
      {transform: 'scale(1.12, 1.3)', offset: .45},
      {transform: 'scale(1)', offset: 1},
    ], duration));
    room.querySelectorAll('.brazier-burst').forEach(burst => animate(burst, [
      {transform: 'scale(.7, .5)', opacity: 0, offset: 0},
      {transform: 'scale(1.55, 2.7)', opacity: 1, offset: .12},
      {transform: 'scale(1.3, 2)', opacity: .8, offset: .32},
      {transform: 'scale(1.15, 1.5)', opacity: .55, offset: .65},
      {transform: 'scale(1)', opacity: 0, offset: 1},
    ], duration));
    room.querySelectorAll('.brazier-glow').forEach(glow => animate(glow, [
      {opacity: 0, offset: 0}, {opacity: .9, offset: .12},
      {opacity: .45, offset: .4}, {opacity: 0, offset: 1},
    ], duration));
    timer = setTimeout(clearFire, duration);
  });
  document.addEventListener('visibilitychange', clear);
  reduced.addEventListener('change', clear);
  window.addEventListener('pagehide', clear);
  window.auctionRoomEffects = {clear};
})();
