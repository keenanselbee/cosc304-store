// Ordinary Loot traffic by default; the large cold burst is an explicit stress mode.
const path = require('node:path'), assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {performance} = require('node:perf_hooks');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

exports.prepare = async function(host, people, fixture, file, run, mode='normal') {
  assert(['normal','stress'].includes(mode));
  const stress=mode==='stress', galleryCount=stress?35:Math.min(3,people.length);
  assert(!stress||people.length >= 36, 'Stress load needs 35 gallery customers plus one noisy customer');
  const root = path.dirname(file), awards = [];
  for (const slug of ['thundergrumble', 'affectionate-cube', 'holy-grail', 'wabbajack']) {
    const response = await host.action('grant_item', {slug});
    assert.equal(response.status, 200);
    awards.push(response.json.award.award_id);
  }
  const selected = people.slice(0, galleryCount+(stress?1:0));
  const browserWinner=people.some(person=>person.browser);
  const customers = selected.map(person => Number(person.state.me.id.split(':')[1]));
  const owned = JSON.parse(execFileSync('docker', ['compose', '-p', fixture.project, '--profile', 'auction',
    '--env-file', path.join(root, '.env.production'), '-f', 'compose.production.yaml', '-f', path.join(root, 'override.json'),
    'run', '--rm', '--no-deps', '-T', '-e', 'GRUK_REHEARSAL_ID=' + fixture.project,
    '-v', path.resolve('scripts/seed-auction-gallery.py') + ':/checks/gallery.py:ro', 'setup', 'python', '/checks/gallery.py'],
    {input: JSON.stringify({run, customers, awards}), encoding: 'utf8', stdio: ['pipe', 'pipe', 'pipe']}));
  const evidence = {mode,gallery_customers:galleryCount,noisy_customers:stress?1:0,seeded_awards:selected.length*4,
    requests: {}, bytes: 0, ready_previews: [], ready_pngs: [], winner_previews:[],unexpected: []};
  const previews = new Set(), pngs = new Set();
  const readyTimes = {preview: [], png: []};
  const firstReady = {preview: new Map(), png: new Map()};
  async function request(person, award, suffix, began=performance.now(), attempt=1) {
    const response = await person.request('/auction/live/awards/' + award + suffix, undefined, false, undefined, true);
    const noisy = stress && person === selected[35];
    const key = (noisy ? 'noisy' : 'normal') + suffix + ':' + response.status;
    evidence.requests[key] = (evidence.requests[key] || 0) + 1;
    evidence.bytes += response.bytes || 0;
    if (response.status === 200) {
      (suffix === '/deed.png' ? pngs : previews).add(award);
      if (!noisy) readyTimes[suffix === '/deed.png' ? 'png' : 'preview'].push(response.ms);
      const kind = suffix === '/deed.png' ? 'png' : 'preview';
      if (!noisy && !firstReady[kind].has(award)) firstReady[kind].set(award, performance.now()-began);
      assert(response.bytes > 0);
    } else if (!(noisy && response.status === 429 || response.status === 503 && response.json?.code === 'deed_busy')) {
      evidence.unexpected.push({status: response.status, code: response.json?.code});
    }
    if (!noisy && response.status === 503 && response.json?.code === 'deed_busy') {
      if (attempt < 6) {
        await sleep(Math.max(250, Number(response.retryAfter || 2)*1000) + Math.random()*300);
        return request(person, award, suffix, began, attempt+1);
      }
      evidence.unexpected.push({status:503,code:'preview_attempts_exhausted',suffix});
    }
    return response;
  }
  return {evidence, async run(end) {
    const winnerChecks=(async()=>{
      if(stress||browserWinner)return; // Never prewarm the real winner's image via HTTP.
      const seen=new Set();
      while(performance.now()<end){
        for(const person of people){
          const result=person.state?.result;
          if(!result?.award_id||result.winner_id!==person.state.me.id||seen.has(result.award_id))continue;
          seen.add(result.award_id);
          const began=performance.now();
          const response=await request(person,result.award_id,'/deed.webp');
          evidence.winner_previews.push({award:result.award_id,status:response.status,ready_ms:performance.now()-began});
        }
        await sleep(250);
      }
    })();
    await Promise.all([winnerChecks,...selected.map(async (person, index) => {
      const ids = owned[String(customers[index])];
      let cycle = 0;
      if(!stress)await sleep(index*15000);
      while (performance.now() < end - 4000) {
        if (stress && index === 35) {
          // One deliberate noisy downloader; 429 is expected only for this lane.
          await Promise.all(Array.from({length: 2}, () => request(person, ids[0], '/deed.png')));
          await sleep(1000);
          continue;
        }
        const gallery = await person.request('/listorder');
        const opened = performance.now();
        if (gallery.status !== 200) evidence.unexpected.push({route: 'gallery', status: gallery.status});
        // Match the real gallery's two-image loader, leaving client sockets for
        // state/presence rather than manufacturing a four-image client queue.
        for (let offset = 0; offset < ids.length; offset += 2)
          await Promise.all(ids.slice(offset, offset + 2).map(id => request(person, id, '/deed.webp', opened)));
        if (cycle % 2 === 0) await Promise.all(Array.from({length:stress?2:1},()=>request(person, ids[0], '/deed.png')));
        cycle++;
        // Preview retries have their own bounded allowance. Full-size exports
        // retain twelve attempts per browser/minute, including duplicates.
        // Reopen 45 seconds after opening, so a one-minute check includes warm
        // previews even when the first cold downloads take most of 15 seconds.
        await sleep(Math.max(0, Math.min(opened + 45000, end) - performance.now()));
      }
    })]);
    evidence.ready_previews = [...previews];
    evidence.ready_pngs = [...pngs];
    const summarize = times => {
      times.sort((a,b) => a-b);
      return {count: times.length, p95: times[Math.ceil(times.length*.95)-1] ?? null, max: times.at(-1) ?? null};
    };
    evidence.ready_response_ms = Object.fromEntries(Object.entries(readyTimes).map(([variant, times]) => {
      return [variant, summarize(times)];
    }));
    evidence.first_ready_ms = Object.fromEntries(Object.entries(firstReady).map(([variant, times]) => [variant,summarize([...times.values()])]));
    // The deliberately noisy lane may spend its entire minute's export allowance
    // on preparation replies. Its expected 429s must not fail ordinary delivery.
    const galleryReady=customers.slice(0,galleryCount).every(customer=>owned[String(customer)].every(id=>previews.has(id))
      && pngs.has(owned[String(customer)][0]));
    evidence.passed = evidence.unexpected.length === 0 && galleryReady
      && (stress || browserWinner || evidence.winner_previews.length>0 && evidence.winner_previews.every(row=>row.status===200))
      && evidence.ready_response_ms.preview.p95 < 1000 && evidence.first_ready_ms.preview.p95 < 10000
      && evidence.first_ready_ms.png.p95 < 15000;
  }};
};
