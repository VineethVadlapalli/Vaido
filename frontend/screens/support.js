/* Support desk, for the Vaido team: every ticket the AI support agent could not close, from pharmacists (Help chat
   or support call) and patients (helpline call), plus how many questions the agent answered on its own. */
App.register('support', {
  staff: true,
  wide: true,
  async render(root, epoch) {
    const { esc, api, toast } = App;
    const I = Icon.svg;
    let filter = localStorage.getItem('vaido.sd.filter') || 'open';
    const FILTERS = [['open', 'Open'], ['in_progress', 'In progress'], ['resolved', 'Resolved'], ['all', 'All']];
    const STATUS = { open: 'Open', in_progress: 'In progress', resolved: 'Resolved' };
    const when = iso => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

    function kpi(icon, label, value, sub, tone = '') {
      return `<div class="card kpi ${tone}"><span class="kpi-ic">${I(icon, 18)}</span>
        <small>${esc(label)}</small><b>${value}</b><span>${sub}</span></div>`;
    }

    function from(t) {
      if (t.patient_id) return `<b>${esc(t.patient_name || 'Patient')}</b> (patient) · ${esc(t.pharmacy_name || '')}, ${esc(t.town || '')}`;
      const name = t.asked_by || t.pharmacist_name || 'Pharmacist';
      return `<b>${esc(name)}</b> (pharmacist) · ${t.pharmacy_name ? `${esc(t.pharmacy_name)}, ${esc(t.town || '')}` : 'no store'}`;
    }

    function ticket(t) {
      const next = t.status === 'open' ? `<button type="button" class="btn secondary sm" data-act="in_progress" data-id="${t.id}">${I('play', 14)} Start</button>` : '';
      const close = t.status !== 'resolved'
        ? `<input class="v-input sd-note" data-note="${t.id}" maxlength="500" placeholder="What did you do? (optional)" aria-label="Resolution note for ticket ${t.id}">
           <button type="button" class="btn primary sm" data-act="resolved" data-id="${t.id}">${I('check', 14)} Resolve</button>`
        : `<button type="button" class="btn quiet sm" data-act="open" data-id="${t.id}">${I('refresh', 14)} Reopen</button>`;
      return `<li class="card sd-t ${t.status}">
          <div class="sd-top"><b class="sd-id">#${t.id}</b><span class="sd-chip ${t.channel}">${esc(t.channel_label)}</span>
            <span class="sd-kind">${esc(t.kind_label)}</span><span class="sd-st ${t.status}">${STATUS[t.status]}</span>
            <time datetime="${esc(t.created_at)}">${when(t.created_at)}</time></div>
          <p class="sd-from">${from(t)}</p>
          <blockquote class="sd-q">“${esc(t.question)}”</blockquote>
          ${t.note ? `<p class="sd-note-done">${I('check', 14)} ${esc(t.note)}</p>` : ''}
          <div class="sd-acts">${next}${close}</div>
        </li>`;
    }

    async function load() {
      let d;
      try { d = await api(`/api/support/tickets?status=${filter}`); } catch (e) { toast('Could not load tickets'); return; }
      if (!App.alive(epoch)) return;
      const s = d.stats;
      const pct = s.asked ? Math.round(s.answered_by_ai / s.asked * 100) : 0;
      root.innerHTML = `
        <div class="page-head"><div><h1>Support desk</h1>
          <p>For the Vaido team: questions the AI support agent couldn't answer, from pharmacists (Help chat or support
            call) and patients (helpline call).</p></div></div>
        <div class="kpis">
          ${kpi('message', 'Questions asked', s.asked, 'Help chat, support calls, helpline')}
          ${kpi('check', 'Answered by the AI agent', s.answered_by_ai, s.asked ? `${pct}% with no person needed` : 'none yet', 'good')}
          ${kpi('box', 'Open tickets', s.open + s.in_progress, `${s.in_progress} in progress`, s.open ? 'warn' : '')}
          ${kpi('check', 'Resolved', s.resolved, 'closed by the Vaido team')}
        </div>
        <div class="filters" role="group" aria-label="Show tickets">${FILTERS.map(([id, label]) =>
          `<button type="button" class="chip-btn ${filter === id ? 'on' : ''}" data-f="${id}">${label}</button>`).join('')}</div>
        ${d.tickets.length ? `<ol class="sd-list">${d.tickets.map(ticket).join('')}</ol>`
          : `<section class="card empty-card"><p>No ${filter === 'all' ? '' : STATUS[filter].toLowerCase() + ' '}tickets.
              ${s.asked ? '' : 'Ask something the guide doesn\'t cover on the Help screen to see one arrive here.'}</p></section>`}`;
      root.querySelectorAll('[data-f]').forEach(b => b.addEventListener('click', () => {
        filter = b.dataset.f;
        try { localStorage.setItem('vaido.sd.filter', filter); } catch (e) { /* ok */ }
        load();
      }));
      root.querySelectorAll('[data-act]').forEach(b => b.addEventListener('click', async () => {
        const id = b.dataset.id;
        const noteEl = root.querySelector(`[data-note="${id}"]`);
        b.disabled = true;
        try {
          await api(`/api/support/tickets/${id}`, { method: 'POST',
            body: { status: b.dataset.act, note: b.dataset.act === 'resolved' && noteEl ? noteEl.value : '' } });
          toast(b.dataset.act === 'resolved' ? `Ticket #${id} resolved` : b.dataset.act === 'open' ? `Ticket #${id} reopened` : `Ticket #${id} in progress`);
          Staff.refreshInboxCount();
          load();
        } catch (e) { b.disabled = false; toast('Could not update the ticket'); }
      }));
    }

    await Staff.pharmacy();
    await load();
  },
});
