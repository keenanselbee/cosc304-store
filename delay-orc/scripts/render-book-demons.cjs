// Extra demonic treatments are derived from the selected chorus; source WAVs stay untouched.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto'),P=require('../dist/book-plan.js');
const root=path.resolve(__dirname,'..'),assets=path.join(root,'assets/necronomicon'),manifest=path.join(assets,'manifest.json'),data=JSON.parse(fs.readFileSync(manifest,'utf8')),rate=data.sampleRate;
const source=data.profiles.find(p=>p.id==='chorus');assert(source);const hashes=[];
const variants=[
 {id:'furnace',name:'Furnace throat',family:'demonic',description:'Dense, snarling distortion with a pulsing throat growl. The most direct demonic take.'},
 {id:'abyss',name:'Abyssal rasp',family:'demonic',description:'A lower, hollow under-voice with rough metallic sidebands and dry, abrasive breath.'},
 {id:'legion',name:'Unbound legion',family:'demonic',description:'Three unstable voices grind together through heavy distortion. The most chaotic and possessed.'}
];
function read(url){const b=fs.readFileSync(path.join(root,'dist',url));assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt16LE(22),1);assert.equal(b.readUInt32LE(24),rate);hashes.push({url,sha256:crypto.createHash('sha256').update(b).digest('hex')});return Float64Array.from({length:(b.length-44)/2},(_,i)=>b.readInt16LE(44+i*2)/32768);}
function stats(a){let sum=0,peak=0;for(const x of a){assert(Number.isFinite(x));sum+=x*x;peak=Math.max(peak,Math.abs(x));}return {rms:Math.sqrt(sum/a.length),peak,seconds:a.length/rate};}
function at(a,p){const i=Math.floor(p);return i<0||i>=a.length-1?0:a[i]*(1-p+i)+a[i+1]*(p-i);}
function match(a,rms){for(let pass=0;pass<8;pass++){const s=stats(a),g=rms/Math.max(s.rms,1e-9);if(s.peak*g<=.55)return a.map(x=>x*g);a=a.map(x=>Math.tanh(x*5));}throw Error('Cannot match level within peak ceiling');}
function wav(a){const b=Buffer.alloc(44+2*a.length);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*2,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(a.length*2,40);for(let i=0;i<a.length;i++){assert(Math.abs(a[i])<=.56);b.writeInt16LE(Math.round(a[i]*32767),44+i*2);}return b;}
function save(name,a){const url='audio/necronomicon/'+name+'.wav',bytes=wav(a);fs.writeFileSync(path.join(root,'dist',url),bytes);fs.writeFileSync(path.join(assets,'masters',name+'.wav'),bytes);return url;}
const originals=Object.fromEntries(source.bank.map(s=>[s.id,read(s.url)])),performanceRms=Object.fromEntries(source.clips.map(c=>[c.lineId,stats(read(c.url)).rms]));
for(const variant of variants){variant.bank=[];variant.clips=[];const samples={};for(const [index,s]of source.bank.entries()){
 const a=originals[s.id],out=new Float64Array(a.length);let lp=0,hp=0,prev=0,env=0,noiseLow=0,rng=193+index;
 const cutoff=variant.id==='abyss'?2400:variant.id==='furnace'?3200:3600,lo=1-Math.exp(-2*Math.PI*cutoff/rate),hi=Math.exp(-2*Math.PI*30/rate);
 for(let i=0;i<out.length;i++){
  const t=i/rate,x=a[i];env+=.02*(Math.abs(x)-env);rng=(Math.imul(rng,1664525)+1013904223)>>>0;const noise=rng/4294967296*2-1;noiseLow+=.15*(noise-noiseLow);let value;
  if(variant.id==='furnace'){const voiced=x*.82+at(a,(i-.018*rate)*.86)*.3;value=.84*Math.tanh(voiced*10+.05)-.84*Math.tanh(.05)+x*.18;value*=.76+.24*Math.sin(2*Math.PI*29*t);}
  if(variant.id==='abyss'){const under=at(a,(i-.022*rate)*.79),metal=Math.sin(2*Math.PI*43*t+.4*Math.sin(2*Math.PI*5*t));value=.58*Math.tanh(x*8)+.38*Math.tanh(under*10)*(.48+.52*metal)+(noise-noiseLow)*env*.9;}
  if(variant.id==='legion'){const low=at(a,(i-.012*rate)*.72),mid=at(a,(i-.033*rate)*.94),high=at(a,(i-.06*rate)*1.23),cluster=x*.55+low*.40+mid*.31+high*.23;value=Math.tanh(cluster*11)*(.75+.25*Math.sin(2*Math.PI*23*t))+.2*Math.sin(cluster*18);}
  hp=hi*(hp+value-prev);prev=value;lp+=lo*(hp-lp);out[i]=lp*Math.max(0,Math.min(1,i/(rate*.009),(out.length-1-i)/(rate*.035)));
 }
 const normalized=match(out,stats(a).rms);normalized[0]=normalized[normalized.length-1]=0;samples[s.id]=normalized;const url=save(variant.id+'-sound-'+s.id,normalized);variant.bank.push({...s,url,...stats(normalized)});
 }
 for(const line of data.lines){const plan=P.plan(line.text,data.bank,{seed:43+data.lines.indexOf(line),intent:line.intent}),mix=new Float64Array(Math.ceil(plan.duration*rate));for(const e of plan.events){const a=samples[e.id],start=Math.round(e.at*rate);for(let i=0;i<a.length/e.rate&&start+i<mix.length;i++)mix[start+i]+=at(a,i*e.rate)*e.gain;}const normalized=match(mix,performanceRms[line.id]),url=save(variant.id+'-'+line.id,normalized);variant.clips.push({lineId:line.id,url,...stats(normalized)});}
}
const base=data.profiles.filter(p=>!variants.some(v=>v.id===p.id));data.profiles=[source,...variants,...base.filter(p=>p.id!=='chorus')];data.comparisonProfiles=['chorus',...variants.map(p=>p.id)];data.defaultProfile='legion';data.demonicRevision='demonic-variants-v1';data.demonicSources=hashes;data.status='Unbound legion is the user-approved planned Necronomicon voice; current catalogue dialogue.';data.approvedProfile='legion';
data.runtimeBytes=fs.statSync(path.join(root,'dist',data.previous.url)).size+data.profiles.reduce((total,p)=>total+[...p.bank,...p.clips].reduce((sum,c)=>sum+fs.statSync(path.join(root,'dist',c.url)).size,0),0);
for(const ref of hashes)assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.join(root,'dist',ref.url))).digest('hex'),ref.sha256,'Reference audio changed');
fs.writeFileSync(manifest,JSON.stringify(data,null,2)+'\n');fs.writeFileSync(path.join(root,'dist/book-manifest.js'),'window.BOOK_AUDITIONS = '+JSON.stringify(data,null,2)+';\n');console.log(JSON.stringify({newVariants:variants.map(p=>p.name),newSamples:24,newPerformances:variants.length*data.lines.length,runtimeMiB:data.runtimeBytes/1048576}));
