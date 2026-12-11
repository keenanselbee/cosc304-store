(() => {
 'use strict';
 const data=window.GRUK_SPEECH,$=id=>document.getElementById(id),clips=Object.fromEntries(data.bank.map(c=>[c.id,c]));
 const intents=GrukSpeech.intents,nodes=new Set(),buffers=new Map(),motion=matchMedia('(prefers-reduced-motion: reduce)');
 let ctx,master,loading,muted=false,generation=0,frame=0,seed=17,intent='casual';
 const examples=[...data.demos.map(d=>({...d,intent:({welcome:'casual',suspicious:'suspicious',pleased:'pleased',dismissive:'dismissive'})[d.id]})),
  {id:'boastful',label:'Boastful',text:'Gruk tested shield. Wall lost.',seed:73,intent:'boastful'},
  {id:'excited',label:'Excited',text:'Sold! Fine choice. Gruk approves.',seed:89,intent:'excited'}];
 function volume(){return muted?0:Number($('volume').value);}
 function stop(message='Stopped.'){
  generation++;cancelAnimationFrame(frame);
  for(const node of nodes){try{node.stop();}catch{}}nodes.clear();
  document.querySelectorAll('.playing').forEach(el=>el.classList.remove('playing'));
  $('state').textContent='Ready';$('status').textContent=message;$('used').textContent='';
 }
 async function ready(){
  if(!ctx){
   const Context=window.AudioContext||window.webkitAudioContext;
   if(!Context)throw Error('This browser does not support audio playback.');
   ctx=new Context();master=ctx.createGain();master.gain.value=volume();master.connect(ctx.destination);
  }
  await ctx.resume();
  if(ctx.state!=='running')throw Error('Audio is paused. Click Play again to enable it.');
  if(!loading)loading=Promise.all(data.bank.map(async clip=>{
   const response=await fetch(clip.url);if(!response.ok)throw Error('A voice sample could not be loaded.');
   buffers.set(clip.id,await ctx.decodeAudioData(await response.arrayBuffer()));
  })).catch(error=>{loading=null;throw error;});
  await loading;
 }
 function failure(error,token){
  if(token!==generation)return;
  stop(location.protocol==='file:'?'Open start-preview.cmd, then visit http://127.0.0.1:8766/speech.html.':error.message);
  $('state').textContent='Audio unavailable';$('bubble').textContent=$('text').value.trim();
 }
 function schedule(id,when,gain=1,playbackRate=1,onEnd){
  const source=ctx.createBufferSource(),level=ctx.createGain();
  source.buffer=buffers.get(id);source.playbackRate.value=playbackRate;level.gain.value=gain;
  source.connect(level);level.connect(master);nodes.add(source);
  source.onended=()=>{nodes.delete(source);source.disconnect();level.disconnect();onEnd?.();};
  source.start(when);return source;
 }
 function updateExample(){
  const text=$('text').value.trim(),demo=data.demos.find(d=>d.text===text),intensity=Number($('intensity').value),pace=Number($('pace').value);
  document.querySelectorAll('[data-demo]').forEach(b=>b.setAttribute('aria-pressed',String(examples.find(e=>e.text===text)?.id===b.dataset.demo)));
  const exported=window.GRUK_INTENT_EXPORTS;
  const matched=exported&&text===exported.text&&seed===exported.seed&&pace===exported.pace&&Math.abs(intensity-exported.intensity)<1e-6;
  const neutral=demo&&intensity===0&&seed===demo.seed&&pace===1;
  $('download').hidden=!(matched||neutral);
  if(matched)$('download').href=exported.demos.find(d=>d.id===intent).url;
  else if(neutral)$('download').href=demo.url;
 }
 function showIntent(id){
  intent=id;const chosen=intents.find(i=>i.id===id);
  document.querySelectorAll('[data-intent]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.intent===id)));
  $('intent-description').textContent=chosen.description;
  updateExample();
 }
 async function speak(compare=false){
  stop();const text=$('text').value.trim().slice(0,240),token=generation;
  if(!text){$('status').textContent='Add a line for Gruk first.';$('text').focus();return;}
  const options={seed,pace:Number($('pace').value),intensity:Number($('intensity').value)};
  const selected=compare?intents.map(i=>i.id):[intent];
  let offset=0;
  const segments=selected.map(id=>{
   const plan=GrukSpeech.plan(text,data.bank,{...options,intent:id}),segment={id,plan,at:offset};
   offset+=plan.duration+.8;return segment;
  });
  const finishAt=segments.at(-1).at+segments.at(-1).plan.duration;
  updateExample();$('state').textContent='Loading';$('status').textContent='Preparing Gruk’s voice…';
  try{await ready();}catch(error){failure(error,token);return;}
  if(token!==generation)return;
  const start=ctx.currentTime+.06;
  for(const segment of segments)for(const event of segment.plan.events)schedule(event.id,start+segment.at+event.at,event.gain,event.playbackRate||1);
  let segmentIndex=-1,wordIndex=-1,soundIndex=-1;
  function tick(){
   if(token!==generation)return;
   const elapsed=ctx.currentTime-start;
   let current=0;while(current+1<segments.length&&segments[current+1].at<=elapsed)current++;
   const segment=segments[current],plan=segment.plan,local=elapsed-segment.at;
   if(segmentIndex!==current){
    segmentIndex=current;wordIndex=-1;soundIndex=-1;showIntent(segment.id);
    const name=intents.find(i=>i.id===segment.id).name;
    $('state').textContent=name+(compare?' · '+(current+1)+' / 6':'');
    $('status').textContent=compare?'Same line, same take · '+Math.round(options.intensity*100)+'% intensity.':name+' · '+Math.round(options.intensity*100)+'% intensity';
    $('bubble').textContent=motion.matches?text:'…';
   }
   while(wordIndex+1<plan.wordEvents.length&&plan.wordEvents[wordIndex+1].at<=local)wordIndex++;
   while(soundIndex+1<plan.events.length&&plan.events[soundIndex+1].at<=local)soundIndex++;
   if(!motion.matches&&wordIndex>=0)$('bubble').textContent=plan.wordEvents.slice(0,wordIndex+1).map(w=>w.word).join(' ');
   if(soundIndex>=0){const event=plan.events[soundIndex];$('used').textContent=event.role&&event.role!=='speech'?event.role:clips[event.id].label;}
   if(local>=plan.duration&&current<segments.length-1)$('status').textContent='Next: '+intents.find(i=>i.id===segments[current+1].id).name;
   if(elapsed>=finishAt){
    $('bubble').textContent=text;$('state').textContent=compare?'Comparison finished':'Finished';
    $('status').textContent=compare?'All six intentions used the same line. Choose a favourite to explore.':'Try another intention or another take.';
    $('used').textContent='A little lower · the same sixteen-sound bank.';return;
   }
   frame=requestAnimationFrame(tick);
  }frame=requestAnimationFrame(tick);
 }
 async function sample(id,button){
  stop();const token=generation;$('state').textContent='Loading';$('status').textContent='Preparing the sound…';
  try{await ready();}catch(error){failure(error,token);return;}
  if(token!==generation)return;
  button.classList.add('playing');$('state').textContent='One sound';$('status').textContent=clips[id].label;
  schedule(id,ctx.currentTime+.02,1,1,()=>{button.classList.remove('playing');if(token===generation){$('state').textContent='Ready';$('status').textContent='Sample finished.';}});
 }
 for(const choice of intents){
  const button=document.createElement('button');button.type='button';button.dataset.intent=choice.id;button.setAttribute('aria-pressed','false');button.textContent=choice.name;
  button.onclick=()=>{stop('Intention selected.');showIntent(choice.id);};$('intents').append(button);
 }
 for(const demo of examples){
  const button=document.createElement('button');button.textContent=demo.label;button.dataset.demo=demo.id;button.setAttribute('aria-pressed','false');
  button.onclick=()=>{stop('Example and intention loaded.');$('text').value=demo.text;$('bubble').textContent=demo.text;seed=demo.seed;showIntent(demo.intent);};$('examples').append(button);
 }
 for(const clip of data.bank){
  const button=document.createElement('button');button.className='sample';button.dataset.sample=clip.id;
  const label=document.createElement('span');label.className='sample-label';label.textContent=clip.label;
  const duration=document.createElement('small');duration.textContent=clip.seconds.toFixed(2)+' seconds';button.append(label,duration);$('soundboard').append(button);
 }
 document.querySelectorAll('[data-sample]').forEach(button=>button.onclick=()=>sample(button.dataset.sample,button));
 $('speak').onclick=()=>speak();$('compare-intents').onclick=()=>speak(true);$('new-take').onclick=()=>{seed=(seed+13)>>>0;speak();};
 $('stop').onclick=()=>stop();
 $('mute').onclick=()=>{muted=!muted;$('mute').textContent=muted?'Unmute':'Mute';$('mute').setAttribute('aria-pressed',String(muted));if(master)master.gain.setTargetAtTime(volume(),ctx.currentTime,.008);};
 $('volume').oninput=()=>{$('volume-value').textContent=Math.round(Number($('volume').value)*100)+'%';if(master)master.gain.setTargetAtTime(volume(),ctx.currentTime,.008);};
 $('pace').oninput=()=>{stop('Pacing updated.');const v=Number($('pace').value);$('pace-value').textContent=v<1?'Relaxed':v>1?'Brisk':'Natural';updateExample();};
 $('intensity').oninput=()=>{stop('Intensity updated.');const v=Number($('intensity').value);$('intensity-value').textContent=v===0?'Neutral':(v<.35?'Subtle':v<.75?'Expressive':'Theatrical')+' · '+Math.round(v*100)+'%';updateExample();};
 $('text').oninput=()=>{stop('Dialogue updated.');$('bubble').textContent=$('text').value;updateExample();};
 document.addEventListener('keydown',event=>{if(event.key==='Escape')stop();});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop('Paused while this tab is hidden.');});
 window.addEventListener('pagehide',()=>stop());
 $('bank-size').textContent='16 sounds · '+Math.round(data.bank.reduce((n,c)=>n+44+c.seconds*data.sampleRate*2,0)/1024)+' KB';
 showIntent('casual');
})();
