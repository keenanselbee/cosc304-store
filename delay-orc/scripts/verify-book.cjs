const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),data=JSON.parse(fs.readFileSync(path.join(root,'assets/necronomicon/manifest.json'),'utf8')),draft=JSON.parse(fs.readFileSync(path.join(root,'assets/necronomicon/lines.json'),'utf8')),P=require('../dist/book-plan.js');
assert.equal(data.profiles.length,6);assert.equal(data.bank.length,8);assert.equal(data.lines.length,draft.lines.length);assert.equal(draft.status,'current-catalogue');assert.equal(data.defaultProfile,'legion');assert.equal(data.approvedProfile,'legion');assert.equal(data.revision,'super-deep-chorus-v2');
const catalogue=JSON.parse(fs.readFileSync(path.resolve(root,'../gruk/database/auction-catalogue.json'),'utf8').replace(/^\uFEFF/,'')),current=catalogue.find(i=>i.slug==='necronomicon').lines.filter(line=>line.cue!=='sold');assert.deepEqual(data.lines.map(l=>({cue:l.cue,text:l.text})),current);
for(let i=0;i<data.specs.length;i++){assert.equal(data.deepSpecs[i].note,data.specs[i].note-8);assert(data.deepSpecs[i].voice<data.specs[i].voice);}
const previous=fs.readFileSync(path.join(root,'dist',data.previous.url));assert(previous.equals(fs.readFileSync(path.join(root,data.previous.source))));
const measurements=new Map(),urls=[];
for(const p of data.profiles){assert.equal(p.bank.length,8);assert.equal(p.clips.length,data.lines.length);for(const c of [...p.bank,...p.clips]){
 const b=fs.readFileSync(path.join(root,'dist',c.url));assert.equal(b.toString('ascii',0,4),'RIFF');assert.equal(b.readUInt32LE(4),b.length-8);assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt16LE(22),1);assert.equal(b.readUInt32LE(24),24000);assert.equal(b.readUInt16LE(34),16);assert.equal(b.readUInt32LE(40),b.length-44);assert(Math.abs((b.length-44)/48000-c.seconds)<1e-8);assert.equal(b.readInt16LE(44),0);assert.equal(b.readInt16LE(b.length-2),0);
 let peak=0,sum=0;for(let i=44;i<b.length;i+=2){const x=b.readInt16LE(i)/32768;peak=Math.max(peak,Math.abs(x));sum+=x*x;}assert(peak>.01&&peak<.561);assert(sum>0);assert(b.equals(fs.readFileSync(path.join(root,'assets/necronomicon/masters',path.basename(c.url)))),'Runtime/master mismatch');measurements.set(c.url,{rms:Math.sqrt(sum/((b.length-44)/2)),hash:crypto.createHash('sha256').update(b).digest('hex')});urls.push(c.url);
 }}
assert.equal(new Set(urls).size,urls.length);assert.equal(new Set([...measurements.values()].map(m=>m.hash)).size,urls.length);
for(const [index,line]of data.lines.entries()){
 assert.equal(line.text,draft.lines[index].text);assert.equal(line.cues.map(c=>c.word).join(' '),line.text);const plan=P.plan(line.text,data.bank,{seed:43+index,intent:line.intent});assert.deepEqual(plan.events,line.events);assert.deepEqual(plan.cues,line.cues);
 const rms=data.profiles.map(p=>measurements.get(p.clips.find(c=>c.lineId===line.id).url).rms);assert(20*Math.log10(Math.max(...rms)/Math.min(...rms))<.02,'Treatment levels must match');
 for(const cue of line.cues)assert(cue.at>=0&&cue.at<line.seconds);
}
for(const source of data.provenance)assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.join(root,source.file))).digest('hex'),source.sha256);
for(const intent of Object.keys(P.intents)){const plan=P.plan('Open me. Let us both make a terrible decision.',data.bank,{intent});assert(plan.duration>0&&plan.duration<30);assert.equal(plan.cues.length,9);for(const e of plan.events){assert(data.bank.some(b=>b.id===e.id));assert(Number.isFinite(e.at)&&e.rate>.9&&e.rate<1.1);}}
assert.equal(P.plan('',data.bank).events.length,0);assert(P.plan('x'.repeat(300),data.bank).text.length<=240);
console.log('PASS: 48 distinct voice samples and 30 performances; matched treatment RMS; exact current non-sale catalogue words/cues; PCM levels, master copies, raw hashes and custom planner checks.');

assert.deepEqual(data.comparisonProfiles,['chorus','furnace','abyss','legion']);
for(const ref of data.demonicSources)assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.join(root,'dist',ref.url))).digest('hex'),ref.sha256,'Super-deep reference changed');
