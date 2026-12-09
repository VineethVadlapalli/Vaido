/* Shared helpers for Vaido staff screens (counter, owner), plus the owner placeholder until Phase 6.
   The store picker in the role bar is the "which counter am I at" switch: no login in the demo. */
const Staff = (() => {
  let cached = null;

  async function pharmacy(force = false) {
    if (!cached || force) cached = await App.api('/api/pharmacy');
    fillPicker(cached);
    return cached;
  }

  function storeId() {
    const saved = +(localStorage.getItem('vaido.store') || 0);
    const stores = cached ? cached.stores : [];
    return stores.some(s => s.id === saved) ? saved : (stores[0] || {}).id;
  }

  function store() {
    return (cached ? cached.stores : []).find(s => s.id === storeId()) || null;
  }

  function fillPicker(ph) {
    const sel = document.querySelector('#storePick');
    if (!sel || sel.dataset.filled) return;
    sel.innerHTML = ph.stores.map(s => `<option value="${s.id}">${App.esc(s.town)}</option>`).join('');
    sel.value = String(storeId());
    sel.dataset.filled = '1';
    sel.addEventListener('change', () => {
      try { localStorage.setItem('vaido.store', sel.value); } catch (e) { /* private mode */ }
      App.render(App.state.screen);
    });
  }

  // Role bar links to patient-side screens count as the unlocking tap and pick a default language.
  document.querySelectorAll('#rolebar [data-role]').forEach(a => a.addEventListener('click', e => {
    const lang = { family: 'en' }[a.dataset.role];
    if (!lang) return;
    e.preventDefault();
    App.startAs(a.dataset.role, lang);
  }));

  // ---------------------------------------------------------------- pharmacist sub-tabs (Enrol | Alerts inbox)
  let inboxCount = null;
  function pharmTabs(active) {
    const n = inboxCount ? `<b class="count">${inboxCount}</b>` : '';
    return `<nav class="subtabs" aria-label="Pharmacist">
      <a href="#counter" class="${active === 'counter' ? 'on' : ''}">🧾 Enrol</a>
      <a href="#inbox" class="${active === 'inbox' ? 'on' : ''}">🔔 Alerts inbox <span class="inbox-count">${n}</span></a>
    </nav>`;
  }
  function setInboxCount(n) {
    inboxCount = n;
    document.querySelectorAll('.inbox-count').forEach(el => { el.innerHTML = n ? `<b class="count">${n}</b>` : ''; });
  }
  async function refreshInboxCount() {
    try {
      const d = await App.api(`/api/inbox?store_id=${storeId()}`);
      setInboxCount(d.counts.open + d.counts.called);
    } catch (e) { /* not critical */ }
  }

  // ---------------------------------------------------------------- demo clock bar (all scheduling uses this time)
  const bar = document.querySelector('#clockbar');
  const fmt = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  function drawClock(c) {
    const days = Math.round(c.offset_minutes / 1440 * 10) / 10;
    bar.querySelector('.cb-now').textContent = fmt(c.now);
    bar.querySelector('.cb-off').textContent = c.offset_minutes ? `(demo: +${days} day${days === 1 ? '' : 's'})` : '(real time)';
  }
  async function loadClock() { try { drawClock(await App.api('/api/clock')); } catch (e) { /* offline */ } }
  async function moveClock(body) {
    try {
      const c = await App.api('/api/clock', { method: 'POST', body });
      drawClock(c);
      window.dispatchEvent(new CustomEvent('vaido:clock', { detail: c }));
      if (c.rang && c.rang.length) App.toast(`📞 ${c.rang.length} call${c.rang.length > 1 ? 's' : ''} ringing`);
      refreshInboxCount();
    } catch (e) {
      App.toast(e.message === 'no_scheduled_call' ? 'No more scheduled calls' : '⚠️ ' + e.message);
    }
  }
  bar.innerHTML = `<span class="cb-label">🕒 Demo clock</span> <b class="cb-now"></b> <span class="cb-off"></span>
    <span class="cb-btns">
      <button data-c="now">Now</button><button data-c="d1">+1 day</button><button data-c="d7">+7 days</button>
      <button data-c="next">⏭ Next call</button>
      <button disabled title="Arrives in Phase 3">Refill date <small>(Phase 3)</small></button>
    </span>`;
  bar.addEventListener('click', e => {
    const b = e.target.closest('[data-c]');
    if (!b) return;
    const pid = +(localStorage.getItem('vaido.patient') || 0) || null;
    moveClock({ now: { action: 'now' }, d1: { action: 'days', days: 1 }, d7: { action: 'days', days: 7 },
      next: { action: 'next_call', patient_id: ['vphone', 'demo'].includes(App.state.screen) ? pid : null } }[b.dataset.c]);
  });
  setInterval(() => { if (!bar.hidden) loadClock(); }, 30000);

  return { pharmacy, storeId, store, pharmTabs, setInboxCount, refreshInboxCount, loadClock };
})();

App.register('owner', {
  staff: true,
  wide: true,
  async render(root) {
    const { esc } = App;
    const ph = await Staff.pharmacy(true);
    root.innerHTML = `
      <section class="staff">
        <h1>📊 Owner dashboard</h1>
        <p class="sub">${esc(ph.name)} · Owner ${esc(ph.owner_name)}</p>
        <table class="grid">
          <thead><tr><th>Store</th><th>Pharmacist</th><th>Phone</th><th class="num">Patients enrolled</th></tr></thead>
          <tbody>${ph.stores.map(s => `
            <tr><td>${esc(s.town)}</td><td>${esc(s.pharmacist_name)}</td><td>${esc(s.phone)}</td>
                <td class="num">${s.patients}</td></tr>`).join('')}</tbody>
        </table>
        <div class="soon">Refill, call and consent metrics arrive in Phase 6.</div>
      </section>`;
  },
});
