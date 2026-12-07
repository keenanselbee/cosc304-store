const {test} = require('node:test');
const assert = require('node:assert/strict');
const {resolve, mount} = require('../static/js/auction-lineup.js');
const items = ['thundergrumble', 'affectionate-cube', 'unobtainium', 'devil-fruit',
  'ronni-the-witch', 'seven-wish-orbs', 'necronomicon', 'wabbajack', 'holy-grail', 'astral-prism']
  .map((slug, index) => ({slug, position: index + 1}));
const state = (slug, extra = {}) => ({lineup_position: items.find(x => x.slug === slug)?.position || 1,
  round: slug ? {item: {slug}} : null, ...extra});

test('normal progress, empty waiting and a reset use the authoritative position', () => {
  assert.deepEqual(resolve(state('thundergrumble'), items), {current: 'thundergrumble', next: 'affectionate-cube'});
  assert.deepEqual(resolve(state(null, {lineup_position: 7}), items), {current: '', next: 'necronomicon'});
  assert.equal(resolve(state(null), items).next, 'thundergrumble');
  // Enabled SQL positions need not be consecutive.
  assert.equal(resolve(state('affectionate-cube'), items.filter(x => x.slug !== 'unobtainium')).next, 'devil-fruit');
});
test('manual queues, repeats, finale override and cancellation preserve the current item', () => {
  assert.deepEqual(resolve(state('ronni-the-witch', {next_item_slug: 'astral-prism'}), items),
    {current: 'ronni-the-witch', next: 'astral-prism'});
  assert.equal(resolve(state('ronni-the-witch', {next_item_slug: 'necronomicon'}), items).next, 'necronomicon');
  assert.deepEqual(resolve(state('ronni-the-witch', {next_item_slug: 'ronni-the-witch'}), items),
    {current: 'ronni-the-witch', next: 'ronni-the-witch'});
  assert.equal(resolve(state('ronni-the-witch'), items).next, 'seven-wish-orbs');
  assert.equal(resolve(state('astral-prism', {next_item_slug: 'ronni-the-witch'}), items).next, '');
});
test('gathering shows the selected item now, then advances or follows a pending demo jump', () => {
  const gathering = state(null, {upcoming_item: {slug: 'affectionate-cube'}, next_item_slug: 'affectionate-cube'});
  assert.deepEqual(resolve(gathering, items), {current: 'affectionate-cube', next: 'unobtainium'});
  assert.equal(resolve({...gathering, demo_jump_pending: true, next_item_slug: 'ronni-the-witch'}, items).next, 'ronni-the-witch');
  assert.equal(resolve(state('holy-grail', {demo_jump_pending: true}), items).next, 'astral-prism');
});
test('three slots handle queued repeats and boundaries without mutations on identical polls', () => {
  let mutations = 0;
  const nodes = ['previous', 'current', 'next'].map(slot => ({dataset: {slot},
    classList: {toggle() {mutations++;}}, setAttribute() {mutations++;}, removeAttribute() {mutations++;},
    tip: {}, label: {}, icon: {style: {setProperty() {mutations++;}}},
    querySelector(selector) {return selector === '[role=tooltip]' ? this.tip
      : selector === '.auction-lineup-label' ? this.label : this.icon;}}));
  const update = mount({querySelectorAll: () => nodes, addEventListener() {},
    querySelector: () => ({textContent: JSON.stringify(items.map((item, icon) => ({...item, icon, name: item.slug})))})});
  update(state('ronni-the-witch'));
  const first = mutations;
  for (let i = 0; i < 100; i++) update(state('ronni-the-witch', {server_time: i, roster: []}));
  assert.equal(mutations, first);
  assert.equal(nodes[0].dataset.slug, 'devil-fruit');
  assert.equal(nodes[1].tip.textContent, 'Current: ronni-the-witch');
  assert.equal(nodes[2].tip.textContent, 'Next: seven-wish-orbs');
  update(state('ronni-the-witch', {next_item_slug: 'astral-prism'}));
  assert.equal(nodes[2].tip.textContent, 'Queued next: astral-prism');
  update(state('ronni-the-witch', {next_item_slug: 'ronni-the-witch'}));
  assert.equal(nodes[1].dataset.slug, nodes[2].dataset.slug);
  assert.equal(nodes[2].label.textContent, 'Queued next');
  update(state('thundergrumble'));
  assert.equal(nodes[0].disabled, true);
  assert.equal(nodes[0].icon.hidden, true);
  assert.equal(nodes[0].label.textContent, 'Start');
  update(state('astral-prism'));
  assert.equal(nodes[0].dataset.slug, 'holy-grail');
  assert.equal(nodes[2].disabled, true);
  assert.equal(nodes[2].icon.hidden, true);
  assert.equal(nodes[2].label.textContent, 'End');
});
