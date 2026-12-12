/* Demo mode: a staff screen on the left, the patient's basic phone on the right, so judges see both sides.
   The Demo script on top walks the finale story in order, one click per step. Every step uses the real screens
   and the real API (counter form, demo clock, phone calls, pickups); the phone's autopilot only answers and
   presses the keys the presenter would press. */
const DIZZY_TE = 'బీపీ మాత్ర వేసుకున్న తర్వాత తల తిరుగుతోంది';  // "I feel dizzy after the BP tablet"
// What the pharmacist says at the counter (hands-free), as Wispr Flow would type it: English and Telugu mixed.
// backend/cache_demo_audio.py pre-caches Vaido's replies to exactly these lines; keep them in step.
const COUNTER_SAYS = [
  'Metformin 500, 1-0-1, after food, regular. Amlodipine 5, రాత్రి ఒకటి, భోజనం తర్వాత, regular, 60 tablets.',
  'confirm',
  'Patient Lakshmamma, phone 98480 22338, Telugu, basic phone, 60 plus. Son Suresh, 98450 12345.',
];
const PATIENT_SAYS = 'అవును';  // "yes", when Vaido asks her consent in Telugu
// Phase 10 (keep in step with backend/cache_demo_audio.py)
const ASK_TE = 'నా మందులు ఎప్పుడు వేసుకోవాలి?';  // "When should I take my medicines?" on her call-back
const PHARMACIST_REPLY = 'Please come to the shop tomorrow morning. I will check your BP. Bring your tablets with you.';
// Phase 11: her son's voice note (typed here, so the demo never fakes his voice; a real one is recorded on his phone)
const NOTE_TE = 'అమ్మా, నేను సురేష్. మందులు సమయానికి వేసుకో. ఆదివారం ఫోన్ చేస్తాను.';

