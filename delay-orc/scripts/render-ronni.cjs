// Ronni's first auditions. Fresh Delay Lama renders plus deterministic breath synthesis.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict'),{spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..'),rate=44100,runtimeRate=24000;
const cataloguePath=path.resolve(root,'../gruk/database/auction-catalogue.json');
const catalogue=JSON.parse(fs.readFileSync(cataloguePath,'utf8').replace(/^\uFEFF/,''));
const ronni=catalogue.find(item=>item.slug==='ronni-the-witch');assert(ronni?.lines?.length===8);
const rawDir=path.join(root,'assets/ronni/raw'),masterDir=path.join(root,'assets/ronni/masters'),outDir=path.join(root,'dist/audio/ronni');
for(const dir of [rawDir,masterDir,outDir,path.join(root,'dist/images')])fs.mkdirSync(dir,{recursive:true});
const host=path.join(root,'tools/RenderLama.exe'),plugin=path.join(root,'tools/delay-lama/Delay Lama.dll');
if(!fs.existsSync(host)){
 const result=spawnSync(path.join(process.env.WINDIR,'Microsoft.NET/Framework/v4.0.30319/csc.exe'),['/nologo','/platform:x86','/optimize+','/out:'+host,path.join(root,'scripts/RenderLama.cs')],{encoding:'utf8',timeout:30000});
 if(result.status!==0)throw Error(result.stderr||result.stdout);
}
const specs=[
 {id:'eh',label:'Soft vowel',note:62,bend:9400,voice:122,ms:160},
 {id:'ah',label:'Open vowel',note:61,bend:12500,voice:122,ms:180},
 {id:'oo',label:'Rounded vowel',note:60,bend:2400,voice:122,ms:170},
 {id:'hum',label:'Closed hum',note:60,bend:1600,voice:116,ms:190},
 {id:'held',label:'Held vowel',note:63,bend:8500,voice:122,ms:340},
 {id:'fall',label:'Falling finish',note:61,bend:6800,voice:122,ms:240},
 {id:'warning',label:'Clipped warning',note:62,bend:11400,voice:122,ms:125},
 {id:'breath',label:'Quiet sigh',ms:270}
];
function stats(a){let peak=0,sum=0;for(const v of a){assert(Number.isFinite(v));peak=Math.max(peak,Math.abs(v));sum+=v*v;}return {peak,rms:Math.sqrt(sum/a.length),seconds:a.length/rate};}
function at(a,p){const i=Math.floor(p);return i<0||i>=a.length-1?0:a[i]*(1-(p-i))+a[i+1]*(p-i);}
function readSource(file){
 const b=fs.readFileSync(file),channels=b.readUInt16LE(22);assert.equal(b.readUInt16LE(20),3);assert.equal(b.readUInt32LE(24),rate);
 const a=new Float64Array((b.length-44)/(4*channels));for(let i=0;i<a.length;i++)for(let c=0;c<channels;c++)a[i]+=b.readFloatLE(44+(i*channels+c)*4)/channels;return a;
}
function normalize(a,target=.11,cap=.54){
 const s=stats(a);assert(s.rms>0);const gain=Math.min(target/s.rms,cap/s.peak);
 return a.map(x=>x*gain);
}
function smoothSource(raw,spec){
 let a=raw||new Float64Array(Math.round(spec.ms*rate/1000));
 if(raw){
  const peak=stats(a).peak;assert(peak>.001);let first=0,last=a.length-1;
  while(first<last&&Math.abs(a[first])<peak*.003)first++;
  while(last>first&&Math.abs(a[last])<peak*.004)last--;
  a=a.slice(Math.max(0,first-120),Math.min(a.length,last+360));
 }
 const out=new Float64Array(a.length),peak=raw?stats(a).peak:1;
 const frequency=spec.note?440*Math.pow(2,(spec.note-69)/12):0;
 // Purpose-built brighter vowel resonances. These are sound-design settings,
 // not measurements or claims about any individual human voice.
 const resonances={
  eh:[650,2250,3200],ah:[900,1650,3150],oo:[420,1250,2950],
  hum:[450,1850,2950],held:[620,2350,3300],fall:[620,2050,3150],
  warning:[850,1850,3250]
 };
 const formants=resonances[spec.id]||[600,2200,3200];
 const amplitudes=[];
 for(let h=1;h<=28;h++){
  const hz=h*frequency;
  const bell=(center,width)=>Math.exp(-.5*Math.pow((hz-center)/width,2));
  // Lower fundamental weight; retain the upper vowel shape and airy harmonics.
  const resonance=.04+1.7*bell(formants[0],150)+3.6*bell(formants[1],240)+2.2*bell(formants[2],330);
  amplitudes.push(resonance/Math.pow(h,1.22)*(h===1?.20:1));
 }
 const harmonicScale=1/Math.sqrt(amplitudes.reduce((n,a)=>n+a*a,0)/2||1);
 let noiseSeed=73,hp=0,previous=0,lp=0,airLp=0,airPrevious=0,airHp=0,pos=0,phase=0;
 const lo=1-Math.exp(-2*Math.PI*6900/rate),hi=Math.exp(-2*Math.PI*280/rate);
 for(let i=0;i<out.length;i++){
  const t=i/rate,u=i/out.length;
  const speed=spec.id==='fall'?1.03-.095*u:1+.005*Math.sin(2*Math.PI*4.8*t);
  const x=raw?at(a,pos)/peak:0;pos+=speed;phase+=2*Math.PI*frequency*speed/rate;
  hp=hi*(hp+x-previous);previous=x;lp+=lo*(hp-lp);
  noiseSeed=(Math.imul(noiseSeed,1664525)+1013904223)>>>0;
  const noise=noiseSeed/4294967296*2-1;
  airHp=.85*(airHp+noise-airPrevious);airPrevious=noise;airLp+=.43*(airHp-airLp);
  let vowel=0;
  for(let h=1;h<=amplitudes.length;h++)vowel+=Math.sin(phase*h+.025*h)*amplitudes[h-1];
  vowel*=harmonicScale;
  const attack=spec.id==='warning'?.013:.032,release=spec.id==='breath'?.09:.047;
  const edge=Math.min(1,i/(rate*attack),(out.length-1-i)/(rate*release));
  const breathEnvelope=spec.id==='breath'?Math.pow(Math.sin(Math.PI*u),1.5):0;
  // The new formant voice is dominant; a small fresh Lama layer adds movement.
  out[i]=raw?(vowel*.80+lp*.12+airLp*.09)*edge:airLp*breathEnvelope*edge;
 }
 return normalize(out,spec.id==='breath'?.024:spec.id==='hum'?.09:.11);
}
function treatment(dry,id){
 const out=new Float64Array(dry.length),spectral=id==='spectral';
 let wetLow=0;
 const taps=spectral?[[.049,.11],[.083,.082],[.137,.062],[.211,.038],[.317,.022],[.433,.012]]:[[.043,.028],[.089,.014]];
 for(let i=0;i<out.length;i++){
  const t=i/rate;
  let wet=0;
  for(const [delay,amount]of taps)wet+=at(dry,i-delay*rate)*amount;
  if(spectral)wet+=at(dry,i-(.022+.002*Math.sin(2*Math.PI*.8*t))*rate)*.17;
  wetLow+=.3*(wet-wetLow);out[i]=dry[i]+wetLow;
 }
 for(let i=0;i<Math.min(out.length,Math.round(.012*rate));i++)out[out.length-1-i]*=i/(.012*rate);
 return out;
}
function wav(a,sampleRate=rate){
 const b=Buffer.alloc(44+a.length*2);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);
 b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(sampleRate,24);b.writeUInt32LE(sampleRate*2,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(a.length*2,40);
 for(let i=0;i<a.length;i++)b.writeInt16LE(Math.round(Math.max(-1,Math.min(1,a[i]))*32767),44+i*2);return b;
}
function resample(a){
 // Windowed-sinc low-pass downsampling, avoiding high-harmonic aliasing.
 const ratio=runtimeRate/rate,count=Math.ceil(a.length*ratio),out=new Float64Array(count),radius=20,cutoff=ratio*.46;
 for(let i=0;i<count;i++){
  const pos=i/ratio,center=Math.floor(pos);let value=0,weight=0;
  for(let j=center-radius;j<=center+radius;j++){
   const x=pos-j;if(Math.abs(x)>radius)continue;
   const sinc=x===0?2*cutoff:Math.sin(2*Math.PI*cutoff*x)/(Math.PI*x),window=.5+.5*Math.cos(Math.PI*x/radius),w=sinc*window;
   value+=(a[j]||0)*w;weight+=w;
  }
  out[i]=weight?value/weight:0;
  out[i]*=Math.min(1,i/(runtimeRate*.003),(count-1-i)/(runtimeRate*.006));
 }
 return out;
}
const bank={};
for(const spec of specs){
 let raw;
 if(spec.id!=='breath'){
  const file=path.join(rawDir,spec.id+'.wav'),result=spawnSync(host,[plugin,file,String(spec.note),String(spec.bend),String(spec.voice),String(spec.ms),'83'],{encoding:'utf8',timeout:15000});
  if(result.status!==0)throw Error('Ronni render failed: '+result.stderr+result.stdout);
  raw=readSource(file);
 }
 bank[spec.id]=smoothSource(raw,spec);fs.writeFileSync(path.join(masterDir,spec.id+'-dry.wav'),wav(bank[spec.id]));
}
function findLine(start){const line=ronni.lines.find(line=>line.text.startsWith(start));assert(line,'Planned line missing: '+start);return line.text;}
const lines=[
 {id:'correction',label:'Calm correction',text:findLine('Thou hast mistaken'),delivery:'Composed, with a little emphasis on consent.',
  words:[[.18,'eh'],[.48,'oo'],[.78,'held'],[1.25,'hum'],[1.55,'held'],[2.02,'oo'],[2.36,'ah',1.12],[2.78,'eh'],[3.04,'hum'],[3.34,'fall']],extra:[[1.02,'ah',.8],[1.8,'eh',.75]]},
 {id:'warning',label:'The warning',text:findLine('Touch not the hat.'),delivery:'Short and precise; the final note drops.',
  words:[[.14,'warning'],[.43,'hum'],[.72,'eh'],[1.03,'fall',1.13]],extra:[]},
 {id:'voyage',label:'Dreamy, then disappointed',text:findLine('A thousand-year voyage'),delivery:'An airy opening, a pause after the stars, then a dry finish.',
  words:[[.16,'oo'],[.43,'held'],[1.04,'ah'],[1.57,'oo'],[2.03,'hum'],[2.34,'held'],[3.56,'eh'],[3.9,'fall'],[4.4,'eh'],[4.65,'oo'],[4.98,'fall']],extra:[[.74,'eh',.76],[1.29,'eh',.8],[1.78,'eh',.75],[3.12,'breath',.85]]}
];
const profiles=[
 {id:'composed',name:'Cool and composed',description:'A brighter, lighter voice in a higher register, with restrained melody and a faint room echo.'},
 {id:'spectral',name:'Slightly spectral',description:'The same performance with a quiet ghostly double and a short, airy tail.'}
];
const manifest={character:'Ronni, Talking Doll',revision:'feminine-v2',source:'Original formant vocal synthesis, a fresh high-Voice Delay Lama layer, and synthesized breath',profiles:profiles.map(p=>({...p,clips:[],bank:[]})),lines:[],allPlannedLines:ronni.lines};
for(const line of lines){
 const words=line.text.split(/\s+/);assert.equal(words.length,line.words.length,'Subtitle cue mismatch: '+line.id);
 const events=[...line.words.map((e,i)=>({at:e[0],id:e[1],gain:e[2]||1,wordIndex:i})),...line.extra.map(e=>({at:e[0],id:e[1],gain:e[2]||1,wordIndex:-1}))].sort((a,b)=>a.at-b.at);
 const voicedEnd=Math.max(...events.map(e=>e.at+bank[e.id].length/rate)),length=Math.ceil((voicedEnd+.55)*rate),dry=new Float64Array(length);
 for(const event of events){const sound=bank[event.id],start=Math.round(event.at*rate);for(let i=0;i<sound.length&&start+i<dry.length;i++)dry[start+i]+=sound[i]*event.gain;}
 const candidates=profiles.map(p=>treatment(dry,p.id)),target=Math.min(.10,...candidates.map(a=>.53*stats(a).rms/stats(a).peak));
 const cues=line.words.map((e,i)=>({at:e[0],word:words[i]}));
 manifest.lines.push({id:line.id,label:line.label,text:line.text,delivery:line.delivery,cues});
 for(let p=0;p<profiles.length;p++){
  const audio=normalize(candidates[p],target,.53),id=profiles[p].id,url='audio/ronni/'+id+'-'+line.id+'.wav';
  fs.writeFileSync(path.join(masterDir,id+'-'+line.id+'.wav'),wav(audio));const runtime=resample(audio);fs.writeFileSync(path.join(root,'dist',url),wav(runtime,runtimeRate));
  manifest.profiles[p].clips.push({lineId:line.id,url,seconds:runtime.length/runtimeRate,peak:stats(audio).peak,rms:stats(audio).rms});
 }
}
for(const spec of specs){
 const input=new Float64Array(bank[spec.id].length+Math.round(.48*rate));input.set(bank[spec.id]);
 for(let p=0;p<profiles.length;p++){
  const audio=treatment(input,profiles[p].id),url='audio/ronni/'+profiles[p].id+'-sound-'+spec.id+'.wav';
  fs.writeFileSync(path.join(root,'dist',url),wav(resample(audio),runtimeRate));
  manifest.profiles[p].bank.push({id:spec.id,label:spec.label,url,seconds:resample(audio).length/runtimeRate});
 }
}
const imageSource=path.resolve(root,'../static/images/auction/items/ronni-talking-doll-front.png');
fs.copyFileSync(imageSource,path.join(root,'dist/images/ronni.png'));
manifest.artwork={source:'static/images/auction/items/ronni-talking-doll-front.png',sha256:crypto.createHash('sha256').update(fs.readFileSync(imageSource)).digest('hex'),note:'Existing project artwork, copied unchanged for local audition context.'};
fs.writeFileSync(path.join(root,'dist/ronni-manifest.js'),'window.RONNI_AUDITIONS = '+JSON.stringify(manifest,null,2)+';\n');
fs.writeFileSync(path.join(root,'assets/ronni/manifest.json'),JSON.stringify(manifest,null,2)+'\n');
fs.writeFileSync(path.join(root,'assets/ronni/source-settings.json'),JSON.stringify({plugin:'Original AudioNerdz Delay Lama Windows VST',specs,processing:'Revision feminine-v2: higher base notes 60-63, Lama Voice 116-122, dominant original additive formant synthesis with brighter upper resonances, reduced fundamental weight and low chest energy, more synthesized air. Original formant layer 80%, filtered fresh Lama layer 12%, breath contribution 9% before normalization. No distortion. The same composed/spectral treatments and phrase onsets remain. Sentence pairs are RMS matched.',catalogueSource:'../gruk/database/auction-catalogue.json',artwork:manifest.artwork},null,2)+'\n');
for(const profile of manifest.profiles)for(const clip of [...profile.clips,...profile.bank]){
 const b=fs.readFileSync(path.join(root,'dist',clip.url));let peak=0,sum=0;
 for(let i=44;i<b.length;i+=2){const v=b.readInt16LE(i)/32768;peak=Math.max(peak,Math.abs(v));sum+=v*v;}
 assert(peak>.005&&peak<.65);assert(sum>0);assert.equal(b.readInt16LE(44),0);assert.equal(b.readInt16LE(b.length-2),0);
}
for(let i=0;i<lines.length;i++){
 const a=manifest.profiles[0].clips[i],b=manifest.profiles[1].clips[i];
 assert.equal(a.seconds,b.seconds);assert(Math.abs(a.rms-b.rms)<1e-10);
 assert(!fs.readFileSync(path.join(root,'dist',a.url)).equals(fs.readFileSync(path.join(root,'dist',b.url))));
}
console.log('PASS: two treatments, three planned lines each, eight sounds each; same timing and matched sentence levels; valid non-silent audio with smooth endpoints.');
console.log(manifest.lines.map(l=>l.text).join('\n'));
