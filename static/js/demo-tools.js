(() => {
  'use strict';
  const panel = document.querySelector('#demo-tools'), menu = document.querySelector('#tools-menu');
  if (!panel || !menu) return;
  const queue = panel.querySelector('[data-demo-action="queue"]'), cancel = panel.querySelector('[data-demo-action="cancel"]');
  const status = document.querySelector('#demo-tools-status');
  let pending = false, timer;
  async function refresh(action) {
    if (pending) return;
    clearTimeout(timer); pending = true; queue.disabled = true;
    if (cancel) cancel.disabled = true;
    const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), 8000);
    let nextDelay = 5000;
    try {
      const response = await fetch(panel.dataset.url, {method: action ? 'POST' : 'GET', cache: 'no-store',
        signal: controller.signal, headers: action ? {'Content-Type':'application/json','X-CSRF-Token':panel.dataset.csrf} : {},
        ...(action ? {body:JSON.stringify({action})} : {})});
      const data = await response.json();
      if (!response.ok) {
        nextDelay = Math.max(5000, Number(response.headers.get('Retry-After') || 0) * 1000);
        throw Error(data.error || 'Demo controls unavailable.');
      }
      queue.textContent = ({queued:'Demo queued',active:'Demo active'})[data.status] || 'Queue demo';
      queue.disabled = !data.can_queue;
      if (cancel) { cancel.hidden = data.status !== 'queued'; cancel.disabled = false; }
      status.textContent = data.status === 'busy' ? 'Available when the auction is empty and idle.' : '';
    } catch (error) {
      status.textContent = error.name === 'AbortError' ? 'Connection timed out. Checking again…' : error.message;
    } finally {
      clearTimeout(timeout); pending = false;
      if (menu.open && !document.hidden) timer = setTimeout(() => refresh(), nextDelay);
    }
  }
  panel.querySelectorAll('[data-demo-action]').forEach(button => button.addEventListener('click', () => refresh(button.dataset.demoAction)));
  menu.addEventListener('toggle', () => { clearTimeout(timer); if (menu.open) refresh(); });
  document.addEventListener('visibilitychange', () => { clearTimeout(timer); if (!document.hidden && menu.open) refresh(); });
  window.addEventListener('pagehide', () => clearTimeout(timer));
})();
