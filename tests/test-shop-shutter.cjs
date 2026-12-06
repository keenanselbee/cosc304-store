const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
function fixture({decodeDelay=0,resumeDelay=0,missing=false,blocked=false,muted=false,reduced=false}={}) {
  const timers=[],events={},starts=[],motion=[],classes={add(){},remove(){},contains(){return false}};
  const later=(fn,ms)=>{const timer=setTimeout(fn,ms);timers.push(timer);return timer;};
  const gain={gain:{value:0,setValueAtTime(value){this.value=value}},connect(){}};
  const context={state:'suspended',currentTime:0,createGain:()=>gain,
    resume(){return blocked?new Promise(()=>{}):new Promise(resolve=>later(()=>{this.state='running';resolve()},resumeDelay))},
    decodeAudioData:()=>new Promise(resolve=>later(()=>resolve({duration:3}),decodeDelay)),
    createBufferSource:()=>({connect(){},start(at,offset){starts.push({at,offset})},disconnect(){}}),close:async()=>{}};
  const shutter={style:{},classList:classes,animate:(frames,options)=>{motion.push(options);return {finished:Promise.resolve()}}};
  const document={hidden:false,documentElement:{classList:classes},
    querySelector:selector=>selector==='#shop-shutter'?shutter:selector==='.store-frame'?{classList:classes}:{},
    querySelectorAll:()=>[],addEventListener:(name,fn)=>events[name]=fn};
  const window={AudioContext:class{constructor(){return context}},shopVoice:{snapshot:()=>({running:true}),setMuted(){},stop(){}},addEventListener(){}};
  vm.runInNewContext(fs.readFileSync('static/js/shop-shutter.js','utf8'),{window,document,
    fetch:async()=>({ok:!missing,arrayBuffer:async()=>new ArrayBuffer(8)}),
    localStorage:{getItem:()=>String(muted)},sessionStorage:{getItem:()=>null},
    matchMedia:()=>({matches:reduced}),setTimeout:later,clearTimeout});
  return {api:window.shopShutter,starts,motion,document,events,gain,
    cleanup:()=>timers.forEach(clearTimeout)};
}
for(const [name,options] of [['warm',{}],['cold decode',{decodeDelay:450}],['slow resume',{resumeDelay:450}]]) {
  test(`Shutter waits for ${name} audio before synchronized closure`,async()=>{
    const f=fixture(options);try{
      await f.api.close();assert.equal(f.starts.length,1);
      assert.equal(f.motion[0].duration,1915);assert.equal(f.motion[0].delay,50);
      assert.equal(f.starts[0].at,.05);assert.equal(f.starts[0].offset,0);
    }finally{f.cleanup()}
  });
}
for(const [name,options] of [['missing recording',{missing:true}],['blocked autoplay',{blocked:true}],['muted',{muted:true}]]) {
  test(`Shutter keeps a bounded silent fallback for ${name}`,async()=>{
    const f=fixture(options);try{
      const start=Date.now();await f.api.close();assert(Date.now()-start<1500);
      assert.equal(f.starts.length,0);assert.equal(f.motion.length,1);
    }finally{f.cleanup()}
  });
}
test('A recording that arrives after the fallback never plays a detached slam',async()=>{
  const f=fixture({decodeDelay:1200});try{
    await f.api.close();assert.equal(f.starts.length,0);
    await new Promise(resolve=>setTimeout(resolve,300));assert.equal(f.starts.length,0);
  }finally{f.cleanup()}
});
test('Returning to the tab restores shutter gain; reduced motion keeps impact only',async()=>{
  const f=fixture({reduced:true});try{
    await f.api.prepareAudio();f.document.hidden=true;f.events.visibilitychange();assert.equal(f.gain.gain.value,0);
    f.document.hidden=false;f.events.visibilitychange();assert.equal(f.gain.gain.value,.6);
    await f.api.close();assert.equal(f.starts[0].offset,1.915);assert.equal(f.motion.length,0);
  }finally{f.cleanup()}
});
