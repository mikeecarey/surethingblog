"""Sure Thing neighborhood reports, sales layer: recorded sale prices for each Chicago neighborhood since 2006.

Usage: python3 neighborhoods.py <outdir> [--force]     (writes <outdir>/map/chicago/hoods.json; needs pandas)

Covers the city's 77 community areas, plus the smaller neighborhoods in SUBS that people know by name (Bucktown, West
Loop and so on), drawn from the city's own neighborhood map. Their outlines are saved in map/geo/chi-nb.json; delete
that file to fetch them again. Sales are matched to the smaller neighborhoods by each home's own location.

Sales follow the same rules as heatmap_chicago.py (arm's-length, one home, $30,000 and up), so the two agree. The
county updates about monthly, and nothing is downloaded unless it has. scripts/neighborhood_pages.py turns this into pages.
"""
import io, json, math, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd

MAP = os.path.join(sys.argv[1], "map"); PATH = os.path.join(MAP, "chicago", "hoods.json"); SHAPES = os.path.join(MAP, "geo", "chi-nb.json")
CITY, COUNTY = "https://data.cityofchicago.org/", "https://datacatalog.cookcountyil.gov/"
SALES, PINS, HOODS = "wvhk-k5uv", "pabr-t5kh", "y6yq-dbs2"
FIRST = 2006
R = 6371000.0
# id: the name(s) in the city's neighborhood map
SUBS = {"andersonville": ["Andersonville"], "northalsted": ["Boystown"], "bucktown": ["Bucktown"], "chinatown": ["Chinatown"], "east-village": ["East Village"],
        "galewood": ["Galewood"], "gold-coast": ["Gold Coast", "Rush & Division"], "little-italy": ["Little Italy, UIC"], "old-town": ["Old Town"], "printers-row": ["Printers Row"],
        "river-north": ["River North"], "sheffield-depaul": ["Sheffield & DePaul"], "streeterville": ["Streeterville", "Magnificent Mile"], "ukrainian-village": ["Ukrainian Village"],
        "west-loop": ["West Loop"], "wicker-park": ["Wicker Park"], "wrigleyville": ["Wrigleyville"]}
KIND = lambda c: "condo" if c == "299" else ("flats" if c in ("211", "212") else "house")

def get(url, **q):
    args = ["curl", "-sS", "-m", "900", "--retry", "3", "--fail", "-G", url]
    for k, v in q.items(): args += ["--data-urlencode", f"${k}={v}"]
    return subprocess.run(args, capture_output=True, check=True).stdout

def table(url, **q):
    d = pd.read_csv(io.BytesIO(get(url, limit=5000000, **q)), dtype=str)
    if len(d) < 10000: raise SystemExit(f"{url} returned only {len(d)} rows")
    return d

