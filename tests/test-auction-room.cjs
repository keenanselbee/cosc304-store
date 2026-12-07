const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('static/js/auction-room.js','utf8');
const flush=()=>new Promise(resolve=>setImmediate(resolve));
function room(live=true){
 const classes=new Set(['is-loading']),timers=new Map(),audience=[];let decoded,rejected,sequence=0,reveals=0;
 const image={addEventListener(){},decode:()=>new Promise((resolve,reject)=>{decoded=resolve;rejected=reject;})};
 const error={hidden:true,textContent:''};
 const node={dataset:{live:String(live)},classList:{contains:n=>classes.has(n),remove:n=>classes.delete(n),
  add(n){classes.add(n);if(n==='is-ready')reveals++;},toggle(n,on){on?classes.add(n):classes.delete(n);}},
  querySelectorAll:s=>s==='.audience-character-art'?audience:[image],querySelector:s=>s==='.room-load-error'?error:image,addEventListener(){},dispatchEvent(){}};
 const window={};
 vm.runInNewContext(source,{window,document:{querySelector:()=>node,hidden:false,addEventListener(){}},
  matchMedia:()=>({matches:false,addEventListener(){}}),Promise,Array,CustomEvent:class{},
  setTimeout(fn){timers.set(++sequence,fn);return sequence;},clearTimeout:id=>timers.delete(id)});
 return {classes,timers,window,error,audience,decode:()=>decoded(),reject:()=>rejected(Error('missing')),get reveals(){return reveals;}};
}
test('base images and timeout cannot reveal a live room before authoritative artwork',async()=>{
 const f=room();f.decode();await flush();assert.equal(f.reveals,0);
 f.window.auctionRoom.lotReady();assert.equal(f.reveals,1);
 f.window.auctionRoom.lotReady();assert.equal(f.reveals,1);
 const slow=room();[...slow.timers.values()][0]();assert.equal(slow.reveals,0);
 slow.window.auctionRoom.lotReady();assert.equal(slow.reveals,0);
 assert.equal(slow.error.hidden,false);slow.decode();await flush();assert.equal(slow.reveals,1);assert.equal(slow.error.hidden,true);
});
test('joining results waits for the next lot, and later holds do not restart entry',async()=>{
 const f=room();f.classes.add('is-result');f.decode();await flush();f.window.auctionRoom.lotReady();
 assert.equal(f.reveals,0);f.window.auctionRoom.holdLot();f.classes.delete('is-result');
 f.window.auctionRoom.phaseChanged();assert.equal(f.reveals,0);
 f.window.auctionRoom.lotReady();assert.equal(f.reveals,1);
 f.window.auctionRoom.holdLot();f.window.auctionRoom.lotReady();assert.equal(f.reveals,1);
});
test('first visitor waits for the opening item; a paused room can reveal empty',async()=>{
 const f=room();f.window.auctionRoom.waitForInitialLot(true);f.decode();await flush();
 f.window.auctionRoom.lotReady();assert.equal(f.reveals,0,'An empty waiting snapshot is not the opening item');
 f.window.auctionRoom.holdLot();f.window.auctionRoom.waitForInitialLot(false);
 assert.equal(f.reveals,0,'Knowing the item still requires its decode');
 f.window.auctionRoom.lotReady();assert.equal(f.reveals,1);
 f.window.auctionRoom.waitForInitialLot(true);assert.equal(f.reveals,1,'Later waiting must not restart entry');
 const paused=room();paused.window.auctionRoom.waitForInitialLot(true);paused.decode();await flush();
 paused.window.auctionRoom.lotReady();paused.window.auctionRoom.waitForInitialLot(false);assert.equal(paused.reveals,1);
});
test('the non-live showcase still reveals without a state request',async()=>{
 const f=room(false);f.decode();await flush();assert.equal(f.reveals,1);
});

test('initial crowd decoding gates reveal; subsequent arrivals do not restart it',async()=>{
 const f=room();let ready;
 const image={decode:()=>new Promise(resolve=>{ready=resolve;})};f.audience.push(image);
 f.decode();await flush();f.window.auctionRoom.lotReady();assert.equal(f.reveals,0);assert.equal(image.fetchPriority,'high');
 ready();await flush();assert.equal(f.reveals,1);
 f.audience.push({decode(){throw Error('Later arrivals must not hold an already revealed room');}});
 f.window.auctionRoom.lotReady();assert.equal(f.reveals,1);
});

test('failed background retains a useful error instead of exposing a partial scene',async()=>{
 const f=room();f.reject();await flush();f.window.auctionRoom.lotReady();
 [...f.timers.values()][0]();assert.equal(f.reveals,0);assert.equal(f.error.hidden,false);
 assert.match(f.error.textContent,/could not load/);
});
