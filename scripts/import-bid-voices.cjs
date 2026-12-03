// Import the auditioned cast and render matching alternate creature voice banks.
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto'), assert = require('node:assert/strict');
module.exports = function importBidVoices(source) {
  const root = path.resolve(__dirname, '..'), rate = 24000;
  const original = JSON.parse(fs.readFileSync(path.join(source, 'assets/bid-voices/manifest.json'), 'utf8'));
  const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
  const provenance = {source: 'Delay Orc character bid auditions; matching alternate presentations use the same recorded source banks and processing.', assets: [], sources: []};
  const profiles = original.profiles.map(p => ({id: p.id === 'vesh' ? 'elf-masculine' : p.id,
    race: p.race.toLowerCase().replace(' host', ''), voice: p.voice, name: p.id === 'vesh' ? 'Elf masculine' : p.name}));
  const clips = [];
  function save(id, bytes, origin) {
    const file = 'static/audio/auction/bid-' + id + '.wav'; fs.writeFileSync(path.join(root, file), bytes);
    provenance.assets.push({file, sha256: hash(bytes), source: origin});
    clips.push({id, profile: id.replace(/-[123]$/, ''), url: '/' + file, seconds: (bytes.length - 44) / 2 / rate});
  }
  for (const clip of original.clips) {
    const bytes = fs.readFileSync(path.join(source, 'dist', clip.url)); assert.equal(hash(bytes), clip.sha256);
    save(clip.id.replace(/^vesh-/, 'elf-masculine-'), bytes, 'delay-orc/dist/' + clip.url);
  }
  const selection = JSON.parse(fs.readFileSync(path.join(root, 'assets/audio/vesh-bid-selection.json'), 'utf8'));
  profiles.push({id: 'vesh', race: 'elf', voice: 'feminine', name: 'Vesh', npc_only: true});
  for (const take of selection.takes) {
    const bytes = fs.readFileSync(path.join(root, take.file)); assert.equal(hash(bytes), take.sha256);
    save(take.id, bytes, take.file + '; approved exaggerated disguise');
    provenance.sources.push({file: take.file, sha256: take.sha256});
  }
  function read(file) {
    const b = fs.readFileSync(path.join(source, 'dist', file));
    assert.equal(b.readUInt32LE(24), rate); assert.equal(b.readUInt16LE(22), 1);
    provenance.sources.push({file: 'delay-orc/dist/' + file, sha256: hash(b)});
    return Float64Array.from({length: (b.length - 44) / 2}, (_, i) => b.readInt16LE(44 + i * 2) / 32768);
  }
  const banks = {
    masculine: ['gruk-base', 'elf-base', 'gruk-long', 'elf-long'].map(id => read('audio/speech/' + id + '.wav')),
    feminine: ['ah', 'eh', 'oo', 'held'].map(id => read('audio/ronni/composed-sound-' + id + '.wav')),
  };
  for (const p of original.profiles.filter(p => p.id !== 'gruk')) {
    const voice = p.voice === 'masculine' ? 'feminine' : 'masculine';
    const id = p.race.toLowerCase() + '-' + voice;
    profiles.push({id, race: p.race.toLowerCase(), voice, name: p.race + ' ' + voice});
    for (let take = 0; take < 3; take++) {
      const end = Math.max(...p.pulses.map(([start, duration]) => start + duration)) + .065;
      const pcm = new Float64Array(Math.ceil(end * rate));
      for (const [start, duration, which] of p.pulses) {
        const src = banks[voice][which], count = Math.round(duration * rate), offset = Math.round(start * rate);
        let pos = 0;
        for (let i = 0; i < count; i++) {
          const j = Math.floor(pos), u = i / count;
          const x = j >= src.length - 1 ? 0 : src[j] * (1 - pos + j) + src[j + 1] * (pos - j);
          pos += p.speed * (voice === 'feminine' ? .82 : 1 / .82) * [.97, 1, 1.035][take] *
            (1 + p.pitch * u + p.wobble * Math.sin(2 * Math.PI * (19 + take * 2) * i / rate));
          pcm[offset + i] += x * Math.max(0, Math.min(1, i / (rate * .006), (count - 1 - i) / (rate * .045))) * (1 - .18 * u);
        }
      }
      let low = 0, high = 0, previous = 0, peak = 0, energy = 0;
      const lp = 1 - Math.exp(-2 * Math.PI * p.cut / rate), hp = Math.exp(-2 * Math.PI * 70 / rate);
      for (let i = 0; i < pcm.length; i++) {
        high = hp * (high + pcm[i] - previous); previous = pcm[i]; low += lp * (high - low);
        pcm[i] = (low * (1 - p.rough) + Math.tanh(low * 4.5) * p.rough) *
          (1 - (p.ring || 0) + (p.ring || 0) * Math.sin(2 * Math.PI * 81 * i / rate));
        peak = Math.max(peak, Math.abs(pcm[i])); energy += pcm[i] ** 2;
      }
      const gain = Math.min(.82 / peak, .22 / Math.sqrt(energy / pcm.length));
      const b = Buffer.alloc(44 + pcm.length * 2);
      b.write('RIFF'); b.writeUInt32LE(b.length - 8, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16);
      b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate * 2, 28);
      b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(b.length - 44, 40);
      pcm.forEach((x, i) => b.writeInt16LE(i === 0 || i === pcm.length - 1 ? 0 : Math.round(x * gain * 32767), 44 + i * 2));
      save(id + '-' + (take + 1), b, 'Matched alternate source presentation; Delay Orc bid processing');
    }
  }
  fs.writeFileSync(path.join(root, 'assets/audio/auction-bids-source.json'), JSON.stringify(provenance, null, 2) + '\n');
  return {profiles, clips, gain: .8, maxSources: 2};
};
