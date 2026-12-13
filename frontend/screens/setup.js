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

    let adding = false;   // the empty row shows for the first store, or after "+ Add another store"

    function storeRow(s) {
      const del = s ? `<button class="btn quiet sm su-del" type="button" data-del="${s.id}" data-town="${esc(s.town)}"
          aria-label="Delete the ${esc(s.town)} store" title="Delete this store">${I('x', 16)}</button>` : '';
      return `<form class="su-row${s ? ' su-has-del' : ''}" data-store="${s ? s.id : 'new'}">
          <label class="v-field">Place<input name="town" required minlength="2" maxlength="40" value="${s ? esc(s.town) : ''}" placeholder="e.g. Jayanagar, Bengaluru" autocomplete="off"></label>
          <label class="v-field">Pharmacist<input name="pharmacist_name" required minlength="2" maxlength="40" value="${s ? esc(s.pharmacist_name) : ''}" placeholder="Name patients know" autocomplete="off"></label>
          <label class="v-field">Shop phone (optional)<input name="phone" maxlength="20" inputmode="tel" value="${s ? esc(s.phone) : ''}" placeholder="+91" autocomplete="off"></label>
          <button class="btn ${s ? 'secondary' : 'primary'} sm" type="submit">${s ? `${I('check', 16)} Save` : `${I('plus', 16)} Add store`}</button>${del}
          <label class="v-field su-addr">Full address (optional)<input name="address" maxlength="200" value="${s ? esc(s.address || '') : ''}" placeholder="Shop no., street, area, city, PIN" autocomplete="off"></label>
        </form>`;
    }

    function draw() {
      const cur = Staff.store() || ph.stores[0] || {};
      const none = !ph.stores.length;
      const acct = Staff.account();
      const link = `${location.origin}${location.pathname}?view=pharmacy#counter`;
      root.innerHTML = `
        <div class="page-head"><div><h1>Your pharmacy</h1>
          <p>${none ? 'Start here: type' : 'Type'} your shop's name, place and pharmacist. Patients hear these names at the start of every call.
            Say it once with Wispr Flow, or type into any box.</p>
          ${(App.state.config || {}).logins ? '' : `<p class="su-mem">${I('check', 14)} This browser remembers them, and puts them back if the server restarts.</p>`}</div></div>
        <section class="card vbar su-voice" aria-label="Say your pharmacy details">
          <div class="vb-top">
            <span class="vb-mic flow" aria-hidden="true">${I('mic', 26)}</span>
            <div class="vb-body">
              <div class="vb-title"><b>Say it once with Wispr Flow</b><span>Click into the bar, hold your Wispr Flow key and speak. Vaido fills the boxes when you pause.</span></div>
              <form class="vb-form" id="suVoiceForm"><input id="suVoice" autocomplete="off" aria-label="Say your pharmacy details"
                placeholder="Dictate here with Wispr Flow, or type"></form>
            </div>
          </div>
          <p class="vb-say">Say <q>Sri Lakshmi Medicals, owner Ravi, store in Jayanagar Bengaluru, pharmacist Asha, phone 98480 22338,
            address 12 Main Road, Jayanagar, Bengaluru 560041</q></p>
          <p class="hint flush su-filled" id="suFilled" aria-live="polite"></p>
        </section>
        ${pub ? `<p class="su-notice">This link is a shared demo: a change here applies to everyone using it.</p>` : ''}
        <section class="card"><div class="card-h"><span class="ri-sm">${I('store', 18)}</span><h2>Pharmacy</h2></div>
          <form class="card-b su-row su-ph" id="suPh">
            <label class="v-field">Pharmacy name<input name="name" required minlength="2" maxlength="60" value="${esc(ph.name)}" placeholder="e.g. Sri Lakshmi Medicals" autocomplete="off"></label>
            <label class="v-field">Owner<input name="owner_name" maxlength="60" value="${esc(ph.owner_name || '')}" placeholder="Who runs the business" autocomplete="off"></label>
            <button class="btn primary sm" type="submit">${I('check', 16)} Save</button>
          </form>
          ${cur.call_open ? `<p class="hint su-say">Every call starts like this, in the patient's language: <b>“${esc(cur.call_open)}”</b></p>`
            : `<p class="hint su-say">${ph.name ? 'Now add your store below.' : 'Save the pharmacy name first, then add your store.'}</p>`}
        </section>
        <section class="card"><div class="card-h"><span class="ri-sm">${I('pin', 18)}</span><h2>Stores</h2>
          <span class="aside">${none ? 'No store yet' : `${ph.stores.length} store${ph.stores.length === 1 ? '' : 's'}`}</span></div>
          <div class="card-b">
            ${ph.stores.map(storeRow).join('')}
            ${none || adding ? storeRow(null)
              : `<button class="btn quiet sm su-more" type="button" id="suMore">${I('plus', 16)} Add another store</button>
                 <p class="hint">Another branch? It appears in the store picker at the bottom of the menu.</p>`}
          </div>
        </section>
        ${none ? '' : `<section class="card su-share"><div class="card-h"><span class="ri-sm">${I('users', 18)}</span><h2>Use Vaido on another phone or computer</h2></div>
          <div class="card-b"><p class="hint flush">${acct && acct.role === 'pharmacy'
            ? `Open this link and sign in with <b>${esc(acct.login)}</b> and your password. Only your pharmacy's screens and data.`
            : 'This link shows only the pharmacy screens (Counter, Alerts, Pickups, Shop owner, Your pharmacy, Help).'}</p>
            <div class="su-link"><input class="v-input" id="suLink" readonly value="${esc(acct && acct.role === 'pharmacy' ? location.origin + '/' : link)}" aria-label="Link">
              <button class="btn secondary sm" type="button" id="suCopy">${I('check', 16)} Copy</button></div></div></section>`}
        <p class="hint su-foot">The owner is the person who runs the business and pays for Vaido. In a small shop it is often the
          pharmacist; in a chain, the owner sees every store on the <a href="#owner">Shop owner</a> screen.</p>`;

      root.querySelector('#suPh').addEventListener('submit', e => save(e, '/api/pharmacy', 'PUT'));
      // One dictated sentence fills the boxes (rules on the server, nothing saved until the owner presses Save).
      const voice = root.querySelector('#suVoice');
      let idle;
      const LABEL = { name: 'pharmacy name', owner_name: 'owner', town: 'place', pharmacist_name: 'pharmacist', phone: 'shop phone', address: 'address' };
      async function fill() {
        clearTimeout(idle);
        const text = voice.value.trim();
        if (text.split(/\s+/).length < 2) return;
        let fields;
        try { ({ fields } = await api('/api/pharmacy/parse', { method: 'POST', body: { text } })); }
        catch (x) { toast('Could not read that. Please try again.'); return; }
        const ph = root.querySelector('#suPh');
        const st = root.querySelector('form[data-store]');
        const done = [];
        Object.entries(fields).forEach(([k, v]) => {
          const form = (k === 'name' || k === 'owner_name') ? ph : st;
          const box = form && form.querySelector(`[name="${k}"]`);
          if (!box) return;
          box.value = v; box.classList.add('su-just'); done.push(LABEL[k]);
          setTimeout(() => box.classList.remove('su-just'), 2500);
        });
        const filled = root.querySelector('#suFilled');
        filled.innerHTML = done.length ? `${I('check', 14)} Filled: ${done.join(', ')}. Check them, then press <b>Save</b>${st && fields.town ? ' on each card' : ''}.`
          : 'I could not find the details in that. Try: “Sri Lakshmi Medicals, owner Ravi, pharmacist Asha…”';
        if (done.length) voice.value = '';
      }
      voice.addEventListener('input', () => { clearTimeout(idle); idle = setTimeout(fill, 1400); });
      root.querySelector('#suVoiceForm').addEventListener('submit', e => { e.preventDefault(); fill(); });
      root.querySelectorAll('form[data-store]').forEach(f => f.addEventListener('submit', e => {
        const id = f.dataset.store;
        save(e, id === 'new' ? '/api/stores' : `/api/stores/${id}`, id === 'new' ? 'POST' : 'PUT');
      }));
      const more = root.querySelector('#suMore');
      if (more) more.addEventListener('click', () => { adding = true; draw(); root.querySelector('form[data-store="new"] input').focus(); });
      const copy = root.querySelector('#suCopy');
      if (copy) copy.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(root.querySelector('#suLink').value); toast('Link copied'); }
        catch (x) { root.querySelector('#suLink').select(); toast('Select and copy the link'); }
      });
      root.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', async () => {
        if (!confirm(`Delete the ${b.dataset.town} store?`)) return;
        b.disabled = true;
        try {
          ph = await api(`/api/stores/${b.dataset.del}`, { method: 'DELETE' });
          Staff.remember(ph);
          await done('Store deleted');
        } catch (err) {
          b.disabled = false;
          toast(err.message === 'store_has_patients'
            ? `${b.dataset.town} has patients enrolled, so it can't be deleted` : 'Could not delete the store');
        }
      }));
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
        if (ph.new_store_id) { adding = false; try { localStorage.setItem('vaido.store', String(ph.new_store_id)); } catch (x) { /* ok */ } }
        await done(ph.new_store_id ? 'Store added' : 'Saved', form);
      } catch (err) {
        btn.disabled = false;
        toast(err.message === 'too_many_stores' ? 'Up to 20 stores'
          : err.message === 'pharmacy_name_first' ? 'Save the pharmacy name first'
          : 'Please check the fields: letters, numbers and simple punctuation');
      }
    }

    async function done(msg, saved) {
      // Keep what is typed (or dictated) in the other cards: saving one card redraws the page.
      const keep = [...root.querySelectorAll('form.su-row')].filter(f => f !== saved)
        .map(f => [f.id || f.dataset.store, Object.fromEntries(new FormData(f).entries())]);
      await Staff.reload();
      if (!App.alive(epoch)) return;
      ph = await Staff.pharmacy();
      draw();
      keep.forEach(([key, vals]) => {
        const f = key === 'suPh' ? root.querySelector('#suPh') : root.querySelector(`form[data-store="${key}"]`);
        if (f) Object.entries(vals).forEach(([k, v]) => { const box = f.querySelector(`[name="${k}"]`); if (box && v) box.value = v; });
      });
      toast(msg);
    }

    draw();
  },
});
