/* The "More" menu at the end of the tabs, on every page. To add a page, add its line to PAGES; nothing else needs to change.
   Put <script src="assets/more.js"></script> right after the tabs. With no pages listed, no menu shows. */
(function () {
  'use strict';
  var PAGES = [
    ['squeezed-twice.html', 'Squeezed twice: a story'],
    ['rent-or-buy.html', 'Rent or buy'],
    ['affordability.html', 'Affordability and prices'],
    ['building.html', "What's getting built"],
    ['predictions.html', 'Sure Thing or not?'],
    ['https://surethingindex.com', 'Sure Thing Chicago Index'],
  ];
  var css = '.more{position:relative;margin-bottom:-1px}.more summary{list-style:none;cursor:pointer;padding:6px 12px;border-bottom:2px solid transparent;color:var(--muted,var(--color-fg-muted));white-space:nowrap}' +
    '.more summary::-webkit-details-marker{display:none}.more summary::after{content:"";display:inline-block;width:6px;height:6px;margin:0 2px 3px 6px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}' +
    '.more summary:hover,.more[open] summary{color:var(--fg,var(--color-fg))}.more.here summary{color:var(--fg,var(--color-fg));border-color:currentColor;font-weight:600}' +
    '.more div{position:absolute;z-index:20;right:0;top:calc(100% + 5px);min-width:200px;padding:4px;background:var(--panel,var(--color-panel));border:1px solid var(--line,var(--color-border-line));border-radius:6px;box-shadow:0 6px 20px rgba(0,0,0,.16)}' +
    '.more div a{display:block;margin:0;padding:9px 12px;border:0;border-radius:4px;color:var(--fg,var(--color-fg));text-decoration:none;white-space:nowrap}.more div a:hover,.more div a:focus-visible{background:var(--soft,var(--cds-chart-grid))}.more div a[aria-current]{font-weight:600;border:0}' +
    '@media(min-width:561px){.more div{right:auto;left:0}}' +
    '@media(max-width:560px){.tabs,.st-tabs{gap:0 6px;justify-content:space-between}.tabs>a,.st-tabs>button,.st-tabs>a,.more summary{padding:8px 0;font-size:14px}}';
  var me = document.currentScript, root = me.src.replace(/assets\/more\.js.*$/, ''), tabs = document.querySelector('.tabs, .st-tabs');
  var s = document.createElement('style'); s.textContent = css; document.head.appendChild(s);
  if (!tabs || !PAGES.length) return;
  var d = document.createElement('details'), t = document.createElement('summary'), box = document.createElement('div'); d.className = 'more'; t.textContent = 'More'; d.append(t, box);
  PAGES.forEach(function (p) {
    var a = document.createElement('a'), u = new URL(p[0], root); a.href = u.href; a.textContent = p[1]; box.appendChild(a);
    if (u.host === location.host && location.pathname.replace(/\.html$/, '') === u.pathname.replace(/\.html$/, '')) { a.setAttribute('aria-current', 'page'); d.classList.add('here'); }
  });
  tabs.appendChild(d);
  document.addEventListener('click', function (e) { if (!d.contains(e.target)) d.open = false; });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && d.open) { d.open = false; t.focus(); } });
})();
