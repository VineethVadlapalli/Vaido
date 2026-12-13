/* Help: Vaido support for pharmacy staff. An AI agent answers from Vaido's written guide (it never makes up an
   answer); anything it can't answer becomes a ticket for the Vaido team (Support desk). Two ways in: the chat, or
   "Call me", where the same agent talks (on screen in this demo). */
App.register('help', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api, toast } = App;
    const I = Icon.svg;
    const VAIDO_MIC = false;   // for now staff speak through Wispr Flow; set true to bring Vaido's own mic back
    await Staff.pharmacy();
    if (!App.alive(epoch)) return;
    const store = Staff.store() || {};
    const guide = await api('/api/support/guide').catch(() => ({ articles: [] }));
    if (!App.alive(epoch)) return;
    const STARTERS = ['no_call', 'enrol', 'edit_patient', 'refills', 'shop_names', 'price'];
    const starters = STARTERS.map(id => guide.articles.find(a => a.id === id)).filter(Boolean);
    const who = store.pharmacist_name ? ` ${store.pharmacist_name}` : '';

    root.innerHTML = `
      <div class="page-head"><div><h1>Help</h1>
        <p>Ask Vaido support anything about using Vaido: type it, tap the mic, or dictate with Wispr Flow.</p></div></div>
      <div class="help-grid">
        <section class="card help-chat" aria-label="Ask Vaido support">
          <div class="card-h"><span class="ri-sm">${I('message', 18)}</span><h2>Ask Vaido support</h2><span class="aside">AI agent</span></div>
          <div class="convo help-log" id="hpLog" role="log" aria-live="polite" aria-label="Support conversation" tabindex="0"></div>
          <div class="help-starters" role="group" aria-label="Common questions">${starters.map(a =>
            `<button type="button" class="chip-btn" data-q="${esc(a.title)}">${esc(a.title)}</button>`).join('')}</div>
          <form class="help-ask" id="hpForm">
            <button type="button" class="icon-btn" id="hpMic" aria-label="Speak your question" title="Speak your question" ${VAIDO_MIC ? '' : 'style="display:none"'}>${I('mic', 20)}</button>
            <input class="v-input" id="hpText" maxlength="500" autocomplete="off" aria-label="Your question"
              placeholder="Dictate with Wispr Flow, or type: why didn't my patient get a call?">
            <button class="btn primary sm" type="submit">${I('arrowRight', 16)} Ask</button>
          </form>
          <p class="hint help-note">Answers come only from Vaido's written guide, so the agent never makes one up. If it can't
            answer, it raises a ticket for the Vaido team. It never advises on medicines.</p>
        </section>
        <section class="card help-call" aria-label="Support call">
          <div class="card-h"><span class="ri-sm">${I('phone', 18)}</span><h2>Or get a call</h2></div>
          <div class="card-b" id="hpCall"></div>
        </section>
      </div>`;

    const $ = s => root.querySelector(s);
    // Wispr Flow types a whole sentence at once: when text arrives in one burst, send it after a short pause.
    // Typing key by key never sends on its own (press Enter or Ask).
    function wisprSend(input, send) {
      let last = input.value.length, t;
      input.addEventListener('input', () => {
        const jump = input.value.length - last;
        last = input.value.length;
        clearTimeout(t);
        if (jump >= 8) t = setTimeout(() => { if (input.value.trim()) send(); }, 900);
      });
    }
    wisprSend($('#hpText'), () => $('#hpForm').requestSubmit());
    const log = $('#hpLog');
    const ask = (text, channel = 'chat') => api('/api/support/ask', { method: 'POST', body: { text, store_id: Staff.storeId(), channel } });

    function add(box, cls, html) {
      const d = document.createElement('div');
      d.className = 'msg ' + cls;
      d.innerHTML = html;
      box.appendChild(d);
      box.scrollTop = box.scrollHeight;
      return d;
    }
    function answerHtml(r) {
      let h = r.ticket_id ? `<b class="help-ticket">${I('box', 14)} Ticket #${r.ticket_id} for the Vaido team</b>` : '';
      h += esc(r.answer);
      if (r.related) h += `<span class="en">Meanwhile, this may help: ${esc(r.related.answer)}</span>`;
      if (r.link) h += `<a class="help-link" href="#${esc(r.link[0])}">${esc(r.link[1])} ${I('arrowRight', 14)}</a>`;
      return h;
    }

    add(log, 'vaido', `Namaskaram${esc(who)}. I'm Vaido support's AI agent. Ask me how to do anything in Vaido.`);

    async function chat(text) {
      text = (text || '').trim();
      if (!text) return;
      add(log, 'me', esc(text));
      const wait = add(log, 'vaido help-wait', '…');
      try {
        const r = await ask(text);
        if (!App.alive(epoch)) return;
        wait.classList.remove('help-wait');
        wait.innerHTML = answerHtml(r);
        log.scrollTop = log.scrollHeight;
        if (r.ticket_id) Staff.refreshInboxCount();
      } catch (e) {
        wait.classList.remove('help-wait');
        wait.textContent = 'Could not reach Vaido support. Please try again.';
      }
    }

    $('#hpForm').addEventListener('submit', e => {
      e.preventDefault();
      const input = $('#hpText');
      const text = input.value;
      input.value = '';
      chat(text);
    });
    root.querySelectorAll('[data-q]').forEach(b => b.addEventListener('click', () => chat(b.dataset.q)));

    let listening = false;
    $('#hpMic').addEventListener('click', async () => {
      if (!Voice.canListen()) { toast('No microphone here: type the question, or dictate with Wispr Flow'); return; }
      if (listening) { Voice.stop(); return; }
      listening = true;
      $('#hpMic').classList.add('on');
      const text = await Voice.listen('en-IN', { mode: 'codemix', autoLang: true });
      listening = false;
      if (!App.alive(epoch)) return;
      $('#hpMic').classList.remove('on');
      if (text) chat(text);
    });

    // ---------------------------------------------------------------- "Call me": the same agent, by voice
    const box = $('#hpCall');
    let active = false, turnResolve = null, micTry = null, queued = null, started = 0, timer = null, asked = 0, tickets = [];

    function idle(summary = '') {
      active = false;
      clearInterval(timer);
      box.innerHTML = `
        ${summary ? `<p class="help-sum">${summary}</p>` : ''}
        <p class="hint flush">Vaido support's AI agent calls you; you answer by speaking with Wispr Flow. In this demo the
          call rings here on screen; a real phone call-back comes with real calls.</p>
        <button type="button" class="btn primary" id="hpCallBtn">${I('phone', 18)} Call me</button>`;
      box.querySelector('#hpCallBtn').addEventListener('click', ring);
    }

    function ring() {
      box.innerHTML = `
        <div class="hc-ring" role="status"><span class="hc-ic">${I('phone', 26)}</span>
          <div><b>Vaido support is calling…</b><small>AI support agent</small></div></div>
        <div class="hc-btns"><button type="button" class="btn answer" id="hcAns">${I('phone', 18)} Answer</button>
          <button type="button" class="btn quiet" id="hcDec">${I('phoneOff', 18)} Decline</button></div>`;
      App.ting();
      box.querySelector('#hcAns').addEventListener('click', answer);
      box.querySelector('#hcDec').addEventListener('click', () => idle());
    }

    async function answer() {
      active = true;
      queued = null;
      asked = 0;
      tickets = [];
      started = Date.now();
      box.innerHTML = `
        <div class="hc-on"><span class="hc-ic on">${I('phone', 20)}</span><div><b>On a call with Vaido support</b>
          <small id="hcTime">0:00</small></div>
          <button type="button" class="btn danger sm" id="hcEnd">${I('phoneOff', 16)} End call</button></div>
        <p class="hc-state" id="hcState" role="status"></p>
        <div class="convo hc-log" id="hcLog" role="log" aria-live="polite" aria-label="Call transcript" tabindex="0"></div>
        <form class="help-ask" id="hcForm">
          <button type="button" class="icon-btn" id="hcMic" aria-label="Speak" title="Speak" ${VAIDO_MIC ? '' : 'style="display:none"'}>${I('mic', 20)}</button>
          <input class="v-input" id="hcText" maxlength="500" autocomplete="off"
          aria-label="What you would say" placeholder="Hold your Wispr Flow key and speak, or type"><button class="btn secondary sm" type="submit">Say it</button></form>`;
      wisprSend(box.querySelector('#hcText'), () => box.querySelector('#hcForm').requestSubmit());
      const clock = box.querySelector('#hcTime');
      timer = setInterval(() => {
        const s = Math.round((Date.now() - started) / 1000);
        clock.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
      }, 1000);
      box.querySelector('#hcEnd').addEventListener('click', hangUp);
      box.querySelector('#hcMic').addEventListener('click', () => { if (turnResolve && micTry) micTry(); });
      box.querySelector('#hcForm').addEventListener('submit', e => {
        e.preventDefault();
        const input = box.querySelector('#hcText');
        const text = input.value.trim();
        input.value = '';
        if (!text) return;
        if (turnResolve) { const r = turnResolve; turnResolve = null; Voice.stop(); r(text); }
        else { queued = text; Voice.stop(); }   // typed while the agent was speaking: it stops and answers this next
      });
      await converse();
    }

    const callLog = () => box.querySelector('#hcLog');
    const state = t => { const el = box.querySelector('#hcState'); if (el) el.textContent = t; };
    const live = () => active && App.alive(epoch);

    async function say(text) {
      if (!live()) return;
      add(callLog(), 'vaido', esc(text));
      state('Vaido support is speaking…');
      await Voice.speak(text, 'en-IN');
    }

    // Silence never ends the call: the agent waits for typing, or for the mic button to try listening again.
    function hear() {
      if (queued) { const t = queued; queued = null; return Promise.resolve(t); }
      return new Promise(resolve => {
        turnResolve = resolve;
        micTry = () => {
          if (!VAIDO_MIC) {
            state('Your turn: hold your Wispr Flow key and speak into the box below, or type.');
            const box2 = box.querySelector('#hcText');
            if (box2) box2.focus();
            return;
          }
          if (!Voice.canListen()) { state('Type what you would say below.'); return; }
          state('Your turn: speak now, or type below.');
          Voice.listen('en-IN', { mode: 'codemix', autoLang: true }).then(t => {
            if (turnResolve !== resolve) return;
            if (t) { turnResolve = null; resolve(t); return; }
            if (live()) state("I didn't hear anything. Type below, or tap the mic to speak again.");
          });
        };
        micTry();
      });
    }

    async function converse() {
      await say(`Namaskaram${who}, this is Vaido support. What can I help you with?`);
      for (let turn = 0; turn < 8 && live(); turn++) {
        const heard = await hear();
        if (!live() || !heard) return;
        add(callLog(), 'me', esc(heard));
        state('Looking it up…');
        let r;
        try { r = await ask(heard, 'call'); } catch (e) { await say('Sorry, I could not reach the guide. Please try the chat.'); break; }
        if (!live()) return;
        asked++;
        if (r.ticket_id) { tickets.push(r.ticket_id); Staff.refreshInboxCount(); }
        await say(r.answer);
        if (!live()) return;
        await say('Anything else?');
      }
      if (live()) { await say('Thank you for calling Vaido support. Goodbye.'); hangUp(); }
    }

    function hangUp() {
      if (!active) return;
      active = false;
      Voice.stop();
      if (turnResolve) { const r = turnResolve; turnResolve = null; r(null); }
      const s = Math.round((Date.now() - started) / 1000);
      const len = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
      idle(`Call ended after ${len}.` + (asked ? ` ${asked} question${asked === 1 ? '' : 's'}` +
        (tickets.length ? `; ticket${tickets.length > 1 ? 's' : ''} ${tickets.map(t => '#' + t).join(', ')} raised for the Vaido team.` : ', all answered.') : ''));
    }

    idle();
  },
});
