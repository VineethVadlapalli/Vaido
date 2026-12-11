/* Phase 7: the "Coming next" roadmap (inside the owner dashboard) and the Intended use page.
   Roadmap items are PLANNED, NOT BUILT, and say so on every card. */
const ROADMAP = [
  { icon: 'phone', title: 'Real phone calls', when: 'Next',
    text: 'Calls through an Indian telephony provider (Exotel) on a DLT-registered number. Today the demo uses a simulated phone; the call engine already sits behind one provider interface.' },
  { icon: 'message', title: 'WhatsApp for smartphone users', when: 'Next',
    text: 'The same reminders, refill and family messages on WhatsApp, for patients and family members who prefer it. Basic-phone calls stay the default.' },
  { icon: 'rupee', title: 'Refill loyalty and udhaar book', when: 'Later',
    text: 'Small loyalty rewards for refills collected on time, and a credit (udhaar) book kept with the refill record, as many neighbourhood pharmacies run one on paper.' },
  { icon: 'chart', title: 'Pharma-sponsored refill programmes', when: 'Later',
    text: 'Programmes that pay for refill reminders. Only with the patient\'s consent, and only anonymised, aggregated numbers leave the pharmacy.' },
  { icon: 'qr', title: 'QR authenticity check', when: 'From July 2028',
    text: 'Once antibiotic strips carry a verifiable QR, check it against the official source. Today Vaido only reads the label and never claims a medicine is genuine.' },
  { icon: 'shield', title: 'ABHA / ABDM link', when: 'Later',
    text: 'Link the patient\'s ABHA health ID, with their consent, so a prescription can come in digitally and a refill history can be shared with their doctor.' },
  { icon: 'mic', title: 'Prescriptions from doctor voice scribes', when: 'Later',
    text: 'Doctors\' voice scribes already write the prescription. With the patient\'s consent it could reach the pharmacy directly, still confirmed line by line by the pharmacist before any call uses it.' },
  { icon: 'mic', title: 'Wispr Flow inside Vaido', when: 'When the API opens',
    text: 'Today the pharmacist dictates with Wispr Flow into Vaido\'s voice bar, like any other app. When Wispr\'s Voice Interface API opens to partners, Vaido can call it directly for the counter.' },
  { icon: 'users', title: 'Pilot with neighbourhood chemists', when: 'Next',
    text: 'A free 30-day pilot with about 20 regular patients per store, measuring three numbers first: how many refills leak, how many Vaido brings back, and how many regular patients a store has.' },
];

App.register('roadmap', {
  staff: true,
  wide: true,
  role: 'owner',
  async render(root) {
    const { esc } = App;
    const I = Icon.svg;
    root.innerHTML = `
      <div class="page-head">
        <div><h1>Coming next <span class="badge accent">Planned, not built</span></h1>
          <p>What the owner can expect after the pilot. Nothing on this page works in the app today.</p></div>
        <a class="btn secondary sm" href="#owner">${I('arrowLeft', 16)} Owner dashboard</a>
      </div>
      <div class="rm-grid">${ROADMAP.map(r => `
        <article class="card rm">
          <div class="rm-top"><span class="rm-ic">${I(r.icon, 20)}</span><span class="badge neutral">${esc(r.when)}</span></div>
          <h2>${esc(r.title)}</h2><p>${esc(r.text)}</p>
          <span class="rm-flag">${I('clock', 14)} Planned, not built</span>
        </article>`).join('')}</div>`;
  },
});

App.register('intended', {
  staff: true,
  wide: true,
  async render(root) {
    const I = Icon.svg;
    const item = (icon, title, body) => `<li><span class="iu-ic">${I(icon, 18)}</span><div><b>${title}</b><p>${body}</p></div></li>`;
    root.innerHTML = `
      <div class="page-head"><div><h1>Intended use</h1>
        <p>What Vaido is for, what it never does, and how patient data is handled.</p></div></div>
      <section class="card iu-lead">
        <span class="iu-big">${I('shield', 28)}</span>
        <p>Vaido communicates the prescriber's and pharmacist's instructions.
          It does not recommend, calculate or change doses.</p>
      </section>
      <div class="iu-grid">
        <section class="card"><div class="card-h"><span class="ri-sm">${I('check', 18)}</span><h2>What Vaido does</h2></div>
          <ul class="iu-list card-b">
            ${item('counter', 'Repeats the confirmed prescription', 'The pharmacist confirms every medicine line at the counter. Vaido speaks that schedule back in the patient\'s language: Telugu, Kannada, Hindi or English.')}
            ${item('phone', 'Short reminder and refill calls', 'Automated calls of under 45 seconds that name the pharmacy and pharmacist. The patient presses 1, 2 or 3; any problem goes to the pharmacist.')}
            ${item('bell', 'Routes problems to a person', 'Anything other than "I took it" becomes an alert for the pharmacist, who calls the patient back. Vaido only says "Your pharmacist will call you."')}
            ${item('store', 'Helps the pharmacy keep refills', 'Refill calls before a long-term medicine runs out, a pickup queue, and the owner\'s view of refills kept and lost.')}
          </ul></section>
        <section class="card"><div class="card-h"><span class="ri-sm">${I('x', 18)}</span><h2>What Vaido never does</h2></div>
          <ul class="iu-list card-b">
            ${item('alert', 'No medical advice', 'No diagnosis, no symptom checking, no drug-interaction checks, no "stop", "continue" or "take more". Questions are routed to the pharmacist, never answered.')}
            ${item('pill', 'No dose changes and no substitution', 'Doses come only from the prescription as the pharmacist confirmed it. Vaido never swaps a brand or a generic.')}
            ${item('qr', 'No authenticity claims', 'The strip QR reader reads the printed label (name, batch, expiry, maker). It does not check whether a medicine is genuine.')}
            ${item('family', 'No sharing without consent', 'Family members hear only what the patient agreed to share, and never what the patient said on a call.')}
          </ul></section>
      </div>
      <section class="card"><div class="card-h"><span class="ri-sm">${I('user', 18)}</span><h2>Consent and data handling</h2></div>
        <ul class="iu-list card-b two">
          ${item('check', 'Consent first', 'Consent is read aloud at the counter in the patient\'s language and recorded per purpose: reminder calls, refill calls, family alerts. Pressing 9 on any call stops calls.')}
          ${item('store', 'The data stays with the pharmacy', 'Patient data belongs to the pharmacy. Vaido processes it on the pharmacy\'s behalf, only to make these calls and reports, and does not sell or share it.')}
          ${item('shield', 'Only what is needed', 'Name, mobile, language, the confirmed medicines and call outcomes. Calls never name a disease in the first sentence.')}
          ${item('phone', 'Demo note', 'In this demo, calls are simulated in the browser and no real phone is called. Voice uses Sarvam AI when a key is set, otherwise the browser\'s own voice.')}
        </ul></section>`;
  },
});
