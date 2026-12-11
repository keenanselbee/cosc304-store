const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),P=require('../dist/audience-plan.js'),data=JSON.parse(fs.readFileSync(path.join(root,'assets/audience/manifest.json'),'utf8'));
assert.equal(data.voices.length,56);assert.equal(data.beds.length,6);assert.equal(new Set([...data.voices,...data.beds].map(v=>v.id)).size,62);
const measured=new Map();
for(const clip of [...data.voices,...data.beds,...data.demos]){
 const b=fs.readFileSync(path.join(root,'dist',clip.url));assert.equal(b.toString('ascii',0,4),'RIFF');assert.equal(b.readUInt32LE(4),b.length-8);assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt32LE(24),24000);assert.equal(b.readUInt16LE(34),16);assert.equal(b.readUInt32LE(40),b.length-44);
 const ch=b.readUInt16LE(22),frames=(b.length-44)/(2*ch);assert.equal(ch,clip.race?1:2);assert(Math.abs(frames/24000-clip.seconds)<1e-8);let peak=0,sum=0;
 for(let i=44;i<b.length;i+=2){const x=b.readInt16LE(i)/32768;peak=Math.max(peak,Math.abs(x));sum+=x*x;}assert(peak>.005&&peak<.66,clip.id+' peak');assert(sum>0);measured.set(clip.id,{rms:Math.sqrt(sum/(frames*ch)),b,ch,frames});
 if(clip.race)for(let c=0;c<ch;c++){assert.equal(b.readInt16LE(44+c*2),0);assert.equal(b.readInt16LE(b.length-ch*2+c*2),0);}
 if(clip.group)for(let c=0;c<ch;c++){
  const differences=[];for(let i=1;i<frames;i++)differences.push(Math.abs(b.readInt16LE(44+(i*ch+c)*2)-b.readInt16LE(44+((i-1)*ch+c)*2)));differences.sort((a,b)=>a-b);
  const seam=Math.abs(b.readInt16LE(44+c*2)-b.readInt16LE(b.length-ch*2+c*2));assert(seam<=differences[Math.floor(differences.length*.999)]*1.5+3,clip.id+' has an anomalous seam');
 }
}
for(const source of data.provenance)assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.join(root,source.file))).digest('hex'),source.sha256,'Source bank changed');
assert(measured.get('busy-room').rms>measured.get('small-room').rms*1.35);
const sale=measured.get('sold-outburst');function rms(start,end){let sum=0,n=0;for(let i=Math.round(start*24000);i<Math.round(end*24000);i++)for(let c=0;c<sale.ch;c++){const x=sale.b.readInt16LE(44+(i*sale.ch+c)*2)/32768;sum+=x*x;n++;}return Math.sqrt(sum/n);}
assert(rms(5,11)>rms(1,3)*2,'Sale must be a clear increase');assert(rms(14,16)<rms(5,11)*.65,'Sale must recover');
let previous=0;for(let n=0;n<=107;n++){const people=P.roster(n),l=P.levels(people);assert(l.full>=previous);previous=l.full;assert.equal(people.length,n);assert.deepEqual(people,P.roster(n));}
assert(P.roster(107,0).every(p=>p.voice==='masculine'));assert(P.roster(107,1).every(p=>p.voice==='feminine'));
assert.deepEqual(P.roster(25),P.roster(107).slice(0,25),'Existing demo identities change when joining');
assert.equal(P.director().next([],0),null);assert(Object.values(P.levels([]).beds).every(x=>x===0));
const roster=P.validRoster([{id:'a',race:'ogre',voice:'feminine',pan:50},{id:'a',race:'elf'},{id:'b',race:'unknown'}]);assert.equal(roster.length,2);assert.equal(roster[0].pan,.85);assert.equal(roster[1].race,'orc');
const ids=new Set(data.voices.map(v=>v.id)),people=P.roster(107),director=P.director(12);for(let i=0;i<1000;i++){const e=director.next(people,i*.4,i%2?'sale':'idle');assert(ids.has(e.id));assert(people.some(p=>p.id===e.personId&&p.race===e.race&&p.voice===e.voice));assert(e.gain>0&&e.gain<.62);assert(e.rate>=.94&&e.rate<=1.06);}
console.log('PASS: 56 distinct voice slots; six continuous beds; PCM levels and source hashes; louder attendance and sale/recovery; deterministic identities and valid roster choices.');
console.log(JSON.stringify({runtimeMiB:data.runtimeBytes/1048576,saleVsIdle:rms(5,11)/rms(1,3),recoveredVsSale:rms(14,16)/rms(5,11)}));
