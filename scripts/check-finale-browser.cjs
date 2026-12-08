// Only called by the explicitly disposable SQL browser harness.
const assert = require('node:assert/strict');
module.exports = async function checkFinale(page, {action, json, waitState}) {
  const before = await json(page, '/auction/live/state');
  await action(page, 'settings', {settings_revision: before.settings_revision,
    settings: {difficulty: 'off', intro_seconds: 3, gathering_seconds: 3, bid_seconds: 20, bid_max_seconds: 20, bid_extension_seconds: 0}});
  await action(page, 'queue_finale');
  await page.locator('[data-audience-preview="100"]').evaluate(el => el.click());
  await action(page, 'resume');
  const bidding = await waitState(page, s => s.phase === 'bidding');
  assert.equal(bidding.round.item.slug, 'astral-prism');
  // Use the actual sound control; fixed room coordinates can hit host controls.
  const wasMuted = await page.locator('#auction-live-sound').getAttribute('aria-pressed') === 'true';
  await page.locator('#auction-live-sound').click();
  if (!wasMuted) await page.locator('#auction-live-sound').click();
  await page.waitForFunction(() => window.auctionAudio.snapshot().running);
  await page.evaluate(() => {
    window.finaleSoundSamples = []; window.finaleLines = []; window.finaleSpellVoices = [];
    document.querySelector('#auction-room').addEventListener('auction-cue', e => {
      if (e.detail.type === 'dialogue') window.finaleLines.push(e.detail.text);
      if (['BREAK.','UNMAKE.'].includes(e.detail.text)) window.finaleSpellVoices.push(e.detail.speaker);
    });
    const monitor = setInterval(() => {
      const state = window.auctionFinale?.snapshot();
      if (state?.elapsed !== null) window.finaleSoundSamples.push(state);
      if (window.finaleSoundSamples.length > 200) clearInterval(monitor);
    }, 100);
    setTimeout(() => clearInterval(monitor), 60000);
  });
  const prismLayout = await page.locator('.astral-prism').evaluate(prism => {
    const room = document.querySelector('.room-scene').getBoundingClientRect(), shell = prism.getBoundingClientRect();
    return {height: parseFloat(getComputedStyle(prism).height) / room.height * 941, center: parseFloat(getComputedStyle(prism.closest('.auction-item')).left) / room.width,
      animation: getComputedStyle(prism.querySelector('.prism-electricity img')).animationName,
      electricity: getComputedStyle(prism.querySelector('.prism-electricity')).opacity,
      overlay: getComputedStyle(prism.querySelector('.prism-electricity')).zIndex};
  });
  assert(Math.abs(prismLayout.height - 60) < 1, 'Prism should be 40% of its old 150px height');
  assert(Math.abs(prismLayout.center - .564) < .001, 'Prism must center above the pedestal');
  assert.equal(prismLayout.animation, 'prism-seam-pulse');
  assert.equal(prismLayout.electricity, '1');
  assert.equal(await page.locator('.prism-electricity-cloud').evaluate(el=>getComputedStyle(el).opacity),'0.95'); assert.equal(prismLayout.overlay, '3');
  await page.locator('[data-audience-preview="0"]').evaluate(button => button.click());
  await page.locator('.prism-electricity img').evaluate(img => img.decode());
  await page.screenshot({path:'tmp/prism-fine-seams-current-size.png'});
  await page.screenshot({path:'tmp/prism-fine-seams-detail.png', clip:await page.locator('.astral-prism').boundingBox()});
  await page.locator('[data-audience-preview="100"]').evaluate(button => button.click());
  // Exercise both real seat banks through the presentation API. No fake SQL bid.
  const drift = await page.evaluate(async () => {
    const state = await (await fetch('/auction/live/state')).json();
    const api = window.auctionFinale, original = api.update;
    api.update = () => false; // Pause only polling's presentation call during this check.
    const prism = document.querySelector('.astral-prism');
    const motion = prism.closest('.auction-item-float').getAnimations()[0];
    const startTime = motion?.startTime;
    const offsets = [];
    const settleDrift = async () => {
      // Force style resolution, then wait for the actual CSS transition. A fixed
      // sleep can sample its penultimate frame on a busy development machine.
      getComputedStyle(prism).translate;
      await Promise.all(prism.getAnimations().filter(animation => animation.transitionProperty === 'translate')
        .map(animation => animation.finished));
    };
    try {
      for (const side of ['left','right']) {
        const bidder = state.roster.find(person => window.auctionAudience.sideFor(person.id) === side);
        if (!bidder) throw Error('Missing ' + side + ' bidder');
        original({...state, phase:'bidding', round:{...state.round, leader:bidder}}, {now:()=>Date.now()});
        await settleDrift();
        offsets.push(getComputedStyle(prism).translate);
      }
      original({...state, phase:'celebration'}, {now:()=>Date.now()});
      await settleDrift();
      return {offsets, centered:getComputedStyle(prism).translate, hoverContinuous:motion?.startTime===startTime};
    } finally {api.update=original;original(state,{now:()=>Date.now()});}
  });
  assert.deepEqual(drift.offsets, ['-18%', '18%']);
  assert.equal(drift.centered, '0%');
  assert(drift.hoverContinuous, 'Bid-following must not restart the inner hover');
  // These tabs miss the entire ending. One reconnects and one reloads only
  // after a fresh visitor has already started the next run.
  const missedContext = await page.context().browser().newContext({storageState: await page.context().storageState(),
    ignoreHTTPSErrors: true, viewport: {width: 1400, height: 900}});
  const missed = await missedContext.newPage(), missedReload = await missedContext.newPage();
  for (const tab of [missed, missedReload]) {
    await tab.goto(new URL('/auction', page.url()).href);
    await tab.waitForFunction(() => Boolean(window.auctionVisit));
  }
  await missedContext.setOffline(true);
  await page.screenshot({path: 'tmp/prism-before-sale.png'});
  await action(page, 'bid', {round_id: bidding.round.id, amount: bidding.round.opening});
  const sale = await waitState(page, s => s.phase === 'celebration');
  await page.evaluate(() => {
    const gaps = []; let previous = performance.now();
    window.finaleFrameGaps = gaps;
    function sample(now) {
      gaps.push(now - previous); previous = now;
      if (document.querySelector('#auction-room') && gaps.length < 4000) requestAnimationFrame(sample);
    }
    requestAnimationFrame(sample);
  });
  assert.equal(sale.result.item.deed.title, 'Astral Prism');
  assert.equal(sale.result.finale_ends_at - sale.result.post_sale_at, 18200);
  assert.equal(sale.result.spell.origin_id, 'npc:2');
  assert.equal(sale.result.spell.caster_name, 'Thrak');
  await page.waitForFunction(() => document.querySelector('.audience-name[data-person="npc:2"]')?.classList.contains('is-cursed'));
  assert.deepEqual(await page.evaluate(()=>window.finaleSpellVoices), [], 'Curse styling precedes BREAK, not the next state poll after it');
  await page.waitForFunction(() => document.querySelector('#auction-curse-speech')?.dataset.word === 'unmake');
  assert.equal(await page.locator('#auction-curse-speech p').innerText(), 'BREAK.\nUNMAKE.');
  assert.deepEqual(await page.evaluate(()=>window.finaleSpellVoices),['Necronomicon','Necronomicon']);
  assert.equal(await page.locator('#auction-curse-speech').getAttribute('data-caster'),'audience');
  assert.equal(await page.locator('#auction-curse-speech').getAttribute('data-origin'),'npc:2');
  assert(await page.locator('.audience-name[data-person="npc:2"] .audience-reaction--curse').isVisible());
  assert(!(await page.locator('.auction-host-name').evaluate(el=>el.classList.contains('is-cursed'))));
  await page.screenshot({path:'tmp/prism-curse-spell.png'});
  await page.waitForFunction(() => document.querySelector('.hud-item-group strong')?.textContent === 'Sphere of Annihilation', null, {timeout: 20000});
  await page.waitForFunction(() => window.auctionFinale.snapshot().elapsed >= 2800);
  assert.equal(await page.locator('.prism-tendrils').count(), 1);
  await page.screenshot({path:'tmp/prism-plates-tethers.png'});
  // A second tab joins an already-running finale with reduced motion enabled.
  const reducedContext = await page.context().browser().newContext({storageState: await page.context().storageState(),
    reducedMotion: 'reduce', ignoreHTTPSErrors: true, viewport: {width: 1400, height: 900}});
  const reduced = await reducedContext.newPage();
  await reduced.goto(new URL('/auction', page.url()).href);
  await reduced.waitForFunction(() => document.querySelector('.hud-item-group strong')?.textContent === 'Sphere of Annihilation');
  assert.equal(await reduced.locator('.finale-escapee').count(), 0);
  assert.equal(await reduced.locator('.finale-debris-piece,.finale-wind-streak,.sphere-infall').count(), 0);
  await page.bringToFront();
  await page.screenshot({path: 'tmp/prism-opening.png'});
  assert(await page.locator('.audience-labels .audience-name:not(.is-winner):not(.is-cursed)').evaluateAll(labels=>labels.every(el=>getComputedStyle(el).visibility==='hidden')));
  assert(await page.locator('.audience-name[data-person="npc:2"].is-cursed').isVisible());
  await page.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-finale-dark'));
  await page.waitForFunction(() => [...document.querySelectorAll('.audience-character-art,.gruk-pose,.finale-escapee img')]
    .every(img => img.hasAttribute('data-finale-dark-art') && img.complete && img.naturalWidth > 0 && getComputedStyle(img).filter === 'none'));
  // Tab changes can rebuild the sought scene between separate assertions.
  // Observe the actual visible extinguished state, not just a prewarmed image.
  await page.waitForFunction(() => !document.hidden && document.querySelector('#auction-room').classList.contains('is-finale-dark') &&
    [...document.querySelectorAll('.brazier-fire')].every(el => getComputedStyle(el).opacity === '0'), null, {timeout: 1500});
  assert.equal(await page.locator('.finale-unlit-lantern').count(), 4);
  assert.equal(await page.locator('.sphere-stars').count(), 0);
  assert((await page.locator('.sphere-vortex img').getAttribute('src')).includes('annihilation-mass-sheet.webp'));
  assert.equal(await page.locator('.sphere-core,.sphere-rim,.prism-cracks').count(),0);
  assert.equal(await page.locator('.prism-fragment').count(),8);
  assert((await page.locator('.finale-debris-piece').count()) <= 72);
  assert.equal(await page.locator('.finale-wind-streak').count(), 20);
  assert.equal(await page.locator('.sphere-infall').count(), 0);
  assert((await page.locator('.finale-loose-prop').count()) <= 8);
  // The impact briefly throws the lanterns back through zero before suction wins.
  await page.waitForFunction(() => [...document.querySelectorAll('.room-lantern')]
    .every(el => Math.abs(parseFloat(getComputedStyle(el).rotate)) > 3));
  await page.screenshot({path: 'tmp/prism-dark.png'});
  await page.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-finale-evacuating'));
  const moving = await page.locator('.finale-escapee').count();
  assert(moving > 0 && moving <= 100);
  await page.waitForTimeout(1100);
  assert.equal(await page.locator('.gruk-motion').getAttribute('data-pose'), 'shocked');
  assert.equal(await page.locator('.room-audience').evaluate(el => getComputedStyle(el).opacity), '0');
  assert.equal(await page.locator('.audience-labels').evaluate(el => getComputedStyle(el).opacity), '0');
  await page.screenshot({path: 'tmp/prism-evacuation.png'});
  const sound = await page.evaluate(() => ({samples: window.finaleSoundSamples, lines: window.finaleLines}));
  assert(sound.lines.includes('Sold! No refunds.'));
  assert(sound.lines.includes('BREAK.') && sound.lines.includes('UNMAKE.'));
  assert(sound.lines.includes('No. No opening. Gruk specifically paid for sealed.'));
  assert(sound.lines.includes('Oh, that bad. EVERY ORC FOR THEMSELF! Gruk outta here!'));
  assert(!sound.lines.includes('Nobody touch the nothing!'));
  const underVoice = sound.samples.filter(s => s.elapsed > 5900 && s.elapsed < 7000);
  assert(underVoice.length && underVoice.every(s => s.playing && Math.abs(s.gain - .85) < .001), 'Wind stays at full gain under dialogue');
  await page.locator('#auction-live-sound').click();
  assert.equal(await page.evaluate(() => window.auctionFinale.snapshot().playing), false);
  await page.locator('#auction-live-sound').click();
  await page.waitForFunction(() => window.auctionFinale.snapshot().playing);
  // Reload seeks the saved server deadline instead of replaying the cracking beat.
  await reduced.reload();
  await reduced.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-finale-evacuating'));
  await page.waitForFunction(() => window.auctionFinale.snapshot().elapsed >= 13200);
  // WAAPI completion callbacks are queued separately from the server-clock tick.
  await page.waitForFunction(() => !document.querySelector('.finale-escapee'), null, {timeout: 500});
  assert.equal(await page.locator('.finale-escapee').count(), 0, 'Departed crowd sprites are retired before blackout');
  assert((await page.locator('.finale-debris-piece').count()) > 0, 'Late debris continues feeding the final expansion');
  assert(await page.locator('#auction-room').evaluate(el => el.classList.contains('is-finale-hiding')));
  await page.screenshot({path: 'tmp/prism-final-surge.png'});
  await page.waitForFunction(() => window.auctionFinale?.snapshot().elapsed >= 14500);
  await page.waitForFunction(() => !document.querySelector('.finale-debris-piece'), null, {timeout: 400});
  assert.equal(await page.locator('.finale-debris-piece').count(), 0, 'Ingested late debris is retired');
  assert(await page.evaluate(() => window.auctionFinale.snapshot().playing), 'The destructive ending continues through final expansion');
  const frames = await page.evaluate(() => {
    const gaps = window.finaleFrameGaps.slice(1).sort((a,b) => a-b);
    return {samples: gaps.length, p95Ms: gaps[Math.floor(gaps.length * .95)],
      over50Ms: gaps.filter(ms => ms > 50).length};
  });
  await page.waitForURL('**/listprod', {timeout: 25000});
  await page.waitForFunction(() => document.documentElement.classList.contains('is-renovations'));
  await page.waitForFunction(() => !document.documentElement.classList.contains('is-renovations-loading'));
  assert(!await page.locator('.welcome-gruk').first().isVisible());
  assert(!await page.locator('#shop-products').isVisible());
  assert(await page.locator('.renovation-message').isVisible());
  assert((await page.locator('.renovation-notice').innerText()).includes('following the event'));
  assert(!await page.locator('#shop-shutter').evaluate(el => el.classList.contains('is-closed')));
  await page.waitForTimeout(550);
  await page.screenshot({path: 'tmp/prism-aftermath-open.png'});
  await require('./check-aftermath-conversation.cjs')(page, true);
  await page.waitForFunction(() => document.documentElement.classList.contains('is-renovations-closed'));
  await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.renovation-notice')).opacity) > .99);
  assert(await page.locator('.renovation-notice').isVisible());
  assert.equal(await page.locator('[data-gruk-auction]').getAttribute('aria-disabled'), 'true');
  assert(!await page.locator('#talk-to-gruk').isVisible());
  await page.screenshot({path: 'tmp/prism-closed-shop.png'});
  await require('./check-aftermath-browser.cjs')(page);
  await reduced.waitForURL('**/listprod', {timeout: 25000});
  await require('./check-aftermath-conversation.cjs')(reduced);
  assert(await reduced.locator('.renovation-notice').isVisible());
  await reducedContext.close();
  await page.reload();
  assert(!await page.evaluate(() => document.documentElement.classList.contains('is-renovations')));
  assert.equal(await page.locator('[data-gruk-auction]').getAttribute('data-unlocked'), 'true');
  const after = await json(page, '/auction/live/state');
  assert.equal(after.me.id, before.me.id);
  assert.equal(after.me.balance, before.me.balance - bidding.round.opening);
  assert.equal(after.phase, 'waiting');
  assert.equal(after.paused, false);
  assert.equal(after.completed_finale.cue_id, sale.result.cue_id);
  assert(after.roster.filter(person => person.kind !== 'npc').every(person => !person.present));
  await page.locator('[data-gruk-auction]').click();
  await page.waitForURL('**/auction');
  const restarted = await waitState(page, s => s.round?.item?.slug === 'thundergrumble');
  assert.equal(restarted.completed_finale.cue_id, sale.result.cue_id);
  const stale = await json(page, '/auction/live/presence', {tab_id: 'expired-finale-tab', visible: true,
    generation: restarted.generation, finale_seen: null}, 409);
  assert.equal(stale.code, 'finale_complete');
  await missedContext.setOffline(false);
  await missedReload.reload();
  for (const tab of [missed, missedReload]) {
    await tab.waitForURL('**/listprod', {timeout: 25000});
    await tab.waitForFunction(() => document.documentElement.classList.contains('is-renovations'));
    await require('./check-aftermath-conversation.cjs')(tab);
    assert(await tab.locator('.renovation-notice').isVisible());
  }
  await missedContext.close();
  const aftermath = await page.context().newPage();
  await aftermath.route('**/static/images/shop-aftermath.webp', async route => {
    await new Promise(resolve => setTimeout(resolve, 1200)); await route.continue();
  });
  await aftermath.goto(new URL('/listprod#renovations', page.url()).href, {waitUntil: 'domcontentloaded'});
  assert(await aftermath.evaluate(() => document.documentElement.classList.contains('is-renovations-loading')));
  await require('./check-aftermath-conversation.cjs')(aftermath);
  assert(!await aftermath.locator('.welcome-gruk').first().isVisible());
  await aftermath.emulateMedia({reducedMotion: 'reduce'});
  await aftermath.goto('about:blank');
  await aftermath.goto(new URL('/listprod#renovations', page.url()).href);
  await require('./check-aftermath-conversation.cjs')(aftermath);
  assert.equal(await aftermath.locator('.shop-shutter').evaluate(el => getComputedStyle(el).transitionDuration), '0s');
  await aftermath.close();
  return {round: bidding.round.id, escapees: moving, titleChanged: true, lightsOut: true, darkCharacterArt: true,
    deedTitle: sale.result.item.deed.title, closedShop: true, refreshRestored: true, identityPreserved: true,
    reducedMotion: true, lateArrival: true, reloadSeeks: true, freshEntryRestarts: true,
    missedFinaleRedirects: true, stalePresenceRejected: true, continuousWind: true, muteAndResume: true,
    updatedDialogue: true, openThenClosedAftermath: true, slowAftermathArt: true,
    vortexTexture: true, undulatingAtlas: true, tableConfinedDrift: drift, boundedDebris: true, lanternSuction: true, retiredEscapees: true, frames};
};
