// Isolated browser component check, without accounts, SQL, bids or live requests.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || '../tmp/browser-tools/node_modules/playwright');
const root=path.resolve(__dirname,'..');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--autoplay-policy=no-user-gesture-required']});
 try {
  const page=await browser.newPage({viewport:{width:1100,height:800}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('http://sound.local/**',route=>{
   const url=new URL(route.request().url());
   if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:`
    <link rel="stylesheet" href="/static/css/auction-items.css"><link rel="stylesheet" href="/static/css/popups.css">
    <style>body{background:#161c25;color:wheat;font:18px Georgia}#auction-room .auction-item{position:relative;left:0;top:0;transform:none;width:230px;height:230px}.necronomicon-art{width:230px}img{max-width:100%}.gold-popup{position:relative;width:430px;padding:25px;margin:20px;display:inline-block;vertical-align:top}.portraits img{width:240px}.portraits{background:#151c26}</style>
    <div id="auction-room"><div class="auction-item has-speaking-art" data-item-slug="necronomicon"><div class="necronomicon-art"><img class="auction-item-art" src="/static/images/auction/items/necronomicon.webp"><img class="necronomicon-mouth" src="/static/images/auction/items/necronomicon-speaking.webp"></div></div></div>
    <p id="caption"></p><div class="gold-popup"><h2>No bids - item unsold</h2><button class="button button-primary">Return to auction</button><p>Smooth gold frame</p></div>
    <div class="portraits"><img src="/static/images/auction/gruk/dark/waiting-a.webp"></div>
    <script>window.AudienceAudio=class{setRoster(){}async start(){this.running=true}stop(){this.running=false}react(){}endReaction(){}snapshot(){return {}}};window.played=[];window.pans=[];const make=AudioContext.prototype.createBufferSource;AudioContext.prototype.createBufferSource=function(){const s=make.call(this),start=s.start.bind(s),stop=s.stop.bind(s),r={source:s};s.start=(at)=>{r.at=at;r.seconds=s.buffer.duration;window.played.push(r);return start(at)};s.stop=(at)=>{r.stopAt=at??this.currentTime;return stop(at)};return s};const pan=AudioContext.prototype.createStereoPanner;AudioContext.prototype.createStereoPanner=function(){const p=pan.call(this);window.pans.push(p);return p};</script>
    <script src="/static/js/auction-mouth.js"></script><script src="/static/js/auction-bid-plan.js"></script><script src="/static/js/auction-audio.js"></script>`});
   const file=path.resolve(root,'.'+decodeURIComponent(url.pathname));
   if(!['static','tmp'].some(dir=>file.startsWith(path.join(root,dir)+path.sep))||!fs.existsSync(file))return route.fulfill({status:404,body:''});
   return route.fulfill({path:file});
  });
  await page.goto('http://sound.local/');
  await page.evaluate(async()=>{auctionAudio.update({phase:'bidding',roster:[],round:{item:{slug:'necronomicon'}}});await auctionAudio.unlock();});
  await page.waitForFunction(()=>{const a=auctionAudio.snapshot();return a.unlocked&&!a.fetching&&!a.queued});
  const lines=JSON.parse(fs.readFileSync(path.join(root,'static/audio/auction/manifest.json'),'utf8')).lines.filter(l=>l.item_slug==='necronomicon'&&l.speaker==='Necronomicon');
  for(const line of lines){
   await page.evaluate(line=>{document.querySelector('#caption').textContent=line.text;document.querySelector('#auction-room').dispatchEvent(new CustomEvent('auction-cue',{detail:{id:line.id,type:'dialogue',text:line.text,speaker:line.speaker,item_slug:line.item_slug}}));},line);
   await page.waitForFunction(id=>auctionAudio.snapshot().voiceId===id,line.id);
   assert.equal(await page.locator('.necronomicon-mouth').evaluate(e=>e.getAnimations()[0].effect.getTiming().duration),line.seconds*1000);
   await page.evaluate(()=>auctionAudio.stopVoice());
   assert.equal(await page.locator('.necronomicon-mouth').evaluate(e=>e.getAnimations().length),0);
  }
  // Exercise the authored sheep sequence and then its real audio lookup. A
  // generic Gruk cue cannot match the Sheep Gruk recordings, even when warm.
  const manifest=JSON.parse(fs.readFileSync(path.join(root,'static/audio/auction/manifest.json'),'utf8'));
  const sheep=manifest.lines.filter(line=>line.speaker==='Sheep Gruk'&&line.item_slug==='wabbajack');
  const source=fs.readFileSync(path.join(root,'static/js/auction-live.js'),'utf8');
  const staff=source.slice(source.indexOf('  function playStaffCelebration('),source.indexOf('  function playDragonCelebration('));
  const scheduled=[],spoken=[],classes={add(){},remove(){}};
  require('node:vm').runInNewContext(staff+';playStaffCelebration(item);',{
   item:{lines:sheep},soldLines:item=>item.lines,$:()=>({style:{}}),artworkReady:()=>true,
   playMagicSequence(){},window:{},room:{classList:classes},resetEffects(){},
   schedule:(delay,fn)=>scheduled.push({delay,fn}),speak:(text,options)=>spoken.push({text,...options}),
  });
  for(const cue of scheduled.filter(cue=>[1800,3600].includes(cue.delay)))cue.fn();
  assert.equal(spoken.length,2);
  await page.evaluate(async()=>{auctionAudio.update({phase:'celebration',roster:[],round:{item:{slug:'wabbajack'}}});await auctionAudio.unlock();});
  await page.waitForFunction(()=>{const a=auctionAudio.snapshot();return !a.fetching&&!a.queued});
  for(const [index,cue] of spoken.entries()){
   const clip=sheep.find(line=>line.text===cue.text&&line.speaker===cue.speaker);assert(clip,'Authored speaker must match the recording');
   await page.evaluate(({cue,index})=>document.querySelector('#auction-room').dispatchEvent(new CustomEvent('auction-cue',{
    detail:{...cue,id:'sheep-test-'+index,type:'dialogue',item_slug:'wabbajack'}})),{cue,index});
   await page.waitForFunction(id=>auctionAudio.snapshot().voiceId===id,clip.id);
   await page.evaluate(()=>auctionAudio.stopVoice());
  }
  await page.evaluate(async()=>{auctionAudio.update({phase:'celebration',roster:[],round:{item:{slug:'astral-prism'}}});await auctionAudio.unlock();});
  await page.waitForFunction(()=>{const a=auctionAudio.snapshot();return !a.fetching&&!a.queued});
  const spellCue=(text,id,windowMs)=>({id,type:'dialogue',item_slug:'astral-prism',speaker:'Necronomicon',text,voice_window_ms:windowMs});
  await page.evaluate(cue=>{window.played=[];document.querySelector('#auction-room').dispatchEvent(new CustomEvent('auction-cue',{detail:cue}));},spellCue('BREAK.','spell-break-test',1650));
  await page.waitForFunction(()=>auctionAudio.snapshot().voiceId==='astral-prism-spell-book-break');
  await page.waitForTimeout(1100);
  await page.evaluate(cue=>document.querySelector('#auction-room').dispatchEvent(new CustomEvent('auction-cue',{detail:cue})),spellCue('UNMAKE.','spell-unmake-test',1900));
  await page.waitForFunction(()=>auctionAudio.snapshot().voiceId==='astral-prism-spell-book-unmake');
  const spell=await page.evaluate(()=>played.map(p=>({at:p.at,seconds:p.seconds,stopAt:p.stopAt})));
  assert.equal(spell.length,2);assert(spell[1].at>=spell[0].at+spell[0].seconds-.02,'UNMAKE must let BREAK finish');
  assert(spell[0].stopAt==null||spell[0].stopAt>=spell[0].at+spell[0].seconds-.02);
  await page.evaluate(()=>auctionAudio.stopVoice());
  await page.evaluate(cue=>{window.played=[];document.querySelector('#auction-room').dispatchEvent(new CustomEvent('auction-cue',{detail:cue}));},spellCue('UNMAKE.','expired-spell-test',200));
  await page.waitForTimeout(50);assert.equal(await page.evaluate(()=>played.length),0,'Expired speech must not spill into the next line');
  const cue={id:'sale:paired-fire',type:'sale_impact',duration_ms:2450};
  await page.evaluate(cue=>{window.played=[];document.querySelector('#auction-room').dispatchEvent(new CustomEvent('auction-cue',{detail:cue}));},cue);
  await page.waitForFunction(()=>played.length===2);
  const pair=await page.evaluate(()=>({times:played.map(x=>x.at),durations:played.map(x=>x.seconds),pans:pans.slice(-2).map(p=>p.pan.value)}));
  assert.equal(pair.times[0],pair.times[1]);assert.notEqual(pair.durations[0],pair.durations[1]);assert.equal(pair.pans[0],-pair.pans[1]);
  await page.evaluate(cue=>document.querySelector('#auction-room').dispatchEvent(new CustomEvent('auction-cue',{detail:cue})),cue);
  assert.equal(await page.evaluate(()=>played.length),2);
  await page.evaluate(()=>auctionAudio.setMuted(true));
  assert(await page.evaluate(()=>played.every(p=>p.stopAt< p.at+1)));
  await page.evaluate(()=>{document.querySelector('#auction-room').dispatchEvent(new CustomEvent('auction-cue',{detail:{id:'muted-fire',type:'sale_impact',duration_ms:2450}}));});
  assert.equal(await page.evaluate(()=>played.length),2);
  await page.emulateMedia({reducedMotion:'reduce'});
  // Let the matchMedia change event cancel the previous mouth animation first.
  await page.waitForTimeout(50);
  await page.evaluate(line=>auctionMouth.speak(line),lines[0]);
  const frames=await page.locator('.necronomicon-mouth').evaluate(e=>e.getAnimations()[0].effect.getKeyframes());assert(frames.every(f=>f.opacity==='1'));
  await page.evaluate(()=>auctionMouth.stop());
  await page.evaluate(()=>Promise.all([...document.images].map(image=>image.decode())));
  await page.screenshot({path:path.join(root,'tmp/presentation-pass-browser.png'),fullPage:true});
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({sixVoices:true,sheepVoices:true,spellFinishesBothWords:true,expiredSpellSkipped:true,pairedFire:pair,duplicateSuppressed:true,muteStops:true,reducedMotion:true,errors}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
