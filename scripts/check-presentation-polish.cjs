// Local browser checks using production CSS/JS and artwork, without SQL or live writes.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const {chromium} = require('../tmp/browser-tools/node_modules/playwright');
const root = path.resolve(__dirname, '..');
const source = name => fs.readFileSync(path.join(root, 'static/js', name), 'utf8');
(async () => {
  const browser = await chromium.launch({channel:'chrome', headless:true, args:['--autoplay-policy=no-user-gesture-required']});
  try {
    const page = await browser.newPage({viewport:{width:1576,height:1190}}), errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('https://polish.local/**', route => {
      const url = new URL(route.request().url()), file = path.resolve(root, '.' + url.pathname);
      if (url.pathname === '/') return route.fulfill({contentType:'text/html',body:'<!doctype html><html><body></body></html>'});
      return file.startsWith(path.join(root,'static') + path.sep) && fs.existsSync(file)
        ? route.fulfill({path:file}) : route.fulfill({status:404,body:''});
    });
    await page.goto('https://polish.local/');
    await page.setContent(`<link rel="stylesheet" href="/static/css/shop.css"><main class="content-panel" style="margin:20px;padding:24px">
      <h1>Loot</h1><h2>Auction winnings</h2><div class="auction-deed-gallery">${Array.from({length:7},(_,i)=>
        `<article class="auction-deed-card"><a href="#deed-${i}" aria-label="Open deed ${i+1}"><img src="/static/images/auction/deeds/thundergrumble-v1.png" alt="Thundergrumble deed"></a></article>`).join('')}</div></main>`);
    await page.locator('img').first().evaluate(img=>img.decode());
    const columns = () => page.locator('.auction-deed-gallery').evaluate(el=>getComputedStyle(el).gridTemplateColumns.split(' ').length);
    assert.equal(await columns(),5);
    await page.keyboard.press('Tab');
    assert.equal(await page.evaluate(()=>document.activeElement.tagName),'A');
    await page.screenshot({path:path.join(root,'tmp/loot-five-columns.png')});
    await page.setViewportSize({width:390,height:844});
    assert.equal(await columns(),1);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.setViewportSize({width:1400,height:900});

    await page.setContent(`<link rel="stylesheet" href="/static/css/auction-gruk.css">
      <style>body{margin:0}.room-scene{position:relative;width:1400px;height:788px}.room-background{width:100%;height:100%}
      .auction-host-name{position:absolute;color:#efd27c;background:#21170e;padding:3px 6px;font:18px Georgia}</style>
      <div id="auction-room" class="auction-room is-host-visible" data-live="true"><div class="room-scene">
      <img class="room-background" src="/static/images/auction/backgrounds/auction-room.webp"><span class="auction-host-name">Gruk</span></div></div>`);
    await page.addScriptTag({content:source('auction-gruk.js')});
    await page.evaluate(()=>auctionGruk.ready);
    await page.waitForFunction(()=>auctionGruk.hasPose('duck-a')&&auctionGruk.hasPose('sold-b'));
    const anchor = () => page.locator('.auction-host-name').evaluate(el=>{const r=el.getBoundingClientRect();return {x:r.x+r.width/2,bottom:r.bottom};});
    const baseline = await anchor();
    for (const action of ['entrance','bid','host-bid','sold']) {
      await page.evaluate(action=>auctionGruk.play(action,'left'),action);
      // Freeze each animation's endpoint before its waiting-pose cleanup can mask a shift.
      await page.waitForTimeout(action==='sold'?500:20);
      await page.evaluate(()=>{
        for(const el of document.querySelectorAll('.gruk-motion,.auction-host-name'))
          for(const animation of el.getAnimations()) {animation.pause();animation.currentTime=animation.effect.getTiming().duration;}
      });
      const current = await anchor();
      assert(Math.abs(current.x-baseline.x)<.1,action+' must preserve horizontal centering');
      assert(Math.abs(current.bottom-baseline.bottom)<.1,action+' must preserve the label bottom anchor');
    }
    await page.evaluate(()=>auctionGruk.play('scared-hold'));
    assert.equal(await page.locator('.gruk-motion').getAttribute('data-pose'),'duck-a');
    assert.equal(await page.locator('.gruk-motion').evaluate(el=>getComputedStyle(el).transform),'none');
    await page.screenshot({path:path.join(root,'tmp/gruk-scared-nameplate.png')});
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.waitForTimeout(50); // Let the preference-change reset finish before the new cue.
    await page.evaluate(()=>auctionGruk.play('scared-hold'));
    assert.equal(await page.locator('.gruk-motion').getAttribute('data-pose'),'duck-a');
    assert.equal(await page.locator('.gruk-motion').evaluate(el=>el.getAnimations().length),0);
    await page.emulateMedia({reducedMotion:'no-preference'});

    // Cached first pose change, followed by a slow-decode fallback: the old face
    // must remain visible until its replacement can paint.
    const aftermathSource = source('shop-aftermath.js');
    async function aftermath(delayed) {
      await page.goto('https://polish.local/');
      await page.setContent(`<link rel="stylesheet" href="/static/css/shop.css"><div class="shop-scene">
        <div class="speech-bubble"><p id="gruk-quote"></p></div></div><button id="talk-to-gruk">Talk to Gruk</button>
        <div class="shop-filters"></div><div id="gruk-dialogue" hidden></div><div id="gruk-announcement"></div><div class="renovation-notice"></div>`);
      await page.evaluate(async delayed=>{
        document.documentElement.classList.add('is-renovations');
        for(const pose of ['resting','speaking']) {const img=new Image();img.src=`/static/images/gruk-aftermath-${pose}.webp`;await img.decode();}
        window.shopVoice={speak(){},duration:()=>0,stop(){}};window.shopShutter={close:async()=>{}};
        if(delayed){
          const decode=HTMLImageElement.prototype.decode;
          HTMLImageElement.prototype.decode=function(){const ready=decode.call(this);return this.src.includes('-speaking.')
            ?ready.then(()=>new Promise(resolve=>{window.finishSpeakingDecode=resolve;})):ready;};
        }
      },delayed);
      await page.clock.install();
      await page.addScriptTag({content:aftermathSource});
      await page.evaluate(()=>{void shopAftermath.start();});
      await page.waitForFunction(()=>document.querySelector('.aftermath-gruk-resting')?.complete);
      if (delayed) await page.waitForFunction(()=>typeof finishSpeakingDecode==='function');
      else await page.evaluate(()=>shopAftermath.prepare());
      await page.clock.runFor(delayed?5200:700);
    }
    await aftermath(false);
    const poses = await page.locator('.aftermath-gruk img').evaluateAll(images=>images.map(img=>({ready:img.complete&&img.naturalWidth>0,opacity:getComputedStyle(img).opacity,transition:getComputedStyle(img).transitionDuration})));
    assert(poses.every(pose=>pose.ready&&pose.transition==='0s'));
    assert.deepEqual(poses.map(pose=>pose.opacity),['0','1']);
    await page.screenshot({path:path.join(root,'tmp/aftermath-first-pose.png')});
    await aftermath(true);
    assert.equal(await page.locator('.aftermath-gruk').evaluate(el=>el.classList.contains('is-speaking')),false);
    await page.evaluate(()=>finishSpeakingDecode());
    await page.clock.runFor(4800);
    assert.equal(await page.locator('.aftermath-gruk').evaluate(el=>el.classList.contains('is-speaking')),true);
    await page.clock.resume();

    await page.goto('https://polish.local/');
    await page.setContent('<p id="gruk-quote"></p>');
    await page.addScriptTag({content:source('shop-speech-plan.js')});
    await page.addScriptTag({content:source('shop-voice.js')});
    await page.waitForFunction(()=>shopVoice.snapshot().samples===16);
    const voice = await page.evaluate(()=>{
      const text='Somewhere else. Not today.';
      return {tired:shopVoice.plan(text,'tired'),old:shopVoice.plan(text,'dismissive'),ms:shopVoice.duration(text,'tired')};
    });
    assert.equal(voice.tired.text,'Somewhere else. Not today.');
    assert(voice.tired.duration>voice.old.duration*1.5);
    assert.equal(voice.ms,voice.tired.duration*1000);
    assert(voice.tired.events.every(event=>event.playbackRate<1&&event.id.startsWith('gruk-')));
    for(let i=1;i<voice.tired.events.length;i++)assert(voice.tired.events[i].at>=voice.tired.events[i-1].at+voice.tired.events[i-1].duration);
    await page.evaluate(()=>{
      const create=AudioContext.prototype.createBufferSource;
      AudioContext.prototype.createBufferSource=function(){const node=create.call(this),start=node.start.bind(node);node.start=(...args)=>{window.voiceBuffer=node.buffer;window.voiceBufferDuration=node.buffer.duration;return start(...args);};return node;};
      shopVoice.unlock();
    });
    await page.waitForFunction(()=>shopVoice.snapshot().running);
    await page.evaluate(()=>shopVoice.speak('Somewhere else. Not today.','tired'));
    await page.waitForFunction(()=>window.voiceBufferDuration>0);
    assert(Math.abs(await page.evaluate(()=>voiceBufferDuration)-voice.tired.duration)<.001);
    const preview = await page.evaluate(()=>({rate:voiceBuffer.sampleRate,samples:Array.from(voiceBuffer.getChannelData(0))}));
    const wav=Buffer.alloc(44+preview.samples.length*2);
    wav.write('RIFF',0);wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);wav.writeUInt32LE(16,16);
    wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);wav.writeUInt32LE(preview.rate,24);wav.writeUInt32LE(preview.rate*2,28);
    wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(wav.length-44,40);
    preview.samples.forEach((sample,i)=>wav.writeInt16LE(Math.round(Math.max(-1,Math.min(1,sample))*32767),44+i*2));
    fs.writeFileSync(path.join(root,'tmp/gruk-tired-farewell.wav'),wav);
    await page.evaluate(()=>shopVoice.stop());
    const flow = await require('./check-aftermath-flow.cjs')(browser,aftermathSource);
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({desktopColumns:5,mobileColumns:1,animatedNameAnchorStable:true,scaredPose:'duck-a',cachedPoseSwap:true,slowDecodeKeepsOldPose:true,farewellSeconds:voice.tired.duration,previousSeconds:voice.old.duration,flow,errors},null,2));
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1});
