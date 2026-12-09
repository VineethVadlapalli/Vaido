/* Family screen.
   Phase 5 (Vaido): pick an enrolled patient who has a family contact. The family member sees only what the patient
   agreed to share: medicine this week, refill status, open alerts by reason (never what the patient said), and the
   messages Vaido sent them. Their basic phone (simulated) rings for family alerts, in their language.
   The Round 2 caregiver view (Amma) stays available from the same picker. */
App.register('family', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api } = App;
    const I = Icon.svg;
    const LANGS = [['te', 'తెలుగు'], ['kn', 'ಕನ್ನಡ'], ['hi', 'हिन्दी'], ['en', 'English']];
    await Staff.pharmacy();
    const { patients } = await api(`/api/family/patients?store_id=${Staff.storeId()}`);
    if (!App.alive(epoch)) return;
    let saved = localStorage.getItem('vaido.family') || '';
    if (saved !== 'r2' && !patients.some(p => String(p.id) === saved)) saved = patients.length ? String(patients[0].id) : 'r2';
    const SHARE = { shared: 'Sharing on', not_agreed: 'Not agreed', no_contact: 'No contact', withdrawn: 'Withdrawn' };
    root.innerHTML = `
      <div class="fam-bar">
        <label class="v-field">Whose family<select id="famPick" aria-label="Whose family">
          ${patients.map(p => `<option value="${p.id}" ${String(p.id) === saved ? 'selected' : ''}>${esc(p.name)}: ${esc(p.family_name)}${p.relation ? ' (' + esc(p.relation) + ')' : ''}, ${esc(SHARE[p.sharing] || p.sharing)}</option>`).join('')}
          <option value="r2" ${saved === 'r2' ? 'selected' : ''}>Round 2 demo: Amma's caregiver view</option>
        </select></label>
        ${patients.length ? '' : `<span class="hint">${I('users', 16)} Enrol a patient with a family contact at the Counter to see Vaido family alerts here.</span>`}
      </div>
      <div id="famBody"></div>`;
    root.querySelector('#famPick').addEventListener('change', e => {
      try { localStorage.setItem('vaido.family', e.target.value); } catch (x) { /* ok */ }
      App.render('family');
    });
    const host = root.querySelector('#famBody');
    if (saved === 'r2') return Round2Family.render(host, epoch);

    const pid = +saved;
    let lang = localStorage.getItem('vaido.family.lang') || null;
    const fmt = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const day = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-IN', { weekday: 'short' });
    const DAY = { taken: ['ok', 'check'], missed: ['miss', 'x'], problem: ['prob', 'alert'], none: ['unk', ''] };
    const REFILL = { ok: 'ok', due: 'accent', requested: 'brand', ready: 'ok', overdue: 'danger' };
    const CALL = { ringing: 'Ringing now', answered: 'On the phone', completed: 'Call answered', no_answer: 'Call not answered',
      scheduled: 'Calling', skipped: 'Call skipped', 'notice only': 'Notice only (one call per 12 hours)' };

    let phoneMounted = false;
    async function draw() {
      const v = await api(`/api/family/patients/${pid}${lang ? `?lang=${lang}` : ''}`);
      if (!App.alive(epoch)) return;
      const L = v.labels, l = v.lang;
      const en = (t, e) => (l !== 'en' && e ? `<small class="en">${esc(e)}</small>` : '');
      const head = `
        <div class="page-head">
          <div><h1 lang="${l}">${esc(L.title)} <span class="badge accent">Family plan</span></h1>
            <p><b>${esc(v.contact.name)}</b>${v.contact.relation ? ` (${esc(v.contact.relation)})` : ''}, ${esc(v.contact.phone)}.
              <span lang="${l}">${esc(v.sharing === 'shared' ? L.shared_note : L.not_shared)}</span></p></div>
          <div class="seg-mini fam-lang" role="group" aria-label="Language">${LANGS.map(([id, label]) =>
            `<button type="button" lang="${id}" data-lang="${id}" class="${id === l ? 'on' : ''}">${label}</button>`).join('')}</div>
        </div>`;
      const body = v.sharing !== 'shared'
        ? `<div class="card empty">${I('shield', 28)}<b lang="${l}">${esc(L.not_shared)}</b>
             ${v.sharing === 'withdrawn' ? 'Consent was withdrawn.' : 'Turn on "Alerts to family" at the Counter, only if the patient agrees.'}</div>`
        : `<div class="fam-grid">
            <div class="fam-main">
              <section class="card"><div class="card-h"><span class="ri-sm">${I('bell', 18)}</span><h2 lang="${l}">${esc(L.notices)}</h2></div>
                <div class="card-b">${v.notices.length ? v.notices.map(n => `
                  <div class="fn ${n.reason}">
                    <span class="al-ic ${n.reason === 'refill_not_collected' ? 'accent' : 'danger'}">${I(n.reason === 'refill_not_collected' ? 'pill' : 'phone', 18)}</span>
                    <div><p lang="${l}">${esc(n.text)}</p>${en(n.text, n.english)}
                      <time>${esc(fmt(n.created_at))} · ${esc(CALL[n.call] || n.call)}</time></div>
                  </div>`).join('') : `<p class="hint flush" lang="${l}">${esc(L.none)}</p>`}</div></section>
              <section class="card"><div class="card-h"><span class="ri-sm">${I('calendar', 18)}</span><h2 lang="${l}">${esc(L.week)}</h2></div>
                <div class="card-b"><ol class="cd-days fam-week">${v.week.map(d => {
                  const [cls, ic] = DAY[d.state] || DAY.none;
                  return `<li class="${cls} ${d.today ? 'today' : ''}" title="${esc(d.label)}"><span>${ic ? I(ic, 14) : ''}</span>
                    <small>${esc(day(d.date))}</small><em lang="${l}">${esc(d.label)}</em></li>`;
                }).join('')}</ol></div></section>
            </div>
            <aside class="fam-side">
              <section class="card"><div class="card-h"><span class="ri-sm">${I('alert', 18)}</span><h2 lang="${l}">${esc(L.alerts)}</h2></div>
                <div class="card-b">${v.alerts.length ? v.alerts.map(a => `
                  <div class="fa"><span class="badge danger" lang="${l}">${esc(a.text)}</span>
                    <p lang="${l}">${esc(a.note)}</p><time>${esc(fmt(a.created_at))}</time></div>`).join('')
                  : `<p class="hint flush" lang="${l}">${I('check', 16)} ${esc(L.none)}</p>`}</div></section>
              <section class="card"><div class="card-h"><span class="ri-sm">${I('pill', 18)}</span><h2 lang="${l}">${esc(L.refills)}</h2></div>
                <div class="card-b">${v.refills.length ? v.refills.map(r => `
                  <div class="fr"><b>${esc(r.medicine)}</b><span class="badge ${REFILL[r.state] || 'neutral'}" lang="${l}">${esc(r.text)}</span></div>`).join('')
                  : `<p class="hint flush" lang="${l}">${esc(L.none)}</p>`}</div></section>
            </aside>
          </div>`;
      host.querySelector('#famView').innerHTML = head + body;
      host.querySelectorAll('[data-lang]').forEach(b => b.addEventListener('click', () => {
        lang = b.dataset.lang;
        try { localStorage.setItem('vaido.family.lang', lang); } catch (x) { /* ok */ }
        draw();
      }));
      if (!phoneMounted) {
        phoneMounted = true;
        VCall.mount(host.querySelector('#famPhone'), epoch, { family: pid });
      }
    }
    host.innerHTML = `<div id="famView"><div class="loading"><span class="spinner"></span></div></div>
      <h2 class="sec-h">${I('phone', 20)} Family member's phone <span class="badge neutral">Simulated</span></h2>
      <p class="hint">A basic phone. It rings only when Vaido raises a family alert, in the family member's language.</p>
      <div id="famPhone"></div>`;
    await draw();
    const timer = setInterval(() => (App.alive(epoch) ? draw().catch(() => {}) : clearInterval(timer)), 4000);
    window.addEventListener('vaido:clock', () => App.alive(epoch) && draw().catch(() => {}));
  },
});

