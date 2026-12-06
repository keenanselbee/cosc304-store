// Called only by the disposable SQL browser harness, starting in paused waiting.
const assert = require('node:assert/strict');
module.exports = async function checkGathering(page, {action, json, waitState}) {
  const before = await json(page, '/auction/live/state');
  await action(page, 'settings', {settings_revision: before.settings_revision,
    settings: {difficulty: 'off', gathering_seconds: 10, intro_seconds: 3,
      bid_seconds: 10, bid_max_seconds: 10, bid_extension_seconds: 0, result_seconds: 3}});
  await action(page, 'select_item', {slug: 'thundergrumble'});
  await action(page, 'resume');
  const gathering = await waitState(page, s => s.phase === 'gathering');
  assert.equal(gathering.upcoming_item.slug, 'thundergrumble');
  const displayed = (tab, slug) => tab.waitForFunction(expected =>
    document.querySelector('#auction-stage .auction-item')?.dataset.itemSlug === expected &&
    !document.querySelector('#auction-room').classList.contains('is-item-loading'), slug);
  await displayed(page, 'thundergrumble');
  await action(page, 'settings', {settings_revision: gathering.settings_revision, settings: {demo_mode: true}});
  await waitState(page, s => s.settings.demo_mode);
  await displayed(page, 'thundergrumble');
  const demoPreview = await json(page, '/auction/live/state');
  assert.equal(demoPreview.upcoming_item.slug, 'thundergrumble');
  assert.equal(demoPreview.deadline, gathering.deadline);
  assert(demoPreview.lineup_restart_pending);
  await action(page, 'queue_finale');
  await displayed(page, 'astral-prism');
  // A fresh visitor must reveal the queued item, never the default sword.
  const visitor = await page.context().newPage();
  try {
    await visitor.goto(new URL('/auction', page.url()).href, {waitUntil: 'domcontentloaded'});
    await visitor.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-ready'));
    await displayed(visitor, 'astral-prism');
    await action(page, 'select_item', {slug: 'affectionate-cube'});
    await Promise.all([displayed(page, 'affectionate-cube'), displayed(visitor, 'affectionate-cube')]);
    const selected = await json(page, '/auction/live/state');
    assert.equal(selected.phase, 'gathering');
    assert.equal(selected.deadline, gathering.deadline);
    assert.equal(selected.admin.finale_queued, false);
    assert.equal(selected.round, null);
    assert.equal(await page.locator('.hud-item-group strong').innerText(), selected.upcoming_item.name);
    assert(await page.locator('.hud-bid').isDisabled());
    await page.screenshot({path: 'tmp/gathering-preview.png'});
    const round = await waitState(page, s => s.phase === 'introduction');
    assert.equal(round.round.item.slug, 'affectionate-cube');
    assert.equal(round.upcoming_item, null);
    await displayed(page, 'affectionate-cube');
    // Queue the following lot without replacing the active Cube, including results.
    await action(page, 'queue_finale');
    await displayed(page, 'affectionate-cube');
    await waitState(page, s => s.phase === 'results');
    const shownAfterResults = await page.evaluate(() => new Promise(resolve => {
      const room = document.querySelector('#auction-room'), stage = document.querySelector('#auction-stage');
      const seen = [];
      const observer = new MutationObserver(() => {
        const slug = stage.querySelector('.auction-item')?.dataset.itemSlug;
        if (slug) seen.push(slug);
        if (slug === 'astral-prism' && !room.classList.contains('is-item-loading')) {
          observer.disconnect(); clearTimeout(timeout); resolve(seen);
        }
      });
      observer.observe(room, {subtree:true,childList:true,attributes:true,attributeFilter:['class']});
      const timeout = setTimeout(() => {observer.disconnect();resolve(seen);}, 10000);
    }));
    assert(shownAfterResults.includes('astral-prism'));
    assert(!shownAfterResults.includes('thundergrumble'));
    await displayed(page, 'astral-prism');
    return {defaultSword:true, queuedPrism:true, freshJoin:true, selectedCube:true,
      sharedPreview:true, demoQueuedWithoutReplacement:true, unchangedCountdown:true, bidsClosedUntilRound:true, noStaleSwordAfterResults:true};
  } finally { await visitor.close(); }
};
