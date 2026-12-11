const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..'),data=JSON.parse(fs.readFileSync(path.join(root,'assets/speech/manifest.json'),'utf8'));
const {plan,intents}=require('../dist/speech-plan.js'),rate=24000;
const samples=Object.fromEntries(data.bank.map(clip=>{
 const b=fs.readFileSync(path.join(root,'dist',clip.url)),a=new Float64Array((b.length-44)/2);
 for(let i=0;i<a.length;i++)a[i]=b.readInt16LE(44+i*2)/32768;
 return [clip.id,a];
}));
function at(a,p){const i=Math.floor(p);return i>=a.length-1?0:a[i]*(1-(p-i))+a[i+1]*(p-i);}
function wav(a){
 const b=Buffer.alloc(44+a.length*2);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);
 b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*2,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(a.length*2,40);
 for(let i=0;i<a.length;i++){assert(Number.isFinite(a[i])&&Math.abs(a[i])<.65);b.writeInt16LE(Math.round(a[i]*32767),44+i*2);}return b;
}
const manifest={text:'You bring ears. Gruk brings gear. Good arrangement.',seed:17,pace:1,intensity:.6,demos:[]};
fs.mkdirSync(path.join(root,'dist/audio/intents'),{recursive:true});
for(const intent of intents){
 const p=plan(manifest.text,data.bank,{...manifest,intent:intent.id}),mix=new Float64Array(Math.ceil(p.duration*rate));
 for(const event of p.events){
  const a=samples[event.id],speed=event.playbackRate||1,start=Math.round(event.at*rate),length=Math.ceil(a.length/speed);
  for(let i=0;i<length&&start+i<mix.length;i++)mix[start+i]+=at(a,i*speed)*event.gain;
 }
 const url='audio/intents/'+intent.id+'.wav';fs.writeFileSync(path.join(root,'dist',url),wav(mix));
 manifest.demos.push({id:intent.id,url,seconds:mix.length/rate});
}
fs.writeFileSync(path.join(root,'dist/intent-exports.js'),'window.GRUK_INTENT_EXPORTS = '+JSON.stringify(manifest,null,2)+';\n');
console.log('Rendered six intent examples from the same sentence at 60% intensity.');
