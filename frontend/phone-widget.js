/* A generic basic (feature) phone drawn in HTML: colour screen, soft keys, navigation pad, green and red keys,
   0-9 * # keypad, ring tone.
   Fully keyboard-operable: every key is a <button>; when the phone has focus, digits type, Enter = green, Esc = red. */
const PhoneWidget = (() => {
  const LETTERS = { 1: '', 2: 'abc', 3: 'def', 4: 'ghi', 5: 'jkl', 6: 'mno', 7: 'pqrs', 8: 'tuv', 9: 'wxyz', 0: '␣', '*': '', '#': '' };
  const DTMF = { 1: [697, 1209], 2: [697, 1336], 3: [697, 1477], 4: [770, 1209], 5: [770, 1336], 6: [770, 1477],
    7: [852, 1209], 8: [852, 1336], 9: [852, 1477], '*': [941, 1209], 0: [941, 1336], '#': [941, 1477] };
  const SOFT = { idle: ['Menu', 'Names'], ringing: ['Answer', 'Reject'], incall: ['Options', 'End'] };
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
    // A generic candybar feature phone: speaker grille, small colour screen with soft-key labels, soft keys and a
    // round navigation pad between the green and red keys, then the keypad. No brand, no real model copied.
    el.innerHTML = `
      <div class="fp" tabindex="0" role="group" aria-keyshortcuts="0 1 2 3 4 5 6 7 8 9 * # Enter Escape" aria-label="${App.esc(label)}: digits press keys, Enter answers, Escape hangs up">
        <div class="fp-grille" aria-hidden="true"></div>
        <div class="fp-glass">
          <div class="fp-lcd" aria-live="polite">
            <div class="fp-status"><span class="fp-sig" aria-hidden="true"><svg width="18" height="12" viewBox="0 0 18 12"><rect x="0" y="8" width="3" height="4"/><rect x="5" y="5" width="3" height="7"/><rect x="10" y="2.5" width="3" height="9.5"/><rect x="15" y="0" width="3" height="12"/></svg></span><span class="fp-clock"></span><span class="fp-bat" aria-hidden="true"><svg width="22" height="11" viewBox="0 0 22 11"><rect x=".75" y=".75" width="18" height="9.5" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><rect x="3" y="3" width="12" height="5" rx="1"/><rect x="19.5" y="3.5" width="2" height="4" rx="1"/></svg></span></div>
            <div class="fp-big" aria-hidden="true"><b class="fp-big-t"></b><span class="fp-big-d"></span></div>
            <div class="fp-ring-ic" aria-hidden="true">${Icon.svg('phone', 26)}</div>
            <div class="fp-title"></div>
            <div class="fp-body"></div>
            <div class="fp-foot"></div>
            <div class="fp-softlabels" aria-hidden="true"><span class="fp-sl-l"></span><span class="fp-sl-r"></span></div>
          </div>
        </div>
        <div class="fp-nav">
          <button class="fp-soft-l fp-soft-key" aria-label="Left soft key: answer"><i></i></button>
          <button class="fp-green" aria-label="Green key: answer">${Icon.svg('phone', 18)}</button>
          <div class="fp-dpad" aria-hidden="true"><span class="fp-ok"></span></div>
          <button class="fp-soft-r fp-soft-key" aria-label="Right soft key: hang up"><i></i></button>
          <button class="fp-red" aria-label="Red key: hang up"><span>${Icon.svg('phone', 18)}</span></button>
        </div>
        <div class="fp-keys">${keys.map(k => `<button class="fp-key" data-k="${k}" aria-label="Key ${k}"><b>${k}</b><small>${LETTERS[k]}</small></button>`).join('')}</div>
        <div class="fp-mic" aria-hidden="true"></div>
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
      if (b.classList.contains('fp-green') || b.classList.contains('fp-soft-l')) onGreen();
      else if (b.classList.contains('fp-red') || b.classList.contains('fp-soft-r')) onRed();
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
        const [l, r] = SOFT[mode] || SOFT.idle;
        q('.fp-sl-l').textContent = l; q('.fp-sl-r').textContent = r;
        q('.fp-title').textContent = title;
        q('.fp-body').textContent = body;
        q('.fp-foot').textContent = foot;
        if (clock) this.setClock(clock);
      },
      setBody(text) { q('.fp-body').textContent = text; },
      setFoot(text) { q('.fp-foot').textContent = text; },
      setClock(text, iso) {
        q('.fp-clock').textContent = text;
        q('.fp-big-t').textContent = text.replace(/\s?[ap]m$/i, '');
        q('.fp-big-d').textContent = (iso ? new Date(iso) : new Date()).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
      },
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
