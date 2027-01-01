"""Sure Thing heat map, affordability layer: typical property tax rate, home insurance and household income by place.

Usage: python3 heatmap_afford.py <outdir> <downloads dir>     (writes <outdir>/map/afford/*.json; needs pandas)

Run by hand once a year, after heatmap_yearly.py, when the Census posts a new 5-year survey (usually December or January).
Set ACS5 and ACS1 below, put these files in the downloads dir, run, and commit. It is not part of the daily job.
  www2.census.gov/programs-surveys/acs/summary_file/<ACS5>/table-based-SF/data/5YRData/acsdt5y<ACS5>-{b19001,b19013,b25077,b25103,b25141}.dat
  www2.census.gov/programs-surveys/acs/summary_file/<ACS1>/table-based-SF/data/1YRData/acsdt1y<ACS1>-{b19013,b25077,b25103,b25141}.dat

The page does the monthly math, so it always uses the newest home values and Freddie Mac's latest 30-year rate:
  all-in cost = mortgage payment (20% down, 30 years) + home value x county tax rate / 12 + county insurance / 12
  affordability = all-in cost x 12 / median household income
Tax rate = median property tax bill / median home value. Insurance = median yearly premium of owners with a mortgage.
Each figure covers five years, so it is moved up to ACS1 by how much its state's figure changed between the two surveys.
Income is the place's own. Taxes and insurance are the county's for ZIP codes, neighborhoods and tracts.
"""
import glob, json, os, sys
import numpy as np, pandas as pd
ACS5, ACS1 = 2024, 2025
MAP, SRC = os.path.join(sys.argv[1], "map"), sys.argv[2]; OUT = os.path.join(MAP, "afford"); os.makedirs(OUT, exist_ok=True)
load = lambda p: json.load(open(os.path.join(MAP, p)))
TOP = 8000      # the survey's last step is "$4,000 or more"; medians beyond it are estimated, up to this

def table(y, span, name):
    d = pd.read_csv(f"{SRC}/acsdt{span}y{y}-{name}.dat", sep="|", dtype={"GEO_ID": str}).set_index("GEO_ID")
    d = d[[c for c in d.columns if "_E" in c]].apply(pd.to_numeric, errors="coerce")
    return d.where(d >= 0)

def median(d, edges, least):
    """Median from counts by bracket, spread evenly within each bracket; past the last edge, a Pareto tail."""
    n = d.values.astype(float); tot = n.sum(1); cum = np.hstack([np.zeros((len(n), 1)), n.cumsum(1)]); out = np.full(len(n), np.nan)
    for i in np.flatnonzero(tot >= least):
        half = tot[i] / 2; k = np.searchsorted(cum[i], half, side="left") - 1; k = max(k, 0)
        if k < len(edges) - 1: out[i] = edges[k] + (half - cum[i][k]) / n[i][k] * (edges[k + 1] - edges[k])
        else:
            a, b = tot[i] - cum[i][-4], n[i][-1]      # owners above the edge three steps down, and above the last edge
            out[i] = edges[-1] * (b / half) ** (1 / max(np.log(a / b) / np.log(edges[-1] / edges[-4]), .5))
    return pd.Series(out, d.index)

def figures(y, span):
    ins = table(y, span, "b25141")[[f"B25141_E{i:03d}" for i in range(3, 15)]]
    return pd.DataFrame({"inc": table(y, span, "b19013").B19013_E001, "tax": table(y, span, "b25103").B25103_E001 / table(y, span, "b25077").B25077_E001 * 100,
                         "ins": median(ins, [0, 100, 300, 500, 800, 1000, 1500, 2000, 2500, 3000, 3500, 4000], 100 if span == 5 else 1)})

def level(d, prefix):
    s = d[d.index.str.startswith(prefix)].copy(); s.index = s.index.str.split("US").str[1]
    return s[~s.index.duplicated()]

