/* Patient app (Round 2) inside the Vaido shell: swap emoji for the same stroke icons the staff screens use.
   Emoji draw differently on every phone; the shared icon set keeps every screen in one visual language.
   Only touches what is on screen (text nodes); the spoken text and the data are unchanged. */
(() => {
  const MAP = {
    '🧑‍⚕️': 'user', '🍽️': 'food', '☀️': 'sun', '🌤️': 'sunset', '🌙': 'moon', '⚠️': 'alert', '⬅️': 'arrowLeft',
    '➡️': 'arrowRight', '⏭️': 'skip', '⏹️': 'stop', '🗣️': 'speak', '🎤': 'mic', '✅': 'check', '💊': 'pill',
    '🔊': 'volume', '👪': 'family', '⏳': 'hourglass', '🔁': 'refresh', '✓': 'check', '📞': 'phone', '⏰': 'clock',
    '📅': 'calendar', '✕': 'x', '💬': 'message', '↺': 'refresh', '←': 'arrowLeft', '⌂': 'home', '🌐': 'globe',
    '👆': 'tap', '📟': 'phone', '🙂': 'smile', '💡': 'bulb', '📋': 'counter', '➕': 'plus', '🙏': '',
  };
  const keys = Object.keys(MAP).sort((a, b) => b.length - a.length).map(k => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const RE = new RegExp(`(${keys.join('|')})\\uFE0F?`, 'g');
  const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'INPUT', 'OPTION', 'svg', 'SVG']);

  function swap(node) {
    const text = node.nodeValue;
    RE.lastIndex = 0;
    if (!RE.test(text)) return;
    const frag = document.createDocumentFragment();
    let last = 0;
    text.replace(RE, (m, key, i) => {
      if (i > last) frag.append(text.slice(last, i));
      const name = MAP[key];
      if (name) {
        const span = document.createElement('span');
        span.className = 'pi';
        span.setAttribute('aria-hidden', 'true');
        span.innerHTML = Icon.svg(name, 22);
        frag.append(span);
      }
      last = i + m.length;
    });
    if (last < text.length) frag.append(text.slice(last));
    node.replaceWith(frag);
  }
  function walk(root) {
    if (root.nodeType === 3) { if (root.parentNode && !SKIP.has(root.parentNode.nodeName)) swap(root); return; }
    if (root.nodeType !== 1 || SKIP.has(root.nodeName)) return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: n => (n.parentNode.closest('svg,script,style,textarea') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
    });
    const nodes = [];
    while (w.nextNode()) nodes.push(w.currentNode);
    nodes.forEach(swap);
  }
  const active = () => document.body.classList.contains('patient');
  const targets = () => ['#topbar', '#dock', '#root', '#tabs'].map(s => document.querySelector(s)).filter(Boolean);
  const obs = new MutationObserver(records => {
    if (!active()) return;
    obs.disconnect();
    records.forEach(r => (r.type === 'characterData' ? walk(r.target) : r.addedNodes.forEach(walk)));
    observe();
  });
  function observe() { targets().forEach(t => obs.observe(t, { childList: true, subtree: true, characterData: true })); }
  function run() { if (active()) { obs.disconnect(); targets().forEach(walk); observe(); } }
  new MutationObserver(run).observe(document.body, { attributes: true, attributeFilter: ['class'] });
  document.addEventListener('DOMContentLoaded', () => { observe(); run(); });
})();
