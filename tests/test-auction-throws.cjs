const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

function fixture({reduced = false, origin = true} = {}) {
  let clock = 10000, sequence = 0;
  const timers = new Map(), cues = [];
  class Element {
    children = []; style = {}; dataset = {}; className = '';
    append(...children) { for (const child of children) { child.parent = this; this.children.push(child); } }
    prepend(child) { child.parent = this; this.children.unshift(child); }
    insertBefore(child) { this.append(child); }
    replaceChildren() { for (const child of [...this.children]) child.remove(); }
    remove() { if (this.parent) this.parent.children = this.parent.children.filter(child => child !== this); }
    setAttribute() {}
    cloneNode() { return new Element(); }
    animate() { return {cancel() {}}; }
    querySelector() { return null; }
  }
  class Image extends Element {
    complete = true; naturalWidth = 192;
    decode() { return Promise.resolve(); }
  }
  const scene = new Element();
  const room = {querySelector: () => scene, dispatchEvent: event => cues.push(event.detail)};
  const window = {addEventListener() {}, auctionAudience: {
    stopThrows() {}, throwPose() {}, throwOrigin: () => origin ? {x: 30, y: 50, size: 2.8} : null,
  }};
  const document = {hidden: false, querySelector: () => room, createElement: () => new Element(), addEventListener() {}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/js/auction-throws.js'), 'utf8'), {
    window, document, Image, Date: {now: () => clock},
    matchMedia: () => ({matches: reduced, addEventListener() {}}),
    CustomEvent: class { constructor(type, {detail}) { this.detail = detail; } },
    setTimeout(fn, delay) { const id = ++sequence; timers.set(id, {fn, at: clock + delay}); return id; },
    clearTimeout: id => timers.delete(id),
  });
  const residue = {id: 'late:debris:0', cue_id: 'late', prop: 'boot', surface: 'floor',
    x: 33, y: 38.25, width: 2.8, rotation: 0, flip: 1, visible_at: 8800};
  const state = {phase: 'celebration', server_time: clock, result: {cue_id: 'late', post_sale_at: 9000}, stage_clutter: [residue]};
  const plan = [{actor_id: 'npc:1', prop: 'boot', delay_ms: 200, flight_ms: 700,
    target_x: 33, target_y: 38.25, spin: 1, residue}];
  function advance(ms) {
    const until = clock + ms;
    while (true) {
      const next = [...timers].filter(([, timer]) => timer.at <= until).sort((a, b) => a[1].at - b[1].at)[0];
      if (!next) break;
      timers.delete(next[0]); clock = next[1].at; next[1].fn();
    }
    clock = until;
  }
  const count = () => scene.children.filter(node => node.className.startsWith('stage-clutter'))
    .reduce((n, layer) => n + layer.children.length, 0);
  return {api: window.auctionThrows, state, plan, cues, advance, count};
}

test('a late live sale reveals debris only when its local throw lands', () => {
  const f = fixture();
  f.api.syncClutter(f.state);
  assert.equal(f.count(), 0); // Server landing and post-sale timestamps have passed.
  f.api.play(f.plan, 'late', 2450);
  f.advance(200);
  assert.equal(f.cues.filter(c => c.beat === 'launch').length, 1);
  assert.equal(f.count(), 0);
  f.advance(700);
  assert.equal(f.cues.filter(c => c.beat === 'impact').length, 1);
  assert.equal(f.count(), 0);
  f.advance(300);
  assert.equal(f.count(), 1);
  f.api.syncClutter({...f.state, server_time: 11200});
  assert.equal(f.count(), 1);
});

test('skipped or cancelled throws wait for the result transition to restore debris', () => {
  for (const mode of ['missing-seat', 'too-late', 'cancelled']) {
    const f = fixture({origin: mode !== 'missing-seat'});
    f.api.syncClutter(f.state);
    f.api.play(f.plan, 'late', mode === 'too-late' ? 500 : 2450);
    if (mode === 'cancelled') f.api.clear();
    f.advance(3000);
    assert.equal(f.count(), 0, mode);
    f.api.syncClutter({...f.state, phase: 'results', server_time: 13000});
    assert.equal(f.count(), 1, mode);
  }
});

test('reconnect and reduced motion restore settled clutter without replaying flights', () => {
  for (const reduced of [false, true]) {
    const f = fixture({reduced});
    f.api.syncClutter(f.state, !reduced);
    assert.equal(f.count(), 1);
    assert.equal(f.cues.length, 0);
  }
});

test('three volleys of floor debris and wall stains survive refresh until their rounds expire', () => {
  for (const reduced of [false, true]) {
    const f = fixture({reduced});
    const debris = Array.from({length: 42}, (_, i) => ({...f.plan[0].residue, id: `debris:${i}`,
      surface: i % 2 ? 'floor' : 'wall', prop: i % 2 ? 'boot' : 'tomato-stain'}));
    const state = {...f.state, phase: 'results', stage_clutter: debris};
    f.api.syncClutter(state, true);
    assert.equal(f.count(), 42);
    f.api.syncClutter(state, true);
    assert.equal(f.count(), 42);
    f.api.syncClutter({...state, stage_clutter: debris.slice(14)}, true);
    assert.equal(f.count(), 28);
    f.api.syncClutter({...state, stage_clutter: []}, true);
    assert.equal(f.count(), 0);
    assert.equal(f.cues.length, 0);
  }
});
