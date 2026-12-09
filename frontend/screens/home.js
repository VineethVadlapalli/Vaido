/* Vaido home. The hero object is the basic phone: the product works for patients who own no smartphone.
   No login: a role card tap is also the gesture that unlocks audio. */
App.register('home', {
  staff: true,
  wide: true,
  async render(root) {
    const { esc } = App;
    const I = Icon.svg;
    const ph = await Staff.pharmacy();
    const ROLES = [
      { id: 'counter', icon: 'counter', title: 'Pharmacist counter', go: 'Enrol a patient',
        text: 'Confirm the prescription, take consent, play the schedule aloud. About 20 seconds.' },
      { id: 'owner', icon: 'chart', title: 'Owner dashboard', go: 'See the stores',
        text: 'Refills kept and lost, call answer rate, every store in one place.' },
      { id: 'vphone', icon: 'phone', title: 'Patient phone', go: 'Take a call',
        text: 'Any basic phone. A short call in their language: press 1, 2 or 3.' },
      { id: 'family', icon: 'family', title: 'Family', lang: 'en', go: 'Open family view',
        text: 'Only what the patient agreed to share: doses, refills, alerts.' },
    ];
    const STEPS = [
      ['Enrol at the counter', 'The pharmacist confirms each medicine and records consent while the patient waits.'],
      ['Hear it in your language', 'Telugu, Kannada, Hindi or English, spoken aloud before the patient leaves.'],
      ['Short calls on any phone', 'Under 45 seconds. Press 1 for taken, 2 for a problem, 3 to repeat.'],
      ['Pharmacist calls back', 'Problems and missed doses land in one queue. Vaido never gives advice.'],
    ];
    root.innerHTML = `
      <section class="hero">
        <div>
          <span class="hero-eyebrow"><span class="badge brand">For neighbourhood pharmacies</span>Built for India's basic phones</span>
          <h1>Every refill remembered. Every patient reached, <em>on any phone.</em></h1>
          <p class="lede">Vaido helps a pharmacy keep its patients on their medicines. The schedule is spoken in the
            patient's own language, and short automated calls check in, so the pharmacist knows who needs a call back.</p>
          <div class="hero-cta">
            <button class="btn primary lg" data-go="counter">${I('plus', 20)} Enrol a patient</button>
            <a class="btn secondary lg" href="#demo">${I('play', 18)} Open demo mode</a>
          </div>
          <div class="hero-langs" aria-label="Languages">
            <span lang="te">తెలుగు</span><span lang="kn">ಕನ್ನಡ</span><span lang="hi">हिन्दी</span><span>English</span>
          </div>
        </div>
        <div class="hero-stage" aria-hidden="true">
          <div class="hero-phone"></div>
          <div class="bubble-say b1"><b>Vaido</b>This is an automated call from ${esc(ph.name)}, for your medicines.</div>
          <div class="bubble-say b2"><b>Patient presses 1</b>Took my medicine. Pharmacist sees it at the counter.</div>
        </div>
      </section>

      <ol class="how">${STEPS.map((s, i) => `
        <li><span class="n">Step ${i + 1}</span><h3>${s[0]}</h3><p>${s[1]}</p></li>`).join('')}</ol>

      <h2 class="section-title">Open Vaido as</h2>
      <div class="roles">
        ${ROLES.map((x, i) => `
          <button class="role" data-i="${i}">
            <span class="ri">${I(x.icon, 22)}</span>
            <h3>${esc(x.title)}</h3>
            <p>${esc(x.text)}</p>
            <span class="go">${esc(x.go)} ${I('chevronRight', 16)}</span>
          </button>`).join('')}
      </div>
      <p class="home-foot">Demo pharmacy: <b>${esc(ph.name)}</b>, ${ph.stores.length} stores (${ph.stores.map(s => esc(s.town)).join(', ')}).
        Round 2 screens still work: <a href="#meds">patient smartphone app</a>, <a href="#pharmacist">pharmacist voice entry</a>,
        <a href="#phone">basic-phone call</a>.</p>`;

    const phone = PhoneWidget.mount(root.querySelector('.hero-phone'), { label: 'Example basic phone' });
    phone.show({ title: 'Incoming call', body: ph.name, foot: 'Answer', mode: 'ringing', clock: '9:30' });
    root.querySelector('.hero-phone .fp').removeAttribute('tabindex');
    root.querySelectorAll('.hero-phone button').forEach(b => { b.tabIndex = -1; });

    root.querySelectorAll('.role').forEach(b => b.addEventListener('click', () => {
      const x = ROLES[+b.dataset.i];
      App.startAs(x.id, x.lang);
    }));
    root.querySelector('[data-go="counter"]').addEventListener('click', () => App.startAs('counter'));
  },
});
