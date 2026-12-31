"""Sure Thing heat map, yearly layer: Census vacancy, homes added, values and rents, down to census tract.

Usage: python3 heatmap_yearly.py <outdir> <downloads dir>     (writes <outdir>/map/census/*.json; needs pandas)

Run by hand once a year, when the Census Bureau posts a new 5-year American Community Survey (usually December
or January). Set NEW below, put these files in the downloads dir, run, and commit. It is not part of the daily job.
  www2.census.gov/programs-surveys/acs/summary_file/<NEW>/table-based-SF/data/5YRData/acsdt5y<NEW>-{b25002,b25004,b25064,b25077}.dat
  www2.census.gov/programs-surveys/acs/summary_file/2019/prototype/5YRData/acsdt5y2019-{b25002,b25004,b25064,b25077}.dat
  www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_tract20_natl.txt
  www2.census.gov/geo/docs/maps-data/data/rel2020/tract/tab20_tract20_tract10_natl.txt
"""
import json, os, sys
import numpy as np, pandas as pd
NEW, OLD = 2024, 2019
OUT, SRC = os.path.join(sys.argv[1], "map", "census"), sys.argv[2]
LEVELS = {"state": "0400000US", "metro": "310", "county": "0500000US", "zip": "860", "tract": "1400000US", "bg": "1500000US17031"}

def table(year, name, cols):
    d = pd.read_csv(f"{SRC}/acsdt5y{year}-{name}.dat", sep="|", usecols=["GEO_ID"] + list(cols), dtype={"GEO_ID": str})
    return d.set_index("GEO_ID").rename(columns=cols).apply(pd.to_numeric, errors="coerce").where(lambda x: x >= 0)

def year(y):
    d = table(y, "b25002", {"B25002_E001": "units", "B25002_E002": "occ"})
    d = d.join(table(y, "b25004", {"B25004_E002": "forrent", "B25004_E004": "forsale"}))
    d = d.join(table(y, "b25077", {"B25077_E001": "value"})).join(table(y, "b25064", {"B25064_E001": "rent"}))
    d["avail"] = d.forrent + d.forsale
    return d

def level(d, prefix):
    s = d[d.index.str.startswith(prefix)].copy()
    s.index = s.index.str.split("US").str[1]
    return s[~s.index.duplicated()]

def old_in_new_tracts(old):
    """Put 2010-boundary tracts onto today's: counts split by land area, medians averaged by the homes that moved."""
    r = pd.read_csv(f"{SRC}/tab20_tract20_tract10_natl.txt", sep="|", dtype=str, encoding="utf-8-sig",
                    usecols=["GEOID_TRACT_20", "GEOID_TRACT_10", "AREALAND_TRACT_10", "AREALAND_PART"])
    part, whole = r.AREALAND_PART.astype(float), r.AREALAND_TRACT_10.astype(float)
    r["share"] = (part / whole.where(whole > 0)).fillna(0)
    r = r[r.share > .005].join(old, on="GEOID_TRACT_10")
    out = pd.DataFrame({"units": (r.units * r.share).groupby(r.GEOID_TRACT_20).sum(min_count=1)})
    for c in ("value", "rent"):
        w = (r.units * r.share).where(r[c].notna())
        out[c] = (r[c] * w).groupby(r.GEOID_TRACT_20).sum(min_count=1) / w.groupby(r.GEOID_TRACT_20).sum()
    return out

def rank(s, sign=1):
    p = s.rank(pct=True) * 100
    return p if sign > 0 else 100 - p

def lst(s, nd):
    return [None if not np.isfinite(v) else (int(round(v)) if nd == 0 else round(float(v), nd)) for v in s.astype(float)]

def write(name, d, cols, extra={}):
    os.makedirs(os.path.dirname(f"{OUT}/{name}"), exist_ok=True)
    o = {"years": f"{NEW-4} to {NEW}", "before": f"{OLD-4} to {OLD}", "ids": d.index.tolist()}
    for c, nd in cols.items(): o[c] = lst(d[c], nd)
    for k in extra: o[k] = [None if pd.isna(v) else v for v in d[k]]
    json.dump(o, open(f"{OUT}/{name}.json", "w"), separators=(",", ":"))

new, old = year(NEW), year(OLD)
for name, prefix in LEVELS.items():
    d = level(new, prefix)
    if name in ("metro", "zip"): d = d[d.index.str.len() == 5]
    if name != "bg": d = d[(d.index.str[:2] < "57") | (name in ("metro", "zip"))]
    d = d[d.units > 0]
    # Too few homes sampled for a vacancy rate to mean anything
    d["vac"] = (d.avail / d.units * 100).where(d.units >= 100)
    if name == "bg":
        write("bg17031", d, {"units": 0, "vac": 1, "value": 0, "rent": 0}); continue
    b = old_in_new_tracts(level(old, prefix)) if name == "tract" else level(old, prefix)
    b = b.reindex(d.index)
    for c, k in (("units", "grow"), ("value", "value5"), ("rent", "rent5")):
        d[k] = (d[c] / b[c].where(b[c] > 0) - 1) * 100
        d.loc[d.units < 100, k] = np.nan
    # A redrawn tract can look as if it doubled overnight; leave those blank
    d["grow"] = d.grow.where(d.grow.between(-30, 100))
    if name != "tract":
        write(name, d, {"units": 0, "vac": 1, "grow": 1}); print(name, len(d)); continue
    # Tract signal: how tight the tract looks among all US tracts (vacancy half, value growth and rent growth a quarter each)
    p = pd.DataFrame({"vac": rank(d.vac, -1), "value5": rank(d.value5), "rent5": rank(d.rent5)}); w = np.array([.5, .25, .25])
    have = p.notna().values * w
    d["loc"] = np.where(p.vac.notna() & (have.sum(1) >= .7), np.nansum(p.values * w, axis=1) / np.where(have.sum(1) > 0, have.sum(1), 1), np.nan)
    z = pd.read_csv(f"{SRC}/tab20_zcta520_tract20_natl.txt", sep="|", dtype=str, encoding="utf-8-sig",
                    usecols=["GEOID_ZCTA5_20", "GEOID_TRACT_20", "AREALAND_PART"]).dropna(subset=["GEOID_ZCTA5_20"])
    z["a"] = z.AREALAND_PART.astype(float)
    d["zip"] = z.sort_values("a").drop_duplicates("GEOID_TRACT_20", keep="last").set_index("GEOID_TRACT_20").GEOID_ZCTA5_20.reindex(d.index)
    for st, g in d.groupby(d.index.str[:2]):
        write(f"tract/{st}", g, {"units": 0, "vac": 1, "grow": 1, "value": 0, "value5": 0, "rent": 0, "rent5": 0, "loc": 0}, ["zip"])
    print(name, len(d), d[["vac", "grow", "value5", "rent5", "loc"]].describe().round(1).to_string())
