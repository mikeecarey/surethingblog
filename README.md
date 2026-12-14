# Sure Thing

Chicago housing and the economy, every week. Public site: https://surethingblog.com

- `site/` is the whole website: `index.html`, `assets/` (d3 and a small runtime), and `data/` (one JSON file per dataset).
- `scripts/fetch.sh` + `scripts/build.py` download the main FRED series and build `latest`, `prices`, `construction`, `sales`, `inventory`, `rates`, `quarterly`, `inflation`, `labor`, `claims`, `activity`.
- `scripts/extra.py` builds `risk_weekly`, `risk_monthly`, `fed_target` (FRED) and `hoods`, `hoods_latest` (Realtor.com ZIP-level data).
- `.github/workflows/refresh.yml` runs both every Friday and commits new data; the host republishes the site on each push.

To preview locally: `cd site && python3 -m http.server`, then open http://localhost:8000.

Hosting: Cloudflare Pages, build command empty, output directory `site`.
