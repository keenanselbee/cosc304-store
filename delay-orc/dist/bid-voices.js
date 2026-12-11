(() => {
  'use strict';
  const data=window.BID_VOICES, $=id=>document.getElementById(id);
  const buffers=new Map(), nodes=new Set(), timers=new Set();
  let ctx, master, compressor, calls, speech, muted=false, run=0, peakCalls=0;
  function status(text){$('status').textContent=text;}
  function stop() {
    run++;
    for(const timer of timers)clearTimeout(timer);
    timers.clear();
    for(const n of nodes){n.source.onended=null;try{n.source.stop();}catch(_){}n.source.disconnect();n.level.disconnect();}
    nodes.clear();
    document.querySelectorAll('.playing').forEach(el=>el.classList.remove('playing'));
  }
  async function unlock() {
    if(!ctx){
      ctx=new AudioContext();master=ctx.createGain();master.gain.value=data.defaults.master;
      compressor=ctx.createDynamicsCompressor();compressor.threshold.value=-3;compressor.knee.value=3;compressor.ratio.value=12;compressor.attack.value=.003;compressor.release.value=.08;
      calls=ctx.createGain();speech=ctx.createGain();calls.connect(master);speech.connect(master);master.connect(compressor);compressor.connect(ctx.destination);
    }
    calls.gain.value=Number($('call-level').value);speech.gain.value=Number($('speech-level').value);
    await ctx.resume();
  }
  async function load(url) {
    if(!buffers.has(url)){
      const pending=(async()=>{const response=await fetch(url,{signal:AbortSignal.timeout(8000)});if(!response.ok)throw Error('Could not load '+url+'. Refresh and try again.');return ctx.decodeAudioData(await response.arrayBuffer());})();
      buffers.set(url,pending);pending.catch(()=>{if(buffers.get(url)===pending)buffers.delete(url);});
    }
    return buffers.get(url);
  }
  function later(fn,ms){const token=run;const timer=setTimeout(()=>{timers.delete(timer);if(token===run&&!muted&&!document.hidden)fn();},ms);timers.add(timer);}
  function sound(buffer,kind,gain=1,character=null,delay=0) {
    const source=ctx.createBufferSource(),level=ctx.createGain();source.buffer=buffer;level.gain.value=gain;
    source.connect(level);level.connect(kind==='speech'?speech:calls);
    const record={source,level,kind,character,retiring:false};nodes.add(record);
    source.onended=()=>{source.disconnect();level.disconnect();nodes.delete(record);if(character&&![...nodes].some(n=>n.character===character&&!n.retiring))$('card-'+character).classList.remove('playing');};
    source.start(ctx.currentTime+delay);return record;
  }
  function bid(clip,buffer,tap) {
    const voices=[...nodes].filter(n=>n.kind==='call'&&!n.retiring);
    let delay=0;
    if(voices.length>=data.maxBidVoices){
      const old=voices[0];old.retiring=true;old.level.gain.cancelScheduledValues(ctx.currentTime);old.level.gain.setValueAtTime(old.level.gain.value,ctx.currentTime);old.level.gain.linearRampToValueAtTime(0,ctx.currentTime+.012);old.source.stop(ctx.currentTime+.012);delay=.014;
    }
    sound(buffer,'call',1,clip.character,delay);
    peakCalls=Math.max(peakCalls,[...nodes].filter(n=>n.kind==='call'&&!n.retiring).length);
    if(tap){for(const n of nodes)if(n.kind==='tap'){try{n.source.stop();}catch(_){}}sound(tap,'tap',1.5,null,delay);}
    $('card-'+clip.character).classList.add('playing');
  }
  async function preview(profile,mode) {
    stop();const token=run;
    if(muted){status('Unmute to audition.');return;}
    const take=profile?Number($('take-'+profile.id).value):1;
    const chosen=profile?data.clips.find(c=>c.character===profile.id&&c.take===take):null;
    const sequence=mode==='compare'||mode==='contest'?data.profiles.map(p=>data.clips.find(c=>c.character===p.id&&c.take===Number($('take-'+p.id).value))):mode==='takes'?data.clips.filter(c=>c.character===profile.id):[chosen];
    const overlap=mode==='speech'||mode==='contest',withTap=$('with-tap').checked;
    status('Preparing '+(profile?profile.name:'the cast')+'...');
    try {
      await unlock();
      const [clips,voice,tap]=await Promise.all([Promise.all(sequence.map(c=>load(c.url))),overlap?load(data.speech):null,withTap?load(data.tap):null]);
      if(token!==run||muted||document.hidden)return;
      if(voice)sound(voice,'speech');
      const spacing=mode==='contest'?.26:mode==='compare'?1.05:.85,offset=overlap?.65:.025;
      sequence.forEach((clip,index)=>later(()=>{bid(clip,clips[index],tap);const p=data.profiles.find(p=>p.id===clip.character);status(p.name+' - '+p.style+', take '+clip.take+(overlap?' / over Gruk.':'.'));},1000*(offset+index*spacing)));
    }catch(error){if(token===run){stop();status(error.message||'Audio unavailable. Try again.');}}
  }
  function waveform(svg,clip) {
    svg.replaceChildren();
    clip.waveform.forEach((peak,i)=>{const line=document.createElementNS('http://www.w3.org/2000/svg','line');line.setAttribute('x1',i*3+1);line.setAttribute('x2',i*3+1);line.setAttribute('y1',20-peak*22);line.setAttribute('y2',20+peak*22);line.setAttribute('stroke','currentColor');line.setAttribute('stroke-width','2');svg.append(line);});
  }
  for(const p of data.profiles){
    const card=document.createElement('article');card.className='card';card.id='card-'+p.id;card.style.setProperty('--accent',p.color);
    const img=document.createElement('img');img.className='portrait';img.src=p.image;img.alt='';img.width=220;img.height=148;
    const title=document.createElement('h2');title.textContent=p.name;
    const race=document.createElement('p');race.className='race';race.textContent=p.race;
    const style=document.createElement('p');style.className='style';style.textContent=p.style;
    const copy=document.createElement('p');copy.className='copy';copy.textContent=p.copy;
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.classList.add('wave');svg.setAttribute('viewBox','0 0 216 40');svg.setAttribute('aria-hidden','true');
    const label=document.createElement('label');label.className='take';label.textContent='Variation';label.htmlFor='take-'+p.id;
    const select=document.createElement('select');select.id=label.htmlFor;select.setAttribute('aria-label',p.name+' variation');
    for(let i=1;i<=3;i++){const option=document.createElement('option');option.value=i;option.textContent='Take '+i;select.append(option);}label.append(select);
    const actions=document.createElement('div');actions.className='actions';
    for(const [mode,text] of [['solo','Play call'],['speech','Over Gruk'],['takes','All 3 takes']]){const button=document.createElement('button');button.textContent=text;button.setAttribute('aria-label',p.name+': '+text);button.onclick=()=>preview(p,mode);actions.append(button);}
    const link=document.createElement('a');link.className='download';link.textContent='Download WAV';link.setAttribute('aria-label','Download '+p.name+' call');
    function update(){const c=data.clips.find(c=>c.character===p.id&&c.take===Number(select.value));link.href=c.url;link.download='bid-'+c.id+'.wav';waveform(svg,c);}
    select.onchange=()=>{stop();update();status(p.name+' - take '+select.value+' selected.');};update();
    card.append(img,title,race,style,copy,svg,label,actions,link);$('cards').append(card);
  }
  $('compare').onclick=()=>preview(null,'compare');$('contest').onclick=()=>preview(null,'contest');
  $('stop').onclick=()=>{stop();status('Stopped.');};
  $('mute').onclick=()=>{muted=!muted;stop();$('mute').textContent=muted?'Enable sound':'Mute';$('mute').setAttribute('aria-pressed',String(muted));status(muted?'Muted.':'Ready.');};
  for(const [id,value,node] of [['call-level','call-value',()=>calls],['speech-level','speech-value',()=>speech]])$(id).oninput=()=>{$(value).textContent=Math.round(Number($(id).value)*100)+'%';if(node())node().gain.setTargetAtTime(Number($(id).value),ctx.currentTime,.02);};
  $('with-tap').onchange=()=>{stop();status($('with-tap').checked?'Next preview includes the current bid tap.':'Next preview is voice only.');};
  document.addEventListener('keydown',e=>{if(e.key==='Escape'){stop();status('Stopped.');}});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});window.addEventListener('pagehide',stop);
  window.bidVoiceAudition={snapshot:()=>({active:nodes.size,calls:[...nodes].filter(n=>n.kind==='call'&&!n.retiring).length,speech:[...nodes].some(n=>n.kind==='speech'),pending:timers.size,muted,peakCalls,loaded:buffers.size})};
})();
