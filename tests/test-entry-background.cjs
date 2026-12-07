const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('static/js/auction-entry.js','utf8');
const helper=source.slice(source.indexOf('  let backgroundWarmup'),source.indexOf('  const transition ='));
test('accepted-entry background warmup is bounded, public and low priority',()=>{
 const images=[],nav={dataset:{auctionBackground:'/static/images/auction/backgrounds/auction-room.webp'}};
 const Image=class {constructor(){images.push(this);}decode(){return Promise.resolve();}};
 const context=vm.createContext({nav,Image});vm.runInContext(helper+';prepareRoomBackground();prepareRoomBackground();',context);
 assert.equal(images.length,1);assert.equal(images[0].fetchPriority,'low');assert.equal(images[0].src,nav.dataset.auctionBackground);
});

test('navigation preflight checks access with HEAD and rejects errors or redirects',async()=>{
 const helper=source.slice(source.indexOf('  async function navigateToAuction()'),source.indexOf('  async function enterAuction()'));
 for(const reply of [{ok:true,redirected:false},{ok:false,redirected:false},{ok:true,redirected:true}]){
  const visits=[],requests=[],error={hidden:true},caption={textContent:'',focus(){}};
  const context=vm.createContext({AbortController,nav:{dataset:{auctionUrl:'/auction'}},transitionError:error,
   document:{querySelector:()=>caption},window:{location:{assign:url=>visits.push(url)}},
   fetch:async(url,options)=>{requests.push({url,...options});return reply;},setTimeout:()=>1,clearTimeout(){},stopAudio(){}});
  await vm.runInContext('let navigating=false,transitionId=0;'+helper+';navigateToAuction();',context);
  assert.equal(requests[0].method,'HEAD');assert.equal(requests[0].cache,'no-store');
  assert.equal(visits.length,reply.ok&&!reply.redirected?1:0);assert.equal(error.hidden,reply.ok&&!reply.redirected);
 }
});
