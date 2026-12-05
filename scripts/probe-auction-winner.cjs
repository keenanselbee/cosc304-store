// Real winner browser for the guarded, disposable release workload.
const fs=require('node:fs'),path=require('node:path'),https=require('node:https'),http=require('node:http');
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {performance}=require('node:perf_hooks');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||path.resolve(__dirname,'../tmp/browser-tools/node_modules/playwright'));
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));

exports.prepare=async function(fixture,person,onState,onBid){
  const app=fixture.project+'-app-1',certificate='/tmp/winner-check';
  const docker=args=>execFileSync('docker',args,{stdio:['ignore','pipe','pipe']});
  const identity=await person.request('/static/rehearsal-identity.txt');
  assert.equal(identity.text,fixture.project,'Verify the disposable endpoint before browser credentials');
  assert(/^gruk-auction-check-[a-f0-9]{12}$/.test(fixture.project));
  docker(['exec',app,'openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',certificate+'.key',
    '-out',certificate+'.crt','-days','1','-subj','/CN=localhost']);
  const credentials={key:docker(['exec',app,'cat',certificate+'.key']),cert:docker(['exec',app,'cat',certificate+'.crt'])};
  docker(['exec',app,'rm','-f',certificate+'.key',certificate+'.crt']);
  const proxy=https.createServer(credentials,(request,response)=>{
    const upstream=http.request({hostname:'127.0.0.1',port:fixture.port,agent:false,path:request.url,method:request.method,
      headers:{...request.headers,host:request.headers.host,'cf-connecting-ip':'192.0.2.70','x-forwarded-proto':'https'}},result=>{
        response.writeHead(result.statusCode,result.headers);result.pipe(response);
      });
    upstream.on('error',()=>{if(!response.headersSent)response.writeHead(502);response.end();});
    request.pipe(upstream);
  });
  let browser,won;
  const evidence={scope:'Local real browser, normal motion; not public tunnel or presentation laptop',
    image:fixture.image,customer:person.index,limit_ms:500,passed:false,errors:[]};
  const destination=path.resolve('tmp','auction-capacity-winner-'+fixture.project);
  async function close(){
    if(browser)await browser.close();
    proxy.closeAllConnections();await new Promise(resolve=>proxy.close(resolve));
  }
  try{
    await new Promise((resolve,reject)=>{proxy.once('error',reject);proxy.listen(0,'127.0.0.1',resolve);});
    const base='https://localhost:'+proxy.address().port;
    browser=await chromium.launch({channel:process.env.GRUK_BROWSER_CHANNEL||'msedge',headless:true});
    const context=await browser.newContext({viewport:{width:1400,height:900},ignoreHTTPSErrors:true,reducedMotion:'no-preference'});
    await context.addCookies([...person.cookies].map(([name,value])=>({name,value,url:base,secure:true,httpOnly:true,sameSite:'Lax'})));
    const page=await context.newPage();
    page.on('pageerror',error=>evidence.errors.push(error.message));
    page.on('response',async response=>{
      try{
        const route=new URL(response.url()).pathname;
        if(!['/auction/live/state','/auction/live/presence','/auction/live/action'].includes(route))return;
        const body=await response.json();
        if(response.status()!==200){evidence.errors.push(route+': '+response.status());return;}
        const state=body.state||body;
        if(state.result?.award_id&&state.result.winner_id===state.me?.id)won=state.result;
        if(state.me)onState(state);
        if(body.bid_id)onBid(body);
      }catch(error){if(!page.isClosed())evidence.errors.push(error.message);}
    });
    await page.addInitScript(()=>{
      const decoded=new WeakMap(),nativeDecode=HTMLImageElement.prototype.decode;
      HTMLImageElement.prototype.decode=function(...args){
        return nativeDecode.apply(this,args).then(value=>{decoded.set(this,performance.now());return value;});
      };
      window.winnerTiming={popup_visible_at_ms:null,image_visible_at_ms:null,decoded_at_ms:null,ready_at_open:false};
      const visible=element=>{
        if(!element||element.hidden||!element.getBoundingClientRect().width)return false;
        for(let node=element;node instanceof Element;node=node.parentElement){
          const style=getComputedStyle(node);
          if(style.display==='none'||style.visibility==='hidden'||Number(style.opacity)===0)return false;
        }
        return true;
      };
      function sample(){
        const popup=document.querySelector('#auction-result[open]'),image=popup?.querySelector('.auction-award-preview');
        const timing=window.winnerTiming;
        if(visible(popup)&&image){
          const now=performance.now(),ready=decoded.has(image)&&image.complete&&image.naturalWidth>0&&visible(image);
          if(timing.popup_visible_at_ms===null){timing.popup_visible_at_ms=now;timing.ready_at_open=ready;}
          if(ready){timing.image_visible_at_ms=now;timing.decoded_at_ms=decoded.get(image);return;}
        }
        requestAnimationFrame(sample);
      }
      requestAnimationFrame(sample);
    });
    await page.goto(base+'/auction');
    await page.locator('#auction-live-config').waitFor({state:'attached'});
    // Retire this account's setup-only simulated tab; the real page owns presence.
    await person.request('/auction/live/presence',{tab_id:person.tab,visible:false,generation:person.state.generation});
    return {evidence,close,async run(end){
      try{
        const bidAfter=performance.now()+22000;
        let submitted=false,captured=false;
        while(performance.now()<end){
          if(!submitted&&performance.now()>=bidAfter&&person.state.phase==='bidding'){
            // The greatest starting balance can win normally without test grants,
            // altered auction timing, synthetic settlement or an early image GET.
            await page.evaluate(()=>{
              const plus=document.querySelector('.hud-bid-step[data-bid-step="5"]');
              for(let i=0;i<250&&!plus.disabled;i++)plus.click();
              const button=document.querySelector('.hud-bid');
              if(button.disabled)throw Error('Winner bid control is unavailable');
              button.click();
            });
            submitted=true;
          }
          if(await page.evaluate(()=>window.winnerTiming.image_visible_at_ms!==null)){
            await page.screenshot({path:destination+'.png',fullPage:true});captured=true;break;
          }
          await sleep(100);
        }
        const timing=await page.evaluate(()=>window.winnerTiming);
        Object.assign(evidence,timing,{delay_ms:timing.image_visible_at_ms===null||timing.popup_visible_at_ms===null
          ?null:timing.image_visible_at_ms-timing.popup_visible_at_ms,
          award_id:won?.award_id,round_id:won?.round_id});
        evidence.passed=submitted&&won?.winner_id===person.state.me.id
          &&evidence.delay_ms!==null&&evidence.delay_ms<500&&evidence.errors.length===0;
        if(!captured)await page.screenshot({path:destination+'.png',fullPage:true});
      }catch(error){evidence.errors.push(error.message);}
      fs.writeFileSync(destination+'.json',JSON.stringify(evidence,null,2));
    }};
  }catch(error){await close();throw error;}
};
