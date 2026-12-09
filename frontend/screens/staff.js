/* Shared helpers for Vaido staff screens: the app bar (brand, roles, store picker), pharmacist tabs,
   the demo-time pill, and the owner placeholder until Phase 6. No login in the demo: the store picker is "which counter am I at". */
const Staff = (() => {
  let cached = null;
  const I = Icon.svg;

  // ---------------------------------------------------------------- app bar
  const SECTIONS = [
    ['Pharmacy', [
      { id: 'counter', icon: 'counter', label: 'Counter' },
      { id: 'inbox', icon: 'bell', label: 'Alerts', count: 'inbox-count' },
      { id: 'pickups', icon: 'store', label: 'Pickups', count: 'pk-count' },
      { id: 'owner', icon: 'chart', label: 'Owner' },
    ]],
    ['Patient side', [
      { id: 'vphone', icon: 'phone', label: 'Patient phone' },
      { id: 'family', icon: 'family', label: 'Family', lang: 'en' },
      { id: 'meds', icon: 'pill', label: 'Patient app', note: 'Round 2' },
    ]],
    ['Present', [
      { id: 'demo', icon: 'clapper', label: 'Demo mode' },
    ]],
  ];
  const ROLES = SECTIONS.flatMap(([, items]) => items);
  const rb = document.querySelector('#rolebar');
  rb.innerHTML = `
    <a class="rb-brand" href="#home" aria-label="Vaido home">${Icon.logo(36)}<span><b>Vaido</b><small>Refills that come back</small></span></a>
    ${SECTIONS.map(([title, items]) => `
      <div class="rb-sec">${title}</div>
      <div class="rb-nav">${items.map(r => `<a href="#${r.id}" data-role="${r.id}">${I(r.icon, 18)}<span>${r.label}</span>${
        r.count ? `<span class="${r.count}"></span>` : r.note ? `<small>${r.note}</small>` : ''}</a>`).join('')}</div>`).join('')}
    <div class="rb-foot">
      <label class="rb-store" title="Which store's counter is this?">${I('store', 18)}
        <select id="storePick" aria-label="Store"></select><span class="chev">${I('chevronDown', 16)}</span></label>
      <p class="rb-note">${I('shield', 14)}<span>Vaido repeats what the doctor and pharmacist decided. It never gives medical advice.</span></p>
    </div>`;
  // Role links to patient-side screens count as the unlocking tap and pick a default language.
  rb.querySelectorAll('[data-role]').forEach(a => a.addEventListener('click', e => {
    const r = ROLES.find(x => x.id === a.dataset.role);
    if (!r || !r.lang) return;
    e.preventDefault();
    App.startAs(r.id, r.lang);
  }));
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

  // ---------------------------------------------------------------- pharmacist sub-tabs (Enrol | Alerts inbox)
  let inboxCount = null;
  function pharmTabs() { return ''; }   // Alerts now live in the sidebar with their count
  function setInboxCount(n) {
    inboxCount = n;
    document.querySelectorAll('.inbox-count').forEach(el => { el.innerHTML = n ? `<b class="count">${n}</b>` : ''; });
  }
  function setPickupCount(n) {
    document.querySelectorAll('.pk-count').forEach(el => { el.innerHTML = n ? `<b class="count info">${n}</b>` : ''; });
  }
  async function refreshInboxCount() {
    try {
      if (!cached) await pharmacy();
      const [d, p] = await Promise.all([App.api(`/api/inbox?store_id=${storeId()}`),
        App.api(`/api/refills/counts?store_id=${storeId()}`)]);
      setInboxCount(d.counts.open + d.counts.called);
      setPickupCount(p.requested + p.ready);
    } catch (e) { /* not critical */ }
  }

  // ---------------------------------------------------------------- demo clock bar (all scheduling uses this time)
  const bar = document.querySelector('#clockbar');
  const fmt = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  function drawClock(c) {
    const days = Math.round(c.offset_minutes / 1440 * 10) / 10;
    bar.querySelector('.cb-now').textContent = fmt(c.now);
    bar.querySelector('.cb-off').textContent = c.offset_minutes ? `+${days} day${days === 1 ? '' : 's'} ahead` : 'Real time';
  }
  async function loadClock() { try { drawClock(await App.api('/api/clock')); } catch (e) { /* offline */ } }
  async function moveClock(body, noneMsg = 'No more scheduled calls') {
    try {
      const c = await App.api('/api/clock', { method: 'POST', body });
      drawClock(c);
      bar.classList.remove('flash'); void bar.offsetWidth; bar.classList.add('flash');
      window.dispatchEvent(new CustomEvent('vaido:clock', { detail: c }));
      if (c.rang && c.rang.length) App.toast(`${c.rang.length} call${c.rang.length > 1 ? 's' : ''} ringing now`);
      refreshInboxCount();
    } catch (e) {
      App.toast(e.message === 'no_scheduled_call' ? noneMsg : 'Could not move the clock: ' + e.message);
    }
  }
  bar.setAttribute('role', 'group');
  bar.setAttribute('aria-label', 'Demo time controls');
  bar.innerHTML = `<span class="cb-label">${I('clock', 18)}<span>Demo time</span></span>
    <span class="cb-time"><b class="cb-now"></b><span class="cb-off"></span></span>
    <span class="cb-btns">
      <button data-c="now" title="Back to real time">${I('refresh', 16)}</button>
      <button data-c="d1">+1 day</button><button data-c="d7">+7 days</button>
      <button data-c="next" class="go">${I('skip', 16)} Next call</button>
      <button data-c="refill" title="Jump to the next refill-due call">${I('calendar', 16)} Refill date</button>
    </span>`;
  bar.addEventListener('click', e => {
    const b = e.target.closest('[data-c]');
    if (!b) return;
    const pid = +(localStorage.getItem('vaido.patient') || 0) || null;
    moveClock({ now: { action: 'now' }, d1: { action: 'days', days: 1 }, d7: { action: 'days', days: 7 },
      next: { action: 'next_call', patient_id: ['vphone', 'demo'].includes(App.state.screen) ? pid : null },
      refill: { action: 'next_call', call_type: 'refill_due', patient_id: ['vphone', 'demo'].includes(App.state.screen) ? pid : null } }[b.dataset.c],
    b.dataset.c === 'refill' ? 'No refill call scheduled' : 'No more scheduled calls');
  });
  setInterval(() => { if (!bar.hidden) loadClock(); }, 30000);

  return { pharmacy, storeId, store, pharmTabs, setInboxCount, setPickupCount, refreshInboxCount, loadClock };
})();

