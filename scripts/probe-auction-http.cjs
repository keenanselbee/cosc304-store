// Production HTTP probe, restricted to a verified disposable rehearsal manifest.
// This is server-load evidence; it does not measure browser graphics or live DNS.
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),crypto=require('node:crypto');
const assert=require('node:assert/strict');
const {performance}=require('node:perf_hooks');
const root=path.resolve(__dirname,'..');
const [file,customerArgument='20',secondsArgument='60',registrationArgument='4']=process.argv.slice(2);
const customers=Number(customerArgument),seconds=Number(secondsArgument);
const registrationConcurrency=Number(registrationArgument);
const freshConnections=process.env.GRUK_PROBE_FRESH_CONNECTIONS==='1';
const deedMode=({'1':'stress','0':'none'})[process.env.GRUK_PROBE_DEEDS]||process.env.GRUK_PROBE_DEEDS||'normal';
assert(['normal','stress','none'].includes(deedMode),'GRUK_PROBE_DEEDS must be normal, stress or none');
const mixedDeeds=deedMode!=='none';
assert(file&&Number.isInteger(customers)&&customers>=1&&customers<=100,'Use manifest, 1–100 customers and duration');
assert(Number.isInteger(seconds)&&seconds>=10&&seconds<=1800,'Duration must be 10–1800 seconds');
assert(deedMode!=='normal'||seconds>=60,'Normal winner-preview checks need 60 seconds; use GRUK_PROBE_DEEDS=none for shorter diagnostics');
assert(Number.isInteger(registrationConcurrency)&&registrationConcurrency>=1&&registrationConcurrency<=20,'Use 1–20 concurrent registrations');
const manifestPath=path.resolve(file),fixture=JSON.parse(fs.readFileSync(manifestPath,'utf8'));
assert(/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project));
assert.equal(path.dirname(manifestPath),path.join(root,'tmp',fixture.project));
assert.equal(path.basename(manifestPath),'manifest.json');
assert(Number.isInteger(fixture.port)&&fixture.port>0);
const linuxNetwork=process.env.GRUK_PROBE_LINUX_PROJECT;
if(linuxNetwork){
  assert.equal(process.platform,'linux');
  assert.equal(linuxNetwork,fixture.project,'Linux probe must name the disposable project');
}
const endpointPort=linuxNetwork?5000:fixture.port;
const settings=Object.fromEntries(fs.readFileSync(path.join(path.dirname(manifestPath),'.env.production'),'utf8')
  .trim().split('\n').map(line=>{const at=line.indexOf('=');return [line.slice(0,at),line.slice(at+1)];}));
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const runId=crypto.randomBytes(4).toString('hex');
const measurements={state:[],bid:[],presence:[],host:[],updates:[],connect:[],response_wait:[]};
const errors={},business={},accepted=[],rounds=new Set(),completed=new Map();
const observations=new Map();
const slowRequests=[];
let measurementStarted=0;
let measuring=false,missedPolls=0,missedHeartbeats=0,overlappingPolls=0,unavailable=0;
let winnerBrowser;

