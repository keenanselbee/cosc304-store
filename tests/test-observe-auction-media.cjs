const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const observe=require('../scripts/observe-auction-media.cjs');

function fixture() {
  let sample,clock=0;
  const classes=new Set(['is-ready','is-dialogue-ready']);
  const node=extra=>({hidden:false,opacity:'1',visibility:'visible',getBoundingClientRect:()=>({width:100}),...extra});
  class Image {
    constructor(){this.src='https://gruk.bid/static/item.webp';this.complete=false;this.naturalWidth=0;}
    getAttribute(){return this.src;}
    decode(){return Promise.resolve();}
  }
  const image=new Image(),scene=node(),stage=node({display:'contents',getBoundingClientRect:()=>({width:0})});
  const makeItem=()=>node({dataset:{itemSlug:'devil-fruit'},querySelectorAll:()=>[image]});
  let item=makeItem();
  stage.querySelector=()=>item;
  const room=node({classList:{contains:name=>classes.has(name)},querySelector:()=>scene});
  const document={addEventListener(){},querySelectorAll:()=>[],querySelector:selector=>({
    '#auction-room':room,'#auction-stage':stage,'#auction-stage .auction-item':item,
  })[selector]||null};
  const window={fetch(){},addEventListener(){}};
  vm.runInNewContext(`(${observe.toString()})();`,{window,document,HTMLImageElement:Image,URL,WeakMap,Set,
    sessionStorage:{getItem:()=>null},location:{href:'https://gruk.bid/auction'},
    performance:{now:()=>clock},getComputedStyle:value=>value,
    requestAnimationFrame:fn=>{sample=fn;}});
  return {image,stage,scene,classes,evidence:window.arrivalReadiness,
    frame(){clock+=16;sample();},replace(){item=makeItem();}};
}

test('a stale dialogue-ready flag cannot report hidden new artwork as a miss',async()=>{
  const f=fixture();f.classes.add('is-item-loading');f.stage.visibility='hidden';
  f.frame();assert.equal(f.evidence.items.length,0);
  f.image.complete=true;f.image.naturalWidth=100;await f.image.decode();
  f.classes.delete('is-item-loading');f.stage.visibility='visible';f.frame();
  assert.equal(f.evidence.items.length,1);assert.equal(f.evidence.items[0].ready,true);
});

test('a real visible miss stays failed and records the later decode time',async()=>{
  const f=fixture();f.frame();const entry=f.evidence.items[0];
  assert.equal(entry.ready,false);assert.equal(entry.readyAt,null);
  f.frame();f.image.complete=true;f.image.naturalWidth=100;await f.image.decode();f.frame();
  assert.equal(entry.ready,false);assert.equal(entry.lateReadyMs,32);
});

test('blackout is not a reveal and a repeated lot gets a fresh sample',async()=>{
  const f=fixture();f.scene.opacity='0';f.frame();assert.equal(f.evidence.items.length,0);
  f.scene.opacity='1';f.classes.add('is-item-blackout');f.frame();assert.equal(f.evidence.items.length,0);
  f.classes.delete('is-item-blackout');f.frame();f.replace();f.frame();
  assert.equal(f.evidence.items.length,2);
});

test('a bounded artwork placeholder is recorded even when late artwork later succeeds',async()=>{
  const f=fixture();f.classes.add('is-item-unavailable');f.stage.visibility='hidden';
  f.frame();f.frame();assert.equal(f.evidence.artFallbacks.length,1);assert.equal(f.evidence.items.length,0);
  f.image.complete=true;f.image.naturalWidth=100;await f.image.decode();
  f.classes.delete('is-item-unavailable');f.stage.visibility='visible';f.frame();
  assert.equal(f.evidence.items[0].ready,true);assert.equal(f.evidence.artFallbacks.length,1);
});

test('only room aborts at a proven finale exit are intentional',()=>{
  const observer={finaleNavigation_ms:5000,snapshot:{readiness:{finale:{spritesDecoded:true},departure:{finale:true}}}};
  const failure={url:'/auction/live/state',at_ms:4950,aborted:'net::ERR_ABORTED'};
  assert(observe.expectedFinaleAbort(failure,observer));
  assert(!observe.expectedFinaleAbort({...failure,at_ms:2000},observer));
  assert(!observe.expectedFinaleAbort({...failure,aborted:'net::ERR_TIMED_OUT'},observer));
  assert(!observe.expectedFinaleAbort({...failure,url:'/customer'},observer));
  assert(!observe.expectedFinaleAbort(failure,{...observer,snapshot:{readiness:{finale:{}}}}));
  assert(!observe.expectedFinaleAbort(failure,{...observer,finaleNavigation_ms:undefined}));
});

test('shop media cancellation requires documented departure, owned entry and matching request origin',()=>{
  const observer={shopEntry:{actor:'customer:1',origin:'https://localhost:5443'},roomActor:'customer:1',auctionNavigation_ms:5000,
    auctionNavigationUtcMs:10000,snapshot:{readiness:{shopDeparture:{path:'/',at:9990}}}};
  const failure={url:'/static/images/products/lantern.webp',origin:'https://localhost:5443',documentPath:'/',at_ms:4950,aborted:'net::ERR_ABORTED'};
  assert(observe.expectedShopAbort(failure,observer));
  for(const change of [{at_ms:2000},{aborted:'net::ERR_TIMED_OUT'},{documentPath:'/auction'},
    {url:'/static/images/auction/room.webp'},{origin:'https://unrelated.example'},{url:'/auction/entry'}]){
    assert(!observe.expectedShopAbort({...failure,...change},observer));
  }
  assert(!observe.expectedShopAbort(failure,{...observer,shopEntry:null}));
  assert(!observe.expectedShopAbort(failure,{...observer,roomActor:'customer:2'}));
  assert(!observe.expectedShopAbort(failure,{...observer,snapshot:{readiness:{}}}));
});
