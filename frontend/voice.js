/* Voice layer.
   Primary: Sarvam (natural Indian voices) via our backend /api/tts and /api/stt — the key never reaches the browser.
   Fallback: the browser's Web Speech API, per turn, whenever Sarvam is off, out of credits, rate-limited or slow.
   Every function resolves (never throws), so screens can always fall back to tap buttons. */
const Voice = (() => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  const SILENCE_MS = 6000;        // no speech within 6 s -> give up this turn
  const END_SILENCE_MS = 1300;    // after speech, this much quiet ends the turn
  const MAX_TURN_MS = 15000;
  const SARVAM_TIMEOUT_MS = 25000;   // server may wait 10 s on Sarvam + one retry: don't give up before it does

  let sarvamOn = false;           // set from /api/config
  let sarvamDown = null;          // reason Sarvam was switched off for this session
  let outage = false;            // a Sarvam outage simulated for the demo (Under the hood): fallbacks only
  let sttDown = false;            // Sarvam listening failed this session -> listen with the browser instead
  let voices = [];
  let current = null;             // { cancel() } for what is speaking/listening now
  let onState = () => {};
  let onNotice = () => {};
  let audioEl = null;
  let micStream = null;
  const audioCache = new Map();   // text|lang -> object URL

  const langId = code => (code || 'en-IN').split('-')[0];
  function setState(s) { try { onState(s); } catch (e) { /* ui only */ } }

  // ---------------------------------------------------------------- browser voices
  function loadVoices() { voices = synth ? synth.getVoices() : []; }
  if (synth) { loadVoices(); synth.addEventListener?.('voiceschanged', loadVoices); }

  /* Prefer the most natural installed voice: Premium/Enhanced (macOS), Google/Natural (Chrome/Edge). */
  function voiceFor(code) {
    const want = code.toLowerCase();
    const base = want.split('-')[0];
    const norm = v => v.lang.replace('_', '-').toLowerCase();
    const pool = voices.filter(v => norm(v) === want || norm(v).startsWith(base + '-') || norm(v) === base);
    const score = v => (/premium/i.test(v.name) ? 40 : 0) + (/enhanced|neural|natural/i.test(v.name) ? 30 : 0)
      + (/google/i.test(v.name) ? 20 : 0) + (norm(v) === want ? 10 : 0) + (v.localService ? 0 : 2)
      + (!navigator.onLine && !v.localService ? -100 : 0);  // offline (venue Wi-Fi down): network voices stay silent
    return pool.sort((a, b) => score(b) - score(a))[0];
  }

  function speakBrowser(text, code) {
    return new Promise(resolve => {
      if (!synth) return resolve({ spoken: false, reason: 'no_tts' });
      const v = voiceFor(code);
      if (!v) return resolve({ spoken: false, reason: 'no_voice' });
      synth.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.voice = v; u.lang = v.lang; u.rate = 0.88; u.pitch = 1;
      let done = false;
      const finish = r => { if (done) return; done = true; clearTimeout(guard); setState('idle'); resolve(r); };
      const guard = setTimeout(() => finish({ spoken: true }), 4000 + text.length * 110);  // Chrome may skip onend
      u.onend = () => finish({ spoken: true, engine: 'browser' });
      u.onerror = () => finish({ spoken: false, reason: 'error' });
      current = { cancel: () => { synth.cancel(); finish({ spoken: false, reason: 'cancelled' }); } };
      setState('speaking');
      synth.speak(u);
    });
  }

  function listenBrowser(code, { timeoutMs = SILENCE_MS } = {}) {
    return new Promise(resolve => {
      if (!SR) return resolve(null);
      const rec = new SR();
      rec.lang = code; rec.interimResults = false; rec.maxAlternatives = 1; rec.continuous = false;
      let text = null, done = false;
      const finish = () => {
        if (done) return; done = true; clearTimeout(timer);
        try { rec.abort(); } catch (e) { /* stopped */ }
        setState('idle'); resolve(text && text.trim() ? text.trim() : null);
      };
      let timer = setTimeout(finish, timeoutMs);
      rec.onspeechstart = () => { clearTimeout(timer); timer = setTimeout(finish, MAX_TURN_MS); };
      rec.onresult = e => { text = e.results[0][0].transcript; finish(); };
      rec.onerror = finish;
      rec.onend = finish;
      current = { cancel: finish };
      setState('listening');
      try { rec.start(); } catch (e) { finish(); }
    });
  }

  function holdBrowser(code) {
    if (!SR) return { stop: async () => null, cancel() {} };
    const rec = new SR();
    rec.lang = code; rec.interimResults = true; rec.continuous = true;
    let finalText = '', interim = '', ended = false, endResolve;
    const endP = new Promise(r => { endResolve = r; });
    rec.onresult = e => {
      interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) finalText += e.results[i][0].transcript + ' ';
        else interim += e.results[i][0].transcript;
      }
    };
    rec.onend = rec.onerror = () => { ended = true; setState('idle'); endResolve(); };
    setState('listening');
    try { rec.start(); } catch (e) { ended = true; endResolve(); }
    const ctl = {
      async stop() {
        if (!ended) { try { rec.stop(); } catch (e) { /* noop */ } }
        await Promise.race([endP, new Promise(r => setTimeout(r, 2500))]);
        return (finalText + interim).trim() || null;
      },
      cancel() { try { rec.abort(); } catch (e) { /* noop */ } },
    };
    current = { cancel: () => ctl.cancel() };
    return ctl;
  }

  // ---------------------------------------------------------------- Sarvam
  async function fetchJSON(url, opts, timeoutMs = SARVAM_TIMEOUT_MS) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(url, { ...opts, signal: ctrl.signal });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw Object.assign(new Error(data.error || 'http_' + res.status), { code: data.error });
      return data;
    } finally { clearTimeout(timer); }
  }

  /* Errors that won't fix themselves this session switch Sarvam off; others fall back for one turn. */
  function report(where, err) {
    try {
      const code = (err && (err.code || err.name)) || 'unknown';
      const detail = (err && err.message) || '';
      console.warn('[voice]', where, code, detail);
      fetch('/api/client-log', { method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ where, code: String(code).slice(0, 60), detail: String(detail).slice(0, 200) }) }).catch(() => {});
    } catch (e) { /* diagnostics only */ }
  }

  function sarvamFailed(err, where = 'voice') {
    report(where, err);
    const code = err && err.code;
    if (code === 'simulated_outage') return;     // expected during the demo: fall back quietly
    if (['no_credits', 'invalid_key', 'daily_cap', 'key_not_set'].includes(code)) {
      if (!sarvamDown) { sarvamDown = code; onNotice('down', code); }
    } else {
      onNotice('turn', code || 'timeout');
    }
  }

  function b64ToUrl(b64, format = 'wav') {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return URL.createObjectURL(new Blob([bytes], { type: format === 'mp3' ? 'audio/mpeg' : 'audio/' + format }));
  }

  async function sarvamAudio(text, code) {
    const k = langId(code) + '|' + text;
    if (audioCache.has(k)) return audioCache.get(k);
    const p = fetchJSON('/api/tts', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ text, lang: langId(code) }),
    }).then(d => b64ToUrl(d.audio_base64, d.format));
    audioCache.set(k, p);
    p.catch(() => audioCache.delete(k));
    return p;
  }

  function playUrl(url) {
    return new Promise(resolve => {
      if (!audioEl) audioEl = new Audio();
      const a = audioEl;
      let done = false;
      const finish = r => { if (done) return; done = true; a.onended = a.onerror = null; setState('idle'); resolve(r); };
      a.onended = () => finish({ spoken: true, engine: 'sarvam' });
      a.onerror = () => finish({ spoken: false, reason: 'play_error' });
      current = { cancel: () => { a.pause(); finish({ spoken: false, reason: 'cancelled' }); } };
      a.src = url;
      setState('speaking');
      a.play().catch(() => finish({ spoken: false, reason: 'play_blocked' }));
    });
  }

  async function speak(text, code) {
    if (sarvamOn && !sarvamDown) {
      try {
        const url = await sarvamAudio(text, code);
        const r = await playUrl(url);
        if (r.spoken || r.reason === 'cancelled') return r;
      } catch (e) {
        sarvamFailed(e, 'tts');
      }
    }
    return speakBrowser(text, code);
  }

  /* Warm the cache for sentences we're about to say (no waiting when the turn comes). */
  function prefetch(texts, code) {
    if (!sarvamOn || sarvamDown || outage) return;
    texts.filter(Boolean).forEach(t => sarvamAudio(t, code).catch(() => {}));
  }

  async function getMic() {
    if (micStream && micStream.active) return micStream;
    micStream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
    });
    return micStream;
  }

  function pickMime() {
    const types = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'];
    return types.find(t => window.MediaRecorder && MediaRecorder.isTypeSupported(t)) || '';
  }

  /* Record with a simple energy-based voice detector: wait up to 6 s for speech,
     then stop after ~1.3 s of quiet (or when stop() is called for hold-to-talk). */
  async function record({ auto = true } = {}) {
    const stream = await getMic();
    const mime = pickMime();
    const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    const chunks = [];
    rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const src = ctx.createMediaStreamSource(stream);
    const an = ctx.createAnalyser();
    an.fftSize = 1024;
    src.connect(an);
    const buf = new Float32Array(an.fftSize);
    let heard = false, lastLoud = 0, stopped = false, raf, floor = 0.01;
    const started = performance.now();

    const done = new Promise(resolve => {
      rec.onstop = () => {
        cancelAnimationFrame(raf); ctx.close().catch(() => {});
        // bare type: Sarvam rejects "audio/webm;codecs=opus"
        resolve({ blob: new Blob(chunks, { type: (rec.mimeType || 'audio/webm').split(';')[0] }), heard });
      };
    });
    const stop = () => { if (!stopped) { stopped = true; try { rec.stop(); } catch (e) { /* noop */ } } };
    function tick() {
      an.getFloatTimeDomainData(buf);
      let sum = 0;
      for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
      const rms = Math.sqrt(sum / buf.length);
      const now = performance.now();
      if (now - started < 400) floor = Math.max(floor, rms * 1.5);   // learn the room's noise level
      if (rms > Math.max(0.02, floor * 2.2)) { heard = true; lastLoud = now; }
      setState(heard ? 'hearing' : 'listening');
      if (auto) {
        if (!heard && now - started > SILENCE_MS) return stop();
        if (heard && now - lastLoud > END_SILENCE_MS) return stop();
      }
      if (now - started > MAX_TURN_MS) return stop();
      raf = requestAnimationFrame(tick);
    }
    rec.start(250);
    setState('listening');
    tick();
    return { stop, done };
  }

  /* mode 'codemix': English words stay English, Indian-language words keep their script (the counter). */
  async function transcribe(blob, code, auto = false, mode = 'transcribe') {
    if (blob.size < 1200) { setState('idle'); return { text: null, lang: null }; }
    const fd = new FormData();
    fd.append('audio', blob, blob.type.includes('mp4') ? 'speech.m4a' : 'speech.webm');
    fd.append('lang', auto ? 'auto' : langId(code));
    fd.append('mode', mode);
    setState('thinking');
    const d = await fetchJSON('/api/stt', { method: 'POST', body: fd });
    setState('idle');
    return { text: (d.transcript || '').trim() || null, lang: d.lang };
  }

  async function listen(code, opts = {}) {
    if (sarvamOn && !sarvamDown && !outage && !sttDown && window.MediaRecorder && navigator.mediaDevices) {
      try {
        const r = await record({ auto: true });
        current = { cancel: r.stop };
        const { blob, heard } = await r.done;
        if (!heard) { setState('idle'); return null; }
        const out = await transcribe(blob, code, opts.autoLang, opts.mode);
        if (opts.withLang) return out;
        return out.text;
      } catch (e) {
        setState('idle');
        if (e && e.name === 'NotAllowedError') { report('mic', e); onNotice('mic_denied'); return null; }
        if (e && e.name === 'AbortError' && !current) return null;   // turn was cancelled (tap/screen change)
        sarvamFailed(e, 'stt');
        // She already spoke into a failed request: don't silently start a new browser turn.
        // Switch listening to the browser for the rest of the session and let the screen ask again.
        if (SR) sttDown = true;
        return opts.withLang ? { text: null, lang: null } : null;
      }
    }
    const text = await listenBrowser(code, opts);
    return opts.withLang ? { text, lang: null } : text;
  }

  function hold(code) {
    if (!(sarvamOn && !sarvamDown && !outage && !sttDown && window.MediaRecorder && navigator.mediaDevices)) return holdBrowser(code);
    let recP = record({ auto: false }).catch(e => { sarvamFailed(e, 'record'); return null; });
    let cancelled = false;
    current = { cancel: () => { cancelled = true; recP.then(r => r && r.stop()); } };
    return {
      async stop() {
        const r = await recP;
        if (!r) return null;
        r.stop();
        const { blob } = await r.done;
        if (cancelled || blob.size < 1500) { setState('idle'); return null; }
        try { return (await transcribe(blob, code)).text; } catch (e) { sarvamFailed(e, 'stt_hold'); if (SR) sttDown = true; setState('idle'); return null; }
      },
      cancel() { cancelled = true; recP.then(r => r && r.stop()); },
    };
  }

  function stop() {
    const c = current; current = null;
    if (c) c.cancel();
    if (synth) synth.cancel();
    if (audioEl) audioEl.pause();
    setState('idle');
  }

  /* Unlock audio playback on the first tap (browsers block sound before a user gesture). */
  function unlock() {
    if (synth) { const u = new SpeechSynthesisUtterance(' '); u.volume = 0; synth.speak(u); }
    if (!audioEl) audioEl = new Audio();
    audioEl.src = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=';
    audioEl.play().catch(() => {});
  }

  return {
    get mode() { return sarvamOn && !sarvamDown && !outage ? 'sarvam' : 'browser'; },
    get downReason() { return sarvamDown; },
    get outage() { return outage; },
    configure({ sarvam, status }) {
      sarvamOn = !!sarvam;
      outage = status === 'simulated_outage';   // not sticky: it ends by itself
      if (sarvam && status && status !== 'ok' && !outage) sarvamDown = status;
    },
    canListen: () => !!SR || (sarvamOn && !sarvamDown && !outage && !!window.MediaRecorder),
    hasVoice: code => (sarvamOn && !sarvamDown) || !!voiceFor(code),
    speak, listen, hold, prefetch, stop, unlock,
    onState(fn) { onState = fn; },
    onNotice(fn) { onNotice = fn; },
  };
})();
