const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
function fixture({storage = new Map(), actor = 'customer:1', finale = null, blocked = false} = {}) {
  const window = {}, redirects = [], classes = new Set();
  const config = {actor_id: actor, visit: {event_id: 1, finale_id: finale}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/js/auction-visit.js'), 'utf8'), {
    window, document: {documentElement: {classList: {add: name => classes.add(name)}}, querySelector: selector => selector === '#auction-live-config' ? {textContent: JSON.stringify(config)} : {}},
    sessionStorage: {getItem(key) { if (blocked) throw Error('blocked'); return storage.get(key) ?? null; },
      setItem(key, value) { if (blocked) throw Error('blocked'); storage.set(key, value); }},
    location: {replace: target => { assert(classes.has('is-finale-leaving'), 'Blackout must precede navigation'); redirects.push(target); }},
  });
  return {api: window.auctionVisit, redirects, storage};
}
const completed = cue_id => ({event_id: 1, completed_finale: {cue_id}});

test('a tab that missed the whole finale is expelled even after another run starts', () => {
  const f = fixture();
  assert(!f.api.expired({event_id: 1}));
  assert(f.api.expired(completed('sql:1:10')));
  f.api.close('sql:1:10'); f.api.close('sql:1:10');
  assert.deepEqual(f.redirects, ['/listprod#renovations']);
  assert.equal(f.storage.get('gruk-renovations'), '1');
});
test('reloading an old auction document does not adopt the newer admission marker', () => {
  const f = fixture();
  const reloaded = fixture({storage: f.storage, finale: 'sql:1:10'});
  assert.equal(reloaded.api.finaleId, null);
  assert(reloaded.api.expired(completed('sql:1:10')));
});
test('a fresh shop visit permits a new run but a second finale ends that visit', () => {
  const f = fixture(); f.storage.delete('gruk-auction-visit');
  const fresh = fixture({storage: f.storage, finale: 'sql:1:10'});
  assert.equal(fresh.api.finaleId, 'sql:1:10');
  assert(!fresh.api.expired(completed('sql:1:10')));
  assert(fresh.api.expired(completed('sql:1:20')));
});
test('another account never inherits the old tab admission', () => {
  const f = fixture();
  const switched = fixture({storage: f.storage, actor: 'customer:2', finale: 'sql:1:10'});
  assert.equal(switched.api.finaleId, 'sql:1:10');
  assert(!switched.api.expired(completed('sql:1:10')));
});
test('blocked browser storage still protects the running document and redirects', () => {
  const f = fixture({blocked: true});
  assert(f.api.expired(completed('sql:1:10')));
  f.api.close('sql:1:10');
  assert.deepEqual(f.redirects, ['/listprod#renovations']);
});

test('aftermath handoff carries the spell caster rather than the Prism winner', () => {
  const f = fixture();
  f.api.close('sql:1:10', {caster_name:'Urgash',origin_id:'customer:2'});
  assert.deepEqual(JSON.parse(f.storage.get('gruk-aftermath-caster')), {cue_id:'sql:1:10',name:'Urgash'});
});
