// Optional evidence comparison. Never changes a trial's pass/fail result.
const fs=require('node:fs');
const stages={shopAndChoices:'Shop and automated choices',signup:'Signup, including any retries',
 welcome:'Welcome, shutter and footsteps',navigation:'Preflight and room navigation',
 preparation:'Room state and artwork preparation',fade:'Room fade',lateReadiness:'Readiness after fade',total:'Complete journey'};
function journey(report,observer){
 const marks=observer.snapshot?.journey?.marks||{},start=Date.parse(report.startedUtc);
 const at=name=>marks[name]?.epoch;
 const delta=(end,begin)=>Number.isFinite(end)&&Number.isFinite(begin)?end-begin:null;
 return {shopAndChoices:delta(at('signupClick'),start),signup:delta(at('signupAccepted'),at('signupClick')),
  welcome:delta(at('roomPreflightStart'),at('signupAccepted')),navigation:delta(at('roomDocument'),at('roomPreflightStart')),
  preparation:delta(at('revealStarted'),at('roomDocument')),fade:delta(at('fadeComplete'),at('revealStarted')),
  lateReadiness:delta(at('sceneComplete'),at('fadeComplete')),total:delta(at('sceneComplete'),start)};
}
function distribution(values){
 const sorted=values.filter(Number.isFinite).sort((a,b)=>a-b),n=sorted.length;
 return {count:n,minMs:n?sorted[0]:null,medianMs:n?(sorted[Math.floor((n-1)/2)]+sorted[Math.ceil((n-1)/2)])/2:null,maxMs:n?sorted[n-1]:null};
}
function summarize(reports){
 const journeys=reports.flatMap(report=>report.observers.map(observer=>journey(report,observer)));
 return Object.fromEntries(Object.keys(stages).map(key=>[key,distribution(journeys.map(j=>j[key]))]));
}
function compare(reference,report){
 const observed=summarize([report]);
 return {customers:report.customers,imageMatches:reference.image===report.image,originalPassed:report.passed,
  firstAttemptAdmitted:report.uiEntry?.firstAttemptAdmitted,visualReady:report.uiEntry?.visualReady,
  errors:[...report.errors,...report.observers.flatMap(o=>o.errors)],
  stages:Object.fromEntries(Object.keys(stages).map(key=>[key,{...observed[key],baselineMedianMs:reference.stages[key].medianMs,
   addedMs:observed[key].medianMs===null?null:observed[key].medianMs-reference.stages[key].medianMs}]))};
}
module.exports={stages,journey,distribution,summarize,compare};
if(require.main===module){
 const [referenceFile,...files]=process.argv.slice(2);
 if(!referenceFile||!files.length)throw Error('Usage: node scripts/compare-arrival-timing.cjs BASELINE.json REPORT.json [...]');
 const reference=JSON.parse(fs.readFileSync(referenceFile));
 const comparisons=files.map(file=>({file,...compare(reference,JSON.parse(fs.readFileSync(file)))}));
 const current=require('./record-arrival-baseline.cjs').fingerprint();
 console.log(JSON.stringify({scope:'Stage deltas are additional observed time, not proof of server CPU/SQL time. Preserve raw failures; compare matching image, browser, pacing and cache conditions.',
  runtimeMatchesReference:reference.runtimeFingerprint?.sha256===current.sha256,
  reviewRequired:reference.runtimeFingerprint?.sha256!==current.sha256,comparisons},null,2));
}