def write(name, d, extra={}):
    o = {"years": f"{ACS5-4} to {ACS5}", "moved": ACS1, "ids": d.index.tolist(), "inc": [None if pd.isna(v) else int(round(v, -2)) for v in d.inc]}
    if "tax" in d: o["tax"] = [None if pd.isna(v) else round(float(v), 2) for v in d.tax]; o["ins"] = [None if pd.isna(v) else int(round(min(v, TOP), -1)) for v in d.ins]
    json.dump({**o, **extra}, open(f"{OUT}/{name}.json", "w"), separators=(",", ":")); print(name, len(d), "places;", d.describe().loc[["count", "min", "50%", "max"]].round(2).to_string().replace("\n", "\n   "))

five, one = figures(ACS5, 5), figures(ACS1, 1)
move = level(one, "0400000US") / level(five, "0400000US"); us = level(one, "0100000US") / level(five, "0100000US")
print("moved up by, US:", us.round(3).to_dict("records"), "\nstates:", move.describe().loc[["min", "50%", "max"]].round(3).to_string())

county = level(five, "0500000US"); county = county[county.index.str[:2] < "57"]
county = county * move.reindex(county.index.str[:2]).values
real = level(one, "0500000US").reindex(county.index)      # large counties have their own newer figures: how close did this get?
for c in county: e = (county[c] / real[c] - 1).dropna() * 100; print(f"  check on {len(e)} large counties, {c}: typically off {e.abs().median():.1f}%, leaning {e.median():+.1f}%")
write("county", county)
state = level(one, "0400000US"); write("state", state[state.index < "57"], {"us": {"inc": int(round(one.inc["0100000US"], -2)), "tax": round(float(one.tax["0100000US"]), 2), "ins": int(round(one.ins["0100000US"], -1))}})

def home(ids):      # a metro's state: the one its name lists first
    FIPS = dict(zip("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(), state.index.sort_values()))
    return FIPS
M = load("metro.json"); first = {i: home(0).get(n.split(", ")[-1].split("-")[0]) for i, n in zip(M["ids"], M["names"])}
metro = level(five, "310"); metro = metro[metro.index.isin(list(first))]
write("metro", metro * move.reindex([first[i] for i in metro.index]).values)

# ZIP codes: own income, and the county most of their homes are in
t = pd.concat([pd.DataFrame({k: d[k] for k in ("ids", "zip", "units")}) for d in (json.load(open(f)) for f in sorted(glob.glob(f"{MAP}/census/tract/*.json")))])
t["county"] = t.ids.str[:5]; owner = t.dropna(subset=["zip"]).groupby(["zip", "county"]).units.sum().reset_index().sort_values("units").drop_duplicates("zip", keep="last").set_index("zip").county
z = level(five, "860")[["inc"]]; z = z[z.index.isin(load("zip.json")["ids"])]; z["county"] = owner.reindex(z.index)
zs = z.index.to_series().map(dict(zip(load("zip.json")["ids"], load("zip.json")["names"]))).str[-2:].map(home(0))      # a few ZIP codes hold no tract's largest part
z["inc"] *= move.inc.reindex(z.county.str[:2].fillna(zs)).values
write("zip", z[["inc"]], {"county": [None if pd.isna(c) else c for c in z.county]})

# Chicago: tracts as surveyed; neighborhoods from their tracts' counts of households by income
A = load("chicago/areas.json"); up = move.inc["17"]; ids = load("chicago/tract.json")["ids"]; i5 = five.inc.reindex(["1400000US" + i for i in ids])
write("tract", pd.DataFrame({"inc": i5.values * up}, ids))
b = table(ACS5, 5, "b19001"); b = b.reindex(["1400000US" + i for i in A["tract_ca"]])[[f"B19001_E{i:03d}" for i in range(2, 18)]].fillna(0); edges = [0, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 100, 125, 150, 200]
m = lambda d: median(d, [e * 1000 for e in edges], 100)
ca = m(b.groupby(list(A["tract_ca"].values())).sum()); print("  check, Chicago city median from the same counts:", m(b.sum().to_frame().T).round(0).tolist(), "survey says", five.inc["1600000US1714000"])
write("ca", pd.DataFrame({"inc": ca * up}).reindex(load("chicago/ca.json")["ids"]))
