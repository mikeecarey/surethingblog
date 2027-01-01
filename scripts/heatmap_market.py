"""Sure Thing heat map, market layer: how tight housing is in every US state, metro, county and ZIP code.

Usage: python3 heatmap_market.py <outdir> [--force]    (writes <outdir>/map/*.json; needs pandas)

Sources: Realtor.com Residential Data Library (listings) and Zillow Research (home values, rents), both monthly.
The ZIP history files are about 1.3 GB together, so nothing is downloaded unless a source file is newer than the
copy we built from.

The score (0 to 100)
  Every reading is a 3-month average, compared with the same calendar month in every US county since 2018,
  weighted by homes for sale, so 50 is the typical American market for the time of year. Parts and weights
  are in PARTS. High = supply-constrained (too few homes); low = demand-constrained (too few buyers).

Estimated months of supply
  Homes for sale / homes that left the market in the month, where
  left the market = last month's listings + new listings - this month's listings.
  Some of those were withdrawn and not sold, so this runs lower than months of supply based on closed sales.
"""
import io, json, os, re, subprocess, sys, datetime as dt
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
import numpy as np, pandas as pd

BASE = "https://econdata.s3-us-west-2.amazonaws.com/Reports/"
FILES = {  # level: (core file, hotness file, key column, name column, fewest homes for sale to score)
    "us": ("Core/RDC_Inventory_Core_Metrics_Country_History.csv", None, "country", None, 0),
    "state": ("Core/RDC_Inventory_Core_Metrics_State_History.csv", None, "state_id", "state", 0),
    "metro": ("Core/RDC_Inventory_Core_Metrics_Metro_History.csv", "Hotness/RDC_Inventory_Hotness_Metrics_Metro_History.csv", "cbsa_code", "cbsa_title", 20),
    "county": ("Core/RDC_Inventory_Core_Metrics_County_History.csv", "Hotness/RDC_Inventory_Hotness_Metrics_County_History.csv", "county_fips", "county_name", 20),
    "zip": ("Core/RDC_Inventory_Core_Metrics_Zip_History.csv", "Hotness/RDC_Inventory_Hotness_Metrics_Zip_History.csv", "postal_code", "zip_name", 10),
}
CORE = ["month_date_yyyymm", "median_listing_price", "active_listing_count", "median_days_on_market", "new_listing_count",
        "price_reduced_share", "median_listing_price_per_square_foot", "total_listing_count", "total_listing_count_mm"]
