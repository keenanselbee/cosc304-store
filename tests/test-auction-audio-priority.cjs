const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const source = fs.readFileSync('static/js/auction-audio.js', 'utf8');
const code = source.slice(source.indexOf('  function pump()'), source.indexOf('  function kill('));
const prefix = '/static/audio/auction/';
const flush = () => new Promise(setImmediate);
function fixture() {
  const loads = [];
  const context = vm.createContext({AbortController, Date, Promise, Map, Set, Math,
    document: {hidden: false}, window: {AuctionBidPlan: {profile() {} }},
    setTimeout, clearTimeout,
    fetch: (url, {signal}) => new Promise((resolve, reject) => {
      const entry = {url, aborted: false, finish: () => resolve({ok: true, arrayBuffer: async () => new ArrayBuffer(0)})};
      loads.push(entry); signal.addEventListener('abort', () => {entry.aborted = true; reject(Error('aborted'));});
    })});
  vm.runInContext(`const ctx={decodeAudioData:async()=>({})};
    let activeFetches=0, stopped=false, batchingLoads=false, muted=false, current, nextSlug='';
    const queue=[], requests=new Map(), buffers=new Map(), failures=new Map(), bufferLimit=96;
    const bidUrl='${prefix}bid.mp3', notifications={};
    const data={lines:[],effects:{},crowd:{beds:[]},shock:{clips:[]}};
    ${code}
    globalThis.api={load,preload,queue,requests,failures,data,
      setCurrent:slug=>{current={round:{item:{slug}}}},setNext:slug=>{nextSlug=slug}};`, context);
  return {api: context.api, loads};
}
test('a current cue promotes a queued URL ahead of optional work without exceeding four requests', async () => {
  const {api, loads} = fixture();
  for (let i = 0; i < 8; i++) api.load(prefix + i, 3);
  assert.equal(loads.length, 3,'Optional work reserves one current-cue lane');
  api.load(prefix + 7, 0);
  assert.equal(loads[3].url, prefix + 7,'Current cue starts immediately in the reserved lane');
  loads[0].finish(); await flush();
  assert.equal(loads.length, 4,'Optional work keeps the spare lane free');
  for (const job of api.requests.values()) job.controller?.abort();
  api.queue.splice(0).forEach(job => job.resolve(null));
  await flush();
});

test('shared clips do not compete with the first unknown item; its introduction leads once known',async()=>{
  const {api,loads}=fixture();
  api.data.lines.push({id:'shared-line',item_slug:'*',url:prefix+'shared'},
    {id:'sword-introduction',item_slug:'sword',url:prefix+'sword-intro'});
  api.preload();assert.equal(loads.length,0);
  api.setCurrent('sword');api.preload();assert.equal(loads[0].url,prefix+'sword-intro');
  loads.forEach(job=>job.finish());await flush();
});
test('changing the next lot cancels obsolete preloads and retains all of the new dialogue', async () => {
  const {api, loads} = fixture();
  api.load(prefix+'current-spoken-line',0);
  api.data.lines.push({id:'ronni-introduction',item_slug:'ronni',url:prefix+'ronni-intro'},
    {id:'ronni-ending',item_slug:'ronni',url:prefix+'ronni-ending'},
    {id:'book-ending',item_slug:'book',url:prefix+'book-ending'});
  api.setCurrent('sword'); api.setNext('ronni'); api.preload();
  assert(api.requests.has(prefix+'ronni-ending'));
  api.setNext('book'); api.preload(); await flush();
  assert(loads.find(x=>x.url===prefix+'ronni-intro').aborted);
  assert(!api.requests.has(prefix+'ronni-ending'),'Queued obsolete dialogue is removed before downloading');
  assert(!api.failures.has(prefix+'ronni-ending'), 'Cancellation must not poison a future cue retry');
  assert(!loads.find(x=>x.url===prefix+'current-spoken-line').aborted, 'A queued item change must preserve a currently requested cue');
  assert(api.requests.has(prefix+'book-ending'));
  loads.forEach(job=>job.finish()); await flush();
});

test('short introduction timing cannot play a pitch before the entrance callback', () => {
  const live = fs.readFileSync('static/js/auction-live.js', 'utf8');
  const spokenLines = new Set(), calls = [];
  const context = vm.createContext({Date, document:{hidden:false}, stopped:false, connected:true,
    failures:0,lastReceived:Date.now(),introductionReady:false,pitchPending:true,dialogue:null,spokenLines,
    now:()=>0, getComputedStyle:()=>({opacity:'1'}),
    room:{classList:{contains:name=>name==='is-ready',toggle(){}},querySelector:()=>({})},
    state:{phase:'bidding',round:{bid_deadline:30000,item:{introduction:'Intro',sales_pitch:'Pitch'}}},
    speak(text,{id}){calls.push(text);spokenLines.add(id);context.dialogue={until:4000};}
  });
  vm.runInContext(live.slice(live.indexOf('  function planItemSpeech()'),live.indexOf('  function positionSpeech()')),context);
  context.planItemSpeech();assert.deepEqual(calls,[]);
  context.introductionReady=true;context.planItemSpeech();assert.deepEqual(calls,['Intro']);
  context.dialogue=null;context.planItemSpeech();assert.deepEqual(calls,['Intro','Pitch']);
});

test('a failed essential bed retries promptly with a bounded delay', async () => {
  let now=1000, failures=0;
  const context=vm.createContext({Date:{now:()=>now},Math:{...Math,min:Math.min,random:()=>0},
    data:{},permitted:()=>true,crowdStarting:false,crowdRetryAt:0,crowdFailures:0,current:{},
    crowd:{running:false,setRoster(){},async start(){failures++;throw Error('offline');}},
    roster:()=>[],status(){}});
  vm.runInContext(source.slice(source.indexOf('  async function startCrowd()'),source.indexOf('  function roster()')),context);
  await context.startCrowd();assert.equal(context.crowdRetryAt,2000);
  await context.startCrowd();assert.equal(failures,1);
  for(const delay of [2000,4000,5000,5000]){
    now=context.crowdRetryAt;await context.startCrowd();assert.equal(context.crowdRetryAt-now,delay);
  }
});

test('round playback reset preserves downloads; explicit page exit cancels them', () => {
  const controller=new AbortController(),job={controller},requests=new Map([['needed',job]]);
  const context=vm.createContext({document:{hidden:false},muted:false,stopped:false,requests,queue:[],
    stopFlare(){},stopPatron(){},stopShock(){},stopBidSound(){},stopNotice(){},stopVoice(){},kill(){},
    throwSounds:[],effect:null,ambient:null,fadingAmbient:null,crowd:null,audition:false,reviewRun:0,reviewNodes:[]});
  vm.runInContext(source.slice(source.indexOf('  function pause('),source.indexOf('  function setMuted(')),context);
  context.pause();assert.equal(controller.signal.aborted,false);
  context.pause({cancelLoads:true});assert.equal(controller.signal.aborted,true);
  assert.equal(controller.signal.reason,'presentation-paused');
});
