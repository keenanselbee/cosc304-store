// Local component regressions. No database, live accounts or live resets.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('../tmp/browser-tools/node_modules/playwright');
const root=path.resolve(__dirname,'..');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--autoplay-policy=no-user-gesture-required']});
 try {
  const page=await browser.newPage({viewport:{width:1200,height:800}}),errors=[],actions=[];
  page.on('pageerror',error=>{errors.push(error.message);console.error(error.message)});page.on('dialog',dialog=>dialog.accept());
  const state={generation:1,revision:1,me:{id:'customer:1'},settings:{},next_settings:{},roster:[],admin:{}};
  await page.route('https://feedback.local/**',route=>{
   const url=new URL(route.request().url());
   if(url.pathname==='/state'||url.pathname==='/action'){
    if(url.pathname==='/action')actions.push(route.request().postDataJSON());
    const current={...state,server_time:Date.now()};
    return route.fulfill({json:url.pathname==='/action'?{status:'applied',state:current}:current});
   }
   if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:`
    <script id="auction-live-config" type="application/json">${JSON.stringify({is_admin:true,actor_id:'customer:1',state_url:'/state',action_url:'/action',csrf:'fixture'})}</script>
    <button data-auction-action="reset_room">Reset auction room</button><p id="auction-admin-status"></p>
    <script src="/static/js/auction-live.js"></script>`});
   const file=path.resolve(root,'.'+url.pathname);
   return file.startsWith(path.join(root,'static')+path.sep)&&fs.existsSync(file)
    ?route.fulfill({path:file}):route.fulfill({status:404,body:''});
  });
  await page.goto('https://feedback.local/');
  await page.waitForFunction(()=>!document.querySelector('[data-auction-action]').disabled,null,{timeout:5000}).catch(async error=>{console.error(await page.locator('#auction-admin-status').innerText());throw error});
  assert.equal(await page.locator('#auction-admin-status').innerText(),'');
  await page.getByRole('button',{name:'Reset auction room'}).click();
  await page.waitForFunction(()=>document.querySelector('#auction-admin-status').textContent==='Control applied.');
  assert.equal(actions.length,1);assert.equal(actions[0].action,'reset_room');
  assert(await page.getByRole('button',{name:'Reset auction room'}).isEnabled());

  const css=['auction-room','auction-audience','auction-gruk','auction-finale','auction-live']
   .map(name=>fs.readFileSync(path.join(root,'static/css',name+'.css'),'utf8')).join('\n');
  await page.setContent(`<style>${css}</style><style>.auction-room{position:relative;width:1000px;height:500px}.audience-person{width:70px;height:100px}.hud-bid{position:fixed;left:0;top:0;z-index:999} .hud-balance{width:180px}</style>
   <button class="hud-bid">Bid</button><div class="auction-room is-host-visible" data-live="true">
    <span class="audience-name auction-host-name is-self">Gruk</span>
    <div class="audience-person is-winner is-cursed"></div><div class="gruk-layer is-winner is-cursed"></div>
    <span class="audience-name is-winner is-cursed" id="cursed-name">Karr</span></div>
   <div class="hud-balance"><small>Gruk's balance</small><strong class="hud-amount">540 <img src="https://feedback.local/static/images/elf-ear-bloody.webp" alt=""></strong></div>`);
  await page.mouse.move(1100,750);
  const center=()=>page.locator('.auction-host-name').evaluate(el=>{const r=el.getBoundingClientRect();return r.x+r.width/2});
  const before=await center();await page.locator('.hud-bid').hover();await page.waitForTimeout(250);
  const after=await center();assert(Math.abs(after-before)<.1,'Host name stays centered during hover');
  for(const stage of ['', 'is-finale', 'is-finale is-finale-dark']){
   await page.locator('.auction-room').evaluate((el,stage)=>el.className='auction-room is-host-visible '+stage,stage);
   const style=await page.locator('.audience-person').evaluate(el=>getComputedStyle(el).filter);
   assert(style.includes('255, 94, 120')&&!style.includes('255, 212, 92'),style);
  }
  assert.equal(await page.locator('.gruk-layer').evaluate(el=>getComputedStyle(el).getPropertyValue('--gruk-glow-color').trim()),'#ff4165');
  assert.equal(await page.locator('.hud-amount').evaluate(el=>getComputedStyle(el).translate),'3px');
  await page.screenshot({path:path.join(root,'tmp/auction-feedback-components.png')});

  await page.setContent('<div class="store-frame"><div id="shop-shutter"></div></div><button id="shop-sound-toggle" data-sound-toggle>Sound</button>');
  await page.evaluate(()=>{
   window.shopVoice={stop(){},setMuted(){},snapshot:()=>({running:true})};window.shutterStarts=[];
   const original=AudioContext.prototype.createBufferSource;
   AudioContext.prototype.createBufferSource=function(){const source=original.call(this),start=source.start.bind(source),ctx=this;
    source.start=(at,offset)=>{shutterStarts.push({scheduled:at,contextNow:ctx.currentTime,performanceNow:performance.now(),offset});return start(at,offset)};return source;};
   window.shutterMotion=null;const el=document.querySelector('#shop-shutter'),animate=el.animate.bind(el);
   el.animate=(frames,options)=>{window.shutterMotion={created:performance.now(),duration:options.duration,delay:options.delay};return animate(frames,options)};
  });
  await page.addScriptTag({url:'https://feedback.local/static/js/shop-shutter.js'});
  await page.evaluate(()=>shopShutter.prepareAudio());await page.waitForTimeout(400);
  await page.evaluate(()=>shopShutter.close());
  const shutter=await page.evaluate(()=>({sound:shutterStarts[0],motion:shutterMotion,baseLatency:shopShutter.context.baseLatency,outputLatency:shopShutter.context.outputLatency}));
  assert(shutter.sound);assert.equal(shutter.motion.duration,1915);assert.equal(shutter.motion.delay,50);
  const scheduledDelta=shutter.motion.created-shutter.sound.performanceNow+shutter.motion.delay-(shutter.sound.scheduled-shutter.sound.contextNow)*1000;
  assert(Math.abs(scheduledDelta)<80,'Shutter starts should share the same short scheduling lead');
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({shopResetWorks:true,hostCenterDelta:after-before,curseOverridesGold:true,balanceShift:3,shutterSchedulingDeltaMs:scheduledDelta,shutter,errors},null,2));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1});
