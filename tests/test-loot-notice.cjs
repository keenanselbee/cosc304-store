const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function page(latest = 0) {
  const storage = new Map(), handlers = {}, classes = new Set();
  const config = {actor_id: 'customer:9', scope: 'sql:1', latest};
  const key = 'gruk-loot-notice:sql:1:customer:9';
  const popup = {open: false, addEventListener(name, fn) { handlers[name] = fn; }};
  const link = {getAttribute() { return null; }, addEventListener() {}, classList: {
    add(value) { classes.add(value); }, remove(...values) { values.forEach(value => classes.delete(value)); },
    toggle(value, enabled) { enabled ? classes.add(value) : classes.delete(value); },
  }};
  const nodes = {'#loot-notice-config': {textContent: JSON.stringify(config)},
    '[data-loot-link]': link, '#auction-room': {}};
  const window = {addEventListener() {}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/js/loot-notice.js'), 'utf8'), {
    window, document: {querySelector: selector => nodes[selector], querySelectorAll: () => [popup]},
    localStorage: {getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value)},
    matchMedia: () => ({matches: true}), setTimeout() {}, clearTimeout() {},
  });
  return {loot: window.auctionLoot, popup, classes,
    close() { popup.open = false; handlers.close(); },
    saved() { return JSON.parse(storage.get(key) || '{"latest":0}'); }};
}

test('SQL award sequence is independent of round IDs and ignores other owners', () => {
  const view = page();
  view.loot.notify({award_id: 2, round_id: 500, outcome: 'sold', winner_id: 'customer:9'});
  assert.equal(view.saved().latest, 2);
  view.loot.notify({award_id: 3, round_id: null, outcome: 'sold', winner_id: 'customer:9'});
  assert.equal(view.saved().latest, 3);
  view.loot.notify({award_id: 4, round_id: 501, outcome: 'sold', winner_id: 'customer:10'});
  view.loot.notify({round_id: 502, outcome: 'vanished', winner_id: 'customer:9'});
  assert.equal(view.saved().latest, 3);
});

test('current award notification waits for its popup and legacy rehearsal IDs still work', () => {
  const view = page(7);
  const award = {award_id: 7, round_id: 100, outcome: 'sold', winner_id: 'customer:9'};
  view.loot.restore(award);
  assert.equal(view.saved().latest, 0);
  view.popup.open = true;
  view.loot.notify(award);
  assert.equal(view.saved().latest, 0);
  view.close();
  assert.equal(view.saved().latest, 7);
  view.loot.notify({round_id: 8, outcome: 'sold', winner_id: 'customer:9'});
  assert.equal(view.saved().latest, 8);
  view.loot.stop();
  view.loot.notify({award_id: 9, round_id: 101, outcome: 'sold', winner_id: 'customer:9'});
  assert.equal(view.saved().latest, 8);
});
