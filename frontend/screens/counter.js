/* Pharmacist counter: enrol a patient in about 20 seconds.
   1 Prescription rows (photo kept for reference, typed/spoken line fills drafts) -> pharmacist confirms EACH row
   2 Patient details  3 Consent read aloud in the patient's language  4 Play the schedule  5 Enrol.
   Vaido never decides a dose: suggestions (antibiotic, long-term) are marked as suggestions and the pharmacist decides. */
App.register('counter', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api, toast } = App;
    await Staff.pharmacy();
    const store = Staff.store();
    const opt = await api('/api/counter/options');
    const LANG_NAMES = Object.fromEntries(opt.languages.map(l => [l.id, l]));
    const MEDS = opt.medicines;

    const S = {
      rows: [], photo: null, photoUrl: null, doctor: '',
      name: '', phone: '', lang: null, smartphone: null, age: '',
      family: null, familyOpen: false,
      purposes: { reminders: false, refill_calls: false, family_alerts: false },
      consentText: null, schedule: null,
      t0: null, timer: null, done: null, busy: false,
    };
    let nextId = 1;

    // ---------------------------------------------------------------- medicine lookup (suggestions only)
    function lookup(name) {
      const n = (name || '').trim().toLowerCase();
      if (!n) return null;
      const first = n.split(/\s+/)[0];
      return MEDS.find(m => m.aliases.some(a => a === n || a === first)) ||
        (first.length >= 4 ? MEDS.find(m => m.aliases.some(a => a.startsWith(first))) : null) || null;
    }
    function blankRow(extra = {}) {
      return { id: nextId++, name: '', strength: '', morning: 0, afternoon: 0, night: 0, food_timing: null,
        duration_days: null, is_antibiotic: false, is_chronic: false, pack_size: null, unit_price: null,
        confirmed: false, suggested: null, packEdited: false, ...extra };
    }
    function applySuggestion(r) {
      const hit = lookup(r.name);
      r.suggested = hit ? hit.kind : null;
      if (hit) {
        r.is_antibiotic = hit.kind === 'antibiotic';
        r.is_chronic = hit.kind === 'chronic';
        if (!r.strength) r.strength = hit.strength;
        if (r.unit_price == null) r.unit_price = hit.price;
      }
    }
    const perDay = r => r.morning + r.afternoon + r.night;
    const autoPack = r => (perDay(r) ? perDay(r) * (r.duration_days || 30) : null);
    function rowProblems(r) {
      const p = [];
      if (!r.name.trim()) p.push('name');
      if (!perDay(r)) p.push('when');
      if (!r.food_timing) p.push('food');
      if (r.is_antibiotic && !r.duration_days) p.push('antibiotic needs days');
      if (!r.is_chronic && !r.duration_days) p.push('days or long-term');
      return p;
    }

    // ---------------------------------------------------------------- timer: starts on the first touch
    function startTimer() {
      if (S.t0 || S.done) return;
      S.t0 = performance.now();
      S.timer = setInterval(() => {
        if (!App.alive(epoch)) return clearInterval(S.timer);
        drawTimer();
      }, 250);
      drawTimer();
    }
    const elapsed = () => (S.t0 ? (performance.now() - S.t0) / 1000 : 0);
    function drawTimer() {
      const el = root.querySelector('#timer');
      if (!el) return;
      if (S.done) { el.className = 'timer done'; el.textContent = `✅ Enrolled in ${Math.round(S.done.enrol_seconds)} s`; return; }
      el.className = 'timer' + (S.t0 ? ' running' : '');
      el.textContent = S.t0 ? `⏱ ${Math.floor(elapsed())} s` : '⏱ starts when you begin';
    }

    // ---------------------------------------------------------------- layout
    root.innerHTML = `
      <section class="staff counter">
        ${Staff.pharmTabs('counter')}
        <div class="ct-head">
          <div><h1>🧑‍⚕️ Pharmacist counter</h1>
            <p class="sub">${esc(store.name)} · Pharmacist <b>${esc(store.pharmacist_name)}</b></p></div>
          <div class="timer" id="timer" role="timer" aria-live="off"></div>
        </div>
        <div class="ct-grid">
          <div class="ct-col">
            <div class="card ct-card">
              <h2><span class="step">1</span> Prescription</h2>
              <div class="ct-capture">
                <label class="btn small ghost file-btn">📷 Photo<input type="file" accept="image/*" capture="environment" id="photo" hidden></label>
                <button class="btn small ghost" id="say">🎤 Say it</button>
                <button class="btn small ghost" id="qr" disabled title="Arrives in Phase 6">▦ Scan strip QR <small>(Phase 6)</small></button>
              </div>
              <div id="photoBox"></div>
              <form class="quick" id="quick">
                <label for="quickText">Type it like the doctor wrote it, one medicine per line</label>
                <textarea id="quickText" rows="2" placeholder="Metformin 500 1-0-1 after food&#10;Amox 500 TDS 5 days"></textarea>
                <button class="btn small" type="submit">↧ Fill rows</button>
              </form>
              <div id="rows"></div>
              <button class="btn small ghost" id="addRow">＋ Add medicine</button>
              <label class="field">Doctor (optional)<input id="doctor" autocomplete="off" placeholder="Dr. name"></label>
            </div>
          </div>
          <div class="ct-col">
            <div class="card ct-card" id="patientCard"></div>
            <div class="card ct-card" id="consentCard"></div>
            <div class="card ct-card" id="scheduleCard"></div>
            <div id="enrolBox"></div>
          </div>
        </div>
        <h2>Enrolled at ${esc(store.town)}</h2>
        <div id="recent"></div>
      </section>
      <datalist id="medNames">${MEDS.map(m => `<option value="${esc(m.name)}">`).join('')}</datalist>`;
    const $ = s => root.querySelector(s);
    root.querySelector('.counter').addEventListener('input', startTimer, true);
    root.querySelector('.counter').addEventListener('click', e => { if (e.target.closest('.ct-grid')) startTimer(); }, true);

    // ---------------------------------------------------------------- 1. prescription rows
    function rowHTML(r, i) {
      if (r.confirmed) {
        return `<div class="rx-row ok" data-id="${r.id}">
          <div class="rx-sum"><b>${esc(r.name)} ${esc(r.strength)}</b>
            <span>${r.morning}-${r.afternoon}-${r.night}</span>
            <span>${r.food_timing === 'any' ? 'any time' : r.food_timing + ' food'}</span>
            ${r.duration_days ? `<span>${r.duration_days} days</span>` : ''}
            ${r.is_antibiotic ? '<span class="flag ab">Antibiotic</span>' : ''}${r.is_chronic ? '<span class="flag ch">Long-term</span>' : ''}
          </div>
          <button class="linkish" data-act="edit">Edit</button></div>`;
      }
      const seg = (field, val, label) => `<button type="button" class="seg ${r[field] === val ? 'on' : ''}" data-act="set" data-f="${field}" data-v="${val}">${label}</button>`;
      const part = (f, label) => `<button type="button" class="dose ${r[f] ? 'on' : ''}" data-act="cycle" data-f="${f}" aria-label="${label} dose ${r[f]}">
          <small>${label}</small><b>${r[f]}</b></button>`;
      const hint = r.suggested === 'antibiotic' ? '<span class="sugg">suggested from list</span>' : '';
      const hintC = r.suggested === 'chronic' ? '<span class="sugg">suggested from list</span>' : '';
      const probs = rowProblems(r);
      return `<div class="rx-row" data-id="${r.id}">
        <div class="rx-line1">
          <label class="field grow">Medicine<input data-f="name" list="medNames" value="${esc(r.name)}" autocomplete="off" placeholder="Name"></label>
          <label class="field w-sm">Strength<input data-f="strength" value="${esc(r.strength)}" placeholder="500 mg"></label>
          <button class="x" data-act="remove" aria-label="Remove row">✕</button>
        </div>
        <div class="rx-line2">
          <div class="doses">${part('morning', 'Morning')}${part('afternoon', 'Afternoon')}${part('night', 'Night')}</div>
          <div class="segs" role="group" aria-label="Food">${seg('food_timing', 'before', 'Before food')}${seg('food_timing', 'after', 'After food')}${seg('food_timing', 'any', 'Any')}</div>
        </div>
        <div class="rx-line2">
          <div class="segs" role="group" aria-label="Days">
            ${[3, 5, 7, 10].map(d => seg('duration_days', d, d + 'd')).join('')}
            <label class="days-in">Days<input type="number" min="1" max="365" data-f="duration_days" value="${r.duration_days ?? ''}"></label>
          </div>
          <div class="segs">
            <button type="button" class="seg flagbtn ${r.is_antibiotic ? 'on ab' : ''}" data-act="flag" data-f="is_antibiotic">Antibiotic ${hint}</button>
            <button type="button" class="seg flagbtn ${r.is_chronic ? 'on ch' : ''}" data-act="flag" data-f="is_chronic">Long-term ${hintC}</button>
          </div>
        </div>
        <div class="rx-line2 small">
          <label class="field w-sm">Qty given<input type="number" min="1" data-f="pack_size" value="${r.pack_size ?? autoPack(r) ?? ''}"></label>
          <label class="field w-sm">₹ / unit<input type="number" min="0" step="0.1" data-f="unit_price" value="${r.unit_price ?? ''}"></label>
          <button class="btn small primary confirm-row" data-act="confirm" ${probs.length ? 'aria-disabled="true"' : ''}>✓ Confirm row</button>
        </div>
        ${probs.length ? `<p class="row-need">Needs: ${esc(probs.join(', '))}</p>` : ''}
      </div>`;
    }
    function drawRows() {
      $('#rows').innerHTML = S.rows.length ? S.rows.map(rowHTML).join('')
        : '<p class="note">No medicines yet. Type a line above, say it, or add a row.</p>';
      drawEnrol();
    }
    function redrawRow(r) {
      const el = $(`.rx-row[data-id="${r.id}"]`);
      if (!el) return drawRows();
      const tmp = document.createElement('div');
      tmp.innerHTML = rowHTML(r);
      el.replaceWith(tmp.firstElementChild);
      drawEnrol();
    }
    const rowOf = el => S.rows.find(r => r.id === +el.closest('.rx-row').dataset.id);

    $('#rows').addEventListener('click', e => {
      const b = e.target.closest('[data-act]');
      if (!b) return;
      const r = rowOf(b);
      const f = b.dataset.f;
      switch (b.dataset.act) {
        case 'cycle': r[f] = (r[f] + 1) % 3; break;
        case 'set': r[f] = f === 'duration_days' ? +b.dataset.v : b.dataset.v; break;
        case 'flag':
          r[f] = !r[f];
          if (f === 'is_antibiotic' && r[f]) r.is_chronic = false;
          if (f === 'is_chronic' && r[f]) r.is_antibiotic = false;
          break;
        case 'remove': S.rows = S.rows.filter(x => x !== r); return drawRows();
        case 'edit': r.confirmed = false; break;
        case 'confirm': {
          const p = rowProblems(r);
          if (p.length) { toast('Row needs: ' + p.join(', ')); return; }
          if (!r.pack_size) r.pack_size = autoPack(r);
          r.confirmed = true;
          break;
        }
        default: return;
      }
      if (!r.packEdited && b.dataset.act !== 'confirm') r.pack_size = null;
      redrawRow(r);
      if (b.dataset.act === 'confirm') { S.schedule = null; drawSchedule(); }
    });
    $('#rows').addEventListener('input', e => {
      const inp = e.target.closest('input[data-f]');
      if (!inp) return;
      const r = rowOf(inp);
      const f = inp.dataset.f;
      const num = ['duration_days', 'pack_size', 'unit_price'].includes(f);
      r[f] = num ? (inp.value === '' ? null : +inp.value) : inp.value;
      if (f === 'pack_size') r.packEdited = inp.value !== '';
    });
    $('#rows').addEventListener('change', e => {
      const inp = e.target.closest('input[data-f]');
      if (!inp) return;
      const r = rowOf(inp);
      if (inp.dataset.f === 'name') { applySuggestion(r); }
      redrawRow(r);
    });
    $('#addRow').addEventListener('click', () => { S.rows.push(blankRow()); drawRows(); $(`.rx-row:last-child input`)?.focus(); });
    $('#doctor').addEventListener('input', e => { S.doctor = e.target.value; });

    async function fillFrom(text) {
      if (!text.trim()) return;
      const { rows } = await api('/api/counter/parse', { method: 'POST', body: { text } });
      if (!rows.length) { toast('Could not read a medicine name in that line'); return; }
      rows.forEach(x => {
        const r = blankRow({ ...x, suggested: x.suggested_from ? (x.is_antibiotic ? 'antibiotic' : x.is_chronic ? 'chronic' : null) : null });
        S.rows.push(r);
      });
      drawRows();
      toast(`${rows.length} row${rows.length > 1 ? 's' : ''} filled: check and confirm each one`);
    }
    $('#quick').addEventListener('submit', async e => {
      e.preventDefault();
      await fillFrom($('#quickText').value);
      $('#quickText').value = '';
    });
    $('#quickText').addEventListener('keydown', e => {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('#quick').requestSubmit(); }
    });
    $('#say').addEventListener('click', async () => {
      Voice.unlock();
      const b = $('#say');
      b.disabled = true; b.textContent = '🎤 Listening…';
      const text = await Voice.listen('en-IN');
      b.disabled = false; b.textContent = '🎤 Say it';
      if (!App.alive(epoch)) return;
      if (!text) { toast('Did not catch that: type it instead'); return; }
      $('#quickText').value = text;
      await fillFrom(text);
    });
    $('#photo').addEventListener('change', e => {
      const f = e.target.files[0];
      if (!f) return;
      S.photo = f;
      if (S.photoUrl) URL.revokeObjectURL(S.photoUrl);
      S.photoUrl = URL.createObjectURL(f);
      $('#photoBox').innerHTML = `<figure class="rx-photo"><img src="${S.photoUrl}" alt="Prescription photo">
        <figcaption>Saved with the prescription for reference. Read it and fill the rows: Vaido does not read the photo automatically.</figcaption></figure>`;
    });

    // ---------------------------------------------------------------- 2. patient
    function drawPatient() {
      const L = opt.languages.map(l => `<button type="button" class="seg lang ${S.lang === l.id ? 'on' : ''}" data-lang="${l.id}" lang="${l.id}">${esc(l.name)}<small>${esc(l.english)}</small></button>`).join('');
      const yn = v => `<button type="button" class="seg ${S.smartphone === v ? 'on' : ''}" data-sp="${v}">${v ? 'Yes' : 'No'}</button>`;
      const age = opt.age_bands.map(a => `<button type="button" class="seg ${S.age === a ? 'on' : ''}" data-age="${a}">${a}</button>`).join('');
      const fam = S.family || { name: '', relation: '', phone: '', language: 'en' };
      $('#patientCard').innerHTML = `
        <h2><span class="step">2</span> Patient</h2>
        <div class="row2">
          <label class="field grow">Name<input id="pName" value="${esc(S.name)}" autocomplete="off"></label>
          <label class="field grow">Mobile<input id="pPhone" type="tel" inputmode="tel" value="${esc(S.phone)}" placeholder="98480 22338" autocomplete="off"></label>
        </div>
        <div class="lbl">Language for calls</div><div class="segs langs">${L}</div>
        <div class="row2">
          <div><div class="lbl">Smartphone?</div><div class="segs">${yn(true)}${yn(false)}</div></div>
          <div><div class="lbl">Age</div><div class="segs">${age}</div></div>
        </div>
        <button type="button" class="linkish" id="famToggle">${S.familyOpen ? '− Remove family contact' : '＋ Family contact (optional)'}</button>
        ${S.familyOpen ? `<div class="fam-box">
          <div class="row2">
            <label class="field grow">Name<input id="fName" value="${esc(fam.name)}"></label>
            <label class="field w-sm">Relation<input id="fRel" value="${esc(fam.relation)}" placeholder="son"></label>
          </div>
          <div class="row2">
            <label class="field grow">Mobile<input id="fPhone" type="tel" value="${esc(fam.phone)}"></label>
            <label class="field w-sm">Language<select id="fLang">${opt.languages.map(l => `<option value="${l.id}" ${fam.language === l.id ? 'selected' : ''}>${esc(l.english)}</option>`).join('')}</select></label>
          </div></div>` : ''}`;
      const card = $('#patientCard');
      card.querySelector('#pName').addEventListener('input', e => { S.name = e.target.value; drawEnrol(); });
      card.querySelector('#pPhone').addEventListener('input', e => { S.phone = e.target.value; drawEnrol(); });
      card.querySelectorAll('[data-lang]').forEach(b => b.addEventListener('click', () => {
        S.lang = b.dataset.lang; S.schedule = null; drawPatient(); loadConsent(); drawSchedule();
      }));
      card.querySelectorAll('[data-sp]').forEach(b => b.addEventListener('click', () => { S.smartphone = b.dataset.sp === 'true'; drawPatient(); }));
      card.querySelectorAll('[data-age]').forEach(b => b.addEventListener('click', () => { S.age = b.dataset.age; drawPatient(); }));
      card.querySelector('#famToggle').addEventListener('click', () => {
        S.familyOpen = !S.familyOpen;
        S.family = S.familyOpen ? { name: '', relation: '', phone: '', language: 'en' } : null;
        if (!S.familyOpen) S.purposes.family_alerts = false;
        drawPatient(); drawConsent(); drawEnrol();
      });
      if (S.familyOpen) {
        const bind = (id, key) => card.querySelector(id).addEventListener('input', e => { S.family[key] = e.target.value; drawConsent(); drawEnrol(); });
        bind('#fName', 'name'); bind('#fRel', 'relation'); bind('#fPhone', 'phone');
        card.querySelector('#fLang').addEventListener('change', e => { S.family.language = e.target.value; });
      }
      drawEnrol();
    }
    const phoneOk = p => /^(\+?91|0)?[6-9]\d{9}$/.test((p || '').replace(/[\s-]/g, ''));
    const familyOk = () => !S.familyOpen || (S.family.name.trim() && phoneOk(S.family.phone));

    // ---------------------------------------------------------------- 3. consent
    async function loadConsent() {
      if (!S.lang) return;
      S.consentText = await api(`/api/consent-line?store_id=${store.id}&lang=${S.lang}`);
      drawConsent();
    }
    function drawConsent() {
      const c = S.consentText;
      const box = (key, label, disabled) => `<label class="check ${disabled ? 'off' : ''}">
          <input type="checkbox" data-p="${key}" ${S.purposes[key] ? 'checked' : ''} ${disabled ? 'disabled' : ''}> ${label}</label>`;
      const famReady = S.familyOpen && familyOk();
      $('#consentCard').innerHTML = `
        <h2><span class="step">3</span> Consent <small>read this aloud</small></h2>
        ${c ? `<div class="consent-line">
            <button class="play" id="playConsent" aria-label="Play consent line">▶</button>
            <p lang="${c.lang}">${esc(c.text)}</p></div>
            ${c.lang !== 'en' ? `<p class="note">${esc(c.english)}</p>` : ''}`
          : '<p class="note">Choose the patient\'s language first.</p>'}
        <div class="lbl">The patient agreed to</div>
        ${box('reminders', 'Medicine reminder calls')}
        ${box('refill_calls', 'Refill calls')}
        ${box('family_alerts', 'Alerts to family' + (S.familyOpen ? '' : ' (add a family contact)'), !famReady)}
        <p class="note">Recorded by ${esc(store.pharmacist_name)}, at the counter, in ${esc(S.lang ? LANG_NAMES[S.lang].english : '…')}. The patient can withdraw by pressing 9 on any call.</p>`;
      $('#consentCard').querySelectorAll('[data-p]').forEach(b => b.addEventListener('change', () => {
        S.purposes[b.dataset.p] = b.checked; S.schedule = null; drawSchedule(); drawEnrol();
      }));
      const play = $('#playConsent');
      if (play) play.addEventListener('click', () => speakOut(c.text, play));
    }

    async function speakOut(text, btn) {
      Voice.unlock();
      Voice.stop();
      btn.classList.add('playing');
      await Voice.speak(text, App.langCode(S.lang));
      btn.classList.remove('playing');
    }

    // ---------------------------------------------------------------- 4. schedule
    const confirmedRows = () => S.rows.filter(r => r.confirmed);
    const callsAgreed = () => S.purposes.reminders || S.purposes.refill_calls;
    function drawSchedule() {
      const ready = S.lang && confirmedRows().length;
      $('#scheduleCard').innerHTML = `
        <h2><span class="step">4</span> Play schedule to patient</h2>
        <button class="btn primary" id="playSched" ${ready ? '' : 'disabled'}>▶ Play schedule${S.lang ? ' in ' + esc(LANG_NAMES[S.lang].english) : ''}</button>
        ${ready ? '' : '<p class="note">Needs confirmed rows and a language.</p>'}
        ${S.schedule ? `<ol class="sched-lines" lang="${S.schedule.lang}">${S.schedule.lines.map(l => `<li>${esc(l)}</li>`).join('')}</ol>` : ''}`;
      const b = $('#playSched');
      b.addEventListener('click', async () => {
        if (!S.schedule) {
          S.schedule = await api('/api/counter/schedule-text', { method: 'POST',
            body: { store_id: store.id, language: S.lang, medicines: confirmedRows().map(payloadRow), calls: callsAgreed() } });
          drawSchedule();
        }
        speakOut(S.schedule.text, $('#playSched'));
      });
    }

    // ---------------------------------------------------------------- 5. enrol
    function payloadRow(r) {
      const { id, suggested, packEdited, ...rest } = r;
      return { ...rest, pack_size: r.pack_size || autoPack(r) };
    }
    function missing() {
      const m = [];
      if (!S.rows.length) m.push('a medicine');
      else if (S.rows.some(r => !r.confirmed)) m.push('confirm every row');
      if (!S.name.trim()) m.push('patient name');
      if (!phoneOk(S.phone)) m.push('a valid mobile');
      if (!S.lang) m.push('language');
      if (!familyOk()) m.push('family name + mobile');
      return m;
    }
    function drawEnrol() {
      const box = $('#enrolBox');
      if (!box) return;
      if (S.done) {
        const d = S.done;
        const fmt = s => new Date(s).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
        box.innerHTML = `<div class="enrolled">
          <div class="big">✅ ${esc(S.name)} enrolled in ${Math.round(d.enrol_seconds)} s</div>
          <ul>
            ${d.welcome_at ? `<li>📞 Welcome call ${esc(fmt(d.welcome_at))}</li>` : '<li>No calls: the patient did not agree to calls</li>'}
            ${d.dose_checks ? `<li>⏰ ${d.dose_checks} dose-check calls, first ${esc(fmt(d.first_dose_check))}</li>` : ''}
            ${d.courses ? `<li>💊 ${d.courses} course${d.courses > 1 ? 's' : ''} tracked</li>` : ''}
          </ul>
          <button class="btn primary" id="nextPatient">Next patient</button></div>`;
        box.querySelector('#nextPatient').addEventListener('click', () => App.render(App.state.screen));
        return;
      }
      const m = missing();
      const noCalls = !callsAgreed();
      box.innerHTML = `
        <button class="btn primary enrol-btn" id="enrol" ${m.length || S.busy ? 'disabled' : ''}>
          ${S.busy ? '<span class="spinner"></span> Enrolling…' : noCalls ? 'Enrol (no calls: no consent)' : '✔ Enrol'}</button>
        ${m.length ? `<p class="row-need">Still needed: ${esc(m.join(' · '))}</p>` : ''}`;
      box.querySelector('#enrol').addEventListener('click', enrol);
    }

    async function enrol() {
      if (missing().length || S.busy) return;
      S.busy = true; drawEnrol();
      const seconds = Math.round(elapsed() * 10) / 10;
      try {
        const p = await api('/api/patients', { method: 'POST', body: {
          store_id: store.id, name: S.name.trim(), phone: S.phone, language: S.lang, age_band: S.age,
          has_smartphone: !!S.smartphone,
          family: S.familyOpen ? { ...S.family, name: S.family.name.trim() } : null } });
        const fd = new FormData();
        fd.append('patient_id', p.id);
        fd.append('doctor_name', S.doctor);
        if (S.photo) fd.append('photo', S.photo);
        const rx = await api('/api/prescriptions', { method: 'POST', body: fd });
        await api(`/api/prescriptions/${rx.id}/confirm`, { method: 'POST',
          body: { confirmed_by: store.pharmacist_name, medicines: S.rows.map(payloadRow) } });
        await api('/api/consents', { method: 'POST', body: {
          patient_id: p.id, purposes: S.purposes, method: 'verbal_at_counter',
          recorded_by: store.pharmacist_name, language: S.lang } });
        S.done = await api('/api/enrol', { method: 'POST',
          body: { patient_id: p.id, prescription_id: rx.id, enrol_seconds: seconds } });
        clearInterval(S.timer);
        App.chime();
        drawTimer();
        loadRecent();
      } catch (e) {
        const why = { bad_phone: 'Mobile number looks wrong', row_not_confirmed: 'Confirm every row',
          row_incomplete: 'A row is incomplete', consent_required: 'Record consent first' }[e.message] || e.message;
        toast('⚠️ ' + why, 5000);
      } finally {
        S.busy = false;
        drawEnrol();
      }
    }

    // ---------------------------------------------------------------- recent enrolments
    async function loadRecent() {
      const { patients } = await api(`/api/patients?store_id=${store.id}`);
      if (!App.alive(epoch)) return;
      $('#recent').innerHTML = patients.length ? `<table class="grid">
        <thead><tr><th>Patient</th><th>Language</th><th>Mobile</th><th class="num">Medicines</th><th>Consent</th><th class="num">Enrol time</th></tr></thead>
        <tbody>${patients.slice(0, 12).map(x => `<tr>
          <td>${esc(x.name)}${x.family_count ? ' <span class="flag fam">Family</span>' : ''}</td>
          <td>${esc((LANG_NAMES[x.language] || {}).english || x.language)}</td>
          <td>${esc(x.phone)}</td><td class="num">${x.medicine_count}</td>
          <td>${x.consent ? Object.entries(x.consent).filter(([, v]) => v).map(([k]) => k.replace('_', ' ')).join(', ') || 'none' : 'withdrawn'}</td>
          <td class="num">${x.enrol_seconds != null ? Math.round(x.enrol_seconds) + ' s' : '–'}</td></tr>`).join('')}</tbody></table>`
        : '<p class="note">Nobody enrolled at this store yet.</p>';
    }

    drawTimer(); drawRows(); drawPatient(); drawConsent(); drawSchedule(); loadRecent();
  },
});
