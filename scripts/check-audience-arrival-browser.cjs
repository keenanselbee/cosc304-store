// Presentation-only arrivals during the first fade; no SQL participants changed.
const assert=require('node:assert/strict');
module.exports=async function checkAudienceArrival(sourcePage,diagnostics,{depart=false,fail=false}={}){
 const page=await sourcePage.context().newPage();let arrivals=false,removed=false,revision=1000000;
 const result={depart,fail,delayMs:fail?400:1800,delayedRequests:0};
 let release;const held=new Promise(resolve=>{release=resolve;}),pending=[];
 (diagnostics.audienceArrivals??=[]).push(result);
 try{
  const response=await sourcePage.request.get(new URL('/auction/live/state',sourcePage.url()).href);
  assert(response.ok());const base=await response.json();
  const visitor=base.roster.find(p=>p.id===base.me.id);
  assert(visitor,'Owned visitor must be present in the source state');
  const fixed=[...base.roster.filter(p=>p.kind==='npc'),{...visitor,present:true,race:'goblin',seat:7}];
  const newcomer={...visitor,id:'arrival:delayed',name:'Arriving visitor',race:'tiefling',seat:8,present:true};
  const state=()=>({...base,revision:++revision,paused:true,phase:'waiting',round:null,result:null,bids:[],
   server_time:Date.now(),deadline:null,roster:[...fixed,...(arrivals&&!removed?[newcomer]:[])],
   upcoming_item:{slug:'thundergrumble',name:'Thundergrumble',kind:'Item',lines:[],image:'images/auction/items/thundergrumble.png'}});
  // Hold live snapshots during direct presentation updates, as in the audience
  // fixture. A waiting-state poll otherwise correctly clears synthetic bids.
  const deliver=(route,presence=false)=>{
   const response=(arrivals?held:Promise.resolve()).then(()=>route.fulfill({status:200,json:presence?{state:state()}:state()}));
   pending.push(response);return response;
  };
  await page.route('**/auction/live/state',route=>deliver(route));
  await page.route('**/auction/live/presence',route=>deliver(route,true));
  await page.route(/\/images\/auction\/characters\/.*\.webp(?:\?|$)/,async route=>{
   if(arrivals){
    result.delayedRequests++;await new Promise(resolve=>setTimeout(resolve,result.delayMs));
    if(fail)return route.fulfill({status:404,body:'Intentional missing-art fixture'});
   }
   return route.continue();
  });
  await page.addInitScript(()=>{
   const decoded=new WeakSet(),decode=HTMLImageElement.prototype.decode;
   HTMLImageElement.prototype.decode=function(...args){return decode.apply(this,args).then(value=>{decoded.add(this);return value;});};
   window.audienceArrivalFrames={wrongFrames:0,earlyLabels:0,revealCount:0,readyAt:null};
   document.addEventListener('DOMContentLoaded',()=>{
    document.querySelector('#auction-room').addEventListener('auction-room-ready',()=>{
     window.audienceArrivalFrames.revealCount++;window.audienceArrivalFrames.readyAt=performance.now();
    });
   });
   function sample(){
    const evidence=window.audienceArrivalFrames,room=document.querySelector('#auction-room');
    if(evidence.observe&&room?.classList.contains('is-ready')){
     const figure=document.querySelector('.audience-person[data-person="arrival:delayed"]');
     const label=document.querySelector('.audience-name[data-person="arrival:delayed"]');
     const art=figure?.querySelector('.audience-character-art');
     const ready=Boolean(art?.complete&&art.naturalWidth&&decoded.has(art)&&figure.classList.contains('has-character-art'));
     if(figure&&!ready)evidence.wrongFrames++;
     if(label&&!ready)evidence.earlyLabels++;
    }
    requestAnimationFrame(sample);
   }requestAnimationFrame(sample);
  });
  await page.goto(new URL('/auction',sourcePage.url()).href,{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>document.querySelector('#auction-room')?.classList.contains('is-ready'));
  arrivals=true;
  await page.evaluate(state=>{
   const e=window.audienceArrivalFrames;e.observe=true;e.injectedAt=performance.now();
   e.reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
   e.opacityAtInjection=Number(getComputedStyle(document.querySelector('.room-scene')).opacity);
   e.existing=[...document.querySelectorAll('.audience-person')];
   window.auctionAudience.update(state.roster,'',state.me.id,null,null,Date.now(),state.appearance_seed||'');
  },state());
  await page.waitForTimeout(200);
  const early=await page.evaluate(()=>({wrong:window.audienceArrivalFrames.wrongFrames,labels:window.audienceArrivalFrames.earlyLabels}));
  newcomer.name='Renamed while loading';newcomer.latest_bid=15;
  if(depart)removed=true;
  await page.evaluate(state=>window.auctionAudience.update(state.roster,'',state.me.id,null,null,Date.now(),state.appearance_seed||''),state());
  if(depart||fail)await page.waitForTimeout(result.delayMs+300);
  else await page.waitForFunction(()=>document.querySelector('.audience-person[data-person="arrival:delayed"]')?.classList.contains('has-character-art'),null,{timeout:10000});
  await page.waitForTimeout(100);
  Object.assign(result,await page.evaluate(()=>{
   const e=window.audienceArrivalFrames; e.observe=false;
   return {wrongFrames:e.wrongFrames,earlyLabels:e.earlyLabels,revealCount:e.revealCount,
    injectedAfterReadyMs:e.injectedAt-e.readyAt,reduced:e.reduced,opacityAtInjection:e.opacityAtInjection,
    existingRetained:e.existing.every(node=>node.isConnected),
    figures:document.querySelectorAll('.audience-person[data-person="arrival:delayed"]').length,
    label:document.querySelector('.audience-name[data-person="arrival:delayed"]')?.textContent||'',
    failedPlaceholder:Boolean(document.querySelector('.audience-person[data-person="arrival:delayed"]:not(.has-character-art)'))};
  }),{early});
  await page.screenshot({path:`tmp/audience-arrival-${result.reduced?'reduced':'normal'}-${depart?'depart':fail?'failed':'ready'}.png`});
  assert.equal(result.delayedRequests,1,'Exactly one genuinely delayed new character request, including across roster updates');
  assert(result.reduced||result.opacityAtInjection<.8,'Exercise the actual initial fade');
  assert.equal(result.revealCount,1,'Arrival must not restart the room fade');
  assert(result.existingRetained,'Existing figures must retain their DOM');
  if(fail){
   assert.equal(early.wrong,0,'No placeholder before the request actually fails');
   assert.equal(early.labels,0);assert(result.failedPlaceholder&&result.label,'Retain the explicit seated failure fallback and identity');
  }else{
   assert.equal(result.wrongFrames,0,'A newcomer was shown before its artwork decoded');
   assert.equal(result.earlyLabels,0,'A name appeared before its figure was ready');
   assert.equal(result.figures,depart?0:1);
   assert(depart?!result.label:result.label.includes('Renamed while loading')&&result.label.includes('15'));
  }
 }finally{release();await Promise.allSettled(pending);await page.close();}
};
