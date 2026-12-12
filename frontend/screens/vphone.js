/* Patient phone (simulated): the feature-phone widget + the call controller.
   The server decides when a call rings (demo clock); this screen answers it, speaks the script in the patient's
   language, sends keypresses, records an optional short voice reply, and keeps every call under 45 seconds.
   A transcript panel shows judges what was said and what the pharmacist will see. */
const VCall = (() => {
  const RING_TIMEOUT_S = 30;
  const POLL_MS = 2000;

  // family: a patient id. The phone then belongs to that patient's family member and rings only family alerts.
  function mount(el, epoch, { compact = false, family = null } = {}) {
    const { esc, api, toast } = App;
    let dead = false;  // a newer phone was mounted in the same place
    const live = () => !dead && App.alive(epoch);
    const I = Icon.svg;
    el.innerHTML = `
      <div class="vp ${compact ? 'compact' : ''}">
        <div class="vp-phone-wrap"><div class="vp-phone"></div>
          ${compact ? '' : `<span class="vp-kbd">${I('keyboard', 16)} Digits press keys, Enter answers, Esc hangs up</span>`}</div>
        <div class="vp-side">
          <div class="vp-head">
            ${family ? `<div class="v-field vp-owner"><span>Whose phone</span><b class="vp-owner-t">Family member</b></div>`
              : `<label class="v-field">Whose phone<select class="vp-pick" aria-label="Which patient's phone"></select></label>`}
            <span class="vp-next">${I('calendar', 18)}<span class="vp-next-t">Loading…</span></span>
            ${family ? '' : `<button type="button" class="btn secondary sm vp-missed">${I('phone', 16)} Give a missed call to the pharmacy</button>`}
          </div>
          <div class="vp-course" hidden></div>
          <div class="card">
            <div class="convo vp-log" role="log" aria-live="polite" aria-label="Call transcript" tabindex="0"></div>
            <form class="vp-type" hidden>
              <input class="v-input vp-text" autocomplete="off" aria-label="Type what the patient says" placeholder="Or type what the patient says: I feel dizzy after the tablet">
              <button class="btn primary sm" type="submit">Send</button>
            </form>
          </div>
        </div>
      </div>`;
    const $ = s => el.querySelector(s);
    const S = { pid: null, patient: null, call: null, phase: 'idle', answeredAt: 0, ringStart: 0, timers: [], busy: false, gen: 0,
      auto: null };  // auto: the Demo script's plan for the next call {keys, reply, miss, resolve}
    const phone = PhoneWidget.mount($('.vp-phone'), {
      label: 'Patient basic phone',
      onGreen: () => { if (S.phase === 'ringing') answer(); },
      onRed: () => hangUp(),
      onKey: k => keypress(k),
    });

    // ---------------------------------------------------------------- transcript
    // The call reads as a chat: Vaido on the left, the patient on the right, system events centred.
    function add(html, cls) {
      const row = document.createElement('div');
      row.className = cls;
      row.innerHTML = html;
      $('.vp-log').appendChild(row);
      $('.vp-log').scrollTop = 1e6;
    }
    const sayMsg = text => add(esc(text), 'msg vaido');
    const meMsg = text => add(esc(text), 'msg me');
    const keyMsg = k => add(`<kbd>${esc(k)}</kbd> Pressed ${esc(k)}`, 'msg keyp');
    const evt = (text, tone = '', icon = '') => add(`${icon ? I(icon, 14) : ''}${esc(text)}`, 'evt ' + tone);
    const lang = () => (S.patient ? S.patient.language : 'te');
    const code = () => App.langCode(lang());
    const fmtClock = iso => new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' });
    const fmtWhen = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const TYPE = { welcome: 'Welcome call', dose_check: 'Dose-check call', refill_due: 'Refill call', antibiotic_last_days: 'Antibiotic last-days call',
      refill_ready: 'Medicine-ready call', course_end: 'Course-end call', family_alert: 'Family alert call',
      callback: 'Call-back after a missed call', pharmacist_message: 'Message from the pharmacist' };
    // What each key did, for the transcript panel (judges read this; the patient only hears the call)
    const KEY_EVT = {
      callback: { 2: ['Medicines kept ready: added to the pickup queue', 'good', 'store'],
        3: ['Home delivery asked for: added to the pickup queue', 'good', 'pin'],
        4: ['Alert sent to the pharmacist: wants a call back', 'alert', 'bell'] },
      pharmacist_message: { 1: ['Understood the pharmacist\'s message', 'good', 'check'],
        4: ['Alert sent to the pharmacist: wants a call back', 'alert', 'bell'] },
      refill_due: { 1: ['Refill kept ready: added to the pickup queue', 'good', 'store'],
        2: ['Home delivery asked for: added to the pickup queue', 'good', 'pin'],
        3: ['Alert sent to the pharmacist: wants to talk about the refill', 'alert', 'bell'] },
    };

    // ---------------------------------------------------------------- patients
    async function loadPatients() {
      if (family) { S.pid = family; poll(); return; }
      await Staff.pharmacy();
      const { patients } = await api(`/api/patients?store_id=${Staff.storeId()}`);
      const sel = $('.vp-pick');
      if (!patients.length) {
        sel.innerHTML = '<option>No patients enrolled at this store</option>';
        phone.show({ title: 'No patients', body: 'Enrol a patient at the counter first.', mode: 'idle' });
        return;
      }
      const saved = S.want || +(localStorage.getItem('vaido.patient') || 0);
      S.want = null;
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
    // One request at a time; a poll asked for meanwhile (a clock jump) runs right after.
    async function poll() {
      if (!live() || !S.pid || S.busy) return;
      if (S.polling) { S.pollAgain = true; return; }
      S.polling = true;
      try { await pollOnce(); } finally {
        S.polling = false;
        if (S.pollAgain) { S.pollAgain = false; if (S.phase === 'idle') poll(); }
      }
    }
    async function pollOnce() {
      let d;
      try { d = await api(family ? `/api/family/phone/${S.pid}` : `/api/phone/${S.pid}`); } catch (e) { return; }
      if (!live()) return;
      S.patient = d.patient;
      phone.setClock(fmtClock(d.clock.now), d.clock.now);
      if (family) {
        $('.vp-owner-t').textContent = `${d.patient.name} · ${d.patient.phone}`;
        $('.vp-next-t').textContent = d.consent_active ? 'Rings only when Vaido raises a family alert' : 'Family alerts are off';
      } else $('.vp-next-t').textContent = d.consent_active
        ? (d.next_call ? `Next: ${TYPE[d.next_call.type] || d.next_call.type}, ${fmtWhen(d.next_call.scheduled_at)}` : 'No more calls scheduled')
        : 'Consent withdrawn: no calls';
      drawCourse();
      if (S.phase === 'idle') {
        if (d.call && d.call.real_phone) phone.show({ title: d.call.status === 'answered' ? 'On a real call' : 'Ringing a real phone',
          body: d.call.caller, foot: d.call.status === 'answered' ? "The patient is on the call on their own phone"
            : "This call rings the patient's own phone: answer it there", mode: 'idle' });
        else if (d.call && d.call.status === 'ringing') startRinging(d.call);
        else phone.show({ title: d.patient.name, body: '', foot: 'Waiting for a call', mode: 'idle' });
      }
    }

    // ---------------------------------------------------------------- antibiotic countdown (Phase 4)
    const STATE = { taken: ['ok', 'check', 'Took it'], missed: ['miss', 'x', 'Missed'], problem: ['prob', 'alert', 'Problem reported'],
      unknown: ['unk', '', 'No call'], pending: ['pend', '', 'Not yet'] };
    async function drawCourse() {
      if (family) return;
      const box = $('.vp-course');
      let d;
      try { d = await api(`/api/patients/${S.pid}/courses`); } catch (e) { return; }
      if (!live()) return;
      const co = d.courses.find(c => c.status === 'active') || d.courses[0];
      box.hidden = !co || compact;
      if (!co || compact) return;
      const head = co.status === 'active'
        ? `<b class="cd-big">Day ${co.day} <span>of ${co.of}</span></b>`
        : `<b class="cd-big ${co.status}">${co.status === 'completed' ? 'Course completed' : 'Course incomplete'}</b>`;
      const sub = co.status === 'active'
        ? (co.days_left === 0 ? 'Last day today' : co.days_left === 1 ? 'Last day tomorrow: the special call rings' : `${co.days_left} days left`)
        : (co.status === 'completed' ? 'Every day confirmed' : 'Pharmacist will call the patient');
      box.innerHTML = `
        <div class="card cd">
          <div class="cd-top">
            <span class="al-ic ${co.status === 'incomplete' || co.missed_days >= 2 ? 'danger' : 'brand'}">${I('pill', 20)}</span>
            <div><small>Antibiotic course, ${esc(co.medicine)}</small>${head}<span class="cd-sub">${esc(sub)}</span></div>
            ${co.missed_days ? `<span class="badge ${co.missed_days >= 2 ? 'danger' : 'accent'}">${co.missed_days} missed day${co.missed_days > 1 ? 's' : ''}${co.missed_alert ? ', pharmacist alerted' : ''}</span>` : ''}
          </div>
          <ol class="cd-days">${co.days.map(x => {
            const [cls, ic, label] = STATE[x.state] || STATE.pending;
            return `<li class="${cls} ${x.today ? 'today' : ''}" title="Day ${x.day}: ${label}"><span>${ic ? I(ic, 14) : ''}</span><small>Day ${x.day}</small></li>`;
          }).join('')}</ol>
          <p class="cd-note">${I('shield', 14)} The call repeats the doctor's instruction: take it exactly as prescribed, for ${co.of} days.</p>
        </div>`;
    }

    function startRinging(call) {
      S.call = call; S.phase = 'ringing'; S.ringStart = Date.now();
      phone.show({ title: 'Incoming call', body: call.caller, foot: 'Green answers, red declines', mode: 'ringing' });
      phone.ring(true);
      evt(`${TYPE[call.type] || call.type} from ${call.caller} is ringing`, '', 'phone');
      const t = setTimeout(() => {
        if (live() && S.phase === 'ringing' && S.call === call) { evt('No answer after 30 s', '', 'phoneOff'); finish(false); }
      }, RING_TIMEOUT_S * 1000);
      S.timers.push(t);
      if (S.auto) {
        const a = setTimeout(() => {
          if (!live() || S.phase !== 'ringing' || S.call !== call) return;
          if (S.auto.miss) { evt('Not answered (demo: the patient is away from the phone)', '', 'phoneOff'); finish(false); }
          else answer();
        }, S.auto.miss ? 3500 : 1800);
        S.timers.push(a);
      }
    }

    // ---------------------------------------------------------------- in call
    // Each say() owns a generation: a keypress starts a new one, so an interrupted sentence list stops.
    async function say(lines) {
      const g = ++S.gen;
      for (const item of lines.filter(Boolean)) {
        if (!live() || S.phase === 'idle' || g !== S.gen) return;
        const text = typeof item === 'string' ? item : item.text;
        phone.setBody(text);
        sayMsg(text);
        if (typeof item === 'string' || !item.audio) await Voice.speak(text, code());
        else await playClip(item.audio);
      }
    }

    // A family voice note recorded in their own voice (Phase 11): at most ~10 s, then the call goes on
    function playClip(url) {
      return new Promise(resolve => {
        const a = new Audio(url);
        const done = () => { clearTimeout(t); resolve(); };
        const t = setTimeout(() => { a.pause(); done(); }, 12000);
        a.onended = done; a.onerror = done;
        a.play().catch(done);
      });
    }

    async function answer() {
      phone.ring(false);
      S.phase = 'speaking'; S.answeredAt = Date.now();
      phone.show({ title: S.call.caller, body: '…', foot: '00:00', mode: 'incall' });
      const capTimer = setInterval(() => {
        if (!live() || S.phase === 'idle') return clearInterval(capTimer);
        const s = Math.floor((Date.now() - S.answeredAt) / 1000);
        phone.setFoot(`${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')} of 0:${S.call.max_seconds}`);
        if (s >= S.call.max_seconds) { evt(`${S.call.max_seconds} s limit reached, call ended`, '', 'clock'); finish(true); }
      }, 500);
      S.timers.push(capTimer);
      const a = await api(`/api/calls/${S.call.id}/answer`, { method: 'POST' });
      if (lang() !== 'en') evt('In English: ' + a.english.say.join(' ') + ' ' + a.english.menu);
      const lines = [...a.say, a.menu];
      if (a.voice_note) {
        const v = a.voice_note;
        evt(`Voice note from ${v.from}${v.relation ? ` (${v.relation})` : ''}, approved by the pharmacist`, 'good', 'mic');
        if (v.audio_url) lines[v.index] = { text: v.text, audio: v.audio_url };
      }
      say(lines).then(() => { if (S.phase === 'speaking') afterMenu(); });
      $('.vp-type').hidden = !!family;  // family calls have no voice-reply step
    }

    async function keypress(k) {
      if (!['speaking', 'menu'].includes(S.phase) || S.busy) return;
      S.gen++;
      Voice.stop();
      S.busy = true;
      keyMsg(k);
      let r;
      try { r = await api(`/api/calls/${S.call.id}/key`, { method: 'POST', body: { key: k } }); } finally { S.busy = false; }
      if (family) {
        if (k === '2') evt('Alert sent to the pharmacist: call the family member back', 'alert', 'bell');
        if (k === '9') evt('Family alerts stopped. The patient\'s own calls continue.', 'alert', 'x');
      } else {
        const special = (KEY_EVT[S.call.type] || {})[k];
        if (special && (r.say || []).length) evt(...special);
        else if (k === '2' && !KEY_EVT[S.call.type] && S.call.type !== 'refill_ready') evt('Alert sent to the pharmacist: reported a problem', 'alert', 'bell');
        if (k === '9') evt('Consent withdrawn: no more calls', 'alert', 'x');
      }
      S.phase = 'speaking';
      await say(r.say);
      if (!live() || S.phase === 'idle') return;
      if (r.then === 'menu') { await say([r.menu]); if (S.phase === 'speaking') afterMenu(); }
      else if (r.then === 'reply') await askReply(r.prompt);
      else finish(true);
    }

    // ---------------------------------------------------------------- Ask Vaido (Phase 10): she can just say it
    function afterMenu() {
      S.phase = 'menu';
      if (S.call && S.call.type === 'callback') helplineListen();
      autoKey();
    }
    async function helplineListen() {
      const call = S.call;
      if (S.auto) {
        if (!S.auto.ask && S.auto.hangup && !S.auto.keys.length) {   // demo: she heard what she needed
          setTimeout(() => { if (live() && S.phase === 'menu' && S.call === call) { evt('Hung up', '', 'phoneOff'); finish(true); } }, 1500);
          return;
        }
        if (!S.auto.ask) return;
        const text = S.auto.ask; S.auto.ask = null;
        await new Promise(r => setTimeout(r, 1200));
        if (live() && S.phase === 'menu' && S.call === call) sendAsk(text);
        return;
      }
      if ((S.asks || 0) >= 2 || !Voice.canListen()) return;
      evt('Listening: press a key or just say what you need', '', 'mic');
      const heard = await Voice.listen(code());
      if (heard && live() && S.phase === 'menu' && S.call === call) sendAsk(heard);
    }
    async function sendAsk(text) {
      if (!S.call || S.call.type !== 'callback' || !['menu', 'speaking'].includes(S.phase)) return;
      S.gen++;
      Voice.stop();
      S.phase = 'speaking'; S.asks = (S.asks || 0) + 1;
      meMsg(text);
      const r = await api(`/api/calls/${S.call.id}/ask`, { method: 'POST', body: { text } });
      if (!live() || S.phase === 'idle') return;
      if (r.intent) evt(`Vaido understood: ${r.label}`, r.alert_id ? 'alert' : 'good', r.alert_id ? 'bell' : 'check');
      await say(r.say);
      if (!live() || S.phase === 'idle') return;
      if (r.then === 'menu') { await say([r.menu]); if (S.phase === 'speaking') afterMenu(); }
      else finish(true);
    }
    if (!family) $('.vp-missed').addEventListener('click', () => missedCall());
    async function missedCall() {
      if (!S.pid || S.phase !== 'idle') { toast('Finish the current call first'); return null; }
      const who = S.patient ? S.patient.pharmacy_name : 'the pharmacy';
      phone.show({ title: 'Calling…', body: who, foot: 'Rings once, then cut', mode: 'idle' });
      evt(`Missed call to ${who}: it rang once and was cut. No charge to the patient.`, '', 'phone');
      let r;
      try { r = await api(`/api/phone/${S.pid}/missed-call`, { method: 'POST' }); }
      catch (e) {
        if (e.status !== 409) throw e;
        evt('A call from the pharmacy is ringing now: answer that one first', '', 'phone');
        poll();
        return null;
      }
      setTimeout(() => { if (live() && S.phase === 'idle') poll(); }, (r.rings_in_s || 0) * 1000 + 400);
      return r;
    }

    async function askReply(prompt) {
      await say([prompt]);
      if (!live() || S.phase === 'idle') return;
      S.phase = 'reply';
      if (S.auto) {
        const text = S.auto.reply;
        await new Promise(r => setTimeout(r, 900));
        if (!live() || S.phase !== 'reply') return;
        if (text) return sendReply(text);
        evt('No message left', '', 'mic');
        return finish(true);
      }
      phone.setBody('Speak now…');
      evt('Listening for a short message. You can also type it below.', '', 'mic');
      const heard = Voice.canListen() ? await Voice.listen(code()) : null;
      if (!live() || S.phase !== 'reply') return;
      if (heard) await sendReply(heard);
      else { evt('Nothing heard', '', 'mic'); finish(true); }
    }

    async function sendReply(text) {
      if (S.phase !== 'reply' && S.phase !== 'menu' && S.phase !== 'speaking') return;
      Voice.stop();
      S.phase = 'speaking';
      meMsg(text);
      const r = await api(`/api/calls/${S.call.id}/reply`, { method: 'POST', body: { text } });
      const LABEL = { took_it: 'Took it', missed_dose: 'Missed dose', side_effect_or_problem: 'Problem / side effect',
        question_for_pharmacist: 'Question for pharmacist', other: 'Other message' };
      evt(r.alert_id ? `${LABEL[r.category]}: sent to the pharmacist with what the patient said` : `${LABEL[r.category]}: no alert needed`,
        r.alert_id ? 'alert' : 'good', r.alert_id ? 'bell' : 'check');
      await say(r.say);
      finish(true);
    }
    $('.vp-type').addEventListener('submit', e => {
      e.preventDefault();
      const text = $('.vp-text').value.trim();
      if (!text || !S.call || S.phase === 'idle' || S.phase === 'ringing') return;
      $('.vp-text').value = '';
      if (S.call.type === 'callback' && S.phase !== 'reply') { sendAsk(text); return; }
      if (S.phase !== 'reply') { toast('Press 1 or 2 first, then the patient can leave a message'); return; }
      sendReply(text);
    });

    function hangUp() {
      if (S.phase === 'idle') return;
      evt(S.phase === 'ringing' ? 'Declined' : 'Patient hung up', '', 'phoneOff');
      finish(S.phase !== 'ringing');
    }

    async function finish(answered) {
      if (S.phase === 'idle') return;
      const call = S.call;
      const duration = answered ? (Date.now() - S.answeredAt) / 1000 : 0;
      S.phase = 'idle'; S.call = null; S.asks = 0;
      S.timers.forEach(t => { clearTimeout(t); clearInterval(t); }); S.timers = [];
      phone.ring(false);
      Voice.stop();
      $('.vp-type').hidden = true;
      phone.show({ title: answered ? 'Call ended' : 'Missed call', body: call ? call.caller : '',
        foot: answered ? `${Math.round(duration)} s` : '', mode: 'idle' });
      if (call) {
        const r = await api(`/api/calls/${call.id}/end`, { method: 'POST', body: { answered, duration_s: Math.round(duration) } });
        evt(r.status === 'completed' ? `Call ended after ${Math.round(duration)} s` : 'Call not answered', r.status === 'completed' ? 'good' : '');
      }
      if (S.auto) { const done = S.auto.resolve; S.auto = null; setTimeout(() => done(call), 600); }
      setTimeout(poll, 1500);
    }

    // ---------------------------------------------------------------- Demo script autopilot
    function autoKey() {
      if (!S.auto || !S.auto.keys.length || S.phase !== 'menu') return;
      const k = S.auto.keys.shift();
      setTimeout(() => { if (live() && S.phase === 'menu') keypress(k); }, 1100);
    }
    // Plan the next call: {keys: ['1'], reply: 'text', miss: false}. Resolves when that call ends.
    function autopilot(plan) {
      return new Promise((resolve, reject) => {
        S.auto = { keys: [], reply: null, miss: false, ask: null, ...plan, resolve };
        const guard = setTimeout(() => { if (S.auto && S.auto.resolve === resolve) { S.auto = null; reject(new Error('no_call')); } }, 90000);
        S.timers.push(guard);
        if (S.phase === 'idle') poll();
        else if (S.phase === 'ringing') setTimeout(() => { if (live() && S.phase === 'ringing') (plan.miss ? finish(false) : answer()); }, 1500);
      });
    }
    async function select(pid) {
      if (S.phase !== 'idle') hangUp();
      try { localStorage.setItem('vaido.patient', String(pid)); } catch (e) { /* ok */ }
      if (family) { S.pid = pid; return poll(); }
      $('.vp-log').innerHTML = '';
      S.want = pid;
      await loadPatients();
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
    return { focus: () => phone.focus(), autopilot, select, missedCall, pid: () => S.pid, destroy: () => { dead = true; } };
  }

  return { mount };
})();

App.register('vphone', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    root.innerHTML = `<div class="page-head"><div>
        <h1>Patient phone <span class="badge neutral">Simulated</span></h1>
        <p>A basic phone: no smartphone, no app. Calls ring here when demo time reaches them.</p></div></div>
      <div id="vcall"></div>`;
    VCall.mount(root.querySelector('#vcall'), epoch).focus();
  },
});
