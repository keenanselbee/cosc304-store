// Sound-design auditions. --apply publishes the approved Reality ripper ending.
// Original deterministic synthesis, no recordings, services or dependencies.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const out = path.join(root, 'assets/design/prism-sound/roar-previews');
const rate = 24000, seconds = 15, count = rate * seconds, tau = Math.PI * 2;
fs.mkdirSync(out, {recursive:true});
function readWave(file) {
  const b = fs.readFileSync(file);
  assert.equal(b.toString('ascii', 0, 4), 'RIFF');
  let format, data;
  for (let pos = 12; pos + 8 <= b.length;) {
    const size = b.readUInt32LE(pos + 4), type = b.toString('ascii', pos, pos + 4);
    if (type === 'fmt ') format = b.subarray(pos + 8, pos + 8 + size);
    if (type === 'data') data = b.subarray(pos + 8, pos + 8 + size);
    pos += 8 + size + (size % 2);
  }
  assert(format && data);
  assert.equal(format.readUInt16LE(0), 1); assert.equal(format.readUInt16LE(2), 2);
  assert.equal(format.readUInt32LE(4), rate); assert.equal(format.readUInt16LE(14), 16);
  assert.equal(data.length, count * 4);
  return [0, 1].map(ch => Float64Array.from({length:count}, (_, i) => data.readInt16LE(i * 4 + ch * 2) / 32768));
}
function noise(seed) {
  return () => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 2147483648 - 1; };
}
function band(seed, low, high, speed, q) {
  const random = noise(seed), result = new Float64Array(count);
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0, b0, a1, a2;
  for (let i = 0; i < count; i++) {
    if (i % 120 === 0) {
      const f = low * (high / low) ** (.5 + .5 * Math.sin(tau * speed * i / rate + seed));
      const w = tau * f / rate, alpha = Math.sin(w) / (2 * q);
      b0 = alpha / (1 + alpha); a1 = -2 * Math.cos(w) / (1 + alpha); a2 = (1 - alpha) / (1 + alpha);
    }
    const x = random(), y = b0 * (x - x2) - a1 * y1 - a2 * y2;
    x2 = x1; x1 = x; y2 = y1; y1 = y; result[i] = y;
  }
  return result;
}
function wav(file, channels, start = 0) {
  const frames = count - start, b = Buffer.alloc(44 + frames * 4);
  b.write('RIFF'); b.writeUInt32LE(b.length - 8, 4); b.write('WAVEfmt ', 8);
  b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(2, 22);
  b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate * 4, 28); b.writeUInt16LE(4, 32); b.writeUInt16LE(16, 34);
  b.write('data', 36); b.writeUInt32LE(frames * 4, 40);
  for (let i = 0; i < frames; i++) for (let ch = 0; ch < 2; ch++) {
    const v = channels[ch][i + start]; assert(Number.isFinite(v) && Math.abs(v) < 1);
    const edge = start ? Math.min(1, i / (rate * .025)) : 1;
    b.writeInt16LE(Math.round(v * edge * 32767), 44 + i * 4 + ch * 2);
  }
  fs.writeFileSync(path.join(out, file), b);
}
const configs = [
  {id:'a-devouring-maw', name:'A. Devouring maw', body:1.7, air:.65, tear:.23, grit:1.4,
    description:'A deep, throaty roar with an inward pull. Weight and menace, less high-frequency tearing.'},
  {id:'b-reality-ripper', name:'B. Reality ripper', body:.65, air:1.45, tear:.85, grit:2.5,
    description:'A harsher, rushing tear through the room. More violent wind and snapping texture, less creature-like.'},
  {id:'c-world-devourer', name:'C. World devourer', body:1.35, air:1.15, tear:.47, grit:1.9,
    description:'Recommended direction: the throat of A inside the destructive wind of B. Builds into the final expansion.'},
];
const baseFile = path.join(root, 'assets/audio/masters/auction/annihilation-storm-base.wav');
const base = readWave(baseFile);
// A second, resonant wind voice builds through the collapse and final expansion.
// Bake it into the existing stereo track: no extra browser source or decoder.
const howlLow = band(811, 190, 620, .14, 3.2);
const howlHigh = band(812, 540, 1450, .21, 2.4);
const howl = [new Float64Array(count), new Float64Array(count)];
let howlEnergy = 0;
for (let i = 0; i < count; i++) {
  const t = i / rate, rise = Math.min(1, Math.max(0, (t - .5) / 3));
  const growth = .45 + .55 * Math.min(1, t / 13);
  const env = rise * growth * Math.min(1, (count - 1 - i) / (rate * .08));
  const gust = .75 + .15 * Math.sin(tau * .43 * t) + .1 * Math.sin(tau * .79 * t);
  const v = (howlLow[i] + .7 * howlHigh[i]) * env * gust;
  const pan = .28 * Math.sin(tau * .23 * t);
  howl[0][i] = v * (.85 + pan); howl[1][i] = v * (.85 - pan);
  if (t >= 5 && t < 14.9) howlEnergy += howl[0][i] ** 2 + howl[1][i] ** 2;
}
const howlGain = .065 / Math.sqrt(howlEnergy / (2 * 9.9 * rate));
const results = [];
for (const [index, config] of configs.entries()) {
  const low = band(720 + index, 65, 230, .19, .75);
  const air = band(730 + index, 230, 1600, .31, .6);
  const tear = band(740 + index, 900, 3400, .63, .7);
  const roar = [new Float64Array(count), new Float64Array(count)];
  let phase = 0;
  for (let i = Math.floor(10.7 * rate); i < count; i++) {
    const t = i / rate, age = Math.max(0, t - 10.7), growth = Math.min(1, age / 3.65);
    // Rises into the last expansion, stays audible until the final 80ms blackout.
    const env = Math.min(1, age / .7) * (.25 + .75 * growth ** 1.3) * Math.min(1, (count - 1 - i) / (rate * .08));
    const frequency = 67 - 19 * growth + 5 * Math.sin(tau * 2.1 * age);
    phase += tau * frequency / rate;
    const throat = (.19 * Math.sin(phase) + .12 * Math.sin(phase * 2) + .07 * Math.sin(phase * 3))
      * (.7 + .3 * Math.sin(tau * 23 * age));
    const rasp = Math.tanh((low[i] + .3 * throat) * config.grit);
    const pulse = .78 + .13 * Math.sin(tau * 7.7 * age) + .09 * Math.sin(tau * 13.1 * age);
    const v = (config.body * rasp + config.air * air[i] + config.tear * tear[i]) * env * pulse;
    // A stable shared centre retains impact on laptop/mono speakers.
    const pan = .1 * Math.sin(tau * .37 * age);
    roar[0][i] = v * (.9 + pan); roar[1][i] = v * (.9 - pan);
  }
  let energy = 0, peak = 0;
  for (const channel of roar) for (let i = 13 * rate; i < 14.9 * rate; i++) energy += channel[i] ** 2;
  for (const channel of roar) for (const v of channel) peak = Math.max(peak, Math.abs(v));
  const rms = Math.sqrt(energy / (2 * 1.9 * rate));
  const gain = Math.min(.145 / rms, .62 / peak);
  // Blend out the old fading tail as the new roar takes over, not for dialogue.
  const mixed = base.map((channel, ch) => Float64Array.from(channel, (v, i) =>
    v * (1 - .7 * Math.max(0, Math.min(1, (i / rate - 10.7) / 1.5))) + roar[ch][i] * gain + howl[ch][i] * howlGain));
  let mixedPeak = 0, lastEnergy = 0;
  for (const channel of mixed) for (let i = 0; i < count; i++) {
    mixedPeak = Math.max(mixedPeak, Math.abs(channel[i]));
    if (i >= 14 * rate && i < 14.9 * rate) lastEnergy += channel[i] ** 2;
  }
  assert(mixedPeak < .98, `Keep headroom; do not clip previews: ${JSON.stringify({mixedPeak, peak, rms, gain})}`);
  assert(lastEnergy > 1, 'The last second must remain audible');
  wav(`${config.id}.wav`, mixed); wav(`${config.id}-ending.wav`, mixed, 10 * rate);
  results.push({...config, peak_dbfs:20 * Math.log10(mixedPeak), last_second_rms_dbfs:20 * Math.log10(Math.sqrt(lastEnergy / (2 * .9 * rate)))});
}
fs.writeFileSync(path.join(out, 'manifest.json'), JSON.stringify({
  source:'Original deterministic procedural synthesis, with rising stereo wind howl over the existing Annihilation Storm',
  generator:'scripts/render-prism-roar-previews.cjs', sample_rate:rate, channels:2,
  seconds, ending_seconds:5, onset_seconds:10.7, final_fade_seconds:.08,
  production_modified:process.argv.includes('--apply'), selected_variant:'b-reality-ripper', embedded_dialogue:false, voice_ducking:false, variants:results,
}, null, 2) + '\n');
fs.writeFileSync(path.join(out, 'index.html'), `<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Devouring roar auditions</title>
<style>:root{color-scheme:dark;font:17px/1.6 Georgia,serif;background:#141018;color:#f4e6c8}body{max-width:850px;margin:auto;padding:32px 20px}section{border:1px solid #a18548;background:#231e27;border-radius:10px;padding:20px;margin:24px 0}h1{line-height:1.2}h2{margin-top:0}audio{display:block;width:100%;margin:8px 0 18px}label{display:block}p{color:#d5c7b5}a{color:#edcc82}audio:focus-visible,a:focus-visible{outline:3px solid #edcc82;outline-offset:4px}</style>
<h1>The sphere devours the room</h1><p>Three local sound mockups. Start with the five-second endings, then compare the full storm. Matched late-section levels, no dialogue ducking, no shutter sound. Start playback at a comfortable volume.</p>
${results.map(c => `<section><h2>${c.name}</h2><p>${c.description}</p><label>Final five seconds<audio controls preload="metadata" aria-label="${c.name}, ending" src="${c.id}-ending.wav"></audio></label><label>Full fifteen-second storm<audio controls preload="none" aria-label="${c.name}, full storm" src="${c.id}.wav"></audio></label></section>`).join('')}
<p>B. Reality ripper is the selected ending. These audition files stay separate; the --apply command bakes B into the production track. Playback continues through the final blackout.</p>
<script>document.querySelectorAll('audio').forEach(a=>{a.volume=.6;a.addEventListener('play',()=>document.querySelectorAll('audio').forEach(b=>{if(a!==b)b.pause()}))});</script></html>`);
console.log(JSON.stringify(results.map(({id,peak_dbfs,last_second_rms_dbfs})=>({id,peak_dbfs,last_second_rms_dbfs})),null,2));
if (process.argv.includes('--apply')) {
  const crypto = require('node:crypto');
  const selected = fs.readFileSync(path.join(out, 'b-reality-ripper.wav'));
  for (const file of ['static/audio/auction/annihilation-storm.wav','assets/audio/masters/auction/annihilation-storm.wav']) fs.writeFileSync(path.join(root,file),selected);
  fs.writeFileSync(path.join(root,'assets/audio/prism-sound-source.json'),JSON.stringify({
    source:'Original deterministic procedural synthesis; Annihilation Storm with rising stereo wind howl and approved Reality ripper ending',
    generator:'scripts/render-prism-audio.py then scripts/render-prism-roar-previews.cjs --apply',
    sample_rate:rate, channels:2, seconds, file:'static/audio/auction/annihilation-storm.wav',
    master:'assets/audio/masters/auction/annihilation-storm.wav',
    sha256:crypto.createHash('sha256').update(selected).digest('hex'),bytes:selected.length,
    peak_dbfs:results[1].peak_dbfs,embedded_dialogue:false,voice_ducking:false,
    collapse_seconds:4.6, roar_start_seconds:10.7, fade_seconds:14.92,
    howl_onset_seconds:.5, howl_rms_dbfs:20*Math.log10(.065),
    selected_variant:'b-reality-ripper', base_master:'assets/audio/masters/auction/annihilation-storm-base.wav',
  },null,2)+'\n');
  console.log('Applied approved Reality ripper ending.');
}
