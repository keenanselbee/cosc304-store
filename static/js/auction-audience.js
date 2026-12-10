(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const scene = room.querySelector('.room-scene');
  const width = 1672, height = 941;
  // rail preserves the approved seat allocation; clipY follows the visible
  // backrest edge in the current auction-room.png, measured on both banks.
  // Fewer, broader places near the camera. Each place reserves its race's
  // footprint, even when empty, so new arrivals never move existing attendees.
  const races = {
    goblin: {name: 'Goblin', color: '#b4df9c', space: .65, height: .70, bulk: .55},
    orc: {name: 'Orc', color: '#b7d47f', space: 1.05, height: 1, bulk: .82},
    troll: {name: 'Troll', color: '#91d2c9', space: 1.4, height: 1.25, bulk: 1.05},
    ogre: {name: 'Ogre', color: '#dfb99b', space: 1.75, height: 1.16, bulk: 1.28},
    tiefling: {name: 'Tiefling', color: '#ee9a9e', space: 1.05, height: 1.03, bulk: .75},
    dragonborn: {name: 'Dragonborn', color: '#f08a80', space: 1.25, height: 1.1, bulk: .95},
    elf: {name: 'Elf', color: '#caa5ed', space: 1.15, height: 1.04, bulk: .7},
  };
  const rows = [
    {rail: 387, clipY: 386, adultHeight: 46, count: 10, left: [224, 775], right: [900, 1448]},
    {rail: 414, clipY: 415, adultHeight: 53, count: 10, left: [161, 772], right: [904, 1511]},
    {rail: 440, clipY: 439, adultHeight: 63, count: 9, left: [95, 767], right: [910, 1577]},
    {rail: 466, clipY: 465, adultHeight: 73, count: 8, left: [32, 760], right: [915, 1640]},
    {rail: 505, clipY: 504, adultHeight: 97, count: 7, left: [15, 753], right: [922, 1657]},
    {rail: 564, clipY: 563, adultHeight: 122, count: 6, left: [13, 738], right: [935, 1659]},
    {rail: 646, clipY: 646, adultHeight: 160, count: 5, left: [11, 725], right: [950, 1661]},
    {rail: 799, clipY: 801, adultHeight: 212, count: 4, left: [12, 718], right: [954, 1660]},
  ];
  // Source-image pixels, scaled with the room. Hips extend just behind the rail;
  // the stationary row clip hides the overlap even while the character bounces.
  const benchOverlap = 1;
  // Presentation sizes only: keep allocation coordinates and identities stable.
  // Row one's goblins match Morg's approved ~53px silhouette (~50.5px crown
  // to hip). Grow through the middle rows; keep the nearest two rows unchanged.
  const displayHeights = [72.2, 80, 90, 102, 118, 137, 160, 212];
  // Deliberately stagger the original cast across depth and bench width.
  // Positions use the whole room, not whichever rows happen to fit a viewport.
  const cast = [
    // Preserve Vesh's approved stature while strengthening foreground scale.
    {name: 'Vesh', race: 'elf', seatId: '8-left-1', seatedHeight: 172.64},
    {name: 'Durn', race: 'troll', seatId: '3-right-4'},
    {name: 'Zug', race: 'orc', seatId: '6-left-4'},
    {name: 'Thrak', race: 'ogre', seatId: '7-right-2'},
    {name: 'Karr', race: 'dragonborn', seatId: '5-right-7'},
    {name: 'Nix', race: 'tiefling', seatId: '4-left-7'},
    {name: 'Morg', race: 'goblin', seatId: '1-left-3', seatedHeight: 38},
  ];
  // One seated adult height per row supplies perspective, independently of how
  // many seats fit across it. Race height and bulk are separate proportions.
  // Manually measured crown/hip anchors normalize the differently framed PNGs.
  // Horns, hair tips and trailing robes do not determine anatomical height.
  // hipY meets the bench clip; lower fabric stays hidden, including during bounce.
  // headX registers names over heads instead of over an off-centre robe/lap.
  const npcShapes = {
    Durn: {width: 1254, height: 1254, bounds: [77, 15, 1111, 1227], crownY: 35, hipY: 1060, headX: 620},
    Karr: {width: 1254, height: 1254, bounds: [82, 45, 1087, 1185], crownY: 110, hipY: 1060, headX: 640},
    Zug: {width: 1254, height: 1254, bounds: [96, 37, 1059, 1188], crownY: 45, hipY: 1060, headX: 580},
    Nix: {width: 1254, height: 1254, bounds: [127, 46, 999, 1192], crownY: 100, hipY: 1060, headX: 530},
    Vesh: {width: 1254, height: 1254, bounds: [122, 29, 1016, 1206], crownY: 29, hipY: 1060, headX: 550},
    Morg: {width: 1254, height: 1254, bounds: [202, 26, 769, 1202], crownY: 60, hipY: 1060, headX: 540},
    Thrak: {width: 1254, height: 1254, bounds: [58, 75, 1134, 1141], crownY: 75, hipY: 1060, headX: 600},
  };
  const mix = ['orc', 'tiefling', 'orc', 'troll', 'dragonborn', 'orc', 'ogre', 'tiefling', 'orc', 'troll', 'tiefling', 'orc', 'dragonborn', 'orc', 'ogre', 'tiefling', 'orc', 'elf', 'orc'];
  // Fixed footprint measurements keep seat positions stable between art edits.
  const characterArt = window.auctionCharacterArt || {};
  // Unique armor designs span both banks and several depths. Overrides keep
  // each guest's race, identity and the deterministic allocation unchanged.
  const guestStyleOverrides = {
    '8-left-2': 'orc-armored',
    '2-left-1': 'orc-bronze-lamellar',
    '4-right-5': 'troll-bone-iron',
    '6-left-3': 'dragonborn-jade-guard',
    '8-right-3': 'tiefling-silver-duelist',
  };
  // Replace a guest after allocating the layout so existing names and seats
  // stay fixed. The armored goblin uses the reserved space beside Thrak.
  const guestReplacements = {'7-right-1': {race: 'goblin', art: 'goblin-armored'}};
  // Preserve the narrow reservation beside Thrak; apply the armored
  // goblin appearance after allocation so other identities and seats stay fixed.
  const guestRaceOverrides = {'7-right-1': 'elf'};
  const seats = rows.flatMap((row, r) => ['left', 'right'].flatMap((side, bank) => {
    const places = Array.from({length: row.count}, (_, column) => {
      const id = `${r + 1}-${side}-${column + 1}`;
      // Only the inner half of the first two rows needs small creatures.
      // Outer places keep the full race mix without blocking the stage centre.
      const nearStageCenter = r < 2 && (side === 'left' ? column >= 5 : column < 5);
      const race = nearStageCenter ? 'goblin' : cast.find(person => person.seatId === id)?.race || guestRaceOverrides[id] || mix[(r * 11 + bank * 5 + column * 7) % mix.length];
      return {id, row: r, side, column, race};
    });
    // Fixed zone boundaries protect x=620..1080 around the desk and pedestal;
    // weighted spacing for a broad outer character cannot push into that area.
    const boundary = side === 'left' ? 620 : 1080;
    const zones = r < 2
      ? [[places.slice(0, 5), row[side][0], boundary], [places.slice(5), boundary, row[side][1]]]
      : [[places, ...row[side]]];
    return zones.flatMap(([group, start, end]) => {
      const totalSpace = group.reduce((sum, seat) => sum + races[seat.race].space, 0);
      const measured = group.map(seat => {
        const race = races[seat.race];
        const character = cast.find(person => person.seatId === seat.id);
        const asset = npcShapes[character?.name];
        const seatedHeight = character?.seatedHeight ?? row.adultHeight * race.height;
        const fit = asset ? seatedHeight / (asset.hipY - asset.crownY) : null;
        const body = asset ? (asset.hipY - asset.bounds[1]) * fit : seatedHeight;
        const size = asset ? asset.bounds[2] * fit : row.adultHeight * race.bulk;
        return {seat, race, asset, fit, body, size};
      });
      // Reserve the character silhouettes before distributing spare
      // space. This never shrinks artwork to fit a seat or changes with arrivals.
      const reserved = measured.reduce((sum, item) => sum + item.size + 3, 0);
      const unit = (end - start - reserved) / totalSpace;
      let cursor = start;
      return measured.map(({seat, race, asset, fit, body, size}) => {
        const footprint = size + 3 + unit * race.space;
        const x = Math.max(start + size / 2, Math.min(end - size / 2, cursor + footprint / 2));
        cursor += footprint;
        const headX = asset ? x + (asset.headX - asset.bounds[0] - asset.bounds[2] / 2) * fit : x;
        return {...seat, x, headX, y: row.rail, head: row.rail - body, body, space: footprint, size, fit};
      });
    });
  }));
  const npcs = cast.map((person, i) => ({...person, id: `npc-${i}`, npc: true,
    seat: seats.find(seat => seat.id === person.seatId)}));
  // Keep spacing the main factor; a small score bonus lets unique armor appear
  // sooner without filling all its seats first or changing occupied seats.
  function blocksCastSightline(seat) {
    return npcs.some(person => ['troll', 'ogre', 'dragonborn'].includes(person.race)
      && seat.row > person.seat.row && seat.row <= person.seat.row + 2
      && Math.abs(seat.x - person.seat.x) < (seat.size + person.seat.size) * .55);
  }
  // Keep 100 ordinary places (including the seven NPCs) clear of the desk and
  // pedestal. The remaining 18 inner places are overflow, regardless of race.
  function stageOverflow(seat) {
    return seat.row < 2 && (seat.side === 'left' ? seat.column >= 5 : seat.column < 5)
      && !['1-left-6', '1-right-5'].includes(seat.id);
  }
  function orderGuestSeats(available, armorBonus = 1, seed = '') {
    const remaining = [...available];
    const occupied = npcs.map(person => person.seat);
    const ordered = [];
    while (remaining.length) {
      let best = 0, bestScore = -1;
      const clearSeatsRemain = seed && remaining.some(seat => !stageOverflow(seat));
      remaining.forEach((seat, i) => {
        if (clearSeatsRemain && stageOverflow(seat)) return;
        const distance = Math.min(...occupied.map(other =>
          ((seat.x - other.x) / width) ** 2 + ((seat.y - other.y) / 412) ** 2));
        const featured = guestStyleOverrides[seat.id] || guestReplacements[seat.id];
        let hash = 2166136261;
        for (const char of `${seed}:${seat.id}`) hash = Math.imul(hash ^ char.charCodeAt(0), 16777619);
        // Small seeded variation keeps spacing and featured art meaningful.
        const variation = seed ? .85 + ((hash >>> 0) / 4294967296) * .3 : 1;
        // Prefer the least-filled row/bank, then spacing and featured armour.
        // A modest sightline penalty avoids leaving whole foreground banks empty.
        const section = candidate => candidate.side === seat.side && candidate.row === seat.row;
        const capacity = seats.filter(candidate => section(candidate) && !stageOverflow(candidate)).length || 1;
        const fullness = occupied.filter(section).length / capacity;
        const balance = seed ? 1 / (1 + fullness * 3) : 1;
        const sightline = seed && blocksCastSightline(seat) ? .75 : 1;
        const score = distance * (featured ? armorBonus : 1) * variation * balance * sightline;
        if (score > bestScore) { best = i; bestScore = score; }
      });
      const [seat] = remaining.splice(best, 1);
      ordered.push(seat); occupied.push(seat);
    }
    return ordered;
  }
  // The original order defines stable appearance assignments and artwork. Keep it stable;
  // choose the arrival order separately after those assignments are complete.
  const guestSeats = orderGuestSeats(seats.filter(seat =>
    !cast.some(person => person.seatId === seat.id)));
  const guestArt = window.auctionSeatShapes || [];
  const assignedArt = [];
  // Choose once for the complete seat map, not for the currently visible count.
  // Prefer underused appearances and avoid repeating immediate neighbours.
  function guestAppearance(seat) {
    // Foreground shoulders can overlap slightly, as a seated crowd would.
    // Stage rows retain separate silhouettes and their protected sightlines.
    const maxWidth = seat.space * (seat.row >= 4 ? 1.20 : 1) - 2;
    const options = guestArt.filter(asset => asset.race === seat.race)
      .map(asset => ({asset, fit: seat.body / (asset.hipY - asset.bounds[1])}))
      .filter(({asset, fit}) => asset.bounds[2] * fit <= maxWidth);
    const score = ({asset}) => assignedArt.reduce((sum, other) => {
      if (other.asset.id !== asset.id) return sum;
      return sum + 1 + (other.seat.side === seat.side && Math.abs(other.seat.row - seat.row) <= 1 && Math.abs(other.seat.x - seat.x) < 190 ? 5 : 0);
    }, 0);
    options.sort((a, b) => score(a) - score(b));
    const choice = options[0];
    if (choice) assignedArt.push({asset: choice.asset, seat});
    return choice;
  }
  // Static illustrated light falloff: four lantern pools and two stage braziers.
  // The PNGs already contain deep shadows. Preserve their painted highlights
  // instead of multiplying the entire foreground down to near black.
  function guestLighting(seat) {
    const pools = [[200, 440, 210, 130, .22], [1460, 440, 210, 130, .22],
      [480, 355, 160, 110, .14], [1190, 355, 160, 110, .14],
      [650, 355, 160, 90, .15], [1030, 355, 160, 90, .15]];
    const ambient = [1.12, 1.10, 1.06, 1.02, .98, .94, .90, .88][seat.row];
    return Math.min(1.35, ambient + pools.reduce((sum, [x, y, rx, ry, strength]) =>
      sum + strength * Math.exp(-(((seat.x - x) / rx) ** 2 + ((seat.y - y) / ry) ** 2)), 0));
  }
  const guests = guestSeats.map((seat, i) => {
    const choice = guestAppearance(seat);
    const mirror = seat.side === 'right';
    let registered = seat;
    if (choice) {
      const {asset, fit} = choice;
      const size = asset.bounds[2] * fit;
      const [start, end] = rows[seat.row][seat.side];
      // Keep wider outer silhouettes on their bench and out of the aisle.
      const x = Math.max(start + size / 2, Math.min(end - size / 2, seat.x));
      const headOffset = (asset.headX - asset.bounds[0] - asset.bounds[2] / 2) * fit;
      registered = {...seat, x, size, fit,
        headX: x + headOffset * (mirror ? -1 : 1)};
    }
    const replacement = guestReplacements[seat.id];
    if (replacement) {
      const body = rows[seat.row].adultHeight * races[replacement.race].height;
      registered = {...registered, body, head: seat.y - body};
    }
    return {id: `guest-${i + 1}`, npc: false, seat: registered,
      race: replacement?.race || seat.race, replacementArt: replacement?.art,
      asset: choice?.asset, mirror, light: guestLighting(seat),
      name: ''};
  });
  const guestsBySeat = new Map(guests.map(person => [person.seat.id, person]));
  const arrivingGuests = orderGuestSeats(guestSeats, 1.4)
    .map(seat => guestsBySeat.get(seat.id));
  // SQL seat numbers map to one spaced order across the entire room. Do not
  // re-sort by row: that defeats the spacing and armor preference above.
  const liveGuests = orderGuestSeats(guestSeats, 1.65, 'default').map(seat => guestsBySeat.get(seat.id));
  let liveSeatSeed = '', liveSeatOrder = liveGuests;
  const customerSeats = new Map();
  function shuffleLiveSeats(seed) {
    if (seed === liveSeatSeed) return false;
    liveSeatSeed = seed;
    customerSeats.clear();
    liveSeatOrder = seed ? orderGuestSeats(guestSeats, 1.65, seed).map(seat => guestsBySeat.get(seat.id)) : liveGuests;
    return true;
  }
  function appearanceKey(person) {
    return person.replacementArt || guestStyleOverrides[person.seat.id] || person.asset?.id;
  }
  // Each design gets one chance, rather than common designs winning simply
  // because they occupy more seats. Keep its best-spaced seat and a small armor bias.
  const visitorChoices = new Map();
  for (const person of arrivingGuests) {
    const key = appearanceKey(person);
    if (characterArt[key] && !visitorChoices.has(key)) {
      visitorChoices.set(key, {person, weight: guestStyleOverrides[person.seat.id] || person.replacementArt ? 1.4 : 1});
    }
  }
  function chooseVisitor() {
    // The server already assigns a random visit UUID. Hash it for a stable draw:
    // refresh and resize keep the same character without storing another identity.
    let hash = 2166136261;
    for (const letter of room.dataset.guestId) hash = Math.imul(hash ^ letter.charCodeAt(0), 16777619);
    const choices = [...visitorChoices.values()];
    let draw = (hash >>> 0) / 4294967296 * choices.reduce((sum, choice) => sum + choice.weight, 0);
    for (const choice of choices) {
      draw -= choice.weight;
      if (draw < 0) return choice.person;
    }
    return arrivingGuests[0]; // Retain a seated silhouette if the art catalog fails.
  }
  const audience = document.createElement('div');
  audience.className = 'room-audience';
  scene.append(audience);
  const labels = document.createElement('div');
  labels.className = 'audience-labels';
  labels.setAttribute('aria-hidden', 'true');
  room.append(labels);
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const activeBounces = new Map();
  let ducking = null, duckTimer;
  const throwMotions = new Map();
  function stopThrows() {
    for (const motion of throwMotions.values()) motion.cancel();
    throwMotions.clear();
  }
  const idleMotions = new Map(), idleSettings = new Map();
  const idleEpoch = document.timeline.currentTime || 0;
  function stopIdleMotion() {
    for (const animations of idleMotions.values()) animations.forEach(animation => animation.cancel());
    idleMotions.clear();
    idleSettings.clear();
  }
  function idleMotion() {
    if (reducedMotion.matches || document.hidden || winner || celebration || ducking ||
        !room.classList.contains('is-ready') || room.classList.contains('is-result')) { stopIdleMotion(); return; }
    const scale = scene.getBoundingClientRect().width / width;
    const figures = new Map([...audience.querySelectorAll('.audience-person')].map(el => [el.dataset.person, el]));
    const names = new Map([...labels.children].map(el => [el.dataset.person, el]));
    const active = new Set();
    for (const person of attendees) {
      if (activeBounces.has(person.id)) continue;
      active.add(person.id);
      const figure = figures.get(person.id), label = names.get(person.id);
      const previous = idleSettings.get(person.id);
      if (previous && previous.figure === figure && previous.label === label &&
          previous.scale === scale && previous.body === person.seat.body) continue;
      idleMotions.get(person.id)?.forEach(animation => animation.cancel());
      idleSettings.set(person.id, {figure, label, scale, body: person.seat.body});
      let seed = 0;
      for (const char of person.id) seed = (Math.imul(seed, 31) + char.charCodeAt(0)) >>> 0;
      seed = Math.imul(seed ^ (seed >>> 16), 0x45d9f3b) >>> 0;
      const period = 4000 + seed % 4001, moving = 1100 / period;
      const rise = Math.max(1, Math.min(3, person.seat.body * .018)) * scale;
      const tilt = seed % 2 ? .9 : -.9;
      // Mostly still: one small shoulder wiggle every 4-8 seconds. Stable
      // timelines keep polling/label rebuilds from restarting or synchronizing it.
      const frames = [
        {translate: '0 0', rotate: '0deg', offset: 0},
        {translate: '0 0', rotate: '0deg', offset: 1 - moving},
        {translate: `0 ${-rise}px`, rotate: `${tilt}deg`, offset: 1 - moving * .7},
        {translate: `0 ${-rise * .3}px`, rotate: `${-tilt * .65}deg`, offset: 1 - moving * .35},
        {translate: '0 0', rotate: '0deg', offset: 1},
      ];
      idleMotions.set(person.id, [figure, label].filter(Boolean).map(element => {
        const motion = (element === figure ? frames : frames.map(({translate, offset}) => ({translate, offset})))
          .map(frame => ({...frame, easing: 'ease-in-out'}));
        const animation = element.animate(motion, {duration: period, iterations: Infinity, easing: 'linear'});
        animation.id = 'audience-idle';
        animation.startTime = idleEpoch - (Math.imul(seed, 2654435761) >>> 0) % period;
        return animation;
      }));
    }
    for (const [id, animations] of idleMotions) if (!active.has(id)) {
      animations.forEach(animation => animation.cancel());
      idleMotions.delete(id); idleSettings.delete(id);
    }
  }
  function stopBounces() {
    for (const animations of activeBounces.values()) animations.forEach(animation => animation.cancel());
    activeBounces.clear();
  }
  function syncBounceMotion() {
    if (document.hidden || reducedMotion.matches) stopIdleMotion();
    if (document.hidden || reducedMotion.matches) stopDuck();
    if (reducedMotion.matches) { stopBounces(); return; }
    for (const animations of activeBounces.values()) {
      animations.forEach(animation => document.hidden ? animation.pause() : animation.play());
    }
    if (!document.hidden) idleMotion();
  }
  document.addEventListener('visibilitychange', syncBounceMotion);
  reducedMotion.addEventListener('change', syncBounceMotion);
  function bounce(id) {
    if (sharedRoster?.some(person => person.id === id && person.kind === 'admin')) {
      selected = id;
      updateHost();
      window.auctionGruk?.play('host-bid');
      return;
    }
    if (ducking || !attendees.some(person => person.id === id)) return;
    selected = id;
    layout(); // Ensure the selected name is visible before pairing its motion.
    const person = attendees.find(person => person.id === selected);
    const figure = audience.querySelector(`[data-person="${selected}"]`);
    const label = labels.querySelector(`[data-person="${selected}"]`);
    if (!person || !figure) return;
    window.auctionGruk?.play('bid', person.seat.side);
    if (reducedMotion.matches) return;
    const art = figure.querySelector('.audience-character-art') || figure;
    const scale = scene.getBoundingClientRect().width / width;
    const rise = Math.max(2, Math.min(6, person.seat.body * .035)) * scale;
    const frames = [
      {translate: '0 0', offset: 0}, {translate: `0 ${-rise}px`, offset: .3},
      {translate: `0 ${-rise / 6}px`, offset: .6},
      {translate: `0 ${-rise / 2}px`, offset: .78}, {translate: '0 0', offset: 1},
    ];
    // Identical pixel displacement and timeline: a name must never bob by a
    // percentage of its own (much smaller) height or drift from its character.
    const start = document.timeline.currentTime;
    const animations = [art, label].filter(Boolean).map(element => {
      const animation = element.animate(frames, {duration: 650, easing: 'ease-in-out'});
      animation.startTime = start;
      return animation;
    });
    activeBounces.set(selected, animations);
    Promise.allSettled(animations.map(animation => animation.finished)).then(() => {
      if (activeBounces.get(id) === animations) {
        activeBounces.delete(id);
        scheduleLayout();
      }
    });
    syncBounceMotion();
  }
  let attendees = [], selected = '', visitor = '', winner = '', winningCue = '', celebration = null, layoutFrame = null;
  const pendingPeople = new Map();
  let cursed = '';
  const curseAt = (result, time) => result?.spell && time >= result.settled_at + 250
    ? result.spell.origin_id || 'host' : '';
  const isCursed = (id, host = false) => Boolean(cursed && (cursed === id || cursed === 'host' && host));
  let losingBidders = new Set(), annoyedId = '', annoyedMotion = null, confusedId = '';
  const reactionFiles = ['loser-sad-v1', 'loser-teary-v1', 'loser-angry-v1', 'loser-furious-v1'];
  // These are result decorations. Leave the initial request slots to room art;
  // actual decorations still request their own source immediately when needed.
  function warmReactions() {
    for (const file of ['winner-mindblown-v1', 'winner-crown-v1', 'winner-curse-v1', ...reactionFiles]) {
      const image = new Image(); image.fetchPriority = 'low'; image.src = `/static/images/auction/reactions/${file}.webp`;
      image.decode().catch(() => {});
    }
  }
  if (room.classList.contains('is-ready')) warmReactions();
  else room.addEventListener('auction-room-ready', warmReactions, {once: true});
  function decorateName(label, id, text) {
    const decoration = JSON.stringify([id, text, winner, confusedId, annoyedId,
      losingBidders.has(id), winningCue, cursed]);
    label.classList.toggle('is-annoyed', id === annoyedId);
    if (label.dataset.decoration === decoration) return;
    label.dataset.decoration = decoration;
    const name = document.createElement('span');
    name.className = 'audience-name-text'; name.textContent = text;
    label.replaceChildren(name);
    label.classList.toggle('is-annoyed', id === annoyedId);
    function icon(file, kind) {
      const image = document.createElement('img');
      image.src = `/static/images/auction/reactions/${file}.webp`;
      image.className = `audience-reaction audience-reaction--${kind}`;
      image.alt = ''; image.setAttribute('aria-hidden', 'true');
      label.append(image);
    }
    if (isCursed(id, label.classList.contains('auction-host-name'))) icon('winner-curse-v1', 'curse');
    else if (id === confusedId) icon('winner-mindblown-v1', 'confused');
    else if (winner && id === winner) {
      if (id === annoyedId) icon('loser-angry-v1', 'annoyed');
      else icon('winner-crown-v1', 'crown');
    }
    // Gruk hosts the sale even when his own bid loses.
    else if (winner && losingBidders.has(id) && !label.classList.contains('auction-host-name')) {
      let seed = 0;
      for (const char of `${winningCue}:${id}`) seed = (Math.imul(seed, 31) + char.charCodeAt(0)) >>> 0;
      icon(reactionFiles[seed % reactionFiles.length], 'loser');
    }
  }
  let sharedRoster = room.dataset.live === 'true' ? [] : null;
  let previewCount = 0;
  const warmedClassArt = new Map();
  function warmClassArrivals(roster) {
    if (!room.classList.contains('is-ready')) return;
    const occupied = new Set([...customerSeats.values()].map(p => p.seat.id));
    const available = liveSeatOrder.filter(p => !occupied.has(p.seat.id));
    for (const person of roster.filter(p => p.kind === 'demo' && !p.present).slice(0, 3)) {
      let index = available.findIndex(p => p.seat.id === person.visual_seat);
      if (index < 0) index = 0;
      const appearance = available.splice(index, 1)[0];
      if (!appearance) continue;
      const preferred = guestsBySeat.get(person.visual_seat);
      const asset = characterArt[appearanceKey(preferred || appearance)];
      if (!asset || warmedClassArt.has(asset.file)) continue;
      const image = new Image();
      image.fetchPriority = 'low';
      image.src = `/static/images/auction/characters/${asset.file.replace(/\.png$/, '.webp')}`;
      warmedClassArt.set(asset.file, image);
      image.decode().catch(() => warmedClassArt.delete(asset.file));
    }
  }
  const previewStarts = ['Bor', 'Vel', 'Gar', 'Mor', 'Zar', 'Ner', 'Kor', 'Ruk', 'Vor', 'Tal', 'Drak'];
  const previewEnds = ['an', 'eth', 'ok', 'in', 'ash', 'or', 'ul', 'ek', 'ar', 'oth', 'en'];

  function customerAppearances(roster) {
    const present = roster.filter(p => ['customer', 'demo'].includes(p.kind) && p.present);
    const identities = new Set(present.map(p => p.id));
    // Historical participation must not exhaust the visible room. Retain each
    // present customer's place in this browser, releasing it when they leave.
    // SQL identity, bids and ownership remain independent of this visual seat.
    for (const id of customerSeats.keys()) if (!identities.has(id)) customerSeats.delete(id);
    const occupied = new Set([...customerSeats.values()].map(p => p.seat.id));
    const available = liveSeatOrder.filter(p => !occupied.has(p.seat.id));
    const assigned = customerSeats;
    for (const person of present.sort((a, b) => a.seat - b.seat)) {
      if (assigned.has(person.id)) continue;
      const preferredArt = person.kind === 'demo' ? guestsBySeat.get(person.visual_seat) : null;
      const race = person.race || preferredArt?.race;
      const safeRemain = available.some(p => !stageOverflow(p.seat));
      const eligible = p => !safeRemain || !stageOverflow(p.seat);
      let index = race ? available.findIndex(p => eligible(p) && p.race === race) : available.findIndex(eligible);
      if (person.kind === 'demo' && person.visual_seat) {
        const preferred = available.findIndex(p => p.seat.id === person.visual_seat);
        if (preferred >= 0) index = preferred;
      }
      if (index < 0) index = available.findIndex(eligible);
      const appearance = available.splice(index, 1)[0];
      if (!appearance) continue;
      if (preferredArt && appearance.seat.id !== preferredArt.seat.id) {
        assigned.set(person.id, {...appearance, race, replacementArt: appearanceKey(preferredArt),
          widthLimit: appearance.seat.space * .95});
      } else if (race && race !== appearance.race && races[race]) {
        const asset = guestArt.find(a => a.race === race);
        assigned.set(person.id, {...appearance, race, replacementArt: asset.id,
          widthLimit: appearance.seat.space * .95});
      } else assigned.set(person.id, appearance);
    }
    return assigned;
  }

  function render() {
    stopIdleMotion();
    stopBounces();
    // Until the shared participant registry exists, only this browser's accepted
    // customer occupies a guest seat. The administrator is Gruk at the podium.
    // This affects presentation only; SQL identity and funds remain unchanged.
    const visitors = room.dataset.auctionHost === 'true' ? [] : [
      {...chooseVisitor(), id: room.dataset.guestId, name: room.dataset.guestName}];
    const assigned = sharedRoster === null ? null : customerAppearances(sharedRoster);
    const people = sharedRoster === null ? [...npcs, ...visitors] : sharedRoster
      .filter(person => person.present && person.kind !== 'admin')
      .map(person => {
        const appearance = person.kind === 'npc'
          ? npcs.find(npc => npc.name === person.name) || npcs[person.seat]
          : assigned.get(person.id);
        return appearance ? {...appearance, id: person.id, name: person.name, latestBid: person.latest_bid} : null;
      }).filter(Boolean);
    // Browser-only extras never enter the shared roster, SQL or bid logic.
    const occupiedSeats = new Set(people.map(person => person.seat.id));
    for (const [index, appearance] of liveSeatOrder.entries()) {
      if (people.length >= previewCount) break;
      if (occupiedSeats.has(appearance.seat.id)) continue;
      people.push({...appearance, id: `preview-${appearance.seat.id}`, preview: true,
        name: previewStarts[index % previewStarts.length] + previewEnds[Math.floor(index / previewStarts.length) % previewEnds.length]});
    }
    attendees = people.map(person => {
      const key = person.npc ? person.name.toLowerCase()
        : appearanceKey(person);
      const asset = characterArt[key];
      // Keep the approved foreground exactly as drawn. In rows 1–6, measure
      // every race from crown to hip rather than inheriting NPC seat overrides.
      const rowScale = displayHeights[person.seat.row] / rows[person.seat.row].adultHeight;
      let body = person.seat.body * rowScale * (asset?.seatedScale ?? 1);
      if (person.seat.row < 6) {
        body = displayHeights[person.seat.row] * races[person.race].height * (asset?.seatedScale ?? 1);
        if (asset) {
          const crown = npcShapes[person.npc ? person.name : '']?.crownY ?? asset.bounds[1];
          body *= (asset.hipY - asset.bounds[1]) / (asset.hipY - crown);
        }
      }
      if (person.widthLimit && asset) body = Math.min(body, person.widthLimit * (asset.hipY - asset.bounds[1]) / asset.bounds[2]);
      const y = rows[person.seat.row].clipY + benchOverlap;
      const seat = {...person.seat, body, y, head: y - body};
      if (!asset) return {...person, seat};
      const fit = seat.body / (asset.hipY - asset.bounds[1]);
      const size = asset.bounds[2] * fit;
      const [start, end] = rows[seat.row][seat.side];
      const x = Math.max(start + size / 2, Math.min(end - size / 2, seat.x));
      const headOffset = (asset.headX - asset.bounds[0] - asset.bounds[2] / 2) * fit;
      return {...person, characterAsset: asset, seat: {...seat, fit, size, x,
        headX: x + headOffset * (person.mirror ? -1 : 1)}};
    });
    if (!attendees.some(person => person.id === selected)
        && !sharedRoster?.some(person => person.id === selected && person.kind === 'admin')) selected = '';
    // Reuse decoded sprites when someone joins/leaves; never flash every image
    // back through its loading placeholder for a roster change.
    const activeIds = new Set(attendees.map(person => person.id));
    for (const id of pendingPeople.keys()) if (!activeIds.has(id)) pendingPeople.delete(id);
    const existingPeople = new Map([...pendingPeople,
      ...Array.from(audience.querySelectorAll('.audience-person'), element => [element.dataset.person, element])]);
    audience.replaceChildren();
    // Leave headroom for the celebration jumps, tilted shoulders and winner glow.
    // The lower clip remains fixed at the bench edge.
    const rowHeights = rows.map((_, r) => 64 + Math.max(
      ...seats.filter(seat => seat.row === r).map(seat => seat.body),
      ...attendees.filter(person => person.seat.row === r).map(person => person.seat.body)));
    const rowElements = rows.map((row, r) => {
      const element = document.createElement('div');
      element.className = 'audience-row';
      element.style.cssText = `top:${(row.clipY - rowHeights[r]) / height * 100}%;height:${rowHeights[r] / height * 100}%`;
      audience.append(element);
      return element;
    });
    attendees.forEach(person => {
      const existing = existingPeople.get(person.id);
      const reuse = existing && existing.dataset.artFile === (person.characterAsset?.file || '');
      if (!reuse) pendingPeople.delete(person.id);
      const element = reuse ? existing : document.createElement('div');
      element.className = `audience-person audience-person--${person.race}${reuse && existing.classList.contains('has-character-art') ? ' has-character-art' : ''}`;
      element.dataset.person = person.id;
      element.dataset.seat = person.seat.id;
      element.dataset.race = person.race;
      element.dataset.npc = person.npc;
      element.dataset.artFile = person.characterAsset?.file || '';
      element.style.cssText = `left:${person.seat.x / width * 100}%;width:${person.seat.size / width * 100}%;height:${person.seat.body / rowHeights[person.seat.row] * 100}%;bottom:${-benchOverlap / rowHeights[person.seat.row] * 100}%;--race-color:${races[person.race].color}`;
      if (reuse) {
        if (!pendingPeople.has(person.id)) rowElements[person.seat.row].append(element);
        return;
      }
      const trait = document.createElement('i');
      trait.className = 'audience-trait';
      element.append(trait);
      const asset = person.characterAsset;
      // The first crowd participates in the room's decode gate. Once revealing,
      // keep newcomers off stage until ready, without holding existing bidders.
      if (asset && room.classList.contains('is-ready')) pendingPeople.set(person.id, element);
      else rowElements[person.seat.row].append(element);
      if (asset) {
        const art = document.createElement('img');
        art.className = 'audience-character-art';
        art.alt = '';
        art.draggable = false;
        art.width = asset.width; art.height = asset.height;
        const [x, y] = asset.bounds;
        const fit = person.seat.fit;
        art.style.width = `${asset.width * fit / person.seat.size * 100}%`;
        art.style.left = `${-x * fit / person.seat.size * 100}%`;
        art.style.top = `${-y * fit / person.seat.body * 100}%`;
        // Painted highlights plus a static seat exposure; no per-frame lighting.
        const exposure = person.npc ? asset.exposure : person.light * .75;
        const saturation = person.race === 'elf' ? .96 : 1.05;
        art.style.filter = `brightness(${exposure.toFixed(3)}) saturate(${saturation}) contrast(1.08)`;
        if (!person.npc) {
          element.dataset.art = asset.id;
          // Mirror around the opaque silhouette, not the padded PNG canvas.
          art.style.transformOrigin = `${(x + asset.bounds[2] / 2) / asset.width * 100}% 50%`;
          art.style.scale = person.mirror ? '-1 1' : '1 1';
        }
        const settled = ready => {
          if (ready) element.classList.add('has-character-art');
          else art.remove(); // A real failure retains the existing seated fallback.
          if (pendingPeople.get(person.id) !== element) return;
          pendingPeople.delete(person.id);
          const current = attendees.find(member => member.id === person.id);
          if (!current || current.characterAsset?.file !== asset.file) return;
          // A roster update may have rebuilt the row while this image decoded.
          audience.children[current.seat.row]?.append(element);
          scheduleLayout();
        };
        art.src = `/static/images/auction/characters/${asset.file.replace(/\.png$/, '.webp')}`;
        element.append(art);
        art.decode().then(() => settled(true), () => settled(false));
      }
    });
    scheduleLayout();
    const previewStatus = document.querySelector('#auction-audience-preview-status');
    if (previewStatus) previewStatus.textContent = previewCount
      ? `Audience preview: ${people.length} seated (${people.filter(person => person.preview).length} visual extras). This browser only.`
      : 'Actual audience. Preview characters do not bid or affect the auction.';
    room.dispatchEvent(new CustomEvent('auction-audience-rendered'));
  }

  const intersects = (a, b) => a.left < b.right + 3 && a.right > b.left - 3 && a.top < b.bottom + 3 && a.bottom > b.top - 3;
  function layout() {
    if (layoutFrame !== null) cancelAnimationFrame(layoutFrame);
    layoutFrame = null;
    stopBounces(); // Rebuilt/resized labels must not leave an unpaired animation.
    const bounds = room.getBoundingClientRect(), image = scene.getBoundingClientRect();
    const scale = image.width / width;
    const offsetX = image.left - bounds.left, offsetY = image.top - bounds.top;
    // Stable scene-space reservations include idle motion and the Prism hover.
    // No geometry reads or collision solving during animation frames.
    const occupied = [];
    occupied.push({left: offsetX + image.width * .38, right: offsetX + image.width * .62,
      top: offsetY + image.height * .16, bottom: offsetY + image.height * .39});
    for (const selector of ['.auction-host-name', '.auction-item-art']) {
      const node = room.querySelector(selector);
      if (!node) continue;
      const box = node.getBoundingClientRect();
      if (!box.width || !box.height) continue;
      const margin = selector === '.auction-item-art' ? Math.max(12, box.width * .25) : 12;
      occupied.push({left: box.left - bounds.left - margin, right: box.right - bounds.left + margin,
        top: box.top - bounds.top - margin, bottom: box.bottom - bounds.top + 8});
    }
    const visible = [];
    const mountedIds = new Set(Array.from(audience.querySelectorAll('.audience-person'), element => element.dataset.person));
    for (const person of attendees) {
      if (!mountedIds.has(person.id)) continue;
      const headX = offsetX + person.seat.headX * scale;
      const centre = offsetX + person.seat.x * scale, halfWidth = person.seat.size * scale / 2;
      const x = Math.max(4, Math.min(bounds.width - 4, headX));
      const top = offsetY + person.seat.head * scale;
      const bottom = offsetY + person.seat.y * scale;
      if (top < bounds.height && bottom > 0 && centre + halfWidth > 0 && centre - halfWidth < bounds.width)
        visible.push({person, x, top});
    }
    const existingLabels = new Map([...labels.children].map(label => [label.dataset.person, label]));
    const visibleIds = new Set(visible.map(entry => entry.person.id));
    for (const [id, label] of existingLabels) if (!visibleIds.has(id)) label.remove();
    // Important names reserve space first. A foreground idle character in a
    // large NPC's sightline gets the last choice of nearby label positions.
    const priority = person => person.id === selected ? 6 : person.id === visitor || isCursed(person.id) ? 5
      : person.id === winner || person.id === confusedId ? 4 : person.latestBid ? 2 : Number(person.npc);
    for (const entry of visible) {
      const {person} = entry;
      const label = existingLabels.get(person.id) || document.createElement('span');
      label.className = `audience-name${person.npc ? ' audience-name--npc' : ''}${person.id === selected ? ' is-selected' : ''}${person.id === winner ? ' is-winner' : ''}`;
      label.classList.toggle('is-self', person.id === visitor);
      label.classList.toggle('is-cursed', isCursed(person.id));
      decorateName(label, person.id, person.latestBid ? `${person.name} · ${person.latestBid}` : person.name);
      label.style.setProperty('--race-color', races[person.race].color);
      label.dataset.race = person.race;
      label.dataset.seat = person.seat.id;
      label.dataset.person = person.id;
      label.style.left = '0px'; label.style.top = '0px';
      if (!label.isConnected) labels.append(label);
      entry.label = label;
    }
    // Write every label before measuring any of them: one layout flush instead
    // of a write/read pair for every person in a full classroom.
    for (const entry of visible) Object.assign(entry, {w: entry.label.offsetWidth, h: entry.label.offsetHeight,
      reactionWidth: entry.label.querySelector('.audience-reaction')?.offsetWidth || 0});
    const baseBox = entry => ({left: entry.x - entry.w / 2, right: entry.x + entry.w / 2,
      top: entry.top - entry.h - 4, bottom: entry.top - 4});
    const placementPriority = entry => priority(entry.person) >= 2 ? priority(entry.person)
      : stageOverflow(entry.person.seat) ? -2
      : visible.some(other => other.person.npc && ['troll', 'ogre', 'dragonborn'].includes(other.person.race)
        && entry.person.seat.row > other.person.seat.row && intersects(baseBox(entry), baseBox(other)))
        ? -1 : priority(entry.person);
    visible.forEach(entry => { entry.priority = placementPriority(entry); });
    visible.sort((a, b) => b.priority - a.priority || a.person.seat.row - b.person.seat.row
      || a.person.seat.id.localeCompare(b.person.seat.id));
    for (const {person, x, top, label, w, h, reactionWidth} of visible) {
      let placed = false;
      const hasReaction = Boolean(label.querySelector('.audience-reaction'));
      const sideSpace = Math.max(0, (reactionWidth - w) / 2);
      // Bounded, deterministic search: nearby positions before wider offsets.
      const candidates = [[0, 0], [-24, 0], [24, 0], [-48, 0], [48, 0], [-40, -14], [40, -14], [0, -24]];
      for (const rise of [h + 8, 2 * (h + 8), 3 * (h + 8)]) {
        for (const shift of [0, -40, 40, -72, 72]) candidates.push([shift, rise]);
      }
      // Inner seats can sit directly below the reserved podium area. Give
      // bidding/reaction names room beside it before hiding them. Keep the
      // search bounded, collision checked and linked back to the same head.
      if (priority(person) >= 2) {
        for (const shift of [-112, 112, -160, 160, -224, 224, -288, 288]) {
          for (const rise of [0, h + 8, 2 * (h + 8)]) candidates.push([shift, rise]);
        }
      }
      for (const [shift, rise] of candidates) {
        const left = Math.max(4, Math.min(bounds.width - w - 4, x - w / 2 + shift));
        const y = top - h - 4 - rise;
        // Reserve the local name's hover growth once, without relayout on hover.
        const selfMarginX = person.id === visitor ? w * .075 : 0;
        const selfMarginY = person.id === visitor ? h * .15 : 0;
        const candidate = {left: left - sideSpace - selfMarginX, top: y - (hasReaction ? 42 : 0) - selfMarginY,
          right: left + w + sideSpace + selfMarginX, bottom: y + h};
        if (candidate.top < 0 || candidate.bottom > bounds.height || occupied.some(other => intersects(candidate, other))) continue;
        label.style.left = `${left}px`; label.style.top = `${y}px`;
        const startX = Math.max(5, Math.min(w - 5, x - left));
        const dx = x - left - startX, dy = top - 2 - (y + h);
        if (Math.abs(left + w / 2 - x) > 12 || rise > 12) {
          label.classList.add('is-offset');
          label.style.setProperty('--pointer-x', `${startX}px`);
          label.style.setProperty('--pointer-length', `${Math.hypot(dx, dy)}px`);
          label.style.setProperty('--pointer-angle', `${Math.atan2(dy, dx)}rad`);
        }
        occupied.push(person.id === selected ? {...candidate, top: candidate.top - 8 * scale} : candidate);
        placed = true; break;
      }
      if (!placed) label.remove();
    }
    audience.querySelectorAll('.audience-person').forEach(el => {
      el.classList.toggle('is-selected', el.dataset.person === selected);
      el.classList.toggle('is-winner', el.dataset.person === winner);
      el.classList.toggle('is-self', el.dataset.person === visitor);
      el.classList.toggle('is-cursed', isCursed(el.dataset.person));
    });
    celebrateCrowd();
    wiggleAnnoyedWinner();
    duckCrowdMotion();
    idleMotion();
  }
  function stopDuck() {
    if (!ducking) return;
    ducking = null; clearTimeout(duckTimer);
    stopBounces(); scheduleLayout();
  }
  function duckCrowdMotion() {
    if (!ducking || reducedMotion.matches || document.hidden) return;
    if (document.timeline.currentTime >= ducking.start + ducking.duration) { stopDuck(); return; }
    const scale = scene.getBoundingClientRect().width / width;
    for (const person of attendees) {
      const figure = audience.querySelector(`[data-person="${person.id}"]`);
      const label = labels.querySelector(`[data-person="${person.id}"]`);
      const drop = person.seat.body * .72 * scale;
      const delay = (person.seat.row * 17 + person.seat.column * 11) % 80;
      const frames = [
        {translate: '0 0', offset: 0},
        {translate: '0 0', offset: delay / ducking.duration},
        {translate: `0 ${drop}px`, offset: (delay + 200) / ducking.duration},
        {translate: `0 ${drop}px`, offset: (ducking.duration - 300) / ducking.duration},
        {translate: '0 0', offset: 1},
      ];
      activeBounces.set(person.id, [figure, label].filter(Boolean).map(element => {
        const motion = element === figure ? frames : frames.map((frame, index) => ({...frame, opacity: index === 2 || index === 3 ? 0 : 1}));
        const animation = element.animate(motion, {duration: ducking.duration, easing: 'ease-in-out'});
        animation.id = 'audience-duck'; animation.startTime = ducking.start;
        return animation;
      }));
    }
  }
  function wiggleAnnoyedWinner() {
    if (!annoyedMotion || reducedMotion.matches || document.hidden || celebration || ducking) return;
    if (document.timeline.currentTime >= annoyedMotion.end) { annoyedMotion = null; return; }
    const person = attendees.find(person => person.id === annoyedId);
    if (!person) return;
    const figure = audience.querySelector(`[data-person="${annoyedId}"]`);
    const label = labels.querySelector(`[data-person="${annoyedId}"]`);
    const rise = Math.max(2, Math.min(7, person.seat.body * .045)) * scene.getBoundingClientRect().width / width;
    const frames = [
      {translate: '0 0', rotate: '-4deg'},
      {translate: `0 ${-rise}px`, rotate: '4deg'},
      {translate: '0 0', rotate: '-4deg'},
    ];
    activeBounces.set(annoyedId, [figure, label].filter(Boolean).map(element => {
      const motion = element === figure ? frames : frames.map(({translate}) => ({translate}));
      const animation = element.animate(motion, {duration: 450, iterations: Infinity, easing: 'ease-in-out'});
      animation.id = 'audience-annoyed'; animation.startTime = annoyedMotion.start;
      return animation;
    }));
  }
  function celebrateCrowd() {
    if (!celebration || reducedMotion.matches || document.hidden || ducking) return;
    const elapsed = document.timeline.currentTime - celebration.start;
    if (elapsed >= celebration.duration) return;
    const scale = scene.getBoundingClientRect().width / width;
    const startled = celebration.kind === 'shock';
    for (const person of attendees) {
      const figure = audience.querySelector(`[data-person="${person.id}"]`);
      const label = labels.querySelector(`[data-person="${person.id}"]`);
      const rise = Math.max(9, Math.min(32, person.seat.body * (startled ? .23 : .18))) * scale;
      if (throwMotions.has(person.id)) continue;
      const frames = startled ? [
        {translate: '0 0', rotate: '0deg', offset: 0},
        {translate: `0 ${-rise}px`, rotate: '-10deg', offset: .22},
        {translate: `0 ${-rise * .35}px`, rotate: '8deg', offset: .48},
        {translate: `0 ${-rise * .12}px`, rotate: '-4deg', offset: .72},
        {translate: '0 0', rotate: '0deg', offset: 1},
      ] : [
        {translate: '0 0', rotate: '0deg'},
        {translate: `0 ${-rise}px`, rotate: '-6deg'},
        {translate: '0 0', rotate: '0deg'},
        {translate: `0 ${-rise}px`, rotate: '6deg'},
        {translate: '0 0', rotate: '0deg'},
      ];
      const stagger = (person.seat.column + person.seat.row) % 4 * 55;
      const animations = [figure, label].filter(Boolean).map(element => {
        // Names follow the jumps but stay level for readability.
        const motion = element === figure ? frames : frames.map(({translate, offset}) => ({translate, ...(offset === undefined ? {} : {offset})}));
        const animation = element.animate(motion, {
          duration: startled ? 750 : 1000, iterations: startled ? 1 : (celebration.duration + stagger) / 1000, easing: 'linear',
        });
        // Rebuilt labels and late arrivals join the shared beat, without extending it.
        animation.id = startled ? 'audience-surprise' : 'audience-sale';
        animation.startTime = celebration.start + (startled ? stagger : -stagger);
        return animation;
      });
      activeBounces.set(person.id, animations);
    }
  }
  function scheduleLayout() {
    if (layoutFrame === null) layoutFrame = requestAnimationFrame(layout);
  }
  function presentationKey() {
    return JSON.stringify([selected, visitor, winner, cursed, confusedId, winningCue, annoyedId,
      [...losingBidders], celebration?.start, celebration?.duration,
      attendees.map(person => [person.id, person.name, person.latestBid])]);
  }
  // Presentation hooks for future accepted server events; no bidding logic here.
  function updateHost() {
    const host = sharedRoster?.find(person => person.kind === 'admin');
    const hostSelected = Boolean(host && host.id === selected);
    const label = room.querySelector('.auction-host-name');
    if (label) {
      label.classList.toggle('is-selected', hostSelected);
      label.classList.toggle('is-winner', Boolean(host && host.id === winner));
      label.classList.toggle('is-self', Boolean(host && host.id === visitor));
      label.classList.toggle('is-cursed', isCursed(host?.id, true));
      decorateName(label, host?.id, host?.latest_bid ? `Gruk · ${host.latest_bid}` : 'Gruk');
    }
    room.querySelector('.gruk-layer')?.classList.toggle('is-selected', hostSelected);
    room.querySelector('.gruk-layer')?.classList.toggle('is-winner', Boolean(host && host.id === winner));
    room.querySelector('.gruk-layer')?.classList.toggle('is-self', Boolean(host && host.id === visitor));
    room.querySelector('.gruk-layer')?.classList.toggle('is-cursed', isCursed(host?.id, true));
  }
  window.auctionAudience = {
    stopForFinale() { stopIdleMotion(); stopBounces(); stopThrows(); stopDuck(); },
    duck(duration = 2750) {
      if (reducedMotion.matches || document.hidden || !attendees.length) return;
      stopDuck(); stopThrows(); stopIdleMotion(); stopBounces();
      ducking = {start: document.timeline.currentTime, duration: Math.max(300, Math.min(4000, duration)) + 300};
      duckTimer = setTimeout(stopDuck, ducking.duration);
      scheduleLayout();
    },
    stopDuck,
    bounce,
    stopThrows,
    throwOrigin(id) {
      const person = attendees.find(person => person.id === id);
      const figure = [...audience.querySelectorAll('[data-person]')].find(node => node.dataset.person === id);
      if (!person || !figure) return null;
      const bounds = scene.getBoundingClientRect(), body = figure.getBoundingClientRect();
      return {x: (body.left + body.width * (person.seat.side === 'left' ? .7 : .3) - bounds.left) / bounds.width * 100,
        y: (body.top + body.height * .4 - bounds.top) / bounds.height * 100,
        size: body.height / bounds.width * 26};
    },
    throwPose(id, duration) {
      if (reducedMotion.matches || document.hidden) return;
      const person = attendees.find(person => person.id === id);
      const figure = [...audience.querySelectorAll('[data-person]')].find(node => node.dataset.person === id);
      if (!person || !figure) return;
      activeBounces.get(id)?.forEach(motion => motion.cancel()); activeBounces.delete(id);
      throwMotions.get(id)?.cancel();
      const direction = person.seat.side === 'left' ? 1 : -1;
      const motion = figure.animate([{rotate: '0deg'}, {rotate: `${-12 * direction}deg`, offset: .4},
        {rotate: `${10 * direction}deg`, offset: .7}, {rotate: '0deg'}], {duration, easing: 'ease-in-out'});
      motion.id = 'audience-throw'; throwMotions.set(id, motion);
      motion.finished.catch(() => {}).then(() => {
        if (throwMotions.get(id) === motion) { throwMotions.delete(id); scheduleLayout(); }
      });
    },
    annoyWinner(id, duration = 0) {
      if (!id || id !== winner || sharedRoster?.find(person => person.id === id)?.kind === 'admin') return;
      annoyedId = id;
      if (duration > 0 && !reducedMotion.matches && !document.hidden) {
        const start = document.timeline.currentTime;
        const motion = {start, end: start + duration};
        annoyedMotion = motion;
        setTimeout(() => {
          if (annoyedMotion === motion) { annoyedMotion = null; stopBounces(); scheduleLayout(); }
        }, duration);
      }
      scheduleLayout();
    },
    startle(cue) {
      if (ducking || reducedMotion.matches || document.hidden || !attendees.length) return;
      stopIdleMotion(); stopBounces();
      const reaction = {cue, kind: 'shock', start: document.timeline.currentTime, duration: 950};
      celebration = reaction; scheduleLayout();
      setTimeout(() => {
        if (celebration === reaction) { celebration = null; stopBounces(); scheduleLayout(); }
      }, reaction.duration);
    },
    sideFor: id => attendees.find(person => person.id === id)?.seat.side || null,
    anchorFor(id) {
      const person = attendees.find(person => person.id === id);
      if (!person) return null;
      const box = scene.getBoundingClientRect();
      return {x: box.left + person.seat.headX / width * box.width,
        y: box.top + person.seat.head / width * box.width};
    },
    layout: scheduleLayout,
    celebrate(cue, deadline, serverTime) {
      if (!winner || cue !== winningCue || celebration || reducedMotion.matches || document.hidden) return;
      const remaining = deadline - serverTime;
      if (remaining <= 0) return;
      stopIdleMotion();
      celebration = {cue, start: document.timeline.currentTime, duration: remaining};
      scheduleLayout();
    },
    stopCelebration() {
      stopDuck();
      stopThrows();
      stopIdleMotion();
      celebration = null;
      annoyedMotion = null;
      stopBounces();
    },
    clearWinner() {
      stopDuck();
      confusedId = '';
      winner = ''; cursed = ''; winningCue = ''; celebration = null;
      losingBidders.clear(); annoyedId = ''; annoyedMotion = null;
      stopBounces(); updateHost(); scheduleLayout();
    },
    updateCurse(result, serverTime) {
      const next = curseAt(result, serverTime);
      if (next === cursed) return;
      cursed = next;
      updateHost(); scheduleLayout();
    },
    confuseWinner(id) {
      this.clearWinner();
      confusedId = id || '';
      updateHost(); scheduleLayout();
    },
    update(roster, leader, visitorId, result = null, celebrationEnd = null, serverTime = Date.now(), appearanceSeed = '') {
      const previousPresentation = presentationKey();
      const layoutRoster = people => (people || []).filter(person => person.present && person.kind !== 'admin')
        .map(({id, kind, seat, race, visual_seat}) => [id, kind, seat, race, visual_seat]);
      const shuffled = shuffleLiveSeats(appearanceSeed);
      const changed = shuffled || JSON.stringify(layoutRoster(sharedRoster)) !== JSON.stringify(layoutRoster(roster));
      sharedRoster = roster;
      selected = leader || '';
      visitor = visitorId || '';
      const apparentWin = result?.outcome === 'vanished' &&
        !room.querySelector('.auction-item')?.classList.contains('has-vanished');
      winner = result?.outcome === 'sold' || apparentWin ? result.winner_id : '';
      confusedId = result?.outcome === 'vanished' && !apparentWin ? result.winner_id : '';
      winningCue = winner ? result.cue_id || result.round_id : '';
      cursed = curseAt(result, serverTime);
      losingBidders = new Set(result?.bidder_ids || roster.filter(person => person.latest_bid).map(person => person.id));
      if (!winner || annoyedId && annoyedId !== winner) { annoyedId = ''; annoyedMotion = null; }
      // State updates maintain the glow but never start or replay the outburst.
      // Only Gruk's actual hand-impact callback starts it, within the sale window.
      if (celebration && ((celebration.kind !== 'shock' && (!winner || !celebrationEnd || celebrationEnd <= serverTime ||
          celebration.cue !== winningCue)) ||
          document.timeline.currentTime >= celebration.start + celebration.duration)) celebration = null;
      updateHost();
      if (changed) render();
      else {
        const byId = new Map(roster.map(person => [person.id, person]));
        for (const person of attendees) {
          const current = byId.get(person.id);
          if (current) { person.name = current.name; person.latestBid = current.latest_bid; }
        }
        if (previousPresentation !== presentationKey()) scheduleLayout();
      }
      warmClassArrivals(roster);
      updateRosterText();
    },
    members: () => attendees.map(({id, name, race, seat}) => ({id, name, race, seat: seat.id})),
    audioRoster: () => attendees.filter(person => !person.preview).map(({id, race, seat}) => ({id, race,
      pan: seat.side === 'left' ? -.55 : .55, depth: 1 - seat.row / (rows.length - 1)})),
  };
  new ResizeObserver(scheduleLayout).observe(room);
  new MutationObserver(() => {
    idleMotion();
  }).observe(room, {attributes: true, attributeFilter: ['class']});
  window.addEventListener('pagehide', () => { stopDuck(); stopIdleMotion(); stopBounces(); });
  document.querySelectorAll('[data-audience-preview]').forEach(button => {
    button.addEventListener('click', () => {
      const count = Number(button.dataset.audiencePreview);
      if (![0, 25, 50, 75, 100].includes(count)) return;
      previewCount = count;
      document.querySelectorAll('[data-audience-preview]').forEach(option => {
        option.setAttribute('aria-pressed', String(option === button));
      });
      render();
    });
  });
  render();
  const roster = document.createElement('p');
  roster.className = 'sr-only';
  function updateRosterText() {
    const names = sharedRoster === null
      ? attendees.map(person => `${person.name} (${races[person.race].name})`)
      : sharedRoster.filter(person => person.present).map(person => `${person.name}${person.kind === 'npc' ? ' (NPC)' : person.kind === 'admin' ? ' (host)' : ''}`);
    const text = names.length ? `In the room: ${names.join(', ')}.` : 'Waiting for participants to arrive.';
    if (roster.textContent !== text) roster.textContent = text;
  }
  updateRosterText();
  room.append(roster);
})();