def thin(p, tol=4.0):
    """Drop points that move an outline by less than `tol` meters (Douglas-Peucker)."""
    keep = np.zeros(len(p), bool); keep[[0, -1]] = True; todo = [(0, len(p) - 1)]
    far = int(np.argmax(np.hypot(*(p - p[0]).T))); keep[far] = True; todo = [(0, far), (far, len(p) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2: continue
        d = p[b] - p[a]; q = p[a + 1:b] - p[a]; n = math.hypot(*d)
        e = np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / n if n else np.hypot(*q.T)
        i = int(np.argmax(e))
        if e[i] > tol: keep[a + 1 + i] = True; todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return p[keep]

def outlines():
    if os.path.exists(SHAPES): return json.load(open(SHAPES))
    f = {x["properties"]["pri_neigh"]: x["geometry"]["coordinates"] for x in json.loads(get(f"{CITY}resource/{HOODS}.geojson", limit=500))["features"]}
    out = {}
    for i, parts in SUBS.items():
        rings = [np.array(r) for p in parts for poly in f[p] for r in poly]
        out[i] = [[[int(round(v)) for v in q] for q in thin(np.c_[R * math.cos(math.radians(41.85)) * np.radians(r[:, 0] + 87.7), R * np.radians(r[:, 1])]).tolist()] for r in rings]
    json.dump(out, open(SHAPES, "w"), separators=(",", ":")); print("hoods: outlines saved")
    return out

def inside(x, y, rings):
    hit = np.zeros(len(x), bool)
    for r in rings:
        r = np.asarray(r, float); x0, y0, x1, y1 = r[:-1, 0], r[:-1, 1], r[1:, 0], r[1:, 1]
        for i in range(len(x0)):
            m = (y0[i] > y) != (y1[i] > y)
            if m.any(): hit[m] ^= x[m] < (x1[i] - x0[i]) * (y[m] - y0[i]) / (y1[i] - y0[i]) + x0[i]
    return hit

def change(now, was):
    """Median price change with the mix of condos, flats and houses held still, as in heatmap_chicago.py."""
    l = n = n0 = 0
    for k in ("condo", "flats", "house"):
        a, b = now[now.kind == k].price, was[was.kind == k].price
        if len(a) >= 5 and len(b) >= 5: l += math.log(a.median() / b.median()) * len(a); n += len(a); n0 += len(b)
    return round((math.exp(l / n) - 1) * 100, 1) if min(n, n0) >= 20 else None

def main():
    stamp = {i: json.loads(subprocess.run(["curl", "-sS", "-m", "60", "--retry", "3", "--fail", f"{COUNTY}api/views/{i}.json"], capture_output=True, check=True).stdout)["rowsUpdatedAt"] for i in (SALES, PINS)}
    old = json.load(open(PATH)) if os.path.exists(PATH) else {}
    if old.get("stamp") == stamp and "--force" not in sys.argv: return print("hoods: county sales unchanged")
    with ThreadPoolExecutor(2) as ex:      # two large downloads, side by side
        a = ex.submit(table, f"{COUNTY}resource/{PINS}.csv", select="pin,class,census_block_geoid,chicago_community_area_num,lat,lon", where="chicago_community_area_num is not null and starts_with(class,'2')")
        b = ex.submit(table, f"{COUNTY}resource/{SALES}.csv", select="pin,class,sale_date,sale_price,doc_no,num_parcels_sale,sale_filter_same_sale_within_365,sale_filter_deed_type",
                      where=f"sale_date>='{FIRST}-01-01' and starts_with(township_code,'7') and starts_with(class,'2') and sale_price>=30000")
        pins, s = a.result(), b.result()
    pins = pins[~pins["class"].isin(["200", "201", "241", "290"])]
    pins["pin"] = pins.pin.str.zfill(14); pins = pins.drop_duplicates("pin").reset_index(drop=True)
    pins["bg"] = pins.census_block_geoid.str[:12]; pins["ca"] = pins.chicago_community_area_num.astype(float).astype(int).astype(str)
    lat, lon = pins.lat.astype(float), pins.lon.astype(float)
    x, y = (R * math.cos(math.radians(41.85)) * np.radians(lon + 87.7)).values, (R * np.radians(lat)).values
    pins["sub"] = None; bgs = {}
    for i, rings in outlines().items():
        b = np.concatenate([np.array(r) for r in rings]); lo, hi = b.min(0), b.max(0)
        w = np.flatnonzero((x > lo[0]) & (x < hi[0]) & (y > lo[1]) & (y < hi[1])); w = w[inside(x[w], y[w], rings)]
        pins.iloc[w, pins.columns.get_loc("sub")] = i
    # How much of each block group is in each smaller neighborhood, for the readings that only come by block group or ZIP code
    share = pins.groupby(["sub", "bg"]).size() / pins.groupby("bg").size().reindex(pins.groupby(["sub", "bg"]).size().index, level="bg")
    for (i, bg), v in share.items():
        if v >= .02: bgs.setdefault(i, {})[bg] = round(float(v), 2)
    s["price"] = s.sale_price.astype(float); n = pd.to_numeric(s.num_parcels_sale, errors="coerce").fillna(1)
    s = s[(s.sale_filter_same_sale_within_365 != "true") & (s.sale_filter_deed_type != "true") & ((n <= 1) | ((n <= 3) & (s["class"] == "299")))].copy()
    s["pin"] = s.pin.str.zfill(14)
    s = s.merge(pins[["pin", "ca", "sub"]], on="pin").drop_duplicates("doc_no")
    s["kind"] = s["class"].map(KIND); s["year"] = s.sale_date.str[:4].astype(int); s["m"] = s.year * 12 + s.sale_date.str[5:7].astype(int) - 1
    c = s.groupby("m").size(); end = max(m for m in c.index if m - 12 in c.index and c[m] >= .75 * c[m - 12])   # the newest months are still being recorded
    years = list(range(FIRST, (end + 1) // 12))      # full calendar years; the last 12 months are kept apart
    out = {"stamp": stamp, "through": f"{end // 12}-{end % 12 + 1:02d}", "years": years, "places": {}, "bgs": bgs}
    parent = pins[pins["sub"].notna()].groupby("sub").ca.agg(lambda v: v.value_counts().index[0])
    for i, g, homes in [("city", s, pins)] + [(k, *v) for col in ("ca", "sub") for k, v in ((k, (s[s[col] == k], pins[pins[col] == k])) for k in sorted(pins[col].dropna().unique()))]:
        now, was = g[g.m.between(end - 11, end)], g[g.m.between(end - 23, end - 12)]
        r = {"homes": len(homes), "sold": len(now), "sold_before": len(was), "price": int(now.price.median()) if len(now) >= 5 else None, "yoy": change(now, was), "kinds": {}}
        if i in parent.index: r["ca"] = parent[i]
        for k in ("condo", "flats", "house"):
            a, b = now[now.kind == k].price, g[g.kind == k].groupby("year").price.agg(["median", "size"])
            r["kinds"][k] = {"sold": len(a), "price": int(a.median()) if len(a) >= 10 else None, "hist": [int(b["median"][y]) if y in b.index and b["size"][y] >= 10 else None for y in years]}
        out["places"][i] = r
    json.dump(out, open(PATH, "w"), separators=(",", ":")); print("hoods: sales through", out["through"], out["places"]["city"]["price"], out["places"]["city"]["yoy"])

main()
