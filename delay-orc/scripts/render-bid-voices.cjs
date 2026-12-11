// Short auction calls derived from the existing approved Delay Orc source banks.
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto'), assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..'), rate = 24000;
const sourceRoot = path.resolve(root, '..');
const output = path.join(root, 'dist/audio/bid-voices');
const assets = path.join(root, 'assets/bid-voices');
const images = path.join(root, 'dist/images/bid-voices');
for (const dir of [output, assets, images]) fs.mkdirSync(dir, {recursive: true});
const hash = b => crypto.createHash('sha256').update(b).digest('hex');
const provenance = [];
function read(file) {
  const b = fs.readFileSync(path.join(root, file));
  assert.equal(b.readUInt16LE(20), 1); assert.equal(b.readUInt16LE(22), 1);
  assert.equal(b.readUInt32LE(24), rate); assert.equal(b.toString('ascii', 36, 40), 'data');
  provenance.push({file, sha256: hash(b)});
  return Float64Array.from({length: (b.length - 44) / 2}, (_, i) => b.readInt16LE(44 + i * 2) / 32768);
}
const banks = {
  masculine: ['gruk-base', 'elf-base', 'gruk-long', 'elf-long'].map(x => read('dist/audio/speech/' + x + '.wav')),
  feminine: ['ah', 'eh', 'oo', 'held'].map(x => read('dist/audio/ronni/composed-sound-' + x + '.wav')),
};
const profiles = [
  {id:'gruk', name:'Gruk', race:'Orc host', voice:'masculine', style:'Chesty grunt', copy:'One firm, familiar grunt. Keep his selected voice recognizable.', speed:1, cut:3300, rough:.10, wobble:0, pitch:-.06, pulses:[[0,.31,0]], color:'#b8cf79', art:'gruk/waiting-a.png'},
  {id:'morg', name:'Morg', race:'Goblin', voice:'masculine', style:'Sharp double yelp', copy:'Two quick, nasal bursts, with a rising finish.', speed:1.48, cut:4700, rough:.23, wobble:.025, pitch:.12, pulses:[[0,.18,1],[.20,.20,0]], color:'#b4df9c', art:'characters/stylized/morg.png'},
  {id:'thrak', name:'Thrak', race:'Ogre', voice:'masculine', style:'Deep bellow', copy:'A broad, low call with a strong attack and short falling tail.', speed:.66, cut:2100, rough:.25, wobble:.012, pitch:-.16, pulses:[[0,.54,2]], color:'#dfb99b', art:'characters/stylized/thrak.png'},
  {id:'durn', name:'Durn', race:'Troll', voice:'masculine', style:'Gravelly croak', copy:'A throaty, wavering grunt. Rougher and narrower than Thrak.', speed:.80, cut:2600, rough:.48, wobble:.065, pitch:-.08, pulses:[[0,.41,3]], color:'#91d2c9', art:'characters/stylized/durn.png'},
  {id:'karr', name:'Karr', race:'Dragonborn', voice:'masculine', style:'Resonant rasp', copy:'An assertive growl with a restrained metallic throat edge.', speed:.88, cut:3700, rough:.40, wobble:.018, pitch:.02, ring:.14, pulses:[[0,.43,2]], color:'#efc36c', art:'characters/stylized/karr-crimson-armor.png'},
  {id:'nix', name:'Nix', race:'Tiefling', voice:'feminine', style:'Rising two-note call', copy:'A bright, sly upturn using the nonspectral Ronni source vowels.', speed:.90, cut:4300, rough:.08, wobble:.012, pitch:.16, pulses:[[0,.19,0],[.22,.22,1]], color:'#ee9a9e', art:'characters/stylized/nix.png'},
  {id:'vesh', name:'Vesh', race:'Elf', voice:'masculine', style:'Clipped clear call', copy:'A light, precise vowel with very little grit or lingering echo.', speed:1.25, cut:4700, rough:.025, wobble:0, pitch:.07, pulses:[[0,.29,1]], color:'#caa5ed', art:'characters/stylized/vesh-v2.png'},
  {id:'zug', name:'Zug', race:'Orc', voice:'masculine', style:'Rough bark', copy:'A lower, more abrupt bark than Gruk, with a tiny answering grunt.', speed:.91, cut:3100, rough:.32, wobble:.024, pitch:-.12, pulses:[[0,.25,1],[.28,.14,0]], color:'#b7d47f', art:'characters/stylized/zug.png'},
];
function stats(pcm) {
  let peak=0, energy=0;
  for(const x of pcm){assert(Number.isFinite(x));peak=Math.max(peak,Math.abs(x));energy+=x*x;}
  return {seconds:pcm.length/rate, peak, rms:Math.sqrt(energy/pcm.length)};
}
function wav(pcm) {
  const b=Buffer.alloc(44+pcm.length*2);
  b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);
  b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(rate,24);b.writeUInt32LE(rate*2,28);
  b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(b.length-44,40);
  pcm.forEach((x,i)=>{assert(Math.abs(x)<1);b.writeInt16LE(Math.round(x*32767),44+i*2);});return b;
}
const clips=[];
for(const p of profiles) {
  const artSource='static/images/auction/'+p.art, b=fs.readFileSync(path.join(sourceRoot,artSource));
  p.image='images/bid-voices/'+p.id+'.png';fs.writeFileSync(path.join(root,'dist',p.image),b);
  provenance.push({file:'../'+artSource,sha256:hash(b)});
  for(let take=0;take<3;take++) {
    const end=Math.max(...p.pulses.map(([start,seconds])=>start+seconds))+.065;
    const pcm=new Float64Array(Math.ceil(end*rate));
    for(const [start,duration,which] of p.pulses) {
      const src=banks[p.voice][which], count=Math.round(duration*rate), offset=Math.round(start*rate);
      let pos=0;
      for(let i=0;i<count;i++) {
        const t=i/rate,u=i/count,j=Math.floor(pos);
        const x=j>=src.length-1?0:src[j]*(1-pos+j)+src[j+1]*(pos-j);
        pos+=p.speed*[.97,1,1.035][take]*(1+p.pitch*u+p.wobble*Math.sin(2*Math.PI*(19+take*2)*t));
        const env=Math.max(0,Math.min(1,i/(rate*.006),(count-1-i)/(rate*.045)))*(1-.18*u);
        pcm[offset+i]+=x*env;
      }
    }
    let low=0,high=0,previous=0;
    const lp=1-Math.exp(-2*Math.PI*p.cut/rate),hp=Math.exp(-2*Math.PI*70/rate);
    for(let i=0;i<pcm.length;i++) {
      high=hp*(high+pcm[i]-previous);previous=pcm[i];low+=lp*(high-low);
      const body=low*(1-p.rough)+Math.tanh(low*4.5)*p.rough;
      pcm[i]=body*(1-(p.ring||0)+(p.ring||0)*Math.sin(2*Math.PI*81*i/rate));
    }
    const s=stats(pcm),gain=Math.min(.82/s.peak,.22/s.rms);
    for(let i=0;i<pcm.length;i++)pcm[i]*=gain;
    pcm[0]=pcm[pcm.length-1]=0;
    const id=p.id+'-'+(take+1),url='audio/bid-voices/'+id+'.wav',bytes=wav(pcm);
    fs.writeFileSync(path.join(root,'dist',url),bytes);
    const peaks=Array.from({length:72},(_,k)=>{let max=0;for(let i=Math.floor(k*pcm.length/72);i<Math.floor((k+1)*pcm.length/72);i++)max=Math.max(max,Math.abs(pcm[i]));return +max.toFixed(3);});
    clips.push({id,character:p.id,take:take+1,url,sha256:hash(bytes),...stats(pcm),waveform:peaks});
  }
}
const tap=fs.readFileSync(path.join(sourceRoot,'static/audio/auction/bid-accepted.mp3'));
fs.writeFileSync(path.join(output,'current-tap.mp3'),tap);
provenance.push({file:'../static/audio/auction/bid-accepted.mp3',sha256:hash(tap),source:'https://pixabay.com/sound-effects/place-100513/',credit:'89o (Freesound), uploaded by freesound_community; Pixabay Content License. Unchanged copy of the existing credited shop cue.'});
const speech='dist/audio/dragon-balls/juice-wish.wav';provenance.push({file:speech,sha256:hash(fs.readFileSync(path.join(root,speech)))});
const manifest={version:1,sampleRate:rate,status:'Listening drafts; no live auction integration',source:'Existing selected Gruk speech bank and nonspectral Ronni vowels, with per-character pitch, articulation, filtering, and saturation. Synthetic gibberish calls, not intelligible words.',profiles,clips,provenance,speech:'audio/dragon-balls/juice-wish.wav',tap:'audio/bid-voices/current-tap.mp3',defaults:{master:.65,bid:.8,speech:.65},maxBidVoices:2};
fs.writeFileSync(path.join(assets,'manifest.json'),JSON.stringify(manifest,null,2)+'\n');
fs.writeFileSync(path.join(root,'dist/bid-voices-manifest.js'),'window.BID_VOICES = '+JSON.stringify(manifest,null,2)+';\n');
console.log(JSON.stringify({characters:profiles.length,clips:clips.length,seconds:[Math.min(...clips.map(c=>c.seconds)),Math.max(...clips.map(c=>c.seconds))],rms:[Math.min(...clips.map(c=>c.rms)),Math.max(...clips.map(c=>c.rms))],maxPeak:Math.max(...clips.map(c=>c.peak))}));
