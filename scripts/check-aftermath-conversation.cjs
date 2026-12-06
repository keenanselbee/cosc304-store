const assert = require('node:assert/strict');
module.exports = async function finishAftermath(page, conversation = false) {
  await page.waitForFunction(() => {
    const state = window.shopAftermath?.snapshot();
    return state?.closed || state?.menuOpen && !state.busy;
  }, null, {timeout:25000});
  if (await page.evaluate(() => window.shopAftermath.snapshot().closed)) return;
  assert(await page.locator('.aftermath-gruk-resting').isVisible());
  assert.equal(await page.locator('#shop-shutter').evaluate(el=>el.classList.contains('is-closed')), false);
  if (!await page.locator('#gruk-dialogue').isVisible()) await page.locator('#talk-to-gruk').click();
  assert.equal(await page.locator('#gruk-dialogue .dialogue-option').count(),5);
  assert(!await page.locator('.renovation-message').isVisible(), 'Conversation replaces the cards');
  if (conversation) {
    await page.screenshot({path:'tmp/aftermath-gruk-resting.png',fullPage:true});
    await page.getByRole('button',{name:'What happened?',exact:true}).click();
    await page.waitForFunction(()=>document.querySelector('.aftermath-gruk').classList.contains('is-speaking'));
    await page.waitForTimeout(650);
    assert((await page.locator('#gruk-quote').innerText()).includes('Less paperwork'));
    assert(await page.locator('#gruk-dialogue').isVisible());
    await page.waitForFunction(()=>document.querySelector('#gruk-quote').textContent.includes('Necronomicon borrowed'));
    assert(!(await page.locator('#gruk-quote').innerText()).includes('shop rules'));
    assert(await page.locator('#gruk-dialogue').isVisible());
    assert(!await page.locator('.renovation-message').isVisible());
    await page.screenshot({path:'tmp/aftermath-gruk-speaking.png',fullPage:true});
    await page.waitForFunction(()=>document.querySelector('#gruk-quote').textContent === "Gruk adding 'no cursed books' to shop rules.");
    await page.waitForFunction(()=>!window.shopAftermath.snapshot().busy);
    assert(await page.locator('#gruk-dialogue').isVisible());
    assert.equal(await page.locator('#gruk-dialogue button:disabled').count(),1);
    assert(await page.evaluate(()=>document.querySelector('#gruk-dialogue').contains(document.activeElement)));
  }
  await page.getByRole('button',{name:'I will leave you to it.',exact:true}).click();
  await page.waitForFunction(()=>window.shopAftermath.snapshot().closed,null,{timeout:20000});
  assert(await page.locator('.renovation-notice').isVisible());
};
