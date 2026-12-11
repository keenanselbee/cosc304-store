const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),data=JSON.parse(fs.readFileSync(path.join(root,'assets/speech/manifest.json'),'utf8'));
const {plan,intents}=require('../dist/speech-plan.js'),byId=Object.fromEntries(data.bank.map(c=>[c.id,c]));
assert.equal(intents.length,6);
const line='You bring ears. Gruk brings gear. Good arrangement.',neutral=plan(line,data.bank,{seed:17});
const signatures=new Set(),summary=[];
for(const intent of intents){
 assert.deepEqual(plan(line,data.bank,{intent:intent.id,intensity:0,seed:17}).events,neutral.events);
 for(const intensity of [0,.2,.6,1]){
  for(const text of [line,'Gruk an elf?', '', 'Gruk '.repeat(80)]){
   const options={intent:intent.id,intensity,seed:17},p=plan(text,data.bank,options);
   assert(p.text.length<=240);assert(Number.isFinite(p.duration)&&p.duration>=0);
   assert.deepEqual(p,plan(text,data.bank,options),'A take is not repeatable');
   for(let i=0;i<p.events.length;i++){
    const e=p.events[i],rate=e.playbackRate||1;
    assert(byId[e.id]);assert(rate>.8&&rate<1.2);assert(e.gain>0&&e.gain<=1);
    const duration=byId[e.id].seconds/rate;
    if(i){const prev=p.events[i-1];assert(e.at+1e-10>=prev.at+byId[prev.id].seconds/(prev.playbackRate||1),'Overlapping samples');}
    assert(e.at+duration<=p.duration+1e-10);
    if(e.wordIndex>=0){
     const word=p.wordEvents[e.wordIndex].word.toLowerCase().replace(/[^a-z]/g,'');
     if(['gruk','an','elf'].includes(word)){assert.equal(e.id,word==='elf'?'elf-base':'gruk-base');assert.equal(rate,1);}
    }
   }
  }
 }
 const p=plan(line,data.bank,{intent:intent.id,intensity:.6,seed:17});
 signatures.add(JSON.stringify(p.events));summary.push({intent:intent.id,seconds:p.duration.toFixed(2),sounds:p.events.length});
}
assert.equal(signatures.size,6,'Intentions must differ beyond their labels');
const hashes=new Set();
for(const intent of intents){
 const b=fs.readFileSync(path.join(root,'dist/audio/intents',intent.id+'.wav'));
 assert.equal(b.readUInt32LE(4),b.length-8);assert.equal(b.readUInt32LE(40),b.length-44);
 let peak=0;for(let i=44;i<b.length;i+=2)peak=Math.max(peak,Math.abs(b.readInt16LE(i))/32768);
 assert(peak>.01&&peak<.65);assert.equal(b.readInt16LE(44),0);assert.equal(b.readInt16LE(b.length-2),0);
 hashes.add(crypto.createHash('sha256').update(b).digest('hex'));
}
assert.equal(hashes.size,6);
console.log('PASS: six distinct intents and exports; identical neutral delivery at zero; deterministic bounded intensity; no overlapping audio; selected anchor pitch preserved.');
console.log(JSON.stringify(summary));
