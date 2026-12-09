/* Patient phone (simulated): the feature-phone widget + the call controller.
   The server decides when a call rings (demo clock); this screen answers it, speaks the script in the patient's
   language, sends keypresses, records an optional short voice reply, and keeps every call under 45 seconds.
   A transcript panel shows judges what was said and what the pharmacist will see. */
const VCall = (() => {
  const RING_TIMEOUT_S = 30;
  const POLL_MS = 2000;

  function mount(el, epoch, { compact = false } = {}) {
    const { esc, api, toast } = App;
    const live = () => App.alive(epoch);
    el.innerHTML = `
      <div class="vp ${compact ? 'compact' : ''}">
        <div class="vp-phone"></div>
        <div class="vp-side">
          <label class="field">Patient's phone<select class="vp-pick" aria-label="Which patient's phone"></select></label>
          <p class="vp-next note"></p>
          <div class="vp-log" aria-live="polite"></div>
          <form class="vp-type" hidden>
            <label class="field grow">Or type what the patient says<input class="vp-text" autocomplete="off" placeholder="I feel dizzy after the tablet"></label>
            <button class="btn small" type="submit">Send</button>
          </form>
        </div>
      </div>`;
    const $ = s => el.querySelector(s);
    const S = { pid: null, patient: null, call: null, phase: 'idle', answeredAt: 0, ringStart: 0, timers: [], busy: false, gen: 0 };
    const phone = PhoneWidget.mount($('.vp-phone'), {
      label: 'Patient basic phone',
      onGreen: () => { if (S.phase === 'ringing') answer(); },
      onRed: () => hangUp(),
      onKey: k => keypress(k),
    });

    // ---------------------------------------------------------------- transcript
    function log(who, text, cls = '') {
      const row = document.createElement('div');
      row.className = 'vp-line ' + cls;
      row.innerHTML = `<b>${esc(who)}</b> <span>${esc(text)}</span>`;
      $('.vp-log').appendChild(row);
      $('.vp-log').scrollTop = 1e6;
    }
    const lang = () => (S.patient ? S.patient.language : 'te');
    const code = () => App.langCode(lang());
    const fmtClock = iso => new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' });
    const fmtWhen = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const TYPE = { welcome: 'Welcome call', dose_check: 'Dose-check call', refill_due: 'Refill call', antibiotic_last_days: 'Antibiotic last-days call',
      refill_ready: 'Medicine-ready call', course_end: 'Course-complete call', family_alert: 'Family alert call' };

    // ---------------------------------------------------------------- patients
    async function loadPatients() {
      await Staff.pharmacy();
      const { patients } = await api(`/api/patients?store_id=${Staff.storeId()}`);
      const sel = $('.vp-pick');
      if (!patients.length) {
        sel.innerHTML = '<option>No patients enrolled at this store</option>';
        phone.show({ title: 'No patients', body: 'Enrol a patient at the counter first.', mode: 'idle' });
        return;
      }
      const saved = +(localStorage.getItem('vaido.patient') || 0);
      S.pid = patients.some(p => p.id === saved) ? saved : patients[0].id;
      sel.innerHTML = patients.map(p => `<option value="${p.id}" ${p.id === S.pid ? 'selected' : ''}>${esc(p.name)} · ${esc(p.phone)}</option>`).join('');
      sel.onchange = () => {
        if (S.phase !== 'idle') hangUp();
        S.pid = +sel.value;
        try { localStorage.setItem('vaido.patient', sel.value); } catch (e) { /* ok */ }
        $('.vp-log').innerHTML = '';
        poll();
      };
      poll();
    }

    // ---------------------------------------------------------------- polling
    async function poll() {
      if (!live() || !S.pid || S.busy) return;
      let d;
      try { d = await api(`/api/phone/${S.pid}`); } catch (e) { return; }
      if (!live()) return;
      S.patient = d.patient;
      phone.setClock(fmtClock(d.clock.now));
      $('.vp-next').textContent = d.consent_active
        ? (d.next_call ? `Next call: ${TYPE[d.next_call.type] || d.next_call.type}, ${fmtWhen(d.next_call.scheduled_at)}` : 'No more calls scheduled.')
        : 'Consent withdrawn: no calls.';
      if (S.phase === 'idle') {
        if (d.call && d.call.status === 'ringing') startRinging(d.call);
        else phone.show({ title: d.patient.name, body: '', foot: 'Waiting for a call', mode: 'idle' });
      }
    }

    function startRinging(call) {
      S.call = call; S.phase = 'ringing'; S.ringStart = Date.now();
      phone.show({ title: '📞 Incoming call', body: call.caller, foot: 'Green: answer · Red: decline', mode: 'ringing' });
      phone.ring(true);
      log('📞', `${TYPE[call.type] || call.type} from ${call.caller} is ringing`, 'sys');
      const t = setTimeout(() => {
        if (live() && S.phase === 'ringing' && S.call === call) { log('📵', 'No answer after 30 s', 'sys'); finish(false); }
      }, RING_TIMEOUT_S * 1000);
      S.timers.push(t);
    }

    // ---------------------------------------------------------------- in call
    // Each say() owns a generation: a keypress starts a new one, so an interrupted sentence list stops.
    async function say(lines) {
      const g = ++S.gen;
      for (const text of lines.filter(Boolean)) {
        if (!live() || S.phase === 'idle' || g !== S.gen) return;
        phone.setBody(text);
        log('Vaido', text);
        await Voice.speak(text, code());
      }
    }

    async function answer() {
      phone.ring(false);
      S.phase = 'speaking'; S.answeredAt = Date.now();
      phone.show({ title: S.call.caller, body: '…', foot: '00:00', mode: 'incall' });
      const capTimer = setInterval(() => {
        if (!live() || S.phase === 'idle') return clearInterval(capTimer);
        const s = Math.floor((Date.now() - S.answeredAt) / 1000);
        phone.setFoot(`${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}  ·  max 0:${S.call.max_seconds}`);
        if (s >= S.call.max_seconds) { log('⏱', `${S.call.max_seconds} s limit reached: call ended`, 'sys'); finish(true); }
      }, 500);
      S.timers.push(capTimer);
      const a = await api(`/api/calls/${S.call.id}/answer`, { method: 'POST' });
      log('ℹ️', 'English: ' + a.english.say.join(' ') + ' ' + a.english.menu, 'en');
      say([...a.say, a.menu]).then(() => { if (S.phase === 'speaking') S.phase = 'menu'; });
      $('.vp-type').hidden = false;
    }

    async function keypress(k) {
      if (!['speaking', 'menu'].includes(S.phase) || S.busy) return;
      S.gen++;
      Voice.stop();
      S.busy = true;
      log('Patient', `pressed ${k}`, 'me');
      let r;
      try { r = await api(`/api/calls/${S.call.id}/key`, { method: 'POST', body: { key: k } }); } finally { S.busy = false; }
      if (k === '2') log('🔔', 'Alert sent to the pharmacist: Reported a problem', 'alert');
      if (k === '9') log('🛑', 'Consent withdrawn: no more calls', 'alert');
      S.phase = 'speaking';
      await say(r.say);
      if (!live() || S.phase === 'idle') return;
      if (r.then === 'menu') { await say([r.menu]); if (S.phase === 'speaking') S.phase = 'menu'; }
      else if (r.then === 'reply') await askReply(r.prompt);
      else finish(true);
    }

    async function askReply(prompt) {
      await say([prompt]);
      if (!live() || S.phase === 'idle') return;
      S.phase = 'reply';
      phone.setBody('🎤 Speak now…');
      log('🎤', 'Listening for a short message (or type it on the right)', 'sys');
      const heard = Voice.canListen() ? await Voice.listen(code()) : null;
      if (!live() || S.phase !== 'reply') return;
      if (heard) await sendReply(heard);
      else { log('🎤', 'Nothing heard', 'sys'); finish(true); }
    }

    async function sendReply(text) {
      if (S.phase !== 'reply' && S.phase !== 'menu' && S.phase !== 'speaking') return;
      Voice.stop();
      S.phase = 'speaking';
      log('Patient', `“${text}”`, 'me');
      const r = await api(`/api/calls/${S.call.id}/reply`, { method: 'POST', body: { text } });
      const LABEL = { took_it: 'Took it (no alert)', missed_dose: 'Missed dose', side_effect_or_problem: 'Problem / side effect',
        question_for_pharmacist: 'Question for pharmacist', other: 'Other message' };
      log('🧭', `Routed as: ${LABEL[r.category]}${r.alert_id ? ' → alert for the pharmacist with the transcript' : ''} (${r.source})`,
        r.alert_id ? 'alert' : 'sys');
      await say(r.say);
      finish(true);
    }
    $('.vp-type').addEventListener('submit', e => {
      e.preventDefault();
      const text = $('.vp-text').value.trim();
      if (!text || !S.call || S.phase === 'idle' || S.phase === 'ringing') return;
      $('.vp-text').value = '';
      if (S.phase !== 'reply') { toast('Press 1 or 2 first, then the patient can leave a message'); return; }
      sendReply(text);
    });

    function hangUp() {
      if (S.phase === 'idle') return;
      log('📵', S.phase === 'ringing' ? 'Declined' : 'Patient hung up', 'sys');
      finish(S.phase !== 'ringing');
    }

    async function finish(answered) {
      if (S.phase === 'idle') return;
      const call = S.call;
      const duration = answered ? (Date.now() - S.answeredAt) / 1000 : 0;
      S.phase = 'idle'; S.call = null;
      S.timers.forEach(t => { clearTimeout(t); clearInterval(t); }); S.timers = [];
      phone.ring(false);
      Voice.stop();
      $('.vp-type').hidden = true;
      phone.show({ title: answered ? 'Call ended' : 'Missed call', body: call ? call.caller : '',
        foot: answered ? `${Math.round(duration)} s` : '', mode: 'idle' });
      if (call) {
        const r = await api(`/api/calls/${call.id}/end`, { method: 'POST', body: { answered, duration_s: Math.round(duration) } });
        log('—', `Call ${r.status === 'completed' ? `ended after ${Math.round(duration)} s` : 'not answered'}`, 'sys');
      }
      setTimeout(poll, 1500);
    }

    // ---------------------------------------------------------------- lifecycle
    const iv = setInterval(() => (live() ? (S.phase === 'idle' && poll()) : clearInterval(iv)), POLL_MS);
    const onClock = () => { if (live() && S.phase === 'idle') poll(); };
    window.addEventListener('vaido:clock', onClock);
    const stopWatch = setInterval(() => {
      if (live()) return;
      clearInterval(stopWatch);
      window.removeEventListener('vaido:clock', onClock);
      phone.destroy();
      if (S.phase !== 'idle') finish(S.phase !== 'ringing');
    }, 1000);
    loadPatients();
    return { focus: () => phone.focus() };
  }

  return { mount };
})();

App.register('vphone', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    root.innerHTML = `<section class="staff"><h1>📞 Patient phone <small class="sim">simulated</small></h1>
      <p class="sub">A basic phone: no smartphone, no app. Calls ring here when the demo clock reaches them.
      Keyboard: digits press keys, Enter answers, Esc hangs up.</p><div id="vcall"></div></section>`;
    VCall.mount(root.querySelector('#vcall'), epoch).focus();
  },
});
