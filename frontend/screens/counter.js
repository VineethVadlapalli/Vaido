/* Pharmacist counter: enrol a patient in about 20 seconds, hands-free.
   Phase 9: the pharmacist can do everything by voice. They speak the prescription (any mix of English, Telugu,
   Hindi, Kannada), Vaido reads it back, they say "confirm"; patient details the same way; "tell the patient"
   asks consent and plays the schedule in the patient's language; "enrol"; "next patient".
   Ears: Vaido's own mic (Sarvam codemix, or the browser) or Wispr Flow typing into the voice bar.
   Built like a cart:
   medicines are added from one bar (type, say, photo, QR), each line is confirmed by the pharmacist,
   and a sticky summary shows the timer, what is still missing, and the one Enrol button.
   Vaido never decides a dose: suggestions (antibiotic, long-term) are marked as suggestions and the pharmacist decides. */
App.register('counter', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api, toast } = App;
    const I = Icon.svg;
    await Staff.pharmacy();
    const store = Staff.store();
    const opt = await api('/api/counter/options');
    const LANG_NAMES = Object.fromEntries(opt.languages.map(l => [l.id, l]));
    const MEDS = opt.medicines;
    const TARGET = 20;
    const PLACEHOLDER = 'Type like the doctor wrote it: Metformin 500 1-0-1 after food';

    const S = {
      rows: [], photo: null, photoUrl: null, doctor: '', diet: { eat: [], avoid: [], note: '' },
      name: '', phone: '', lang: null, smartphone: null, age: '',
      family: null, familyOpen: false,
      purposes: { reminders: false, refill_calls: false, family_alerts: false },
      consentText: null, schedule: null, played: false,
      consentVia: null, consentHeard: '',   // 'voice' when Vaido heard her answer (Phase 9)
      t0: null, timer: null, done: null, pid: null, busy: false,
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
        confirmed: false, suggested: null, packEdited: false, fresh: true, ...extra };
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
      if (!perDay(r)) p.push('when to take');
      if (!r.food_timing) p.push('food');
      if (r.is_antibiotic && !r.duration_days) p.push('days (antibiotic)');
      if (!r.is_chronic && !r.duration_days) p.push('days or long-term');
      return p;
    }
    const foodText = f => ({ before: 'before food', after: 'after food', any: 'any time' }[f] || '');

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
    const C = 2 * Math.PI * 36;
    function drawTimer() {
      const el = root.querySelector('#timer');
      if (!el || S.done) return;
      const s = elapsed();
      const over = s > TARGET;
      el.innerHTML = `
        <div class="ring ${over ? 'over' : ''}" role="timer" aria-label="Enrolment time ${Math.floor(s)} seconds">
          <svg width="84" height="84" viewBox="0 0 84 84" aria-hidden="true">
            <circle class="track" cx="42" cy="42" r="36" fill="none" stroke-width="8"/>
            <circle class="bar" cx="42" cy="42" r="36" fill="none" stroke-width="8" stroke-linecap="round"
              stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - Math.min(s / TARGET, 1))}"/>
          </svg>
          <span class="t"><span>${Math.floor(s)}<small>s</small></span></span>
        </div>
        <div class="timer-copy"><b>Enrolment time</b>
          <span>${!S.t0 ? 'Starts at your first tap. Target 20 s.' : over ? 'Past 20 s. Accuracy comes first.' : 'Target 20 s.'}</span></div>`;
    }

    // For now the pharmacist dictates with Wispr Flow only; Vaido's own mic is hidden (set true to bring it back).
    const VAIDO_MIC = false;
    // ---------------------------------------------------------------- layout
    root.innerHTML = `
      ${Staff.pharmTabs('counter')}
      <div class="page-head"><div>
        <h1>New patient</h1>
        <p>${esc(store.name)}, pharmacist <b>${esc(store.pharmacist_name)}</b></p>
      </div></div>
      <section class="card vbar" id="vbar" aria-label="Hands-free counter">
        <div class="vb-top">
          <button type="button" class="vb-mic" id="vbMic" aria-pressed="false" ${VAIDO_MIC ? '' : 'style="display:none"'}>${I('mic', 30)}</button>
          <div class="vb-body">
            <div class="vb-title"><b id="vbState">Hands-free counter</b><span id="vbHint"></span></div>
            <form class="vb-form" id="vbForm">
              <input id="vbText" autocomplete="off" aria-label="Speak or type to Vaido"
                placeholder="Dictate here with Wispr Flow, or type, then pause">
            </form>
          </div>
          <div class="vb-ears" role="group" aria-label="Who listens" ${VAIDO_MIC ? '' : 'style="display:none"'}>
            <span class="lbl">Listening with</span>
            <div class="seg-mini">
              <button type="button" data-ears="vaido">Vaido mic</button>
              <button type="button" data-ears="flow">Wispr Flow</button>
            </div>
          </div>
        </div>
        <ol class="vb-log" id="vbLog" aria-live="polite"></ol>
        <p class="vb-say">Say <q>Metformin 500 1-0-1 after food, regular</q> <q>Patient Lakshmamma, 98480 22338, Telugu</q>
          <q>confirm</q> <q>tell the patient</q> <q>enrol</q> <q>next patient</q></p>
      </section>
      <div class="ct">
        <div class="ct-main" id="ctMain">
          <section class="card" aria-labelledby="h1rx">
            <div class="card-h"><span class="step-n" id="n1">1</span><h2 id="h1rx">Medicines</h2>
              <span class="aside">The pharmacist confirms every line</span></div>
            <div class="card-b">
              <form class="add-bar" id="quick">
                ${I('pill', 20)}
                <input id="quickText" autocomplete="off" aria-label="Type a medicine line" placeholder="${PLACEHOLDER}">
                <button type="button" class="icon-btn" id="say" title="Say it" aria-label="Say it" ${VAIDO_MIC ? '' : 'style="display:none"'}>${I('mic', 20)}</button>
                <label class="icon-btn" title="Prescription photo" aria-label="Prescription photo">${I('camera', 20)}
                  <input type="file" accept="image/*" capture="environment" id="photo"></label>
                <button type="button" class="icon-btn" id="qr" title="Scan the strip QR (reads the label)" aria-label="Scan the strip QR">${I('qr', 20)}</button>
                <button class="btn primary sm" type="submit">Add</button>
              </form>
              <div class="add-hint">Try
                <button type="button" class="ex" data-ex="Metformin 500 1-0-1 after food">Metformin 500 1-0-1 after food</button>
                <button type="button" class="ex" data-ex="Amox 500 TDS 5 days">Amox 500 TDS 5 days</button>
                <span>Put ; between medicines</span>
              </div>
              <div id="photoBox"></div>
              <div class="rx-list" id="rows"></div>
              <div class="rx-after">
                <button type="button" class="add-link" id="addRow">${I('plus', 18)} Add a line by hand</button>
                <label class="v-field">Doctor (optional)<input id="doctor" autocomplete="off" placeholder="Dr. name"></label>
              </div>
              <div class="diet" id="dietBox" aria-labelledby="dietH">
                <h3 id="dietH">${I('leaf', 18)} Food advice from the doctor <small>optional</small></h3>
                <p class="hint flush">Tick what the doctor told the patient. Vaido repeats it on the calls, in the patient's language.</p>
                <div id="dietChips"></div>
                <label class="v-field">Anything else the doctor said <small class="muted">(shown to staff and in the doctor summary, not read on calls)</small>
                  <input id="dietNote" maxlength="300" autocomplete="off" placeholder="e.g. walk 30 minutes a day"></label>
              </div>
            </div>
          </section>
          <section class="card" id="patientCard"></section>
          <section class="card" id="consentCard"></section>
          <section class="card" id="scheduleCard"></section>
        </div>
        <aside class="ct-side" aria-label="Enrolment summary">
          <div class="card sum" id="sumCard">
            <div class="timer-wrap" id="timer"></div>
            <div id="enrolBox"></div>
          </div>
        </aside>
      </div>
      <h2 class="section-title recent-title">Enrolled at ${esc(store.town)}</h2>
      <div id="recent"></div>
      <div class="ct-dock" id="ctDock" aria-live="polite"></div>
      <datalist id="medNames">${MEDS.map(m => `<option value="${esc(m.name)}">`).join('')}</datalist>`;
    const $ = s => root.querySelector(s);
    const main = $('#ctMain');
    main.addEventListener('input', startTimer, true);
    main.addEventListener('click', startTimer, true);

    // ---------------------------------------------------------------- 1. medicine lines
    function rowHTML(r) {
      const kind = r.is_antibiotic ? 'antibiotic' : r.is_chronic ? 'chronic' : '';
      const enter = r.fresh ? ' enter' : '';
      if (r.confirmed) {
        return `<div class="rx ok${enter}" data-id="${r.id}">
          <span class="rx-ic ${kind}">${I('check', 20)}</span>
          <div><div class="rx-title">${esc(r.name)} ${esc(r.strength)}</div>
            <div class="rx-meta"><b>${r.morning}-${r.afternoon}-${r.night}</b>
              <span class="sep">${foodText(r.food_timing)}</span>
              ${r.duration_days ? `<span class="sep">${r.duration_days} days</span>` : ''}
              ${r.is_antibiotic ? '<span class="badge danger">Antibiotic</span>' : ''}${r.is_chronic ? '<span class="badge brand">Long-term</span>' : ''}
              ${r.fromQr && r.batch ? `<span class="badge neutral">Batch ${esc(r.batch)}${r.expiry ? ', exp ' + esc(r.expiry) : ''}</span>` : ''}
            </div></div>
          <button class="btn quiet sm" data-act="edit">${I('edit', 16)} Edit</button></div>`;
      }
      const seg = (field, val, label) => `<button type="button" class="${r[field] === val ? 'on' : ''}" data-act="set" data-f="${field}" data-v="${val}">${label}</button>`;
      const part = (f, label) => `<button type="button" class="dpart ${r[f] ? 'on' : ''}" data-act="cycle" data-f="${f}" aria-label="${label}: ${r[f]}, tap to change">
          <small>${label}</small><b>${r[f]}</b></button>`;
      const sug = k => r.suggested === k ? '<em>suggested</em>' : '';
      const probs = rowProblems(r);
      return `<div class="rx${enter}" data-id="${r.id}">
        <div class="rx-top">
          <span class="rx-ic ${kind}">${I('pill', 20)}</span>
          <label class="v-field">Medicine<input data-f="name" list="medNames" value="${esc(r.name)}" autocomplete="off" placeholder="Name"></label>
          <label class="v-field">Strength<input data-f="strength" value="${esc(r.strength)}" placeholder="500 mg"></label>
          <button type="button" class="icon-btn x" data-act="remove" aria-label="Remove ${esc(r.name || 'line')}">${I('x', 18)}</button>
        </div>
        ${r.fromQr ? `<div class="rx-label">${I('qr', 14)} <b>Read from the strip</b>
          ${r.batch ? `<span>Batch ${esc(r.batch)}</span>` : ''}${r.expiry ? `<span>Exp ${esc(r.expiry)}</span>` : ''}${r.manufacturer ? `<span>${esc(r.manufacturer)}</span>` : ''}
          <em>Label only, not a check that it is genuine. Doses come from the prescription.</em></div>` : ''}
        ${r.as_needed && !(r.morning + r.afternoon + r.night) ? `<div class="rx-label sos">${I('alert', 14)} <b>Only when needed (SOS)</b>
          <em>Vaido calls only about regular doses. Tell the patient about this one yourself, or remove it.</em></div>` : ''}
        <div class="rx-grid">
          <div class="grp"><span class="lbl">Tablets each time</span>
            <div class="dose3">${part('morning', 'Morning')}${part('afternoon', 'Afternoon')}${part('night', 'Night')}</div></div>
          <div class="grp"><span class="lbl">Food</span>
            <div class="seg-mini" role="group" aria-label="Food">${seg('food_timing', 'before', 'Before')}${seg('food_timing', 'after', 'After')}${seg('food_timing', 'any', 'Any')}</div></div>
          <div class="grp"><span class="lbl">Days</span>
            <div class="seg-mini" role="group" aria-label="Days">${[3, 5, 7, 10].map(d => seg('duration_days', d, d)).join('')}
              <input type="number" min="1" max="365" data-f="duration_days" value="${r.duration_days ?? ''}" aria-label="Days" placeholder="#"></div></div>
          <div class="grp"><span class="lbl">Type</span>
            <div class="chips">
              <button type="button" class="flag-btn antibiotic ${r.is_antibiotic ? 'on' : ''}" data-act="flag" data-f="is_antibiotic" aria-pressed="${r.is_antibiotic}">Antibiotic ${sug('antibiotic')}</button>
              <button type="button" class="flag-btn chronic ${r.is_chronic ? 'on' : ''}" data-act="flag" data-f="is_chronic" aria-pressed="${r.is_chronic}">Long-term ${sug('chronic')}</button>
            </div></div>
        </div>
        <div class="rx-foot">
          <div class="rx-qty">
            <label class="v-field">Qty given<input type="number" min="1" data-f="pack_size" value="${r.pack_size ?? autoPack(r) ?? ''}"></label>
            <label class="v-field">₹ per unit<input type="number" min="0" step="0.1" data-f="unit_price" value="${r.unit_price ?? ''}"></label>
          </div>
          <div class="rx-confirm">
            ${probs.length ? `<span class="rx-need">Needs ${esc(probs.join(', '))}</span>` : ''}
            <button class="btn primary sm" data-act="confirm" ${probs.length ? 'aria-disabled="true"' : ''}>${I('check', 18)} Confirm line</button>
          </div>
        </div>
      </div>`;
    }
    function drawRows() {
      $('#rows').innerHTML = S.rows.length ? S.rows.map(rowHTML).join('')
        : `<div class="rx-empty">${I('pill', 28)}<b>No medicines yet</b>Type a line above, say it, or add a line by hand.</div>`;
      S.rows.forEach(r => { r.fresh = false; });
      const n = $('#n1');
      const ok = S.rows.length && S.rows.every(r => r.confirmed);
      n.classList.toggle('done', !!ok); n.innerHTML = ok ? I('check', 16) : '1';
      drawEnrol();
    }
    function redrawRow(r) {
      const el = $(`.rx[data-id="${r.id}"]`);
      if (!el) return drawRows();
      const tmp = document.createElement('div');
      tmp.innerHTML = rowHTML(r);
      el.replaceWith(tmp.firstElementChild);
      const n = $('#n1');
      const ok = S.rows.length && S.rows.every(x => x.confirmed);
      n.classList.toggle('done', !!ok); n.innerHTML = ok ? I('check', 16) : '1';
      drawEnrol();
    }
    const rowOf = el => S.rows.find(r => r.id === +el.closest('.rx').dataset.id);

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
        case 'remove': S.rows = S.rows.filter(x => x !== r); S.schedule = null; drawSchedule(); return drawRows();
        case 'edit': r.confirmed = false; S.schedule = null; drawSchedule(); break;
        case 'confirm': {
          const p = rowProblems(r);
          if (p.length) { toast('This line needs ' + p.join(', ')); return; }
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
      if (inp.dataset.f === 'name') applySuggestion(r);
      redrawRow(r);
    });
    $('#addRow').addEventListener('click', () => { S.rows.push(blankRow()); drawRows(); $('.rx:last-child input')?.focus(); });
    $('#doctor').addEventListener('input', e => { S.doctor = e.target.value; });
    // Food advice: fixed items (translated for the call) the pharmacist ticks from what the doctor said.
    function drawDiet(opts) {
      const box = $('#dietChips');
      if (!box || !opts) return;
      const group = (kind, label) => `<div class="diet-g"><b class="diet-l ${kind}">${label}</b><div class="chips">${opts[kind].map(o =>
        `<button type="button" class="chip-btn ${S.diet[kind].includes(o.id) ? 'on' : ''}" data-diet="${kind}" data-id="${o.id}"
          aria-pressed="${S.diet[kind].includes(o.id)}">${esc(o.label)}</button>`).join('')}</div></div>`;
      box.innerHTML = group('eat', 'Eat') + group('avoid', 'Avoid');
      box.querySelectorAll('[data-diet]').forEach(b => b.addEventListener('click', () => {
        const list = S.diet[b.dataset.diet], i = list.indexOf(b.dataset.id);
        if (i >= 0) list.splice(i, 1); else list.push(b.dataset.id);
        drawDiet(opts); drawEnrol();
      }));
    }
    api('/api/diet/options').then(drawDiet).catch(() => { const d = $('#dietBox'); if (d) d.hidden = true; });
    $('#dietNote').addEventListener('input', e => { S.diet.note = e.target.value; });
    // Strip QR: fills a line from what the label says. The pharmacist still sets doses from the prescription.
    $('#qr').addEventListener('click', async () => {
      Voice.unlock();
      const text = await QrScan.open();
      if (!text || !App.alive(epoch)) return;
      const q = await api('/api/qr/parse', { method: 'POST', body: { text } });
      if (!q.name) { toast(q.found ? 'The QR has a batch and expiry but no medicine name. Type the name.' : 'Could not read a medicine from that QR'); return; }
      const r = blankRow({ name: q.name, strength: q.strength, batch: q.batch, expiry: q.expiry, manufacturer: q.manufacturer, fromQr: true });
      applySuggestion(r);
      S.rows.push(r);
      drawRows();
      toast(`${q.name} read from the strip. Set the doses from the prescription, then confirm.`);
      Voice.speak(`${q.name}${r.strength ? ' ' + r.strength : ''}`, 'en-IN');
    });

    async function fillFrom(text) {
      if (!text.trim()) return;
      const { rows } = await api('/api/counter/parse', { method: 'POST', body: { text } });
      if (!rows.length) { toast('Could not find a medicine name in that line'); return; }
      rows.forEach(x => {
        S.rows.push(blankRow({ ...x, suggested: x.suggested_from ? (x.is_antibiotic ? 'antibiotic' : x.is_chronic ? 'chronic' : null) : null }));
      });
      drawRows();
      toast(`${rows.length} line${rows.length > 1 ? 's' : ''} added. Check and confirm each one.`);
    }
    $('#quick').addEventListener('submit', async e => {
      e.preventDefault();
      const text = $('#quickText').value;
      $('#quickText').value = '';
      await fillFrom(text);
    });
    // On a phone it is easy to type a line and move on without tapping Add: add it when the box is left.
    $('#quickText').addEventListener('blur', () => setTimeout(() => {
      const box = $('#quickText');
      if (!box || !box.value.trim() || document.activeElement === box) return;
      const text = box.value;
      box.value = '';
      fillFrom(text);
    }, 250));
    root.querySelectorAll('[data-ex]').forEach(b => b.addEventListener('click', () => fillFrom(b.dataset.ex)));
    $('#say').addEventListener('click', async () => {
      Voice.unlock();
      const b = $('#say');
      b.disabled = true; b.classList.add('rec');
      $('#quickText').placeholder = 'Listening…';
      const text = await Voice.listen('en-IN', { mode: 'codemix', autoLang: true });
      b.disabled = false; b.classList.remove('rec');
      if (!App.alive(epoch)) return;
      $('#quickText').placeholder = PLACEHOLDER;
      if (!text) { toast('Did not catch that. Type it instead.'); return; }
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
        <figcaption><p><b>Photo saved with the prescription.</b><br>
          Vaido does not read the photo: read it and add each line above.</p></figcaption></figure>`;
    });

    // ---------------------------------------------------------------- 2. patient
    const phoneOk = p => /^(\+?91|0)?[6-9]\d{9}$/.test((p || '').replace(/[\s-]/g, ''));
    const familyOk = () => !S.familyOpen || (S.family.name.trim() && phoneOk(S.family.phone));
    const patientDone = () => !!(S.name.trim() && phoneOk(S.phone) && S.lang);
    function drawPatientStep() {
      const n = $('#patientCard .step-n');
      if (n) { n.classList.toggle('done', patientDone()); n.innerHTML = patientDone() ? I('check', 16) : '2'; }
    }
    function drawPatient() {
      const L = opt.languages.map(l => `<button type="button" class="lang-opt ${S.lang === l.id ? 'on' : ''}" data-lang="${l.id}" aria-pressed="${S.lang === l.id}">
          <b lang="${l.id}">${esc(l.name)}</b><small>${esc(l.english)}</small></button>`).join('');
      const yn = v => `<button type="button" class="chip-btn ${S.smartphone === v ? 'on' : ''}" data-sp="${v}">${v ? 'Yes' : 'No'}</button>`;
      const age = opt.age_bands.map(a => `<button type="button" class="chip-btn ${S.age === a ? 'on' : ''}" data-age="${a}">${a}</button>`).join('');
      const fam = S.family || { name: '', relation: '', phone: '', language: 'en' };
      $('#patientCard').innerHTML = `
        <div class="card-h"><span class="step-n">2</span><h2>Patient</h2></div>
        <div class="card-b">
          <div class="row2">
            <label class="v-field">Name<input id="pName" value="${esc(S.name)}" autocomplete="off" placeholder="Full name"></label>
            <label class="v-field">Mobile<span class="v-prefix"><span>+91</span><input id="pPhone" type="tel" inputmode="tel" value="${esc(S.phone)}" placeholder="98480 22338" autocomplete="off"></span></label>
          </div>
          <div id="knownFlag" aria-live="polite">${knownHtml()}</div>
          <div class="lbl-row"><span class="lbl">Language for calls</span><div class="lang-grid">${L}</div></div>
          <div class="row2 gap-top">
            <div class="lbl-row flush"><span class="lbl">Has a smartphone?</span><div class="chips">${yn(true)}${yn(false)}</div></div>
            <div class="lbl-row flush"><span class="lbl">Age</span><div class="chips">${age}</div></div>
          </div>
          <button type="button" class="add-link" id="famToggle">${S.familyOpen ? I('x', 18) + ' Remove family contact' : I('plus', 18) + ' Add a family contact (optional)'}</button>
          ${S.familyOpen ? `<div class="fam">
            <div class="row2">
              <label class="v-field">Family member's name<input id="fName" value="${esc(fam.name)}"></label>
              <label class="v-field">Relation<input id="fRel" value="${esc(fam.relation)}" placeholder="Son"></label>
            </div>
            <div class="row2">
              <label class="v-field">Mobile<span class="v-prefix"><span>+91</span><input id="fPhone" type="tel" value="${esc(fam.phone)}"></span></label>
              <label class="v-field">Their language<select id="fLang">${opt.languages.map(l => `<option value="${l.id}" ${fam.language === l.id ? 'selected' : ''}>${esc(l.english)}</option>`).join('')}</select></label>
            </div></div>` : ''}
        </div>`;
      const card = $('#patientCard');
      card.querySelector('#pName').addEventListener('input', e => { S.name = e.target.value; drawPatientStep(); drawEnrol(); });
      card.querySelector('#pPhone').addEventListener('input', e => { S.phone = e.target.value; drawPatientStep(); drawEnrol(); checkKnown(); });
      card.querySelector('#knownUse')?.addEventListener('click', useKnown);
      checkKnown();   // also when the number arrived by voice
      card.querySelectorAll('[data-lang]').forEach(b => b.addEventListener('click', () => {
        S.lang = b.dataset.lang; S.schedule = null; S.played = false; drawPatient(); loadConsent(); drawSchedule();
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
      drawPatientStep();
      drawEnrol();
    }

    // ---------------------------------------------------------------- 3. consent
    async function loadConsent() {
      if (!S.lang) return;
      S.consentText = await api(`/api/consent-line?store_id=${store.id}&lang=${S.lang}`);
      drawConsent();
    }
    const agreed = () => Object.values(S.purposes).some(Boolean);

    // A mobile number already at this store is the same patient: flag her and her consent, never a new patient.
    let knownT, knownFor = '';
    function checkKnown() {
      clearTimeout(knownT);
      const digits = (S.phone || '').replace(/\D/g, '');
      if (digits.length < 10) { knownFor = ''; if (S.known) { S.known = null; paintKnown(); } return; }
      if (digits === knownFor) return;
      knownT = setTimeout(async () => {
        knownFor = digits;
        try { S.known = await api(`/api/patients/known?store_id=${store.id}&phone=${digits}`); } catch (e) { S.known = null; }
        paintKnown();
      }, 300);
    }
    function paintKnown() { const el = $('#knownFlag'); if (el) { el.innerHTML = knownHtml(); el.querySelector('#knownUse')?.addEventListener('click', useKnown); } }
    function knownHtml() {
      const k = S.known;
      if (!k) return '';
      if (!k.found) return `<p class="known new">${I('plus', 16)} New patient: not enrolled at this store yet.</p>`;
      const c = k.consent, day = iso => iso ? new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '';
      const head = `<b>Already enrolled: ${esc(k.name)}</b>${k.enrolled_at ? ` (since ${day(k.enrolled_at)})` : ''}.`;
      if (c && c.given) return `<div class="known ok">${I('check', 18)}<div>${head} <span class="badge brand">Consent given</span>
        ${c.on_call ? 'agreed on the welcome call' : 'at the counter'}, ${day(c.since)}.<br>
        <small>Enrolling again updates her medicines on the same record. Her consent stays on record.</small>
        ${S.name.trim() ? '' : ' <button type="button" class="add-link" id="knownUse">Use her details</button>'}</div></div>`;
      return `<div class="known warn">${I('alert', 18)}<div>${head} <span class="badge danger">${c ? 'Calls stopped' : 'No consent'}</span>
        ${c && c.withdrawn_at ? `she pressed 9 on ${day(c.withdrawn_at)}.` : ''}<br>
        <small>Ask her again and record consent below before any call.</small>
        ${S.name.trim() ? '' : ' <button type="button" class="add-link" id="knownUse">Use her details</button>'}</div></div>`;
    }
    function useKnown() {
      const k = S.known;
      if (!k || !k.found) return;
      S.name = k.name; S.lang = k.language || S.lang;
      if (k.consent && k.consent.given) Object.keys(S.purposes).forEach(p => { if (p in k.consent.purposes) S.purposes[p] = !!k.consent.purposes[p]; });
      S.schedule = null; S.played = false;
      drawPatient(); loadConsent(); drawSchedule(); drawEnrol();
    }
    function drawConsent() {
      const c = S.consentText;
      const sw = (key, label, help, disabled) => `<label class="switch ${disabled ? 'off' : ''}">
          <span><b>${label}</b><small>${help}</small></span>
          <input type="checkbox" role="switch" data-p="${key}" ${S.purposes[key] ? 'checked' : ''} ${disabled ? 'disabled' : ''}></label>`;
      const famReady = S.familyOpen && familyOk();
      const famHelp = !S.familyOpen ? 'Add a family contact first' : famReady ? 'Only what the patient agreed to share' : 'Add the family member\'s name and mobile';
      $('#consentCard').innerHTML = `
        <div class="card-h"><span class="step-n ${agreed() ? 'done' : ''}">${agreed() ? I('check', 16) : 3}</span><h2>Consent</h2>
          <span class="aside">Read it aloud, then record the answer</span></div>
        <div class="card-b">
          ${c ? `<div class="script">
              <button class="play-btn" id="playConsent" aria-label="Play the consent line aloud">${I('play', 20)}</button>
              <p lang="${c.lang}">${esc(c.text)}</p>
              ${c.lang !== 'en' ? `<p class="en">${esc(c.english)}</p>` : ''}</div>`
            : '<p class="hint flush">Choose the patient\'s language to see the consent line.</p>'}
          <div class="switches">
            ${sw('reminders', 'Medicine reminder calls', 'Short check-in calls on dose days')}
            ${sw('refill_calls', 'Refill calls', 'A call before the medicine runs out')}
            ${sw('family_alerts', 'Alerts to family', famHelp, !famReady)}
          </div>
          ${S.consentVia === 'voice' ? `<p class="heard-consent">${I('mic', 16)} Vaido heard the patient say
            <q lang="${S.lang}">${esc(S.consentHeard)}</q> (${agreed() ? 'agreed' : 'did not agree'}). Kept with the consent record.</p>` : ''}
          <p class="hint">Recorded by ${esc(store.pharmacist_name)} at the counter${S.lang ? ', in ' + esc(LANG_NAMES[S.lang].english) : ''}.
            The patient can stop all calls by pressing 9 on any call.</p>
        </div>`;
      $('#consentCard').querySelectorAll('[data-p]').forEach(b => b.addEventListener('change', () => {
        S.purposes[b.dataset.p] = b.checked; S.consentVia = 'tap'; S.consentHeard = '';
        S.schedule = null; S.played = false; drawConsent(); drawSchedule(); drawEnrol();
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
        <div class="card-h"><span class="step-n ${S.played ? 'done' : ''}">${S.played ? I('check', 16) : 4}</span><h2>Play the schedule</h2>
          <span class="aside">The patient hears it before leaving</span></div>
        <div class="card-b">
          <button class="btn ${ready ? 'primary' : ''}" id="playSched" ${ready ? '' : 'disabled'}>${I('volume', 20)} Play schedule${S.lang ? ' in ' + esc(LANG_NAMES[S.lang].english) : ''}</button>
          ${ready ? '' : '<p class="hint">Needs at least one confirmed medicine and a language.</p>'}
          ${S.schedule ? `<ol class="sched" lang="${S.schedule.lang}">${S.schedule.lines.map(l => `<li>${esc(l)}</li>`).join('')}</ol>` : ''}
        </div>`;
      const b = $('#playSched');
      b.addEventListener('click', async () => {
        if (!S.schedule) {
          S.schedule = await api('/api/counter/schedule-text', { method: 'POST',
            body: { store_id: store.id, language: S.lang, medicines: confirmedRows().map(payloadRow), calls: callsAgreed() } });
          S.played = true;
          drawSchedule(); drawEnrol();
        }
        speakOut(S.schedule.text, $('#playSched'));
      });
    }

    // ---------------------------------------------------------------- 5. summary + enrol
    function payloadRow(r) {
      const { id, suggested, packEdited, fresh, fromQr, ...rest } = r;
      return { ...rest, pack_size: r.pack_size || autoPack(r) };
    }
    function missing() {
      const m = [];
      if (!S.rows.length) m.push('a medicine');
      else if (S.rows.some(r => !r.confirmed)) m.push('confirm every line');
      if (!S.name.trim()) m.push('patient name');
      if (!phoneOk(S.phone)) m.push('a valid mobile');
      if (!S.lang) m.push('language');
      if (!familyOk()) m.push('family name and mobile');
      return m;
    }
    // Phones: the summary sits far below the form, so a bar above the bottom menu always shows the next step.
    function drawDock(m, noCalls) {
      const dock = $('#ctDock');
      if (!dock) return;
      if (S.done) { dock.innerHTML = ''; dock.hidden = true; return; }
      dock.hidden = false;
      const where = m.length ? (/medicine|line/.test(m[0]) ? '#h1rx' : /family|name|mobile|language/.test(m[0]) ? '#patientCard' : '#sumCard') : null;
      dock.innerHTML = m.length
        ? `<span class="cd-need"><b>Still needed</b>${esc(m.join(', '))}</span><button class="btn secondary" type="button" id="dockGo">Show me</button>`
        : `<span class="cd-need"><b>Ready</b>${noCalls ? 'No call consent: Vaido will not call' : 'Calls will be scheduled'}</span>
           <button class="btn primary" type="button" id="dockEnrol" ${S.busy ? 'disabled' : ''}>${S.busy ? 'Enrolling…' : `${I('check', 18)} ${noCalls ? 'Enrol without calls' : 'Enrol patient'}`}</button>`;
      dock.querySelector('#dockGo')?.addEventListener('click', () => {
        const el = $(where);
        (el?.closest('section') || el)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
      dock.querySelector('#dockEnrol')?.addEventListener('click', enrol);
    }
    function drawEnrol() {
      const box = $('#enrolBox');
      if (!box) return;
      if (S.done) { drawDock([], false); return drawSuccess(); }
      const conf = confirmedRows().length;
      const nAgreed = Object.values(S.purposes).filter(Boolean).length;
      const items = [
        ['Medicines confirmed', S.rows.length && conf === S.rows.length, S.rows.length ? `${conf} of ${S.rows.length}` : ''],
        ['Patient name', !!S.name.trim(), S.name.trim()],
        ['Mobile', phoneOk(S.phone), phoneOk(S.phone) ? S.phone : ''],
        ['Language', !!S.lang, S.lang ? LANG_NAMES[S.lang].english : ''],
        ['Consent recorded', nAgreed > 0, nAgreed ? `${nAgreed} of 3` : 'no calls yet'],
        ['Food advice', S.diet.eat.length + S.diet.avoid.length > 0, S.diet.eat.length + S.diet.avoid.length ? `${S.diet.eat.length + S.diet.avoid.length} items` : 'optional'],
        ['Schedule played', S.played, 'optional'],
      ];
      const m = missing();
      const noCalls = !callsAgreed();
      box.innerHTML = `
        <ul class="checklist">${items.map(([label, ok, det]) => `
          <li class="${ok ? 'done' : ''}"><span class="tick">${I('check', 14)}</span>${label}<em>${esc(det || '')}</em></li>`).join('')}</ul>
        <button class="btn primary lg block" id="enrol" ${m.length || S.busy ? 'disabled' : ''}>
          ${S.busy ? 'Enrolling…' : noCalls ? 'Enrol without calls' : `${I('check', 20)} Enrol patient`}</button>
        <p class="sum-need">${m.length ? 'Still needed: ' + esc(m.join(', ')) : noCalls ? 'No call consent, so Vaido will not call.' : 'Ready. One tap enrols and schedules the calls.'}</p>`;
      box.querySelector('#enrol').addEventListener('click', enrol);
      drawDock(m, noCalls);
    }
    function drawSuccess() {
      const d = S.done;
      const fmt = s => new Date(s).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
      $('#sumCard').innerHTML = `<div class="success" role="status">
        <div class="big-check">${I('check', 36)}</div>
        <h3>${esc(S.name)} is enrolled</h3>
        <p class="secs">in <b>${Math.round(d.enrol_seconds)} s</b> at the counter</p>
        <ul>
          <li><span class="ic-c">${I('phone', 18)}</span><span>${d.welcome_at ? `<b>Welcome call</b>${esc(fmt(d.welcome_at))}` : '<b>No calls</b>The patient did not agree to calls'}</span></li>
          ${d.dose_checks ? `<li><span class="ic-c">${I('bell', 18)}</span><span><b>${d.dose_checks} dose-check calls</b>First ${esc(fmt(d.first_dose_check))}</span></li>` : ''}
          ${d.courses ? `<li><span class="ic-c">${I('pill', 18)}</span><span><b>${d.courses} course${d.courses > 1 ? 's' : ''} tracked</b>Daily calls, last two days reminded</span></li>` : ''}
          ${(d.refills || []).length ? `<li><span class="ic-c">${I('calendar', 18)}</span><span><b>${d.first_refill_call ? 'Refill call' : 'Refill tracked'}</b>${d.first_refill_call ? esc(fmt(d.first_refill_call)) + ', 3 days before it runs out' : 'Runs out ' + esc(new Date(d.refills[0].run_out + 'T12:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }))}</span></li>` : ''}
        </ul>
        <button class="btn primary lg block" id="nextPatient">${I('plus', 20)} Next patient</button>
        ${d.welcome_at ? `<button class="btn quiet block gap-top-sm" id="openPhone">${I('phone', 18)} Open ${esc(S.name.trim().split(' ')[0])}'s phone</button>` : ''}
      </div>`;
      $('#nextPatient').addEventListener('click', () => App.render(App.state.screen));
      const op = $('#openPhone');
      if (op) op.addEventListener('click', () => {
        try { localStorage.setItem('vaido.patient', String(S.pid)); } catch (e) { /* private mode */ }
        location.hash = '#vphone';
      });
      if (window.innerWidth <= 1040) $('#sumCard').scrollIntoView({ behavior: 'smooth', block: 'center' });   // phones: show it worked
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
        if (S.diet.eat.length || S.diet.avoid.length || S.diet.note.trim()) {
          await api(`/api/prescriptions/${rx.id}/diet`, { method: 'POST', body: { ...S.diet, note: S.diet.note.trim() } });
        }
        await api('/api/consents', { method: 'POST', body: {
          patient_id: p.id, purposes: S.purposes, method: 'verbal_at_counter',
          recorded_by: store.pharmacist_name, language: S.lang,
          via: S.consentVia === 'voice' ? 'voice' : 'tap', heard: S.consentVia === 'voice' ? S.consentHeard : '' } });
        S.done = await api('/api/enrol', { method: 'POST',
          body: { patient_id: p.id, prescription_id: rx.id, enrol_seconds: seconds } });
        S.pid = p.id;
        clearInterval(S.timer);
        App.chime();
        loadRecent();
      } catch (e) {
        const why = { bad_phone: 'The mobile number looks wrong. Check it and try again.',
          row_not_confirmed: 'Confirm every medicine line, then enrol.',
          row_incomplete: 'A medicine line is incomplete. Open it and fill the missing part.',
          consent_required: 'Record consent first.' }[e.message] || e.message;
        toast(why, 5000);
      } finally {
        S.busy = false;
        drawEnrol();
      }
    }


    // ---------------------------------------------------------------- 0. hands-free (Phase 9)
    // One loop: listen -> /api/counter/voice -> fill drafts / run a command -> say the read-back -> listen again.
    // Vaido never listens while it speaks (each turn awaits the last), and nothing is confirmed without "confirm".
    const V = { on: false, busy: false, expect: 'any', undo: [],
      ears: !VAIDO_MIC ? 'flow' : (() => { try { return localStorage.getItem('vaido.ears') || 'vaido'; } catch (e) { return 'vaido'; } })() };
    const wait = ms => new Promise(r => setTimeout(r, ms));
    const vbText = $('#vbText');
    const WHO = { you: 'Pharmacist', vaido: 'Vaido', patient: 'Patient', 'vaido-patient': 'Vaido to the patient' };
    function logLine(who, text, lang) {
      const log = $('#vbLog');
      if (!log) return;
      const li = document.createElement('li');
      li.className = 'vb-' + who;
      li.innerHTML = `<b>${WHO[who]}</b><span ${lang ? `lang="${lang}"` : ''}>${esc(text)}</span>`;
      log.appendChild(li);
      while (log.children.length > 6) log.firstElementChild.remove();
    }
    function drawVoice(state, hint) {
      const mic = $('#vbMic');
      if (!mic || V.dead) return;   // a new patient has replaced this screen
      const flow = V.ears === 'flow';
      mic.classList.toggle('on', V.on);
      mic.classList.toggle('flow', flow);
      mic.setAttribute('aria-pressed', String(V.on));
      mic.setAttribute('aria-label', flow ? 'Dictate with Wispr Flow' : V.on ? 'Stop hands-free listening' : 'Start hands-free listening');
      $('#vbState').textContent = state || (flow ? 'Wispr Flow is listening for you' : V.on ? 'Listening' : 'Hands-free counter');
      $('#vbHint').textContent = hint ?? (flow ? 'Click into the bar, hold your Wispr Flow key and speak. Vaido acts when you pause.'
        : V.on ? 'Just talk. Say "stop listening" to pause.' : 'Tap the mic once, then just talk.');
      root.querySelectorAll('[data-ears]').forEach(b => {
        b.classList.toggle('on', b.dataset.ears === V.ears); b.setAttribute('aria-pressed', String(b.dataset.ears === V.ears));
      });
    }
    async function say(text) {
      logLine('vaido', text);
      await Voice.speak(text, 'en-IN');
    }
    async function sayToPatient(text) {
      logLine('vaido-patient', text, S.lang);
      await Voice.speak(text, App.langCode(S.lang));
    }

    async function handsFreeLoop() {
      while (V.on && !V.dead && App.alive(epoch)) {
        if (V.busy) { await wait(150); continue; }
        drawVoice(V.expect === 'consent' ? 'Listening to the patient' : 'Listening');
        const text = await Voice.listen('en-IN', { mode: 'codemix', autoLang: true });
        if (!V.on || V.dead || !App.alive(epoch)) break;
        if (text && !V.busy) await handle(text);
      }
      if (App.alive(epoch)) drawVoice();
    }
    function startHandsFree() {
      if (!Voice.canListen()) { toast('This browser cannot use the microphone. Use Wispr Flow or type in the bar.'); return; }
      Voice.unlock();
      V.on = true;
      try { sessionStorage.setItem('vaido.handsfree', '1'); } catch (e) { /* ok */ }
      drawVoice();
      handsFreeLoop();
    }
    function stopHandsFree() {
      V.on = false;
      try { sessionStorage.removeItem('vaido.handsfree'); } catch (e) { /* ok */ }
      Voice.stop();
      drawVoice();
    }
    $('#vbMic').addEventListener('click', () => {
      if (V.ears === 'flow') { Voice.unlock(); vbText.focus(); drawVoice(); return; }
      V.on ? stopHandsFree() : startHandsFree();
    });
    root.querySelectorAll('[data-ears]').forEach(b => b.addEventListener('click', () => {
      if (V.on) stopHandsFree();
      V.ears = b.dataset.ears;
      try { localStorage.setItem('vaido.ears', V.ears); } catch (e) { /* ok */ }
      drawVoice();
      if (V.ears === 'flow') vbText.focus();
    }));

    // Wispr Flow (or any dictation keyboard) types the whole sentence at once: act when it pauses.
    // Typing letter by letter waits for Enter instead.
    let idle = null, dictated = false;
    vbText.addEventListener('input', e => {
      if ((e.data && e.data.length >= 4) || ['insertFromPaste', 'insertReplacementText', 'insertFromDrop'].includes(e.inputType)) dictated = true;
      clearTimeout(idle);
      if (dictated) idle = setTimeout(submitBar, 800);
    });
    $('#vbForm').addEventListener('submit', e => { e.preventDefault(); submitBar(); });
    async function submitBar() {
      clearTimeout(idle); dictated = false;
      const text = vbText.value.trim();
      if (!text || V.busy) return;
      vbText.value = '';
      if (V.on) Voice.stop();          // the bar wins over a half-heard mic turn
      await handle(text);
    }

    async function handle(text) {
      V.busy = true;
      startTimer();
      try {
        logLine(V.expect === 'consent' ? 'patient' : 'you', text, V.expect === 'consent' ? S.lang : null);
        drawVoice('Understanding…', '');
        const r = await api('/api/counter/voice', { method: 'POST', body: { text, expect: V.expect } });
        if (!App.alive(epoch)) return;
        if (r.kind === 'consent') { await consentAnswer(r.answer, text); return; }
        if (r.kind === 'command') { await command(r.command); return; }
        if (r.kind === 'unknown') { await say('I did not catch a medicine, a patient detail or a command. Please say it again.'); return; }
        const added = applyHeard(r);
        await readBack(added, r);
      } catch (e) {
        toast('Vaido could not understand that: ' + e.message);
      } finally {
        V.busy = false;
        if (App.alive(epoch)) drawVoice();
      }
    }

    function addRows(rows) {
      const added = rows.map(x => {
        const r = blankRow({ ...x, suggested: x.suggested_from ? (x.is_antibiotic ? 'antibiotic' : x.is_chronic ? 'chronic' : null) : null,
          packEdited: !!x.pack_size });
        if (!r.strength) applySuggestion(r);
        return r;
      });
      S.rows.push(...added);
      S.schedule = null;
      drawRows(); drawSchedule();
      return added;
    }
    function setLang(lang) {
      if (!lang || S.lang === lang) return;
      S.lang = lang; S.schedule = null; S.played = false;
      drawPatient(); loadConsent(); drawSchedule();
    }
    // "undo" puts back the form as it was before the last thing Vaido changed by voice
    const KEEP = ['rows', 'name', 'phone', 'lang', 'smartphone', 'age', 'family', 'familyOpen', 'purposes', 'doctor'];
    function snap() {
      V.undo.push(JSON.stringify(Object.fromEntries(KEEP.map(k => [k, S[k]]))));
      if (V.undo.length > 10) V.undo.shift();
    }
    function restore() {
      const was = V.undo.pop();
      if (!was) return false;
      const langBefore = S.lang;
      Object.assign(S, JSON.parse(was));
      S.schedule = null; S.played = false; S.consentVia = null; S.consentHeard = '';
      $('#doctor').value = S.doctor || '';
      drawRows(); drawPatient();
      if (S.lang && S.lang !== langBefore) loadConsent(); else drawConsent();
      drawSchedule(); drawEnrol();
      return true;
    }
    function applyHeard(r) {
      snap();
      const added = r.rows ? addRows(r.rows) : [];
      if (r.patient) {
        const p = r.patient;
        if (p.name) S.name = p.name;
        if (p.phone) S.phone = p.phone;
        if (p.has_smartphone !== undefined) S.smartphone = p.has_smartphone;
        if (p.age_band) S.age = p.age_band;
        drawPatient();
        setLang(p.language);
      }
      if (r.family) {
        const f = r.family;
        S.familyOpen = true;
        S.family = { name: f.name || '', relation: f.relation || '', phone: f.phone || '', language: f.language || S.lang || 'en' };
        drawPatient(); drawConsent();
      }
      if (r.doctor) { S.doctor = r.doctor; $('#doctor').value = r.doctor; }
      drawEnrol();
      return added;
    }
    const draftOf = r => ({ name: r.name, strength: r.strength, morning: r.morning, afternoon: r.afternoon, night: r.night,
      food_timing: r.food_timing, duration_days: r.duration_days, is_antibiotic: r.is_antibiotic, is_chronic: r.is_chronic,
      pack_size: r.packEdited ? r.pack_size : null });
    async function readBack(added, r = {}) {
      const body = {};
      if (added.length) { body.rows = added.map(draftOf); body.first = S.rows.indexOf(added[0]) + 1; }
      if (r.patient) body.patient = { name: S.name, phone: S.phone, language: S.lang };
      if (r.family) body.family = S.family;
      if (!body.rows && !body.patient && !body.family) {
        if (r.doctor) await say(`Doctor: ${r.doctor}.`);
        return;
      }
      const rb = await api('/api/counter/readback', { method: 'POST', body });
      const next = body.rows ? '' : patientDone() && confirmedRows().length ? ' Say tell the patient.' : '';
      await say(rb.text + next);
    }
    async function readBackAll() {
      if (!S.rows.length && !S.name) { await say('Nothing yet. Say the first medicine.'); return; }
      const rb = await api('/api/counter/readback', { method: 'POST', body: {
        rows: S.rows.map(draftOf), patient: S.name || S.phone ? { name: S.name, phone: S.phone, language: S.lang } : null,
        family: S.familyOpen ? S.family : null } });
      await say(rb.text);
    }

    async function command(c) {
      switch (c.name) {
        case 'confirm': {
          const pending = S.rows.filter(r => !r.confirmed);
          if (!pending.length) { await say(S.rows.length ? 'Every line is already confirmed.' : 'There is nothing to confirm yet.'); return; }
          const ready = pending.filter(r => !rowProblems(r).length);
          if (ready.length) snap();
          ready.forEach(r => { if (!r.pack_size) r.pack_size = autoPack(r); r.confirmed = true; });
          S.schedule = null; drawRows(); drawSchedule();
          const bad = pending.find(r => rowProblems(r).length);
          if (bad) {
            await say(`${ready.length ? 'Confirmed the complete lines. ' : ''}Line ${S.rows.indexOf(bad) + 1} still needs ${rowProblems(bad).join(' and ')}.`);
            return;
          }
          await say(`Confirmed ${ready.length} line${ready.length > 1 ? 's' : ''}. ` +
            (patientDone() ? 'Say tell the patient.' : 'Now the patient: name, mobile and language.'));
          return;
        }
        case 'readback': await readBackAll(); return;
        case 'remove': {
          let i = c.line === -1 ? S.rows.length - 1 : c.line ? c.line - 1 : -1;
          if (c.medicine) {
            const want = lookup(c.medicine);
            i = S.rows.findIndex(r => r.name.toLowerCase().startsWith(c.medicine) || (want && lookup(r.name) === want));
          }
          const r = S.rows[i];
          if (!r) { await say('I could not find that line.'); return; }
          snap();
          S.rows.splice(i, 1); S.schedule = null; drawRows(); drawSchedule(); drawEnrol();
          await say(`Removed line ${i + 1}, ${r.name}.`);
          return;
        }
        case 'undo': await say(restore() ? 'Undone.' : 'Nothing to undo.'); return;
        case 'tell_patient': setLang(c.language); await tellPatient(); return;
        case 'enrol': await voiceEnrol(); return;
        case 'next_patient':
          await say('Next patient.');
          nextPatient();
          return;
        case 'stop_listening': stopHandsFree(); await say('Hands-free is paused.'); return;
        default: await say('Sorry, I cannot do that yet.');
      }
    }

    // "Tell the patient": consent in her language, her answer by voice, then her schedule. All from templates.
    async function tellPatient() {
      if (!S.lang) { await say('Which language does the patient speak? Say Telugu, Kannada, Hindi or English.'); return; }
      if (!confirmedRows().length) { await say('Confirm the medicines first. Say confirm.'); return; }
      if (!S.consentText || S.consentText.lang !== S.lang) await loadConsent();
      if (S.consentVia !== 'voice' && !agreed()) {
        drawVoice('Asking the patient', `In ${LANG_NAMES[S.lang].english}`);
        await sayToPatient(S.consentText.text);
        const ans = await patientAnswer();
        if (!App.alive(epoch)) return;
        if (!ans) { await say('I did not hear the patient\'s answer. Ask again, or switch consent on by tap.'); return; }
        await consentAnswer(ans.answer, ans.heard, { thenSchedule: false });
        if (ans.answer !== 'yes') return;
      }
      await playScheduleVoice();
      await say(`Schedule played in ${LANG_NAMES[S.lang].english}. Say enrol.`);
    }
    // The patient answers into Vaido's mic in her language (a scripted answer in the Demo script).
    async function patientAnswer() {
      V.expect = 'consent';
      try {
        for (let tries = 0; tries < 2 && App.alive(epoch); tries++) {
          drawVoice('Listening to the patient', `${LANG_NAMES[S.lang].english}: yes or no`);
          let heard = window.CounterDemo && window.CounterDemo.answer;
          if (heard) { window.CounterDemo.answer = null; await wait(900); }
          else heard = await Voice.listen(App.langCode(S.lang), { mode: 'transcribe' });
          if (!heard) continue;
          logLine('patient', heard, S.lang);
          const r = await api('/api/counter/voice', { method: 'POST', body: { text: heard, expect: 'consent' } });
          if (r.answer) return { answer: r.answer, heard };
        }
        return null;
      } finally { V.expect = 'any'; }
    }
    async function consentAnswer(answer, heard, { thenSchedule = true } = {}) {
      V.expect = 'any';
      if (!answer) { await say('Was that a yes or a no? Ask the patient again.'); return; }
      const yes = answer === 'yes';
      S.purposes = { reminders: yes, refill_calls: yes, family_alerts: yes && S.familyOpen && familyOk() };
      S.consentVia = 'voice'; S.consentHeard = heard;
      S.schedule = null; S.played = false;
      drawConsent(); drawSchedule(); drawEnrol();
      if (!yes) { await say('The patient did not agree, so Vaido will not call. Say enrol to save without calls, or next patient.'); return; }
      await say('Consent recorded.');
      if (thenSchedule) { await playScheduleVoice(); await say('Say enrol.'); }
    }
    async function playScheduleVoice() {
      S.schedule = await api('/api/counter/schedule-text', { method: 'POST',
        body: { store_id: store.id, language: S.lang, medicines: confirmedRows().map(payloadRow), calls: callsAgreed() } });
      S.played = true;
      drawSchedule(); drawEnrol();
      drawVoice('Telling the patient', `In ${LANG_NAMES[S.lang].english}`);
      await sayToPatient(S.schedule.text);
    }
    // A fresh counter in the same place (also inside the Demo screen); hands-free carries on if it was on.
    function nextPatient() {
      V.on = false; V.dead = true;
      Voice.stop();
      App.screens.counter.render(root, epoch);
    }
    async function voiceEnrol() {
      const m = missing();
      if (m.length) { await say('Still needed: ' + m.join(', ') + '.'); return; }
      await enrol();
      if (!S.done) return;
      // Fixed wording (no clock time) so the demo's audio can be cached ahead: backend/cache_demo_audio.py
      const first = S.name.trim().split(' ')[0];
      await say(`${first} is enrolled. ${S.done.welcome_at ? 'The welcome call is booked' : 'Vaido will not call'}. Say next patient.`);
    }

    drawVoice();
    try { if (sessionStorage.getItem('vaido.handsfree') === '1' && V.ears === 'vaido') startHandsFree(); } catch (e) { /* ok */ }

    // ---------------------------------------------------------------- Demo script hooks
    // The Demo script fills the form exactly as a pharmacist would type it, then presses the same buttons.
    window.CounterDemo = {
      epoch,
      // Filled step by step at a pharmacist's pace, so the enrolment timer shows a real counter time.
      async fill(p, rx) {
        const wait = ms => new Promise(r => setTimeout(r, ms));
        const alive = () => App.alive(epoch);
        if (!S.t0) startTimer();
        for (const m of rx) {
          if (!alive()) return;
          const r = blankRow({ ...m, confirmed: false });
          applySuggestion(r);
          S.rows.push(r); drawRows();
          await wait(1600);
          r.confirmed = true; r.fresh = false; drawRows();
          await wait(900);
        }
        S.name = p.name; drawPatient(); drawPatientStep(); await wait(1400);
        S.phone = p.phone; drawPatient(); drawPatientStep(); await wait(1400);
        S.lang = p.language; S.smartphone = false; S.age = p.age_band; drawPatient(); loadConsent(); drawSchedule();
        await wait(1500);
        if (p.family) { S.familyOpen = true; S.family = { ...p.family }; drawPatient(); await wait(1800); }
        if (!alive()) return;
        S.purposes = { reminders: true, refill_calls: true, family_alerts: !!p.family };
        drawConsent(); drawSchedule(); drawEnrol();
        await wait(1500);
      },
      play: () => { const b = $('#playSched'); if (b && !b.disabled) b.click(); },
      state: () => ({ rows: S.rows.length, confirmed: confirmedRows().length, lang: S.lang, done: !!S.done }),
      // Hands-free: the sentence appears in the voice bar as Wispr Flow would type it, then Vaido handles it.
      // answer: what the patient says when Vaido asks for consent (e.g. 'అవును').
      async voice(text, { answer } = {}) {
        if (!App.alive(epoch)) return;
        if (answer) window.CounterDemo.answer = answer;
        const words = text.split(' ');
        for (let i = 1; i <= words.length; i += 3) { vbText.value = words.slice(0, i + 2).join(' '); await wait(90); }
        await wait(500);
        vbText.value = '';
        await handle(text);
      },
      enrol: async () => { await enrol(); return S.done ? { ...S.done, patient_id: S.pid } : null; },
    };

    // ---------------------------------------------------------------- recent enrolments
    const PURPOSE = { reminders: 'Reminders', refill_calls: 'Refills', family_alerts: 'Family' };
    async function loadRecent() {
      const { patients } = await api(`/api/patients?store_id=${store.id}`);
      if (!App.alive(epoch)) return;
      $('#recent').innerHTML = patients.length ? `<div class="card table-card"><table class="table">
        <thead><tr><th>Patient</th><th>Language</th><th>Mobile</th><th class="num">Medicines</th><th>Consent</th><th class="num">Enrol time</th></tr></thead>
        <tbody>${patients.slice(0, 12).map(x => {
          const on = x.consent ? Object.entries(x.consent).filter(([, v]) => v).map(([k]) => k) : null;
          return `<tr class="row-link" data-care="${x.id}" tabindex="0" title="Open in Vaido Care">
          <td><span class="who"><span class="av">${esc((x.name || '?')[0].toUpperCase())}</span>${esc(x.name)}${x.family_count ? ' <span class="badge accent">Family plan</span>' : ''}</span></td>
          <td>${esc((LANG_NAMES[x.language] || {}).english || x.language)}</td>
          <td>${esc(x.phone)}</td><td class="num">${x.medicine_count}</td>
          <td><span class="chips tight">${on === null ? '<span class="badge danger">Withdrawn</span>'
            : on.length ? on.map(k => `<span class="badge brand">${PURPOSE[k] || esc(k)}</span>`).join('') : '<span class="badge neutral">No calls</span>'}${
            on && on.length ? (x.agreed_on_call ? '<span class="badge accent">Agreed on call</span>' : '<span class="badge neutral">Waiting for call</span>') : ''}</span></td>
          <td class="num">${x.enrol_seconds != null ? `<b>${Math.round(x.enrol_seconds)} s</b>` : '–'}</td></tr>`;
        }).join('')}</tbody></table></div>`
        : `<div class="card empty">${I('users', 28)}<b>Nobody enrolled at ${esc(store.town)} yet</b>The first patient you enrol appears here.</div>`;
      $('#recent').querySelectorAll('[data-care]').forEach(tr => tr.addEventListener('click', () => {
        sessionStorage.setItem('vaido.care', tr.dataset.care); App.go('care');
      }));
    }

    drawTimer(); drawRows(); drawPatient(); drawConsent(); drawSchedule(); loadRecent();
  },
});
