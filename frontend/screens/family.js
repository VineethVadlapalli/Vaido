/* Family view (caregiver): only what the patient agreed to share. Alerts, today's doses by time of day, the week.
   Same shell and design as the pharmacy screens. Patient-facing text comes from i18n in the chosen language.
   Refreshes every 8 s, so a check-in on Amma's phone shows up here during a demo. */
App.register('family', {
  staff: true,
  wide: true,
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
      App.render('family');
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
});
