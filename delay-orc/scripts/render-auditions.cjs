// Reproducible offline rendering and processing. Node built-ins only.
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const rate = 44100;
const profiles = [
 {id:'merchant',name:'Grumbly merchant',description:'Low, warm and gravelly. The starting point for everyday Gruk.',note:43,voice:24,drive:1.65,growl:.10,cutoff:4400},
 {id:'brute',name:'Dungeon brute',description:'Deeper and rougher, with a heavier rumble.',note:38,voice:7,drive:2.8,growl:.24,cutoff:3400},
 {id:'storyteller',name:'Smug storyteller',description:'More open and musical, with a lighter rasp.',note:47,voice:36,drive:1.25,growl:.04,cutoff:5400},
 {id:'deep-chest',name:'Deep chest',tag:'DEEP / RESONANT',description:'A lower Dungeon brute with a full chest rumble and clear vowels.',note:35,voice:0,drive:3.1,growl:.32,cutoff:3100,pitchScale:.90,highpass:30,throat:.3,jitter:.008},
 {id:'throat-gravel',name:'Throat gravel',tag:'GUTTURAL / RAGGED',description:'Lower again, with uneven throat pulses and a rougher edge.',note:32,voice:0,drive:3.8,growl:.52,cutoff:3000,pitchScale:.87,highpass:28,throat:.65,jitter:.018},
 {id:'cavern',name:'Cavern voice',tag:'EXTRA LOW / DARK',description:'The deepest option: slow, dark resonance with a heavy rumble.',note:29,voice:0,drive:3.5,growl:.43,cutoff:2600,pitchScale:.82,highpass:24,throat:.45,jitter:.012}
];
// Vowel labels are audition targets, not claims of phonetic accuracy.
const vowels = [{id:'uh',bend:7700},{id:'oh',bend:4000},{id:'ah',bend:12500},{id:'oo',bend:1000}];
const sounds = vowels.flatMap(v=>[
 {id:v.id+'-short',label:v.id+' / short',bend:v.bend,ms:150,shape:'steady',offset:0},
 {id:v.id+'-long',label:v.id+' / sustained',bend:v.bend,ms:390,shape:'steady',offset:0}
]).concat([
 {id:'question',label:'Question rise',bend:6000,ms:340,shape:'rise',offset:0},
 {id:'statement',label:'Statement fall',bend:3800,ms:300,shape:'fall',offset:0},
 {id:'bark',label:'Emphatic bark',bend:13000,ms:170,shape:'fall',offset:3},
 {id:'hum',label:'Thoughtful hum',bend:600,ms:530,shape:'hum',offset:-2},
 {id:'amused',label:'Amused rumble',bend:5700,ms:620,shape:'chuckle',offset:1},
 {id:'approve',label:'Approving grunt',bend:9000,ms:270,shape:'rise',offset:0},
 {id:'doubt',label:'Doubtful grunt',bend:3000,ms:440,shape:'arch',offset:-1},
 {id:'growl',label:'Irritated growl',bend:1800,ms:560,shape:'growl',offset:-3}
]);
function readFloatWave(filename) {
 const b=fs.readFileSync(filename);
 if(b.toString('ascii',0,4)!=='RIFF' || b.readUInt16LE(20)!==3 || b.readUInt16LE(34)!==32) throw Error('Unexpected source WAV');
 const channels=b.readUInt16LE(22), n=b.readUInt32LE(40)/(channels*4);
 const out=new Float64Array(n);
 for(let i=0;i<n;i++) {
  for(let c=0;c<channels;c++) out[i]+=b.readFloatLE(44+(i*channels+c)*4)/channels;
  if(!Number.isFinite(out[i])) throw Error('Invalid source sample');
 }
 return out;
}
function stats(a) {
 let peak=0,sum=0;
 for(const x of a) {if(!Number.isFinite(x)) throw Error('Non-finite audio');peak=Math.max(peak,Math.abs(x));sum+=x*x;}
 return {peak,rms:Math.sqrt(sum/a.length),seconds:a.length/rate};
}
function interpolate(a,pos) {
 const i=Math.floor(pos), t=pos-i;
 return i<0 || i>=a.length-1 ? 0 : a[i]*(1-t)+a[i+1]*t;
}
function processVoice(raw,profile,sound) {
 const original=stats(raw);
 if(original.peak<.0001 || original.rms<.00001) throw Error('Silent render: '+profile.id+'/'+sound.id);
 let start=0,end=raw.length-1;
 while(start<end && Math.abs(raw[start])<original.peak*.004) start++;
 while(end>start && Math.abs(raw[end])<original.peak*.006) end--;
 start=Math.max(0,start-180);end=Math.min(raw.length,end+360);
 const input=raw.slice(start,end), scale=profile.pitchScale||1, out=new Float64Array(Math.ceil(input.length/scale));
 let pos=0,hp=0,previous=0,low=0,throatLow=0,throatHigh=0,phase=0;
 const frequency=440*Math.pow(2,(profile.note+sound.offset-69)/12);
 const throatA=1-Math.exp(-2*Math.PI*900/rate), throatB=1-Math.exp(-2*Math.PI*160/rate);
 const hpAlpha=Math.exp(-2*Math.PI*(profile.highpass||55)/rate), lpAlpha=1-Math.exp(-2*Math.PI*profile.cutoff/rate);
 for(let i=0;i<out.length;i++) {
  const t=i/rate, u=i/out.length;
  let speed=1;
  if(sound.shape==='rise') speed=.94+.24*u;
  if(sound.shape==='fall') speed=1.08-.22*u;
  if(sound.shape==='arch') speed=.94+.16*Math.sin(Math.PI*u);
  if(sound.shape==='hum') speed=1+.012*Math.sin(2*Math.PI*4*t);
  if(sound.shape==='chuckle') speed=1+.035*Math.sin(2*Math.PI*6*t);
  if(profile.pitchScale) speed*=scale*(1+profile.jitter*(.65*Math.sin(2*Math.PI*17*t)+.35*Math.sin(2*Math.PI*29*t)));
  phase+=2*Math.PI*frequency*speed/rate;
  let x=interpolate(input,pos)/original.peak;pos+=speed;
  hp=hpAlpha*(hp+x-previous);previous=x;
  const rough=profile.growl+(sound.shape==='growl'?.15:0);
  if(profile.pitchScale) {
   // Alternating pulse strength adds a lower, irregular throat quality.
   const pulse=.5+.5*Math.sin(phase*.5+.22*Math.sin(2*Math.PI*7*t));
   x=hp*(1-rough*pulse);
  } else x=hp*(1-rough+rough*Math.sin(2*Math.PI*31*t));
  x=.72*Math.tanh(x*profile.drive)+.28*hp;
  if(sound.shape==='chuckle') x*=.38+.62*Math.pow(.5+.5*Math.sin(2*Math.PI*6*t),2);
  if(profile.pitchScale) {
   throatLow+=throatA*(x-throatLow);throatHigh+=throatB*(x-throatHigh);
   x+=profile.throat*(throatLow-throatHigh);
  }
  low+=lpAlpha*(x-low);
  const fadeIn=Math.min(1,i/(rate*.008)), fadeOut=Math.min(1,(out.length-1-i)/(rate*.03));
  out[i]=low*fadeIn*fadeOut;
 }
 const s=stats(out), gain=Math.min(.64/s.peak,.15/s.rms);
 for(let i=0;i<out.length;i++) out[i]*=gain;
 return out;
}
function wav(a,sampleRate=rate) {
 const b=Buffer.alloc(44+a.length*2);
 b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);
 b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(sampleRate,24);b.writeUInt32LE(sampleRate*2,28);
 b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(a.length*2,40);
 for(let i=0;i<a.length;i++) b.writeInt16LE(Math.round(Math.max(-1,Math.min(1,a[i]))*32767),44+i*2);
 return b;
}
function resample(a,targetRate) {
 const out=new Float64Array(Math.floor(a.length*targetRate/rate));
 for(let i=0;i<out.length;i++) out[i]=interpolate(a,i*rate/targetRate)*Math.min(1,i/(targetRate*.002),(out.length-1-i)/(targetRate*.002));
 return out;
}
const audition = [
 {at:.3,id:'uh-short',word:'You'}, {at:.65,id:'oh-short',word:'bring'},
 {at:1.0,id:'statement',word:'ears.'},
 {at:1.85,id:'ah-short',word:'Gruk'}, {at:2.2,id:'uh-short',word:'brings'},
 {at:2.55,id:'statement',word:'gear.'},
 {at:3.4,id:'approve',word:'Good'}, {at:3.85,id:'oh-short',word:'arrangement.'},
 {at:4.1,id:'uh-short',word:''}, {at:4.34,id:'statement',word:''},
 {at:5.35,id:'uh-short',word:'You'}, {at:5.65,id:'oh-short',word:'not'},
 {at:5.95,id:'ah-short',word:'an'}, {at:6.25,id:'bark',word:'elf,'},
 {at:6.8,id:'uh-short',word:'are'}, {at:7.1,id:'question',word:'you?'}
];
fs.mkdirSync(path.join(root,'dist','audio'),{recursive:true});
fs.mkdirSync(path.join(root,'assets','masters'),{recursive:true});
const executable=require('./build-host.cjs').buildHost();
const manifest={sampleRate:24000,source:'AudioNerdz Delay Lama original Windows VST',auditionText:'You bring ears. Gruk brings gear. Good arrangement. You not an elf, are you?',auditionTimeline:audition,defaultProfile:'deep-chest',revision:'deeper-brute',profiles:[]};
const report=[];
for(const profile of profiles) {
 const entry={...profile,sounds:[],audition:'audio/'+profile.id+'-audition.wav',lowDemo:'audio/'+profile.id+'-low-demo.wav'};
 const bank={};
 for(const sound of sounds) {
  const filename=profile.id+'-'+sound.id+'.wav';
  const rawPath=path.join(root,'assets','raw',filename);
  const result=spawnSync(executable,[path.join(root,'tools','delay-lama','Delay Lama.dll'),rawPath,String(profile.note+sound.offset),String(sound.bend),String(profile.voice),String(sound.ms),'100'],{encoding:'utf8',timeout:15000});
  if(result.error || result.status!==0) throw Error('Render failed '+filename+'\n'+result.stdout+result.stderr);
  const raw=readFloatWave(rawPath), processed=processVoice(raw,profile,sound);
  bank[sound.id]=processed;
  fs.writeFileSync(path.join(root,'assets','masters',filename),wav(processed));
  const runtime=resample(processed,24000);
  fs.writeFileSync(path.join(root,'dist','audio',filename),wav(runtime,24000));
  const measurements=stats(processed);
  entry.sounds.push({id:sound.id,label:sound.label,url:'audio/'+filename,seconds:runtime.length/24000});
  report.push({profile:profile.id,sound:sound.id,...measurements,sourcePeak:stats(raw).peak});
 }
 const mix=new Float64Array(Math.ceil(8.25*rate));
 for(const event of audition) {
  const sound=bank[event.id],start=Math.round(event.at*rate);
  for(let i=0;i<sound.length && start+i<mix.length;i++) mix[start+i]+=sound[i]*.85;
 }
 if(stats(mix).peak>.9) throw Error('Audition mix needs headroom');
 fs.writeFileSync(path.join(root,'assets','masters',profile.id+'-audition.wav'),wav(mix));
 fs.writeFileSync(path.join(root,'dist','audio',profile.id+'-audition.wav'),wav(resample(mix,24000),24000));
 const lowMix=new Float64Array(Math.ceil(4.6*rate));
 for(const [at,id] of [[.15,'hum'],[1.25,'growl'],[2.4,'doubt'],[3.5,'amused']]) {
  const clip=bank[id],start=Math.round(at*rate);
  for(let i=0;i<clip.length && start+i<lowMix.length;i++) lowMix[start+i]+=clip[i]*.85;
 }
 fs.writeFileSync(path.join(root,'assets','masters',profile.id+'-low-demo.wav'),wav(lowMix));
 fs.writeFileSync(path.join(root,'dist','audio',profile.id+'-low-demo.wav'),wav(resample(lowMix,24000),24000));
 manifest.profiles.push(entry);
 console.log(profile.name+': 16 samples and 8.25-second audition rendered.');
}
fs.writeFileSync(path.join(root,'dist','manifest.js'),'window.GRUK_VOICES = '+JSON.stringify(manifest,null,2)+';\n');
fs.writeFileSync(path.join(root,'assets','render-report.json'),JSON.stringify(report,null,2)+'\n');
console.log('Validated '+report.length+' non-silent samples. Maximum sample peak: '+Math.max(...report.map(r=>r.peak)).toFixed(4));
