/* Pharmacist alerts inbox: who needs a call back, why, and what they said. "Call back" only marks the alert
   as called (the pharmacist phones from their own phone). Vaido never answers the patient's question itself. */
App.register('inbox', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api } = App;
    await Staff.pharmacy();
    const store = Staff.store();
    let filter = 'open';
    const I = Icon.svg;
    root.innerHTML = `
      ${Staff.pharmTabs('inbox')}
      <div class="page-head"><div>
        <h1>Alerts</h1>
        <p>Patients who pressed 2, left a message, or did not answer twice. Call them back from the counter phone.</p>
      </div></div>
      <div class="filters" role="group" aria-label="Filter">
        <button class="chip-btn on" data-f="open">Needs a call <b class="n-open"></b></button>
        <button class="chip-btn" data-f="all">All alerts</button>
      </div>
      <div id="alerts" class="alerts"></div>`;
    const LANG = { te: 'Telugu', kn: 'Kannada', hi: 'Hindi', en: 'English' };
    // Colour carries meaning only: red = the patient reported a problem, amber = missed or unreachable, green = routine.
    const TONE = { problem_reported: 'danger', missed_doses: 'accent', no_answer_twice: 'accent', refill_requested: 'brand',
      question_for_pharmacist: 'brand', call_pharmacist: 'brand' };
    const ICON = { problem_reported: 'alert', missed_doses: 'pill', no_answer_twice: 'phoneOff', refill_requested: 'refresh',
      question_for_pharmacist: 'message', call_pharmacist: 'message' };
    const mine = root.querySelector('#alerts');
    const alive = () => App.alive(epoch) && root.contains(mine);   // demo mode can swap this pane out
    const when = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const CALL = { dose_check: 'dose-check', welcome: 'welcome', refill_due: 'refill', antibiotic_last_days: 'last-days', course_end: 'course-end', refill_ready: 'medicine-ready', family_alert: 'family-alert' };

    async function draw() {
      const d = await api(`/api/inbox?store_id=${store.id}&status=${filter}`);
      if (!alive()) return;
      const need = d.counts.open + d.counts.called;
      Staff.setInboxCount(need);
      root.querySelector('.n-open').textContent = need || '';
      const box = root.querySelector('#alerts');
      box.innerHTML = d.alerts.length ? d.alerts.map(a => {
        const tone = TONE[a.type] || 'brand';
        return `
        <article class="card al ${a.status}" data-id="${a.id}">
          <span class="al-ic ${tone}" aria-hidden="true">${I(ICON[a.type] || 'bell', 20)}</span>
          <div>
            <div class="al-who">${esc(a.patient_name)}
              <span class="badge ${tone}">${esc(a.label)}</span>
              ${a.family_count ? '<span class="badge neutral">Family plan</span>' : ''}${a.family_told ? `<span class="badge brand">${I('users', 14)} Family told</span>` : ''}</div>
            <div class="al-meta">${esc(a.phone)}, ${esc(LANG[a.language] || a.language)}, ${esc(when(a.created_at))}${a.keypress ? `. Pressed ${esc(a.keypress)} on the ${esc(CALL[a.call_type] || a.call_type || '')} call` : ''}</div>
            ${a.transcript ? `<div class="al-quote"><small>${a.from_family || ['missed_doses', 'no_answer_twice'].includes(a.type) ? 'Details' : 'Patient said'}</small>${esc(a.transcript)}</div>` : ''}
          </div>
          ${a.status === 'resolved' ? `<span class="al-done">${I('check', 16)} Resolved by ${esc(a.resolved_by || 'pharmacist')}</span>` : `<div class="al-actions">
            <button class="btn ${a.status === 'called' ? 'quiet' : 'secondary'} sm" data-act="called" ${a.status === 'called' ? 'disabled' : ''}>
              ${a.status === 'called' ? `${I('check', 16)} Called` : `${I('phone', 16)} Call back`}</button>
            <button class="btn primary sm" data-act="resolve">${I('check', 16)} Resolve</button></div>`}
        </article>`;
      }).join('')
        : `<div class="card empty">${I(filter === 'open' ? 'check' : 'bell', 28)}
            <b>${filter === 'open' ? 'Nobody needs a call back' : 'No alerts yet'}</b>
            ${filter === 'open' ? 'When a patient presses 2 or misses calls, they appear here.' : 'Alerts from patient calls appear here.'}</div>`;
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
    root.querySelectorAll('.filters [data-f]').forEach(b => b.addEventListener('click', () => {
      filter = b.dataset.f;
      root.querySelectorAll('.filters [data-f]').forEach(x => x.classList.toggle('on', x === b));
      draw();
    }));
    const iv = setInterval(() => (alive() ? draw() : clearInterval(iv)), 4000);
    const onClock = () => (alive() ? draw() : window.removeEventListener('vaido:clock', onClock));
    window.addEventListener('vaido:clock', onClock);
    draw();
  },
});
