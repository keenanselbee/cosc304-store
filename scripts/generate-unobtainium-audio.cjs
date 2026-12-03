// Original synthesized effect: an inward sweep, electrical snap and crackling tail.
// No sampled recordings or external libraries. Peak occurs at the visual collapse.
const fs = require('node:fs');
const path = require('node:path');
const rate = 48000, duration = .95, impact = .60;
const samples = new Float64Array(Math.round(rate * duration));
let phase = 0;
let seed = 304, previousNoise = 0;
const sparks = [[0, 1, .018], [.028, .55, .012], [.064, .4, .02], [.112, .28, .015], [.175, .16, .022]];
for (let i = 0; i < samples.length; i++) {
  const t = i / rate;
  if (t >= .28 && t < impact) {
    const p = (t - .28) / (impact - .28);
    phase += 2 * Math.PI * (240 + 1000 * p * p) / rate;
    samples[i] += .06 * Math.sin(Math.PI * p) ** 2 * Math.sin(phase);
  }
  const u = t - impact;
  if (u >= 0) {
    // Seeded noise makes short irregular electrical bursts reproducible.
    seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5;
    const noise = (seed >>> 0) / 2147483648 - 1;
    const crackle = noise - .65 * previousNoise;
    previousNoise = noise;
    let envelope = 0;
    for (const [start, level, decay] of sparks) {
      const age = u - start;
      if (age >= 0) envelope += level * (1 - Math.exp(-age * 5000)) * Math.exp(-age / decay);
    }
    const attack = 1 - Math.exp(-u * 1800);
    const chirp = 2 * Math.PI * (180 * u + 720 * .035 * (1 - Math.exp(-u / .035)));
    samples[i] += .6 * envelope * crackle + attack * (
      .12 * Math.exp(-u / .035) * Math.sin(chirp)
      + .14 * Math.exp(-u / .045) * Math.sin(2 * Math.PI * 100 * u));
  }
}
const peak = samples.reduce((max, n) => Math.max(max, Math.abs(n)), 0);
const gain = .7 / peak;
const pcm = Buffer.alloc(samples.length * 2);
samples.forEach((n, i) => pcm.writeInt16LE(Math.round(n * gain * 32767), i * 2));
const header = Buffer.alloc(44);
header.write('RIFF', 0); header.writeUInt32LE(36 + pcm.length, 4);
header.write('WAVEfmt ', 8); header.writeUInt32LE(16, 16);
header.writeUInt16LE(1, 20); header.writeUInt16LE(1, 22);
header.writeUInt32LE(rate, 24); header.writeUInt32LE(rate * 2, 28);
header.writeUInt16LE(2, 32); header.writeUInt16LE(16, 34);
header.write('data', 36); header.writeUInt32LE(pcm.length, 40);
const output = path.join(__dirname, '../static/audio/unobtainium-vanish.wav');
fs.writeFileSync(output, Buffer.concat([header, pcm]));
console.log(`Generated ${duration}s mono PCM electrical crackle; impact ${impact}s, peak -3.1 dBFS: ${output}`);
