// Playwright preview script. Uses an accepted local /auction session.
// Injects temporary HTML/CSS only; reloading restores the actual page.
async page => {
  const directory = 'C:/Google Drive/Education/COSC 304/repositories/cosc304-store/assets/design/mockups/auction-bottom-bar';
  const ear = '<img src="/static/images/elf-ear-bloody.png" alt="ears">';
  const amount = value => `<span class="hud-amount">${value}${ear}</span>`;
  const item = '<div class="hud-item"><small>On the block</small><strong>Nightmare Heart</strong></div>';
  const leader = `<div class="hud-leader"><small>Highest bid · Vesh</small><strong>${amount(35)}</strong></div>`;
  const timer = '<div class="hud-timer"><small>Time left</small><strong>00:12</strong></div>';
  const balance = `<div class="hud-balance"><small>Your balance</small><strong>${amount(287)}</strong></div>`;
  const bid = `<button class="hud-bid" type="button">Bid ${amount(40)}</button>`;
  const tools = '<div class="hud-tools"><button type="button">Winnings <span>2</span></button><button type="button">Bidders <span>34</span></button><button class="hud-pause" type="button">Pause motion</button></div>';
  const variants = [
    {id:'01-compact-timber',type:'compact',height:104,html:`${item}${leader}${timer}${balance}${bid}${tools}`},
    {id:'02-parchment-ledger',type:'ledger',height:138,html:`<div class="hud-primary">${item}${leader}${timer}${balance}${bid}</div><div class="hud-secondary"><span>Your latest bid: <b>20 ears</b> · Outbid</span><span>Recent bids: <b>Vesh 35</b> &nbsp;·&nbsp; Thrak 30 &nbsp;·&nbsp; You 20</span>${tools}</div>`},
    {id:'03-centered-bid',type:'centered',height:126,html:`<div class="hud-item-group">${item}<span class="hud-current">Highest bid: <b>Vesh · 35 ears</b></span></div><div class="hud-action-group">${timer}<div>${bid}<span class="hud-hint">Your latest bid: 20 ears · Outbid</span></div>${balance}</div>${tools}`}
  ];
  const css = `
    .auction-panel { display:flex; flex-direction:column; }
    .auction-room { flex:1; min-height:0; height:auto; }
    .utility-controls { display:none; }
    .auction-hud { flex:none; height:var(--hud-height); color:#f8e5bd; background:#332012 url('/static/images/wood-background.png') center/650px; border-top:3px solid #93612b; box-shadow:inset 0 2px #d1a55d77,inset 0 -2px #100805; padding:16px 22px; position:relative; z-index:2; font:18px/1.3 Georgia,serif; }
    .auction-hud small { display:block; font-size:14px; letter-spacing:.03em; color:#d0b68c; margin-bottom:7px; }
    .auction-hud strong { display:block; font-size:26px; line-height:1.15; color:#fff0ce; white-space:nowrap; }
    .auction-hud .hud-item strong { font-size:28px; }
    .hud-amount { display:inline-flex; align-items:center; gap:7px; white-space:nowrap; }
    .hud-amount img { width:21px; height:30px; object-fit:contain; }
    .auction-hud button { color:#f6dfae; background:#29180de6; border:1px solid #98713e; border-radius:4px; padding:9px 12px; font:700 16px/1.2 Georgia,serif; white-space:nowrap; box-shadow:inset 0 1px #e3bc6b33,0 2px 3px #0005; }
    .auction-hud .hud-bid { min-height:58px; padding:10px 24px; display:flex; align-items:center; justify-content:center; gap:10px; background:linear-gradient(#62751d,#394c09); border:2px solid #c3a454; color:#fff2cd; font-size:26px; box-shadow:inset 0 1px #e1d27e99,0 3px 5px #0006; }
    .hud-bid .hud-amount img { width:26px; height:36px; }
    .hud-timer strong { font-variant-numeric:tabular-nums; color:#f0c968; }
    .hud-tools { display:grid; grid-template-columns:repeat(2,max-content); align-items:center; justify-content:end; gap:6px 8px; }
    .hud-tools button span { color:#f5ce75; margin-left:5px; }
    .auction-hud .hud-pause { grid-column:1 / -1; justify-self:end; font-size:13px; background:none; border-color:transparent; box-shadow:none; padding:3px 6px; font-weight:normal; color:#cdb995; }
    .compact { display:grid; grid-template-columns:1.55fr 1fr .65fr .85fr 1fr 1.25fr; align-items:center; gap:22px; }
    .compact .hud-tools { max-width:270px; justify-self:end; }
    .compact .hud-leader,.compact .hud-balance { border-left:1px solid #a5793c66; padding-left:20px; }
    .ledger { padding:0; background:#eed9b0 url('/static/images/parchment-background.png') center/800px; color:#432510; border-top-color:#9e7137; }
    .ledger .hud-primary { display:grid; grid-template-columns:1.65fr 1fr .7fr 1fr 1.05fr; align-items:center; gap:24px; padding:14px 24px 12px; }
    .ledger small { color:#795a37; margin-bottom:4px; }
    .ledger strong { color:#432510; }
    .ledger .hud-timer strong { color:#7f3f12; }
    .ledger .hud-secondary { display:flex; align-items:center; justify-content:space-between; gap:20px; padding:9px 24px; border-top:1px solid #98744266; font-size:15px; background:#b28b4730; }
    .ledger .hud-tools { display:flex; flex-wrap:nowrap; gap:12px; }
    .ledger .hud-tools button { background:transparent; border:0; padding:0; color:#523113; box-shadow:none; font-size:15px; }
    .ledger .hud-tools button span { color:#523113; }
    .ledger .hud-tools .hud-pause { color:#795a37; font-size:13px; }
    .centered { display:grid; grid-template-columns:1fr 1.5fr 1fr; align-items:center; gap:24px; padding:16px 26px; background:#25180f url('/static/images/wood-background.png') center/650px; }
    .hud-current { display:block; margin-top:8px; color:#d7bd94; font-size:16px; }
    .hud-action-group { display:grid; grid-template-columns:1fr 1.7fr 1fr; align-items:center; gap:20px; text-align:center; }
    .centered .hud-bid { width:100%; }
    .hud-hint { display:block; color:#ceb488; font-size:13px; margin-top:6px; white-space:nowrap; }
    .centered .hud-tools { max-width:270px; justify-self:end; }
    .centered .hud-timer strong { font-size:30px; }
  `;
  const originalViewport = page.viewportSize();
  const results = [];
  try {
    await page.setViewportSize({width:1920,height:1200});
    await page.emulateMedia({reducedMotion:'reduce'});
    for (const variant of variants) {
      await page.goto('http://localhost/auction');
      await page.waitForFunction(()=>document.querySelector('#auction-room.is-ready'));
      await page.addStyleTag({content:css});
      await page.evaluate(v=>{
        document.querySelector('.auction-hud')?.remove();
        const hud=document.createElement('section');
        hud.className='auction-hud '+v.type;
        hud.style.setProperty('--hud-height',v.height+'px');
        hud.setAttribute('aria-label','Auction controls — static design preview');
        hud.innerHTML=v.html;
        document.querySelector('.auction-panel').append(hud);
      },variant);
      await page.evaluate(async()=>{
        await Promise.all([...document.querySelectorAll('.auction-hud img')].map(i=>i.decode()));
        await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      });
      await page.screenshot({path:directory+'/'+variant.id+'.png'});
      await page.locator('.auction-hud').screenshot({path:directory+'/'+variant.id+'-bar.png'});
      results.push(await page.evaluate(id=>{
        const hud=document.querySelector('.auction-hud'),room=document.querySelector('#auction-room');
        return {id,hudHeight:hud.getBoundingClientRect().height,roomHeight:room.getBoundingClientRect().height,barOverflow:hud.scrollWidth>hud.clientWidth,pageOverflow:document.documentElement.scrollHeight>innerHeight};
      },variant.id));
    }
  } finally {
    await page.setViewportSize(originalViewport);
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.goto('http://localhost/auction');
  }
  return results;
}