/* Round 2 caregiver view (single demo patient, Amma). Kept as it was; shown from the picker. */
const Round2Family = {
  async render(root, epoch) {
    const { t, esc } = App;
    const I = Icon.svg;
    if (!App.state.S) await App.setLang(App.state.lang || 'en');
    const lang = App.state.lang || 'en';
    const code = App.langCode(lang);
    const LANGS = [['te', 'తెలుగు'], ['kn', 'ಕನ್ನಡ'], ['hi', 'हिन्दी'], ['en', 'English']];
    const fmtTime = iso => {
      try {
        const d = new Date(iso);
        const time = d.toLocaleTimeString(code, { hour: 'numeric', minute: '2-digit' });
        const sameDay = d.toDateString() === new Date().toDateString();
        return (sameDay ? t('today') : d.toLocaleDateString(code, { weekday: 'short', day: 'numeric' })) + ', ' + time;
      } catch (e) { return iso; }
    };
    const slotIcon = slot => { const h = parseInt(slot, 10); return I(h < 12 ? 'sun' : h < 17 ? 'sunset' : 'moon', 18); };
    // Status is always icon + word, never colour alone.
    const status = s => (s === 'taken' ? `<span class="badge ok">${I('check', 14)} ${esc(t('taken'))}</span>`
      : s === 'missed' ? `<span class="badge danger">${I('alert', 14)} ${esc(t('missed'))}</span>`
      : `<span class="badge neutral">${I('clock', 14)} ${esc(t('pending'))}</span>`);
    const name = App.state.config.patient.name[lang] || 'Amma';

    root.innerHTML = `
      <div class="page-head">
        <div><h1 lang="${lang}">${esc(t('family_title').replace('{patient}', name))}</h1>
          <p>Only what ${esc(name)} agreed to share with family. Updates by itself every few seconds.</p></div>
        <div class="seg-mini fam-lang" role="group" aria-label="Language">${LANGS.map(([id, label]) =>
          `<button type="button" lang="${id}" data-lang="${id}" class="${id === lang ? 'on' : ''}">${label}</button>`).join('')}</div>
      </div>
      <div class="fam-grid">
        <div class="fam-main">
          <section class="card"><div class="card-h"><span class="ri-sm">${I('pill', 18)}</span><h2 lang="${lang}">${esc(t('today_doses'))}</h2>
            <span class="aside" id="famUpdated"></span></div><div class="card-b" id="famDoses"><div class="loading"><span class="spinner"></span></div></div></section>
          <section class="card"><div class="card-h"><span class="ri-sm">${I('calendar', 18)}</span><h2 lang="${lang}">${esc(t('this_week'))}</h2></div>
            <div class="card-b" id="famWeek"></div></section>
        </div>
        <aside class="fam-side">
          <section class="card"><div class="card-h"><span class="ri-sm">${I('bell', 18)}</span><h2 lang="${lang}">${esc(t('alerts'))}</h2></div>
            <div class="card-b thread" id="famAlerts"></div></section>
          <section class="card"><div class="card-b fam-actions">
            <button class="btn secondary block" id="phone">${I('phone', 18)} <span lang="${lang}">${esc(t('basic_phone'))}</span></button>
            <p class="hint" lang="${lang}">${esc(t('basic_phone_note'))}</p>
            <button class="btn quiet block" id="pharm">${I('mic', 18)} Pharmacist voice entry</button>
            <button class="btn quiet block" id="reset">${I('refresh', 18)} <span lang="${lang}">${esc(t('reset_demo'))}</span></button>
          </div></section>
        </aside>
      </div>`;

    async function draw() {
      const f = await App.api(`/api/family?lang=${lang}`);
      if (!App.alive(epoch)) return;
      const slots = [...new Set(f.doses.map(d => d.slot))];
      root.querySelector('#famDoses').innerHTML = slots.map(s => `
        <div class="fam-slot">
          <div class="fam-slot-h">${slotIcon(s)}<span lang="${lang}">${esc(f.doses.find(d => d.slot === s).time_label)}</span></div>
          ${f.doses.filter(d => d.slot === s).map(d => `
            <div class="fam-row"><span class="pill-box sm" aria-hidden="true">${App.pill(d.pill)}</span>
              <span class="fam-name" lang="${lang}">${esc(d.label)}</span>${status(d.status)}</div>`).join('')}
        </div>`).join('');
      root.querySelector('#famAlerts').innerHTML = f.alerts.length
        ? f.alerts.map(a => `
            <div class="tmsg ${a.kind === 'repeat_miss' ? 'warn' : 'bad'}">
              <p lang="${lang}">${esc(a.text)}</p><time>${esc(fmtTime(a.created_at))}</time></div>`).join('')
        : `<div class="tmsg good"><p lang="${lang}">${I('check', 16)} ${esc(t('no_alerts'))}</p></div>`;
      const days = f.week.days;
      root.querySelector('#famWeek').innerHTML = `
        <div class="wk">${days.map(d => `<span class="wk-d ${d.status}" title="${esc(d.status)}">${
          d.status === 'all' ? I('check', 16) : d.status === 'missed' ? I('x', 16) : ''}</span>`).join('')}</div>
        <p class="hint" lang="${lang}">${esc(f.week.text)}</p>`;
      root.querySelector('#famUpdated').textContent = `${t('updated')} ${new Date().toLocaleTimeString(code, { hour: 'numeric', minute: '2-digit', second: '2-digit' })}`;
    }

    root.querySelectorAll('[data-lang]').forEach(b => b.addEventListener('click', async () => {
      await App.setLang(b.dataset.lang);
      App.render('family');  // stays on the Round 2 view: the picker remembers it
    }));
    root.querySelector('#phone').addEventListener('click', () => App.go('phone'));
    root.querySelector('#pharm').addEventListener('click', () => App.go('pharmacist'));
    root.querySelector('#reset').addEventListener('click', async () => {
      await App.api('/api/demo/reset', { method: 'POST' });
      App.toast(t('reset_demo'));
      draw();
    });
    await draw();
    const timer = setInterval(() => (App.alive(epoch) ? draw().catch(() => {}) : clearInterval(timer)), 8000);
  },
};
