(() => {
 const data=window.GRUK_FOCUS,$=id=>document.getElementById(id),active=new Set(),pending=new Map();
 let muted=false,generation=0,timer;
 const names={gruk:'Gruk / an',elf:'elf','an-elf':'an elf'};
 function level(){return muted?0:Number($('volume').value);}
 function stop(message='Stopped.'){
  generation++;clearTimeout(timer);
  for(const audio of active){audio.pause();audio.removeAttribute('src');audio.load();pending.get(audio)?.(false);}active.clear();
  document.querySelectorAll('.playing').forEach(b=>b.classList.remove('playing'));
  $('now').textContent='Ready to compare';$('status').textContent=message;
 }
 async function playOne(row,key,token,button){
  if(token!==generation)return false;
  const audio=new Audio(row.clips[key].url);active.add(audio);audio.volume=level();
  $('now').textContent=row.name+' · '+names[key];$('status').textContent='Playing…';button?.classList.add('playing');
  let finish;
  const ended=new Promise(resolve=>{
   const done=ok=>{active.delete(audio);pending.delete(audio);button?.classList.remove('playing');resolve(ok);};
   finish=done;pending.set(audio,done);
   audio.addEventListener('ended',()=>done(true),{once:true});
   audio.addEventListener('error',()=>{done(false);if(token===generation)$('status').textContent='Could not load audio. Use start-preview.cmd to open the workshop.';},{once:true});
  });
  try{await audio.play();return await ended;}catch(error){finish(false);if(token===generation&&error.name!=='AbortError')$('status').textContent='Playback blocked. Click a sound to try again.';return false;}
 }
 for(const row of data.variants){
  const card=document.createElement('article');card.className='variant';card.dataset.variant=row.id;
  const description=document.createElement('div'),title=document.createElement('h3'),note=document.createElement('p');
  title.textContent=row.name;note.textContent=row.note;description.append(title,note);card.append(description);
  for(const key of ['gruk','elf','an-elf']){
   const button=document.createElement('button');button.dataset.clip=key;button.setAttribute('aria-label',row.name+': '+names[key]);
   button.append(document.createTextNode(names[key]));const duration=document.createElement('small');duration.textContent=row.clips[key].seconds.toFixed(2)+' seconds';button.append(duration);
   button.onclick=async()=>{stop();const token=generation;const ok=await playOne(row,key,token,button);if(ok&&token===generation)$('status').textContent='Finished. Try another variation.';};card.append(button);
  }
  $('variants').append(card);
 }
 function compare(key){
  stop();const token=generation;let i=0;
  const next=async()=>{
   if(token!==generation)return;
   const row=data.variants[i++],button=document.querySelector('[data-variant="'+row.id+'"] [data-clip="'+key+'"]');
   const ok=await playOne(row,key,token,button);
   if(!ok||token!==generation)return;
   if(i<data.variants.length){$('status').textContent='Next variation…';timer=setTimeout(next,550);}
   else $('status').textContent='Comparison finished.';
  };next();
 }
 $('compare-gruk').onclick=()=>compare('gruk');$('compare-elf').onclick=()=>compare('elf');$('compare-pair').onclick=()=>compare('an-elf');
 $('volume').oninput=()=>{$('volume-value').textContent=Math.round(Number($('volume').value)*100)+'%';for(const a of active)a.volume=level();};
 $('mute').onclick=()=>{muted=!muted;$('mute').textContent=muted?'Unmute':'Mute';$('mute').setAttribute('aria-pressed',String(muted));for(const a of active)a.volume=level();};
 $('stop').onclick=()=>stop();
 document.addEventListener('keydown',e=>{if(e.key==='Escape')stop();});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop('Paused while this tab is hidden.');});
 window.addEventListener('pagehide',()=>stop());
})();
