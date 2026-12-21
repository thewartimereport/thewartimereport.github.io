(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const day = n => new Date(Date.UTC(2026, 1, 27 + +n)).toLocaleDateString('en-US', { month: 'long', day: 'numeric', timeZone: 'UTC' });

  const menu = $('#menu'), nav = $('#nav');
  menu.addEventListener('click', () => menu.setAttribute('aria-expanded', nav.classList.toggle('open')));

  // Search: the index loads the first time the dialog opens
  const dlg = $('#search'), q = $('#q'), hits = $('#hits');
  let index, sel = -1;
  const open = () => {
    if (dlg.open) return;
    dlg.showModal(); q.focus();
    index ||= fetch('/assets/js/search-index.json').then(r => r.ok ? r.json() : Promise.reject()).catch(() => { index = null; hits.textContent = 'Search could not load. Check your connection and try again.'; return null; });
  };
  $('#search-open').addEventListener('click', open);
  dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });
  document.addEventListener('keydown', e => {
    if (e.key === '/' && !e.ctrlKey && !e.metaKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); open(); }
  });
  q.addEventListener('input', async () => {
    const text = q.value, terms = text.toLowerCase().split(/\s+/).filter(t => t.length > 1), data = await index;
    if (text !== q.value || !data) return;
    hits.replaceChildren(); sel = -1;
    if (!terms.length) return;
    const found = data.map(p => {
      const t = p.t.toLowerCase(), d = p.d.toLowerCase(), b = p.b.toLowerCase(); let s = 0;
      for (const w of terms) { const x = (t.includes(w) ? 10 : 0) + (d.includes(w) ? 4 : 0) + (b.includes(w) ? 1 : 0); if (!x) return null; s += x; }
      return [s, p];
    }).filter(Boolean).sort((a, b) => b[0] - a[0] || b[1].w.localeCompare(a[1].w)).slice(0, 20);
    if (!found.length) { hits.textContent = `Nothing matches “${text}”. Try a place, person or month.`; return; }
    for (const [, p] of found) {
      const a = document.createElement('a'); a.href = p.u;
      const k = document.createElement('span'), t = document.createElement('b'), d = document.createElement('p');
      k.textContent = p.k + (p.w ? ' · ' + p.w : ''); t.textContent = p.t; d.textContent = p.d;
      a.append(k, t, d); hits.append(a);
    }
  });
  q.addEventListener('keydown', e => {
    if (e.key === 'Enter') e.preventDefault();
    const a = $$('a', hits); if (!a.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + a.length) % a.length; a.forEach((x, i) => x.classList.toggle('on', i === sel)); a[sel].scrollIntoView({ block: 'nearest' }); }
    if (e.key === 'Enter') a[Math.max(sel, 0)].click();
  });

  // Day strip
  $$('.strip').forEach(s => {
    const tip = $('.strip-tip', s), svg = $('svg', s);
    svg.addEventListener('pointermove', e => {
      const r = e.target.closest('rect'); if (!r) return;
      tip.textContent = `Day ${r.dataset.n}, ${day(r.dataset.n)}` + (r.dataset.t ? `: ${r.dataset.t}` : ''); tip.hidden = false;
      const b = svg.getBoundingClientRect(), x = e.clientX - b.left; tip.style.left = Math.max(0, Math.min(b.width - tip.offsetWidth, x - tip.offsetWidth / 2)) + 'px';
    });
    svg.addEventListener('pointerleave', () => tip.hidden = true);
    svg.addEventListener('click', e => { const r = e.target.closest('rect'); if (r) location.href = `/reports/day-${r.dataset.n}.html`; });
  });

  // Charts: crosshair and value
  $$('.chart').forEach(c => {
    const src = $('script', c), data = JSON.parse(src.textContent), unit = src.dataset.unit, svg = $('svg', c), g = $('.hov', c), tip = $('.tip', c);
    svg.addEventListener('pointermove', e => {
      const b = svg.getBoundingClientRect(), k = svg.viewBox.baseVal.width / b.width, x = (e.clientX - b.left) * k;
      const p = data.reduce((a, d) => Math.abs(d[2] - x) < Math.abs(a[2] - x) ? d : a);
      g.removeAttribute('hidden'); $('path', g).setAttribute('transform', `translate(${p[2]} 0)`); $('circle', g).setAttribute('cx', p[2]); $('circle', g).setAttribute('cy', p[3]);
      tip.textContent = `${new Date(p[0] + 'T00:00Z').toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })}: ${unit}${p[1].toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
      tip.hidden = false; tip.style.left = Math.max(0, Math.min(b.width - tip.offsetWidth, p[2] / k + 12)) + 'px';
    });
    svg.addEventListener('pointerleave', () => { g.setAttribute('hidden', ''); tip.hidden = true; });
  });

  // Timeline filter
  const fil = $('.filter');
  if (fil) {
    fil.hidden = false;
    fil.addEventListener('change', e => {
      const v = e.target.value;
      $$('.tl-wrap .ev').forEach(x => x.hidden = !(v === '' || (v === 'major' ? x.classList.contains('major') : x.dataset.cat === v)));
      $$('.tl-wrap section').forEach(s => s.hidden = !$('.ev:not([hidden])', s));
    });
  }

  // Share
  $$('[data-share]').forEach(a => { a.href = a.dataset.share.replace('%u', encodeURIComponent(location.href)).replace('%t', encodeURIComponent(document.title)); a.target = '_blank'; a.rel = 'noopener'; });
  $$('[data-copy]').forEach(b => b.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(location.href); b.textContent = 'Link copied'; } catch { b.textContent = 'Copy the address bar'; }
    setTimeout(() => b.textContent = 'Copy link', 2500);
  }));

  // Newsletter
  $$('.su-form').forEach(f => f.addEventListener('submit', async e => {
    e.preventDefault();
    const msg = $('.su-msg', f), btn = $('button', f);
    if (f.elements.website.value) return;
    btn.disabled = true; msg.textContent = 'Sending…';
    try {
      const r = await fetch('https://wartime-subscribe.thewartimereport.workers.dev', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: f.elements.email.value.trim() }) });
      const d = await r.json(); if (!r.ok || !d.success) throw 0;
      msg.textContent = 'Done. Check your inbox to confirm.'; f.reset();
    } catch { msg.textContent = 'That did not go through. Please try again in a minute.'; }
    btn.disabled = false;
  }));
})();
