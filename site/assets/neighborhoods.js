/* Neighborhood reports: hover readouts for the price chart and permit dots, and search and sorting on the list page. */
(function () {
  'use strict';
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function tipIn(plot) {
    var t = el('div', 'tip'); t.hidden = true; plot.appendChild(t);
    return { hide: function () { t.hidden = true; }, show: function (lines, x, y) {
      t.replaceChildren(el('b', '', lines[0])); lines.slice(1).forEach(function (l) { t.appendChild(el('div', '', l)); }); t.hidden = false;
      t.style.left = Math.max(0, Math.min(plot.clientWidth - t.offsetWidth, x + 14 + t.offsetWidth > plot.clientWidth ? x - t.offsetWidth - 14 : x + 14)) + 'px'; t.style.top = Math.max(0, y - t.offsetHeight - 8) + 'px';
    } };
  }
  document.querySelectorAll('[data-chart]').forEach(function (plot) {
    var d = JSON.parse(plot.dataset.chart), tip = tipIn(plot);
    plot.querySelectorAll('svg').forEach(function (svg) {
    var g = JSON.parse(svg.dataset.g), line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
    line.setAttribute('class', 'cross'); line.setAttribute('y1', g[4]); line.setAttribute('y2', g[3] - g[5]); line.style.display = 'none'; svg.insertBefore(line, svg.querySelector('.ln'));
    function move(e) {
      var r = svg.getBoundingClientRect(), k = g[2] / r.width, n = d.x.length - 1, i = Math.max(0, Math.min(n, Math.round(((e.clientX - r.left) * k - g[0]) / (g[1] - g[0]) * n))), x = g[0] + i * (g[1] - g[0]) / n;
      line.setAttribute('x1', x); line.setAttribute('x2', x); line.style.display = '';
      tip.show([d.x[i]].concat(d.s.map(function (s) { return s[1] + ': ' + (s[2][i] ? '$' + s[2][i].toLocaleString('en-US') : 'too few sales'); })), x / k, e.clientY - r.top);
    }
    svg.addEventListener('pointermove', move); svg.addEventListener('pointerdown', move);
    svg.addEventListener('pointerleave', function () { tip.hide(); line.style.display = 'none'; });
    });
  });
  document.querySelectorAll('.area .plot').forEach(function (plot) {
    var tip = tipIn(plot), svg = plot.querySelector('svg');
    function move(e) {
      var best = null, r = plot.getBoundingClientRect();
      svg.querySelectorAll('circle').forEach(function (c) { var b = c.getBoundingClientRect(), q = Math.hypot(b.left + b.width / 2 - e.clientX, b.top + b.height / 2 - e.clientY); if (q <= Math.max(12, b.width / 2 + 3) && (!best || q < best[0])) best = [q, c]; });
      if (best) tip.show(best[1].dataset.t.split('|'), e.clientX - r.left, e.clientY - r.top); else tip.hide();
    }
    svg.addEventListener('pointermove', move); svg.addEventListener('pointerdown', move); svg.addEventListener('pointerleave', tip.hide);
  });
  var all = document.getElementById('all'); if (!all) return;
  var body = all.tBodies[0], rows = Array.from(body.rows), q = document.getElementById('hq'), none = document.getElementById('none');
  function filter() {
    var w = q.value.trim().toLowerCase().replace(/[’']/g, "'"), n = 0;
    rows.forEach(function (r) { r.hidden = w && r.dataset.find.indexOf(w) < 0; if (!r.hidden) n++; }); none.hidden = n > 0; all.hidden = !n;
  }
  q.addEventListener('input', filter); filter();
  q.addEventListener('keydown', function (e) { var r = rows.filter(function (x) { return !x.hidden; }); if (e.key === 'Enter' && q.value.trim() && r.length) location.href = r[0].querySelector('a').href; });
  all.tHead.querySelectorAll('button').forEach(function (b, i) {
    b.addEventListener('click', function () {
      var th = b.parentNode, up = th.getAttribute('aria-sort') ? th.getAttribute('aria-sort') === 'descending' : i === 0;
      all.tHead.querySelectorAll('[aria-sort]').forEach(function (h) { h.removeAttribute('aria-sort'); }); th.setAttribute('aria-sort', up ? 'ascending' : 'descending');
      rows.sort(function (a, c) {
        if (i === 0) return (up ? 1 : -1) * a.cells[0].textContent.localeCompare(c.cells[0].textContent);
        var x = a.cells[i].dataset.v, y = c.cells[i].dataset.v; if (x === '' || y === '') return (x === '') - (y === ''); return (up ? 1 : -1) * (x - y);
      }).forEach(function (r) { body.appendChild(r); });
    });
  });
})();
