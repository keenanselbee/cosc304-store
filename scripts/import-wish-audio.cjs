// Import approved effects only. Run with the path to Keenan's delay-orc repo.
// No dialogue, dragon call, or full scene mix is copied.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const sourceRoot = process.argv[2];
if (!sourceRoot) throw new Error('Usage: node scripts/import-wish-audio.cjs <delay-orc directory>');
const root = path.resolve(__dirname, '..');
const manifestPath = path.join(root, 'assets/audio/wish-dragon-source.json');
const sourceManifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
const assets = [];
for (const [source, name, cue, gain, speed] of [
  ['juice-charge.wav', 'wish-charge.wav', 0, .45, 1],
  ['juice-puff.wav', 'wish-juice-puff.wav', 6, .35, 1],
  ['energy-solar-crashes.wav', 'wish-solar-scatter.wav', 6.5, .45, 2.8 / 2.75]
]) {
  const relative = sourceManifest.assets.find(asset => asset.file === `static/audio/${name}`)?.source;
  assert(relative && path.basename(relative) === source, 'Source manifest must identify the expected effect');
  const data = fs.readFileSync(path.join(sourceRoot, relative));
  assert.equal(data.toString('ascii', 0, 4), 'RIFF');
  assert.equal(data.toString('ascii', 36, 40), 'data');
  assert.equal(data.readUInt16LE(20), 1);
  assert.equal(data.readUInt16LE(34), 16);
  const file = `static/audio/${name}`;
  fs.writeFileSync(path.join(root, file), data);
  const hash = b => crypto.createHash('sha256').update(b).digest('hex');
  assert.equal(hash(fs.readFileSync(path.join(root, file))), hash(data));
  assets.push({file, source: relative, sha256: hash(data),
    seconds: (data.length - 44) / data.readUInt32LE(28),
    sample_rate: data.readUInt32LE(24), channels: data.readUInt16LE(22),
    cue_seconds: cue, browser_gain: gain, playback_rate: speed});
}
// Isolate the non-vocal part of render-dragon-gag.cjs's arrival formula.
// Deliberately omit its sampled `deep` dragon-call term.
const rate = 24000, seconds = 2, data = Buffer.alloc(44 + rate * seconds * 2);
data.write('RIFF'); data.writeUInt32LE(data.length - 8, 4);
data.write('WAVEfmt ', 8); data.writeUInt32LE(16, 16);
data.writeUInt16LE(1, 20); data.writeUInt16LE(1, 22);
data.writeUInt32LE(rate, 24); data.writeUInt32LE(rate * 2, 28);
data.writeUInt16LE(2, 32); data.writeUInt16LE(16, 34);
data.write('data', 36); data.writeUInt32LE(data.length - 44, 40);
let seed = 701, noise = 0;
for (let i = 0; i < rate * seconds; i++) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  noise += .07 * (seed / 4294967296 * 2 - 1 - noise);
  const t = i / rate;
  const sample = (.13 * Math.sin(2 * Math.PI * 49 * t) + .1 * noise)
    * Math.exp(-t * 7) * Math.min(1, t / .01);
  data.writeInt16LE(Math.round(sample * 32767), 44 + i * 2);
}
const file = 'static/audio/wish-arrival-rumble.wav';
fs.writeFileSync(path.join(root, file), data);
assets.push({file, source: 'scripts/render-dragon-gag.cjs: non-vocal arrival component',
  sha256: crypto.createHash('sha256').update(data).digest('hex'),
  seconds, sample_rate: rate, channels: 1, cue_seconds: 2, browser_gain: .45,
  processing: 'Recreated only the original 49 Hz and filtered-noise transient; excluded the deep dragon-call layer.'});
fs.writeFileSync(manifestPath, JSON.stringify({
  name: 'Wish-dragon effects with Solar torrent', date: '2026-12-03',
  source_project: 'Keenan’s delay-orc', source_manifest: sourceManifest.source_manifest,
  renderers: ['scripts/render-dragon-gag.cjs', 'scripts/render-dragon-energy-variants.cjs'],
  credit: 'Original procedural synthesis in Keenan’s delay-orc with OpenAI Codex assistance. No soundtrack or game recordings. No Gruk or dragon voice effects imported.',
  ai_tool_url: 'https://openai.com/codex/',
  processing: 'Three isolated effects copied byte-for-byte. Solar torrent plus crashes plays 1.01818 times faster to fit the 2.75-second scatter. Browser volume and cancellation apply to all effects. Arrival is the non-vocal component only.',
  assets
}, null, 2) + '\n');
console.log('Imported three verified effects and rendered the non-vocal arrival rumble.');
