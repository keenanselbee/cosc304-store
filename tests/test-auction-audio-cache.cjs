// Exercise the actual room preloader with every supported bidder voice present.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');
const root = path.resolve(__dirname, '..');
const plan = require('../static/js/auction-bid-plan.js');
const manifest = require('../static/audio/auction/browser-manifest.json');

test('authoritative preview and next-lot audio stay bounded without poll reloads', async () => {
  const roster = [], appearances = [];
  for (const profile of manifest.bidVoices.profiles) {
    if (profile.id === 'gruk') {
      roster.push({id: 'admin:1', kind: 'admin', present: true});
      continue;
    }
    let n = 0, id;
    do { id = `customer:${profile.id}:${n++}`; }
    while ((plan.seed(id) % 5 === 0) !== (profile.voice === 'feminine'));
    roster.push({id, kind: 'customer', present: true});
    appearances.push({id, race: profile.race});
  }
  const requests = new Map();
  const gain = () => ({connect() {}, gain: {setTargetAtTime() {}}});
  class AudioContext {
    state = 'suspended';
    addEventListener() {}
    createGain() { return gain(); }
    createDynamicsCompressor() {
      return {connect() {}, ...Object.fromEntries(['threshold', 'knee', 'ratio', 'attack', 'release'].map(k => [k, {}]))};
    }
    async decodeAudioData() { return {}; }
  }
  const window = {AudioContext, AuctionBidPlan: plan,
    auctionAudience: {audioRoster: () => appearances}, addEventListener() {}};
  const storage = {getItem: () => null};
  vm.runInNewContext(fs.readFileSync(path.join(root, 'static/js/auction-audio.js'), 'utf8'), {
    window, document: {hidden: false, querySelector: s => s === '#auction-room' ? {addEventListener() {}} : null,
      addEventListener() {}},
    matchMedia: () => ({matches: false}), localStorage: storage, sessionStorage: storage,
    setTimeout, clearTimeout, setInterval() {}, AbortController,
    fetch: async url => {
      if (url.endsWith('/browser-manifest.json')) return {ok: true, json: async () => manifest};
      requests.set(url, (requests.get(url) || 0) + 1);
      return {ok: true, arrayBuffer: async () => new ArrayBuffer(0)};
    },
  });
  const audio = window.auctionAudio;
  audio.context();
  async function idle() {
    for (let i = 0; i < 100; i++) {
      await new Promise(setImmediate);
      const state = audio.snapshot();
      if (!state.fetching && !state.queued) return;
    }
    assert.fail('Audio preload did not drain');
  }
  const slugs = ['ronni-the-witch', ...new Set(manifest.lines.map(l => l.item_slug).filter(s => s !== '*'))];
  audio.update({phase: 'gathering', roster, upcoming_item: {slug: 'affectionate-cube'}});
  await idle();
  assert(requests.has('/static/audio/auction/affectionate-cube-introduction.mp3'));
  assert(!requests.has('/static/audio/auction/thundergrumble-introduction.mp3'), 'Opening audio follows SQL, not a hardcoded sword');
  audio.prepareLot('astral-prism');
  await idle();
  assert(requests.has('/static/audio/auction/astral-prism-spell-book-unmake.mp3'), 'Next Prism prewarms both spell words');
  for (const slug of slugs) {
    const state = {phase: 'bidding', roster, round: {item: {slug}}};
    audio.update(state);
    const next = slugs[(slugs.indexOf(slug) + 1) % slugs.length];
    audio.prepareLot(next);
    await idle();
    const intro = manifest.lines.find(l => l.id === next + '-introduction');
    if (intro) assert(requests.has(intro.url), 'The next introduction is ready before the round changes');
    const warmed = [...requests];
    for (let poll = 0; poll < 3; poll++) { audio.update(state); await idle(); }
    assert.deepEqual([...requests], warmed, `${slug}: polling must reuse the warmed working set`);
    assert.ok(audio.snapshot().decoded <= 100, 'Decoded clips remain bounded across lot changes');
  }
});
