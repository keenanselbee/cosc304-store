// Reuse approved Delay Orc assets without changing the workshop or plugin takes.
// node scripts/import-auction-audio.cjs [path-to-delay-orc]
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto'), assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..'), source = path.resolve(process.argv.slice(2).find(arg => !arg.startsWith('--')) || path.join(root, '../delay-orc'));
const unsoldOnly = process.argv.includes('--unsold-only');
const ronniOnly = process.argv.includes('--ronni-only');
const prismOnly = process.argv.includes('--prism-only');
const wishOnly = process.argv.includes('--wish-only');
const bookOnly = process.argv.includes('--book-only');
const partial = unsoldOnly || ronniOnly || prismOnly || wishOnly || bookOnly;
assert([unsoldOnly, ronniOnly, prismOnly, wishOnly, bookOnly].filter(Boolean).length <= 1, 'Choose one partial import');
const out = path.join(root, 'static/audio/auction'), masters = path.join(root, 'assets/audio/masters/auction');
const read = file => JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
const sourceData = name => read(path.join(source, 'assets', name, 'manifest.json'));
const catalogue = read(path.join(root, 'gruk/database/auction-catalogue.json'));
const rate = 24000, manifest = partial ? read(path.join(out, 'manifest.json')) : {version: 1, lines: [], effects: {}, crowd: null};
const provenance = partial ? read(path.join(root, 'assets/audio/auction-voices-source.json')) : {source: 'Keenan\'s Delay Orc workshop', date: '2026-12-03',
  selections: {gruk: 'A little lower; six intentions at 60%', ronni: 'feminine-v2 spectral',
    book: 'Unbound legion', sheep: 'Indignant bleat', dragon: 'Storm of the elder dragon (approved December 3)',
    cube: 'Pocket companion', crowd: 'Approved creature mix; current auction celebration duration', grail: '15%, no speech ducking'}, assets: []};
