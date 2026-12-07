const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm');
const observe=require('../scripts/observe-arrival-journey.cjs');
function fixture(fetch=()=>Promise.resolve()){
  let sample,clock=0;
  class Image {constructor(){this.complete=true;this.naturalWidth=100;}decode(){return Promise.resolve();}}
  const background=new Image(),art=new Image(),classes=new Set(['is-ready']);
  const person={dataset:{person:'customer:1'},classList:{contains:()=>art.complete},querySelector:()=>art};
  const people=[person],scene={opacity:'1'};
  const room={classList:{contains:c=>classes.has(c)},querySelector:s=>s==='.room-scene'?scene:background,querySelectorAll:()=>people};
  const item={dataset:{itemSlug:'test'}};
  const document={addEventListener(){},querySelector:s=>s==='#auction-room'?room:item};
  const window={fetch,addEventListener(){},arrivalReadiness:{items:[{slug:'test',readyAt:0}]}};
  vm.runInNewContext(`(${observe.toString()})()`,{window,document,HTMLImageElement:Image,URL,
    location:{pathname:'/auction',href:'https://localhost/auction'},sessionStorage:{getItem:()=>null,setItem(){}},
    performance:{timeOrigin:10000,now:()=>clock},getComputedStyle:n=>n,
    requestAnimationFrame:fn=>{sample=fn;}});
  return {e:window.arrivalJourney,window,background,art,scene,classes,people,frame(){clock+=16;sample();}};
}
test('a ready class does not imply a complete visible scene',async()=>{
  const f=fixture();await f.background.decode();f.scene.opacity='0';f.frame();
  assert(f.e.marks.revealStarted);assert(!f.e.marks.firstSceneVisible);assert(!f.e.marks.sceneComplete);
  f.scene.opacity='.5';f.frame();assert(f.e.marks.firstSceneVisible);assert(!f.e.marks.sceneComplete);
  f.scene.opacity='1';f.frame();assert(f.e.marks.sceneComplete);assert.equal(f.e.visibleGaps.length,0);
});
test('background and initial audience pop-in remains recorded after recovery',async()=>{
  const f=fixture();f.art.complete=false;f.frame();
  assert.deepEqual(Array.from(f.e.visibleGaps,g=>g.key),['background','audience:customer:1']);
  await f.background.decode();f.art.complete=true;f.frame();
  assert(f.e.marks.sceneComplete);assert(f.e.visibleGaps.every(g=>g.initial&&g.end>g.start));
  assert.equal(f.e.audienceChanges.length,1);
});
test('later genuine arrivals are distinguished from initially incomplete artwork',async()=>{
  const f=fixture();await f.background.decode();f.frame();
  f.people.push({dataset:{person:'customer:2'},classList:{contains:()=>false},querySelector:()=>null});f.frame();
  assert.equal(f.e.visibleGaps.length,1);assert.equal(f.e.visibleGaps[0].initial,false);
});
test('a failed signup and its successful retry retain separate request outcomes',async()=>{
  let calls=0;
  const f=fixture(async()=>{
    if(!calls++)throw Object.assign(new Error('Timed out'),{name:'AbortError'});
    return {ok:true,status:200,clone:()=>({json:async()=>({stage:'accepted'})})};
  });
  const submit=()=>f.window.fetch('/auction/entry',{body:JSON.stringify({action:'name'})});
  await assert.rejects(submit(),{name:'AbortError'});
  assert.equal(f.e.entryRequests.length,1);assert.equal(f.e.entryRequests[0].error,'AbortError');
  await submit();await Promise.resolve();
  assert.equal(f.e.entryRequests.length,2);assert.equal(f.e.entryRequests[1].stage,'accepted');
  assert.equal(f.e.entryRequests[0].error,'AbortError');assert(f.e.marks.signupAccepted);
});
