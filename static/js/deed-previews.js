(() => {
  'use strict';
  const jobs = [...document.querySelectorAll('[data-deed-preview]')].map(image => {
    const card = image.closest('.auction-deed-card');
    return {image, status: card.querySelector('.deed-preview-status'),
      retry: card.querySelector('.deed-preview-retry'), state: 'queued',
      visible: false, attempts: 0, readyAt: 0, controller: null};
  });
  if (!jobs.length) return;
  let running = 0, resumeAt = 0, wake, suspended = false;
  function delay(response, attempts) {
    const value = response?.headers.get('Retry-After');
    const seconds = value && /^\d+$/.test(value) ? Number(value) : null;
    const until = value && seconds === null ? Date.parse(value) : NaN;
    const milliseconds = seconds !== null ? seconds * 1000
      : Number.isFinite(until) ? until - Date.now() : Math.min(8000, 1000 * 2 ** (attempts - 1));
    return Math.max(250, milliseconds) + Math.random() * 300;
  }
  function failed(job, message, retryable) {
    job.state = 'failed'; job.status.textContent = message;
    job.retry.hidden = !retryable;
  }
  function retryLater(job, response) {
    job.readyAt = Date.now() + delay(response, job.attempts);
    // A busy server or shared-IP limit pauses this whole gallery, not just one image.
    if (response) resumeAt = Math.max(resumeAt, job.readyAt);
    if (job.attempts >= 6) { failed(job, 'Preview unavailable. You can still open the deed.', true); return; }
    job.state = 'queued'; job.status.textContent = 'Gruk is busy. Retrying preview...';
  }
  async function load(job) {
    running++; job.state = 'loading'; job.attempts++;
    job.retry.hidden = true; job.status.textContent = 'Gruk is preparing your deed...';
    const controller = new AbortController(); job.controller = controller;
    try {
      const response = await fetch(job.image.dataset.deedPreview, {
        credentials: 'same-origin', cache: 'no-store', redirect: 'error', signal: controller.signal,
      });
      if ([429, 503].includes(response.status)) { retryLater(job, response); return; }
      if (!response.ok) {
        const denied = [401, 403, 404].includes(response.status);
        failed(job, denied ? 'Preview unavailable for this account.' : 'Preview unavailable. Open the deed or retry.', !denied);
        return;
      }
      if (!response.headers.get('Content-Type')?.startsWith('image/webp')) {
        failed(job, 'Preview unavailable. Open the deed or retry.', true); return;
      }
      const blob = await response.blob();
      if (controller.signal.aborted) throw new DOMException('Cancelled', 'AbortError');
      // The site's CSP permits data images, not blob URLs. Keep this private
      // preview in page memory only and clear it when leaving the page.
      const dataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result); reader.onerror = () => reject(reader.error);
        reader.readAsDataURL(blob);
      });
      if (controller.signal.aborted) throw new DOMException('Cancelled', 'AbortError');
      job.image.src = dataUrl;
      await job.image.decode();
      if (controller.signal.aborted) throw new DOMException('Cancelled', 'AbortError');
      job.image.hidden = false; job.status.hidden = true; job.state = 'done';
    } catch (error) {
      job.image.removeAttribute('src');
      if (controller.signal.aborted) { job.state = 'queued'; job.attempts--; }
      else retryLater(job, null);
    } finally {
      job.controller = null; running--; pump();
    }
  }
  function pump() {
    clearTimeout(wake);
    if (suspended || document.hidden || running >= 2) return;
    const waiting = jobs.filter(job => job.visible && job.state === 'queued');
    if (!waiting.length) return;
    const now = Date.now();
    for (const job of waiting) {
      if (running >= 2 || now < resumeAt) break;
      if (now >= job.readyAt) load(job);
    }
    const pending = waiting.filter(job => job.state === 'queued');
    if (pending.length && running < 2) {
      const next = Math.max(resumeAt, Math.min(...pending.map(job => job.readyAt)));
      wake = setTimeout(pump, Math.min(2147483647, Math.max(50, next - Date.now())));
    }
  }
  for (const job of jobs) {
    job.retry.addEventListener('click', () => {
      job.attempts = 0; job.state = 'queued'; job.retry.hidden = true; pump();
    });
  }
  if ('IntersectionObserver' in window) {
    // Hidden images have no box; observe their always-sized link instead.
    const cards = new IntersectionObserver(entries => {
      for (const entry of entries) {
        jobs.find(job => job.image.parentElement === entry.target).visible = entry.isIntersecting;
      }
      pump();
    }, {rootMargin: '200px'});
    jobs.forEach(job => cards.observe(job.image.parentElement));
  } else { jobs.forEach(job => { job.visible = true; }); pump(); }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { clearTimeout(wake); jobs.forEach(job => job.controller?.abort()); }
    else pump();
  });
  window.addEventListener('pagehide', () => {
    suspended = true; clearTimeout(wake);
    for (const job of jobs) {
      job.controller?.abort();
      job.image.removeAttribute('src'); job.image.hidden = true;
      job.status.hidden = false; job.status.textContent = 'Open deed';
      if (job.state === 'done') { job.state = 'queued'; job.attempts = 0; }
    }
  });
  window.addEventListener('pageshow', () => { suspended = false; pump(); });
})();