const lineOrder = new Map(manifest.lines.map((line, index) => [line.id, index]));
const assetOrder = new Map(provenance.assets.map((asset, index) => [asset.file, index]));
function writePartial() {
  manifest.lines.sort((a, b) => (lineOrder.get(a.id) ?? Infinity) - (lineOrder.get(b.id) ?? Infinity));
  provenance.assets.sort((a, b) => (assetOrder.get(a.file) ?? Infinity) - (assetOrder.get(b.file) ?? Infinity));
  fs.writeFileSync(path.join(out, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
  fs.writeFileSync(path.join(root, 'assets/audio/auction-voices-source.json'), JSON.stringify(provenance, null, 2) + '\n');
}
fs.mkdirSync(out, {recursive: true}); fs.mkdirSync(masters, {recursive: true});
const hash = data => crypto.createHash('sha256').update(data).digest('hex');
function record(file, bytes, origin, extra = {}) {
  provenance.assets.push({file: 'static/audio/auction/' + file, source: origin, sha256: hash(bytes), ...extra});
}
function copy(url, file) {
  const bytes = fs.readFileSync(path.join(source, 'dist', url));
  fs.writeFileSync(path.join(out, file), bytes); record(file, bytes, 'delay-orc/dist/' + url);
  return '/static/audio/auction/' + file;
}
function pcm(url) {
  const b = fs.readFileSync(path.join(source, 'dist', url));
  assert.equal(b.toString('ascii', 0, 4), 'RIFF'); assert.equal(b.readUInt16LE(20), 1);
  assert.equal(b.readUInt16LE(22), 1); assert.equal(b.readUInt32LE(24), rate); assert.equal(b.readUInt16LE(34), 16);
  return Float64Array.from({length: (b.length - 44) / 2}, (_, i) => b.readInt16LE(44 + i * 2) / 32768);
}
function sample(a, position) {
  const i = Math.floor(position), u = position - i;
  return i < 0 || i >= a.length - 1 ? 0 : a[i] * (1 - u) + a[i + 1] * u;
}
function save(id, samples, origin) {
  let peak = 0; for (const x of samples) { assert(Number.isFinite(x)); peak = Math.max(peak, Math.abs(x)); }
  const gain = peak > .56 ? .56 / peak : 1, bytes = Buffer.alloc(44 + samples.length * 2);
  bytes.write('RIFF'); bytes.writeUInt32LE(bytes.length - 8, 4); bytes.write('WAVEfmt ', 8); bytes.writeUInt32LE(16, 16);
  bytes.writeUInt16LE(1, 20); bytes.writeUInt16LE(1, 22); bytes.writeUInt32LE(rate, 24); bytes.writeUInt32LE(rate * 2, 28);
  bytes.writeUInt16LE(2, 32); bytes.writeUInt16LE(16, 34); bytes.write('data', 36); bytes.writeUInt32LE(samples.length * 2, 40);
  for (let i = 0; i < samples.length; i++) {
    const edge = Math.min(1, i / 120, (samples.length - 1 - i) / 180);
    bytes.writeInt16LE(Math.round(samples[i] * gain * edge * 32767), 44 + i * 2);
  }
  fs.writeFileSync(path.join(out, id + '.wav'), bytes); fs.writeFileSync(path.join(masters, id + '.wav'), bytes);
  record(id + '.wav', bytes, origin, {seconds: samples.length / rate});
  return '/static/audio/auction/' + id + '.wav';
}
const speech = sourceData('speech'), planner = require(path.join(source, 'dist/speech-plan.js'));
const grukBank = Object.fromEntries(speech.bank.map(c => [c.id, pcm(c.url)]));
provenance.grukSources = speech.bank.map(c => ({file: c.url, sha256: hash(fs.readFileSync(path.join(source, 'dist', c.url)))}));
function gruk(id, item, text, intent = 'casual', phrases = null) {
  let p = planner.plan(text, speech.bank, {intent, intensity: .6, seed: 17, pace: 1});
  if (phrases) {
    p = {duration: 0, events: [], wordEvents: []};
    phrases.forEach((phrase, index) => {
      const part = planner.plan(phrase, speech.bank, {intent, intensity: .6, seed: 17, pace: 1});
      const offset = p.duration;
      p.events.push(...part.events.map(event => ({...event, at: event.at + offset})));
      p.wordEvents.push(...part.wordEvents.map(event => ({...event, at: event.at + offset})));
      p.duration += part.duration + (index < phrases.length - 1 ? .35 : 0);
    });
  }
  const audio = new Float64Array(Math.ceil(p.duration * rate));
  for (const e of p.events) {
    const input = grukBank[e.id], speed = e.playbackRate || 1, start = Math.round(e.at * rate);
    for (let i = 0; i < Math.ceil(input.length / speed) && start + i < audio.length; i++) audio[start + i] += sample(input, i * speed) * e.gain;
  }
  manifest.lines.push({id, item_slug: item, speaker: 'Gruk', text, intent, gain: .85,
    url: save(id, audio, 'Approved Gruk bank and delay-orc/dist/speech-plan.js'), seconds: audio.length / rate,
    words: p.wordEvents.map(e => ({at: e.at, word: e.word}))});
}
function bookClosing() {
  const book = sourceData('necronomicon'), profile = book.profiles.find(p => p.id === 'legion');
  const bank = Object.fromEntries(profile.bank.map(clip => [clip.id, pcm(clip.url)]));
  const text = catalogue.find(item => item.slug === 'necronomicon').lines.find(line => line.cue === 'sold').text;
  const words = [], events = [], tokens = text.split(/\s+/);
  let at = .12;
  tokens.forEach((word, i) => {
    const id = i === tokens.length - 1 ? 'omen' : /Mark|vermin|tomb/i.test(word) ? 'warning' : ['ah','oh','eh','hum'][i % 4];
    words.push({at, word}); events.push({at, id});
    at += .29 + (/[.,!?]$/.test(word) ? .34 : 0);
  });
  const duration = Math.max(...events.map(e => e.at + bank[e.id].length / rate)) + .15;
  const samples = new Float64Array(Math.ceil(duration * rate));
  for (const event of events) {
    const start = Math.round(event.at * rate);
    bank[event.id].forEach((value, i) => { if (start + i < samples.length) samples[start + i] += value; });
  }
  const id = 'book-sold';
  manifest.lines = manifest.lines.filter(line => line.id !== id);
  provenance.assets = provenance.assets.filter(asset => path.basename(asset.file) !== id + '.wav');
  manifest.lines.push({id, item_slug:'necronomicon', speaker:'Necronomicon', text, gain:.85,
    url:save(id, samples, 'Approved Delay Orc Unbound legion bank; final threat performance'), seconds:samples.length / rate, words});
}
function prismSpell() {
  const approved = fs.readFileSync(path.join(masters, 'necronomicon-command.wav'));
  assert.equal(approved.readUInt32LE(24), rate); assert.equal(approved.readUInt16LE(22), 1);
  manifest.lines = manifest.lines.filter(line => !line.id.startsWith('astral-prism-spell-'));
  provenance.assets = provenance.assets.filter(asset => !path.basename(asset.file).startsWith('astral-prism-spell-'));
  for (const [word, start] of [['BREAK.', 0], ['UNMAKE.', 1.4]]) {
    const key = word.slice(0, -1).toLowerCase();
    const id = `astral-prism-spell-book-${key}`;
    const samples = Float64Array.from({length:Math.round(1.32*rate)}, (_,i)=>approved.readInt16LE(44+2*(Math.round(start*rate)+i))/32768);
    manifest.lines.push({id, item_slug:'astral-prism', speaker:'Necronomicon', text:word, gain:.85,
      url:save(id,samples,'Approved Command spell; assets/audio/masters/auction/necronomicon-command.wav'), seconds:samples.length/rate,
      words:[{at:0,word}]});
  }
}
if (bookOnly) {
  bookClosing(); writePartial();
  console.log('Prepared Necronomicon closing threat; other performances preserved.');
  process.exit(0);
}
if (wishOnly) {
  const item = catalogue.find(item => item.slug === 'seven-wish-orbs');
  const ids = new Set(item.lines.map((line, i) => `${item.slug}-line-${i}`));
  manifest.lines = manifest.lines.filter(line => !ids.has(line.id));
  provenance.assets = provenance.assets.filter(asset => !ids.has(path.basename(asset.file, '.wav')));
  item.lines.forEach((line, i) => gruk(`${item.slug}-line-${i}`, item.slug, line.text,
    i === 1 ? 'pleased' : 'dismissive'));
  writePartial();
  console.log('Prepared wish-orb closing lines; other performances and effects preserved.');
  process.exit(0);
}
if (prismOnly) {
  const item = catalogue.find(item => item.slug === 'astral-prism');
  manifest.lines = manifest.lines.filter(line => line.item_slug !== item.slug);
  provenance.assets = provenance.assets.filter(asset => !path.basename(asset.file).startsWith('astral-prism-'));
  gruk(item.slug + '-introduction', item.slug, item.introduction, 'casual');
  gruk(item.slug + '-pitch', item.slug, item.sales_pitch, 'boastful');
  gruk(item.slug + '-unsold', item.slug, item.unsold_comment, 'dismissive');
  item.lines.forEach((line, i) => gruk(item.slug + '-line-' + i, item.slug, line.text, 'casual'));
  gruk(item.slug + '-cracking', item.slug, 'No. No opening. Gruk specifically paid for sealed.', 'suspicious');
  gruk(item.slug + '-departure', item.slug, 'Oh, that bad. EVERY ORC FOR THEMSELF! Gruk outta here!', 'excited',
    ['Oh, that bad.', 'EVERY ORC FOR THEMSELF!', 'Gruk outta here!']);
  prismSpell();
  writePartial();
  console.log('Prepared Astral Prism performances; existing voices and effects preserved.');
  process.exit(0);
}
if (unsoldOnly) {
  const ids = new Set(catalogue.map(item => item.slug + '-unsold'));
  manifest.lines = manifest.lines.filter(line => !ids.has(line.id));
  provenance.assets = provenance.assets.filter(asset => !ids.has(path.basename(asset.file, '.wav')));
  for (const item of catalogue) if (item.unsold_comment)
    gruk(item.slug + '-unsold', item.slug, item.unsold_comment, 'dismissive');
  writePartial();
  console.log('Prepared unsold comments; existing performances and effects preserved.');
  process.exit(0);
}
if (!ronniOnly) for (const item of catalogue) {
  if (item.unsold_comment) gruk(item.slug + '-unsold', item.slug, item.unsold_comment, 'dismissive');
  gruk(item.slug + '-introduction', item.slug, item.introduction, item.slug === 'thundergrumble' ? 'excited' : 'casual');
  gruk(item.slug + '-pitch', item.slug, item.sales_pitch, 'boastful');
  if (item.speaker === 'Gruk' && item.slug !== 'wabbajack') (item.lines || []).forEach((line, i) =>
    gruk(item.slug + '-line-' + i, item.slug, line.text,
      item.slug === 'seven-wish-orbs' && i === 1 ? 'pleased' : line.cue === 'sold' ? 'dismissive' : 'casual'));
}
if (!ronniOnly) {
  gruk('astral-prism-cracking', 'astral-prism', 'No. No opening. Gruk specifically paid for sealed.', 'suspicious');
  gruk('astral-prism-departure', 'astral-prism', 'Oh, that bad. EVERY ORC FOR THEMSELF! Gruk outta here!', 'excited',
    ['Oh, that bad.', 'EVERY ORC FOR THEMSELF!', 'Gruk outta here!']);
  gruk('gruk-sold', '*', 'Sold. Good purchase. No refunds.', 'pleased');
  gruk('gruk-vanished', 'unobtainium', "Oh, so that's why it's called that. Keep your ears.", 'suspicious');
} else {
  manifest.lines = manifest.lines.filter(line => !line.id.startsWith('ronni-line-'));
  provenance.assets = provenance.assets.filter(asset => !path.basename(asset.file).startsWith('ronni-line-'));
}
const ronni = sourceData('ronni'), spectral = ronni.profiles.find(p => p.id === 'spectral');
const ronniItem = catalogue.find(i => i.slug === 'ronni-the-witch');
const bank = Object.fromEntries(spectral.bank.map(c => [c.id, pcm(c.url)]));
provenance.ronniSources = spectral.bank.map(c => ({file: c.url, sha256: hash(fs.readFileSync(path.join(source, 'dist', c.url)))}));
for (const [index, line] of ronniItem.lines.entries()) {
  const approved = ronni.lines.find(l => l.text === line.text), id = 'ronni-line-' + index;
  if (approved) {
    const clip = spectral.clips.find(c => c.lineId === approved.id);
    manifest.lines.push({id, item_slug: ronniItem.slug, speaker: 'Ronni', text: line.text, gain: .85,
      url: copy(clip.url, id + '.wav'), seconds: clip.seconds, words: approved.cues});
    continue;
  }
  // New performances reuse only the selected spectral bank. Preserve the three
  // approved complete performances byte-for-byte; do not regenerate Lama takes.
  let time = .16; const events = [], words = [];
  const tokens = line.text.split(/\s+/), vowels = ['eh', 'oo', 'ah', 'hum'];
  tokens.forEach((word, i) => {
    const last = i === tokens.length - 1;
    const sound = last ? 'fall' : /lowest|coins|presume|witch/i.test(word) ? 'warning' : vowels[(i + index) % vowels.length];
    words.push({at: time, word}); events.push({id: sound, at: time, gain: last ? 1.08 : .92});
    time += .32 + (word.replace(/[^a-z]/gi, '').length > 7 ? .12 : 0) + (/[.,!?]$/.test(word) ? .22 : 0);
  });
  const duration = Math.max(...events.map(e => e.at + bank[e.id].length / rate)) + .12;
  const audio = new Float64Array(Math.ceil(duration * rate));
  for (const e of events) { const start = Math.round(e.at * rate); for (let i = 0; i < bank[e.id].length; i++) audio[start + i] += bank[e.id][i] * e.gain; }
  manifest.lines.push({id, item_slug: ronniItem.slug, speaker: 'Ronni', text: line.text, gain: .85,
    url: save(id, audio, 'Approved Ronni spectral bank; new restrained performance'), seconds: audio.length / rate, words, review: true});
}
if (ronniOnly) {
  writePartial();
  console.log('Prepared Ronni lines; other performances and effects preserved.');
  process.exit(0);
}
const book = sourceData('necronomicon'), legion = book.profiles.find(p => p.id === 'legion');
for (const line of book.lines) {
  assert(catalogue.find(i => i.slug === 'necronomicon').lines.some(l => l.text === line.text && l.cue === line.cue));
  const clip = legion.clips.find(c => c.lineId === line.id), id = 'book-' + line.id;
  manifest.lines.push({id, item_slug: 'necronomicon', speaker: 'Necronomicon', text: line.text, gain: .85,
    url: copy(clip.url, id + '.wav'), seconds: clip.seconds, words: line.cues.map(c => ({at: c.at, word: c.word}))});
}
const sheep = sourceData('sheep');
bookClosing();
prismSpell();
for (const [text, file, seconds, words] of [
  ['Baa.', 'indignant-baa.wav', 1.42, [{at: .06, word: 'Baa.'}]],
  ['Sale final.', 'indignant-sale-final.wav', .99, [{at: .06, word: 'Sale'}, {at: .46, word: 'final.'}]],
]) {
  const id = 'sheep-' + file.replace('.wav', '');
  manifest.lines.push({id, item_slug: 'wabbajack', speaker: 'Sheep Gruk', text, gain: .65,
    url: copy('audio/sheep/' + file, id + '.wav'), seconds, words});
}
manifest.effects.elder = {url: copy('audio/dragon-balls/elder-storm-call.wav', 'elder-storm.wav'), gain: .45};
// Separately credited user-selected MP3; sources/hashes live in the notification record.
manifest.effects.deskKnock = {url: '/static/audio/auction/desk-knock.mp3', gain: .85};
manifest.effects.fireBurst = {url: '/static/audio/auction/brazier-fire-burst.mp3', gain: .64};
manifest.effects.fireRush = {url: '/static/audio/auction/brazier-fire-rush.mp3', gain: .56};
manifest.effects.elderArrival = {url: copy('audio/dragon-balls/juice-arrival.wav', 'elder-arrival.wav'), gain: .45};
manifest.effects.grail = {url: copy('audio/grail/holy-ahh-loop.wav', 'grail-loop.wav'), gain: .15};
for (const clip of sourceData('cube').clips.filter(c => c.id.startsWith('soft-')))
  manifest.effects[clip.id] = {url: copy(clip.url, 'cube-' + clip.id + '.wav'), gain: .45};
const crowd = sourceData('audience');
manifest.crowd = {...crowd, demos: [], provenance: undefined, saleSeconds: 2.45};
for (const clip of [...manifest.crowd.voices, ...manifest.crowd.beds]) clip.url = copy(clip.url, 'crowd-' + path.basename(clip.url));
const shock = sourceData('shock');
manifest.bidVoices = require('./import-bid-voices.cjs')(source);
manifest.shock = {selected: 'ripple', clips: shock.clips.map(c => ({...c, url: copy(c.url, 'shock-' + path.basename(c.url))}))};
for (const [input, output] of [['audience-plan.js', 'auction-crowd-plan.js'], ['audience-engine.js', 'auction-crowd-engine.js']]) {
  const bytes = fs.readFileSync(path.join(source, 'dist', input));
  // Once integrated, keep local adapter changes when refreshing audio assets.
  if (!fs.existsSync(path.join(root, 'static/js', output))) fs.writeFileSync(path.join(root, 'static/js', output), bytes);
  provenance.assets.push({file: 'static/js/' + output, source: 'delay-orc/dist/' + input, source_sha256: hash(bytes), note: 'Imported baseline; integration may adapt cancellation and duration controls.'});
}
fs.writeFileSync(path.join(out, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
fs.writeFileSync(path.join(root, 'assets/audio/auction-voices-source.json'), JSON.stringify(provenance, null, 2) + '\n');
console.log(`Prepared ${manifest.lines.length} dialogue performances, approved effects and bounded crowd sources.`);
