/* Your pharmacy: the shop's own name, owner, and each store's place and pharmacist. Patients hear these names at the
   start of every call ("This is <pharmacy>, <pharmacist> ..."), so a pharmacy trying Vaido sees and hears itself. */
App.register('setup', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api, toast } = App;
    const I = Icon.svg;
    let ph = await Staff.pharmacy(true);
    if (!App.alive(epoch)) return;
    const pub = (App.state.config || {}).public_demo;

    function storeRow(s) {
      return `<form class="su-row" data-store="${s ? s.id : 'new'}">
          <label class="v-field">Place<input name="town" required minlength="2" maxlength="40" value="${s ? esc(s.town) : ''}" placeholder="e.g. Jayanagar, Bengaluru" autocomplete="off"></label>
          <label class="v-field">Pharmacist<input name="pharmacist_name" required minlength="2" maxlength="40" value="${s ? esc(s.pharmacist_name) : ''}" placeholder="Name patients know" autocomplete="off"></label>
          <label class="v-field">Shop phone (optional)<input name="phone" maxlength="20" inputmode="tel" value="${s ? esc(s.phone) : ''}" placeholder="+91" autocomplete="off"></label>
          <button class="btn ${s ? 'secondary' : 'primary'} sm" type="submit">${s ? `${I('check', 16)} Save` : `${I('plus', 16)} Add store`}</button>
        </form>`;
    }

    function draw() {
      const cur = Staff.store() || ph.stores[0] || {};
      root.innerHTML = `
        <div class="page-head"><div><h1>Your pharmacy</h1>
          <p>Type your shop's name, place and pharmacist. Patients hear these names at the start of every call.</p>
          <p class="su-mem">${I('check', 14)} This browser remembers them, and puts them back if the server restarts.</p></div></div>
        ${pub ? `<p class="su-notice">This link is a shared demo: a change here applies to everyone using it.</p>` : ''}
        <section class="card"><div class="card-h"><span class="ri-sm">${I('store', 18)}</span><h2>Pharmacy</h2></div>
          <form class="card-b su-row su-ph" id="suPh">
            <label class="v-field">Pharmacy name<input name="name" required minlength="2" maxlength="60" value="${esc(ph.name)}" autocomplete="off"></label>
            <label class="v-field">Owner<input name="owner_name" maxlength="60" value="${esc(ph.owner_name || '')}" placeholder="Who runs the business" autocomplete="off"></label>
            <button class="btn primary sm" type="submit">${I('check', 16)} Save</button>
          </form>
          <p class="hint su-say">Every call starts like this, in the patient's language: <b>“${esc(cur.call_open || '')}”</b></p>
        </section>
        <section class="card"><div class="card-h"><span class="ri-sm">${I('pin', 18)}</span><h2>Stores</h2>
          <span class="aside">${ph.stores.length} store${ph.stores.length === 1 ? '' : 's'}</span></div>
          <div class="card-b">
            ${ph.stores.map(storeRow).join('')}
            <p class="hint">Another branch? Add it here; it appears in the store picker at the bottom of the menu.</p>
            ${storeRow(null)}
          </div>
        </section>
        <p class="hint su-foot">The owner is the person who runs the business and pays for Vaido. In a small shop it is often the
          pharmacist; in a chain, the owner sees every store on the <a href="#owner">Shop owner</a> screen.
          <button class="linklike" type="button" id="suDemo">Use the demo pharmacy's names again</button></p>`;

      root.querySelector('#suPh').addEventListener('submit', e => save(e, '/api/pharmacy', 'PUT'));
      root.querySelectorAll('form[data-store]').forEach(f => f.addEventListener('submit', e => {
        const id = f.dataset.store;
        save(e, id === 'new' ? '/api/stores' : `/api/stores/${id}`, id === 'new' ? 'POST' : 'PUT');
      }));
      root.querySelector('#suDemo').addEventListener('click', async () => {
        ph = await api('/api/pharmacy/demo-names', { method: 'POST' });
        Staff.remember(ph);
        await done('Back to the demo pharmacy');
      });
    }

    async function save(e, path, method) {
      e.preventDefault();
      const form = e.target;
      const body = Object.fromEntries(new FormData(form).entries());
      const btn = form.querySelector('button');
      btn.disabled = true;
      try {
        ph = await api(path, { method, body });
        Staff.remember(ph);
        if (ph.new_store_id) try { localStorage.setItem('vaido.store', String(ph.new_store_id)); } catch (x) { /* ok */ }
        await done(ph.new_store_id ? 'Store added' : 'Saved');
      } catch (err) {
        btn.disabled = false;
        toast(err.message === 'too_many_stores' ? 'Up to 20 stores' : 'Please check the fields: letters, numbers and simple punctuation');
      }
    }

    async function done(msg) {
      await Staff.reload();
      if (!App.alive(epoch)) return;
      ph = await Staff.pharmacy();
      draw();
      toast(msg);
    }

    draw();
  },
});
