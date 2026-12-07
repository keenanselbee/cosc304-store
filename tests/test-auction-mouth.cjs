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

function closingReaction() {
  const source=fs.readFileSync('static/js/auction-live.js','utf8'),scheduled=[],poses=[];
  const closing=lines.find(line=>line.id==='book-sold');
  const element={setAttribute(){},classList:{contains:()=>false,remove(){}}};
  const context={dialogue:null,spokenLines:new Set(),document:{hidden:false},room:element,
    state:{generation:1,round:{id:1,item:{slug:'necronomicon',speaker:'Necronomicon'}}},
    now:()=>0,readingTime:()=>6000,soldLines:()=>[{text:closing.text}],
    $:()=>element,showItemSpeech(){},showGrukSpeech(){},emitCue(){},
    schedule:(ms,fn)=>scheduled.push({ms,fn}),window:{auctionGruk:{play:pose=>poses.push(pose)},auctionAudio:{timing:()=>closing,stopVoice(){}}},
  };
  vm.createContext(context);
  vm.runInContext(source.slice(source.indexOf('  function clearSpeech()'),source.indexOf('  function readingTime('))+
    source.slice(source.indexOf('  function speak('),source.indexOf('  function planItemSpeech()')),context);
  return {context,scheduled,poses,closing};
}
test('Gruk holds the frightened pose halfway through the actual tomb recording and releases it with the line',()=>{
  const f=closingReaction();f.context.speak(f.closing.text,{id:'sold',item:true});
  assert.equal(f.scheduled.length,1);assert.equal(f.scheduled[0].ms,f.closing.seconds*500);
  assert.deepEqual(f.poses,[]);f.scheduled[0].fn();assert.deepEqual(f.poses,['scared-hold']);
  f.context.clearSpeech();assert.deepEqual(f.poses,['scared-hold','waiting']);
});
test('Replacing or clearing the book closing line prevents a late frightened reaction',()=>{
  for(const replacement of [false,true]){
    const f=closingReaction();f.context.speak(f.closing.text,{id:'sold',item:true});
    if(replacement)f.context.speak('Another line.',{id:'next'});else f.context.clearSpeech();
    f.scheduled[0].fn();assert.deepEqual(f.poses,[]);
  }
});
