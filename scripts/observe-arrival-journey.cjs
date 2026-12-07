// Optional browser-only arrival measurement. No extra loads or UI bypasses.
module.exports = function observeArrivalJourney() {
  let saved;
  try { saved = JSON.parse(sessionStorage.getItem('arrival-journey')); } catch (_) {}
  const evidence = window.arrivalJourney = saved || {marks:{}, entryRequests:[], visibleGaps:[], audienceChanges:[]};
  const epoch = () => performance.timeOrigin + performance.now();
  const mark = (name, extra = {}) => {
    if (evidence.marks[name]) return;
    evidence.marks[name] = {epoch:epoch(), path:location.pathname, ...extra};
    window.recordArrivalMark?.(name).catch(() => {});
  };
  mark(location.pathname === '/auction' ? 'roomDocument' : 'shopDocument');
  document.addEventListener('DOMContentLoaded', () => {
    mark(location.pathname === '/auction' ? 'roomDomReady' : 'shopDomReady');
    const navigation=performance.getEntriesByType?.('navigation')[0];
    if(navigation){
      evidence.navigation??=[];
      evidence.navigation.push({path:location.pathname,requestMs:navigation.requestStart,
        headersMs:navigation.responseStart,bodyMs:navigation.responseEnd,domMs:performance.now(),
        transfer:navigation.transferSize});
    }
  }, {once:true});
  if(typeof PerformanceObserver!=='undefined'){
    evidence.resources??=[];
    new PerformanceObserver(list=>{
      for(const entry of list.getEntries()){
        const url=new URL(entry.name,location.href);
        if(url.origin!==location.origin)continue;
        evidence.resources.push({path:url.pathname,document:location.pathname,start:performance.timeOrigin+entry.startTime,
          request:performance.timeOrigin+entry.requestStart,headers:performance.timeOrigin+entry.responseStart,
          end:performance.timeOrigin+entry.responseEnd,bytes:entry.encodedBodySize,transfer:entry.transferSize,initiator:entry.initiatorType});
      }
    }).observe({type:'resource',buffered:true});
  }
  window.addEventListener('pagehide', () => {
    if(location.pathname === '/') mark('shopDeparture');
    sessionStorage.setItem('arrival-journey', JSON.stringify(evidence));
  });
  document.addEventListener('click', event => {
    if(event.target.closest?.('#quick-join')) mark('signupClick');
  }, true);
  document.addEventListener('auction-cue',event=>{
    if(event.detail.type==='dialogue')mark('firstDialogue',{
      cue:event.detail.id,slug:event.detail.item_slug,
      ...window.auctionAudio?.readiness?.(event.detail.text,event.detail.item_slug,event.detail.speaker)});
  });
  const fetch = window.fetch;
  window.fetch = function (...args) {
    const url = new URL(typeof args[0] === 'string' ? args[0] : args[0].url, location.href);
    let action;
    if(url.pathname === '/auction/entry') {
      try { action = JSON.parse(args[1]?.body || '{}').action; } catch (_) {}
    }
    const start = epoch();
    if(location.pathname === '/' && url.pathname === '/auction') mark('roomPreflightStart');
    return fetch.apply(this, args).then(response => {
      const headers=epoch();
      if(action) response.clone().json().then(body => {
        evidence.entryRequests.push({action,start,headers,end:epoch(),status:response.status,stage:body.stage});
        if(response.ok && body.stage === 'accepted') mark('signupAccepted');
      }).catch(() => {});
      if(location.pathname === '/' && url.pathname === '/auction') mark('roomPreflightHeaders');
      if(url.pathname.startsWith('/auction/live/') && response.ok) response.clone().json().then(body => {
        const state=body.state||body;
        if(state.me?.id) {
          const snapshot={epoch:epoch(),phase:state.phase,round:state.round?.id||null,
            item:state.round?.item?.slug||state.upcoming_item?.slug||null,paused:state.paused,
            present:(state.roster||[]).filter(p=>p.kind==='customer'&&p.present).length};
          evidence.states??=[];if(evidence.states.length<100)evidence.states.push(snapshot);
          mark('firstState', {actor:state.me.id,...snapshot});
          evidence.actor=state.me.id;
        }
      }).catch(() => {});
      return response;
    }, error => {
      if(action)evidence.entryRequests.push({action,start,end:epoch(),error:error.name||'FetchError'});
      throw error;
    });
  };
  const decoded = new WeakSet(), decode = HTMLImageElement.prototype.decode;
  HTMLImageElement.prototype.decode = function (...args) {
    return decode.apply(this,args).then(value=>{
      decoded.add(this);
      const source=this.currentSrc||this.src;
      if(source&&(!evidence.marks.sceneComplete||epoch()-evidence.marks.sceneComplete.epoch<3000)){
        evidence.decodes??=[];evidence.decodes.push({epoch:epoch(),path:new URL(source,location.href).pathname,priority:this.fetchPriority});
      }
      return value;
    });
  };
  const seenPeople = new Map(), gaps = new Map();
  let lastSummary='', lastSummaryAt=0,gateObserved=false;
  const loaded=image=>Boolean(image?.complete&&image.naturalWidth>0);
  function sample() {
    const room=document.querySelector('#auction-room'),scene=room?.querySelector('.room-scene');
    if(room&&scene) {
      if(!gateObserved&&window.auctionRoom){
        gateObserved=true;evidence.roomGateCalls=[];
        for(const name of ['holdLot','lotReady']){
          const original=window.auctionRoom[name];
          window.auctionRoom[name]=function(...args){
            evidence.roomGateCalls.push({name,epoch:epoch(),item:document.querySelector('#auction-stage .auction-item')?.dataset.itemSlug||null});
            return original.apply(this,args);
          };
        }
      }
      const background=room.querySelector('.room-background');
      const people=[...room.querySelectorAll('.audience-person')];
      const missingPeople=people.filter(p=>!p.classList.contains('has-character-art')||!loaded(p.querySelector('.audience-character-art')));
      const backgroundReady=loaded(background)&&decoded.has(background);
      const opacity=Number(getComputedStyle(scene).opacity);
      const visible=room.classList.contains('is-ready')&&opacity>0&&
        !['is-loading','is-item-blackout','is-awaiting-lot','is-result'].some(c=>room.classList.contains(c));
      const mountedItem=document.querySelector('#auction-stage .auction-item');
      const item=window.arrivalReadiness?.items?.findLast(i=>i.slug===mountedItem?.dataset.itemSlug);
      const itemReady=Boolean(item?.readyAt!==null&&item?.readyAt!==undefined);
      const fallback=room.classList.contains('is-item-unavailable');
      const summary={backgroundReady,itemReady,fallback,audience:people.length,missingPeople:missingPeople.length,opacity,
        itemSlug:mountedItem?.dataset.itemSlug||null,itemLoading:room.classList.contains('is-item-loading'),
        itemImages:Array.from(mountedItem?.querySelectorAll?.('.auction-item-art,.auction-item-head')||[],image=>({
          path:new URL(image.currentSrc||image.src,location.href).pathname,loaded:loaded(image),decoded:decoded.has(image)}))};
      if(backgroundReady)mark('backgroundDecoded');
      if(room.classList.contains('is-ready'))mark('revealStarted',summary);
      if(visible) {
        mark('firstSceneVisible',summary);
        evidence.initialPeople??=people.map(p=>p.dataset.person);
        if(opacity>=.999)mark('fadeComplete',summary);
        for(const person of people) {
          const id=person.dataset.person,ready=!missingPeople.includes(person);
          if(!seenPeople.has(id))seenPeople.set(id,{first:epoch(),initial:!evidence.marks.sceneComplete,ready});
          const prior=seenPeople.get(id);
          if(!prior.ready&&ready){evidence.audienceChanges.push({id,first:prior.first,readyAt:epoch(),initial:prior.initial});prior.ready=true;}
        }
        const missing=[...(!backgroundReady?['background']:[]),...(!itemReady?['item']:[]),...(fallback?['item-placeholder']:[]),...missingPeople.map(p=>'audience:'+p.dataset.person)];
        for(const key of missing)if(!gaps.has(key)){
          const gap={key,start:epoch(),end:null,initial:!key.startsWith('audience:')||evidence.initialPeople.includes(key.slice(9))};gaps.set(key,gap);evidence.visibleGaps.push(gap);
        }
        for(const [key,gap] of gaps)if(!missing.includes(key)){gap.end=epoch();gaps.delete(key);}
        if(backgroundReady&&itemReady&&!fallback&&people.length&&!missingPeople.length&&opacity>=.999)mark('sceneComplete',summary);
      }
      const signature=JSON.stringify({...summary,opacity:Math.round(opacity*10)/10});
      if(signature!==lastSummary&&epoch()-lastSummaryAt>=100){
        evidence.samples??=[];evidence.samples.push({epoch:epoch(),...summary});lastSummary=signature;lastSummaryAt=epoch();
      }
      if(window.auctionAudio?.snapshot().crowd?.running)mark('crowdPlaying');
      if(window.arrivalReadiness?.voices?.length)mark('firstDialogue',window.arrivalReadiness.voices[0]);
    }
    if(!evidence.marks.sceneComplete||epoch()-evidence.marks.sceneComplete.epoch<3000)requestAnimationFrame(sample);
  }
  requestAnimationFrame(sample);
};
