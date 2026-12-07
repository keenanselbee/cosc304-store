// Optional presentation only. Server state owns bidding, awards and deadlines.
(() => {
  'use strict';
  const room = document.querySelector('#auction-room');
  if (!room) return;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const notifications = {received: '/static/audio/auction/item-received.mp3',
    otherWinner: '/static/audio/auction/item-other-winner.mp3',
    unclaimed: '/static/audio/auction/item-unclaimed.mp3',
    sold: '/static/audio/auction/item-sold.mp3', unsold: '/static/audio/auction/item-unsold.mp3'};
  let notice = null, noticeRun = 0;
  let patronNodes = [];
  let flareNodes = [], flareRun = 0;
  let throwSounds = [];
  const bidUrl = '/static/audio/auction/bid-accepted.mp3';
  let bidSounds = [], bidRun = 0, bidBus, shockNodes = [], shockRun = 0;
  const pickBid = window.AuctionBidPlan.picker();
  let data, ctx, voiceBus, ambienceBus, crowdBus, crowd, current, voice, ambient, effect;
  let muted = false, unlocked = false, stopped = false, voiceRun = 0, activeSlug = '', audition = false, nextSlug = '';
  let crowdStarting = false, crowdRetryAt = 0, crowdFailures = 0, crowdSignature = '', cubeCycle = -1, cubeAt = 0, cubeReadyAt = 0;
  let reviewNodes = [], reviewRun = 0, fadingAmbient = null;
  let seen = new Set(), requests = new Map(), buffers = new Map(), failures = new Map(), activeFetches = 0;
  const queue = [];
  let batchingLoads = false;
  // All bidder profiles plus Ronni's lines and shared cues need 67 buffers.
  // Leave room for nearby lots without evicting clips on every state poll.
  const bufferLimit = 96;
  try { muted = localStorage.getItem('gruk-auction-muted') === 'true'; } catch (_) {}
  const ready = fetch('/static/audio/auction/browser-manifest.json').then(r => {
    if (!r.ok) throw Error('Voice catalogue unavailable'); return r.json();
  }).then(value => { data = value; prepareReview(); preload(); return value; }).catch(() => {
    status('Voice files unavailable. Captions remain available.'); return null;
  });
  function status(text) { const el = document.querySelector('#auction-audio-status'); if (el) el.textContent = text; }
  function soundState() { document.dispatchEvent(new Event('auction-audio-state')); }
  function context() {
    if (ctx) return ctx;
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) return null;
    ctx = new Audio(); voiceBus = ctx.createGain(); ambienceBus = ctx.createGain(); crowdBus = ctx.createGain();
    ctx.addEventListener('statechange', soundState);
    voiceBus.connect(ctx.destination); ambienceBus.connect(ctx.destination); crowdBus.connect(ctx.destination);
    bidBus = ctx.createDynamicsCompressor();
    bidBus.threshold.value = -5; bidBus.knee.value = 4; bidBus.ratio.value = 8;
    bidBus.attack.value = .003; bidBus.release.value = .08; bidBus.connect(ctx.destination);
    return ctx;
  }
  function permitted() { return unlocked && !muted && !stopped && !document.hidden && ctx?.state === 'running'; }
  async function unlock() {
    if (muted || stopped || document.hidden) return;
    try {
      const audio = context(); if (!audio) return;
      await audio.resume(); unlocked = audio.state === 'running';
      if (unlocked) try { sessionStorage.setItem('gruk-sound-unlocked', 'true'); } catch (_) {}
      soundState(); await ready;
      if (!permitted()) return;
      status('Sound enabled.'); preload(); updateAmbience(); startCrowd();
    } catch (_) { status('Click Enable sound to allow audio. Captions remain available.'); }
    finally { soundState(); }
  }
  function pump() {
    if (!ctx || document.hidden || stopped || batchingLoads) return;
    queue.sort((a, b) => a.priority - b.priority);
    while (activeFetches < 4 && queue.length) {
      // Keep one lane available for a newly current cue while optional clips warm.
      if (queue[0].priority >= 2 && activeFetches >= 3) break;
      const job = queue.shift(); activeFetches++;
      const controller = new AbortController(); job.controller = controller;
      const timeout = setTimeout(() => controller.abort(), 10000);
      fetch(job.url, {signal: controller.signal, priority: job.priority <= 1 ? 'high' : 'low'}).then(r => {
        if (!r.ok) throw Error('Audio unavailable'); return r.arrayBuffer();
      }).then(bytes => ctx.decodeAudioData(bytes)).then(buffer => {
        buffers.set(job.url, buffer);
        while (buffers.size > bufferLimit) buffers.delete(buffers.keys().next().value);
        job.resolve(buffer);
      }).catch(() => { if (!job.cancelled) failures.set(job.url, Date.now() + (job.priority <= 1 ? 1000 : 5000)); job.resolve(null); })
        .finally(() => { clearTimeout(timeout); activeFetches--; requests.delete(job.url); pump(); });
    }
  }
  function load(url, priority = 0) {
    if (!url?.startsWith('/static/audio/auction/') || !ctx) return Promise.resolve(null);
    if (buffers.has(url)) { const buffer = buffers.get(url); buffers.delete(url); buffers.set(url, buffer); return Promise.resolve(buffer); }
    if ((failures.get(url) || 0) > Date.now()) return Promise.resolve(null);
    if (requests.has(url)) {
      const job = requests.get(url); job.priority = Math.min(job.priority, priority);
      pump(); return job.promise;
    }
    let resolve; const promise = new Promise(done => { resolve = done; });
    const job = {url, promise, resolve, priority}; requests.set(url, job); queue.push(job); pump(); return promise;
  }
  function preload() {
    if (!data || !ctx || muted || document.hidden || stopped) return;
    const slug = current?.round?.item?.slug || current?.upcoming_item?.slug || '';
    // Do not fill all fetch slots with shared lines before the first state arrives.
    // Crowd beds may still start independently once a waiting state is known.
    if (!slug) return;
    const wanted = new Map();
    const want = (url, priority) => { if (url) wanted.set(url, Math.min(priority, wanted.get(url) ?? Infinity)); };
    // An actual cue uses priority 0. Prepare entrance speech and the three
    // essential beds before the rest of the current lot (1), next lot (2),
    // then optional voices (3). All essential work shares four fetch slots.
    data.lines.filter(l => l.id === slug + '-introduction').forEach(l => want(l.url, .5));
    for (const clip of data.crowd.beds) if (clip.id.endsWith('-idle')) want(clip.url, 1);
    data.lines.filter(l => l.item_slug === slug || l.item_slug === '*').forEach(l => want(l.url, 1));
    want(bidUrl, 1);
    Object.values(notifications).forEach(url => want(url, 1));
    for (const name of ['deskKnock', 'fireBurst', 'fireRush']) want(data.effects[name]?.url, 1);
    const effectsFor = (item, priority) => {
      if (item === 'seven-wish-orbs') want(data.effects.elderArrival.url, priority);
      if (item === 'holy-grail') want(data.effects.grail.url, priority);
      if (item === 'affectionate-cube') for (const key of ['soft-hop', 'soft-bounce', 'soft-curious', 'soft-settle']) want(data.effects[key].url, priority);
    };
    effectsFor(slug, 1);
    if (nextSlug && nextSlug !== slug) {
      data.lines.filter(l => l.item_slug === nextSlug).forEach(l => want(l.url, 2));
      effectsFor(nextSlug, 2);
    }
    if (slug === 'astral-prism' || nextSlug === 'astral-prism') {
      for (const line of data.lines) if (line.id.startsWith('astral-prism-spell-')) want(line.url, slug === 'astral-prism' ? 1 : 2);
    }
    const appearances = window.auctionAudience?.audioRoster() || [];
    const profiles = new Set((current?.roster || []).filter(p => p.present).map(actor =>
      window.AuctionBidPlan.profile(data.bidVoices, actor, appearances.find(p => p.id === actor.id))?.id));
    for (const clip of data.bidVoices?.clips || []) if (profiles.has(clip.profile)) want(clip.url, 3);
    // Any lot can receive a surprisingly large bid.
    for (const clip of data.shock.clips) if (clip.variant === 'ripple') want(clip.url, 3);
    for (const job of requests.values()) {
      if (job.priority === 0) continue;
      if (wanted.has(job.url)) { job.priority = wanted.get(job.url); continue; }
      job.cancelled = true;
      if (job.controller) job.controller.abort('obsolete-preload');
      else { queue.splice(queue.indexOf(job), 1); requests.delete(job.url); job.resolve(null); }
    }
    batchingLoads = true;
    try { for (const [url, priority] of wanted) load(url, priority); }
    finally { batchingLoads = false; pump(); }
  }
  function kill(node) { if (!node) return; try { node.source.stop(); } catch (_) {} node.source.disconnect(); node.gain.disconnect(); }
  function play(buffer, gain, destination, loop = false, rate = 1, delay = 0) {
    const source = ctx.createBufferSource(), level = ctx.createGain(); source.buffer = buffer; source.loop = loop;
    level.gain.value = gain; source.playbackRate.value = rate; source.connect(level); level.connect(destination); source.start(ctx.currentTime + delay);
    const node = {source, gain: level}; source.onended = () => { source.disconnect(); level.disconnect(); }; return node;
  }
  function duck(speaking) {
    if (!crowdBus) return;
    crowdBus.gain.setTargetAtTime(speaking && crowd?.mode !== 'sale' ? .35 : 1, ctx.currentTime, .12);
  }
  function stopVoice({keepMouth = false} = {}) {
    voiceRun++; kill(voice); voice = null; duck(false);
    if (!keepMouth) window.auctionMouth?.stop();
  }
  function stopFlare() {
    flareRun++;
    flareNodes.forEach(node => { kill(node); node.pan?.disconnect(); }); flareNodes = [];
  }
  async function fireFlare(cue) {
    stopFlare();
    const run = flareRun, started = performance.now(), lot = activeSlug;
    const clips = ['fireBurst', 'fireRush'].map(name => data.effects[name]);
    if (clips.some(clip => !clip)) return;
    const loaded = await Promise.all(clips.map(clip => load(clip.url)));
    if (loaded.some(buffer => !buffer) || run !== flareRun || !permitted() || lot !== activeSlug || performance.now() - started > 150) return;
    const seconds = Math.min(2.45, Number(cue.duration_ms) / 1000);
    if (!(seconds > .08)) return;
    // Every client hears the same randomly distributed side assignment for this sale.
    const side = window.AuctionBidPlan.seed(cue.id) % 2 ? 1 : -1;
    const when = ctx.currentTime + .003;
    loaded.forEach((buffer, index) => {
      const source = ctx.createBufferSource(), gain = ctx.createGain(); source.buffer = buffer;
      const pan = ctx.createStereoPanner?.();
      if (pan) {
        pan.channelCount = 1; pan.channelCountMode = 'explicit';
        pan.pan.value = (index ? -side : side) * .45;
        source.connect(pan); pan.connect(gain);
      } else source.connect(gain);
      gain.connect(ambienceBus);
      const end = when + Math.min(seconds, buffer.duration);
      gain.gain.setValueAtTime(clips[index].gain, when);
      gain.gain.setValueAtTime(clips[index].gain, Math.max(when, end - .08));
      gain.gain.linearRampToValueAtTime(0, end);
      const node = {source, gain, pan, id: index ? 'fireRush' : 'fireBurst'};
      flareNodes.push(node);
      source.onended = () => {
        source.disconnect(); gain.disconnect(); pan?.disconnect();
        flareNodes = flareNodes.filter(value => value !== node);
      };
      source.start(when); source.stop(end);
    });
  }
  function stopNotice() { noticeRun++; kill(notice); notice = null; }
  function stopBidSound() { bidRun++; bidSounds.forEach(kill); bidSounds = []; }
  function stopShock() { shockRun++; shockNodes.forEach(kill); shockNodes = []; }
  function stopPatron() { patronNodes.forEach(kill); patronNodes = []; }
  function throwSound(prop, beat, count = 1) {
    if (!permitted() || reduced.matches || audition) return;
    const launch = beat === 'launch', solid = ['boot', 'mug', 'cabbage'].includes(prop);
    const seconds = launch ? .17 : .19, rate = ctx.sampleRate;
    const buffer = ctx.createBuffer(1, Math.ceil(rate * seconds), rate);
    const samples = buffer.getChannelData(0);
    let smooth = 0;
    for (let i = 0; i < samples.length; i++) {
      const t = i / samples.length, noise = Math.random() * 2 - 1;
      smooth = smooth * .7 + noise * .3;
      const pitch = prop === 'mug' ? 190 : prop === 'cabbage' ? 75 : 105;
      const body = solid ? Math.sin(2 * Math.PI * (pitch - 28*t) * i / rate) * .6 : smooth * 1.4;
      samples[i] = launch ? smooth * Math.sin(Math.PI*t) :
        (body + noise * .12) * Math.min(1, t * 35) * Math.pow(1-t, 2);
    }
    const density = 3 / Math.max(3, Math.min(14, Number(count) || 1));
    const node = play(buffer, (launch ? .24 : prop === 'parchment' ? .12 : .35) * density, ambienceBus); throwSounds.push(node);
    if (throwSounds.length > 14) kill(throwSounds.shift());
    node.source.addEventListener('ended', () => { throwSounds = throwSounds.filter(sound => sound !== node); });
  }
  function patronTrickle(milliseconds) {
    if (!permitted() || audition) return;
    stopPatron();
    const seconds = Math.max(.1, Math.min(7.5, milliseconds / 1000));
    const count = Math.min(28, Math.max(2, Math.round(seconds * 12)));
    // A quiet, bounded cascade of original synthesized purse ticks, no new download.
    for (let i = 0; i < count; i++) {
      const at = ctx.currentTime + i * seconds / count;
      const source = ctx.createOscillator(), gain = ctx.createGain();
      source.type = 'triangle'; source.frequency.setValueAtTime(950 + (i % 5) * 145 + i * 9, at);
      source.frequency.exponentialRampToValueAtTime(650 + (i % 3) * 80, at + .055);
      gain.gain.setValueAtTime(0, at); gain.gain.linearRampToValueAtTime(.035, at + .003);
      gain.gain.exponentialRampToValueAtTime(.0001, at + .075);
      source.connect(gain); gain.connect(ambienceBus);
      const node = {source, gain}; patronNodes.push(node);
      source.onended = () => { source.disconnect(); gain.disconnect(); patronNodes = patronNodes.filter(n => n !== node); };
      source.start(at); source.stop(at + .08);
    }
  }
  async function surprisedCrowd() {
    if (!permitted() || audition) return;
    stopShock(); const run = shockRun, lot = activeSlug, started = performance.now();
    const people = roster(); if (!people.length) return;
    const clips = data.shock.clips.filter(c => c.variant === 'ripple');
    const decoded = await Promise.all(clips.map(c => load(c.url)));
    if (run !== shockRun || lot !== activeSlug || !permitted() || performance.now() - started > 700) return;
    const counts = {deep: 0, rasp: 0, light: 0};
    for (const person of people) counts[window.AudiencePlan.group(person)]++;
    clips.forEach((clip, i) => {
      if (!decoded[i] || !counts[clip.group]) return;
      const gain = .45 * Math.sqrt(counts[clip.group] / people.length) * (.65 + .35 * Math.log1p(people.length) / Math.log(108));
      const node = play(decoded[i], gain, ambienceBus); shockNodes.push(node);
      node.source.addEventListener('ended', () => { shockNodes = shockNodes.filter(n => n !== node); });
    });
  }
  async function acceptedBidSound(cue) {
    if (!permitted() || audition) return;
    const run = ++bidRun, lot = activeSlug, started = performance.now();
    const actor = current?.roster?.find(p => p.id === cue.actor_id);
    const appearance = window.auctionAudience?.audioRoster().find(p => p.id === cue.actor_id);
    const clip = pickBid(data.bidVoices, actor, appearance);
    let timer;
    const chosen = await Promise.race([load(clip?.url || bidUrl), new Promise(resolve => { timer = setTimeout(() => resolve(null), 220); })]);
    clearTimeout(timer);
    const fallback = !clip || !chosen;
    const buffer = chosen || buffers.get(bidUrl);
    if (!buffer || run !== bidRun || lot !== activeSlug || !permitted() || audition ||
        performance.now() - started > 250) return;
    // Calls overlap dialogue on their own bounded bus. The tap is fallback only.
    let delay = 0;
    if (bidSounds.length >= 2) {
      const old = bidSounds.shift();
      old.gain.gain.setTargetAtTime(0, ctx.currentTime, .003);
      old.source.stop(ctx.currentTime + .012); delay = .014;
    }
    const gain = fallback ? 1.5 : data.bidVoices.gain * window.AuctionBidPlan.volumeScale(cue.previous_amount, cue.amount);
    const node = play(buffer, gain, bidBus, false, fallback ? 1 : clip.rate, delay);
    node.id = fallback ? 'tap-fallback' : clip.id; bidSounds.push(node);
    node.source.addEventListener('ended', () => { bidSounds = bidSounds.filter(n => n !== node); });
  }
  async function notifySound(name, popup = null) {
    if (!notifications[name] || !permitted() || audition) return;
    stopNotice(); const run = noticeRun, started = performance.now();
    const buffer = await load(notifications[name]);
    if (!buffer || run !== noticeRun || !permitted() || performance.now() - started > 700 ||
        popup && !document.querySelector(popup)?.open) return;
    notice = play(buffer, .65, ambienceBus);
    const node = notice; node.id = name;
    node.source.addEventListener('ended', () => { if (notice === node) notice = null; });
  }
  async function say(clip, isReview = false, voiceWindow = null) {
    if (!clip || !permitted() || audition && !isReview) return;
    const deadline = Number.isFinite(voiceWindow) ? performance.now() + voiceWindow : Infinity;
    // A small decoding/timer delay must not make UNMAKE cut off BREAK. Only
    // finish this paired word when both recordings still fit their scene window.
    if (!isReview && clip.id === 'astral-prism-spell-book-unmake' && voice?.id === 'astral-prism-spell-book-break') {
      const previous = voice, previousRun = voiceRun;
      const remaining = Math.max(0, (previous.endsAt - ctx.currentTime) * 1000);
      if (remaining > 700 || performance.now() + remaining + clip.seconds * 1000 > deadline) return;
      if (remaining > 0) await new Promise(resolve => {
        const timer = setTimeout(resolve, Math.min(700, remaining + 20));
        previous.source.addEventListener('ended', () => { clearTimeout(timer); resolve(); }, {once: true});
      });
      if (previousRun !== voiceRun || !permitted()) return;
    }
    stopVoice({keepMouth: true}); const run = voiceRun, started = performance.now(), lot = activeSlug;
    const buffer = await load(clip.url);
    // A cold/slow request must not start an old line after the next cue or fade.
    if (!buffer || run !== voiceRun || !permitted() || performance.now() + buffer.duration * 1000 > deadline || (!isReview && (lot !== activeSlug || performance.now() - started > 700))) { if (isReview && run === voiceRun) audition = false; return; }
    duck(true); voice = play(buffer, clip.gain ?? .85, voiceBus);
    if (clip.speaker === 'Necronomicon' && clip.item_slug === 'necronomicon') window.auctionMouth?.speak(clip);
    else window.auctionMouth?.stop();
    const node = voice;
    node.id = clip.id;
    node.endsAt = ctx.currentTime + buffer.duration;
    node.source.addEventListener('ended', () => { if (voice === node) { voice = null; window.auctionMouth?.stop(); duck(false); audition = false; } });
  }
  async function effectSound(name, review = false) {
    if (!data || !permitted() || audition && !review) return;
    const clip = data.effects[name]; if (!clip) return;
    const lot = activeSlug, run = reviewRun, started = performance.now(), buffer = await load(clip.url);
    if (!buffer || !permitted() || run !== reviewRun || lot !== activeSlug || !review && performance.now() - started > 700) { if (review && run === reviewRun) audition = false; return; }
    kill(effect); effect = play(buffer, clip.gain, ambienceBus);
    if (review) effect.source.addEventListener('ended', () => { if (run === reviewRun) audition = false; });
  }
  function fadeAmbience() {
    if (!ambient) return;
    kill(fadingAmbient); fadingAmbient = ambient; ambient = null;
    const node = fadingAmbient, now = ctx.currentTime;
    node.gain.gain.cancelScheduledValues(now);
    node.gain.gain.setValueAtTime(node.gain.gain.value, now);
    node.gain.gain.linearRampToValueAtTime(0, now + 1.25);
    node.source.stop(now + 1.25);
    node.source.addEventListener('ended', () => { if (fadingAmbient === node) fadingAmbient = null; });
  }
  async function updateAmbience() {
    if (!data || !permitted()) return;
    if (activeSlug !== 'holy-grail' || current?.round?.result || ['settlement_pending', 'results'].includes(current?.phase)) { fadeAmbience(); return; }
    if (ambient) return;
    const run = reviewRun;
    const buffer = await load(data.effects.grail.url);
    if (!buffer || run !== reviewRun || !permitted() || activeSlug !== 'holy-grail' || ambient) return;
    ambient = play(buffer, 0, ambienceBus, true);
    ambient.gain.gain.linearRampToValueAtTime(.15, ctx.currentTime + 2);
  }
  async function startCrowd() {
    if (!data || !permitted() || crowdStarting || crowd?.running || !current || Date.now() < crowdRetryAt) return;
    if (!crowd) crowd = new window.AudienceAudio(data.crowd, {context: ctx, destination: crowdBus,
      canWarm: () => permitted() && !activeFetches && !queue.length,
      loadEssential: url => load(url, 1)});
    crowd.setRoster(roster()); crowdStarting = true;
    try { await crowd.start(); crowdFailures = 0; crowdRetryAt = 0; if (!permitted()) crowd.stop(); }
    catch (_) { crowdRetryAt = Date.now() + Math.min(5000, 1000 * 2 ** Math.min(crowdFailures++, 3)) + Math.random() * 250; status('Crowd audio unavailable. Retrying shortly; captions remain available.'); }
    finally { crowdStarting = false; }
  }
  function roster() {
    return (window.auctionAudience?.audioRoster() || []).map(person => {
      // Fictional voice assignment is stable by participant, not a guess about the user.
      let seed = 0; for (const c of person.id) seed = (Math.imul(seed, 31) + c.charCodeAt(0)) >>> 0;
      const actor = current?.roster?.find(p => p.id === person.id);
      const profile = window.AuctionBidPlan.profile(data?.bidVoices, actor, person);
      return {...person, voice: profile?.voice || (seed % 5 === 0 ? 'feminine' : 'masculine')};
    });
  }
  function update(state) {
    current = state;
    const slug = state?.round?.item?.slug || '';
    if (slug !== activeSlug) { stopFlare(); stopBidSound(); stopShock(); stopVoice(); kill(effect); effect = null; fadeAmbience(); reviewRun++; reviewNodes.forEach(kill); reviewNodes = []; activeSlug = slug; cubeCycle = -1; audition = false; }
    const people = roster(), signature = JSON.stringify(people);
    if (signature !== crowdSignature) { crowdSignature = signature; crowd?.setRoster(people); }
    preload(); updateAmbience(); startCrowd();
  }
  function pause({fade = false, cancelLoads = document.hidden || muted || stopped} = {}) {
    stopFlare();
    throwSounds.forEach(kill); throwSounds = [];
    stopPatron();
    stopShock();
    stopBidSound();
    stopNotice();
    stopVoice(); kill(effect); effect = null;
    if (fade) fadeAmbience(); else { kill(ambient); kill(fadingAmbient); ambient = fadingAmbient = null; }
    crowd?.stop({fade}); audition = false;
    crowd?.abort?.abort(); reviewRun++; reviewNodes.forEach(kill); reviewNodes = [];
    // Round/cue changes stop playback, not the essential and next-lot downloads.
    // preload() removes obsolete work once the new state is known.
    if (cancelLoads) {
      for (const job of requests.values()) { job.cancelled = true; job.controller?.abort('presentation-paused'); }
      for (const job of queue.splice(0)) { job.resolve(null); requests.delete(job.url); }
    }
  }
  function setMuted(value) {
    const changed = muted !== value;
    muted = value;
    if (muted) pause(); else if (changed) unlock();
    soundState();
  }
  room.addEventListener('auction-cue', event => {
    const cue = event.detail;
    if (seen.has(cue.id)) return;
    seen.add(cue.id); if (seen.size > 250) seen.delete(seen.values().next().value);
    if (!data || !permitted()) return;
    if (cue.type === 'dialogue') {
      const clip = data.lines.find(l => l.text === cue.text && (!cue.speaker || l.speaker === cue.speaker) && (l.item_slug === cue.item_slug || l.item_slug === '*'));
      say(clip, false, cue.voice_window_ms);
    } else if (cue.type === 'accepted_bid') {
      acceptedBidSound(cue);
      crowd?.react('interest', cue.id);
      if (activeSlug === 'affectionate-cube' && performance.now() > cubeReadyAt) {
        cubeReadyAt = performance.now() + 1500; effectSound('soft-curious');
      }
    } else if (cue.type === 'desk_impact') effectSound('deskKnock');
    else if (cue.type === 'sale_impact') {
      stopVoice();
      fireFlare(cue);
      crowd?.react('sale', cue.id, cue.duration_ms / 1000); duck(false);
    }
    else if (cue.type === 'post_sale') { stopFlare(); crowd?.endReaction({finishVoices: true}); }
    else if (cue.type === 'crowd_surprise') surprisedCrowd();
    else if (cue.type === 'settled_result') {
      stopVoice();
      if (cue.outcome === 'sold' || cue.outcome === 'vanished') notifySound('sold');
      else if (cue.outcome === 'unsold') notifySound('unclaimed');
    }
    else if (cue.type === 'item_received') notifySound('received', cue.popup);
    else if (cue.type === 'item_other_winner') notifySound('otherWinner', cue.popup);
    else if (cue.type === 'item_unsold') notifySound('unsold', cue.popup);
    else if (cue.type === 'patron_transfer') patronTrickle(cue.duration_ms);
    else if (cue.type === 'crowd_throw') throwSound(cue.prop, cue.beat, cue.count);
  });
  // Follow the actual CSS landing, not a separate repeating timer. Tiny rocking
  // movements stay silent; reduced motion suppresses landing sounds.
  function cubeTick() {
    if (activeSlug === 'affectionate-cube' && permitted() && !reduced.matches && !audition &&
        room.classList.contains('is-ready') && !room.classList.contains('is-result')) {
      const motion = room.querySelector('.cube-motion')?.getAnimations().find(a => a.animationName === 'cube-hop');
      if (motion?.currentTime != null) {
        const cycle = Math.floor(motion.currentTime / 5000), fraction = motion.currentTime % 5000 / 5000;
        if (cycle !== cubeCycle) { cubeCycle = cycle; cubeAt = 0; }
        if (fraction >= .79 && fraction < .84 && !cubeAt && performance.now() > cubeReadyAt) {
          cubeAt = 1; cubeReadyAt = performance.now() + 400;
          effectSound(cycle % 4 === 3 ? 'soft-settle' : cycle % 2 ? 'soft-bounce' : 'soft-hop');
        }
      }
    }
  }
  function prepareReview() {
    const select = document.querySelector('#auction-voice-choice'); if (!select) return;
    for (const line of data.lines) { const option = new Option(`${line.speaker}${line.review ? ' (new)' : ''}: ${line.text}`, line.id); select.add(option); }
    const effectLabels = {elder: 'Elder dragon - full audition', elderArrival: 'Elder dragon - arrival',
      grail: 'Grail - quiet ambience', 'soft-hop': 'Cube - hop', 'soft-bounce': 'Cube - bounce',
      'soft-curious': 'Cube - curious', 'soft-settle': 'Cube - settle'};
    for (const name of Object.keys(data.effects)) select.add(new Option(effectLabels[name] || name, 'effect:' + name));
    select.add(new Option('Crowd: short sale celebration', 'crowd:sale'));
    select.add(new Option('Crowd: surprised reaction', 'crowd:surprise'));
    select.add(new Option('Review only: collective gasp', 'shock:collective'));
    select.add(new Option('Crowd: ripple of disbelief', 'shock:ripple'));
    const label = document.querySelector('#auction-voice-caption');
    document.querySelector('#auction-voice-play').addEventListener('click', async () => {
      if (muted) { status('Enable sound beside Bidders.'); return; }
      await unlock(); if (!permitted()) return;
      stopVoice(); kill(effect); reviewRun++; reviewNodes.forEach(kill); reviewNodes = []; audition = false;
      if (select.value.startsWith('effect:')) {
        const name = select.value.slice(7); label.textContent = select.selectedOptions[0].textContent;
        audition = true; effectSound(name, true);
      } else if (select.value.startsWith('shock:')) {
        label.textContent = select.selectedOptions[0].textContent;
        const run = reviewRun, clips = data.shock.clips.filter(c => c.variant === select.value.slice(6));
        const decoded = await Promise.all(clips.map(c => load(c.url)));
        if (run !== reviewRun || !permitted()) return;
        reviewNodes = decoded.filter(Boolean).map(b => play(b, .3, ambienceBus));
      } else if (select.value.startsWith('crowd:')) {
        label.textContent = select.selectedOptions[0].textContent; crowd?.endReaction(); crowd?.react(select.value.slice(6), crypto.randomUUID());
      } else { const line = data.lines.find(l => l.id === select.value); label.textContent = line.text; audition = true; say(line, true); }
    });
    document.querySelector('#auction-voice-stop').addEventListener('click', () => { stopVoice(); kill(effect); effect = null; reviewRun++; reviewNodes.forEach(kill); reviewNodes = []; audition = false; crowd?.endReaction(); label.textContent = ''; });
  }
  window.auctionAudio = {context, update, setMuted, unlock, stopVoice, stopNotice, stopPatron, pause, effect: effectSound,
    // Read-only diagnostics for optional cue-deadline trials; no logging by default.
    readiness(text, slug, speaker) {
      const line = data?.lines.find(l => l.text === text && (!speaker || l.speaker === speaker) && (l.item_slug === slug || l.item_slug === '*'));
      return {id: line?.id || null, decoded: Boolean(line && buffers.has(line.url)), permitted: Boolean(permitted())};
    },
    prepareLot(slug) { nextSlug = slug || ''; preload(); },
    timing(text) { return data?.lines.find(line => line.text === text && line.item_slug === activeSlug); },
    duration(text) {
      const clip = data?.lines.find(line => line.text === text && (line.item_slug === activeSlug || line.item_slug === '*'));
      return clip ? Math.ceil(clip.seconds * 1000) + 250 : 0;
    },
    stop() { stopped = true; pause(); crowd?.destroy(); },
    snapshot: () => ({unlocked, running: unlocked && ctx?.state === 'running', muted, activeSlug, voice: Boolean(voice), voiceId: voice?.id, bid: bidSounds.length > 0, bidIds: bidSounds.map(n => n.id), shock: shockNodes.length, patron: patronNodes.length, throws: throwSounds.length, notification: notice?.id, decoded: buffers.size, fetching: activeFetches, queued: queue.length, crowd: crowd?.snapshot()})};
  function gestureUnlock(event) {
    if (event.target instanceof Element && event.target.closest('#auction-live-sound')) return;
    unlock();
  }
  document.addEventListener('pointerdown', gestureUnlock, {passive: true});
  document.addEventListener('keydown', event => { if (['Enter', ' '].includes(event.key)) gestureUnlock(event); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); else if (unlocked) unlock(); });
  window.addEventListener('pagehide', () => pause({cancelLoads: true}));
  try { if (sessionStorage.getItem('gruk-sound-unlocked') === 'true' && !muted) unlock(); } catch (_) {}
  setInterval(cubeTick, 40);
})();
