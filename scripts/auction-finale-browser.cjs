// Install once: npm install --prefix tmp/browser-tools --no-save --package-lock=false playwright@1.58.2
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || require('node:path').resolve(__dirname,'../tmp/browser-tools/node_modules/playwright'));
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const crypto=require('node:crypto');
const manifest=path.resolve(process.argv[2]);
const artOnly=process.argv.includes('--art');
const mediaOnly=process.argv.includes('--media');
const gatheringOnly=process.argv.includes('--gathering');
const audienceOnly=process.argv.includes('--audience');
const demoMode=process.argv.includes('--demo');
const epilogueOnly=process.argv.includes('--epilogue');
const queueOnly=process.argv.includes('--queue');
const fixture=JSON.parse(fs.readFileSync(manifest,'utf8'));
assert(/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project));
assert.equal(path.dirname(manifest),path.resolve('tmp',fixture.project));
assert(Number.isInteger(fixture.port)&&fixture.port>0);
const settings=Object.fromEntries(fs.readFileSync(path.join(path.dirname(manifest),'.env.production'),'utf8').trim().split('\n').map(line=>{const i=line.indexOf('=');return [line.slice(0,i),line.slice(i+1)];}));
const https=require('node:https'), http=require('node:http');
const base='https://localhost:5443';
const diagnostics={scope:'Local production stack through simulated private proxy headers; not live DNS/tunnel verification',checks:[],errors:[]};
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
  return json(page,'/auction/live/action',{action:name,generation:state.generation,
    finale_seen:await page.evaluate(()=>window.auctionVisit?.finaleId ?? null),request_id:crypto.randomUUID(),...fields});
}
async function waitState(page,predicate) {
  const response = await page.waitForResponse(async r => {
    if (!r.url().endsWith('/auction/live/state') || !r.ok()) return false;
    return predicate(await r.json());
  }, {timeout: 120000});
  return response.json();
}async function entry(page) {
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
  const proxy=https.createServer({key:fs.readFileSync(path.join(root,'check-key.pem')),cert:fs.readFileSync(path.join(root,'check-cert.pem'))},(request,response)=>{
    // Match the local demo bridge; do not reuse sockets across deliberate restarts.
    const upstream=http.request({hostname:'127.0.0.1',port:fixture.port,agent:false,path:request.url,method:request.method,
      headers:{...request.headers,host:'localhost:5443','cf-connecting-ip':'192.0.2.55','x-forwarded-proto':'https'}},result=>{
      response.writeHead(result.statusCode,result.headers);result.pipe(response);
    });
    upstream.on('error',()=>{response.writeHead(502);response.end();});request.pipe(upstream);
  });
  await new Promise(resolve=>proxy.listen(5443,'127.0.0.1',resolve));
  const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL || 'chrome',headless:true});
  const scheduler=fixture.project+'-scheduler-1';
  try {
    const context=await browser.newContext({viewport:{width:1400,height:900},ignoreHTTPSErrors:true});
    const page=await context.newPage();
    page.on('pageerror',error=>diagnostics.errors.push(error.message));
    await page.goto(base+'/login');
    await page.locator('[name=username]').fill('gruk');
    await page.locator('[name=password]').fill(settings.GRUK_PASSWORD);
    await page.locator('form[action="/validateLogin"] button').click();
    await page.waitForURL(base+'/');
    if (epilogueOnly) {
      diagnostics.flow = await require('./check-aftermath-flow.cjs')(browser,
        await (await page.request.get(base+'/static/js/shop-aftermath.js')).text());
      await page.goto(base+'/listprod#renovations');
      await require('./check-aftermath-conversation.cjs')(page,true);
      await require('./check-aftermath-browser.cjs')(page);
      assert.deepEqual(diagnostics.errors,[]);
      console.log(JSON.stringify({...diagnostics,epilogue:true},null,2));
      return;
    }
    await entry(page);
    await waitState(page,s=>s.roster.some(p=>p.id===s.me.id&&p.present));
    await action(page,'pause');await waitState(page,s=>s.phase==='waiting');
    if (demoMode) {
      await action(page,'reset_room');
      await waitState(page,s=>s.can_change_demo);
      await page.locator('#auction-controls > summary').click();
      await page.locator('#auction-demo-mode').check();
      const demo = await waitState(page,s=>s.settings.demo_mode);
      assert.equal(demo.next_settings.bid_seconds,15);
      assert.equal(demo.next_settings.bid_max_seconds,30);
      assert.equal(demo.demo_jump_pending,false);
      await page.locator('#auction-controls > summary').click();
    }
    if (queueOnly) diagnostics.queue=await require('./check-item-queue-browser.cjs')(page,{action,json,waitState});
    else if (audienceOnly) diagnostics.audience=await require('../scripts/check-audience-browser.cjs')(page,await json(page,'/auction/live/state'));
    else if (mediaOnly) diagnostics.media=await require('./check-browser-media.cjs')(page);
    else if (artOnly) diagnostics.art=await require('../scripts/check-browser-art.cjs')(page);
    else if (gatheringOnly) diagnostics.gathering=await require('../scripts/check-gathering-browser.cjs')(page,{action,json,waitState});
    else diagnostics.finale=await require('../scripts/check-finale-browser.cjs')(page,{action,json,waitState});
    if (demoMode) {
      const normal=await json(page,'/auction/live/state');
      assert.equal(normal.settings.demo_mode,false);
      assert.equal(normal.next_settings.bid_seconds,20);
      assert.equal(normal.demo_jump_pending,false);
      diagnostics.demo={enabledByControl:true,timingOverride:true,normalRestoredAfterFinale:true};
    }
    assert.deepEqual(diagnostics.errors,[]);
    fs.writeFileSync(mediaOnly ? 'tmp/media-browser-result.json' : audienceOnly ? 'tmp/audience-browser-result.json' : artOnly ? 'tmp/art-browser-result.json' : gatheringOnly ? 'tmp/gathering-browser-result.json' : 'tmp/prism-browser-result.json',JSON.stringify(diagnostics,null,2));
    console.log(JSON.stringify(diagnostics,null,2));
  } finally {
    await browser.close();proxy.close();
    for(const file of ['check-key.pem','check-cert.pem'])fs.unlinkSync(path.join(root,file));
  }
})().catch(error=>{console.error(error);process.exitCode=1});
