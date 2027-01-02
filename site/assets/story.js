/* Scrolling story: Chicago affordability since December 2000. Data: data/story.json (scripts/story.py).
   Everything on the canvas is drawn from one number, t: which step the reader is at, with the fraction on the way to the next.
   STEPS says what the picture looks like at each step, and draw() blends the two nearest, so scrolling back runs it backwards.
   With reduced motion, t only takes whole values: the picture changes step by step and nothing moves. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); }, view = $('view'), plot = $('plot'), cv = $('c'), ctx = cv.getContext('2d'), tip = $('tip');
  var CUT = [20, 24, 28, 32, 38, 48];      // same colors and steps as the map's Affordability tab
  var calm = matchMedia('(prefers-reduced-motion: reduce)'), dark = matchMedia('(prefers-color-scheme: dark)');
  var SERIF = 'Georgia, "Iowan Old Style", "Times New Roman", serif', SANS = 'system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';
  var SLUG = { 'Lake View': 'lakeview', 'South Lawndale': 'little-village', 'Lower West Side': 'pilsen', 'The Loop': 'loop', 'New City': 'back-of-the-yards', "O'Hare": 'ohare' };
  var D, n, last, TOP = [], C = {}, W = 0, H = 0, dpr = 1, anchors = [], centers = [], t = 0, swarm = null, hits = [], chartBox = null, frame = 0;

  var mi = function (m) { return +m.slice(0, 4) * 12 + +m.slice(5, 7) - 1; };
  var label = function (i, short) { var a = mi(D.from) + Math.round(i); return new Date(Math.floor(a / 12), a % 12, 1).toLocaleDateString('en-US', { month: short ? 'short' : 'long', year: 'numeric' }); };
  var clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); }, mix = function (a, b, u) { return a + (b - a) * u; }, ease = function (u) { return u * u * (3 - 2 * u); };
  var pct = function (v) { return Math.round(v) + '%'; };

  /* m: month shown. map: map shapes and dots visible. dots: 0 shapes, 1 dots. top: how much the ten highest stand out. scat: dots in one row, 1 against 2006. split: share of the
     height given to the map or dots, the rest to the line chart. zoom: on Logan Square. typ, rate, price, own, city: how much each line shows. */
  var BASE = { m: 0, map: 1, dots: 0, top: 0, scat: 0, split: .72, zoom: 0, line: 1, typ: 1, rate: 0, price: 0, own: 0, city: 0 }, STEPS;
  function step(o) { var s = {}, k; for (k in BASE) s[k] = k in o ? o[k] : BASE[k]; return s; }

  function at(a, i) { i = clamp(i, 0, a.length - 1); var lo = Math.floor(i), hi = Math.min(lo + 1, a.length - 1), x = a[lo], y = a[hi]; return x == null ? null : y == null ? x : mix(x, y, i - lo); }
  function rgb(h) { return [1, 3, 5].map(function (i) { return parseInt(h.slice(i, i + 2), 16); }); }
  function shade(v) {      // the map's seven colors, blending within half a point of each cut so that nothing flickers
    if (v == null) return C.land; var i = 0, u; while (i < 6 && v >= CUT[i]) i++; var a = C.d[i], b = a; u = 0;
    if (i < 6 && CUT[i] - v < .5) { b = C.d[i + 1]; u = .5 - (CUT[i] - v); } else if (i > 0 && v - CUT[i - 1] < .5) { b = C.d[i - 1]; u = .5 - (v - CUT[i - 1]); }
    return 'rgb(' + a.map(function (x, k) { return Math.round(mix(x, b[k], u)); }).join() + ')';
  }
  function colors() {
    var s = getComputedStyle(document.documentElement), g = function (k) { return s.getPropertyValue('--' + k).trim(); };
    C = { fg: g('fg'), muted: g('muted'), bg: g('bg'), line: g('line'), band: dark.matches ? '#4a2c26' : '#fbe3da', land: g('soft'), a: g('a'), b: g('b'), d: [0, 1, 2, 3, 4, 5, 6].map(function (i) { return rgb(g('d' + i)); }) };
    $('key').firstElementChild.innerHTML = [0, 1, 2, 3, 4, 5, 6].map(function (i) { return '<i style="background:var(--d' + i + ')">' + (i < 6 ? '<span>' + CUT[i] + (i === 5 ? '%' : '') + '</span>' : '') + '</i>'; }).join('');
  }

  // ---------- shapes: each outline's length along its edge, so that a point can slide from the outline to a circle
  var S = [];
  function finer(p) {      // extra points on long straight edges, so that the circles come out round
    var out = []; p.forEach(function (a, i) { var b = p[(i + 1) % p.length], m = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 40), j; for (j = 0; j < m; j++) out.push([mix(a[0], b[0], j / m), mix(a[1], b[1], j / m)]); }); return out;
  }
  function shapes() {
    S = D.shapes.map(function (a) {
      var p = [], i, x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, A = 0, L = 0, along = [0], q; for (i = 0; i < a.length; i += 2) { p.push([a[i], a[i + 1]]); x0 = Math.min(x0, a[i]); x1 = Math.max(x1, a[i]); y0 = Math.min(y0, a[i + 1]); y1 = Math.max(y1, a[i + 1]); }
      p = finer(p); for (i = 0; i < p.length; i++) { q = p[(i + 1) % p.length]; A += p[i][0] * q[1] - q[0] * p[i][1]; L += Math.hypot(q[0] - p[i][0], q[1] - p[i][1]); along.push(L); }
      var cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, turn = A > 0 ? 1 : -1, a0 = Math.atan2(p[0][1] - cy, p[0][0] - cx);
      return { p: p, box: [x0, y0, x1, y1], cx: cx, cy: cy, arc: p.map(function (_, i) { var w = a0 + turn * 2 * Math.PI * along[i] / L; return [Math.cos(w), Math.sin(w)]; }) };
    });
  }
  function bees(vals, px, r) {      // one row of dots, each pushed off the line just far enough not to overlap
    var out = [], placed = []; vals.map(function (v, i) { return [px(v), i]; }).sort(function (a, b) { return a[0] - b[0]; }).forEach(function (d) {
      var near = placed.filter(function (q) { return d[0] - q[0] < 2 * r; }), best = 0, ok = function (y) { return near.every(function (q) { return Math.hypot(d[0] - q[0], y - q[1]) >= 2 * r - .01; }); };
      if (!ok(0)) { best = 1e9; near.forEach(function (q) { var h = Math.sqrt(Math.max(0, 4 * r * r - (d[0] - q[0]) * (d[0] - q[0]))); [q[1] + h, q[1] - h].forEach(function (y) { if (Math.abs(y) < Math.abs(best) && ok(y)) best = y; }); }); }
      placed.push([d[0], best]); out[d[1]] = best;
    }); return out;
  }

  // ---------- drawing
  function text(s, x, y, o) { o = o || {}; ctx.font = (o.bold ? '600 ' : '') + (o.size || 12) + 'px ' + (o.serif ? SERIF : SANS); ctx.textAlign = o.align || 'left'; ctx.textBaseline = o.base || 'alphabetic'; if (o.halo !== 0) { ctx.strokeStyle = C.bg; ctx.lineWidth = 4; ctx.lineJoin = 'round'; ctx.strokeText(s, x, y); } ctx.fillStyle = o.color || C.muted; ctx.fillText(s, x, y); }
  function rule(x0, y0, x1, y1, col, w, dash) { ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.strokeStyle = col; ctx.lineWidth = w || 1; ctx.setLineDash(dash || []); ctx.stroke(); ctx.setLineDash([]); }
  var faint = function (a, fn) { if (a <= .01) return; ctx.save(); ctx.globalAlpha *= Math.min(1, a); fn(); ctx.restore(); };

  function lines(s, top, h) {
    var small = W < 560, tight = h < 150, x0 = 30, x1 = W - (small ? 92 : 130), y0 = top + (tight ? 20 : 26), y1 = top + h - 20, hi = 80, N = last;
    var X = function (i) { return mix(x0, x1, i / N); }, Y = function (v) { return mix(y1, y0, v / hi); };
    chartBox = s.line > .5 ? { x0: x0, x1: x1, y0: y0, y1: y1, X: X, Y: Y, N: N, s: s } : null;
    faint(s.line, function () {
      var sq = mi('2022-01') - mi(D.from); if (s.m > sq) faint(1 - s.own, function () { ctx.fillStyle = C.band; ctx.fillRect(X(sq), y0, X(s.m) - X(sq), y1 - y0); });      // the second squeeze, shaded
      (tight ? [0, 30, 60] : [0, 20, 30, 40, 60, 80]).forEach(function (v) { rule(x0, Y(v), x1, Y(v), v === 30 ? C.muted : C.line, 1, v === 30 ? [3, 3] : null); text(v + (v === (tight ? 60 : 80) ? '%' : ''), x0 - 6, Y(v), { align: 'right', base: 'middle', halo: 0, size: 11 }); });
      [2001, 2005, 2010, 2015, 2020, 2025].forEach(function (y) { text(small ? "'" + String(y).slice(2) : y, X(y * 12 - mi(D.from)), y1 + 15, { align: 'center', halo: 0, size: 11 }); });
      var ends = [], draw = function (a, from, upto, col, w, name, alpha, dash) {
        if (alpha <= .01) return; var v = at(a, upto - from); faint(alpha, function () {
          ctx.beginPath(); for (var i = from, v, on = false; i <= upto; i++) { v = a[i - from]; if (v == null) continue; on ? ctx.lineTo(X(i), Y(v)) : ctx.moveTo(X(i), Y(v)); on = true; } v = at(a, upto - from); ctx.lineTo(X(upto), Y(v)); ctx.strokeStyle = col; ctx.lineWidth = w; ctx.lineJoin = 'round'; ctx.setLineDash(dash || []); ctx.stroke(); ctx.setLineDash([]);
          ctx.beginPath(); ctx.arc(X(upto), Y(v), 4.5, 0, 7); ctx.fillStyle = col; ctx.fill(); ctx.strokeStyle = C.bg; ctx.lineWidth = 2; ctx.stroke(); });
        ends.push({ x: X(upto), y: Y(v), v: v, name: small && name.length === 1 && s.own > .01 ? [name[0], ''] : name, alpha: alpha });
      };
      var w0 = mi(D.what_from) - mi(D.from);
      draw(D.typical, 0, s.m, C.fg, s.own > .5 ? 1.5 : 2, s.own > .01 || s.rate > .01 ? [s.own > .01 ? 'Typical' : 'Actual'] : [], mix(1, .35, s.own));
      draw(D.same_rate, w0, mix(w0, N, s.rate), C.a, 2, ['Rates held', 'at 2.7%'], Math.min(1, s.rate * 5) * (s.line), null);
      draw(D.same_price, w0, mix(w0, N, s.price), C.b, 2, ['Prices held', 'at 2020’s'], Math.min(1, s.price * 5), null);
      draw(D.share[D.logan], 0, N, C.a, 2.5, ['Local', 'income'], s.own, null);
      draw(D.logan_city, 0, mix(1, N, s.city), C.b, 2.5, ['City', 'income'], Math.min(1, s.city * 5), null);
      // End labels, pushed apart so that none overlap
      ends.sort(function (a, b) { return a.y - b.y; }); var gap = function (e) { return e.name.length > 1 ? 32 : 17; }; ends.forEach(function (e, i) { e.ly = i ? Math.max(e.y, ends[i - 1].ly + gap(ends[i - 1])) : e.y; }); var over = ends.length ? ends[ends.length - 1].ly + gap(ends[ends.length - 1]) - 14 - y1 : 0; if (over > 0) for (var j = ends.length - 1, lim = 1e9; j >= 0; j--) { ends[j].ly = Math.min(ends[j].ly, lim - gap(ends[j]), y1 + 14 - gap(ends[j])); lim = ends[j].ly; }
      ends.forEach(function (e) { faint(e.alpha < 1 && e.alpha > .3 && s.own ? 1 : e.alpha, function () { var v = pct(e.v), one = e.name.length === 1, tx = e.x + 9; text(v + (one ? ' ' : ''), tx, e.ly, { base: 'middle', bold: 1, color: C.fg, size: 13 }); if (!e.name.length) return; ctx.font = '600 13px ' + SANS; var w = ctx.measureText(v + ' ').width; if (one) text(e.name[0], tx + w, e.ly, { base: 'middle' }); else if (small) { text(e.name.join(' ').trim().length < 17 ? e.name.join(' ').trim() : e.name[0], tx, e.ly + 14, { base: 'middle', size: 11 }); } else text(e.name.join(' '), tx, e.ly + 15, { base: 'middle' }); }); });
      text(s.own > .5 ? 'Logan Square: share of income to own a typical home' : tight ? 'Typical neighborhood' : 'Share of income to own a home, typical neighborhood', x0, top + 8, { color: C.fg, size: small ? 12 : 13, halo: 0, base: 'middle' });
    });
  }

  function marks(s, h) {
    hits = []; if (s.map <= .01) return;
    var small = W < 560, L = S[D.logan], B = [0, 0, 0, 0]; S.forEach(function (o) { B[2] = Math.max(B[2], o.box[2]); B[3] = Math.max(B[3], o.box[3]); });
    var pad = 130, Z = [L.box[0] - pad * 2.2, L.box[1] - pad, L.box[2] + pad * 2.2, L.box[3] + pad], z = ease(s.zoom), full = Math.min((W - 8) / B[2], (h - 8) / B[3]), near = Math.min((W - 8) / (Z[2] - Z[0]), (h - 8) / (Z[3] - Z[1]));
    var k = full * Math.pow(near / full, z), fx = z ? (1 / full - 1 / k) / (1 / full - 1 / near) : 0, mx = mix(B[2] / 2, (Z[0] + Z[2]) / 2, fx), my = mix(B[3] / 2, (Z[1] + Z[3]) / 2, fx), px = function (x) { return W / 2 + (x - mx) * k; }, py = function (y) { return h / 2 + (y - my) * k; };
    // Where the dots go: one row, then today against July 2006
    var big = small ? clamp(W / 62, 5, 7) : clamp(W / 62, 6, 14), r = mix(big, Math.min(big, small ? 6 : 10), ease(s.scat)), ax0 = small ? 26 : 44, ax1 = W - 14, lo = 15, hx = 105, hy = 90, OUT = D.names.indexOf('Oakland'), X = function (v) { return mix(ax0, ax1, (v - lo) / (hx - lo)); }, pk = mi('2006-07') - mi(D.from), dotsAt = ease(clamp(s.dots, 0, 1)), sc = ease(s.scat);
    var X1 = function (v) { return mix(ax0, ax1, v / 120); }, ya = h - 42, yb = 14, Y = function (v) { return mix(ya, yb, (v - lo) / (hy - lo)); }, row = h * .5; if (!swarm || swarm.W !== W || swarm.r !== big) swarm = { W: W, r: big, y: bees(D.share.map(function (a) { return a[last]; }), X1, big) };
    var spot = function (i) { var v = at(D.share[i], last), w = D.share[i][pk]; return [mix(X1(v), X(w), sc), mix(row + swarm.y[i], Y(v), sc)]; };

    faint(s.dots * 2 - 1, function () {
      faint(1 - sc * 2, function () { [0, 30, 60, 90, 120].forEach(function (v) { rule(X1(v), 24, X1(v), h - 40, v === 30 ? C.muted : C.line, 1, v === 30 ? [3, 3] : null); text(v + '%', X1(v), h - 24, { align: v === 120 ? 'right' : 'center', halo: 0 }); }); text('Share of local income to own a typical home, ' + label(last), ax1, h - 6, { align: 'right', halo: 0 }); });
      faint(sc * 2 - 1, function () {
        [30, 45, 60, 75, 90].forEach(function (v) { rule(X(v), yb, X(v), ya, C.line); rule(ax0, Y(v), ax1, Y(v), C.line); text(v + '%', X(v), ya + 16, { align: 'center', halo: 0 }); text(v + (v === 90 && !small ? '%' : ''), ax0 - 6, Y(v), { align: 'right', base: 'middle', halo: 0 }); });
        rule(X(lo), Y(lo), X(hy), Y(hy), C.muted, 1.5); text('July 2006', ax1, h - 6, { align: 'right', halo: 0 }); text('Today', ax0 + 6, yb + 4, { halo: 1, base: 'middle' });
        text('Harder than in 2006', X(small ? 24 : 35), Y(78), { color: C.fg, size: 13 }); text('Easier than in 2006', X(small ? 66 : 75), Y(24), { color: C.fg, size: 13 });
        text('Not shown: Oakland, ' + pct(D.share[OUT][pk]) + ' then and ' + pct(D.share[OUT][last]) + ' now', ax0, h - 6, { size: small ? 11 : 12, halo: 0 });
      });
    });
    faint(s.map, function () {
      S.forEach(function (o, i) {
        var v = at(D.share[i], s.m), path = new Path2D(), d = dotsAt > 0 ? spot(i) : null; o.p.forEach(function (p, j) { var x = px(p[0]), y = py(p[1]); if (d) { x = mix(x, d[0] + o.arc[j][0] * r, dotsAt); y = mix(y, d[1] + o.arc[j][1] * r, dotsAt); } j ? path.lineTo(x, y) : path.moveTo(x, y); }); path.closePath();
        if (i === OUT && sc > .98) return; ctx.save(); if (i === OUT) ctx.globalAlpha *= 1 - sc; if (s.top && TOP.indexOf(i) < 0) ctx.globalAlpha *= mix(1, .22, ease(s.top)); if (z && i !== D.logan) ctx.globalAlpha *= mix(1, .35, z); ctx.fillStyle = shade(v); ctx.fill(path); ctx.strokeStyle = C.bg; ctx.lineWidth = dotsAt ? mix(.8, 1.2, dotsAt) : .8; ctx.stroke(path);
        if (sc > .5 && D.share[i][last] > D.share[i][pk]) { ctx.globalAlpha *= sc * 2 - 1; ctx.strokeStyle = C.fg; ctx.lineWidth = 2; ctx.stroke(path); } ctx.restore(); hits.push({ i: i, path: path, v: v });
      });
      if (z > .3) faint(z * 1.4 - .4, function () { ctx.strokeStyle = C.fg; ctx.lineWidth = 2.5; ctx.stroke(hits[D.logan].path); text('Logan Square', px(L.cx), py(L.cy), { align: 'center', base: 'middle', bold: 1, size: 15, color: C.fg }); });
    });
    faint(s.dots * 3 - 2, function () {
      faint(1 - sc * 2, function () { [['Pullman', -1, 'right'], ['Lincoln Park', -1, 'center'], ['Logan Square', 1, 'center'], ['Oakland', -1, 'right']].forEach(function (a) { var i = D.names.indexOf(a[0]), p = spot(i), col = swarm.y.reduce(function (m, y, j) { var q = X1(D.share[j][last]); return Math.abs(q - p[0]) < 48 + r ? Math.max(m, a[1] * y) : m; }, 0), y = row + a[1] * (col + r + 20); faint(TOP.indexOf(i) < 0 ? 1 - s.top : 1, function () { rule(p[0], p[1] + a[1] * r, p[0], y, C.fg); text(a[0], p[0], y + a[1] * 9, { align: a[2], base: 'middle', color: C.fg, size: 13 }); }); }); });
      faint(sc * 2 - 1, function () { [['Lincoln Park', -1, -10], ['Logan Square', 1, 26], ['Near South Side', 1, 18]].concat(small ? [] : [['Morgan Park', -1, -30], ['Austin', -1, -26], ['Washington Park', -1, 18], ['East Garfield Park', -1, -20]]).forEach(function (a) { var p = spot(D.names.indexOf(a[0])), x = p[0] + a[1] * (small ? 14 : 22); rule(p[0] + a[1] * r * .7, p[1] + (a[2] > 0 ? 1 : -1) * r * .7, x, p[1] + a[2], C.fg); text(a[0], x + a[1] * 4, p[1] + a[2], { align: a[1] > 0 ? 'left' : 'right', base: 'middle', color: C.fg, size: 13 }); }); });
    });
  }

  function state() {
    var i = clamp(Math.floor(t), 0, STEPS.length - 1), j = Math.min(i + 1, STEPS.length - 1), u = t - i, a = STEPS[i], b = STEPS[j], s = {}, k; for (k in BASE) s[k] = mix(a[k], b[k], k === 'm' ? u : ease(u)); return s;
  }
  function put(id, v) { var e = $(id); if (e.textContent !== v) e.textContent = v; }
  function words(s) {      // the readout above the picture
    var m = Math.round(s.m), v = at(D.typical, s.m), what = 'of income, in the typical neighborhood', side = 'Mortgage rate ' + D.rate[m].toFixed(1) + '%. ', over = D.share.filter(function (a) { return a[m] != null; }), N = Math.round(t); side += over.filter(function (a) { return a[m] > 30; }).length + ' of ' + over.length + ' neighborhoods over 30%.';
    if (N === 6) { put('when', label(m)); put('num', '9 of 10'); put('what', 'are more than 60% renters'); put('side', 'The ten highest, highlighted. Citywide, 54% rent.'); $('key').style.opacity = 1; return; }
    if (N === 8) { v = D.same_rate[D.same_rate.length - 1]; what = 'of income, if rates had stayed at 2.7%'; side = 'Actual: ' + pct(D.typical[last]); }
    if (N === 9) { v = D.same_price[D.same_price.length - 1]; what = 'of income, if prices had stayed at 2020’s'; side = 'Actual: ' + pct(D.typical[last]); }
    if (N === 10) { v = D.share[D.logan][last]; what = 'of Logan Square’s median income'; side = 'In July 2006: ' + pct(D.share[D.logan][mi('2006-07') - mi(D.from)]); }
    if (N === 11) { v = D.logan_city[last]; what = 'of Chicago’s median income'; side = 'For a typical Logan Square home. In July 2006: ' + pct(D.logan_city[mi('2006-07') - mi(D.from)]); }
    put('when', label(m)); put('num', pct(v)); put('what', what); put('side', side); $('key').style.opacity = s.map > .5 ? 1 : 0;
  }
  function draw() {
    frame = 0; if (!D || !W) return; var s = state(), cut = H * s.split; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    ctx.save(); ctx.beginPath(); ctx.rect(0, 0, W, s.zoom ? cut - 2 : H); ctx.clip(); marks(s, Math.max(60, cut - 8)); ctx.restore(); lines(s, cut + 4, Math.max(40, H - cut - 4)); words(s);
  }
  function kick() { if (!frame) frame = requestAnimationFrame(draw); }

  // ---------- scrolling
  function measure() {
    var b = plot.getBoundingClientRect(); dpr = Math.min(2, devicePixelRatio || 1); W = b.width; H = b.height; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    centers = [].map.call($('steps').children, function (e) { var h = e.firstElementChild.getBoundingClientRect(), z = e.lastElementChild.getBoundingClientRect(); return (h.top + z.bottom) / 2 + scrollY; }); scroll();
  }
  function scroll() {
    var vh = innerHeight, top = innerWidth <= 900 ? view.offsetHeight : 0, y = scrollY + top + (vh - top) * .5, i = 0; while (i < centers.length - 1 && centers[i + 1] <= y) i++;
    var u = i < centers.length - 1 ? clamp((y - centers[i]) / (centers[i + 1] - centers[i]), 0, 1) : 0; u = clamp((u - .15) / .67, 0, 1);      // hold still while a step's text is in the middle, and arrive a little before the next one does
    t = calm.matches ? i + (u >= .5 ? 1 : 0) : i + u; tip.hidden = true; kick();
  }

  // ---------- pointing at the picture
  function point(e) {
    if (!D) return; var b = cv.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top, s = state(), h = '', i, q = chartBox;
    for (i = hits.length - 1; i >= 0 && s.map > .5; i--) if (ctx.isPointInPath(hits[i].path, x * dpr, y * dpr) && !(s.zoom > .5 && y > H * s.split)) { var k = hits[i].i; h = [D.names[k], (hits[i].v == null ? 'Too few sales' : pct(hits[i].v) + ' of income, ' + label(s.m, 1))]; if (s.scat > .5) h.push(pct(D.share[k][mi('2006-07') - mi(D.from)]) + ' in Jul 2006'); break; }
    if (!h && q && x >= q.x0 && x <= q.x1 + 6 && y >= q.y0 - 6 && y <= q.y1 + 6) {
      i = Math.round(clamp((x - q.x0) / (q.x1 - q.x0), 0, 1) * q.N); if (i <= Math.ceil(s.m)) { var w = i - (mi(D.what_from) - mi(D.from)); h = [label(i, 1)];
        if (s.own > .5) { h.push(pct(D.share[D.logan][i]) + ' of local income'); if (s.city > .9) h.push(pct(D.logan_city[i]) + ' of Chicago’s income'); } else { h.push(pct(D.typical[i]) + ' of income'); if (w >= 0 && s.rate > .9) h.push(pct(D.same_rate[w]) + ' with 2020’s rate'); if (w >= 0 && s.price > .9) h.push(pct(D.same_price[w]) + ' with 2020’s prices'); } }
    }
    if (!h) { tip.hidden = true; return; } tip.textContent = ''; h.forEach(function (v, j) { var el = document.createElement(j ? 'span' : 'b'); el.textContent = v; if (j > 1) tip.appendChild(document.createElement('br')); tip.appendChild(el); });
    tip.hidden = false; tip.style.left = clamp(x + 14, 0, W - tip.offsetWidth) + 'px'; tip.style.top = (y > tip.offsetHeight + 16 ? y - tip.offsetHeight - 12 : y + 18) + 'px';
  }

  // ---------- one neighborhood, and the table
  function own() {
    var k = +$('hood').value, a = D.share[k], box = $('own'), w = box.clientWidth, h = box.clientHeight, pk = mi('2006-07') - mi(D.from), small = w < 560, name = D.names[k], hi = Math.max(80, Math.ceil(Math.max.apply(0, a) / 20) * 20), x1 = w - (small ? 86 : 110);
    var X = function (i) { return mix(34, x1, i / last); }, Y = function (v) { return mix(h - 24, 12, v / hi); }, path = function (v) { var s = '', on = 0; v.forEach(function (y, i) { if (y == null) { on = 0; return; } s += (on ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(y).toFixed(1); on = 1; }); return s; }, g = '', v;
    for (v = 0; v <= hi; v += hi > 100 ? 40 : 20) g += '<line x1="34" x2="' + x1 + '" y1="' + Y(v) + '" y2="' + Y(v) + '" stroke="var(--line)"/><text x="28" y="' + (Y(v) + 4) + '" text-anchor="end">' + v + '%</text>';
    g += '<line x1="34" x2="' + x1 + '" y1="' + Y(30) + '" y2="' + Y(30) + '" stroke="var(--muted)" stroke-dasharray="3 3"/>'; [2001, 2005, 2010, 2015, 2020, 2025].forEach(function (y) { g += '<text x="' + X(y * 12 - mi(D.from)) + '" y="' + (h - 6) + '" text-anchor="middle">' + y + '</text>'; });
    var e1 = Y(a[last]), e2 = Y(D.typical[last]); if (Math.abs(e1 - e2) < 18) { v = (18 - Math.abs(e1 - e2)) / 2; if (e1 <= e2) { e1 -= v; e2 += v; } else { e1 += v; e2 -= v; } }
    g += '<path d="' + path(D.typical) + '" fill="none" stroke="var(--muted)" stroke-width="1.5" opacity=".7"/><path d="' + path(a) + '" fill="none" stroke="var(--a)" stroke-width="2.5" stroke-linejoin="round"/><text class="l" x="' + (x1 + 8) + '" y="' + (e1 + 4) + '">' + pct(a[last]) + (small ? '' : ' here') + '</text><text x="' + (x1 + 8) + '" y="' + (e2 + 4) + '">' + pct(D.typical[last]) + (small ? ' typical' : ' typical area') + '</text>';
    box.innerHTML = '<svg viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Share of income to own a typical home, 2000 to 2026, here and in the typical neighborhood">' + g + '</svg>';
    var d = a[pk] == null ? 0 : a[last] - a[pk], few = D.sold[k] < 50; put('answer', 'Owning a typical home in ' + name + ' takes ' + pct(a[last]) + ' of its median income' + (a[pk] == null ? '.' : ', ' + (Math.abs(d) < 1.5 ? 'about the same as' : d > 0 ? 'up from' : 'down from') + ' ' + pct(a[pk]) + ' at the July 2006 peak.') + (few ? ' Only ' + D.sold[k] + ' homes sold there in the past year, so treat this as rough.' : ''));
    // The contact box takes on the chosen neighborhood: its dot, its number, and an email that already names it
    var tile = $('tile'), rgbs = shade(a[last]), lum = rgbs.match(/\d+/g); tile.textContent = pct(a[last]); tile.style.background = rgbs; tile.style.color = lum[0] * .299 + lum[1] * .587 + lum[2] * .114 > 140 ? '#1b1d21' : '#fff';
    var mail = function (subject, body) { return 'mailto:mike@dgadvisorsgroup.com?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent('Hi Mike,\n\nI read Squeezed twice. ' + body + '\nBest way to reach me:\n'); }, the = name.replace(/^The /, 'the ');
    put('askp', 'Owning the typical home in ' + the + ' takes ' + pct(a[last]) + ' of the median income there' + (a[last] > 30 ? '.' : '. That’s rare now: 67 of Chicago’s 77 neighborhoods are over 30%.')); put('sell', 'Selling in ' + the + '? Ask what your home could sell for');
    $('go').href = mail('Buying in ' + the, 'I’m thinking about buying in ' + the + ' and would like to talk it through.\n\nPrice range:\nBedrooms and baths:\nMust-haves:\nOther neighborhoods I’d consider:\nTiming:');
    $('sell').href = mail('Selling in ' + the, 'I’m thinking about selling in ' + the + ' and would like to know what my home could sell for.\n\nAddress:\nTiming:');
    var slug = SLUG[name] || name.toLowerCase().replace(/[^a-z]+/g, '-'), L = $('links'); L.textContent = ''; [['neighborhoods/' + slug + '/', name + ' report'], [$('maplink').getAttribute('href'), 'Explore the map']].forEach(function (p) { var l = document.createElement('a'); l.href = p[0]; l.textContent = p[1]; L.appendChild(l); });
  }
  function table() {
    var cols = ['2000-12', '2006-07', '2013-05', '2020-12', D.to].map(function (m) { return mi(m) - mi(D.from); }), T = $('table'), head = T.createTHead().insertRow(), body = T.createTBody(), cell = function (r, v, tag, scope) { var c = document.createElement(tag); c.textContent = v; if (scope) c.scope = scope; r.appendChild(c); };
    cell(head, 'Share of income', 'th', 'col'); cols.forEach(function (i) { cell(head, label(i, 1), 'th', 'col'); });
    [['Typical neighborhood', D.typical]].concat(D.names.map(function (n, k) { return [n, D.share[k]]; }).sort(function (a, b) { return a[0].replace('The ', '') < b[0].replace('The ', '') ? -1 : 1; })).forEach(function (p) { var r = body.insertRow(); cell(r, p[0], 'th', 'row'); cols.forEach(function (i) { cell(r, p[1][i] == null ? 'Too few' : pct(p[1][i]), 'td'); }); });
  }

  fetch('data/story.json').then(function (r) { if (!r.ok) throw r.status; return r.json(); }).then(function (d) {
    D = d; n = d.names.length; last = d.typical.length - 1; var M = function (m) { return mi(m) - mi(d.from); };
    STEPS = [{}, { m: M('2006-07') }, { m: M('2013-05') }, { m: M('2020-12') }, { m: last }, { m: last, dots: 1, split: 1, line: 0 }, { m: last, dots: 1, top: 1, split: 1, line: 0 }, { m: last, dots: 1, scat: 1, split: 1, line: 0 },
      { m: last, map: 0, dots: 1, scat: 1, split: 0, rate: 1 }, { m: last, map: 0, split: 0, rate: 1, price: 1 }, { m: last, split: .5, zoom: 1, own: 1 }, { m: last, split: .5, zoom: 1, own: 1, city: 1 }].map(step);
    TOP = d.names.map(function (_, k) { return k; }).sort(function (a, b) { return d.share[b][last] - d.share[a][last]; }).slice(0, 10);
    $('wait').hidden = true; colors(); shapes(); var h = $('hood'); d.names.map(function (v, k) { return [v, k]; }).sort(function (a, b) { return a[0].replace('The ', '') < b[0].replace('The ', '') ? -1 : 1; }).forEach(function (p) { h.add(new Option(p[0], p[1])); }); h.value = d.logan; h.onchange = own;
    table(); own(); measure(); new ResizeObserver(measure).observe(plot); new ResizeObserver(own).observe($('own')); new ResizeObserver(measure).observe($('steps'));
    addEventListener('scroll', scroll, { passive: true }); calm.addEventListener('change', scroll); dark.addEventListener('change', function () { colors(); kick(); own(); });
    plot.addEventListener('pointermove', point); plot.addEventListener('pointerdown', point); plot.addEventListener('pointerleave', function () { tip.hidden = true; });
  }).catch(function (e) { console.error(e); $('wait').textContent = 'The picture did not load. Try again in a minute.'; });
})();
