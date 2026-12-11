// Twelve-second orange-juice gag, derived from the selected Storm direction and approved Gruk bank.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto'),{plan}=require('../dist/speech-plan.js');
const root=path.resolve(__dirname,'..'),assets=path.join(root,'assets/dragon-balls'),rate=24000,file=path.join(assets,'manifest.json'),data=JSON.parse(fs.readFileSync(file,'utf8'));
function read(url){const b=fs.readFileSync(path.join(root,'dist',url)),channels=b.readUInt16LE(22),n=(b.length-44)/2/channels;assert.equal(b.readUInt32LE(24),rate);return Array.from({length:channels},(_,c)=>Float64Array.from({length:n},(_,i)=>b.readInt16LE(44+(i*channels+c)*2)/32768));}
function at(a,p){const i=Math.floor(p),u=p-i;return i<0||i>=a.length-1?0:a[i]*(1-u)+a[i+1]*u;}
function stats(ch){let peak=0,sum=0;for(const a of ch)for(const x of a){assert(Number.isFinite(x));peak=Math.max(peak,Math.abs(x));sum+=x*x;}return {seconds:ch[0].length/rate,channels:ch.length,peak,rms:Math.sqrt(sum/(ch[0].length*ch.length))};}
function normalize(a,rms,peak){const s=stats([a]),gain=Math.min(rms/s.rms,peak/s.peak);return a.map(x=>x*gain);}
function save(id,ch){const n=ch[0].length,b=Buffer.alloc(44+n*ch.length*2);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(ch.length,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*ch.length*2,28);b.writeUInt16LE(ch.length*2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(b.length-44,40);for(let i=0;i<n;i++)for(let c=0;c<ch.length;c++){assert(Math.abs(ch[c][i])<.8);b.writeInt16LE(Math.round(ch[c][i]*32767),44+2*(i*ch.length+c));}const url='audio/dragon-balls/'+id+'.wav';fs.writeFileSync(path.join(root,'dist',url),b);fs.writeFileSync(path.join(assets,'masters',id+'.wav'),b);return url;}
function rng(seed){return()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296*2-1;};}
const storm=data.calls.find(c=>c.id==='storm'),source=read(storm.url)[0];let deep=new Float64Array(Math.ceil(source.length/.58));let lp=0,hp=0,previous=0;for(let i=0;i<deep.length;i++){const t=i/rate,x=at(source,i*.58)+.24*at(source,i*.43)+.12*at(source,i*.586-1900);hp=.996*(hp+x-previous);previous=x;lp+=.24*(hp-lp);deep[i]=Math.tanh(lp*1.6)*Math.min(1,t/.16,(deep.length-1-i)/(rate*.4));}const dry=deep.slice();for(const [delay,gain]of [[.137,.14],[.281,.07]])for(let i=Math.round(delay*rate);i<deep.length;i++)deep[i]+=dry[i-Math.round(delay*rate)]*gain*Math.min(1,(deep.length-1-i)/(rate*.4));deep=normalize(deep,.12,.5);
data.deepCall={id:'elder-storm',name:'Storm of the elder dragon',description:'Storm in the clouds lowered about nine semitones, with a deeper double, slower breath and cavernous echoes.',url:save('elder-storm-call',[deep]),...stats([deep]),parent:'storm',playbackScale:.58,sourceHash:crypto.createHash('sha256').update(fs.readFileSync(path.join(root,'dist',storm.url))).digest('hex')};
const tracks=[],length=rate*12,mix=[new Float64Array(length),new Float64Array(length)];function add(id,a,start,gain=1,pan=0){const ch=Array.isArray(a)?a:[a];for(let c=0;c<2;c++){const input=ch[Math.min(c,ch.length-1)],balance=c===0?1-Math.max(0,pan):1+Math.min(0,pan);for(let i=0;i<input.length&&Math.round(start*rate)+i<length;i++)mix[c][Math.round(start*rate)+i]+=input[i]*gain*balance;}tracks.push({id,at:start,seconds:ch[0].length/rate,gain,pan});}
const charge=new Float64Array(rate*2.1);let phase=0;for(let i=0;i<charge.length;i++){const t=i/rate,u=Math.min(1,t/2);phase+=2*Math.PI*(92+170*u*u)/rate;charge[i]=(.07*Math.sin(phase)+.025*Math.sin(phase*1.503))*u*u*Math.min(1,(2.1-t)/.12);}add('gathering-energy',charge,0);
const arrival=new Float64Array(rate*2),rand=rng(701);let noise=0;for(let i=0;i<arrival.length;i++){const t=i/rate;noise+=.07*(rand()-noise);arrival[i]=at(deep,i+.55*rate)*Math.min(1,t/.12,(2-t)/.4)+(.13*Math.sin(2*Math.PI*49*t)+.1*noise)*Math.exp(-t*7)*Math.min(1,t/.01);}add('elder-dragon-arrival',arrival,2,.95);
const glow=read(data.glows.find(g=>g.id==='pulse').url).map(a=>Float64Array.from({length:rate*9},(_,i)=>a[i%a.length]*Math.min(1,i/(rate*.65),(rate*9-1-i)/(rate*2.5))));add('golden-presence',glow,0,.12/.45);
const bank=JSON.parse(fs.readFileSync(path.join(root,'assets/speech/manifest.json'),'utf8')).bank,samples=Object.fromEntries(bank.map(c=>[c.id,read(c.url)[0]])),lines=[];
for(const [id,text,intent,start,limit]of [['wish','Gruk wishes for orange juice.','casual',4,6],['delivery','Gruk get those to you. Eventually. Congratulations.','dismissive',9,12]]){const p=plan(text,bank,{intent,intensity:.6,seed:17,pace:1});assert(start+p.duration<limit);const a=new Float64Array(Math.ceil(p.duration*rate));for(const event of p.events){const sound=samples[event.id],speed=event.playbackRate||1;for(let i=0;i<Math.ceil(sound.length/speed)&&Math.round(event.at*rate)+i<a.length;i++)a[Math.round(event.at*rate)+i]+=at(sound,i*speed)*event.gain;}add(id,a,start,.85);lines.push({id,text,intent,at:start,seconds:p.duration,wordEvents:p.wordEvents,url:save('juice-'+id,[a])});}
const puff=new Float64Array(rate*.65);const r=rng(304);let puffNoise=0;for(let i=0;i<puff.length;i++){const t=i/rate;puffNoise+=.13*(r()-puffNoise);const env=Math.min(1,t/.012)*Math.exp(-t*9)*Math.min(1,(.65-t)/.12);puff[i]=(.12*Math.sin(2*Math.PI*1046.5*t)+.065*Math.sin(2*Math.PI*1568*t)+puffNoise*.15)*env;}add('juice-puff',puff,6,.65);
const scatter=[new Float64Array(rate*2.8),new Float64Array(rate*2.8)],departures=[];
for(let n=0;n<7;n++){
 const depart=6.25+n*.17,duration=1.15+(n%2)*.18,pan=[-.85,.8,-.55,.55,-.25,.2,.95][n],r=rng(400+n),a=new Float64Array(Math.ceil(duration*rate));let wind=0,lowNoise=0;const bounceTimes=[.36,.76].slice(0,n%2?1:2);
 for(let i=0;i<a.length;i++){
  const t=i/rate,noise=r();wind+=.23*(noise-wind);lowNoise+=.055*(noise-lowNoise);
  // A ripping launch, fast air movement, then heavy body impacts and broken debris.
  a[i]=(.24*(noise-wind)*Math.exp(-t*65)+.12*wind*Math.exp(-t*7)+.10*Math.sin(2*Math.PI*(180*t-100*t*t))*Math.exp(-t*24))*Math.min(1,t/.002);
  for(const [j,b]of bounceTimes.entries()){
   const q=t-b;if(q<0||q>=.34)continue;
   const attack=Math.min(1,q/.0018),tail=Math.min(1,(.34-q)/.06),strength=j===0?1:.75;
   const thump=.38*Math.sin(2*Math.PI*((68+n*6)*q+1.4*(1-Math.exp(-q*42))))*Math.exp(-q*16);
   const slam=.34*wind*Math.exp(-q*25)+.22*(noise-wind)*Math.exp(-q*80);
   const body=.11*Math.sin(2*Math.PI*(210+n*19)*q)*Math.exp(-q*24);
   const debris=(.18*lowNoise+.07*(noise-wind)*Math.pow(.5+.5*Math.sin(q*(185+n*23)),8)) *Math.exp(-q*9);
   a[i]+=(thump+slam+body+debris)*attack*tail*strength;
  }
  a[i]*=Math.min(1,(a.length-1-i)/(rate*.025));
 }
 for(let c=0;c<2;c++){const balance=c===0?1-Math.max(0,pan):1+Math.min(0,pan);for(let i=0;i<a.length&&Math.round((depart-6.2)*rate)+i<scatter[c].length;i++)scatter[c][Math.round((depart-6.2)*rate)+i]+=a[i]*balance;}
 tracks.push({id:'orb-'+(n+1),at:depart,seconds:duration,gain:1,pan});departures.push({orb:n+1,at:depart,seconds:duration,pan,bounces:bounceTimes.map(t=>t+depart)});
}
// Control overlapping crash peaks as one stereo layer, preserving the impact positions.
for(const channel of scatter)for(let i=0;i<channel.length;i++)channel[i]=.42*Math.tanh(channel[i]/.42);
const scatterLevel=stats(scatter),scatterGain=Math.min(.15/scatterLevel.rms,.52/scatterLevel.peak);for(const channel of scatter)for(let i=0;i<channel.length;i++)channel[i]*=scatterGain;
const crashBaseUrl=save('juice-crash-base',scatter);
// Continuous powered flight: Doppler-like sweeps follow each arc, with golden flares at rebounds.
const energy=[new Float64Array(rate*2.8),new Float64Array(rate*2.8)];
for(const d of departures){const random=rng(900+d.orb),n=Math.round(d.seconds*rate),bounds=[0,...d.bounces.map(t=>t-d.at),d.seconds];let phase=0,shimmer=0,air=0,airLow=0;
 for(let i=0;i<n;i++){
  const t=i/rate,u=t/d.seconds,noise=random();air+=.32*(noise-air);airLow+=.045*(noise-airLow);
  let arc=bounds.findIndex((b,j)=>j<bounds.length-1&&t>=b&&t<bounds[j+1]);if(arc<0)arc=bounds.length-2;
  const travel=(t-bounds[arc])/(bounds[arc+1]-bounds[arc]),frequency=(360+d.orb*31)+(850-arc*90)*Math.sin(Math.PI*travel)-330*travel;
  phase+=2*Math.PI*frequency/rate;shimmer+=2*Math.PI*(frequency*2.01+57)/rate;
  const rushing=.10*(air-airLow)*(.5+.5*Math.sin(Math.PI*travel));
  const aura=.055*Math.sin(phase+1.4*Math.sin(phase*.498))+.027*Math.sin(shimmer);
  let flare=0;for(const bounce of d.bounces){const q=t-(bounce-d.at);if(q>=0&&q<.18)flare+=(.09*Math.sin(2*Math.PI*(1720+d.orb*69)*q)+.12*(noise-air))*Math.exp(-q*23)*Math.min(1,q/.004,(.18-q)/.04);}
  const env=Math.min(1,t/.025,(d.seconds-t)/.16),sample=(rushing+aura+flare)*env,pan=d.pan*(.25+.75*u),start=Math.round((d.at-6.2)*rate)+i;
  if(start<energy[0].length){energy[0][start]+=sample*(1-Math.max(0,pan));energy[1][start]+=sample*(1+Math.min(0,pan));}
 }
}
const energyLevel=stats(energy),energyGain=Math.min(.105/energyLevel.rms,.36/energyLevel.peak);for(const channel of energy)for(let i=0;i<channel.length;i++)channel[i]*=energyGain;
for(let c=0;c<2;c++)for(let i=0;i<scatter[c].length;i++)scatter[c][i]=.57*Math.tanh((scatter[c][i]+energy[c][i])/.57);
add('seven-powered-orb-crashes',scatter,6.2);
const retreat=new Float64Array(rate*.9);for(let i=0;i<retreat.length;i++){const t=i/rate;retreat[i]=at(deep,(.9-t)*rate)*.17*Math.sin(Math.PI*t/.9)**2;}add('dragon-retreat',retreat,6.05);
const cues=[{at:0,label:'Golden energy gathers'},{at:2,label:'The elder dragon rises'},{at:4,label:lines[0].text},{at:6,label:'Orange juice. With a tiny umbrella.'},{at:6.25,label:'The seven balls scatter'},{at:9,label:lines[1].text},{at:12,label:'The drink stays. The wish is spent.'}];
data.preferredBase='storm';data.defaults.call='elder-storm';data.status='Storm in the clouds selected as the base; deeper elder-dragon revision and orange-juice sequence prepared for audition.';data.gag={name:'One legendary wish. One orange juice.',seconds:12,url:save('orange-juice-gag',mix),previewUrl:save('orange-juice-preview',mix.map(a=>a.map(x=>x*.45))),...stats(mix),lines,tracks,departures,cues,juiceAt:6,scatterAt:6.25,crashBaseUrl,scatterRevision:'golden-energy-crashes-v2',energyLevels:stats(energy),scatterLevels:stats(scatter),dialogueAt:9,effects:[{id:'charge',name:'Gathering energy',url:save('juice-charge',[charge])},{id:'arrival',name:'Elder dragon arrival',url:save('juice-arrival',[arrival])},{id:'puff',name:'Juice puff and chime',url:save('juice-puff',[puff])},{id:'scatter',name:'Golden rush, slams and crashes',url:save('juice-scatter',scatter)},{id:'energy',name:'Golden flight energy only',url:save('juice-flight-energy',energy)}],mixNote:'One pre-rendered scene mix. At 45% scene volume, glow is authored at 12%; independent glow audition is stopped when starting the scene.',grukSource:'assets/speech/manifest.json',sourceHashes:bank.map(c=>({url:c.url,sha256:crypto.createHash('sha256').update(fs.readFileSync(path.join(root,'dist',c.url))).digest('hex')}))};fs.writeFileSync(file,JSON.stringify(data,null,2)+'\n');fs.writeFileSync(path.join(root,'dist/dragon-balls-manifest.js'),'window.DRAGON_BALL_AUDIO = '+JSON.stringify(data,null,2)+';\n');console.log(JSON.stringify({deep:data.deepCall.seconds,scene:data.gag.seconds,peak:data.gag.peak,lines:lines.map(l=>({text:l.text,start:l.at,end:l.at+l.seconds}))}));

require('./render-dragon-energy-variants.cjs');
