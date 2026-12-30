# Sure Thing

Chicago housing and the economy, every day. Public site: https://surethingblog.com

- `site/` is the whole website: `index.html`, `assets/` (d3 and a small runtime), and `data/` (one JSON file per dataset).
- `scripts/fetch.sh` + `scripts/build.py` download the main FRED series and build `latest`, `prices`, `construction`, `sales`, `inventory`, `rates`, `quarterly`, `inflation`, `labor`, `claims`, `activity`.
- `scripts/extra.py` builds `risk_weekly`, `risk_monthly`, `fed_target` (FRED) and `hoods`, `hoods_latest` (Realtor.com ZIP-level data).
- `scripts/daily.py` writes the dated posts into `site/data/posts.json`: one per new release, plus Saturday's schedule, Sunday's Weighing the Week, and an evening look ahead. Its `FOMC`, `JOBS` and `CPI` dates need topping up each year.
- `.github/workflows/refresh.yml` runs all of it twice a day and commits only what changed; the host republishes the site on each push.
- `site/index.html` is edited directly. (It was first generated from a private dashboard page; that script is gone.)

To preview locally: `cd site && python3 -m http.server`, then open http://localhost:8000.

Hosting: Cloudflare Workers static assets, serving `site` and redeploying on each push to `main`.
