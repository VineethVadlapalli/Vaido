/* A generic basic (feature) phone drawn in HTML: small LCD, green and red keys, 0-9 * # keypad, ring tone.
   Fully keyboard-operable: every key is a <button>; when the phone has focus, digits type, Enter = green, Esc = red. */
const PhoneWidget = (() => {
  const LETTERS = { 1: '', 2: 'abc', 3: 'def', 4: 'ghi', 5: 'jkl', 6: 'mno', 7: 'pqrs', 8: 'tuv', 9: 'wxyz', 0: '␣', '*': '', '#': '' };
  const DTMF = { 1: [697, 1209], 2: [697, 1336], 3: [697, 1477], 4: [770, 1209], 5: [770, 1336], 6: [770, 1477],
    7: [852, 1209], 8: [852, 1336], 9: [852, 1477], '*': [941, 1209], 0: [941, 1336], '#': [941, 1477] };
  let actx = null;
  const ac = () => (actx = actx || new (window.AudioContext || window.webkitAudioContext)());

  function tone(freqs, dur, gain = 0.05, at = 0) {
    try {
      const c = ac(), g = c.createGain(), t0 = c.currentTime + at;
      g.gain.setValueAtTime(0, t0); g.gain.linearRampToValueAtTime(gain, t0 + 0.01);
      g.gain.setValueAtTime(gain, t0 + dur - 0.02); g.gain.linearRampToValueAtTime(0, t0 + dur);
      g.connect(c.destination);
      freqs.forEach(f => { const o = c.createOscillator(); o.type = 'square'; o.frequency.value = f; o.connect(g); o.start(t0); o.stop(t0 + dur); });
    } catch (e) { /* sound is optional */ }
  }
  // An original simple ring pattern: three short rising beeps, twice.
  function ringOnce() {
    [0, 0.18, 0.36, 0.9, 1.08, 1.26].forEach((t, i) => tone([[988], [1175], [1319]][i % 3], 0.14, 0.035, t));
  }

  function mount(el, { onKey = () => {}, onGreen = () => {}, onRed = () => {}, label = 'Basic phone' } = {}) {
    const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#'];
    el.innerHTML = `
      <div class="fp" tabindex="0" role="group" aria-label="${App.esc(label)}: digits press keys, Enter answers, Escape hangs up">
        <div class="fp-ear" aria-hidden="true"></div>
        <div class="fp-brand" aria-hidden="true">● ● ●</div>
        <div class="fp-lcd" aria-live="polite">
          <div class="fp-status"><span class="fp-sig" aria-hidden="true">▂▄▆█</span><span class="fp-clock"></span><span aria-hidden="true">▭</span></div>
          <div class="fp-title"></div>
          <div class="fp-body"></div>
          <div class="fp-foot"></div>
        </div>
        <div class="fp-soft">
          <button class="fp-green" aria-label="Green key: answer">📞</button>
          <button class="fp-red" aria-label="Red key: hang up"><span>📞</span></button>
        </div>
        <div class="fp-keys">${keys.map(k => `<button class="fp-key" data-k="${k}" aria-label="Key ${k}"><b>${k}</b><small>${LETTERS[k]}</small></button>`).join('')}</div>
      </div>`;
    const root = el.querySelector('.fp');
    const q = s => root.querySelector(s);
    function press(k) {
      const b = q(`.fp-key[data-k="${k}"]`);
      if (b) { b.classList.add('down'); setTimeout(() => b.classList.remove('down'), 140); }
      if (DTMF[k]) tone(DTMF[k], 0.12, 0.05);
      onKey(k);
    }
    root.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b) return;
      if (b.classList.contains('fp-green')) onGreen();
      else if (b.classList.contains('fp-red')) onRed();
      else if (b.dataset.k) press(b.dataset.k);
    });
    root.addEventListener('keydown', e => {
      if (e.target.closest('input, textarea, select')) return;
      if (/^[0-9*#]$/.test(e.key)) { e.preventDefault(); press(e.key); }
      else if (e.key === 'Enter' && !e.target.closest('button')) { e.preventDefault(); onGreen(); }
      else if (e.key === 'Escape') { e.preventDefault(); onRed(); }
    });

    let ringTimer = null;
    return {
      el: root,
      show({ title = '', body = '', foot = '', mode = 'idle', clock = '' } = {}) {
        root.dataset.mode = mode;
        q('.fp-title').textContent = title;
        q('.fp-body').textContent = body;
        q('.fp-foot').textContent = foot;
        if (clock) q('.fp-clock').textContent = clock;
      },
      setBody(text) { q('.fp-body').textContent = text; },
      setFoot(text) { q('.fp-foot').textContent = text; },
      setClock(text) { q('.fp-clock').textContent = text; },
      ring(on) {
        clearInterval(ringTimer); ringTimer = null;
        root.classList.toggle('ringing', !!on);
        if (on) { ringOnce(); ringTimer = setInterval(ringOnce, 2600); }
      },
      focus() { root.focus(); },
      destroy() { clearInterval(ringTimer); },
    };
  }

  return { mount };
})();
