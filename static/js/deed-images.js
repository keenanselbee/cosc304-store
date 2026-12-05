/* Private, bounded retries for the background renderer. Never persist image data. */
(() => {
  const active = new Set();
  const pause = (ms, signal) => new Promise((resolve, reject) => {
    const cancel = () => { clearTimeout(timer); reject(new DOMException('Cancelled', 'AbortError')); };
    const timer = setTimeout(() => { signal.removeEventListener('abort', cancel); resolve(); }, ms);
    signal.addEventListener('abort', cancel, {once: true});
    if (signal.aborted) cancel();
  });
  async function bytes(url, controller, type) {
    const attempts = type === 'image/png' || new URL(url, location.href).pathname.endsWith('/deed.webp') ? 6 : 4;
    active.add(controller);
    try {
      for (let attempt = 0; attempt < attempts; attempt++) {
        while (document.hidden) await pause(250, controller.signal);
        const timeout = setTimeout(() => controller.abort(), 10000);
        let response;
        try {
          response = await fetch(url, {credentials: 'same-origin', cache: 'no-store',
            redirect: 'error', signal: controller.signal});
          if (response.ok) {
            if (!response.headers.get('Content-Type')?.startsWith(type)) throw Error('Invalid deed image');
            return {blob: await response.blob(), filename: response.headers.get('Content-Disposition')?.match(/filename="?([^";]+)"?/)?.[1]};
          }
        } finally { clearTimeout(timeout); }
        if (![429, 503].includes(response.status) || attempt === attempts - 1) throw Error('Deed unavailable');
        const header = response.headers.get('Retry-After');
        const seconds = header && /^\d+$/.test(header) ? Number(header) : null;
        const delay = seconds !== null ? seconds * 1000 : Date.parse(header) - Date.now();
        await pause(Math.max(500, Number.isFinite(delay) ? delay : 2000) + Math.random() * 300, controller.signal);
      }
    } finally { active.delete(controller); }
  }
  async function image(url, controller) {
    const {blob} = await bytes(url, controller, 'image/webp');
    const value = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result); reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(blob);
    });
    if (controller.signal.aborted) throw new DOMException('Cancelled', 'AbortError');
    return value;
  }
  window.GrukDeeds = {image};
  const full = document.querySelector('[data-deed-image]');
  if (full) {
    const status = document.querySelector('.deed-status'), retry = document.querySelector('.deed-retry');
    const text = document.querySelector('.deed-text');
    let controller;
    const load = async () => {
      controller?.abort(); controller = new AbortController(); retry.hidden = true;
      status.textContent = 'Gruk is preparing your deed...';
      try {
        full.src = await image(full.dataset.deedImage, controller); await full.decode();
        full.hidden = false; status.textContent = ''; text.classList.add('sr-only');
      } catch (_) {
        full.removeAttribute('src'); full.hidden = true; text.classList.remove('sr-only');
        status.textContent = 'The image is unavailable. Your saved deed details are below.'; retry.hidden = false;
      }
    };
    retry.addEventListener('click', load); load();
    addEventListener('pagehide', () => controller?.abort());
    // Reauthorize the HTML text too after an account change in another page.
    addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
  }
  // Delegation also covers result popups and Loot entries created after startup.
  document.addEventListener('click', async event => {
    const link = event.target.closest('a[href]');
    if (!link || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const url = new URL(link.href, location.href);
    if (url.origin !== location.origin || !/^\/auction\/live\/(?:awards\/\d+\/deed|winnings\/\d+\/deed|deeds\/sample)\.png$/.test(url.pathname)) return;
    event.preventDefault();
    if (link.dataset.preparing) return;
    const label = link.textContent, controller = new AbortController();
    link.dataset.preparing = '1'; link.setAttribute('aria-busy', 'true'); link.textContent = 'Preparing PNG...';
    try {
      const {blob, filename} = await bytes(url.href, controller, 'image/png');
      if (!link.isConnected || controller.signal.aborted) return;
      const object = URL.createObjectURL(blob), download = document.createElement('a');
      download.href = object; download.download = filename || 'gruk-deed.png'; download.click();
      setTimeout(() => URL.revokeObjectURL(object), 1000);
      link.textContent = label;
    } catch (_) { link.textContent = 'Retry PNG download'; }
    finally { delete link.dataset.preparing; link.removeAttribute('aria-busy'); }
  });
  addEventListener('pagehide', () => {
    for (const controller of active) controller.abort();
    full?.removeAttribute('src');
  });
})();
