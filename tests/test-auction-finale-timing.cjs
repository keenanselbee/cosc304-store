const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const lines = require('../static/audio/auction/manifest.json').lines;

function fixture(reduced = false, arrival = 0, spell = false) {
  let now = arrival, next;
  const spoken = [], poses = [], classes = new Set();
  const node = () => ({style: {}, classList: {add() {}}, setAttribute() {}, append() {}, remove() {},
    animate: () => ({cancel() {}})});
  const room = {querySelector: selector => selector === '.room-scene' ? node() : null,
    querySelectorAll: () => [], closest: () => null,
    classList: {add: name => classes.add(name), remove: (...names) => names.forEach(name => classes.delete(name)),
      toggle: (name, yes) => yes ? classes.add(name) : classes.delete(name)}};
  const window = {addEventListener() {}, auctionGruk: {play: pose => poses.push({pose, at: now})}};
  const document = {querySelector: selector => selector === '#auction-room' ? room : null,
    createElement: node, body: node(), documentElement: node(), addEventListener() {}, hidden: false};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/js/auction-finale.js'), 'utf8'), {
    window, document, matchMedia: () => ({matches: reduced, addEventListener() {}}),
    Image: class { decode() { return Promise.resolve(); } },
    fetch: async () => ({ok: false}), sessionStorage: {getItem() {}},
    setTimeout: fn => { next = fn; }, clearTimeout: () => { next = null; },
  });
  window.auctionFinale.update({generation: 1, result: {cue_id: 'sale', item: {slug: 'astral-prism'},
    outcome: 'sold', post_sale_at: 0, finale_ends_at: spell ? 18200 : 15000,
    ...(spell ? {collapse_at:3200, spell:{break_at:200,unmake_at:1600,origin_id:'customer:1',speaker:'Necronomicon'}} : {})}}, {
    now: () => now, speak: text => spoken.push({text, at: now, hiding: classes.has('is-finale-hiding')}),
  });
  return {spoken, poses, classes, advance: time => { now = time; const tick = next; next = null; tick(); }};
}

test('The shared spell lead-in does not shorten dialogue, evacuation or the roar', () => {
  const f = fixture(false,0,true);
  for (let t=100;t<=13200;t+=100) f.advance(t);
  assert.deepEqual(f.spoken.map(line=>line.text), ['BREAK.','UNMAKE.',
    'No. No opening. Gruk specifically paid for sealed.', 'Oh, that bad. EVERY ORC FOR THEMSELF! Gruk outta here!']);
  assert.deepEqual(f.spoken.map(line=>line.at),[200,1600,3600,9000]);
  assert(f.poses.some(p=>p.pose==='hide' && p.at===13000));
});

test('A late viewer skips expired spell words rather than replaying them', () => {
  const f=fixture(true,2800,true);
  f.advance(3200); f.advance(3600);
  assert.deepEqual(f.spoken.map(line=>line.text),['No. No opening. Gruk specifically paid for sealed.']);
});

test('The sale snapshot arms spell timing before post-sale without another poll', () => {
  const f=fixture(false,-3000,true);
  for(let t=-2900;t<=3100;t+=100) f.advance(t);
  assert.deepEqual(f.spoken.map(line=>[line.text,line.at]),[['BREAK.',200],['UNMAKE.',1600]]);
});

for (const reduced of [false, true]) test(`Gruk finishes his departure before hiding (reduced motion: ${reduced})`, () => {
  const f = fixture(reduced);
  for (let t = 100; t <= 9900; t += 100) f.advance(t);
  assert.deepEqual(f.spoken.map(line => line.text), [
    'No. No opening. Gruk specifically paid for sealed.', 'Oh, that bad. EVERY ORC FOR THEMSELF! Gruk outta here!',
  ]);
  for (let i = 0; i < f.spoken.length; i++) {
    const current = f.spoken[i], audio = lines.find(line => line.text === current.text);
    assert.equal(current.hiding, false);
    const following = f.spoken[i + 1]?.at ?? f.poses.find(pose => pose.pose === 'hide').at;
    assert(current.at + audio.seconds * 1000 < following, 'Speech must finish before the next line or hiding');
    if (i === 0) assert(following - current.at - audio.seconds * 1000 >= 1000, 'Leave a reaction beat after the opening warning');
  }
  assert(f.classes.has('is-finale-evacuating'));
  assert.equal(f.poses.filter(pose => pose.at >= 4600 && pose.at < 9800).every(pose => pose.pose === 'shocked-hold'), true);
  assert(f.poses.some(pose => pose.pose === 'shocked-hold' && pose.at === 4600));
  assert.equal(f.poses.filter(pose => pose.pose === 'hide').length, 1);
});

test('Joining after the departure seeks the hide without replaying dialogue', () => {
  const f = fixture(false, 9700);
  assert.equal(f.classes.has('is-finale-hiding'), false);
  f.advance(9800);
  assert.equal(f.classes.has('is-finale-hiding'), true);
  assert.deepEqual(f.spoken, []);
});

test('storm decodes once during bidding after audio unlock, without playback', async () => {
  let unlocked = false, decodes = 0, requests = 0, starts = 0;
  const room = {querySelector: () => null};
  const document = {querySelector: () => room, hidden: false, addEventListener() {}};
  const window = {addEventListener() {}, auctionAudio: {
    snapshot: () => ({unlocked}), context: () => ({
      decodeAudioData: async () => { decodes++; return {}; },
      createBufferSource: () => { starts++; throw Error('Preloading must not play audio'); },
    }),
  }};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/js/auction-finale.js'), 'utf8'), {
    window, document, matchMedia: () => ({matches: false, addEventListener() {}}),
    Image: class {decode() {return Promise.resolve();}},
    fetch: async () => {requests++; return {ok:true,arrayBuffer:async()=>new ArrayBuffer(4)};},
    sessionStorage: {getItem() {}},
  });
  const api=window.auctionFinale, state={phase:'bidding',round:{item:{slug:'astral-prism'}}};
  const update=async()=>{api.update(state,{now:()=>0}); await new Promise(setImmediate);};
  await update(); assert.equal(decodes,0);
  unlocked=true; api.setMuted(true); await update(); assert.equal(decodes,0);
  api.setMuted(false); document.hidden=true; await update(); assert.equal(decodes,0);
  document.hidden=false; await update(); await update();
  assert.equal(requests,1); assert.equal(decodes,1); assert.equal(starts,0);
  assert.equal(api.snapshot().decoded,true); assert.equal(api.snapshot().playing,false);
});
