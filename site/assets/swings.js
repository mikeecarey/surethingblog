/* Sure Thing affordability history: what prices did after each month, from data/swings.json (built by scripts/swings.py). */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var NAME = { low: 'Most affordable third', mid: 'Middle third', high: 'Least affordable third' };
  var WORD = { 1: 'year', 3: 'three years', 5: 'five years', 10: 'ten years' };
  var D, P, S = { place: 'us', years: 5 };
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function svg(tag, at, text) { var e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (var k in at) e.setAttribute(k, at[k]); if (text != null) e.textContent = text; return e; }
  var mon = function (s) { return +s.slice(0, 4) * 12 + +s.slice(5, 7) - 1; };
  var label = function (i, short) { var m = P.m0 + i; return new Date(Math.floor(m / 12), m % 12, 1).toLocaleDateString('en-US', { month: short ? 'short' : 'long', year: 'numeric' }); };
  var day = function (d) { var p = d.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' }); };
  var mean = function (a) { return a.reduce(function (x, y) { return x + y; }, 0) / a.length; };
  var clean = function (v) { var r = Math.round(v * 10) / 10; return r === 0 ? 0 : r; };                      // no "−0.0"
  var pct = function (v) { var r = clean(v); return (r > 0 ? '+' : r < 0 ? '−' : '') + Math.abs(r).toFixed(1) + '%'; };
  var where = function () { return S.place === 'us' ? 'US' : 'Chicago-area'; };

  // ---------- the math
  function setup() {
    P = D[S.place]; P.m0 = mon(P.start); var n = P.share.length, s = P.share.slice().sort(function (a, b) { return a - b; });
    P.lo = s[Math.floor(n / 3)]; P.hi = s[Math.floor(2 * n / 3)];
    P.third = P.share.map(function (v) { return v <= P.lo ? 'low' : v >= P.hi ? 'high' : 'mid'; });
    var h = S.years * 12, ahead = function (a) { return a.map(function (v, i) { return i + h < n ? (Math.pow(a[i + h] / v, 1 / S.years) - 1) * 100 : null; }); };
    P.nom = ahead(P.price); P.re = ahead(P.real);
  }
  function stats(idx) {
    idx = idx.filter(function (i) { return P.re[i] != null; }); if (!idx.length) return null;
    var re = idx.map(function (i) { return P.re[i]; });
    return { n: idx.length, re: mean(re), nom: mean(idx.map(function (i) { return P.nom[i]; })), lost: re.filter(function (v) { return v < 0; }).length / re.length * 100, min: Math.min.apply(null, re), max: Math.max.apply(null, re) };
  }
  function of(t) { var o = []; P.third.forEach(function (x, i) { if (x === t) o.push(i); }); return o; }
  function stretches() {
    var out = []; ['low', 'high'].forEach(function (t) {
      var cur = null; of(t).forEach(function (i) { if (cur && i - cur.b <= 12) { cur.b = i; cur.idx.push(i); } else { cur = { t: t, a: i, b: i, idx: [i] }; out.push(cur); } });
    });
    return out.filter(function (r) { return r.b - r.a >= 11; }).sort(function (x, y) { return x.a - y.a; });
  }

  // ---------- words and tables
  function words(runs) {
    var n = P.share.length, last = P.share[n - 1], below = P.share.filter(function (v) { return v < last; }).length / n * 100, L = stats(of('low')), H = stats(of('high'));
    var beat = function (v) { v = clean(v); return v === 0 ? 'matched inflation' : (v > 0 ? 'beat inflation by ' : 'trailed inflation by ') + Math.abs(v).toFixed(1) + '%' + (S.years === 1 ? '' : ' a year'); };
    $('lede').textContent = 'After the most affordable months since 1975, ' + where() + ' home prices ' + beat(L.re) + ' over the next ' + WORD[S.years] + ', on average. After the least affordable months, they ' + beat(H.re) + '.' + ' ' + boom();
    $('now').textContent = 'In ' + label(n - 1) + ', the mortgage payment on a typical ' + (S.place === 'us' ? 'US' : 'Chicago-area') + ' home took ' + Math.round(last) + '% of the median household’s income. ' +
      (below >= 50 ? 'That’s less affordable than ' + Math.round(below) + '% of months since 1975.' : 'That’s more affordable than ' + Math.round(100 - below) + '% of months since 1975.') +
      ' At the latest mortgage rate, ' + D.rate_now.toFixed(2) + '%, it would take ' + (Math.abs(P.share_now - last) < .5 ? 'about the same.' : Math.round(P.share_now) + '%.');
    $('h-sum').textContent = where() + ' home prices over the next ' + WORD[S.years];
    $('c1').textContent = 'Mortgage payment on a typical home, share of median household income';
    $('c2').textContent = 'Home price change per year over the ' + WORD[S.years] + ' after each month, after inflation';
    $('read').textContent = 'The lower line stops ' + (S.years === 1 ? 'a year' : WORD[S.years]) + ' ago because later months’ results aren’t in yet.';
    $('runsub').textContent = 'Average change per year over the ' + WORD[S.years] + ' after each month in the stretch';
    var done = function (t) { return runs.filter(function (r) { return r.t === t && stats(r.idx); }).length; }, c = function (k) { return ['no', 'one', 'two', 'three', 'four', 'five'][k] || k; }, s = function (k) { return ' stretch' + (k === 1 ? '' : 'es'); }, a = done('low'), b = done('high');
    var span = Math.floor((n - 1) / (S.years * 12));
    $('few').textContent = 'The averages use hundreds of months, but for ' + (S.place === 'us' ? 'the US' : 'Chicago') + ' they come from ' + c(a) + ' affordable' + s(a) + ' and ' + c(b) + ' unaffordable' + (b === a ? '' : s(b)) + '. Months next to each other share most of the same future, and just ' + span + ' separate ' + S.years + '-year spans fit in the whole record.';
    $('incyear').textContent = D.income_year;
    $('fresh').textContent = 'Updates when new Case-Shiller prices come out, near the end of each month. Home prices through ' + label(n - 1) + '; mortgage rate as of ' + day(D.rate_date) + '.';
  }
  function boom() {          // how much of the unaffordable average is the run-up to the 2008 crash
    var s = stats(of('high').filter(function (i) { var y = Math.floor((P.m0 + i) / 12); return y < 2003 || y > 2007; })), v = s && clean(s.re);
    return s ? 'The years just before the 2008 crash pull that second number down. Leave out 2003 to 2007, and prices after unaffordable months ' + (v === 0 ? 'matched inflation' : (v > 0 ? 'beat' : 'trailed') + ' inflation by ' + Math.abs(v).toFixed(1) + '%' + (S.years === 1 ? '' : ' a year')) + ' on average.' : '';
  }
  function head(t, cols) { var h = el('thead'), r = el('tr'); cols.forEach(function (c) { var x = el('th', c[1], c[0]); x.scope = 'col'; r.append(x); }); h.append(r); t.replaceChildren(h); var b = el('tbody'); t.append(b); return b; }
  function cell(v, name) { var c = el('td', 'n', v); c.dataset.name = name; return c; }      // the name shows on phones, where the header row is hidden
  function summary() {
    var rows = ['low', 'mid', 'high'].map(function (t) { return { t: t, s: stats(of(t)) }; }), v = rows.map(function (r) { return r.s.re; });
    var lo = Math.min(0, Math.min.apply(null, v)), hi = Math.max(0, Math.max.apply(null, v)), body = head($('sum'), [['When the home was bought'], ['After inflation', 'barcell'], ['Before inflation', 'n'], ['Trailed inflation', 'n']]);
    var padL = lo < 0 ? 54 : 0, padR = 54, at = function (x) { return 'calc(' + padL + 'px + (100% - ' + (padL + padR) + 'px) * ' + ((x - lo) / (hi - lo)).toFixed(4) + ')'; };
    rows.forEach(function (r) {
      var tr = el('tr'), h = el('th', '', NAME[r.t]), c = el('td', 'barcell'), b = el('span', 'bar'), i = el('i', 'bg-' + r.t), z = el('u'), n = el('span', '', pct(r.s.re)), neg = r.s.re < 0; h.scope = 'row';
      h.append(el('small', '', r.t === 'low' ? 'Payment ' + P.lo.toFixed(0) + '% of income or less' : r.t === 'high' ? P.hi.toFixed(0) + '% or more' : 'In between'));
      i.style.left = at(Math.min(0, r.s.re)); i.style.width = 'calc((100% - ' + (padL + padR) + 'px) * ' + (Math.abs(r.s.re) / (hi - lo)).toFixed(4) + ')'; i.style.borderRadius = neg ? '4px 0 0 4px' : '0 4px 4px 0';
      z.style.left = at(0); if (neg) { n.style.right = 'calc(100% - ' + at(r.s.re) + ' + 6px)'; } else { n.style.left = 'calc(' + at(r.s.re) + ' + 6px)'; }
      b.append(i, z, n); c.append(b); tr.append(h, c, cell(pct(r.s.nom), 'Before inflation'), cell(Math.round(r.s.lost) + '% of months', 'Trailed inflation')); body.append(tr);
    });
  }
  function runTable(runs) {
    var body = head($('runs'), [['Stretch'], ['Payment, share of income', 'n'], ['After inflation', 'n'], ['Before inflation', 'n']]);
    runs.forEach(function (r) {
      var tr = el('tr'), h = el('th'), s = stats(r.idx), open = r.b === P.share.length - 1; h.scope = 'row';
      h.append(el('i', 'sq bg-' + r.t), label(r.a, 1) + ' to ' + (open ? 'now' : label(r.b, 1)), el('small', '', r.t === 'low' ? 'Affordable' : 'Unaffordable'));
      tr.append(h, el('td', 'n', Math.round(mean(r.idx.map(function (i) { return P.share[i]; }))) + '%'));
      if (!s) { var x = el('td', 'n', 'Too soon to know'); x.colSpan = 2; tr.append(x); }
      else {
        var a = el('td', 'n', pct(s.re)); a.append(el('small', '', pct(s.min) + ' to ' + pct(s.max))); var b = el('td', 'n', pct(s.nom));
        if (s.n < r.idx.length) b.append(el('small', '', s.n + ' of ' + r.idx.length + ' months so far')); tr.append(a, b);
      }
      body.append(tr);
    });
  }

  // ---------- the two charts, one time axis
  var views = [];
  function chart(box, data, o) {
    var W = Math.max(box.clientWidth, 200), H = o.h, L = 42, R = 46, T = 8, B = 24, n = P.share.length, v = data.filter(function (x) { return x != null; });
    var lo = o.zero ? 0 : Math.floor(Math.min.apply(null, v) / o.step) * o.step, hi = Math.ceil(Math.max.apply(null, v) / o.step) * o.step;
    var x = function (i) { return L + i / (n - 1) * (W - L - R); }, y = function (k) { return T + (hi - k) / (hi - lo) * (H - T - B); };
    var g = svg('svg', { viewBox: '0 0 ' + W + ' ' + H, height: H, role: 'img', 'aria-label': o.aria });
    for (var i = 0, a = 0; i <= n; i++) if (i === n || P.third[i] !== P.third[a]) {      // shaded months
      if (P.third[a] !== 'mid') g.append(svg('rect', { class: P.third[a], x: x(a - .5), y: T, width: x(i - .5) - x(a - .5), height: H - T - B })); a = i; }
    for (var k = lo; k <= hi + 1e-9; k += o.step) { g.append(svg('line', { class: k === 0 && !o.zero ? 'zero' : 'grid', x1: L, x2: W - R, y1: y(k), y2: y(k) }), svg('text', { x: L - 8, y: y(k) + 4, 'text-anchor': 'end' }, (k < 0 ? '−' : '') + Math.abs(k) + '%')); }
    for (var yr = 1980; (yr * 12 - P.m0) < n; yr += W < 520 ? 10 : 5) g.append(svg('text', { x: x(yr * 12 - P.m0), y: H - 6, 'text-anchor': 'middle' }, yr));
    var end = -1, d = ''; data.forEach(function (q, j) { if (q != null) { d += (d ? 'L' : 'M') + x(j).toFixed(1) + ' ' + y(q).toFixed(1); end = j; } });
    g.append(svg('path', { class: 'line', d: d }), svg('circle', { class: 'dot', r: 5, cx: x(end), cy: y(data[end]) }), svg('text', { class: 'end', x: x(end) + 9, y: y(data[end]) + 4 }, o.fmt(data[end])));
    var cross = svg('line', { class: 'cross', y1: T, y2: H - B, visibility: 'hidden' }), dot = svg('circle', { class: 'dot', r: 5, visibility: 'hidden' }); g.append(cross, dot);
    var tip = el('div', 'tip'); tip.hidden = true; box.replaceChildren(g, tip);
    views.push({ at: function (i, here) {
      var on = i != null; cross.setAttribute('visibility', on ? 'visible' : 'hidden'); dot.setAttribute('visibility', on && data[i] != null ? 'visible' : 'hidden'); tip.hidden = !(on && here); if (!on) return;
      cross.setAttribute('x1', x(i)); cross.setAttribute('x2', x(i)); if (data[i] != null) { dot.setAttribute('cx', x(i)); dot.setAttribute('cy', y(data[i])); }
      if (!here) return;
      tip.replaceChildren(el('span', '', label(i)), el('b', '', Math.round(P.share[i]) + '% of income'), el('span', '', NAME[P.third[i]]));
      var next = P.re[i] == null ? 'Next ' + WORD[S.years] + ': not known yet' : null;
      if (next) tip.append(el('br'), el('span', '', next)); else tip.append(el('b', '', pct(P.re[i]) + ' a year, after inflation'), el('span', '', pct(P.nom[i]) + ' before, over the next ' + WORD[S.years]));
      tip.style.left = Math.max(0, Math.min(x(i) + 12, W - tip.offsetWidth)) + 'px'; if (x(i) + 12 + tip.offsetWidth > W) tip.style.left = Math.max(0, x(i) - 12 - tip.offsetWidth) + 'px'; tip.style.top = T + 'px';
    } });
    var me = views[views.length - 1], show = function (i) { views.forEach(function (w) { w.at(i, w === me); }); }, now = null;
    var move = function (e) { var r = g.getBoundingClientRect(); now = Math.max(0, Math.min(n - 1, Math.round((e.clientX - r.left - L) / (W - L - R) * (n - 1)))); show(now); };
    g.addEventListener('pointermove', move); g.addEventListener('pointerdown', move); g.addEventListener('pointerleave', function () { show(null); });
    g.setAttribute('tabindex', '0'); g.addEventListener('blur', function () { show(null); });
    g.addEventListener('keydown', function (e) { var s = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (!s) return; e.preventDefault(); now = now == null ? n - 1 : Math.max(0, Math.min(n - 1, now + s * (e.shiftKey ? 12 : 1))); show(now); });
  }

  function draw() {
    setup(); var runs = stretches(); words(runs); summary(); runTable(runs); views = [];
    chart($('top'), P.share, { h: 250, step: 10, zero: true, fmt: function (v) { return Math.round(v) + '%'; }, aria: $('c1').textContent + ', monthly since 1975. ' + $('now').textContent });
    chart($('bottom'), P.re, { h: 230, step: S.years === 1 ? 10 : 5, fmt: pct, aria: $('c2').textContent + '. ' + $('lede').textContent });
    document.querySelectorAll('#place button, #years button').forEach(function (b) { b.setAttribute('aria-pressed', String(S[b.parentNode.id]) === b.value); });
    history.replaceState(null, '', S.place === 'us' && S.years === 5 ? location.pathname + location.search : '#' + S.place + '-' + S.years);
  }
  function fromHash() { var m = location.hash.match(/^#(us|chi)-(1|3|5|10)$/); if (m) { S.place = m[1]; S.years = +m[2]; } return m; }      // #chi-10

  fetch('data/swings.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
    D = d;
    [['place', [['us', 'US'], ['chi', 'Chicago area']]], ['years', [[1, '1 year'], [3, '3 years'], [5, '5 years'], [10, '10 years']]]].forEach(function (g) {
      g[1].forEach(function (o) { var b = el('button', '', o[1]); b.type = 'button'; b.value = o[0]; b.addEventListener('click', function () { S[g[0]] = o[0]; draw(); }); $(g[0]).append(b); });
    });
    fromHash(); draw();
    var wide = $('top').clientWidth; new ResizeObserver(function () { var w = $('top').clientWidth; if (w && w !== wide) { wide = w; draw(); } }).observe($('top'));
    window.addEventListener('hashchange', function () { if (fromHash()) draw(); });
  }).catch(function (e) { console.error(e); $('lede').textContent = 'The numbers didn’t load. Please refresh the page.'; });
})();
