// Cosmetic props follow the server's saved plan and Gruk's actual desk-impact cue.
(() => {
  'use strict';
  const room = document.querySelector('#auction-room'), scene = room?.querySelector('.room-scene');
  if (!scene) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const layer = document.createElement('div'); layer.className = 'crowd-throw-layer';
  layer.setAttribute('aria-hidden', 'true'); scene.append(layer);
  const wallClutter = document.createElement('div'), floorClutter = document.createElement('div');
  wallClutter.className = 'stage-clutter stage-clutter--wall';
  floorClutter.className = 'stage-clutter stage-clutter--floor';
  for (const element of [wallClutter, floorClutter]) element.setAttribute('aria-hidden', 'true');
  scene.prepend(wallClutter);
  scene.insertBefore(floorClutter, scene.querySelector('.room-audience'));
  const art = new Map();
  for (const prop of ['boot', 'tomato', 'cabbage', 'parchment', 'mug', 'tomato-stain']) {
    const image = new Image(); image.fetchPriority = 'low'; image.src = `/static/images/auction/throws/${prop}-v1.webp`;
    image.decode().catch(() => {}); art.set(prop, image);
  }
  let run = 0, timers = [], motions = [];
  let clutter = [], clutterCue = '', clutterClock = 0, clutterTimer, clutterDue = 0;
  const remnants = new Map(), landed = new Set();
  function validRemnant(item) {
    return item && typeof item.id === 'string' && art.has(item.prop) &&
      ['floor', 'wall', 'desk'].includes(item.surface) && Number.isFinite(item.visible_at) &&
      item.x >= 13 && item.x <= 86 && item.y >= 21 && item.y <= 48 &&
      item.width >= 1 && item.width <= 4 && Number.isFinite(item.rotation) && Math.abs(item.rotation) <= 180 &&
      [-1, 1].includes(item.flip);
  }
  function reconcileClutter() {
    clearTimeout(clutterTimer); clutterDue = 0;
    if (document.hidden) return;
    const now = Date.now() + clutterClock;
    const candidates = new Set(clutter.map(item => item.id));
    for (const id of landed) if (!candidates.has(id)) landed.delete(id);
    const visible = [];
    for (const item of clutter) {
      // A live viewer sees this volley's residue only after its local impact.
      // Missing/skipped flights catch up under the result fade, never mid-gag.
      if (item.cue_id === clutterCue && !landed.has(item.id)) continue;
      const due = landed.has(item.id) ? 0 : item.visible_at;
      if (due > now) { clutterDue = clutterDue ? Math.min(clutterDue, due) : due; continue; }
      visible.push(item);
    }
    // Retire expired rounds before inserting new landings. All thrown debris lasts
    // through two following rounds; three fourteen-prop volleys is the ceiling.
    const latest = visible.slice(-42), ids = new Set(latest.map(item => item.id));
    for (const [id, node] of remnants) if (!ids.has(id)) { node.remove(); remnants.delete(id); }
    for (const item of latest) {
      if (remnants.has(item.id)) continue;
      const node = document.createElement('span');
      node.className = `stage-remnant stage-remnant--${item.surface}${item.prop === 'tomato-stain' ? ' is-stain' : ''}`;
      node.dataset.remnant = item.id;
      Object.assign(node.style, {left: `${item.x}%`, top: `${item.y}%`, width: `${item.width}%`});
      const image = art.get(item.prop).cloneNode(); image.alt = '';
      image.style.transform = `scale(${item.flip}, ${item.surface === 'floor' ? .6 : 1}) rotate(${item.rotation}deg)`;
      node.append(image); (item.surface === 'wall' ? wallClutter : floorClutter).append(node);
      remnants.set(item.id, node);
    }
    if (clutterDue) clutterTimer = setTimeout(reconcileClutter, Math.max(1, clutterDue - now));
  }
  function syncClutter(state, restore = false) {
    // Two older rounds of debris plus this round's pending landings.
    clutter = (state.stage_clutter || []).slice(-42).filter(validRemnant);
    clutterClock = state.server_time - Date.now();
    clutterCue = !restore && !reduced.matches && state.phase === 'celebration' ? state.result?.cue_id : '';
    reconcileClutter();
  }
  function land(item) {
    if (!item.residue?.id) return;
    landed.add(item.residue.id);
    reconcileClutter();
  }
  const seen = new Set();
  function clear() {
    run++; timers.forEach(clearTimeout); timers = [];
    motions.forEach(motion => motion.cancel()); motions = [];
    layer.replaceChildren(); window.auctionAudience?.stopThrows();
  }
  function later(ms, callback) {
    const token = run;
    timers.push(setTimeout(() => { if (token === run && !document.hidden && !reduced.matches) callback(); }, ms));
  }
  function sound(cue, index, prop, beat, count) {
    room.dispatchEvent(new CustomEvent('auction-cue', {detail: {
      id: `${cue}:throw:${index}:${beat}`, type: 'crowd_throw', prop, beat, count,
    }}));
  }
  function launch(plan, index, cue, count) {
    const origin = window.auctionAudience?.throwOrigin(plan.actor_id);
    const source = art.get(plan.prop);
    if (!origin || !source?.complete || !source.naturalWidth) return;
    const sprite = source.cloneNode(); sprite.className = `crowd-projectile crowd-projectile--${plan.prop}`;
    layer.append(sprite);
    const end = {x: plan.target_x, y: plan.target_y};
    const control = {x: (origin.x + end.x) / 2, y: Math.min(origin.y, end.y) - 12};
    const startSize = Math.max(2, Math.min(3.6, origin.size));
    const frames = Array.from({length: 17}, (_, i) => {
      const t = i / 16, u = 1 - t;
      return {left: `${u*u*origin.x + 2*u*t*control.x + t*t*end.x}%`,
        top: `${u*u*origin.y + 2*u*t*control.y + t*t*end.y}%`,
        width: `${startSize * (1-t) + (plan.residue?.width || startSize*.65)*t}%`,
        transform: `translate(-50%, -50%) rotate(${plan.spin * 470 * t}deg)`};
    });
    const flight = sprite.animate(frames, {duration: plan.flight_ms, easing: 'linear', fill: 'forwards'});
    flight.id = 'crowd-projectile'; motions.push(flight);
    sound(cue, index, plan.prop, 'launch', count);
    later(plan.flight_ms, () => {
      sound(cue, index, plan.prop, 'impact', count);
      if (plan.prop === 'tomato') {
        sprite.remove();
        const splat = document.createElement('span'); splat.className = 'crowd-tomato-splat';
        splat.style.left = `${end.x}%`; splat.style.top = `${end.y}%`; layer.append(splat);
        motions.push(splat.animate([{opacity: .9, transform: 'translate(-50%, -50%) scale(.4)'},
          {opacity: .8, transform: 'translate(-50%, -50%) scale(1)', offset: .18},
          {opacity: 0, transform: 'translate(-50%, -35%) scale(1.1)'}], {duration: 300, fill: 'forwards'}));
        later(300, () => { splat.remove(); land(plan); });
      } else {
        flight.cancel();
        sprite.style.left = `${end.x}%`; sprite.style.top = `${end.y}%`; sprite.style.width = `${startSize * .65}%`;
        const landing = plan.prop === 'parchment' ? [
          {opacity: 1, transform: 'translate(-50%, -50%) rotate(110deg)'},
          {opacity: .8, transform: 'translate(-25%, -40%) rotate(85deg)', offset: .4},
          {opacity: 0, transform: 'translate(-70%, -20%) rotate(140deg)'},
        ] : [
          {opacity: 1, transform: 'translate(-50%, -50%) rotate(110deg)'},
          {opacity: .8, transform: 'translate(-75%, -110%) rotate(150deg)', offset: .35},
          {opacity: 0, transform: 'translate(-100%, 100%) rotate(220deg)'},
        ];
        motions.push(sprite.animate(landing, {duration: 300, fill: 'forwards'}));
        later(300, () => { sprite.remove(); land(plan); });
      }
    });
  }
  function play(plan, cue, remaining) {
    if (seen.has(cue) || reduced.matches || document.hidden || !Array.isArray(plan) ||
        !Number.isFinite(remaining) || remaining <= 0) return;
    seen.add(cue); if (seen.size > 128) seen.delete(seen.values().next().value);
    clear();
    const volley = plan.slice(0, 14);
    for (const [index, item] of volley.entries()) {
      if (!item || !art.has(item.prop) || item.prop === 'tomato-stain' || !Number.isFinite(item.delay_ms) || item.delay_ms < 0 || item.delay_ms > 400 ||
          item.flight_ms !== 700 || ![1, -1].includes(item.spin) ||
          !(item.target_x >= 13 && item.target_x <= 86 && item.target_y >= 21 && item.target_y <= 48) ||
          item.delay_ms + item.flight_ms + 320 > remaining) continue;
      window.auctionAudience?.throwPose(item.actor_id, item.delay_ms + 180);
      later(item.delay_ms, () => launch(item, index, cue, volley.length));
    }
    later(Math.min(1600, remaining), clear);
  }
  window.auctionThrows = {play, clear, syncClutter};
  document.addEventListener('visibilitychange', () => { if (document.hidden) { clear(); clearTimeout(clutterTimer); } });
  reduced.addEventListener('change', clear);
  window.addEventListener('pagehide', () => { clear(); clearTimeout(clutterTimer); });
})();
