const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const param=()=>({value:0,cancelScheduledValues(){},setValueAtTime(){},linearRampToValueAtTime(){}});
const node=()=>({connect(){},disconnect(){},gain:param(),playbackRate:{},pan:{},start(){},stop(){}});
test('idle beds start before optional voices; optional failures and priority pauses are isolated',async()=>{
 let warm=false,failures=0,offline=true;const listeners={};
 const requested=[];
 const ctx={currentTime:0,state:'running',destination:{},resume:async()=>{},
  createGain:node,createBufferSource:node,createStereoPanner:node,
  createDynamicsCompressor:()=>({...node(),threshold:{},knee:{},ratio:{},attack:{},release:{}}),
  decodeAudioData:async()=>({length:120,numberOfChannels:1})};
 const window={addEventListener:(name,fn)=>{listeners[name]=fn;},removeEventListener:name=>{delete listeners[name];},AudiencePlan:{director:()=>({next:()=>({id:'voice',next:1})}),validRoster:x=>x,levels:()=>({beds:{deep:1,rasp:1,light:1}})}};
 vm.runInNewContext(fs.readFileSync('static/js/auction-crowd-engine.js','utf8'),{
  window,setTimeout,clearTimeout,setInterval,clearInterval,AbortController,
  fetch:async url=>{requested.push(url);if(url==='broken'&&offline){failures++;throw Error('offline');}return {ok:true,arrayBuffer:async()=>new ArrayBuffer(0)};}
 });
 const data={defaultVolume:.5,saleSeconds:2,limits:{foreground:4},
  beds:['deep','rasp','light'].flatMap(g=>['idle','sale'].map(m=>({id:g+'-'+m,url:g+'-'+m}))),
  voices:[{id:'broken',url:'broken'},{id:'voice',url:'voice'}]};
 const mixer=new window.AudienceAudio(data,{context:ctx,canWarm:()=>warm});
 try{
  await mixer.start();
  assert.equal(mixer.snapshot().running,true);assert.equal(mixer.snapshot().loaded,3);
  assert.equal(requested.length,3,'Optional requests wait for priority audio');
  assert.equal(mixer.playVoice({id:'voice'},0),false);
  mixer.setRoster([{id:'guest'}]);mixer.react('sale','sale-1');
  assert(mixer.bedNodes.every(n=>n.id.endsWith('-idle')),'Sale falls back to ready ambience');
  warm=true;await mixer.warming;
  assert.equal(failures,2,'Only one retry for a failed optional clip');
  assert(mixer.buffers.has('voice'),'One failed clip does not abort the others');
  assert(mixer.bedNodes.every(n=>n.id.endsWith('-sale')));
  offline=false;listeners.online();await mixer.warming;
  assert(mixer.buffers.has('broken'),'Reconnecting recovers missing optional clips');
  mixer.stop();assert.equal(mixer.running,false);
 }finally{await mixer.destroy();}
 assert.equal(mixer.controllers.size,0);
 assert.equal(listeners.online,undefined);
});
