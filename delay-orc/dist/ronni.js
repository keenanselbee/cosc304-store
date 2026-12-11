(() => {
 'use strict';
 const data=window.RONNI_AUDITIONS,$=id=>document.getElementById(id),motion=matchMedia('(prefers-reduced-motion: reduce)');
 let profile=data.profiles[0],muted=false,generation=0,current=null,settle=null,frame=0,pauseTimer=null;
 function level(){return muted?0:Number($('volume').value);}
 function stop(message='Stopped.'){
  generation++;cancelAnimationFrame(frame);clearTimeout(pauseTimer);
  if(current){current.pause();current.removeAttribute('src');current.load();current=null;}
  settle?.(false);settle=null;
  document.querySelectorAll('.playing').forEach(b=>b.classList.remove('playing'));
  $('playing').textContent='Ready to compare';$('status').textContent=message;
 }
 function select(id){
  profile=data.profiles.find(p=>p.id===id);
  document.querySelectorAll('[data-treatment]').forEach(card=>{
   const active=card.dataset.treatment===id;card.classList.toggle('selected',active);card.querySelector('input').checked=active;
  });
  $('bank-heading').textContent=profile.name;renderBank();
 }
 async function playFile(url,token,onTime,button){
  if(token!==generation)return false;
  const audio=new Audio(url);audio.volume=level();current=audio;button?.classList.add('playing');
  let finish;
  const ended=new Promise(resolve=>{
   finish=ok=>{if(current===audio)current=null;if(settle===finish)settle=null;button?.classList.remove('playing');resolve(ok);};settle=finish;
   audio.addEventListener('ended',()=>finish(true),{once:true});
   audio.addEventListener('error',()=>{if(token===generation)$('status').textContent='Could not load audio. Open start-preview.cmd to use the local preview.';finish(false);},{once:true});
  });
  function tick(){if(token!==generation||current!==audio)return;onTime?.(audio.currentTime);frame=requestAnimationFrame(tick);}
  try{await audio.play();if(token!==generation){audio.pause();finish(false);return false;}tick();return await ended;}
  catch(error){finish(false);if(token===generation&&error.name!=='AbortError')$('status').textContent='Playback was blocked. Click a play button to try again.';return false;}
 }
 async function performance(lineId,profileId,compare=false){
  stop();const token=generation,line=data.lines.find(l=>l.id===lineId),ids=compare?data.profiles.map(p=>p.id):[profileId];
  for(let index=0;index<ids.length;index++){
   if(token!==generation)return;
   select(ids[index]);const clip=profile.clips.find(c=>c.lineId===lineId);
   $('playing').textContent=profile.name+(compare?' · '+(index+1)+' / 2':'');
   $('status').textContent=line.label+' · '+line.delivery;
   $('bubble').textContent=motion.matches?line.text:'…';
   $('download').hidden=false;$('download').href=clip.url;
   const button=document.querySelector('[data-line="'+lineId+'"] [data-play="'+profile.id+'"]');
   const ok=await playFile(clip.url,token,time=>{
    if(motion.matches){$('bubble').textContent=line.text;return;}
    const words=line.cues.filter(c=>c.at<=time).map(c=>c.word);if(words.length)$('bubble').textContent=words.join(' ');
   },button);
   if(!ok||token!==generation)return;
   $('bubble').textContent=line.text;
   if(index<ids.length-1){
    $('status').textContent='Next: '+data.profiles.find(p=>p.id===ids[index+1]).name;
    const proceed=await new Promise(resolve=>{settle=resolve;pauseTimer=setTimeout(()=>{settle=null;resolve(true);},650);});
    if(!proceed||token!==generation)return;
   }
  }
  $('playing').textContent=compare?'Comparison finished':'Finished';$('status').textContent='Try the other treatment or another line.';
 }
 function renderBank(){
  $('soundboard').replaceChildren();
  for(const sound of profile.bank){
   const button=document.createElement('button');button.className='sample';
   const label=document.createElement('span');label.className='sample-label';label.textContent=sound.label;
   button.append(label);button.onclick=async()=>{
    stop();const token=generation;$('playing').textContent=profile.name;$('status').textContent=sound.label;$('download').hidden=true;
    const ok=await playFile(sound.url,token,null,button);
    if(ok&&token===generation)$('status').textContent='Sample finished.';
   };$('soundboard').append(button);
  }
 }
 for(const p of data.profiles){
  const card=document.createElement('article');card.className='treatment';card.dataset.treatment=p.id;
  const title=document.createElement('h2');title.textContent=p.name;
  const description=document.createElement('p');description.textContent=p.description;
  const label=document.createElement('label'),radio=document.createElement('input');radio.type='radio';radio.name='treatment';radio.value=p.id;
  radio.onchange=()=>{stop('Treatment selected.');select(p.id);};label.append(radio,'Use this soundboard');card.append(title,description,label);$('treatments').append(card);
 }
 for(const line of data.lines){
  const card=document.createElement('article');card.className='line-card';card.dataset.line=line.id;
  const copy=document.createElement('div'),heading=document.createElement('h3'),text=document.createElement('p'),delivery=document.createElement('p');
  heading.textContent=line.label;text.className='line-text';text.textContent=line.text;delivery.className='delivery';delivery.textContent=line.delivery;copy.append(heading,text,delivery);
  const buttons=document.createElement('div');buttons.className='line-buttons';
  for(const p of data.profiles){
   const button=document.createElement('button');button.dataset.play=p.id;button.textContent=p.id==='composed'?'Play composed':'Play spectral';
   button.setAttribute('aria-label',line.label+': '+p.name);button.onclick=()=>performance(line.id,p.id);buttons.append(button);
  }
  const compare=document.createElement('button');compare.className='compare';compare.textContent='Compare both';compare.setAttribute('aria-label','Compare both: '+line.label);compare.onclick=()=>performance(line.id,null,true);buttons.append(compare);
  card.append(copy,buttons);$('lines').append(card);
 }
 async function previousVoice(){
  stop();const token=generation,line=data.lines.find(l=>l.id==='correction');
  select('composed');$('playing').textContent='Previous voice ? opening line';
  $('status').textContent='The first Ronni audition, before the voice revision.';
  $('bubble').textContent=motion.matches?line.text:'...';
  const url='audio/ronni/previous-correction.wav';$('download').hidden=false;$('download').href=url;
  const ok=await playFile(url,token,time=>{
   if(motion.matches){$('bubble').textContent=line.text;return;}
   const words=line.cues.filter(c=>c.at<=time).map(c=>c.word);if(words.length)$('bubble').textContent=words.join(' ');
  },$('previous-voice'));
  if(ok&&token===generation){$('bubble').textContent=line.text;$('playing').textContent='Previous voice finished';$('status').textContent='Now try the revised voice for the same line.';}
 }
 $('previous-voice').onclick=previousVoice;
 $('revised-voice').onclick=()=>performance('correction','composed');
 $('stop').onclick=()=>stop();
 $('mute').onclick=()=>{muted=!muted;$('mute').textContent=muted?'Unmute':'Mute';$('mute').setAttribute('aria-pressed',String(muted));if(current)current.volume=level();};
 $('volume').oninput=()=>{$('volume-value').textContent=Math.round(Number($('volume').value)*100)+'%';if(current)current.volume=level();};
 document.addEventListener('keydown',e=>{if(e.key==='Escape')stop();});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop('Paused while this tab is hidden.');});
 window.addEventListener('pagehide',()=>stop());
 select('composed');
})();
