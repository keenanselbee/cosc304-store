// Optional cold-media stress diagnostic, never part of release verification.
// Live mode creates customers and bids on gruk.bid without admin changes.
// Two real browsers plus HTTP clients replaying their actual public asset URLs.
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),https=require('node:https');
const http2=require('node:http2');
const crypto=require('node:crypto'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {performance,monitorEventLoopDelay}=require('node:perf_hooks');
const {chromium}=require('../tmp/browser-tools/node_modules/playwright');
const root=path.resolve(__dirname,'..'),live=process.argv[2]==='--live-gruk-bid',file=path.resolve(process.argv[2]||''),count=Number(process.argv[3]);
const apiOnly=process.argv.includes('--api-only');
const observeOnly=process.argv.includes('--observe-only');
assert(!observeOnly||(live&&count===2&&!apiOnly),'Observer-only mode is two live browsers without synthetic traffic');
const startAtArg=process.argv.find(value=>value.startsWith('--start-at='))?.slice(11);
const startAt=startAtArg?Date.parse(startAtArg):null;
assert(!startAtArg||(live&&/Z$/.test(startAtArg)&&Number.isFinite(startAt)&&startAt>Date.now()&&startAt-Date.now()<=15*60*1000),'Live synchronized start must be UTC within the next 15 minutes');
const quickAccounts=process.argv.includes('--quick-accounts');
const browserPacing=process.argv.includes('--browser-pacing');
const networkControl=process.argv.includes('--network-control');
assert(!networkControl||live,'The small network control requires a live public trial');
const tag=process.argv.find(value=>value.startsWith('--tag='))?.slice(6)||'';
assert(!tag||/^[a-z0-9-]{1,40}$/.test(tag),'Use a short lowercase result tag');
const npcHard=process.argv.includes('--npc-hard');
assert(!live||!npcHard,'Live checks preserve the existing NPC settings');
const scenario=process.argv.find(value=>value.startsWith('--scenario='))?.split('=')[1]||'ordinary';
assert(['ordinary','ronni','book','grail','prism'].includes(scenario));
assert(!live||scenario==='ordinary','Only the disposable stack may change demo ordering');
assert(!quickAccounts||apiOnly,'Quick-account admission is a separate API-only trial');
const sharedCache=process.argv.includes('--shared-cache'),label=`${live?'live-':''}${count}${sharedCache?'-shared-cache':''}${apiOnly?'-api-only':''}${quickAccounts?'-quick':''}${browserPacing?'-browser-paced':''}${npcHard?'-npc-hard':''}${scenario==='ordinary'?'':'-'+scenario}${tag?'-'+tag:''}`;
assert([50,100].includes(count)||observeOnly);
assert(!live||!sharedCache,'Live checks must use the actual public CDN');
const fixture=live?null:JSON.parse(fs.readFileSync(file,'utf8'));
if(!live){assert(/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project));assert.equal(file,path.join(root,'tmp',fixture.project,'manifest.json'));}
const settings=live?{}:Object.fromEntries(fs.readFileSync(path.join(path.dirname(file),'.env.production'),'utf8').trim().split('\n').map(line=>{const i=line.indexOf('=');return [line.slice(0,i),line.slice(i+1)];}));
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,Math.max(0,ms)));
const headers=live?{'User-Agent':'Gruk-Release-Check/1.0'}:{Host:'localhost','CF-Connecting-IP':'192.0.2.75','X-Forwarded-Proto':'https'};
const transport=live?https:http,endpoint=live?{hostname:'gruk.bid',port:443}:{hostname:'127.0.0.1',port:fixture.port};
const run=crypto.randomBytes(4).toString('hex'),rate=1250000,seconds=60;
const times={state:[],presence:[],bid:[],signup:[]},errors=[],business={},trace=[],clients=[],observers=[];
const windows={first15s:{state:[],presence:[],bid:[],signup:[]},after15s:{state:[],presence:[],bid:[],signup:[]}};
function track(kind,ms){times[kind].push(ms);windows[performance.now()-started<15000?'first15s':'after15s'][kind].push(ms);}
let started=0,startedUtc,measuring=false,missed=0,accepted=0,proxy,browser,stop=false;
const cache=new Map(),cacheStats={originRequests:0,hits:0};
async function cachedBytes(url){
  const cacheable=/\.(webp|png|ico|svg|jpg|mp3|woff|woff2|ttf|css|js)$/.test(new URL(url,'http://localhost').pathname);
  let ready=cacheable&&cache.get(url);
  if(ready)cacheStats.hits++;
  else{
    cacheStats.originRequests++;
    ready=new Promise((resolve,reject)=>{
      const req=http.get({hostname:'127.0.0.1',port:fixture.port,path:url,headers,agent:false},res=>{
        const chunks=[];res.on('data',chunk=>chunks.push(chunk));res.on('error',reject);
        res.on('end',()=>resolve({status:res.statusCode,type:res.headers['content-type'],body:Buffer.concat(chunks)}));
      });req.on('error',reject);req.setTimeout(20000,()=>req.destroy(Error('Cache origin timeout')));
    });
    if(cacheable){cache.set(url,ready);ready.then(result=>{if(result.status!==200)cache.delete(url);},()=>cache.delete(url));}
  }
  return ready;
}
async function cachedAsset(url,response){
  try{const result=await cachedBytes(url);response.writeHead(result.status,{'Content-Type':result.type||'application/octet-stream','Content-Length':result.body.length});response.end(result.body);}
  catch{response.writeHead(502);response.end();}
}
const percentile=(values,p)=>values.length?[...values].sort((a,b)=>a-b)[Math.min(values.length-1,Math.ceil(values.length*p)-1)]:null;
const summary=values=>({count:values.length,p50_ms:percentile(values,.5),p95_ms:percentile(values,.95),max_ms:percentile(values,1)});
const networkSamples=[];
let controlSession;
async function sampleNetwork(phase){
  if(!controlSession||controlSession.closed||controlSession.destroyed){
    controlSession=http2.connect('https://gruk.bid');controlSession.on('error',()=>{});
  }
  const begin=performance.now(),sample={phase,atUtc:new Date().toISOString(),bytes:0};
  await new Promise(resolve=>{
    const stream=controlSession.request({':path':'/static/images/favicon/gruk-grin-48.png',':method':'GET','user-agent':'Gruk-Release-Check/1.0'});
    let done=false;
    const finish=error=>{if(done)return;done=true;clearTimeout(timeout);sample.ms=performance.now()-begin;if(error)sample.error=error.message;networkSamples.push(sample);resolve();};
    const timeout=setTimeout(()=>{finish(Error('Network control timeout'));stream.close();},10000);
    stream.on('response',headers=>{sample.ttfb_ms=performance.now()-begin;sample.status=headers[':status'];sample.cache=headers['cf-cache-status'];});
    stream.on('data',chunk=>{sample.bytes+=chunk.length;});
    stream.on('end',()=>finish());stream.on('error',finish);stream.on('close',()=>finish(Error('Control stream closed before completion')));stream.end();
  });
}
async function quietNetwork(phase){
  if(!networkControl)return;
  for(let i=0;i<5;i++){await sampleNetwork(phase);await sleep(1000);}
}
class Client {
  constructor(index){this.index=index;this.cookies=new Map();this.tab=crypto.randomUUID();this.agent=new transport.Agent({keepAlive:true,maxSockets:4,maxFreeSockets:2,timeout:1500});this.mediaAgent=new transport.Agent({keepAlive:true,maxSockets:6,maxFreeSockets:2,timeout:1500});this.queue=[];this.active=0;this.downloads=[];this.bandwidthAt=0;}
  send(options,onResponse){
    if(!live)return http.request(options,onResponse);
    // Match a browser's public connection: multiplex API and asset streams over
    // one TLS session per visitor, rather than opening ten HTTP/1.1 connections.
    if(!this.h2||this.h2.closed||this.h2.destroyed){
      this.h2=http2.connect('https://gruk.bid');this.h2.on('error',()=>{});
    }
    const stream=this.h2.request({...options.headers,':method':options.method||'GET',':path':options.path});
    stream.on('response',headers=>{stream.statusCode=headers[':status'];stream.headers=headers;onResponse(stream);});
    return stream;
  }
  request(route,data,form=false,csrf=this.csrf){
    const start=performance.now(),body=data===undefined?null:Buffer.from(form?new URLSearchParams(data).toString():JSON.stringify(data));
    return new Promise((resolve,reject)=>{
      const req=this.send({...endpoint,path:route,method:body?'POST':'GET',agent:this.agent,
        headers:{...headers,Cookie:[...this.cookies].map(([k,v])=>`${k}=${v}`).join('; '),...(body?{'Content-Type':form?'application/x-www-form-urlencoded':'application/json','Content-Length':body.length,'X-CSRF-Token':csrf||''}:{})}},res=>{
        for(const cookie of res.headers['set-cookie']||[]){const pair=cookie.split(';')[0],i=pair.indexOf('=');this.cookies.set(pair.slice(0,i),pair.slice(i+1));}
        const chunks=[];res.on('data',chunk=>chunks.push(chunk));res.on('error',reject);res.on('end',()=>{
          const text=Buffer.concat(chunks).toString();let json;try{json=JSON.parse(text);}catch{}
          const ms=performance.now()-start;
          if(measuring&&res.statusCode>=400){const reason=`${res.statusCode}:${json?.code||route}`;if(res.statusCode===409&&['too_low','round_closed','stale_round','already_leading','insufficient_funds'].includes(json?.code))business[reason]=(business[reason]||0)+1;else errors.push({client:this.index,route,reason,message:json?.error||json?.field_error,at_ms:performance.now()-started});}
          resolve({status:res.statusCode,text,json,ms,location:res.headers.location});
        });
      });req.on('error',reject);req.setTimeout(20000,()=>req.destroy(Error('HTTP timeout')));req.end(body);
    });
  }
  async prepare(admin=false){
    let page=await this.request(admin?'/login':'/register');assert.equal(page.status,200);
    const csrf=page.text.match(/name="csrf_token" value="([^"]+)"/)[1];
    const login=await this.request(admin?'/validateLogin':'/register',{username:admin?'gruk':`Probe ${run} ${this.index}`,password:admin?settings.GRUK_PASSWORD:crypto.randomBytes(20).toString('hex'),csrf_token:csrf},true);
    assert([302,303].includes(login.status)&&login.location==='/','Fixture login failed');
    page=await this.request('/');const token=page.text.match(/id="auction-name-dialog"[^>]*data-csrf="([^"]+)"/)[1];
    for(const entry of [{action:'start'},{action:'elf',answer:'no'},{action:'count',answer:'hundreds'}]){const res=await this.request('/auction/entry',entry,false,token);assert.equal(res.status,200);if(res.json.stage==='accepted')break;}
    page=await this.request('/auction');const config=JSON.parse(page.text.match(/id="auction-live-config"[^>]*>([\s\S]*?)<\/script>/)[1]);this.csrf=config.csrf;this.visit=config.visit;
    await this.poll();
  }
  async prepareQuick(){
    const began=performance.now();
    let page=await this.request('/');assert.equal(page.status,200);
    const token=page.text.match(/id="auction-name-dialog"[^>]*data-csrf="([^"]+)"/)[1];
    for(const data of [{action:'start'},{action:'elf',answer:'no'},{action:'count',answer:'hundreds'}])assert.equal((await this.request('/auction/entry',data,false,token)).status,200);
    const offers=await this.request('/auction/entry',{action:'suggest'},false,token);assert.equal(offers.status,200);
    const selected=offers.json.choices[this.index%offers.json.choices.length];
    const joined=await this.request('/auction/entry',{action:'name',mode:'guest',choice:selected.token},false,token);
    assert.equal(joined.status,200,'Quick account failed');assert.equal(joined.json.stage,'accepted');
    page=await this.request('/auction');assert.equal(page.status,200);
    const config=JSON.parse(page.text.match(/id="auction-live-config"[^>]*>([\s\S]*?)<\/script>/)[1]);
    this.csrf=config.csrf;this.visit=config.visit;await this.poll();
    assert.equal((await this.presence()).status,200);track('signup',performance.now()-began);
    this.admittedAt=performance.now()-started;
  }
  async poll(){const res=await this.request('/auction/live/state');if(measuring)track('state',res.ms);if(res.status===200){this.state=res.json;this.expired=Boolean(this.state.completed_finale&&this.state.completed_finale.cue_id!==this.visit?.finale_id);}}
  async presence(){const res=await this.request('/auction/live/presence',{tab_id:this.tab,visible:true,generation:this.state.generation,finale_seen:this.visit?.finale_id??null});if(measuring)track('presence',res.ms);if(res.status===200)this.state=res.json.state;return res;}
  async action(action,fields={}){const res=await this.request('/auction/live/action',{action,generation:this.state.generation,finale_seen:this.visit?.finale_id??null,request_id:crypto.randomUUID(),...fields});if(res.json?.state)this.state=res.json.state;return res;}
  enqueue(asset){this.queue.push(asset);this.drain();}
  drain(){while(!stop&&this.active<6&&this.queue.length){const asset=this.queue.shift();this.active++;this.download(asset).catch(error=>errors.push({client:this.index,asset:asset.url,error:error.message})).finally(()=>{this.active--;this.drain();});}}
  async download(asset){
    await sleep(80);const begin=performance.now();
    if(sharedCache){
      // Model the shared cache directly for synthetic clients. A second Windows
      // loopback listener introduced connection refusals unrelated to the origin.
      // Real Chrome observers still fetch through the HTTPS cache proxy.
      const result=await cachedBytes(asset.url),bytes=result.body.length;
      this.bandwidthAt=Math.max(performance.now(),this.bandwidthAt)+bytes/rate*1000;
      await sleep(this.bandwidthAt-performance.now());
      this.downloads.push({url:asset.url,bytes,status:result.status,ready_ms:performance.now()-started,latency_ms:performance.now()-begin});
      if(result.status!==200)errors.push({client:this.index,asset:asset.url,status:result.status});
      return;
    }
    return new Promise((resolve,reject)=>{
      let bytes=0,done=false;
      let cacheStatus;
      const finish=(error,status)=>{if(done)return;done=true;if(error){reject(error);return;}this.downloads.push({url:asset.url,bytes,status,cacheStatus,ready_ms:performance.now()-started,latency_ms:performance.now()-begin});if(status!==200)errors.push({client:this.index,asset:asset.url,status});resolve();};
      const req=this.send({...endpoint,path:asset.url,headers,agent:this.mediaAgent},res=>{
        cacheStatus=res.headers['cf-cache-status'];
        res.on('data',chunk=>{bytes+=chunk.length;res.pause();this.bandwidthAt=Math.max(performance.now(),this.bandwidthAt)+chunk.length/rate*1000;setTimeout(()=>res.resume(),Math.max(0,this.bandwidthAt-performance.now()));});
        res.on('end',()=>finish(null,res.statusCode));res.on('error',error=>finish(error));
      });req.setTimeout(25000,()=>req.destroy(Error('Media timeout')));req.on('error',error=>finish(error));req.end();
    });
  }
  close(){this.agent.destroy();this.mediaAgent.destroy();this.h2?.destroy();}
}
async function openBrowsers(people){
  let base='https://gruk.bid';
  if(!live){
  const docker=args=>execFileSync('docker',args,{stdio:['ignore','pipe','pipe']}),app=fixture.project+'-app-1';
  docker(['exec',app,'openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout','/tmp/arrival.key','-out','/tmp/arrival.crt','-days','1','-subj','/CN=localhost']);
  const credentials={key:docker(['exec',app,'cat','/tmp/arrival.key']),cert:docker(['exec',app,'cat','/tmp/arrival.crt'])};
  docker(['exec',app,'rm','-f','/tmp/arrival.key','/tmp/arrival.crt']);
  proxy=https.createServer(credentials,(req,res)=>{
    if(sharedCache&&req.method==='GET'&&new URL(req.url,'http://localhost').pathname.startsWith('/static/')){void cachedAsset(req.url,res);return;}
    const upstream=http.request({hostname:'127.0.0.1',port:fixture.port,path:req.url,method:req.method,agent:false,
      headers:{...req.headers,...headers,host:req.headers.host}},reply=>{res.writeHead(reply.statusCode,reply.headers);reply.pipe(res);});
    upstream.on('error',()=>{if(!res.headersSent)res.writeHead(502);res.end();});req.pipe(upstream);
  });await new Promise(resolve=>proxy.listen({port:0,host:'127.0.0.1',backlog:2048},resolve));
  base='https://localhost:'+proxy.address().port;
  }
  browser=await chromium.launch({channel:'chrome',headless:true,args:['--autoplay-policy=no-user-gesture-required']});
  for(const person of people){
    const context=await browser.newContext({viewport:{width:1400,height:900},ignoreHTTPSErrors:!live});
    await context.addCookies([...person.cookies].map(([name,value])=>({name,value,url:base,secure:true,httpOnly:true,sameSite:'Lax'})));
    const page=await context.newPage(),cdp=await context.newCDPSession(page);
    // Each new context starts cold. Keep normal caching afterward so preloaded
    // poses and sprites are reused as they would be in students' browsers.
    await cdp.send('Network.enable');
    await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:80,downloadThroughput:rate,uploadThroughput:625000});
    const record={index:person.index,errors:[],failed:[],rounds:[],voices:[]};observers.push(record);
    const requestStarts=new WeakMap();
    page.on('request',request=>{if(new URL(request.url()).pathname.startsWith('/auction/live/'))requestStarts.set(request,performance.now());});
    page.on('pageerror',error=>record.errors.push(error.message));
    page.on('requestfailed',request=>record.failed.push({url:new URL(request.url()).pathname,origin:new URL(request.url()).origin,aborted:request.failure()?.errorText,at_ms:performance.now()-started}));
    page.on('response',async response=>{try{
      const url=new URL(response.url());
      const began=requestStarts.get(response.request());
      if(url.pathname.startsWith('/auction/live/'))await response.finished();
      if(measuring&&began!==undefined&&['/auction/live/state','/auction/live/presence'].includes(url.pathname)){
        track(url.pathname.endsWith('/state')?'state':'presence',performance.now()-began);
        if(response.status()>=400)record.failed.push({url:url.pathname,origin:url.origin,status:response.status()});
      }
      if(url.pathname.startsWith('/static/')&&response.status()>=400)record.failed.push({url:url.pathname,status:response.status()});
      if(url.pathname==='/auction/live/state'){const state=await response.json();person.state=state;if(state.round&&!record.rounds.some(r=>r.id===state.round.id))record.rounds.push({id:state.round.id,slug:state.round.item.slug,observed_ms:performance.now()-started});}
      if(url.pathname==='/auction/live/action'&&response.request().postDataJSON()?.action==='bid'){
        if(began!==undefined)track('bid',performance.now()-began);
        if(response.ok()){record.acceptedBid=true;accepted++;}
      }
    }catch{}});
    if(person===people[0])page.on('request',request=>{
      const url=new URL(request.url());if(!measuring||!url.pathname.startsWith('/static/'))return;
      const key=url.pathname+url.search;if(trace.some(asset=>asset.url===key))return;
      const asset={url:key,requested_ms:performance.now()-started};trace.push(asset);
      for(const client of clients)if(!client.browser)client.enqueue(asset);
    });
    await page.addInitScript(require('./observe-auction-media.cjs'));
    person.observe=async()=>{
      try{
        await page.goto(base+'/auction',{waitUntil:'domcontentloaded',timeout:30000});
        await page.locator('#auction-room').click({position:{x:50,y:50},force:true,timeout:15000});record.audioEnabled_ms=performance.now()-started;
        if(await page.locator('#auction-live-sound').getAttribute('aria-pressed')==='true')await page.locator('#auction-live-sound').click();
        const reveal=page.waitForFunction(()=>document.querySelector('#auction-room')?.classList.contains('is-ready'),null,{timeout:30000}).then(()=>{record.reveal_ms=performance.now()-started;});
        const audio=page.waitForFunction(()=>window.auctionAudio?.snapshot().crowd?.running,null,{timeout:30000}).then(()=>{record.audioReady_ms=performance.now()-started;});
        await Promise.all([reveal,audio]);
      }catch(error){record.errors.push(error.message);}
    };
    person.collect=async()=>{
      record.snapshot=await page.evaluate(()=>({hidden:document.hidden,audio:window.auctionAudio?.snapshot(),voices:window.arrivalVoices,winner:window.arrivalWinner,
        readiness:window.arrivalReadiness,
        visibleCharacters:document.querySelectorAll('.audience-person').length,characterIds:window.arrivalReadiness.characterIds,
        broken:[...document.querySelectorAll('#auction-room img')].filter(img=>img.currentSrc&&!img.hidden&&(!img.complete||!img.naturalWidth)).map(img=>img.currentSrc),
        resources:performance.getEntriesByType('resource').filter(r=>new URL(r.name).pathname.startsWith('/static/')).map(r=>({url:new URL(r.name).pathname,bytes:r.encodedBodySize,duration:r.duration}))}));
      for(const failed of record.failed){
        failed.intentional=Boolean(failed.aborted?.includes('ERR_ABORTED')&&record.snapshot.readiness.cancelled.includes(failed.url));
        failed.externalTelemetry=failed.origin==='https://static.cloudflareinsights.com'&&failed.url.startsWith('/beacon.min.js/')&&failed.aborted==='csp';
      }
      await page.screenshot({path:path.join(root,`tmp/arrival-${label}-browser-${person.index}.png`)});
    };
    person.win=async()=>{
      // Chrome owns its current round state. Its pre-navigation HTTP snapshot
      // can still say gathering; the actual button decides whether bidding is open.
      if(person.submitted||!record.reveal_ms)return;
      person.submitted=await page.evaluate(()=>{
        const plus=document.querySelector('.hud-bid-step[data-bid-step="5"]'),bid=document.querySelector('.hud-bid');
        if(!plus||!bid||bid.disabled)return false;
        for(let i=0;i<250&&!plus.disabled;i++)plus.click();bid.click();return true;
      });
    };
  }
}
(async()=>{
  if(networkControl){console.log('Sampling the small public cached-file latency before load.');await sampleNetwork('warmup');await quietNetwork('before');}
  const host=live?null:new Client('host');if(host)clients.push(host);
  if(host)assert.equal((await host.request('/static/rehearsal-identity.txt')).text,fixture.project);
  if(host){await host.prepare(true);await host.action('pause');
    const until=Date.now()+120000;while(host.state.phase!=='waiting'&&Date.now()<until){await sleep(500);await host.poll();}assert.equal(host.state.phase,'waiting');}
  const people=[];console.log(`Preparing ${count} distinct customers without downloading their browser assets.`);
  if(!quickAccounts)for(let offset=0;offset<count;offset+=4)await Promise.all(Array.from({length:Math.min(4,count-offset)},async(_,i)=>{const person=new Client(offset+i);await person.prepare();people.push(person);clients.push(person);if(offset===0){const joined=await person.presence();assert.equal(joined.status,200,'Initial seat admission failed: '+joined.json?.code);}}));
  people.sort((a,b)=>a.index-b.index);const real=apiOnly?[]:[...people].sort((a,b)=>b.state.me.balance-a.state.me.balance).slice(0,2);real.forEach(person=>person.browser=true);if(host)host.browser=true;
  const configured=live?null:{gathering_seconds:3,intro_seconds:3,bid_seconds:15,bid_max_seconds:30,bid_extension_seconds:5,difficulty:npcHard?'hard':'off',demo_mode:scenario!=='ordinary'};
  if(host){await host.poll();assert.equal((await host.action('settings',{settings_revision:host.state.settings_revision,settings:configured})).status,200);
    assert.equal((await host.action('select_item',{slug:({ronni:'ronni-the-witch',book:'necronomicon',grail:'holy-grail',prism:'holy-grail'})[scenario]||'thundergrumble'})).status,200);}
  if(!apiOnly)await openBrowsers(real);
  for(let i=0;i<people.length;i+=8)await Promise.all(people.slice(i,i+8).map(async person=>{const joined=await person.presence();assert.equal(joined.status,200,'Seat admission failed: '+joined.json?.code);}));
  if(host&&scenario==='prism'){
    // Begin the measured window late in the preceding ordinary round. This
    // covers an actual queued transition without shortening the Prism finale.
    await host.action('resume');
    const until=Date.now()+45000;
    do {await sleep(1000);await host.poll();} while(Date.now()<until&&(host.state.phase!=='bidding'||host.state.round.bid_deadline-host.state.server_time>6000));
    assert.equal(host.state.phase,'bidding','Could not stage the queued-Prism transition');
  }
  const loopDelay=monitorEventLoopDelay({resolution:20});loopDelay.enable();
  if(startAt){
    assert(Date.now()<startAt,'Preparation exceeded the synchronized start time; no measured load was launched');
    console.log(`Prepared; waiting for synchronized start ${new Date(startAt).toISOString()}.`);
    while(Date.now()<startAt){
      await Promise.all(people.map(async person=>assert.equal((await person.presence()).status,200,'A prepared visit expired before the synchronized start')));
      await sleep(Math.min(5000,startAt-Date.now()));
    }
  }
  started=performance.now();startedUtc=new Date().toISOString();measuring=true;const end=started+seconds*1000;
  if(quickAccounts){
    console.log(`Starting ${count} simultaneous quick-account entrance flows inside the one-minute window.`);
    await Promise.all(Array.from({length:count},async(_,index)=>{
      const person=new Client(index);clients.push(person);
      try{await person.prepareQuick();people.push(person);}catch(error){errors.push({client:index,stage:'quick-account',error:error.message});}
    }));
  }
  const observe=real.map(person=>person.observe());
  if(host&&scenario!=='prism')assert.equal((await host.action('resume')).status,200);
  console.log(`Measuring ${count} customers for ${seconds}s: ${apiOnly?'API-only control, no browser/media requests':'cold arrivals including two Chrome observers'}.`);
  const networkTask=networkControl?(async()=>{while(performance.now()<end){await sampleNetwork('during');await sleep(1000);}})():Promise.resolve();
  const safe=async fn=>{try{await fn();}catch(error){errors.push({error:error.message});}};
  async function periodic(client,period,index,method){
    if(!client.state)return;
    if(browserPacing){
      await sleep(index/count*1000);
      while(performance.now()<end&&!client.expired){await safe(()=>client[method]());await sleep(period);}
      return;
    }
    let next=started+(index%count)/count*1000;const pending=new Set();
    while(next<end&&!client.expired){await sleep(next-performance.now());if(pending.size>=2)missed++;else{const task=safe(()=>client[method]()).finally(()=>pending.delete(task));pending.add(task);}next+=period;}
    await Promise.all(pending);
  }
  let queued=false,bidIndex=0;
  const bids=(async()=>{while(performance.now()<end-5000){await sleep(2000);if(host)await host.poll();
    if(!apiOnly&&!observeOnly&&performance.now()-started>8000)await safe(()=>real[0].win());
    if(host&&host.state.phase!=='bidding')continue;
    if(host&&scenario==='prism'&&!queued){assert.equal((await host.action('queue_finale')).status,200);queued=true;}
    if(real[0]?.submitted)continue;
    const candidates=people.filter(person=>!person.browser).slice(bidIndex%40,bidIndex%40+5);bidIndex+=5;
    await Promise.all(candidates.map(person=>safe(async()=>{
      const lot=person.state.round;if(person.expired||person.state.phase!=='bidding'||!lot)return;
      const amount=(lot.amount||0)+person.state.settings.increment;if(amount>person.state.me.balance||lot.leader?.id===person.state.me.id)return;
      const result=await person.action('bid',{round_id:lot.id,amount});track('bid',result.ms);if(result.status===200)accepted++;
    })));
  }})();
  await Promise.all([...clients.filter(c=>!c.browser||c===host).flatMap((client,i)=>[periodic(client,1000,i,'poll'),periodic(client,5000,i,'presence')]),...observe,bids]);
  measuring=false;const measurementEnd=performance.now();
  await Promise.all(real.map(person=>person.collect()));
  for(const observer of observers)observer.missingCustomers=people.filter(p=>!observer.snapshot.characterIds.includes(p.state.me.id)).map(p=>p.index);
  const drainDeadline=performance.now()+15000;while(clients.some(c=>c.active||c.queue.length)&&performance.now()<drainDeadline)await sleep(100);
  const mediaDrainMs=performance.now()-measurementEnd;
  await networkTask;await quietNetwork('after');
  const downloads=clients.filter(c=>!c.browser).flatMap(c=>c.downloads);
  const firstSet=trace.filter(asset=>asset.requested_ms<=Math.max(...observers.map(o=>o.reveal_ms||0))).map(asset=>asset.url);
  const firstReady=apiOnly?[]:clients.filter(c=>!c.browser).map(client=>{const matching=client.downloads.filter(asset=>firstSet.includes(asset.url));return matching.length===firstSet.length?Math.max(...matching.map(asset=>asset.ready_ms)):null;});
  const readiness=observers.map(observer=>{
    const evidence=observer.snapshot.readiness, voices=evidence.voices.filter(voice=>voice.id&&voice.permitted),winner=evidence.winner;
    return {index:observer.index,voicesChecked:voices.length,voicesDecodedAtCue:voices.filter(voice=>voice.decoded).length,
      missingVoices:voices.filter(voice=>!voice.decoded).map(voice=>({id:voice.id,text:voice.text,at:voice.at})),
      items:evidence.items,finale:evidence.finale,confirmedBrowserBid:Boolean(observer.acceptedBid),
      winner, winnerDueToVisibleMs:winner.ready!==null&&winner.due!==null?Math.max(0,winner.ready-winner.due):null,
      winnerClock:'First successful results response received by the browser until the decoded deed is visible; includes local popup preparation',
      unexpectedAborts:observer.failed.filter(failure=>failure.aborted&&!failure.intentional&&!failure.externalTelemetry)};
  });
  const deadlineChecks={
    dialogue:apiOnly?null:readiness.length>0&&readiness.every(r=>r.voicesChecked>0&&!r.missingVoices.length),
    itemArt:apiOnly?null:readiness.every(r=>r.items.length>0&&r.items.every(item=>item.ready)),
    winnerDeed:apiOnly||observeOnly||scenario==='prism'?null:readiness.some(r=>r.confirmedBrowserBid&&r.winner.award&&r.winnerDueToVisibleMs!==null&&r.winnerDueToVisibleMs<=500),
    queuedPrism:scenario!=='prism'?null:queued&&readiness.every(r=>r.finale?.audio?.decoded&&r.finale.darkSprites>0&&r.finale.spritesDecoded)
  };
  const report={scope:apiOnly?`${live?'Public gruk.bid DNS/HTTPS/tunnel':'Disposable local origin'}; API-only HTTP clients, zero real browsers and no media downloads`:live?'Public gruk.bid DNS/HTTPS/CDN, two fresh Chrome browsers and HTTP asset/polling clients from one development connection; not 100 real browsers or classroom Wi-Fi':'Local production origin, two cold Chrome browsers and remaining independent HTTP asset/polling clients; no classroom Wi-Fi simulation',
    run,startedUtc,apiOnly,observeOnly,scheduledStartUtc:startAt?new Date(startAt).toISOString():null,transport:live?'One HTTP/2 TLS session per HTTP visitor':'HTTP/1.1 to disposable origin',project:fixture?.project,image:fixture?.image,customers:count,realBrowsers:real.length,seconds,measured_ms:measurementEnd-started,
    sharedStaticCache:sharedCache?{scope:'Local public-asset proxy with request coalescing; not verified Cloudflare behavior',...cacheStats}:null,
    scenario,settings:configured,browserCache:apiOnly?null:'Fresh isolated contexts, normal caching enabled after arrival',pacing:browserPacing?'One outstanding request per poll/presence loop, wait after completion like the browser':'Fixed-rate pressure: up to two outstanding requests per loop',assets:apiOnly?'None':'Unique public static requests from the first real observer, mirrored once per HTTP visitor; six streams and aggregate 10 Mbps pacing per visitor, 80ms delay per request',
    registration:quickAccounts?'Simultaneous first-time quick-account entrance included in the measurement window':'Accounts and entrance prepared before measurement; this tests auction arrivals, not simultaneous registration',
    metrics:Object.fromEntries(Object.entries(times).map(([key,value])=>[key,summary(value)])),accepted_bids:accepted,business_rejections:business,expiredVisits:clients.filter(c=>c.expired).length,missedSchedules:missed,errors,
    windows:Object.fromEntries(Object.entries(windows).map(([window,metrics])=>[window,Object.fromEntries(Object.entries(metrics).map(([key,value])=>[key,summary(value)]))])),
    networkControl:networkControl?{scope:'Tiny cached public favicon over a separate HTTP/2 session before, during and after load; latency comparison only, not a bandwidth or origin test',
      samples:networkSamples,phases:Object.fromEntries(['before','during','after'].map(phase=>{const samples=networkSamples.filter(s=>s.phase===phase);return [phase,{...summary(samples.filter(s=>s.status===200&&!s.error).map(s=>s.ms)),cacheHits:samples.filter(s=>s.cache==='HIT').length,errors:samples.filter(s=>s.error||s.status!==200).length}];}))}:null,
    trace,media:{requests:downloads.length,bytes:downloads.reduce((n,d)=>n+d.bytes,0),statusCounts:downloads.reduce((r,d)=>(r[d.status]=(r[d.status]||0)+1,r),{}),cacheStatuses:downloads.reduce((r,d)=>(r[d.cacheStatus||'none']=(r[d.cacheStatus||'none']||0)+1,r),{}),
      firstRequestedSetAssets:firstSet.length,firstRequestedSetCompleteMs:summary(firstReady.filter(v=>v!==null)),incompleteInitialClients:firstReady.filter(v=>v===null).length,
      pending:clients.reduce((n,c)=>n+c.queue.length+c.active,0),latency:summary(downloads.map(d=>d.latency_ms)),drain_ms:mediaDrainMs},
    observers,readiness,deadlineChecks,generator:{eventLoopP95Ms:loopDelay.percentile(95)/1e6,eventLoopMaxMs:loopDelay.max/1e6,rssBytes:process.memoryUsage().rss},
    passed:!errors.length&&!missed&&times.state.length>0&&percentile(times.state,.95)<1000&&(observeOnly||(times.bid.length>0&&percentile(times.bid,.95)<1000&&(accepted>0||observers.some(o=>o.acceptedBid))))&&(!quickAccounts||times.signup.length===count)&&observers.every(o=>!o.errors.length&&!o.failed.some(f=>!f.intentional&&!f.externalTelemetry)&&!o.missingCustomers.length&&!o.snapshot.broken.length&&o.reveal_ms<10000&&o.audioReady_ms-o.audioEnabled_ms<5000)&&!clients.some(c=>c.active||c.queue.length)};
  if(observeOnly)report.scope='Two fresh Chrome observers on this connection, no synthetic traffic and no bids; correlate UTC windows with the separately launched bulk run';
  report.passed=report.passed&&Object.values(deadlineChecks).every(value=>value===null||value===true);
  loopDelay.disable();fs.writeFileSync(path.join(root,`tmp/arrival-${label}.json`),JSON.stringify(report,null,2));
  console.log(JSON.stringify({passed:report.passed,metrics:report.metrics,networkControl:report.networkControl?.phases,accepted_bids:accepted,business_rejections:business,expiredVisits:report.expiredVisits,errors:errors.length,missedSchedules:missed,media:report.media,observers:observers.map(o=>({index:o.index,reveal_ms:o.reveal_ms,audioWait_ms:o.audioReady_ms-o.audioEnabled_ms,errors:o.errors,winner:o.snapshot.winner})),evidence:`tmp/arrival-${label}.json`},null,2));
  if(!report.passed)process.exitCode=1;
})().catch(error=>{
  console.error(error);process.exitCode=1;
  fs.mkdirSync(path.join(root,'tmp'),{recursive:true});
  fs.writeFileSync(path.join(root,`tmp/arrival-${label}-aborted.json`),JSON.stringify({
    passed:false,aborted:true,stage:started?'measurement':'preparation',error:error.message,
    startedUtc:startedUtc||null,scheduledStartUtc:startAt?new Date(startAt).toISOString():null,
    customers:count,preparedCustomers:clients.filter(c=>c.state&&c.index!=='host').length,
    scope:'Incomplete diagnostic; do not interpret the paired observer result as a capacity pass',
  },null,2));
}).finally(async()=>{
  stop=true;if(live)await Promise.allSettled(clients.filter(c=>c.state).map(c=>c.request('/auction/live/presence',{tab_id:c.tab,visible:false,generation:c.state.generation,finale_seen:c.visit?.finale_id??null})));
  controlSession?.destroy();for(const client of clients)client.close();if(browser)await browser.close();if(proxy){proxy.closeAllConnections();await new Promise(resolve=>proxy.close(resolve));}
});