class Client {
  constructor(index) {
    this.index=index;this.cookies=new Map();this.tab=crypto.randomUUID();this.busy=false;
    this.stateSamples=[];this.missedPolls=0;
    // Permit bounded client reuse, retiring idle sockets before the baseline
    // server's two-second expiry. Honour Connection: close from either config.
    this.agent=freshConnections?false:new http.Agent({keepAlive:true,maxSockets:4,maxFreeSockets:2,timeout:1500});
  }
  request(route,data,form=false,csrf=this.csrf,deedTraffic=false) {
    const body=data===undefined?null:Buffer.from(form?new URLSearchParams(data).toString():JSON.stringify(data));
    const started=performance.now();
    const headers={Host:'localhost','CF-Connecting-IP':'192.0.2.70','X-Forwarded-Proto':'https',
      Cookie:[...this.cookies].map(([key,value])=>key+'='+value).join('; ')};
    if(body)Object.assign(headers,{'Content-Type':form?'application/x-www-form-urlencoded':'application/json',
      'Content-Length':body.length,'X-CSRF-Token':csrf||''});
    return new Promise((resolve,reject)=>{
      let connectedAt=started;
      const request=http.request({hostname:'127.0.0.1',port:endpointPort,path:route,method:body?'POST':'GET',headers,agent:this.agent},response=>{
        if(measuring)measurements.response_wait.push(performance.now()-connectedAt);
        for(const cookie of response.headers['set-cookie']||[]) {
          const pair=cookie.split(';')[0],at=pair.indexOf('=');this.cookies.set(pair.slice(0,at),pair.slice(at+1));
        }
        const chunks=[];
        let bytes=0;
        const binary=String(response.headers['content-type']||'').startsWith('image/');
        response.on('data',chunk=>{bytes+=chunk.length;if(!binary)chunks.push(chunk);});
        response.on('error',failed);
        response.on('end',()=>{
          const elapsed=performance.now()-started;
          if(measuring&&elapsed>1000&&slowRequests.length<40)
            slowRequests.push({route,client:this.index,started_ms:Math.round(started-measurementStarted),ms:Math.round(elapsed)});
          const text=Buffer.concat(chunks).toString();
          let value;try{value=JSON.parse(text);}catch{value=null;}
          const expectedDeedRetry=deedTraffic&&(response.statusCode===429||response.statusCode===503&&value?.code==='deed_busy');
          if(measuring&&response.statusCode>=400&&!expectedDeedRetry) {
            const target=response.statusCode===409?business:errors;
            const key=response.statusCode+':'+(value?.code||route);target[key]=(target[key]||0)+1;
          }
          resolve({status:response.statusCode,text,json:value,bytes,retryAfter:response.headers['retry-after'],location:response.headers.location,ms:performance.now()-started});
        });
      });
      request.on('socket',socket=>{
        const ready=()=>{connectedAt=performance.now();if(measuring)measurements.connect.push(connectedAt-started);};
        if(socket.connecting)socket.once('connect',ready);else ready();
      });
      function failed(error) {
        if(!measuring)return reject(error);
        const key='transport:'+(error.code||error.message);errors[key]=(errors[key]||0)+1;
        resolve({status:0,json:null,text:'',ms:performance.now()-started});
      }
      request.setTimeout(20000,()=>request.destroy(Error('HTTP timeout')));
      request.on('error',failed);request.end(body);
    });
  }
  async prepare(host=false) {
    const page=await this.request(host?'/login':'/register');
    assert.equal(page.status,200);
    const token=page.text.match(/name="csrf_token" value="([^"]+)"/)[1];
    const login=await this.request(host?'/validateLogin':'/register',{
      username:host?'gruk':`Probe ${runId} ${this.index}`,
      password:host?settings.GRUK_PASSWORD:crypto.randomBytes(24).toString('hex'),csrf_token:token},true);
    assert([302,303].includes(login.status)&&login.location==='/','Disposable account setup failed');
    const shop=await this.request('/');
    const entryToken=shop.text.match(/id="auction-name-dialog"[^>]*data-csrf="([^"]+)"/)[1];
    for(const data of [{action:'start'},{action:'elf',answer:'no'},{action:'count',answer:'hundreds'}]) {
      const response=await this.request('/auction/entry',data,false,entryToken);
      assert.equal(response.status,200,'Entry failed');
      if(response.json.stage==='accepted')break;
    }
    const room=await this.request('/auction');
    assert.equal(room.status,200);
    this.csrf=JSON.parse(room.text.match(/id="auction-live-config"[^>]*>([\s\S]*?)<\/script>/)[1]).csrf;
    await this.poll();await this.presence();
  }
  async poll() {
    const response=await this.request('/auction/live/state');
    if(measuring){measurements[this.index==='host'?'host':'state'].push(response.ms);this.stateSamples.push(response.ms);}
    if(response.status===200)this.observe(response.json);
  }
  observe(next) {
    assert(!this.state||this.state.me.id===next.me.id,'A response changed account identity');
    if(this.state&&(next.generation<this.state.generation
      ||next.generation===this.state.generation&&next.revision<this.state.revision))return;
    this.state=next;
    if(measuring) {
      if(this.state.available===false)unavailable++;
      if(this.state.round)rounds.add(this.state.round.id);
      if(this.state.result)completed.set(this.state.result.round_id,
        {slug:this.state.result.item.slug,outcome:this.state.result.outcome});
      for(const bid of this.state.bids) {
        if(!observations.has(bid.id))observations.set(bid.id,new Map());
        const seen=observations.get(bid.id);
        if(!seen.has(this.index))seen.set(this.index,Date.now());
      }
    }
  }
  async presence() {
    const response=await this.request('/auction/live/presence',{tab_id:this.tab,visible:true,generation:this.state.generation});
    if(!measuring)assert.equal(response.status,200,'Probe presence setup failed: '+(response.json?.code||response.status));
    if(measuring)measurements.presence.push(response.ms);
    if(response.status===200)this.observe(response.json.state);
  }
  async action(action,fields={}) {
    const response=await this.request('/auction/live/action',{action,generation:this.state.generation,request_id:crypto.randomUUID(),...fields});
    if(response.status===200&&response.json.state)this.observe(response.json.state);
    return response;
  }
}

function summarize(values) {
  const sorted=[...values].sort((a,b)=>a-b);
  const percentile=p=>sorted.length?Math.round(sorted[Math.min(sorted.length-1,Math.ceil(sorted.length*p)-1)]*10)/10:null;
  return {count:sorted.length,p50_ms:percentile(.5),p95_ms:percentile(.95),max_ms:percentile(1)};
}

