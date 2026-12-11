const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),data=JSON.parse(fs.readFileSync(path.join(root,'assets/speech/manifest.json'),'utf8'));
const {plan}=require('../dist/speech-plan.js'),ids=new Set(data.bank.map(c=>c.id));
assert.equal(ids.size,16);
for(const source of data.sources)assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.join(root,source.file))).digest('hex'),source.sha256);
for(const [family,source]of [['gruk','lower-two-gruk.wav'],['elf','lower-two-elf.wav']])assert(fs.readFileSync(path.join(root,'dist/audio/speech',family+'-base.wav')).equals(fs.readFileSync(path.join(root,'dist/audio/focus',source))));
for(const text of [...data.demos.map(d=>d.text),'', 'Gruk an elf?', '<img src=x onerror=alert(1)>', 'Gruk '.repeat(80)]){
 const p=plan(text,data.bank,{seed:17});assert(p.text.length<=240);
 for(let i=0;i<p.events.length;i++){
  const e=p.events[i],clip=data.bank.find(c=>c.id===e.id);assert(ids.has(e.id));assert(e.gain>0&&e.gain<=1);
  if(i)assert(e.at>=p.events[i-1].at+data.bank.find(c=>c.id===p.events[i-1].id).seconds,'Speech clips overlap');
  assert(e.at+clip.seconds<=p.duration);
 }
 assert.deepEqual(p,plan(text,data.bank,{seed:17}),'A take must reproduce exactly.');
}
const pinned=plan('Gruk an elf',data.bank);
assert.deepEqual(pinned.events.map(e=>e.id),['gruk-base','gruk-base','elf-base']);
const sampleText=data.demos[0].text;
assert.notDeepEqual(plan(sampleText,data.bank,{seed:17}).events,plan(sampleText,data.bank,{seed:30}).events);
assert(plan(sampleText,data.bank,{pace:.7}).duration>plan(sampleText,data.bank,{pace:1.4}).duration);
for(const clip of [...data.bank,...data.demos]){
 const b=fs.readFileSync(path.join(root,'dist',clip.url));assert.equal(b.readUInt32LE(4),b.length-8);assert.equal(b.readUInt32LE(40),b.length-44);
 let peak=0;for(let i=44;i<b.length;i+=2)peak=Math.max(peak,Math.abs(b.readInt16LE(i))/32768);
 assert(peak>.01&&peak<.65);assert.equal(b.readInt16LE(44),0);assert.equal(b.readInt16LE(b.length-2),0);
}
console.log('PASS: selected originals unchanged; 16 valid samples and 4 speech WAVs; deterministic takes, anchor mapping, non-overlapping timing, pacing and 240-character bounds.');