App.register('demo', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api, toast } = App;
    const I = Icon.svg;
    const saved = localStorage.getItem('vaido.demoLeft') || 'inbox';
    const wait = ms => new Promise(r => setTimeout(r, ms));
    const live = () => App.alive(epoch);
    let step = +(localStorage.getItem('vaido.demoStep') || 0);
    let busy = false;
    let story = null;

    const STEPS = [
      { title: 'The pharmacist speaks, Vaido fills the form', sub: 'English + Telugu, read back, "confirm". No typing.', left: 'counter', run: speakStep },
      { title: '"Tell the patient": consent and schedule in Telugu', sub: 'She says అవును, hears her schedule, "enrol"', left: 'counter', run: enrolStep },
      { title: 'She forgets: a missed call, and she asks in Telugu', sub: 'Vaido calls back and reads only her confirmed schedule', left: 'inbox', run: askStep },
      { title: 'Her son sends a voice note; the pharmacist approves it', sub: 'A greeting only. It plays on her dose-check calls', left: 'family', run: noteStep },
      { title: '+1 day: dose-check call with her son\'s note, she presses 1', sub: 'The pharmacy is named first, then his words', left: 'inbox', run: () => call({ action: 'days', days: 1 }, { keys: ['1'] }) },
      { title: '+6 days: she presses 2, says she feels dizzy', sub: 'An alert lands in the pharmacist\'s inbox', left: 'inbox', run: () => call({ action: 'days', days: 6 }, { keys: ['2'], reply: DIZZY_TE }) },
      { title: 'The pharmacist replies in English; she hears Telugu', sub: 'Back-translation checked before it is sent', left: 'inbox', run: replyStep },
      { title: 'Refill date: refill call, she presses 1', sub: 'The order appears in the pickup queue', left: 'pickups', run: () => call({ action: 'next_call', patient_id: story.lakshmamma.id, call_type: 'refill_due' }, { keys: ['1'] }) },
      { title: 'Pharmacist packs it: "ready" call', sub: 'She presses 1', left: 'pickups', run: readyStep },
      { title: 'She collects it', sub: 'A refill kept, counted in rupees', left: 'pickups', run: collectStep },
      { title: 'Ramesh: antibiotic last-day call in Kannada', sub: 'Take exactly as prescribed, for 5 days', left: 'inbox', run: rameshStep },
      { title: 'She misses two calls: her son gets a family alert', sub: 'He presses 2: the pharmacist will call him', left: 'inbox', run: familyStep },
      { title: 'Owner: closing briefing in Telugu, and the payback', sub: 'Refills brought back in rupees, against the plan price', left: 'owner', run: ownerStep },
    ];

    root.innerHTML = `
      <section class="card ds" aria-label="Demo script">
        <div class="ds-head">
          <div><h1 class="ds-title">${I('clapper', 22)} Demo script</h1>
            <p>The finale story in order, one click per step. Uses demo data only.</p>
            <label class="ds-tc"><input type="checkbox" id="dsTime" ${(() => { try { return localStorage.getItem('vaido.timectl') === '1'; } catch (e) { return false; } })() ? 'checked' : ''}>
              <span>Show the time controls on this device <small>(for testing on your own: jump to the next call without waiting; the steps here move time by themselves)</small></span></label>
            <p class="hint flush ds-public" hidden>This is a shared public demo with made-up data: other people may be using it right now. Press <b>Start / reset demo</b> to begin from step 1.</p></div>
          <div class="ds-actions">
            <button class="btn secondary sm" id="dsStart">${I('refresh', 16)} Start / reset demo</button>
            <button class="btn primary" id="dsNext"></button>
          </div>
        </div>
        <ol class="ds-steps">${STEPS.map((s, i) => `
          <li><button type="button" data-step="${i}"><span class="ds-n">${i + 1}</span><span class="ds-t"><b>${esc(s.title)}</b><small>${esc(s.sub)}</small></span></button></li>`).join('')}
        </ol>
      </section>
      <section class="demo-split">
        <div class="demo-left">
          <div class="filters demo-pick" role="group" aria-label="Left side">
            <button class="chip-btn" data-left="counter">${I('counter', 18)} Counter</button>
            <button class="chip-btn" data-left="inbox">${I('bell', 18)} Alerts</button>
            <button class="chip-btn" data-left="pickups">${I('store', 18)} Pickups</button>
            <button class="chip-btn" data-left="family">${I('users', 18)} Family</button>
            <button class="chip-btn" data-left="owner">${I('chart', 18)} Shop owner</button>
          </div>
          <div id="demoLeft"></div>
        </div>
        <div class="demo-right"><p class="phone-title">${I('phone', 18)} <span id="phoneWho">Patient's basic phone</span></p><div id="demoPhone"></div></div>
      </section>`;
    const $ = s => root.querySelector(s);
    api('/api/config').then(c => { if (c && c.public_demo && $('.ds-public')) $('.ds-public').hidden = false; }).catch(() => {});
    $('#dsTime').addEventListener('change', e => {
      try { if (e.target.checked) localStorage.setItem('vaido.timectl', '1'); else localStorage.removeItem('vaido.timectl'); } catch (x) { /* ok */ }
      document.querySelector('#clockbar').hidden = !e.target.checked;
      if (e.target.checked) Staff.loadClock();
    });

    // ---------------------------------------------------------------- panes
    let current = null;
    async function left(name) {
      current = name;
      try { localStorage.setItem('vaido.demoLeft', name); } catch (e) { /* ok */ }
      root.querySelectorAll('[data-left]').forEach(b => b.classList.toggle('on', b.dataset.left === name));
      await App.screens[name].render($('#demoLeft'), epoch);
    }
    root.querySelectorAll('[data-left]').forEach(b => b.addEventListener('click', () => left(b.dataset.left)));
    let phone = null;
    function mountPhone(family = null) {
      $('#phoneWho').textContent = family ? 'Her son\'s phone (family alerts)' : 'Patient\'s basic phone';
      if (phone) phone.destroy();
      phone = VCall.mount($('#demoPhone'), epoch, family ? { compact: true, family } : { compact: true });
      return phone;
    }

    // ---------------------------------------------------------------- the script
    function drawSteps() {
      root.querySelectorAll('[data-step]').forEach(b => {
        const i = +b.dataset.step;
        b.classList.toggle('done', i < step);
        b.classList.toggle('now', i === step);
        b.disabled = busy || !story || !story.seeded || i !== step;
        b.setAttribute('aria-current', i === step ? 'step' : 'false');
      });
      const next = $('#dsNext');
      next.disabled = busy || !story || !story.seeded || step >= STEPS.length;
      next.innerHTML = busy ? 'Running…' : !story || !story.seeded ? 'Press Start first'
        : step >= STEPS.length ? `${I('check', 18)} Story done` : `${I('play', 18)} Step ${step + 1}: ${esc(STEPS[step].title)}`;
    }
    function setStep(n) {
      step = n;
      try { localStorage.setItem('vaido.demoStep', String(n)); } catch (e) { /* ok */ }
      drawSteps();
    }
    async function runStep() {
      if (busy || step >= STEPS.length || !story || !story.seeded) return;
      const s = STEPS[step];
      busy = true; drawSteps();
      try {
        if (current !== s.left) await left(s.left);
        await s.run();
        if (!live()) return;
        if (s.left !== 'counter') await left(s.left);  // fresh numbers after the call
        Staff.refreshInboxCount();
        setStep(step + 1);
      } catch (e) {
        toast(e.message === 'no_call' ? 'The call did not ring. Press the step again.' : 'Step failed: ' + e.message, 5000);
      } finally {
        busy = false;
        if (live()) drawSteps();
      }
    }
    $('#dsNext').addEventListener('click', runStep);
    root.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', runStep));
    $('#dsStart').addEventListener('click', async () => {
      if (busy) return;
      if (!confirm('Start the demo: this replaces all Vaido patients with the demo pharmacy (about 120 made-up patients) and resets demo time.')) return;
      busy = true; drawSteps();
      try {
        const r = await api('/api/demo/seed', { method: 'POST' });
        story = await api('/api/demo/story');
        await Staff.pharmacy(true);
        await Staff.loadClock();
        Staff.refreshInboxCount();
        try { localStorage.setItem('vaido.store', String(story.lakshmamma.store_id)); } catch (e) { /* ok */ }
        const pick = document.querySelector('#storePick');
        if (pick) pick.value = String(story.lakshmamma.store_id);
        toast(`Demo pharmacy ready: ${r.patients} patients. Lakshmamma is at the counter.`);
        setStep(0);
        mountPhone();
        await left('counter');
      } finally {
        busy = false;
        if (live()) drawSteps();
      }
    });

    // ---------------------------------------------------------------- steps
    async function call(clock, plan) {
      const done = phone.autopilot(plan);
      const c = await Staff.moveClock(clock);
      if (!c) throw new Error('clock');
      return done;
    }
    const counterReady = async () => {
      if (!window.CounterDemo || window.CounterDemo.epoch !== epoch || !window.CounterDemo.voice) await left('counter');
    };
    async function speakStep() {
      await left('counter');   // a fresh counter every time this step runs
      for (const line of COUNTER_SAYS) {
        if (!live()) return;
        await window.CounterDemo.voice(line);
      }
    }
    async function enrolStep() {
      await counterReady();
      if (!window.CounterDemo.state().rows) await speakStep();
      await window.CounterDemo.voice('tell the patient', { answer: PATIENT_SAYS });
      await window.CounterDemo.voice('enrol');
      if (!window.CounterDemo.state().done) throw new Error('enrolment');
      await phone.select(story.lakshmamma.id);
    }
    async function noteStep() {
      try { localStorage.setItem('vaido.family', String(story.lakshmamma.id)); } catch (e) { /* ok */ }
      await left('family');
      await window.FamilyDemo.note(NOTE_TE);
      await wait(1200);
      await left('inbox');
      await window.InboxDemo.approveNote(story.lakshmamma.id);
      await wait(1200);
    }
    async function ownerStep() {
      if (!window.OwnerDemo || window.OwnerDemo.epoch !== epoch) await left('owner');
      await window.OwnerDemo.brief('te');
    }
    async function askStep() {
      const done = phone.autopilot({ ask: ASK_TE, hangup: true });
      await phone.missedCall();
      await done;
    }
    async function replyStep() {
      if (!window.InboxDemo || window.InboxDemo.epoch !== epoch) await left('inbox');
      const done = phone.autopilot({ keys: ['1'] });
      await window.InboxDemo.reply(story.lakshmamma.id, PHARMACIST_REPLY);
      await done;
    }
    async function orderFor(pid) {
      const { orders } = await api(`/api/refills?store_id=${story.lakshmamma.store_id}`);
      return orders.find(o => o.patient_id === pid && ['requested', 'ready'].includes(o.status));
    }
    async function readyStep() {
      const o = await orderFor(story.lakshmamma.id);
      if (!o) throw new Error('no open refill order');
      const done = phone.autopilot({ keys: ['1'] });
      await api(`/api/refills/${o.id}/ready`, { method: 'POST' });
      await left('pickups');
      window.dispatchEvent(new CustomEvent('vaido:clock'));
      await done;
    }
    async function collectStep() {
      const o = await orderFor(story.lakshmamma.id);
      if (!o) throw new Error('no open refill order');
      await api(`/api/refills/${o.id}/collected`, { method: 'POST' });
      App.chime();
      toast(`Collected: Rs ${Math.round(o.value_rs)} of refills kept`);
    }
    async function rameshStep() {
      await phone.select(story.ramesh_id);
      const done = phone.autopilot({ keys: ['1'] });
      await api('/api/demo/ramesh', { method: 'POST' });
      await Staff.loadClock();
      window.dispatchEvent(new CustomEvent('vaido:clock'));
      await done;
    }
    async function familyStep() {
      const pid = story.lakshmamma.id;
      await phone.select(pid);
      for (let i = 0; i < 2; i++) {
        await call({ action: 'next_call', patient_id: pid }, { miss: true });
        await wait(800);
      }
      toast('Two calls not answered: the pharmacist is alerted and her son gets a family call');
      await wait(1200);
      const fam = mountPhone(pid);
      await fam.autopilot({ keys: ['2'] });
      await wait(800);
      mountPhone();
      await phone.select(pid);
    }

    // ---------------------------------------------------------------- start
    mountPhone();
    try { story = await api('/api/demo/story'); } catch (e) { story = null; }
    if (story && story.seeded && !story.lakshmamma.enrolled && step > 0) setStep(0);
    drawSteps();
    await left(App.screens[saved] ? saved : 'inbox');
  },
});
