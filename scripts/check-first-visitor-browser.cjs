// Isolate the first visitor's waiting -> gathering handoff without changing SQL.
const assert=require('node:assert/strict');
module.exports=async function checkFirstVisitor(sourcePage,diagnostics,{initialPhase='waiting',nextPhase='gathering'}={}){
 const page=await sourcePage.context().newPage();let first=0,revision=1000000,delayed=false;
 const result=diagnostics[initialPhase==='sleeping'?'sleepingVisitor':'firstVisitor']={initialPhase,nextPhase,waitingMs:3000,itemDelayMs:1800,initialResponses:0,nextResponses:0};
 const base=await (await sourcePage.request.get(new URL('/auction/live/state',sourcePage.url()).href)).json();
 const state=()=>{
  first||=Date.now();const gathering=Date.now()-first>=result.waitingMs;
  result[gathering?'nextResponses':'initialResponses']++;
  return {...base,revision:++revision,phase:gathering?nextPhase:initialPhase,paused:false,round:null,result:null,bids:[],
   settings:{...base.settings,auto_start:true},server_time:Date.now(),deadline:gathering?Date.now()+60000:null,
   upcoming_item:gathering?{slug:'thundergrumble',name:'Thundergrumble',kind:'Item',lines:[],image:'images/auction/items/thundergrumble.png'}:null};
 };
 try{
  await page.route('**/auction/live/state',route=>route.fulfill({status:200,json:state()}));
  await page.route('**/auction/live/presence',route=>route.fulfill({status:200,json:{state:state()}}));
  await page.route('**/images/auction/items/thundergrumble.webp*',async route=>{
   delayed=true;await new Promise(resolve=>setTimeout(resolve,result.itemDelayMs));await route.continue();
  });
  await page.addInitScript(()=>{
   const decoded=new WeakSet(),decode=HTMLImageElement.prototype.decode;
   HTMLImageElement.prototype.decode=function(...args){return decode.apply(this,args).then(value=>{decoded.add(this);return value;});};
   const frames=window.firstVisitorFrames={wrongVisibleFrames:0,firstVisible:null,itemDecoded:null};
   function sample(){
    const room=document.querySelector('#auction-room'),scene=room?.querySelector('.room-scene'),item=document.querySelector('#auction-stage .auction-item-art');
    const ready=Boolean(item?.complete&&item.naturalWidth&&decoded.has(item));
    if(ready&&frames.itemDecoded===null)frames.itemDecoded=performance.now();
    if(room?.classList.contains('is-ready')&&Number(getComputedStyle(scene).opacity)>0){
     frames.firstVisible??=performance.now();if(!ready)frames.wrongVisibleFrames++;
    }
    requestAnimationFrame(sample);
   }requestAnimationFrame(sample);
  });
  await page.goto(new URL('/auction',sourcePage.url()).href,{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>window.firstVisitorFrames.itemDecoded!==null&&
   Number(getComputedStyle(document.querySelector('.room-scene')).opacity)>=.999,null,{timeout:20000});
  Object.assign(result,await page.evaluate(()=>window.firstVisitorFrames),{delayed});
  await page.screenshot({path:`tmp/first-visitor-${initialPhase}-complete.png`});
  assert(result.initialResponses&&result.nextResponses&&delayed,'Exercise both states and an actually delayed item');
  assert.equal(result.wrongVisibleFrames,0,'First visitor saw the room before the opening item was known and decoded');
 }finally{await page.close();}
};
