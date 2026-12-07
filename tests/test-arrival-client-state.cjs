const {test}=require('node:test');
const assert=require('node:assert/strict');
const {acceptClientState,expireClientVisit,periodicClient,notePresenceState}=require('../scripts/arrival-client-state.cjs');
const state=(generation=1,revision=1)=>({generation,revision,event_id:3,me:{id:'customer:1'}});
const client=()=>({state:state(),visit:{event_id:3,finale_id:null}});

test('prepared-account heartbeats cannot suppress a fresh document first poll',()=>{
  const c=client();
  notePresenceState(c,true,500,false);
  assert.equal(c.lastPresenceStateAt,undefined);
  notePresenceState(c,true,1000,true);
  assert.equal(c.lastPresenceStateAt,1000);
  c.pollFailed=true;
  notePresenceState(c,false,1200,true);
  assert.equal(c.lastPresenceStateAt,1000);
  assert.equal(c.pollFailed,true,'Rejected snapshots cannot mark recovery');
  notePresenceState(c,true,1300,true);
  assert.equal(c.lastPresenceStateAt,1300);
  assert.equal(c.pollFailed,false);
});

test('late presence cannot undo a newer state or change account identity',()=>{
  const c=client();
  acceptClientState(c,state(2,10),100);
  assert.equal(acceptClientState(c,state(1,99),110),false);
  assert.equal(acceptClientState(c,state(2,9),120),false);
  assert.equal(c.state.revision,10);
  assert.throws(()=>acceptClientState(c,{...state(2,11),me:{id:'customer:2'}},130),/identity changed/);
});

test('reset recovery retains response evidence and ends only the old document visit',()=>{
  const c=client();
  c.resetResponses=[{generation:1,at_ms:10,reason:'409:stale_generation'}];
  acceptClientState(c,state(1,2),20);
  assert.equal(c.resetResponses[0].recovered_ms,undefined);
  assert.equal(acceptClientState(c,{...state(2),completed_finale:{cue_id:'finale:1'}},40),false);
  assert.equal(c.expired,true);
  assert.equal(c.resetResponses[0].recovery_ms,30);
  assert.equal(c.resetResponses[0].reason,'409:stale_generation');
  assert.equal(acceptClientState(c,state(2,2),50),false);
  const returned=client();returned.visit.finale_id='finale:1';
  assert.equal(acceptClientState(returned,{...state(2),completed_finale:{cue_id:'finale:1'}},60),true);
});

test('sleeping presence loop sends no request after finale expiry or measurement end',async()=>{
  for(const expire of [true,false]){
    const c=client();let now=0,calls=0;
    await periodicClient({client:c,period:5000,delay:100,end:50,now:()=>now,
      sleep:async ms=>{now+=ms;if(expire)c.expired=true;},invoke:async()=>calls++});
    assert.equal(calls,0);
  }
});

test('sold Prism leaves at the browser finale clock without needing a reset response',()=>{
  const c=client();
  const result={item:{slug:'astral-prism'},outcome:'sold',finale_ends_at:1500};
  acceptClientState(c,{...state(),server_time:1000,result},100);
  assert.equal(expireClientVisit(c,599),false);
  assert.equal(expireClientVisit(c,600),true);
  assert.equal(c.exitReason,'sold-prism-clock');
  for(const changed of [{outcome:'unsold'},{item:{slug:'necronomicon'}},{finale_ends_at:null}]){
    const other=client();acceptClientState(other,{...state(),server_time:1000,result:{...result,...changed}},100);
    assert.equal(expireClientVisit(other,700),false);
  }
  const reset=client();acceptClientState(reset,{...state(),server_time:1000,result},100);
  acceptClientState(reset,{...state(2),server_time:1300},400);
  assert.equal(expireClientVisit(reset,700),false,'Manual reset cancels the old finale');
});
