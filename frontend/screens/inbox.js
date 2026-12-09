/* Pharmacist alerts inbox: who needs a call back, why, and what they said. "Call back" only marks the alert
   as called (the pharmacist phones from their own phone). Vaido never answers the patient's question itself. */
App.register('inbox', {
  staff: true,
  wide: true,
  role: 'counter',
  async render(root, epoch) {
    const { esc, api } = App;
    await Staff.pharmacy();
    const store = Staff.store();
    let filter = 'open';
    root.innerHTML = `
      <section class="staff">
        ${Staff.pharmTabs('inbox')}
        <h1>🔔 Alerts inbox</h1>
        <p class="sub">${esc(store.name)} · Pharmacist <b>${esc(store.pharmacist_name)}</b>.
          Patients who pressed 2, left a message, or did not answer twice. Call them back from the counter phone.</p>
        <div class="segs" role="group" aria-label="Filter">
          <button class="seg on" data-f="open">Open</button><button class="seg" data-f="all">All</button>
        </div>
        <div id="alerts" class="alerts"></div>
      </section>`;
    const LANG = { te: 'Telugu', kn: 'Kannada', hi: 'Hindi', en: 'English' };
    const ICON = { problem_reported: '⚠️', missed_doses: '💊', no_answer_twice: '📵', refill_requested: '🔁',
      question_for_pharmacist: '❓', call_pharmacist: '💬' };
    const mine = root.querySelector('#alerts');
    const alive = () => App.alive(epoch) && root.contains(mine);   // demo mode can swap this pane out
    const when = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

    async function draw() {
      const d = await api(`/api/inbox?store_id=${store.id}&status=${filter}`);
      if (!alive()) return;
      Staff.setInboxCount(d.counts.open + d.counts.called);
      const box = root.querySelector('#alerts');
      box.innerHTML = d.alerts.length ? d.alerts.map(a => `
        <article class="alert-card ${a.status}" data-id="${a.id}">
          <div class="ac-ico" aria-hidden="true">${ICON[a.type] || '🔔'}</div>
          <div class="ac-main">
            <div class="ac-head"><b>${esc(a.patient_name)}</b>
              ${a.family_count ? '<span class="flag fam">Family plan</span>' : ''}
              <span class="ac-type">${esc(a.label)}</span></div>
            <div class="ac-meta">${esc(a.phone)} · ${esc(LANG[a.language] || a.language)} · ${esc(when(a.created_at))}
              ${a.keypress ? ` · pressed ${esc(a.keypress)} on the ${a.call_type === 'dose_check' ? 'dose-check' : esc(a.call_type || '')} call` : ''}</div>
            ${a.transcript ? `<blockquote class="ac-quote">“${esc(a.transcript)}”</blockquote>` : ''}
            ${a.status === 'resolved' ? `<div class="ac-done">✓ Resolved by ${esc(a.resolved_by || 'pharmacist')}</div>` : ''}
          </div>
          ${a.status === 'resolved' ? '' : `<div class="ac-actions">
            <button class="btn small ${a.status === 'called' ? 'ghost' : 'teal'}" data-act="called" ${a.status === 'called' ? 'disabled' : ''}>
              ${a.status === 'called' ? '✓ Called' : '📞 Call back'}</button>
            <button class="btn small primary" data-act="resolve">✓ Resolve</button></div>`}
        </article>`).join('')
        : `<p class="empty-inbox">${filter === 'open' ? '✅ No open alerts.' : 'No alerts yet.'}</p>`;
    }
    root.querySelector('#alerts').addEventListener('click', async e => {
      const b = e.target.closest('[data-act]');
      if (!b) return;
      const id = b.closest('[data-id]').dataset.id;
      b.disabled = true;
      if (b.dataset.act === 'called') await api(`/api/inbox/${id}/called`, { method: 'POST' });
      else await api(`/api/inbox/${id}/resolve`, { method: 'POST', body: { resolved_by: store.pharmacist_name } });
      draw();
    });
    root.querySelectorAll('[data-f]').forEach(b => b.addEventListener('click', () => {
      filter = b.dataset.f;
      root.querySelectorAll('[data-f]').forEach(x => x.classList.toggle('on', x === b));
      draw();
    }));
    const iv = setInterval(() => (alive() ? draw() : clearInterval(iv)), 4000);
    const onClock = () => (alive() ? draw() : window.removeEventListener('vaido:clock', onClock));
    window.addEventListener('vaido:clock', onClock);
    draw();
  },
});

/* Demo mode: a staff screen on the left, the patient's basic phone on the right, so judges see both sides. */
App.register('demo', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const saved = localStorage.getItem('vaido.demoLeft') || 'inbox';
    root.innerHTML = `
      <section class="demo-split">
        <div class="demo-left">
          <div class="segs demo-pick" role="group" aria-label="Left side">
            <button class="seg" data-left="counter">🧑‍⚕️ Counter</button>
            <button class="seg" data-left="inbox">🔔 Alerts inbox</button>
            <button class="seg" data-left="owner">📊 Owner</button>
          </div>
          <div id="demoLeft"></div>
        </div>
        <div class="demo-right"><h2>📞 Patient's basic phone</h2><div id="demoPhone"></div></div>
      </section>`;
    async function left(name) {
      try { localStorage.setItem('vaido.demoLeft', name); } catch (e) { /* ok */ }
      root.querySelectorAll('[data-left]').forEach(b => b.classList.toggle('on', b.dataset.left === name));
      await App.screens[name].render(root.querySelector('#demoLeft'), epoch);
    }
    root.querySelectorAll('[data-left]').forEach(b => b.addEventListener('click', () => left(b.dataset.left)));
    VCall.mount(root.querySelector('#demoPhone'), epoch, { compact: true });
    await left(App.screens[saved] ? saved : 'inbox');
  },
});
