// Focused rendering check, no server, accounts or bids. Uses the actual class cast.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || '../tmp/browser-tools/node_modules/playwright');
const root = path.resolve(__dirname, '..');
const profiles = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c',
  "import ast,json,pathlib; tree=ast.parse(pathlib.Path('gruk/auction/class_crowd.py').read_text()); values={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('FEATURED','EXTRAS')}; print(json.dumps(values['FEATURED']+[(name,None,None) for name in values['EXTRAS']]))"
], {cwd:root, encoding:'utf8'}));
const roster = ['Vesh','Durn','Zug','Thrak','Karr','Nix','Morg'].map((name,seat)=>({id:`npc:${seat+1}`,kind:'npc',seat,name,present:true}));
roster.push(...profiles.map(([name,visual_seat],index)=>({id:`npc:${index+8}`,kind:'demo',seat:index+7,name,visual_seat,present:true})));
roster.push({id:'customer:1',kind:'customer',seat:49,name:'Recording',present:true});
const tag = process.argv[2] || 'current', output = path.join(root,'tmp',`bidder-nameplates-${tag}`);
fs.mkdirSync(output,{recursive:true});
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  const report={errors:[],cases:[]};
  try {
    const page=await browser.newPage();
    page.on('pageerror',e=>report.errors.push(e.message));
    await page.route('https://names.local/**',route=>{
      const pathname=new URL(route.request().url()).pathname, file=path.resolve(root,'.'+pathname);
      if(pathname==='/')return route.fulfill({contentType:'text/html',body:'<!doctype html><html><body></body></html>'});
      return file.startsWith(path.join(root,'static')+path.sep)&&fs.existsSync(file)
        ? route.fulfill({path:file}) : route.fulfill({status:404,body:''});
    });
    for(const reducedMotion of ['no-preference','reduce']) for(const [width,height] of [[1536,520],[1366,450],[1024,650],[1920,800]]) {
      await page.emulateMedia({reducedMotion});
      await page.setViewportSize({width,height});
      await page.goto('https://names.local/');
      await page.setContent(`<link rel="stylesheet" href="/static/css/auction-room.css"><link rel="stylesheet" href="/static/css/auction-audience.css">
        <style>body{margin:0}.auction-room{height:100vh}.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}</style>
        <div id="auction-room" data-live="true" data-guest-id="customer:1" class="auction-room is-ready"><div class="room-scene">
        <img class="room-background" src="/static/images/auction/backgrounds/auction-room.webp">
        <span class="auction-host-name" style="position:absolute;left:45%;top:23%;color:gold">Gruk</span>
        <img class="auction-item-art" style="position:absolute;left:56%;top:21%;width:5%;height:14%;object-fit:contain" src="/static/images/auction/items/thundergrumble.webp">
        </div></div>`);
      for(const script of ['auction-character-art.js','auction-audience.js'])await page.addScriptTag({path:path.join(root,'static/js',script)});
      await page.evaluate(roster=>auctionAudience.update(roster,'','customer:1',null,null,Date.now(),'nameplate-check'),roster);
      await page.waitForFunction(()=>document.querySelectorAll('.audience-person.has-character-art').length===50);
      await page.waitForTimeout(2300); // Let the authored room reveal finish before screenshots.
      const record={width,height,reducedMotion,missing:[],invalid:[]};report.cases.push(record);
      for(const person of roster) {
        const result=await page.evaluate(async ({roster,id})=>{
          auctionAudience.update(roster.map((p,i)=>({...p,latest_bid:p.id===id?350:5+i*5})),id,'customer:1');
          auctionAudience.bounce(id);
          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
          const figure=document.querySelector(`.audience-person[data-person="${id}"]`), box=figure.getBoundingClientRect();
          const visible=box.top<innerHeight && box.bottom>0 && box.right>0 && box.left<innerWidth;
          const label=document.querySelector(`.audience-name[data-person="${id}"]`);
          const rect=label?.getBoundingClientRect();
          const within=rect&&rect.left>=0&&rect.right<=innerWidth&&rect.top>=0&&rect.bottom<=innerHeight;
          const overlaps=rect&&[...document.querySelectorAll('.audience-name')].some(other=>{
            if(other===label)return false;
            const r=other.getBoundingClientRect();
            return r.left<rect.right&&r.right>rect.left&&r.top<rect.bottom&&r.bottom>rect.top;
          });
          return {visible,label:label?.textContent,seat:figure.dataset.seat,within,overlaps};
        },{roster,id:person.id});
        if(result.visible&&!result.label)record.missing.push({name:person.name,id:person.id,seat:result.seat});
        if(result.visible&&result.label&&(!result.within||result.overlaps||!result.label.includes(person.name+' · 350')))
          record.invalid.push({name:person.name,...result});
        if(person.name==='emma')await page.screenshot({path:path.join(output,`${width}-${reducedMotion}-inner-seat.png`)});
      }
      await page.screenshot({path:path.join(output,`${width}-${reducedMotion}.png`)});
      console.log(JSON.stringify(record));
    }
    fs.writeFileSync(path.join(output,'report.json'),JSON.stringify(report,null,2));
    assert.deepEqual(report.errors,[]);
    assert(report.cases.every(c=>!c.missing.length&&!c.invalid.length),'Every on-screen active bidder needs a readable, unobscured nameplate; see report.json');
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
