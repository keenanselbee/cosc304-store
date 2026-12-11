// Breath-led collective shock, using the existing crowd vowels plus original filtered noise.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto'),P=require('../dist/audience-plan.js');
const root=path.resolve(__dirname,'..'),rate=24000,out=path.join(root,'dist/audio/shock'),assets=path.join(root,'assets/shock');fs.mkdirSync(out,{recursive:true});fs.mkdirSync(assets,{recursive:true});
const hash=b=>crypto.createHash('sha256').update(b).digest('hex'),sources=[];
function read(id){const rel='dist/audio/audience/'+id+'.wav',b=fs.readFileSync(path.join(root,rel));assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt16LE(22),1);assert.equal(b.readUInt32LE(24),rate);if(!sources.some(s=>s.file===rel))sources.push({file:rel,sha256:hash(b)});return Float64Array.from({length:(b.length-44)/2},(_,i)=>b.readInt16LE(44+2*i)/32768);}
function at(a,p){const i=Math.floor(p);return i<0||i>=a.length-1?0:a[i]*(1-p+i)+a[i+1]*(p-i);}
function stats(ch){let peak=0,sum=0,n=0;for(const a of ch)for(const x of a){assert(Number.isFinite(x));peak=Math.max(peak,Math.abs(x));sum+=x*x;n++;}return {peak,rms:Math.sqrt(sum/n),seconds:ch[0].length/rate};}
function wav(ch){const b=Buffer.alloc(44+ch[0].length*ch.length*2);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(ch.length,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*ch.length*2,28);b.writeUInt16LE(ch.length*2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(b.length-44,40);for(let i=0;i<ch[0].length;i++)for(let c=0;c<ch.length;c++){assert(Math.abs(ch[c][i])<1);b.writeInt16LE(Math.round(ch[c][i]*32767),44+2*(i*ch.length+c));}return b;}
const groups={deep:[['orc','masculine'],['ogre','masculine'],['troll','masculine'],['orc','masculine'],['dragonborn','masculine']],rasp:[['goblin','masculine'],['goblin','masculine'],['goblin','masculine']],light:[['orc','feminine'],['ogre','feminine'],['goblin','feminine'],['tiefling','feminine'],['elf','feminine']]};
const data={version:1,defaultVariant:'ripple',reactionDelay:.1,returnAt:2.4,duration:3.6,variants:[{id:'collective',label:'Collective shock',description:'A tight intake of breath, then a stunned guttural response.'},{id:'ripple',label:'Ripple of disbelief',description:'The gasp travels across the room, followed by confused muttering.'}],clips:[],demos:[],sources,artwork:{},effect:{}};const rendered={};
for(const variant of data.variants)for(const [group,cast]of Object.entries(groups)){
 const channels=[new Float64Array(rate*2.8),new Float64Array(rate*2.8)],rnd=P.random(71+group.length*31),onsets=[];
 for(let k=0;k<cast.length;k++){
  const [race,voice]=cast[k],vowel=read(race+'-'+voice+'-gasp'),mutter=read(race+'-'+voice+'-murmur'),pan=-.75+1.5*k/Math.max(1,cast.length-1),start=variant.id==='collective'?.015+k*.012:k*.065+rnd()*.035;onsets.push(start);
  const breathSeconds=group==='deep'?.23:group==='rasp'?.14:.19,breathN=Math.floor(breathSeconds*rate),pulse=new Float64Array(rate),speed=.91+rnd()*.16;
  let lp=0,hp=0,prev=0;const low=1-Math.exp(-2*Math.PI*(group==='deep'?1900:group==='rasp'?4200:3200)/rate),high=Math.exp(-2*Math.PI*(group==='deep'?170:350)/rate);
  for(let i=0;i<breathN;i++){const white=rnd()*2-1;hp=high*(hp+white-prev);prev=white;lp+=low*(hp-lp);const u=i/breathN,env=Math.pow(Math.sin(Math.PI*u),.8);pulse[i]=lp*env*.24;}
  const vowelStart=Math.round((breathSeconds*.62)*rate),length=Math.min(Math.floor(vowel.length/speed),Math.floor(.48*rate));
  for(let i=0;i<length;i++){const u=i/length,env=Math.max(0,Math.min(1,i/(rate*.018),(length-1-i)/(rate*.07)));pulse[vowelStart+i]+=at(vowel,i*speed)*env*.8*(1-.3*u);}
  function add(a,atSeconds,gain){const offset=Math.round(atSeconds*rate);for(let i=0;i<a.length&&offset+i<channels[0].length;i++){channels[0][offset+i]+=a[i]*gain*Math.sqrt((1-pan)/2);channels[1][offset+i]+=a[i]*gain*Math.sqrt((1+pan)/2);}}
  add(pulse,start,.82+rnd()*.18);
  // Two quiet, separated afterthoughts inside each composite, not an ongoing babble loop.
  if(k<2){const short=mutter.slice(0,Math.floor(.36*rate));for(let i=0;i<short.length;i++)short[i]*=Math.max(0,Math.min(1,i/(rate*.02),(short.length-1-i)/(rate*.045)));add(short,1.15+k*.4+start,.35);}
 }
 const s=stats(channels),gain=Math.min(.10/s.rms,.56/s.peak);for(const ch of channels)for(let i=0;i<ch.length;i++)ch[i]*=gain;
 const id='shock-'+variant.id+'-'+group,url='audio/shock/'+id+'.wav';fs.writeFileSync(path.join(root,'dist',url),wav(channels));rendered[id]=channels;data.clips.push({id,variant:variant.id,group,url,onsets,...stats(channels)});
}
for(const variant of data.variants){const people=P.roster(25),levels=P.levels(people),channels=[new Float64Array(rate*3.2),new Float64Array(rate*3.2)];for(const group of Object.keys(groups)){const stem=rendered['shock-'+variant.id+'-'+group],gain=levels.beds[group]/.24*.64*.65;for(let c=0;c<2;c++)for(let i=0;i<stem[c].length;i++)channels[c][i+Math.round(data.reactionDelay*rate)]+=stem[c][i]*gain;}const url='audio/shock/demo-'+variant.id+'.wav';fs.writeFileSync(path.join(root,'dist',url),wav(channels));data.demos.push({id:variant.id,url,...stats(channels)});}
const shop=path.resolve(root,'..'),art='static/images/auction/items/unobtainium.png',fx='static/audio/unobtainium-vanish.wav';for(const [key,source,dest]of [['artwork',art,'images/unobtainium.png'],['effect',fx,'audio/shock/unobtainium-vanish.wav']]){const b=fs.readFileSync(path.join(shop,source));fs.writeFileSync(path.join(root,'dist',dest),b);data[key]={source:''+source,url:dest,sha256:hash(b)};}
data.runtimeBytes=data.clips.reduce((sum,c)=>sum+fs.statSync(path.join(root,'dist',c.url)).size,0);
fs.writeFileSync(path.join(assets,'manifest.json'),JSON.stringify(data,null,2)+'\n');fs.writeFileSync(path.join(root,'dist/shock-manifest.js'),'window.AUDIENCE_SHOCK = '+JSON.stringify(data,null,2)+';\n');console.log(JSON.stringify({clips:data.clips.length,MiB:data.runtimeBytes/1048576,demos:data.demos}));
