# Sure Thing

Chicago housing and the economy, every day. Public site: https://surethingblog.com

- `site/` is the whole website: `index.html`, `assets/` (d3 and a small runtime), and `data/` (one JSON file per dataset).
- `scripts/fetch.sh` + `scripts/build.py` download the main FRED series and build `latest`, `prices`, `construction`, `sales`, `inventory`, `rates`, `insurance` (what insurers charge, for the map), `quarterly`, `inflation`, `labor`, `claims`, `activity`.
- `scripts/extra.py` builds `risk_weekly`, `risk_monthly`, `fed_target` (FRED) and `hoods`, `hoods_latest` (Realtor.com ZIP-level data).
- `scripts/daily.py` writes the dated posts into `site/data/posts.json`: one per new release, plus Saturday's schedule, Sunday's Weighing the Week, and an evening look ahead. Its `FOMC`, `JOBS` and `CPI` dates need topping up each year.
- `site/affordability.html` + `assets/swings.js`, `assets/swings.css`: what home prices did after affordable and unaffordable months since 1975, US and Chicago. The page does the sorting and averages; link to one view with `#chi-10`.
  - `scripts/swings.py`: monthly payment share, prices and inflation-adjusted prices (FRED), into `site/data/swings.json`. Methods are at the top of the file.
- `site/map.html` + `assets/map.js`, `assets/map.css`: the housing supply and demand map. Its data is in `site/data/map/`:
  - `scripts/heatmap_market.py` scores states, metros, counties and ZIP codes (Realtor.com, Zillow). It downloads about 1.3 GB, only when a source file is newer. How the score works is at the top of the file.
  - `scripts/heatmap_permits.py`: new homes permitted, by state and county (Census).
  - `scripts/heatmap_chicago.py`: Chicago neighborhoods, tracts and block groups (city permits, Cook County sales).
  - `scripts/heatmap_yearly.py`: Census vacancy, values and rents down to the tract. Run by hand once a year; steps are in the file.
  - `scripts/heatmap_afford.py`: property tax rates, insurance, HOA fees and incomes for the affordability measure. Run by hand once a year, after `heatmap_yearly.py`. The page adds home values and the mortgage rate itself.
  - `scripts/heatmap_past.py`: past home prices and estimated past incomes, taxes and insurance for the Affordability tab's month menu (`site/data/map/past/`). The daily scripts call it to add new months. Run `heatmap_past.py site/data --build <downloads>` by hand once a year, right after `heatmap_afford.py`; its header lists the downloads.
  - `scripts/heatmap_places.py`: each ZIP code's city, and how city and nearby incomes moved since 2000, for the side panel's income comparison. Run by hand once a year, last: `heatmap_past.py --build` and `heatmap_afford.py` rewrite the files it adds to.
  - `scripts/heatmap_resale.py`: the Chicago neighborhoods' same-home price index (Case-Shiller style) from county sales records, called by `heatmap_chicago.py` when the county posts new sales.
  - `scripts/heatmap_income.py`, then `scripts/heatmap_income_shape.js`: which US tracts are low-to-moderate income (FFIEC definition). Run by hand when the FFIEC moves to a newer Census survey, expected summer 2027.
  - `site/data/map/geo/` holds simplified Census and City of Chicago boundaries. They only change when boundaries do.
- `site/squeezed-twice.html` + `assets/story.js`, `assets/story.css`: a scrolling story about Chicago affordability since 2000, from `site/data/story.json`. It's a dated piece and doesn't refresh.
  - `scripts/story.py`: writes that file by hand with the map's affordability math, and prints every number the text quotes. After rerunning it, check the text against them.
- `site/building.html` + `assets/building.js`, `assets/building.css`: "What's getting built", Chicago permits that add or remove homes. `scripts/building.py` writes its data, `site/data/building.json`, and The Builders (owners, contractors and architects on two or more permits), `site/data/builders.json`.
- `scripts/permit_people.py` tidies and matches the names on permits, and holds the short list of misspellings matched by hand. Shared by the map and the building page.
- `scripts/permit_text.py` reads the number of homes from a permit's description, for the quarter or so before the city adds its own count. Shared by the map and the building page; run it alone to check it against the city.
- `site/neighborhoods/`: a report page for each of the 77 community areas and 17 smaller neighborhoods. **Don't edit these by hand**; every refresh rewrites them.
  - `scripts/neighborhoods.py`: sale prices since 2006 by neighborhood and type of home (Cook County), and the smaller neighborhoods' outlines.
  - `scripts/neighborhood_pages.py`: writes the pages, their list and `site/sitemap.xml`. The wording, names and nearby links are all here. To preview a change: `python3 scripts/neighborhood_pages.py site`.
- `site/assets/more.js`: the "More" menu at the end of the tabs. A new page gets one line in its `PAGES` list, not a tab of its own.
- `site/rent-or-buy.html` + `assets/rentbuy.js`, `assets/rentbuy.css`: the monthly cost of renting and buying the same standard condo by neighborhood. The page does the math; link to one neighborhood with `#logan-square` or `#logan-square-3br`.
  - `scripts/rentbuy.py`: prices and rents by bedroom (Zillow) and the mortgage rate, into `site/data/rentbuy.json`. Downloads only when Zillow posts something newer.
  - `scripts/rentbuy_yearly.py`: the size, finish and parking matching, property tax, HOA fees, insurance (Cook County records, Census, American Housing Survey). Run by hand once a year; steps are in the file.
- `index-site/`: a separate website, not part of surethingblog.com: one chart per neighborhood of the same-home price index (`#logan-square`).
  - `data/index.json` is written by `scripts/heatmap_resale.py` in the same run as the map's file, so the two always agree. `data/places.json` (names, neighbors, other names people use) is edited by hand, and `data/cpi.json` (consumer prices, for the inflation switch) comes from `scripts/build.py`, and `data/shapes.json` is the map outlines from `site/data/map/geo/chi-ca.json`.
  - Hosting: its own Cloudflare Worker, `surethingindex`, with root directory `index-site` (`wrangler.jsonc`), at https://surethingindex.com.
  - The name, Sure Thing Chicago Index, appears only in `index-site/index.html`; change it there and the rest follows.
- `.github/workflows/refresh.yml` runs all of it twice a day and commits only what changed; the host republishes the site on each push.
- `scripts/weekly_email.py` + `.github/workflows/weekly-email.yml`: the Sunday email. After Sunday's post is written, it becomes a draft in Kit (needs the `KIT_API_KEY` repository secret); Mike sends it from there. The sign-up box is `site/assets/signup.js`, which stays hidden until `FORM` has the Kit form's number.
- `site/index.html` is edited directly. (It was first generated from a private dashboard page; that script is gone.)

To preview locally: `cd site && python3 -m http.server`, then open http://localhost:8000.

Hosting: Cloudflare Workers static assets, serving `site` and redeploying on each push to `main`.
