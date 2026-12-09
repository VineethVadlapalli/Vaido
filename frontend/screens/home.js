/* Vaido home: four role tiles, no login. The tile tap is also the gesture that unlocks audio. */
App.register('home', {
  staff: true,
  wide: true,
  async render(root) {
    const { esc } = App;
    const ph = await Staff.pharmacy();
    const cfg = App.state.config;
    const keyNote = cfg.sarvam_enabled ? '' :
      '<p class="home-key">ℹ️ Sarvam key not set: using browser voice (limited languages)</p>';
    const TILES = [
      { id: 'counter', icon: '🧑‍⚕️', title: 'Pharmacist counter',
        text: 'Confirm the prescription, take consent, play the schedule, enrol in 20 seconds.' },
      { id: 'owner', icon: '📊', title: 'Owner dashboard',
        text: 'Refills kept, refills lost, call answer rate, across all stores.' },
      { id: 'vphone', icon: '📞', title: 'Patient phone (simulated)',
        text: 'A basic phone gets a short call: press 1, 2 or 3. No smartphone needed.' },
      { id: 'family', icon: '👪', title: 'Family', lang: 'en',
        text: 'Only what the patient agreed to share: doses, refills, alerts.' },
    ];
    root.innerHTML = `
      <section class="home">
        <h1 class="home-brand">Vaido <small>వైదో · वैदो · ವೈದೋ</small></h1>
        <p class="home-sub">Refill reminders and medicine understanding for neighbourhood pharmacies.
          The patient hears the schedule in their own language and gets short calls on any phone.</p>
        ${keyNote}
        <div class="tiles">
          ${TILES.map((x, i) => `
            <button class="tile" data-i="${i}">
              <span class="tile-ico" aria-hidden="true">${x.icon}</span>
              <span class="tile-title">${esc(x.title)}</span>
              <span class="tile-text">${esc(x.text)}</span>
            </button>`).join('')}
        </div>
        <p class="home-pharm">Demo pharmacy: <b>${esc(ph.name)}</b> · ${ph.stores.length} stores
          (${ph.stores.map(s => esc(s.town)).join(', ')})</p>
        <p class="home-more"><a href="#meds">Patient smartphone app (Round 2)</a> ·
          <a href="#pharmacist">Pharmacist voice entry (Round 2)</a> ·
          <a href="#phone">Basic-phone call (Round 2)</a> · <a href="#demo"><b>🎬 Demo mode</b></a></p>
      </section>`;
    root.querySelectorAll('.tile').forEach(b => b.addEventListener('click', () => {
      const x = TILES[+b.dataset.i];
      App.startAs(x.id, x.lang);
    }));
  },
});
