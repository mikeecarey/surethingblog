"""Sure Thing heat map, Chicago neighborhoods: home prices measured by resales of the same homes, in the manner of Case-Shiller.

Writes <outdir>/map/past/chi-resale.json: for each community area, in the order of afford/ca.json's ids, the typical home's price
each month since 2000-12 in thousands of dollars, how many resales stand behind it, and the change since 2000 and over each past year.
heatmap_chicago.py calls update() when the county posts new sales. By hand: python3 heatmap_resale.py <outdir>     (needs pandas)

Source: Cook County Assessor parcel sales since 2000 (arm's-length, one home, $30,000 or more, as heatmap_chicago.py counts them).

1. Each home's sales are paired with its next sale. Left out: homes that changed class (a teardown, a two-flat made a house), resales
   within two years (on the South and West Sides those are mostly renovations), any sale by or to a lender or agency after a
   foreclosure, and pairs where a company bought the home or later sold it (investors who usually renovate). Names are only read to
   tell companies from people and are never stored.
2. City index: least squares on the log price changes over three-month periods, longer holds weighted less because their prices vary
   more, outliers weighted down.
3. Each neighborhood gets its own path relative to the city's, kept smooth from quarter to quarter (SMOOTH, chosen by holding out a
   fifth of the pairs), so thin periods lean on the city. Neighborhoods with under LEAST pairs are left blank.
4. An index has no dollar level. Every home's latest sale since 2000 is brought to today with its neighborhood's index; the median is
   the typical home's price, and the index carries it back. So the mix of homes never changes.

Also writes index-site/data/index.json, the same index for the charts website; see charts().

Checked 2027-01 (average of 2000 = 100): the city's condos stand at 185 against 200 for Case-Shiller's metro Chicago condo index, which
followed the same path through the 2006 peak and 2012 low.
"""
import io, json, os, subprocess, sys
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # small matrices: more threads only slow it down
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
COUNTY = "https://datacatalog.cookcountyil.gov/resource/"; SMOOTH, LEAST, FIRST = 1000, 200, 2000 * 12 + 11
NOT_HOMES = ["200", "201", "241", "290"]
LENDER = r"\b(?:BANK|BK|MORTGAGE|MTG|FANNIE|FREDDIE|FEDERAL (?:NATIONAL|HOME)|FNMA|FHLMC|HUD|SECRETARY|VETERANS|SAVINGS|CITIMORTGAGE|JPMORGAN|CHASE|WELLS FARGO|DEUTSCHE|HSBC|COUNTRYWIDE|LOANS?|FORECLOS\w*|JUDICIAL|INTERCOUNTY|SHERIFF|NATIONAL ASSOCIATION|SERVICING|CREDIT UNION|FSB|F S B|N A|CERTIFICATE\w*|CITY OF CHICAGO|COUNTY OF COOK)\b"
COMPANY = r"\b(?:LLC|L L C|INC|CORP|CORPORATION|LP|L P|LTD|COMPANY|CO|PARTNERS\w*|PROPERTIES|INVEST\w*|HOLDINGS?|DEVELOP\w*|CONSTRUCTION|BUILDERS?|REALTY|HOMES|GROUP|VENTURES?|ENTERPRISES?|CAPITAL|FUND|ACQUISITION\w*|REHAB\w*)\b"

def table(name, **q):
    args = ["curl", "-sS", "-m", "300", "--retry", "3", "--fail", "-G", f"{COUNTY}{name}.csv"]
    for k, v in {**q, "limit": 3000000}.items(): args += ["--data-urlencode", f"${k}={v}"]
    return pd.read_csv(io.BytesIO(subprocess.run(args, capture_output=True, check=True).stdout), dtype=str)

def place(s, pins, tract_ca):
    """Add census tract and community area to sales. A parcel since renumbered (most often a house replaced by condos) takes its
    building's, then its block's. Of a home and the parking space sold with it, the one still on the rolls is kept."""
    p = pins.assign(pin=pins.pin.str.zfill(14), tract=pins.census_block_geoid.str[:11]); p = p[~p["class"].isin(NOT_HOMES)].drop_duplicates("pin").set_index("pin")
    s = s.assign(pin=s.pin.str.zfill(14)); s["tract"] = s.pin.map(p.tract); s["ca"] = s.pin.map(p.chicago_community_area_num.astype(float)).map(lambda v: f"{v:.0f}", na_action="ignore")
    s = s.assign(new=s.tract.isna()).sort_values("new", kind="stable").drop_duplicates("doc_no")
    for n in (10, 7):
        c = p[p.tract.notna()].groupby([p.index[p.tract.notna()].str[:n], "tract"]).size().reset_index(); c.columns = ["k", "tract", "n"]
        c = c.sort_values(["k", "n", "tract"], ascending=[True, False, True]); s["tract"] = s.tract.fillna(s.pin.str[:n].map(c.drop_duplicates("k").set_index("k").tract))
    s["ca"] = s.ca.fillna(s.tract.map(tract_ca)); return s[s.ca.notna()]

