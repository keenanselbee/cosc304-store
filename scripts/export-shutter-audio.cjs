// Run with: node scripts/export-shutter-audio.cjs
// Preserve Keenan's floating-point master; export browser-friendly 16-bit PCM.
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'assets/audio/masters/shutter-close.wav'));
let format, samples;
for (let offset = 12; offset + 8 <= source.length;) {
  const kind = source.toString('ascii', offset, offset + 4);
  const size = source.readUInt32LE(offset + 4);
  const start = offset + 8;
  if (kind === 'fmt ') format = {type: source.readUInt16LE(start), channels: source.readUInt16LE(start + 2), rate: source.readUInt32LE(start + 4), bits: source.readUInt16LE(start + 14)};
  if (kind === 'data') samples = source.subarray(start, start + size);
  offset = start + size + size % 2;
}
if (!samples || format?.type !== 3 || format.bits !== 32) throw new Error('Expected a 32-bit float WAV master.');
let peak = 0;
for (let i = 0; i < samples.length; i += 4) peak = Math.max(peak, Math.abs(samples.readFloatLE(i)));
const gain = peak ? Math.min(1, Math.pow(10, -1 / 20) / peak) : 1;
const output = Buffer.alloc(44 + samples.length / 2);
output.write('RIFF'); output.writeUInt32LE(output.length - 8, 4); output.write('WAVEfmt ', 8);
output.writeUInt32LE(16, 16); output.writeUInt16LE(1, 20); output.writeUInt16LE(format.channels, 22);
output.writeUInt32LE(format.rate, 24); output.writeUInt32LE(format.rate * format.channels * 2, 28);
output.writeUInt16LE(format.channels * 2, 32); output.writeUInt16LE(16, 34);
output.write('data', 36); output.writeUInt32LE(output.length - 44, 40);
for (let i = 0; i < samples.length / 4; i++) {
  const sample = Math.max(-1, Math.min(1, samples.readFloatLE(i * 4) * gain));
  output.writeInt16LE(Math.round(sample * (sample < 0 ? 32768 : 32767)), 44 + i * 2);
}
fs.mkdirSync(path.join(root, 'static/audio'), {recursive: true});
fs.writeFileSync(path.join(root, 'static/audio/shutter-close.wav'), output);
console.log(JSON.stringify({duration: samples.length / 4 / format.channels / format.rate, sourcePeak: peak, gain, exportedPeakDb: -1, bytes: output.length}));
