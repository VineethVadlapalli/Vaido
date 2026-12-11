/* Strip QR reader (Phase 6). Reads the text printed in the QR on a medicine strip with the browser's BarcodeDetector,
   or jsQR (cdnjs, loaded only when needed) where BarcodeDetector is missing. It reads the label only: it never claims
   a medicine is genuine. A photo, pasted text, or a sample strip work when there is no camera. */
const QrScan = (() => {
  const JSQR = { src: 'https://cdnjs.cloudflare.com/ajax/libs/jsqr/1.4.0/jsQR.js',
    sri: 'sha512-+mRnO4g3gIOjI5DJ5QZZ9GeXdN2a5rSc4Vhgigowv88YJtHMWhxw8j+F8Z7K0uX+1D9J3iJsry4goCRMJV0ltA==' };
  const SAMPLES = [
    'Brand: Glycomet 500 mg; Batch: GM24117; Exp: 08/2027; Mfg: USV Pvt Ltd',
    'Brand: Augmentin 625 Duo; Batch: AB1234; Exp: 05/2027; Mfg: GlaxoSmithKline',
    'Product=Telma 40\nB.No: TL998\nMfg: 04/2025\nExp: 03/2027\nMkt by: Glenmark',
  ];
  let sampleIx = 0;
  let jsqrLoading = null;

  function loadJsQR() {
    if (window.jsQR) return Promise.resolve(window.jsQR);
    jsqrLoading = jsqrLoading || new Promise((ok, fail) => {
      const s = document.createElement('script');
      s.src = JSQR.src; s.integrity = JSQR.sri; s.crossOrigin = 'anonymous'; s.referrerPolicy = 'no-referrer';
      s.onload = () => (window.jsQR ? ok(window.jsQR) : fail(new Error('jsQR missing')));
      s.onerror = () => { jsqrLoading = null; fail(new Error('jsQR did not load')); };
      document.head.appendChild(s);
    });
    return jsqrLoading;
  }

  async function detector() {
    if ('BarcodeDetector' in window) {
      try {
        const formats = await window.BarcodeDetector.getSupportedFormats();
        if (formats.includes('qr_code')) {
          const d = new window.BarcodeDetector({ formats: formats.filter(f => ['qr_code', 'data_matrix'].includes(f)) });
          return async src => ((await d.detect(src))[0] || {}).rawValue || null;
        }
      } catch (e) { /* fall through to jsQR */ }
    }
    const jsQR = await loadJsQR();
    const cv = document.createElement('canvas');
    const ctx = cv.getContext('2d', { willReadFrequently: true });
    return async src => {
      const w = src.videoWidth || src.naturalWidth || src.width, h = src.videoHeight || src.naturalHeight || src.height;
      if (!w || !h) return null;
      cv.width = w; cv.height = h;
      ctx.drawImage(src, 0, 0, w, h);
      const hit = jsQR(ctx.getImageData(0, 0, w, h).data, w, h);
      return hit ? hit.data : null;
    };
  }

  /** Opens the reader; resolves with the QR text, or null if closed. */
  function open() {
    const I = Icon.svg;
    return new Promise(resolve => {
      const dlg = document.createElement('dialog');
      dlg.className = 'qr-dlg';
      dlg.setAttribute('aria-label', 'Scan the strip QR');
      dlg.innerHTML = `<div class="qr-in">
          <h2>Scan the strip's QR</h2>
          <div class="qr-note">${I('shield', 18)}<span>Reads the label: name, batch, expiry, maker. It does not check whether the medicine is genuine.</span></div>
          <div class="qr-view"><span class="qr-msg">Starting the camera…</span></div>
          <div class="qr-row">
            <label class="btn secondary sm">${I('camera', 16)} Photo of the QR<input type="file" accept="image/*" capture="environment" hidden></label>
            <button type="button" class="btn secondary sm" data-act="sample">${I('qr', 16)} Try a sample strip</button>
            <button type="button" class="btn quiet sm" data-act="close">Cancel</button>
          </div>
          <form class="qr-paste"><input class="v-input" placeholder="Or paste the QR text" aria-label="QR text">
            <button class="btn primary sm">Use</button></form>
        </div>`;
      document.body.appendChild(dlg);
      dlg.showModal();
      const $ = s => dlg.querySelector(s);
      let stream = null, done = false, timer = null;

      function finish(text) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (stream) stream.getTracks().forEach(t => t.stop());
        dlg.close(); dlg.remove();
        resolve(text && text.trim() ? text.trim() : null);
      }
      dlg.addEventListener('cancel', e => { e.preventDefault(); finish(null); });
      $('[data-act="close"]').addEventListener('click', () => finish(null));
      $('[data-act="sample"]').addEventListener('click', () => finish(SAMPLES[sampleIx++ % SAMPLES.length]));
      $('.qr-paste').addEventListener('submit', e => { e.preventDefault(); finish($('.qr-paste input').value); });
      $('input[type=file]').addEventListener('change', async e => {
        const f = e.target.files[0];
        if (!f) return;
        const img = new Image();
        img.src = URL.createObjectURL(f);
        await img.decode().catch(() => {});
        try {
          const text = await (await detector())(img);
          if (text) finish(text);
          else App.toast('No QR found in that photo. Try again closer, or paste the text.');
        } catch (err) { App.toast('Could not read the photo here. Paste the text instead.'); }
      });

      (async () => {
        if (!navigator.mediaDevices?.getUserMedia) { $('.qr-msg').textContent = 'No camera here. Use a photo, the sample, or paste the text.'; return; }
        try {
          stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
        } catch (e) { $('.qr-msg').textContent = 'Camera not allowed. Use a photo, the sample, or paste the text.'; return; }
        if (done) { stream.getTracks().forEach(t => t.stop()); return; }
        const v = document.createElement('video');
        v.muted = true; v.playsInline = true; v.srcObject = stream;
        $('.qr-view').innerHTML = '';
        $('.qr-view').append(v, Object.assign(document.createElement('span'), { className: 'qr-frame' }));
        await v.play().catch(() => {});
        let read;
        try { read = await detector(); } catch (e) { App.toast('QR reader not available offline. Paste the text instead.'); return; }
        const loop = async () => {
          if (done) return;
          try { const t = await read(v); if (t) return finish(t); } catch (e) { /* next frame */ }
          timer = setTimeout(loop, 250);
        };
        loop();
      })();
    });
  }

  return { open, SAMPLES };
})();
