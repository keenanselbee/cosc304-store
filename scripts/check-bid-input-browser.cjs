// Optional desktop input check using the shipped event handlers and controller.
const fs = require('node:fs'), assert = require('node:assert/strict');
const pw = require(process.env.PLAYWRIGHT_MODULE || '../tmp/browser-tools/node_modules/playwright');
const source = fs.readFileSync('static/js/auction-live.js', 'utf8');
const start = source.indexOf('  const bidButton =');
const handlers = source.slice(start, source.indexOf("  for (const step of document.querySelectorAll('.hud-bid-step'))",start));
(async () => {
 const browser = await pw.chromium.launch({channel:'chrome',headless:true});
 try {
  const page = await browser.newPage();
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.route('https://bid-input.test/',route=>route.fulfill({contentType:'text/html',body:'<button class="hud-bid" style="width:200px;height:80px">Bid 5 ears</button><button id="other">Other</button>'}));
  await page.goto('https://bid-input.test/');
  await page.addScriptTag({path:'static/js/auction-bid-input.js'});
  await page.addScriptTag({content:`
   const $ = s => document.querySelector(s);
   let stopped=false, failures=0, connected=true, lastReceived=Date.now(), retryAt=0, pendingBid=null, bidInput;
   let state={phase:'bidding',paused:false,me:{id:'customer:1',eligible:true},generation:1,round:{id:1,bid_deadline:Infinity}};
   const now=Date.now; window.offers=[];
   function renderBid(){ $('.hud-bid').disabled=!!pendingBid || !!bidInput?.remaining(); $('.hud-bid').dataset.amount=5; }
   async function sendBid(){ window.offers.push(Date.now()); setTimeout(()=>{pendingBid=null;renderBid();},300); }
   setInterval(()=>{lastReceived=Date.now();renderBid();},50);
   ${handlers}
  `});
  const button = page.locator('.hud-bid'), box = await button.boundingBox();
  const move = () => page.mouse.move(box.x+40,box.y+40);
  const count = () => page.evaluate(() => offers.length);
  await move(); await page.mouse.down(); await page.waitForTimeout(80); await page.mouse.up();
  await page.waitForTimeout(2200); assert.deepEqual(errors,[]);assert.equal(await count(),1,'Releasing a disabled button must stop holding');
  await move(); await page.mouse.down(); await page.waitForTimeout(2300); await page.mouse.up();
  const held = await count(); assert(held>=4,'Holding must repeat after outbids');
  await page.waitForTimeout(1300); assert.equal(await count(),held,'Release must not queue another bid');
  await move(); await page.mouse.down(); await page.mouse.move(box.x+box.width+50,box.y+40);
  const dragged=await count(); await page.waitForTimeout(1300); await page.mouse.up(); assert.equal(await count(),dragged);
  await button.focus(); await page.keyboard.down('Space'); await page.waitForTimeout(1200); await page.keyboard.up('Space');
  const keys=await count(); await page.waitForTimeout(1300); assert.equal(await count(),keys,'Keyboard release must stop');
  await move();
  for(let i=0;i<12;i++){await page.mouse.click(box.x+40,box.y+40);await page.waitForTimeout(100);}
  const clicked=await count();await page.waitForTimeout(1300);assert.equal(await count(),clicked,'Extra clicks must be discarded');
  const offers=await page.evaluate(()=>window.offers);
  for(let i=1;i<offers.length;i++)assert(offers[i]-offers[i-1]>=1000,'Shared one-second cadence');
  console.log(JSON.stringify({passed:true,offers:offers.length,minimumSpacingMs:Math.min(...offers.slice(1).map((t,i)=>t-offers[i]))}));
 } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
