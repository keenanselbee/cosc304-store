const assert = require('node:assert/strict');
module.exports = async function checkItemQueue(page, {action, json, waitState}) {
  const before = await json(page, '/auction/live/state');
  await action(page, 'settings', {settings_revision:before.settings_revision,
    settings:{demo_mode:false,difficulty:'off',gathering_seconds:3,intro_seconds:3,
      bid_seconds:10,bid_max_seconds:10,bid_extension_seconds:0,result_seconds:3}});
  await action(page, 'reset_room');
  await action(page, 'resume');
  const bidding = await waitState(page, state=>state.phase==='bidding');
  await page.locator('#auction-controls > summary').click();
  await page.getByText('Queue next item',{exact:true}).click();
  await page.locator('#auction-item-form select').selectOption('necronomicon');
  await page.locator('#auction-item-form button').click();
  await page.waitForFunction(()=>document.querySelector('#auction-next-item-status').textContent.startsWith('Next: Necronomicon'));
  await page.locator('#auction-lineup .is-next[data-slug="necronomicon"]').waitFor();
  const queued = await json(page,'/auction/live/state');
  assert.equal(queued.round.id,bidding.round.id);
  assert.equal(queued.round.bid_deadline,bidding.round.bid_deadline);
  assert.equal(queued.admin.next_item.slug,'necronomicon');
  await page.screenshot({path:'tmp/item-queue-confirmation.png'});
  const selected = await waitState(page,state=>state.round?.item.slug==='necronomicon');
  assert.notEqual(selected.round.id,bidding.round.id);
  assert.equal(selected.admin.next_item,null);
  await page.locator('#auction-lineup .is-current[data-slug="necronomicon"]').waitFor();
  await action(page,'pause');await waitState(page,state=>state.phase==='waiting');
  return {queuedDuringBidding:true,currentDeadlinePreserved:true,selectedRoundStarted:true};
};
