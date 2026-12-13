const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const NS = 'http://www.w3.org/2000/svg';
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

// toasts: auto-dismiss flashed messages
setTimeout(() => $$('.toast').forEach(t => t.remove()), 6000);
$$('.toast').forEach(t => t.addEventListener('click', () => t.remove()));

// notification bell
const bell = $('#bell');
if (bell) {
  const dd = $('#bell-dd');
  bell.addEventListener('click', async e => {
    e.stopPropagation();
    dd.classList.toggle('open');
    if (!dd.classList.contains('open')) return;
    const rows = await (await fetch('/api/notifications')).json();
    $('#bell-items').innerHTML = rows.length ? rows.map(n =>
      `<div class="it"><span class="badge b-${n.kind}">${n.kind}</span> ${esc(n.message)}<small>${esc(n.created_at)}</small></div>`).join('')
      : '<div class="it muted">No notifications yet</div>';
  });
  document.addEventListener('click', e => { if (!dd.contains(e.target)) dd.classList.remove('open'); });
}

// confirm dialogs
$$('form[data-confirm]').forEach(f => f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));

// ---------- charts (pure SVG) ----------
function el(name, attrs = {}, parent) {
  const n = document.createElementNS(NS, name);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(n);
  return n;
}

function groupedBars(target, data) {
  const host = typeof target === 'string' ? $(target) : target;
  if (!host || !data.length) return;
  const W = 640, H = 260, L = 40, B = 28, T = 10;
  const svg = el('svg', {viewBox: `0 0 ${W} ${H}`, class: 'chart'}, host);
  const max = Math.max(...data.flatMap(d => [d.delivered_kg, d.wasted_kg]), 10);
  const step = Math.ceil(max / 4 / 10) * 10, top = step * 4;
  for (let i = 0; i <= 4; i++) {
    const y = T + (H - T - B) * (1 - i / 4);
    el('line', {x1: L, x2: W, y1: y, y2: y, stroke: '#e3e9e5'}, svg);
    el('text', {x: L - 6, y: y + 4, 'text-anchor': 'end'}, svg).textContent = step * i;
  }
  const gw = (W - L) / data.length, bw = Math.min(26, gw / 3);
  data.forEach((d, i) => {
    const cx = L + gw * i + gw / 2;
    [[d.delivered_kg, '#1f8a5b', -bw], [d.wasted_kg, '#e0775a', 0]].forEach(([v, c, off]) => {
      const h = (H - T - B) * v / top;
      const r = el('rect', {x: cx + off, y: H - B - h, width: bw - 2, height: h, fill: c, rx: 3}, svg);
      el('title', {}, r).textContent = `${v} kg`;
    });
    el('text', {x: cx, y: H - 8, 'text-anchor': 'middle'}, svg).textContent = d.month.slice(2);
  });
}

function hbars(target, data, labelKey, valKey, suffix) {
  const host = $(target);
  if (!host) return;
  host.innerHTML = data.map(d => {
    const v = Number(d[valKey]);
    const cls = v > 35 ? 'bad' : v > 15 ? 'warn' : '';
    return `<div style="margin-bottom:12px"><div class="row spread"><span>${esc(d[labelKey])}</span><b>${v}${suffix}</b></div>
      <div class="bar ${cls}"><i style="width:${Math.min(v, 100)}%"></i></div></div>`;
  }).join('');
}

function geoMap(target, donors, recips) {
  const host = $(target);
  if (!host) return;
  const pts = [...donors, ...recips];
  const lats = pts.map(p => +p.lat), lons = pts.map(p => +p.lon);
  const [la0, la1, lo0, lo1] = [Math.min(...lats), Math.max(...lats), Math.min(...lons), Math.max(...lons)];
  const W = 640, H = 330, P = 36;
  const X = lo => P + (W - 2 * P) * (lo - lo0) / ((lo1 - lo0) || 1);
  const Y = la => H - P - (H - 2 * P) * (la - la0) / ((la1 - la0) || 1);
  const svg = el('svg', {viewBox: `0 0 ${W} ${H}`, class: 'chart'}, host);
  el('rect', {width: W, height: H, fill: '#eef4f0', rx: 12}, svg);
  for (let i = 1; i < 8; i++) {
    el('line', {x1: i * W / 8, x2: i * W / 8, y1: 0, y2: H, stroke: '#dde8e1'}, svg);
    el('line', {y1: i * H / 8, y2: i * H / 8, x1: 0, x2: W, stroke: '#dde8e1'}, svg);
  }
  donors.forEach(p => {
    const g = el('g', {}, svg);
    el('circle', {cx: X(+p.lon), cy: Y(+p.lat), r: 8, fill: '#1f8a5b', stroke: '#fff', 'stroke-width': 2}, g);
    el('title', {}, g).textContent = 'Donor: ' + p.name;
  });
  recips.forEach(p => {
    const g = el('g', {}, svg), x = X(+p.lon), y = Y(+p.lat);
    el('path', {d: `M${x},${y - 10} L${x + 9},${y + 7} L${x - 9},${y + 7} Z`, fill: '#e09b1a', stroke: '#fff', 'stroke-width': 2}, g);
    el('title', {}, g).textContent = 'Recipient: ' + p.name;
  });
}

// ---------- match preview modal ----------
async function previewMatches(rid) {
  const bg = $('#modal-bg'), body = $('#modal-body');
  body.innerHTML = '<div class="empty">Scoring candidates…</div>';
  bg.classList.add('open');
  const res = await (await fetch('/api/preview/' + rid)).json();
  if (res.error) { body.innerHTML = `<div class="empty">${esc(res.error)}</div>`; return; }
  if (!res.rows.length) { body.innerHTML = '<h2>Match preview</h2><div class="empty">No fresh, nearby stock in this category right now.</div>'; return; }
  const r0 = res.rows[0];
  body.innerHTML = `<h2>Match preview for request #${rid} <span class="muted">(need ${r0.qty_needed}, remaining ${r0.remaining_need})</span></h2>
    <div class="legend"><span><b style="background:#1f8a5b"></b>Distance ×${r0.w_dist}</span><span><b style="background:#e09b1a"></b>Expiry (FEFO) ×${r0.w_exp}</span><span><b style="background:#2f7fd1"></b>Quantity fit ×${r0.w_qty}</span></div>
    <div class="tablewrap"><table><tr><th>Item</th><th>Donor</th><th>Distance</th><th>Left</th><th>Avail</th><th>Score breakdown</th><th>Score</th><th>Would take</th></tr>` +
    res.rows.map(r => `<tr><td>${esc(r.item_name)}</td><td>${esc(r.donor)}</td><td>${r.dist_km} km</td><td>${r.hours_left} h</td><td>${r.quantity_available}</td>
      <td><div class="scorebar" title="distance / expiry / quantity">
        <i style="width:${r.dist_score * r.w_dist * 100}%;background:#1f8a5b"></i>
        <i style="width:${r.exp_score * r.w_exp * 100}%;background:#e09b1a"></i>
        <i style="width:${r.qty_score * r.w_qty * 100}%;background:#2f7fd1"></i></div></td>
      <td><b>${r.score}</b></td><td>${r.allocate_qty > 0 ? `<span class="badge b-success">${r.allocate_qty}</span>` : '<span class="muted">–</span>'}</td></tr>`).join('') +
    '</table></div>';
}
$('#modal-bg')?.addEventListener('click', e => { if (e.target.id === 'modal-bg') e.target.classList.remove('open'); });
