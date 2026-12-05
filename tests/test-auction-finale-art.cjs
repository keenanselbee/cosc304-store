const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

function fixture() {
  const requests = [], people = [], events = new Map();
  class Sprite {
    constructor(source) { this.attributes = new Map([['src', source]]); this.style = {filter: 'brightness(.75)'}; this.isConnected = true; }
    get src() { return this.attributes.get('src'); }
    set src(value) { this.attributes.set('src', value); }
    getAttribute(key) { return this.attributes.get(key); }
    setAttribute(key, value) { this.attributes.set(key, value); }
    hasAttribute(key) { return this.attributes.has(key); }
    removeAttribute(key) { this.attributes.delete(key); }
  }
  class Image {
    decode() { return new Promise((resolve, reject) => requests.push({image: this, resolve, reject})); }
  }
  const room = {querySelectorAll: () => people, addEventListener: (name, fn) => events.set(name, fn)};
  const window = {};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../static/js/auction-finale-art.js'), 'utf8'), {
    window, document: {querySelector: () => room}, Image, URL,
    location: {href: 'https://example.test/auction', origin: 'https://example.test'},
  });
  function add(name = 'morg', gruk = false) {
    const sprite = new Sprite(`/static/images/auction/${gruk ? 'gruk' : 'characters/stylized'}/${name}.webp`);
    people.push(sprite); return sprite;
  }
  async function drain(fail = false) {
    let finished = 0;
    while (finished < requests.length) {
      for (const request of requests.slice(finished)) { finished++; fail ? request.reject(new Error('offline')) : request.resolve(); }
      await new Promise(setImmediate);
    }
  }
  return {api: window.auctionFinaleArt, requests, add, drain, events, people};
}

test('loads nothing before Prism; limits concurrency and deduplicates 100 audience members', async () => {
  const f = fixture();
  for (let i = 0; i < 100; i++) f.add();
  assert.equal(f.requests.length, 0);
  f.api.prepare();
  assert.equal(f.requests.length, 4);
  await f.drain();
  assert.equal(f.requests.length, 5); // Four finale poses, one audience image.
  assert(f.people.every(p => !p.src.includes('/dark/')));
  f.api.setDark(true); await f.drain();
  assert(f.people.every(p => p.src.endsWith('/dark/morg.webp') && p.style.filter === 'none'));
  f.api.setDark(false);
  assert(f.people.every(p => !p.src.includes('/dark/') && p.style.filter === 'brightness(.75)'));
});

test('cold failed assets keep visible originals with a consistent dim fallback', async () => {
  const f = fixture(), sprite = f.add();
  f.api.setDark(true);
  assert.equal(sprite.style.filter, 'brightness(.38) saturate(.35)');
  await f.drain(true);
  assert(!sprite.src.includes('/dark/'));
  assert(!sprite.hasAttribute('data-finale-dark-art'));
});

test('cleanup prevents late decodes from recolouring the next round', async () => {
  const f = fixture(), sprite = f.add();
  f.api.setDark(true); f.api.setDark(false); await f.drain();
  assert(!sprite.src.includes('/dark/'));
  assert.equal(sprite.style.filter, 'brightness(.75)');
});

test('new Gruk poses and audience arrivals use dark art and restore on cleanup', async () => {
  const f = fixture();
  f.api.setDark(true); await f.drain();
  const gruk = f.add('duck-a', true);
  f.events.get('gruk-pose-change')(); await f.drain();
  assert(gruk.src.endsWith('/dark/duck-a.webp'));
  const newcomer = f.add('zug');
  f.events.get('auction-audience-rendered')(); await f.drain();
  assert(newcomer.src.endsWith('/dark/zug.webp'));
  f.api.setDark(false);
  assert(!gruk.src.includes('/dark/'));
  assert(!newcomer.src.includes('/dark/'));
});
