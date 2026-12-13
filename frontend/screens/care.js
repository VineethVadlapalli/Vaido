/* Vaido Care: Patient 360. Every enrolled patient on one page for the pharmacist: medicines and refill dates, the
   food advice the doctor gave, how they say they feel each week, calls, alerts, family and consent. "Print for the
   doctor" gives a one-page summary to share with the treating doctor, with the patient's consent.
   Everything here is what the patient said or the pharmacist recorded. Vaido does not judge or diagnose. */
App.register('care', {
  staff: true,
  async render(root, epoch) {
    const { esc, api } = App;
    const I = Icon.svg;
    await Staff.pharmacy();
    const store = Staff.store();
    if (!App.alive(epoch)) return;
    if (!store) return;
    const LANG = { te: 'Telugu', kn: 'Kannada', hi: 'Hindi', en: 'English' };
    const TYPE = { welcome: 'Welcome', dose_check: 'Dose check', refill_due: 'Refill due', antibiotic_last_days: 'Antibiotic',
      refill_ready: 'Medicine ready', course_end: 'Course end', family_alert: 'Family alert', callback: 'Call back',
      pharmacist_message: 'Pharmacist message' };
    const STATUS = { answered: ['Answered', 'brand'], completed: ['Answered', 'brand'], no_answer: ['No answer', 'danger'],
      ringing: ['Ringing', 'accent'], skipped: ['Skipped', 'neutral'], scheduled: ['Scheduled', 'neutral'] };
    const FEEL = { better: ['Better', 'brand'], same: ['Same', 'neutral'], worse: ['Worse', 'danger'] };
    const ALERT = { problem_reported: 'Problem reported', missed_doses: 'Missed doses', no_answer_twice: 'No answer twice',
      refill_requested: 'Refill requested', question_for_pharmacist: 'Question', call_pharmacist: 'Call pharmacist' };
    const day = iso => iso ? new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '–';
    const when = iso => iso ? new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '–';
    const pick = () => Number(sessionStorage.getItem('vaido.care') || 0);

    async function list() {
      sessionStorage.removeItem('vaido.care');
      const { patients } = await api(`/api/patients?store_id=${store.id}`);
      if (!App.alive(epoch)) return;
      root.innerHTML = `
        ${Staff.pharmTabs ? Staff.pharmTabs('care') : ''}
        <div class="page-head"><div><h1>Vaido Care</h1>
          <p>Care between visits for everyone enrolled at ${esc(store.town)}. Open a patient to see their medicines, food
            advice, how they feel each week, and a summary for their doctor.</p></div></div>
        ${patients.length ? `<label class="v-field care-search">Find a patient<input id="q" autocomplete="off" placeholder="Name"></label>
        <div class="card table-card"><table class="table"><thead><tr><th>Patient</th><th>Language</th><th>Mobile</th>
          <th class="num">Medicines</th><th></th></tr></thead><tbody id="plist">${patients.map(x => `
          <tr data-pid="${x.id}" data-name="${esc((x.name || '').toLowerCase())}" class="row-link" tabindex="0">
            <td><b>${esc(x.name)}</b>${x.family_count ? ' <span class="badge accent">Family</span>' : ''}${x.consent === null ? ' <span class="badge danger">Calls stopped</span>' : ''}</td>
            <td>${esc(LANG[x.language] || x.language)}</td><td>${esc(x.phone)}</td><td class="num">${x.medicine_count}</td>
            <td class="num"><span class="add-link">Open ${I('chevronRight', 16)}</span></td></tr>`).join('')}</tbody></table></div>`
        : `<div class="card empty">${I('users', 28)}<b>No patients yet</b>Enrol a patient at the Counter and they appear here.</div>`}`;
      const open = tr => { sessionStorage.setItem('vaido.care', tr.dataset.pid); detail(Number(tr.dataset.pid)); };
      root.querySelectorAll('tr[data-pid]').forEach(tr => {
        tr.addEventListener('click', () => open(tr));
        tr.addEventListener('keydown', e => { if (e.key === 'Enter') open(tr); });
      });
      root.querySelector('#q')?.addEventListener('input', e => {
        const q = e.target.value.trim().toLowerCase();
        root.querySelectorAll('tr[data-pid]').forEach(tr => { tr.hidden = q && !tr.dataset.name.includes(q); });
      });
    }

    async function detail(pid) {
      let d;
      try { d = await api(`/api/patients/${pid}/care`); } catch (e) { return list(); }
      if (!App.alive(epoch)) return;
      const p = d.patient, c = d.consent;
      const on = c.purposes ? Object.entries(c.purposes).filter(([, v]) => v).map(([k]) => k) : [];
      const PURPOSE = { reminders: 'Medicine reminders', refill_calls: 'Refill calls', family_alerts: 'Family alerts' };
      const lastFeel = d.checkins[0];
      root.innerHTML = `
        <div class="care-top no-print"><button class="btn ghost sm" id="back">${I('arrowLeft', 16)} Vaido Care: all patients</button>
          <button class="btn secondary sm" id="print">${I('download', 16)} Print summary for the doctor</button></div>
        <div class="page-head"><div><h1>${esc(p.name)}</h1>
          <p>${esc(LANG[p.language] || p.language)} · ${esc(p.phone)} · ${esc(p.store)}, pharmacist ${esc(p.pharmacist)}${
            p.enrolled_at ? ` · enrolled ${day(p.enrolled_at)}` : ''}${d.doctor ? ` · Doctor: ${esc(d.doctor)}` : ''}</p></div></div>
        <p class="print-only care-print-note">Patient summary from ${esc(p.store)} pharmacy, shared with the patient's consent.
          It lists what the patient reported and what the pharmacist recorded. It is not a diagnosis.</p>

        <div class="kpis care-kpis">
          <div class="card kpi"><small>How they feel</small><b>${lastFeel ? FEEL[lastFeel.feeling][0] : '–'}</b>
            <span>${lastFeel ? `weekly check-in, ${day(lastFeel.at)}` : 'no weekly check-in yet'}</span></div>
          <div class="card kpi"><small>Calls answered</small><b>${d.adherence.answered}</b><span>${d.adherence.missed} not answered</span></div>
          <div class="card kpi"><small>Calls ahead</small><b>${d.adherence.upcoming}</b><span>scheduled</span></div>
          <div class="card kpi ${c.purposes ? 'good' : ''}"><small>Consent</small><b>${c.purposes ? (c.agreed_on_call ? 'Agreed on call' : 'At counter') : 'Stopped'}</b>
            <span>${on.map(k => PURPOSE[k]).join(', ') || 'no calls'}</span></div>
        </div>

        <div class="ad-two">
          <section class="card"><div class="card-h"><span class="ri-sm">${I('pill', 18)}</span><h2>Medicines</h2></div>
            <div class="card-b">${d.medicines.length ? `<ul class="ad-list">${d.medicines.map(m => `<li><span><b>${esc(m.name)}</b><br>
              <small class="muted">${esc(m.dose)}${m.food ? `, ${esc(m.food)} food` : ''}${m.days ? `, ${m.days} days` : ''}${m.long_term ? ', long-term' : ''}</small></span>
              <span class="muted">${m.runs_out ? `runs out ${day(m.runs_out)}` : ''}</span></li>`).join('')}</ul>` : '<p class="hint flush">No confirmed medicines.</p>'}</div></section>
          <section class="card"><div class="card-h"><span class="ri-sm">${I('leaf', 18)}</span><h2>Food advice</h2>
            <span class="aside">from the doctor, recorded at the counter</span></div>
            <div class="card-b">${d.diet ? `
              ${d.diet.eat.length ? `<p><b class="diet-l eat">Eat</b><br>${esc(d.diet.eat.join(', '))}</p>` : ''}
              ${d.diet.avoid.length ? `<p><b class="diet-l avoid">Avoid</b><br>${esc(d.diet.avoid.join(', '))}</p>` : ''}
              ${d.diet.note ? `<p><b>Doctor's note</b><br>${esc(d.diet.note)}</p>` : ''}` : '<p class="hint flush">No food advice recorded.</p>'}</div></section>
        </div>

        <div class="ad-two">
          <section class="card"><div class="card-h"><span class="ri-sm">${I('smile', 18)}</span><h2>Weekly check-ins</h2>
            <span class="aside">what the patient pressed</span></div>
            <div class="card-b">${d.checkins.length ? `<ul class="ad-list">${d.checkins.map(x => `<li><span>${day(x.at)}</span>
              <span class="badge ${FEEL[x.feeling][1]}">${FEEL[x.feeling][0]}</span></li>`).join('')}</ul>`
              : '<p class="hint flush">The weekly call asks "better, worse or the same?" from the first week on long-term medicines.</p>'}</div></section>
          <section class="card"><div class="card-h"><span class="ri-sm">${I('bell', 18)}</span><h2>Alerts and family</h2></div>
            <div class="card-b">${d.alerts.length ? `<ul class="ad-list">${d.alerts.map(a => `<li><span>${esc(ALERT[a.type] || a.type)}<br>
              <small class="muted">${when(a.created_at)}</small></span><span class="badge ${a.status === 'open' ? 'danger' : 'neutral'}">${esc(a.status)}</span></li>`).join('')}</ul>`
              : '<p class="hint flush">No alerts.</p>'}
              <p class="hint">${d.family.length ? `Family: ${d.family.map(f => `${esc(f.name)} (${esc(f.relation || 'family')})`).join(', ')}` : 'No family contact.'}</p></div></section>
        </div>

        <section class="card table-card"><div class="card-h"><span class="ri-sm">${I('clock', 18)}</span><h2>Calls</h2>
          <span class="aside">latest first</span></div>
          ${d.calls.length ? `<table class="table"><thead><tr><th>When</th><th>Call</th><th>Result</th></tr></thead><tbody>${d.calls.slice(0, 15).map(x => {
            const [label, tone] = STATUS[x.status] || [x.status, 'neutral'];
            return `<tr><td>${when(x.scheduled_at)}</td><td>${esc(TYPE[x.type] || x.type)}</td>
              <td><span class="badge ${tone}">${label}</span>${x.keypress ? ` <small class="muted">pressed ${esc(x.keypress)}</small>` : ''}</td></tr>`;
          }).join('')}</tbody></table>` : '<div class="card-b"><p class="hint flush">No calls yet.</p></div>'}
        </section>`;
      root.querySelector('#back').addEventListener('click', list);
      root.querySelector('#print').addEventListener('click', () => window.print());
      window.scrollTo(0, 0);
    }

    if (pick()) detail(pick()); else list();
  },
});
