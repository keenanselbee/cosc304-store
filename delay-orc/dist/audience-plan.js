/* Shared deterministic crowd choices: browser playback and offline demos. */
(function(root,factory){const api=factory();if(typeof module==='object')module.exports=api;else root.AudiencePlan=api;})(typeof globalThis==='object'?globalThis:this,function(){
 'use strict';
 const races=['orc','ogre','goblin','troll','dragonborn','tiefling','elf'];
 const casts={balanced:['orc','orc','ogre','goblin','orc','troll','ogre','goblin','dragonborn','orc','tiefling','elf'],brutes:['ogre','orc','ogre','troll','orc','orc'],goblins:['goblin','goblin','orc','goblin','ogre']};
 function random(seed=17){let s=seed>>>0;return()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};}
 function roster(count=25,feminine=.2,mix='balanced',seed=17){const r=random(seed),list=casts[mix]||casts.balanced;return Array.from({length:Math.max(0,Math.min(107,Math.round(count)))},(_,i)=>({id:'demo-'+i,race:list[i%list.length],voice:r()<feminine?'feminine':'masculine',pan:(i%2?1:-1)*(.2+r()*.6),depth:r()}));}
 function validRoster(people){const ids=new Set();return people.slice(0,107).filter(p=>p&&typeof p.id==='string'&&!ids.has(p.id)&&ids.add(p.id)).map(p=>({...p,race:races.includes(p.race)?p.race:'orc',voice:p.voice==='feminine'?'feminine':'masculine',pan:Math.max(-.85,Math.min(.85,Number(p.pan)||0)),depth:Math.max(0,Math.min(1,Number(p.depth)||0))}));}
 function group(p){return p.voice==='feminine'?'light':p.race==='goblin'?'rasp':'deep';}
 function levels(people){const n=people.length,full=n?Math.log1p(n)/Math.log(108):0,counts={deep:0,rasp:0,light:0};for(const p of people)counts[group(p)]++;return {full,beds:Object.fromEntries(Object.entries(counts).map(([k,v])=>[k,n?.24*full*Math.sqrt(v/n):0])),gap:n?Math.max(.38,2.8-2.5*full):Infinity};}
 function director(seed=17){const rnd=random(seed),recent=[],last=new Map();return {next(people,at,mode='idle'){
  if(!people.length)return null;
  const available=people.filter(p=>at-(last.get(p.id)??-100)>2),pool=available.length?available:people;
  let p=pool[Math.floor(rnd()*pool.length)];
  const mood=mode==='sale'?'shout':mode==='laugh'?'chuckle':mode==='surprise'?'gasp':mode==='interest'?'gasp':rnd()<.18?'chuckle':'murmur';
  let id=p.race+'-'+p.voice+'-'+mood;
  for(let i=0;i<5&&recent.includes(id)&&pool.length>1;i++){p=pool[Math.floor(rnd()*pool.length)];id=p.race+'-'+p.voice+'-'+mood;}
  recent.push(id);if(recent.length>3)recent.shift();last.set(p.id,at);
  return {id,personId:p.id,race:p.race,voice:p.voice,at,rate:.94+rnd()*.12,pan:p.pan,gain:(mode==='sale'?.53:mode==='idle'?.22:.32)*(1-.35*p.depth)*(.85+rnd()*.3),next:mode==='sale'?.20+rnd()*.16:mode==='idle'?levels(people).gap*(.65+rnd()*.75):.4+rnd()*.4};
 }};}
 return {races,random,roster,validRoster,group,levels,director};
});
