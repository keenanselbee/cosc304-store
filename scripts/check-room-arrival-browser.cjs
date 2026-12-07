// Deterministic cold-background check; existing authenticated disposable context.
const assert=require('node:assert/strict');
module.exports=async function checkRoomArrival(sourcePage,diagnostics){
  const page=await sourcePage.context().newPage();let delayed=false;
  const result=diagnostics.roomArrival={delayMs:5000};
  try{
    await page.route('**/images/auction/backgrounds/auction-room.webp*',async route=>{
      delayed=true;await new Promise(resolve=>setTimeout(resolve,5000));await route.continue();
    });
    await page.addInitScript(()=>{
      const decoded=new WeakSet(),decode=HTMLImageElement.prototype.decode;
      HTMLImageElement.prototype.decode=function(...args){return decode.apply(this,args).then(value=>{decoded.add(this);return value;});};
      const evidence=window.roomArrivalFrames={frames:0,wrongVisibleFrames:0,firstVisible:null,backgroundReady:null};
      function sample(){
        const room=document.querySelector('#auction-room'),scene=room?.querySelector('.room-scene'),background=room?.querySelector('.room-background');
        const ready=Boolean(background?.complete&&background.naturalWidth&&decoded.has(background));
        if(ready&&evidence.backgroundReady===null)evidence.backgroundReady=performance.now();
        if(scene&&room.classList.contains('is-ready')&&Number(getComputedStyle(scene).opacity)>0){
          evidence.frames++;if(evidence.firstVisible===null)evidence.firstVisible=performance.now();
          if(!ready)evidence.wrongVisibleFrames++;
        }
        requestAnimationFrame(sample);
      }requestAnimationFrame(sample);
    });
    await page.goto(new URL('/auction',sourcePage.url()).href,{waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>window.roomArrivalFrames.backgroundReady!==null&&document.querySelector('#auction-room').classList.contains('is-ready'),null,{timeout:15000});
    await page.waitForTimeout(2300);
    Object.assign(result,await page.evaluate(()=>window.roomArrivalFrames),{delayed});
    await page.screenshot({path:'tmp/room-arrival-background-complete.png'});
    assert(delayed,'The cold background request must actually be delayed');
    assert.equal(result.wrongVisibleFrames,0,'Initial scene became visible before its background decoded');
  }finally{await page.close();}
};
