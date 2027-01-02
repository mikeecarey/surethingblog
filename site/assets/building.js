/* Sure Thing: what's getting built in Chicago. Data: data/building.json, data/builders.json (scripts/building.py) */
(function () {
  var $ = function (id) { return document.getElementById(id); }, get = function (p) { return fetch('data/' + p + '.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(p); return r.json(); }); };
  var KIND = ['New buildings', 'Conversions and added apartments', 'Torn down or combined'], group = function (k) { return Math.min(k, 2); }, color = function (k) { return 'var(--k' + group(k) + ')'; };
  var SPANS = [['30', '30 days', 'the last 30 days'], ['90', '3 months', 'the last 3 months'], ['365', '12 months', 'the last 12 months']], KINDS = [['all', 'Everything'], ['up', 'Added'], ['down', 'Removed']], SORTS = [['new', 'Newest'], ['big', 'Biggest']];
  var S = { span: '90', kind: 'all', hood: '', sort: 'new', list: 15, rank: 10 }, D, R, shapes;
  var fmt = d3.format(','), sign = function (n) { return (n > 0 ? '+' : n < 0 ? '−' : '') + fmt(Math.abs(n)); }, homes = function (n) { return fmt(n) + (n === 1 ? ' home' : ' homes'); };
  var date = function (s) { return new Date(s + (s.length < 8 ? '-15' : '') + 'T12:00:00'); }, day = d3.timeFormat('%b %-d'), long = d3.timeFormat('%B %-d, %Y'), mon = d3.timeFormat('%B %Y');
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

  function pick(noHood) {
    var from = new Date(+date(D.through) - (+S.span - .5) * 864e5);
    return R.filter(function (r) { return r.t >= from && (S.kind === 'all' || (S.kind === 'up') === r.u > 0) && (noHood || !S.hood || r.ca === S.hood); });
  }
  function totals(rows) { var t = [0, 0, 0]; rows.forEach(function (r) { t[group(r.k)] += Math.abs(r.u); }); return t; }
  function tip(el, box, html, x, y) {
    el.innerHTML = html; el.hidden = false; var w = el.offsetWidth, h = el.offsetHeight;
    el.style.left = Math.max(4, Math.min(x + 12, box.clientWidth - w - 4)) + 'px'; el.style.top = Math.max(4, y - h - 10 < 4 ? y + 14 : y - h - 10) + 'px';
  }

  // ---------- by month
  function chart() {
    var box = $('chart'), w = box.clientWidth, h = w < 560 ? 250 : 300, m = { t: 12, r: 2, b: 26, l: 44 }, months = D.months, v = months.map(function (_, i) { return [D.monthly[0][i], D.monthly[1][i], D.monthly[2][i] + D.monthly[3][i]]; });
    var x = d3.scaleBand(months, [m.l, w - m.r]).paddingInner(.28), y = d3.scaleLinear([-d3.max(v, function (d) { return d[2]; }) * 1.1, d3.max(v, function (d) { return d[0] + d[1]; })], [h - m.b, m.t]).nice(5), z = y(0), bw = x.bandwidth();
    var s = '<svg viewBox="0 0 ' + w + ' ' + h + '" height="' + h + '" role="img" aria-label="Homes added and removed by month">';
    y.ticks(5).forEach(function (t) { s += '<line class="' + (t ? 'grid' : 'zero') + '" x1="' + m.l + '" x2="' + w + '" y1="' + y(t) + '" y2="' + y(t) + '"/><text x="' + (m.l - 8) + '" y="' + (y(t) + 4) + '" text-anchor="end">' + (t < 0 ? '−' : '') + fmt(Math.abs(t)) + '</text>'; });
    var bar = function (k, i, top, bottom) { return bottom - top < .5 ? '' : '<rect x="' + x(months[i]) + '" y="' + top + '" width="' + bw + '" height="' + (bottom - top) + '" rx="' + Math.min(2, bw / 4) + '" fill="' + color(k) + '"/>'; };
    months.forEach(function (mo, i) {
      var a = v[i], top = y(a[0]);
      s += '<rect class="hit" data-i="' + i + '" x="' + (x(mo) - x.step() * .14) + '" y="' + m.t + '" width="' + x.step() + '" height="' + (h - m.b - m.t) + '"/><g pointer-events="none">' + bar(0, i, top, z - 1) + bar(1, i, y(a[0] + a[1]), top - 2) + bar(2, i, z + 1, y(-a[2])) + '</g>';
      if (mo.slice(5) === '01') s += '<text x="' + x(mo) + '" y="' + (h - 6) + '">' + mo.slice(0, 4) + '</text>';
      else if (mo.slice(5) === '07') s += '<text x="' + x(mo) + '" y="' + (h - 6) + '">Jul</text>';
    });
    box.innerHTML = s + '</svg><div class="tip" hidden></div>';
    var t = box.querySelector('.tip'), off = function () { t.hidden = true; box.querySelectorAll('.on').forEach(function (e) { e.classList.remove('on'); }); };
    box.onpointerleave = off;
    box.onpointermove = box.onpointerdown = function (e) {
      var i = e.target.dataset && e.target.dataset.i; if (i == null) return; off(); e.target.classList.add('on');
      var a = v[i], b = box.getBoundingClientRect();
      tip(t, box, '<b>' + mon(date(months[i])) + (+i === months.length - 1 ? ', so far' : '') + '</b>' + a.map(function (n, k) { return '<div>' + KIND[k] + ': ' + (k === 2 ? sign(-n) : sign(n)) + '</div>'; }).join('') + '<div>Net: ' + sign(a[0] + a[1] - a[2]) + '</div>', e.clientX - b.left, e.clientY - b.top);
    };
    $('monthtable').innerHTML = '<table><thead><tr><th>Month</th><th class="n">New</th><th class="n">Converted</th><th class="n">Removed</th><th class="n">Net</th></tr></thead><tbody>' + months.map(function (mo, i) { var a = v[i]; return '<tr><td>' + mon(date(mo)) + '</td><td class="n">' + fmt(a[0]) + '</td><td class="n">' + fmt(a[1]) + '</td><td class="n">' + sign(-a[2]) + '</td><td class="n">' + sign(a[0] + a[1] - a[2]) + '</td></tr>'; }).reverse().join('') + '</tbody></table>';
  }

  // ---------- map
  function outline(topo) {
    var k = topo.transform.scale, o = topo.transform.translate, arcs = topo.arcs.map(function (a) { var x = 0, y = 0; return a.map(function (p) { x += p[0]; y += p[1]; return [x * k[0] + o[0], y * k[1] + o[1]]; }); });
    var ring = function (ix) { var out = []; ix.forEach(function (i, n) { var a = i < 0 ? arcs[~i].slice().reverse() : arcs[i]; out = out.concat(n ? a.slice(1) : a); }); return out; };
    return topo.objects[Object.keys(topo.objects)[0]].geometries.map(function (g) { return { id: String(g.id), rings: g.type === 'Polygon' ? g.arcs.map(ring) : [].concat.apply([], g.arcs.map(function (p) { return p.map(ring); })) }; });
  }
  function map() {
    var box = $('mapbox'), w = box.clientWidth, h = box.clientHeight, sel = S.hood && shapes.filter(function (s) { return s.id === S.hood; }), pts = [].concat.apply([], (sel && sel.length ? sel : shapes).map(function (s) { return [].concat.apply([], s.rings); }));
    var ex = d3.extent(pts, function (p) { return p[0]; }), ey = d3.extent(pts, function (p) { return p[1]; }), pad = S.hood ? 40 : 12, k = Math.min((w - 2 * pad) / (ex[1] - ex[0]), (h - 2 * pad) / (ey[1] - ey[0])), cx = (ex[0] + ex[1]) / 2, cy = (ey[0] + ey[1]) / 2;
    var X = function (x) { return (w / 2 + (x - cx) * k).toFixed(1); }, Y = function (y) { return (h / 2 - (y - cy) * k).toFixed(1); }, rad = function (u) { return (S.hood ? 1.5 : 1) * Math.max(2.4, Math.min(20, 1.5 * Math.sqrt(Math.abs(u)))); };
    var s = shapes.map(function (a) { return '<path class="ca' + (a.id === S.hood ? ' sel' : '') + '" data-ca="' + a.id + '" d="' + a.rings.map(function (r) { return 'M' + r.map(function (p) { return X(p[0]) + ',' + Y(p[1]); }).join('L') + 'Z'; }).join('') + '"/>'; }).join('');
    var rows = pick(true).filter(function (r) { return r.x != null; }).sort(function (a, b) { return Math.abs(b.u) - Math.abs(a.u); });
    s += rows.map(function (r) { return '<circle class="dot" data-r="' + r.i + '" cx="' + X(r.x) + '" cy="' + Y(r.y) + '" r="' + rad(r.u).toFixed(1) + '" fill="' + color(r.k) + '"/>'; }).join('');
    var svg = $('map'), t = $('tip'); svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h); svg.innerHTML = s;
    svg.onpointerleave = function () { t.hidden = true; };
    svg.onpointermove = svg.onpointerdown = function (e) {
      var d = e.target.dataset, b = box.getBoundingClientRect(), html;
      if (d.r != null) { var r = R[d.r]; html = '<b>' + esc(r.at) + '</b>' + esc(r.what) + '<br>' + sign(r.u) + (Math.abs(r.u) === 1 ? ' home' : ' homes') + ' <span>· ' + day(r.t) + '</span>'; }
      else if (d.ca && e.pointerType === 'mouse') html = '<b>' + esc(D.areas[d.ca]) + '</b>';
      else { t.hidden = true; return; }
      tip(t, box, html, e.clientX - b.left, e.clientY - b.top);
    };
    svg.onclick = function (e) { var ca = e.target.dataset.ca; if (ca) set('hood', ca === S.hood ? '' : ca); };
  }

  // ---------- neighborhoods and permits
  function rank() {
    var by = {}; pick(true).forEach(function (r) { if (r.ca) (by[r.ca] = by[r.ca] || []).push(r); });
    var a = Object.keys(by).map(function (id) { var t = totals(by[id]); return { id: id, t: t, net: t[0] + t[1] - t[2], all: t[0] + t[1] + t[2] }; });
    a.sort(S.kind === 'down' ? function (p, q) { return p.net - q.net || q.all - p.all; } : function (p, q) { return q.net - p.net || q.all - p.all; });
    var most = d3.max(a, function (d) { return d.all; }) || 1;
    $('ranktitle').textContent = S.kind === 'down' ? 'Most homes removed' : S.kind === 'up' ? 'Most homes added' : 'Net change in homes';
    $('rank').innerHTML = a.slice(0, S.rank).map(function (d) { return '<li><button type="button" data-ca="' + d.id + '" aria-pressed="' + (d.id === S.hood) + '"><span>' + esc(D.areas[d.id]) + '</span><em>' + sign(d.net) + '</em><u>' + d.t.map(function (n, k) { return n ? '<i style="width:' + (n / most * 96) + '%;background:' + color(k) + '"></i>' : ''; }).join('') + '</u></button></li>'; }).join('') || '<li class="note">No permits in this period.</li>';
    $('rankmore').hidden = a.length <= 10; $('rankmore').textContent = S.rank > 10 ? 'Show fewer' : 'Show all ' + a.length;
  }
  function list() {
    var rows = pick(); if (S.sort === 'big') rows = rows.slice().sort(function (a, b) { return Math.abs(b.u) - Math.abs(a.u) || b.t - a.t; });
    $('list').innerHTML = rows.slice(0, S.list).map(function (r) { return '<tr><td>' + day(r.t) + '</td><td>' + esc(r.at) + '<small>' + esc(D.areas[r.ca] || '') + '</small></td><td><i style="background:' + color(r.k) + '"></i>' + esc(r.what) + '<small>Permit ' + esc(r.id) + '</small></td><td class="n">' + sign(r.u) + (r.est ? '<small>early count</small>' : '') + '</td></tr>'; }).join('') || '<tr><td colspan="4">No permits in this period.</td></tr>';
    $('listmore').hidden = rows.length <= S.list; $('listmore').textContent = 'Show more (' + fmt(rows.length - S.list) + ' left)';
  }
  function sum() {
    var t = totals(pick()), up = t[0] + t[1], span = SPANS.filter(function (s) { return s[0] === S.span; })[0][2], where = S.hood ? D.areas[S.hood] : 'Chicago';
    $('sum').innerHTML = 'In ' + esc(where) + ' over ' + span + ': ' + [S.kind !== 'down' ? '<b>' + homes(up) + '</b> added' + (up ? ' (' + fmt(t[0]) + ' in new buildings, ' + fmt(t[1]) + ' in existing ones)' : '') : '', S.kind !== 'up' ? '<b>' + homes(t[2]) + '</b> removed' : ''].filter(Boolean).join(' and ') + '.';
  }
  function seg(id, opts, key, state, then) {
    state = state || S; then = then || function (v) { set(key, v); };
    $(id).innerHTML = opts.map(function (o) { return '<button type="button" data-v="' + o[0] + '" aria-pressed="' + (state[key] === o[0]) + '">' + o[1] + '</button>'; }).join('');
    $(id).onclick = function (e) { var v = e.target.dataset.v; if (v) { [].forEach.call(this.children, function (b) { b.setAttribute('aria-pressed', b === e.target); }); then(v); } };
  }
  function set(key, v) {
    S[key] = v; S.list = 15; if (key === 'sort') return list();
    if (key === 'hood') { $('hood').value = v; history.replaceState(null, '', v ? '#area=' + v : location.pathname + location.search); }
    $('tip').hidden = true; sum(); map(); rank(); list();
  }

  // ---------- The Builders
  var B, T = { who: 'firms', sort: 'n', find: '', list: 12 }, ROLE = ['', 'Owner', 'Contractor', 'Owner and contractor'];
  function project(p, me) {
    var t = date(p[0]), by = [['Owner', p[7]], ['Contractor', p[8]], ['Architect', p[9]]].map(function (x) { var n = x[1].filter(function (s) { return s !== me; }); return n.length ? x[0] + ': ' + esc(n.join(', ')) : ''; }).filter(Boolean).join(' · ');
    return '<tr><td>' + d3.timeFormat('%b %Y')(t) + '</td><td>' + esc(p[4]) + '<small>' + esc(D.areas[p[5]] || '') + '</small></td><td>' + esc(p[1]) + '<small>' + by + '</small></td><td class="n">' + fmt(p[2]) + (p[3] ? '<small>early count</small>' : '') + '</td></tr>';
  }
  function open(el, e, all) {
    var rows = e[2].map(function (i) { return B.permits[i]; }); if (T.sort === 'u') rows.sort(function (a, b) { return b[2] - a[2]; });
    var n = all ? rows.length : 15, done = e[3] ? '<p class="note">Also finished since January 2024: ' + fmt(e[3]) + (e[3] === 1 ? ' permit, ' : ' permits, ') + homes(e[4]) + '.</p>' : '';
    el.innerHTML = '<div class="scroll"><table class="permits"><thead><tr><th>Issued</th><th>Address</th><th>What</th><th class="n">Homes</th></tr></thead><tbody>' + rows.slice(0, n).map(function (p) { return project(p, e[0]); }).join('') + '</tbody></table></div>' + (rows.length > n ? '<button type="button" class="showmore">Show all ' + rows.length + '</button>' : '') + done;
    var b = el.querySelector('.showmore'); if (b) b.onclick = function () { open(el, e, true); };
  }
  function builders() {
    var q = T.find.trim().toUpperCase(), a = B[T.who].filter(function (e) { return !q || e[0].toUpperCase().indexOf(q) >= 0; });
    if (T.sort === 'u') a.sort(function (p, q) { return q.u - p.u; });
    $('blist').innerHTML = a.slice(0, T.list).map(function (e, i) { return '<details class="who" data-i="' + i + '"><summary><span>' + esc(e[0]) + (e[1] ? '<small>' + ROLE[e[1]] + '</small>' : '') + '</span><em>' + fmt(e[2].length) + (e[2].length === 1 ? ' permit' : ' permits') + '<small>' + homes(e.u) + '</small></em></summary><div></div></details>'; }).join('') || '<p class="note">No one by that name has two or more permits.</p>';
    [].forEach.call($('blist').querySelectorAll('details'), function (d) { d.ontoggle = function () { var el = d.lastChild; if (d.open && !el.innerHTML) open(el, a[d.dataset.i]); }; });
    $('bmore').hidden = a.length <= T.list; $('bmore').textContent = 'Show more (' + fmt(a.length - T.list) + ' left)';
  }
  function people(b) {
    B = b; ['firms', 'architects'].forEach(function (k) { B[k].forEach(function (e) { e.u = d3.sum(e[2], function (i) { return B.permits[i][2]; }); }); });
    var pickB = function (key) { return function (v) { T[key] = v; T.list = 12; builders(); }; };
    seg('who', [['firms', 'Owners and contractors'], ['architects', 'Architects']], 'who', T, pickB('who')); seg('bsort', [['n', 'Most permits'], ['u', 'Most homes']], 'sort', T, pickB('sort'));
    $('bfind').oninput = function () { pickB('find')(this.value); }; $('bmore').onclick = function () { T.list += 50; builders(); };
    builders(); if (location.hash === '#builders') $('builders').scrollIntoView();
  }

  Promise.all([get('building'), get('map/geo/chi-ca')]).then(function (a) {
    D = a[0]; shapes = outline(a[1]);
    R = D.rows.map(function (r, i) { return { i: i, t: date(r[0]), k: r[1], u: r[2], est: r[3], at: r[4], ca: r[5], x: r[6], y: r[7], what: r[8], id: r[9] }; });
    var y = D.year, b = D.year_before, up = y[0] + y[1], down = y[2] + y[3], was = b[0] + b[1], pc = Math.round((up / was - 1) * 100), next = new Date(+date(D.counted_through) + 864e5);
    $('lede').innerHTML = 'Over the 12 months through ' + long(date(D.through)) + ', Chicago issued permits to add <b>' + homes(up) + '</b>, ' + (Math.abs(pc) < 2 ? 'about the same as' : '<b>' + Math.abs(pc) + '%</b> ' + (pc > 0 ? 'more' : 'fewer') + ' than') + ' the 12 months before. Permits to tear down or combine buildings removed <b>' + fmt(down) + '</b>, for a net gain of <b>' + fmt(up - down) + '</b>.';
    $('key').innerHTML = KIND.map(function (n, k) { return '<span><i style="background:' + color(k) + '"></i>' + n + '</span>'; }).join('');
    $('chartnote').textContent = 'City of Chicago permits through ' + long(date(D.through)) + '. Months from ' + mon(next) + ' on are early counts.';
    $('lag').textContent = 'The city adds its own count of homes about a quarter late. Its counts now run through ' + long(date(D.counted_through)) + '. After that, the number is read from each permit\'s description and marked "early count." Tested on permits the city has already counted, these readings came to about 98% of the homes in new buildings, 77% of those from conversions and 84% of those demolished, so the newest months are more likely to be revised up than down.';
    $('hood').innerHTML = '<option value="">All of Chicago</option>' + Object.keys(D.areas).sort(function (p, q) { return D.areas[p].localeCompare(D.areas[q]); }).map(function (id) { return '<option value="' + id + '">' + esc(D.areas[id]) + '</option>'; }).join('');
    seg('span', SPANS, 'span'); seg('kind', KINDS, 'kind'); seg('sort', SORTS, 'sort');
    $('hood').onchange = function () { set('hood', this.value); };
    $('rank').onclick = function (e) { var q = e.target.closest('button'); if (q) set('hood', q.dataset.ca === S.hood ? '' : q.dataset.ca); };
    $('rankmore').onclick = function () { S.rank = S.rank > 10 ? 10 : 99; rank(); }; $('listmore').onclick = function () { S.list += 50; list(); };
    var h = (location.hash.match(/area=(\d+)/) || [])[1];
    chart(); set('hood', D.areas[h] ? h : '');
    get('builders').then(people).catch(function (e) { console.error(e); $('builders').hidden = true; });
    var width = innerWidth, wait; addEventListener('resize', function () { if (innerWidth === width) return; width = innerWidth; clearTimeout(wait); wait = setTimeout(function () { chart(); map(); }, 120); });
  }).catch(function (e) { console.error(e); $('lede').textContent = 'The permit data could not be loaded. Please try again in a minute.'; });
})();
