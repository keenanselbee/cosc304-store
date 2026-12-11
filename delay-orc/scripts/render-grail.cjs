// Wordless Grail ambience, rendered from the original Delay Lama VST.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),{spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..'),rate=44100,outRate=24000,seconds=8,n=rate*seconds,overlap=Math.round(rate*.75);
const assets=path.join(root,'assets/grail'),rawDir=path.join(assets,'raw'),outDir=path.join(root,'dist/audio/grail');
for(const dir of [assets,rawDir,outDir,path.join(root,'dist/images')])fs.mkdirSync(dir,{recursive:true});
const catalogue=JSON.parse(fs.readFileSync(path.resolve(root,'../gruk/database/auction-catalogue.json'),'utf8'));
const grail=catalogue.find(x=>x.slug==='holy-grail');assert(grail);
const voices=[
 {id:'root',note:60,voice:78,gain:.60,pan:-.32},
 {id:'third',note:64,voice:94,gain:.30,pan:.35},
 {id:'fifth',note:67,voice:104,gain:.36,pan:.1},
 {id:'upper',note:72,voice:112,gain:.12,pan:-.1}
];
function at(a,p){const i=Math.floor(p),t=p-i;return i<0||i>=a.length-1?0:a[i]*(1-t)+a[i+1]*t;}
function wrapAt(a,p){p=((p%a.length)+a.length)%a.length;const i=Math.floor(p),t=p-i;return a[i]*(1-t)+a[(i+1)%a.length]*t;}
function floatWave(file){
 const b=fs.readFileSync(file),ch=b.readUInt16LE(22);assert.equal(b.readUInt16LE(20),3);assert.equal(b.readUInt32LE(24),rate);
 const a=new Float64Array((b.length-44)/(4*ch));
 for(let i=0;i<a.length;i++)for(let c=0;c<ch;c++)a[i]+=b.readFloatLE(44+(i*ch+c)*4)/ch;
 return a;
}
function stats(channels){let peak=0,sum=0,count=0;for(const a of channels)for(const v of a){assert(Number.isFinite(v));peak=Math.max(peak,Math.abs(v));sum+=v*v;count++;}return {peak,rms:Math.sqrt(sum/count)};}
function periodicFilter(a){
 const result=new Float64Array(a.length);let hp=0,prev=0,lp=0,lp2=0;
 const hi=Math.exp(-2*Math.PI*150/rate),lo=1-Math.exp(-2*Math.PI*4300/rate);
 // Warm the filter through complete loops so its state is continuous at the seam.
 for(let pass=0;pass<3;pass++)for(let i=0;i<a.length;i++){
  hp=hi*(hp+a[i]-prev);prev=a[i];lp+=lo*(hp-lp);lp2+=lo*(lp-lp2);
  if(pass===2)result[i]=lp2;
 }
 return result;
}
const dry=[new Float64Array(n),new Float64Array(n)];
for(const [index,v]of voices.entries()){
 const file=path.join(rawDir,v.id+'.wav');
 const result=spawnSync(path.join(root,'tools/RenderLama.exe'),[path.join(root,'tools/delay-lama/Delay Lama.dll'),file,String(v.note),'12500',String(v.voice),'10000','85'],{encoding:'utf8',timeout:15000});
 if(result.status!==0)throw Error(result.stderr||result.stdout);
 const raw=floatWave(file),start=Math.round(rate*.6),input=raw.slice(start,start+n+overlap);assert.equal(input.length,n+overlap);
 const loop=new Float64Array(n);
 // Put a smooth overlap at the start; the last frame then joins its natural successor.
 for(let i=0;i<n;i++){
  if(i<overlap){const w=.5-.5*Math.cos(Math.PI*i/overlap);loop[i]=input[n+i]*(1-w)+input[i]*w;}
  else loop[i]=input[i];
 }
 const filtered=periodicFilter(loop),s=stats([filtered]);assert(s.rms>.0001);
 const gains=[Math.cos((v.pan+1)*Math.PI/4),Math.sin((v.pan+1)*Math.PI/4)];
 for(let i=0;i<n;i++){
  // Integer-period modulation also repeats seamlessly over the eight-second loop.
  const shift=rate*.0012*Math.sin(2*Math.PI*i/n*(index%2+1)+index*.8);
  const x=wrapAt(filtered,i+shift)*(.13/s.rms)*v.gain;
  dry[0][i]+=x*gains[0];dry[1][i]+=x*gains[1];
 }
}
const delays=[.037,.061,.091,.137,.181,.251,.337,.443,.571,.719,.887,1.079,1.293,1.531,1.799,2.093];
const mix=[new Float64Array(n),new Float64Array(n)];
for(let c=0;c<2;c++)for(let i=0;i<n;i++){
 let wet=0;
 for(let k=0;k<delays.length;k++)wet+=wrapAt(dry[(c+k)%2],i-delays[k]*rate)*.11*Math.exp(-delays[k]/1.1);
 mix[c][i]=dry[c][i]*.65+wet*.9;
}
const level=stats(mix),gain=Math.min(.075/level.rms,.30/level.peak);
for(const ch of mix)for(let i=0;i<n;i++)ch[i]*=gain;
function resampleLoop(a){
 const count=seconds*outRate,out=new Float64Array(count),ratio=outRate/rate,radius=20,cutoff=ratio*.46;
 for(let i=0;i<count;i++){
  const p=i/ratio,center=Math.floor(p);let sum=0,weight=0;
  for(let j=center-radius;j<=center+radius;j++){
   const x=p-j;if(Math.abs(x)>radius)continue;
   const w=(x===0?2*cutoff:Math.sin(2*Math.PI*cutoff*x)/(Math.PI*x))*(.5+.5*Math.cos(Math.PI*x/radius));
   sum+=a[(j%a.length+a.length)%a.length]*w;weight+=w;
  }out[i]=sum/weight;
 }return out;
}
function wav(channels,sampleRate){
 const frames=channels[0].length,ch=channels.length,b=Buffer.alloc(44+frames*ch*2);
 b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(ch,22);b.writeUInt32LE(sampleRate,24);b.writeUInt32LE(sampleRate*ch*2,28);b.writeUInt16LE(ch*2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(b.length-44,40);
 for(let i=0;i<frames;i++)for(let c=0;c<ch;c++)b.writeInt16LE(Math.round(Math.max(-1,Math.min(1,channels[c][i]))*32767),44+(i*ch+c)*2);
 return b;
}
fs.writeFileSync(path.join(assets,'holy-ahh-loop-master.wav'),wav(mix,rate));
const runtime=mix.map(resampleLoop);fs.writeFileSync(path.join(outDir,'holy-ahh-loop.wav'),wav(runtime,outRate));
const preview=runtime.map(ch=>{
 const a=new Float64Array(ch.length*2);for(let i=0;i<a.length;i++){const t=i/outRate,fade=Math.min(1,t/2,(a.length-1-i)/(outRate*1.5));a[i]=ch[i%ch.length]*Math.max(0,fade)*.15;}return a;
});
fs.writeFileSync(path.join(outDir,'holy-ahh-preview.wav'),wav(preview,outRate));
// A local speech-over-ambience demonstration uses the approved Gruk bank and the Grail's actual introduction.
const {plan}=require('../dist/speech-plan.js'),gruk=JSON.parse(fs.readFileSync(path.join(root,'assets/speech/manifest.json'),'utf8'));
const speechPlan=plan(grail.introduction,gruk.bank,{intent:'casual',intensity:.6,seed:17,pace:1});
const speech=new Float64Array(Math.ceil(speechPlan.duration*outRate)),byId=Object.fromEntries(gruk.bank.map(c=>[c.id,c]));
for(const event of speechPlan.events){
 const b=fs.readFileSync(path.join(root,'dist',byId[event.id].url)),a=new Float64Array((b.length-44)/2);
 for(let i=0;i<a.length;i++)a[i]=b.readInt16LE(44+i*2)/32768;
 const speed=event.playbackRate||1,start=Math.round(event.at*outRate),length=Math.ceil(a.length/speed);
 for(let i=0;i<length&&start+i<speech.length;i++)speech[start+i]+=at(a,i*speed)*event.gain;
}
fs.writeFileSync(path.join(outDir,'gruk-introduction.wav'),wav([speech],outRate));
fs.copyFileSync(path.resolve(root,'../static',grail.image),path.join(root,'dist/images/holy-grail.png'));
const report={source:'Original AudioNerdz Delay Lama',voices,vowel:12500,loopSeconds:seconds,sampleRate:outRate,channels:2,defaultGain:.15,fadeInSeconds:2,fadeOutSeconds:1.25,levels:stats(runtime),grukText:grail.introduction,grukCues:speechPlan.wordEvents,grukSeconds:speech.length/outRate,files:{loop:'audio/grail/holy-ahh-loop.wav',preview:'audio/grail/holy-ahh-preview.wav',gruk:'audio/grail/gruk-introduction.wav'},checks:[]};
for(let c=0;c<2;c++){
 const a=runtime[c],jump=Math.abs(a[0]-a.at(-1)),diffs=[];
 for(let i=1;i<a.length;i++)diffs.push(Math.abs(a[i]-a[i-1]));diffs.sort((a,b)=>a-b);
 const ordinaryPeak=diffs[Math.floor(diffs.length*.999)];
 assert(jump<=ordinaryPeak*1.5+.0001,'Loop boundary is an outlier');
 let quiet=Infinity,loud=0;
 for(let start=0;start<a.length;start+=2400){let sum=0;for(let i=start;i<Math.min(a.length,start+2400);i++)sum+=a[i]*a[i];const rms=Math.sqrt(sum/Math.min(2400,a.length-start));quiet=Math.min(quiet,rms);loud=Math.max(loud,rms);}
 assert(quiet>.015,'Unexpected silent dip');report.checks.push({channel:c,seamJump:jump,ordinaryPeakStep:ordinaryPeak,minWindowRms:quiet,maxWindowRms:loud});
}
assert(report.levels.peak<.31);
fs.writeFileSync(path.join(assets,'settings.json'),JSON.stringify(report,null,2)+'\n');
fs.writeFileSync(path.join(root,'dist/grail-manifest.js'),'window.GRAIL_AMBIENCE = '+JSON.stringify(report,null,2)+';\n');
console.log('PASS: eight-second stereo loop; continuous seam, no silent dip or clipping; 16-second faded preview; planned Gruk introduction.');
console.log(JSON.stringify({levels:report.levels,checks:report.checks}));
