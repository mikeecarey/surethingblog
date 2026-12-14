"""Turn the Sure Thing dashboard page (the Claude artifact's index.html) into the public site's index.html."""
import re, sys
src, dst = sys.argv[1], sys.argv[2]
h = open(src).read()
SITE = 'https://claude.ai/artifact/Q7CmQLKq5Pi9PntifsBHfh'
css = h[h.index('<style>') + 7:h.index('</style>')]
body = h[h.index('</style>') + 8:]
first_script = body.index('<script>')
markup, scripts = body[:first_script], body[first_script:]

# Contact instead of the private realty-site link
markup = markup.replace(f'<p class="st-by">By <a href="{SITE}" target="_blank" rel="noopener">Mike Carey</a>, Chicago real estate broker at Fulton Grace Realty</p>',
                        '<p class="st-by">By <a href="#contact">Mike Carey</a>, Chicago real estate broker at Fulton Grace Realty</p>')
markup = markup.replace(f'''  <div class="st-agent">
    <b>Mike Carey</b>
    <span>Real estate broker · Fulton Grace Realty</span>
    <span>DG Advisors Group, Chicago</span>
    <a href="{SITE}" target="_blank" rel="noopener">Visit my website</a>
  </div>''', '''  <div class="st-agent" id="contact">
    <b>Mike Carey</b>
    <span>Real estate broker · Fulton Grace Realty</span>
    <span>DG Advisors Group, Chicago</span>
    <a href="mailto:mike@dgadvisorsgroup.com">mike@dgadvisorsgroup.com</a>
    <a href="tel:+18123613749">812-361-3749</a>
  </div>''')
markup = markup.replace(f'<a href="{SITE}" target="_blank" rel="noopener">Mike Carey</a> is a broker', '<a href="#contact">Mike Carey</a> is a broker')
assert SITE not in markup, 'private link left'
# No placeholder in public
markup = re.sub(r'    <h4 class="st-h4">Final thought</h4>\n    <p class="st-final">.*?</p>\n', '', markup)
assert 'st-final' not in markup

head = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sure Thing: Chicago housing and the economy, every week</title>
<meta name="description" content="Weekly posts and charts on Chicago housing, mortgage rates, jobs, inflation and recession risk, written from the latest public data. By Mike Carey, Chicago real estate broker.">
<meta property="og:title" content="Sure Thing">
<meta property="og:description" content="Chicago housing and the economy, every week.">
<meta property="og:type" content="website">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%231f3a5f'/%3E%3Cpath d='M7 22l6-7 5 4 7-9' stroke='white' stroke-width='3' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
<style>
:root {
  --font-anthropic-sans: system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-anthropic-serif: Georgia, "Iowan Old Style", "Times New Roman", serif;
  --color-fg: #1b1d21; --color-fg-muted: #5d636e; --color-bg: #ffffff; --color-panel: #ffffff; --color-border-line: #dfe2e7;
  --color-ok: #1a7f4b; --color-warn: #a86b00; --color-bad: #c0392b;
  --cds-font-size-caption: 13px; --cds-font-size-body: 16px; --cds-font-size-heading: 21px; --cds-font-size-title: 30px; --cds-font-weight-medium: 600;
  --cds-gap-xs: 4px; --cds-gap-sm: 8px; --cds-gap-md: 16px; --cds-gap-lg: 24px; --cds-gap-xl: 40px;
  --cds-pad-sm: 6px; --cds-pad-md: 12px; --cds-pad-lg: 18px; --cds-radius: 6px;
  --cds-chart-grid: #eceef1; --cds-chart-axis: #c7ccd3; --cds-chart-reference: #9aa1ab; --cds-chart-muted: #b8bec7; --cds-chart-status-critical: #c0392b;
  --cds-text-secondary: #5d636e; --cds-surface-popover: #ffffff; --cds-border: #dfe2e7; --cds-shadow-popover: 0 4px 14px rgba(0,0,0,.12);
  --series-1: #1f5fa8; --series-2: #d1495b; --series-3: #2a9d8f; --series-4: #e09f3e; --series-5: #6d597a; --series-6: #7a8b99;
}
@media (prefers-color-scheme: dark) {
  :root {
    --color-fg: #e8eaed; --color-fg-muted: #a3a9b3; --color-bg: #15171a; --color-panel: #1c1f23; --color-border-line: #30353c;
    --color-ok: #4cc28a; --color-bad: #ef6b5c;
    --cds-chart-grid: #262a30; --cds-chart-axis: #3a4048; --cds-chart-reference: #6b727c; --cds-text-secondary: #a3a9b3;
    --cds-surface-popover: #23272c; --cds-border: #30353c;
    --series-1: #6aa5e8; --series-2: #f07386; --series-3: #4fc1b3; --series-4: #f0b45e; --series-5: #a88bbd; --series-6: #9aabb9;
  }
}
html { background: var(--color-bg); }
body { margin: 0; background: var(--color-bg); color: var(--color-fg); font-family: var(--font-anthropic-sans); font-size: var(--cds-font-size-body); line-height: 1.45; }
#dash-root { max-width: 1180px; margin: 0 auto; padding: 28px 20px 48px; }
a { color: var(--series-1); }
.dash-select { font: inherit; font-size: var(--cds-font-size-caption); color: var(--color-fg); background-color: var(--color-panel); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); padding: 4px 8px; }
.dash-skeleton { position: relative; min-height: 1.2em; }
.dash-skeleton > * { visibility: hidden; }
.dash-skeleton::after { content: ""; position: absolute; inset: 8px 0; border-radius: var(--cds-radius); background: linear-gradient(90deg, var(--cds-chart-grid), var(--color-border-line), var(--cds-chart-grid)); background-size: 200% 100%; opacity: .6; }
@media (prefers-reduced-motion: no-preference) { .dash-skeleton::after { animation: st-shimmer 1.4s linear infinite; } }
@keyframes st-shimmer { from { background-position: 200% 0; } to { background-position: -200% 0; } }
.st-sitefoot { margin-top: var(--cds-gap-xl); padding-top: var(--cds-gap-md); border-top: 1px solid var(--color-border-line); font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); }
.st-sitefoot a { color: inherit; }
'''
foot = '''<footer class="st-sitefoot">
  <p>Data from FRED (Federal Reserve Bank of St. Louis), Realtor.com and the original publishers named in each post, refreshed every Friday. Nothing here is investment advice. Format inspired by Bill McBride's Calculated Risk and Jeff Miller's Weighing the Week Ahead; not affiliated with either.</p>
  <p>© Mike Carey · Fulton Grace Realty · <a href="mailto:mike@dgadvisorsgroup.com">Contact</a></p>
</footer>
'''
out = head + css + '</style>\n<script src="assets/d3.min.js"></script>\n<script src="assets/shim.js"></script>\n</head>\n<body>\n<div id="dash-root">\n' + markup.strip() + '\n' + foot + '</div>\n' + scripts.strip() + '\n</body>\n</html>\n'
open(dst, 'w').write(out)
print(len(out))