VIEWS = "page_view_count_per_property_vs_us"
# part: (weight, sign); sign +1 means a higher reading is tighter
PARTS = {"mos": (.30, -1), "dom": (.20, -1), "hv_yoy": (.20, 1), "inv": (.10, -1), "views": (.10, 1), "cut": (.10, -1)}
STANDIN = {"hv_yoy": "px"}  # where Zillow has no home value, use the change in asking price per square foot
ZILLOW = "https://files.zillowstatic.com/research/public_csvs/"
ZHVI = "zhvi/{}_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv"
ZORI = "zori/{}_zori_uc_sfrcondomfr_sm_month.csv"
ZFILE = {"us": "Metro", "state": "State", "metro": "Metro", "county": "County", "zip": "Zip"}
PAST = {}
FIRST = 2018 * 12          # first month scored
ymi = lambda s: (s // 100) * 12 + s % 100 - 1
iso = lambda ym: f"{ym // 12}-{ym % 12 + 1:02d}"

def modified(path):
    h = subprocess.run(["curl", "-sSI", "-m", "60", "--retry", "3", "--fail", (BASE if path[0] in "CH" else ZILLOW) + path], capture_output=True, check=True, text=True).stdout
    return parsedate_to_datetime(re.findall(r"(?im)^last-modified: *(.+?)\s*$", h)[-1]).strftime("%Y-%m-%dT%H:%MZ")

def read(path, key, cols):
    """Stream a file from Realtor.com, or from HEATMAP_CACHE when set (for local work)."""
    cache = os.environ.get("HEATMAP_CACHE")
    local = cache and os.path.join(cache, os.path.basename(path))
    want = [c for c in [key] + cols if c]
    opts = dict(usecols=want, dtype={c: str for c in want if c not in CORE + [VIEWS]}, na_values=[""], keep_default_na=False)
    if local and os.path.exists(local): d = pd.read_csv(local, **opts)
    elif local and os.path.exists(local + ".gz"): d = pd.read_csv(local + ".gz", **opts)
    else:
        p = subprocess.Popen(["curl", "-sS", "--fail", BASE + path], stdout=subprocess.PIPE)
        d = pd.read_csv(p.stdout, **opts)
        if p.wait() != 0: raise SystemExit("Download failed: " + path)
    d["month_date_yyyymm"] = pd.to_numeric(d.month_date_yyyymm, errors="coerce")
    d = d[d.month_date_yyyymm.notna() & d[key].notna()].drop_duplicates([key, "month_date_yyyymm"])
    for c in d.columns:
        if c in CORE[1:] + [VIEWS]: d[c] = pd.to_numeric(d[c], errors="coerce").astype("float32")
    d["ym"] = ymi(d.month_date_yyyymm.astype(int))
    return d

def zillow(level, kind, titles):
    """Zillow's monthly values as a table: our id by month number."""
    path = kind.format(ZFILE[level]); cache = os.environ.get("HEATMAP_CACHE")
    local = cache and os.path.join(cache, os.path.basename(path))
    src = local if local and os.path.exists(local) else io.BytesIO(
        subprocess.run(["curl", "-sS", "-m", "600", "--retry", "3", "--fail", ZILLOW + path], capture_output=True, check=True).stdout)
    text = {c: str for c in ("RegionName", "StateName", "State", "StateCodeFIPS", "MunicipalCodeFIPS")}
    d = pd.read_csv(src, dtype=text, keep_default_na=False, na_values=[""])
    months = [c for c in d.columns if re.fullmatch(r"\d{4}-\d\d-\d\d", c)]
    if level == "us": d = d[d.RegionType == "country"]; key = pd.Series("United States", d.index)
    elif level == "state": key = d.RegionName.map({v: k for k, v in titles.items()})
    elif level == "zip": key = d.RegionName.str.zfill(5)
    elif level == "county": key = d.StateCodeFIPS.str.zfill(2) + d.MunicipalCodeFIPS.str.zfill(3)
    else:   # "Chicago, IL" against the census title "Chicago-Naperville-Elgin, IL-IN"
        short = {}
        for i, t in titles.items():
            place, _, st = t.rpartition(", ")
            short.setdefault(re.split(r"-|/", place)[0] + ", " + st.split("-")[0], i)
        key = d.RegionName.map(short)
    t = d.loc[key.notna(), months].astype("float32"); t.index = key[key.notna()]
    t.columns = [int(c[:4]) * 12 + int(c[5:7]) - 1 for c in months]; t = t[~t.index.duplicated()]
    if kind == ZHVI: PAST[level] = t      # every month, for past affordability
    return t[[c for c in t.columns if c >= 2016 * 12 + 11]]

def attach(o, t, name):
    """Add a Zillow level and its one-year change, waiting at most two months for Zillow to catch up."""
    t = t.reindex(columns=range(min(t.columns), o.ym.max() + 1)).ffill(axis=1, limit=2)
    yoy = (t / t.shift(12, axis=1) - 1) * 100
    idx = pd.MultiIndex.from_arrays([o.id, o.ym])
    o[name] = t.stack().reindex(idx).values
    o[name + "_yoy"] = yoy.stack().reindex(idx).values

def readings(level):
    core, hot, key, name, floor = FILES[level]
    d = read(core, key, CORE + ([name] if name else [])).sort_values([key, "ym"])
    last = d.total_listing_count / (1 + d.total_listing_count_mm)
    d["left"] = (last + d.new_listing_count - d.total_listing_count).clip(lower=0)
    d["views"] = np.nan
    if hot:
        h = read(hot, key, ["month_date_yyyymm", VIEWS])[[key, "ym", VIEWS]]
        d = d.drop(columns="views").merge(h.rename(columns={VIEWS: "views"}), on=[key, "ym"], how="left")
    # 3-month averages by calendar, so a gap in the data never stretches the window
    use = {"act": "active_listing_count", "left": "left", "dom": "median_days_on_market", "cut": "price_reduced_share",
           "ppsf": "median_listing_price_per_square_foot", "price": "median_listing_price", "views": "views", "new": "new_listing_count"}
    x = d[[key, "ym"] + list(use.values())].rename(columns={v: k for k, v in use.items()}).set_index([key, "ym"])
    tot, n = None, None
    for lag in range(3):
        y = x.copy(); y.index = pd.MultiIndex.from_arrays([x.index.get_level_values(0), x.index.get_level_values(1) + lag], names=[key, "ym"])
        y = y.reindex(x.index)
        tot = y.fillna(0) if tot is None else tot + y.fillna(0)
        n = y.notna().astype(int) if n is None else n + y.notna()
    o = (tot / n.where(n >= 2)).reset_index()
    o["mos"] = (o.act / o.left.where(o.left > 0)).clip(upper=24)
    o["cut"] *= 100
    def ago(col, months):
        p = o[[key, "ym", col]].copy(); p["ym"] += months
        return o[[key, "ym"]].merge(p, on=[key, "ym"], how="left")[col].values
    o["px"] = (o.ppsf / ago("ppsf", 12) - 1) * 100
    o["act_yoy"] = (o.act / ago("act", 12) - 1) * 100
    b = o[o.ym.between(2017 * 12, 2019 * 12 + 11)]
    b = b.assign(mo=b.ym % 12).groupby([key, "mo"]).act.agg(["mean", "count"])
    b = b["mean"].where(b["count"] >= 2)
    o["inv"] = (o.act / b.reindex(pd.MultiIndex.from_arrays([o[key], o.ym % 12])).values - 1) * 100
    o.loc[~np.isfinite(o.inv), "inv"] = np.nan
    o["raw"] = o[key].map(d.drop_duplicates(key, keep="last").set_index(key)[name]) if name else "United States"
    o = o.rename(columns={key: "id"})
    if level == "county": o["id"] = o.id.str.zfill(5)
    if level == "zip": o["id"] = o.id.str.zfill(5)
    if level == "us": o["id"] = "United States"
    titles = o.drop_duplicates("id").set_index("id").raw.to_dict()
    attach(o, zillow(level, ZHVI, titles), "hv")
    if level == "state": o["rent"] = o["rent_yoy"] = np.nan     # Zillow publishes no state rents
    else: attach(o, zillow(level, ZORI, titles), "rent")
    return o[(o.ym >= FIRST) & (o.act >= floor)].reset_index(drop=True)

class Yardstick:
    """Percentile of each reading against every county and year, for the same calendar month."""
    def __init__(self, ref):
        self.q = {}
        for part in list(PARTS) + list(STANDIN.values()):
            for mo in range(12):
                r = ref.loc[(ref.ym % 12 == mo) & ref[part].notna(), [part, "act"]].sort_values(part)
                w = r.act.cumsum().values - r.act.values / 2
                self.q[part, mo] = (r[part].values.astype(float), w / r.act.sum())
        raw = self.raw(ref)
        r = pd.DataFrame({"s": raw, "w": ref.act.values}).dropna().sort_values("s")
        self.total = (r.s.values, (r.w.cumsum().values - r.w.values / 2) / r.w.sum())
    def parts(self, d):
        out = pd.DataFrame(index=d.index)
        for part, (w, sign) in PARTS.items():
            v = np.full(len(d), np.nan)
            for use in [part] + ([STANDIN[part]] if part in STANDIN else []):
                for mo in range(12):
                    m = ((d.ym % 12 == mo) & d[use].notna()).values & np.isnan(v)
                    if m.any():
                        p = np.interp(d.loc[m, use].values, *self.q[use, mo])
                        v[m] = p if sign > 0 else 1 - p
            out[part] = v
        return out
    def raw(self, d):
        p = self.parts(d); w = np.array([PARTS[c][0] for c in p.columns])
        have = p.notna().values * w
        s = np.nansum(p.values * w, axis=1) / np.where(have.sum(1) > 0, have.sum(1), 1)
        # Months of supply, days on market and at least 60% of the weight must be there
        return np.where((have.sum(1) >= .6) & p.mos.notna() & p.dom.notna(), s, np.nan)
    def score(self, d): return np.interp(self.raw(d), *self.total) * 100

def col(s, nd):
    return [None if pd.isna(v) or np.isinf(v) else (int(round(v)) if nd == 0 else round(float(v), nd)) for v in s]

def title(level, raw):
    if level == "metro" or level == "state" or level == "us": return raw
    if not isinstance(raw, str): return ""
    place, _, st = raw.rpartition(", ")
    t = re.sub(r"[a-z]+('[a-z]+)?", lambda m: m.group(0).capitalize(), place)
    t = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), t)
    return f"{t}, {st.upper()}"

