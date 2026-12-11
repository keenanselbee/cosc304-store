/* Optional disappearance reaction. The approved general audience engine stays unchanged. */
(function(root){'use strict';
 class ShockAudience extends root.AudienceAudio{
  constructor(data,shock,options){super(data,options);this.shockData=shock;this.shockState=null;this.launchTimer=null;}
  async load(){await super.load();if(!this.shockLoading)this.shockLoading=Promise.all(this.shockData.clips.map(async clip=>{const r=await fetch(clip.url,{signal:this.abort.signal});if(!r.ok)throw Error('Could not load the gasp audio.');this.buffers.set(clip.id,await this.ctx.decodeAudioData(await r.arrayBuffer()));})).catch(e=>{this.shockLoading=null;throw e;});await this.shockLoading;}
  shock(variant=this.shockData.defaultVariant,eventId){
   if(!this.running||!this.people.length||this.shockState||!this.shockData.variants.some(v=>v.id===variant)||eventId&&this.seen.has(eventId))return false;
   if(eventId){this.seen.add(eventId);if(this.seen.size>128)this.seen.delete(this.seen.values().next().value);}
   const start=this.ctx.currentTime,state={variant,start,returned:false,launched:false};this.shockState=state;this.mode='vanish';this.until=start+this.shockData.duration;this.next=Infinity;
   // Cut both current and retiring cheers, then create the gasps after those nodes end.
   for(const n of this.nodes){this.ramp(n.level.gain,0,.04);n.retiring=true;try{n.source.stop(start+.05);}catch{}}
   this.bedNodes=[];
   this.launchTimer=setTimeout(()=>{
    if(!this.running||this.shockState!==state)return;
    for(const n of [...this.nodes])if(n.retiring)this.kill(n);
    const levels=root.AudiencePlan.levels(this.people).beds;
    for(const group of ['deep','rasp','light']){
     if(!levels[group])continue;
     const n=this.makeNode('shock-'+variant+'-'+group,'voice',levels[group]/.24*.64);n.shockGroup=group;
     n.source.start(Math.max(this.ctx.currentTime+.005,start+this.shockData.reactionDelay));
    }
    state.launched=true;this.emit();
   },65);this.emit();return true;
  }
  react(kind,eventId,variant){if(kind==='vanish')return this.shock(variant,eventId);if(this.shockState)return false;return super.react(kind,eventId);}
  setRoster(people){
   if(!this.shockState)return super.setRoster(people);
   this.people=root.AudiencePlan.validRoster(people);
   if(!this.people.length){this.cancelShock();return;}
   const levels=root.AudiencePlan.levels(this.people).beds;
   for(const n of this.nodes)if(n.shockGroup)this.ramp(n.level.gain,levels[n.shockGroup]/.24*.64,.12);
   if(this.shockState.returned)for(const n of this.bedNodes)this.ramp(n.level.gain,levels[n.group],.4);
   this.emit();
  }
  cancelShock(){
   if(!this.running){this.stop();return;}
   clearTimeout(this.launchTimer);this.shockState=null;this.until=0;
   for(const n of [...this.nodes])this.kill(n);this.bedNodes=[];this.mode='idle';
   if(this.running){this.switchBeds('idle');this.next=this.ctx.currentTime+.4;}this.emit();
  }
  tick(){
   const state=this.shockState;if(!state)return super.tick();if(!this.running)return;
   const now=this.ctx.currentTime;
   if(now>=state.start+this.shockData.returnAt&&!state.returned){state.returned=true;this.switchBeds('idle');}
   if(now>=this.until){this.shockState=null;this.mode='idle';this.next=now+.3;return super.tick();}this.emit();
  }
  snapshot(){return {...super.snapshot(),shockVariant:this.shockState?.variant||null,shockElapsed:this.shockState?Math.max(0,(this.ctx?.currentTime||0)-this.shockState.start):null};}
  stop(){clearTimeout(this.launchTimer);this.shockState=null;super.stop();}
 }
 root.ShockAudience=ShockAudience;
})(window);
