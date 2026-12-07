// Comparative cold media check on the disposable SQL fixture, never live.
const assert=require('node:assert/strict'),fs=require('node:fs');
module.exports=async function checkBrowserMedia(page){
 const base=new URL(page.url()).origin,cdp=await page.context().newCDPSession(page);
 await cdp.send('Network.enable');
 await cdp.send('Network.clearBrowserCache');
 await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:80,downloadThroughput:1250000,uploadThroughput:625000});
 const errors=[],failed=[];page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.url().includes('/static/')&&r.status()>=400)failed.push({url:r.url(),status:r.status()});});
 const started=Date.now();await page.goto(base+'/auction');
 await page.waitForFunction(()=>document.querySelector('#auction-room')?.classList.contains('is-ready'));
 const revealMs=Date.now()-started;
 await page.locator('[data-audience-preview="100"]').evaluate(el=>el.click());
 await page.locator('#auction-room').click({position:{x:50,y:50}});
 if(await page.locator('#auction-live-sound').getAttribute('aria-pressed')==='true')await page.locator('#auction-live-sound').click();
 const enabled=Date.now();
 await page.waitForFunction(()=>window.auctionAudio?.snapshot().crowd?.running,{},{timeout:20000});
 const idleReadyMs=Date.now()-enabled;
 const atStart=await page.evaluate(()=>auctionAudio.snapshot());
 await page.waitForTimeout(10000);
 const result=await page.evaluate(()=>({audio:auctionAudio.snapshot(),resources:performance.getEntriesByType('resource')
  .filter(r=>new URL(r.name).pathname.startsWith('/static/')).map(r=>({url:new URL(r.name).pathname,bytes:r.encodedBodySize})),
  broken:[...document.querySelectorAll('#auction-room img')].filter(i=>i.currentSrc&&(!i.complete||!i.naturalWidth)).map(i=>i.currentSrc)}));
 assert.deepEqual(errors,[]);assert.deepEqual(failed,[]);assert.deepEqual(result.broken,[]);
 assert(!result.resources.some(r=>r.url.endsWith('.wav')),'Browser must use MP3 copies');
 assert(result.audio.crowd.running);assert.equal(await page.locator('.audience-person').count(),100);
 const response=await page.request.get(base+'/static/audio/auction/annihilation-storm.mp3');
 assert.equal(response.headers()['cache-control'],'public, max-age=300');
 await page.screenshot({path:'tmp/media-cold-crowd.png'});
 const report={scope:'One cold local Chrome client, 100 visual characters, simulated 10 Mbps/80 ms; not classroom network evidence',
  revealMs,idleReadyMs,atStart,...result,errors,failed};
 fs.writeFileSync('tmp/media-cold-browser.json',JSON.stringify(report,null,2));
 await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
 return report;
};
