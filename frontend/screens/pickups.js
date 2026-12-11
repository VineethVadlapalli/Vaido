/* Pickup queue (Phase 3): refills patients asked for on their refill call (pressed 1 = keep it ready, 2 = deliver).
   Mark ready -> the patient gets a short "your medicine is ready" call. Mark collected -> the next run-out date
   and refill call are planned. Not collected by run-out + 5 days -> lost, which the owner report counts.
   The run-out date is pack size / daily doses: arithmetic on what the pharmacist entered, never advice. */
App.register('pickups', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api } = App;
    const I = Icon.svg;
    await Staff.pharmacy();
    const store = Staff.store();
    let filter = 'requested';
    const rs = v => '₹' + Math.round(v || 0).toLocaleString('en-IN');
    const day = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
    const when = iso => new Date(iso).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const left = n => (n > 1 ? `in ${n} days` : n === 1 ? 'tomorrow' : n === 0 ? 'today' : `${-n} day${n === -1 ? '' : 's'} ago`);
    root.innerHTML = `
      <div class="page-head"><div>
        <h1>Pickups</h1>
        <p>Refills patients asked for on their refill call. Pack them and mark ready: the patient gets a short call. Mark collected when they pick it up.</p>
      </div>
        <label class="switch pk-deliver"><span><b>We deliver</b><small>Calls offer home delivery only when this is on</small></span>
          <input type="checkbox" role="switch" id="delivers" ${store.delivers ? 'checked' : ''}></label>
      </div>
      <div class="pk-stats" id="stats"></div>
      <div class="filters pk-filters" role="group" aria-label="Filter">
        <button class="chip-btn on" data-f="requested">To prepare <b class="n-requested"></b></button>
        <button class="chip-btn" data-f="ready">Ready on the shelf <b class="n-ready"></b></button>
        <button class="chip-btn" data-f="due">Due this week <b class="n-due"></b></button>
        <button class="chip-btn" data-f="collected">Collected</button>
        <button class="chip-btn" data-f="lost">Lost <b class="n-lost"></b></button>
      </div>
      <div id="list" class="alerts"></div>`;
    root.querySelector('#delivers').addEventListener('change', async e => {
      const on = e.target.checked;
      await api(`/api/stores/${store.id}/delivery`, { method: 'POST', body: { delivers: on } });
      await Staff.pharmacy(true);
      App.toast(on ? 'Calls now offer home delivery' : 'Calls no longer offer home delivery');
    });
    const mine = root.querySelector('#list');
    const alive = () => App.alive(epoch) && root.contains(mine);
    const av = name => `<span class="av">${esc((name || '?').trim()[0])}</span>`;

    function orderCard(o) {
      const runOut = o.run_out_date ? `Runs out ${esc(day(o.run_out_date))}, ${esc(left(o.days_left))}` : '';
      const tags = [
        o.delivery_requested ? `<span class="badge accent">${I('pin', 12)} Home delivery</span>` : `<span class="badge neutral">${I('store', 12)} Pickup at counter</span>`,
        o.status === 'ready' ? `<span class="badge brand">${I('check', 12)} Ready since ${esc(when(o.ready_at))}</span>` : '',
        o.status === 'collected' ? `<span class="badge ok">${I('check', 12)} Collected ${esc(when(o.collected_at))}</span>` : '',
        o.status === 'lost' ? `<span class="badge danger">${I('x', 12)} Lost: not collected within 5 days of run-out</span>` : '',
      ].join('');
      const act = {
        requested: `<button class="btn primary sm" data-act="ready">${I('check', 16)} Mark ready</button>`,
        ready: `<button class="btn primary sm" data-act="collected">${I('check', 16)} Mark collected</button>`,
        lost: `<button class="btn quiet sm" data-act="collected">Came back: mark collected</button>`,
      }[o.status] || '';
      return `
        <article class="card al pk" data-id="${o.id}">
          ${av(o.patient_name)}
          <div>
            <div class="al-who">${esc(o.patient_name)} <span class="pk-med">${I('pill', 14)} ${esc(o.medicine)}</span></div>
            <div class="al-meta">${esc(o.phone)}. ${runOut}</div>
            <div class="pk-tags">${tags}</div>
          </div>
          <div class="pk-side"><span class="pk-val">${rs(o.value_rs)}</span>${act ? `<div class="al-actions">${act}</div>` : ''}</div>
        </article>`;
    }
    function dueCard(d) {
      const c = d.call;
      const status = !c ? 'No refill call (no refill-call consent)'
        : c.status === 'scheduled' ? `Refill call ${when(c.scheduled_at)}`
        : c.keypress === '3' ? 'Pressed 3: wants to talk to you'
        : c.status === 'no_answer' ? 'Did not answer the refill call'
        : c.status === 'ringing' ? 'Refill call ringing now'
        : 'Refill call made, no choice pressed';
      return `
        <article class="card al pk">
          ${av(d.patient_name)}
          <div>
            <div class="al-who">${esc(d.patient_name)} <span class="pk-med">${I('pill', 14)} ${esc(d.medicine)}</span></div>
            <div class="al-meta">${esc(d.phone)}. Runs out ${esc(day(d.run_out_date))}, ${esc(left(d.days_left))}</div>
            <div class="pk-tags"><span class="badge neutral">${I('phone', 12)} ${esc(status)}</span></div>
          </div>
          <div class="pk-side"><span class="pk-val">${rs(d.value_rs)}</span></div>
        </article>`;
    }
    const EMPTY = {
      requested: ['check', 'Nothing to prepare', 'When a patient presses 1 or 2 on their refill call, the refill appears here.'],
      ready: ['store', 'Nothing waiting on the shelf', 'Refills you mark ready wait here until the patient collects them.'],
      due: ['calendar', 'No refills due this week', 'Long-term medicines that run out in the next 7 days appear here.'],
      collected: ['check', 'No refills collected yet', 'Collected refills count as refills kept in the owner report.'],
      lost: ['check', 'No refills lost', 'A refill not collected within 5 days of running out is counted as lost.'],
    };

    async function draw() {
      const d = await api(`/api/refills?store_id=${store.id}`);
      if (!alive()) return;
      Staff.setPickupCount(d.counts.requested + d.counts.ready);
      for (const k of ['requested', 'ready', 'lost']) root.querySelector('.n-' + k).textContent = d.counts[k] || '';
      root.querySelector('.n-due').textContent = d.due_soon.length || '';
      root.querySelector('#stats').innerHTML = `
        <div class="card pk-stat"><small>To prepare</small><b>${d.counts.requested}</b></div>
        <div class="card pk-stat"><small>Ready on the shelf</small><b>${d.counts.ready}</b></div>
        <div class="card pk-stat ok"><small>Refills kept this month</small><b>${rs(d.kept_this_month.value_rs)}</b><span>${d.kept_this_month.count} collected</span></div>
        <div class="card pk-stat lost"><small>Refills lost</small><b>${rs(d.lost_total.value_rs)}</b><span>${d.lost_total.count} not collected</span></div>`;
      const rows = filter === 'due' ? d.due_soon : d.orders.filter(o => o.status === filter);
      const [ic, title, text] = EMPTY[filter];
      root.querySelector('#list').innerHTML = rows.length
        ? rows.map(filter === 'due' ? dueCard : orderCard).join('')
        : `<div class="card empty">${I(ic, 28)}<b>${title}</b>${text}</div>`;
    }
    root.querySelector('#list').addEventListener('click', async e => {
      const b = e.target.closest('[data-act]');
      if (!b) return;
      const id = b.closest('[data-id]').dataset.id;
      b.disabled = true;
      try {
        await api(`/api/refills/${id}/${b.dataset.act}`, { method: 'POST' });
        App.toast(b.dataset.act === 'ready' ? 'Marked ready. The patient gets a short call now.' : 'Collected. The next refill call is planned.');
      } catch (err) { App.toast('Could not update: ' + err.message); }
      draw();
    });
    root.querySelectorAll('.filters [data-f]').forEach(b => b.addEventListener('click', () => {
      filter = b.dataset.f;
      root.querySelectorAll('.filters [data-f]').forEach(x => x.classList.toggle('on', x === b));
      draw();
    }));
    const iv = setInterval(() => (alive() ? draw() : clearInterval(iv)), 5000);
    const onClock = () => (alive() ? draw() : window.removeEventListener('vaido:clock', onClock));
    window.addEventListener('vaido:clock', onClock);
    draw();
  },
});
