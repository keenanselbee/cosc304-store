const assert = require('node:assert/strict');
const plan = require('../static/js/auction-bid-plan.js');
const bank = require('../static/audio/auction/manifest.json').bidVoices;
let value = 123;
const pick = plan.picker(() => ((value = (Math.imul(value, 1664525) + 1013904223) >>> 0) / 4294967296));
for (const [name, profile] of [['Gruk','gruk'],['Morg','morg'],['Thrak','thrak'],['Durn','durn'],['Karr','karr'],['Nix','nix'],['Vesh','vesh'],['Zug','zug']]) {
  const actor = {id:'named:'+name, name, kind:name === 'Gruk' ? 'admin' : 'npc'};
  const calls = Array.from({length:30}, () => pick(bank, actor));
  assert(calls.every(c => c.profile === profile));
  for (let i=0;i<calls.length;i++) {
    assert(calls[i].rate >= .985 && calls[i].rate <= 1.015);
    if(i) assert.notEqual(calls[i].id,calls[i-1].id);
    if(i%3===0) assert.equal(new Set(calls.slice(i,i+3).map(c=>c.id)).size,3);
  }
}
for(const race of ['orc','ogre','goblin','troll','dragonborn','tiefling','elf']) {
  const voices = new Set();
  for(let i=1;i<=100;i++) {
    const actor={id:'customer:'+i,name:'Gruk',kind:'customer'},appearance={race};
    const profile=plan.profile(bank,actor,appearance); voices.add(profile.voice);
    assert.equal(profile.race,race);assert.notEqual(profile.id,'gruk');assert(!profile.npc_only);
    const call=pick(bank,actor,appearance);assert(call.rate>.95&&call.rate<1.05);
  }
  assert.equal(voices.size,2);
}
assert.equal(pick(bank,{id:'unknown',kind:'customer'},null),null);
assert.equal(plan.profile(bank,{id:'npc:3',name:'Vesh',kind:'npc'}).voice,'feminine');
assert.equal(plan.profile(bank,{id:'npc:3',name:'Vesh',kind:'npc'}).npc_only,true);
const bid = (amount, time = 10000, round_id = 1) => ({amount, time, round_id});
assert.equal(plan.largeRaise(null, bid(100)), false); // Opening offers do not count.
assert.equal(plan.largeRaise(bid(5), bid(10)), false); // 100%, but an ordinary raise.
assert.equal(plan.largeRaise(bid(20), bid(40)), true);
assert.equal(plan.largeRaise(bid(50), bid(75)), true); // Exact 50% boundary.
assert.equal(plan.largeRaise(bid(50), bid(70)), false);
assert.equal(plan.largeRaise(bid(20), bid(39)), false);
assert.equal(plan.largeRaise(bid(20), bid(40), 6001), false);
assert.equal(plan.largeRaise(bid(20), bid(40), 6000), true); // Exactly four seconds.
assert.equal(plan.largeRaise(bid(20, 9000, 2), bid(40)), false);
// Only the immediately preceding receipt matters when several arrive together.
assert.equal(plan.largeRaise(bid(35), bid(40)), false);
console.log('PASS: large-bid thresholds, opening/round guards, adjacent receipts and four-second cooldown.');
assert.equal(plan.volumeScale(null, 50), .8); // Opening bids have no previous offer.
assert.equal(plan.volumeScale(0, 50), .8);
assert.equal(plan.volumeScale(100, 100), .8);
assert.equal(plan.volumeScale(100, 50), .8);
assert.equal(plan.volumeScale(100, 125), .9375);
assert(Math.abs(plan.volumeScale(100, 150) - 1.075) < 1e-12);
assert.equal(plan.volumeScale(100, 200), 1.35);
assert.equal(plan.volumeScale(5, 1000000), 1.35); // No unbounded volume jumps.
assert.equal(plan.volumeScale(NaN, 100), .8);
assert.equal(plan.volumeScale(100, Infinity), .8);
console.log('PASS: proportional bid voice volume, opening baseline and maximum gain.');
console.log('PASS: all named bidders, seven races, both voice presentations, shuffled takes, bounded variation, and unknown-bidder fallback.');
