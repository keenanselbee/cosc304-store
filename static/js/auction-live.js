(() => {
  'use strict';
  const configNode = document.querySelector('#auction-live-config');
  if (!configNode) return;
  const config = JSON.parse(configNode.textContent);
  const room = document.querySelector('#auction-room');
  const $ = selector => document.querySelector(selector);
  let state, lastReceived = 0, clockOffset = 0, pollTimer, heartbeatTimer;
  let polling = false, stopped = false, failures = 0, retryAt = 0, pendingBid = null;
  let presencePending = false;
  let lastPresenceState = 0;
  let currentLot = '', resultShown = '', rosterSignature = '', settingsLoaded = false;
  let connected = false, cueTimers = [], sound, pendingAdmin = null;
  let bidNotice = '', bidNoticeUntil = 0;
  let selectedOffer = null;
  let rejectedMinimum = null;
  let bidInput = null;
  let bidHold = null, bidHoldTimer;
  function stopBidHold() {
    clearTimeout(bidHoldTimer);
    bidHold = null;
  }
  let lastLargeBidReaction = -Infinity;
  let restoringResultCue = '';
  const vanishedLine = "Oh, so that's why it's called that. Keep your ears.";
  const orbFlights = [];
  const activeSounds = new Set();
  let magicContext, magicBuffers, magicSources = [], magicRun = 0;
  const seenCues = new Set();
  const announcedCues = new Set();
  let dialogue = null, introductionReady = false, pitchPending = false;
  let pendingEntrance = null;
  let deedPreloadTimer;
  const deedPreviews = new Map();
  const lotArtLoads = new Map();
  let lotArtRun = 0;
  const spokenLines = new Set();
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const adminControls = '[data-auction-action], .auction-live-admin form button, .auction-live-admin form input, .auction-live-admin form select';
  if (config.is_admin) {
    document.querySelectorAll(adminControls).forEach(button => { button.disabled = true; });
    const status = $('#auction-admin-status');
    if (status) status.textContent = 'Connecting to the auction room...';
  }
  let muted = false;
  try { muted = localStorage.getItem('gruk-auction-muted') === 'true'; } catch (_) { /* Optional preference. */ }
  // Duplicated tabs inherit sessionStorage. A fresh document ID prevents one
  // tab's departure from removing another tab's lease; reload leases expire.
  const tabId = crypto.randomUUID();
  let cueRun = 0;

  function message(selector, value) {
    const element = $(selector);
    if (element && element.textContent !== value) element.textContent = value;
    if (element && selector === '.hud-current') element.title = value;
  }
  function now() { return Date.now() + clockOffset; }
  function showBalance(balance) {
    const element = $('.hud-balance strong');
    if (!element) return;
    let value = element.querySelector('.hud-balance-value');
    if (!value) {
      value = document.createElement('span'); value.className = 'hud-balance-value';
      const ear = document.createElement('img'); ear.src = '/static/images/elf-ear-bloody.webp'; ear.alt = '';
      element.replaceChildren(value, ear); element.classList.add('hud-amount');
    }
    value.textContent = balance == null ? '-' : String(balance);
    element.setAttribute('aria-label', balance == null ? 'Balance unavailable' : `${balance} elf ears`);
  }
  function cancelCues(fadeAudio = false) {
    stopBidHold();
    cueRun++;
    window.auctionThrows?.clear();
    window.auctionAudio?.pause({fade: fadeAudio});
    window.auctionAudience?.stopCelebration();
    window.auctionRoomEffects?.clear();
    cueTimers.forEach(clearTimeout); cueTimers = [];
    stopItemSpeech();
    stopSounds(); clearOrbFlights();
  }
  function stopItemSpeech() {
    clearSpeech();
    const itemBubble = $('#auction-item-speech');
    if (itemBubble) itemBubble.hidden = true;
    $('.auction-item')?.classList.remove('is-speaking');
    window.auctionRonni?.reset();
  }
  function stopSounds() {
    for (const audio of activeSounds) audio.pause();
    activeSounds.clear(); sound = null;
    magicRun++;
    magicSources.forEach(source => { try { source.stop(); } catch (_) { /* Already ended. */ } });
    magicSources = [];
  }
  function clearOrbFlights() {
    orbFlights.splice(0).forEach(animation => animation.cancel());
    room?.querySelector('.wish-scatter-layer')?.replaceChildren();
  }
  function resetEffects() {
    window.auctionFinale?.clear();
    cancelCues();
    pendingEntrance = null;
    room?.classList.toggle('is-host-visible', Boolean(state?.round));
    introductionReady = false; pitchPending = false;
    room?.classList.remove('is-staff-charged', 'is-staff-puff', 'is-gruk-sheep', 'is-sheep-speaking',
      'is-wish-charged', 'is-wish-pulse', 'is-wish-dragon', 'has-wish-juice', 'is-wish-juice-puff',
      'is-wish-released', 'is-wish-scattered', 'is-wish-dissolving', 'is-holding-juice', 'has-sipped-juice');
    window.auctionGruk?.play('waiting');
    const bubble = $('#auction-speech');
    if (bubble) bubble.style.visibility = '';
  }
  function playSound(file) {
    if (muted || document.hidden || reduced.matches) return;
    sound = new Audio(`/static/audio/${file}`);
    sound.volume = file === 'wish-juice-puff.mp3' ? .35 : .45;
    if (file === 'wish-solar-scatter.mp3') sound.playbackRate = 2.8 / 2.75;
    activeSounds.add(sound);
    sound.addEventListener('ended', event => activeSounds.delete(event.currentTarget), {once: true});
    sound.play().catch(() => {});
  }
  function prepareMagicAudio() {
    if (muted || document.hidden || reduced.matches || !window.AudioContext ||
        !window.auctionAudio?.snapshot?.().unlocked) return;
    if (!magicContext) {
      magicContext = window.auctionAudio?.context() || new AudioContext();
      magicBuffers = Promise.all(['wabbajack-void-hiccup.mp3', 'wabbajack-void-return.mp3'].map(async file => {
        const response = await fetch(`/static/audio/${file}`);
        if (!response.ok) throw new Error('Magic sound unavailable');
        return magicContext.decodeAudioData(await response.arrayBuffer());
      })).catch(() => null);
    }
  }
  async function playMagicSequence() {
    if (muted || document.hidden || reduced.matches || !window.AudioContext) return;
    const run = magicRun;
    try {
      prepareMagicAudio();
      if (!magicContext) return;
      const started = magicContext.currentTime;
      const [, buffers] = await Promise.all([magicContext.resume(), magicBuffers]);
      if (!buffers || run !== magicRun || muted || document.hidden) return;
      // Authored preview timing, including each clip's internal impact offset.
      const cues = [[.4, 0], [5.78, 0]];
      buffers.forEach((buffer, index) => {
        const [delay, offset] = cues[index];
        const late = Math.max(0, magicContext.currentTime - started - delay);
        if (offset + late >= buffer.duration) return;
        const source = magicContext.createBufferSource();
        const gain = magicContext.createGain(); gain.gain.value = .65;
        source.buffer = buffer; source.connect(gain).connect(magicContext.destination);
        source.start(Math.max(magicContext.currentTime, started + delay), offset + late);
        source.onended = () => { source.disconnect(); gain.disconnect(); };
        magicSources.push(source);
      });
    } catch (_) { /* Blocked or missing audio leaves the authored visuals usable. */ }
  }
  function schedule(delay, fn) {
    cueTimers.push(setTimeout(() => { if (!document.hidden && !stopped) fn(); }, delay));
  }
  function showGrukSpeech(line) {
    if (!line) return;
    window.auctionMouth?.stop();
    $('#auction-item-speech')?.setAttribute('hidden', '');
    const bubble = $('#auction-speech');
    if (bubble) { bubble.hidden = false; bubble.style.visibility = ''; }
    message('.auction-speech-text', line);
    positionSpeech();
  }
  function emitCue(id, type, extra = {}) {
    if (!connected || document.hidden || stopped || announcedCues.has(id)) return;
    announcedCues.add(id);
    if (announcedCues.size > 200) announcedCues.delete(announcedCues.values().next().value);
    room.dispatchEvent(new CustomEvent('auction-cue', {bubbles: true, detail: {
      id, type, generation: state.generation, round_id: state.round?.id,
      item_slug: state.round?.item?.slug, muted, reduced_motion: reduced.matches, ...extra,
    }}));
  }
  function showItemSpeech(line, index = 0) {
    const item = state.round?.item, itemBubble = $('#auction-item-speech');
    if (!item || !line) return;
    if (!itemBubble || !item.speaker || item.speaker === 'Gruk') { showGrukSpeech(line); return; }
    itemBubble.dataset.itemSlug = item.slug;
    itemBubble.dataset.lines = JSON.stringify(item.lines || []);
    itemBubble.querySelector('.sr-only').textContent = `${item.speaker} says: `;
    message('.auction-item-speech-text', line);
    $('#auction-speech').hidden = true; itemBubble.hidden = false;
    if (item.slug === 'ronni-the-witch') {
      window.auctionRonni?.face(index % 2 === 0 ? 'front' : 'left', {automatic: true});
    }
    if (item.slug === 'necronomicon') {
      window.auctionMouth?.speak(window.auctionAudio?.timing(line) || {text: line, seconds: readingTime(line) / 1000});
    }
    positionSpeech();
  }
  function surpriseCrowd(id) {
    if (!connected || stopped || document.hidden || announcedCues.has(id)) return;
    window.auctionAudience?.startle(id);
    emitCue(id, 'crowd_surprise');
  }
  function clearSpeech() {
    if (dialogue?.scaresGruk) window.auctionGruk?.play('waiting');
    window.auctionMouth?.stop();
    window.auctionAudio?.stopVoice();
    $('#auction-speech')?.setAttribute('hidden', '');
    $('#auction-item-speech')?.setAttribute('hidden', '');
    $('#auction-curse-speech')?.setAttribute('hidden', '');
    $('.auction-item')?.classList.remove('is-speaking');
    dialogue = null;
  }
  function readingTime(line) {
    return Math.max(Math.min(6000, Math.max(4000, 1000 + line.trim().split(/\s+/).length * 300)),
      config.voice_durations?.[line] || 0, window.auctionAudio?.duration(line) || 0);
  }
  // One owner for the bubble. Authored gag beats may interrupt; optional lines
  // must wait, expire before closing, and never accumulate in a stale queue.
  function speak(line, {id = line, item = false, index = 0, priority = 3, force = true, spell = null, speaker = null, voiceWindow = null} = {}) {
    if (!line || document.hidden || room.classList.contains('is-result')) return false;
    if (spokenLines.has(id) || (!force && dialogue && now() < dialogue.until && priority <= dialogue.priority)) return false;
    if (dialogue?.scaresGruk) window.auctionGruk?.play('waiting');
    spokenLines.add(id);
    const duration = readingTime(line);
    dialogue = {id, priority, until: now() + duration};
    if (spell) {
      $('#auction-speech').hidden = true; $('#auction-item-speech').hidden = true;
      const bubble = $('#auction-curse-speech');
      const anchor = window.auctionAudience?.anchorFor(spell.origin_id);
      bubble.dataset.origin = spell.origin_id || '';
      bubble.dataset.caster = anchor ? 'audience' : 'gruk';
      bubble.classList.toggle('auction-item-speech', Boolean(anchor));
      bubble.querySelector('.sr-only').textContent = anchor ? 'The Necronomicon speaks through the bidder: ' : 'The Necronomicon speaks through Gruk: ';
      bubble.hidden = false;
      bubble.dataset.word = line === 'BREAK.' ? 'break' : 'unmake';
      bubble.querySelector('p').textContent = line === 'BREAK.' ? 'BREAK.' : 'BREAK.\nUNMAKE.';
      positionSpeech();
      if (!anchor) window.auctionGruk?.play('shocked');
    } else if (item) showItemSpeech(line, index); else showGrukSpeech(line);
    emitCue(`${state.generation}:${state.round.id}:speech:${id}`, 'dialogue', {
      text: line, speaker: speaker || (item ? state.round.item.speaker || 'Gruk' : 'Gruk'), duration_ms: duration,
      voice_window_ms: voiceWindow,
    });
    if (item && state.round?.item.slug === 'necronomicon' && soldLines(state.round.item).some(entry => entry.text === line)) {
      const closingSpeech = dialogue;
      const voiceSeconds = window.auctionAudio?.timing(line)?.seconds;
      schedule((voiceSeconds ? voiceSeconds * 1000 : duration) / 2, () => {
        if (dialogue !== closingSpeech || document.hidden || now() >= dialogue.until) return;
        dialogue.scaresGruk = true;
        window.auctionGruk?.play('scared-hold');
      });
    }
    return true;
  }
  function planItemSpeech() {
    const round = state.round;
    if (!round || stopped || document.hidden || !connected || failures || Date.now() - lastReceived > 4000) return;
    const visible = room.classList.contains('is-ready') && !room.classList.contains('is-result') && !room.classList.contains('is-item-loading') &&
      Number(getComputedStyle(room.querySelector('.room-scene')).opacity) === 1;
    room.classList.toggle('is-dialogue-ready', visible);
    if (dialogue && now() >= dialogue.until) clearSpeech();
    if (!['introduction', 'bidding'].includes(state.phase)) return;
    // The entrance and black fade must finish before reading time begins.
    if (!visible) return;
    if (introductionReady) {
      speak(round.item.introduction || round.item.name, {id: 'introduction', force: false});
      introductionReady = false;
    }
    if (dialogue || state.phase !== 'bidding' || now() >= round.bid_deadline) return;
    // A short introduction can end while the entrance animation is still
    // finishing. Its callback must get the first line before the sales pitch.
    if (pitchPending && !spokenLines.has('introduction')) return;
    if (pitchPending) {
      pitchPending = false;
      speak(round.item.sales_pitch, {id: 'sales-pitch', priority: 2, force: false});
      return;
    }
    // Shared turns keep selection and timing independent of bid extensions.
    const cue = round.dialogue;
    if (!cue || now() < cue.starts_at || now() >= cue.ends_at ||
        now() + readingTime(cue.text) > round.bid_deadline) return;
    const spoke = speak(cue.text, {id: `shared:${cue.id}`, item: cue.speaker !== 'Gruk',
      index: cue.line_index, priority: cue.kind === 'reply' ? 2 : 1, force: false});
    if (spoke && round.item.slug === 'necronomicon' && cue.speaker !== 'Gruk' && !spokenLines.has('book-surprise')) {
      spokenLines.add('book-surprise');
      surpriseCrowd(`${state.generation}:${round.id}:book-surprise`);
    }
  }
  function positionSpeech() {
    if (!room || !state) return;
    const scene = room.querySelector('.room-scene');
    const bubble = room.querySelector('#auction-speech');
    const itemBubble = room.querySelector('#auction-item-speech');
    const itemArt = room.querySelector('.auction-item');
    const itemMouth = {'ronni-the-witch': {x: -.013, y: .235}, 'necronomicon': {x: .05, y: .64}}[state.round?.item?.slug];
    if (!bubble || !scene) return;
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
    positionCurseSpeech(frame, scale, mouthX, mouthY, beamClearance);
  }
  function positionCurseSpeech(frame, scale, mouthX, mouthY, beamClearance) {
    const bubble = $('#auction-curse-speech');
    if (!bubble || bubble.hidden) return;
    const anchor = bubble.dataset.caster === 'audience'
      ? window.auctionAudience?.anchorFor(bubble.dataset.origin) : null;
    if (!anchor) {
      bubble.style.width = `${Math.max(160, Math.min(260, mouthX - 50))}px`;
      bubble.style.left = `${Math.max(12, mouthX - bubble.offsetWidth - 38)}px`;
      bubble.style.top = `${Math.max(beamClearance, mouthY - bubble.offsetHeight - 28)}px`;
      return;
    }
    // The bubble and anchor now share the room frame. Keep the short book tail
    // beside the head instead of covering the nameplate or its curse rune.
    const x = anchor.x - frame.left, y = anchor.y - frame.top;
    const gap = Math.max(20, 32 * scale);
    const rightSpace = frame.width - x - gap - 12, leftSpace = x - gap - 12;
    const right = rightSpace >= 240 || rightSpace >= leftSpace;
    bubble.dataset.tail = right ? 'left' : 'right';
    bubble.style.width = `${Math.max(160, Math.min(240, right ? rightSpace : leftSpace))}px`;
    bubble.style.left = `${Math.max(12, Math.min(frame.width - bubble.offsetWidth - 12,
      right ? x + gap : x - gap - bubble.offsetWidth))}px`;
    bubble.style.top = `${Math.max(12, Math.min(frame.height - bubble.offsetHeight - 12,
      y - bubble.offsetHeight - 12 * scale))}px`;
  }
  function presentResultCue(result) {
    const cue = result.cue_id || `${state.generation}:${result.round_id}`;
    const slug = result.item?.slug || state.round?.item?.slug;
    const restoreSettled = () => {
      if (result.outcome === 'vanished' && (state.phase === 'results' || now() >= (result.post_sale_at || result.settled_at + 3000) + 600)) {
        $('.auction-item')?.classList.add('is-vanished', 'has-vanished', 'is-vanish-restored');
        window.auctionAudience?.confuseWinner(result.winner_id);
      }
      if (result.outcome === 'sold' && slug === 'seven-wish-orbs') {
        room.classList.add('has-wish-juice', 'has-sipped-juice', 'is-wish-scattered');
        if (now() >= (result.post_sale_at || result.settled_at + 3000) + 4000) window.auctionAudience?.annoyWinner(result.winner_id);
      }
      if (reduced.matches && state.phase === 'celebration' && result.post_sale_at &&
          now() >= result.post_sale_at + (result.outcome === 'vanished' ? 2100 : 0)) {
        const item = result.item || state.round.item;
        const closing = soldLines(item).at(-1);
        speak(result.outcome === 'vanished' ? vanishedLine
          : closing?.text || 'Sold. Good purchase. No refunds.', {id: 'sold', item: Boolean(closing), priority: 4});
      }
    };
    if (seenCues.has(cue)) {
      if (!connected || reduced.matches || state.phase === 'results') restoringResultCue = cue;
      if (restoringResultCue === cue) restoreSettled();
      return;
    }
    seenCues.add(cue);
    if (seenCues.size > 200) seenCues.delete(seenCues.values().next().value);
    if (state.phase === 'celebration') emitCue(cue, 'settled_result', {outcome: result.outcome});
    clearSpeech();
    if (result.finale_ends_at && connected && state.phase === 'celebration' && now() < result.post_sale_at) {
      speak(soldLines(result.item || state.round.item).at(-1)?.text || 'Sold! No refunds.', {id: 'prism-sold', priority: 5});
    }
    if (result.outcome === 'unsold') {
      window.auctionGruk?.play('waiting');
      const line = (result.item || state.round.item).unsold_comment, run = cueRun;
      if (line && connected && !document.hidden && state.phase === 'celebration') {
        // Finish the local unclaimed sound; the server reserves poll slack too.
        schedule(Math.max(2000, result.unsold_comment_at - now()), () => {
          if (run !== cueRun || !connected || state.phase !== 'celebration' ||
              state.round?.id !== result.round_id || now() + result.unsold_comment_ms > state.deadline) return;
          speak(line, {id: 'unsold', priority: 4});
        });
      }
      return;
    }
    // Reconnect and reduced motion restore the settled appearance, without
    // replaying old speech, sound, or a partially elapsed celebration.
    if (!connected || document.hidden || reduced.matches || state.phase !== 'celebration') {
      restoringResultCue = cue;
      restoreSettled();
      return;
    }
    const run = cueRun;
    const afterSale = () => {
      if (run !== cueRun || stopped || !connected || document.hidden || reduced.matches ||
          state.phase !== 'celebration' || state.round?.id !== result.round_id) return;
      // The financial result is already committed. Item reactions get their own
      // cue only after Gruk has ducked, peeked, and returned to his waiting pose.
      window.auctionAudience?.stopCelebration();
      if (result.finale_ends_at) return; // The absolute server-timed finale owns its item sequence.
      if (result.outcome === 'vanished') {
        $('.auction-item')?.classList.add('is-vanished');
        playSound('unobtainium-vanish.mp3');
        // The ore becomes invisible 600ms into its effect. Keep the apparent
        // winner until that beat, then let the reaction follow the disappearance.
        schedule(600, () => {
          if (run !== cueRun) return;
          $('.auction-item')?.classList.add('has-vanished');
          window.auctionAudience?.confuseWinner(result.winner_id);
          window.auctionGruk?.play('shocked');
          emitCue(`${cue}:post-sale`, 'post_sale', {outcome: result.outcome});
          surpriseCrowd(`${cue}:disappearance-surprise`);
          // Let the disappearance register while Gruk holds his shocked pose.
          schedule(1500, () => {
            if (run !== cueRun || !connected || state.phase !== 'celebration' ||
                state.round?.id !== result.round_id) return;
            window.auctionGruk?.play('waiting');
            speak(vanishedLine, {priority: 4});
          });
        });
        return;
      }
      emitCue(`${cue}:post-sale`, 'post_sale', {outcome: result.outcome});
      if (slug === 'wabbajack') {
        playStaffCelebration(result.item || state.round.item);
      } else if (slug === 'seven-wish-orbs') {
        playDragonCelebration(result.item || state.round.item, result.winner_id);
      } else {
        const item = result.item || state.round.item;
        const closing = soldLines(item)[0];
        speak(closing?.text || 'Sold. Good purchase. No refunds.', {id: 'sold', item: Boolean(closing), priority: 4});
      }
    };
    const completed = () => schedule(Math.max(0, (result.post_sale_at || 0) - now()), afterSale);
    const impact = () => {
      if (run !== cueRun || stopped || !connected || document.hidden || reduced.matches ||
          state.phase !== 'celebration' || state.round?.id !== result.round_id) return;
      emitCue(`${cue}:desk-impact`, 'desk_impact');
      window.auctionAudience?.celebrate(result.cue_id || result.round_id,
        result.post_sale_at || result.settled_at + 3000, now());
      emitCue(`${cue}:impact`, 'sale_impact', {duration_ms: Math.max(0, (result.post_sale_at || result.settled_at + 3000) - now())});
      // The local 3s pose has 2450ms left at its desk impact, even after a late poll.
      // Keep flights within that pose and the shared result deadline.
      window.auctionThrows?.play(result.crowd_throws || [], cue,
        Math.min(2450, state.deadline - now()));
    };
    // The controller cancels completion when interrupted by reset/visibility.
    // Missing optional pose artwork still observes the shared sale interval.
    if (window.auctionGruk?.play('sold', undefined, completed, impact) !== true) schedule(3000, completed);
  }
  function artworkReady(selector) {
    const images = [...room.querySelectorAll(selector)];
    return images.length && images.every(image => image.complete && image.naturalWidth);
  }
  function soldLines(item) {
    return (item.lines || []).filter(line => line.cue === 'sold');
  }
  function playStaffCelebration(item) {
    const lines = soldLines(item), bubble = $('#auction-speech');
    if (lines.length !== 2 || !artworkReady('.gruk-sheep img, .staff-magic-sheet, .staff-blast-sheet')) {
      speak(lines.map(line => line.text).join(' ')); return;
    }
    playMagicSequence(); window.auctionGruk?.play('waiting');
    const puff = () => {
      bubble.style.visibility = 'hidden';
      room.classList.remove('is-staff-puff', 'is-sheep-speaking');
      void room.offsetWidth; room.classList.add('is-staff-puff');
    };
    const sheepSays = index => {
      speak(lines[index].text, {speaker: 'Sheep Gruk'}); bubble.style.visibility = '';
      room.classList.remove('is-sheep-speaking');
      void room.offsetWidth; room.classList.add('is-sheep-speaking');
    };
    // Absolute times are the cumulative delays in the approved preview.
    room.classList.add('is-staff-charged');
    schedule(450, puff);
    schedule(850, () => { room.classList.add('is-gruk-sheep'); bubble.style.visibility = 'hidden'; });
    schedule(1800, () => sheepSays(0));
    schedule(3600, () => sheepSays(1));
    schedule(5500, puff);
    schedule(5900, () => room.classList.remove('is-gruk-sheep'));
    schedule(6750, resetEffects);
  }
  function playDragonCelebration(item, winnerId) {
    const lines = soldLines(item), bubble = $('#auction-speech');
    if (lines.length !== 2 || !artworkReady('.wish-dragon-art, .wish-juice img') ||
        !window.auctionGruk?.hasPose('juice-reach') || !window.auctionGruk?.hasPose('juice-drink')) {
      room.classList.add('has-wish-juice', 'has-sipped-juice', 'is-wish-scattered');
      speak(lines.map(line => line.text).join(' ')); return;
    }
    bubble.style.visibility = 'hidden'; room.classList.add('is-wish-charged'); playSound('wish-charge.mp3');
    schedule(1000, () => room.classList.add('is-wish-pulse'));
    schedule(2000, () => {
      room.classList.add('is-wish-dragon'); window.auctionGruk?.play('shocked'); window.auctionAudio?.effect('elderArrival');
      surpriseCrowd(`${state.generation}:${state.round.id}:dragon-surprise`);
    });
    schedule(4000, () => {
      window.auctionGruk?.play('waiting'); speak(lines[0].text); bubble.style.visibility = '';
      window.auctionAudience?.annoyWinner(winnerId, Math.max(0, state.deadline - now()));
    });
    schedule(6000, () => {
      bubble.style.visibility = 'hidden'; room.classList.remove('is-wish-dragon', 'is-wish-pulse');
      room.classList.add('is-wish-dissolving', 'has-wish-juice', 'is-wish-juice-puff', 'is-wish-released'); playSound('wish-juice-puff.mp3');
    });
    schedule(6500, () => { scatterOrbs(); playSound('wish-solar-scatter.mp3'); });
    schedule(7000, () => window.auctionGruk?.play('juice-reach'));
    schedule(7450, () => { room.classList.add('is-holding-juice'); window.auctionGruk?.play('juice-drink'); });
    schedule(8900, () => { room.classList.remove('is-wish-dissolving', 'is-wish-juice-puff'); window.auctionGruk?.play('juice-reach'); });
    // Keep the prepared 100ms handoff between reach and glass-on-desk artwork.
    schedule(9000, () => { room.classList.add('has-sipped-juice'); room.classList.remove('is-holding-juice'); });
    schedule(9250, () => {
      window.auctionGruk?.play('waiting'); clearOrbFlights(); stopSounds();
      room.classList.remove('is-wish-charged', 'is-wish-juice-puff', 'is-wish-released', 'is-wish-dissolving');
      speak(lines[1].text); bubble.style.visibility = '';
      // Point toward the winner when the delivery promise begins, after the sip reaction.
      // A host win (or departed winner with no seat) keeps the neutral pose.
      const side = window.auctionAudience?.sideFor(winnerId);
      if (side) {
        schedule(1000, () => window.auctionGruk?.play('point', side));
        schedule(readingTime(lines[1].text), () => window.auctionGruk?.play('waiting'));
      }
    });
    schedule(12250, stopSounds);
  }
  function scatterOrbs() {
    const scene = room.querySelector('.room-scene');
    const itemArt = room.querySelector('.auction-item');
    const scatterLayer = room.querySelector('.wish-scatter-layer');
    if (!itemArt || !scatterLayer) return;
    clearOrbFlights();
    if (!reduced.matches) {
      window.auctionAudience?.duck(2750);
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
  async function request(url, body, keepalive = false) {
    const abort = new AbortController();
    const timeout = setTimeout(() => abort.abort(), 8000);
    let response, data;
    try {
      response = await fetch(url, {
      method: body ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store', keepalive,
      signal: abort.signal,
      headers: body ? {'Content-Type': 'application/json', 'X-CSRF-Token': config.csrf} : {},
      ...(body ? {body: JSON.stringify(body)} : {}),
      });
      try { data = await response.json(); } catch (_) { throw new Error('Connection interrupted. Reconnecting...'); }
    } finally { clearTimeout(timeout); }
    if (!response.ok) {
      const delay = Number(response.headers.get('Retry-After') || data.retry_after || 0);
      if (delay) retryAt = Date.now() + Math.min(60000, delay * 1000);
      if (data.state) acceptState(data.state);
      if (response.status === 401 || response.status === 403 && data.code === 'identity_changed') stopIdentity();
      const error = new Error(data.error || 'The request could not be completed.');
      // A throttled retry says nothing about an earlier uncertain submission.
      // Keep its request identity until the action endpoint returns a receipt.
      error.definite = response.status < 500 && response.status !== 429;
      error.code = data.code; error.minimum = data.minimum; throw error;
    }
    return data;
  }
  function stopIdentity() {
    bidInput?.stop();
    clearDeedPreviews();
    window.auctionAudio?.stop();
    window.auctionLoot?.stop();
    stopped = true; pendingBid = null; pendingAdmin = null; state = null;
    clearTimeout(pollTimer); clearTimeout(heartbeatTimer); cancelCues();
    showBalance(null);
    window.auctionPatron?.clear();
    message('.hud-secondary button span', '');
    for (const selector of ['#auction-winnings-list', '#auction-result-download', '#auction-grant-download', '#auction-result-copy', '#auction-result-next', '#auction-admin-queue', '#auction-settings-current', '#auction-adjustment-preview']) {
      $(selector)?.replaceChildren();
    }
    document.querySelectorAll('dialog[id^="auction-"][open]').forEach(dialog => dialog.close());
    message('#auction-result-title', 'Round result');
    document.querySelectorAll('.auction-live-admin form').forEach(form => form.reset());
    document.querySelectorAll('.hud-secondary button, .hud-bid-step, #auction-retry-control, .auction-live-admin input, .auction-live-admin select, .auction-live-admin button, [data-auction-action]').forEach(control => { control.disabled = true; });
    message('#auction-admin-status', 'Your signed-in account changed. Reload the page to continue.');
    message('#auction-live-status', 'Your signed-in account changed. Reload the page to continue.');
    if ($('.hud-bid')) $('.hud-bid').disabled = true;
  }
  function acceptState(next) {
    if (!next || stopped) return false;
    if (next.me?.id !== config.actor_id) { stopIdentity(); return false; }
    if (state && (next.generation < state.generation || next.generation === state.generation && next.revision < state.revision)) return false;
    if (room && window.auctionVisit?.expired(next)) {
      stopped = true; clearTimeout(pollTimer); clearTimeout(heartbeatTimer);
      document.documentElement.classList.add('is-finale-leaving');
      clearDeedPreviews(true); resetEffects(); window.auctionAudio?.pause();
      window.auctionVisit.close(next.completed_finale.cue_id, next.completed_finale.spell);
      return false;
    }
    window.auctionLoot?.restore(next.result);
    const previous = state;
    if (previous && (previous.generation !== next.generation || previous.round?.id !== next.round?.id || next.phase !== 'bidding')) bidInput?.stop();
    state = next; lastReceived = Date.now(); clockOffset = next.server_time - Date.now(); failures = 0;
    state.effective_next_slug = window.auctionLineup?.update(state)?.next ?? state.next_item_slug;
    if (previous && previous.generation !== next.generation) { clearDeedPreviews(true); resetEffects(); currentLot = ''; resultShown = ''; }
    if (room) render(previous);
    window.auctionThrows?.syncClutter(next, !connected);
    // If the room advanced before a popup could open, still announce the saved
    // win after leaving its result phase. Normal popup closures deduplicate it.
    if (previous?.result && previous.result.round_id !== next.result?.round_id) {
      window.auctionLoot?.notify(previous.result);
    }
    if (!connected && next.round?.dialogue) spokenLines.add(`shared:${next.round.dialogue.id}`);
    connected = true;
    if (config.is_admin && !pendingAdmin) {
      document.querySelectorAll(adminControls).forEach(button => { button.disabled = false; });
      updateAdjustmentPreview();
      if (!previous) message('#auction-admin-status', '');
    }
    renderAdmin();
    return true;
  }
  function loadLotImage(source, priority) {
    let entry = lotArtLoads.get(source);
    // A failed lookahead must not poison the current lot's only attempt.
    if (entry?.failed && priority === 'high') { lotArtLoads.delete(source); entry = null; }
    if (!entry) {
      const image = new Image(); image.fetchPriority = priority; image.src = source;
      entry = {image, failed: false};
      entry.ready = image.decode().then(() => true, () => { entry.failed = true; return false; });
      lotArtLoads.set(source, entry);
    } else if (priority === 'high') {
      entry.image.fetchPriority = 'high';
    }
    return entry.ready;
  }
  function preloadLotArt(template, priority = 'auto') {
    if (!template) return Promise.resolve(true);
    // Only table artwork: do not fetch every item's effect/audio assets at once.
    const sources = [template.dataset.itemImage,
      ...Array.from(template.content.querySelectorAll('.auction-item-head'), image => image.getAttribute('src'))].filter(Boolean);
    return Promise.all(sources.map(source => loadLotImage(source, priority))).then(results => results.every(Boolean));
  }
  let upcomingArtRun = 0;
  async function warmLotEffects(template, run, upcoming = upcomingArtRun) {
    if (!template) return;
    const sources = [...new Set(Array.from(template.content.querySelectorAll('img'), image => image.getAttribute('src')).filter(Boolean))];
    // Only one nearby lot, two optional image decodes at a time. A changed
    // round or hidden tab stops scheduling the rest; current art gates reveal.
    for (let i = 0; i < sources.length; i += 2) {
      if (run !== lotArtRun || upcoming !== upcomingArtRun || document.hidden) return;
      await Promise.all(sources.slice(i, i + 2).map(source => loadLotImage(source, 'low')));
    }
  }
  function prepareLotArt(template) {
    const run = ++lotArtRun;
    room.classList.remove('is-item-unavailable');
    window.auctionRoom?.holdLot();
    // Extend an existing results blackout, but never interrupt a room that is
    // already fading in or visible just because another state response arrives.
    if (room.classList.contains('is-result') || room.classList.contains('is-awaiting-lot')) room.classList.add('is-item-blackout');
    room.classList.add('is-item-loading');
    const reveal = (ready, message = 'Preparing item artwork…') => {
      if (run !== lotArtRun) return;
      room.classList.remove('is-item-loading', 'is-item-blackout');
      if (ready) room.classList.remove('is-item-unavailable');
      else {
        room.classList.add('is-item-unavailable');
        const status = $('#auction-art-status');
        if (status) status.textContent = message;
      }
      window.auctionAudience?.layout();
      window.auctionRoom?.lotReady();
    };
    // A slow image gets a bounded hold, then an honest placeholder rather than
    // exposing an undecoded item. Bidding/server deadlines remain authoritative.
    const timeout = setTimeout(() => reveal(false), 8000);
    const current = preloadLotArt(template, 'high');
    const mounted = Array.from($('#auction-stage').querySelectorAll('.auction-item-art, .auction-item-head'), image => {
      image.fetchPriority = 'high';
      return image.decode().then(() => true, () => false);
    });
    Promise.all([current, ...mounted]).then(results => {
      clearTimeout(timeout); reveal(results.every(Boolean), 'Item artwork unavailable.');
    });
    current.then(ready => { if (ready) prepareUpcomingArt(template, run); });
  }
  async function prepareUpcomingArt(template, run) {
    const upcoming = ++upcomingArtRun;
    if (run !== lotArtRun || document.hidden || template?.id === 'auction-lot-astral-prism') return;
    // Queue changes can arrive while the current item is still decoding. Keep
    // their lookahead behind the same current-art gate as ordinary transitions.
    if (!await preloadLotArt(template, 'high') || run !== lotArtRun ||
        upcoming !== upcomingArtRun || document.hidden) return;
    const templates = Array.from(document.querySelectorAll('template[id^="auction-lot-"]'));
    // The final Prism ends the run; do not warm the opening lot during its finale.
    const nextSlug = state.effective_next_slug ?? state.next_item_slug;
    const next = nextSlug ? templates.find(node => node.id === `auction-lot-${nextSlug}`)
      : templates[templates.indexOf(template) + 1];
    window.auctionAudio?.prepareLot(next?.id?.replace('auction-lot-', '') || '');
    if (next?.id === 'auction-lot-wabbajack') prepareMagicAudio();
    await preloadLotArt(next, 'low');
    if (run === lotArtRun && upcoming === upcomingArtRun && !document.hidden) warmLotEffects(next, run, upcoming);
  }
  function render(previous) {
    const round = state.round;
    const item = round?.item || state.upcoming_item;
    if (item && previous?.round?.id === round?.id &&
        (previous?.settings?.demo_mode !== state.settings.demo_mode || previous?.effective_next_slug !== state.effective_next_slug || previous?.next_item_slug !== state.next_item_slug)) {
      prepareUpcomingArt(document.getElementById('auction-lot-' + item.slug), lotArtRun);
    }
    if (item?.slug === 'wabbajack') prepareMagicAudio();
    // SQL retires the old round in one tick and creates the next in another.
    // Keep that no-round handoff behind the existing intermission blackout.
    // Pausing, disabling auto-start or an empty room must still reveal waiting.
    const awaitingLot = !round && !state.paused && state.settings.auto_start &&
      ['waiting', 'gathering', 'waking'].includes(state.phase) &&
      state.roster.some(person => person.present && person.kind !== 'npc') &&
      previous?.generation === state.generation &&
      (previous.phase === 'results' || room.classList.contains('is-awaiting-lot'));
    if (awaitingLot) room.classList.add('is-awaiting-lot');
    if (state.phase !== previous?.phase && (state.phase === 'results' || previous?.phase === 'results')) {
      room.classList.remove('is-dialogue-ready');
    }
    if (!round) room.classList.remove('is-host-visible');
    const key = round ? `${state.generation}:${round.id}` : `${state.generation}:waiting:${item?.slug || ''}`;
    if (key !== currentLot) {
      resetEffects(); currentLot = key; selectedOffer = null; restoringResultCue = '';
      spokenLines.clear(); lastLargeBidReaction = -Infinity; introductionReady = false; pitchPending = false;
      // SQL supplies the gathering preview too; never guess a default lot here.
      const template = item ? document.getElementById(`auction-lot-${item.slug}`) : null;
      $('#auction-stage').replaceChildren(...(template ? [template.content.cloneNode(true)] : []));
      window.auctionRonni?.mount();
      $('#auction-stage').querySelectorAll('img').forEach(image => image.addEventListener('error', () => image.hidden = true, {once: true}));
      prepareLotArt(template);
      if (round) {
        const itemBubble = $('#auction-item-speech');
        if (itemBubble) {
          itemBubble.dataset.itemSlug = round.item.slug;
          itemBubble.dataset.lines = JSON.stringify(round.item.lines || []);
          itemBubble.querySelector('.sr-only').textContent = `${round.item.speaker || 'Gruk'} says: `;
        }
        message('.hud-item-group strong', round.item.name);
        message('.hud-item-group small', `${round.item.kind || 'Item'} on the block`);
        const introduce = () => {
          if (!stopped && !document.hidden && state.round?.id === round.id && ['introduction', 'bidding'].includes(state.phase)) {
            introductionReady = true;
            planItemSpeech();
          }
        };
        const introStart = state.deadline - round.settings.intro_seconds * 1000;
        const entering = connected && state.phase === 'introduction' && now() - introStart < 1500;
        pitchPending = state.phase === 'introduction';
        if (entering) {
          room.classList.remove('is-host-visible');
          pendingEntrance = {roundId: round.id, introduce};
        } else {
          introductionReady = state.phase === 'introduction';
          if (connected) window.auctionGruk?.play('presenting');
        }
        if (connected && state.phase === 'introduction') {
          emitCue(`${state.generation}:${round.id}:introduction`, 'introduction');
        }
        if (round.item.slug === 'necronomicon') {
          const mouth = $('.necronomicon-mouth');
          mouth?.addEventListener('load', () => $('.auction-item')?.classList.add('has-speaking-art'), {once: true});
          if (mouth?.complete && mouth.naturalWidth) $('.auction-item').classList.add('has-speaking-art');
        }
      } else {
        message('.hud-item-group strong', item?.name || 'Auction');
        message('.hud-item-group small', item ? 'Up next' : 'Waiting for bidders');
      }
      if ($('#auction-result').open && !$('#auction-result').lootAward) $('#auction-result').close();
    }
    const leader = round?.leader;
    const result = round?.result || state.result;
    planDeedPreview(result);
    const roster = (state.roster || []).map(person => ({...person,
      latest_bid: [...(state.bids || [])].reverse().find(bid => bid.actor_id === person.id && bid.round_id === round?.id)?.amount}));
    window.auctionAudience?.update(roster, leader?.id, state.me.id, result,
      state.phase === 'celebration' ? state.deadline : null, now(), state.appearance_seed || '');
    window.auctionAudio?.update(state);
    const accepted = [...(state.bids || [])].reverse().find(bid => bid.round_id === round?.id);
    const previousAccepted = [...(previous?.bids || [])].reverse().find(bid => bid.round_id === round?.id);
    // Several accepted offers may arrive in one poll, including A -> B -> A.
    // Cue the newest receipt once even if the displayed leader did not change.
    if (connected && previous?.generation === state.generation && previous?.round?.id === round?.id &&
        leader?.id && accepted && accepted.id !== previousAccepted?.id && state.phase === 'bidding') {
      window.auctionAudience?.bounce(leader.id);
      // Compare adjacent receipts, not the previous poll's leader: several bids
      // can arrive together. Never turn a series of ordinary raises into a gasp.
      const roundBids = (state.bids || []).filter(bid => bid.round_id === round.id);
      emitCue(`${state.generation}:${round.id}:bid:${accepted.id}`, 'accepted_bid', {
        bid_id: accepted.id, actor_id: accepted.actor_id, amount: accepted.amount,
        previous_amount: roundBids.at(-2)?.amount ?? null});
      if (window.AuctionBidPlan.largeRaise(roundBids.at(-2), accepted, lastLargeBidReaction)) {
        lastLargeBidReaction = accepted.time;
        surpriseCrowd(`${state.generation}:${round.id}:large-bid:${accepted.id}`);
      }
    }
    message('.hud-current', leader ? `Highest bid: ${round.amount} ears · ${leader.name}` : `Opening bid: ${round?.opening || state.settings.opening} ears`);
    showBalance(state.me.balance);
    if (state.phase !== previous?.phase && ['settlement_pending', 'results'].includes(state.phase)) cancelCues(true);
    if (result) presentResultCue(result);
    const finale = Boolean(result?.finale_ends_at);
    window.auctionFinale?.setMuted(muted);
    window.auctionFinale?.update(state, {now, speak});
    room.classList.toggle('is-result', state.phase === 'results' && !finale);
    // prepareLotArt transfers this hold to is-item-blackout before it is removed.
    room.classList.toggle('is-awaiting-lot', Boolean(awaitingLot));
    // A first visitor can receive waiting before their presence starts gathering.
    // Do not fade in an empty table during that handoff. A paused/host room still
    // opens normally, and the room gate ignores this after its first reveal.
    window.auctionRoom?.waitForInitialLot(!config.is_admin && !item && !state.paused &&
      state.settings.auto_start && ['waiting', 'gathering', 'sleeping', 'waking'].includes(state.phase));
    window.auctionRoom?.phaseChanged();
    if (state.phase === 'results' && result && !finale) showResult(result);
    else if ($('#auction-result').open && !$('#auction-result').lootAward) $('#auction-result').close();
    planItemSpeech(); positionSpeech();
    renderJuice(); renderBidders(); renderBid(); renderClock();
    window.auctionPatron?.update(state, now, showBalance, emitCue);
  }
  function renderJuice() {
    let prop = room.querySelector('.auction-live-juice');
    if (!state.juice?.available || state.round?.item?.slug === 'seven-wish-orbs') {
      prop?.remove();
      return;
    }
    const level = String(state.juice.level);
    if (prop?.dataset.level === level) return;
    const files = ['gruk-orange-juice.webp', 'gruk-orange-juice-75.webp', 'gruk-orange-juice-50.webp', 'gruk-orange-juice-25.webp'];
    if (!prop) {
      prop = document.createElement('div'); prop.className = 'wish-juice auction-live-juice';
      const image = document.createElement('img'); image.alt = '';
      image.addEventListener('error', () => prop.hidden = true);
      prop.append(image); $('.room-scene').append(prop);
    }
    prop.dataset.level = level; prop.hidden = false;
    prop.querySelector('img').src = `/static/images/auction/items/${files[state.juice.level] || files[0]}`;
  }
  function renderClock() {
    if (!room || !state) return;
    // Reveal possession just after the winner, without waiting for another poll
    // or moving either of the server-timed spell words.
    if (!document.hidden) window.auctionAudience?.updateCurse(state.round?.result || state.result, now());
    if (pendingEntrance && !document.hidden && connected && !failures && Date.now() - lastReceived < 4000 &&
        room.classList.contains('is-ready') && !room.classList.contains('is-result') && !room.classList.contains('is-item-loading') &&
        Number(getComputedStyle(room.querySelector('.room-scene')).opacity) === 1) {
      const entrance = pendingEntrance; pendingEntrance = null;
      if (state.round?.id === entrance.roundId) {
        room.classList.add('is-host-visible');
        // Wait for the reveal so the jump is visible. Short admin timings may
        // already have opened bidding; restore the pose without a late jump.
        if (state.phase !== 'introduction' || window.auctionGruk?.play('entrance', undefined, entrance.introduce) !== true) {
          window.auctionGruk?.play('waiting'); entrance.introduce();
        }
      }
    }
    const seconds = state.deadline ? Math.max(0, Math.ceil((state.deadline - now()) / 1000)) : null;
    message('.hud-timer strong', seconds === null ? '-' : `${seconds}s`);
    message('#auction-result-next', $('#auction-result').lootAward
      ? ''
      : seconds === null ? 'Waiting for the host' : `Next item in ${seconds}s`);
    const resultPopup = $('#auction-result');
    if (resultPopup.open && !resultPopup.lootAward && state.phase === 'results' &&
        state.deadline && now() >= state.deadline) {
      resultPopup.preserveNoticeOnClose = true;
      resultPopup.close();
    }
    if (state.phase === 'bidding' && now() >= state.round?.bid_deadline) stopItemSpeech();
    if (failures || Date.now() - lastReceived > 4000) { stopItemSpeech(); window.auctionAudio?.pause(); }
    planItemSpeech();
    renderBid();
  }
  function renderBid() {
    const button = $('.hud-bid');
    if (!button || !state || stopped) return;
    const round = state.round;
    let minimum = round?.leader ? Number(round.amount) + Number(round.increment) : Number(round?.opening || state.settings.opening);
    if (rejectedMinimum && rejectedMinimum.round === round?.id && rejectedMinimum.generation === state.generation)
      minimum = Math.max(minimum, rejectedMinimum.amount);
    const amount = selectedOffer ?? minimum;
    let label = `Bid ${amount} ears`, hint = 'Hold to bid again when outbid.', disabled = false;
    if (pendingBid) { label = pendingBid.uncertain ? 'Checking bid...' : 'Sending...'; hint = `Checking your ${pendingBid.amount}-ear offer`; disabled = true; }
    else if (!connected || Date.now() - lastReceived > 4000 || failures) { label = 'Reconnecting...'; hint = 'Bidding resumes when connected.'; disabled = true; }
    else if (state.available === false) { label = 'Auction recovering'; hint = 'Waiting for the auction server.'; disabled = true; }
    else if (Date.now() < retryAt) { label = `Wait ${Math.ceil((retryAt - Date.now()) / 1000)}s`; hint = 'Please wait before bidding again.'; disabled = true; }
    else if (!state.me.eligible) { label = 'Bidding unavailable'; hint = 'The host has disabled bidding for your account.'; disabled = true; }
    else if (state.phase !== 'bidding' || !round || now() >= (round.bid_deadline || state.deadline)) { label = state.paused ? 'Auction paused' : 'Bidding closed'; hint = state.phase === 'settlement_pending' ? 'Confirming the result...' : 'Waiting for the next bidding round'; disabled = true; }
    else if (round.leader?.id === state.me.id) { label = "You're leading"; hint = `Your bid: ${round.amount} ears`; disabled = true; }
    else if (bidInput?.remaining()) disabled = true;
    const canAdjust = !disabled;
    if (canAdjust && amount < minimum) { hint = `Minimum now ${minimum} ears. Press + to raise your offer.`; disabled = true; }
    else if (canAdjust && (amount > Number(state.me.balance) || amount > 1000000)) { hint = `Offer too high. Your balance: ${state.me.balance} ears.`; disabled = true; }
    for (const step of document.querySelectorAll('.hud-bid-step')) {
      const next = amount + Number(step.dataset.bidStep);
      step.disabled = !canAdjust || (next < amount ? next < minimum : next > Math.min(Number(state.me.balance), 1000000));
      if (step.disabled && bidHold === step) stopBidHold();
    }
    if (!disabled && Date.now() < bidNoticeUntil) hint = bidNotice;
    button.disabled = disabled; button.textContent = label; button.dataset.amount = amount;
    message('#bid-status', hint);
    const phases = {waiting: 'Waiting for the host', gathering: 'Gathering bidders', waking: 'Auction resuming', introduction: 'Introducing the next item', bidding: 'Bidding is open', settlement_pending: 'Confirming settlement. Bidding is closed.', celebration: 'Round settled', results: 'Round result', sleeping: 'Auction sleeping'};
    const locallyClosed = state.phase === 'bidding' && now() >= (round?.bid_deadline || state.deadline);
    const biddingStatus = round?.bid_deadline === round?.hard_deadline
      ? 'Final cutoff - no further extensions'
      : round?.bid_deadline > round?.bid_started_at + round?.settings.bid_seconds * 1000
        ? 'Bidding extended - time to respond' : phases.bidding;
    message('#auction-live-status', failures || Date.now() - lastReceived > 4000 ? 'Connection interrupted. Reconnecting...' : locallyClosed ? 'Bidding closed. Confirming the result...' : state.phase === 'bidding' ? biddingStatus : phases[state.phase] || state.phase);
  }
  async function sendBid() {
    if (!pendingBid || stopped || pendingBid.inFlight) return;
    const saved = pendingBid;
    saved.inFlight = true;
    try {
      const response = await request(config.action_url, saved.payload);
      if (pendingBid !== saved) return;
      if (response.state) acceptState(response.state);
      pendingBid = null; selectedOffer = null;
      bidNotice = 'Your offer was accepted.'; bidNoticeUntil = Date.now() + 3000;
    } catch (error) {
      if (pendingBid !== saved || stopped) return;
      if (error.definite && error.code === 'too_low' && Number.isInteger(error.minimum) &&
          state?.generation === saved.payload.generation && state.round?.id === saved.payload.round_id) {
        rejectedMinimum = {amount:error.minimum, round:state.round.id, generation:state.generation};
        selectedOffer = null;
      }
      if (error.definite) { pendingBid = null; bidNotice = error.message; bidNoticeUntil = Date.now() + 5000; }
      else {
        bidInput?.stop(); saved.uncertain = true;
        message('#bid-status', 'Connection interrupted. Confirming your last offer.');
      }
    } finally {
      saved.inFlight = false;
    }
    renderBid();
  }
  async function poll() {
    clearTimeout(pollTimer);
    if (stopped || document.hidden || polling) return;
    if (Date.now() < retryAt) { pollTimer = setTimeout(poll, retryAt - Date.now()); return; }
    // A successful heartbeat already delivered and rendered a complete state.
    // Keep the ordinary one-second freshness cadence without immediately reading
    // the same room again. Never delay reconnection or an uncertain bid retry.
    const freshnessWait = 1000 - (Date.now() - lastPresenceState);
    if (connected && !failures && !pendingBid?.uncertain && freshnessWait > 0) {
      pollTimer = setTimeout(poll, freshnessWait); return;
    }
    polling = true;
    try {
      acceptState(await request(config.state_url));
      if (pendingBid?.uncertain && Date.now() >= retryAt) await sendBid();
    } catch (error) { failures++; connected = false; stopItemSpeech(); message(room ? '#auction-live-status' : '#auction-admin-status', error.message); renderBid(); }
    finally {
      polling = false;
      if (!stopped && !document.hidden && room) pollTimer = setTimeout(poll, Math.max(retryAt - Date.now(), failures ? Math.min(10000, 1000 * 2 ** Math.min(failures, 4)) : 1000) + Math.random() * 150);
    }
  }
  async function presence(visible, keepalive = false) {
    clearTimeout(heartbeatTimer);
    if (stopped || !room || visible && document.hidden) return;
    // Keep trying after an unsuccessful first poll. One in-flight renewal owns
    // the next timer, including when a tab is hidden and shown during a request.
    if (visible && presencePending) return;
    if (!state) {
      if (visible) heartbeatTimer = setTimeout(() => presence(true), 1000);
      return;
    }
    if (visible && Date.now() < retryAt) { heartbeatTimer = setTimeout(() => presence(true), retryAt - Date.now()); return; }
    if (visible) presencePending = true;
    try {
      const next = await request(config.presence_url, {tab_id: tabId, visible, generation: state.generation, finale_seen: window.auctionVisit?.finaleId ?? null}, keepalive);
      if (visible && acceptState(next.state || next)) lastPresenceState = Date.now();
    }
    catch (_) { /* Lease expiry covers lost departure notifications. */ }
    finally { if (visible) presencePending = false; }
    if (visible && !stopped && !document.hidden) heartbeatTimer = setTimeout(() => presence(true), 5000);
  }
  function renderBidders() {
    const signature = JSON.stringify(state.roster);
    if (signature === rosterSignature) return;
    rosterSignature = signature;
    const list = $('#auction-bidders-list'); list.replaceChildren();
    for (const person of state.roster || []) {
      const row = document.createElement('li');
      row.textContent = `${person.name}${person.id === state.me.id ? ' (you)' : ''} · ${person.kind === 'npc' ? 'NPC' : person.kind === 'admin' ? 'Host' : 'Customer'} · ${person.present ? 'present' : 'away'}${person.leading ? ' · leading' : ''}`;
      list.append(row);
    }
  }
  function safeDownload(value) {
    if (!value) return null;
    try { const url = new URL(value, location.href); return url.origin === location.origin && /^https?:$/.test(url.protocol) ? url.href : null; } catch (_) { return null; }
  }
  function appendDownload(parent, url, label) {
    const href = safeDownload(url); if (!href) return;
    const link = document.createElement('a'); link.href = href; link.textContent = label; parent.append(link);
    return link;
  }
  function discardDeedPreview(key, job) {
    clearTimeout(job.timeout);
    job.controller?.abort();
    job.image.onload = job.image.onerror = null;
    job.image.removeAttribute('src');
    deedPreviews.delete(key);
  }
  function clearDeedPreviews(detachedOnly = false) {
    clearTimeout(deedPreloadTimer);
    for (const [key, job] of deedPreviews) {
      if (!detachedOnly || !job.image.isConnected) discardDeedPreview(key, job);
    }
  }
  function awardBase(result) {
    return result.award_id != null ? `${config.awards_url}/${result.award_id}` : `${config.winnings_url}/${result.round_id}`;
  }
  function prepareDeedPreview(result) {
    if (stopped || !state || result.outcome !== 'sold' || !result.deed_id || result.winner_id !== state.me.id) return null;
    const key = `${state.me.id}:${state.generation}:${result.deed_id}`;
    if (deedPreviews.has(key)) return deedPreviews.get(key);
    // At most the next result and an administrator's gift, held only in this page.
    if (deedPreviews.size >= 2) {
      const disposable = [...deedPreviews].find(([, job]) => !job.image.isConnected);
      if (!disposable) return null; // Never erase an open award to preload another.
      const [oldKey, oldJob] = disposable;
      discardDeedPreview(oldKey, oldJob);
    }
    const image = new Image(1024, 1536);
    image.className = 'auction-award-preview'; image.hidden = true;
    image.alt = `${result.item.name} deed for ${result.winner_name}.`;
    const job = {image, ready: false, failed: false, update: () => {}};
    deedPreviews.set(key, job);
    const fail = () => {
      if (deedPreviews.get(key) !== job) return;
      clearTimeout(job.timeout); job.failed = true; image.hidden = true; job.update();
    };
    image.onerror = fail;
    image.onload = async () => {
      try { await image.decode(); } catch (_) { fail(); return; }
      if (deedPreviews.get(key) !== job || job.failed) return;
      clearTimeout(job.timeout); job.ready = true; image.hidden = false; job.update();
    };
    job.controller = new AbortController();
    window.GrukDeeds.image(`${awardBase(result)}/deed.webp`, job.controller).then(url => {
      if (deedPreviews.get(key) !== job || job.controller.signal.aborted) return;
      job.timeout = setTimeout(() => { image.removeAttribute('src'); fail(); }, 10000);
      image.src = url;
    }).catch(fail);
    return job;
  }
  function planDeedPreview(result) {
    clearTimeout(deedPreloadTimer);
    if (stopped || document.hidden || state.phase !== 'celebration' || !state.deadline ||
        result?.outcome !== 'sold' || !result.deed_id || result.winner_id !== state.me.id) return;
    const generation = state.generation, roundId = result.round_id;
    deedPreloadTimer = setTimeout(() => {
      if (!stopped && connected && !document.hidden && state.generation === generation &&
          state.round?.id === roundId && state.phase === 'celebration') prepareDeedPreview(result);
    }, Math.max(0, state.deadline - now() - 1000));
  }
  function showAward(target, result) {
    target.replaceChildren();
    const base = awardBase(result);
    if (!result.deed_id) {
      const preview = document.createElement('img'); preview.className = 'auction-item-preview';
      preview.alt = result.item.name; preview.src = `${base}/image`;
      preview.onerror = () => { preview.hidden = true; };
      target.append(preview); return;
    }
    const actions = document.createElement('div'); actions.className = 'auction-deed-actions'; target.append(actions);
    const download = appendDownload(actions, `${base}/deed.png?download=1`, 'Download PNG');
    if (download) download.className = 'auction-deed-download';
    const text = appendDownload(actions, `${base}/deed`, 'Open full deed');
    if (text) { text.className = 'auction-deed-text'; text.target = '_blank'; text.rel = 'noopener'; }
    const status = document.createElement('p'); status.textContent = 'Gruk is signing your deed...'; status.setAttribute('role', 'status');
    const job = prepareDeedPreview(result);
    if (!job) return;
    job.update = () => {
      if (job.ready) status.remove();
      else if (job.failed) status.textContent = 'The preview could not load. Your award is saved; open the full deed or retry the download.';
    };
    // Move the already-decoded image itself: assigning the URL to another image
    // could issue a second render request because these private responses are no-store.
    target.append(status, job.image); job.update();
  }
  async function winnings(target) {
    target.textContent = 'Loading your winnings...';
    try {
      const data = await request(config.winnings_url);
      if (stopped) return;
      message('.hud-secondary button span', String((data.winnings || []).filter(win => win.outcome === 'sold').length));
      target.replaceChildren();
      const entries = data.winnings || [];
      for (const win of entries) {
        const row = document.createElement('div'); row.className = 'auction-win-row';
        const copy = document.createElement('div'); copy.className = 'auction-win-copy';
        const name = document.createElement('strong'); name.textContent = win.item.name;
        const price = document.createElement('span'); price.className = 'auction-win-price';
        price.textContent = win.outcome === 'vanished' ? 'It got away - no ears spent' : win.source === 'admin_grant' ? 'Host gift, no charge' : `Paid ${win.charge} ears`;
        copy.append(name, price); row.append(copy);
        if (win.outcome === 'sold') {
          const deed = win.deed_url && appendDownload(row, win.deed_url, 'View deed');
          if (deed) deed.className = 'auction-win-deed';
        }
        target.append(row);
      }
      if (!entries.length) target.textContent = 'No winnings yet.';
    } catch (error) { target.textContent = error.message; }
  }
  function showResult(result) {
    if (window.auctionPatron?.replacesResult(state, now())) return;
    const ownAward = result.winner_id === state.me.id && result.outcome === 'sold';
    if (!ownAward && state.deadline && now() >= state.deadline) return;
    const key = `${state.generation}:${result.round_id}`;
    if (resultShown === key) return;
    if ([...document.querySelectorAll('dialog[open]')].length) return;
    resultShown = key;
    const own = result.winner_id === state.me.id;
    const item = result.item || state.round.item;
    message('#auction-result-title', result.outcome === 'unsold' ? 'No bids - item unsold' : result.outcome === 'vanished' ? 'It got away.' : own ? `You won ${item.name}!` : `${result.winner_name} won ${item.name}`);
    const copy = $('#auction-result-copy');
    copy.replaceChildren();
    if (result.outcome === 'sold') {
      const amount = document.createElement('span'); amount.className = 'auction-result-amount';
      amount.textContent = String(result.charge);
      const ear = document.createElement('img'); ear.className = 'ear-icon';
      ear.src = '/static/images/elf-ear-bloody.webp'; ear.alt = 'elf ears';
      amount.append(' ', ear);
      copy.append(own ? 'You paid ' : 'Sold for: ', amount);
    } else copy.textContent = result.outcome === 'vanished'
      ? 'Unobtainium vanished before delivery. No ears were spent.' : 'No charge or collectible.';
    const art = $('#auction-result-art'); art.hidden = !item.image || own && result.outcome === 'sold';
    if (item.image) art.src = document.getElementById(`auction-lot-${item.slug}`)?.dataset.itemImage || `/static/${item.image}`;
    art.onerror = () => { art.hidden = true; };
    $('#auction-result-download').replaceChildren();
    if (own && result.outcome === 'sold') {
      showAward($('#auction-result-download'), result);
      winnings($('#auction-winnings-list'));
    }
    $('#auction-result').lootAward = own && result.outcome === 'sold' ? result : null;
    $('#auction-result-return').hidden = !ownAward;
    $('#auction-result').showModal();
    $('#auction-result-title').focus({preventScroll: true});
    if (own && result.outcome === 'sold') emitCue(`${key}:received`, 'item_received', {popup: '#auction-result'});
    else if (result.outcome === 'sold') emitCue(`${key}:other-winner`, 'item_other_winner', {popup: '#auction-result'});
    else if (['unsold', 'vanished'].includes(result.outcome)) emitCue(`${key}:unsold`, 'item_unsold', {popup: '#auction-result'});
  }
  function renderAdmin() {
    if (!config.is_admin || !state) return;
    const demoToggle = $('#auction-demo-mode');
    if (demoToggle) {
      demoToggle.checked = Boolean(state.settings.demo_mode);
      demoToggle.disabled = !state.can_change_demo;
      message('#auction-demo-status', 'Short rounds with simulated classmates. Ends after Astral Prism.' +
        (state.demo_jump_pending ? ' The current round finishes first.' : ''));
    }
    message('#auction-finale-status', state.admin?.finale_queued ? 'Astral Prism queued for the next round.' : 'Finale is not queued.');
    message('#auction-next-item-status', state.admin?.next_item ? `Next: ${state.admin.next_item.name}`
      : state.admin?.can_queue_item === false ? 'Finale already underway.' : 'Following the current lineup.');
    const queueButton = $('#auction-item-form button');
    if (queueButton) queueButton.disabled = Boolean(pendingAdmin) || state.admin?.can_queue_item === false;
    const form = $('#auction-settings-form');
    if (form && !settingsLoaded) {
      for (const [key, value] of Object.entries(state.settings)) {
        const input = form.elements.namedItem(key); if (!input) continue;
        if (input.type === 'checkbox') input.checked = value; else input.value = value;
      }
      form.dataset.revision = state.settings_revision; settingsLoaded = true;
    }
    function describeSettings(settings) {
      return `${settings.opening} opening / +${settings.increment} ears · ${settings.bid_seconds}s, ${settings.bid_max_seconds}s max / ${settings.bid_extension_seconds}s reply · NPCs ${settings.difficulty}, funding ${settings.npc_round_funding ? 'on' : 'off'}`;
    }
    const current = describeSettings(state.round?.settings || state.next_settings || state.settings);
    const next = describeSettings(state.next_settings || state.settings);
    const karr = state.round?.karr_budget ? `\nKarr: ${state.round.karr_counters}/${state.round.karr_budget} special counters used, up to ${state.round.karr_ceiling} ears.` : '';
    const npcCount = state.roster.filter(person => person.kind === 'npc' && person.eligible).length;
    const humanCount = state.roster.filter(person => person.kind !== 'npc' && person.present).length;
    const interestName = state.round?.npc_interest === 'highest' ? 'Grail frenzy' : `${state.round?.npc_interest} interest`;
    const interest = state.round?.npc_interest ? `\nItem: ${interestName} / up to ${state.round.npc_ceiling} ears / ${state.round.npc_budget} opportunities. NPC rivals: ${humanCount > 0 && npcCount > humanCount && state.round.npc_budget > 1 ? 'on' : 'off'}. ${state.round.npc_policy}.` : '';
    message('#auction-settings-current', `Current: ${current}${current !== next ? `\nNext: ${next}` : ''}${interest}${karr}`);
    const queue = $('#auction-admin-queue');
    if (queue) {
      queue.replaceChildren();
      const entries = state.admin?.pending_actions || [];
      if (!entries.length) { const empty = document.createElement('p'); empty.textContent = 'No queued actions.'; queue.append(empty); }
      for (const entry of entries) {
        const row = document.createElement('p');
        const labels = {reset_room: 'Room reset', adjust_balances: 'Balance adjustment'};
        const count = entry.recipient_count ?? entry.recipients?.length;
        row.textContent = `${labels[entry.action] || 'Host control'}: ${entry.status}${count != null && entry.action === 'adjust_balances' ? ` · ${count} recipients` : ''}${entry.error ? ` · ${entry.error}` : ''}`; queue.append(row);
      }
    }
    const select = $('#auction-restrict-form select');
    if (select) {
      const chosen = select.value;
      select.replaceChildren();
      for (const person of state.roster || []) if (person.kind === 'customer') {
        const option = document.createElement('option'); option.value = person.id; option.textContent = person.name; select.append(option);
      }
      if ([...select.options].some(option => option.value === chosen)) select.value = chosen;
    }
    updateAdjustmentPreview();
  }
  function updateAdjustmentPreview() {
    const form = $('#auction-balances-form'); if (!form || !state) return;
    const granting = form.elements.mode.value === 'grant';
    form.elements.amount.closest('label').hidden = !granting;
    form.elements.amount.disabled = !granting || Boolean(pendingAdmin);
    const scope = form.elements.scope.value;
    const recipients = (state.roster || []).filter(person => person.kind === 'admin' ? form.elements.include_admin.checked : scope === 'all' || scope === 'customers' && person.kind === 'customer' || scope === 'npcs' && person.kind === 'npc');
    const preview = state.admin?.balance_preview?.[scope + (form.elements.include_admin.checked ? '_admin' : '')];
    form.dataset.recipientToken = preview?.token || '';
    message('#auction-adjustment-preview', `${preview?.count ?? recipients.length} existing participants, including offline. Future arrivals excluded.`);
  }
  async function adminAction(action, fields = {}, retry = false) {
    if (!state || stopped || pendingAdmin && !retry) return;
    const payload = retry ? pendingAdmin : {action, request_id: crypto.randomUUID(), generation: state.generation, ...fields};
    pendingAdmin = payload;
    document.querySelectorAll(adminControls).forEach(button => { button.disabled = true; });
    const retryButton = $('#auction-retry-control');
    if (retryButton) retryButton.hidden = true;
    message('#auction-admin-status', 'Sending control...');
    try {
      const response = await request(config.action_url, payload);
      if (response.state) acceptState(response.state);
      if (stopped) return;
      if (action === 'settings') { settingsLoaded = false; renderAdmin(); }
      if (response.award) {
        message('#auction-grant-title', `${response.award.item.name} is yours!`);
        showAward($('#auction-grant-download'), response.award);
        winnings($('#auction-winnings-list'));
        document.querySelectorAll('dialog[id^="auction-"][open]').forEach(dialog => dialog.close());
        $('#auction-grant-result').lootAward = response.award;
        $('#auction-grant-result').showModal();
        emitCue(`${state.generation}:grant:${response.award.award_id ?? response.award.round_id}:received`, 'item_received', {popup: '#auction-grant-result'});
      }
      const notice = response.error || (action === 'reset_room' ? 'Auction reset queued.' : 'Done.');
      message('#auction-admin-status', notice);
      setTimeout(() => {
        if (!pendingAdmin && $('#auction-admin-status')?.textContent === notice) message('#auction-admin-status', '');
      }, 3000);
      pendingAdmin = null;
    } catch (error) {
      if (error.definite) {
        pendingAdmin = null;
        if (error.code === 'stale_settings') { settingsLoaded = false; renderAdmin(); }
      }
      const controlError = error.definite ? error.message : 'Connection interrupted. Retry this same control to confirm its outcome.';
      message('#auction-admin-status', controlError);
      if (action === 'select_item') message('#auction-next-item-status', controlError);
      if (!error.definite && !stopped) {
        let button = retryButton;
        if (!button) {
          button = document.createElement('button'); button.id = 'auction-retry-control'; button.type = 'button'; button.textContent = 'Retry last control';
          button.addEventListener('click', () => adminAction(pendingAdmin.action, {}, true));
          $('#auction-admin-status').after(button);
        }
        button.hidden = false;
      }
    }
    if (!pendingAdmin && state && !stopped) document.querySelectorAll(adminControls).forEach(button => { button.disabled = false; });
    updateAdjustmentPreview();
    renderAdmin();
  }
  document.querySelectorAll('[data-auction-action]').forEach(button => button.addEventListener('click', async () => {
    if (!state || !room) await poll();
    if (button.dataset.auctionAction === 'reset_room' && !confirm('Restart the auction lineup after the current result? Balances and winnings will be preserved.')) return;
    adminAction(button.dataset.auctionAction);
  }));
  $('#auction-settings-form')?.addEventListener('submit', event => {
    event.preventDefault(); const form = event.currentTarget, settings = {};
    for (const input of form.elements) if (input.name) settings[input.name] = input.type === 'checkbox' ? input.checked : input.type === 'number' ? Number(input.value) : input.value;
    adminAction('settings', {settings, settings_revision: Number(form.dataset.revision)});
  });
  $('#auction-demo-mode')?.addEventListener('change', event => {
    adminAction('settings', {settings: {demo_mode: event.currentTarget.checked}, settings_revision: state.settings_revision});
  });
  $('#auction-item-form')?.addEventListener('submit', event => { event.preventDefault(); adminAction('select_item', {slug: event.currentTarget.elements.slug.value}); });
  $('#auction-grant-form')?.addEventListener('submit', event => { event.preventDefault(); adminAction('grant_item', {slug: event.currentTarget.elements.slug.value}); });
  $('#auction-balances-form')?.addEventListener('change', updateAdjustmentPreview);
  $('#auction-balances-form')?.addEventListener('submit', event => {
    event.preventDefault(); const form = event.currentTarget;
    if (!confirm(`${$('#auction-adjustment-preview').textContent}\n${form.elements.mode.selectedOptions[0].textContent}. ${form.elements.mode.value === 'grant' ? `${form.elements.amount.value} ears per recipient.` : ''}\nConfirm this one-time adjustment?`)) return;
    adminAction('adjust_balances', {mode: form.elements.mode.value, scope: form.elements.scope.value, include_admin: form.elements.include_admin.checked, amount: Number(form.elements.amount.value), reason: form.elements.reason.value, recipient_token: form.dataset.recipientToken});
  });
  $('#auction-restrict-form')?.addEventListener('submit', event => { event.preventDefault(); const form = event.currentTarget; adminAction('restrict', {actor_id: form.elements.actor_id.value, restricted: form.elements.restricted.checked}); });
  if (!room) { poll(); return; }
  const speechLayout = new ResizeObserver(positionSpeech);
  speechLayout.observe(room);
  for (const selector of ['#auction-speech', '#auction-item-speech', '#auction-curse-speech']) if ($(selector)) speechLayout.observe($(selector));
  const bidButton = $('.hud-bid');
  bidInput = window.auctionBidInput.create({context: () => {
    if (stopped || document.hidden || failures || !connected || Date.now() - lastReceived > 4000 ||
        Date.now() < retryAt || state?.phase !== 'bidding' || state.available === false || state.paused ||
        !state.me.eligible || now() >= state.round?.bid_deadline) return null;
    return `${state.me.id}:${state.generation}:${state.round.id}`;
  }, submit: () => {
    renderBid();
    if (bidButton.disabled || pendingBid) return false;
    const amount = Number($('.hud-bid').dataset.amount);
    pendingBid = {amount, payload: {action: 'bid', request_id: crypto.randomUUID(), generation: state.generation,
      finale_seen: window.auctionVisit?.finaleId ?? null, round_id: state.round.id, amount}};
    renderBid(); void sendBid(); return true;
  }});
  bidButton.addEventListener('pointerdown', event => {
    if (event.button !== 0 || !event.isPrimary || bidButton.disabled) return;
    event.preventDefault(); bidButton.focus({preventScroll:true}); bidInput.press();
  });
  // Mouse clicks were handled on press; assistive/synthetic clicks remain one offer.
  bidButton.addEventListener('click', event => { if (!event.detail) bidInput.attempt(); });
  bidButton.addEventListener('keydown', event => {
    if (![' ', 'Enter'].includes(event.key)) return;
    event.preventDefault(); if (!event.repeat && !bidButton.disabled) bidInput.press();
  });
  document.addEventListener('keyup', event => { if ([' ', 'Enter'].includes(event.key)) { event.preventDefault(); bidInput.stop(); } }, true);
  document.addEventListener('keydown', event => { if (['Tab', 'Escape'].includes(event.key)) bidInput.stop(); }, true);
  document.addEventListener('pointerup', () => bidInput.stop(), true);
  document.addEventListener('pointercancel', () => bidInput.stop(), true);
  document.addEventListener('pointermove', event => {
    const box = bidButton.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) bidInput.stop();
  }, true);
  window.addEventListener('blur', () => bidInput.stop());
  document.addEventListener('visibilitychange', () => { if (document.hidden) bidInput.stop(); });
  window.addEventListener('pagehide', () => bidInput.stop());
  for (const step of document.querySelectorAll('.hud-bid-step')) {
    let pointerClick = false;
    function adjust() {
      renderBid();
      if (step.disabled) { stopBidHold(); return; }
      selectedOffer = Number($('.hud-bid').dataset.amount) + Number(step.dataset.bidStep);
      bidNoticeUntil = 0;
      renderBid();
    }
    function repeat() {
      if (bidHold !== step) return;
      adjust();
      if (bidHold === step) bidHoldTimer = setTimeout(repeat, 100);
    }
    step.addEventListener('pointerdown', event => {
      if (event.button !== 0 || !event.isPrimary || step.disabled) return;
      stopBidHold(); pointerClick = true; bidHold = step;
      step.setPointerCapture(event.pointerId);
      adjust();
      if (bidHold === step) bidHoldTimer = setTimeout(repeat, 400);
    });
    step.addEventListener('pointermove', event => {
      if (bidHold !== step) return;
      const bounds = step.getBoundingClientRect();
      if (event.clientX < bounds.left || event.clientX > bounds.right ||
          event.clientY < bounds.top || event.clientY > bounds.bottom) stopBidHold();
    });
    step.addEventListener('lostpointercapture', stopBidHold);
    step.addEventListener('contextmenu', event => event.preventDefault());
    step.addEventListener('click', event => {
      if (event.detail && pointerClick) { pointerClick = false; return; }
      pointerClick = false; adjust();
    });
  }
  document.addEventListener('pointerup', stopBidHold, true);
  document.addEventListener('pointercancel', stopBidHold, true);
  window.addEventListener('blur', stopBidHold);
  const secondary = [...document.querySelectorAll('.hud-secondary button')];
  secondary.forEach(button => { button.disabled = false; });
  message('.hud-secondary button span', '');
  secondary[0]?.addEventListener('click', () => { $('#auction-winnings').showModal(); winnings($('#auction-winnings-list')); });
  secondary[1]?.addEventListener('click', () => $('#auction-bidders').showModal());
  for (const popup of document.querySelectorAll('#auction-result, #auction-grant-result')) {
    popup.addEventListener('close', () => {
      for (const [key, job] of deedPreviews) if (popup.contains(job.image)) discardDeedPreview(key, job);
      if (!popup.preserveNoticeOnClose) window.auctionAudio?.stopNotice();
      popup.preserveNoticeOnClose = false;
      const award = popup.lootAward;
      popup.lootAward = null;
      if (!stopped) window.auctionLoot?.notify(award);
    });
  }
  const soundButton = $('#auction-live-sound');
  function renderSound() {
    const silent = muted || !window.auctionAudio?.snapshot().running;
    soundButton.title = silent ? 'Enable sound' : 'Mute sound';
    soundButton.setAttribute('aria-label', soundButton.title);
    soundButton.setAttribute('aria-pressed', String(silent));
  }
  function syncSound() {
    window.auctionAudio?.setMuted(muted);
    window.auctionFinale?.setMuted(muted);
    renderSound();
  }
  soundButton.addEventListener('click', () => {
    muted = !muted && Boolean(window.auctionAudio?.snapshot().running);
    if (muted) stopSounds();
    try { localStorage.setItem('gruk-auction-muted', String(muted)); } catch (_) { /* Optional preference. */ }
    syncSound();
    if (!muted) window.auctionAudio?.unlock();
  });
  document.addEventListener('auction-audio-state', renderSound);
  syncSound();
  window.addEventListener('storage', event => {
    if (event.key === 'gruk-auction-muted') { muted = event.newValue === 'true'; if (muted) stopSounds(); syncSound(); }
  });
  reduced.addEventListener('change', () => { resetEffects(); if (state?.round?.result) presentResultCue(state.round.result); });
  document.addEventListener('visibilitychange', async () => {
    if (document.hidden) { clearDeedPreviews(true); clearTimeout(pollTimer); clearTimeout(heartbeatTimer); resetEffects(); presence(false, true); connected = false; }
    else { await poll(); presence(true); }
  });
  window.addEventListener('pagehide', () => { clearDeedPreviews(); presence(false, true); cancelCues(); });
  setInterval(renderClock, 250);
  poll().then(() => presence(true));
})();
