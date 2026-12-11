const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'..'),P=require('../dist/audience-plan.js'),rate=24000;
const out=path.join(root,'dist/audio/audience'),assets=path.join(root,'assets/audience');fs.mkdirSync(out,{recursive:true});fs.mkdirSync(assets,{recursive:true});
const provenance=[];
function read(rel){const b=fs.readFileSync(path.join(root,rel));assert.equal(b.readUInt16LE(20),1);assert.equal(b.readUInt16LE(22),1);assert.equal(b.readUInt32LE(24),rate);provenance.push({file:rel,sha256:crypto.createHash('sha256').update(b).digest('hex')});return Float64Array.from({length:(b.length-44)/2},(_,i)=>b.readInt16LE(44+i*2)/32768);}
const base={masculine:['gruk-base','elf-base','gruk-long','elf-long'].map(x=>read('dist/audio/speech/'+x+'.wav')),feminine:['ah','eh','oo','held'].map(x=>read('dist/audio/ronni/composed-sound-'+x+'.wav'))};
function wav(channels){const frames=channels[0].length,ch=channels.length,b=Buffer.alloc(44+frames*ch*2);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(ch,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*ch*2,28);b.writeUInt16LE(ch*2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(b.length-44,40);for(let i=0;i<frames;i++)for(let c=0;c<ch;c++){assert(Number.isFinite(channels[c][i]));assert(Math.abs(channels[c][i])<1,'clipping');b.writeInt16LE(Math.round(channels[c][i]*32767),44+(i*ch+c)*2);}return b;}
function stats(ch){let peak=0,sum=0,n=0;for(const a of ch)for(const x of a){peak=Math.max(peak,Math.abs(x));sum+=x*x;n++;}return {peak,rms:Math.sqrt(sum/n),seconds:ch[0].length/rate};}
function norm(a,target=.12,ceiling=.65){const s=stats([a]),g=Math.min(target/Math.max(1e-9,s.rms),ceiling/Math.max(1e-9,s.peak));for(let i=0;i<a.length;i++)a[i]*=g;return a;}
function at(a,pos){const i=Math.floor(pos);return i<0||i>=a.length-1?0:a[i]*(1-pos+i)+a[i+1]*(pos-i);}
const settings={orc:{speed:.93,cut:2600,rough:.18},ogre:{speed:.68,cut:1700,rough:.23},goblin:{speed:1.42,cut:4400,rough:.32},troll:{speed:.79,cut:2200,rough:.33},dragonborn:{speed:.85,cut:2900,rough:.38},tiefling:{speed:1.08,cut:3900,rough:.08},elf:{speed:1.19,cut:4300,rough:.02}};
const manifest={version:1,sampleRate:rate,defaultVolume:.65,defaultCount:25,defaultFeminine:.2,source:'Approved Gruk bank and nonspectral Ronni source vowels, reshaped offline into distinct crowd voices.',provenance,voices:[],beds:[],demos:[],limits:{foreground:4,steadyBackground:3,transitionBackground:6,total:10},saleSeconds:8};
const samples={};let index=0;
for(const race of P.races)for(const voice of ['masculine','feminine'])for(const mood of ['murmur','chuckle','gasp','shout']){
 const rnd=P.random(192+index++),spec=settings[race],count=mood==='shout'?4:mood==='chuckle'?4:mood==='gasp'?1:3;
 const chunks=[];let end=0;
 for(let s=0;s<count;s++){
  const src=base[voice][mood==='shout'?s%2===0?2:3:Math.floor(rnd()*4)],speed=spec.speed*(voice==='feminine'?.82:1)*(mood==='shout'?1.07:1)*(mood==='gasp'?1.12:1)*(.92+rnd()*.16);
  const len=Math.min(Math.round(src.length/speed),Math.round(rate*(mood==='chuckle'?.18:mood==='gasp'?.4:mood==='shout'?.50:.3)));
  chunks.push({src,speed,len,start:Math.round(end*rate)});end+=len/rate+(mood==='shout'?.04:mood==='chuckle'?.08:.07+rnd()*.08);
 }
 const a=new Float64Array(Math.ceil((end+.13)*rate));let lp=0,hp=0,prev=0;
 for(const chunk of chunks){let pos=0;for(let i=0;i<chunk.len;i++){const u=i/chunk.len,fall=mood==='murmur'?1-.12*u:mood==='shout'?1+.08*Math.sin(u*Math.PI):1;let x=at(chunk.src,pos);pos+=chunk.speed*fall;const env=Math.min(1,i/(rate*.012),(chunk.len-1-i)/(rate*.035));a[chunk.start+i]+=x*Math.max(0,env)*(mood==='shout'?1.4:1);}}
 const lo=1-Math.exp(-2*Math.PI*spec.cut/rate),hi=Math.exp(-2*Math.PI*65/rate);
 for(let i=0;i<a.length;i++){hp=hi*(hp+a[i]-prev);prev=a[i];lp+=lo*(hp-lp);a[i]=lp*(1-spec.rough)+Math.tanh(lp*3)*spec.rough;}
 // Quiet room taps baked into each voice, with no spectral Ronni double.
 for(let i=a.length-1;i>=0;i--)a[i]+=(a[i-Math.round(.043*rate)]||0)*.12+(a[i-Math.round(.079*rate)]||0)*.06;
 norm(a,mood==='shout'?.19:mood==='gasp'?.13:.105);a[0]=a[a.length-1]=0;
 const id=race+'-'+voice+'-'+mood,url='audio/audience/'+id+'.wav';samples[id]=a;fs.writeFileSync(path.join(root,'dist',url),wav([a]));manifest.voices.push({id,race,voice,mood,url,...stats([a])});
}
const beds={};
for(const group of ['deep','rasp','light'])for(const mode of ['idle','sale']){
 const duration=12,n=duration*rate,ch=[new Float64Array(n),new Float64Array(n)],rnd=P.random(group.length*37+(mode==='sale'?502:31));
 const pool=manifest.voices.filter(v=>v.mood===(mode==='sale'?'shout':'murmur')&&(group==='light'?v.voice==='feminine':group==='rasp'?v.voice==='masculine'&&v.race==='goblin':v.voice==='masculine'&&['orc','ogre','troll','dragonborn'].includes(v.race)));
 const voices=mode==='sale'?72:36;
 for(let k=0;k<voices;k++){const src=samples[pool[Math.floor(rnd()*pool.length)].id],start=Math.floor(rnd()*n),speed=.9+rnd()*.2,pan=rnd()*1.6-.8,g=.5+rnd()*.5;for(let j=0;j<src.length/speed;j++){const x=at(src,j*speed)*g;ch[0][(start+j)%n]+=x*Math.sqrt((1-pan)/2);ch[1][(start+j)%n]+=x*Math.sqrt((1+pan)/2);}}
 const s=stats(ch),g=Math.min((mode==='sale'?.16:.075)/s.rms,.65/s.peak);for(const a of ch)for(let i=0;i<a.length;i++)a[i]*=g;
 // All events wrap around the period, including their attack/release and baked room taps.
 const id=group+'-'+mode,url='audio/audience/bed-'+id+'.wav';beds[id]=ch;fs.writeFileSync(path.join(root,'dist',url),wav(ch));manifest.beds.push({id,group,mode,url,...stats(ch)});
}
for(const scenario of [{id:'small-room',label:'Seven guests',count:7},{id:'busy-room',label:'Fifty guests',count:50},{id:'sold-outburst',label:'Packed room: sale and recovery',count:107,saleAt:4}]){
 const duration=scenario.saleAt?17:10,n=duration*rate,ch=[new Float64Array(n),new Float64Array(n)],people=P.roster(scenario.count),level=P.levels(people),d=P.director(31),events=[];let when=.3;
 while(when<duration-2){const mode=scenario.saleAt&&when>=scenario.saleAt&&when<scenario.saleAt+8?'sale':'idle',e=d.next(people,when,mode);events.push(e);when+=e.next;}
 for(let i=0;i<n;i++){const t=i/rate,activity=scenario.saleAt?Math.min(1,Math.max(0,(t-scenario.saleAt)/.45),Math.max(0,(scenario.saleAt+8-t)/1.4)):0,fade=Math.max(0,Math.min(1,t/1.5,(duration-t)/1.5));for(const group of ['deep','rasp','light'])for(let c=0;c<2;c++)ch[c][i]+=(beds[group+'-idle'][c][i%(12*rate)]*(1-activity)+beds[group+'-sale'][c][i%(12*rate)]*activity*1.75)*level.beds[group]*fade;}
 const ends=[];for(const e of events){const src=samples[e.id],start=Math.round(e.at*rate),len=Math.ceil(src.length/e.rate);for(let k=ends.length-1;k>=0;k--)if(ends[k]<=start)ends.splice(k,1);if(ends.length>=4)continue;ends.push(start+len);for(let i=0;i<len&&start+i<n;i++){const x=at(src,i*e.rate)*e.gain,fade=Math.max(0,Math.min(1,(duration-(start+i)/rate)/1.5));ch[0][start+i]+=x*Math.sqrt((1-e.pan)/2)*fade;ch[1][start+i]+=x*Math.sqrt((1+e.pan)/2)*fade;}}
 for(const a of ch)for(let i=0;i<n;i++)a[i]*=manifest.defaultVolume;
 const url='audio/audience/demo-'+scenario.id+'.wav';fs.writeFileSync(path.join(root,'dist',url),wav(ch));manifest.demos.push({...scenario,url,...stats(ch)});
}
manifest.runtimeBytes=[...manifest.voices,...manifest.beds].reduce((sum,v)=>sum+fs.statSync(path.join(root,'dist',v.url)).size,0);
manifest.decodedFrames=manifest.voices.reduce((n,v)=>n+Math.round(v.seconds*rate),0)+manifest.beds.reduce((n,v)=>n+2*Math.round(v.seconds*rate),0);
fs.writeFileSync(path.join(assets,'manifest.json'),JSON.stringify(manifest,null,2)+'\n');fs.writeFileSync(path.join(root,'dist/audience-manifest.js'),'window.AUDIENCE_MANIFEST = '+JSON.stringify(manifest,null,2)+';\n');
console.log(JSON.stringify({voices:manifest.voices.length,beds:manifest.beds.length,runtimeMiB:manifest.runtimeBytes/1048576,decodedMiBAt48k:manifest.decodedFrames*8/1048576,demos:manifest.demos}));
