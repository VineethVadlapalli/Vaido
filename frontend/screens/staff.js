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
      { id: 'care', icon: 'users', label: 'Vaido Care' },
      { id: 'pickups', icon: 'store', label: 'Pickups', count: 'pk-count' },
      { id: 'owner', icon: 'chart', label: 'Shop owner' },
      { id: 'setup', icon: 'edit', label: 'Your pharmacy' },
      { id: 'help', icon: 'message', label: 'Help' },
    ]],
    ['Patient side', [
      { id: 'vphone', icon: 'phone', label: 'Patient phone' },
      { id: 'family', icon: 'family', label: 'Family', lang: 'en' },
    ]],
    ['Vaido team', [
      { id: 'admin', icon: 'chart', label: 'Admin' },
      { id: 'support', icon: 'box', label: 'Support desk', count: 'sd-count' },
    ]],
    ['Present', [
      { id: 'depth', icon: 'bulb', label: 'Under the hood' },
      { id: 'demo', icon: 'clapper', label: 'Demo mode' },
      { id: 'intended', icon: 'shield', label: 'Intended use' },
    ]],
  ];
  // Who is signed in decides the menu. A real pharmacy sees only its own pharmacy screens: no patient phone simulator,
  // no Vaido team pages, no demo tools (the pharmacist sees patient details on the Counter, not the patient's UI).
  // The demo sandbox sees everything but Admin; the Vaido team sees everything. With logins off, everything.
  // ?view=pharmacy still forces the pharmacy-only menu.
  const FORCED = new URLSearchParams(location.search).get('view') === 'pharmacy';
  let account = null;
  let ROLES = [];
  const pharmacyOnly = () => FORCED || (account && account.role === 'pharmacy');
  function sectionsFor() {
    if (pharmacyOnly()) return SECTIONS.slice(0, 1);
    if (account && account.role === 'demo') {
      return SECTIONS.map(([t, items]) => [t, items.filter(r => r.id !== 'admin')]);
    }
    return SECTIONS;
  }
  const rb = document.querySelector('#rolebar');
  function drawBar() {
    const secs = sectionsFor();
    ROLES = secs.flatMap(([, items]) => items);
    const who = account && account.auth ? `<div class="rb-who">${I('user', 16)}<span><b>${App.esc(account.pharmacy_name || 'Vaido')}</b>
        <small>${App.esc(account.role === 'demo' ? 'Demo: made-up data' : account.role === 'admin' ? 'Vaido team' : account.login)}</small></span>
        <button type="button" class="rb-out" id="signOut">Sign out</button></div>` : '';
    rb.innerHTML = `
    <a class="rb-brand" href="#${pharmacyOnly() ? 'counter' : 'home'}" aria-label="Vaido home">${Icon.logo(36)}<span><b>Vaido</b><small>Refills that come back</small></span></a>
    ${secs.map(([title, items]) => `
      <div class="rb-sec">${title}</div>
      <div class="rb-nav">${items.map(r => `<a href="#${r.id}" data-role="${r.id}">${I(r.icon, 18)}<span>${r.label}</span>${
        r.count ? `<span class="${r.count}"></span>` : r.note ? `<small>${r.note}</small>` : ''}</a>`).join('')}</div>`).join('')}
    <div class="rb-foot">
      <label class="rb-store" title="Which store's counter is this?">${I('store', 18)}
        <select id="storePick" aria-label="Store"></select><span class="chev">${I('chevronDown', 16)}</span></label>
      ${who}
      <p class="rb-note">${I('shield', 14)}<span>Vaido repeats what the doctor and pharmacist decided. It never gives medical advice.</span></p>
    </div>`;
    // Role links to patient-side screens count as the unlocking tap and pick a default language.
    rb.querySelectorAll('[data-role]').forEach(a => a.addEventListener('click', e => {
      const r = ROLES.find(x => x.id === a.dataset.role);
      if (!r || !r.lang) return;
      e.preventDefault();
      App.startAs(r.id, r.lang);
    }));
    const out = rb.querySelector('#signOut');
    if (out) out.addEventListener('click', async () => {
      try { await App.api('/api/auth/logout', { method: 'POST' }); } catch (e) { /* signed out anyway */ }
      try { localStorage.removeItem('vaido.store'); } catch (e) { /* ok */ }
      location.hash = 'login';
      location.reload();
    });
  }
  function setAccount(a) {
    account = a;
    cached = null;
    drawBar();
  }
  drawBar();
  // The free host wipes its disk on every restart. The browser that typed the shop's names keeps a copy and puts them
  // back the first time it sees the demo's names again, so the counter and every call say this shop's name.
  const SAVED = 'vaido.pharmacy.saved';
  const RECHECK_MS = 15000;   // an open tab notices a restart the next time a screen opens
  let checkedAt = 0;
  const savedNames = () => { try { return JSON.parse(localStorage.getItem(SAVED) || 'null'); } catch (e) { return null; } };
  function remember(ph) {
    if ((App.state.config || {}).logins) return;
    try {
      if (ph.demo_names) localStorage.removeItem(SAVED);
      else localStorage.setItem(SAVED, JSON.stringify({ name: ph.name, owner_name: ph.owner_name || '',
        stores: ph.stores.map(s => ({ town: s.town, pharmacist_name: s.pharmacist_name, phone: s.phone || '' })) }));
    } catch (e) { /* private mode: names last until the next restart */ }
  }
  async function restoreNames(ph, mine) {
    try {
      const r = await App.api('/api/pharmacy/restore', { method: 'POST', body: mine });
      if (r.restored) { resetPicker(); App.toast(`Your pharmacy's names are back: ${r.name}`); }
      return r;
    } catch (e) { return ph; }
  }

  function resetPicker() {
    const sel = document.querySelector('#storePick');
    if (sel) { delete sel.dataset.filled; sel.replaceWith(sel.cloneNode(false)); }
  }

  async function pharmacy(force = false) {
    const mine = (App.state.config || {}).logins ? null : savedNames();   // with logins the server keeps the names
    if (!cached || force || (mine && Date.now() - checkedAt > RECHECK_MS)) {
      cached = await App.api('/api/pharmacy');
      checkedAt = Date.now();
    }
    if (mine && cached.demo_names) cached = await restoreNames(cached, mine);
    fillPicker(cached);
    drawDemoFlag(cached.demo_data);
    return cached;
  }

  async function reload() {   // after the pharmacy or a store is renamed or added
    cached = null;
    resetPicker();
    return pharmacy(true);
  }

  function storeId() {
    const saved = +(localStorage.getItem('vaido.store') || 0);
    const stores = cached ? cached.stores : [];
    return stores.some(s => s.id === saved) ? saved : (stores[0] || {}).id;
  }

  function store() {
    return (cached ? cached.stores : []).find(s => s.id === storeId()) || null;
  }

  // Demo data is always labelled as such (Phase 8)
  function drawDemoFlag(on) {
    let el = document.querySelector('#demoFlag');
    if (!el) {
      el = document.createElement('p');
      el.id = 'demoFlag';
      el.className = 'demo-flag';
      el.innerHTML = `${I('alert', 14)}<span><b>Demo data</b> Made-up patients for the demo. No real person's records.</span>`;
      document.querySelector('.rb-foot').prepend(el);
    }
    el.hidden = !on;
  }

  function fillPicker(ph) {
    const sel = document.querySelector('#storePick');
    if (!sel || sel.dataset.filled) return;
    sel.innerHTML = ph.stores.map(s => `<option value="${s.id}">${App.esc(s.town)}</option>`).join('');
    sel.closest('.rb-store').hidden = !ph.stores.length;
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
      if (!storeId()) return;                      // no store yet: nothing to count
      const [d, p, sd] = await Promise.all([App.api(`/api/inbox?store_id=${storeId()}`),
        App.api(`/api/refills/counts?store_id=${storeId()}`), App.api('/api/support/stats').catch(() => null)]);
      setInboxCount(d.counts.open + d.counts.called);
      setPickupCount(p.requested + p.ready);
      if (sd) document.querySelectorAll('.sd-count').forEach(el => { el.innerHTML = sd.open ? `<b class="count">${sd.open}</b>` : ''; });
    } catch (e) { /* not critical */ }
  }

  // ---------------------------------------------------------------- demo clock bar (all scheduling uses this time)
  const bar = document.querySelector('#clockbar');
  const fmt = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  function drawClock(c) {
    bar.querySelector('.cb-now').textContent = fmt(c.now);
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
      return c;
    } catch (e) {
      App.toast(e.message === 'no_scheduled_call' ? noneMsg : 'Could not move the clock: ' + e.message);
      return null;
    }
  }
  bar.setAttribute('role', 'group');
  bar.setAttribute('aria-label', 'Time controls');
  bar.innerHTML = `<span class="cb-label">${I('clock', 18)}</span>
    <span class="cb-time"><b class="cb-now"></b></span>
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

  // Screens that work on one store's data: before the first store exists, they point to Your pharmacy instead.
  const NEEDS_STORE = new Set(['counter', 'inbox', 'care', 'pickups', 'owner', 'vphone']);
  async function setupFirst(name, root) {
    if (!NEEDS_STORE.has(name)) return false;
    const ph = await pharmacy();
    if (ph.stores.length) return false;
    root.innerHTML = `<div class="card empty su-first">${I('store', 28)}<b>Set up your pharmacy first</b>
      Type your pharmacy's name and your store. Patients hear these names at the start of every call.
      <a class="btn primary" href="#setup">${I('edit', 16)} Your pharmacy</a>
      ${pharmacyOnly() ? '' : '<span class="hint">Or try the made-up sample pharmacy: <a href="#demo">Demo mode</a> → Start / reset demo.</span>'}</div>`;
    return true;
  }
  const allowed = name => (account && account.doctor) ? ['login', 'doctors', 'carelink'].includes(name)
    : (account && account.care) ? (name === 'login' || name === 'carelink')
    : name === 'login' || ROLES.some(r => r.id === name)
    || (!pharmacyOnly() && !(account && account.role === 'demo' && name === 'admin'));

  return { pharmacyOnly, setAccount, account: () => account, setupFirst, allowed, pharmacy, reload, remember, storeId, store, pharmTabs, setInboxCount, setPickupCount, refreshInboxCount, loadClock, moveClock, drawDemoFlag };
})();
