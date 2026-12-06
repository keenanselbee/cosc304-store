// Exercise the deployed controller with a browser clock and a minimal shop DOM.
const assert = require('node:assert/strict');
module.exports = async function checkAftermathFlow(browser, source) {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  async function open(caster = 'Urgash') {
    await page.goto('about:blank');
    await page.clock.install();
    await page.setContent(`<html class="is-renovations"><body><div class="shop-scene"></div>
      <div class="speech-bubble"><span id="gruk-quote"></span></div>
      <button id="talk-to-gruk">Talk to Gruk</button><div class="shop-filters"></div>
      <div id="gruk-dialogue" hidden></div><div id="gruk-announcement"></div>
      <div class="renovation-notice"></div></body></html>`);
    await page.evaluate(name => {
      const saved = {'gruk-finale-seen':'test-cue', 'gruk-aftermath-caster':JSON.stringify({cue_id:'test-cue',name})};
      Object.defineProperty(window, 'sessionStorage', {value:{getItem:key=>saved[key]||null,removeItem:key=>delete saved[key]}});
      window.spoken = []; window.shutterCloses = 0;
      window.shopVoice = {speak:text=>spoken.push(text), duration:()=>0, stop:()=>{}};
      window.shopShutter = {close:async()=>{window.shutterCloses++;}};
      window.testHidden = false;
      Object.defineProperty(document, 'hidden', {get:()=>window.testHidden});
    }, caster);
    await page.addScriptTag({content:source});
    await page.evaluate(()=>{void window.shopAftermath.start();});
    await page.clock.runFor(11000);
    assert.equal(await page.locator('#gruk-dialogue').isVisible(), true);
  }
  async function click(name) { await page.getByRole('button',{name,exact:true}).click(); }
  try {
    await open();
    await click('What happened?');
    assert.match(await page.locator('#gruk-quote').innerText(), /Less paperwork/);
    assert.equal(await page.locator('#gruk-dialogue button:disabled').count(), 6);
    await page.clock.runFor(5500);
    assert.match(await page.locator('#gruk-quote').innerText(), /Necronomicon borrowed Urgash's mouth/);
    assert.equal(await page.locator('#gruk-dialogue').isVisible(), true);
    assert(!(await page.locator('#gruk-quote').innerText()).includes('shop rules'));
    await page.clock.runFor(4500);
    assert.equal(await page.locator('#gruk-quote').innerText(), "Gruk adding 'no cursed books' to shop rules.");
    await page.clock.runFor(11000);
    assert.equal(await page.locator('#gruk-dialogue .dialogue-option:disabled').count(), 1);
    for (const name of ['Are you all right?', 'Can I get a refund?', 'When will you reopen?']) {
      await click(name); await page.clock.runFor(6500);
    }
    await page.clock.runFor(8000);
    assert.deepEqual(await page.evaluate(()=>({answers:shopAftermath.snapshot().answers,closed:shopAftermath.snapshot().closed,count:shutterCloses})),
      {answers:4,closed:true,count:1});
    await open('Gruk');
    await page.evaluate(()=>{testHidden=true;document.dispatchEvent(new Event('visibilitychange'));});
    await page.clock.runFor(90000);
    assert.equal(await page.evaluate(()=>shopAftermath.snapshot().closed),false);
    await page.evaluate(()=>{testHidden=false;document.dispatchEvent(new Event('visibilitychange'));});
    await page.clock.runFor(44000);
    assert.equal(await page.evaluate(()=>shopAftermath.snapshot().busy),false);
    await page.clock.runFor(11000);
    assert.equal(await page.evaluate(()=>shopAftermath.snapshot().closed),true);
    assert.deepEqual(errors,[]);
    return {paperworkBeforeNamedExplanation:true,fourAnswers:true,visibleMenu:true,hiddenTabPausesIdle:true,idleSeconds:45};
  } finally { await page.close(); }
};
