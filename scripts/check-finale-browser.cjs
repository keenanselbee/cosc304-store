// Only called by the explicitly disposable SQL browser harness.
const assert = require('node:assert/strict');
module.exports = async function checkFinale(page, {action, json, waitState}) {
  const before = await json(page, '/auction/live/state');
  await action(page, 'settings', {settings_revision: before.settings_revision,
    settings: {difficulty: 'off', intro_seconds: 3, gathering_seconds: 3, bid_seconds: 10, bid_max_seconds: 10, bid_extension_seconds: 0}});
  await action(page, 'queue_finale');
  await page.locator('[data-audience-preview="100"]').evaluate(el => el.click());
  await action(page, 'resume');
  const bidding = await waitState(page, s => s.phase === 'bidding');
  assert.equal(bidding.round.item.slug, 'astral-prism');
  await page.screenshot({path: 'tmp/prism-before-sale.png'});
  await action(page, 'bid', {round_id: bidding.round.id, amount: bidding.round.opening});
  const sale = await waitState(page, s => s.phase === 'celebration');
  await page.evaluate(() => {
    const gaps = []; let previous = performance.now();
    window.finaleFrameGaps = gaps;
    function sample(now) {
      gaps.push(now - previous); previous = now;
      if (document.querySelector('#auction-room') && gaps.length < 1200) requestAnimationFrame(sample);
    }
    requestAnimationFrame(sample);
  });
  assert.equal(sale.result.item.deed.title, 'Astral Prism');
  assert.equal(sale.result.finale_ends_at - sale.result.post_sale_at, 15000);
  await page.waitForFunction(() => document.querySelector('.hud-item-group strong')?.textContent === 'Sphere of Annihilation', null, {timeout: 20000});
  // A second tab joins an already-running finale with reduced motion enabled.
  const reducedContext = await page.context().browser().newContext({storageState: await page.context().storageState(),
    reducedMotion: 'reduce', ignoreHTTPSErrors: true, viewport: {width: 1400, height: 900}});
  const reduced = await reducedContext.newPage();
  await reduced.goto(new URL('/auction', page.url()).href);
  await reduced.waitForFunction(() => document.querySelector('.hud-item-group strong')?.textContent === 'Sphere of Annihilation');
  assert.equal(await reduced.locator('.finale-escapee').count(), 0);
  await page.screenshot({path: 'tmp/prism-opening.png'});
  await page.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-finale-dark'));
  assert.equal(await page.locator('.brazier-fire').first().evaluate(el => getComputedStyle(el).opacity), '0');
  assert.equal(await page.locator('.finale-unlit-lantern').count(), 4);
  await page.screenshot({path: 'tmp/prism-dark.png'});
  await page.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-finale-evacuating'));
  const moving = await page.locator('.finale-escapee').count();
  assert(moving > 0 && moving <= 100);
  await page.waitForTimeout(1100);
  assert.equal(await page.locator('.room-audience').evaluate(el => getComputedStyle(el).opacity), '0');
  assert.equal(await page.locator('.audience-labels').evaluate(el => getComputedStyle(el).opacity), '0');
  await page.screenshot({path: 'tmp/prism-evacuation.png'});
  const frames = await page.evaluate(() => {
    const gaps = window.finaleFrameGaps.slice(1).sort((a,b) => a-b);
    return {samples: gaps.length, p95Ms: gaps[Math.floor(gaps.length * .95)],
      over50Ms: gaps.filter(ms => ms > 50).length};
  });
  // Reload seeks the saved server deadline instead of replaying the cracking beat.
  await page.reload();
  await page.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-finale-evacuating'));
  await page.waitForURL('**/listprod', {timeout: 25000});
  await page.waitForFunction(() => document.documentElement.classList.contains('is-renovations'));
  assert(await page.locator('.renovation-notice').isVisible());
  assert.equal(await page.locator('[data-gruk-auction]').getAttribute('aria-disabled'), 'true');
  assert(!await page.locator('#talk-to-gruk').isVisible());
  await page.screenshot({path: 'tmp/prism-closed-shop.png'});
  await reduced.waitForURL('**/listprod', {timeout: 25000});
  assert(await reduced.locator('.renovation-notice').isVisible());
  await reducedContext.close();
  await page.reload();
  assert(!await page.evaluate(() => document.documentElement.classList.contains('is-renovations')));
  assert.equal(await page.locator('[data-gruk-auction]').getAttribute('data-unlocked'), 'true');
  const after = await json(page, '/auction/live/state');
  assert.equal(after.me.id, before.me.id);
  assert.equal(after.me.balance, before.me.balance - bidding.round.opening);
  return {round: bidding.round.id, escapees: moving, titleChanged: true, lightsOut: true,
    deedTitle: sale.result.item.deed.title, closedShop: true, refreshRestored: true, identityPreserved: true,
    reducedMotion: true, lateArrival: true, reloadSeeks: true, frames};
};
