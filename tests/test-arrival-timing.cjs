const {test}=require('node:test'),assert=require('node:assert/strict');
const {journey,summarize,compare}=require('../scripts/compare-arrival-timing.cjs');
function report({delay=0,incomplete=false}={}){
 const epochs={signupClick:1000,signupAccepted:1200+delay,roomPreflightStart:12000+delay,
  roomDocument:12200+delay,revealStarted:13200+delay,fadeComplete:15400+delay,sceneComplete:15400+delay};
 if(incomplete)delete epochs.sceneComplete;
 return {image:'candidate',startedUtc:new Date(0).toISOString(),customers:1,passed:false,errors:['retained failure'],
  uiEntry:{firstAttemptAdmitted:1,visualReady:!incomplete},observers:[{errors:[],snapshot:{journey:{marks:
   Object.fromEntries(Object.entries(epochs).map(([key,epoch])=>[key,{epoch}]))}}}]};
}
test('arrival stages partition the whole measured journey without double-counting',()=>{
 const r=report(),j=journey(r,r.observers[0]);
 assert.equal(Object.entries(j).filter(([key])=>key!=='total').reduce((sum,[,value])=>sum+value,0),j.total);
 assert.equal(j.welcome,10800);assert.equal(j.fade,2200);
});
test('added signup delay is isolated from unchanged authored animation; failures survive',()=>{
 const baseline={image:'candidate',stages:summarize([report()])},result=compare(baseline,report({delay:6000}));
 assert.equal(result.stages.signup.addedMs,6000);assert.equal(result.stages.total.addedMs,6000);
 assert.equal(result.stages.welcome.addedMs,0);assert.equal(result.originalPassed,false);
 assert.deepEqual(result.errors,['retained failure']);
});
test('incomplete arrival is missing evidence, never zero delay or a passing sample',()=>{
 const baseline={image:'candidate',stages:summarize([report()])},r=report({incomplete:true});r.image='different';
 const result=compare(baseline,r);
 assert.equal(result.imageMatches,false);assert.equal(result.stages.total.count,0);
 assert.equal(result.stages.total.addedMs,null);assert.equal(result.visualReady,false);
});
