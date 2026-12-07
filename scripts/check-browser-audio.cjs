// Decode every browser export in real Chrome, including loop and short cue timing.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'../tmp/browser-tools/node_modules/playwright');
const root=path.resolve(__dirname,'..');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage();
  await page.route('https://audio.local/**',route=>{
   const url=new URL(route.request().url());
   if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:'Audio export check'});
   const file=path.resolve(root,'.'+url.pathname);
   if(!file.startsWith(path.join(root,'static')+path.sep)||!fs.existsSync(file))return route.fulfill({status:404,body:''});
   return route.fulfill({path:file});
  });
  await page.goto('https://audio.local/');
  const exports=JSON.parse(fs.readFileSync(path.join(root,'static/browser-audio.json'),'utf8'));
  const decoded=await page.evaluate(async entries=>{
   const context=new AudioContext(),results=[];
   for(const entry of entries){
    const response=await fetch('/static/'+entry.file);
    if(!response.ok)throw Error(entry.file);
    const buffer=await context.decodeAudioData(await response.arrayBuffer());
    results.push({file:entry.file,seconds:buffer.duration,channels:buffer.numberOfChannels,
     driftMs:Math.abs(buffer.duration-entry.frames/entry.sample_rate)*1000});
   }
   await context.close();return results;
  },Object.values(exports));
  for(const result of decoded){assert(result.driftMs<=5,result.file+' timing drift: '+result.driftMs);assert.equal(result.channels,Object.values(exports).find(e=>e.file===result.file).channels);}
  const summary={clips:decoded.length,maxDriftMs:Math.max(...decoded.map(r=>r.driftMs)),decoded};
  fs.mkdirSync(path.join(root,'tmp'),{recursive:true});
  fs.writeFileSync(path.join(root,'tmp/browser-audio-decoded.json'),JSON.stringify(summary,null,2));
  console.log(JSON.stringify({clips:summary.clips,maxDriftMs:summary.maxDriftMs}));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
