/* Pharmacist alerts inbox: who needs a call back, why, and what they said. "Call back" only marks the alert
   as called (the pharmacist phones from their own phone). Vaido never answers the patient's question itself.
   Phase 10: "Reply in their language". The pharmacist says or types a message in any language; Vaido translates it,
   shows the English back-translation (and flags numbers that changed), and calls her with it only after Send. */
App.register('inbox', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api } = App;
    await Staff.pharmacy();
    const store = Staff.store();
    let filter = 'open';
    const I = Icon.svg;
    root.innerHTML = `
      ${Staff.pharmTabs('inbox')}
      <div class="page-head"><div>
        <h1>Alerts</h1>
        <p>Patients who pressed 2, left a message, or did not answer twice. Call them back from the counter phone.</p>
      </div></div>
      <div id="vnotes"></div>
      <div class="filters" role="group" aria-label="Filter">
        <button class="chip-btn on" data-f="open">Needs a call <b class="n-open"></b></button>
        <button class="chip-btn" data-f="all">All alerts</button>
      </div>
      <div id="alerts" class="alerts"></div>`;
    const LANG = { te: 'Telugu', kn: 'Kannada', hi: 'Hindi', en: 'English' };
    // Colour carries meaning only: red = the patient reported a problem, amber = missed or unreachable, green = routine.
    const TONE = { problem_reported: 'danger', missed_doses: 'accent', no_answer_twice: 'accent', refill_requested: 'brand',
      question_for_pharmacist: 'brand', call_pharmacist: 'brand' };
    const ICON = { problem_reported: 'alert', missed_doses: 'pill', no_answer_twice: 'phoneOff', refill_requested: 'refresh',
      question_for_pharmacist: 'message', call_pharmacist: 'message' };
    const mine = root.querySelector('#alerts');
    const alive = () => App.alive(epoch) && root.contains(mine);   // demo mode can swap this pane out
    const when = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const CALL = { dose_check: 'dose-check', welcome: 'welcome', refill_due: 'refill', antibiotic_last_days: 'last-days', course_end: 'course-end', refill_ready: 'medicine-ready', family_alert: 'family-alert',
      callback: 'call-back', pharmacist_message: 'message' };
    const MSG_STATE = { calling: ['Calling now', 'brand', 'phone'], answered: ['Answered', 'brand', 'phone'],
      heard: ['Pressed 1: understood', 'ok', 'check'], not_answered: ['Not answered: phone them yourself', 'accent', 'phoneOff'] };
    // One reply open at a time; the 4-second refresh waits while it is open so nothing typed is lost.
    let R = null;   // { id, name, lang, text, preview, busy, error }

    function replyPanel(a) {
      if (!R || R.id !== a.id) return '';
      const p = R.preview;
      return `
        <div class="rp" data-rp>
          <label class="rp-l" for="rpText">Your message to ${esc(a.patient_name)}, in any language: type it, tap the mic, or dictate it with Wispr Flow. Vaido says it in ${esc(LANG[a.language] || a.language)}.</label>
          <div class="rp-row">
            <input id="rpText" class="v-input" maxlength="300" value="${esc(R.text)}" placeholder="Please come to the shop tomorrow morning. I will check your BP." ${R.busy ? 'disabled' : ''}>
            <button class="btn quiet sm" data-act="rp-mic" aria-label="Say the message" ${R.busy ? 'disabled' : ''}>${I('mic', 18)}</button>
            <button class="btn secondary sm" data-act="rp-preview" ${R.busy ? 'disabled' : ''}>${I('message', 16)} Translate</button>
            <button class="btn quiet sm" data-act="rp-cancel">Cancel</button>
          </div>
          ${R.error ? `<p class="rp-err" role="alert">${esc(R.error)}</p>` : ''}
          ${p ? `<div class="rp-prev">
              <small>${esc(a.patient_name)} will hear, in ${esc(LANG[p.lang] || p.lang)}</small><p lang="${esc(p.lang)}">${esc(p.translated)}</p>
              ${p.lang !== 'en' ? `<small>In English, that reads</small><p>${esc(p.back)}</p>` : ''}
              ${p.warnings.map(w => `<p class="rp-warn">${I('alert', 16)} ${esc(w)}</p>`).join('')}
              <div class="rp-row"><button class="btn primary sm" data-act="rp-send" ${R.busy ? 'disabled' : ''}>${I('phone', 16)} Send as a call</button></div>
            </div>` : `<p class="rp-hint">Vaido only carries your words. You check the English back-translation before anything is sent.</p>`}
        </div>`;
    }
    function messageLine(a) {
      const m = a.message;
      if (!m) return '';
      const [label, tone, icon] = MSG_STATE[m.state] || MSG_STATE.calling;
      return `<div class="al-msg"><small>Your message, sent as a call${m.language !== 'en' ? ` in ${esc(LANG[m.language] || m.language)}` : ''}
          <span class="badge ${tone}">${I(icon, 12)} ${esc(label)}</span></small>
        <span lang="${esc(m.language)}">${esc(m.translated)}</span>${m.language !== 'en' ? `<em>${esc(m.text)}</em>` : ''}</div>`;
    }

    async function draw(force = false) {
      if (R && !force) return;
      const d = await api(`/api/inbox?store_id=${store.id}&status=${filter}`);
      if (!alive()) return;
      const need = d.counts.open + d.counts.called;
      Staff.setInboxCount(need);
      root.querySelector('.n-open').textContent = need || '';
      const box = root.querySelector('#alerts');
      box.innerHTML = d.alerts.length ? d.alerts.map(a => {
        const tone = TONE[a.type] || 'brand';
        return `
        <article class="card al ${a.status}" data-id="${a.id}">
          <span class="al-ic ${tone}" aria-hidden="true">${I(ICON[a.type] || 'bell', 20)}</span>
          <div>
            <div class="al-who">${esc(a.patient_name)}
              <span class="badge ${tone}">${esc(a.label)}</span>
              ${a.family_count ? '<span class="badge neutral">Family plan</span>' : ''}${a.family_told ? `<span class="badge brand">${I('users', 14)} Family told</span>` : ''}</div>
            <div class="al-meta"><span class="al-num">${esc(a.phone)} <button type="button" class="linklike" data-act="show-number">Show number</button></span>, ${esc(LANG[a.language] || a.language)}, ${esc(when(a.created_at))}${a.keypress ? `. Pressed ${esc(a.keypress)} on the ${esc(CALL[a.call_type] || a.call_type || '')} call` : ''}</div>
            ${a.transcript ? `<div class="al-quote"><small>${a.from_family || ['missed_doses', 'no_answer_twice'].includes(a.type) ? 'Details' : 'Patient said'}</small>${esc(a.transcript)}</div>` : ''}
            ${messageLine(a)}
            ${replyPanel(a)}
          </div>
          ${a.status === 'resolved' ? `<span class="al-done">${I('check', 16)} Resolved by ${esc(a.resolved_by || 'pharmacist')}</span>` : `<div class="al-actions">
            <button class="btn ${a.status === 'called' ? 'quiet' : 'secondary'} sm" data-act="called" ${a.status === 'called' ? 'disabled' : ''}>
              ${a.status === 'called' ? `${I('check', 16)} Called` : `${I('phone', 16)} Call back`}</button>
            ${a.from_family ? '' : `<button class="btn secondary sm" data-act="reply" ${R && R.id === a.id ? 'disabled' : ''}>${I('message', 16)} Reply in their language</button>`}
            <button class="btn primary sm" data-act="resolve">${I('check', 16)} Resolve</button></div>`}
        </article>`;
      }).join('')
        : `<div class="card empty">${I(filter === 'open' ? 'check' : 'bell', 28)}
            <b>${filter === 'open' ? 'Nobody needs a call back' : 'No alerts yet'}</b>
            ${filter === 'open' ? 'When a patient presses 2 or misses calls, they appear here.' : 'Alerts from patient calls appear here.'}</div>`;
    }
    async function redraw() { await draw(true); const t = root.querySelector('#rpText'); if (t && !R?.preview) t.focus(); }
    async function preview() {
      R.text = (root.querySelector('#rpText') || {}).value?.trim() || R.text;
      if (R.text.length < 2) { R.error = 'Write or say the message first.'; return redraw(); }
      R.busy = true; R.error = null; R.preview = null; await redraw();
      try { R.preview = await api(`/api/inbox/${R.id}/reply/preview`, { method: 'POST', body: { text: R.text } }); }
      catch (err) { R.error = (err.data && err.data.message) || 'Could not translate just now. Phone the patient instead.'; }
      R.busy = false; await redraw();
    }
    async function send() {
      R.busy = true; await redraw();
      try {
        await api(`/api/inbox/${R.id}/reply/send`, { method: 'POST', body: { text: R.text, translated: R.preview.translated,
          back: R.preview.back, sent_by: store.pharmacist_name } });
        App.toast(`Calling ${R.name} with your message`);
        R = null;
        window.dispatchEvent(new CustomEvent('vaido:clock'));   // her phone checks for the call now
      } catch (err) { R.busy = false; R.error = (err.data && err.data.message) || 'Could not send. Phone the patient instead.'; }
      await redraw();
    }
    root.querySelector('#alerts').addEventListener('input', e => { if (R && e.target.id === 'rpText') { R.text = e.target.value; } });
    root.querySelector('#alerts').addEventListener('keydown', e => {
      if (R && e.target.id === 'rpText' && e.key === 'Enter') { e.preventDefault(); preview(); }
    });
    root.querySelector('#alerts').addEventListener('click', async e => {
      const b = e.target.closest('[data-act]');
      if (!b) return;
      const id = b.closest('[data-id]').dataset.id;
      const act = b.dataset.act;
      if (act === 'show-number') {          // numbers are masked; showing one to call back is logged
        b.disabled = true;
        try {
          const n = await App.api(`/api/alerts/${id}/numbers`, { method: 'POST' });
          const tel = x => `<a href="tel:${App.esc(x)}">${App.esc(x)}</a>`;
          b.closest('.al-num').innerHTML = `${tel(n.patient)}${n.family ? ` · ${App.esc(n.family_name || 'Family')}: ${tel(n.family)}` : ''}`;
        } catch (err) { b.disabled = false; App.toast('Could not show the number'); }
        return;
      }
      if (act === 'reply') {
        const card = b.closest('[data-id]');
        R = { id: +id, name: card.querySelector('.al-who').firstChild.textContent.trim(), text: '', preview: null, busy: false, error: null };
        return redraw();
      }
      if (act === 'rp-cancel') { R = null; return redraw(); }
      if (act === 'rp-preview') return preview();
      if (act === 'rp-send') return send();
      if (act === 'rp-mic') {
        Voice.unlock();
        b.classList.add('rec');
        const heard = await Voice.listen('en-IN', { mode: 'codemix', autoLang: true });
        b.classList.remove('rec');
        if (heard && R) { R.text = heard; R.preview = null; await redraw(); }
        return;
      }
      b.disabled = true;
      if (b.dataset.act === 'called') await api(`/api/inbox/${id}/called`, { method: 'POST' });
      else await api(`/api/inbox/${id}/resolve`, { method: 'POST', body: { resolved_by: store.pharmacist_name } });
      draw();
    });
    root.querySelectorAll('.filters [data-f]').forEach(b => b.addEventListener('click', () => {
      filter = b.dataset.f;
      root.querySelectorAll('.filters [data-f]').forEach(x => x.classList.toggle('on', x === b));
      draw();
    }));
    const iv = setInterval(() => (alive() ? (draw(), drawNotes()) : clearInterval(iv)), 4000);
    // Phase 11: a family member's voice note plays on her dose-check calls only after the pharmacist approves its words
    async function drawNotes() {
      const d = await api(`/api/voice-notes?store_id=${store.id}`);
      if (!alive()) return;
      const host = root.querySelector('#vnotes');
      const key = JSON.stringify(d.notes.map(n => n.id));
      if (host.dataset.key === key) return;   // unchanged: keep focus where it is
      host.dataset.key = key;
      host.innerHTML = d.notes.length ? `<section class="card vn-card"><div class="card-h"><span class="ri-sm">${I('mic', 18)}</span>
          <h2>Family voice notes to approve</h2>
          <span class="aside">Approve a greeting only. Your words and the doctor's stay the only instructions.</span></div>
        <div class="card-b">${d.notes.map(n => `<div class="vn" data-note="${n.id}">
            <div class="vn-main"><p><b>${esc(n.family_name || 'Family')}</b>${n.relation ? ` (${esc(n.relation)})` : ''} for
              <b>${esc(n.patient_name)}</b> <span class="badge neutral">${esc(LANG[n.language] || n.language)}</span></p>
              <p class="vn-text" lang="${esc(n.language)}">${esc(n.text)}</p>
              ${n.warnings.map(w => `<p class="rp-warn">${I('alert', 16)} ${esc(w)}</p>`).join('')}
              <small>Plays on dose-check calls only, after Vaido has named the pharmacy.</small></div>
            <div class="al-actions">
              ${n.audio_url ? `<button class="btn quiet sm" data-vn="play" data-url="${esc(n.audio_url)}">${I('play', 16)} Listen</button>` : ''}
              <button class="btn secondary sm" data-vn="reject">${I('x', 16)} Reject</button>
              <button class="btn primary sm" data-vn="approve">${I('check', 16)} Approve</button></div>
          </div>`).join('')}</div></section>` : '';
    }
    root.querySelector('#vnotes').addEventListener('click', async e => {
      const b = e.target.closest('[data-vn]');
      if (!b) return;
      if (b.dataset.vn === 'play') { new Audio(b.dataset.url).play().catch(() => App.toast('Could not play the recording')); return; }
      b.disabled = true;
      const id = b.closest('[data-note]').dataset.note;
      const ok = b.dataset.vn === 'approve';
      await api(`/api/voice-notes/${id}/review`, { method: 'POST', body: { approve: ok, reviewed_by: store.pharmacist_name } });
      App.toast(ok ? 'Approved: it plays on the next dose-check call' : 'Not approved: it will not play');
      await drawNotes();
    });
    drawNotes();
    // Demo script: the pharmacist replies to the newest open alert of a patient, as if typed (or dictated with Flow)
    window.InboxDemo = { epoch,
    async approveNote(patientId) {
      for (let i = 0; i < 20 && alive(); i++) {
        await drawNotes();
        const d = await api(`/api/voice-notes?store_id=${store.id}`);
        const n = d.notes.find(x => x.patient_id === patientId);
        const b = n && root.querySelector(`[data-note="${n.id}"] [data-vn="approve"]`);
        if (b) { b.scrollIntoView({ block: 'center', behavior: 'smooth' }); await new Promise(r => setTimeout(r, 1800)); b.click(); return; }
        await new Promise(r => setTimeout(r, 500));
      }
      throw new Error('no voice note to approve');
    },
    async reply(patientId, text) {
      const wait = ms => new Promise(r => setTimeout(r, ms));
      const d = await api(`/api/inbox?store_id=${store.id}&status=open`);
      const a = d.alerts.find(x => x.patient_id === patientId && !x.from_family);
      if (!a) throw new Error('no open alert for this patient');
      R = { id: a.id, name: a.patient_name, text: '', preview: null, busy: false, error: null };
      await redraw();
      const input = root.querySelector('#rpText');
      for (let i = 0; i <= text.length; i += 4) { if (!alive()) return; R.text = text.slice(0, i); input.value = R.text; await wait(25); }
      R.text = text; input.value = text;
      await wait(500);
      await preview();
      if (!R || !R.preview) throw new Error(R ? R.error : 'translation');
      await wait(2600);   // time to read the back-translation
      await send();
    } };
    const onClock = () => (alive() ? draw() : window.removeEventListener('vaido:clock', onClock));
    window.addEventListener('vaido:clock', onClock);
    draw();
  },
});
