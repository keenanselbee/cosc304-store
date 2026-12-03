// Import the same approved Gruk bank/planner used by auction voices. No workshop writes.
// node scripts/import-shop-voice.cjs [path-to-delay-orc]
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto'), assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..'), source = path.resolve(process.argv[2] || path.join(root, '../delay-orc'));
const read = file => JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
const bank = read(path.join(source, 'assets/speech/manifest.json'));
const approved = read(path.join(root, 'assets/audio/auction-voices-source.json')).grukSources;
const record = {source: "Keenan's Delay Orc workshop", selection: 'A little lower; same Gruk bank as the auction; intentions at 60%', assets: []};
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
function copy(input, output) {
  const bytes = fs.readFileSync(path.join(source, input));
  fs.mkdirSync(path.dirname(path.join(root, output)), {recursive: true});
  fs.writeFileSync(path.join(root, output), bytes);
  record.assets.push({file: output, source: 'delay-orc/' + input, sha256: hash(bytes)});
  return bytes;
}
for (const clip of bank.bank) {
  const input = 'dist/' + clip.url, file = path.basename(clip.url);
  assert.equal(hash(fs.readFileSync(path.join(source, input))), approved.find(a => a.file === clip.url)?.sha256, 'Gruk voice must match the approved auction bank');
  const bytes = copy(input, 'static/audio/shop/' + file);
  fs.mkdirSync(path.join(root, 'assets/audio/masters/shop'), {recursive: true});
  fs.writeFileSync(path.join(root, 'assets/audio/masters/shop', file), bytes);
  clip.url = '/static/audio/shop/' + file;
}
copy('dist/speech-plan.js', 'static/js/shop-speech-plan.js');
fs.writeFileSync(path.join(root, 'static/audio/shop/manifest.json'), JSON.stringify({version: 1, bank: bank.bank}, null, 2) + '\n');
fs.writeFileSync(path.join(root, 'assets/audio/shop-voice-source.json'), JSON.stringify(record, null, 2) + '\n');
console.log(`Imported ${bank.bank.length} approved Gruk voice samples and the speech planner.`);