(async()=>{
  const verifier=new Client('verify');
  const identity=await verifier.request('/static/rehearsal-identity.txt');
  assert.equal(identity.status,200);assert.equal(identity.text,fixture.project,'Endpoint identity mismatch; refusing account writes');
  const host=new Client('host');await host.prepare(true);
  await host.action('pause');
  const idleDeadline=Date.now()+150000;
  do {await host.poll();if(host.state.phase==='waiting')break;await host.presence();await sleep(1000);}while(Date.now()<idleDeadline);
  assert.equal(host.state.phase,'waiting','Current round did not finish');
  const people=[];
  for(let offset=0;offset<customers;offset+=registrationConcurrency) {
    await Promise.all(Array.from({length:Math.min(registrationConcurrency,customers-offset)},async(_,i)=>{
      const person=new Client(offset+i);await person.prepare();people.push(person);
    }));
  }
  people.sort((a,b)=>a.index-b.index);
  assert(!mixedDeeds||!linuxNetwork,'Run mixed gallery pressure from the host so its fixture can access local Docker');
  await host.poll();
  // Exercise the approved fresh-room defaults without silently changing pacing.
  const expected={opening:5,increment:5,bid_seconds:20,bid_extension_seconds:5,bid_max_seconds:40,
    gathering_seconds:10,intro_seconds:5,result_seconds:6,celebration_seconds:3,grace_seconds:30,sleep_seconds:60,
    difficulty:'hard',crowd_scaling:true,npc_round_funding:true,auto_start:true,crowd_throws:true,demo_mode:false,
    patron_enabled:true,patron_chance:95,patron_threshold:200,patron_min:40,patron_max:400,patron_cooldown:3};
  assert.deepEqual(host.state.settings,expected,'Capacity checks require the approved rehearsal defaults');
  assert.equal((await host.action('select_item',{slug:'thundergrumble'})).status,200);
  if(deedMode==='normal'){
    const winner=people.reduce((best,person)=>person.state.me.balance>best.state.me.balance?person:best);
    // Keep gallery clients first; one of the existing accounts becomes a real
    // browser instead of adding a 101st customer or polling its account twice.
    people.splice(people.indexOf(winner),1);people.push(winner);winner.browser=true;
    winnerBrowser=await require('./probe-auction-winner.cjs').prepare(fixture,winner,
      state=>winner.observe(state),response=>{
        if(!measuring)return;
        const saved=response.state.bids.find(bid=>bid.id===response.bid_id);
        assert(saved,'Browser bid must have a saved server timestamp');
        accepted.push({id:response.bid_id,time:saved.time});
      });
  }
  for(const person of people)if(!person.browser)await person.presence();
  // Seed cold history after the sequential presence setup, so the renderer
  // cannot quietly prepare the gallery during those setup round trips.
  const deeds=mixedDeeds?await require('./probe-auction-deeds.cjs').prepare(host,people,fixture,manifestPath,runId,deedMode):null;
  await host.presence();await host.action('resume');
  console.log(`Measuring ${customers} customers plus host and seven NPCs for ${seconds}s; production limits enabled.`);
  measuring=true;
  const start=performance.now(),end=start+seconds*1000;
  measurementStarted=start;
  // Browser polling and presence run independently. Keep an open-loop 1 Hz
  // poll target (stricter than the browser's post-response delay), plus the same
  // concentrated five-second heartbeat bursts as earlier diagnostics. Permit at
  // most two in-flight reads per client so a >1s tail does not hide offered load.
  // Report both overlap and any genuinely dropped scheduled requests.
  async function schedule(person,index,period,call) {
    let next=start+index*1000/(customers+1);
    const pending=new Set();
    let failed;
    while(next<end) {
      await sleep(Math.max(0,next-performance.now()));
      if(pending.size>=2) {
        if(period===1000){missedPolls++;person.missedPolls++;}else missedHeartbeats++;
      }else{
        if(period===1000&&pending.size)overlappingPolls++;
        const work=call.call(person).catch(error=>{failed=error;}).finally(()=>pending.delete(work));
        pending.add(work);
      }
      next+=period;
    }
    await Promise.all(pending);
    if(failed)throw failed;
  }
  const simulated=people.filter(person=>!person.browser);
  const loops=[...simulated,host].flatMap((person,index)=>[
    schedule(person,index,1000,person.poll),schedule(person,index,5000,person.presence)]);
  const bidding=(async()=>{
    let index=0;
    while(performance.now()<end-4000) {
      await sleep(3000);
      // Leave the final four seconds for accepted bids to reach every client.
      if(performance.now()>=end-4000)break;
      if(!simulated.length)continue;
      const person=simulated[index++%simulated.length],state=person.state,lot=state.round;
      if(state.phase!=='bidding'||!lot||lot.leader?.id===state.me.id)continue;
      const amount=(lot.amount||0)+state.settings.increment;
      if(amount>state.me.balance)continue;
      const response=await person.action('bid',{round_id:lot.id,amount});
      measurements.bid.push(response.ms);
      if(response.status===200) {
        const saved=response.json.state.bids.find(bid=>bid.id===response.json.bid_id);
        assert(saved,'Accepted bid must have a saved server timestamp');
        accepted.push({id:response.json.bid_id,time:saved.time});
      }
    }
  })();
  await Promise.all([...loops,bidding,...(deeds?[deeds.run(end)]:[]),...(winnerBrowser?[winnerBrowser.run(end)]:[])]);measuring=false;
  for(const bid of accepted)for(const seen of observations.get(bid.id)?.values()||[]) {
    measurements.updates.push(Math.max(0,seen-bid.time));
  }
  await host.poll();await host.action('pause');
  const result={scope:'Production HTTP probe; no browser graphics or public tunnel, not complete capacity acceptance',
    generator:{platform:process.platform,node:process.version,network:linuxNetwork?'Disposable app network namespace; no Docker Desktop published-port forwarding':'Host through Docker Desktop published port'},
    connection_policy:freshConnections?'Fresh HTTP connection per request (connection-churn stress)':'Client permits keepalive, max four sockets/two idle, 1500ms idle timeout; honours server Connection: close',
    workload:'Independent open-loop 1 Hz state and 5-second presence schedules, maximum two in-flight requests per client/schedule; heartbeat phases concentrated into one second; updates observed from state, presence and action replies',
    update_clock:'SQL acceptedAt to local observation; server and load generator share the local machine clock',
    project:fixture.project,image:fixture.image,resource_budget:fixture.cpu_budget||'Original partitioned CPU allocation',customers,seconds,rounds_seen:rounds.size,
    web_workers:fixture.web_workers||2,
    web_threads_per_worker:fixture.web_threads_per_worker||fixture.experimental_web_threads_per_worker||2,
    web_worker_connections:fixture.web_worker_connections??1000,
    web_keepalive_seconds:fixture.web_keepalive_seconds??2,
    registration_concurrency:registrationConcurrency,auction_settings:expected,
    simulated_customers:simulated.length,browser_customers:winnerBrowser?1:0,
    completed_rounds:[...completed].map(([round_id,result])=>({round_id,...result})),
    metrics:Object.fromEntries(Object.entries(measurements).map(([name,values])=>[name,summarize(values)])),
    missed_polls:missedPolls,missed_heartbeats:missedHeartbeats,overlapping_polls:overlappingPolls,unavailable_states:unavailable,errors,business_rejections:business,
    first_slow_requests:slowRequests,
    missed_polls_by_client:[...people,host].filter(person=>person.missedPolls).map(person=>({client:person.index,count:person.missedPolls})),
    deed_mode:deedMode,
    state_by_lane:mixedDeeds?{gallery:summarize(people.slice(0,deeds.evidence.gallery_customers).flatMap(person=>person.stateSamples)),
      other:summarize(people.slice(deeds.evidence.gallery_customers+deeds.evidence.noisy_customers).flatMap(person=>person.stateSamples))}:null,
    deeds:deeds?.evidence||null,
    winner_popup:winnerBrowser?.evidence||null,
    accepted_human_bids:accepted.length,missing_update_observations:accepted.reduce((sum,bid)=>sum+customers+1-(observations.get(bid.id)?.size||0),0)};
  const completedSlugs=new Set(result.completed_rounds.map(round=>round.slug));
  result.complete_ten_item_cycle=['thundergrumble','affectionate-cube','seven-wish-orbs','holy-grail',
    'ronni-the-witch','unobtainium','devil-fruit','necronomicon','big-friendly-greeting-device','wabbajack']
    .every(slug=>completedSlugs.has(slug));
  const destination=path.join(root,linuxNetwork?'evidence':'tmp',`auction-production-http-${customers}-${runId}.json`);
  fs.writeFileSync(destination,JSON.stringify(result,null,2));console.log(JSON.stringify(result));
  if(Object.keys(errors).length||unavailable||missedPolls||missedHeartbeats||result.missing_update_observations||deeds&&!deeds.evidence.passed||winnerBrowser&&!winnerBrowser.evidence.passed
      ||seconds>=30&&!accepted.length||business['409:room_full']||business['409:not_present']
      ||seconds>=600&&!result.complete_ten_item_cycle
      ||result.metrics.state.p95_ms>=1000||result.metrics.bid.p95_ms>=1000||result.metrics.updates.max_ms>2000)process.exitCode=1;
})().catch(error=>{console.error(error.message);process.exitCode=1;}).finally(async()=>{if(winnerBrowser)await winnerBrowser.close();});
