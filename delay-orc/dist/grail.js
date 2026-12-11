(() => {
 'use strict';
 const data=window.GRAIL_AMBIENCE,$=id=>document.getElementById(id),sources=new Set(),motion=matchMedia('(prefers-reduced-motion: reduce)');
 let ctx,master,loading,loopBuffer,voiceBuffer,ambientNode,ambientGain,voiceNode,voiceGain,desired=false,muted=false,generation=0,voiceGeneration=0,frame=0;
 function ramp(param,value,seconds){
  if(param.cancelAndHoldAtTime)param.cancelAndHoldAtTime(ctx.currentTime);
  else{const current=param.value;param.cancelScheduledValues(ctx.currentTime);param.setValueAtTime(current,ctx.currentTime);}
  param.linearRampToValueAtTime(value,ctx.currentTime+seconds);
 }
 function target(){return Number($('volume').value);}
 function visuals(){
  $('scene').classList.toggle('present',desired);$('presence').setAttribute('aria-pressed',String(desired));
  $('presence').textContent=desired?'Grail leaves':'Grail appears';$('presence-label').textContent=desired?'Grail present':'Grail absent';
 }
 async function ready(){
  if(!ctx){const Context=window.AudioContext||window.webkitAudioContext;if(!Context)throw Error('This browser cannot play the ambience.');ctx=new Context();master=ctx.createGain();master.gain.value=muted?0:1;master.connect(ctx.destination);}
  await ctx.resume();if(ctx.state!=='running')throw Error('Click again to enable audio.');
  if(!loading)loading=Promise.all([data.files.loop,data.files.gruk].map(async url=>{const r=await fetch(url);if(!r.ok)throw Error('An audio file could not be loaded.');return ctx.decodeAudioData(await r.arrayBuffer());})).then(([a,b])=>{loopBuffer=a;voiceBuffer=b;}).catch(error=>{loading=null;throw error;});
  await loading;
 }
 function cancelVoice(){
  voiceGeneration++;cancelAnimationFrame(frame);
  if(voiceNode){try{voiceNode.stop();}catch{}voiceNode=null;}
  $('speech-state').textContent='The ambience stays at the chosen level while Gruk talks.';
 }
 async function enter(){
  if(desired&&ambientNode)return true;
  desired=true;visuals();const token=++generation;$('status').textContent='Preparing the quiet choir...';
  try{await ready();}catch(error){if(token===generation)$('status').textContent=location.protocol==='file:'?'Use start-preview.cmd and open http://127.0.0.1:8766/grail.html.':error.message;return false;}
  if(token!==generation||!desired)return false;
  const source=ctx.createBufferSource(),gain=ctx.createGain();source.buffer=loopBuffer;source.loop=true;gain.gain.value=0;source.connect(gain);gain.connect(master);sources.add(source);
  source.onended=()=>{sources.delete(source);source.disconnect();gain.disconnect();};
  source.start();ambientNode=source;ambientGain=gain;ramp(gain.gain,target(),data.fadeInSeconds);
  $('status').textContent='The Grail is present. The choir is fading in.';return true;
 }
 function leave(){
  generation++;desired=false;visuals();cancelVoice();
  if(ambientNode){
   const node=ambientNode,gain=ambientGain;ambientNode=null;ambientGain=null;
   ramp(gain.gain,0,data.fadeOutSeconds);node.stop(ctx.currentTime+data.fadeOutSeconds+.03);
  }
  $('status').textContent='The Grail has left. The choir is fading away.';
 }
 function stopAll(message='Stopped.'){
  generation++;desired=false;visuals();cancelVoice();
  if(ctx){
   if(ambientGain)ramp(ambientGain.gain,0,.025);
   if(voiceGain)ramp(voiceGain.gain,0,.025);
   for(const node of sources){try{node.stop(ctx.currentTime+.03);}catch{}}
  }
  ambientNode=null;ambientGain=null;$('status').textContent=message;
 }
 async function speak(){
  cancelVoice();const token=voiceGeneration;
  if(!await enter()||token!==voiceGeneration||!desired)return;

  const node=ctx.createBufferSource(),gain=ctx.createGain();node.buffer=voiceBuffer;gain.gain.value=.55;node.connect(gain);gain.connect(master);sources.add(node);voiceNode=node;voiceGain=gain;
  const start=ctx.currentTime+.15;
  node.onended=()=>{
   sources.delete(node);node.disconnect();gain.disconnect();if(voiceNode===node)voiceNode=null;
   if(token===voiceGeneration){$('bubble').textContent=data.grukText;$('speech-state').textContent='Gruk finished. The ambience continues at the same level.';}
  };node.start(start);
  $('status').textContent='The choir continues at the chosen level while Gruk speaks.';$('speech-state').textContent='Ambience level stays unchanged during dialogue.';$('bubble').textContent=motion.matches?data.grukText:'...';
  function tick(){
   if(token!==voiceGeneration)return;
   const elapsed=ctx.currentTime-start,words=data.grukCues.filter(w=>w.at<=elapsed).map(w=>w.word);
   if(!motion.matches&&words.length)$('bubble').textContent=words.join(' ');
   if(elapsed<voiceBuffer.duration)frame=requestAnimationFrame(tick);
  }frame=requestAnimationFrame(tick);
 }
 $('presence').onclick=()=>desired?leave():enter();$('gruk').onclick=speak;
 $('stop').onclick=()=>stopAll();
 $('mute').onclick=()=>{muted=!muted;$('mute').setAttribute('aria-pressed',String(muted));$('mute').textContent=muted?'Unmute all':'Mute all';if(master)ramp(master.gain,muted?0:1,.03);};
 $('volume').oninput=()=>{$('volume-value').textContent=Math.round(Number($('volume').value)*100)+'%';if(ambientGain)ramp(ambientGain.gain,target(),.12);};
 document.addEventListener('keydown',e=>{if(e.key==='Escape')stopAll();});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stopAll('Paused while this tab is hidden.');});
 window.addEventListener('pagehide',()=>stopAll());
 $('volume').value=data.defaultGain;$('volume-value').textContent=Math.round(data.defaultGain*100)+'%';
 $('bubble').textContent=data.grukText;
})();
