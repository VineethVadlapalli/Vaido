/* Family panel (caregiver view): alerts like a WhatsApp message, today's doses by time of day, the week.
   Refreshes every 8 s, so a check-in on Amma's phone shows up here during a demo. */
App.register('family', {
  hideDock: true,
  hideNav: true,
  async render(root, epoch) {
    const { t, esc } = App;
    const lang = App.state.lang || 'en';
    const code = App.langCode(lang);
    const fmtTime = iso => {
      try {
        const d = new Date(iso);
        const time = d.toLocaleTimeString(code, { hour: 'numeric', minute: '2-digit' });
        const sameDay = d.toDateString() === new Date().toDateString();
        return (sameDay ? t('today') : d.toLocaleDateString(code, { weekday: 'short', day: 'numeric' })) + ' · ' + time;
      } catch (e) { return iso; }
    };
    const statusChip = s => (s === 'taken' ? `<span class="st ok">✅ ${esc(t('taken'))}</span>`
      : s === 'missed' ? `<span class="st miss">⏳ ${esc(t('missed'))}</span>`
      : `<span class="st wait">• ${esc(t('pending'))}</span>`);

    async function draw() {
      const f = await App.api(`/api/family?lang=${lang}`);
      if (!App.alive(epoch)) return;
      const slots = [...new Set(f.doses.map(d => d.slot))];
      const alerts = f.alerts.length
        ? f.alerts.map(a => `
            <div class="wa-msg ${a.kind}">
              <div>${a.kind === 'repeat_miss' ? '🔔' : '⚠️'} ${esc(a.text)}</div>
              <div class="wa-time">${esc(fmtTime(a.created_at))} ✓✓</div>
            </div>`).join('')
        : `<div class="wa-msg ok">✅ ${esc(t('no_alerts'))}</div>`;
      const sym = { all: '✓', missed: '!', none: '', today: '' };
      root.querySelector('#famBody').innerHTML = `
        <section class="wa">
          <div class="wa-head"><span class="wa-av">💊</span><div><b>Vaido</b><small>${esc(t('alerts'))}</small></div></div>
          <div class="wa-body">${alerts}</div>
        </section>

        <h2>📋 ${esc(t('today_doses'))}</h2>
        ${slots.map(s => `
          <div class="fam-slot">
            <div class="fam-slot-h">${App.slotIcon(s)} ${esc(f.doses.find(d => d.slot === s).time_label)}</div>
            ${f.doses.filter(d => d.slot === s).map(d => `
              <div class="fam-dose"><span class="pill-box sm">${App.pill(d.pill)}</span>
                <span class="fam-name">${esc(d.label)}</span>${statusChip(d.status)}</div>`).join('')}
          </div>`).join('')}

        <h2>📅 ${esc(t('this_week'))}</h2>
        <div class="week-dots">${f.week.days.map(d => `<div><div class="dot ${d.status}">${sym[d.status]}</div></div>`).join('')}</div>
        <p class="note">${esc(f.week.text)}</p>
        <p class="note">${esc(t('updated'))}: ${new Date().toLocaleTimeString(code, { hour: 'numeric', minute: '2-digit', second: '2-digit' })}</p>`;
    }

    root.innerHTML = `
      <div class="fam-top">
        ${App.btn({ label: t('back'), icon: '←', cls: 'ghost small', attrs: 'id="back"' })}
      </div>
      <h1>👪 <span>${esc(t('family_title').replace('{patient}', App.state.config.patient.name[lang] || 'Amma'))}</span></h1>
      <div id="famBody"><div class="loading"><span class="spinner"></span></div></div>
      <div style="height:14px"></div>
      ${App.btn({ label: t('basic_phone'), icon: '📟', cls: 'teal', attrs: 'id="phone"' })}
      <p class="note">${esc(t('basic_phone_note'))}</p>
      <div style="height:6px"></div>
      ${App.btn({ label: 'Pharmacist: add by voice', icon: '🧑‍⚕️', cls: 'ghost', attrs: 'id="pharm"' })}
      <p style="text-align:center"><button class="linkish" id="reset">↺ ${esc(t('reset_demo'))}</button></p>`;
    root.querySelector('#back').addEventListener('click', () => (history.length > 1 ? history.back() : App.go('meds')));
    root.querySelector('#phone').addEventListener('click', () => App.go('phone'));
    root.querySelector('#pharm').addEventListener('click', () => App.go('pharmacist'));
    root.querySelector('#reset').addEventListener('click', async () => {
      await App.api('/api/demo/reset', { method: 'POST' });
      App.toast('↺ ' + t('reset_demo'));
      draw();
    });
    await draw();
    const timer = setInterval(() => (App.alive(epoch) ? draw().catch(() => {}) : clearInterval(timer)), 8000);
  },
});
