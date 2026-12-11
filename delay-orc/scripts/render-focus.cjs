// Focused variations of the exact Deep chest audition excerpts; Node built-ins only.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..'),rate=24000;
const sourceFile=path.join(root,'dist/audio/deep-chest-audition.wav');
const original=fs.readFileSync(sourceFile);
assert.equal(original.readUInt16LE(20),1);assert.equal(original.readUInt16LE(22),1);
assert.equal(original.readUInt32LE(24),rate);assert.equal(original.readUInt16LE(34),16);
function decode(b){const a=new Float64Array((b.length-44)/2);for(let i=0;i<a.length;i++)a[i]=b.readInt16LE(44+i*2)/32768;return a;}
const source=decode(original);
function crop(from,to){return source.slice(Math.round(from*rate),Math.round(to*rate));}
const gruk=crop(1.85,2.15),elf=crop(6.25,6.60),anElf=crop(5.95,6.60);
assert(gruk.every((v,i)=>Math.abs(v-anElf[i])<=1/32768),'Gruk and an must be the same vowel.');
function wav(a){
 const b=Buffer.alloc(44+a.length*2);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);
 b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*2,28);
 b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(a.length*2,40);
 for(let i=0;i<a.length;i++)b.writeInt16LE(Math.max(-32768,Math.min(32767,Math.round(a[i]*32768))),44+i*2);
 return b;
}
function stats(a){let peak=0,sum=0;for(const v of a){assert(Number.isFinite(v));peak=Math.max(peak,Math.abs(v));sum+=v*v;}return {peak,rms:Math.sqrt(sum/a.length),seconds:a.length/rate};}
function at(a,p){const i=Math.floor(p);return i<0||i>=a.length-1?0:a[i]*(1-(p-i))+a[i+1]*(p-i);}
const variants=[
 {id:'original',name:'Original Deep chest',note:'The exact sounds from the audition.',kind:'exact'},
 {id:'lower-two',name:'A little lower',note:'Two semitones down. The same shape, with more weight.',kind:'pitch',semitones:-2},
 {id:'lower-four',name:'Deeper still',note:'Four semitones down. Darker and slightly longer.',kind:'pitch',semitones:-4},
 {id:'gravel',name:'More gravel',note:'Original pitch, with stronger uneven throat pulses.',kind:'gravel'},
 {id:'falling',name:'Falling growl',note:'Drops in pitch through the sound for a heavier finish.',kind:'fall'}
];
function vary(input,v){
 if(v.kind==='exact')return input;
 const speed=v.kind==='pitch'?Math.pow(2,v.semitones/12):v.kind==='fall'?.86:1;
 const out=new Float64Array(Math.ceil(input.length/speed));
 let position=0,low=0;
 const lowAlpha=1-Math.exp(-2*Math.PI*3100/rate);
 for(let i=0;i<out.length;i++){
  const t=i/rate,u=i/out.length;
  const playback=v.kind==='fall'?1.02-.32*u:speed;
  let x=at(input,position);position+=playback;
  if(v.kind==='gravel'){
   const pulse=.5+.5*Math.sin(2*Math.PI*27*t+.35*Math.sin(2*Math.PI*9*t));
   x=Math.tanh(x*4.5)*(1-.38*pulse);
   low+=lowAlpha*(x-low);x=low;
  }
  const edge=Math.min(1,i/(rate*.004),(out.length-1-i)/(rate*.008));
  out[i]=x*edge;
 }
 const s=stats(out),target=stats(input),gain=Math.min(target.rms/s.rms,.64/s.peak);
 for(let i=0;i<out.length;i++)out[i]*=gain;
 return out;
}
function activeEnd(a){let end=a.length-1;while(end>0&&Math.abs(a[end])<.0003)end--;return end/rate;}
const outDir=path.join(root,'dist/audio/focus'),isolatedDir=path.join(root,'assets/isolated/deep-chest');
fs.mkdirSync(outDir,{recursive:true});fs.mkdirSync(isolatedDir,{recursive:true});
for(const [name,a]of Object.entries({gruk,elf,'an-elf':anElf}))fs.writeFileSync(path.join(isolatedDir,name+'.wav'),wav(a));
const manifest={
 sourceVoice:'Deep chest',sourceUrl:'audio/deep-chest-audition.wav',
 sourceSha256:crypto.createHash('sha256').update(original).digest('hex'),
 cues:{gruk:{from:1.85,to:2.15,sample:'ah-short'},an:{from:5.95,to:6.25,sample:'ah-short'},elf:{from:6.25,to:6.60,sample:'bark'}},
 variants:[]
};
for(const v of variants){
 const g=vary(gruk,v),e=vary(elf,v);
 let combined=anElf;
 if(v.kind!=='exact'){
  const start=Math.round(Math.max(.3,activeEnd(g)+.065)*rate);
  combined=new Float64Array(start+e.length);
  for(let i=0;i<g.length&&i<combined.length;i++)combined[i]+=g[i];
  for(let i=0;i<e.length;i++)combined[start+i]+=e[i];
 }
 const row={...v,clips:{}};
 for(const [name,a]of Object.entries({gruk:g,elf:e,'an-elf':combined})){
  const filename=v.id+'-'+name+'.wav';fs.writeFileSync(path.join(outDir,filename),wav(a));
  row.clips[name]={url:'audio/focus/'+filename,...stats(a)};
 }
 manifest.variants.push(row);
}
fs.writeFileSync(path.join(root,'dist/focus-manifest.js'),'window.GRUK_FOCUS = '+JSON.stringify(manifest,null,2)+';\n');
fs.writeFileSync(path.join(root,'assets/isolated/deep-chest/source.json'),JSON.stringify({sourceFile:'dist/audio/deep-chest-audition.wav',sourceSha256:manifest.sourceSha256,cues:manifest.cues},null,2)+'\n');
for(const row of manifest.variants)for(const clip of Object.values(row.clips)){
 const b=fs.readFileSync(path.join(root,'dist',clip.url)),a=decode(b),s=stats(a);
 assert(s.peak>.01&&s.peak<.65);assert(s.rms>.01);
 assert.equal(a[0],0);assert.equal(a[a.length-1],0);
}
for(const [name,from,to]of [['gruk',1.85,2.15],['elf',6.25,6.60],['an-elf',5.95,6.60]]){
 const output=fs.readFileSync(path.join(outDir,'original-'+name+'.wav'));
 assert(output.subarray(44).equals(original.subarray(44+Math.round(from*rate)*2,44+Math.round(to*rate)*2)),'Exact excerpt changed: '+name);
}
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(sourceFile)).digest('hex'),manifest.sourceSha256);
console.log('PASS: 15 focused clips; exact source excerpts preserved; Gruk and an share the same sound; all levels, fades and files valid.');
