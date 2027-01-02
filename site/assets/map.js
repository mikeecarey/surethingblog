/* Sure Thing housing map. One canvas, two views (United States, Chicago).
   Shapes come pre-projected (data/map/geo), so there is no projection work here: each area becomes a Path2D,
   and areas that share a color are filled together, which keeps 33,000 ZIP codes quick on a phone. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var DIR = 'data/map/', cache = {};
  function get(p) {
    return cache[p] || (cache[p] = fetch(DIR + p + '.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw new Error(p + ' ' + r.status); return r.json(); }).catch(function (e) { delete cache[p]; throw e; }));
  }
  var FIPS = { '01': 'AL', '02': 'AK', '04': 'AZ', '05': 'AR', '06': 'CA', '08': 'CO', '09': 'CT', '10': 'DE', '11': 'DC', '12': 'FL', '13': 'GA', '15': 'HI', '16': 'ID', '17': 'IL', '18': 'IN', '19': 'IA', '20': 'KS', '21': 'KY', '22': 'LA', '23': 'ME', '24': 'MD', '25': 'MA', '26': 'MI', '27': 'MN', '28': 'MS', '29': 'MO', '30': 'MT', '31': 'NE', '32': 'NV', '33': 'NH', '34': 'NJ', '35': 'NM', '36': 'NY', '37': 'NC', '38': 'ND', '39': 'OH', '40': 'OK', '41': 'OR', '42': 'PA', '44': 'RI', '45': 'SC', '46': 'SD', '47': 'TN', '48': 'TX', '49': 'UT', '50': 'VT', '51': 'VA', '53': 'WA', '54': 'WV', '55': 'WI', '56': 'WY' };
  var POST = {}; Object.keys(FIPS).forEach(function (k) { POST[FIPS[k]] = k; });

  // ---------- formats
  var int = function (v) { return Math.round(v).toLocaleString('en-US'); };
  var usd = function (v) { return v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M' : v >= 1e4 ? '$' + Math.round(v / 1e3) + 'K' : '$' + int(v); };
  var pct = function (v) { return v.toFixed(1) + '%'; };
  var spct = function (v) { return (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1) + '%'; };
  var spct0 = function (v) { v = Math.round(v); return (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v) + '%'; };
  var month = function (m) { var p = m.split('-'); return new Date(+p[0], +p[1] - 1, 1).toLocaleDateString('en-US', { month: 'long', year: 'numeric' }); };
  var day = function (d) { var p = d.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' }); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

  // ---------- measures. tight: +1 higher is tighter (warm), -1 lower is tighter, 0 no direction (one color, light to dark)
  var M = {
    score: { name: 'Supply vs. demand', cut: [10, 20, 30, 40, 50, 60, 70, 80, 90], tight: 1, f: int, tick: ['0–9', '10s', '20s', '30s', '40s', '50s', '60s', '70s', '80s', '90+'], ends: ['Too few buyers', 'Balanced', 'Too few homes'] },
    yoy: { name: 'Price change', long: 'Home values, change from a year ago', cut: [-5, -3, -1, 1, 3, 5], tight: 1, f: spct, u: '%', ends: ['Falling', 'Flat', 'Rising'] },
    afford: { name: 'Affordability', tip: 'of income for all-in costs', long: 'All-in monthly cost of a typical home, as a share of median household income', cut: [20, 24, 28, 32, 38, 48], tight: 1, f: int0, u: '%', ends: ['Easier to afford', 'About 30%', 'Harder to afford'] },
    mos: { name: 'Months of supply', long: 'Months of supply (estimate)', cut: [1.5, 2.2, 2.8, 3.4, 4.2, 5.5], tight: -1, f: function (v) { return v.toFixed(1); }, ends: ['More supply', 'Typical', 'Less supply'] },
    dom: { name: 'Days on market', long: 'Typical days on the market', cut: [35, 45, 55, 65, 80, 95], tight: -1, f: int, ends: ['Slower', 'Typical', 'Faster'] },
    inv: { name: 'Inventory vs. 2017–19', long: 'Homes for sale vs. same months of 2017–19', cut: [-60, -40, -15, 10, 30, 60], tight: -1, f: spct0, u: '%', ends: ['More homes than before', 'Similar', 'Fewer homes'] },
    act_yoy: { name: 'Inventory, 1-year change', long: 'Homes for sale, change from a year ago', cut: [-20, -10, -3, 3, 10, 20], tight: -1, f: spct0, u: '%', ends: ['Growing', 'Flat', 'Shrinking'] },
    cut: { name: 'Price cuts', long: 'Listings with a price cut', cut: [10, 14, 18, 22, 26, 30], tight: -1, f: pct, u: '%', ends: ['More price cuts', 'Typical', 'Fewer'] },
    views: { name: 'Buyer interest', long: 'Online views per listing vs. US average', cut: [.5, .7, .9, 1.1, 1.5, 2], tight: 1, f: function (v) { return v.toFixed(1) + '×'; }, u: '×', ends: ['Less interest', 'US average', 'More interest'] },
    rent_yoy: { name: 'Rent change', long: 'Asking rent, change from a year ago', cut: [-1, 1, 2.5, 3.5, 5, 7], tight: 1, f: spct, u: '%', ends: ['Falling', 'Typical', 'Rising fast'] },
    vac: { name: 'Vacant homes', long: 'Homes sitting vacant, for sale or rent', cut: [.8, 1.4, 2, 2.8, 4, 6], tight: -1, f: pct, u: '%', ends: ['More vacant', 'Typical', 'Fewer vacant'] },
    build: { name: 'New building', long: 'New homes permitted in 12 months, per 1,000 homes', cut: [1, 3, 6, 10, 18], tight: 0, f: function (v) { return v.toFixed(1); }, ends: ['Little building', '', 'A lot of building'] },
    grow: { name: 'Homes added', long: 'Change in number of homes over five years', cut: [0, 2, 4, 7, 12], tight: 0, f: spct, u: '%', ends: ['Few or none', '', 'Many'] },
    price: { name: 'Home value', long: 'Typical home value', cut: [150e3, 250e3, 350e3, 500e3, 800e3], tight: 0, f: usd, money: 1, ends: ['Lower', '', 'Higher'] },
    rent: { name: 'Rent', long: 'Typical monthly rent', cut: [1000, 1300, 1700, 2200, 2800], tight: 0, f: usd, money: 1, ends: ['Lower', '', 'Higher'] },
    pace: { name: 'Homes sold', long: 'Homes sold in a year, per 100 homes', cut: [1.5, 2.3, 3, 3.8, 5], tight: 0, f: function (v) { return v.toFixed(1); }, ends: ['Fewer sales', '', 'More sales'] }
  };
  var LONGCHI = { yoy: 'Recorded sale prices, change from a year ago', price: 'Median recorded sale price', mos: 'Months of supply (ZIP code estimate)', dom: 'Typical days on the market (ZIP code)', cut: 'Listings with a price cut (ZIP code)', rent_yoy: 'Asking rent, change from a year ago (ZIP code)' };
  var PARTS = [['mos', 'Months of supply', 30], ['dom', 'Days on the market', 20], ['yoy', 'Change in home values', 20], ['inv', 'Homes for sale vs. 2017–19', 10], ['cut', 'Share of listings with a price cut', 10], ['views', 'Online views per listing', 10]];
  var VERDICT = ['Strongly demand-constrained', 'Demand-constrained', 'Balanced', 'Supply-constrained', 'Strongly supply-constrained'];
  function verdict(s) { return VERDICT[Math.min(4, Math.floor(s / 20))]; }

  // ---------- views and levels
  function int0(v) { return Math.round(v) + '%'; }
  var US = ['score', 'afford', 'yoy', 'mos', 'dom', 'inv', 'act_yoy', 'cut', 'views', 'rent_yoy', 'vac', 'build', 'grow', 'price', 'rent'];
  var V = {
    us: { name: 'United States', first: 'county', max: 260, levels: {
      state: { name: 'States', one: 'state', has: US.filter(function (m) { return m !== 'views' && m !== 'rent' && m !== 'rent_yoy'; }), floor: 0 },
      metro: { name: 'Metros', one: 'metro', has: US, floor: 500 },
      county: { name: 'Counties', one: 'county', has: US, floor: 200 },
      zip: { name: 'ZIP codes', one: 'ZIP code', has: US.filter(function (m) { return m !== 'build'; }), floor: 50 },
      tract: { name: 'Census tracts', one: 'tract', has: ['score', 'vac', 'grow', 'price', 'rent'], floor: 0 } } },
    chicago: { name: 'Chicago', first: 'ca', max: 60, levels: {
      ca: { name: 'Neighborhoods', one: 'neighborhood', has: ['score', 'afford', 'yoy', 'mos', 'dom', 'cut', 'pace', 'rent_yoy', 'vac', 'build', 'price', 'rent'], floor: 0 },
      zip: { name: 'ZIP codes', one: 'ZIP code', has: ['score', 'afford', 'yoy', 'mos', 'dom', 'inv', 'cut', 'rent_yoy', 'vac', 'price', 'rent'], floor: 0 },
      tract: { name: 'Census tracts', one: 'tract', has: ['score', 'afford', 'yoy', 'mos', 'dom', 'cut', 'pace', 'rent_yoy', 'vac', 'build', 'price', 'rent'], floor: 0 },
      bg: { name: 'Block groups', one: 'block group', has: ['score', 'yoy', 'mos', 'dom', 'cut', 'pace', 'rent_yoy', 'vac', 'build', 'price', 'rent'], floor: 0 } } }
  };
  var S = { view: 'us', level: 'county', m: 'score', pick: null, only: null, back: null, permits: false, lmi: false, st: '', dot: null, at: null, rs: false };
  var ORIGIN = { us: [0, 0], chicago: [0, 4651000] };

  // ---------- shapes
  function shapes(topo, view, obj) {
    var t = topo.transform, o = ORIGIN[view], arcs = topo.arcs._xy || (topo.arcs._xy = topo.arcs.map(function (a) {
      var x = 0, y = 0, out = new Float64Array(a.length * 2);
      a.forEach(function (p, i) { x += p[0]; y += p[1]; out[2 * i] = x * t.scale[0] + t.translate[0] - o[0]; out[2 * i + 1] = -(y * t.scale[1] + t.translate[1] - o[1]); });
      return out;
    }));
    function line(path, ix, b, close) {
      var first = true;
      ix.forEach(function (i) {
        var a = arcs[i < 0 ? ~i : i], n = a.length / 2;
        for (var k = first ? 0 : 1; k < n; k++) {
          var j = i < 0 ? n - 1 - k : k, x = a[2 * j], y = a[2 * j + 1];
          if (first) { path.moveTo(x, y); first = false; } else path.lineTo(x, y);
          if (x < b[0]) b[0] = x; if (y < b[1]) b[1] = y; if (x > b[2]) b[2] = x; if (y > b[3]) b[3] = y;
        }
      });
      if (close) path.closePath();
    }
    return topo.objects[obj || Object.keys(topo.objects)[0]].geometries.filter(function (g) { return g.arcs; }).map(function (g) {
      var p = new Path2D(), b = [1 / 0, 1 / 0, -1 / 0, -1 / 0];
      if (g.type === 'Polygon') g.arcs.forEach(function (r) { line(p, r, b, true); });
      else if (g.type === 'MultiPolygon') g.arcs.forEach(function (q) { q.forEach(function (r) { line(p, r, b, true); }); });
      else if (g.type === 'LineString') line(p, g.arcs, b, false);
      else if (g.type === 'MultiLineString') g.arcs.forEach(function (r) { line(p, r, b, false); });
      return { id: g.id, path: p, b: b, props: g.properties || {} };
    });
  }
  var shp = {};
  function shape(key, file, view, obj) { return shp[key] || (shp[key] = get('geo/' + file).then(function (t) { return shapes(t, view, obj); })); }
  function chunk(key, feats) { return { key: key, feats: feats, b: feats.reduce(function (a, f) { return [Math.min(a[0], f.b[0]), Math.min(a[1], f.b[1]), Math.max(a[2], f.b[2]), Math.max(a[3], f.b[3])]; }, [1 / 0, 1 / 0, -1 / 0, -1 / 0]) }; }

  // ---------- numbers: every table becomes {id: row}
  function rows(t, map) {
    var out = {}, cols = Object.keys(t).filter(function (k) { return Array.isArray(t[k]) && k !== 'ids'; });
    t.ids.forEach(function (id, i) { var r = { id: id }; cols.forEach(function (c) { r[(map && map[c]) || c] = t[c][i]; }); if (t.parts) { r.parts = {}; Object.keys(t.parts).forEach(function (c) { r.parts[(map && map[c]) || c] = t.parts[c][i]; }); } out[id] = r; });
    return out;
  }
  var ALIAS = { hv_yoy: 'yoy', hv: 'price', price: 'ask' };
  var tables = {}, info = {};
  // All-in cost of a typical home: mortgage (20% down, 30 years) + property tax + insurance + HOA fees (averaged over homes with and without one), against median household income
  function afford(level, t) {
    return Promise.all([get('afford/' + level), get('afford/county'), get('../rates'), get('afford/state'), get('us'), get('../insurance'), level === 'ca' ? get('past/chi-resale').catch(function () { return null; }) : null]).then(function (a) {
      var own = a[0], rate = a[2].rows.filter(function (r) { return r.mtg30 != null; }).pop(), i = rate.mtg30 / 1200, loan = .8 * i / (1 - Math.pow(1 + i, -360)), at = {}, chicago = level === 'ca' || level === 'tract';
      a[1].ids.forEach(function (id, k) { at[id] = k; }); info.rate = rate; info.moved = own.moved;
      // Survey answers cover the past 12 months, so premiums are centered on the year to June; the producer price index moves them to now
      var px = a[5].rows, base = px.filter(function (r) { return r.date >= own.moved - 1 + '-07' && r.date < own.moved + '-07'; }), now = px[px.length - 1], up = now.index / d3.mean(base, function (r) { return r.index; }); info.ins = now.date;
      function cost(r, inc, tax, ins, pay, fee) {
        r.inc = inc; r.raw = [tax, ins, pay, fee]; if (r.price == null || !inc || tax == null || ins == null || pay == null || fee == null) return r;
        r.loan = r.price * loan; r.tax = r.price * tax / 1200; r.ins = ins * up / 12; r.pays = pay; r.fee = fee; r.hoa = pay * fee / 100; r.all = r.loan + r.tax + r.ins + r.hoa; r.afford = r.all * 1200 / inc; return r;
      }
      own.ids.forEach(function (id, k) { var r = t[id]; if (!r) return; var c = own.tax ? k : at[chicago ? '17031' : own.county[k]], from = own.tax ? own : a[1]; cost(r, own.inc[k], c == null ? null : from.tax[c], c == null ? null : from.ins[c], chicago ? r.condo : own.pay[k], own.fee[k]); if (own.near) { r.near = own.near[k]; r.miles = own.miles[k]; r.metro = own.metros[own.metro[k]]; r.city = own.cities && own.cities[own.city[k]]; } });
      if (a[6]) { info.resale = true; own.ids.forEach(function (id, k) { var r = t[id], p = a[6].price[k]; if (!r) return; r.pairs = a[6].pairs[k]; r.since = a[6].since[k]; var q = a[6].yoy && a[6].yoy[k]; r.again = q ? q[q.length - 1] : null; r.err = a[6].err && a[6].err[k]; p = p[p.length - 1]; r.resale = p == null ? {} : cost({ price: p * 1000 }, r.raw[0] == null ? null : own.inc[k], r.raw[0], r.raw[1], a[6].condo[k][a[6].years.length - 1], own.fee[k]); }); }
      info.usAfford = cost({ price: a[4].hv[0] }, a[3].us.inc, a[3].us.tax, a[3].us.ins, a[3].us.pay, a[3].us.fee).afford;
      return t;
    }).catch(function (e) { console.error(e); return t; });
  }
  // ---------- affordability in a past month: that month's price and rate, with income, tax, insurance and fees as they compared then
  var F = null, past = null, pastRun = 0;
  var mi = function (m) { return +m.slice(0, 4) * 12 + +m.slice(5, 7) - 1; }, im = function (n) { return Math.floor(n / 12) + '-' + String(n % 12 + 1).padStart(2, '0'); };
  function along(xs, ys, x) { var n = xs.length, i; if (x <= xs[0]) return ys[0]; if (x >= xs[n - 1]) return ys[n - 1]; for (i = 1; xs[i] < x; i++); return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1]); }
  function factors() {
    return F || (F = Promise.all([get('past/factors'), get('../rates'), get('../insurance'), get('past/us'), get('afford/state')]).then(function (a) {
      var f = a[0], rate = {}, n = {}, px = {}, sum = 0; a[1].rows.forEach(function (r) { var m = r.date.slice(0, 7); if (r.mtg30 != null) { rate[m] = (rate[m] || 0) + r.mtg30; n[m] = (n[m] || 0) + 1; } }); Object.keys(rate).forEach(function (m) { rate[m] /= n[m]; });
      a[2].rows.forEach(function (r) { px[r.date.slice(0, 7)] = r.index; }); for (var i = 0; i < 12; i++) sum += px[im((f.base - 1) * 12 + 6 + i)];
      var lastPx = a[2].rows[a[2].rows.length - 1].index, P = function (ym) { return (px[im(ym)] || lastPx) * 12 / sum; }, K = f.ins.years, k0 = K[0] * 12 + 6, k1 = K[K.length - 1] * 12 + 6, xs = f.anchors.concat(f.now), iy = f.years.concat(f.base);
      var t = function (ym) { return ym / 12 - .5; };      // a year's figure sits at its middle
      var o = { us: a[3], f: f, rate: function (ym) { return rate[im(ym)]; }, inc: function (v, ym) { return along(iy, v.concat(100), t(ym)) / 100; }, step: function (v, ym) { return along(xs, v.concat(100), t(ym)) / 100; }, cpi: function (ym) { return along(f.cpi.years, f.cpi.index, t(ym)) / 100; },
        ins: function (st, ym) { var v = f.ins[st] || f.ins.us; return ym >= k1 ? P(ym) : ym >= k0 ? P(k1) * along(K, v, t(ym)) / 100 : P(k1) * v[0] / 100 * P(ym) / P(k0); } };
      o.cost = function (ym, price, inc, raw, fi, ft, st, pay) {      // raw: today's tax rate, insurance, percent paying a fee, fee
        if (price == null || !inc || raw[0] == null || raw[1] == null || raw[3] == null || o.rate(ym) == null) return null; if (pay == null) pay = raw[2]; if (pay == null) return null;
        var i = o.rate(ym) / 1200, r = { price: price, inc: inc * fi, pays: pay, fee: raw[3] * o.cpi(ym) }; r.loan = price * .8 * i / (1 - Math.pow(1 + i, -360)); r.tax = price * raw[0] * ft / 1200; r.ins = raw[1] * o.ins(st, ym) / 12; r.hoa = pay * r.fee / 100; r.all = r.loan + r.tax + r.ins + r.hoa; r.afford = r.all * 1200 / r.inc; return r;
      };
      var u = a[4].us; o.usAt = function (ym) { var p = a[3].price[ym - mi(a[3].from)]; return o.cost(ym, p == null ? null : p * 1000, u.inc, [u.tax, u.ins, u.pay, u.fee], o.inc(f.us.inc, ym), o.step(f.us.tax, ym), 'us'); };
      return o;
    }).catch(function (e) { F = null; throw e; }));
  }
  // For one level: a function (place, its number in the file, month, price, condo share) -> that month's costs
  function pastOf(level) {
    return Promise.all([factors(), get('afford/' + level), get('afford/county'), S.view === 'chicago' && level !== 'zip' ? chi(level) : table(level), level === 'zip' || level === 'ca' || level === 'tract' ? get('afford/metro') : null]).then(function (a) {
      var o = a[0], f = o.f, own = a[1], at = {}, t = a[3], chic = level === 'ca' || level === 'tract'; a[2].ids.forEach(function (id, k) { at[id] = k; });
      var fn = function (k, ym, price, pay) {
        var id = own.ids[k], r = t[id]; if (!r || !r.raw) return null; var c = chic ? at['17031'] : level === 'zip' ? at[own.county[k]] : k, src = level === 'zip' || chic ? f.county : f[level]; if (c == null || !src.inc[c]) return null;
        var rel = level === 'zip' ? f.zip.rel[k] : level === 'ca' ? f.ca.rel[k] : level === 'tract' ? f.ca.rel[f.tract_ca[k]] : null, st = chic ? '17' : level === 'metro' ? POST[(r.name.split(', ')[1] || '').slice(0, 2)] : level === 'zip' ? own.county[k].slice(0, 2) : id.slice(0, 2);
        return o.cost(ym, price == null ? null : price * 1000, r.inc, r.raw, o.inc(src.inc[c], ym) * (rel ? o.step(rel, ym) : 1), o.step(src.tax[c], ym), st, pay);
      };
      // Incomes around a place in a past month: nearby and the city follow their county's, adjusted for how they compared with it; the metro area its own counties'
      fn.incomes = function (k, ym) {
        var r = t[own.ids[k]], c = at[chic ? '17031' : own.county && own.county[k]], out = {}; if (!r || !own.near) return out; var near = level === 'zip' ? f.zip.near : level === 'ca' ? f.ca.near : f.tract_near, city = own.city && own.city[k], j = a[4].ids.indexOf(own.metro[k]), cc = city && at[own.cities[city][2]];
        if (r.near && c != null && near && near[k]) out.near = r.near * o.inc(f.county.inc[c], ym) * o.step(near[k], ym);
        if (r.city && cc != null && f.cities && f.cities[city]) out.city = r.city[1] * o.inc(f.county.inc[cc], ym) * o.step(f.cities[city], ym);
        if (r.metro && j >= 0 && f.metro.inc[j]) out.metro = r.metro[1] * o.inc(f.metro.inc[j], ym); return out;
      };
      fn.ids = own.ids; fn.o = o; return fn;
    });
  }
  function timed() { return S.m === 'afford' || S.m === 'yoy'; }      // measures with a month menu and a history chart
  function keyOf(r) { return S.view === 'chicago' && S.level === 'bg' ? r.id.slice(0, 11) : r.id; }      // a block group's price change is its tract's
  function rsOn() { return S.rs && !!info.resale && timed() && S.view === 'chicago' && S.level === 'ca'; }
  function nowOf(r) { return rsOn() ? r.resale || {} : r; }      // today's costs by the chosen way of pricing a home
  function yoyNow(r) { return rsOn() ? (r.again == null ? null : r.again) : r.yoy; }
  function pastReady() { return timed() && S.at != null && past && past.key === pastKey(); }
  function pastKey() { return [S.view, S.level, S.m, S.at, rsOn()].join(); }
  function range() { var ch = S.view === 'chicago' && S.level !== 'zip'; return [(ch ? 24011 : 24002) + (S.m === 'yoy' ? 12 : 0), mi(ch && info.chi ? info.chi.sales_through : info.listings)]; }
  function usYoy(u, m) { var i = m - mi(u.from), a = u.price[i], b = u.price[i - 12]; return a != null && b ? (a / b - 1) * 100 : null; }
  function loadPast() {
    if (!timed() || S.at == null) { past = null; return; } var key = pastKey(), mine = ++pastRun, lv = S.level === 'bg' ? 'tract' : S.level, ch = S.view === 'chicago' && lv !== 'zip', y = Math.floor(S.at / 12); if (past && past.key === key) return;
    var fail = function (e) { console.error(e); if (mine === pastRun) { S.at = null; $('busy').hidden = false; $('busy').textContent = 'That month did not load. Try again.'; when(); asof(); kick(); } };
    if (S.m === 'yoy') {
      Promise.all([get('afford/' + lv), get(rsOn() ? 'past/chi-resale' : ch ? 'past/chi-' + lv : 'past/' + lv + '/' + y), ch ? null : get('past/' + lv + '/' + (y - 1)), get('past/us')]).then(function (a) {
        if (mine !== pastRun || key !== pastKey()) return; var d = a[1], rows = {}, i = ch ? S.at - mi(d.from) : S.at % 12, now = ch ? null : d.price[i], was = ch ? null : a[2].price[i];
        a[0].ids.forEach(function (id, k) { var v = ch ? d.price[k][i] : now && now[k], c = ch ? d.yoy[k][i] : v != null && was && was[k] ? (v / was[k] - 1) * 100 : null; rows[id] = { yoy: c, price: v == null ? null : v * 1000 }; });
        past = { key: key, rows: rows, us: { yoy: usYoy(a[3], S.at) } }; $('busy').hidden = true; asof(); panel(); kick();
      }).catch(fail); return;
    }
    Promise.all([pastOf(lv), get(rsOn() ? 'past/chi-resale' : ch ? 'past/chi-' + lv : 'past/' + lv + '/' + y)]).then(function (a) {
      if (mine !== pastRun || key !== pastKey()) return; var fn = a[0], d = a[1], rows = {}, col = ch ? null : d.price[S.at % 12], yi = ch ? d.years.indexOf(y) : 0;
      fn.ids.forEach(function (id, k) { rows[id] = fn(k, S.at, ch ? d.price[k][S.at - mi(d.from)] : col && col[k], ch ? d.condo[k][yi] : null); if (rows[id]) rows[id].around = function () { return fn.incomes(k, S.at); }; });
      past = { key: key, rows: rows, us: fn.o.usAt(S.at), rate: fn.o.rate(S.at) }; $('busy').hidden = true; asof(); panel(); kick();
    }).catch(fail);
  }
  function when() {
    var cut = S.at != null ? [-15, -8, -2, 2, 8, 15] : [-5, -3, -1, 1, 3, 5]; if (M.yoy.cut[0] !== cut[0]) { M.yoy.cut = cut; if (S.m === 'yoy') { S.only = null; legend(); } }      // past booms and busts need a wider scale, the same for every month
    var on = timed(), w = $('whenwrap'), hw = $('howwrap'); if (hw) { hw.hidden = !(on && info.resale && S.view === 'chicago' && S.level === 'ca'); $('how').value = S.rs ? 'resale' : ''; } if (!w) { S.at = null; return; } if (!on) { w.hidden = true; return; }
    var mm = S.m; (mm === 'yoy' ? get('past/us') : factors()).then(function () {
      if (S.m !== mm) return; var R = range(), at = S.at == null ? R[1] : S.at, y = Math.floor(at / 12), h = '', i; w.hidden = false;
      for (i = Math.floor(R[1] / 12); i >= Math.floor(R[0] / 12); i--) h += '<option' + (i === y ? ' selected' : '') + '>' + i + '</option>'; $('wyear').innerHTML = h;
      for (h = '', i = 0; i < 12; i++) h += '<option value="' + i + '"' + (i === at % 12 ? ' selected' : '') + (y * 12 + i < R[0] || y * 12 + i > R[1] ? ' disabled' : '') + '>' + new Date(2000, i, 1).toLocaleDateString('en-US', { month: 'long' }) + '</option>'; $('wmonth').innerHTML = h;
      $('wback').disabled = at <= R[0]; $('wnext').disabled = S.at == null; $('wnow').hidden = S.at == null;
    }).catch(function () { w.hidden = true; if (S.at != null) { S.at = null; asof(); panel(); kick(); } });
  }
  function setAt(n) { var R = range(); S.at = n == null || n > R[1] ? null : Math.max(R[0], n); if (S.at === null) past = null; $('tip').hidden = true; when(); loadPast(); asof(); panel(); link(); kick(); }
  // The chosen measure since 2000, for the place shown or the country
  function trend(r) {
    var el = $('trend'); if (!el) return; var yo = S.m === 'yoy', mm = S.m, lv = S.level === 'bg' ? 'tract' : S.level, full = S.level, ch = S.view === 'chicago' && lv !== 'zip', rs = rsOn(), id = r && keyOf(r), file = !r ? null : rs ? 'past/chi-resale' : ch ? 'past/chi-' + lv : 'past/series/' + lv + (lv === 'zip' || lv === 'county' ? '-' + id.slice(0, 2) : '');
    Promise.all([yo ? get('past/us') : factors(), !r ? null : yo ? get('afford/' + lv) : pastOf(lv), file ? get(file) : null]).then(function (a) {
      el = $('trend'); if (!el || (r ? shown !== r : shown) || full !== S.level || mm !== S.m || rs !== rsOn()) return; var o = a[0], R = range(), us = [], me = [], n, k, d = a[2], now = !r ? null : yo ? yoyNow(r) : nowOf(r).afford, f = yo ? spct : int0;
      for (n = yo ? 24014 : 24002; n <= R[1]; n += 1) { var u = yo ? usYoy(o, n) : (o.usAt(n) || {}).afford; if (u != null) us.push([n, u]); }
      if (r) {
        k = a[1].ids.indexOf(id); var f0 = mi(d.from), step = ch ? 1 : 3, p = (ch ? d.price[k] : d.price[id]) || [];
        p.forEach(function (v, i) { var m = f0 + i * step, c = null; if (m < R[0] || m > R[1]) return; if (yo) c = ch ? d.yoy[k][i] : v != null && p[i - 4] ? (v / p[i - 4] - 1) * 100 : null; else { c = a[1](k, m, v, ch ? d.condo[k][d.years.indexOf(Math.floor(m / 12))] : null); c = c ? c.afford : null; } me.push([m, c]); });
        if (pastReady() && past.rows[id]) me = me.filter(function (p) { return p[0] !== S.at; }).concat([[S.at, past.rows[id][S.m]]]).sort(function (a, b) { return a[0] - b[0]; });
        if (now != null && me.length) { if (me[me.length - 1][0] === R[1] && S.at !== R[1]) me.pop(); if (me.length && me[me.length - 1][0] < R[1]) me.push([R[1], now]); }
      }
      var main = r ? me : us, ok = main.filter(function (p) { return p[1] != null; }); if (ok.length < 8) { el.innerHTML = ''; return; }
      var w = 340, ht = 132, all = ok.concat(r ? us : []), V1 = function (p) { return p[1]; }, pad = yo ? 32 : 26, top = yo ? Math.max(10, d3.max(all, V1) * 1.06) : Math.max(40, d3.max(all, V1) * 1.06), low = yo ? Math.min(-10, d3.min(all, V1) * 1.06) : 0, x = d3.scaleLinear([24000, R[1]], [pad, w - 6]), y = d3.scaleLinear([low, top], [ht - 18, 6]), ln = d3.line(function (p) { return x(p[0]); }, function (p) { return y(p[1]); }).defined(function (p) { return p[1] != null; }), g = '', hi = ok.reduce(function (a, b) { return b[1] > a[1] ? b : a; }), lo = ok.reduce(function (a, b) { return b[1] < a[1] ? b : a; });
      y.ticks(4).forEach(function (v) { g += '<line x1="' + pad + '" x2="' + (w - 6) + '" y1="' + y(v) + '" y2="' + y(v) + '" stroke="' + (yo && v === 0 ? C.muted : C.line) + '"/><text x="' + (pad - 5) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + (v < 0 ? '−' : '') + Math.abs(v) + '%</text>'; }); [2000, 2005, 2010, 2015, 2020, 2025].forEach(function (v) { g += '<text x="' + x(v * 12) + '" y="' + (ht - 2) + '" text-anchor="' + (v === 2000 ? 'start' : 'middle') + '">' + v + '</text>'; });
      var ends = f(lo[1]) + ' in ' + month(im(lo[0])), best = f(hi[1]) + ' in ' + month(im(hi[0])), what = yo ? 'One-year price change' : 'Share of income';
      el.innerHTML = '<h3>' + (r ? what : 'US ' + what.charAt(0).toLowerCase() + what.slice(1)) + ' since ' + (r && ch ? 'late ' : '') + (yo ? 2001 : 2000) + '</h3><p class="trendat"></p><svg class="trend" viewBox="0 0 ' + w + ' ' + ht + '" role="img" aria-label="' + what + ': lowest ' + ends + ', highest ' + best + '">' + g + (r ? '<path d="' + ln(us) + '" fill="none" stroke="' + C.muted + '" stroke-width="1.5" stroke-dasharray="3 3"/>' : '') + '<path d="' + ln(main) + '" fill="none" stroke="' + C.fg + '" stroke-width="2" stroke-linejoin="round"/><line class="at" y1="6" y2="' + (ht - 18) + '" stroke="' + C.fg + '"/><circle class="at" r="4" fill="' + C.fg + '" stroke="' + C.bg + '" stroke-width="2"/></svg><p class="note">' + (r ? 'Dashed line: the US. ' : '') + 'Lowest: ' + ends + '. Highest: ' + best + '. Click the chart to show that month on the map.</p>';
      var svg = el.querySelector('svg'), near = function (m) { return ok.reduce(function (a, b) { return Math.abs(b[0] - m) < Math.abs(a[0] - m) ? b : a; }); }, mark = function (m) { var p = near(m), u = us.filter(function (q) { return q[0] === p[0]; })[0], l = svg.querySelector('line.at'), c = svg.querySelector('circle.at'); l.setAttribute('x1', x(p[0])); l.setAttribute('x2', x(p[0])); c.setAttribute('cx', x(p[0])); c.setAttribute('cy', y(p[1])); el.querySelector('.trendat').innerHTML = month(im(p[0])) + ': <b>' + f(p[1]) + '</b>' + (r && u ? ', US ' + f(u[1]) : ''); return p; }, home = S.at == null ? R[1] : S.at, under = function (e) { var b = svg.getBoundingClientRect(); return x.invert((e.clientX - b.left) / b.width * w); };
      mark(home); svg.onpointermove = function (e) { mark(under(e)); }; svg.onpointerleave = function () { mark(home); }; svg.onclick = function (e) { setAt(near(under(e))[0]); };
    }).catch(function (e) { console.error(e); });
  }
  // Income level of each census tract (FFIEC)
  var INC = {};
  function income(st) { return get('income/' + st).then(function (t) { if (!t.done) { t.done = 1; t.ids.forEach(function (id, i) { INC[id] = t.pct[i]; }); } return t; }); }
  function table(level) {
    if (tables[level]) return tables[level];
    return tables[level] = Promise.all([get(level), get('census/' + level), level === 'zip' ? null : get('permits'), level === 'metro' ? get('geo/metro_counties') : null, level === 'county' ? get('geo/us') : null]).then(function (a) {
      info.listings = a[0].month; info.census = a[1].years; if (a[2]) info.permits = a[2].month;
      var t = rows(a[0], ALIAS), c = rows(a[1]);
      Object.keys(c).forEach(function (id) { var r = t[id] || (level === 'state' ? t[FIPS[id]] : null) || { id: id, score: null }; if (level === 'state') delete t[FIPS[id]]; ['units', 'vac', 'grow'].forEach(function (k) { r[k] = c[id][k]; }); r.id = id; t[id] = r; });
      if (a[2]) Object.keys(t).forEach(function (id) {
        var n = level === 'metro' ? (a[3][id] || []).reduce(function (s, k) { return s + (a[2].county[k] || 0); }, 0) : a[2][level][id];
        t[id].added = n == null ? null : n; t[id].build = n != null && t[id].units >= 500 ? n / t[id].units * 1000 : null;
      });
      if (a[4]) a[4].objects.county.geometries.forEach(function (g) { var r = t[g.id]; if (r && !r.names) r.names = g.properties.name + ', ' + FIPS[g.id.slice(0, 2)]; });
      Object.keys(t).forEach(function (id) { var r = t[id]; r.name = level === 'zip' ? id : level === 'county' && r.names ? r.names.replace(/, ([A-Z]{2})$/, function (x, s) { return (id === '29510' || id === '24510' || /^51[5-8]/.test(id) ? / City, /i.test(r.names) ? '' : ' city' : s === 'LA' ? ' Parish' : s === 'AK' || s === 'CT' || s === 'DC' || id === '32510' || / City$/.test(r.names.slice(0, -4)) ? '' : ' County') + ', ' + s; }) : r.names || id; r.sub = level === 'zip' ? r.names || '' : ''; });
      return afford(level, t);
    });
  }
  function tracts(st) {
    var k = 'tract' + st; if (tables[k]) return tables[k];
    return tables[k] = Promise.all([get('census/tract/' + st), table('zip'), table('county'), income(st)]).then(function (a) {
      info.census = a[0].years; var t = rows(a[0], { value: 'price' });
      Object.keys(t).forEach(function (id) {
        var r = t[id], z = a[1][r.zip], c = a[2][id.slice(0, 5)], base = z && z.score != null ? z : c && c.score != null ? c : null;
        r.base = base ? base.score : null; r.from = base ? (base === z ? 'ZIP code ' + r.zip : base.name) : null;
        r.score = base && r.units >= 50 ? (r.loc == null ? base.score : .7 * base.score + .3 * r.loc) : null;
        r.name = 'Census tract ' + (+id.slice(5) / 100); r.sub = [c ? c.name : '', r.zip ? 'ZIP ' + r.zip : ''].filter(Boolean).join(' · ');
      });
      return t;
    });
  }
  // Low-to-moderate income: tract median family income under 80% of the metropolitan division's (FFIEC)
  function lmi(id) { var p = INC[id.slice(0, 11)]; return p != null && p < 80; }
  function incomeLevel(p) { return p == null ? 'Not known' : p < 50 ? 'Low' : p < 80 ? 'Moderate' : p < 120 ? 'Middle' : 'Upper'; }
  function lmiOn() { return S.lmi; }
  var clips = {};
  function lmiClip(m) {     // the outline to color inside: every state's light one, then exact tracts once zoomed in
    var chi = S.view === 'chicago', out = new Path2D(), want = chi ? ['17031'] : world.states.filter(function (f) { return seen(f.b, m); }).map(function (f) { return f.id; });
    if (!chi && !clips.us) { clips.us = {}; shape('lmi', 'lmi', 'us').then(function (f) { f.forEach(function (s) { clips.us[s.id] = s.path; }); kick(); }); }
    want.forEach(function (st) {
      var k = (chi ? 'c' : 'u') + st;
      if ((chi || T.k >= 6) && clips[k] === undefined) {
        clips[k] = null;
        Promise.all([chi ? shape('chitract', 'chi-tract', 'chicago') : shape('tract' + st, 'tract/' + st, 'us'), income(st.slice(0, 2))]).then(function (a) { var p = new Path2D(); a[0].forEach(function (t) { if (lmi(t.id)) p.addPath(t.path); }); clips[k] = p; kick(); }).catch(function (e) { console.error(e); delete clips[k]; });
      }
      var p = (chi || T.k >= 6) && clips[k] || !chi && clips.us[st]; if (p) out.addPath(p);
    });
    return out;
  }
  function chi(level) {
    var k = 'chi' + level; if (tables[k]) return tables[k];
    return tables[k] = Promise.all([level === 'zip' ? table('zip') : get('chicago/' + level), get('chicago/areas'), get('chicago/meta'), income('17')]).then(function (a) {
      var all = Object.keys(a[1].tract_ca); info.lmiChi = { n: all.filter(lmi).length, of: all.length, years: a[3].years };
      info.chi = a[2]; info.listings = a[2].listings; if (level === 'zip') return a[0];
      var t = rows(a[0]), nm = a[1].ca_names;
      Object.keys(t).forEach(function (id) {
        var r = t[id], c = nm[r.ca] || ''; r.zip = a[1].bg_zip[id];
        if (level === 'ca') { var in_ = all.filter(function (t) { return a[1].tract_ca[t] === id; }); r.tracts = in_.length; r.lmi = in_.filter(lmi).length; r.name = r.names; r.sub = 'Community area ' + id; }
        else if (level === 'tract') { r.name = 'Census tract ' + (+id.slice(5) / 100); r.sub = c; }
        else { r.name = 'Block group ' + id.slice(11) + ', tract ' + (+id.slice(5, 11) / 100); r.sub = c + (r.zip ? ' · ZIP ' + r.zip : ''); }
      });
      return level === 'bg' ? t : afford(level, t);
    });
  }

  // ---------- canvas
  var cv = $('map'), ctx = cv.getContext('2d'), box = $('mapbox'), W = 0, H = 0, dpr = 1, T = d3.zoomIdentity, home = { k: 1, x: 0, y: 0 };
  var world = { chunks: [], detail: {}, lines: null, states: null, cities: [], labels: [], dots: null, table: null }, C = {}, frame = 0, moving = false, snap = null;
  function colors() {
    var s = getComputedStyle(document.documentElement), v = function (n) { return s.getPropertyValue('--' + n).trim(); };
    C = { d: [0, 1, 2, 3, 4, 5, 6].map(function (i) { return v('d' + i); }), s: [0, 1, 2, 3, 4, 5].map(function (i) { return v('s' + i); }), fg: v('fg'), muted: v('muted'), bg: v('bg'), land: v('land'), edge: v('edge'), edge2: v('edge2'), halo: v('halo'), pick: v('pick'), dot: v('dot'), line: v('line') };
    var mix = d3.piecewise(d3.interpolateLab, C.d); C.ten = d3.range(10).map(function (i) { return mix(i / 9); });
  }
  function bins(m) {     // the colors of a measure's steps, lowest value first
    var n = m.cut.length + 1, c = m.tight === 0 ? C.s.slice(0, n) : n === 10 ? C.ten : C.d.slice();
    return m.tight < 0 ? c.reverse() : c;
  }
  function bin(m, v) { if (v == null || !isFinite(v)) return -1; var i = 0; while (i < m.cut.length && v >= m.cut[i]) i++; return i; }
  function value(r) {
    if (!r) return null;
    if (S.back != null && S.m === 'score' && hist) { var h = hist.score[S.level === 'state' && S.view === 'us' ? FIPS[r.id] : r.id]; return h ? h[S.back] : null; }
    if (timed() && S.at != null) { var c = pastReady() && past.rows[keyOf(r)]; return c ? c[S.m] : null; }
    if (S.m === 'yoy') return yoyNow(r);
    if (rsOn()) return r.resale ? r.resale.afford : null;
    return r[S.m];
  }
  function fit(b, pad) {
    var k = Math.min(W / (b[2] - b[0]), H / (b[3] - b[1])) * (pad || .94);
    return { k: k, x: W / 2 - k * (b[0] + b[2]) / 2, y: H / 2 - k * (b[1] + b[3]) / 2 };
  }
  function mat() { return [home.k * T.k, home.x * T.k + T.x, home.y * T.k + T.y]; }
  function seen(b, m) { return b[2] * m[0] + m[1] > 0 && b[0] * m[0] + m[1] < W && b[3] * m[0] + m[2] > 0 && b[1] * m[0] + m[2] < H; }

  function paint(ch, m, table) {
    if (ch.sig !== sig()) {      // sort areas into one path per color
      ch.sig = sig(); ch.fill = {}; ch.all = new Path2D();
      ch.feats.forEach(function (f) { var i = bin(M[S.m], value(table[f.id])); (ch.fill[i] || (ch.fill[i] = new Path2D())).addPath(f.path); });
    }
    var cols = bins(M[S.m]), px = 1 / m[0];
    Object.keys(ch.fill).forEach(function (i) {
      var off = i < 0 || (S.only != null && S.only !== +i);
      ctx.globalAlpha = 1; ctx.fillStyle = off ? C.land : cols[i]; ctx.fill(ch.fill[i], 'evenodd');
      // close hairline gaps between neighbors of one color, or draw their outlines once zoomed in
      ctx.lineWidth = (ch.fine() ? .7 : .4) * px; ctx.strokeStyle = ch.fine() ? C.edge : off ? C.land : cols[i]; ctx.stroke(ch.fill[i]);
    });
  }
  function sig() { return [S.m, S.level, S.back, M[S.m].cut[0], rsOn(), timed() && S.at != null ? S.at + (pastReady() ? 'y' : 'n') : ''].join(); }
  function active() {         // which chunks to draw at this zoom, each with its table
    var m = mat(), out = [], far = S.view === 'us' && S.level === 'tract' && !close();
    if (far) return world.county.map(function (c) { return [c, world.countyTable]; });
    world.chunks.forEach(function (c) {
      if (!seen(c.b, m)) return;
      var d = close() && world.detail[S.level + c.st];
      if (d) out.push([d, d.table || world.table]); else if (S.level !== 'tract' || S.view !== 'us') out.push([c, world.table]);
      else out.push([c.stand, world.countyTable]);
    });
    return out;
  }
  function close() { return S.view === 'us' && T.k >= 4; }

  function draw() {
    frame = 0; if (!world.ready) return;
    var m = mat();
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
    if (moving && snap) {     // while dragging, move the last picture and redraw when it stops
      var r = m[0] / snap.m[0]; ctx.drawImage(snap.c, 0, 0, cv.width, cv.height, (m[1] - snap.m[1] * r) * dpr, (m[2] - snap.m[2] * r) * dpr, cv.width * r, cv.height * r);
      return;
    }
    ctx.setTransform(dpr * m[0], 0, 0, dpr * m[0], dpr * m[1], dpr * m[2]); ctx.lineJoin = 'round';
    var px = 1 / m[0];
    var only = lmiOn();
    if (only) {     // color only the low-to-moderate income tracts
      ctx.fillStyle = C.land; (world.outline || world.states).forEach(function (f) { ctx.fill(f.path, 'evenodd'); });
      ctx.save(); ctx.clip(lmiClip(m));
    }
    active().forEach(function (a) { paint(a[0], m, a[1]); });
    if (only) ctx.restore();
    if (world.states && !((S.level === 'zip' || S.level === 'tract') && T.k > 14)) { ctx.strokeStyle = C.edge2; ctx.lineWidth = (T.k > 6 ? 1.3 : .8) * px; world.states.forEach(function (f) { if (seen(f.b, m)) ctx.stroke(f.path); }); }
    if (world.outline) { ctx.strokeStyle = C.edge2; ctx.lineWidth = 1 * px; world.outline.forEach(function (f) { ctx.stroke(f.path); }); }
    if (world.lines) {
      ctx.globalAlpha = .5; ctx.strokeStyle = C.fg; ctx.lineCap = 'round';
      world.lines.streets.forEach(function (f) { var hwy = f.props.k === '1'; if (!hwy && T.k < 2.2) return; ctx.globalAlpha = hwy ? .45 : .22; ctx.lineWidth = (hwy ? 1.6 : .8) * px; ctx.stroke(f.path); });
      ctx.globalAlpha = 1; ctx.lineCap = 'butt';
    }
    if (S.pick) { var f = find(S.pick); if (f) { ctx.strokeStyle = C.bg; ctx.lineWidth = 5 * px; ctx.stroke(f.path); ctx.strokeStyle = C.pick; ctx.lineWidth = 2.5 * px; ctx.stroke(f.path); } }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (S.permits && world.dots) {
      ctx.lineWidth = 1.5;
      world.dots.forEach(function (d) { var x = d.x * m[0] + m[1], y = d.y * m[0] + m[2]; if (x < -20 || y < -20 || x > W + 20 || y > H + 20) return; ctx.beginPath(); ctx.arc(x, y, dotR(d.u), 0, 6.3); ctx.fillStyle = C.dot; ctx.globalAlpha = .78; ctx.fill(); ctx.globalAlpha = 1; ctx.strokeStyle = C.bg; ctx.stroke(); });
      if (S.dot) { ctx.beginPath(); ctx.arc(S.dot.x * m[0] + m[1], S.dot.y * m[0] + m[2], dotR(S.dot.u) + 3, 0, 6.3); ctx.lineWidth = 2.5; ctx.strokeStyle = C.pick; ctx.stroke(); }
    }
    names(m);
    snap = snap && snap.c.width === cv.width && snap.c.height === cv.height ? snap : { c: Object.assign(document.createElement('canvas'), { width: cv.width, height: cv.height }) };
    var sx = snap.c.getContext('2d'); sx.clearRect(0, 0, cv.width, cv.height); sx.drawImage(cv, 0, 0); snap.m = m;
  }
  function dotR(u) { return Math.min(18, (2 + Math.sqrt(u) * .75) * Math.min(1.5, .55 + T.k / 9)); }
  function names(m) {
    var used = [], put = function (text, x, y, size, weight) {
      ctx.font = weight + ' ' + size + 'px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'; var w = ctx.measureText(text).width / 2 + 4, h = size / 2 + 2;
      if (x - w < 2 || x + w > W - 2 || y - h < 2 || y + h > H - 2) return false;
      if (used.some(function (u) { return x - w < u[2] && x + w > u[0] && y - h < u[3] && y + h > u[1]; })) return false;
      used.push([x - w, y - h, x + w, y + h]); ctx.lineWidth = 3; ctx.strokeStyle = C.halo; ctx.fillStyle = C.fg; ctx.strokeText(text, x, y); ctx.fillText(text, x, y); return true;
    };
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.lineJoin = 'round';
    used.push([W - 56, 0, W, 130]);
    if (S.view === 'chicago') {
      world.labels.forEach(function (l) { var wide = (l.b[2] - l.b[0]) * m[0]; if (wide > l.name.length * 4.2) put(l.name, l.x * m[0] + m[1], l.y * m[0] + m[2], 11 + Math.min(2, T.k / 3), 500); });
      if (T.k > 5) world.streetNames.forEach(function (l) { put(l.name, l.x * m[0] + m[1], l.y * m[0] + m[2], 10, 400); });
      return;
    }
    if (S.level === 'state' && T.k < 2.5) return world.states.forEach(function (f) { if ((f.b[2] - f.b[0]) * m[0] > 26) put(FIPS[f.id], f.cx * m[0] + m[1], f.cy * m[0] + m[2], 12, 500); });
    var least = T.k < 1.6 ? 330e3 : 9e5 / Math.pow(T.k, 1.45), n = 0;
    for (var i = 0; i < world.cities.length && n < 46; i++) { var c = world.cities[i]; if (c[4] < least) break; var x = c[2] * m[0] + m[1], y = -c[3] * m[0] + m[2]; if (x < 0 || y < 0 || x > W || y > H) continue;
      // The name goes beside the city, clear of its data: over the water on the coasts, otherwise to the right
      ctx.font = '500 12px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
      var far = 15 * Math.sqrt(c[4]) * m[0], off = Math.max(6, far + 4) + ctx.measureText(c[0]).width / 2, west = WEST[c[0] + c[1]] ? -1 : 1;
      if (far >= 12 && c[4] < 250e3) { if (put(c[0], x, y, 12, 500)) n++; continue; }     // a smaller town fills its own outline once zoomed in
      var ty = far < 12 && c[0] === 'Chicago' ? y - 12 : y;     // up into Lake Michigan
      if (!put(c[0], x + west * off, ty, 12, 500) && !put(c[0], x - west * off, y, 12, 500)) continue;
      n++; if (far < 12) { ctx.beginPath(); ctx.arc(x, y, 2, 0, 6.3); ctx.fillStyle = C.fg; ctx.fill(); ctx.lineWidth = 1; ctx.strokeStyle = C.halo; ctx.stroke(); }
    }
  }
  var WEST = { 'Los AngelesCA': 1, 'San DiegoCA': 1, 'San FranciscoCA': 1, 'Long BeachCA': 1, 'SeattleWA': 1, 'TampaFL': 1, 'St. PetersburgFL': 1 };
  function kick() { if (!frame) frame = requestAnimationFrame(draw); }
  function find(id) { var out = null; active().some(function (a) { return a[0].feats.some(function (f) { if (f.id === id) { out = f; return true; } }); }); return out; }
  function hit(px, py) {
    var m = mat(), x = (px - m[1]) / m[0], y = (py - m[2]) / m[0], out = null;
    if (S.permits && world.dots) {     // where dots overlap, the one whose center is closest
      var best = null, far = 1; world.dots.forEach(function (d) { var q = Math.hypot(d.x * m[0] + m[1] - px, d.y * m[0] + m[2] - py) / (dotR(d.u) + 2); if (q <= far) { far = q; best = d; } });
      if (best) return { dot: best };
    }
    ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
    active().some(function (a) { return a[0].feats.some(function (f) { if (x < f.b[0] || x > f.b[2] || y < f.b[1] || y > f.b[3] || !ctx.isPointInPath(f.path, x, y, 'evenodd')) return false; out = { f: f, r: a[1][f.id] }; return true; }); });
    ctx.restore(); return out;
  }

  // ---------- loading a view
  var run = 0, hist = null;
  function chunkOf(key, feats, st) { var c = chunk(key, feats); c.st = st; c.fine = function () { return S.view === 'chicago' || (S.level === 'state' ? false : S.level === 'metro' ? T.k > 1.2 : S.level === 'county' ? T.k > 1.5 : S.level === 'zip' ? T.k > 6 : T.k > 7); }; return c; }
  function byState(feats, st) { var g = {}; feats.forEach(function (f) { var s = st(f); (g[s] || (g[s] = [])).push(f); }); return Object.keys(g).map(function (s) { return chunkOf(s, g[s], s); }); }
  function load(keep) {
    var mine = ++run, v = S.view, l = S.level; $('busy').hidden = false; $('busy').textContent = 'Loading ' + V[v].levels[l].name.toLowerCase();
    var jobs = v === 'us'
      ? [shape('state', 'us', v, 'state'), get('geo/cities'), l === 'state' ? shape('state', 'us', v, 'state') : l === 'metro' ? shape('metro', 'metro', v) : l === 'zip' ? shape('zip', 'zip', v) : shape('county', 'us', v, 'county'), l === 'tract' ? table('county') : table(l), get('us'), get('income/us')]
      : [shape('ca', 'chi-ca', v), get('geo/chi-lines'), shape('chi' + l, 'chi-' + l, v), chi(l), get('us'), get('chicago/permits'), get('chicago/areas')];
    return Promise.all(jobs).then(function (a) {
      if (mine !== run) return;
      var w = { detail: v === 'us' ? world.detail : {}, table: a[3], usa: rows(a[4], ALIAS)['United States'], labels: [], cities: [] };
      if (v === 'us') {
        info.lmiUS = a[5];
        w.states = a[0].map(function (f) { if (f.cx == null) { f.cx = (f.b[0] + f.b[2]) / 2; f.cy = (f.b[1] + f.b[3]) / 2; var n = NUDGE[FIPS[f.id]]; if (n) { f.cx += n[0] * 1e3; f.cy += n[1] * 1e3; } } return f; });
        w.cities = a[1]; w.chunks = l === 'metro' ? [chunkOf('m', a[2], '')] : byState(a[2], function (f) { return l === 'zip' ? f.props.st : f.id.slice(0, 2); });
        if (l === 'metro') w.under = a[0];
        if (l === 'tract') { w.county = w.chunks; w.countyTable = a[3]; w.chunks = w.chunks.map(function (c) { var o = Object.create(c); o.stand = c; return o; }); }
      } else {
        w.outline = a[0]; w.chunks = [chunkOf('c', a[2], '')]; var nm = a[6].ca_names;
        w.labels = a[0].map(function (f) { return { name: nm[f.id], b: f.b, x: (f.b[0] + f.b[2]) / 2, y: (f.b[1] + f.b[3]) / 2 }; }).filter(function (l) { return l.name !== "O'Hare" || 1; }).sort(function (p, q) { return (q.b[2] - q.b[0]) - (p.b[2] - p.b[0]); });
        w.lines = { streets: shp.st || (shp.st = shapes(a[1], v, 'streets')) };
        w.streetNames = streetNames(a[1], v);
        w.dots = a[5].rows.map(function (r, i) { return { i: i, x: r[0], y: -(r[1] - ORIGIN.chicago[1]), u: r[2], day: r[3], est: r[4], at: r[5] }; }).sort(function (p, q) { return q.u - p.u; });
      }
      w.ready = true; world = w; $('busy').hidden = true;
      var all = (v === 'us' ? w.states : a[0]).reduce(function (b, f) { return [Math.min(b[0], f.b[0]), Math.min(b[1], f.b[1]), Math.max(b[2], f.b[2]), Math.max(b[3], f.b[3])]; }, [1 / 0, 1 / 0, -1 / 0, -1 / 0]);
      world.b = all; size(); if (!keep) setT(d3.zoomIdentity);
      details(); ui();
    }).catch(function (e) { console.error(e); if (mine === run) { $('busy').hidden = false; $('busy').textContent = 'The map data did not load. Reload the page to try again.'; } });
  }
  var NUDGE = { LA: [-60, 0], FL: [130, 0], MI: [100, 120], CA: [-60, 0], ID: [0, 130], KY: [60, 0], WV: [-40, 20], VA: [60, 20], MD: [20, -30], AK: [60, -60], HI: [40, 0], MA: [-10, -5], NY: [30, 0] };
  function streetNames(topo, v) {
    if (shp.sn) return shp.sn; var out = [], step = 3200;
    shapes(topo, v, 'streets').forEach(function (f) {
      if (f.props.k !== '2' || /OB|IB|EXT|LINE/.test(f.props.name)) return;
      var n = f.props.name.toLowerCase().replace(/\b[a-z]/g, function (c) { return c.toUpperCase(); }).replace(/(\d)(St|Nd|Rd|Th)\b/, function (x, a, b) { return a + b.toLowerCase(); }), b = f.b, wide = b[2] - b[0] > b[3] - b[1];
      for (var d = step / 2, len = wide ? b[2] - b[0] : b[3] - b[1]; d < len; d += step) out.push({ name: n, x: wide ? b[0] + d : (b[0] + b[2]) / 2, y: wide ? (b[1] + b[3]) / 2 : b[1] + d });
    });
    return shp.sn = out.filter(function (l) { return true; });
  }
  function details() {       // finer shapes for the states in view once zoomed in
    if (S.view !== 'us' || (S.level !== 'zip' && S.level !== 'tract')) return hint();
    if (close()) {
      var m = mat(), l = S.level, w = world;
      w.chunks.forEach(function (c) {
        var k = l + c.st; if (!seen(c.b, m) || w.detail[k] || !FIPS[c.st]) return;
        w.detail[k] = null;
        Promise.all([shape(k, l + '/' + c.st, 'us'), l === 'tract' ? tracts(c.st) : null]).then(function (a) { var d = chunkOf(k, a[0], c.st); d.table = a[1]; w.detail[k] = d; world.detail[k] = d; kick(); hint(); if (S.pick && !shown) panel(); }).catch(function (e) { console.error(e); delete w.detail[k]; });
      });
    }
    hint();
  }
  function hint() {
    var h = $('hint'), t = '';
    if (S.view === 'us' && S.level === 'tract' && !close()) t = 'Showing counties. Zoom in to see census tracts.';
    h.hidden = !t; h.textContent = t;
  }

  // ---------- zoom
  var zoom = d3.zoom().scaleExtent([1, 260]).clickDistance(5)
    .on('start', function (e) { if (e.sourceEvent) $('tip').hidden = true; })
    .on('zoom', function (e) { T = e.transform; moving = !!snap; kick(); })
    .on('end', function () { moving = false; details(); kick(); });
  var sel = d3.select(cv).call(zoom).on('dblclick.zoom', null);
  var calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  function setT(t, smooth) { if (smooth && !calm) sel.transition().duration(550).call(zoom.transform, t); else sel.call(zoom.transform, t); }
  function fly(b, pad, max) { var f = fit(b, pad || .6), k = Math.min(f.k / home.k, max || V[S.view].max * .7); k = Math.max(1, k); var cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2; setT(d3.zoomIdentity.translate(W / 2 - k * (home.k * cx + home.x), H / 2 - k * (home.k * cy + home.y)).scale(k), true); }
  function size() {
    box.classList.toggle('tall', S.view === 'chicago');
    var r = box.getBoundingClientRect(); W = r.width - 2; H = r.height - 2; dpr = Math.min(2, window.devicePixelRatio || 1); cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); snap = null;
    if (world.b) { home = fit(world.b); zoom.scaleExtent([1, V[S.view].max]).extent([[0, 0], [W, H]]).translateExtent([[-W * .25, -H * .25], [W * 1.25, H * 1.25]]); }
    kick();
  }
  $('zin').onclick = function () { sel.transition().duration(calm ? 0 : 250).call(zoom.scaleBy, 2); };
  $('zout').onclick = function () { sel.transition().duration(calm ? 0 : 250).call(zoom.scaleBy, .5); };
  $('zfit').onclick = function () { S.st = ''; setT(d3.zoomIdentity, true); panel(); };

  // ---------- hover and click
  function where(e) { var r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  function incomeText(id) { var p = INC[id.slice(0, 11)]; return p == null ? 'Income level not known' : incomeLevel(p) + ' income tract, ' + Math.floor(p) + '% of area median'; }
  function dotText(d) { return '<b>' + esc(d.at) + '</b>' + int(d.u) + (d.u === 1 ? ' new home' : ' new homes') + (d.est ? ' (from the permit text)' : '') + '<br><span>Permitted ' + day(d.day) + '. Click for details.</span>'; }
  function tip(e) {
    if (e.pointerType === 'touch' || e.buttons || moving) return; var p = where(e), h = hit(p[0], p[1]), t = $('tip'); cv.style.cursor = h ? 'pointer' : '';
    if (!h || (!h.dot && !h.r)) { t.hidden = true; return; } showTip(h, p);
  }
  function showTip(h, p) {
    var t = $('tip'); if (h.dot) t.innerHTML = dotText(h.dot);
    else { var v = value(h.r), m = M[S.m]; t.innerHTML = '<b>' + esc(h.r.name) + '</b>' + (h.r.sub ? '<span>' + esc(h.r.sub) + '</span><br>' : '') + (v == null ? '<span>Not enough data</span>' : S.m === 'score' ? int(v) + ' · ' + verdict(v) : m.f(v) + ' <span>' + esc(m.tip || m.name.toLowerCase()) + '</span>') + (lmiOn() && h.r.id.length > 10 ? '<br><span>' + incomeText(h.r.id) + '</span>' : ''); }
    t.hidden = false; var w = t.offsetWidth, hh = t.offsetHeight; t.style.left = Math.max(6, Math.min(W - w - 6, p[0] + 14)) + 'px'; t.style.top = (p[1] + hh + 24 > H ? p[1] - hh - 12 : p[1] + 16) + 'px';
  }
  cv.addEventListener('pointermove', tip); cv.addEventListener('pointerleave', function () { $('tip').hidden = true; });
  sel.on('click', function (e) { if (e.defaultPrevented) return; var p = where(e), h = hit(p[0], p[1]); $('tip').hidden = true; S.dot = h && h.dot || null; if (S.dot) { S.pick = null; panel(); link(); kick(); if (innerWidth < 900) $('panel').scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' }); return; } S.pick = h && h.r ? h.f.id : null; panel(); link(); kick(); });

  // ---------- controls
  function seg(id, list, on, fn) { var el = $(id); el.innerHTML = ''; list.forEach(function (x) { var b = document.createElement('button'); b.type = 'button'; b.textContent = x[1]; b.setAttribute('aria-pressed', String(x[0] === on)); b.onclick = function () { fn(x[0]); }; el.appendChild(b); }); }
  function ui() {
    var v = V[S.view], l = v.levels[S.level], narrow = innerWidth < 560, SHORT = { zip: 'ZIPs', tract: 'Tracts', ca: 'Areas' };
    seg('views', [['us', 'United States'], ['chicago', 'Chicago']], S.view, function (x) { if (x !== S.view) go({ view: x, level: V[x].first }); });
    seg('levels', Object.keys(v.levels).map(function (k) { return [k, narrow && SHORT[k] || v.levels[k].name]; }), S.level, function (x) { go({ level: x }, true); });
    seg('measures', l.has.map(function (k) { return [k, M[k].name]; }), S.m, function (x) { S.m = x; S.only = null; S.back = null; ui(); link(); });
    var on = $('measures').querySelector('[aria-pressed="true"]'); if (on) { var c = $('measures'); if (on.offsetLeft < c.scrollLeft || on.offsetLeft + on.offsetWidth > c.scrollLeft + c.clientWidth) c.scrollLeft = on.offsetLeft - c.offsetLeft - 20; }
    if (S.at != null) { var R = range(); S.at = S.at > R[1] ? null : Math.max(R[0], S.at); } when(); loadPast(); legend(); timeline(); $('permitwrap').hidden = S.view !== 'chicago'; $('lmi').checked = lmiOn(); asof(); panel(); hint(); kick();
  }
  function legend() {
    var m = M[S.m], c = bins(m), n = c.length, L = $('legend'), t = function (v) { return m.money ? (v >= 1e6 ? '$' + v / 1e6 + 'M' : v >= 1e4 ? '$' + v / 1e3 + 'K' : '$' + int(v)) : (v < 0 ? '−' : '') + Math.abs(v); }, u = m.u || '';
    var steps = c.map(function (col, i) { return { i: i, col: col, lab: m.tick ? m.tick[i] : i === 0 ? 'under ' + t(m.cut[0]) + u : i === n - 1 ? t(m.cut[n - 2]) + u + '+' : t(m.cut[i - 1]) + ' to ' + t(m.cut[i]) }; });
    if (m.tight < 0) steps.reverse();
    L.innerHTML = '<div class="ends"><b>' + m.ends[0] + '</b><span>' + m.ends[1] + '</span><b>' + m.ends[2] + '</b></div><div class="steps"></div>';
    steps.forEach(function (s) {
      var b = document.createElement('button'); b.type = 'button'; b.innerHTML = '<i style="background:' + s.col + '"></i>' + s.lab; b.title = 'Show only ' + s.lab; b.setAttribute('aria-pressed', String(S.only === s.i)); if (S.only != null && S.only !== s.i) b.className = 'off';
      b.onclick = function () { S.only = S.only === s.i ? null : s.i; legend(); kick(); }; L.lastChild.appendChild(b);
    });
  }
  function canLook() { return S.view === 'us' && S.m === 'score' && ['state', 'metro', 'county'].indexOf(S.level) >= 0; }
  function timeline() {
    $('timewrap').hidden = !canLook(); if (!canLook()) { hist = null; S.back = null; return; }
    var l = S.level; if (hist && hist.level === l) return label();
    hist = null; S.back = null; $('timelab').textContent = 'Look back';
    get('hist/' + l).then(function (h) { if (S.level !== l || S.view !== 'us') return; hist = { level: l, months: h.months, score: h.score }; var t = $('time'); t.max = h.months.length - 1; t.value = t.max; label(); });
    function label() { if (hist) $('timelab').textContent = month(hist.months[S.back == null ? hist.months.length - 1 : S.back]); }
  }
  $('time').oninput = function () { if (!hist) return; S.back = +this.value === hist.months.length - 1 ? null : +this.value; $('timelab').textContent = month(hist.months[+this.value]); asof(); kick(); if (!S.pick) panel(); };
  $('permits').onchange = function () { S.permits = this.checked; $('tip').hidden = true; if (S.dot) { S.dot = null; panel(); } asof(); kick(); };
  if ($('howwrap')) $('how').onchange = function () { S.rs = !!this.value; past = null; $('tip').hidden = true; when(); loadPast(); asof(); panel(); link(); kick(); };
  if ($('whenwrap')) {
    $('wyear').onchange = function () { var R = range(); setAt(Math.max(R[0], Math.min(R[1], +this.value * 12 + (S.at == null ? R[1] : S.at) % 12))); }; $('wmonth').onchange = function () { setAt(+$('wyear').value * 12 + +this.value); };
    $('wback').onclick = function () { setAt((S.at == null ? range()[1] : S.at) - 1); }; $('wnext').onclick = function () { setAt(S.at + 1); }; $('wnow').onclick = function () { setAt(null); };
  }
  $('lmi').onchange = function () { S.lmi = this.checked; $('tip').hidden = true; asof(); if (!S.pick) panel(); link(); kick(); };
  function asof() {
    var m = M[S.m], ch = S.view === 'chicago' && S.level !== 'zip', t = ((ch && LONGCHI[S.m]) || m.long || 'Supply vs. demand score') + (ch && S.level === 'bg' && S.m === 'yoy' ? ' (whole census tract)' : ''), d = info.chi || {}, lm = S.view === 'us' ? info.lmiUS : info.lmiChi, when;
    if (ch && (S.m === 'yoy' || S.m === 'price' || S.m === 'pace')) when = 'sales recorded through ' + month(d.sales_through);
    else if (ch && S.m === 'build') when = 'permits through ' + day(d.permits_through);
    else if (S.m === 'vac' || S.m === 'grow' || (S.level === 'tract' && S.view === 'us' && (S.m === 'price' || S.m === 'rent')) || (ch && S.m === 'rent')) when = 'Census survey, ' + (info.census || '2020 to 2024');
    else if (S.m === 'build') when = '12 months through ' + month(info.permits || info.listings);
    else when = 'three months through ' + month(info.listings);
    if (S.m === 'yoy' || S.m === 'price' || S.m === 'rent' || S.m === 'rent_yoy') when = when.replace('three months through ', '');
    if (S.m === 'afford') when = '20% down, a ' + (info.rate ? info.rate.mtg30.toFixed(2) + '% 30-year mortgage (Freddie Mac, ' + day(info.rate.date) + ')' : '30-year mortgage') + ', plus the county’s typical property tax and home insurance, and average HOA fees. Home prices are ' + (rsOn() ? 'what the neighborhood’s typical home would sell for, from resales of the same homes through ' + month(d.sales_through) : ch ? 'recorded sales through ' + month(d.sales_through) : 'Zillow values for ' + month(info.listings)) + '; incomes, taxes and HOA fees are Census figures brought up to ' + info.moved + ', and insurance to ' + month(info.ins);
    if (S.m === 'afford' && S.at != null) when = month(im(S.at)) + '. 20% down, at the month’s average 30-year rate' + (past && past.rate ? ' of ' + past.rate.toFixed(2) + '%' : '') + '. Home prices are ' + (rsOn() ? 'what the neighborhood’s typical home would have sold for, from resales of the same homes' : ch ? 'the median of recorded sales in the 12 months ending then' : 'Zillow values for the month') + '. Incomes, taxes, insurance and HOA fees are estimates for the time';
    if (S.m === 'yoy' && rsOn()) { t = 'Price of the same homes, change from a year ago'; when = 'resales in the three months ending ' + month(S.at == null ? d.sales_through : im(S.at)) + ' against the same months a year before'; }
    else if (S.m === 'yoy' && S.at != null) when = ch ? 'sales in the 12 months ending ' + month(im(S.at)) + ' against the 12 before' : 'Zillow values for ' + month(im(S.at));
    if (S.back != null && hist) when = 'three months through ' + month(hist.months[S.back]);
    $('asof').textContent = t + ': ' + when + '.' + (S.permits && d.permits_through ? ' New buildings: permits from ' + day(d.since) + ' to ' + day(d.permits_through) + ', bigger dots mean more homes. Click one for its owner, builder and details.' : '') + (lmiOn() && lm ? ' Showing the ' + int(lm.n) + ' of ' + int(lm.of) + ' census tracts where median family income is under 80% of the metro area’s' + (S.view === 'us' ? ', or of the rural part of their state’s' : '') + '. That is the definition bank regulators use (FFIEC, ' + lm.years + ' Census survey).' : '') + (lmiOn() ? ' Other tracts, and areas with too little data, are left blank.' : ' Areas left blank have too little data.') + ' Click a color to see only those areas.';
  }

  // ---------- side panel
  var shown = null;
  function rowOf(id) { var r = null; active().some(function (a) { return r = a[1][id]; }); return r || (world.table && world.table[id]); }
  function panel() {
    var r = S.pick && (S.view === 'us' && S.level === 'tract' ? (S.pick.length === 5 ? world.countyTable[S.pick] : (world.detail['tract' + S.pick.slice(0, 2)] || { table: {} }).table[S.pick]) : rowOf(S.pick)); shown = r || null;
    if (r) S.dot = null;
    if (S.dot && S.permits && S.view === 'chicago') permit(S.dot); else if (r) place(r); else overview();
  }
  function meter(p) { return p == null ? '' : '<span class="meter"><i style="left:' + Math.max(6, Math.min(94, p)) + '%;background:' + bins(M.score)[bin(M.score, p)] + '"></i></span>'; }
  function facts(list) { return '<table class="facts' + (list.some(function (x) { return x[2] != null; }) ? '' : ' plain') + '">' + list.filter(function (x) { return x[1] != null; }).map(function (x) { return '<tr><td>' + x[0] + '</td><td>' + x[1] + '</td><td>' + (x[2] == null ? '' : meter(x[2])) + '</td></tr>'; }).join('') + '</table>'; }
  function fv(k, r) { return r[k] == null ? null : M[k].f(r[k]); }
  function scoreHead(s) { return s == null ? '<p class="say">Not enough homes for sale here to score.</p>' : '<div class="scorerow"><span class="big">' + int(s) + '</span><span class="verdict">' + verdict(s) + '</span></div><div class="scale" aria-hidden="true">' + bins(M.score).map(function (c) { return '<i style="background:' + c + '"></i>'; }).join('') + '<u style="left:' + s + '%"></u></div>'; }
  function say(r) {
    if (r.score == null) return ''; var s = r.score, t = s >= 60 ? 'Homes are scarce relative to buyers.' : s < 40 ? 'Buyers are scarce relative to homes.' : 'Buyers and homes are roughly in line.', x = [];
    if (r.mos != null) x.push('about ' + r.mos.toFixed(1) + ' months of supply'); if (r.dom != null) x.push('a typical ' + int(r.dom) + ' days on the market');
    if (x.length) t += ' It has ' + x.join(' and ') + '.';
    if (r.build != null && r.units >= 2000) { if (s >= 60 && r.build < 4) t += ' Little is being built to ease that: ' + r.build.toFixed(1) + ' new homes permitted per 1,000 in the last year.'; else if (s >= 60 && r.build >= 10) t += ' Builders are responding, with ' + r.build.toFixed(1) + ' new homes permitted per 1,000 in the last year.'; else if (s < 40 && r.build >= 10) t += ' More are coming: ' + r.build.toFixed(1) + ' new homes permitted per 1,000 in the last year.'; }
    return '<p class="say">' + t + '</p>';
  }
  // ---------- one permitted building
  function permit(d) {
    var P = $('panel'), head = '<div class="phead"><div><h2>' + esc(d.at) + '</h2><p class="where">New building permitted ' + day(d.day) + '</p></div><button type="button" class="close" id="x">Close</button></div>';
    var show = function (h) { P.innerHTML = head + h; $('x').onclick = function () { S.dot = null; panel(); kick(); }; };
    show('<p class="note">Loading the permit</p>');
    get('chicago/permit_info').then(function (t) {
      if (S.dot !== d) return; var r = t.rows[d.i]; if (!r) return show(facts([['Homes planned', int(d.u)]]) + '<p class="note">The city’s full record for this permit isn’t available.</p>');
      var list = function (a) { return a.length ? a.map(esc).join('<br>') : 'Not listed'; }, wait = r[5] ? Math.round((new Date(d.day) - new Date(r[5])) / 864e5) : null;
      show('<div class="permit">' + facts([['Homes planned', int(d.u) + (d.est ? ' (read from the description)' : '')], [r[1].length > 1 ? 'Owners' : 'Owner', list(r[1])], ['Builder (general contractor)', list(r[2])], ['Architect', list(r[3])],
        ['Construction cost, as reported', r[4] == null ? 'Not listed' : '$' + int(r[4])], ['Applied', r[5] ? day(r[5]) : null], ['Time to get the permit', wait > 0 ? int(wait) + (wait === 1 ? ' day' : ' days') : null], ['Status', r[6] ? esc(r[6]) : null], ['Ward', r[7] ? esc(r[7]) : null], ['Permit number', esc(r[0])]]) +
        '<h3>The city’s description</h3><p class="say">' + esc(r[9]) + '</p>' +
        (r[8].length ? '<h3>Property record</h3><p class="say">' + r[8].map(function (p) { var q = (p + '0000').slice(0, 14); return '<a href="https://www.cookcountyassessoril.gov/pin/' + q + '" target="_blank" rel="noopener">Cook County Assessor, parcel ' + q.replace(/^(..)(..)(...)(...)(....)$/, '$1-$2-$3-$4-$5') + '</a>'; }).join('<br>') + '</p>' : '') +
        '<p class="note">From the <a href="https://data.cityofchicago.org/Buildings/Building-Permits/ydr8-5enu" target="_blank" rel="noopener">City of Chicago’s building permits</a>, as filed. Names and costs come from the application and can change. Private people building a home to live in aren’t named.</p></div>');
    }).catch(function () { if (S.dot === d) show('<p class="note">The permit details did not load. Try again.</p>'); });
  }
  function tractIncome(id) { var p = INC[id.slice(0, 11)]; return '<h3>Income level (FFIEC)</h3>' + facts([['Census tract income level', incomeLevel(p)], ['Median family income vs. its area', p == null ? null : Math.floor(p) + '%']]); }
  // The same cost against local, nearby and metro incomes; the map's colors use the local one
  function shares(r, then) {      // then: a past month's costs, else today's
    var one = V[S.view].levels[S.level].one || 'area', all = then ? then.all : r.all, inc = then ? then.around() : { near: r.near, city: r.city && r.city[1], metro: r.metro && r.metro[1] }, gone = [], out = [];
    var row = function (has, what, v) { if (!has) return; if (!v) { gone.push(what); return; } out.push([(what === one ? '<b>In this ' + one + '</b>' : esc(what)) + ' <span class="inc">$' + int(Math.round(v / 100) * 100) + '</span>', int0(all * 1200 / v)]); };
    row(true, one, then ? then.inc : r.inc); row(r.near, 'Within ' + r.miles + (r.miles === 1 ? ' mile' : ' miles'), inc.near); row(r.city, r.city && r.city[0], inc.city); row(r.metro, r.metro && r.metro[0].replace(/^([^-,]+).*$/, '$1') + ' metro area', inc.metro);
    return '<h3>Share of median household income' + (then ? ', ' + month(im(S.at)) : '') + '</h3>' + facts(out) + (gone.length ? '<p class="note">No past income to compare for: ' + esc(gone.join(', ')) + '.</p>' : '') + (r.near ? '<p class="note">The same home’s cost against each income' + (then ? ', all estimated for the time' : '') + '. The map’s colors use this ' + one + '’s own. The nearby circle ' + (r.miles < 30 ? 'widens until it holds about 500,000 people.' : 'stops at 30 miles.') + '</p>' : '');
  }
  // One past month's costs for a place
  function costsThen(r) {
    var c = pastReady() && past.rows[r.id], d = function (v) { return '$' + int(v); }, m = month(im(S.at)); if (!c) return '<p class="note">' + (pastReady() ? 'Not enough data here to work out the all-in cost in ' + m + '.' : 'Loading ' + m + '.') + '</p>';
    return '<h3>All-in cost of a typical home, ' + m + '</h3>' + facts([['Typical home price', d(Math.round(c.price / 1000) * 1000)], ['Mortgage payment at ' + past.rate.toFixed(2) + '%, 20% down', d(c.loan)], ['Property tax', d(c.tax)], ['Home insurance', d(c.ins)], ['HOA and condo fees, average', d(c.hoa)], ['<b>All-in monthly cost</b>', '<b>' + d(c.all) + '</b>'], ['Median household income', d(Math.round(c.inc / 100) * 100)], ['<b>Share of income then</b>', '<b>' + int0(c.afford) + '</b>'], ['Share of income now', nowOf(r).afford == null ? null : int0(nowOf(r).afford)], ['US share of income then', past.us ? int0(past.us.afford) : null]]) + '<p class="note">In dollars of the time. Income, tax, insurance and fees are estimates.</p>' + shares(r, c);
  }
  function changeThen(r) {
    var c = pastReady() && past.rows[keyOf(r)], m = month(im(S.at)), now = yoyNow(r); if (!c) return '<p class="note">' + (pastReady() ? 'Not enough data here for ' : 'Loading ') + m + '.</p>';
    return '<h3>Price change, year to ' + m + '</h3>' + facts([['Here' + (S.level === 'bg' ? ' (whole tract)' : ''), c.yoy == null ? 'Too few sales' : '<b>' + spct(c.yoy) + '</b>'], ['US', past.us.yoy == null ? null : spct(past.us.yoy)], ['Here, latest year', now == null ? null : spct(now)], [rsOn() ? 'Typical home price then' : S.view === 'chicago' && S.level !== 'zip' ? 'Median price then' : 'Typical home value then', c.price == null ? null : '$' + int(Math.round(c.price / 1000)) + 'K']]);
  }
  function twoChanges(r) {
    if (S.m !== 'yoy' || S.view !== 'chicago' || S.level !== 'ca' || !info.resale) return '';
    return '<h3>Two ways to measure the latest year</h3>' + facts([['Median sale', r.yoy == null ? null : spct(r.yoy)], ['Resales of the same homes', r.again == null ? null : spct(r.again)]]) + '<p class="note">' + (r.again == null ? 'Too few homes here have sold twice to follow their prices.' : 'The resale figure could be off by about ' + Math.max(1, Math.round(r.err)) + ' points either way.') + ' The median can move just because different homes sold.</p>';
  }
  // Both ways of pricing a typical home, side by side
  function ways(r) {
    if (!r.resale || S.m !== 'afford' || S.level !== 'ca') return ''; var two = function (x) { return x.afford == null ? null : int0(x.afford) + ' at $' + int(Math.round(x.price / 1000)) + 'K'; };
    return '<h3>Two ways to price a typical home</h3>' + facts([['Share of income now, median sale', two(r)], ['Share of income now, resales of the same homes', two(r.resale)], ['Price of the same homes since 2000', r.since == null ? null : spct0(r.since)]]) + '<p class="note">' + (r.since == null ? 'Too few homes here have sold twice to follow their prices.' : 'The second follows ' + int(r.pairs) + ' resales of the same homes since 2000, so a change in which homes sell doesn’t move it.') + '</p>';
  }
  function costs(r) {
    if (rsOn()) r = Object.assign({}, r, { all: null, afford: null }, r.resale);
    if (r.all == null) return S.m === 'afford' ? '<p class="note">Not enough data here to work out the all-in cost.</p>' : ''; var d = function (v) { return '$' + int(v); };
    return '<h3>All-in cost of a typical home</h3>' + facts([['Typical home price', d(Math.round(r.price / 1000) * 1000)], ['Mortgage payment, 20% down', d(r.loan)], ['Property tax', d(r.tax)], ['Home insurance', d(r.ins)], ['HOA and condo fees, average', d(r.hoa)], ['<b>All-in monthly cost</b>', '<b>' + d(r.all) + '</b>'], ['Income needed to keep it to 30%', d(Math.round(r.all * 40 / 100) * 100)]]) + '<p class="note">' + (r.pays < .5 ? (S.view === 'chicago' && S.level !== 'zip' ? 'Almost none of the homes sold here are condos, so no fee is counted.' : 'Almost no homes here pay an HOA or condo fee.') : (S.view === 'chicago' && S.level !== 'zip' ? 'About ' + int0(r.pays) + (rsOn() ? ' of the homes followed here are condos' : ' of homes sold here are condos') + ', where the typical fee is ' : 'About ' + int0(r.pays) + ' of homes here pay an HOA or condo fee, typically ') + d(r.fee) + ' a month.' + (r.pays < 99.5 ? ' The cost above averages that over all homes, so one with a fee costs more and one without costs less.' : '')) + '</p>' + shares(r);
  }
  function place(r) {
    var P = $('panel'), small = r.loc !== undefined && r.base !== undefined, c = S.view === 'chicago' && S.level !== 'zip', h = '<div class="phead"><div><h2>' + esc(r.name) + '</h2>' + (r.sub ? '<p class="where">' + esc(r.sub) + '</p>' : '') + '</div><button type="button" class="close" id="x">Close</button></div>', yo = S.m === 'yoy' && !small, then = timed() && !small && S.at != null, today = scoreHead(r.score) + say(r); h += then ? (yo ? changeThen(r) : costsThen(r)) + '<div id="trend"></div><h3>Supply and demand today</h3>' + today : today;
    if (yo) h += (then ? '' : '<div id="trend"></div>') + twoChanges(r);
    var cost = costs(r), first = S.m === 'afford'; if (then && first) cost = ''; if (first) h += cost + (then ? '' : '<div id="trend"></div>') + ways(r);
    var key = '<p class="keyline">fewer buyers · fewer homes</p>';
    if (small) {
      h += '<h3>What makes up the score</h3>' + facts([[r.from + ' score (70%)', r.base == null ? null : int(r.base), r.base], ['This tract’s Census signal (30%)', r.loc == null ? null : int(r.loc), r.loc]]) + '<h3>In this tract</h3>' + facts([['Vacant, for sale or rent', fv('vac', r)], ['Median home value', fv('price', r)], ['Value change over five years', r.value5 == null ? null : spct0(r.value5)], ['Median rent', fv('rent', r)], ['Rent change over five years', r.rent5 == null ? null : spct0(r.rent5)], ['Homes', r.units == null ? null : int(r.units)], ['Homes added in five years', fv('grow', r)]]) + '<p class="note">Census figures cover ' + info.census + '. Small-area estimates can be off by a wide margin.</p>';
    } else if (c) {
      h += '<h3>What makes up the score</h3>' + facts([['ZIP code score (60%)', r.zipscore == null ? null : int(r.zipscore), r.zipscore], ['Local signal (40%)', r.local == null ? null : int(r.local), r.local]]);
      h += '<h3>Recorded sales, last 12 months</h3>' + facts([['Homes sold', r.sold == null ? null : int(r.sold)], ['Median price', fv('price', r)], [S.level === 'bg' ? 'Price change, past year (tract)' : 'Price change from a year ago', fv('yoy', r)], ['Sold per 100 homes', fv('pace', r)]]);
      h += '<h3>Supply</h3>' + facts([['Months of supply (ZIP)', fv('mos', r)], ['Days on the market (ZIP)', fv('dom', r)], ['Vacant, for sale or rent', fv('vac', r)], ['New homes permitted, last year', r.added == null ? null : int(r.added)], ['Homes lost to demolition or conversion', r.removed == null ? null : int(r.removed)], ['Homes', r.units == null ? null : int(r.units)]]);
      if (S.level === 'ca') h += '<h3>Income level (FFIEC)</h3>' + facts([['Low-to-moderate income tracts', r.lmi + ' of ' + r.tracts]]);
      else h += tractIncome(r.id);
      if (r.yoy == null) h += '<p class="note">Too few sales here in both years to measure a price change.</p>';
    } else {
      var p = r.parts || {};
      if (r.parts) h += '<h3>What makes up the score</h3>' + key + facts([['Months of supply', fv('mos', r), p.mos], ['Days on the market', fv('dom', r), p.dom], [r.yoy != null ? 'Home values, past year' : 'Asking price per sq. ft., past year', r.yoy != null ? fv('yoy', r) : r.px == null ? null : spct(r.px), p.yoy], ['Homes for sale vs. 2017–19', fv('inv', r), p.inv], ['Listings with a price cut', fv('cut', r), p.cut], ['Online views vs. US', fv('views', r), p.views]]) + '<div id="spark"></div>';
      h += '<h3>More about this place</h3>' + facts([['Homes for sale', r.act == null ? null : int(r.act)], ['Homes for sale, past year', fv('act_yoy', r)], ['Typical home value', fv('price', r)], ['Typical asking rent', fv('rent', r)], ['Asking rent, past year', fv('rent_yoy', r)], ['Vacant, for sale or rent', fv('vac', r)], ['New homes permitted, 12 months', r.added == null ? null : int(r.added)], ['Homes added in five years', fv('grow', r)]]);
    }
    if (!first) h += cost;
    if (S.view === 'us' && S.level === 'county' && info.lmiUS && info.lmiUS.county[r.id]) { var lc = info.lmiUS.county[r.id]; h += '<h3>Income level (FFIEC)</h3>' + facts([['Low-to-moderate income tracts', lc[0] + ' of ' + lc[1]]]); }
    if (small) h += tractIncome(r.id);
    var next = S.view === 'us' && { state: 'county', county: 'zip', metro: 'zip', zip: 'tract' }[S.level], b = [];
    if (S.view === 'us' && r.id === '16980' || r.id === '17031' || /^606/.test(r.id) && S.view === 'us') b.push(['chi', 'Open the Chicago map']);
    if (next) b.push(['next', 'See its ' + (next === 'tract' ? 'census tracts' : V.us.levels[next].name.replace('Counties', 'counties'))]);
    if (S.view === 'chicago' && S.level !== 'bg') b.push(['bg', 'See its block groups']);
    if (b.length) h += '<p class="go">' + b.map(function (x) { return '<button type="button" data-go="' + x[0] + '">' + x[1] + '</button>'; }).join('') + '</p>';
    P.innerHTML = h; $('x').onclick = function () { S.pick = null; panel(); link(); kick(); };
    P.querySelectorAll('[data-go]').forEach(function (el) { el.onclick = function () { var f = find(r.id), b = f && f.b; if (el.dataset.go === 'chi') return go({ view: 'chicago', level: 'ca' }); go({ level: el.dataset.go === 'bg' ? 'bg' : next }, true, function () { if (b) fly(b, .9); }); }; });
    if ($('spark')) spark(r); trend(r);
  }
  function spark(r) {
    var id = S.level === 'state' ? FIPS[r.id] : r.id, file = S.level === 'zip' ? 'zip' + id[0] : S.level;
    get('hist/' + file).then(function (h) {
      var s = h.score[id], el = $('spark'); if (!s || !el || shown !== r) return; var pts = s.map(function (v, i) { return [i, v]; }).filter(function (p) { return p[1] != null; }); if (pts.length < 6) return;
      var w = 340, H1 = 84, x = d3.scaleLinear([0, s.length - 1], [0, w - 30]), y = d3.scaleLinear([0, 100], [H1 - 16, 4]), ln = d3.line(function (p) { return x(p[0]); }, function (p) { return y(p[1]); }).defined(function (p) { return p[1] != null; }), last = pts[pts.length - 1], yr = '';
      h.months.forEach(function (m, i) { if (m.slice(5) === '02' && +m.slice(0, 4) % 2 === 0) yr += '<text x="' + x(i) + '" y="' + (H1 - 1) + '" text-anchor="' + (i ? 'middle' : 'start') + '">' + m.slice(0, 4) + '</text>'; });
      el.innerHTML = '<h3>Score since 2018</h3><svg class="spark" viewBox="0 0 ' + w + ' ' + H1 + '" role="img" aria-label="Score since 2018, now ' + last[1] + '"><line x1="0" x2="' + (w - 30) + '" y1="' + y(50) + '" y2="' + y(50) + '" stroke="' + C.line + '" stroke-dasharray="3 3"/><path d="' + ln(s.map(function (v, i) { return [i, v]; })) + '" fill="none" stroke="' + C.fg + '" stroke-width="2" stroke-linejoin="round"/><circle cx="' + x(last[0]) + '" cy="' + y(last[1]) + '" r="4" fill="' + bins(M.score)[bin(M.score, last[1])] + '" stroke="' + C.bg + '" stroke-width="2"/><text x="' + (x(last[0]) + 9) + '" y="' + (y(last[1]) + 4) + '" style="fill:' + C.fg + ';font-weight:600">' + last[1] + '</text>' + yr + '</svg>';
    }).catch(function () {});
  }
  function overview() {
    var P = $('panel'), v = V[S.view], lv = S.level === 'tract' && S.view === 'us' ? 'county' : S.level, l = v.levels[lv], m = M[S.m], tb = lv === S.level ? world.table : world.countyTable; if (!tb) return;
    var ids = S.view === 'chicago' ? world.chunks[0].feats.map(function (f) { return f.id; }) : null, stOf = {};
    if (S.view === 'us' && lv === 'zip') world.chunks.forEach(function (c) { c.feats.forEach(function (f) { stOf[f.id] = c.st; }); });
    var list = (ids ? ids.map(function (i) { return tb[i]; }) : Object.keys(tb).map(function (i) { return tb[i]; })).filter(function (r) {
      if (!r || value(r) == null) return false; if (lmiOn() && S.view === 'chicago' && (S.level === 'tract' || S.level === 'bg') && !lmi(r.id)) return false; if (S.view === 'us' && !(r.act >= (S.st ? 20 : l.floor))) return false;
      if (S.view === 'chicago' && r.units != null && r.units < 200) return false; if (S.view === 'chicago' && S.level !== 'zip' && (S.m === 'yoy' || S.m === 'afford') && r.sold < 20) return false;
      return !S.st || lv === 'state' || (lv === 'metro' ? r.name.split(', ')[1].split('-').indexOf(FIPS[S.st]) >= 0 : lv === 'zip' ? stOf[r.id] === S.st : r.id.slice(0, 2) === S.st);
    }).sort(function (a, b) { return value(b) - value(a); });
    var n = Math.min(8, Math.floor(list.length / 2)), top = list.slice(0, n), low = list.slice(-n).reverse(), swap = m.tight < 0, cols = bins(m);
    var ul = function (a) { return '<ul class="rank">' + a.map(function (r) { var x = value(r); return '<li><button type="button" data-id="' + r.id + '"><i style="background:' + cols[bin(m, x)] + '"></i><b>' + esc(lv === 'zip' ? r.id + ' ' + (r.sub || '') : S.view === 'chicago' && lv !== 'ca' ? r.name + ', ' + r.sub.split(' · ')[0] : r.name) + '</b><em>' + m.f(x) + '</em></button></li>'; }).join('') + '</ul>'; };
    var A = S.m === 'score' ? 'Most supply-constrained' : m.tight === 0 ? 'Highest' : m.ends[2], B = S.m === 'score' ? (low.length && value(low[0]) >= 40 ? 'Least supply-constrained' : 'Most demand-constrained') : m.tight === 0 ? 'Lowest' : m.ends[0];
    var h = '<div class="rsel"><h2>' + (S.view === 'us' ? (S.st ? '' : 'Nationwide') : 'Across Chicago') + '</h2>' + (S.view === 'us' && lv !== 'state' ? '<select id="stsel" aria-label="State"><option value="">All states</option>' + Object.keys(POST).sort().map(function (p) { return '<option value="' + POST[p] + '"' + (POST[p] === S.st ? ' selected' : '') + '>' + stName(POST[p]) + '</option>'; }).join('') + '</select>' : '') + '</div>';
    if (!n) h += '<p class="note">Too few places here have this figure to rank them.</p>';
    else h += '<h3>' + A + '</h3>' + ul(swap ? low : top) + '<h3>' + B + '</h3>' + ul(swap ? top : low);
    if (S.m === 'yoy' && S.at != null && past && past.us && past.us.yoy != null) h += '<p class="note">For the US as a whole it was ' + spct(past.us.yoy) + ' in the year to ' + month(im(S.at)) + '.</p>';
    if (S.m === 'afford' && S.at != null) h += past && past.us ? '<p class="note">For the US as a whole it was ' + int0(past.us.afford) + ' in ' + month(im(S.at)) + '.</p>' : ''; else if (S.m === 'afford' && info.usAfford) h += '<p class="note">For the US as a whole it’s ' + int0(info.usAfford) + '. Spending more than 30% of income on housing is the usual line for cost-burdened.</p>';
    if (lmiOn()) h += '<p class="note">' + (S.view === 'chicago' && (S.level === 'tract' || S.level === 'bg') ? 'Ranked among low-to-moderate income tracts only.' : 'Figures are for each whole ' + l.one + ', not just its low-to-moderate income tracts.') + '</p>';
    if (S.view === 'us' && l.floor && !S.st) h += '<p class="note">Ranked among places with at least ' + l.floor + ' homes for sale.</p>';
    if (S.view === 'chicago' && S.level !== 'zip' && (S.m === 'yoy' || S.m === 'afford')) h += '<p class="note">Ranked among places with at least 20 sales in the past year.' + (S.at != null && !rsOn() ? ' Figures can jump around where few homes sold back then.' : '') + '</p>';
    if (lv !== S.level) h += '<p class="note">Counties are ranked here. Click any tract on the map to see its own figures.</p>';
    P.innerHTML = h + (timed() ? '<div id="trend" data-us="1"></div>' : ''); if (timed()) trend(null);
    P.querySelectorAll('[data-id]').forEach(function (b) { b.onclick = function () { S.pick = b.dataset.id; var f = null; world.chunks.some(function (c) { return f = (c.stand || c).feats.filter(function (f) { return f.id === S.pick; })[0]; }); if (f) fly(f.b, S.view === 'us' ? .25 : .4, S.view === 'us' ? (lv === 'zip' ? 60 : 14) : 14); panel(); link(); if (innerWidth < 900) box.scrollIntoView({ block: 'nearest' }); }; });
    var s = $('stsel'); if (s) s.onchange = function () { S.st = s.value; var f = world.states.filter(function (f) { return f.id === S.st; })[0]; if (f) fly(f.b, .9); else setT(d3.zoomIdentity, true); panel(); };
  }
  function stName(f) { var r = stNames[f]; return r || FIPS[f]; }
  var stNames = {};

  // ---------- search
  var idx = null, q = $('q'), hits = $('hits'), cur = -1;
  function index() {
    return idx || (idx = Promise.all([table('state'), table('metro'), table('county'), table('zip'), get('geo/cities'), get('chicago/areas')]).then(function (a) {
      var o = []; Object.keys(a[5].ca_names).forEach(function (i) { o.push([a[5].ca_names[i], 'Chicago neighborhood', { view: 'chicago', level: 'ca', id: i }]); });
      a[4].forEach(function (c) { o.push([c[0] + ', ' + c[1], 'City', { city: c }]); });
      Object.keys(a[0]).forEach(function (i) { o.push([a[0][i].name, 'State', { view: 'us', level: 'state', id: i }]); });
      Object.keys(a[2]).sort(function (p, q) { return (a[2][q].units || 0) - (a[2][p].units || 0); }).forEach(function (i) { o.push([a[2][i].name, 'County', { view: 'us', level: 'county', id: i }]); });
      Object.keys(a[1]).forEach(function (i) { if (a[1][i].names) o.push([a[1][i].name, 'Metro', { view: 'us', level: 'metro', id: i }]); });
      Object.keys(a[3]).forEach(function (i) { o.push([i, a[3][i].sub || 'ZIP code', { view: 'us', level: 'zip', id: i }]); });
      o.forEach(function (x) { x[3] = x[0].toLowerCase().replace(/[.']/g, ''); x[4] = x[3].split(', ')[0]; }); return o;
    }).catch(function (e) { idx = null; throw e; }));
  }
  q.addEventListener('focus', function () { index().catch(function () {}); });
  q.addEventListener('input', function () {
    var s = q.value.trim().toLowerCase().replace(/[.']/g, ''); if (s.length < 2) return shut();
    index().then(function (o) {
      if (q.value.trim().toLowerCase().replace(/[.']/g, '') !== s) return;
      var x0 = o.filter(function (x) { return x[4] === s || x[3] === s; }).slice(0, 5), a = [], b = []; for (var i = 0; i < o.length && a.length < 8; i++) { if (x0.indexOf(o[i]) >= 0) continue; var p = o[i][3].indexOf(s); if (p === 0) a.push(o[i]); else if (p > 0 && /[\s-]/.test(o[i][3][p - 1]) && b.length < 8) b.push(o[i]); }
      var r = x0.concat(a, b).slice(0, 8); cur = r.length ? 0 : -1; hits.innerHTML = r.length ? '' : '<li>No match. Try a five-digit ZIP or a city name.</li>';
      r.forEach(function (x, i) { var li = document.createElement('li'); li.setAttribute('role', 'option'); li.id = 'hit' + i; li.setAttribute('aria-selected', String(i === 0)); li.innerHTML = esc(x[0]) + '<span>' + esc(x[1]) + '</span>'; li.onpointerdown = function (e) { e.preventDefault(); choose(x); }; li._x = x; hits.appendChild(li); });
      hits.hidden = false; q.setAttribute('aria-expanded', 'true'); if (cur === 0) q.setAttribute('aria-activedescendant', 'hit0');
    });
  });
  q.addEventListener('keydown', function (e) {
    var li = hits.querySelectorAll('[role=option]'); if (e.key === 'Escape') return shut(); if (hits.hidden || !li.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); cur = (cur + (e.key === 'ArrowDown' ? 1 : -1) + li.length) % li.length; li.forEach(function (x, i) { x.setAttribute('aria-selected', String(i === cur)); }); li[cur].scrollIntoView({ block: 'nearest' }); q.setAttribute('aria-activedescendant', 'hit' + cur); }
    if (e.key === 'Enter' && li[cur]) { e.preventDefault(); choose(li[cur]._x); }
  });
  q.addEventListener('blur', shut);
  function shut() { hits.hidden = true; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); }
  function choose(x) {
    shut(); q.value = ''; q.blur(); var t = x[2];
    if (t.city) { var c = t.city, d = 9000 + Math.sqrt(c[4]) * 32, b = [c[2] - d, -c[3] - d, c[2] + d, -c[3] + d]; return go({ view: 'us', level: S.view === 'us' && S.level === 'tract' ? 'tract' : 'zip' }, true, function () { fly(b, .95); }); }
    go({ view: t.view, level: t.level }, true, function () { S.pick = t.id; seek(t.id); });
  }
  function seek(id) { var f = null; world.chunks.some(function (c) { return f = (c.stand || c).feats.filter(function (f) { return f.id === (S.view === 'us' && S.level === 'tract' ? id.slice(0, 5) : id); })[0]; }); if (f) fly(f.b, S.view === 'us' && S.level === 'tract' ? .95 : S.level === 'zip' && S.view === 'us' ? .35 : S.level === 'state' ? .8 : .45); panel(); link(); kick(); }

  // ---------- state in the address
  function go(to, keep, then) {
    var same = !to.view || to.view === S.view; if (to.view) S.view = to.view; S.level = to.level || S.level; S.pick = null; S.dot = null; S.only = null; S.back = null; hist = null; if (!same) { S.st = ''; world.ready = false; }
    if (V[S.view].levels[S.level].has.indexOf(S.m) < 0) S.m = 'score';
    link(); return load(keep && same).then(function () { if (then) then(); });
  }
  function link() { try { history.replaceState(null, '', '#' + [S.view, S.level, S.m].concat(timed() && S.at != null ? [im(S.at)] : [], rsOn() ? ['resale'] : [], lmiOn() ? ['lmi'] : [], S.pick ? [S.pick] : []).join('/')); } catch (e) {} }
  function read() { var h = location.hash.slice(1).split('/'); S.at = /^\d{4}-\d\d$/.test(h[3]) ? mi(h.splice(3, 1)[0]) : null; S.rs = h[3] === 'resale'; if (S.rs) h.splice(3, 1); S.lmi = h[3] === 'lmi'; if (S.lmi) h.splice(3, 1); if (V[h[0]]) { S.view = h[0]; S.level = V[h[0]].levels[h[1]] ? h[1] : V[h[0]].first; S.m = V[S.view].levels[S.level].has.indexOf(h[2]) >= 0 ? h[2] : 'score'; return h[3] || null; } return null; }

  // ---------- words around the map
  function around() {
    $('weights').innerHTML = PARTS.map(function (p) { return '<li>' + p[1] + ', ' + p[2] + '%</li>'; }).join('');
    Promise.all([get('us'), table('state'), table('metro'), get('chicago/meta'), get('permits')]).then(function (a) {
      Object.keys(a[1]).forEach(function (i) { stNames[i] = a[1][i].name; }); var u = a[0].score[0], c = a[2]['16980'], d = a[3];
      $('lede').innerHTML = '<span>Red areas are supply-constrained: there are too few homes for the buyers who want them. Blue areas are demand-constrained: homes are waiting for buyers.</span> The country as a whole scores <b>' + u + '</b> out of 100' + (c && c.score != null ? ', and metro Chicago scores <b>' + int(c.score) + '</b>' : '') + ', where 50 is a typical market for the season.';
      $('fresh').innerHTML = [['Chicago building permits', 'daily', day(d.permits_through)], ['Listings, home values, rents', 'monthly', month(a[0].month)], ['Chicago recorded sales', 'monthly', month(d.sales_through)], ['Mortgage rate, for affordability', 'weekly', info.rate ? day(info.rate.date) : ''], ['US building permits', 'monthly', month(a[4].month)], ['Vacancy, homes added', 'yearly', info.census]].map(function (x) { return '<tr><td>' + x[0] + '</td><td>' + x[1] + '</td><td>' + x[2] + '</td></tr>'; }).join('');
      if (world.ready && !S.pick) panel();
    }).catch(function (e) { console.error(e); });
  }

  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () { colors(); if (world.ready) ui(); });
  var lastW = 0, rt; new ResizeObserver(function () { var w = box.clientWidth; if (w === lastW && Math.abs(box.clientHeight - H) < 60) return; lastW = w; clearTimeout(rt); rt = setTimeout(function () { if (world.ready) { size(); ui(); } }, 120); }).observe(box);
  var opened = Date.now();
  window.addEventListener('hashchange', function () { if (Date.now() - opened > 6e5) return location.reload();     // a tab left open may be running an old version
    var id = read(); load(false).then(function () { if (id) { S.pick = id; seek(id); } }); });
  colors(); var start = read();
  load(false).then(function () { around(); if (start) { S.pick = start; seek(start); } });
  window.STMAP = { state: S, info: info, world: function () { return world; } };
})();
