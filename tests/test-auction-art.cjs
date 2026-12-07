const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../static/js/auction-live.js'),'utf8');
const helpers=source.slice(source.indexOf('  function loadLotImage('),source.indexOf('  function render(previous)'));
const flush=()=>new Promise(resolve=>setImmediate(resolve));
function fixture(){
  const classes=new Set(),loads=[],timers=new Map();let sequence=0;
  const templates=['first','second','orbs'].map(name=>({dataset:{itemImage:name+'.png'},content:{querySelectorAll:()=>[]}}));
  const context=vm.createContext({Promise,Array,Map,Set,
    window:{}, state:{},
    room:{classList:{add:name=>classes.add(name),contains:name=>classes.has(name),remove:(...names)=>names.forEach(name=>classes.delete(name))}},
    document:{hidden:false,querySelectorAll:()=>templates},
    $:()=>({querySelectorAll:()=>[]}),
    Image:class {decode(){const image=this;return new Promise((resolve,reject)=>loads.push({source:this.src,get priority(){return image.fetchPriority;},resolve,reject}));}},
    setTimeout(fn,ms){const id=++sequence;timers.set(id,{fn,ms});return id;},clearTimeout:id=>timers.delete(id)});
  vm.runInContext(`const lotArtLoads=new Map();let lotArtRun=0;${helpers};globalThis.prepare=prepareLotArt;globalThis.lookahead=t=>prepareUpcomingArt(t,lotArtRun);`,context);
  return {context,templates,classes,loads,timers};
}
test('current artwork gates reveal; only the following lot is prefetched at low priority',async()=>{
  const f=fixture();f.context.prepare(f.templates[0]);
  assert(f.classes.has('is-item-loading'));assert.equal(f.loads.length,1);
  assert.equal(f.loads[0].priority,'high');
  f.loads[0].resolve();await flush();
  assert(!f.classes.has('is-item-loading'));assert.equal(f.loads.length,2);
  assert.equal(f.loads[1].source,'second.png');assert.equal(f.loads[1].priority,'low');
  f.loads[1].resolve();await flush();f.context.prepare(f.templates[1]);await flush();
  assert(!f.classes.has('is-item-loading'));assert.equal(f.loads.filter(x=>x.source==='second.png').length,1);
});
test('late completion and timeout from an old lot cannot reveal a newer unprepared lot',async()=>{
  const f=fixture();f.context.prepare(f.templates[0]);const firstTimeout=[...f.timers.values()][0];
  f.context.prepare(f.templates[2]);firstTimeout.fn();f.loads[0].resolve();await flush();
  assert(f.classes.has('is-item-loading'));assert.equal(f.loads.length,2);
  f.loads[1].resolve();await flush();assert(!f.classes.has('is-item-loading'));
});
test('CSS sprite artwork is fetched, and a stalled or failed image never holds the room indefinitely',async()=>{
  const f=fixture();f.context.prepare(f.templates[2]);
  assert.equal(f.loads[0].source,'orbs.png');const timeout=[...f.timers.values()][0];
  assert.equal(timeout.ms,8000);timeout.fn();assert(!f.classes.has('is-item-loading'));
  assert(f.classes.has('is-item-unavailable'),'Timeout leaves an honest placeholder, never undecoded art');
  f.loads[0].reject(Error('offline'));await flush();assert(!f.classes.has('is-item-loading'));
  assert(f.classes.has('is-item-unavailable'));
});

test('an in-flight lookahead is promoted without another download',async()=>{
  const f=fixture();f.context.prepare(f.templates[0]);f.loads[0].resolve();await flush();
  assert.equal(f.loads[1].priority,'low');f.context.prepare(f.templates[1]);
  assert.equal(f.loads[1].priority,'high');assert.equal(f.loads.length,2);
  assert(f.classes.has('is-item-loading'));f.loads[1].resolve();await flush();
  assert(!f.classes.has('is-item-loading'));
});

