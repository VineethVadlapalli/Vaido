/* Sign in. A pharmacy signs up once (pharmacy name, owner, mobile, password) and gets its own private space:
   no other pharmacy sees its stores, patients or calls. "Try the demo" opens a shared sandbox of made-up data.
   The Vaido team signs in with "admin" and the team password. Wispr Flow can dictate into any box here too. */
App.register('login', {
  staff: true,
  fullscreen: true,
  async render(root) {
    const { esc, api, toast } = App;
    const I = Icon.svg;
    let mode = 'in';
    const ERR = { wrong_login: 'Mobile number or password is wrong', mobile_taken: 'This mobile already has a Vaido pharmacy: sign in instead',
      bad_phone: 'Please type a 10-digit Indian mobile number', bad_name: 'Pharmacy name: letters, numbers and simple punctuation only',
      too_many_tries: 'Too many tries. Please wait 15 minutes',
      updating: 'Vaido is updating. Please try again in a minute', wrong_code: 'Mobile number or code is wrong. Ask the pharmacy for a new code.', signups_full: 'Sign-ups are full right now' };

    function draw() {
      const up = mode === 'up';
      root.innerHTML = `
        <section class="lg">
          <div class="lg-brand">${Icon.logo(52)}<div><b>Vaido</b><small>Refills that come back</small></div></div>
          <div class="card lg-card">
            <div class="lg-tabs" role="tablist">
              <button type="button" role="tab" class="${up ? '' : 'on'}" data-mode="in" aria-selected="${!up}">Sign in</button>
              <button type="button" role="tab" class="${up ? 'on' : ''}" data-mode="up" aria-selected="${up}">New pharmacy</button>
            </div>
            <form id="lgForm" class="lg-form" autocomplete="on">
              ${up ? `
              <label class="v-field">Pharmacy name<input name="pharmacy_name" required minlength="2" maxlength="60" placeholder="e.g. Sri Lakshmi Medicals" autocomplete="organization"></label>
              <label class="v-field">Owner's name<input name="owner_name" maxlength="60" placeholder="Who runs the business" autocomplete="name"></label>` : ''}
              <label class="v-field">${up ? 'Mobile number' : 'Mobile number'}<input name="mobile" required maxlength="20" inputmode="tel" placeholder="98480 22338" autocomplete="username"></label>
              <label class="v-field">Password<span class="lg-pw"><input name="password" type="password" required minlength="${up ? 6 : 1}" maxlength="100" placeholder="${up ? 'At least 6 characters' : ''}" autocomplete="${up ? 'new-password' : 'current-password'}"><button type="button" class="lg-eye" id="lgEye" aria-label="Show password" title="Show password">${I('eye', 20)}</button></span></label>
              <button class="btn primary lg-go" type="submit">${up ? `${I('plus', 18)} Create my pharmacy` : `${I('check', 18)} Sign in`}</button>
              ${up ? `<p class="hint flush">Your pharmacy gets its own private space. Patients' numbers are stored encrypted and shown masked.</p>` : ''}
            </form>
          </div>
          <div class="lg-demo">
            <button type="button" class="btn secondary" id="lgDemo">${I('clapper', 18)} Try the demo (made-up data)</button>
            <p class="hint">For mentors and judges: a shared sandbox. No real patient's records.</p>
          </div>
          <details class="card lg-care" id="lgCare">
            <summary>${I('family', 18)} Family member or doctor? Sign in with your code</summary>
            <form id="careForm" class="lg-form" autocomplete="on">
              <p class="hint flush">The pharmacy gives you a 6-digit code after the patient agrees to share their care with you.</p>
              <label class="v-field">Your mobile number<input name="mobile" required maxlength="20" inputmode="tel" autocomplete="tel"></label>
              <label class="v-field">Code from the pharmacy<input name="code" required minlength="6" maxlength="6" inputmode="numeric" pattern="[0-9]{6}" autocomplete="one-time-code"></label>
              <button class="btn primary" type="submit">${I('check', 18)} Open</button>
            </form>
          </details>
          <p class="hint lg-team">Vaido team: sign in with <b>admin</b> as the mobile number.</p>
          <p class="hint lg-note">${I('shield', 14)} Vaido repeats what the doctor and pharmacist decided. It never gives medical advice.</p>
        </section>`;
      root.querySelectorAll('[data-mode]').forEach(b => b.addEventListener('click', () => { mode = b.dataset.mode; draw(); }));
      root.querySelector('#lgForm').addEventListener('submit', submit);
      const eye = root.querySelector('#lgEye'), pwIn = root.querySelector('input[name="password"]');
      eye.addEventListener('click', () => {
        const showing = pwIn.type === 'text';
        pwIn.type = showing ? 'password' : 'text';
        eye.innerHTML = I(showing ? 'eye' : 'eyeOff', 20);
        eye.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
        eye.title = eye.getAttribute('aria-label');
        pwIn.focus();
      });
      root.querySelector('#lgDemo').addEventListener('click', () => go('/api/auth/demo', undefined, root.querySelector('#lgDemo')));
      root.querySelector('#careForm').addEventListener('submit', e => {
        e.preventDefault();
        go('/api/auth/care-login', Object.fromEntries(new FormData(e.target).entries()), e.target.querySelector('button[type=submit]'));
      });
      const first = root.querySelector('#lgForm input');
      if (first) first.focus();
    }

    async function submit(e) {
      e.preventDefault();
      const body = Object.fromEntries(new FormData(e.target).entries());
      go(mode === 'up' ? '/api/auth/signup' : '/api/auth/login', body, e.target.querySelector('button[type=submit]'));
    }

    async function go(path, body, btn) {
      if (btn) btn.disabled = true;
      try {
        const me = await api(path, { method: 'POST', body: body || {} });
        App.signedIn({ ...me, auth: true });
        try { localStorage.removeItem('vaido.store'); } catch (x) { /* ok */ }
        const next = me.care ? 'carelink' : me.role === 'admin' ? 'admin' : me.role === 'demo' ? 'demo'
          : mode === 'up' ? 'setup' : (App.state.afterLogin && App.state.afterLogin !== 'login' ? App.state.afterLogin : 'counter');
        App.state.afterLogin = null;
        if (mode === 'up') toast('Your pharmacy is ready. Now add your store.');
        App.go(next);
      } catch (err) {
        if (btn) btn.disabled = false;
        toast(ERR[err.message] || (err.data && err.data.detail ? 'Please check the fields' : 'Could not sign in: ' + err.message), 4000);
      }
    }

    draw();
  },
});
