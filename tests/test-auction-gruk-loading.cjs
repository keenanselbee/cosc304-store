const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
function fixture() {
  const requests = [], elements = [], events = new Map();
  class Element {
    style = {setProperty(){}}; dataset = {}; classList = {add(){},remove(){}};
    append() {} after() {} replaceChildren(...children) { this.children = children; }
    getAnimations() { return []; }
    getBoundingClientRect() { return {height: 941}; }
    animate() { return {cancel(){}}; }
  }
  class Image extends Element {
    decode() { return new Promise((resolve,reject) => requests.push({image:this,resolve,reject})); }
  }
  const scene = new Element(); scene.querySelector = () => new Element();
  const room = {dataset:{live:'true'},classList:{contains:()=>false},addEventListener:(name,fn)=>events.set(name,fn),
    querySelector:selector=>selector==='.room-scene'?scene:null, dispatchEvent(){}};
  const window = {};
  vm.runInNewContext(fs.readFileSync('static/js/auction-gruk.js','utf8'), {
    window, Image, document:{hidden:false,timeline:{currentTime:0},querySelector:()=>room,addEventListener(){},
      createElement(){const element=new Element();elements.push(element);return element;}},
    matchMedia:()=>({matches:true,addEventListener(){}}),
    CustomEvent:class {}, setTimeout:()=>1, clearTimeout(){},
  });
  return {api:window.auctionGruk, requests, elements, reveal:()=>events.get('auction-room-ready')(),flush:()=>new Promise(setImmediate)};
}
test('only two entrance poses gate readiness; background poses wait for reveal then load in pairs', async () => {
  const f=fixture();
  assert.equal(f.requests.length,2);
  assert(f.requests.every(r=>r.image.fetchPriority==='high'));
  assert(f.requests.some(r=>r.image.src.endsWith('/waiting-a.webp')));
  assert(f.requests.some(r=>r.image.src.endsWith('/presenting-a-broad.webp')));
  let ready=false; f.api.ready.then(()=>ready=true);
  f.requests[0].resolve(); await f.flush(); assert(!ready);
  f.requests[1].resolve(); await f.flush(); assert(ready);
  assert.equal(f.requests.length,2,'Optional poses must not compete with initial scenery or the lot');
  f.reveal();await f.flush();
  assert.equal(f.requests.length,4);
  assert(f.requests.slice(2).every(r=>r.image.fetchPriority==='low'));
  f.requests[2].resolve(); await f.flush(); assert.equal(f.requests.length,4);
  f.requests[3].resolve(); await f.flush(); assert.equal(f.requests.length,6);
});
test('failed entrance pose falls back; late poses never replay an obsolete action', async () => {
  const f=fixture();
  f.requests[0].resolve(); f.requests[1].reject(Error('offline')); await f.flush();
  f.api.play('hide');
  const duck=f.requests.find(r=>r.image.src.endsWith('/duck-a.webp'));
  assert(duck); assert.equal(duck.image.fetchPriority,'high');
  f.api.play('waiting');
  duck.resolve(); await f.flush();
  const motion=f.elements.find(el=>el.className==='gruk-motion');
  assert.equal(motion.dataset.pose,'waiting-a');
});
