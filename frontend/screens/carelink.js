/* Vaido Care for a family member or the treating doctor: ONE patient, shared by the pharmacy after the patient agreed.
   Family sees how their parent is doing between visits. The doctor also writes a note back to the pharmacist. */
App.register('carelink', {
  staff: true,
  fullscreen: true,
  async render(root, epoch) {
    const { esc, api, toast } = App;
    const I = Icon.svg;
    let d;
    const docAcc = App.state.account && App.state.account.doctor;
    const q = docAcc ? `?a=${encodeURIComponent(sessionStorage.getItem('vaido.docaccess') || '')}` : '';
    try { d = await api('/api/carelink/view' + q); } catch (e) { App.go(docAcc ? 'doctors' : 'login'); return; }
    if (!App.alive(epoch)) return;
    const doctor = d.role === 'doctor';
    const p = d.patient;
    const FEEL = { better: ['Better', 'brand'], same: ['Same', 'neutral'], worse: ['Worse', 'danger'] };
    const TYPE = { welcome: 'Welcome call', dose_check: 'Medicine check', refill_due: 'Refill reminder', antibiotic_last_days: 'Antibiotic check',
      refill_ready: 'Medicine ready', course_end: 'Course end', callback: 'Call back', pharmacist_message: 'Pharmacist message' };
    const STATUS = { answered: ['Answered', 'brand'], completed: ['Answered', 'brand'], no_answer: ['Not answered', 'danger'],
      scheduled: ['Upcoming', 'neutral'], skipped: ['Skipped', 'neutral'], ringing: ['Ringing', 'accent'] };
    const LANG = { te: 'Telugu', kn: 'Kannada', hi: 'Hindi', en: 'English' };
    const day = iso => iso ? new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '–';
    const when = iso => iso ? new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '–';
    const feel = d.checkins[0];
    const past = d.calls.filter(c => c.status !== 'scheduled');
    const next = d.calls.filter(c => c.status === 'scheduled').sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at))[0];

    if (!doctor) { family(); return; }

    /* The family app: Today, Medicines, Updates. Big type, one thing per card, nothing to type. */
    function family() {
      const now = new Date(d.now || Date.now());
      const sameDay = iso => iso && new Date(iso).toDateString() === now.toDateString();
      const time = iso => new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' });
      const first = p.name.split(' ')[0];
      const initials = p.name.split(/\s+/).map(w => w[0]).join('').slice(0, 2).toUpperCase();
      const todays = d.calls.filter(c => c.type === 'dose_check' && sameDay(c.scheduled_at)).sort((a, b) => b.scheduled_at.localeCompare(a.scheduled_at));
      const t = todays.find(c => c.status !== 'scheduled') || todays[0];
      let tab = 'today';
      const status = (() => {
        if (!t) return { tone: 'calm', icon: 'clock', big: 'No check today', small: next ? `Next call: ${esc(TYPE[next.type] || 'call')}, ${day(next.scheduled_at)} at ${time(next.scheduled_at)}` : 'No calls planned' };
        if (t.status === 'scheduled') return { tone: 'calm', icon: 'clock', big: `Call at ${time(t.scheduled_at)}`, small: `Vaido will ask ${esc(first)} if she took her tablets.` };
        if (t.status === 'no_answer') return { tone: 'warn', icon: 'phoneOff', big: 'Not answered yet', small: `The pharmacy will try ${esc(first)} again. You could give her a call too.` };
        if (t.keypress === '1') return { tone: 'good', icon: 'check', big: 'Yes, she took them', small: `She pressed 1 on the ${time(t.scheduled_at)} call.` };
        if (t.keypress === '2') return { tone: 'warn', icon: 'alert', big: 'She reported a problem', small: 'Her pharmacist will call her. Talk to her doctor if you are worried.' };
        return { tone: 'calm', icon: 'phone', big: 'She answered', small: `On the ${time(t.scheduled_at)} call.` };
      })();
      const SLOT = [['morning', 'Morning', 'sun'], ['afternoon', 'Afternoon', 'sun'], ['night', 'Night', 'moon']];
      const events = [
        ...d.calls.filter(c => c.status !== 'scheduled').map(c => {
          const [label, tone] = STATUS[c.status] || [c.status, 'neutral'];
          const what = c.type === 'dose_check' && c.keypress === '1' ? 'Took her tablets' : c.type === 'dose_check' && c.keypress === '2' ? 'Reported a problem' : label;
          return { at: c.scheduled_at, icon: c.status === 'no_answer' ? 'phoneOff' : 'phone', title: TYPE[c.type] || 'Call', text: what, tone: c.keypress === '2' ? 'danger' : tone };
        }),
        ...d.checkins.map(x => ({ at: x.at, icon: 'smile', title: 'Weekly check-in', text: `Feeling ${FEEL[x.feeling][0].toLowerCase()}`, tone: FEEL[x.feeling][1] })),
        ...d.alerts.map(a => ({ at: a.created_at, icon: 'bell', title: 'Pharmacist alerted', text: a.status === 'resolved' ? 'Sorted by the pharmacist' : 'The pharmacist will call her', tone: a.status === 'resolved' ? 'brand' : 'accent' })),
      ].sort((a, b) => b.at.localeCompare(a.at)).slice(0, 25);
      const nOpen = d.alerts.filter(a => a.status === 'open').length;

      const todayHtml = () => `
        <section class="fa-card fa-status ${status.tone}">
          <small>Took her tablets today?</small>
          <div class="fa-big">${I(status.icon, 30)}<b>${status.big}</b></div>
          <p>${status.small}</p>
        </section>
        <section class="fa-card">
          <small>How ${esc(first)} feels this week</small>
          <div class="fa-feel" role="list">${['better', 'same', 'worse'].map(f => `<span role="listitem" class="${feel && feel.feeling === f ? 'on ' + f : ''}"
            ${feel && feel.feeling === f ? 'aria-current="true"' : ''}>${FEEL[f][0]}</span>`).join('')}</div>
          <p class="muted">${feel ? `She pressed this on the ${day(feel.at)} call.` : 'From the first week, Vaido asks her on the call: better, worse or the same?'}</p>
          ${feel && feel.feeling === 'worse' ? `<p class="fa-note">${I('phone', 18)} Her pharmacist will call her. Talk to her doctor if you are worried.</p>` : ''}
        </section>
        <section class="fa-card fa-row">
          <span class="fa-ic">${I('clock', 24)}</span>
          <div><small>Next call</small><b>${next ? `${day(next.scheduled_at)}, ${time(next.scheduled_at)}` : 'None planned'}</b>
            <p class="muted">${next ? esc(TYPE[next.type] || 'Call') : ''}</p></div>
        </section>
        <section class="fa-card fa-row">
          <span class="fa-ic">${I('store', 24)}</span>
          <div><small>Her pharmacy</small><b>${esc(d.pharmacy || p.store)}</b><p class="muted">${esc(p.store)} · pharmacist ${esc(p.pharmacist)}</p></div>
        </section>
        ${d.pharmacy_phone ? `<a class="btn primary fa-call" href="tel:${esc(d.pharmacy_phone.replace(/\s+/g, ''))}">${I('phone', 20)} Call the pharmacy</a>` : ''}`;

      const medsHtml = () => `
        ${d.medicines.length ? d.medicines.map(m => `
          <section class="fa-card fa-med">
            <div class="fa-med-h"><span class="fa-ic">${I('pill', 22)}</span><div><b>${esc(m.name)}</b>
              <p class="muted">${m.food ? esc(m.food) + ' food' : ''}${m.long_term ? ' · every day' : m.days ? ` · ${m.days} days` : ''}</p></div></div>
            <div class="fa-slots">${SLOT.map(([k, label]) => `<span class="${m.slots && m.slots[k] ? 'on' : ''}">${label}${m.slots && m.slots[k] ? `<b>${m.slots[k]}</b>` : ''}</span>`).join('')}</div>
            ${m.runs_out ? `<p class="fa-runs">${I('calendar', 16)} Runs out ${day(m.runs_out)}. Vaido reminds her before then.</p>` : ''}
          </section>`).join('') : '<section class="fa-card"><p class="muted">No medicines yet.</p></section>'}
        <section class="fa-card">
          <small>Food advice from the doctor</small>
          ${d.diet ? `${d.diet.eat.length ? `<p class="fa-l eat">Eat</p><div class="fa-chips">${d.diet.eat.map(x => `<span class="eat">${esc(x)}</span>`).join('')}</div>` : ''}
            ${d.diet.avoid.length ? `<p class="fa-l avoid">Avoid</p><div class="fa-chips">${d.diet.avoid.map(x => `<span class="avoid">${esc(x)}</span>`).join('')}</div>` : ''}
            ${d.diet.note ? `<p class="fa-l">Note</p><p>${esc(d.diet.note)}</p>` : ''}` : '<p class="muted">None recorded.</p>'}
        </section>`;

      const updatesHtml = () => events.length ? `<ol class="fa-time">${events.map(e => `
          <li class="${e.tone}"><span class="fa-dot">${I(e.icon, 16)}</span><div><b>${esc(e.text)}</b>
            <small>${esc(e.title)} · ${when(e.at)}</small></div></li>`).join('')}</ol>`
        : '<section class="fa-card"><p class="muted">Updates appear here after her first call.</p></section>';

      function draw() {
        root.innerHTML = `
          <div class="fa">
            <header class="fa-top"><span class="cl-brand">${Icon.logo(32)}<b>Vaido Care</b></span>
              <button class="btn ghost sm" id="out">Sign out</button></header>
            <section class="fa-hero">
              <span class="fa-av" aria-hidden="true">${esc(initials)}</span>
              <div><small>Hello${d.viewer ? ', ' + esc(d.viewer.split(' ')[0]) : ''}. Here is</small><h1>${esc(p.name)}</h1>
                <p>${esc(LANG[p.language] || p.language)} · ${esc(p.store)}</p></div>
            </section>
            <main class="fa-body">${tab === 'today' ? todayHtml() : tab === 'meds' ? medsHtml() : updatesHtml()}
              <p class="hint fa-foot">${I('shield', 14)} Shared by ${esc(d.pharmacy || p.store)} with ${esc(first)}'s consent. Vaido does not give medical advice.</p></main>
            <nav class="fa-tabs" aria-label="Sections">${[['today', 'Today', 'home'], ['meds', 'Medicines', 'pill'], ['updates', 'Updates', 'bell']].map(([k, label, ic]) => `
              <button type="button" data-tab="${k}" class="${tab === k ? 'on' : ''}" aria-current="${tab === k ? 'page' : 'false'}">${I(ic, 22)}<span>${label}</span>
                ${k === 'updates' && nOpen ? `<i>${nOpen}</i>` : ''}</button>`).join('')}</nav>
          </div>`;
        root.querySelectorAll('[data-tab]').forEach(b => b.addEventListener('click', () => { tab = b.dataset.tab; draw(); window.scrollTo(0, 0); }));
        root.querySelector('#out').addEventListener('click', async () => {
          try { await api('/api/auth/logout', { method: 'POST' }); } catch (e) { /* signed out anyway */ }
          App.signedIn(null); App.state.account = null; App.go('login');
        });
      }
      draw();
    }

    root.innerHTML = `
      <section class="cl">
        <header class="cl-top"><span class="cl-brand">${Icon.logo(36)}<b>Vaido Care</b></span>
          <span>${docAcc ? `<button class="btn ghost sm" id="mine">${I('arrowLeft', 16)} My patients</button>` : ''}
          <button class="btn ghost sm" id="out">Sign out</button></span></header>
        <p class="cl-who">${doctor ? 'Doctor view' : 'Family view'} · shared by ${esc(d.pharmacy || p.store)} with ${esc(p.name)}'s consent</p>
        <h1>${esc(p.name)}</h1>
        <p class="muted">${esc(LANG[p.language] || p.language)} · ${esc(p.store)} pharmacy, pharmacist ${esc(p.pharmacist)}${d.doctor ? ` · Doctor: ${esc(d.doctor)}` : ''}</p>

        <div class="kpis cl-kpis">
          <div class="card kpi ${feel && feel.feeling === 'worse' ? 'bad' : ''}"><small>This week</small><b>${feel ? FEEL[feel.feeling][0] : '–'}</b>
            <span>${feel ? `said on ${day(feel.at)}` : 'weekly check-in not yet'}</span></div>
          <div class="card kpi"><small>Calls answered</small><b>${d.adherence.answered}</b><span>${d.adherence.missed} not answered</span></div>
          <div class="card kpi"><small>Next call</small><b>${next ? day(next.scheduled_at) : '–'}</b><span>${next ? esc(TYPE[next.type] || next.type) : 'none planned'}</span></div>
        </div>

        <section class="card"><div class="card-h"><span class="ri-sm">${I('pill', 18)}</span><h2>Medicines</h2></div>
          <div class="card-b">${d.medicines.length ? `<ul class="ad-list">${d.medicines.map(m => `<li><span><b>${esc(m.name)}</b><br>
            <small class="muted">${esc(m.dose)}${m.food ? `, ${esc(m.food)} food` : ''}</small></span>
            <span class="muted">${m.runs_out ? `runs out ${day(m.runs_out)}` : ''}</span></li>`).join('')}</ul>` : '<p class="hint flush">No medicines yet.</p>'}</div></section>

        <section class="card"><div class="card-h"><span class="ri-sm">${I('leaf', 18)}</span><h2>Food advice from the doctor</h2></div>
          <div class="card-b">${d.diet ? `
            ${d.diet.eat.length ? `<p><b class="diet-l eat">Eat</b><br>${esc(d.diet.eat.join(', '))}</p>` : ''}
            ${d.diet.avoid.length ? `<p><b class="diet-l avoid">Avoid</b><br>${esc(d.diet.avoid.join(', '))}</p>` : ''}
            ${d.diet.note ? `<p><b>Note</b><br>${esc(d.diet.note)}</p>` : ''}` : '<p class="hint flush">None recorded.</p>'}</div></section>

        <section class="card"><div class="card-h"><span class="ri-sm">${I('smile', 18)}</span><h2>How ${esc(p.name.split(' ')[0])} feels each week</h2></div>
          <div class="card-b">${d.checkins.length ? `<ul class="ad-list">${d.checkins.map(x => `<li><span>${day(x.at)}</span>
            <span class="badge ${FEEL[x.feeling][1]}">${FEEL[x.feeling][0]}</span></li>`).join('')}</ul>`
            : '<p class="hint flush">From the first week, Vaido asks on the call: better, worse or the same?</p>'}</div></section>

        <section class="card"><div class="card-h"><span class="ri-sm">${I('phone', 18)}</span><h2>Recent calls</h2></div>
          <div class="card-b">${past.length ? `<ul class="ad-list">${past.slice(0, 8).map(c => {
            const [label, tone] = STATUS[c.status] || [c.status, 'neutral'];
            return `<li><span>${esc(TYPE[c.type] || c.type)}<br><small class="muted">${when(c.scheduled_at)}</small></span><span class="badge ${tone}">${label}</span></li>`;
          }).join('')}</ul>` : '<p class="hint flush">No calls yet.</p>'}</div></section>

        <section class="card"><div class="card-h"><span class="ri-sm">${I('message', 18)}</span><h2>Doctor's notes to the pharmacist</h2></div>
          <div class="card-b">${d.doctor_notes.length ? `<ul class="ad-list">${d.doctor_notes.map(n => `<li><span>${esc(n.text)}<br>
            <small class="muted">${esc(n.doctor)} · ${when(n.at)}</small></span></li>`).join('')}</ul>` : '<p class="hint flush">No notes yet.</p>'}
            ${doctor ? `<form id="noteForm" class="cl-note"><label class="v-field">Write to the pharmacist
              <textarea name="text" required minlength="2" maxlength="500" rows="3" placeholder="e.g. Continue the same dose. Review in 4 weeks."></textarea></label>
              <button class="btn primary" type="submit">${I('check', 18)} Send note</button>
              <p class="hint flush">The pharmacist sees it on ${esc(p.name)}'s page. It is never played to the patient automatically.</p></form>` : ''}</div></section>

        <p class="hint cl-foot">${I('shield', 14)} Vaido does not give medical advice. It shows what the patient pressed on calls and what the pharmacist recorded.
          ${doctor ? '' : 'Worried? Call the pharmacy or the doctor.'}</p>
      </section>`;
    root.querySelector('#out').addEventListener('click', async () => {
      try { await api('/api/auth/logout', { method: 'POST' }); } catch (e) { /* signed out anyway */ }
      App.signedIn(null); App.state.account = null; App.go('login');
    });
    root.querySelector('#mine')?.addEventListener('click', () => App.go('doctors'));
    root.querySelector('#noteForm')?.addEventListener('submit', async e => {
      e.preventDefault();
      const text = new FormData(e.target).get('text').trim();
      try { await api('/api/carelink/note' + q, { method: 'POST', body: { text } }); toast('Note sent to the pharmacist'); App.go('carelink'); }
      catch (err) { toast('Could not send the note. Please try again.'); }
    });
  },
});
