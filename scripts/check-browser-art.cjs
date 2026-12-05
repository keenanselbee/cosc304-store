// Visual/transfer diagnostic on an explicitly disposable SQL demo, not a backend load test.
const assert = require('node:assert/strict');
const fs = require('node:fs');
module.exports = async function checkBrowserArt(page) {
  const label = process.env.ART_CHECK_LABEL || 'after';
  assert(/^[a-z-]+$/.test(label));
  const base = new URL(page.url()).origin;
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Network.clearBrowserCache');
  await page.goto(base + '/');
  await page.waitForLoadState('networkidle');
  await page.screenshot({path: `tmp/art-${label}-shop.png`});
  function resources() {
    const images = performance.getEntriesByType('resource').filter(r => /\.(png|webp)(\?|$)/.test(r.name));
    return {bytes: images.reduce((sum, r) => sum + r.encodedBodySize, 0),
      requests: images.length, pngs: images.filter(r => /\.png(\?|$)/.test(r.name)).map(r => new URL(r.name).pathname)};
  }
  const shop = await page.evaluate(resources);
  await cdp.send('Network.clearBrowserCache');
  const started = Date.now();
  await page.goto(base + '/auction');
  await page.waitForFunction(() => document.querySelector('#auction-room')?.classList.contains('is-ready'));
  const revealMs = Date.now() - started;
  await page.locator('[data-audience-preview="100"]').evaluate(el => el.click());
  await page.evaluate(async () => {
    await Promise.allSettled([...document.querySelectorAll('#auction-room img')].map(i => i.decode()));
    await window.auctionGruk.ready;
  });
  await page.waitForTimeout(1500);
  await page.waitForFunction(() => getComputedStyle(document.querySelector('.room-scene')).opacity === '1');
  assert.equal(await page.locator('.audience-person').count(), 100);
  await page.screenshot({path: `tmp/art-${label}-audience.png`});
  const crowd = await page.evaluate(async () => {
    const gaps = []; let previous = performance.now(); const end = previous + 10000;
    await new Promise(resolve => {
      function sample(now) {
        gaps.push(now - previous); previous = now;
        if (now < end) requestAnimationFrame(sample); else resolve();
      }
      requestAnimationFrame(sample);
    });
    const images = [...document.querySelectorAll('.audience-character-art')];
    const unique = [...new Map(images.map(i => [i.src, i])).values()];
    gaps.shift(); gaps.sort((a,b) => a-b);
    return {characters: images.length, uniqueSprites: unique.length,
      decodedBytes: unique.reduce((sum, i) => sum + i.naturalWidth*i.naturalHeight*4, 0),
      p95FrameMs: gaps[Math.floor(gaps.length*.95)], over50Ms: gaps.filter(ms=>ms>50).length,
      samples: gaps.length, broken: images.filter(i=>!i.complete || !i.naturalWidth).length};
  });
  const auction = await page.evaluate(resources);
  const scaled = await page.context().browser().newContext({storageState: await page.context().storageState(),
    viewport:{width:1280,height:720}, deviceScaleFactor:1.5, ignoreHTTPSErrors:true});
  const scaledPage = await scaled.newPage();
  try {
    await scaledPage.goto(base + '/auction');
    await scaledPage.waitForFunction(() => document.querySelector('#auction-room')?.classList.contains('is-ready'));
    await scaledPage.locator('[data-audience-preview="100"]').evaluate(el=>el.click());
    await scaledPage.evaluate(()=>Promise.allSettled([...document.querySelectorAll('#auction-room img')].map(i=>i.decode())));
    await scaledPage.waitForFunction(() => getComputedStyle(document.querySelector('.room-scene')).opacity === '1');
    await scaledPage.screenshot({path:`tmp/art-${label}-scaled.png`});
  } finally { await scaled.close(); }
  assert.equal(crowd.broken, 0);
  const result = {scope:'Local headless Chrome; 100 visual characters, not concurrent SQL customers or presentation-laptop evidence',shop,auction,revealMs,crowd};
  fs.writeFileSync(`tmp/art-${label}-metrics.json`, JSON.stringify(result,null,2));
  return result;
};