def download():
    year = pd.Timestamp.now().year
    def one(y): return table("wvhk-k5uv", select="pin,class,sale_date,sale_price,doc_no,num_parcels_sale,seller_name,buyer_name,mydec_deed_type", where=f"sale_date>='{y}-01-01' and sale_date<'{y + 1}-01-01' and starts_with(township_code,'7') and starts_with(class,'2') and sale_price>=30000 and sale_filter_same_sale_within_365=false and sale_filter_deed_type=false")
    with ThreadPoolExecutor(5) as ex: s = pd.concat(ex.map(one, range(2000, year + 1)))
    pins = table("pabr-t5kh", select="pin,class,census_block_geoid,chicago_community_area_num", where="chicago_community_area_num is not null and starts_with(class,'2')")
    return s, pins

def prepare(s, pins, tract_ca):
    n = pd.to_numeric(s.num_parcels_sale, errors="coerce").fillna(1); s = s[((n <= 1) | ((n <= 3) & (s["class"] == "299"))) & ~s["class"].isin(NOT_HOMES)]
    s = s.sort_values(["doc_no", "pin"], kind="stable"); pins = pins.sort_values(["pin", "census_block_geoid"], kind="stable")      # the county returns rows in no fixed order
    s = place(s, pins, tract_ca); s["price"] = s.sale_price.astype(float); s["d"] = pd.to_datetime(s.sale_date.str[:10]); s["m"] = s.d.dt.year * 12 + s.d.dt.month - 1
    for who in ("seller", "buyer"):
        u = s[who + "_name"].fillna("").str.upper().str.replace(r"[^A-Z0-9 ]", " ", regex=True).str.replace(r" +", " ", regex=True)
        land = u.str.contains(r"CHICAGO TITLE|LAND TRUST|TRUST AGREEMENT|U T A"); s[who + "_lender"] = u.str.contains(LENDER) & ~land; s[who + "_company"] = u.str.contains(COMPANY) & ~s[who + "_lender"]
    s["lender"] = s.seller_lender | s.buyer_lender | (s.seller_name.isna() & s.mydec_deed_type.isin(["Special Warranty Deed", "Judicial Sale", "Selling Officer's Deed"]))      # some years lack names
    return s.sort_values(["pin", "d", "doc_no"], kind="stable")

def pairs(s, end):
    """Period 0 ends three months after the first; the last one ends with month `end`, so no period is partial."""
    last = (end - 2000 * 12 + 1) // 3 - 1; per = lambda m: last - (end - m) // 3
    s = s[(s.m <= end)].assign(t=lambda d: per(d.m)); s = s[s.t >= 0]; g = s.groupby("pin")
    p = s.assign(y=np.log(s.price / g.price.shift()), a=g.t.shift(), d0=g.d.shift(), c0=g["class"].shift(), l0=g.lender.shift(), b0=g.buyer_company.shift()); p = p[p.a.notna()]
    p["yrs"] = (p.d - p.d0).dt.days / 365.25; p["a"] = p.a.astype(int); p["b"] = p.t
    p = p[(p.c0 == p["class"]) & (p.yrs >= 2) & (p.b > p.a) & ~p.lender & ~p.l0.astype(bool) & ~p.b0.astype(bool) & ~p.seller_company]
    return s, p, last + 1

def normal(a, b, w, y, N):
    A = np.zeros((N, N)); v = np.zeros(N)
    for i, j, x in ((a, a, w), (b, b, w), (a, b, -w), (b, a, -w)): np.add.at(A, (i, j), x)
    np.add.at(v, b, w * y); np.add.at(v, a, -w * y); return A + 1e-8 * np.eye(N), v
huber = lambda u: np.minimum(1, 1.345 / np.maximum(u, 1e-9))

def city(p, N):
    a, b, y, yrs = p.a.values, p.b.values, p.y.values, p.yrs.values; w = np.ones(len(y)); held = np.clip(yrs.astype(int), 0, 20)
    for i in range(12):
        x = np.linalg.solve(*normal(a, b, w, y, N)); r = np.abs(y - (x[b] - x[a])); g = pd.Series(r).groupby(held); var = (g.median() * 1.4826) ** 2; n = np.sqrt(g.size().values)
        c = np.linalg.lstsq(np.c_[n, (var.index + .5) * n], var.values * n, rcond=None)[0]; sd = np.sqrt(np.maximum(c[0] + c[1] * yrs, .005)); u = r / sd
        w = (huber(u) if i < 5 else np.where(u < 6, (1 - (u / 6) ** 2) ** 2, 0)) / sd ** 2
    return x - x[0], sd

