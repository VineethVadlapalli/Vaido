/* Admin, for the Vaido team: both sides of the platform on one page. The pharmacy side (every pharmacy and store)
   and the patient side (enrolment, consent, family plans, calls). Numbers are masked and only first names show:
   the team sees how the service runs, not whose medicines. A pharmacist's link never shows this page. */
App.register('admin', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api } = App;
    const I = Icon.svg;
    let d;
    try { d = await api('/api/admin/overview'); } catch (e) { root.innerHTML = '<div class="result bad">Could not load the admin view.</div>'; return; }
    let doctors = [];
    try { ({ doctors } = await api('/api/admin/doctors')); } catch (e) { /* older server */ }
    if (!App.alive(epoch)) return;
    const LANG = { te: 'Telugu', kn: 'Kannada', hi: 'Hindi', en: 'English' };
    const TYPE = { welcome: 'Welcome', dose_check: 'Dose check', refill_due: 'Refill due', antibiotic_last_days: 'Antibiotic',
      refill_ready: 'Refill ready', course_end: 'Course end', family_alert: 'Family alert', callback: 'Call back', pharmacist_message: 'Pharmacist message' };
    const STATUS = { answered: ['Answered', 'brand'], completed: ['Answered', 'brand'], no_answer: ['No answer', 'danger'],
      ringing: ['Ringing', 'accent'], skipped: ['Skipped', 'neutral'], scheduled: ['Scheduled', 'neutral'] };
    const ALERT = { problem_reported: 'Problem reported', missed_doses: 'Missed doses', no_answer_twice: 'No answer twice',
      refill_requested: 'Refill requested', question_for_pharmacist: 'Question', call_pharmacist: 'Call pharmacist' };
    const when = iso => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const kpi = (icon, label, value, sub, tone = '') => `<div class="card kpi ${tone}"><span class="kpi-ic">${I(icon, 18)}</span>
        <small>${esc(label)}</small><b>${value}</b><span>${sub}</span></div>`;

    const stores = d.pharmacies.flatMap(p => (p.stores.length ? p.stores : [{ town: '(no store yet)', pharmacist_name: '', patients: 0,
      open_alerts: 0, pickups: 0, calls_answered: 0, calls_missed: 0 }]).map(s => ({ ...s, pharmacy: p.name || 'Not named yet',
      owner: p.owner_name, sample: p.sample, login: p.login, last: p.last_login })));
    const pf = d.platform, bk = pf.backup || {};
    const backupLine = !pf.logins ? 'logins off' : !bk.on ? '<span class="badge danger">off: data is lost on restart</span>'
      : bk.last_error ? `<span class="badge danger">problem</span> <small class="muted">${esc(bk.last_error)}</small>`
      : bk.last_backup_at ? `every ${bk.every_s} s · last ${when(bk.last_backup_at)}` : 'on, nothing to send yet';
    const pt = d.patients, c = d.calls;
    const answered = (c.answered || 0) + (c.completed || 0);
    const reached = answered + (c.no_answer || 0);

    root.innerHTML = `
      <div class="page-head"><div><h1>Admin</h1>
        <p>For the Vaido team: every pharmacy and every patient together. Each pharmacy's data is kept in its own private
          database; numbers are stored encrypted and shown masked; only first names show.</p></div></div>
      <div class="kpis">
        ${kpi('store', 'Pharmacies', d.pharmacies.filter(p => p.name || p.stores.length).length, `${stores.length} store${stores.length === 1 ? '' : 's'}`)}
        ${kpi('users', 'Patients enrolled', pt.enrolled, pt.made_up ? `${pt.made_up} made-up sample patients` : 'all real enrolments')}
        ${kpi('shield', 'Consent active', pt.consent_active, `${pt.consent_withdrawn} withdrew (pressed 9 or asked)`, 'good')}
        ${kpi('phone', 'Calls answered', answered, reached ? `${Math.round(answered / reached * 100)}% of calls that rang` : 'no calls yet')}
      </div>

      <section class="card table-card"><div class="card-h"><span class="ri-sm">${I('store', 18)}</span><h2>Pharmacy side</h2>
        <span class="aside">every store, every pharmacy</span></div>
        ${stores.length ? `<table class="table"><thead><tr><th>Pharmacy</th><th>Store</th><th>Pharmacist</th><th class="num">Patients</th>
          <th class="num">Open alerts</th><th class="num">Pickups</th><th class="num">Answered</th><th class="num">No answer</th></tr></thead>
          <tbody>${stores.map(s => `<tr><td><b>${esc(s.pharmacy)}</b>${s.sample ? ' <span class="badge neutral">demo sandbox</span>' : ''}
            ${s.owner || s.login ? `<br><small class="muted">${esc([s.owner, s.login].filter(Boolean).join(' · '))}${s.last ? ` · last sign-in ${when(s.last)}` : ''}</small>` : ''}</td>
            <td>${esc(s.town)}</td><td>${esc(s.pharmacist_name)}</td><td class="num">${s.patients}</td>
            <td class="num">${s.open_alerts ? `<b>${s.open_alerts}</b>` : 0}</td><td class="num">${s.pickups}</td>
            <td class="num">${s.calls_answered}</td><td class="num">${s.calls_missed}</td></tr>`).join('')}</tbody></table>`
          : `<div class="card-b"><p class="hint flush">No pharmacy has set up a store yet.</p></div>`}
      </section>

      ${(d.logins || []).length ? `<section class="card table-card"><div class="card-h"><span class="ri-sm">${I('key', 18)}</span><h2>Pharmacy sign-ins</h2>
        <span class="aside">forgot the password? set a new one and tell them</span></div>
        <table class="table"><thead><tr><th>Pharmacy</th><th>Mobile</th><th>Signed up</th><th>Last sign-in</th><th></th></tr></thead>
        <tbody>${d.logins.map(a => `<tr><td><b>${esc(a.pharmacy_name)}</b>${a.owner_name ? `<br><small class="muted">${esc(a.owner_name)}</small>` : ''}</td>
          <td>${esc(a.login_masked)}</td><td>${a.created_at ? when(a.created_at) : '–'}</td><td>${a.last_login_at ? when(a.last_login_at) : 'never'}</td>
          <td class="ad-reset" data-id="${a.id}"><button class="btn secondary sm" data-act="reset">${I('key', 16)} Reset password</button></td></tr>`).join('')}</tbody></table>
      </section>` : ''}

      ${doctors.length ? `<section class="card table-card"><div class="card-h"><span class="ri-sm">${I('shield', 18)}</span><h2>Doctors</h2>
        <span class="aside">check the registration number on the medical council's register, then verify</span></div>
        <table class="table"><thead><tr><th>Doctor</th><th>Registration</th><th>Mobile</th><th>Joined</th><th></th></tr></thead>
        <tbody>${doctors.map(x => `<tr><td><b>${esc(x.name)}</b><br><small class="muted">${esc([x.specialty, x.clinic, x.city].filter(Boolean).join(' · '))}</small></td>
          <td>${esc(x.reg_no)}<br><small class="muted">${esc(x.council)}</small></td><td>${esc(x.login_masked)}</td><td>${when(x.created_at)}</td>
          <td>${x.verified_at ? '<span class="badge brand">Verified</span>' : `<button class="btn secondary sm" data-verify="${x.id}">${I('check', 16)} Verify</button>`}</td></tr>`).join('')}</tbody></table>
      </section>` : ''}

      <div class="ad-two">
        <section class="card"><div class="card-h"><span class="ri-sm">${I('users', 18)}</span><h2>Patient side</h2></div>
          <div class="card-b"><ul class="ad-list">
            <li><span>Enrolled</span><b>${pt.enrolled}</b></li>
            <li><span>Consent active</span><b>${pt.consent_active}</b></li>
            <li><span>Consent withdrawn</span><b>${pt.consent_withdrawn}</b></li>
            <li><span>With a family contact</span><b>${pt.with_family}</b></li>
          </ul>
          <p class="hint">Languages</p><div class="chips">${pt.languages.map(l =>
            `<span class="badge neutral">${esc(LANG[l.language] || l.language)} ${l.n}</span>`).join('') || '<span class="hint flush">none yet</span>'}</div></div>
        </section>
        <section class="card"><div class="card-h"><span class="ri-sm">${I('phone', 18)}</span><h2>Calls and platform</h2></div>
          <div class="card-b"><ul class="ad-list">
            <li><span>Scheduled ahead</span><b>${c.upcoming}</b></li>
            <li><span>Answered</span><b>${answered}</b></li>
            <li><span>No answer</span><b>${c.no_answer || 0}</b></li>
            <li><span>Rang a real phone</span><b>${c.real_phone}</b></li>
            <li><span>AI models on</span><b>${esc(d.platform.models.join(' + ') || 'rules only')}</b></li>
            <li><span>Real phone line</span><b>${d.platform.real_calls ? 'ready' : 'off'}</b></li>
            <li><span>Pharmacy accounts</span><b>${d.accounts != null ? d.accounts : '–'}</b></li>
            <li><span>Data backup (Supabase)</span><b>${backupLine}</b></li>
            <li><span>Phone number key</span><b>${pf.data_key === 'environment' ? 'set on the server' : '<span class="badge danger">set VAIDO_DATA_KEY</span>'}</b></li>
          </ul>
          ${d.open_alerts.length ? `<p class="hint">Open alerts</p><div class="chips">${d.open_alerts.map(a =>
            `<span class="badge accent">${esc(ALERT[a.type] || a.type)} ${a.n}</span>`).join('')}</div>` : ''}</div>
        </section>
      </div>

      <section class="card table-card"><div class="card-h"><span class="ri-sm">${I('clock', 18)}</span><h2>Latest calls</h2>
        <span class="aside">both sides: which store called which patient</span></div>
        ${d.recent_calls.length ? `<table class="table"><thead><tr><th>When</th><th>Store</th><th>Patient</th><th>Mobile</th>
          <th>Language</th><th>Call</th><th>Result</th></tr></thead><tbody>${d.recent_calls.map(r => {
            const [label, tone] = STATUS[r.status] || [r.status, 'neutral'];
            return `<tr><td>${when(r.at)}</td><td>${esc(r.store)}</td>
              <td>${esc(r.patient)}${r.made_up ? ' <span class="badge neutral">sample</span>' : ''}</td><td>${esc(r.phone)}</td>
              <td>${esc(LANG[r.language] || r.language)}</td>
              <td>${esc(TYPE[r.type] || r.type)}${r.real_phone ? ' <span class="badge accent">real phone</span>' : ''}</td>
              <td><span class="badge ${tone}">${label}</span>${r.key ? ` <small class="muted">pressed ${esc(r.key)}</small>` : ''}</td></tr>`;
          }).join('')}</tbody></table>`
          : `<div class="card-b"><p class="hint flush">No calls yet.</p></div>`}
      </section>`;

    // Reset password: type a new one, save, then tell the pharmacy. Their old sessions end.
    root.querySelectorAll('[data-verify]').forEach(b => b.addEventListener('click', async () => {
      if (!confirm('Did you check this registration number on the medical council register?')) return;
      b.disabled = true;
      try { await api(`/api/admin/doctors/${b.dataset.verify}/verify`, { method: 'POST' }); b.outerHTML = '<span class="badge brand">Verified</span>'; }
      catch (e) { b.disabled = false; App.toast('Could not verify'); }
    }));
    root.querySelectorAll('.ad-reset').forEach(cell => {
      const show = () => {
        cell.innerHTML = `<form class="ad-reset-f"><input type="text" minlength="6" maxlength="100" required placeholder="New password (6+)"
          autocomplete="off"><button class="btn primary sm" type="submit">Save</button><button class="btn ghost sm" type="button" data-act="cancel">Cancel</button></form>`;
        const f = cell.querySelector('form');
        f.querySelector('input').focus();
        f.querySelector('[data-act="cancel"]').addEventListener('click', reset);
        f.addEventListener('submit', async ev => {
          ev.preventDefault();
          const pw = f.querySelector('input').value;
          try {
            await api(`/api/admin/accounts/${cell.dataset.id}/password`, { method: 'POST', body: { password: pw } });
            cell.innerHTML = `<span class="badge brand">New password saved</span> <small class="muted">tell them: <b>${esc(pw)}</b></small>`;
          } catch (e) { App.toast(e.message === 'updating' ? 'Vaido is updating. Try again in a minute.' : 'Could not save. Use 6 or more characters.'); }
        });
      };
      const reset = () => { cell.innerHTML = `<button class="btn secondary sm" data-act="reset">${I('key', 16)} Reset password</button>`;
        cell.querySelector('button').addEventListener('click', show); };
      cell.querySelector('[data-act="reset"]').addEventListener('click', show);
    });
  },
});