test('failed lookahead retries when current; a late decoded image replaces only its own placeholder',async()=>{
  const f=fixture();f.context.prepare(f.templates[0]);f.loads[0].resolve();await flush();
  f.loads[1].reject(Error('offline'));await flush();f.context.prepare(f.templates[1]);
  assert.equal(f.loads[2].source,'second.png');assert.equal(f.loads[2].priority,'high');
  [...f.timers.values()][0].fn();assert(f.classes.has('is-item-unavailable'));
  f.loads[2].resolve();await flush();assert(!f.classes.has('is-item-unavailable'));
});

test('changing artwork does not black out an already-revealing room',async()=>{
  const f=fixture();f.classes.add('is-ready');
  f.context.prepare(f.templates[0]);assert(!f.classes.has('is-item-blackout'));
  f.context.prepare(f.templates[1]);assert(!f.classes.has('is-item-blackout'));
  f.loads[0].resolve();await flush();assert(f.classes.has('is-item-loading'));
  f.loads[1].resolve();await flush();assert(!f.classes.has('is-item-loading'));
});

test('the next lot keeps a results blackout until its artwork is ready',async()=>{
  const f=fixture();f.classes.add('is-result');f.context.prepare(f.templates[0]);
  f.classes.delete('is-result');assert(f.classes.has('is-item-blackout'));
  f.loads[0].resolve();await flush();assert(!f.classes.has('is-item-blackout'));
});

test('a no-round handoff transfers its blackout to the next lot until decode completes',async()=>{
  const f=fixture();f.classes.add('is-awaiting-lot');
  f.context.prepare(f.templates[1]);f.classes.delete('is-awaiting-lot');
  assert(f.classes.has('is-item-blackout'));
  f.loads[0].resolve();await flush();assert(!f.classes.has('is-item-blackout'));
});

test('lookahead effects load two at a time and stop scheduling after a round change',async()=>{
  const f=fixture();
  f.templates[1].content.querySelectorAll=selector=>selector==='img'
    ? ['effect-a.webp','effect-b.webp','effect-c.webp'].map(src=>({getAttribute:()=>src})) : [];
  f.context.prepare(f.templates[0]); f.loads[0].resolve(); await flush();
  f.loads[1].resolve(); await flush();
  assert.deepEqual(f.loads.slice(2).map(x=>x.source),['effect-a.webp','effect-b.webp']);
  assert(f.loads.slice(2).every(x=>x.priority==='low'));
  f.loads[2].resolve(); await flush(); assert.equal(f.loads.length,4);
  f.context.prepare(f.templates[2]);
  f.loads[3].resolve(); await flush();
  assert(!f.loads.some(x=>x.source==='effect-c.webp'));
  f.loads[4].resolve(); await flush();
  assert.equal(f.loads.length,5,'Final lot does not prefetch the opening lot again');
});

test('explicit or demo jump warms the server-selected next item',async()=>{
  const f=fixture();
  for(let i=0;i<f.templates.length;i++) f.templates[i].id='auction-lot-'+['first','second','orbs'][i];
  f.context.state.next_item_slug='orbs';
  f.context.prepare(f.templates[0]);f.loads[0].resolve();await flush();
  assert.equal(f.loads[1].source,'orbs.png');
});

test('queue changes wait for current decode and only warm the latest selection',async()=>{
  const f=fixture(),audio=[];
  for(let i=0;i<f.templates.length;i++)f.templates[i].id='auction-lot-'+['first','second','orbs'][i];
  f.context.window.auctionAudio={prepareLot:slug=>audio.push(slug)};
  f.context.prepare(f.templates[0]);
  f.context.state.effective_next_slug='second';f.context.lookahead(f.templates[0]);
  f.context.state.effective_next_slug='orbs';f.context.lookahead(f.templates[0]);
  await flush();
  assert.equal(f.loads.length,1);assert.deepEqual(audio,[]);
  f.loads[0].resolve();await flush();
  assert.deepEqual(f.loads.map(load=>load.source),['first.png','orbs.png']);
  assert(audio.length>0&&audio.every(slug=>slug==='orbs'));
});
