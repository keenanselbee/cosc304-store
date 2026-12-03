// Reproduce the listening comparison without replacing the approved live bank.
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const source = path.resolve(process.argv[2] || path.join(root, '../delay-orc'));
const output = path.join(root, 'tmp/vesh-auditions'), rate = 24000;
fs.mkdirSync(output, {recursive: true});
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const sources = [];
function read(base, file) {
  const bytes = fs.readFileSync(path.join(base, file));
  assert.equal(bytes.readUInt16LE(20), 1);
  assert.equal(bytes.readUInt16LE(22), 1);
  assert.equal(bytes.readUInt32LE(24), rate);
  assert.equal(bytes.readUInt16LE(34), 16);
  assert.equal(bytes.toString('ascii', 36, 40), 'data');
  sources.push({bank: base === source ? 'delay-orc' : 'cosc304-store', file, sha256: hash(bytes)});
  return Float64Array.from({length: (bytes.length - 44) / 2}, (_, i) => bytes.readInt16LE(44 + i * 2) / 32768);
}
function stats(pcm) {
  let peak = 0, energy = 0;
  for (const x of pcm) { assert(Number.isFinite(x)); peak = Math.max(peak, Math.abs(x)); energy += x * x; }
  return {seconds: pcm.length / rate, peak, rms: Math.sqrt(energy / pcm.length)};
}
function wav(pcm) {
  const bytes = Buffer.alloc(44 + pcm.length * 2);
  bytes.write('RIFF'); bytes.writeUInt32LE(bytes.length - 8, 4); bytes.write('WAVEfmt ', 8);
  bytes.writeUInt32LE(16, 16); bytes.writeUInt16LE(1, 20); bytes.writeUInt16LE(1, 22);
  bytes.writeUInt32LE(rate, 24); bytes.writeUInt32LE(rate * 2, 28);
  bytes.writeUInt16LE(2, 32); bytes.writeUInt16LE(16, 34); bytes.write('data', 36);
  bytes.writeUInt32LE(pcm.length * 2, 40);
  pcm.forEach((x, i) => { assert(Math.abs(x) < 1); bytes.writeInt16LE(Math.round(x * 32767), 44 + i * 2); });
  return bytes;
}
const vowel = read(source, 'dist/audio/ronni/composed-sound-eh.wav');
const profiles = [
  {id: 'subtle', name: 'Subtle disguise', description: 'A lighter voice with a restrained, low finish.', speed: 1.04, cut: 4600, rough: .045, wobble: .003, pitch: -.06, duration: .33},
  {id: 'medium', name: 'Medium disguise', description: 'Recommended starting point: deliberately husky, with a lighter voice underneath.', speed: .94, cut: 3800, rough: .13, wobble: .008, pitch: -.10, duration: .36},
  {id: 'exaggerated', name: 'Exaggerated disguise', description: 'More obvious effort to sound gruff: lower, rougher and slightly strained.', speed: .84, cut: 3200, rough: .24, wobble: .012, pitch: -.14, duration: .39},
];
function render(profile, take) {
  const count = Math.round(profile.duration * rate), pcm = new Float64Array(count + Math.round(.065 * rate));
  let pos = 0, low = 0, high = 0, previous = 0;
  const lp = 1 - Math.exp(-2 * Math.PI * profile.cut / rate), hp = Math.exp(-2 * Math.PI * 120 / rate);
  for (let i = 0; i < count; i++) {
    const j = Math.floor(pos), u = i / count;
    const x = j >= vowel.length - 1 ? 0 : vowel[j] * (1 - pos + j) + vowel[j + 1] * (pos - j);
    pos += profile.speed * [.97, 1, 1.035][take] *
      (1 + profile.pitch * u + profile.wobble * Math.sin(2 * Math.PI * 11 * i / rate));
    high = hp * (high + x - previous); previous = x; low += lp * (high - low);
    const body = low * (1 - profile.rough) + Math.tanh(low * 3.2) * profile.rough;
    const envelope = Math.max(0, Math.min(1, i / (rate * .008), (count - 1 - i) / (rate * .055)));
    pcm[i] = body * envelope * (1 - .18 * u);
  }
  const measured = stats(pcm);
  assert(measured.rms > .001, 'Source produced silence');
  const gain = Math.min(.82 / measured.peak, .22 / measured.rms);
  for (let i = 0; i < pcm.length; i++) pcm[i] *= gain;
  pcm[0] = pcm[pcm.length - 1] = 0;
  return pcm;
}
const clips = [], cards = [];
function save(id, pcm) {
  const bytes = wav(pcm);
  fs.writeFileSync(path.join(output, id + '.wav'), bytes);
  clips.push({id, file: id + '.wav', sha256: hash(bytes), ...stats(pcm)});
  return bytes;
}
function card(id, name, description, takes) {
  const gap = Math.round(rate * .4), combined = new Float64Array(takes.reduce((n, p) => n + p.length, 0) + gap * 2);
  let offset = 0;
  takes.forEach((pcm, index) => { save(id + '-' + (index + 1), pcm); combined.set(pcm, offset); offset += pcm.length + gap; });
  const bytes = save(id + '-all', combined);
  cards.push(`<article${id === 'exaggerated' ? ' class="recommended"' : ''}><h2>${name}</h2><p>${description}</p>
    <audio controls preload="metadata" aria-label="${name} - three takes" src="data:audio/wav;base64,${bytes.toString('base64')}"></audio></article>`);
}
card('original', 'Original Vesh', 'The former masculine call, preserved for comparison.', [1, 2, 3].map(take => read(root, `static/audio/auction/bid-elf-masculine-${take}.wav`)));
for (const profile of profiles) card(profile.id, profile.name, profile.description, [0, 1, 2].map(take => render(profile, take)));
fs.writeFileSync(path.join(output, 'manifest.json'), JSON.stringify({status: 'Listening comparison - exaggerated disguise selected', sampleRate: rate, profiles, sources, clips}, null, 2) + '\n');
fs.writeFileSync(path.join(output, 'index.html'), `<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vesh - disguised bid voice auditions</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#160f09;color:#f8e5bd;font:18px/1.5 Georgia,serif}
main{max-width:950px;margin:auto;padding:32px 20px}h1{font-size:32px;color:#eacb80;line-height:1.2}
.intro{max-width:720px}.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin-top:28px}
article{padding:22px;border:1px solid #947236;border-radius:8px;background:#281c10}
article.recommended{border:2px solid #eacb80;padding:21px}h2{font-size:23px;margin:0 0 12px}
article p{min-height:81px;margin:0 0 18px}audio{width:100%;height:44px;color-scheme:dark}
audio:focus-visible{outline:3px solid #eacb80;outline-offset:5px}.note{font-size:15px;color:#d2ba8d}
@media(max-width:600px){.cards{grid-template-columns:1fr}article p{min-height:0}}
</style><main><h1>Vesh's disguised bid voice</h1>
<p class="intro">Three directions for an elf trying to sound gruffer. Each player contains three short takes, separated by a pause. Start with Original Vesh, then compare the disguises at the same device volume.</p>
<p class="note">Exaggerated disguise is the approved auction voice. This comparison does not install sounds. All audio is included in this page and works offline.</p>
<section class="cards" aria-label="Voice comparisons">${cards.join('\n')}</section>
<p class="note">Derived from the existing Delay Orc nonspectral feminine vowel bank. Exaggerated disguise was selected for Vesh; the original call remains available to elf customer characters.</p></main>
<script>document.querySelectorAll('audio').forEach(player=>player.addEventListener('play',()=>document.querySelectorAll('audio').forEach(other=>{if(other!==player)other.pause();})));</script></html>`);
console.log(JSON.stringify({page: path.join(output, 'index.html'), clips: clips.length, peak: Math.max(...clips.map(c => c.peak)), sources: sources.length}));