def write(path, obj):
    s = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    if os.path.exists(path) and open(path, encoding="utf-8").read() == s: return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(s)

COLS = {"score": 0, "mos": 1, "dom": 0, "px": 1, "inv": 0, "views": 2, "cut": 1, "act": 0, "act_yoy": 0, "price": 0,
        "hv": 0, "hv_yoy": 1, "rent": 0, "rent_yoy": 1}

def main():
    out = os.path.join(sys.argv[1], "map"); os.makedirs(out, exist_ok=True)
    stamp = os.path.join(out, "market_sources.json")
    now = {p: modified(p) for f in FILES.values() for p in f[:2] if p}
    now |= {p: modified(p) for p in {k.format(v) for k in (ZHVI, ZORI) for v in ZFILE.values()} if p != ZORI.format("State")}
    if os.path.exists(stamp) and "--force" not in sys.argv and json.load(open(stamp)) == now:
        print("market layer: source files unchanged"); return
    with ThreadPoolExecutor(3) as ex:
        R = dict(zip(FILES, ex.map(readings, FILES)))
    ruler = Yardstick(R["county"])
    month = max(R["county"].ym)
    if max(R["zip"].ym) != month or max(R["state"].ym) != month:
        raise SystemExit("Realtor.com files are on different months; trying again next run")
    for level, d in R.items():
        d["score"] = ruler.score(d)
        d = d[d.score.notna()]
        cur = d[d.ym == month].sort_values("id")
        parts = ruler.parts(cur)
        obj = {"month": iso(month), "ids": cur.id.tolist(), "names": [title(level, r) for r in cur.raw]}
        for c, nd in COLS.items(): obj[c] = col(cur[c], nd)
        obj["parts"] = {c: col(parts[c] * 100, 0) for c in PARTS}
        write(f"{out}/{level}.json", obj)
        # Score history: one reading a quarter, counting back from the newest month
        h = d[(month - d.ym) % 3 == 0]
        yms = sorted(h.ym.unique())
        t = h.pivot(index="id", columns="ym", values="score").reindex(columns=yms)
        t = t[t.index.isin(set(cur.id))]
        hist = {i: col(v, 0) for i, v in zip(t.index, t.values)}
        if level == "zip":   # split by the ZIP's first digit so a phone loads a tenth of it
            for dgt in "0123456789":
                write(f"{out}/hist/zip{dgt}.json", {"months": [iso(m) for m in yms], "score": {k: v for k, v in hist.items() if k[0] == dgt}})
        else:
            write(f"{out}/hist/{level}.json", {"months": [iso(m) for m in yms], "score": hist})
        print(level, len(cur), "scored", iso(month))
    try:      # the Affordability tab's past prices; the map itself doesn't depend on them
        import heatmap_past; heatmap_past.update(out, PAST)
    except Exception as e: print("past prices not updated:", repr(e)); raise
    finally: json.dump(now, open(stamp, "w"), indent=1)

if __name__ == "__main__": main()
