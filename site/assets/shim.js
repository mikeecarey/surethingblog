/* Sure Thing: a small runtime for the page's scripts.
   It loads data/<id>.json on demand and redraws every [data-draw] element
   when data arrives, the page width changes, or a hidden section opens. */
(function () {
  var colors = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)', 'var(--series-4)', 'var(--series-5)', 'var(--series-6)'];
  var store = {};      // id -> {status, data, columns}
  var calcs = {};      // id -> {inputs, fn}
  var drawers = {};    // name -> fn
  var onData = [];
  var started = false, pending = false;

  function load(id) {
    if (store[id]) return;
    store[id] = { status: 'loading', data: [] };
    fetch('data/' + id + '.json', { cache: 'no-cache' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        var rows = Array.isArray(j) ? j : (j.rows || j.data || j.results || []);
        store[id] = { status: 'ok', data: rows, columns: rows.length ? Object.keys(rows[0]) : [] };
        schedule();
      })
      .catch(function () { store[id] = { status: 'error', data: [], message: "Couldn't load " + id }; schedule(); });
  }

  function data(id) {
    if (calcs[id]) {
      var c = calcs[id], ins = c.inputs.map(data);
      var bad = ins.filter(function (d) { return d.status !== 'ok'; });
      if (bad.length) return { status: bad.some(function (d) { return d.status === 'error'; }) ? 'error' : 'loading', data: null };
      if (!c.cache || c.cache.ver !== ins.map(function (d) { return d.data; })) {
        var v; try { v = c.fn.apply(null, ins.map(function (d) { return d.data; })); } catch (e) { console.error(e); return { status: 'error', data: null }; }
        c.cache = { ver: ins.map(function (d) { return d.data; }), val: v };
      }
      return { status: 'ok', data: c.cache.val, columns: Array.isArray(c.cache.val) && c.cache.val.length ? Object.keys(c.cache.val[0]) : [] };
    }
    load(id);
    return store[id];
  }

  function visible(el) { return !el.closest('[hidden]'); }

  function runDraw(name) {
    var fn = drawers[name]; if (!fn) return;
    document.querySelectorAll('[data-draw="' + name + '"]').forEach(function (el) {
      if (!visible(el)) return;
      try { fn(el); } catch (e) { console.error('draw ' + name, e); }
    });
  }
  function redrawAll() {
    pending = false;
    onData.forEach(function (f) { try { f(); } catch (e) { console.error(e); } });
    Object.keys(drawers).forEach(runDraw);
    document.querySelectorAll('.dash-skeleton').forEach(function (el) {
      if (!visible(el)) return;
      var ids = (el.dataset.source || '').split(' ').filter(Boolean);
      if (ids.length && ids.every(function (i) { var d = data(i); return d.status !== 'loading'; })) el.classList.remove('dash-skeleton');
    });
  }
  function schedule() { if (started && !pending) { pending = true; requestAnimationFrame(redrawAll); } }

  window.dash = {
    colors: colors,
    data: data,
    calc: function (id, spec) { calcs[id] = { inputs: spec.inputs, fn: spec.fn }; },
    loader: function () {},
    draw: function (name, fn) { if (fn) { drawers[name] = typeof fn === 'function' ? fn : fn.update || fn.mount; if (started) runDraw(name); } else runDraw(name); },
    onData: function (fn) { onData.push(fn); if (started) fn(); },
    refresh: function () {},
    params: function () { return {}; }, setParams: function () {}, resetParams: function () {},
    setLink: function (name) { try { history.replaceState(null, '', '#' + name); } catch (e) {} }
  };

  document.addEventListener('DOMContentLoaded', function () {
    started = true;
    redrawAll();
    var lastW = window.innerWidth, t;
    window.addEventListener('resize', function () {
      if (window.innerWidth === lastW) return; lastW = window.innerWidth;
      clearTimeout(t); t = setTimeout(schedule, 150);
    });
    new MutationObserver(schedule).observe(document.body, { attributes: true, attributeFilter: ['hidden'], subtree: true });
  });
})();
