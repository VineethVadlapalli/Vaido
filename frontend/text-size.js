/* Large text on every screen (Phase 7): A / A+ / A++ in the footer. Scales the page content, the phone and the
   patient app together, and remembers the choice. */
(() => {
  const root = document.documentElement;
  const KEY = 'vaido.textsize';
  function set(v) {
    if (v) root.dataset.text = v; else delete root.dataset.text;
    try { localStorage.setItem(KEY, v || ''); } catch (e) { /* ok */ }
    document.querySelectorAll('[data-ts]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.ts === (v || ''))));
  }
  document.querySelectorAll('[data-ts]').forEach(b => b.addEventListener('click', () => set(b.dataset.ts)));
  let saved = '';
  try { saved = localStorage.getItem(KEY) || ''; } catch (e) { /* ok */ }
  set(saved);
})();
