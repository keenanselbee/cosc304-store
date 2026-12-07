// A few public GETs only. No customer creation, bids, resets or cache purge.
const fs=require('node:fs');
(async()=>{
  const results=[];
  for(const asset of ['/static/images/auction/backgrounds/auction-room.webp',
    '/static/audio/auction/thundergrumble-introduction.mp3',
    '/static/audio/auction/thundergrumble-introduction.wav']){
    for(let attempt=1;attempt<=2;attempt++){
      const started=performance.now(),response=await fetch('https://gruk.bid'+asset,{signal:AbortSignal.timeout(20000)});
      const bytes=(await response.arrayBuffer()).byteLength;
      results.push({asset,attempt,status:response.status,bytes,ms:performance.now()-started,
        cacheControl:response.headers.get('cache-control'),cdnStatus:response.headers.get('cf-cache-status'),
        age:response.headers.get('age'),type:response.headers.get('content-type'),server:response.headers.get('server')});
    }
  }
  const report={scope:'Current public gruk.bid through normal DNS/HTTPS, six ordinary asset GETs, not a live load test',results};
  fs.writeFileSync('tmp/public-media-cache.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
})().catch(error=>{console.error(error.message);process.exitCode=1;});
