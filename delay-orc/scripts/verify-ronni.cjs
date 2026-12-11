const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),data=JSON.parse(fs.readFileSync(path.join(root,'assets/ronni/manifest.json'),'utf8'));
const catalogue=JSON.parse(fs.readFileSync(path.resolve(root,'../gruk/database/auction-catalogue.json'),'utf8').replace(/^\uFEFF/,''));
const planned=catalogue.find(x=>x.slug==='ronni-the-witch').lines;
assert.equal(data.profiles.length,2);assert.equal(data.lines.length,3);assert.deepEqual(data.allPlannedLines,planned);
const urls=data.profiles.flatMap(p=>[...p.clips,...p.bank].map(c=>c.url));
assert.equal(new Set(urls).size,22,'Performance and sample paths must be unique');
assert.equal(data.revision,'feminine-v2');
const oldRoot=path.join(root,'assets/ronni/iterations/first-audition/audio');
assert(fs.readFileSync(path.join(root,'dist/audio/ronni/previous-correction.wav')).equals(fs.readFileSync(path.join(oldRoot,'composed-correction.wav'))),'Previous comparison changed');
const measurements=new Map();
for(const p of data.profiles){
 assert.equal(p.clips.length,3);assert.equal(p.bank.length,8);
 for(const c of [...p.clips,...p.bank]){
  const b=fs.readFileSync(path.join(root,'dist',c.url));
  assert.equal(b.toString('ascii',0,4),'RIFF');assert.equal(b.readUInt32LE(4),b.length-8);assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt16LE(22),1);assert.equal(b.readUInt32LE(24),24000);assert.equal(b.readUInt16LE(34),16);assert.equal(b.readUInt32LE(40),b.length-44);
  let peak=0,sum=0;for(let i=44;i<b.length;i+=2){const x=b.readInt16LE(i)/32768;peak=Math.max(peak,Math.abs(x));sum+=x*x;}
  assert(peak>.005&&peak<.65);assert(sum>0);assert.equal(b.readInt16LE(44),0);assert.equal(b.readInt16LE(b.length-2),0);
  measurements.set(c.url,{rms:Math.sqrt(sum/((b.length-44)/2)),seconds:(b.length-44)/48000,hash:crypto.createHash('sha256').update(b).digest('hex')});
 }
}
for(const line of data.lines){
 assert(planned.some(l=>l.text===line.text),'Unplanned dialogue');
 assert.equal(line.cues.map(c=>c.word).join(' '),line.text);
 assert(line.cues.every((c,i)=>c.at>=0&&(!i||c.at>line.cues[i-1].at)));
 const a=measurements.get(data.profiles[0].clips.find(c=>c.lineId===line.id).url),b=measurements.get(data.profiles[1].clips.find(c=>c.lineId===line.id).url);
 assert.equal(a.seconds,b.seconds);assert(Math.abs(20*Math.log10(a.rms/b.rms))<.1,'Treatments are not level matched');
 assert.notEqual(a.hash,b.hash);assert(line.cues.at(-1).at<a.seconds);
 const old=fs.readFileSync(path.join(oldRoot,'composed-'+line.id+'.wav'));assert.notEqual(a.hash,crypto.createHash('sha256').update(old).digest('hex'),'Revised line is unchanged');
}
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.join(root,'dist/images/ronni.png'))).digest('hex'),data.artwork.sha256);
console.log('PASS: 22 valid WAVs; three exact planned lines; matching durations and levels within 0.1 dB; valid subtitle cues; two distinct treatments; artwork unchanged.');