def area(z, C, sd, N):
    a, b = z.a.values, z.b.values; y = z.y.values - (C[b] - C[a]); D = np.diff(np.eye(N), axis=0); x = np.zeros(N)
    for _ in range(25):
        A, v = normal(a, b, huber(np.abs(y - (x[b] - x[a])) / sd) / sd ** 2, y, N); x = np.linalg.solve(A + SMOOTH * D.T @ D, v)
    return C + x - (C + x)[0], np.linalg.inv(A + SMOOTH * D.T @ D)

def charts(MAP, ids, out, C, paths, mid, end):
    """The charts website's copy (index-site/data/index.json): the same paths as index numbers, average of 2000 = 100, one line a place.
    Written in the same run as chi-resale.json, and worked out the same way between periods, so the map and the charts always agree."""
    to = os.path.join(MAP, "..", "..", "..", "index-site", "data")
    if not os.path.isdir(to): return
    months = np.arange(mid[0], end + 1); skip = FIRST - mid[0]
    level = lambda x: [round(float(v), 1) for v in np.exp(np.interp(months, mid, x) - x[:4].mean()) * 100]
    change = lambda x: [round(float(v), 1) for v in (np.exp(np.interp(months[skip:], mid[4:], x[4:] - x[:-4])) - 1) * 100]
    rows = [{"id": "chicago", "index": level(C), "yoy": change(C), "pairs": sum(out["pairs"])}]
    for k, i in enumerate(ids): rows.append({"id": i, "pairs": out["pairs"][k], **({"index": level(paths[i]), "yoy": out["yoy"][k], "price": out["price"][k], "err": out["err"][k]} if i in paths else {})})
    ym = lambda m: f"{m // 12}-{m % 12 + 1:02d}"; line = lambda v: json.dumps(v, separators=(",", ":"))
    open(os.path.join(to, "index.json"), "w").write('{"from":"%s","later":"%s","through":"%s","places":[\n%s\n]}\n' % (ym(mid[0]), ym(FIRST), ym(end), ",\n".join(map(line, rows))))

def update(MAP, end, data=None):
    load = lambda f: json.load(open(os.path.join(MAP, f))); ids = load("afford/ca.json")["ids"]; s, pins = data or download()
    s, p, N = pairs(prepare(s, pins, load("chicago/areas.json")["tract_ca"]), end)
    if len(p) < 150000: raise SystemExit(f"resale index: only {len(p)} pairs")
    C, sd = city(p, N); p = p.assign(sd=sd); years = list(range(2000, end // 12 + 1)); mid = end - 1 - 3 * np.arange(N)[::-1]; months = np.arange(FIRST, end + 1)
    homes = s[~s.lender].drop_duplicates("pin", keep="last"); out = {"from": f"{FIRST // 12}-{FIRST % 12 + 1:02d}", "years": years, "price": [], "condo": [], "pairs": [], "since": [], "yoy": [], "err": []}; paths = {}
    for i in ids:
        z = p[p.ca == i]; h = homes[homes.ca == i]; out["pairs"].append(len(z))
        if len(z) < LEAST: out["price"].append([None] * len(months)); out["condo"].append([None] * len(years)); out["since"].append(None); out["yoy"].append([None] * len(months)); out["err"].append(None); continue
        x, V = area(z, C, z.sd.values, N); paths[i] = x; now = (h.price * np.exp(x[-1] - x[h.t.values])).median()
        out["price"].append([int(round(v / 1000)) for v in now * np.exp(np.interp(months, mid, x) - x[-1])]); out["condo"].append([int(round((h["class"] == "299").mean() * 100))] * len(years))
        out["since"].append(int(round((np.exp(x[-1] - x[:4].mean()) - 1) * 100))); out["yoy"].append([round(float(v), 1) for v in (np.exp(np.interp(months, mid[4:], x[4:] - x[:-4])) - 1) * 100])      # three months against the same three a year before
        out["err"].append(round(float(1.645 * np.sqrt(V[-1, -1] + V[-5, -5] - 2 * V[-1, -5]) * 100), 1))      # 90% margin on the latest change, in points
    t = json.dumps(out, separators=(",", ":")); f = os.path.join(MAP, "past", "chi-resale.json"); open(f, "w").write(t); charts(MAP, ids, out, C, paths, mid, end)
    print(f"resale index: {len(p)} pairs, {sum(v is not None for v in out['since'])} neighborhoods, city {np.exp(C[-1] - C[:4].mean()):.2f} times 2000"); return out, p, C, N

if __name__ == "__main__":
    M = os.path.join(sys.argv[1], "map"); t = json.load(open(os.path.join(M, "chicago", "sales.json")))["through"]; update(M, int(t[:4]) * 12 + int(t[5:]) - 1)
