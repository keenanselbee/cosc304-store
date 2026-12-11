(() => {
 'use strict';
 const data=window.GRUK_VOICES,$=id=>document.getElementById(id);
 let selected=data.profiles[0],muted=false,generation=0,variationSeed=17;
 const active=new Set(),timers=new Set(),motion=matchMedia('(prefers-reduced-motion: reduce)');
 function status(text){$('status').textContent=text;}
 function volume(){return muted?0:Number($('volume').value);}
 function stop(message='Stopped.'){
  generation++;
  for(const timer of timers) clearTimeout(timer);timers.clear();
  for(const player of active){player.pause();player.removeAttribute('src');player.load();}active.clear();
  document.querySelectorAll('.playing').forEach(el=>el.classList.remove('playing'));
  $('playing-label').textContent='Ready to grumble';status(message);
 }
 function later(fn,delay,token=generation){
  const timer=setTimeout(()=>{timers.delete(timer);if(token===generation)fn();},Math.max(0,delay*1000));
  timers.add(timer);
 }
 function play(url,rate=1,button=null){
  const player=new Audio(url);player.volume=volume();player.playbackRate=rate;
  player.preservesPitch=false;player.mozPreservesPitch=false;player.webkitPreservesPitch=false;
  active.add(player);button?.classList.add('playing');
  const finish=()=>{active.delete(player);button?.classList.remove('playing');};
  player.addEventListener('ended',finish,{once:true});
  player.addEventListener('error',()=>{finish();status('Could not load audio. Try start-preview.cmd.');},{once:true});
  player.play().catch(error=>{finish();if(error.name!=='AbortError')status('Playback was blocked. Click a play button to try again.');});
  return player;
 }
 function choose(profile){
  stop('Voice selected.');selected=profile;
  try{localStorage.setItem('gruk-audition-voice',profile.id);}catch{}
  document.querySelectorAll('.card').forEach(el=>{
   const isSelected=el.dataset.voice===profile.id;
   el.classList.toggle('selected',isSelected);el.querySelector('input').checked=isSelected;
  });
  $('selected-name').textContent=profile.name;
  const bytes=profile.sounds.reduce((sum,s)=>sum+44+Math.floor(s.seconds*24000)*2,0);
  $('bank-size').textContent='16 draft sounds · approximately '+Math.round(bytes/1024)+' KB';
  renderSoundboard();
 }
 function audition(profile,lowOnly=false){
  choose(profile);$('playing-label').textContent=profile.name+' · audition';
  const token=generation,player=play(lowOnly?profile.lowDemo:profile.audition);status(lowOnly?'Hum · growl · doubtful grunt · amused rumble.':'Playing the same phrase for comparison.');
  const full=lowOnly?'Hmm. Grrr. Hrrm? Hur hur.':data.auditionText;
  const timeline=lowOnly?[{at:.15,word:'Hmm.'},{at:1.25,word:'Grrr.'},{at:2.4,word:'Hrrm?'},{at:3.5,word:'Hur hur.'}]:data.auditionTimeline;
  $('bubble').textContent=motion.matches?full:'…';
  let shown='';
  for(const event of timeline) if(event.word) later(()=>{
   shown+=(shown?' ':'')+event.word;
   if(!motion.matches)$('bubble').textContent=shown;
  },event.at,token);
  player.addEventListener('ended',()=>{if(generation===token){$('playing-label').textContent='Audition complete';$('bubble').textContent=full;status('Try another voice or the soundboard.');}},{once:true});
 }
 function renderCards(){
  data.profiles.forEach((profile,index)=>{
   const card=document.createElement('article');card.className='card';card.dataset.voice=profile.id;
   const tag=document.createElement('div');tag.className='tag';tag.textContent=profile.tag||['WARM / GRAVELLY','DEEP / HEAVY','MELODIC / WRY'][index];
   const title=document.createElement('h3');title.textContent=profile.name;
   const description=document.createElement('p');description.textContent=profile.description;
   const button=document.createElement('button');button.textContent='Play audition';button.setAttribute('aria-label','Play '+profile.name+' audition');button.onclick=()=>audition(profile);
   const lowButton=document.createElement('button');lowButton.textContent='Hear low sounds';lowButton.className='low-button';lowButton.setAttribute('aria-label','Hear '+profile.name+' low sounds');lowButton.onclick=()=>audition(profile,true);
   const label=document.createElement('label'),radio=document.createElement('input');
   radio.type='radio';radio.name='voice';radio.value=profile.id;radio.onchange=()=>choose(profile);label.append(radio,'Use this voice');
   const link=document.createElement('a');link.className='download';link.href=profile.audition;link.download=profile.id+'-audition.wav';link.textContent='Download WAV';
   card.append(tag,title,description,button,lowButton,label,link);$(profile.pitchScale?'voice-cards':'original-cards').append(card);
  });
 }
 function renderSoundboard(){
  $('soundboard').replaceChildren();
  selected.sounds.forEach(sound=>{
   const button=document.createElement('button');button.className='sample';
   const label=document.createElement('span');label.className='sample-label';label.textContent=sound.label;
   const length=document.createElement('small');length.textContent=sound.seconds.toFixed(2)+' seconds';
   button.append(label,length);button.onclick=()=>{
    stop();$('playing-label').textContent=selected.name+' · '+sound.label;
    status('Playing one sample.');const token=generation;
    const player=play(sound.url,Math.pow(2,Number($('depth').value)/12),button);
    player.addEventListener('ended',()=>{if(token===generation)status('Sample finished.');},{once:true});
   };$('soundboard').append(button);
  });
 }
 function random(){variationSeed=(Math.imul(variationSeed,1664525)+1013904223)>>>0;return variationSeed/4294967296;}
 function chatter(){
  stop();const text=$('line').value.trim().slice(0,240);
  if(!text){status('Add a line for Gruk first.');$('line').focus();return;}
  const words=text.match(/\S+/g)||[],speed=Number($('speed').value),variation=Number($('variation').value);
  const depth=Math.pow(2,Number($('depth').value)/12),token=generation;
  $('bubble').textContent=motion.matches?text:'…';$('playing-label').textContent=selected.name+' · your dialogue';status('Gruk is talking.');
  let time=.04,shown='',previous='',lastEnd=0;
  const core=['uh-short','oh-short','ah-short','oo-short'];
  words.forEach(word=>{
   let id;
   if(/[?？]["'’”]*$/.test(word))id='question';
   else if(/[!！]["'’”]*$/.test(word))id='bark';
   else if(/[.。]["'’”]*$/.test(word))id='statement';
   else {const options=core.filter(x=>x!==previous);id=options[Math.floor(random()*options.length)];}
   previous=id;
   const sound=selected.sounds.find(x=>x.id===id),rate=depth*(1+(random()-.5)*.2*variation);
   const at=time;
   later(()=>{shown+=(shown?' ':'')+word;if(!motion.matches)$('bubble').textContent=shown;play(sound.url,rate);},at,token);
   lastEnd=at+sound.seconds/rate;
   const gap=(/[.!?。！？]["'’”]*$/.test(word)?.3:/[,;:]["'’”]*$/.test(word)?.16:.045)/speed;
   // Do not overlap samples; faster speech reduces pauses, never cuts words off.
   time=lastEnd+gap;
   if(word.replace(/[^a-z]/gi,'').length>7 && !/[.!?]$/.test(word)){
    const extra=selected.sounds.find(x=>x.id===core[(core.indexOf(id)+1)%core.length]);
    later(()=>play(extra.url,rate),time,token);lastEnd=time+extra.seconds/rate;time=lastEnd+.045/speed;
   }
  });
  later(()=>{$('bubble').textContent=text;$('playing-label').textContent='Dialogue complete';status('Try a different voice or delivery.');},lastEnd+.08,token);
 }
 $('stop').onclick=()=>stop();
 $('mute').onclick=()=>{muted=!muted;$('mute').setAttribute('aria-pressed',String(muted));$('mute').textContent=muted?'Unmute':'Mute';for(const player of active)player.volume=volume();};
 $('volume').oninput=()=>{$('volume-value').textContent=Math.round(Number($('volume').value)*100)+'%';for(const player of active)player.volume=volume();};
 $('speed').oninput=()=>{$('speed-value').textContent=Number($('speed').value).toFixed(1)+'×';};
 $('depth').oninput=()=>{const v=Number($('depth').value);$('depth-value').textContent=v===0?'Original':(v>0?'+':'')+v+' semitones';};
 $('variation').oninput=()=>{$('variation-value').textContent=Number($('variation').value)===0?'Steady':Number($('variation').value)<.5?'Subtle':'Expressive';};
 $('speak').onclick=chatter;
 document.querySelectorAll('[data-line]').forEach(button=>button.onclick=()=>{stop('Example loaded.');$('line').value=button.dataset.line;$('bubble').textContent=button.dataset.line;});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop('Paused while this tab is hidden.');});
 document.addEventListener('keydown',event=>{if(event.key==='Escape')stop();});
 window.addEventListener('pagehide',()=>stop());
 renderCards();
 let saved;try{saved=localStorage.getItem('gruk-audition-voice');}catch{}
 const preferred=new URLSearchParams(location.search).get('voice');
 const initial=data.profiles.find(p=>p.id===preferred)||data.profiles.find(p=>p.id===saved)||data.profiles.find(p=>p.id===data.defaultProfile)||data.profiles[0];
 if(!initial.pitchScale)$('originals').open=true;
 choose(initial);status('Compare the deeper voices, or hear just the low sounds.');
})();
