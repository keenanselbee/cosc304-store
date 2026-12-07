// Used by the disposable SQL browser check while the host has paused the room.
const assert = require('node:assert/strict');
module.exports = async function checkAudience(page, state) {
  await page.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-ready'));
  for (const count of [25, 50, 75, 100]) {
    await page.locator(`[data-audience-preview="${count}"]`).evaluate(button => button.click());
    await page.waitForFunction(() => {
      const figures=[...document.querySelectorAll('.audience-person')];
      return figures.length===window.auctionAudience.members().length &&
        figures.every(figure=>figure.classList.contains('has-character-art'));
    });
    assert.equal(await page.evaluate(() => window.auctionAudience.members().length), count);
    const seated = await page.evaluate(()=>window.auctionAudience.members().map(person=>person.seat));
    assert(seated.every(id=>{
      const [row,side,column]=id.split('-');
      return Number(row)>2 || (side==='left'?Number(column)<=5:Number(column)>5) || ['1-left-6','1-right-5'].includes(id);
    }), 'The first 100 figures must leave stage-centre overflow empty');
    const distribution = await page.evaluate(() => window.auctionAudience.members().map(p => Number(p.seat.split('-')[0])));
    assert(new Set(distribution).size >= 7, 'Arrivals must span depth rather than filling rear rows first');
    await page.screenshot({path:`tmp/audience-staggered-${count}.png`});
  }
  await page.waitForFunction(() => {
    const figures=[...document.querySelectorAll('.audience-person')];
    return figures.length===window.auctionAudience.members().length &&
      figures.every(person => person.querySelector('img')?.naturalWidth > 0);
  });
  assert(await page.locator('.room-background').evaluate(img => img.currentSrc.endsWith('/auction-room.webp') && img.naturalWidth === 1672));
  await page.evaluate(() => {
    const labels = [...document.querySelectorAll('.audience-name')];
    const animations = document.getAnimations().filter(a => a.id === 'audience-idle');
    window.audienceCheck = {labels, animations, created: 0};
    window.audienceCheck.observer = new MutationObserver(records => {
      for (const record of records) window.audienceCheck.created += record.addedNodes.length;
    });
    window.audienceCheck.observer.observe(document.querySelector('.audience-labels'), {childList: true, subtree: true});
  });
  for (let i = 0; i < 2; i++) await page.waitForResponse(r => r.url().endsWith('/auction/live/state') && r.ok());
  const unchanged = await page.evaluate(() => {
    const saved = window.audienceCheck;
    saved.observer.disconnect();
    return {created: saved.created, labels: saved.labels.length, animations: saved.animations.length,
      sameLabels: saved.labels.every(el => el.isConnected),
      sameAnimations: saved.animations.every(a => document.getAnimations().includes(a))};
  });
  assert(unchanged.labels > 0 && unchanged.animations >= 100);
  assert.equal(unchanged.created, 0, 'Unchanged SQL polls must not reconstruct names');
  assert(unchanged.sameLabels && unchanged.sameAnimations, 'Unchanged crowd retains DOM and running animations');

  // Hold state delivery briefly while exercising browser presentation changes.
  // The server remains untouched; normal polling resumes in finally.
  let release;
  const held = new Promise(resolve => { release = resolve; });
  const pendingRoutes = [];
  const hold = route => {
    const pending = held.then(() => route.continue());
    pendingRoutes.push(pending);
    return pending;
  };
  const stateRoutes=['**/auction/live/state','**/auction/live/presence'];
  for(const pattern of stateRoutes)await page.route(pattern, hold);
  try {
    await require('./check-audience-presence-browser.cjs')(page, state);
    await page.evaluate(async state => {
      const settle = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      const crowd = window.auctionAudience;
      // This fixture supplies renderer results directly. The live clock still
      // owns a real waiting-state snapshot and would erase a synthetic curse.
      // Exercise the real clock update explicitly at the boundary below.
      const updateCurse = crowd.updateCurse;
      window.restoreAudienceClock = () => {crowd.updateCurse = updateCurse;};
      crowd.updateCurse = () => {};
      const visibleNpcs = state.roster.filter(p => p.present && p.kind === 'npc' &&
        document.querySelector(`.audience-name[data-person="${p.id}"]`));
      const npc = visibleNpcs[0];
      const others = state.roster.filter(p => p.id !== npc.id);
      const changed = {...npc, name: 'Renamed bidder', latest_bid: 75};
      const renamedRoster = state.roster.map(person => person.id === npc.id ? changed : person);
      const update = (roster, result = null) => crowd.update(roster, npc.id, state.me.id,
        result ? {settled_at: Date.now() - 300, ...result} : null,
        result ? Date.now() + 5000 : null, Date.now(), state.appearance_seed || '');
      const second = visibleNpcs[1];
      crowd.bounce(npc.id); crowd.bounce(second.id);
      await new Promise(resolve => setTimeout(resolve, 800));
      for (const id of [npc.id, second.id]) {
        if (!document.querySelector(`.audience-person[data-person="${id}"]`).getAnimations().some(a => a.id === 'audience-idle'))
          throw Error('Interrupted/completed bid bounce did not restore idle motion');
      }
      update(renamedRoster); await settle();
      let name = document.querySelector(`.audience-name[data-person="${npc.id}"]`);
      if (!name?.textContent.includes('Renamed bidder · 75') || !name.classList.contains('is-selected'))
        throw Error('Changed bid/name not rendered: ' + JSON.stringify({id:npc.id,text:name?.textContent,classes:name?.className,member:crowd.members().find(p=>p.id===npc.id)}));
      update(renamedRoster, {outcome: 'sold', winner_id: npc.id, cue_id: 'browser-check', round_id: 'browser-check', bidder_ids: [npc.id]});
      await settle();
      name = document.querySelector(`.audience-name[data-person="${npc.id}"]`);
      if (!name?.querySelector('.audience-reaction--crown')) throw Error('Winner reaction missing');
      const curse = {outcome:'sold',winner_id:npc.id,cue_id:'prism-curse',item:{slug:'astral-prism'},spell:{origin_id:npc.id,break_at:0}};
      const settledAt=Date.now(), timedCurse={...curse,settled_at:settledAt};
      update(renamedRoster, {...curse, settled_at: Date.now() + 1000});
      await settle();
      if (document.querySelector('.audience-reaction--curse')) throw Error('Curse appeared before its settlement cue');
      updateCurse(timedCurse,settledAt+249);await settle();
      if (document.querySelector('.audience-reaction--curse')) throw Error('Curse appeared before 250 ms');
      updateCurse(timedCurse,settledAt+250);await settle();
      if (!document.querySelector(`.audience-name[data-person="${npc.id}"] .audience-reaction--curse`)) throw Error('Curse missing at 250 ms');
      update(renamedRoster, curse);
      await settle();
      name = document.querySelector(`.audience-name[data-person="${npc.id}"]`);
      if (!name?.querySelector('.audience-reaction--curse') || name.querySelector('.audience-reaction--crown')) throw Error('Prism winner must have only a curse rune');
      if (!document.querySelector(`.audience-person[data-person="${npc.id}"].is-cursed`)) throw Error('Scarlet caster missing');
      update(renamedRoster, {outcome:'sold',winner_id:npc.id,cue_id:'host-possessed',item:{slug:'astral-prism'},spell:{origin_id:null,break_at:0}});
      await settle();
      if (!document.querySelector(`.audience-name[data-person="${npc.id}"] .audience-reaction--crown`)) throw Error('Separate Prism winner keeps crown');
      if (!document.querySelector('.auction-host-name.is-cursed .audience-reaction--curse')) throw Error('Host caster receives curse');
      update(renamedRoster, {outcome:'sold',winner_id:npc.id,cue_id:'other-possessed',item:{slug:'astral-prism'},spell:{origin_id:second.id,break_at:0}});
      await settle();
      if (!document.querySelector(`.audience-name[data-person="${second.id}"].is-cursed .audience-reaction--curse`)) throw Error('Book owner receives curse');
      if (!document.querySelector(`.audience-name[data-person="${npc.id}"] .audience-reaction--crown`)) throw Error('Other winner retains crown');
      const host = state.roster.find(person => person.kind === 'admin');
      if (!host) throw Error('Host missing from audience check');
      update(renamedRoster, {outcome: 'sold', winner_id: npc.id, cue_id: 'host-lost',
        bidder_ids: [npc.id, second.id, host.id]});
      await settle();
      if (document.querySelector('.auction-host-name .audience-reaction'))
        throw Error('Gruk must not show a losing-bid reaction');
      if (!document.querySelector(`.audience-name[data-person="${second.id}"] .audience-reaction--loser`))
        throw Error('Other losing bidders still need their reactions');
      update(renamedRoster, {outcome: 'sold', winner_id: host.id, cue_id: 'host-won', bidder_ids: [host.id]});
      await settle();
      if (!document.querySelector('.auction-host-name .audience-reaction--crown'))
        throw Error('Gruk must keep his winner crown');
      update(renamedRoster, {outcome:'sold',winner_id:host.id,cue_id:'host-curse',item:{slug:'astral-prism'},spell:{origin_id:null,break_at:0}});
      await settle();
      if (!document.querySelector('.auction-host-name .audience-reaction--curse')) throw Error('Gruk also receives the Prism curse');
      crowd.clearWinner(); await settle();
      if (name.querySelector('.audience-reaction')) throw Error('Winner reaction did not clear');
      update(others); await settle();
      if (document.querySelector(`.audience-person[data-person="${npc.id}"]`)) throw Error('Departed member still shown');
      crowd.update(state.roster, '', state.me.id, null, null, Date.now(), state.appearance_seed || '');
      const returnDeadline = performance.now() + 5000;
      while (!document.querySelector(`.audience-person[data-person="${npc.id}"].has-character-art`) && performance.now() < returnDeadline)
        await new Promise(resolve => setTimeout(resolve, 20));
      await settle();
      if (!document.querySelector(`.audience-person[data-person="${npc.id}"].has-character-art`)) throw Error('Returning member artwork missing');
      // Check a seated local viewer as well as the host's separate desk label.
      crowd.update(state.roster, '', npc.id, null, null, Date.now(), state.appearance_seed || '');
      await settle();
      const self = document.querySelector(`.audience-name[data-person="${npc.id}"].is-self`);
      if (!self || getComputedStyle(self).borderTopColor !== 'rgb(215, 200, 164)') throw Error('Local seat needs its ivory frame');
      crowd.update(state.roster, '', state.me.id, null, null, Date.now(), state.appearance_seed || '');
      await settle();
    }, state);
  } finally {
    await page.evaluate(()=>{window.restoreAudienceClock?.();delete window.restoreAudienceClock;});
    release();
    await Promise.all(pendingRoutes);
    for(const pattern of stateRoutes)await page.unroute(pattern, hold);
  }
  for (const viewport of [{width:1280,height:620}, {width:1920,height:1080}]) {
    await page.setViewportSize(viewport);
    await page.waitForTimeout(150);
    assert(await page.evaluate(() => [...document.querySelectorAll('.audience-name')].every(label => {
      const r = label.getBoundingClientRect();
      return r.left >= -1 && r.right <= innerWidth + 1 && Number.isFinite(r.top);
    })), 'Names remain within the resized screen');
  }
  await page.screenshot({path:'tmp/auction-audience-optimized-100.png'});
  await page.locator('.hud-bid').hover();
  await page.waitForTimeout(200);
  assert.equal(await page.locator('.audience-name.is-self').evaluate(el=>getComputedStyle(el).scale),'1.15');
  assert.equal(await page.locator('.hud-find-seat').count(), 0);
  assert((await page.locator('.hud-balance-name').textContent()).endsWith("'s balance"));
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.waitForTimeout(100);
  assert.equal(await page.evaluate(() => document.getAnimations().filter(a=>a.id==='audience-idle').length), 0);
  await page.emulateMedia({reducedMotion:'no-preference'});
  await page.waitForTimeout(100);
  assert(await page.evaluate(() => document.getAnimations().some(a=>a.id==='audience-idle')));
  await page.locator('[data-audience-preview="0"]').evaluate(button=>button.click());
  await page.setViewportSize({width:1400,height:900});
  await page.evaluate(() => { delete window.audienceCheck; });
  return unchanged;
};
