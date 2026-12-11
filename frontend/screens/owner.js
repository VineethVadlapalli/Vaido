/* Owner dashboard (Phase 6): the chain view, built for 1-30 stores.
   Headline: refills Vaido brought back this month. Eight cards, a weekly chart (plain SVG), a per-store table,
   the stock forecast the owner orders from, and the billing-export import that marks refills collected. */
App.register('owner', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api, toast } = App;
    const I = Icon.svg;
    const rs = n => '₹' + Math.round(n || 0).toLocaleString('en-IN');
    const pc = n => (n == null ? '–' : n + '%');
    let storeId = +(localStorage.getItem('vaido.owner.store') || 0) || null;

    function card(icon, label, value, sub, tone = '') {
      return `<div class="card kpi ${tone}"><span class="kpi-ic">${I(icon, 18)}</span>
        <small>${esc(label)}</small><b>${value}</b><span>${sub}</span></div>`;
    }

    function chart(weeks) {
      const W = 720, H = 240, L = 56, B = 34, T = 14, max = Math.max(1, ...weeks.map(w => Math.max(w.kept_rs, w.lost_rs)));
      const nice = (() => { const p = 10 ** Math.floor(Math.log10(max)); return Math.ceil(max / p) * p; })();
      const bw = (W - L - 10) / weeks.length, y = v => T + (H - T - B) * (1 - v / nice);
      const ticks = [0, nice / 2, nice];
      const label = d => new Date(d + 'T12:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
      return `<svg viewBox="0 0 ${W} ${H}" class="wk-chart" role="img"
          aria-label="Refills kept and lost per week, in rupees, last ${weeks.length} weeks">
        ${ticks.map(t => `<line x1="${L}" x2="${W - 6}" y1="${y(t)}" y2="${y(t)}" class="grid"/>
          <text x="${L - 8}" y="${y(t) + 4}" text-anchor="end" class="ax">${rs(t)}</text>`).join('')}
        ${weeks.map((w, i) => {
          const x = L + i * bw + bw * 0.16, b = bw * 0.32;
          return `<g><title>Week of ${label(w.start)}: kept ${rs(w.kept_rs)} (${w.kept}), lost ${rs(w.lost_rs)} (${w.lost})</title>
            <rect x="${x}" y="${y(w.kept_rs)}" width="${b}" height="${Math.max(0, H - B - y(w.kept_rs))}" rx="3" class="kept"/>
            <rect x="${x + b + 3}" y="${y(w.lost_rs)}" width="${b}" height="${Math.max(0, H - B - y(w.lost_rs))}" rx="3" class="lost"/>
            ${w.kept_rs ? `<text x="${x + b / 2}" y="${y(w.kept_rs) - 5}" text-anchor="middle" class="val">${rs(w.kept_rs)}</text>` : ''}
            <text x="${L + i * bw + bw / 2}" y="${H - 12}" text-anchor="middle" class="ax">${label(w.start)}</text></g>`;
        }).join('')}
      </svg>`;
    }

    async function draw() {
      const s = await api(`/api/owner/summary${storeId ? `?store_id=${storeId}` : ''}`);
      if (!App.alive(epoch)) return;
      const m = s.metrics, co = m.courses;
      const scope = storeId ? s.stores.find(x => x.id === storeId).town : `all ${s.stores.length} stores`;
      root.innerHTML = `
        <div class="page-head">
          <div><h1>${esc(s.pharmacy.name)}</h1>
            <p>Owner <b>${esc(s.pharmacy.owner_name)}</b>. Showing ${esc(scope)}, ${esc(s.month)}.</p></div>
          <div class="own-head-r"><a class="btn quiet sm" href="#roadmap">${I('arrowRight', 16)} Coming next</a>
          <div class="seg-mini" role="group" aria-label="Store">
            <button type="button" data-store="" class="${storeId ? '' : 'on'}">All stores</button>
            ${s.stores.map(x => `<button type="button" data-store="${x.id}" class="${storeId === x.id ? 'on' : ''}">${esc(x.town)}</button>`).join('')}
          </div></div>
        </div>
        <section class="card own-hero">
          <span class="own-hero-ic">${I('rupee', 28)}</span>
          <div><h2>Vaido brought back <em>${rs(s.headline_rs)}</em> of refills this month.</h2>
            <p>${m.refills_kept_month} refill${m.refills_kept_month === 1 ? '' : 's'} collected in ${esc(s.month)} after a Vaido call or a matched bill.
              ${m.refills_lost ? `${rs(m.refills_lost_rs)} of refills were not collected (${m.refills_lost}).` : 'No refills lost.'}</p></div>
        </section>
        <div class="kpis">
          ${card('users', 'Patients enrolled', m.patients, `${s.stores.length} stores`)}
          ${card('shield', 'Consent rate', pc(m.consent_rate), 'agreed to at least one kind of call')}
          ${card('phone', 'Call answer rate', pc(m.answer_rate), `${m.calls_answered} answered, ${m.calls_missed} not answered`)}
          ${card('bell', 'Problem alerts', m.alerts.open + m.alerts.called, `open; ${m.alerts.resolved} resolved`, m.alerts.open ? 'warn' : '')}
          ${card('check', 'Refills kept', rs(m.refills_kept_rs), `${m.refills_kept} collected, all time`, 'good')}
          ${card('x', 'Refills lost', rs(m.refills_lost_rs), `${m.refills_lost} not collected 5 days after run-out`, m.refills_lost ? 'bad' : '')}
          ${card('pill', 'Antibiotic courses completed', pc(co.completion_pct), `${co.completed} completed, ${co.incomplete} incomplete, ${co.active} running`)}
          ${card('clock', 'Average enrolment time', m.avg_enrol_seconds == null ? '–' : m.avg_enrol_seconds + ' s', 'at the counter, per patient')}
        </div>
        <div class="own-grid">
          <section class="card"><div class="card-h"><span class="ri-sm">${I('chart', 18)}</span><h2>Refills per week</h2>
              <span class="aside legend"><i class="kept"></i>Kept <i class="lost"></i>Lost</span></div>
            <div class="card-b">${chart(s.weekly)}</div></section>
          <section class="card"><div class="card-h"><span class="ri-sm">${I('upload', 18)}</span><h2>Billing import</h2></div>
            <div class="card-b">
              <p class="hint flush">Upload the day's bill export (date, patient_phone, medicine, qty, amount), for example from Marg.
                Bills that match an enrolled patient's long-term medicine mark that refill collected.</p>
              <div class="imp-actions">
                <label class="btn primary sm">${I('upload', 16)} Choose CSV<input type="file" accept=".csv,text/csv" id="csv" hidden></label>
                <button class="btn secondary sm" id="sample">${I('play', 16)} Import the sample</button>
                <a class="btn quiet sm" href="/api/billing/sample" download>${I('download', 16)} Sample CSV</a>
              </div>
              <div id="impOut"></div>
            </div></section>
        </div>
        <section class="card table-card"><div class="card-h"><span class="ri-sm">${I('store', 18)}</span><h2>Stores</h2></div>
          <div class="tbl-wrap"><table class="table">
            <thead><tr><th>Store</th><th>Pharmacist</th><th class="num">Patients</th><th class="num">Consent</th><th class="num">Answered</th>
              <th class="num">Open alerts</th><th class="num">Kept</th><th class="num">Lost</th><th class="num">Courses done</th><th class="num">Avg enrol</th></tr></thead>
            <tbody>${s.stores.map(x => `<tr class="${storeId === x.id ? 'sel' : ''}">
              <td><span class="who"><span class="av">${esc(x.town[0])}</span>${esc(x.town)}</span></td><td>${esc(x.pharmacist_name)}</td>
              <td class="num"><b>${x.patients}</b></td><td class="num">${pc(x.consent_rate)}</td><td class="num">${pc(x.answer_rate)}</td>
              <td class="num">${x.alerts.open + x.alerts.called}</td><td class="num">${rs(x.refills_kept_rs)}</td><td class="num">${rs(x.refills_lost_rs)}</td>
              <td class="num">${pc(x.courses.completion_pct)}</td><td class="num">${x.avg_enrol_seconds == null ? '–' : x.avg_enrol_seconds + ' s'}</td></tr>`).join('')}</tbody>
          </table></div></section>
        <section class="card table-card"><div class="card-h"><span class="ri-sm">${I('box', 18)}</span><h2>Stock forecast</h2>
            <span class="aside">Medicines due for refill in the next 7 days, by store</span></div>
          ${s.forecast.length ? `<div class="tbl-wrap"><table class="table">
            <thead><tr><th>Store</th><th>Medicine</th><th class="num">Patients</th><th class="num">Units needed</th><th class="num">Value</th><th>First runs out</th></tr></thead>
            <tbody>${s.forecast.map(f => `<tr><td>${esc(f.store)}</td><td><b>${esc(f.medicine)}</b></td><td class="num">${f.patients}</td>
              <td class="num"><b>${f.units}</b></td><td class="num">${rs(f.value_rs)}</td>
              <td>${new Date(f.first_run_out + 'T12:00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })}</td></tr>`).join('')}</tbody>
          </table></div>` : `<div class="card-b"><p class="hint flush">${I('check', 16)} No long-term medicine runs out in the next 7 days.</p></div>`}
        </section>`;

      root.querySelectorAll('[data-store]').forEach(b => b.addEventListener('click', () => {
        storeId = +b.dataset.store || null;
        try { localStorage.setItem('vaido.owner.store', storeId || ''); } catch (e) { /* ok */ }
        draw();
      }));
      root.querySelector('#csv').addEventListener('change', e => e.target.files[0] && importFile(e.target.files[0]));
      root.querySelector('#sample').addEventListener('click', async () => {
        const blob = await fetch('/api/billing/sample').then(r => r.blob());
        importFile(new File([blob], 'sample_bill_export.csv', { type: 'text/csv' }));
      });
    }

    const WHY = { bad_phone: 'Phone number not valid', not_enrolled: 'Not an enrolled patient', not_a_tracked_refill: 'Not a tracked long-term medicine' };
    async function importFile(file) {
      const fd = new FormData();
      fd.append('file', file);
      if (storeId) fd.append('store_id', storeId);
      let r;
      try { r = await api('/api/billing/import', { method: 'POST', body: fd }); } catch (e) { toast('Could not read that file. It needs date, patient_phone, medicine, qty, amount columns.'); return; }
      await draw();
      root.querySelector('#impOut').innerHTML = `
        <div class="imp-res">
          <p><b>${r.collected} of ${r.rows}</b> bill lines matched a refill: ${rs(r.value_rs)} marked collected.${r.already ? ` ${r.already} already imported.` : ''}</p>
          ${r.unmatched.length ? `<ul>${r.unmatched.map(u => `<li><span class="badge neutral">Line ${u.line}</span> ${esc(u.medicine)}, ${esc(u.phone)}: ${esc(WHY[u.reason] || u.reason)}</li>`).join('')}</ul>` : ''}
        </div>`;
      toast(`${r.collected} refill${r.collected === 1 ? '' : 's'} marked collected`);
    }

    await draw();
    window.addEventListener('vaido:clock', () => App.alive(epoch) && draw().catch(() => {}));
  },
});
