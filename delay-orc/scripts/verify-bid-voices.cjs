const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),data=JSON.parse(fs.readFileSync(path.join(root,'assets/bid-voices/manifest.json'),'utf8'));
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
assert.equal(data.profiles.length,8);assert.equal(data.clips.length,24);assert.equal(new Set(data.clips.map(c=>c.sha256)).size,24);
let maxPeak=0,minRms=1;
for(const c of data.clips){
  const b=fs.readFileSync(path.join(root,'dist',c.url));assert.equal(hash(b),c.sha256);
  assert.equal(b.toString('ascii',0,4),'RIFF');assert.equal(b.readUInt32LE(4),b.length-8);assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt16LE(22),1);assert.equal(b.readUInt32LE(24),24000);assert.equal(b.readUInt16LE(34),16);assert.equal(b.readUInt32LE(40),b.length-44);
  const count=(b.length-44)/2;let energy=0,peak=0;
  for(let i=44;i<b.length;i+=2){const x=b.readInt16LE(i)/32768;energy+=x*x;peak=Math.max(peak,Math.abs(x));}
  const rms=Math.sqrt(energy/count);assert(peak<=.821&&peak>.1,c.id+' peak');assert(rms>.12&&rms<.221,c.id+' RMS');assert(c.seconds>=.3&&c.seconds<=.65,c.id+' duration');assert(Math.abs(count/24000-c.seconds)<1e-8);
  assert.equal(b.readInt16LE(44),0);assert.equal(b.readInt16LE(b.length-2),0);assert(Math.abs(rms-c.rms)<.0001);maxPeak=Math.max(peak,maxPeak);minRms=Math.min(rms,minRms);
}
for(const source of data.provenance)assert.equal(hash(fs.readFileSync(path.resolve(root,source.file))),source.sha256,source.file+' changed');
for(const p of data.profiles){assert.equal(data.clips.filter(c=>c.character===p.id).length,3);assert(fs.existsSync(path.join(root,'dist',p.image)));}
console.log(JSON.stringify({result:'PASS',characters:8,uniqueTakes:24,maxPeak,minRms,sourceHashes:'unchanged',format:'24 kHz mono PCM16',duration:'0.3-0.65 seconds'}));
