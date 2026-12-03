(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  const bubble = document.querySelector('#auction-speech');
  if (!room || !bubble || room.dataset.live === 'true') return;
  const text = bubble.querySelector('.auction-speech-text');
  const scene = room.querySelector('.room-scene');
  const itemBubble = room.querySelector('#auction-item-speech');
  const itemArt = room.querySelector('.auction-item');
  const speakingMouth = itemArt?.querySelector('.necronomicon-mouth');
  // Mouth positions in sprite-height units: x is measured from its centre.
  // Use the resting artwork box so tiny hover/head motions do not jitter the text.
  const itemMouth = {
    'ronni-the-witch': { x: -.013, y: .235 },
    'necronomicon': { x: .05, y: .64 }
  }[itemArt?.dataset.itemSlug];
  function mouthReady() {
    itemArt?.classList.toggle('has-speaking-art', Boolean(speakingMouth?.complete && speakingMouth.naturalWidth));
  }
  speakingMouth?.addEventListener('load', mouthReady);
  mouthReady();
  const poseControl = room.querySelector('#item-pose');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let automaticFront = false;
  function positionHead() {
    const pose = poseControl?.value || 'auto';
    const front = pose === 'front' || (pose === 'auto' && automaticFront && !reducedMotion.matches);
    window.auctionRonni?.face(pose === 'middle' ? 'middle' : front ? 'front' : 'left', {automatic: pose === 'auto'});
  }
  poseControl?.addEventListener('change', positionHead);
  reducedMotion.addEventListener('change', positionHead);
  const lines = JSON.parse((itemBubble || bubble).dataset.lines || '[]');
  // Bid/sold lines stay in SQL for real auction events; previews never fire them.
  const replies = lines.filter(line => line.cue === 'reply' || line.cue === 'idle');
  function positionSpeech() {
    // Match Gruk's registered head in the background's coordinates, even when
    // narrow windows crop the scene. Like the shop, leave air between the
    // short side pointer and Gruk's face rather than drawing a line into it.
    const frame = room.getBoundingClientRect();
    const stage = scene.getBoundingClientRect();
    const scale = stage.width / 1672;
    const mouthX = stage.left - frame.left + (room.classList.contains('is-gruk-sheep') ? 761 : 774) * scale;
    const mouthY = stage.top - frame.top + 242 * scale;
    // Let text wrap sooner in cropped views so the tail stays beside his head.
    bubble.style.width = `${Math.max(160, Math.min(360, mouthX - 50))}px`;
    const left = Math.max(12, mouthX - bubble.offsetWidth - 38);
    // Lift the bubble off the left flame, but keep it below the overhead beam.
    const beamClearance = stage.top - frame.top + 104 * scale + 6;
    const top = Math.max(beamClearance, mouthY - bubble.offsetHeight - 28);
    bubble.style.left = `${left}px`;
    bubble.style.top = `${top}px`;
    if (itemBubble && itemArt && itemMouth) {
      const art = itemArt.getBoundingClientRect();
      const itemMouthX = art.left - frame.left + art.width / 2 + art.height * itemMouth.x;
      const itemMouthY = art.top - frame.top + art.height * itemMouth.y;
      const itemLeft = itemMouthX + 32 * scale;
      itemBubble.style.width = `${Math.max(160, Math.min(300, frame.width - itemLeft - 14))}px`;
      itemBubble.style.left = `${itemLeft}px`;
      // The mirrored tail ends at the bubble's lower-left corner. Keep that
      // corner beside the mouth; longer replies grow upward from the same tip.
      itemBubble.style.top = `${itemMouthY - 20 * scale - itemBubble.offsetHeight}px`;
    }
  }
  const layout = new ResizeObserver(positionSpeech);
  layout.observe(room);
  layout.observe(bubble);
  if (itemBubble) layout.observe(itemBubble);
  positionSpeech();
  let introduced = false;
  let timer;
  let phase = 0;
  let replyIndex = 0;
  let vanishPreview = false;
  let sheepPreview = false;
  let dragonPreview = false;
  let reactionPending = false;
  function resumeVanishDialogue() {
    if (!vanishPreview || reactionPending) return;
    text.textContent = vanishControl.dataset.reaction;
    bubble.style.visibility = '';
    positionSpeech();
  }
  room.addEventListener('gruk-pose-change', event => {
    if (!vanishPreview) return;
    if (event.detail.pose === 'shocked') bubble.style.visibility = 'hidden';
    else if (event.detail.pose.startsWith('waiting')) resumeVanishDialogue();
  });
  function advanceDialogue() {
    if (vanishPreview || sheepPreview || dragonPreview) return;
    if (phase === 0) {
      text.textContent = bubble.dataset.pitch;
      phase = 1;
    } else if (replies.length) {
      if (itemBubble) {
        bubble.hidden = true;
        itemBubble.hidden = false;
        itemBubble.querySelector('.auction-item-speech-text').textContent = replies[replyIndex].text;
        if (speakingMouth) {
          // Restart a short speaking burst for each line; the base book never moves.
          itemArt.classList.remove('is-speaking');
          void speakingMouth.offsetWidth;
          itemArt.classList.add('is-speaking');
        }
        automaticFront = replyIndex % 2 === 0;
        positionHead();
      } else {
        // Catalogue lines spoken by Gruk stay in his existing bubble.
        text.textContent = replies[replyIndex].text;
      }
      replyIndex = (replyIndex + 1) % replies.length;
      phase = 2;
      positionSpeech();
    }
    if (replies.length) timer = setTimeout(advanceDialogue, phase === 1 ? 6500 : 11000);
  }
  // The page already renders the SQL introduction, including without JavaScript.
  // Only presentation changes here: this does not open a lot or start bidding.
  function introduce() {
    if (introduced || document.hidden || !room.classList.contains('is-ready')) return;
    introduced = true;
    window.auctionGruk?.play('presenting');
    timer = setTimeout(advanceDialogue, 8500);
    observer.disconnect();
  }
  const observer = new MutationObserver(introduce);
  observer.observe(room, {attributes: true, attributeFilter: ['class']});
  // Local artwork preview only. Actual no-charge settlement belongs on the server.
  const vanishControl = room.querySelector('#preview-unobtainium');
  const vanishStatus = room.querySelector('#unobtainium-preview-status');
  const soundControl = room.querySelector('#auction-sound-toggle');
  const vanishSound = vanishControl ? new Audio('/static/audio/unobtainium-vanish.wav') : null;
  const dragonControl = room.querySelector('#preview-wish-dragon');
  const dragonStatus = room.querySelector('#wish-dragon-preview-status');
  const dragonArt = room.querySelector('.wish-dragon-art');
  const dragonLines = dragonControl ? JSON.parse(dragonControl.dataset.lines).filter(line => line.cue === 'sold') : [];
  const juiceArt = room.querySelector('.wish-juice img');
  const scatterLayer = room.querySelector('.wish-scatter-layer');
  const orbFlights = [];
  const dragonSounds = dragonControl ? Object.fromEntries([
    ['charge', 'wish-charge.wav', .45, 1],
    ['arrival', 'wish-arrival-rumble.wav', .45, 1],
    ['puff', 'wish-juice-puff.wav', .35, 1],
    ['scatter', 'wish-solar-scatter.wav', .45, 2.8 / 2.75]
  ].map(([cue, file, volume, speed]) => {
    const sound = new Audio(`/static/audio/${file}`);
    sound.preload = 'auto'; sound.volume = volume; sound.playbackRate = speed;
    return [cue, sound];
  })) : {};
  function playDragonSound(cue) {
    const sound = dragonSounds[cue];
    if (!sound || muted || document.hidden) return;
    try { sound.currentTime = 0; sound.play().catch(() => {}); }
    catch (_) { /* Missing or blocked audio never interrupts the preview. */ }
  }
  function stopDragonSound() {
    for (const sound of Object.values(dragonSounds)) {
      sound.pause();
      try { sound.currentTime = 0; } catch (_) { /* Not loaded yet. */ }
    }
  }
  // Only the two isolated magic effects: no sheep voice or full-gag recording.
  let magicContext;
  let magicBuffers;
  let magicSources = [];
  let magicRun = 0;
  if (room.querySelector('#preview-wabbajack') && window.AudioContext) {
    magicContext = new AudioContext();
    magicBuffers = Promise.all(['wabbajack-void-hiccup.wav', 'wabbajack-void-return.wav'].map(async file => {
      const response = await fetch(`/static/audio/${file}`);
      if (!response.ok) throw new Error('Magic sound unavailable');
      return magicContext.decodeAudioData(await response.arrayBuffer());
    })).catch(() => null); // A missing sound must not block the visual preview.
  }
  function stopMagicSound() {
    magicRun++;
    magicSources.forEach(source => { try { source.stop(); } catch (_) { /* Already ended. */ } });
    magicSources = [];
  }
  async function playMagicSequence() {
    stopMagicSound();
    if (!magicContext || muted || document.hidden) return;
    const run = magicRun;
    const reduced = reducedMotion.matches;
    const started = magicContext.currentTime;
    try {
      // Resume directly from the preview gesture. Schedule both clips on the
      // audio clock; impact offsets are .45s (misfire) and .12s (return).
      const [, buffers] = await Promise.all([magicContext.resume(), magicBuffers]);
      if (!buffers || run !== magicRun || muted || document.hidden || !sheepPreview) return;
      const cues = reduced ? [[0, .45], [4.4, .12]] : [[.4, 0], [5.78, 0]];
      buffers.forEach((buffer, index) => {
        const [delay, offset] = cues[index];
        const late = Math.max(0, magicContext.currentTime - started - delay);
        if (offset + late >= buffer.duration) return;
        const source = magicContext.createBufferSource();
        const gain = magicContext.createGain();
        gain.gain.value = .65;
        source.buffer = buffer;
        source.connect(gain).connect(magicContext.destination);
        source.start(Math.max(magicContext.currentTime, started + delay), offset + late);
        source.onended = () => { source.disconnect(); gain.disconnect(); };
        magicSources.push(source);
      });
    } catch (_) { /* Blocked audio leaves the preview usable. */ }
  }
  let muted = false;
  try { muted = localStorage.getItem('gruk-auction-muted') === 'true'; } catch (_) { /* Optional preference. */ }
  function stopVanishSound() {
    if (!vanishSound) return;
    vanishSound.pause();
    try { vanishSound.currentTime = 0; } catch (_) { /* Audio may not have loaded. */ }
  }
  function updateSoundControl() {
    if (!soundControl) return;
    soundControl.hidden = false;
    soundControl.setAttribute('aria-pressed', String(muted));
    soundControl.title = muted ? 'Enable sound' : 'Mute sound';
    soundControl.setAttribute('aria-label', soundControl.title);
    if (vanishSound) vanishSound.muted = muted;
    Object.values(dragonSounds).forEach(sound => { sound.muted = muted; });
    if (muted) { stopVanishSound(); stopMagicSound(); stopDragonSound(); }
  }
  if (vanishSound) {
    vanishSound.preload = 'auto';
    vanishSound.volume = .45;
  }
  updateSoundControl();
  soundControl?.addEventListener('click', () => {
    muted = !muted;
    try { localStorage.setItem('gruk-auction-muted', String(muted)); } catch (_) { /* Optional preference. */ }
    updateSoundControl();
  });
  window.addEventListener('storage', event => {
    if (event.key === 'gruk-auction-muted') {
      muted = event.newValue === 'true';
      updateSoundControl();
    }
  });
  window.addEventListener('pagehide', stopVanishSound);
  vanishControl?.addEventListener('click', () => {
    if (!room.classList.contains('is-ready') || itemArt?.dataset.itemSlug !== 'unobtainium') return;
    clearTimeout(timer);
    stopVanishSound();
    vanishPreview = !vanishPreview;
    reactionPending = vanishPreview;
    itemArt.classList.toggle('is-vanished', vanishPreview);
    // Keep the punchline until his actual waiting pose, not a separate timer.
    bubble.style.visibility = '';
    if (!vanishPreview) text.textContent = bubble.dataset.introduction;
    vanishControl.textContent = vanishPreview ? 'Restore item' : 'Preview disappearance';
    vanishStatus.textContent = vanishPreview
      ? 'Preview: Unobtainium vanished. No bid, charge or winnings were created.'
      : 'Visual preview only; no bid, charge or winnings.';
    phase = 0;
    if (vanishPreview) {
      if (vanishSound && !muted && !document.hidden) {
        try {
          // Start on the user gesture; the file's .60s impact matches the flash.
          // Instant disappearance skips the build-up and starts at that impact.
          vanishSound.currentTime = reducedMotion.matches ? .60 : 0;
          vanishSound.play().catch(() => {});
        } catch (_) { /* Missing/blocked audio never interrupts the visual preview. */ }
      }
      const react = () => {
        reactionPending = false;
        window.auctionGruk?.play('shocked');
        // If artwork is unavailable, keep the dialogue usable.
        if (room.querySelector('.gruk-motion')?.dataset.pose !== 'shocked') resumeVanishDialogue();
      };
      // The ore becomes invisible at .60s, with the flash and sound impact.
      // Keep his current line visible until then; reduced motion is immediate.
      if (reducedMotion.matches) react();
      else timer = setTimeout(react, 600);
    } else {
      window.auctionGruk?.play('waiting');
      if (!document.hidden) timer = setTimeout(advanceDialogue, 8500);
    }
    positionSpeech();
  });
  const sheepControl = room.querySelector('#preview-wabbajack');
  const sheepStatus = room.querySelector('#wabbajack-preview-status');
  const sheepArt = room.querySelector('.gruk-sheep');
  const sheepLines = sheepControl ? JSON.parse(sheepControl.dataset.lines).filter(line => line.cue === 'sold') : [];
  function resetTransformation(resume = true) {
    clearTimeout(timer);
    stopMagicSound();
    sheepPreview = false;
    room.classList.remove('is-staff-charged', 'is-staff-puff', 'is-gruk-sheep', 'is-sheep-speaking');
    window.auctionGruk?.play('waiting');
    bubble.style.visibility = '';
    text.textContent = bubble.dataset.introduction;
    phase = 0;
    sheepControl.textContent = 'Preview transformation';
    sheepStatus.textContent = 'Visual preview only; no sale, charge or winnings.';
    positionSpeech();
    if (resume && !document.hidden) timer = setTimeout(advanceDialogue, 8500);
  }
  function transformationPuff() {
    bubble.style.visibility = 'hidden';
    room.classList.remove('is-staff-puff', 'is-sheep-speaking');
    void room.offsetWidth;
    room.classList.add('is-staff-puff');
  }
  function becomeSheep() {
    room.classList.add('is-gruk-sheep');
    bubble.style.visibility = 'hidden';
    positionSpeech();
  }
  function sheepSays(index) {
    text.textContent = sheepLines[index].text;
    bubble.style.visibility = '';
    room.classList.remove('is-sheep-speaking');
    void sheepArt.offsetWidth;
    room.classList.add('is-sheep-speaking');
    positionSpeech();
  }
  if (sheepControl && sheepArt && sheepLines.length === 2) {
    Promise.all([...room.querySelectorAll('.gruk-sheep img, .staff-magic-sheet, .staff-blast-sheet'), itemArt.querySelector('.auction-item-art')].map(image => image.decode()))
      .then(() => { sheepControl.disabled = false; })
      .catch(() => { sheepStatus.textContent = 'Transformation artwork unavailable. Reload to try again.'; });
    sheepControl.addEventListener('click', () => {
      if (sheepPreview) { resetTransformation(); return; }
      if (!room.classList.contains('is-ready')) return;
      clearTimeout(timer);
      sheepPreview = true;
      playMagicSequence();
      window.auctionGruk?.play('waiting');
      sheepControl.textContent = 'Restore Gruk';
      sheepStatus.textContent = 'Preview transformation only; no sale, charge or winnings were created.';
      // Delays are between steps. This preview never calls settlement or bids.
      const steps = reducedMotion.matches ? [
        [0, becomeSheep], [700, () => sheepSays(0)],
        [1800, () => sheepSays(1)],
        [1900, () => { room.classList.remove('is-gruk-sheep', 'is-sheep-speaking'); bubble.style.visibility = 'hidden'; positionSpeech(); }],
        [460, resetTransformation]
      ] : [
        [0, () => room.classList.add('is-staff-charged')],
        [450, transformationPuff], [400, becomeSheep],
        [950, () => sheepSays(0)], [1800, () => sheepSays(1)],
        [1900, transformationPuff],
        [400, () => { room.classList.remove('is-gruk-sheep'); positionSpeech(); }],
        [850, resetTransformation]
      ];
      let step = 0;
      function next() {
        if (!sheepPreview || step >= steps.length) return;
        const [delay, action] = steps[step++];
        timer = setTimeout(() => { action(); next(); }, delay);
      }
      next();
    });
    reducedMotion.addEventListener('change', () => { if (sheepPreview) resetTransformation(); });
    window.addEventListener('pagehide', () => { if (sheepPreview) resetTransformation(false); });
  }
  function resetDragon(resume = true) {
    window.auctionAudience?.stopDuck();
    clearTimeout(timer);
    stopDragonSound();
    dragonPreview = false;
    room.classList.remove('is-wish-charged', 'is-wish-pulse', 'is-wish-dragon',
      'has-wish-juice', 'is-wish-juice-puff', 'is-wish-released', 'is-wish-scattered', 'is-wish-dissolving',
      'is-holding-juice', 'has-sipped-juice');
    clearOrbFlights();
    window.auctionGruk?.play('waiting');
    bubble.style.visibility = '';
    text.textContent = bubble.dataset.introduction;
    phase = 0;
    dragonControl.textContent = 'Preview dragon summon';
    dragonStatus.textContent = 'Visual preview only; no sale, charge or winnings.';
    positionSpeech();
    if (resume && !document.hidden) timer = setTimeout(advanceDialogue, 8500);
  }
  function clearOrbFlights() {
    orbFlights.splice(0).forEach(animation => animation.cancel());
    scatterLayer?.replaceChildren();
  }
  function scatterOrbs() {
    clearOrbFlights();
    if (!reducedMotion.matches) window.auctionAudience?.duck(2750);
    if (!reducedMotion.matches) {
      const stage = scene.getBoundingClientRect();
      const scale = stage.width / 1672;
      const frame = room.getBoundingClientRect();
      const angles = [2.7, -2.4, 1.9, -1.1, -.45, .65, .2];
      // Capture the seven current positions before hiding the orbiting set.
      // Clones use the same atlas crops, now outside their rotating parents.
      itemArt.querySelectorAll('.wish-orb').forEach((orb, index) => {
        const bounds = orb.getBoundingClientRect();
        const source = getComputedStyle(orb.querySelector('.wish-orb-art'));
        const flight = document.createElement('span');
        flight.className = 'wish-scatter-orb';
        // Rotated parent bounds are wider than the upright sphere; use its real diameter.
        const diameter = orb.offsetWidth * .7;
        const minX = Math.max(0, frame.left - stage.left) + 20 * scale;
        const maxX = Math.min(stage.width, frame.right - stage.left) - diameter - 20 * scale;
        const minY = stage.height * .14;
        const maxY = Math.min(stage.height * .91, frame.bottom - stage.top - diameter);
        let x = Math.max(minX, Math.min(maxX, bounds.left - stage.left + (bounds.width - diameter) / 2));
        let y = Math.max(minY, Math.min(maxY, bounds.top - stage.top + (bounds.height - diameter) / 2));
        flight.style.cssText = `left:0;top:0;width:${diameter}px`;
        const art = document.createElement('span');
        art.className = 'wish-orb-art';
        art.style.backgroundImage = source.backgroundImage;
        art.style.backgroundPosition = source.backgroundPosition;
        flight.append(art);
        scatterLayer.append(flight);
        // Precompute constant-speed wall rebounds. No frame loop or physics
        // dependency; the browser animates this bounded set of keyframes.
        const duration = 2500 + index * 30;
        let elapsed = 0;
        let vx = Math.cos(angles[index]) * 1.65 * scale;
        let vy = Math.sin(angles[index]) * 1.65 * scale;
        const at = () => ({transform: `translate(${x}px, ${y}px)`, opacity: 1, offset: elapsed / duration});
        const frames = [at()];
        while (elapsed < duration - 350) {
          const tx = ((vx > 0 ? maxX : minX) - x) / vx;
          const ty = ((vy > 0 ? maxY : minY) - y) / vy;
          const travel = Math.min(tx, ty, duration - 350 - elapsed);
          x += vx * travel; y += vy * travel; elapsed += travel;
          frames.push(at());
          if (elapsed >= duration - 350) break;
          const spark = document.createElement('i');
          spark.className = 'wish-impact';
          spark.style.cssText = `left:${x + diameter / 2 - 10}px;top:${y + diameter / 2 - 10}px`;
          scatterLayer.append(spark);
          orbFlights.push(spark.animate([
            {opacity: 0, transform: 'scale(.3)'},
            {opacity: .7, transform: 'scale(1)', offset: .15},
            {opacity: 0, transform: 'scale(1.8)'}
          ], {duration: 180, delay: elapsed, fill: 'both'}));
          if (tx <= ty) vx = -vx;
          if (ty <= tx) vy = -vy;
        }
        x += vx * 350; y += vy * 350; elapsed = duration;
        frames.push({...at(), opacity: 0});
        // Delayed, fading light copies follow the very same corners, making
        // short gold trails rather than straight lines cutting through walls.
        for (let tail = 8; tail >= 1; tail--) {
          const trail = document.createElement('span');
          trail.className = 'wish-scatter-trail';
          trail.style.cssText = `left:0;top:0;width:${diameter}px`;
          scatterLayer.insertBefore(trail, flight);
          const strength = .5 * (1 - tail / 9);
          const trailFrames = frames.map((f, i) => ({...f, opacity: i === 0 || i === frames.length - 1 ? 0 : strength}));
          orbFlights.push(trail.animate(trailFrames, {duration, delay: tail * 8, easing: 'linear', fill: 'both'}));
        }
        orbFlights.push(flight.animate(frames, {duration, easing: 'linear', fill: 'both'}));
      });
    }
    room.classList.add('is-wish-scattered');
  }
  function dragonSays(index) {
    text.textContent = dragonLines[index].text;
    bubble.style.visibility = '';
    positionSpeech();
  }
  if (dragonControl && dragonArt && juiceArt) {
    if (dragonLines.length !== 2) dragonStatus.textContent = 'Import the updated orb catalogue dialogue to enable this preview.';
    else Promise.all([dragonArt.decode(), ...[...room.querySelectorAll('.wish-juice img')].map(image => image.decode()), window.auctionGruk?.ready]).then(() => {
      if (!window.auctionGruk?.hasPose('juice-reach') || !window.auctionGruk?.hasPose('juice-drink')) throw new Error('Drinking artwork unavailable');
      dragonControl.disabled = false;
    })
      .catch(() => { dragonStatus.textContent = 'Summon artwork unavailable. Reload to try again.'; });
    dragonControl.addEventListener('click', () => {
      if (dragonPreview) { resetDragon(); return; }
      if (!room.classList.contains('is-ready') || document.hidden || dragonLines.length !== 2) return;
      clearTimeout(timer);
      dragonPreview = true;
      bubble.style.visibility = 'hidden';
      room.classList.add('is-wish-charged');
      dragonControl.textContent = 'Reset preview';
      dragonStatus.textContent = 'Dragon summon preview. No sale, charge or winnings were created.';
      playDragonSound('charge');
      // The preview ends with the juice present and orbs gone until reset.
      // These are local visuals only: no sale/bid endpoint or ownership writes.
      const steps = [
        [1000, () => { if (!reducedMotion.matches) room.classList.add('is-wish-pulse'); }],
        [1000, () => { room.classList.add('is-wish-dragon'); window.auctionGruk?.play('shocked'); playDragonSound('arrival'); }],
        [2000, () => {
          window.auctionGruk?.play('waiting');
          dragonSays(0);
        }],
        [2000, () => {
          bubble.style.visibility = 'hidden';
          room.classList.remove('is-wish-dragon', 'is-wish-pulse');
          if (!reducedMotion.matches) room.classList.add('is-wish-dissolving');
          room.classList.add('has-wish-juice', 'is-wish-juice-puff', 'is-wish-released');
          playDragonSound('puff');
        }],
        [500, () => { scatterOrbs(); playDragonSound('scatter'); }],
        [500, () => window.auctionGruk?.play('juice-reach')],
        [450, () => {
          room.classList.add('is-holding-juice');
          window.auctionGruk?.play('juice-drink');
        }],
        [1450, () => {
          room.classList.remove('is-wish-dissolving', 'is-wish-juice-puff');
          window.auctionGruk?.play('juice-reach');
        }],
        [100, () => {
          room.classList.add('has-sipped-juice');
          room.classList.remove('is-holding-juice');
        }],
        [250, () => {
          window.auctionGruk?.play('waiting');
          clearOrbFlights();
          stopDragonSound();
          room.classList.remove('is-wish-charged', 'is-wish-juice-puff', 'is-wish-released', 'is-wish-dissolving');
          dragonSays(1);
        }],
        [3000, () => {
          stopDragonSound();
          dragonStatus.textContent = 'Preview complete. Reset to restore the orbs and remove the drink. No sale, charge or winnings.';
        }]
      ];
      let step = 0;
      function next() {
        if (!dragonPreview || step >= steps.length) return;
        const [delay, action] = steps[step++];
        timer = setTimeout(() => { action(); next(); }, delay);
      }
      next();
    });
    reducedMotion.addEventListener('change', () => { if (dragonPreview) resetDragon(); });
    window.addEventListener('pagehide', () => { if (dragonPreview) resetDragon(false); });
  }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      if (dragonPreview) resetDragon(false);
      if (sheepPreview) resetTransformation(false);
      clearTimeout(timer); stopVanishSound();
      reactionPending = false;
      // The pose controller returns to waiting when the tab is hidden.
      resumeVanishDialogue();
    }
    else if (vanishPreview) return;
    else if (!introduced) introduce();
    else if (phase === 0 || replies.length) timer = setTimeout(advanceDialogue, 6500);
  });
  introduce();
})();
