const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),context={window:{}};
vm.runInNewContext(fs.readFileSync(path.join(root,'dist/manifest.js'),'utf8'),context);
const manifest=context.window.GRUK_VOICES;
assert.equal(manifest.profiles.length,6);
let files=0,total=0;
for(const profile of manifest.profiles){
 assert.equal(profile.sounds.length,16);
 assert.equal(new Set(profile.sounds.map(s=>s.id)).size,16);
 for(const url of [...profile.sounds.map(s=>s.url),profile.audition,profile.lowDemo]){
  assert(!url.includes('..'));
  const b=fs.readFileSync(path.join(root,'dist',url));
  assert.equal(b.toString('ascii',0,4),'RIFF');assert.equal(b.readUInt32LE(4),b.length-8);
  assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt16LE(22),1);
  assert.equal(b.readUInt32LE(24),24000);assert.equal(b.readUInt16LE(34),16);
  assert.equal(b.readUInt32LE(40),b.length-44);
  let peak=0,sum=0;
  for(let i=44;i<b.length;i+=2){const x=b.readInt16LE(i)/32768;peak=Math.max(peak,Math.abs(x));sum+=x*x;}
  assert(peak>.01 && peak<.91,'Unexpected peak '+url+': '+peak);
  assert(Math.sqrt(sum/((b.length-44)/2))>.005,'Silent output '+url);
  assert(Math.abs(b.readInt16LE(44))<=1 && Math.abs(b.readInt16LE(b.length-2))<=1,'Click-prone endpoint '+url);
  if(url===profile.audition)assert.equal((b.length-44)/48000,8.25);
  else if(url===profile.lowDemo)assert.equal((b.length-44)/48000,4.6);
  else assert((b.length-44)/48000>=.1 && (b.length-44)/48000<.95);
  total+=b.length;files++;
 }
 const hashes=['uh','oh','ah','oo'].map(v=>crypto.createHash('sha256').update(fs.readFileSync(path.join(root,'assets/raw',profile.id+'-'+v+'-long.wav'))).digest('hex'));
 assert.equal(new Set(hashes).size,4,'Source vowel controls must produce distinct recordings.');
}
const archiveHash=crypto.createHash('sha1').update(fs.readFileSync(path.join(root,'Delay Lama.zip'))).digest('hex');
assert.equal(archiveHash,'a81e8ac00dacaeb1fed67b011d3833f0924a72a3');
console.log('PASS: '+files+' valid, non-silent WAV files; levels and fades within bounds; 6 equal-length auditions; distinct source vowels in all profiles; original archive preserved.');
const baseline=JSON.parse(fs.readFileSync(path.join(root,'assets/original-audio-hashes.json'),'utf8'));
for(const [file,hash] of Object.entries(baseline))assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.join(root,'dist/audio',file))).digest('hex'),hash,'Original changed: '+file);
console.log('PASS: all '+Object.keys(baseline).length+' original audio files remain byte-for-byte identical.');
console.log('All browser audio: '+(total/1024/1024).toFixed(2)+' MiB.');
