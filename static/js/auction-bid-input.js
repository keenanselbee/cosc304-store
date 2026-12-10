// Click and hold share one cadence. No queued clicks or catch-up bursts.
(() => {
  function create({submit, context, now = Date.now, schedule = setTimeout, cancel = clearTimeout}) {
    let last = -Infinity, held = null, timer;
    function stop() { held = null; cancel(timer); }
    function attempt() {
      if (!context() || now() - last < 1000) return false;
      if (!submit()) return false;
      last = now(); return true;
    }
    function repeat() {
      if (!held || held !== context()) { stop(); return; }
      attempt(); timer = schedule(repeat, 100);
    }
    function press() {
      stop(); held = context();
      if (held) repeat();
    }
    return {attempt, press, stop, remaining: () => Math.max(0, 1000 - (now() - last))};
  }
  if (typeof module !== 'undefined') module.exports = {create};
  else window.auctionBidInput = {create};
})();
