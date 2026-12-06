// Presentation-only assertions on the already-closed shop in the SQL finale check.
const assert = require('node:assert/strict');
module.exports = async function checkAftermath(page) {
  const cards = page.locator('.aftermath-card');
  assert.equal(await cards.count(), 15);
  assert.equal(await cards.locator('a, form').count(), 0);
  assert.equal(await cards.locator('.price').count(), 15);
  assert.equal(await cards.locator('button:disabled').count(), 15);
  assert(await page.locator('.shop-filters').isVisible());
  assert.equal(await page.locator('.renovation-message a').count(), 0);
  assert.equal(await cards.locator('.aftermath-unavailable').allTextContents().then(a => a.every(t => t === 'Not for sale')), true);
  for (const card of await cards.all()) {
    await card.scrollIntoViewIfNeeded();
    await card.locator('.product-art img').evaluate(image => image.decode());
  }
  assert(await cards.locator('.product-art img').evaluateAll(images => images.every(i => i.naturalWidth === 768)));
  const beforeUrl = page.url();
  await page.locator('.category-button[value="Weapons"]').click();
  assert.equal(await page.locator('.aftermath-card:visible').count(), 2);
  await page.locator('#product-search').fill('Bigger');
  await page.locator('.search-box button').click();
  assert.equal(await page.locator('.aftermath-card:visible').count(), 1);
  await page.locator('.reset-search').click();
  assert.equal(await page.locator('.aftermath-card:visible').count(), 15);
  assert.equal(page.url(), beforeUrl, 'Closed-shop filters must not navigate or replay the shutter');
  assert(await page.evaluate(() => document.documentElement.classList.contains('is-renovations-closed')));
  await page.setViewportSize({width: 1440, height: 1000});
  assert.equal(await page.locator('.aftermath-stock').evaluate(el => getComputedStyle(el).gridTemplateColumns.split(' ').length), 5);
  await page.locator('.renovation-message').scrollIntoViewIfNeeded();
  await page.screenshot({path:'tmp/aftermath-stock-desktop.png', fullPage:true});
  await page.setViewportSize({width:390,height:844});
  await cards.first().scrollIntoViewIfNeeded();
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.screenshot({path:'tmp/aftermath-stock-mobile.png'});
  await page.setViewportSize({width:1400,height:900});
  const normal = await page.context().newPage();
  const damagedRequests = [];
  normal.on('request', request => {if(request.url().includes('/products/aftermath/')) damagedRequests.push(request.url());});
  try {
    await normal.goto(new URL('/listprod',page.url()).href);
    await normal.waitForLoadState('networkidle');
    assert.deepEqual(damagedRequests, [], 'Normal visits must not download damaged artwork');
    assert.equal(await normal.locator('.aftermath-card').count(), 0);
    assert.equal(await normal.locator('#shop-products .add-cart-form').count(), 15);
  } finally { await normal.close(); }
};
