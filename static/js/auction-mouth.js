// One small, word-timed mouth overlay. No audio analyser or per-frame DOM work.
(() => {
  'use strict';
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  let motion, actor;
  function stop() {
    motion?.cancel(); motion = null;
    actor?.classList.remove('is-speaking'); actor = null;
  }
  function speak({text = '', words, seconds} = {}) {
    stop();
    actor = document.querySelector('.auction-item[data-item-slug="necronomicon"]');
    const mouth = actor?.querySelector('.necronomicon-mouth');
    if (!mouth || document.hidden) { actor = null; return; }
    const tokens = text.trim().split(/\s+/).filter(Boolean);
    seconds = Math.max(.3, Number(seconds) || tokens.length * .34 + .35);
    const timed = words?.length ? words : tokens.map((word, i) => ({word, at: .12 + i * (seconds - .3) / Math.max(1, tokens.length)}));
    actor.classList.add('is-speaking');
    const frames = [{opacity: 0, offset: 0, easing: 'steps(1,end)'}];
    for (let i = 0; i < timed.length; i++) {
      const start = Math.max(0, timed[i].at), next = timed[i + 1]?.at ?? seconds;
      // Close between words; punctuation leaves a longer, readable pause.
      const length = timed[i].word.replace(/[^a-z]/gi, '').length;
      const end = Math.min(seconds - .03, next - .065, start + Math.min(.65, .15 + length * .065));
      if (end <= start) continue;
      frames.push({opacity: 1, offset: start / seconds, easing: 'steps(1,end)'});
      if (end - start > .32) {
        frames.push({opacity: 0, offset: (start + (end - start) * .46) / seconds, easing: 'steps(1,end)'},
          {opacity: 1, offset: (start + (end - start) * .6) / seconds, easing: 'steps(1,end)'});
      }
      frames.push({opacity: 0, offset: end / seconds, easing: 'steps(1,end)'});
    }
    frames.push({opacity: 0, offset: 1});
    motion = mouth.animate(reduced.matches ? [{opacity: 1}, {opacity: 1}] : frames,
      {duration: seconds * 1000, fill: 'none'});
    motion.onfinish = stop;
  }
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  window.addEventListener('pagehide', stop);
  reduced.addEventListener('change', stop);
  window.auctionMouth = {speak, stop};
})();
