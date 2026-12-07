// Replay the SQL results -> no-current-round -> introduction handoff in a real
// browser. Only browser state is synthetic; no bids/awards/settings are written.
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
module.exports = async function checkLotTransition(page) {
  const root = path.resolve(__dirname, '..');
  const routes = [];
  async function sourceRoute(file, contentType, transform = text => text) {
    const pattern = '**/' + file + '*';
    const handler = route => route.fulfill({contentType, body:transform(fs.readFileSync(path.join(root,file),'utf8'))});
    await page.route(pattern, handler); routes.push([pattern, handler]);
  }
  await sourceRoute('static/js/auction-live.js', 'application/javascript', text => text.replace(
    '  function render(previous) {', '  window.lotTransitionTest = acceptState;\n  window.clearLotArtTest = () => lotArtLoads.clear();\n  function render(previous) {'));
  for (const file of ['static/css/auction-live.css','static/css/auction-room.css']) await sourceRoute(file,'text/css');
  const result = [];
  try {
    await page.reload();
    await page.waitForFunction(() => typeof window.lotTransitionTest === 'function');
    const response = await page.request.get(new URL('/auction/live/state', page.url()).href);
    assert(response.ok());
    const base = await response.json();
    await page.waitForFunction(() => document.querySelector('#auction-room').classList.contains('is-ready'));
    assert.equal(await page.locator('#auction-stage .auction-item').count(), 0, 'Waiting must not invent a default sword');
    for (const [reducedMotion,nextSlug] of [['no-preference','affectionate-cube'],['reduce','affectionate-cube'],['no-preference','devil-fruit']]) {
      await page.emulateMedia({reducedMotion});
      await page.evaluate(base => {
        window.transitionRevision = (window.transitionRevision || 1000000) + 100;
        window.sendLotState = (phase, slug, extra = {}) => window.lotTransitionTest({...base,
          revision: ++window.transitionRevision, phase, paused:false, result:null, bids:[],
          server_time:Date.now(), deadline:phase === 'waiting' ? null : Date.now()+60000,
          round:slug ? {id:slug === 'thundergrumble' ? 900001 : 900002,
            item:{slug,name:slug,kind:'Item',lines:[],image:`images/auction/items/${slug}.png`},
            settings:base.settings, opening:5, increment:5, amount:0, leader:null, result:null, dialogue:null} : null,
          ...extra});
        window.sendLotState('introduction','thundergrumble');
      }, base);
      await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.room-scene')).opacity) === 1 &&
        document.querySelector('#auction-stage .auction-item-art')?.naturalWidth > 0);
      await page.evaluate(() => window.sendLotState('results','thundergrumble'));
      await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.room-scene')).opacity) === 0);
      await page.evaluate(() => {
        window.transitionFrames = [];
        window.recordTransition = true;
        const sample = () => {
          if (!window.recordTransition) return;
          window.transitionFrames.push({opacity:Number(getComputedStyle(document.querySelector('.room-scene')).opacity),
            slug:document.querySelector('#auction-stage .auction-item')?.dataset.itemSlug || null,
            ready:document.querySelector('#auction-stage .auction-item-art')?.naturalWidth > 0});
          requestAnimationFrame(sample);
        };
        requestAnimationFrame(sample);
        window.sendLotState('waiting',null);
      });
      await page.waitForTimeout(1100); // A delayed next poll, not just one scheduler tick.
      assert(await page.evaluate(() => window.transitionFrames.every(frame => frame.opacity === 0)));
      assert.equal(await page.locator('#auction-stage .auction-item').count(),0);
      await page.evaluate(nextSlug => {
        const decode = HTMLImageElement.prototype.decode;
        const source = new URL(document.getElementById('auction-lot-' + nextSlug).dataset.itemImage, location.href).href;
        window.restoreDecode = () => {HTMLImageElement.prototype.decode = decode;};
        const held = new Promise(resolve => {window.releaseCube = resolve;});
        HTMLImageElement.prototype.decode = function() {
          const decoded = decode.call(this);
          return this.src === source ? Promise.all([decoded,held]) : decoded;
        };
        // Each case represents a cold current image, including CSS sprite art.
        // Earlier cases may otherwise have completed its optional lookahead.
        window.clearLotArtTest();
        window.sendLotState('introduction',nextSlug);
      },nextSlug);
      await page.waitForTimeout(3400);
      const heldReveal = await page.evaluate(() => ({classes:document.querySelector('#auction-room').className,
        visible:window.transitionFrames.filter(frame => frame.opacity > 0).slice(0,3)}));
      assert.equal(heldReveal.visible.length,0, `Slow mounted art must extend blackout: ${nextSlug}/${reducedMotion} ${JSON.stringify(heldReveal)}`);
      await page.evaluate(() => {window.restoreDecode();window.releaseCube();});
      await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.room-scene')).opacity) === 1 &&
        window.transitionFrames.some(frame => frame.opacity > 0));
      const frames = await page.evaluate(() => {window.recordTransition=false;return window.transitionFrames;});
      assert(frames.some(frame => frame.opacity > 0));
      assert(frames.every(frame => frame.opacity === 0 || frame.slug === nextSlug && frame.ready),
        'Every visible reveal frame must contain the decoded new lot');
      result.push({reducedMotion,nextSlug,frames:frames.length,wrongVisibleFrames:0});
      await page.screenshot({path:`tmp/lot-transition-${nextSlug}-${reducedMotion}.png`});
      for (const override of [{paused:true}, {roster:base.roster.filter(person=>person.kind==='npc')},
        {settings:{...base.settings,auto_start:false}}]) {
        await page.evaluate(override => {
          window.sendLotState('results','affectionate-cube');
          window.sendLotState('waiting',null);
          window.sendLotState('waiting',null,override);
        },override);
        await page.waitForFunction(() => Number(getComputedStyle(document.querySelector('.room-scene')).opacity) === 1);
        assert.equal(await page.locator('#auction-stage .auction-item').count(),0,'Intentional waiting reveals an empty table');
      }
    }
  } finally {
    await page.evaluate(() => {window.recordTransition=false;window.restoreDecode?.();window.releaseCube?.();}).catch(()=>{});
    for (const [pattern,handler] of routes) await page.unroute(pattern,handler);
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.reload();
  }
  return result;
};
