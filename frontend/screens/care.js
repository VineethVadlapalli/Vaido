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
            <td><b>${esc(x.name)}</b>${x.doctor_ask_visit ? ' <span class="badge danger">Doctor wants to see her</span>' : x.doctor_note_at ? ' <span class="badge brand">Doctor note</span>' : ''}${x.family_count ? ' <span class="badge accent">Family</span>' : ''}${x.consent === null ? ' <span class="badge danger">Calls stopped</span>' : ''}</td>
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
          <span><button class="btn secondary sm" id="print">${I('download', 16)} Print summary for the doctor</button>
          <button class="btn ghost sm" id="erase">${I('x', 16)} Remove patient</button></span></div>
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

        <div class="ad-two">
          <section class="card"><div class="card-h"><span class="ri-sm">${I('message', 18)}</span><h2>Doctor's notes</h2></div>
            <div class="card-b">${d.doctor_notes.length ? `<ul class="ad-list">${d.doctor_notes.map(n => `<li><span>${esc(n.text)}<br>
              <small class="muted">${esc(n.doctor)} · ${when(n.at)}</small></span>${n.ask_visit ? '<span class="badge danger">Call her to book a visit</span>' : ''}</li>`).join('')}</ul>`
              : '<p class="hint flush">When you share this patient with their doctor, the doctor can write to you here.</p>'}
              ${(d.doctors_with_access || []).length ? `<p class="hint flush">Shared with ${d.doctors_with_access.map(x => `<b>${esc(x.name)}</b>${x.on_vaido ? (x.verified ? ' (verified on Vaido)' : ' (on Vaido)') : ''}`).join(', ')}.</p>` : ''}</div></section>
          <section class="card no-print"><div class="card-h"><span class="ri-sm">${I('family', 18)}</span><h2>Family and doctor access</h2></div>
            <div class="card-b"><div id="acc"></div>
              <form id="accForm" class="lg-form">
                <div class="chips"><button type="button" class="chip-btn on" data-r="family">Family member</button>
                  <button type="button" class="chip-btn" data-r="doctor">Treating doctor</button></div>
                <label class="v-field">Name<input name="name" required minlength="2" maxlength="60" autocomplete="off" placeholder="e.g. Suresh (son)"></label>
                <label class="v-field">Their mobile<input name="mobile" required maxlength="20" inputmode="tel" autocomplete="off"></label>
                <label class="ck"><input type="checkbox" name="agreed" required> ${esc(p.name)} agreed to share their care details with this person</label>
                <button class="btn primary" type="submit">${I('key', 18)} Give access</button>
              </form><div id="accCode"></div></div></section>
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
      // Family and doctor access: one patient each, after the patient agreed. The code is shown once.
      let role = 'family';
      const accBox = root.querySelector('#acc');
      async function drawAccess() {
        const { access } = await api(`/api/care/access?patient_id=${pid}`);
        accBox.innerHTML = access.length ? `<ul class="ad-list">${access.map(a => `<li><span><b>${esc(a.name)}</b>
          <span class="badge ${a.role === 'doctor' ? 'brand' : 'accent'}">${a.role === 'doctor' ? 'Doctor' : 'Family'}</span><br>
          <small class="muted">${esc(a.login_masked)} · ${a.last_login_at ? 'last opened ' + when(a.last_login_at) : 'not opened yet'}</small></span>
          <button class="btn ghost sm" data-rm="${a.id}">Remove</button></li>`).join('')}</ul>` : '<p class="hint flush">Nobody else can see this patient yet.</p>';
        accBox.querySelectorAll('[data-rm]').forEach(b => b.addEventListener('click', async () => {
          await api(`/api/care/access/${b.dataset.rm}`, { method: 'DELETE' }); drawAccess();
        }));
      }
      drawAccess();
      root.querySelectorAll('[data-r]').forEach(b => b.addEventListener('click', () => {
        role = b.dataset.r;
        const nameBox = root.querySelector('#accForm input[name="name"]');
        if (role === 'doctor' && d.doctor && !nameBox.value.trim()) nameBox.value = d.doctor;
        nameBox.placeholder = role === 'doctor' ? 'e.g. Dr. Srinivas Rao' : 'e.g. Suresh (son)';
        root.querySelectorAll('[data-r]').forEach(x => x.classList.toggle('on', x === b));
      }));
      root.querySelector('#accForm').addEventListener('submit', async e => {
        e.preventDefault();
        const f = new FormData(e.target);
        try {
          const r = await api('/api/care/access', { method: 'POST', body: { patient_id: pid, role, name: f.get('name').trim(),
            mobile: f.get('mobile'), patient_agreed: !!f.get('agreed') } });
          const digits = String(f.get('mobile')).replace(/\D/g, '').slice(-10);
          const site = location.origin + '/';
          const who = f.get('name').trim();
          const store = Staff.store() || {};
          const msg = role === 'doctor'
            ? (r.doctor_account
              ? `Namaskaram ${who}, ${store.name || 'our pharmacy'} has shared ${p.name}'s medicine record with you on Vaido, with her consent. She is now in your "My patients" list: ${site}`
              : `Namaskaram ${who}, ${store.name || 'our pharmacy'} has shared ${p.name}'s medicine record with you on Vaido, with her consent: medicines, how she feels each week, and alerts between visits. Open ${site} , tap "Family member or doctor?", enter your mobile and code ${r.code}. To see all your patients from every pharmacy in one place, tap Doctor → Join as a doctor (registration number needed).`)
            : `Namaskaram ${who}, ${store.name || 'our pharmacy'} has shared ${p.name}'s medicines and reminder calls with you on Vaido, with her consent. Open ${site} , tap "Family member or doctor?", enter your mobile and code ${r.code}.`;
          const wa = `https://wa.me/91${digits}?text=${encodeURIComponent(msg)}`;
          const invite = `<a class="btn primary sm wa-btn" href="${wa}" target="_blank" rel="noopener">${I('message', 16)} Send the invite on WhatsApp</a>`;
          root.querySelector('#accCode').innerHTML = r.doctor_account ? `<div class="notice"><b>${esc(f.get('name'))} has a Vaido
            doctor account.</b><p class="hint flush">${esc(p.name)} now appears in their patient list. No code needed.</p>${invite}</div>`
            : `<div class="notice"><b>Code for ${esc(f.get('name'))}: </b>
            <span class="ca-code">${r.code}</span><p class="hint flush">Tell them: open ${esc(location.host)}, tap
            <b>Family member or doctor?</b>, type their mobile (${esc(r.mobile)}) and this code. It is shown only once.</p>${invite}</div>`;
          e.target.reset(); drawAccess();
        } catch (err) {
          App.toast({ bad_phone: 'Check the mobile number', patient_consent_needed: 'Tick that the patient agreed first' }[err.message] || 'Could not give access');
        }
      });
      root.querySelector('#print').addEventListener('click', () => window.print());
      root.querySelector('#erase').addEventListener('click', async () => {
        if (!confirm(`Remove ${p.name} from Vaido?\n\nThis erases her medicines, consent, calls, alerts, notes and every family and doctor access. It cannot be undone.`)) return;
        try { await api(`/api/patients/${pid}`, { method: 'DELETE' }); sessionStorage.removeItem('vaido.care'); App.toast(`${p.name} was removed`); list(); }
        catch (e) { App.toast('Could not remove the patient. Please try again.'); }
      });
      window.scrollTo(0, 0);
    }

    if (pick()) detail(pick()); else list();
  },
});
