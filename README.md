# Sure Thing

Chicago housing and the economy, every day. Public site: https://surethingblog.com

- `site/` is the whole website: `index.html`, `assets/` (d3 and a small runtime), and `data/` (one JSON file per dataset).
- `scripts/fetch.sh` + `scripts/build.py` download the main FRED series and build `latest`, `prices`, `construction`, `sales`, `inventory`, `rates`, `quarterly`, `inflation`, `labor`, `claims`, `activity`.
- `scripts/extra.py` builds `risk_weekly`, `risk_monthly`, `fed_target` (FRED) and `hoods`, `hoods_latest` (Realtor.com ZIP-level data).
- `scripts/daily.py` writes the dated posts into `site/data/posts.json`: one per new release, plus Saturday's schedule, Sunday's Weighing the Week, and an evening look ahead. Its `FOMC`, `JOBS` and `CPI` dates need topping up each year.
- `site/map.html` + `assets/map.js`, `assets/map.css`: the housing supply and demand map. Its data is in `site/data/map/`:
  - `scripts/heatmap_market.py` scores states, metros, counties and ZIP codes (Realtor.com, Zillow). It downloads about 1.3 GB, only when a source file is newer. How the score works is at the top of the file.
  - `scripts/heatmap_permits.py`: new homes permitted, by state and county (Census).
  - `scripts/heatmap_chicago.py`: Chicago neighborhoods, tracts and block groups (city permits, Cook County sales).
  - `scripts/heatmap_yearly.py`: Census vacancy, values and rents down to the tract. Run by hand once a year; steps are in the file.
  - `site/data/map/geo/` holds simplified Census and City of Chicago boundaries. They only change when boundaries do.
- `.github/workflows/refresh.yml` runs all of it twice a day and commits only what changed; the host republishes the site on each push.
- `scripts/weekly_email.py` + `.github/workflows/weekly-email.yml`: the Sunday email. After Sunday's post is written, it becomes a draft in Kit (needs the `KIT_API_KEY` repository secret); Mike sends it from there. The sign-up box is `site/assets/signup.js`, which stays hidden until `FORM` has the Kit form's number.
- `site/index.html` is edited directly. (It was first generated from a private dashboard page; that script is gone.)

To preview locally: `cd site && python3 -m http.server`, then open http://localhost:8000.

Hosting: Cloudflare Workers static assets, serving `site` and redeploying on each push to `main`.
