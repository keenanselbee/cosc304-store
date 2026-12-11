// Original low-register Lama takes, offline paper-breath and restrained ghost layers.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{spawnSync}=require('node:child_process'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),rate=24000,rawRate=44100,planner=require('../dist/book-plan.js'),assets=path.join(root,'assets/necronomicon'),out=path.join(root,'dist/audio/necronomicon');for(const d of [assets,out,path.join(assets,'raw'),path.join(assets,'masters')])fs.mkdirSync(d,{recursive:true});
const specs=[{id:'ah',label:'Open curse',note:43,bend:12300,voice:61,ms:210},{id:'oh',label:'Hollow vowel',note:42,bend:4500,voice:57,ms:230},{id:'eh',label:'Dry syllable',note:45,bend:9700,voice:69,ms:170},{id:'hum',label:'Closed murmur',note:40,bend:1300,voice:52,ms:220},{id:'held',label:'Drawn-out syllable',note:43,bend:7600,voice:64,ms:350},{id:'fall',label:'Falling judgement',note:41,bend:6500,voice:58,ms:260},{id:'warning',label:'Clipped threat',note:45,bend:11300,voice:63,ms:140},{id:'omen',label:'Low sentence ending',note:39,bend:3100,voice:48,ms:300}];
const profiles=[{id:'ancient',name:'Ancient baritone',description:'A dry, low voice with papery breath and deliberate, unimpressed delivery.'},{id:'pages',name:'Whispering pages',description:'The baritone carries a breathy second presence, as though the margins are whispering back.'},{id:'chorus',name:'Super-deep Bound chorus',description:'Fresh lower-register voices, a subterranean double and a restrained upper shadow: several ancient things bound into one book.'}];
const cataloguePath=path.resolve(root,'../gruk/database/auction-catalogue.json');
const catalogue=JSON.parse(fs.readFileSync(cataloguePath,'utf8').replace(/^\uFEFF/,'')),item=catalogue.find(i=>i.slug==='necronomicon');assert(item);
// The sale finale is rendered by the main project's audio importer.
const dialogueLines=item.lines.filter(line=>line.cue!=='sold');assert.equal(dialogueLines.length,5);
const delivery=[{id:'reply',label:'The interruption',intent:'dry'},{id:'cursed',label:'Offended by the listing',intent:'offended'},{id:'corners',label:'A quiet threat',intent:'threat'},{id:'clearance',label:'Ancient indignity',intent:'weary'},{id:'low-bid',label:'A low offer (future trigger)',intent:'offended'}];
const lineDraft={status:'current-catalogue',source:'gruk/database/auction-catalogue.json',itemSlug:item.slug,lines:dialogueLines.map((line,i)=>({...delivery[i],cue:line.cue,text:line.text}))};
fs.writeFileSync(path.join(assets,'lines.json'),JSON.stringify(lineDraft,null,2)+'\n');const lines=lineDraft.lines;assert.equal(new Set(lines.map(l=>l.id)).size,lines.length);for(const l of lines)assert(l.text&&l.text.length<=240&&planner.intents[l.intent]);
function random(seed){let s=seed;return()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};}
function at(a,p){const i=Math.floor(p);return i<0||i>=a.length-1?0:a[i]*(1-p+i)+a[i+1]*(p-i);}
function stats(a){let peak=0,sum=0;for(const v of a){assert(Number.isFinite(v));peak=Math.max(peak,Math.abs(v));sum+=v*v;}return {peak,rms:Math.sqrt(sum/a.length),seconds:a.length/rate};}
function wav(a){const b=Buffer.alloc(44+a.length*2);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*2,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(a.length*2,40);for(let i=0;i<a.length;i++){assert(Math.abs(a[i])<.9);b.writeInt16LE(Math.round(a[i]*32767),44+i*2);}return b;}
function save(filename,a){const b=wav(a);fs.writeFileSync(path.join(out,filename),b);fs.writeFileSync(path.join(assets,'masters',filename),b);return 'audio/necronomicon/'+filename;}
function normalize(a,target,cap=.56){const s=stats(a),g=Math.min(target/Math.max(s.rms,1e-8),cap/Math.max(s.peak,1e-8));return a.map(v=>v*g);}
function lowPass(a,cut){let v=0;const c=1-Math.exp(-2*Math.PI*cut/rate);return a.map(x=>{v+=c*(x-v);return v;});}
const base={},whispers={},bank=[],provenance=[];
for(const [index,s]of specs.entries()){
 const file=path.join(assets,'raw',s.id+'.wav');
 if(!process.argv.includes('--reuse-raw')||!fs.existsSync(file)){const r=spawnSync(path.join(root,'tools/RenderLama.exe'),[path.join(root,'tools/delay-lama/Delay Lama.dll'),file,String(s.note),String(s.bend),String(s.voice),String(s.ms),'90'],{encoding:'utf8',timeout:15000});if(r.status!==0)throw Error(r.stderr||r.stdout);}
 const b=fs.readFileSync(file);assert.equal(b.readUInt16LE(20),3);assert.equal(b.readUInt32LE(24),rawRate);const channels=b.readUInt16LE(22),raw=Float64Array.from({length:(b.length-44)/(channels*4)},(_,i)=>{let v=0;for(let c=0;c<channels;c++)v+=b.readFloatLE(44+(i*channels+c)*4)/channels;return v;});
 provenance.push({file:'assets/necronomicon/raw/'+s.id+'.wav',sha256:crypto.createHash('sha256').update(b).digest('hex')});
 let first=0;while(first<raw.length&&Math.abs(raw[first])<.0005)first++;
 const coreSeconds=s.ms/1000+.08,coreFrames=Math.round(coreSeconds*rate),n=Math.round((coreSeconds+.32)*rate);let signal=new Float64Array(n),hp=0,prev=0;
 for(let i=0;i<coreFrames;i++){const u=i/coreFrames,speed=s.id==='fall'?1.04-.17*u:1;const x=at(raw,first+i*rawRate/rate*speed);hp=.985*(hp+x-prev);prev=x;signal[i]=hp*Math.max(0,Math.min(1,i/(rate*.012),(coreFrames-1-i)/(rate*.045)));}
 signal=normalize(lowPass(signal,3900),.10,.48);const breath=new Float64Array(n),rnd=random(516+index);let smooth=0,old=0,air=0;
 for(let i=0;i<coreFrames;i++){const noise=rnd()*2-1;smooth+=.35*(noise-smooth);air=.86*(air+smooth-old);old=smooth;const u=i/coreFrames,env=Math.pow(Math.sin(Math.PI*u),.75);breath[i]=air*env*(.75+.25*Math.sin(2*Math.PI*19*i/rate));}
 whispers[s.id]=normalize(breath,.035,.16);base[s.id]=signal;bank.push({id:s.id,label:s.label,coreSeconds,seconds:n/rate});
}
// Preserve the original auditions while giving the selected chorus fresh, much lower sources.
const deepSpecs=specs.map(s=>({...s,note:s.note-8,voice:Math.max(0,s.voice-18)})),deepBase={};
fs.mkdirSync(path.join(assets,'raw-deep'),{recursive:true});
for(const s of deepSpecs){
 const file=path.join(assets,'raw-deep',s.id+'.wav');
 if(!process.argv.includes('--reuse-raw')||!fs.existsSync(file)){const r=spawnSync(path.join(root,'tools/RenderLama.exe'),[path.join(root,'tools/delay-lama/Delay Lama.dll'),file,String(s.note),String(s.bend),String(s.voice),String(s.ms),'90'],{encoding:'utf8',timeout:15000});if(r.status!==0)throw Error(r.stderr||r.stdout);}
 const b=fs.readFileSync(file);assert.equal(b.readUInt16LE(20),3);assert.equal(b.readUInt32LE(24),rawRate);const channels=b.readUInt16LE(22),raw=Float64Array.from({length:(b.length-44)/(channels*4)},(_,i)=>{let v=0;for(let c=0;c<channels;c++)v+=b.readFloatLE(44+(i*channels+c)*4)/channels;return v;});
 provenance.push({file:'assets/necronomicon/raw-deep/'+s.id+'.wav',sha256:crypto.createHash('sha256').update(b).digest('hex')});
 let first=0;while(first<raw.length&&Math.abs(raw[first])<.0005)first++;const coreFrames=Math.round((s.ms/1000+.08)*rate),signal=new Float64Array(base[s.id].length),hi=Math.exp(-2*Math.PI*32/rate);let hp=0,prev=0;
 for(let i=0;i<coreFrames;i++){const u=i/coreFrames,speed=s.id==='fall'?1.04-.17*u:1,x=at(raw,first+i*rawRate/rate*speed);hp=hi*(hp+x-prev);prev=x;signal[i]=hp*Math.max(0,Math.min(1,i/(rate*.014),(coreFrames-1-i)/(rate*.05)));}
 deepBase[s.id]=normalize(lowPass(signal,3200),.10,.48);
}
const samples={};
for(const profile of profiles){profile.bank=[];profile.clips=[];for(const s of bank){const a=profile.id==='chorus'?deepBase[s.id]:base[s.id],air=whispers[s.id],mix=new Float64Array(a.length);for(let i=0;i<mix.length;i++){
 const t=i/rate,dry=a[i],breath=air[i];let value=dry+breath*.20;
 if(profile.id==='ancient')value+=(a[i-Math.round(.06*rate)]||0)*.07;
 if(profile.id==='pages'){const reverseAir=air[Math.max(0,Math.round(s.coreSeconds*rate)-1-i)]||0;value=dry*.94+breath*.65+reverseAir*.24+(air[i-Math.round(.105*rate)]||0)*.5+(a[i-Math.round(.13*rate)]||0)*.13;}
 if(profile.id==='chorus')value=dry*.85+at(a,(i-.035*rate)*.77)*.24+at(a,(i-.075*rate)*1.17)*.12+breath*.20+(a[i-Math.round(.19*rate)]||0)*.13;
 mix[i]=value;
 }const normalized=normalize(mix,.10,.56);normalized[0]=normalized[normalized.length-1]=0;samples[profile.id+'-'+s.id]=normalized;const url=save(profile.id+'-sound-'+s.id+'.wav',normalized);profile.bank.push({...s,url,...stats(normalized)});}}
