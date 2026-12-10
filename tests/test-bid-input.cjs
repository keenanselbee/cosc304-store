const {test}=require('node:test'),assert=require('node:assert/strict');
const {create}=require('../static/js/auction-bid-input.js');
function fixture(){
 let time=0,token='round-1',allowed=true,scheduled,offers=[];
 const input=create({now:()=>time,context:()=>token,submit:()=>{if(!allowed)return false;offers.push(time);return true;},
 schedule:fn=>{scheduled=fn;return fn;},cancel:id=>{if(scheduled===id)scheduled=null;}});
 return {input,offers,advance(t){time=t;const fn=scheduled;scheduled=null;fn?.();},setToken:t=>token=t,setAllowed:v=>allowed=v};
}
test('clicks and holding share one-second cadence with no queued or catch-up offers',()=>{
 const f=fixture();assert(f.input.attempt());assert(!f.input.attempt());f.advance(999);assert(!f.input.attempt());
 f.advance(1000);f.input.press();assert.deepEqual(f.offers,[0,1000]);f.advance(9000);assert.deepEqual(f.offers,[0,1000,9000]);
 f.input.stop();f.advance(10000);assert.equal(f.offers.length,3);
});
test('holding waits for leading/pending offers, then resumes only while still held',()=>{
 const f=fixture();f.input.press();f.setAllowed(false);f.advance(1000);f.advance(2000);assert.equal(f.offers.length,1);
 f.setAllowed(true);f.advance(2100);assert.deepEqual(f.offers,[0,2100]);f.input.stop();f.advance(4000);assert.equal(f.offers.length,2);
});
test('round, account, visibility and connection context changes cancel holding',()=>{
 for(const token of ['round-2',null,'other-account']){
 const f=fixture();f.input.press();f.setToken(token);f.advance(1500);assert.equal(f.offers.length,1);
 f.setToken('round-1');f.advance(3000);assert.equal(f.offers.length,1);
 }
});
const fs=require('node:fs'),vm=require('node:vm');
test('initial waiting state renders before a round or rejected price exists',()=>{
 const source=fs.readFileSync('static/js/auction-live.js','utf8'),button={dataset:{}};
 const scope={state:{phase:'waiting',round:null,settings:{opening:5},me:{eligible:true,balance:100}},stopped:false,
  rejectedMinimum:null,selectedOffer:null,pendingBid:null,bidInput:null,connected:true,failures:0,
  lastReceived:Date.now(),retryAt:0,bidNoticeUntil:0,$:()=>button,now:Date.now,message:()=>{},
  document:{querySelectorAll:()=>[]}};
 vm.createContext(scope);vm.runInContext(source.slice(source.indexOf('  function renderBid()'),source.indexOf('  async function sendBid()')),scope);
 scope.renderBid();assert.equal(button.disabled,true);assert.equal(button.textContent,'Bidding closed');
});
function sender(respond){
 const source=fs.readFileSync('static/js/auction-live.js','utf8'),calls=[];
 const pending={amount:50,payload:{action:'bid',amount:50,request_id:'original',generation:3,round_id:9}};
 const scope={pendingBid:pending,state:{generation:3,round:{id:9}},stopped:false,rejectedMinimum:null,
 config:{action_url:'bid'},acceptState:fresh=>scope.state=fresh,renderBid:()=>{},message:()=>{},
 selectedOffer:null,bidNotice:'',bidNoticeUntil:0,
 request:async(url,payload)=>{calls.push({...payload});return respond(calls.length);}};
 scope.bidInput={stop:()=>{scope.holdingStopped=true;}};
 vm.createContext(scope);vm.runInContext(source.slice(source.indexOf('  async function sendBid()'),source.indexOf('  async function poll()')),scope);
 return {scope,calls,send:()=>scope.sendBid()};
}
test('price rejection updates minimum without issuing another offer',async()=>{
 const f=sender(()=>{throw Object.assign(new Error('Price moved'),{definite:true,code:'too_low',minimum:60});});
 await f.send();await f.send();assert.equal(f.calls.length,1);assert.equal(f.scope.rejectedMinimum.amount,60);assert.equal(f.scope.pendingBid,null);
});
test('lost responses confirm the exact same bid, and one acceptance ends it',async()=>{
 const f=sender(n=>{if(n===1)throw new Error('Lost response');return {status:'accepted'};});
 await f.send();assert(f.scope.pendingBid.uncertain);assert(f.scope.holdingStopped);await f.send();await f.send();
 assert.equal(f.calls.length,2);assert.deepEqual(f.calls[0],f.calls[1]);assert.equal(f.scope.pendingBid,null);
});
test('one request stays in flight even with repeated sends',async()=>{
 let done;const f=sender(()=>new Promise(resolve=>done=resolve));const first=f.send();await f.send();
 assert.equal(f.calls.length,1);done({status:'accepted'});await first;
});
