/* Shared helpers for Vaido staff screens (counter, owner), plus their Phase 0 placeholders.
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
    const lang = { phone: 'te', family: 'en' }[a.dataset.role];
    if (!lang) return;
    e.preventDefault();
    App.startAs(a.dataset.role, lang);
  }));

  return { pharmacy, storeId, store };
})();

App.register('counter', {
  staff: true,
  wide: true,
  async render(root) {
    const { esc } = App;
    await Staff.pharmacy();
    const s = Staff.store();
    root.innerHTML = `
      <section class="staff">
        <h1>🧑‍⚕️ Pharmacist counter</h1>
        <p class="sub">${esc(s.name)} · Pharmacist ${esc(s.pharmacist_name)}</p>
        <div class="soon">Counter enrolment (prescription → consent → play schedule → enrol) arrives in Phase 1.</div>
        <p><a href="#pharmacist">Open the Round 2 pharmacist voice entry</a></p>
      </section>`;
  },
});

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
