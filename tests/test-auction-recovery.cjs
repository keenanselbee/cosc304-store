const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

// Exercise the actual request/poll/presence functions independently of graphics.
const source = fs.readFileSync(path.join(__dirname, '../static/js/auction-live.js'), 'utf8');
const requestSource = source.slice(source.indexOf('  async function request('), source.indexOf('  function stopIdentity('));
const loopSource = source.slice(source.indexOf('  async function poll('), source.indexOf('  function renderBidders('));
function client(fetch, clock = Date) {
  let sequence = 0;
  const timers = new Map(), document = {hidden: false};
  const context = vm.createContext({fetch, document, window: {}, AbortController, Date: clock, Math,
    setTimeout(fn, delay) { const id = ++sequence; timers.set(id, {fn, delay}); return id; },
    clearTimeout(id) { timers.delete(id); },
  });
  vm.runInContext(`
    let state, stopped = false, polling = false, presencePending = false, lastPresenceState = 0, confirmations = 0;
    let pollTimer, heartbeatTimer, retryAt = 0, pendingBid = null, failures = 0, connected = false;
    const room = {}, tabId = 'one-tab';
    const config = {state_url: 'state', presence_url: 'presence', csrf: 'test'};
    function acceptState(next) {
      if (state && next.generation < state.generation) return false;
      state = next; connected = true; failures = 0; return true;
    }
    function stopIdentity() { stopped = true; clearTimeout(pollTimer); clearTimeout(heartbeatTimer); }
    function stopItemSpeech() {} function message() {} function renderBid() {}
    async function sendBid() { confirmations++; }
    ${requestSource}\n${loopSource}
    globalThis.api = {poll, presence, request, stopIdentity, get state() { return state; },
      fail() { failures++; }, uncertain() { pendingBid = {uncertain: true}; },
      get confirmations() { return confirmations; }};
  `, context);
  return {api: context.api, timers, document, async fire(delay) {
    const entry = [...timers].find(([, timer]) => timer.delay === delay);
    assert.ok(entry, `expected timer at ${delay}ms`);
    timers.delete(entry[0]);
    await entry[1].fn();
  }};
}
const response = data => ({ok: true, json: async () => data});

test('failed initial poll eventually renews presence without reload', async () => {
  const calls = [];
  const page = client(async url => {
    calls.push(url);
    if (calls.length === 1) throw Error('offline');
    return response({generation: 1});
  });
  await page.api.poll();
  await page.api.presence(true);
  await page.fire(1000); // still no state; renewal remains scheduled
  await page.api.poll(); // network recovers
  await page.fire(1000);
  assert.deepEqual(calls, ['state', 'state', 'presence']);
  assert.equal([...page.timers.values()].filter(t => t.delay === 5000).length, 1);
});

test('response body remains covered by the eight-second abort deadline', async () => {
  let signal;
  const page = client(async (_, options) => {
    signal = options.signal;
    return {ok: true, json: () => new Promise((resolve, reject) => {
      if (signal.aborted) { reject(Error('aborted')); return; }
      signal.addEventListener('abort', () => reject(Error('aborted')), {once: true});
    })};
  });
  const result = page.api.request('bid', {request_id: 'same-offer'});
  const rejected = assert.rejects(result, error => {
    assert.match(error.message, /Reconnecting/);
    assert.equal(error.definite, undefined); // retry must retain offer identity
    return true;
  });
  await new Promise(resolve => setImmediate(resolve));
  await page.fire(8000);
  await rejected;
  assert.equal(signal.aborted, true);
  assert.equal(page.timers.size, 0);
});

test('successful body consumption clears the deadline', async () => {
  const page = client(async () => response({generation: 1}));
  assert.equal((await page.api.request('state')).generation, 1);
  assert.equal(page.timers.size, 0);
});

test('hidden/shown tab does not duplicate an in-flight renewal or its timer', async () => {
  let finish, renewals = 0;
  const page = client(async url => {
    if (url === 'state') return response({generation: 1});
    renewals++;
    return new Promise(resolve => { finish = () => resolve(response({generation: 1})); });
  });
  await page.api.poll();
  const pending = page.api.presence(true);
  page.document.hidden = true;
  await page.api.presence(true);
  page.document.hidden = false;
  await page.api.presence(true);
  assert.equal(renewals, 1);
  finish(); await pending;
  assert.equal([...page.timers.values()].filter(t => t.delay === 5000).length, 1);
  page.document.hidden = true;
  await page.fire(5000);
  assert.equal(renewals, 1);
  page.document.hidden = false;
  const resumed = page.api.presence(true);
  finish(); await resumed;
  assert.equal(renewals, 2);
});

test('account change stops pending startup presence retries', async () => {
  const page = client(async () => { throw Error('offline'); });
  await page.api.poll(); await page.api.presence(true);
  page.api.stopIdentity();
  assert.equal(page.timers.size, 0);
  await page.api.presence(true);
  assert.equal(page.timers.size, 0);
});

test('browser recovers a stale-generation heartbeat on its next poll without changing visit acknowledgement', async () => {
  const sent=[];let generation=1;
  const page=client(async(url,options)=>{
    if(url==='state')return response({generation});
    sent.push(JSON.parse(options.body));
    if(sent.length===1)return {ok:false,status:409,headers:{get:()=>null},json:async()=>({code:'stale_generation',error:'Room restarted'})};
    return response({generation});
  });
  await page.api.poll();generation=2;
  await page.api.presence(true);
  assert.equal(page.api.state.generation,1,'The API error has no attached state');
  await page.api.poll();await page.fire(5000);
  assert.deepEqual(sent.map(p=>p.generation),[1,2]);
  assert.deepEqual(sent.map(p=>p.finale_seen),[null,null]);
});

test('accepted heartbeat replaces only the redundant read within its one-second freshness window', async () => {
  let now=10000;const calls=[];
  const page=client(async url=>{calls.push(url);return response({generation:1});},{now:()=>now});
  await page.api.poll();await page.api.presence(true);
  now+=250;await page.api.poll();
  assert.deepEqual(calls,['state','presence']);
  now+=750;await page.fire(750);
  assert.deepEqual(calls,['state','presence','state']);
  assert.equal([...page.timers.values()].filter(t=>t.delay===5000).length,1,'Lease renewal cadence is unchanged');
});

test('failed or stale heartbeat does not defer polling', async () => {
  for(const outcome of ['failed','stale']) {
    const calls=[];
    const page=client(async url=>{
      calls.push(url);
      if(url==='presence'&&outcome==='failed')throw Error('offline');
      return response({generation:url==='presence'?1:2});
    },{now:()=>10000});
    await page.api.poll();await page.api.presence(true);await page.api.poll();
    assert.deepEqual(calls,['state','presence','state']);
  }
});

test('reconnection and uncertain bids bypass a recent heartbeat snapshot', async () => {
  for(const recovery of ['fail','uncertain']) {
    const calls=[];
    const page=client(async url=>{calls.push(url);return response({generation:1});},{now:()=>10000});
    await page.api.poll();await page.api.presence(true);page.api[recovery]();await page.api.poll();
    assert.deepEqual(calls,['state','presence','state']);
    assert.equal(page.api.confirmations,recovery==='uncertain'?1:0);
  }
});
