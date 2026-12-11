/* Provisional copy lives in the audition manifest; this planner accepts final text later. */
(function(root,factory){const api=factory();if(typeof module==='object')module.exports=api;else root.BookVoice=api;})(globalThis,function(){
 function random(seed){let s=seed>>>0;return()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};}
 const intents={dry:{gap:.11,rate:.98},offended:{gap:.075,rate:1.025},threat:{gap:.15,rate:.94},weary:{gap:.13,rate:.96}};
 function plan(text,bank,{seed=47,intent='dry'}={}){
  text=String(text).trim().slice(0,240);const words=text.match(/\S+/g)||[],rnd=random(seed),style=intents[intent]||intents.dry,events=[],cues=[];let cursor=.18,last='';
  words.forEach((word,index)=>{
   const letters=word.replace(/[^a-z]/gi,''),end=/[.!?]$/.test(word),long=letters.length>8;let choices=long?['held','ah','omen']:['ah','oh','eh','hum'];if(end)choices=['fall','omen'];if(intent==='threat'&&index===0)choices=['warning'];
   let id=choices[Math.floor(rnd()*choices.length)];if(id===last&&choices.length>1)id=choices[(choices.indexOf(id)+1)%choices.length];last=id;
   const clip=bank.find(s=>s.id===id);if(!clip)throw Error('Missing voice sample '+id);
   const rate=style.rate*(.975+rnd()*.05),gain=(long||end?1.08:1)*(.89+rnd()*.12);
   cues.push({word,index,at:cursor});events.push({id,at:cursor,rate,gain,wordIndex:index});cursor+=clip.coreSeconds/rate+style.gap+(end?.30:/[,;:]$/.test(word)?.16:0);
  });
  const duration=Math.max(cursor+.18,...events.map(e=>e.at+bank.find(s=>s.id===e.id).seconds/e.rate+.08));return {text,intent,events,cues,duration};
 }
 return {plan,intents};
});
