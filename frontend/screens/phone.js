/* Basic-phone mode: the 8 PM check-in as an incoming voice call. Voice first; keypad fallback
   (1 = yes, 2 = no, 9 = end). Shows Vaido works for patients without a smartphone (IVR-style). */
App.register('phone', {
  fullscreen: true,
  async render(root, epoch) {
    const { t, esc } = App;
    const avatar = App.avatar();
    const HANDSET = '<svg viewBox="0 0 24 24" width="40" height="40" aria-hidden="true"><path fill="#fff" d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z"/></svg>';
    const live = () => App.alive(epoch) && !ended;
    let ended = false, waiter = null, ringTimer = null, clock = null;

    // ---- sounds: ringtone + real DTMF key tones
    let actx;
    const ac = () => (actx = actx || new (window.AudioContext || window.webkitAudioContext)());
    function dual(f1, f2, dur, gain = 0.06) {
      try {
        const c = ac(), g = c.createGain(), t0 = c.currentTime;
        g.gain.setValueAtTime(gain, t0); g.gain.setValueAtTime(0, t0 + dur);
        g.connect(c.destination);
        [f1, f2].forEach(f => { const o = c.createOscillator(); o.frequency.value = f; o.connect(g); o.start(t0); o.stop(t0 + dur); });
      } catch (e) { /* sound optional */ }
    }
    const DTMF = { 1: [697, 1209], 2: [697, 1336], 3: [697, 1477], 4: [770, 1209], 5: [770, 1336], 6: [770, 1477],
      7: [852, 1209], 8: [852, 1336], 9: [852, 1477], '*': [941, 1209], 0: [941, 1336], '#': [941, 1477] };
    const ring = () => { dual(440, 480, 0.4); setTimeout(() => dual(440, 480, 0.4), 550); };

    // ---- screen 1: incoming call
    root.innerHTML = `
      <section class="call ringing">
        <div class="call-top">📞 ${esc(t('basic_phone'))}</div>
        <div class="call-av">${avatar}</div>
        <div class="call-name">Vaido</div>
        <div class="call-sub">${esc(t('calling'))}</div>
        <div class="call-actions">
          <button class="call-btn decline" id="decline" aria-label="${esc(t('decline_call'))}">${HANDSET}</button>
          <button class="call-btn answer" id="answer" aria-label="${esc(t('answer_call'))}">${HANDSET}</button>
        </div>
        <div class="call-actions-l"><span>${esc(t('decline_call'))}</span><span>${esc(t('answer_call'))}</span></div>
      </section>`;
    ring();
    ringTimer = setInterval(() => (App.alive(epoch) ? ring() : clearInterval(ringTimer)), 3000);
    root.querySelector('#decline').addEventListener('click', () => { clearInterval(ringTimer); App.go('family'); });
    root.querySelector('#answer').addEventListener('click', () => { clearInterval(ringTimer); inCall(); });

    // ---- screen 2: in call
    function inCall() {
      const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#'];
      root.innerHTML = `
        <section class="call">
          <div class="call-top">📞 Vaido · <span id="clock">00:00</span></div>
          <div class="call-av small">${avatar}</div>
          <div class="call-caption" id="cap"></div>
          <div class="call-heard" id="heard"></div>
          <div class="keypad">${keys.map(k => `<button class="key" data-k="${k}">${k}</button>`).join('')}</div>
          <button class="call-btn decline end" id="end" aria-label="${esc(t('end_call'))}">${HANDSET}</button>
        </section>`;
      const started = Date.now();
      clock = setInterval(() => {
        if (!App.alive(epoch)) return clearInterval(clock);
        const s = Math.floor((Date.now() - started) / 1000);
        const el = root.querySelector('#clock');
        if (el) el.textContent = `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
      }, 500);
      root.querySelectorAll('[data-k]').forEach(b => b.addEventListener('click', () => {
        const k = b.dataset.k;
        dual(...DTMF[k], 0.15);
        if (waiter && waiter.keys[k]) { const w = waiter; waiter = null; Voice.stop(); w.resolve(w.keys[k]); }
      }));
      root.querySelector('#end').addEventListener('click', hangUp);
      script().catch(e => { console.error(e); hangUp(); });
    }

    const cap = txt => { const el = root.querySelector('#cap'); if (el) el.textContent = txt; };
    const heard = txt => { const el = root.querySelector('#heard'); if (el) el.textContent = txt ? `🗣️ “${txt}”` : ''; };
    const say = async txt => { cap(txt); if (live()) await App.speak(txt); };
    const waitKey = keys => new Promise(resolve => {
      waiter = { keys, resolve };
      root.querySelectorAll('[data-k]').forEach(b => b.classList.toggle('hot', !!keys[b.dataset.k]));  // light up valid keys
    });

    /* One turn: voice OR keypad, whichever comes first. Two voice misses -> keypad only. */
    async function ask(prompt, expect, keys, context = {}) {
      if (prompt) {
        const k = await Promise.race([say(prompt).then(() => null), waitKey(keys)]);
        if (k) return { intent: k, via: 'key' };
      }
      for (let i = 0; i < 2 && live(); i++) {
        const r = await Promise.race([
          App.listenAndUnderstand(expect, context).then(x => ({ ...x, via: 'voice' })),
          waitKey(keys).then(k => ({ intent: k, via: 'key' })),
        ]);
        if (!live()) return { intent: 'aborted' };
        if (r.via === 'key') return r;
        heard(r.text || '');
        const ok = expect === 'question' ? !['unclear', 'empty'].includes(r.intent) : Object.values(keys).includes(r.intent);
        if (ok) return r;
        if (i === 0) await say(App.phrase('not_caught'));
      }
      if (!live()) return { intent: 'aborted' };
      cap(App.phrase('phone_keys_yesno'));
      return { intent: await waitKey(keys), via: 'key' };
    }

    async function script() {
      const lang = App.state.lang;
      const data = await App.api(`/api/schedule/now?time=20:00&lang=${lang}`);
      const yn = { 1: 'yes', 2: 'no' };
      // 1) the 8 PM check-in
      let r = await ask(`${data.text} ${App.phrase('phone_keys_yesno')}`, 'yes_no', { ...yn, '*': 'repeat' });
      while (r.intent === 'repeat' && live()) r = await ask(data.text, 'yes_no', { ...yn, '*': 'repeat' });
      if (!live()) return;
      let status = r.intent === 'yes' ? 'taken' : 'missed';
      if (r.via === 'voice') {   // misheard speech is the risk: confirm, "no" flips
        const c = await ask(`${data.followups[status === 'taken' ? 'confirm_taken' : 'confirm_missed']} ${App.phrase('phone_keys_yesno')}`, 'yes_no', yn);
        if (!live()) return;
        if (c.intent === 'no') status = status === 'taken' ? 'missed' : 'taken';
      }
      if (data.doses.length) {
        await App.api(`/api/dose-log?lang=${lang}`, { method: 'POST',
          body: { medicine_ids: data.doses.map(d => d.id), status, time: '20:00' } });
      }
      if (status === 'taken') App.ting();
      await say(data.followups[status === 'taken' ? 'logged_taken' : 'logged_missed']);
      if (!live()) return;
      // 2) one question by voice
      const q = await ask(App.phrase('phone_question'), 'question', { 9: 'end' });
      if (live() && q.intent !== 'end' && q.intent !== 'aborted') {
        let a = await App.api('/api/answer', { method: 'POST', body: {
          intent: q.intent, lang, medicine_id: q.medicine_id, candidates: q.candidates, slot: q.slot } });
        if (a.clarify && live()) {
          const keyMap = Object.fromEntries(a.clarify.map((id, i) => [String(i + 1), 'med:' + id]));
          const opts = a.options.map((m, i) => `${i + 1}: ${m.look}`).join(', ');
          const c = await ask(`${a.text} ${opts}.`, 'choose_medicine', keyMap, { candidates: a.clarify });
          const id = c.medicine_id || (c.intent || '').replace('med:', '');
          if (live() && a.clarify.includes(id)) {
            a = await App.api('/api/answer', { method: 'POST', body: { intent: q.intent, lang, medicine_id: id } });
          }
        }
        if (live() && !a.clarify) await say(a.text);
      }
      if (live()) await say(App.phrase('phone_bye'));
      hangUp();
    }

    function hangUp() {
      if (ended) return;
      ended = true;
      clearInterval(clock); clearInterval(ringTimer);
      Voice.stop();
      dual(480, 620, 0.25);
      if (!App.alive(epoch)) return;
      root.innerHTML = `
        <section class="call ended">
          <div class="call-av small">${avatar}</div>
          <div class="call-name">${esc(t('call_ended'))}</div>
          <div class="stack" style="width:100%;max-width:340px">
            ${App.btn({ label: t('call_again'), icon: '📞', cls: 'teal', attrs: 'id="again"' })}
            ${App.btn({ label: t('family'), icon: '👪', cls: 'ghost', attrs: 'id="fam"' })}
          </div>
        </section>`;
      root.querySelector('#again').addEventListener('click', () => App.render('phone'));
      root.querySelector('#fam').addEventListener('click', () => App.go('family'));
    }
  },
});
