/* Sure Thing or not?: draws data/predictions.json, which scripts/score.py writes. */
(function () {
  var box = document.getElementById('calls');
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var FMT = {
    pct1: function (v) { return v.toFixed(1) + '%'; }, pct2: function (v) { return v.toFixed(2) + '%'; },
    int: function (v) { return Math.round(v).toLocaleString('en-US'); }, mil: function (v) { return v.toFixed(2) + ' million'; }
  };
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function day(s) { var p = s.split('-'); return MON[p[1] - 1] + ' ' + +p[2] + ', ' + p[0]; }
  // Monthly readings are dated the 1st, so show only their month
  function period(s, monthly) { var p = s.split('-'); return monthly ? MON[p[1] - 1] + ' ' + p[0] : day(s); }
  function time(s) { return Date.parse(s + 'T00:00:00Z'); }
  function word(c) { return c >= 90 ? 'a sure thing' : c >= 70 ? 'likely' : 'a lean'; }
  function fmt(r) { return function (v) { return FMT[r.unit](v).replace('-', '−'); }; }
  function isMonthly(r) { return r.history.every(function (h) { return h[0].slice(8) === '01'; }); }

  function chart(r) {
    var h = r.history, W = 320, H = 110, T = 12, B = 90, cut = r.test.value, f = fmt(r);
    var end = Math.max(time(r.test.to), time(h[h.length - 1][0])), x0 = time(h[0][0]);
    var vs = h.map(function (d) { return d[1]; }).concat(cut), lo = Math.min.apply(0, vs), hi = Math.max.apply(0, vs), pad = (hi - lo) * 0.08 || 1;
    lo -= pad; hi += pad;
    function x(s) { return ((typeof s === 'number' ? s : time(s)) - x0) / (end - x0) * W; }
    function y(v) { return B - (v - lo) / (hi - lo) * (B - T); }
    var from = Math.max(x0, time(r.test.when === 'any' ? r.test.from : r.test.to)), left = x(from), last = r.reading || h[h.length - 1];
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(r.label + ', latest ' + f(h[h.length - 1][1]) + ', cutoff ' + f(cut)) + '">' +
      (r.test.when === 'any' ? '<rect x="' + left + '" y="' + T + '" width="' + Math.max(2, x(r.test.to) - left) + '" height="' + (B - T) + '" fill="var(--soft)"/>'
        : '<line x1="' + x(r.test.to) + '" x2="' + x(r.test.to) + '" y1="' + T + '" y2="' + B + '" stroke="var(--line)" stroke-width="3"/>') +
      '<line x1="0" x2="' + W + '" y1="' + y(cut) + '" y2="' + y(cut) + '" stroke="var(--fg)" stroke-dasharray="4 4"/>' +
      '<polyline fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round" points="' + h.map(function (d) { return x(d[0]).toFixed(1) + ',' + y(d[1]).toFixed(1); }).join(' ') + '"/>' +
      '<circle cx="' + x(last[0]) + '" cy="' + y(last[1]) + '" r="4" fill="var(--accent)" stroke="var(--bg)" stroke-width="2"/>' +
      '<text x="0" y="' + (H - 3) + '">' + period(h[0][0], true) + '</text><text x="' + W + '" y="' + (H - 3) + '" text-anchor="end">' + period(new Date(end).toISOString().slice(0, 10), true) + '</text></svg>';
  }

  function card(r) {
    var done = 'right' in r, cap = '';
    if (r.test) {
      var m = isMonthly(r), l = r.reading || r.history[r.history.length - 1];
      cap = '<figure><figcaption>' + esc(r.label) + '. ' + (!r.reading ? 'Latest: ' : r.test.when === 'any' && r.answer === 'no' ? 'Closest it came: ' : 'Settled at ') + '<b>' + fmt(r)(l[1]) + '</b>, ' + period(l[0], m) + '</figcaption>' + chart(r) +
        '<figcaption>Dashed line: the ' + fmt(r)(r.test.value) + ' cutoff. ' + esc(r.source) + '</figcaption></figure>';
    }
    return '<article class="call" id="' + esc(r.id) + '"><div>' +
      '<h3>' + esc(r.question) + '</h3>' +
      '<p class="says">' + (done ? '<span class="mark ' + (r.right ? 'right">✓ Right' : 'wrong">✗ Wrong') + '.</span> The answer was ' + r.answer + '. I said ' : 'I say ') +
      '<b>' + r.call + '</b>, ' + r.confidence + '% sure (' + word(r.confidence) + ').</p>' +
      (r.why ? '<p class="why">' + esc(r.why) + '</p>' : '') + (r.note ? '<p class="why">' + esc(r.note) + '</p>' : '') +
      '<p class="when">Made ' + day(r.made) + (done ? '. Settled ' + day(r.settled) : '. Settles by ' + day(r.due)) + '.</p></div>' + cap + '</article>';
  }

  function show(rows) {
    if (!rows.length) { box.innerHTML = '<p>The first predictions are on their way.</p>'; return; }
    var done = rows.filter(function (r) { return 'right' in r; }).sort(function (a, b) { return a.settled < b.settled ? 1 : -1; });
    var open = rows.filter(function (r) { return !('right' in r); }).sort(function (a, b) { return a.due < b.due ? -1 : 1; });
    var right = done.filter(function (r) { return r.right; }).length, sum = done.reduce(function (s, r) { return s + r.confidence / 100; }, 0);
    var say = done.length ? 'At the confidence I gave, I should have about ' + sum.toFixed(1) + ' of ' + done.length + ' right.' + (done.length < 10 ? ' It takes ten or more to say much.' : '')
      : 'Nothing is settled yet. The first answer is due by ' + day(open[0].due) + '.';
    box.innerHTML = '<div class="tally"><div><b>' + right + '</b>right</div><div><b>' + (done.length - right) + '</b>wrong</div><div><b>' + open.length + '</b>still open</div><p>' + say + '</p></div>' +
      (open.length ? '<h2>Still open</h2>' + open.map(card).join('') : '') + (done.length ? '<h2>Settled</h2>' + done.map(card).join('') : '');
    var t = location.hash && document.getElementById(location.hash.slice(1)); if (t) t.scrollIntoView();
  }

  fetch('data/predictions.json', { cache: 'no-cache' })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (j) { show(j.rows); })
    .catch(function (e) { console.error(e); box.innerHTML = '<p>The predictions couldn\'t be loaded. Try again in a minute.</p>'; });
})();
