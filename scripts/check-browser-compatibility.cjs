// Optional native-engine smoke check. Disposable SQL only; not a capacity test.
const fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const pw=require(process.env.PLAYWRIGHT_MODULE||'../tmp/browser-tools/node_modules/playwright');
const file=path.resolve(process.argv[2]||''),fixture=JSON.parse(fs.readFileSync(file,'utf8'));
assert(/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project));
assert.equal(file,path.resolve('tmp',fixture.project,'manifest.json'));
const engines=(process.argv.find(v=>v.startsWith('--engines='))?.slice(10)||'chrome,firefox,webkit').split(',');
assert(engines.every(name=>['chrome','edge','firefox','webkit'].includes(name)));
const results=[];let proxy,proxyControl;
async function preparePreviewRoom(browser,base){
 const settings=Object.fromEntries(fs.readFileSync(path.join(path.dirname(file),'.env.production'),'utf8').trim().split('\n').map(line=>{const i=line.indexOf('=');return[line.slice(0,i),line.slice(i+1)];}));
 // Host preparation drives its own API loop. Do not also run the page's live
 // polling/presence loops and accidentally consume the browser's allowance.
 // Customer verification below still uses the complete normal JavaScript UI.
 const context=await browser.newContext({ignoreHTTPSErrors:true,javaScriptEnabled:false}),host=await context.newPage();
 try{
  await host.goto(base+'/login');await host.locator('[name=username]').fill('gruk');
  await host.locator('[name=password]').fill(settings.GRUK_PASSWORD);
  await host.locator('form[action="/validateLogin"] button').click();await host.waitForURL(base+'/');
  for(const data of [{action:'start'},{action:'elf',answer:'no'},{action:'count',answer:'hundreds'}]){
   const response=await host.request.post(base+'/auction/entry',{data,headers:{'X-CSRF-Token':await host.locator('#auction-name-dialog').getAttribute('data-csrf')}});
   assert.equal(response.status(),200);if((await response.json()).stage==='accepted')break;
  }
  await host.goto(base+'/auction');
  const config=JSON.parse(await host.locator('#auction-live-config').textContent());
  const state=async()=>{
   const response=await host.request.get(base+'/auction/live/state'),body=await response.json().catch(()=>({}));
   assert(response.ok(),`Compatibility setup state: HTTP ${response.status()} ${body.code||''} ${body.error||''}`);
   return body;
  };
  const action=async(name,fields={})=>{
   const current=await state(),response=await host.request.post(base+'/auction/live/action',{
    headers:{'X-CSRF-Token':config.csrf},data:{action:name,generation:current.generation,
     finale_seen:config.visit?.finale_id??null,request_id:require('node:crypto').randomUUID(),...fields}});
   assert.equal(response.status(),200,'Compatibility setup: '+name);return response.json();
  };
  await action('pause');
  const until=Date.now()+120000;let current=await state();
  while(current.phase!=='waiting'&&Date.now()<until){await host.waitForTimeout(1000);current=await state();}
  assert.equal(current.phase,'waiting');
  await action('settings',{settings_revision:current.settings_revision,settings:{difficulty:'off',patron_enabled:false,
   demo_mode:false,gathering_seconds:30,intro_seconds:15,bid_seconds:60,bid_max_seconds:60,result_seconds:6}});
  await action('select_item',{slug:'thundergrumble'});await action('resume');
 }finally{await context.close();}
}
(async()=>{
 const headers={Host:'localhost','CF-Connecting-IP':'192.0.2.56','X-Forwarded-Proto':'https'};
 const identity=await fetch(`http://localhost:${fixture.port}/static/rehearsal-identity.txt`,{headers});
 assert.equal(await identity.text(),fixture.project,'Verify disposable endpoint before creating accounts');
 const docker=args=>execFileSync('docker',args,{stdio:['ignore','pipe','pipe']}),app=fixture.project+'-app-1';
 docker(['exec',app,'openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout','/tmp/compat.key','-out','/tmp/compat.crt','-days','1','-subj','/CN=localhost']);
 proxyControl=require('./browser-check-proxy.cjs').browserCheckProxy({
  credentials:{key:docker(['exec',app,'cat','/tmp/compat.key']),cert:docker(['exec',app,'cat','/tmp/compat.crt'])},
  port:()=>fixture.port,headers});
 proxy=proxyControl.server;
 docker(['exec',app,'rm','-f','/tmp/compat.key','/tmp/compat.crt']);
 await new Promise(resolve=>proxy.listen(0,'127.0.0.1',resolve));
 const base='https://localhost:'+proxy.address().port;
 for(const engine of engines){
  const result={engine,scope:'Local native engine on this OS; not Safari/macOS certification',errors:[],checks:[]};let browser,page;
  try{
   const options={headless:true};
   if(engine==='chrome'||engine==='edge')options.channel=engine==='chrome'?'chrome':'msedge';
   else if(process.env[`GRUK_${engine.toUpperCase()}_EXECUTABLE`])options.executablePath=process.env[`GRUK_${engine.toUpperCase()}_EXECUTABLE`];
   browser=await pw[engine==='chrome'||engine==='edge'?'chromium':engine].launch(options);
   result.version=browser.version();
   await preparePreviewRoom(browser,base);
   result.checks.push('disposable room explicitly staged with a current and next preview');
   const context=await browser.newContext({ignoreHTTPSErrors:true,viewport:{width:1280,height:620}});
   page=await context.newPage();page.setDefaultTimeout(25000);
   page.on('pageerror',e=>result.errors.push(e.message));
   let nameAttempts=0,rollRequests=0;
   page.on('request',request=>{
    if(request.url().endsWith('/auction/entry')&&request.method()==='POST'){
     const action=request.postDataJSON()?.action;
     if(action==='name')nameAttempts++;
     if(action==='suggest')rollRequests++;
    }
   });
   await page.goto(base+'/');
   // Actual quick-account buttons, including the normal shutter/navigation path.
   await page.locator('[data-gruk-auction]').click();
   await page.locator('[data-gruk-topic="backroom"]').click();
   await page.locator('[data-entry-action="elf"][data-answer="no"]').click();
   await page.locator('[data-entry-action="count"][data-answer="hundreds"]').click();
   await page.locator('#quick-choices button').first().click();
   const selected=page.locator('#quick-choices [aria-pressed="true"]');
   const takenName=await selected.locator('strong').textContent(),race=await selected.locator('small').textContent();
   // A different browser claims the offered name before submission. Exercise
   // the real server conflict and signed replacement offers, not a mocked 422.
   const rivalContext=await browser.newContext({ignoreHTTPSErrors:true,javaScriptEnabled:false});
   const rival=await rivalContext.newPage();
   await rival.goto(base+'/register');
   await rival.locator('[name=username]').fill(takenName);
   await rival.locator('[name=password]').fill(require('node:crypto').randomBytes(24).toString('hex'));
   await rival.locator('form[action="/register"] button').click();await rival.waitForURL(base+'/');
   const rivalCsrf=await rival.locator('#auction-name-dialog').getAttribute('data-csrf');
   for(const data of [{action:'start'},{action:'elf',answer:'no'},{action:'count',answer:'hundreds'}]){
    const response=await rival.request.post(base+'/auction/entry',{data,headers:{'X-CSRF-Token':rivalCsrf}});
    assert.equal(response.status(),200);
   }
   const rivalState=await (await rival.request.get(base+'/auction/live/state')).json();
   assert(rivalState.me?.id);
   const rejected=page.waitForResponse(response=>response.url().endsWith('/auction/entry')&&response.status()===422);
   await page.locator('#quick-join').click();
   const recovery=await (await rejected).json();assert.equal(recovery.code,'quick_name_taken');
   await page.locator('#auction-name-error').waitFor({state:'visible'});
   await page.waitForFunction(()=>document.activeElement.id==='quick-join'&&!document.activeElement.disabled);
   assert(await page.locator('#auction-name-dialog').evaluate(el=>el.open));
   const replacement=page.locator('#quick-choices [aria-pressed="true"]');
   assert.equal(await replacement.locator('small').textContent(),race);
   const freshName=await replacement.locator('strong').textContent();assert.notEqual(freshName,takenName);
   assert.equal(await page.locator('#quick-join').textContent(),'Join as '+freshName);
   assert.equal(rollRequests,0);assert.equal(nameAttempts,1,'Replacement requires explicit confirmation');
   await page.screenshot({path:`tmp/compatibility-${engine}-collision.png`});
   await page.keyboard.press('Enter');
   await page.waitForURL(base+'/auction',{timeout:45000});
   await page.waitForFunction(()=>document.querySelector('#auction-room')?.classList.contains('is-ready'),null,{timeout:25000});
   result.checks.push('fresh quick account through visible controls and shutter navigation');
   result.checks.push('real competing registration collision returns fresh signed choices; same race and keyboard focus retained; one explicit confirmation recovers');
   await page.locator('#auction-room').click({position:{x:20,y:20},force:true});
   if(await page.locator('#auction-live-sound').getAttribute('aria-pressed')==='true')await page.locator('#auction-live-sound').click();
   const audioAvailable=await page.evaluate(()=>Boolean(window.AudioContext||window.webkitAudioContext));
   if(audioAvailable){
    await page.waitForFunction(()=>window.auctionAudio?.snapshot().running,null,{timeout:15000});
    result.checks.push('audio context resumes after trusted click without autoplay override');
   }else result.audioLimitation='This test-engine build exposes no Web Audio; captions/UI only. Verify native Safari audio separately.';
   const stateResponse=await page.request.get(base+'/auction/live/state');assert(stateResponse.ok());
   const state=await stateResponse.json();assert(state.me?.id);result.customerId=state.me.id;
   assert.notEqual(state.me.id,rivalState.me.id);assert.equal(state.me.name,freshName);
   const rivalAfter=await (await rival.request.get(base+'/auction/live/state')).json();
   assert.equal(rivalAfter.me.id,rivalState.me.id);assert.equal(rivalAfter.me.balance,rivalState.me.balance);
   await rivalContext.close();
   const layout=await page.evaluate(()=>{const hud=document.querySelector('.auction-hud').getBoundingClientRect();return{width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,hudBottom:hud.bottom};});
   assert(layout.scrollWidth<=layout.width&&layout.hudBottom<=layout.height+1);result.layout=layout;
   const preview=page.locator('#auction-lineup [data-slot="current"]');
   await page.waitForFunction(()=>!document.querySelector('#auction-result')?.open&&document.querySelector('#auction-lineup [data-slot="current"]')?.disabled===false);
   assert(await page.locator('#auction-lineup [data-slot]:not([disabled])').count()>=2,'Keyboard check requires multiple enabled previews');
   const expectedSlot=await page.evaluate(()=>{const slots=[...document.querySelectorAll('#auction-lineup [data-slot]')].filter(el=>!el.disabled);const current=slots.findIndex(el=>el.dataset.slot==='current');return slots[(current+1)%slots.length].dataset.slot;});
   await preview.focus();await page.keyboard.press('ArrowRight');
   assert.equal(await page.evaluate(()=>document.activeElement.dataset.slot),expectedSlot);
   await page.keyboard.press('Escape');result.checks.push('scaled laptop HUD and keyboard preview');
   const before=state.revision;await page.waitForTimeout(1200);
   assert((await (await page.request.get(base+'/auction/live/state')).json()).revision>=before);
   await page.screenshot({path:`tmp/compatibility-${engine}.png`});
   await page.getByRole('link',{name:'My Account',exact:true}).click();
   assert(!/404|not found/i.test(await page.title()));
   const account=await page.request.get(base+'/auction/live/state');assert.equal((await account.json()).me.id,state.me.id);
   result.checks.push('account navigation retains individual auction identity');
   assert.deepEqual(result.errors,[]);result.passed=true;
  }catch(error){
   result.passed=false;result.failure=error.message;
   if(page){
    result.page=await page.evaluate(()=>({url:location.pathname,error:document.querySelector('#auction-name-error')?.textContent,entryError:document.querySelector('#entry-error')?.textContent,preview:[...document.querySelectorAll('#auction-lineup [data-slot]')].map(el=>({slot:el.dataset.slot,slug:el.dataset.slug,disabled:el.disabled})),focus:document.activeElement?.outerHTML?.slice(0,400)})).catch(()=>null);
    await page.screenshot({path:`tmp/compatibility-${engine}-failed.png`}).catch(()=>{});
   }
  }
  finally{await browser?.close();}
  results.push(result);console.log(JSON.stringify(result));
  fs.writeFileSync('tmp/browser-compatibility.json',JSON.stringify({project:fixture.project,image:fixture.image,results},null,2));
 }
 fs.writeFileSync('tmp/browser-compatibility.json',JSON.stringify({project:fixture.project,image:fixture.image,results},null,2));
 if(results.some(r=>!r.passed))process.exitCode=1;
})().catch(error=>{console.error(error);process.exitCode=1;}).finally(async()=>{
 await proxyControl?.close();console.log('Browser compatibility cleanup complete.');
});
