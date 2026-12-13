/* Vaido for doctors: every patient a pharmacy shared with this doctor (after the patient agreed), across pharmacies.
   Open one to see her medicines, food advice, weekly check-ins, alerts and calls, and write back to the pharmacist. */
App.register('doctors', {
  staff: true,
  fullscreen: true,
  async render(root, epoch) {
    const { esc, api } = App;
    const I = Icon.svg;
    let r;
    try { r = await api('/api/doctor/patients'); } catch (e) { App.go('login'); return; }
    if (!App.alive(epoch)) return;
    const d = r.doctor;
    const FEEL = { better: ['Better', 'brand'], same: ['Same', 'neutral'], worse: ['Worse', 'danger'] };
    const LANG = { te: 'Telugu', kn: 'Kannada', hi: 'Hindi', en: 'English' };
    const day = iso => iso ? new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '';
    root.innerHTML = `
      <section class="cl">
        <header class="cl-top"><span class="cl-brand">${Icon.logo(36)}<b>Vaido for doctors</b></span>
          <button class="btn ghost sm" id="out">Sign out</button></header>
        <h1>${esc(d.pharmacy_name)}</h1>
        <p class="muted">${[d.specialty, d.clinic, d.city].filter(Boolean).map(esc).join(' · ')}</p>
        <p><span class="badge ${d.verified ? 'brand' : 'accent'}">${d.verified ? 'Registration verified' : 'Verification pending'}</span>
          <small class="muted">Reg. ${esc(d.reg_no)}${d.council ? ', ' + esc(d.council) : ''}</small></p>
        <section class="card"><div class="card-h"><span class="ri-sm">${I('users', 18)}</span><h2>My patients</h2>
          <span class="aside">${r.patients.length} shared with you</span></div>
          <div class="card-b">${r.patients.length ? `<ul class="ad-list">${r.patients.map(p => `
            <li class="row-link" data-a="${p.access_id}" tabindex="0" role="button"><span><b>${esc(p.name)}</b>
              ${p.open_alerts ? `<span class="badge danger">${p.open_alerts} alert${p.open_alerts > 1 ? 's' : ''}</span>` : ''}<br>
              <small class="muted">${esc(LANG[p.language] || p.language)} · ${esc(p.pharmacy)}, ${esc(p.town)} · shared ${day(p.shared_at)}</small></span>
              <span>${p.feeling ? `<span class="badge ${FEEL[p.feeling][1]}">${FEEL[p.feeling][0]}</span>` : ''} ${I('chevronRight', 18)}</span></li>`).join('')}</ul>`
            : `<p class="hint flush">No patients yet. When a patient agrees, her pharmacy shares her with your mobile number
               (${esc(d.login)}) and she appears here, with her medicines, how she feels each week, and alerts.</p>`}</div></section>
        <p class="hint cl-foot">${I('shield', 14)} You see only patients who agreed to share with you. Vaido never gives medical advice;
          your notes go to the pharmacist and are never played to the patient automatically.</p>
      </section>`;
    root.querySelector('#out').addEventListener('click', async () => {
      try { await api('/api/auth/logout', { method: 'POST' }); } catch (e) { /* signed out anyway */ }
      App.signedIn(null); App.state.account = null; App.go('login');
    });
    root.querySelectorAll('[data-a]').forEach(li => {
      const open = () => { sessionStorage.setItem('vaido.docaccess', li.dataset.a); App.go('carelink'); };
      li.addEventListener('click', open);
      li.addEventListener('keydown', e => { if (e.key === 'Enter') open(); });
    });
  },
});
