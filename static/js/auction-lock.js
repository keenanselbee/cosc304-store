// Invite a visit without moving the wooden board or competing with the unlock.
(() => {
  if (document.documentElement.classList.contains('is-renovations')) return;
  const link = document.querySelector('[data-gruk-auction]');
  const icon = link?.querySelector('.auction-lock svg');
  if (!icon) return;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  let timer, animation;
  function schedule() {
    clearTimeout(timer);
    animation?.cancel();
    if (document.hidden || motion.matches || link.dataset.unlocked === 'true') return;
    timer = setTimeout(() => {
      if (document.hidden || motion.matches || link.dataset.unlocked === 'true') return;
      animation = icon.animate([
        {transform: 'rotate(0deg)'}, {transform: 'rotate(-12deg)'},
        {transform: 'rotate(10deg)'}, {transform: 'rotate(-7deg)'},
        {transform: 'rotate(4deg)'}, {transform: 'rotate(0deg)'},
      ], {duration: 480, easing: 'ease-in-out'});
      animation.finished.then(schedule).catch(() => {});
    }, 3000 + Math.random() * 3000);
  }
  new MutationObserver(schedule).observe(link, {attributes: true, attributeFilter: ['data-unlocked']});
  document.addEventListener('visibilitychange', schedule);
  motion.addEventListener('change', schedule);
  window.addEventListener('pagehide', () => { clearTimeout(timer); animation?.cancel(); });
  window.addEventListener('pageshow', schedule);
  schedule();
})();
