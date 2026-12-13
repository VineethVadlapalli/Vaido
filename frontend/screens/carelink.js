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
