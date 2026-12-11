(()=>{'use strict';
 const $=id=>document.getElementById(id),scene=$('scene'),data=AUDIENCE_SHOCK,P=AudiencePlan,motion=matchMedia('(prefers-reduced-motion: reduce)'),timers=new Set();let sequence=0,frame=0,eventNumber=0,gone=false;
 const effect=new Audio(data.effect.url);effect.preload='auto';effect.volume=.45;
 const engine=new ShockAudience(AUDIENCE_MANIFEST,data,{onUpdate:s=>{
  scene.classList.toggle('cheering',s.running&&s.mode==='sale');scene.classList.toggle('shocked',s.mode==='vanish');
  $('phase').textContent=!s.running?'READY':s.mode==='sale'?'CHEERING':s.mode==='vanish'?'STUNNED':'CONVERSATION';
  if(gone&&s.mode==='vanish')$('caption').textContent=s.shockElapsed<2.4?'Wait... where did it go?':'Gruk: Ah. Name makes sense now.';
  $('budget').textContent=s.loaded?`${s.active} crowd sources; peak ${s.peakNodes} / 10. ${(s.decodedBytes/1048576).toFixed(1)} MiB of decoded audio. Item sound: ${effect.paused?'stopped':'playing'}.`:'Audio loads after a click.';
 }});window.shockDemo=engine;
 function variant(){return document.querySelector('input[name="variant"]:checked').value;}
 function stopEffect(){effect.pause();try{effect.currentTime=0;}catch{}}
 function cancelSequence(){sequence++;cancelAnimationFrame(frame);for(const t of timers)clearTimeout(t);timers.clear();stopEffect();}
 function restoreVisual(){gone=false;scene.classList.remove('collapsing','vanished','shocked');$('caption').textContent='Unobtainium. Allegedly.';}
 function stop(message='Stopped. Item restored.'){cancelSequence();engine.stop();restoreVisual();$('status').textContent=message;}
 function restore(){cancelSequence();engine.cancelShock();restoreVisual();$('status').textContent='Item restored. Pending reactions cancelled.';}
 function later(fn,ms){const t=setTimeout(()=>{timers.delete(t);fn();},ms);timers.add(t);}
 function roster(){const count=Number($('attendance').value);engine.setRoster(P.roster(count,AUDIENCE_MANIFEST.defaultFeminine));$('attendance-value').textContent=count;$('count-label').textContent=count+' attendees';$('crowd').replaceChildren();for(let i=0;i<Math.min(count,18);i++){const el=document.createElement('i');el.className='person';el.style.setProperty('--coat',i%5===0?'#907c9c':i%3===0?'#698379':'#60715e');el.style.setProperty('--delay',(-i*.07)+'s');$('crowd').append(el);}}
 async function begin(token){try{const ok=await engine.start();return ok&&token===sequence;}catch(e){if(token===sequence){engine.stop();$('status').textContent=e.message+' Open this preview through start-preview.cmd.';}return false;}}
 async function vanish(token){
  if(!await begin(token))return;restoreVisual();stopEffect();
  const start=engine.ctx.currentTime,reduced=motion.matches;
  if($('effect').checked&&!engine.muted){effect.currentTime=reduced?.60:0;effect.play().catch(()=>{if(token===sequence)$('status').textContent='Item sound unavailable; crowd reaction still works.';});}
  function collapse(){if(token!==sequence)return;gone=true;scene.classList.remove('collapsing');scene.classList.add('vanished');const accepted=engine.shock(variant(),'vanish-preview-'+(++eventNumber));$('caption').textContent='Wait... where did it go?';$('status').textContent=accepted?'The room gasps, mutters, and returns to chatter.':'The item vanished. There are no attendees to react.';}
  if(reduced){collapse();return;}
  scene.classList.add('collapsing');$('status').textContent='The ore flickers and contracts...';
  function tick(){if(token!==sequence)return;if(engine.ctx.currentTime-start>=.70)collapse();else frame=requestAnimationFrame(tick);}frame=requestAnimationFrame(tick);
 }
 // Preserve an existing sale when vanishing manually, so its interruption can be auditioned.
 $('vanish').onclick=()=>{cancelSequence();if(engine.shockState)engine.cancelShock();vanish(sequence);};
 $('restore').onclick=restore;$('stop').onclick=()=>stop();
 $('start').onclick=async()=>{restore();const token=sequence;if(await begin(token))$('status').textContent='Audience running at the approved default mix.';};
 $('cheer-vanish').onclick=async()=>{stop();const token=sequence;if(!await begin(token))return;engine.react('sale','sale-preview-'+(++eventNumber));$('status').textContent='Cheering first. The item will vanish in two seconds.';later(()=>{if(token===sequence)vanish(token);},2000);};
 $('compare').onclick=async()=>{stop();const token=sequence;document.querySelector('[name="variant"][value="collective"]').checked=true;if(!await begin(token))return;vanish(token);later(()=>{if(token===sequence){engine.cancelShock();restoreVisual();document.querySelector('[name="variant"][value="ripple"]').checked=true;vanish(token);}},6000);later(()=>{if(token===sequence)stop('Comparison finished: collective shock, then ripple of disbelief.');},12000);};
 $('mute').onclick=()=>{engine.setMuted(!engine.muted);effect.muted=engine.muted;$('mute').textContent=engine.muted?'Unmute all':'Mute all';$('mute').setAttribute('aria-pressed',String(engine.muted));if(engine.muted)stopEffect();};
 $('volume').oninput=()=>{const value=Number($('volume').value)/100;engine.setVolume(value);$('volume-value').textContent=$('volume').value+'%';};
 $('effect').onchange=()=>{if(!$('effect').checked)stopEffect();};
 $('attendance').oninput=()=>{restore();roster();};document.querySelectorAll('[data-count]').forEach(b=>b.onclick=()=>{restore();$('attendance').value=b.dataset.count;roster();});
 document.querySelectorAll('[name="variant"]').forEach(input=>input.onchange=restore);
 for(const demo of data.demos){const a=document.createElement('a');a.href=demo.url;a.download='';a.textContent=data.variants.find(v=>v.id===demo.id).label+' - WAV';$('downloads').append(a);}
 document.addEventListener('keydown',e=>{if(e.key==='Escape')stop();});document.addEventListener('visibilitychange',()=>{if(document.hidden)stop('Paused while this tab is hidden.');});window.addEventListener('pagehide',()=>stop());roster();
})();
