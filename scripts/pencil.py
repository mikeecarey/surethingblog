"""Starting numbers for the "Does it pencil?" calculator, by Chicago neighborhood.

Usage: python3 pencil.py <outdir> [--force]     (writes <outdir>/pencil.json; needs pandas)

From Cook County Assessor records: what newly built houses and condos sold for, and what empty residential lots sold for,
over the latest two years of recorded deeds. From FRED: the prime rate, for the construction loan.
The county files are only downloaded when the county has posted newer sales. Everything here is a default the reader can change.
"""
import datetime as dt, io, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

OUT = sys.argv[1]; PATH = os.path.join(OUT, "pencil.json")
COUNTY = "https://datacatalog.cookcountyil.gov/"
SALES, PINS, HOUSES, CONDOS = "wvhk-k5uv", "pabr-t5kh", "x54s-btds", "3r7i-mrz4"
YEARS, LEAST = 2, 5            # years of sales to pool, and the fewest sales a neighborhood needs to get its own number
ONE_HOME = ["202", "203", "204", "205", "206", "207", "208", "209", "234", "278", "295"]     # houses and townhouses

def get(url, *args):
    return subprocess.run(["curl", "-sS", "-m", "300", "--retry", "3", "--fail", "-G", url, *args], capture_output=True, check=True).stdout

def table(name, **q):
    args = [x for k, v in {"limit": 1000000, **q}.items() for x in ("--data-urlencode", f"${k}={v}")]
    d = pd.read_csv(io.BytesIO(get(f"{COUNTY}resource/{name}.csv", *args)), dtype=str)
    d["pin"] = d.pin.str.zfill(14)
    return d

def neighborhoods(pins):
    """Community area of each parcel."""
    parts = [pins[i:i + 150] for i in range(0, len(pins), 150)]
    ask = lambda b: table(PINS, select="pin,chicago_community_area_num", where="pin in('" + "','".join(b) + "')")
    with ThreadPoolExecutor(4) as pool: d = pd.concat(pool.map(ask, parts))
    d = d[d.chicago_community_area_num.notna()].drop_duplicates("pin")
    return d.set_index("pin").chicago_community_area_num.astype(float).astype(int).astype(str)

def build():
    newest = json.loads(get(f"{COUNTY}resource/{SALES}.json", "--data-urlencode", "$select=max(sale_date) as d"))[0]["d"][:10]
    since = str(dt.date.fromisoformat(newest[:8] + "01") - dt.timedelta(days=365 * YEARS))
    built = int(since[:4]) - 2
    s = table(SALES, select="pin,class,sale_date,sale_price,doc_no,num_parcels_sale,sale_filter_same_sale_within_365,sale_filter_deed_type",
              where=f"sale_date>='{since}' and starts_with(township_code,'7') and sale_price>=10000")
    year = json.loads(get(f"{COUNTY}resource/{HOUSES}.json", "--data-urlencode", "$select=max(year) as y"))[0]["y"]
    new = f"char_yrblt>={built} and starts_with(township_code,'7') and year="
    h = table(HOUSES, select="pin,class,char_yrblt,char_bldg_sf", where=f"{new}{int(float(year))}")
    c = table(CONDOS, select="pin,class,char_yrblt,is_parking_space,is_common_area", where=f"{new}{int(float(year))}")
    if min(len(s), len(h), len(c)) < 500: raise SystemExit(f"County files look incomplete: {len(s)}, {len(h)}, {len(c)}")
    s = s[(s.sale_filter_same_sale_within_365 != "true") & (s.sale_filter_deed_type != "true")]
    s["price"] = s.sale_price.astype(float); s["n"] = pd.to_numeric(s.num_parcels_sale, errors="coerce").fillna(1)
    s["sold"] = s.sale_date.str[:4].astype(int)
    homes = pd.concat([h[h["class"].isin(ONE_HOME)].assign(kind="house", sf=h.char_bldg_sf.astype(float)),
                       c[(c.is_parking_space != "true") & (c.is_common_area != "true")].assign(kind="condo")]).drop_duplicates("pin")
    m = s.drop(columns="class").merge(homes[["pin", "kind", "sf", "char_yrblt"]], on="pin").drop_duplicates("doc_no")
    # A sale before the year the home was finished is usually the lot. A condo often sells with its parking space as a second parcel
    m = m[(m.sold >= m.char_yrblt.astype(float)) & (m.price >= 100000) & ((m.n <= 1) | ((m.n <= 3) & (m.kind == "condo")))]
    m = m[(m.kind == "condo") | (m.sf.between(800, 12000) & (m.price / m.sf).between(75, 1500))]
    lots = s[(s["class"] == "100") & (s.n <= 1)].drop_duplicates("doc_no").assign(kind="land")
    d = pd.concat([m, lots]); d["ca"] = d.pin.map(neighborhoods(d.pin.unique().tolist())); d = d[d.ca.notna()]
    def summary(g):
        r = {}
        for k, x in g.groupby("kind"):
            if len(x) < LEAST: continue
            r[k] = {"n": len(x), "price": int(round(x.price.median(), -3))}
            if k == "house": r[k]["sf"] = int(round(x.sf.median(), -1))
        return r
    names = json.load(open(os.path.join(OUT, "map", "chicago", "areas.json")))["ca_names"]
    hoods = {i: {"name": names[i], **summary(g)} for i, g in d.groupby("ca")}
    # The newest months are still being recorded, so say what the sales actually cover
    return {"since": str(d.sale_date.min())[:7], "through": str(d.sale_date.max())[:7], "city": summary(d),
            "hoods": dict(sorted(((i, h) for i, h in hoods.items() if len(h) > 1), key=lambda x: x[1]["name"]))}

old = json.load(open(PATH)) if os.path.exists(PATH) else {}
stamp = json.loads(get(f"{COUNTY}api/views/{SALES}.json"))["rowsUpdatedAt"]
new = {"stamp": stamp, **build()} if old.get("stamp") != stamp or "--force" in sys.argv else dict(old)
day, prime = get("https://fred.stlouisfed.org/graph/fredgraph.csv", "--data-urlencode", "id=DPRIME").decode().split()[-1].split(",")
new["prime"] = {"rate": float(prime), "date": day}
if old and old.get("prime", {}).get("rate") == new["prime"]["rate"]: new["prime"] = old["prime"]      # no daily commit for an unchanged rate
if new != old: json.dump(new, open(PATH, "w"), separators=(",", ":")); print("pencil: updated, sales", new["since"], "to", new["through"])
else: print("pencil: unchanged")
