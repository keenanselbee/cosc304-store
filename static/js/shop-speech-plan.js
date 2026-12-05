// Shared by offline exports and browser playback.
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.GrukSpeech=api;})(typeof globalThis!=='undefined'?globalThis:this,()=>{
 function neutralPlan(text,bank,options={}){
  text=String(text).trim().slice(0,240);
  const words=text.match(/\S+/g)||[],byId=Object.fromEntries(bank.map(x=>[x.id,x]));
  const pace=Math.max(.7,Math.min(1.4,Number(options.pace)||1));
  let seed=(Number(options.seed)||17)>>>0,time=.08,previous='';
  const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
  const events=[],wordEvents=[];
  words.forEach((word,index)=>{
   const clean=word.toLowerCase().replace(/[^a-z]/g,'');
   const question=/[?？]["'’”]*$/.test(word),emphasis=/[!！]["'’”]*$/.test(word),ending=/[.!?。！？]["'’”]*$/.test(word);
   const family=clean==='elf'?'elf':clean==='gruk'||clean==='an'?'gruk':random()<.72?'gruk':'elf';
   const pinned=clean==='gruk'||clean==='an'||clean==='elf';
   const suffix=pinned?'base':question?'lift':emphasis?'rough':ending?'fall':null;
   const choices=['base','short','soft','low','lift','long','rough'];
   if(clean.length<=3)choices.splice(choices.indexOf('long'),1);
   let id=family+'-'+(suffix||choices[Math.floor(random()*choices.length)]);
   if(!pinned&&id===previous)id=family+'-'+(id.endsWith('soft')?'short':'soft');
   const count=!pinned&&clean.length>7?2:1;
   wordEvents.push({at:time,index,word});
   for(let syllable=0;syllable<count;syllable++){
    if(syllable)id='gruk-'+(random()<.5?'short':'soft');
    const clip=byId[id];if(!clip)throw Error('Missing speech clip '+id);
    // Match the selected anchors exactly; neighbouring notes provide the variation.
    const gain=pinned?1:(emphasis?1:.86+random()*.14);
    events.push({at:time,id,gain,wordIndex:index});previous=id;
    // Decay in the buffer finishes before the next sample starts.
    time+=clip.seconds+(syllable<count-1?.018:.025+random()*.045)/pace;
   }
   if(ending)time+=(question?.29:.23)/pace;
   else if(/[,;:]["'’”]*$/.test(word))time+=.13/pace;
  });
  const last=events.at(-1);
  return {text,events,wordEvents,duration:last?last.at+byId[last.id].seconds+.12:0};
 }


 const intents=[
  {id:'casual',name:'Casual',description:'Relaxed phrases, small pitch changes, and a soft finish.',choices:['soft','base','low','short'],gap:.045,pause:.24,pitch:0,ending:'fall',gain:.91},
  {id:'suspicious',name:'Suspicious',description:'Hesitant pauses, held vowels, and questioning endings.',choices:['low','long','soft','lift'],gap:.115,pause:.43,pitch:-.35,ending:'lift',gain:.86},
  {id:'pleased',name:'Pleased',description:'Lighter accents, a quicker rhythm, and occasional approving grunts.',choices:['lift','base','short','soft'],gap:.032,pause:.2,pitch:.7,ending:'lift',gain:.96},
  {id:'dismissive',name:'Dismissive',description:'Short, dry notes with a low, firm finish.',choices:['short','short','low','fall'],gap:.02,pause:.31,pitch:-.8,ending:'fall',gain:.84},
  {id:'boastful',name:'Boastful',description:'Held vowels and deliberate emphasis on Gruk and important words.',choices:['long','base','rough','long'],gap:.075,pause:.36,pitch:.15,ending:'rough',gain:1},
  {id:'excited',name:'Excited',description:'Quick bursts, strong accents, and an energetic finish.',choices:['short','rough','lift','short'],gap:.016,pause:.14,pitch:1.05,ending:'rough',gain:1}
 ];
 function plan(text,bank,options={}){
  const intent=intents.find(i=>i.id===options.intent);
  const value=Number(options.intensity);
  const intensity=Number.isFinite(value)?Math.max(0,Math.min(1,value)):.6;
  if(!intent||intensity===0){
   const neutral=neutralPlan(text,bank,options);
   return {...neutral,intent:intent?.id||'casual',intensity:0};
  }
  text=String(text).trim().slice(0,240);
  const words=text.match(/\S+/g)||[],byId=Object.fromEntries(bank.map(x=>[x.id,x]));
  const pace=Math.max(.7,Math.min(1.4,Number(options.pace)||1));
  let seed=(Number(options.seed)||17)>>>0,time=.08,previous='';
  const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
  const mix=(a,b)=>a+(b-a)*intensity,events=[],wordEvents=[];
  function add(id,gain,playbackRate,wordIndex,role='speech'){
   const clip=byId[id];if(!clip)throw Error('Missing speech clip '+id);
   const duration=clip.seconds/playbackRate;
   events.push({at:time,id,gain:Math.min(1,gain),playbackRate,duration,wordIndex,role});
   time+=duration;previous=id;
  }
  // Occasional reactions use this same voice bank, with no extra character voice.
  if(words.length>2&&intensity>=.55&&intent.id==='suspicious'&&random()<.45){
   add('gruk-long',.66,.97,-1,'hesitant grunt');time+=.12*intensity;
  }
  words.forEach((word,index)=>{
   const clean=word.toLowerCase().replace(/[^a-z]/g,'');
   const pinned=clean==='gruk'||clean==='an'||clean==='elf';
   const important=pinned||/\d/.test(word)||['ears','gear','sold','price','tested','thunder'].includes(clean);
   const question=/[?？]["'’”]*$/.test(word),emphasis=/[!！]["'’”]*$/.test(word),ending=/[.!?。！？]["'’”]*$/.test(word);
   const family=clean==='elf'?'elf':clean==='gruk'||clean==='an'?'gruk':random()<.76?'gruk':'elf';
   const neutralChoices=['base','short','soft','low','lift','rough'];
   const choices=random()<intensity?intent.choices:neutralChoices;
   let suffix=pinned?'base':question?'lift':emphasis?'rough':ending?intent.ending:choices[Math.floor(random()*choices.length)];
   if(!pinned&&family+'-'+suffix===previous)suffix=intent.id==='dismissive'?'low':'soft';
   wordEvents.push({at:time,index,word});
   const count=!pinned&&clean.length>7&&intent.id!=='dismissive'?2:1;
   for(let syllable=0;syllable<count;syllable++){
    const id=syllable?'gruk-'+(random()<.5?'short':'soft'):family+'-'+suffix;
    // Anchor samples keep their selected pitch; emotion lives around them.
    const semitones=pinned?0:mix(0,intent.pitch+(question?.3:0)+(random()-.5)*.35);
    const playbackRate=Math.pow(2,semitones/12);
    let gain=pinned?1:mix(.91,intent.gain)*(important?1:.91+random()*.09);
    if(!important&&['a','the','you','your','for','with','to','of','are'].includes(clean))gain*=mix(1,.83);
    add(id,gain,playbackRate,index);
    time+=(syllable<count-1?.018:mix(.05,intent.gap))*(.85+random()*.3)/pace;
   }
   if(ending)time+=mix(question?.29:.23,intent.pause)/pace;
   else if(/[,;:]["'’”]*$/.test(word))time+=mix(.13,intent.pause*.6)/pace;
   else if(intent.id==='suspicious'&&index===0)time+=.13*intensity/pace;
  });
  if(words.length>3&&intensity>=.65&&['pleased','boastful','excited'].includes(intent.id)&&random()<.35){
   add(intent.id==='pleased'?'gruk-soft':'gruk-rough',.73,1,-1,'approving grunt');
  }
  const last=events.at(-1);
  return {text,events,wordEvents,duration:last?last.at+last.duration+.12:0,intent:intent.id,intensity};
 }
 return {plan,intents};

});
