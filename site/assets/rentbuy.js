/* Sure Thing rent or buy page: monthly cost of each, from data/rentbuy.json (built by scripts/rentbuy.py). */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var PMI = { 5: .0066, 10: .0046, 20: 0 };      // a year, share of the loan; credit score 720 to 739
  var UPKEEP = .01, EVEN = 100;                  // yearly repairs, share of price; a gap under $100 reads as even
  var WORD = { 1: 'one', 2: 'two', 3: 'three', 4: 'four' };
  var JUMBO = 855400;                            // 2027 conforming loan limit, FHFA; update each January
  var beds = function () { return S.type === 'house' ? 4 : S.beds; };      // one standard house
  var D, S = { type: 'condo', beds: 2, down: 10, park: 0, rate: null, id: null, sort: 'gap', own: {} };
  var usd = function (v) { return '$' + Math.round(v).toLocaleString('en-US'); };
  var ten = function (v) { return Math.round(v / 10) * 10; };
  var date = function (d, o) { var p = d.split('-'); return new Date(+p[0], +p[1] - 1, +(p[2] || 1)).toLocaleDateString('en-US', o); };
  var month = function (m) { return date(m, { month: 'long', year: 'numeric' }); };
  var place = function (a) { return a.name === 'The Loop' ? 'the Loop' : a.name; };
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  // ---------- the math
  function factor() { var r = S.rate / 1200; return r ? r / (1 - Math.pow(1 + r, -360)) : 1 / 360; }     // payment per dollar borrowed
  function taxOn(a, p) { return Math.max(0, p * a.level * D.tax.equalizer - D.tax.exemption) * D.tax.tax_rate / 12; }
  function total(a, h, p) {
    var loan = p * (1 - S.down / 100);
    var c = { loan: loan, pay: loan * factor(), tax: taxOn(a, p), ins: h.ins, care: h.fee != null ? h.fee : p * UPKEEP / 12, pmi: loan * PMI[S.down] / 12 };
    c.sum = c.pay + c.tax + c.ins + c.care + c.pmi; return c;
  }
  function home(a) {             // the same home on both sides, with a parking space added to both if asked
    var h = (a[S.type] || {})[beds()]; if (!h) return null;
    h = Object.assign({}, h);
    if (S.park) { h.price = Math.round((h.price + (S.type === 'house' ? Math.min(h.price * D.garage, 2 * a.space) : a.space)) / 1000) * 1000; h.rent = ten(h.rent + a.space_rent); }
    return h;
  }
  function price(a, h) { var c = total(a, h, h.price); c.a = a; c.h = h; c.rent = h.rent; c.buy = ten(c.sum); c.gap = c.buy - c.rent; c.principal = c.pay - c.loan * S.rate / 1200; return c; }
  function cost(a) { var h = home(a); return h && price(a, h); }
  function yours(a, h) {         // the reader's own numbers, over ours
    var o = S.own, any = false; h = Object.assign({}, h);
    ['price', 'rent', 'fee'].forEach(function (k) { if (o[k] != null && (k !== 'fee' || S.type === 'condo')) { h[k] = o[k]; any = true; } });
    h.own = any; return h;
  }
  function evenPrice(c) {        // the price at which buying would cost the same as this rent
    var lo = 0, hi = 5e6; for (var i = 0; i < 50; i++) { var m = (lo + hi) / 2; if (total(c.a, c.h, m).sum > c.rent) hi = m; else lo = m; }
    return lo;
  }
  function gapText(g) { return Math.abs(g) < EVEN ? 'About even' : (g > 0 ? '+' : '−') + usd(Math.abs(g)); }

  // ---------- one neighborhood
  function spec() { var n = beds(), x = D.spec[S.type][n]; return x[0].toLocaleString('en-US') + ' sq ft ' + S.type + ' with ' + WORD[n] + ' bedroom' + (n > 1 ? 's' : '') + ', ' + (x[1] > 1 ? x[1] + ' baths' : '1 bath') + ' and ' + (S.park ? (S.type === 'house' ? 'a garage' : 'one parking space') : 'no parking'); }
  function card() {
    var a = D.areas.find(function (x) { return x.id === S.id; }), h = home(a), box = $('card'); box.textContent = '';
    if (!h) {
      box.append(el('p', 'answer', S.type === 'house' ? 'We don’t have enough to compare 2,500 sq ft houses in ' + place(a) + '.' : 'Too few condos sell in ' + place(a) + ' for a fair comparison.'));
      var other = S.type === 'condo' ? 'house' : 'condo';
      if (a[other]) { var go = el('button', 'swap', 'Show ' + other + 's instead'); go.type = 'button'; go.addEventListener('click', function () { set('type', other); }); box.append(go); }
      return;
    }
    h = yours(a, h); var c = price(a, h);
    box.append(el('p', 'answer', Math.abs(c.gap) < EVEN ? 'Renting and buying cost about the same each month in ' + place(a) + '.' :
      'Buying costs ' + usd(Math.abs(c.gap)) + (c.gap > 0 ? ' more' : ' less') + ' a month than renting in ' + place(a) + '.'));
    box.append(el('p', 'same', h.own ? 'Using the numbers you entered.' : 'Both sides are a ' + spec() + '.'));
    var pair = el('div', 'pair'), top = Math.max(c.rent, c.buy);
    [['Rent', c.rent, 'r'], ['Buy', c.buy, 'b']].forEach(function (x) {
      var d = el('div'), e = el('em'), i = el('i', x[2]); i.style.width = 'calc((100% - 72px) * ' + (x[1] / top).toFixed(3) + ')';
      d.append(el('span', '', x[0])); e.append(i, el('span', '', usd(x[1]))); d.append(e); pair.append(d);
    });
    box.append(pair);
    var t = el('table', 'sum'), rows = [['Mortgage', c.pay, usd(c.loan) + ' loan at ' + S.rate.toFixed(2) + '%'], ['Property tax', c.tax], ['Insurance', c.ins], [S.type === 'condo' ? 'HOA fee' : 'Upkeep', c.care]];
    if (c.pmi) rows.push(['Mortgage insurance', c.pmi]);
    var parts = rows.map(function (r) { return ten(r[1]); }), off = c.buy - parts.reduce(function (x, y) { return x + y; }, 0); parts[0] += off;     // rounding goes to the biggest line
    rows.forEach(function (r, i) {
      var tr = el('tr'), n = el('td', '', r[0]); if (r[2]) { n.append(el('br'), el('small', '', r[2])); }
      tr.append(n, el('td', '', usd(parts[i]))); t.append(tr);
    });
    var tr = el('tr', 't'); tr.append(el('td', '', 'Total to buy'), el('td', '', usd(c.buy))); t.append(tr); box.append(t);
    var p = evenPrice(c), up = h.typical ? (h.rent - (S.park ? a.space_rent : 0)) / h.typical - 1 : 0;
    if (!h.own && up >= .03) box.append(el('p', 'extra', 'The typical ' + WORD[S.beds] + '-bedroom rental there is about ' + usd(h.typical) + '. We use ' + usd(c.rent) + ', because a home finished like the condos for sale rents for more' + (S.park ? ', and parking is extra.' : '.')));
    box.append(el('p', 'extra', 'That’s for a price of ' + usd(c.h.price) + ', with ' + usd(c.h.price * S.down / 100) + ' down. About ' + usd(ten(c.principal)) + ' of the first mortgage payment pays down your loan.'));
    if (Math.abs(c.gap) >= EVEN && p > 0) box.append(el('p', 'extra', (c.gap > 0 ? 'Buying would match the rent at a price of about ' : 'Buying stays cheaper than renting up to a price of about ') + usd(Math.round(p / 1000) * 1000) + '.'));
    if (S.type === 'house' && !h.own) box.append(el('p', 'note', (c.h.thin ? 'The rent is a rough estimate: we found no asking rents for homes this size nearby.' : 'The rent is an estimate. Houses this size are rarely rented, and asking rents vary a lot.') + ' If you know what the house would rent for, enter it below.'));
    else if (c.h.thin && !h.own) box.append(el('p', 'note', 'Few ' + WORD[beds()] + '-bedroom homes are rented in this part of the city, so treat the rent as a rough estimate.'));
    if (c.loan > JUMBO) box.append(el('p', 'note', 'A loan this size is a jumbo loan. Rates and the minimum down payment can differ.'));
    if (c.h.price < (S.type === 'house' ? 350000 : 150000) && !h.own) box.append(el('p', 'note', 'Many homes at this price need work, which isn’t counted here.'));
  }

  // ---------- every neighborhood
  function list(all) {
    var by = { gap: function (x, y) { return x.gap - y.gap; }, buy: function (x, y) { return x.buy - y.buy; }, rent: function (x, y) { return x.rent - y.rent; }, name: function (x, y) { return x.a.name.replace('The ', '') < y.a.name.replace('The ', '') ? -1 : 1; } };
    var top = Math.max.apply(null, all.map(function (c) { return Math.max(c.rent, c.buy); })), step = [1000, 2000, 3000, 5000].find(function (s) { return top / s * 58 < ($('axis').clientWidth - 220); }) || 5000; top = Math.ceil(top / 500) * 500;
    var ticks = []; for (var v = 0; v <= top; v += step) ticks.push(v);
    var at = function (v) { return (v / top * 100).toFixed(2) + '%'; };
    var ax = el('div'); ticks.forEach(function (v) { var s = el('span', '', usd(v)); s.style.left = at(v); ax.append(s); }); $('axis').replaceChildren(ax);
    $('rows').replaceChildren.apply($('rows'), all.sort(by[S.sort]).map(function (c) {
      var li = el('li'), b = el('button'), t = el('span', 'track'); b.type = 'button'; b.dataset.id = c.a.id; b.setAttribute('aria-pressed', c.a.id === S.id);
      b.setAttribute('aria-label', c.a.name + ': rent ' + usd(c.rent) + (rough(c) ? ' (rough estimate)' : '') + ', buy ' + usd(c.buy) + ' a month');
      ticks.forEach(function (v) { var s = el('s'); s.style.left = at(v); t.append(s); });
      var u = el('u'); u.style.left = at(Math.min(c.rent, c.buy)); u.style.width = at(Math.abs(c.gap)); t.append(u);
      [['r', c.rent], ['b', c.buy]].forEach(function (x) { var i = el('i', x[0]); i.style.left = at(x[1]); t.append(i); });
      b.append(el('span', '', c.a.name + (rough(c) ? ' *' : '')), t, el('span', 'gap', gapText(c.gap))); li.append(b); return li;
    }));
    var no = D.areas.filter(function (a) { return !cost(a); }).map(function (a) { return a.name; });
    $('missing').textContent = no.length ? (S.type === 'house' ? 'Left out, because too few houses around this size sell, or most that do need work: ' : 'Too few condos sell for a fair comparison: ') + no.join(', ') + '.' : '';
    $('roughkey').hidden = S.type !== 'house';
  }
  function rough(c) { return S.type === 'house' && !!c.h.thin; }
  function lede(all) {
    var less = all.filter(function (c) { return c.gap <= -EVEN; }).length, more = all.filter(function (c) { return c.gap >= EVEN; }).length, even = all.length - less - more;
    var mid = all.map(function (c) { return c.gap; }).sort(function (x, y) { return x - y; })[Math.floor(all.length / 2)], size = S.type === 'house' ? D.spec.house[4][0].toLocaleString('en-US') + ' sq ft house' : WORD[S.beds] + '-bedroom condo';
    var is = S.rate === D.rate ? 'At this week’s average mortgage rate of ' : 'At a mortgage rate of ';
    $('lede').textContent = is + S.rate.toFixed(2) + '% with ' + S.down + '% down, buying a ' + size + ' costs more each month than renting the same one in ' + more + ' of ' + all.length + ' Chicago neighborhoods with enough sales to compare. It costs less in ' + less + (even ? ', and it’s about even in ' + even : '') +
      '. In the middle neighborhood, ' + (Math.abs(mid) < EVEN ? 'the two are about even.' : 'buying runs ' + usd(Math.abs(mid)) + (mid > 0 ? ' more' : ' less') + ' a month.');
  }
  function draw() {
    var all = D.areas.map(cost).filter(Boolean);
    document.querySelectorAll('.controls .seg button').forEach(function (b) { b.setAttribute('aria-pressed', String(S[b.parentNode.id]) === b.value); });
    $('beds').parentNode.hidden = S.type === 'house'; $('feebox').hidden = S.type === 'house';
    $('reset').hidden = S.rate === D.rate; $('hood').value = S.id;
    lede(all); card(); list(all);
    var a = D.areas.find(function (x) { return x.id === S.id; });
    history.replaceState(null, '', '#' + slug(a.name) + (S.type === 'house' ? '-house' : S.beds !== 2 ? '-' + S.beds + 'br' : ''));
  }
  function set(k, v) { S[k] = v; draw(); }
  function slug(n) { return n.toLowerCase().replace(/[^a-z]+/g, '-').replace(/^-|-$/g, ''); }
  function key(n) { return n.toLowerCase().replace(/^the\b/, '').replace(/[^a-z]/g, ''); }        // so #lakeview finds Lake View
  function fromHash() {          // #logan-square, #logan-square-3br or #logan-square-house
    var m = decodeURIComponent(location.hash.slice(1)).match(/^(.*?)(?:-([123])br)?(-house)?$/), a = D.areas.find(function (x) { return key(x.name) === key(m[1]); });
    if (a) { S.id = a.id; if (m[2]) S.beds = +m[2]; S.type = m[3] || (!a.condo && a.house) ? 'house' : 'condo'; } return a;
  }

  function hover() {
    var tip = el('div', 'tip rbtip'); tip.hidden = true; document.body.append(tip);
    $('rows').addEventListener('pointermove', function (e) {
      var b = e.target.closest('button'); if (!b || e.pointerType === 'touch') { tip.hidden = true; return; }
      var c = cost(D.areas.find(function (x) { return x.id === b.dataset.id; }));
      tip.replaceChildren(el('b', '', c.a.name), el('span', '', 'Rent ' + usd(c.rent) + (rough(c) ? ' (rough)' : '')), el('br'), el('span', '', 'Buy ' + usd(c.buy)), el('br'), el('span', '', 'Price ' + usd(c.h.price)));
      tip.hidden = false; tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + 'px'; tip.style.top = Math.min(e.clientY + 14, innerHeight - tip.offsetHeight - 8) + 'px';
    });
    $('rows').addEventListener('pointerleave', function () { tip.hidden = true; });
  }

  fetch('data/rentbuy.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
    D = d; S.rate = D.rate; $('rate').value = D.rate.toFixed(2);
    [['type', [['condo', 'Condo'], ['house', 'House']]], ['beds', [[1, '1'], [2, '2'], [3, '3']]], ['park', [[0, 'Neither'], [1, 'Both']]], ['down', [[5, '5%'], [10, '10%'], [20, '20%']]]].forEach(function (g) {
      g[1].forEach(function (o) { var b = el('button', '', o[1]); b.type = 'button'; b.value = o[0]; b.addEventListener('click', function () { set(g[0], o[0]); }); $(g[0]).append(b); });
    });
    D.areas.slice().sort(function (x, y) { return x.name.replace('The ', '') < y.name.replace('The ', '') ? -1 : 1; }).forEach(function (a) { var o = el('option', '', a.name); o.value = a.id; $('hood').append(o); });
    if (!fromHash()) S.id = '22';      // Logan Square
    $('hood').addEventListener('change', function () { S.id = this.value; draw(); });
    ['price', 'rent', 'fee'].forEach(function (k) { $('own-' + k).addEventListener('input', function () { var v = parseFloat(this.value.replace(/[$,\s]/g, '')); if (v >= 0 && (v > 0 || k === 'fee')) S.own[k] = v; else delete S.own[k]; card(); }); });
    $('clear').addEventListener('click', function () { S.own = {}; ['price', 'rent', 'fee'].forEach(function (k) { $('own-' + k).value = ''; }); card(); });
    $('sort').addEventListener('change', function () { S.sort = this.value; draw(); });
    $('rate').addEventListener('input', function () { var v = parseFloat(this.value); if (v >= 0 && v <= 15) { S.rate = v; draw(); } });
    $('rate').addEventListener('change', function () { this.value = S.rate.toFixed(2); });
    $('reset').addEventListener('click', function () { S.rate = D.rate; $('rate').value = D.rate.toFixed(2); draw(); });
    $('rows').addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return; S.id = b.dataset.id; draw();
      var n = $('rows').querySelector('[data-id="' + S.id + '"]'); if (matchMedia('(max-width: 900px)').matches) document.querySelector('.card').scrollIntoView({ behavior: 'smooth' }); else n.focus({ preventScroll: true });
    });
    var wide = innerWidth; window.addEventListener('resize', function () { if (innerWidth !== wide) { wide = innerWidth; draw(); } });
    window.addEventListener('hashchange', function () { if (fromHash()) draw(); });
    $('taxyear').textContent = D.tax.tax_year;
    var ups = D.areas.filter(function (a) { return a.condo && a.condo[2]; }).map(function (a) { return a.condo[2].rent / a.condo[2].typical - 1; }).sort(function (x, y) { return x - y; }); $('lift').textContent = Math.round(ups[Math.floor(ups.length / 2)] * 100) + '%';
    [['Mortgage rate', 'Week of ' + date(D.rate_date, { month: 'long', day: 'numeric', year: 'numeric' }) + ' (weekly)'], ['Prices', month(D.values) + ' (monthly)'], ['Rents', month(D.rents) + ' (monthly)'], ['Property tax', D.tax.tax_year + ' tax bills (yearly)'], ['HOA fees, insurance', 'Census, ' + D.census + ' (yearly)']].forEach(function (r) {
      var tr = el('tr'); tr.append(el('td', '', r[0]), el('td', '', r[1])); $('fresh').append(tr); });
    $('asks').textContent = D.asks;
    hover(); draw();
  }).catch(function () { $('card').replaceChildren(el('p', 'note', 'The numbers didn’t load. Please refresh the page.')); });
})();
