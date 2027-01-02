// The whole site: a home page with a map and menu of neighborhoods, and one page per series at #logan-square.
// Data: data/index.json (written by scripts/heatmap_resale.py in the same run as the map's file) and data/places.json (names, neighbors) data/shapes.json (map outlines) and data/cpi.json (consumer prices, from scripts/build.py).
(() => {
const $ = (id) => document.getElementById(id), BRAND = $('brand').textContent;
const RECESSIONS = [['2001-03', '2001-11'], ['2007-12', '2009-06'], ['2020-02', '2020-04']];   // NBER peak to trough
const RANGES = [['5', '5 years'], ['10', '10 years'], ['20', '20 years'], ['0', 'All']];
const mi = (s) => +s.slice(0, 4) * 12 + +s.slice(5, 7) - 1, iso = (m) => Math.floor(m / 12) + '-' + String(m % 12 + 1).padStart(2, '0');
const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' '), my = (m) => MON[m % 12] + ' ' + Math.floor(m / 12);
const signed = (v, d = 1) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d) + '%';
const UNITS = {
  index: { fmt: (v) => v.toFixed(1), tick: (v) => String(v), name: 'Index, average of 2000 = 100' },
  yoy: { fmt: (v) => signed(v), tick: (v) => (v < 0 ? '−' : '') + Math.abs(v) + '%', name: 'Percent change from a year ago' },
  price: { fmt: (v) => '$' + v + ',000', tick: (v) => v ? '$' + v + 'K' : '$0', name: 'Typical home, in dollars' },
};
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
const link = (p) => { const a = el('a', p.name); a.href = '#' + p.slug; return a; };
const S = { real: false, hood: '22', place: null, unit: 'index', vs: '', city: false, years: '0', all: false };
let D, CPI, P = [], byId = {}, bySlug = {}, END;

// A series is {start month, values}. Index numbers begin in `from`; yearly changes and dollars in `later`.
// With S.real they are after inflation: dollars of the latest month, and the index still averages 100 in 2000.
const cpi = (m) => CPI.cpi[Math.min(m - mi(CPI.from), CPI.cpi.length - 1)];
const DEFLATE = { index: (v, m) => v * CPI.base / cpi(m), yoy: (v, m) => ((1 + v / 100) * cpi(m - 12) / cpi(m) - 1) * 100, price: (v, m) => Math.round(v * cpi(END) / cpi(m)) };
const raw = (p, unit) => p[unit] ? { from: mi(unit === 'index' ? D.from : D.later), v: p[unit] } : null;
const real = (p, unit) => { const s = raw(p, unit); if (!s) return s; const k = '_' + unit; p[k] = p[k] || s.v.map((v, i) => DEFLATE[unit](v, s.from + i)); return { from: s.from, v: p[k] }; };
const series = (p, unit) => S.real ? real(p, unit) : raw(p, unit), latest = (p, unit) => series(p, unit).v.at(-1);
const unitName = (unit) => !S.real ? UNITS[unit].name : unit === 'price' ? `Typical home, in ${my(END)} dollars` : unit === 'yoy' ? 'Percent change from a year ago, after inflation' : 'Index after inflation, average of 2000 = 100';
const at = (s, m) => s.v[m - s.from];

function niceStep(span, n) { const r = span / n, k = 10 ** Math.floor(Math.log10(r)); return [1, 2, 2.5, 5, 10].map((x) => x * k).find((x) => x >= r && x >= 1 && Number.isInteger(x)) || 10 * k; }

