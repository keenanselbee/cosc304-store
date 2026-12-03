// Presentation choices only; authenticated IDs and accepted bids come from the server.
(function(root, factory) {
  const api = factory();
  if (typeof module === 'object') module.exports = api; else root.AuctionBidPlan = api;
})(typeof globalThis === 'object' ? globalThis : this, function() {
  function seed(id) {
    let value = 0;
    for (const c of id || '') value = (Math.imul(value, 31) + c.charCodeAt(0)) >>> 0;
    return value;
  }
  function profile(bank, actor, appearance) {
    if (!bank || !actor) return null;
    if (actor.kind === 'admin') return bank.profiles.find(p => p.id === 'gruk');
    if (actor.kind === 'npc') return bank.profiles.find(p => p.name === actor.name);
    if (!appearance) return null;
    const voice = seed(actor.id) % 5 === 0 ? 'feminine' : 'masculine';
    return bank.profiles.find(p => p.id !== 'gruk' && !p.npc_only && p.race === appearance.race && p.voice === voice);
  }
  function picker(random = Math.random) {
    const bags = new Map(), last = new Map();
    return function next(bank, actor, appearance) {
      const chosen = profile(bank, actor, appearance);
      if (!chosen) return null;
      const key = actor.id + ':' + chosen.id;
      let bag = bags.get(key);
      if (!bag?.length) {
        bag = bank.clips.filter(c => c.profile === chosen.id).slice();
        for (let i = bag.length - 1; i > 0; i--) {
          const j = Math.floor(random() * (i + 1)); [bag[i], bag[j]] = [bag[j], bag[i]];
        }
        if (bag.length > 1 && bag.at(-1).id === last.get(key)) [bag[0], bag[bag.length - 1]] = [bag.at(-1), bag[0]];
        bags.set(key, bag);
        if (bags.size > 128) { const oldest = bags.keys().next().value; bags.delete(oldest); last.delete(oldest); }
      }
      const clip = bag.pop(); if (!clip) return null;
      last.set(key, clip.id);
      const identityPitch = actor.kind === 'customer' ? .97 + (seed(actor.id) % 61) / 1000 : 1;
      return {...clip, rate: identityPitch * (.985 + random() * .03)};
    };
  }
  function largeRaise(previous, bid, lastReactionAt = -Infinity) {
    if (!previous || !bid || previous.round_id !== bid.round_id) return false;
    const increase = bid.amount - previous.amount;
    return previous.amount > 0 && increase >= 20 && increase >= previous.amount * .5 &&
      Number.isFinite(bid.time) && bid.time - lastReactionAt >= 4000;
  }
  function volumeScale(previousAmount, amount) {
    if (!Number.isFinite(previousAmount) || previousAmount <= 0 || !Number.isFinite(amount)) return .8;
    return .8 + .55 * Math.max(0, Math.min(1, (amount - previousAmount) / previousAmount));
  }
  return {seed, profile, picker, largeRaise, volumeScale};
});
