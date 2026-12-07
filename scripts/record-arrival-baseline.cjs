// Create a reviewable reference from three independent solo measurements.
// A reference records observed behavior; it does not approve existing defects.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const crypto=require('node:crypto'),{execFileSync}=require('node:child_process');
const {summarize,distribution}=require('./compare-arrival-timing.cjs');
function fingerprint(){
 const files=execFileSync('git',['ls-files','-z','--cached','--others','--exclude-standard'],{encoding:'utf8'}).split('\0')
  .filter(name=>/^(gruk\/|static\/|views\/|app\.py$|Dockerfile$|requirements[^/]*$)|^[^/]*production[^/]*\.ya?ml$/.test(name)).sort();
 const hash=crypto.createHash('sha256');
 for(const file of files){hash.update(file+'\0');hash.update(fs.readFileSync(file));hash.update('\0');}
 return {sha256:hash.digest('hex'),files:files.length,scope:'Tracked/unignored gruk, static, views, app.py, Dockerfile, requirements and root production YAML; no private environment'};
}
module.exports={fingerprint};
if(require.main===module){
 const [output,...files]=process.argv.slice(2);
 assert(output&&files.length>=3,'Usage: node scripts/record-arrival-baseline.cjs NEW_OUTPUT.json SOLO_REPORT.json SOLO_REPORT.json SOLO_REPORT.json');
 assert(!fs.existsSync(output),'Create a new reference for review; never overwrite the accepted reference automatically');
 const reports=files.map(file=>JSON.parse(fs.readFileSync(file))),first=reports[0];
 assert.equal(new Set(reports.map(r=>r.startedUtc)).size,reports.length,'Independent samples required');
 for(const r of reports){
  assert(r.singleBaseline&&r.customers===1&&r.realBrowsers===1,'Only solo baseline reports may form the reference');
  assert.equal(r.image,first.image);assert.equal(r.pacing,first.pacing);assert.equal(r.sharedStaticCache.scope,first.sharedStaticCache.scope);
  assert.equal(r.observers[0].snapshot.characterIds.filter(id=>id.startsWith('customer:')).length,1,'Exactly one observed human visitor required');
  assert(r.observers[0].snapshot.journey.marks.sceneComplete,'Incomplete arrival cannot supply a timing reference');
 }
 const local=(r,method,url)=>r.diagnostics.originTimings.filter(t=>t.kind==='dynamic'&&t.method===method&&t.url===url);
 const reference={schema:1,recordedUtc:new Date().toISOString(),image:first.image,gitHead:execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim(),
  workingTree:'Uncommitted candidate; image digest identifies the tested runtime',runtimeFingerprint:fingerprint(),
  conditions:{browser:'Chrome, normal motion and audio, trusted clicks',browserVersion:reports.find(r=>r.browserVersion)?.browserVersion||null,
   network:'10 Mbps download / 5 Mbps upload / 80 ms latency per browser',cache:'Fresh browser context and empty coalescing local static proxy per trial; origin disk/SQL caches not flushed',
   visitors:'One human browser, ordinary NPCs, no synthetic customers or measured administrator requests',
   host:'Disposable production topology; four shared CPU cores, two web workers; not public CDN/tunnel or classroom Wi-Fi',
   choices:'Automated, with no human reading/decision delay',durationSeconds:60,settings:first.settings},
  stages:summarize(reports),
  localOrigin:{scope:'Proxy-to-local-origin request to response headers, including origin queue/SQL work and local transport; not pure application CPU time',
   signup:distribution(reports.map(r=>local(r,'POST','/auction/entry').at(-1)?.ttfb_ms)),
   shop:distribution(reports.map(r=>local(r,'GET','/').at(0)?.ttfb_ms)),
   room:distribution(reports.map(r=>local(r,'GET','/auction').at(0)?.ttfb_ms)),
   preflight:distribution(reports.map(r=>local(r,'HEAD','/auction').at(0)?.ttfb_ms))},
  samples:reports.map((r,i)=>({file:path.basename(files[i]),startedUtc:r.startedUtc,originalPassed:r.passed,
   firstAttemptAdmitted:r.uiEntry.firstAttemptAdmitted,visualReady:r.uiEntry.visualReady,deadlines:r.deadlineChecks,
   errors:r.errors,browserErrors:r.observers[0].errors,unexpectedRequests:r.observers[0].failed.filter(f=>!f.intentional&&!f.externalTelemetry),
   initialGaps:r.observers[0].snapshot.journey.visibleGaps.filter(g=>g.initial).map(g=>({key:g.key,durationMs:g.end===null?null:g.end-g.start}))})),
  interpretation:['Measured timing reference, not a passing capacity or full-demo certificate.',
   'Preserve legacy aggregate-target failures and every visual/request/admission failure.',
   'Added stage time is not automatically server time; authored stages, network, decoding and controls have distinct causes.',
   'Three samples provide a small observed range, not a p95 or performance guarantee.'],
  reviewTriggers:['Entry questions, speech, shutter, footsteps, fade, initial-round sequencing or room settings',
   'Authentication, hashing, SQL, rate limits, worker resources or dependencies',
   'Asset files, manifests, preload/decode priorities, caching or delivery topology',
   'Browser version, diagnostic code, pacing, cache conditions or observation definitions'],
  refresh:'Preserve this reference. Record three fresh solo samples with the intended image and matching conditions, review stage changes and failures, then explicitly replace the reference. Do not silently rebaseline a regression.'};
 fs.writeFileSync(output,JSON.stringify(reference,null,2)+'\n');
 console.log('Recorded '+output+'; raw failures remain in the reference.');
}
