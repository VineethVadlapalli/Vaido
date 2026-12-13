/* Vaido app shell: routing, language, API, and the shared voice "converse" loop.
   Every voice step also renders big tap buttons; after 2 failed voice turns only the buttons remain. */
const App = (() => {
  const state = {
    lang: null,          // 'te' | 'hi' | 'en' | 'kn'
    config: null,
    S: null,             // strings for current lang
    all: {},             // strings for every lang (language screen speaks all four)
    epoch: 0,            // bumps on every screen change; stale voice loops stop themselves
    screen: null,
    warnedNoVoice: {},
  };
  const screens = {};
  const $ = sel => document.querySelector(sel);
  const NO_NAV = new Set(['start', 'language']);
  const HOME = 'home';

  // ------------------------------------------------------------ helpers
  function esc(s) {
    return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  async function api(path, { method = 'GET', body } = {}) {
    const opts = { method, headers: {} };
    if (body instanceof FormData) opts.body = body;
    else if (body !== undefined) { opts.body = JSON.stringify(body); opts.headers['content-type'] = 'application/json'; }
    const res = await fetch(path, opts);
    const data = await res.json().catch(() => ({}));
    if (res.status === 401 && data.error === 'login_required' && state.account && state.screen !== 'login') {
      state.account = null;                       // the session ended: back to the sign-in page
      go('login');
    }
    if (res.status === 503 && data.error === 'updating') toast('Vaido is updating. Please try again in a minute.', 6000);
    if (!res.ok) { const e = new Error(data.error || `HTTP ${res.status}`); e.status = res.status; e.data = data; throw e; }
    return data;
  }

  function store(key, value) {
    try {
      if (value === undefined) return localStorage.getItem(key);
      localStorage.setItem(key, value);
    } catch (e) { /* private mode: fine */ }
    return null;
  }

  // Before a language is chosen (language screen), fall back to English labels, never a raw key.
  const t = key => (state.S && state.S.ui[key]) || (state.all.en && state.all.en.ui[key]) || key;
  const phrase = key => (state.S && state.S.phrases[key]) || (state.all.en && state.all.en.phrases[key]) || '';
  const langCode = (lang = state.lang) => (state.config.languages.find(l => l.id === lang) || {}).code || 'en-IN';
  const alive = epoch => epoch === state.epoch;

  let toastTimer;
  function toast(msg, ms = 3500) {
    const el = $('#toast');
    el.textContent = msg; el.classList.add('show');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.remove('show'), ms);
  }

  function setCaption(text) { $('#caption').textContent = text || ''; }
  function setHeard(text) {
    const el = $('#heard');
    if (!text) { el.hidden = true; return; }
    el.hidden = false;
    el.innerHTML = `🗣️ ${esc(t('you_said'))}: “${esc(text)}”`;
  }

  // ------------------------------------------------------------ earcons (Web Audio, no files)
  let actx = null;
  function tone(freqs, dur = 0.12, gain = 0.07, type = 'sine') {
    try {
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      let t0 = actx.currentTime;
      freqs.forEach(f => {
        const o = actx.createOscillator(), g = actx.createGain();
        o.type = type; o.frequency.value = f;
        g.gain.setValueAtTime(0, t0);
        g.gain.linearRampToValueAtTime(gain, t0 + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
        o.connect(g).connect(actx.destination);
        o.start(t0); o.stop(t0 + dur + 0.02);
        t0 += dur * 0.8;
      });
    } catch (e) { /* sound is a bonus */ }
  }
  const chime = () => { tone([660, 880], 0.14); try { navigator.vibrate && navigator.vibrate(60); } catch (e) {} };
  const ting = () => tone([1320, 1760], 0.35, 0.05, 'triangle');

  // ------------------------------------------------------------ visuals shared by screens
  let avatarN = 0;
  function avatar() {   // a copy of Saathi's face with a unique clip-path id
    avatarN++;
    return $('#dock .avatar').outerHTML.replaceAll('faceClip', 'faceClip' + avatarN);
  }
  function pill(p) {
    const [a, b] = p.colors;
    const bg = b ? `linear-gradient(90deg, ${a} 50%, ${b} 50%)` : a;
    return `<span class="pill ${p.shape} ${p.size}" style="background:${bg}" aria-hidden="true"></span>`;
  }
  function slotIcon(slot) {
    const h = parseInt(slot, 10);
    return h < 12 ? '☀️' : h < 17 ? '🌤️' : '🌙';
  }
  function foodTag(food) {
    const icon = food === 'before' ? '🍽️⬅️' : food === 'after' ? '🍽️➡️' : '🍽️';
    return `<span class="tag">${icon} ${esc(t('food_' + food))}</span>`;
  }
  function btn({ label, icon = '', cls = '', attrs = '' }) {
    return `<button class="btn ${cls}" ${attrs}>${icon ? `<span class="ico" aria-hidden="true">${icon}</span>` : ''}<span>${esc(label)}</span></button>`;
  }

  // ------------------------------------------------------------ voice wrappers
  async function speak(text, lang = state.lang) {
    setCaption(text);
    const code = langCode(lang);
    const r = await Voice.speak(text, code);
    if (!r.spoken && r.reason === 'no_voice') {
      if (!state.warnedNoVoice[lang]) {
        state.warnedNoVoice[lang] = true;
        const name = state.config.languages.find(l => l.id === lang).english;
        toast((t('no_voice') || '').replace('{lang}', name), 5000);
      }
      await new Promise(r2 => setTimeout(r2, Math.min(2500, 600 + text.length * 25)));  // time to read the caption
    }
    return r;
  }

  async function understand(text, expect, context = {}) {
    try {
      return await api('/api/understand', { method: 'POST', body: { text, lang: state.lang, context: { expect, ...context } } });
    } catch (e) {
      return { intent: 'unclear', text };
    }
  }

  async function listenAndUnderstand(expect, context, lang = state.lang) {
    const text = await Voice.listen(langCode(lang));
    if (!text) return { intent: 'empty' };
    setHeard(text);
    return understand(text, expect, context);
  }

  /* The core turn-taking loop used by every screen.
     choices: [{intent, label, icon, cls}] rendered as big buttons inside `el`.
     Resolves with {intent, via: 'voice'|'tap', ...}. */
  async function converse({ prompt, expect, choices, el, context = {}, map, layout = '' }) {
    const epoch = state.epoch;
    let tapResolve;
    const tapped = new Promise(r => { tapResolve = r; });
    el.className = `choices ${layout}`;
    el.innerHTML = choices.map((c, i) => btn({ ...c, attrs: `data-i="${i}"` })).join('');
    el.querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
      const c = choices[+b.dataset.i];
      Voice.stop();
      tapResolve({ ...c, via: 'tap' });
    }));
    // keep the answer buttons visible above the caption bar
    requestAnimationFrame(() => el.scrollIntoView({ behavior: 'smooth', block: 'end' }));
    const allowed = choices.map(c => c.intent);
    const race = p => Promise.race([p, tapped]);

    if (prompt) {
      const r = await race(speak(prompt).then(() => null));
      if (r) return r;
    }
    let fails = 0;
    while (Voice.canListen() && fails < 2 && alive(epoch)) {
      const r = await race(listenAndUnderstand(expect, context).then(x => ({ ...x, via: 'voice' })));
      if (!alive(epoch)) return { intent: 'aborted' };
      if (r.via === 'tap') return r;
      const intent = map ? map(r) : r.intent;
      if (allowed.includes(intent)) {
        const c = choices.find(x => x.intent === intent);
        return { ...c, ...r, intent };
      }
      fails++;
      const r2 = await race(speak(phrase(fails < 2 ? 'not_caught' : 'tap_only')).then(() => null));
      if (r2) return r2;
    }
    if (!alive(epoch)) return { intent: 'aborted' };
    el.classList.add('tap-only');
    if (!Voice.canListen()) setCaption(t('no_mic'));
    return tapped;
  }

  // ------------------------------------------------------------ language & chrome
  async function loadStrings(lang) {
    if (!state.all[lang]) state.all[lang] = await api(`/api/strings?lang=${lang}`);
    return state.all[lang];
  }

  async function setLang(lang) {
    state.lang = lang;
    state.S = await loadStrings(lang);
    store('dawa.lang', lang);
    document.documentElement.lang = lang;
    renderChrome();
  }

  // Rule: the medical-advice line is on every screen, plus the patient's language on patient screens.
  function renderFooter() {
    const local = $('#footerLocal');
    const def = screens[state.screen] || {};
    const show = state.lang && state.lang !== 'en' && !def.staff;
    local.textContent = show ? t('no_advice') : '';
    local.lang = show ? state.lang : '';
  }

  /* One tap on a Vaido tile is the user gesture browsers need before audio and the microphone. */
  async function startAs(target, lang) {
    Voice.unlock();
    state.started = true;
    if (lang && !state.lang) await setLang(lang);
    go(target);
  }

  function renderChrome() {
    const L = state.config.languages.find(l => l.id === state.lang);
    $('#langChip span').textContent = L ? L.name : '';
    $('#langChip').hidden = !L;
    $('#familyLabel').textContent = state.S ? t('family') : 'Family';
    document.querySelectorAll('[data-t]').forEach(el => { el.textContent = t(el.dataset.t); });
    const chip = $('#voiceChip');
    const sarvam = Voice.mode === 'sarvam';
    chip.textContent = sarvam ? '● Sarvam voice' : '● Browser voice';
    chip.classList.toggle('sarvam', sarvam);
    const banner = $('#banner');
    const why = !state.config.sarvam_enabled ? 'key_not_set' : Voice.outage ? 'simulated_outage' : Voice.downReason;
    const BANNERS = {
      key_not_set: 'Sarvam key not set: using browser voice (limited languages)',
      no_credits: 'Sarvam credits used up: using browser voice (limited languages)',
      invalid_key: 'Sarvam key not accepted: using browser voice (limited languages)',
      daily_cap: 'Daily voice limit reached: using browser voice (limited languages)',
      simulated_outage: 'Sarvam outage (simulated for the demo): browser voice and Vaido\'s rules only. Everything still works.',
    };
    banner.hidden = !why || state.screen === 'start';
    banner.textContent = why ? (BANNERS[why] || BANNERS.key_not_set) : '';
    renderFooter();
  }

  // ------------------------------------------------------------ routing
  function go(name) {
    if (location.hash !== '#' + name) location.hash = name;
    else render(name);
  }

  async function render(name) {
    if (!screens[name]) name = HOME;
    const hasStaff = typeof Staff !== 'undefined';
    if (state.config.logins && !state.account && name !== 'login') {   // signed out: the sign-in page first
      state.afterLogin = name;
      name = 'login';
    }
    const pharmacyOnly = hasStaff && Staff.pharmacyOnly();
    if (hasStaff && name !== 'login' && !Staff.allowed(name)) {       // each account stays on its own screens
      name = state.account && state.account.doctor ? 'doctors' : state.account && state.account.care ? 'carelink' : state.account && state.account.role === 'admin' ? 'admin' : 'counter';
      history.replaceState(null, '', '#' + name);
    }
    const staff = !!screens[name].staff;               // Vaido role screens: no patient language gate
    if (!staff) {
      if (!state.started) name = 'start';              // first tap unlocks audio + mic
      else if (!state.lang && !NO_NAV.has(name)) name = 'language';
    }
    state.epoch++;
    state.screen = name;
    Voice.stop();
    setCaption(''); setHeard('');
    const chrome = !NO_NAV.has(name);
    const def = screens[name];
    const shell = !NO_NAV.has(name) && !def.fullscreen;   // one sidebar on every screen, Round 2 included
    $('#rolebar').hidden = !shell;
    $('#topbar').hidden = name === 'start' || def.fullscreen || def.staff;
    $('#dock').hidden = name === 'start' || def.fullscreen || def.hideDock || def.staff;
    $('#tabs').hidden = !chrome || def.hideNav || def.fullscreen || def.staff;
    $('#banner').hidden = name === 'start' || def.fullscreen || !$('#banner').textContent;
    document.body.dataset.screen = name;
    document.body.classList.toggle('wide', !!def.wide);
    document.body.classList.toggle('vaido', !!def.staff);
    document.body.classList.toggle('shell', shell);
    document.body.classList.toggle('patient', shell && !def.staff);   // Round 2 patient app, skinned to match
    document.querySelectorAll('#rolebar [data-role]').forEach(a => a.classList.toggle('on', a.dataset.role === (def.role || ({ checkin: 'meds', ask: 'meds', week: 'meds', phone: 'meds', pharmacist: 'counter' }[name]) || name)));
    $('#clockbar').hidden = !def.staff || name === 'home' || pharmacyOnly || !!def.fullscreen;
    if (def.staff && name !== 'home' && !def.fullscreen && hasStaff) { Staff.loadClock(); Staff.refreshInboxCount(); }
    renderFooter();
    document.querySelectorAll('#tabs a').forEach(a => a.classList.toggle('on', a.dataset.screen === name));
    const root = $('#root');
    root.innerHTML = '<div class="loading"><span class="spinner"></span></div>';
    try {
      if (def.staff && typeof Staff !== 'undefined' && await Staff.setupFirst(name, root)) return;
      await screens[name].render(root, state.epoch);
    } catch (e) {
      console.error(e);
      root.innerHTML = `<div class="result bad">⚠️ Something went wrong. Please try again.</div>`;
    }
    window.scrollTo(0, 0);
  }

  /* After the demo outage switch: read the server's voice status again and redraw the banner. */
  async function refreshConfig() {
    state.config = await api('/api/config');
    Voice.configure({ sarvam: state.config.sarvam_enabled, status: state.config.sarvam_status });
    renderChrome();
  }

  function signedIn(me) {
    state.account = me;
    if (typeof Staff !== 'undefined') Staff.setAccount(me);
  }

  async function boot() {
    try {
      state.config = await api('/api/config');
    } catch (e) {
      $('#root').innerHTML = '<div class="result bad">⚠️ Cannot reach the Vaido server.</div>';
      return;
    }
    Voice.configure({ sarvam: state.config.sarvam_enabled, status: state.config.sarvam_status });
    if (state.config.logins) {                    // who is signed in (none: the sign-in page opens first)
      try { signedIn(await api('/api/auth/me')); } catch (e) { state.account = null; }
    }
    let prev = 'idle';
    Voice.onState(s => {
      document.body.dataset.voice = s;
      $('#turnText').textContent = s === 'hearing' ? t('hearing') : t('your_turn');
      if (s === 'listening' && prev !== 'listening' && prev !== 'hearing') chime();  // "your turn"
      prev = s;
    });
    Voice.onNotice((kind, code) => {
      if (kind === 'mic_denied') toast('🎤 Microphone blocked: please tap the buttons', 5000);
      else if (kind === 'down') { toast('Sarvam unavailable, using browser voice', 4000); if (state.lang) renderChrome(); }
      else toast('Sarvam unavailable, using browser voice', 3000);
    });
    renderChrome();
    const saved = store('dawa.lang');
    if (saved && state.config.languages.some(l => l.id === saved)) await setLang(saved);
    await Promise.all(state.config.languages.map(l => loadStrings(l.id).catch(() => null)));
    $('#langChip').addEventListener('click', () => go('language'));
    window.addEventListener('hashchange', () => render(location.hash.slice(1)));
    // Vaido opens on the role switcher. Patient screens still pass through the one-tap start screen,
    // which unlocks audio + microphone in every browser.
    state.started = false;
    state.pending = location.hash.slice(1);
    render(state.pending || HOME);
  }

  return {
    state, screens, api, t, phrase, startAs, renderFooter, refreshConfig, esc, toast, speak, understand, converse, listenAndUnderstand,
    setLang, langCode, go, render, boot, signedIn, pill, avatar, slotIcon, foodTag, btn, setCaption, setHeard, alive, chime, ting,
    register(name, def) { screens[name] = def; },
  };
})();
