// Presentation-only roster regression; never creates server participants.
const assert = require('node:assert/strict');
module.exports = async function checkAudiencePresence(page, state) {
  const result = await page.evaluate(state => {
    const crowd = window.auctionAudience;
    const fixed = state.roster.filter(p => p.kind !== 'customer');
    const old = Array.from({length:200}, (_,i) => ({id:`old:${i}`, name:`Old ${i}`,
      kind:'customer', seat:i+7, present:false, race:'goblin'}));
    const active = Array.from({length:100}, (_,i) => ({id:`active:${i}`, name:`Guest ${i}`,
      kind:'customer', seat:i+207, present:true, race:i%2?'goblin':'orc'}));
    const update = customers => crowd.update([...fixed,...old,...customers], '', state.me.id,
      null, null, Date.now(), state.appearance_seed || '');
    try {
      update(active);
      const initial = crowd.members().filter(p => p.id.startsWith('active:'));
      update(active.slice(1));
      const departed = crowd.members();
      // Reused SQL numbers can precede existing people without moving them.
      update([{...active[0],id:'new:1',seat:7},...active.slice(1)]);
      const next = crowd.members();
      return {visible:initial.length, unique:new Set(initial.map(p=>p.seat)).size,
        departedGone:!departed.some(p=>p.id===active[0].id),
        newVisible:next.some(p=>p.id==='new:1'),
        stable:initial.slice(1).every(p=>next.find(q=>q.id===p.id)?.seat===p.seat),
        oldVisible:next.some(p=>p.id.startsWith('old:'))};
    } finally {
      crowd.update(state.roster, '', state.me.id, null, null, Date.now(), state.appearance_seed || '');
    }
  }, state);
  assert.equal(result.visible,100,'Offline history cannot hide current customers');
  assert.equal(result.unique,100,'Every current customer has a distinct place');
  assert(result.departedGone && result.newVisible && result.stable && !result.oldVisible);
  return result;
};