for(const [index,line]of lines.entries()){
 const plan=planner.plan(line.text,bank,{seed:43+index,intent:line.intent});line.cues=plan.cues;line.events=plan.events;line.seconds=plan.duration;const takes=[];
 for(const profile of profiles){const mix=new Float64Array(Math.ceil(plan.duration*rate));for(const e of plan.events){const a=samples[profile.id+'-'+e.id],start=Math.round(e.at*rate);for(let i=0;i<a.length/e.rate&&start+i<mix.length;i++)mix[start+i]+=at(a,i*e.rate)*e.gain;}takes.push({profile,mix});}
 // Match whole-line RMS at a level every treatment can reach within the peak limit.
 const target=Math.min(.083,...takes.map(t=>{const s=stats(t.mix);return s.rms*.56/s.peak;}));
 for(const {profile,mix}of takes){const normalized=normalize(mix,target,.56),url=save(profile.id+'-'+line.id+'.wav',normalized);profile.clips.push({lineId:line.id,url,...stats(normalized)});}
}
const data={character:'Necronomicon - Slightly Used',status:'Current catalogue dialogue. Bound chorus selected for a super-deep revision; revised sound awaiting listening feedback.',revision:'super-deep-chorus-v2',dialogueSource:lineDraft.source,source:'Eight fresh original AudioNerdz Delay Lama takes with original synthesized breath and offline layers.',defaultProfile:'chorus',defaultVolume:.65,sampleRate:rate,specs,deepSpecs,provenance,bank,profiles,lines};
const previousPath=path.join(assets,'iterations/first-audition/audio/chorus-cursed.wav'),previousBytes=fs.readFileSync(previousPath);fs.writeFileSync(path.join(out,'previous-chorus-cursed.wav'),previousBytes);data.previous={lineId:'cursed',url:'audio/necronomicon/previous-chorus-cursed.wav',source:'assets/necronomicon/iterations/first-audition/audio/chorus-cursed.wav',sha256:crypto.createHash('sha256').update(previousBytes).digest('hex')};
data.runtimeBytes=previousBytes.length+profiles.reduce((total,p)=>total+[...p.bank,...p.clips].reduce((n,c)=>n+fs.statSync(path.join(root,'dist',c.url)).size,0),0);
fs.writeFileSync(path.join(assets,'manifest.json'),JSON.stringify(data,null,2)+'\n');fs.writeFileSync(path.join(root,'dist/book-manifest.js'),'window.BOOK_AUDITIONS = '+JSON.stringify(data,null,2)+';\n');console.log(JSON.stringify({profiles:profiles.length,sounds:bank.length,lines:lines.map(l=>({id:l.id,seconds:l.seconds})),runtimeMiB:data.runtimeBytes/1048576}));

require('./render-book-demons.cjs');