const drawn = new Map(), ro = new ResizeObserver((es) => es.forEach((e) => { const f = drawn.get(e.target); if (f && e.contentRect.width) f(); }));
function chart(box, lines, unit, years, label) {
  const draw = () => {
    const W = box.clientWidth; if (!W) return;
    const H = W < 560 ? 290 : Math.min(420, Math.round(W * .36)), L = unit === 'price' ? 54 : 44, R = 14, T = 10, B = 26, U = UNITS[unit];
    const first = Math.min(...lines.map((l) => l.s.from)), x0 = +years ? Math.max(first, END - years * 12) : first, x1 = END;
    let lo = Infinity, hi = -Infinity;
    for (const l of lines) for (let m = Math.max(x0, l.s.from); m <= x1; m++) { const v = at(l.s, m); lo = Math.min(lo, v); hi = Math.max(hi, v); }
    if (unit === 'yoy') { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    const step = niceStep((hi - lo) || 1, H < 300 ? 4 : 6); lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
    const X = (m) => L + (m - x0) / (x1 - x0) * (W - L - R), Y = (v) => T + (hi - v) / (hi - lo) * (H - T - B);
    let g = '';
    for (const [a, b] of RECESSIONS) { const p = Math.max(mi(a), x0), q = Math.min(mi(b), x1); if (q > p) g += `<rect x="${X(p)}" y="${T}" width="${X(q) - X(p)}" height="${H - T - B}" fill="var(--rec)"/>`; }
    for (let v = lo; v <= hi + 1e-6; v += step) g += `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(${unit === 'yoy' && v === 0 ? '--s0' : '--grid'})"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${U.tick(v)}</text>`;
    const span = (x1 - x0) / 12, every = [1, 2, 5, 10].find((n) => span / n <= (W - L - R) / 58);
    for (let y = Math.ceil(x0 / 12); y * 12 <= x1; y++) if (y % every === 0) g += `<line x1="${X(y * 12)}" x2="${X(y * 12)}" y1="${H - B}" y2="${H - B + 5}" stroke="var(--s0)"/><text x="${Math.min(X(y * 12), W - 18)}" y="${H - 6}" text-anchor="middle">${y}</text>`;
    for (const l of [...lines].reverse()) {
      let d = ''; for (let m = Math.max(x0, l.s.from); m <= x1; m++) d += (d ? 'L' : 'M') + X(m).toFixed(1) + ' ' + Y(at(l.s, m)).toFixed(1);
      g += `<path d="${d}" fill="none" stroke="var(${l.color})" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${X(x1)}" cy="${Y(at(l.s, x1))}" r="4" fill="var(${l.color})"/>`;
    }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" tabindex="0" role="img"><g>${g}</g><g class="cross"></g></svg><div class="tip" hidden></div>`;
    const svg = box.firstChild, cross = svg.lastChild, tip = box.lastChild; let cur = x1;
    svg.setAttribute('aria-label', label + '. Use the left and right arrow keys to read each month.');
    const show = (m) => {
      cur = m = Math.max(x0, Math.min(x1, m)); const on = lines.filter((l) => m >= l.s.from);
      cross.innerHTML = `<line x1="${X(m)}" x2="${X(m)}" y1="${T}" y2="${H - B}" stroke="var(--s0)"/>` + on.map((l) => `<circle cx="${X(m)}" cy="${Y(at(l.s, m))}" r="4.5" fill="var(${l.color})" stroke="var(--pop)" stroke-width="2"/>`).join('');
      tip.replaceChildren(el('em', my(m)), ...on.map((l) => { const r = el('div'), i = el('i'); i.style.background = `var(${l.color})`; r.append(i, el('b', U.fmt(at(l.s, m))), ' ' + l.name); return r; }));
      tip.hidden = false; const w = tip.offsetWidth; tip.style.left = Math.max(0, Math.min(W - w, X(m) > W / 2 ? X(m) - w - 12 : X(m) + 12)) + 'px';
    };
    const hide = () => { cross.innerHTML = ''; tip.hidden = true; };
    const point = (e) => show(Math.round(x0 + (e.clientX - svg.getBoundingClientRect().left - L) / (W - L - R) * (x1 - x0)));
    svg.addEventListener('pointermove', point); svg.addEventListener('pointerdown', point); svg.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse') hide(); });
    svg.addEventListener('keydown', (e) => { const k = { ArrowLeft: -1, ArrowRight: 1, PageUp: -12, PageDown: 12 }[e.key]; if (k) { e.preventDefault(); show(tip.hidden ? x1 : cur + k); } if (e.key === 'Escape') hide(); });
    svg.addEventListener('blur', hide);
  };
  drawn.set(box, draw); ro.observe(box); draw();
}

function home() {
  const c = byId.chicago, last = latest(c, 'index'), yo = latest(c, 'yoy');
  $('lead').textContent = S.real ? `After inflation, the same homes in Chicago sell for ${Math.abs(last - 100).toFixed(0)}% ${last < 100 ? 'less' : 'more'} than they did in 2000` : `The same homes in Chicago sell for ${(last / 100).toFixed(1)} times what they did in 2000`;
  $('leadsub').textContent = `The ${S.real ? 'inflation-adjusted ' : ''}index stood at ${last.toFixed(1)} in ${my(END)}, where the average of 2000 is 100, ${yo < 0 ? 'down' : 'up'} ${Math.abs(yo).toFixed(1)}% in a year. It follows ${Math.round(c.pairs / 1000)},000 pairs of sales of the same homes.`;
  chart($('herochart'), [{ name: 'Chicago', s: series(c, 'index'), color: '--s1' }], 'index', '0', `Chicago: ${unitName('index')}`); paint();
  choose(S.hood);
}

// The map and its menu: both pick the neighborhood whose chart shows beside them
const BINS = [[75, 'Under 75%'], [100, '75 to 100%'], [125, '100 to 125%'], [150, '125 to 150%'], [Infinity, '150% or more']], grown = (p) => Math.round(latest(p, 'index') - 100);
// after inflation some places are below 2000, so the colors split at zero: orange down, blue up
const REAL = [[-15, 'Down more than 15%'], [0, 'Down up to 15%'], [15, 'Up under 15%'], [30, 'Up 15 to 30%'], [Infinity, 'Up 30% or more']];
const shade = (p) => p.index ? `var(--${S.real ? 'r' : 'm'}${(S.real ? REAL : BINS).findIndex(([top]) => grown(p) < top)})` : 'var(--none)';
const reveal = () => { if (innerWidth <= 760) $('side').scrollIntoView({ block: 'start' }); };      // on a phone the chart sits below the map
function map(shapes) {
  const svg = $('map').firstElementChild, tip = $('map').lastElementChild;
  svg.innerHTML = shapes.map((s) => `<path data-id="${s.id}" d="${s.d}" />`).join('') + '<path class="on"/>';
  $('hood').append(...P.filter((p) => p.id !== 'chicago').map((p) => new Option(p.name, p.id)));
  $('hood').addEventListener('change', (e) => { choose(e.target.value); reveal(); });
  svg.addEventListener('click', (e) => { const id = e.target.dataset.id; if (!id) return; choose(id); tip.hidden = true; reveal(); });
  svg.addEventListener('pointermove', (e) => {
    const p = byId[e.target.dataset.id]; if (!p || e.pointerType !== 'mouse') { tip.hidden = true; return; }
    tip.replaceChildren(el('b', p.name), el('em', p.index ? `${signed(grown(p), 0)} since 2000${S.real ? ', after inflation' : ''}` : 'Too few resales')); tip.hidden = false;
    const r = $('map').getBoundingClientRect(), x = e.clientX - r.left; tip.style.left = Math.max(0, Math.min(r.width - tip.offsetWidth, x + 14)) + 'px'; tip.style.top = e.clientY - r.top + 16 + 'px';
  });
  svg.addEventListener('pointerleave', () => { tip.hidden = true; });
}
function paint() {
  for (const e of $('map').querySelectorAll('[data-id]')) e.setAttribute('fill', shade(byId[e.dataset.id]));
  $('key').replaceChildren(el('span', `Map colors: price change of the same homes since 2000${S.real ? ', after inflation' : ''}`), ...[...(S.real ? REAL : BINS).map(([, t], k) => [t, `var(--${S.real ? 'r' : 'm'}${k})`]), ['Too few resales', 'var(--none)']].map(([t, c]) => { const e = el('span'), i = el('i'); i.style.background = c; e.append(i, t); return e; }));
  for (const b of document.querySelectorAll('.real input')) b.checked = S.real;
}
function choose(id) {
  const p = byId[S.hood = id]; $('hood').value = id;
  $('map').querySelector('.on').setAttribute('d', $('map').querySelector(`[data-id="${id}"]`).getAttribute('d'));
  for (const k of ['hoodstats', 'hoodlegend', 'hoodchart']) $(k).hidden = !p.index;
  $('hoodnote').textContent = p.index ? '' : TOOFEW(p); const a = $('hoodlink'); a.href = '#' + p.slug; a.parentNode.hidden = !p.index; a.textContent = `Open the full ${p.name} chart and data`; if (!p.index) return;
  $('hoodstats').replaceChildren(stat(latest(p, 'index').toFixed(1), `Index in ${my(END)}${S.real ? ', after inflation' : ''}`), stat(signed(latest(p, 'yoy')), `In a year${S.real ? ' after inflation' : ''}, likely within ${p.err.toFixed(1)} points`), stat('$' + p.price.at(-1) + ',000', 'Typical home'));
  const lines = [{ name: p.name, s: series(p, 'index'), color: '--s1' }, { name: 'Chicago overall', s: series(byId.chicago, 'index'), color: '--s0' }];
  legend($('hoodlegend'), lines, 'index'); chart($('hoodchart'), lines, 'index', '0', `${p.name} and Chicago overall: ${unitName('index')}`);
}
const TOOFEW = (p) => `There have been only ${p.pairs} usable pairs of sales of the same home here since 2000. It takes 200 to draw a line worth trusting, so this neighborhood has no chart.`;
const stat = (b, t) => { const d = el('div'); d.append(el('b', b), el('small', t)); return d; };
const legend = (box, lines, unit) => box.replaceChildren(el('span', unitName(unit)), ...(lines.length > 1 ? lines.map((l) => { const e = el('span'), i = el('i'); i.style.background = `var(${l.color})`; e.append(i, l.name); return e; }) : []));

function fact(k, v) { const d = el('div'); d.append(el('dt', k), el('dd', v)); return d; }
function page(p) {
  const city = p.id === 'chicago', yo = p.yoy && latest(p, 'yoy'), after = S.real ? ', after inflation' : '';
  const whole = el('span', 'same-home'); whole.style.whiteSpace = 'nowrap'; $('name').replaceChildren(p.name + ' ', whole, ' price index');
  $('desc').textContent = !p.index ? TOOFEW(p) : (city ? 'What the same homes across the city have sold for over time' : `What the same homes in ${p.name} have sold for over time`) + `, from ${p.pairs.toLocaleString('en-US')} pairs of sales since 2000.` + (p.also ? ` Includes all or part of ${p.also.join(', ').replace(/, ([^,]*)$/, ' and $1')}.` : '');
  $('has').hidden = !p.index; $('nearwrap').hidden = !p.near;
  if (p.near) $('near').replaceChildren(...p.near.map((i) => link(byId[i])));
  if (!p.index) return;
  for (const e of document.querySelectorAll('.adj')) e.textContent = after;
  const last = latest(p, 'index');
  $('stats').replaceChildren(stat(last.toFixed(1), `Index in ${my(END)}, where the average of 2000 is 100${after}`), stat(signed(yo), 'Change in a year' + after + (p.err ? `, likely within ${p.err.toFixed(1)} points` : '')),
    ...(p.price ? [stat('$' + p.price.at(-1) + ',000', 'About what the typical home here would sell for')] : []));
  // the high before the crash, the low after it, and when the old high came back
  const s = series(p, 'index'); let hi = mi('2004-01'), lo; for (let m = hi; m <= mi('2009-12'); m++) if (at(s, m) > at(s, hi)) hi = m;
  lo = hi; for (let m = hi; m <= mi('2015-12'); m++) if (at(s, m) < at(s, lo)) lo = m;
  let back = null; for (let m = lo; m <= END; m++) if (at(s, m) >= at(s, hi)) { back = m; break; }
  $('facts').replaceChildren(fact('High before the 2008 crash', `${at(s, hi).toFixed(1)} in ${my(hi)}`), fact('Low after it', `${at(s, lo).toFixed(1)} in ${my(lo)}`), fact('Drop from high to low', signed((at(s, lo) / at(s, hi) - 1) * 100, 0)),
    fact('Passed the old high', back ? my(back) : 'Not yet'), fact('Change since the low', signed((last / at(s, lo) - 1) * 100, 0)), fact('Change since 2000', signed(last - 100, 0)));
  const pick = P.filter((o) => o.index && o !== p && o.id !== 'chicago'); if (S.vs === p.id) S.vs = '';
  $('vs').replaceChildren(new Option('Nothing else', ''), ...pick.map((o) => new Option(o.name, o.id))); $('vs').value = S.vs;
  const un = [...$('unit').options].find((o) => o.value === 'price'); un.disabled = un.hidden = city; if (city && S.unit === 'price') S.unit = 'index';
  $('copy').textContent = 'Copy data'; rows(p); view();
}
function rows(p) {
  const head = el('tr'); ['Month', 'Index', 'From a year ago', ...(p.price ? ['Typical home'] : [])].forEach((t) => head.append(el('th', t))); $('th').replaceChildren(head);
  const out = [], from = mi(D.from); for (let m = END; m >= (S.all ? from : END - 5); m--) {
    const r = el('tr'); ['index', 'yoy', ...(p.price ? ['price'] : [])].reduce((_, u) => { const v = at(series(p, u), m); r.append(el('td', v == null ? '' : UNITS[u].fmt(v))); }, r.append(el('td', my(m)))); out.push(r);
  }
  $('tb').replaceChildren(...out); $('more').textContent = S.all ? 'Show recent months' : 'Show every month';
}
function view() {
  const p = S.place, city = p.id === 'chicago', dollars = S.unit === 'price';
  $('unit').value = S.unit; for (const b of document.querySelectorAll('.real input')) b.checked = S.real; $('citywrap').hidden = city || dollars; $('city').checked = S.city;
  const lines = [{ name: p.name, s: series(p, S.unit), color: '--s1' }]; if (S.vs) lines.push({ name: byId[S.vs].name, s: series(byId[S.vs], S.unit), color: '--s2' });
  if (S.city && !city && !dollars) lines.push({ name: 'Chicago overall', s: series(byId.chicago, S.unit), color: '--s0' });
  legend($('legend'), lines, S.unit);
  for (const b of $('range').children) b.setAttribute('aria-pressed', b.value === S.years);
  $('cnote').textContent = S.unit === 'yoy' ? 'Each month compares the latest three months with the same three a year before.' : dollars ? 'The median home, valued by bringing its last sale to each month’s prices.' : 'Not seasonally adjusted.'; if (S.real) $('cnote').textContent += ' Adjusted with the national consumer price index (Bureau of Labor Statistics).';
  chart($('chart'), lines, S.unit, S.years, `${lines.map((l) => l.name).join(' and ')}: ${unitName(S.unit)}`);
}
function csv(p) {
  const a = [['month', 'index_2000_100', 'change_from_year_ago_pct', ...(p.price ? ['typical_home_usd'] : []), 'real_index_2000_100', 'real_change_from_year_ago_pct', ...(p.price ? [`typical_home_${iso(END).replace('-', '_')}_usd`] : [])].join(',')];
  const cell = (s, m, f) => { const v = at(s, m); return v == null ? '' : f(v); }, one = (v) => v.toFixed(1), usd = (v) => v * 1000;
  for (let m = mi(D.from); m <= END; m++) a.push([iso(m), ...[raw, real].flatMap((get) => [cell(get(p, 'index'), m, one), cell(get(p, 'yoy'), m, one), ...(p.price ? [cell(get(p, 'price'), m, usd)] : [])])].join(','));
  return a.join('\n') + '\n';
}
// The inflation switch holds as you move around; a neighborhood's address carries it (#logan-square-real) so a copied link does too
const stamp = (p) => { try { history.replaceState(null, '', '#' + p.slug + (S.real ? '-real' : '')); } catch {} };
document.addEventListener('change', (e) => { if (!e.target.closest('.real')) return; S.real = e.target.checked; if (S.place) { stamp(S.place); page(S.place); } else home(); });
function route(e) {
  const full = location.hash.slice(1), h = full.replace(/-real$/, ''), p = bySlug[h]; if (p && h !== full) S.real = true; if (p) stamp(p); S.place = p || null; S.all = false; $('home').hidden = !!p; $('series').hidden = !p; $('hits').hidden = true; $('q').value = '';
  document.title = p ? `${p.name} same-home price index | ${BRAND}` : BRAND;
  if (p) { if (p.near) S.hood = p.id; page(p); scrollTo(0, 0); if (e) $('name').focus({ preventScroll: true }); } else { home(); const t = h && $(h); if (t && $('home').contains(t)) t.scrollIntoView(); else scrollTo(0, 0); }
}

const plain = (s) => s.toLowerCase().replace(/[^a-z0-9]/g, '');
function find() {
  const q = plain($('q').value), hits = $('hits'); hits.hidden = !q; if (!q) return;
  const found = P.map((p) => { const own = plain(p.name).replace(/^the/, ''), a = (p.also || []).find((n) => plain(n).includes(q)); return own.startsWith(q) || plain(p.name).startsWith(q) ? [0, p] : a && plain(a).startsWith(q) ? [1, p, a] : own.includes(q) ? [2, p] : a ? [3, p, a] : null; }).filter(Boolean).sort((a, b) => a[0] - b[0]).slice(0, 7);
  hits.replaceChildren(...(found.length ? found.map(([, p, a]) => { const li = el('li'), l = link(p); if (a) l.append(el('small', `Includes all or part of ${a}`)); li.append(l); return li; }) : [(() => { const li = el('li'); li.append(el('span', 'No Chicago neighborhood by that name')); return li; })()]));
}
$('q').addEventListener('input', find); $('q').addEventListener('focus', find);
document.querySelector('.find').addEventListener('keydown', (e) => {
  const a = [...$('hits').querySelectorAll('a')], i = a.indexOf(document.activeElement);
  if (e.key === 'Enter' && i < 0 && a[0]) a[0].click(); else if (e.key === 'ArrowDown' && a[i + 1]) a[i + 1].focus(); else if (e.key === 'ArrowUp') (a[i - 1] || $('q')).focus(); else if (e.key === 'Escape') $('hits').hidden = true; else return;
  e.preventDefault();
});
document.addEventListener('pointerdown', (e) => { if (!e.target.closest('.find')) $('hits').hidden = true; });
document.addEventListener('click', (e) => { const a = e.target.closest('a[href^="#"]'); if (a && a.getAttribute('href') === (location.hash.replace(/-real$/, '') || '#')) { e.preventDefault(); route(); } });   // the same link again
$('range').append(...RANGES.map(([v, t]) => { const b = el('button', t); b.value = v; b.addEventListener('click', () => { S.years = v; view(); }); return b; }));
$('unit').addEventListener('change', (e) => { S.unit = e.target.value; view(); });
$('vs').addEventListener('change', (e) => { S.vs = e.target.value; view(); });
$('city').addEventListener('change', (e) => { S.city = e.target.checked; view(); });
$('more').addEventListener('click', () => { S.all = !S.all; rows(S.place); });
$('copy').addEventListener('click', async () => { try { await navigator.clipboard.writeText(csv(S.place)); $('copy').textContent = 'Copied'; } catch { $('copy').textContent = 'Could not copy'; } });
$('csv').hidden = self !== top;      // a framed preview blocks downloads
$('csv').addEventListener('click', () => { const a = el('a'); a.href = URL.createObjectURL(new Blob([csv(S.place)], { type: 'text/csv' })); a.download = S.place.slug + '-same-home-price-index.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); });

const get = (f) => fetch('data/' + f).then((r) => { if (!r.ok) throw Error(f); return r.json(); });
Promise.all([get('index.json'), get('places.json'), get('shapes.json'), get('cpi.json')]).then(([d, places, shapes, prices]) => {
  D = d; CPI = prices; CPI.base = Array.from({ length: 12 }, (_, k) => cpi(24000 + k)).reduce((a, b) => a + b) / 12; END = mi(d.through); const nums = Object.fromEntries(d.places.map((p) => [p.id, p]));
  P = [{ id: 'chicago', slug: 'chicago', name: 'Chicago' }, ...places].map((p) => ({ ...p, ...nums[p.id] })); for (const p of P) { byId[p.id] = p; bySlug[p.slug] = p; }
  $('through').textContent = my(END); map(shapes); addEventListener('hashchange', route); route();
}).catch((e) => { console.error(e); $('leadsub').textContent = 'The price data didn’t load. Please refresh the page to try again.'; });
})();
