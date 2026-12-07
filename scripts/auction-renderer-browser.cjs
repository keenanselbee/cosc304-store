// Install once: npm install --prefix tmp/browser-tools --no-save --package-lock=false playwright@1.58.2
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || require('node:path').resolve(__dirname,'../tmp/browser-tools/node_modules/playwright'));
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const crypto=require('node:crypto');
const manifest=path.resolve(process.argv[2]);
const fixture=JSON.parse(fs.readFileSync(manifest,'utf8'));
assert(/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project));
assert.equal(path.dirname(manifest),path.resolve('tmp',fixture.project));
assert(Number.isInteger(fixture.port)&&fixture.port>0);
const settings=Object.fromEntries(fs.readFileSync(path.join(path.dirname(manifest),'.env.production'),'utf8').trim().split('\n').map(line=>{const i=line.indexOf('=');return [line.slice(0,i),line.slice(i+1)];}));
const {browserCheckProxy}=require('./browser-check-proxy.cjs');
const base='https://localhost:5443';
const diagnostics={scope:'Local production stack through simulated private proxy headers; not live DNS/tunnel verification',
  project:fixture.project,image:fixture.image,checks:[],errors:[]};
const reportFile=process.argv.includes('--arrival-only')?'tmp/auction-arrival-browser-result.json':process.argv.includes('--transitions-only')?'tmp/auction-transition-browser-result.json':'tmp/auction-renderer-browser-result.json';
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function json(page,route,data,expected=200) {
  const options=data ? {data,headers:{'X-CSRF-Token':await page.locator('#auction-live-config').evaluate(el=>JSON.parse(el.textContent).csrf)}} : {};
  const response=await page.request[data?'post':'get'](base+route,options);
  const body=await response.json();
  assert.equal(response.status(),expected,route+': '+JSON.stringify(body).slice(0,300));
  return body;
}
async function action(page,name,fields={}) {
  const state=await json(page,'/auction/live/state');
  const finaleSeen=await page.evaluate(()=>window.auctionVisit?.finaleId??null);
  return json(page,'/auction/live/action',{action:name,generation:state.generation,finale_seen:finaleSeen,
    request_id:crypto.randomUUID(),...fields});
}
async function waitState(page,predicate) {
  let state;
  for(let i=0;i<60;i++) {
    state=await json(page,'/auction/live/state');
    if(predicate(state)) return state;
    await sleep(1500);
  }
  throw Error('Timed out '+predicate.toString()+'; phase='+state?.phase);
}
async function entry(page) {
  for(const data of [{action:'start'},{action:'elf',answer:'no'},{action:'count',answer:'hundreds'}]) {
    const csrf=await page.locator('#auction-name-dialog').getAttribute('data-csrf');
    const response=await page.request.post(base+'/auction/entry',{data,headers:{'X-CSRF-Token':csrf}});
    assert.equal(response.status(),200);
    if((await response.json()).stage==='accepted') break;
  }
  await page.goto(base+'/auction');
}
(async()=>{
  const identity=await fetch('http://localhost:'+fixture.port+'/static/rehearsal-identity.txt',
    {headers:{Host:'localhost','CF-Connecting-IP':'192.0.2.55','X-Forwarded-Proto':'https'}});
  assert.equal(await identity.text(),fixture.project,'Endpoint must belong to this disposable stack before any account writes');
  const root=path.dirname(manifest), app=fixture.project+'-app-1';
  execFileSync('docker',['exec',app,'openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout','/tmp/check-key.pem',
    '-out','/tmp/check-cert.pem','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost'],{stdio:'pipe'});
  for(const file of ['check-key.pem','check-cert.pem']) fs.writeFileSync(path.join(root,file),execFileSync('docker',['exec',app,'cat','/tmp/'+file],{stdio:'pipe'}));
  const proxy=browserCheckProxy({credentials:{key:fs.readFileSync(path.join(root,'check-key.pem')),cert:fs.readFileSync(path.join(root,'check-cert.pem'))},
    port:()=>fixture.port,headers:{host:'localhost:5443','cf-connecting-ip':'192.0.2.55','x-forwarded-proto':'https'}});
  let browser;
  const scheduler=fixture.project+'-scheduler-1';
  try {
    await new Promise((resolve,reject)=>{proxy.server.once('error',reject);proxy.server.listen(5443,'127.0.0.1',resolve);});
    browser=await chromium.launch({channel:'msedge',headless:true});
    const pages=[];
    for(let index=0;index<3;index++) {
      const context=await browser.newContext({viewport:{width:1400,height:900},reducedMotion:index===1?'reduce':'no-preference',ignoreHTTPSErrors:true,
        extraHTTPHeaders:{'CF-Connecting-IP':'192.0.2.55','X-Forwarded-Proto':'https'}});
      const page=await context.newPage();pages.push(page);
      await page.addInitScript(()=>{window.reviewCues=[];document.addEventListener('auction-cue',event=>{window.reviewCues.push(event.detail);if(window.reviewCues.length>500)window.reviewCues.shift();});});
      page.on('response',async response=>{if(response.url().endsWith('/auction/live/state')&&response.status()===200){try{page.reviewState=await response.json();}catch(_){}}});
      page.on('pageerror',error=>diagnostics.errors.push(error.message));
      page.on('response',response=>{
        if(response.url().includes('/static/images/') && response.status()>=400)
          diagnostics.errors.push(`Artwork HTTP ${response.status()}: ${new URL(response.url()).pathname}`);
      });
      await page.goto(base+(index<2?'/register':'/login'));
      await page.locator('[name=username]').fill(index<2?'Production '+crypto.randomBytes(4).toString('hex'):'gruk');
      await page.locator('[name=password]').fill(index<2?crypto.randomBytes(24).toString('hex'):settings.GRUK_PASSWORD);
      await page.locator(index<2?'form[action="/register"] button':'form[action="/validateLogin"] button').click();
      await page.waitForURL(base+'/').catch(async error=>{console.error('Account '+index+': '+page.url()+' '+(await page.locator('body').innerText()).slice(-700));throw error;});
      if (index === 0) {
        let interrupted = false;
        await page.route('**/auction/live/state', async route => {
          if (!interrupted) { interrupted = true; await route.abort('failed'); }
          else await route.continue();
        });
        const recoveredPresence = page.waitForResponse(response =>
          response.url().endsWith('/auction/live/presence') && response.status() === 200, {timeout: 20000});
        await entry(page);
        await recoveredPresence;
        assert(interrupted, 'The first state poll must actually fail');
        await page.unroute('**/auction/live/state');
        diagnostics.checks.push('failed first state poll recovers human presence without reload');
      } else await entry(page);
      console.log('Entered production browser '+index);
    }
    const [alice,bob,host]=pages;
    const renderer=fixture.project+'-renderer-1';
    await action(host,'pause'); await waitState(host,s=>s.phase==='waiting');
    let state=await json(host,'/auction/live/state');
    await require('./check-room-arrival-browser.cjs')(alice,diagnostics);
    await require('./check-first-visitor-browser.cjs')(alice,diagnostics);
    await require('./check-first-visitor-browser.cjs')(bob,diagnostics,{initialPhase:'sleeping',nextPhase:'waking'});
    await require('./check-audience-arrival-browser.cjs')(alice,diagnostics);
    await require('./check-audience-arrival-browser.cjs')(bob,diagnostics);
    await require('./check-audience-arrival-browser.cjs')(alice,diagnostics,{depart:true});
    await require('./check-audience-arrival-browser.cjs')(alice,diagnostics,{fail:true});
    if(process.argv.includes('--arrival-only')){
      diagnostics.assertionsPassed=true;return;
    }
    if(!process.argv.includes('--transitions-only')) {
      diagnostics.audience=await require('./check-audience-browser.cjs')(host,state);
      diagnostics.checks.push('25/50/75/100 preview crowds; unchanged polls retain names and idle animations',
        'bid/name/winner/departure updates, resized labels and reduced-motion recovery');
    }
    diagnostics.lot_transition=await require('./check-lot-transition-browser.cjs')(host);
    if(process.argv.includes('--transitions-only')) {
      assert.deepEqual(diagnostics.errors,[]);
      diagnostics.assertionsPassed=true;return;
    }
    await action(host,'settings',{settings_revision:state.settings_revision,settings:{difficulty:'off',patron_enabled:false,
      gathering_seconds:3,intro_seconds:3,bid_seconds:10,bid_max_seconds:10,result_seconds:3}});
    execFileSync('docker',['stop',renderer],{encoding:'utf8'});
    const gift=await action(host,'grant_item',{slug:'thundergrumble'});
    const giftBase='/auction/live/awards/'+gift.award.award_id;
    await json(host,giftBase+'/deed.png',null,503);
    const detail=await host.context().newPage();
    detail.on('pageerror',error=>diagnostics.errors.push(error.message));
    await detail.goto(base+giftBase+'/deed');
    await detail.locator('.deed-status').waitFor();
    assert.equal(await detail.locator('.deed-image').isVisible(),false);
    const before=await json(alice,'/auction/live/state');
    execFileSync('docker',['restart',app],{encoding:'utf8'});
    fixture.port=JSON.parse(execFileSync('node',['scripts/rehearse-auction-production.cjs','refresh',manifest],{encoding:'utf8'})).port;
    execFileSync('docker',['start',renderer],{encoding:'utf8'});
    await detail.reload();
    await detail.locator('.deed-image').waitFor({state:'visible',timeout:30000});
    assert.equal(await detail.locator('.deed-image').evaluate(img=>img.naturalWidth),2048);
    diagnostics.checks.push('pending jobs survive renderer stop and both web-worker restart',
      'full deed page automatically retries cold display and renders shared private artifact');
    // A queued export can outlast four polls during a simultaneous gallery burst.
    let pngBusy=0;
    await detail.route('**/deed.png?download=1',route=>++pngBusy<=5 ? route.fulfill({status:503,
      headers:{'Retry-After':'1'},contentType:'application/json',body:'{"code":"deed_busy"}'}) : route.continue());
    const download=detail.waitForEvent('download');
    await detail.locator('.deed-download').click();
    const file=await download; await file.saveAs('tmp/auction-renderer-download.png');
    assert.equal(await file.failure(),null);
    assert.equal(pngBusy,6,'PNG preparation must survive five busy replies');
    await detail.unroute('**/deed.png?download=1');
    for(const suffix of ['/deed.webp','/deed-full.webp','/deed.png']) await json(bob,giftBase+suffix,null,404);
    await detail.screenshot({path:'tmp/auction-renderer-deed.png',fullPage:true});
    await detail.close();
    assert.equal((await json(alice,'/auction/live/state')).me.balance,before.me.balance);
    diagnostics.checks.push('PNG download succeeds through bounded preparation retries',
      'cached preview/display/PNG reject another account','image recovery never changes customer funds');
    await action(host,'select_item',{slug:'affectionate-cube'}); await action(host,'resume');
    const opening=await waitState(alice,s=>s.phase==='bidding');
    await action(alice,'bid',{round_id:opening.round.id,amount:5});
    await action(bob,'bid',{round_id:opening.round.id,amount:10});
    await action(host,'pause');
    const won=await waitState(bob,s=>s.result?.round_id===opening.round.id);
    assert.equal(won.result.charge,10);
    await bob.locator('.auction-award-preview').waitFor({state:'visible',timeout:30000});
    const awardBase='/auction/live/awards/'+won.result.award_id;
    const coldPage=await bob.context().newPage();
    coldPage.on('pageerror',error=>diagnostics.errors.push(error.message));
    let preparing=0;
    coldPage.on('response',response=>{if(response.url().includes('/deed')&&response.status()===503)preparing++;});
    await coldPage.goto(base+awardBase+'/deed');
    await coldPage.locator('.deed-image').waitFor({state:'visible',timeout:30000});
    await coldPage.goto(base+'/listorder#winnings'); await coldPage.goBack();
    await coldPage.locator('.deed-image').waitFor({state:'visible',timeout:30000});
    let failures=0;
    await coldPage.route('**/deed-full.webp',route=>{failures++;return route.fulfill({status:503,
      headers:{'Retry-After':'0','Content-Type':'application/json'},body:'{"code":"deed_busy"}'});});
    await coldPage.reload(); await coldPage.locator('.deed-retry').waitFor({state:'visible',timeout:15000});
    assert.equal(failures,4); assert.equal(await coldPage.locator('.deed-text').evaluate(el=>el.classList.contains('sr-only')),false);
    await coldPage.unroute('**/deed-full.webp');
    await coldPage.locator('.deed-retry').focus(); await coldPage.keyboard.press('Enter');
    await coldPage.locator('.deed-image').waitFor({state:'visible',timeout:30000});
    diagnostics.checks.push('back navigation reauthorizes and restores cleared image',
      'four failed attempts expose saved deed text and keyboard retry recovers');
    const coldDownload=coldPage.waitForEvent('download');
    await coldPage.locator('.deed-download').click();
    const png=await coldDownload; await png.saveAs('tmp/auction-renderer-customer.png');
    assert.equal(await png.failure(),null); assert(preparing>=1,'Cold display/PNG must exercise queue replies');
    await coldPage.close();
    await bob.goto(base+'/listorder#winnings');
    await bob.locator('[data-deed-preview]').first().waitFor({state:'visible',timeout:30000});
    await bob.screenshot({path:'tmp/auction-renderer-loot.png',fullPage:true});
    const sample=await host.context().newPage();
    await sample.goto(base+'/auction/live/deeds/sample');
    await sample.locator('.deed-image').waitFor({state:'visible',timeout:30000});
    await sample.close();
    const stateAfter=await json(alice,'/auction/live/state');
    assert.equal(stateAfter.me.balance,before.me.balance);
    assert.deepEqual(diagnostics.errors,[]);
    diagnostics.checks.push('two real customer bids and one immutable winner charge',
      'winner popup uses prepared private preview','cold display and PNG automatically recover from queue replies',
      'Loot gallery shows persisted shared preview','administrator sample renders without creating an award',
      'normal and reduced-motion browsers have no JavaScript errors');
    diagnostics.cold_preparing_responses=preparing;
    diagnostics.assertionsPassed=true;
  } catch(error) {
    diagnostics.assertionFailure=error.message;
    throw error;
  } finally {
    const cleanupErrors=[];
    // Each resource is attempted even if a different cleanup step fails.
    try { await proxy.close(); } catch(error) { cleanupErrors.push(error.message); }
    try { if(browser)await browser.close(); } catch(error) { cleanupErrors.push(error.message); }
    try { execFileSync('docker',['start',fixture.project+'-renderer-1',scheduler],{encoding:'utf8',timeout:30000}); }
    catch(error) { cleanupErrors.push('Restore disposable workers: '+error.message); }
    for(const file of ['check-key.pem','check-cert.pem']) {
      try { fs.unlinkSync(path.join(root,file)); } catch(error) { cleanupErrors.push(error.message); }
    }
    diagnostics.cleanupErrors=cleanupErrors;
    diagnostics.cleanupComplete=!cleanupErrors.length;
    if(cleanupErrors.length)throw Error('Browser cleanup failed: '+cleanupErrors.join('; '));
  }
})().catch(error=>{diagnostics.errors.push(error.message);console.error(error.stack);process.exitCode=1;}).finally(()=>{
  diagnostics.passed=Boolean(diagnostics.assertionsPassed&&diagnostics.cleanupComplete&&!diagnostics.errors.length);
  fs.writeFileSync(reportFile,JSON.stringify(diagnostics,null,2));
  console.log(JSON.stringify(diagnostics));
});
