const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const lines=require('../static/audio/auction/manifest.json').lines.filter(line=>line.item_slug==='necronomicon' && line.speaker==='Necronomicon');
function fixture(reduce=false) {
  const classes=new Set(), events={}, motions=[];
  const mouth={animate(frames,options){const motion={frames,options,cancelled:false,cancel(){this.cancelled=true;}};motions.push(motion);return motion;}};
  const actor={classList:{add:n=>classes.add(n),remove:n=>classes.delete(n)},querySelector:()=>mouth};
  const document={hidden:false,querySelector:()=>actor,addEventListener:(n,f)=>events[n]=f};
  const window={addEventListener(){}};
  vm.runInNewContext(fs.readFileSync('static/js/auction-mouth.js','utf8'),{window,document,matchMedia:()=>({matches:reduce,addEventListener(){}})});
  return {api:window.auctionMouth,classes,events,document,motions};
}
test('All six book lines follow their own words and full clip duration',()=>{
  const f=fixture();assert.equal(lines.length,6);
  for(const line of lines){f.api.speak(line);const m=f.motions.at(-1);assert.equal(m.options.duration,line.seconds*1000);
    assert(m.frames.every((frame,i)=>frame.offset>=0&&frame.offset<=1&&(!i||frame.offset>=m.frames[i-1].offset)));
    for(const word of line.words)assert(m.frames.some(frame=>frame.opacity===1&&Math.abs(frame.offset-word.at/line.seconds)<.0001));
    m.onfinish();assert(!f.classes.has('is-speaking'));
  }
});
test('Tomb ending moves beyond three seconds, pauses after vermin, and cancels on replacement or hiding',()=>{
  const f=fixture(),line=lines.find(l=>l.id==='book-sold');f.api.speak(line);const first=f.motions.at(-1);
  const at=seconds=>first.frames.filter(frame=>frame.offset<=seconds/line.seconds).at(-1).opacity;
  assert.equal(at(1.93),0);assert.equal(at(3.42),1);
  f.api.speak(lines[0]);assert(first.cancelled);
  f.document.hidden=true;f.events.visibilitychange();assert(f.motions.at(-1).cancelled);assert(!f.classes.has('is-speaking'));
});
test('Muted caption fallback is bounded and reduced motion holds one static pose',()=>{
  const f=fixture(true);f.api.speak({text:'Do not fold the corners.'});const m=f.motions.at(-1);
  assert(m.options.duration>1000);assert(m.frames.every(frame=>frame.opacity===1));m.onfinish();assert(!f.classes.has('is-speaking'));
});
