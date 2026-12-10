// Optional complete rehearsal on the verified disposable endpoint only.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const pw=require(process.env.PLAYWRIGHT_MODULE||'../tmp/browser-tools/node_modules/playwright');
const file=path.resolve(process.argv[2]||''),fixture=JSON.parse(fs.readFileSync(file));
assert(/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project));
assert.equal(file,path.resolve('tmp',fixture.project,'manifest.json'));
const output=path.join(path.dirname(file),'class-demo-'+Date.now());fs.mkdirSync(output);
const report={image:fixture.image,errors:[],httpErrors:[],failedRequests:[],rounds:[],arrivals:[],acceptedCustomerBids:0};
const settings=Object.fromEntries(fs.readFileSync(path.join(path.dirname(file),'.env.production'),'utf8').trim().split('\n').map(l=>{const i=l.indexOf('=');return[l.slice(0,i),l.slice(i+1)];}));
let proxy,browser,lastState,customer=false;
(async()=>{
 const headers={Host:'localhost','CF-Connecting-IP':'192.0.2.57','X-Forwarded-Proto':'https'};
 const identity=await fetch(`http://localhost:${fixture.port}/static/rehearsal-identity.txt`,{headers});
 assert.equal(await identity.text(),fixture.project);
 const docker=args=>execFileSync('docker',args,{stdio:['ignore','pipe','pipe']}),app=fixture.project+'-app-1';
 docker(['exec',app,'openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout','/tmp/class.key','-out','/tmp/class.crt','-days','1','-subj','/CN=localhost']);
 proxy=require('./browser-check-proxy.cjs').browserCheckProxy({credentials:{key:docker(['exec',app,'cat','/tmp/class.key']),cert:docker(['exec',app,'cat','/tmp/class.crt'])},port:()=>fixture.port,headers});
 docker(['exec',app,'rm','-f','/tmp/class.key','/tmp/class.crt']);
 await new Promise(resolve=>proxy.server.listen(0,'127.0.0.1',resolve));
 const base='https://localhost:'+proxy.server.address().port;
 browser=await pw.chromium.launch({channel:'chrome',headless:true});
 const context=await browser.newContext({ignoreHTTPSErrors:true,viewport:{width:1536,height:864}});
 const page=await context.newPage();page.setDefaultTimeout(30000);
 await page.addInitScript(()=>{
  window.reviewBidRequests=[];const send=window.fetch;
  window.fetch=function(url,options){
   if(options?.body){try{const body=JSON.parse(options.body);if(body.action==='bid')window.reviewBidRequests.push({at:Date.now(),id:body.request_id,amount:body.amount});}catch(_){}}
   return send.apply(this,arguments);
  };
 });
 page.on('pageerror',e=>report.errors.push(e.message));
 page.on('requestfailed',r=>report.failedRequests.push({url:new URL(r.url()).pathname,error:r.failure()?.errorText,at:Date.now()}));
 page.on('response',async response=>{
  if(!/\/auction\/live\/(state|presence|action|demo)$/.test(new URL(response.url()).pathname))return;
  try{
   const body=await response.json(),state=body.state||body;
   if(!response.ok())report.httpErrors.push({path:new URL(response.url()).pathname,status:response.status(),code:body.code});
   if(body.status==='accepted'&&customer)report.acceptedCustomerBids++;
   if(!state.roster)return;
   lastState=state;
   if(!customer)return;
   const count=state.roster.filter(p=>p.present&&p.kind!=='admin').length;
   if(report.arrivals.at(-1)?.count!==count)report.arrivals.push({at:Date.now(),count,phase:state.phase});
   if(state.round){
    let record=report.rounds.find(r=>r.id===state.round.id);
    if(!record){record={id:state.round.id,slug:state.round.item.slug,firstAt:Date.now()};report.rounds.push(record);console.log('Round: '+record.slug);}
    record.maxCrowd=Math.max(record.maxCrowd||0,count);
    if(state.result)record.result={winner:state.result.winner_name,price:state.result.offer,spell:state.result.spell};
   }
  }catch(e){if(!page.isClosed())report.errors.push('Response observation: '+e.message);}
 });
 try{
  await page.goto(base+'/login');await page.locator('[name=username]').fill('gruk');await page.locator('[name=password]').fill(settings.GRUK_PASSWORD);
  await page.locator('form[action="/validateLogin"] button').click();await page.waitForURL(base+'/');
  await page.locator('#tools-menu > summary').click();
  await page.waitForFunction(()=>!document.querySelector('[data-demo-action="queue"]')?.disabled);
  await page.screenshot({path:path.join(output,'host-tools.png')});
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#tools-menu').getAttribute('open'),null);
  await page.locator('.nav-logout button').click();await page.waitForURL(base+'/');
  await page.locator('#tools-menu > summary').click();
  assert.equal(await page.locator('[data-auction-action="reset_room"]').count(),0);
  await page.locator('[data-demo-action="queue"]').click();
  await page.waitForFunction(()=>document.querySelector('[data-demo-action="queue"]')?.textContent==='Demo queued');
  assert.equal(await page.locator('[data-demo-action="queue"]').isEnabled(),false);
  await page.screenshot({path:path.join(output,'anonymous-demo-queued.png')});
  await page.keyboard.press('Escape');
  customer=true;lastState=null;report.started=Date.now();
  await page.locator('[data-gruk-auction]').click();await page.locator('[data-gruk-topic="backroom"]').click();
  await page.locator('[data-entry-action="elf"][data-answer="no"]').click();
  await page.locator('[data-entry-action="count"][data-answer="lost-count"]').click();
  await page.locator('#quick-choices button').first().click();
  const [entryResponse]=await Promise.all([
   page.waitForResponse(r=>new URL(r.url()).pathname==='/auction/entry'&&r.request().postDataJSON()?.action==='name'),
   page.locator('#quick-join').click()]);
  const entry=await entryResponse.json();
  report.allowance={starting:entry.starting_ears,bonus:entry.class_demo_bonus,balance:entry.balance};
  assert(entry.class_demo_bonus>=800&&entry.class_demo_bonus<=2000);
  assert.equal(entry.starting_ears,entry.class_demo_bonus/2*3);assert.equal(entry.balance,entry.starting_ears);
  assert.equal(await page.locator('#entry-allowance').count(),0);
  await page.locator('[data-dialogue-step="main"]').waitFor({state:'visible'});
  await page.screenshot({path:path.join(output,'welcome-dialogue.png')});
  await page.waitForURL(base+'/auction',{timeout:45000});
  await page.waitForFunction(()=>document.querySelector('#auction-room')?.classList.contains('is-ready'));
  report.roomReadyMs=Date.now()-report.started;
  await page.locator('#auction-room').click({position:{x:20,y:20},force:true});
  if(await page.locator('#auction-live-sound').getAttribute('aria-pressed')==='true')await page.locator('#auction-live-sound').click();
  const screenshots=new Set();let attempts=0;
  while(Date.now()-report.started<480000&&new URL(page.url()).pathname==='/auction'){
   const state=lastState;
   if(state?.round){
    const slug=state.round.item.slug;
    if(state.phase==='bidding'&&!screenshots.has(slug)){
     screenshots.add(slug);await page.screenshot({path:path.join(output,slug+'.png')});
     const visual=await page.evaluate(()=>({members:window.auctionAudience?.members?.(),
      undecoded:[...document.querySelectorAll('.audience-person img')].filter(i=>!i.complete||!i.naturalWidth).length,
      audio:window.auctionAudio?.snapshot?.()}));
     report.rounds.find(r=>r.id===state.round.id).visual=visual;
    }
    if(slug==='thundergrumble'&&state.phase==='bidding'&&!report.acceptedCustomerBids&&attempts<3){
     const button=page.locator('.hud-bid');if(await button.isEnabled()){
      attempts++;
      if(!report.holdChecked){
       const box=await button.boundingBox();await page.mouse.move(box.x+box.width/2,box.y+box.height/2);
       await page.mouse.down();await page.waitForTimeout(4200);await page.mouse.up();
       const sent=await page.evaluate(()=>window.reviewBidRequests);
       await page.waitForTimeout(1500);
       const after=await page.evaluate(()=>window.reviewBidRequests);
       assert.equal(after.length,sent.length,'Release must stop further offers');
       const unique=sent.filter((v,i,a)=>a.findIndex(x=>x.id===v.id)===i);
       assert(unique.length>=1,'Holding must send an offer');
       assert(unique.slice(1).every((v,i)=>v.at-unique[i].at>=1000),'Fresh offers obey the one-second cadence');
       report.holdChecked={offers:unique.length,requests:sent};
      }else await button.click();
     }
    }
   }
   await page.waitForTimeout(1000);
  }
  assert.notEqual(new URL(page.url()).pathname,'/auction','Full sequence must reach aftermath');
  await page.waitForFunction(()=>document.documentElement.classList.contains('is-renovations')&&document.querySelector('.aftermath-gruk'));
  await page.waitForTimeout(4000);await page.screenshot({path:path.join(output,'aftermath.png')});
  assert.deepEqual(report.rounds.map(r=>r.slug),['thundergrumble','ronni-the-witch','seven-wish-orbs','necronomicon','wabbajack','astral-prism']);
  assert.equal(report.rounds.find(r=>r.slug==='wabbajack').maxCrowd,50);
  assert(report.acceptedCustomerBids>=1,'A normal customer can participate');
  assert(report.rounds.every(r=>r.result),'Every round settled');
  assert.equal(report.errors.length,0,JSON.stringify(report.errors));
  assert.equal(report.httpErrors.filter(e=>!['too_low','already_leading','round_closed','stale_round','finale_complete'].includes(e.code)).length,0,
    JSON.stringify(report.httpErrors));
  assert(report.rounds.every(r=>r.visual.undecoded===0),'Visible character images decoded');
  report.passed=true;
 }catch(e){report.failure=e.stack;throw e;}
 finally{fs.writeFileSync(path.join(output,'report.json'),JSON.stringify(report,null,2));}
})().catch(e=>{console.error(e.message);process.exitCode=1;}).finally(async()=>{
 await browser?.close();await proxy?.close();console.log('Evidence: '+output);
});