App.register('owner', {
  staff: true,
  wide: true,
  async render(root) {
    const { esc } = App;
    const ph = await Staff.pharmacy(true);
    const total = ph.stores.reduce((n, s) => n + s.patients, 0);
    const co = await App.api('/api/courses/summary');
    root.innerHTML = `
      <div class="page-head"><div>
        <h1>${esc(ph.name)}</h1>
        <p>Owner <b>${esc(ph.owner_name)}</b>, ${ph.stores.length} stores, ${total} patients enrolled</p>
      </div></div>
      <div class="card table-card">
        <table class="table">
          <thead><tr><th>Store</th><th>Pharmacist</th><th>Phone</th><th class="num">Patients enrolled</th></tr></thead>
          <tbody>${ph.stores.map(s => `
            <tr><td><span class="who"><span class="av">${esc(s.town[0])}</span>${esc(s.town)}</span></td>
                <td>${esc(s.pharmacist_name)}</td><td>${esc(s.phone)}</td><td class="num"><b>${s.patients}</b></td></tr>`).join('')}</tbody>
        </table>
      </div>
      <div class="pk-stats">
        <div class="card pk-stat owner-course"><small>Antibiotic courses completed</small>
          <b>${co.completion_pct == null ? '–' : co.completion_pct + '%'}</b>
          <span>${co.completed} completed, ${co.incomplete} incomplete, ${co.active} running</span></div>
      </div>
      <div class="card owner-soon">${Icon.svg('chart', 22)} The full owner dashboard (refills kept in rupees, lost refills, answer rate, stock forecast) arrives in Phase 6.</div>`;
  },
});
