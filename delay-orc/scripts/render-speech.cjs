const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..'),rate=24000,planner=require('../dist/speech-plan.js');
const outDir=path.join(root,'dist/audio/speech');fs.mkdirSync(outDir,{recursive:true});
function readWav(file){
 const b=fs.readFileSync(file);assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt16LE(22),1);assert.equal(b.readUInt32LE(24),rate);
 const a=new Float64Array((b.length-44)/2);for(let i=0;i<a.length;i++)a[i]=b.readInt16LE(44+i*2)/32768;return {bytes:b,a};
}
function wav(a){
 const b=Buffer.alloc(44+a.length*2);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);
 b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*2,28);
 b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(a.length*2,40);
 for(let i=0;i<a.length;i++)b.writeInt16LE(Math.max(-32768,Math.min(32767,Math.round(a[i]*32768))),44+i*2);return b;
}
function stats(a){let peak=0,sum=0,n=0;for(const v of a){assert(Number.isFinite(v));peak=Math.max(peak,Math.abs(v));if(Math.abs(v)>.001){sum+=v*v;n++;}}return {peak,activeRms:Math.sqrt(sum/Math.max(1,n)),seconds:a.length/rate};}
function at(a,p){const i=Math.floor(p);return i<0||i>=a.length-1?0:a[i]*(1-(p-i))+a[i+1]*(p-i);}
function trim(a){let end=a.length-1;while(end>0&&Math.abs(a[end])<.0003)end--;return a.slice(0,Math.min(a.length,end+Math.round(rate*.012)));}
// Waveform-similarity overlap-add changes duration while retaining the source pitch.
function stretch(input,factor){
 const window=960,hop=240,search=210,length=Math.ceil(input.length*factor),out=new Float64Array(length+window),weights=new Float64Array(out.length);
 for(let dest=0;dest<length;dest+=hop){
  const nominal=Math.round(dest/factor);let best=Math.min(nominal,Math.max(0,input.length-window)),score=-Infinity;
  if(dest>0){
   const lo=Math.max(0,nominal-search),hi=Math.min(input.length-window,nominal+search);
   for(let candidate=lo;candidate<=hi;candidate+=3){
    let dot=0,aa=0,bb=0;
    for(let j=0;j<window-hop;j+=3){
     const existing=weights[dest+j]>.001?out[dest+j]/weights[dest+j]:0,value=input[candidate+j];
     dot+=existing*value;aa+=existing*existing;bb+=value*value;
    }
    const similarity=dot/Math.sqrt(aa*bb+1e-18)-.02*Math.abs(candidate-nominal)/search;
    if(similarity>score){score=similarity;best=candidate;}
   }
  }
  for(let j=0;j<window&&dest+j<out.length;j++){
   const w=.5-.5*Math.cos(2*Math.PI*j/(window-1));
   out[dest+j]+=(input[best+j]||0)*w;weights[dest+j]+=w;
  }
 }
 for(let i=0;i<out.length;i++)out[i]=weights[i]>.001?out[i]/weights[i]:0;
 return out.slice(0,length);
}
const variations=[
 {id:'base',label:'Original',kind:'exact'},
 {id:'short',label:'Quick',kind:'short'},
 {id:'soft',label:'Soft',kind:'soft'},
 {id:'low',label:'Low',kind:'pitch',semitones:-.8},
 {id:'lift',label:'Question lift',kind:'lift'},
 {id:'long',label:'Drawn out',kind:'long'},
 {id:'rough',label:'Firm',kind:'rough'},
 {id:'fall',label:'Sentence ending',kind:'fall'}
];
function shape(original,v){
 if(v.kind==='exact')return original;
 let source=trim(original);
 if(v.kind==='long')source=stretch(source,1.42);
 if(v.kind==='short')source=source.slice(0,Math.round(source.length*.74));
 const speed=v.kind==='pitch'?Math.pow(2,v.semitones/12):1;
 const out=new Float64Array(Math.ceil(source.length/speed));
 let pos=0,low=0;
 for(let i=0;i<out.length;i++){
  const u=i/out.length,t=i/rate;
  const playback=v.kind==='lift'?.98+.085*u:v.kind==='fall'?1.025-.11*u:speed;
  let x=at(source,pos);pos+=playback;
  if(v.kind==='rough')x=.7*x+.3*Math.tanh(x*2.2)*(1-.1*(.5+.5*Math.sin(2*Math.PI*24*t)));
  if(v.kind==='soft'){low+=(1-Math.exp(-2*Math.PI*2400/rate))*(x-low);x=low;}
  const attack=v.kind==='soft'?.022:.006,release=v.kind==='short'?.025:.025;
  out[i]=x*Math.min(1,i/(rate*attack),(out.length-1-i)/(rate*release));
 }
 const s=stats(out),target=stats(original),gain=Math.min(.64/s.peak,target.activeRms/s.activeRms)*(v.kind==='soft'?.88:1);
 for(let i=0;i<out.length;i++)out[i]*=gain;return out;
}
const bank=[],samples={},sources=[];
for(const family of ['gruk','elf']){
 const filename=path.join(root,'dist/audio/focus','lower-two-'+family+'.wav');
 const input=readWav(filename);sources.push({file:path.relative(root,filename).replaceAll('\\','/'),sha256:crypto.createHash('sha256').update(input.bytes).digest('hex')});
 for(const v of variations){
  const id=family+'-'+v.id,a=shape(input.a,v),bytes=v.kind==='exact'?input.bytes:wav(a);
  fs.writeFileSync(path.join(outDir,id+'.wav'),bytes);samples[id]=a;
  bank.push({id,family,label:(family==='gruk'?'Gruk vowel':'Elf bark')+' · '+v.label,url:'audio/speech/'+id+'.wav',...stats(a)});
 }
}
const demos=[
 {id:'welcome',label:'The shopkeeper',text:'You bring ears. Gruk brings gear. Good arrangement.',seed:17},
 {id:'suspicious',label:'Suspicious',text:'You not an elf, are you?',seed:31},
 {id:'pleased',label:'Impressed',text:"Gruk impressed! What's your name?",seed:47},
 {id:'dismissive',label:'Unimpressed',text:'Not worth Gruk time.',seed:61}
];
for(const demo of demos){
 const plan=planner.plan(demo.text,bank,{seed:demo.seed}),mix=new Float64Array(Math.ceil(plan.duration*rate));
 for(const event of plan.events){const a=samples[event.id],start=Math.round(event.at*rate);for(let i=0;i<a.length&&start+i<mix.length;i++)mix[start+i]+=a[i]*event.gain;}
 assert(stats(mix).peak<.65);
 demo.url='audio/speech/'+demo.id+'-demo.wav';demo.seconds=mix.length/rate;
 fs.writeFileSync(path.join(root,'dist',demo.url),wav(mix));
}
const manifest={name:'A little lower',source:'Deep chest Gruk / an and elf excerpts, lowered two semitones',sampleRate:rate,sources,bank,demos};
fs.writeFileSync(path.join(root,'dist/speech-manifest.js'),'window.GRUK_SPEECH = '+JSON.stringify(manifest,null,2)+';\n');
fs.mkdirSync(path.join(root,'assets/speech'),{recursive:true});
fs.writeFileSync(path.join(root,'assets/speech/manifest.json'),JSON.stringify(manifest,null,2)+'\n');
for(const clip of [...bank,...demos]){
 const {a}=readWav(path.join(root,'dist',clip.url)),s=stats(a);
 assert(s.peak>.01&&s.peak<.65);assert(s.activeRms>.01);assert.equal(a[0],0);assert.equal(a[a.length-1],0);
}
for(const family of ['gruk','elf'])assert(fs.readFileSync(path.join(outDir,family+'-base.wav')).equals(fs.readFileSync(path.join(root,'dist/audio/focus','lower-two-'+family+'.wav'))),'Selected anchor changed');
assert(new Set(bank.map(x=>crypto.createHash('sha256').update(fs.readFileSync(path.join(root,'dist',x.url))).digest('hex'))).size===16);
console.log('PASS: 16 distinct clips, 4 speech exports, two selected anchors byte-identical; no clipping or invalid endpoints.');
console.log('Bank: '+Math.round(bank.reduce((sum,b)=>sum+fs.statSync(path.join(root,'dist',b.url)).size,0)/1024)+' KiB.');
