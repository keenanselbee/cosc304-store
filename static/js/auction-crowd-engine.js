/* Local, bounded Web Audio mixer. Accepts a roster; never owns auction state. */
(function(root){'use strict';
 const P=root.AudiencePlan;
 class AudienceAudio{
  constructor(data,{context=null,destination=null,onUpdate=()=>{},onVoice=()=>{},canWarm=()=>true,loadEssential=null}={}){
   this.canWarm=canWarm;this.loadEssential=loadEssential;this.requests=new Map();this.controllers=new Set();
   this.onOnline=()=>{if(this.running)this.warmOptional();};root.addEventListener?.('online',this.onOnline);
   this.data=data;this.ctx=context;this.destination=destination;this.onUpdate=onUpdate;this.onVoice=onVoice;this.buffers=new Map();this.nodes=new Set();this.bedNodes=[];this.people=[];this.director=P.director(17);this.volume=data.defaultVolume;this.muted=false;this.running=false;this.generation=0;this.mode='idle';this.until=0;this.next=0;this.seen=new Set();this.peakNodes=0;this.destroyed=false;this.ownsContext=!context;
  }
  ramp(param,value,seconds=.2){const now=this.ctx.currentTime;if(param.cancelAndHoldAtTime)param.cancelAndHoldAtTime(now);else{const v=param.value;param.cancelScheduledValues(now);param.setValueAtTime(v,now);}param.linearRampToValueAtTime(value,now+seconds);}
  async load(){
   if(this.destroyed)throw Error('This mixer has been disposed.');
   if(!this.ctx){const C=root.AudioContext||root.webkitAudioContext;if(!C)throw Error('Audio is unavailable in this browser.');this.ctx=new C();}
   if(!this.master){this.master=this.ctx.createGain();this.master.gain.value=this.muted?0:this.volume;this.compressor=this.ctx.createDynamicsCompressor();this.compressor.threshold.value=-6;this.compressor.knee.value=6;this.compressor.ratio.value=12;this.compressor.attack.value=.003;this.compressor.release.value=.18;this.master.connect(this.compressor);this.compressor.connect(this.destination||this.ctx.destination);}
   await this.ctx.resume();if(this.ctx.state!=='running')throw Error('Click again to enable sound.');
   // Three idle beds can start the room. Optional voices must not gate it.
   if(!this.loading)this.loading=Promise.all(this.data.beds.filter(c=>c.id.endsWith('-idle')).map(c=>this.loadClip(c))).catch(e=>{this.loading=null;throw e;});
   await this.loading;
   this.warmOptional();
  }
  loadClip(clip){
   if(this.buffers.has(clip.id))return Promise.resolve(this.buffers.get(clip.id));
   if(this.requests.has(clip.id))return this.requests.get(clip.id);
   if(this.destroyed)return Promise.reject(Error('This mixer has been disposed.'));
   if(this.loadEssential&&clip.id.endsWith('-idle')){
    const promise=this.loadEssential(clip.url).then(buffer=>{
     if(!buffer)throw Error('Could not load crowd audio.');
     if(!this.destroyed)this.buffers.set(clip.id,buffer);return buffer;
    }).finally(()=>this.requests.delete(clip.id));
    this.requests.set(clip.id,promise);return promise;
   }
   const abort=new AbortController();this.controllers.add(abort);
   const timeout=setTimeout(()=>abort.abort(),10000);
   const promise=(async()=>{
    const response=await fetch(clip.url,{signal:abort.signal});
    if(!response.ok)throw Error('Could not load crowd audio.');
    const buffer=await this.ctx.decodeAudioData(await response.arrayBuffer());
    if(!this.destroyed)this.buffers.set(clip.id,buffer);
    return buffer;
   })().finally(()=>{clearTimeout(timeout);this.controllers.delete(abort);this.requests.delete(clip.id);});
   this.requests.set(clip.id,promise);return promise;
  }
  warmOptional(){
   if(this.warming||this.destroyed||this.buffers.size===this.data.beds.length+this.data.voices.length)return;
   // One background request, yielding to current/next dialogue and effects.
   this.warming=(async()=>{
    const clips=[...this.data.beds.filter(c=>!c.id.endsWith('-idle')),...this.data.voices];
    for(let pass=0;pass<2&&!this.destroyed;pass++)for(const clip of clips){
     if(this.buffers.has(clip.id))continue;
     while(!this.destroyed&&!this.canWarm())await new Promise(resolve=>setTimeout(resolve,200));
     if(this.destroyed)return;
     try{
      await this.loadClip(clip);
      if(this.running&&this.mode==='sale'&&clip.id.endsWith('-sale'))this.switchBeds('sale');
     }catch{ /* Optional failure stays isolated; one later retry is enough. */ }
    }
   })().finally(()=>{this.warming=null;});
  }
  async start(){if(this.running)return true;const generation=++this.generation;await this.load();if(generation!==this.generation||this.destroyed)return false;this.running=true;this.mode='idle';this.until=0;this.next=this.ctx.currentTime+.2;this.ramp(this.master.gain,this.muted?0:this.volume,.15);this.switchBeds('idle');this.timer=setInterval(()=>this.tick(),100);this.tick();return true;}
  makeNode(id,kind,gain,pan=0,rate=1){
   const source=this.ctx.createBufferSource(),level=this.ctx.createGain();source.buffer=this.buffers.get(id);source.playbackRate.value=rate;level.gain.value=gain;source.connect(level);let panner;
   if(kind==='voice'){panner=this.ctx.createStereoPanner();panner.pan.value=pan;level.connect(panner);panner.connect(this.master);}else level.connect(this.master);
   const node={source,level,panner,kind,id,retiring:false};this.nodes.add(node);this.peakNodes=Math.max(this.peakNodes,this.nodes.size);
   source.onended=()=>{this.nodes.delete(node);source.disconnect();level.disconnect();panner?.disconnect();};return node;
  }
  retire(node,seconds=.35){if(node.retiring)return;node.retiring=true;this.ramp(node.level.gain,0,seconds);try{node.source.stop(this.ctx.currentTime+seconds+.02);}catch{}}
  kill(node){try{node.source.stop();}catch{}node.source.disconnect();node.level.disconnect();node.panner?.disconnect();this.nodes.delete(node);}
  switchBeds(mode){
   for(const node of [...this.nodes])if(node.kind==='bed'&&node.retiring)this.kill(node);
   for(const node of this.bedNodes)this.retire(node,.5);
   this.bedNodes=[];const levels=P.levels(this.people).beds;
   for(const group of ['deep','rasp','light']){const id=this.buffers.has(group+'-'+mode)?group+'-'+mode:group+'-idle';const n=this.makeNode(id,'bed',0);n.group=group;n.source.loop=true;n.source.start(this.ctx.currentTime+.01,(this.ctx.currentTime*.31)%12);this.bedNodes.push(n);this.ramp(n.level.gain,levels[group]*(mode==='sale'?1.75:1),mode==='sale'?.35:1.2);}
  }
  setRoster(people){this.people=P.validRoster(people);if(this.running){const present=new Set(this.people.map(p=>p.id));for(const node of this.nodes)if(node.kind==='voice'&&!present.has(node.personId))this.retire(node,.08);const levels=P.levels(this.people).beds;for(const n of this.bedNodes)this.ramp(n.level.gain,levels[n.group]*(this.mode==='sale'?1.75:1),1.8);if(!this.people.length){this.mode='idle';this.until=0;this.switchBeds('idle');}this.next=Math.min(this.next,this.ctx.currentTime+.3);}this.emit();}
  setVolume(value){this.volume=Math.max(0,Math.min(1,Number(value)||0));if(this.master)this.ramp(this.master.gain,this.muted?0:this.volume,.05);}
  setMuted(value){this.muted=Boolean(value);if(this.master)this.ramp(this.master.gain,this.muted?0:this.volume,.05);this.emit();}
  endReaction({finishVoices=false}={}){this.mode='idle';this.until=0;this.next=Math.max(this.next,(this.ctx?.currentTime||0)+.3);if(!finishVoices)for(const n of [...this.nodes])if(n.kind==='voice')this.retire(n,.08);if(this.running)this.switchBeds('idle');}
  react(kind,eventId,duration=null){
   if(!this.running||!this.people.length||!['sale','laugh','surprise','interest'].includes(kind))return false;
   if(eventId&&this.seen.has(eventId))return false;
   if(eventId){this.seen.add(eventId);if(this.seen.size>128)this.seen.delete(this.seen.values().next().value);}
   if(this.mode==='sale')return false;
   this.mode=kind;this.until=this.ctx.currentTime+(kind==='sale'?Math.max(.1,Math.min(this.data.saleSeconds,duration??this.data.saleSeconds)):3);this.next=this.ctx.currentTime+.04;
   if(kind==='sale')this.switchBeds('sale');this.emit();return true;
  }
  playVoice(event,at){
   if(!this.buffers.has(event.id)||[...this.nodes].filter(n=>n.kind==='voice').length>=this.data.limits.foreground)return false;
   const node=this.makeNode(event.id,'voice',event.gain,event.pan,event.rate);node.personId=event.personId;node.source.start(at);this.onVoice(event);return true;
  }
  async audition(id){this.stop();const generation=this.generation;await this.load();const clip=this.data.voices.find(c=>c.id===id);if(!clip)return false;await this.loadClip(clip);if(generation!==this.generation||this.destroyed)return false;this.ramp(this.master.gain,this.muted?0:this.volume,.03);for(const n of [...this.nodes])this.kill(n);this.playVoice({id,personId:'audition',gain:.65,pan:0,rate:1},this.ctx.currentTime+.04);this.emit();return true;}
  tick(){
   if(!this.running)return;
   const now=this.ctx.currentTime;
   if(this.mode!=='idle'&&now>=this.until){const wasSale=this.mode==='sale';this.mode='idle';if(wasSale)this.switchBeds('idle');this.next=now+.3;}
   if(this.next<now)this.next=now+.02;
   if(this.people.length&&this.next<now+.18){const event=this.director.next(this.people,this.next,this.mode);this.playVoice(event,this.next);this.next+=event.next;}
   this.emit();
  }
  snapshot(){return {running:this.running,mode:this.mode,count:this.people.length,foreground:[...this.nodes].filter(n=>n.kind==='voice').length,background:[...this.nodes].filter(n=>n.kind==='bed').length,active:this.nodes.size,peakNodes:this.peakNodes,loaded:this.buffers.size,decodedBytes:[...this.buffers.values()].reduce((n,b)=>n+b.length*b.numberOfChannels*4,0),remaining:this.running?Math.max(0,this.until-(this.ctx?.currentTime||0)):0};}
  emit(){this.onUpdate(this.snapshot());}
  stop({fade=false}={}){this.generation++;clearInterval(this.timer);this.running=false;this.mode='idle';this.until=0;if(this.master)this.ramp(this.master.gain,0,fade?.35:.03);for(const n of this.nodes)this.retire(n,fade?.35:.035);this.bedNodes=[];this.emit();}
  async destroy(){this.stop();this.destroyed=true;root.removeEventListener?.('online',this.onOnline);for(const controller of this.controllers)controller.abort();for(const n of [...this.nodes])this.kill(n);this.master?.disconnect();this.compressor?.disconnect();if(this.ownsContext&&this.ctx)await this.ctx.close();}
 }
 root.AudienceAudio=AudienceAudio;
})(window);
