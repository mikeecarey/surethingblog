"""Sure Thing heat map, the incomes compared in the side panel: each ZIP code's city, and how nearby and city incomes moved since 2000.

Run by hand once a year, last, after heatmap_afford.py and heatmap_past.py --build (they rewrite the files this adds to):
  python3 heatmap_places.py <outdir> <downloads dir>     (needs pandas; same downloads as those two, plus
  zcta_place.txt: www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_place20_natl.txt)

Adds to afford/{zip,ca,tract}.json: city, the place each row is in, and cities, {place: [name, median household income, county]}.
  A ZIP code's city is the incorporated place its mailing name gives where that covers some of it, else one covering half its land.
  Income is the newest one-year survey where the city is large enough to have it, else the five-year one moved up as ZIP codes' are.
Adds to past/factors.json: cities {place: [3 pct]}, a city's income relative to its county's at each anchor against now, and near
  under zip and ca, and tract_near: the same for the circle around each place, the average of the ZIP codes in it weighted by people.
"""
import json, os, re, sys
import numpy as np, pandas as pd
import heatmap_past as P
out, src = f"{sys.argv[1]}/map", sys.argv[2]; H = f"{src}/hist"; load = P.load
A = {lv: load(f"{out}/afford/{lv}.json") for lv in ("zip", "ca", "tract", "county")}; F = load(f"{out}/past/factors.json"); year = A["county"]["moved"]
tab = lambda p: pd.read_csv(p, sep="|", dtype={"GEO_ID": str}).set_index("GEO_ID").iloc[:, 0].pipe(pd.to_numeric, errors="coerce").pipe(lambda d: d.where(d > 0))

# Which city
x = pd.read_csv(f"{src}/zcta_place.txt", sep="|", dtype=str, encoding="utf-8-sig"); x = x[x.GEOID_ZCTA5_20.notna() & x.CLASSFP_PLACE_20.fillna("").str.startswith("C")]
x = pd.DataFrame({"zip": x.GEOID_ZCTA5_20, "place": x.GEOID_PLACE_20, "name": x.NAMELSAD_PLACE_20, "share": x.AREALAND_PART.astype(float) / x.AREALAND_ZCTA5_20.astype(float)})
plain = lambda n: re.sub(r" (city|town|village|borough|municipality|metropolitan government|consolidated government|unified government|urban county)?( \(balance\))?$", "", n)
Z = load(f"{out}/zip.json"); mail = {z: n.rsplit(", ", 1)[0].lower() for z, n in zip(Z["ids"], Z["names"])}
x["hit"] = [plain(n).lower() == mail.get(z) for n, z in zip(x.name, x.zip)]; x = x[((x.hit) & (x.share > .02)) | (x.share >= .5)].sort_values(["hit", "share"]).drop_duplicates("zip", keep="last").set_index("zip")
five, one = tab(f"{src}/acsdt5y{year - 1}-b19013.dat"), tab(f"{src}/acsdt1y{year}-b19013.dat"); last = tab(f"{src}/acsdt1y{year - 1}-b19013.dat")
zi = pd.Series(A["zip"]["inc"], A["zip"]["ids"], dtype=float); move = (zi / five.reindex(["8600000US" + "" + i for i in zi.index]).values).groupby([c[:2] if c else "" for c in A["zip"]["county"]]).median()      # what the ZIP codes of each state were moved up by
if move.isna().all(): move = (zi / five.reindex(["860Z200US" + i for i in zi.index]).values).groupby([c[:2] if c else "" for c in A["zip"]["county"]]).median()
county = dict(zip(A["zip"]["ids"], A["zip"]["county"])); homes = x[x.index.isin(zi.index)].assign(county=lambda d: d.index.map(county)).dropna(subset=["county"])
own = homes.groupby("place").county.agg(lambda c: c.value_counts().index[0]); full = homes.drop_duplicates("place").set_index("place").name
def titled(n):
    m = re.match(r"^(.*) (city|town|village|borough)$", n); return f"{m[2].capitalize()} of {m[1]}" if m else plain(n)
cities = {}
for p in own.index:
    v = one.get("1600000US" + p, np.nan); v = v if np.isfinite(v) else five.get("1600000US" + p, np.nan) * move.get(p[:2], np.nan)
    if np.isfinite(v): cities[p] = [titled(full[p]), int(round(v, -2)), own[p]]
cities["1714000"][2] = "17031"; spots = homes.place.reindex(zi.index); A["zip"]["city"] = [p if p in cities else None for p in spots]; A["zip"]["cities"] = cities
for lv in ("ca", "tract"): A[lv]["city"] = ["1714000"] * len(A[lv]["ids"]); A[lv]["cities"] = {"1714000": cities["1714000"]}
print(f"ZIP codes with a city: {sum(c is not None for c in A['zip']['city'])} of {len(zi)}, {len(cities)} cities; moved up by state, median {move.median():.3f}")

# City incomes in 2000, 2008-12 and 2015-19, each against its county then, compared with now
c00 = P.sf3(f"{H}/sf3", "us", {"00006": {"inc": 82}}, ("050", "160")); c00["id"] = np.where(c00.lv == "160", "160" + c00.st + c00.place, "050" + c00.st + c00.co); c00 = c00.drop_duplicates("id").set_index("id").inc
import glob
a12 = P.acs12(H, sorted(glob.glob(f"{H}/a12/st/g20125*.csv")) + [f"{H}/a12/ilg.csv"], {"0058": {"inc": 177}}, ("050", "160")).inc; a12.index = [i[:3] + i.split("US")[1] for i in a12.index]
def short(d): d = d[d.index.str[:9].isin(["0500000US", "1600000US"])]; return d.set_axis(d.index.str[:3] + d.index.str[9:])
S = [s[~s.index.duplicated()].where(lambda v: v > 0) for s in (c00, a12, short(tab(f"{H}/p19/b19013.dat")), short(five))]; miss = [0] * 3; rel = {}
for p, (_, _, c) in cities.items():
    r = np.array([s.get("160" + p, np.nan) / s.get("050" + c, np.nan) for s in S]); r = r / r[3]; miss = [m + (not np.isfinite(v)) for m, v in zip(miss, r)]; r = np.clip(r, .5, 2)
    for j in (2, 1, 0): r[j] = r[j] if np.isfinite(r[j]) else (r[j + 1] if np.isfinite(r[j + 1]) else 1)
    rel[p] = [int(round(v * 100)) for v in r[:3]]
F["cities"] = rel; print("cities without an income in 2000, 2008-12, 2015-19:", miss, "Chicago:", cities["1714000"], rel["1714000"], [s["1601714000"] for s in S])

# The circle around each place
pop = tab(f"{src}/acsdt5y{year - 1}-b01003.dat"); g = pd.read_csv(f"{src}/gaz.zip", sep="\t", dtype={"GEOID": str}).rename(columns=str.strip).set_index("GEOID").reindex(zi.index)
ppl = pop.reindex(["860Z200US" + i for i in zi.index]).fillna(pd.Series(pop.reindex(["8600000US" + i for i in zi.index]).values, ["860Z200US" + i for i in zi.index])).values
xs = F["anchors"]; ids = A["county"]["ids"]; I = {i: np.interp(np.array(xs) + .0, F["years"] + [F["base"]], F["county"]["inc"][k] + [100]) / 100 for k, i in enumerate(ids)}
w = np.nan_to_num(ppl * zi.values); mine = np.array([I.get(c, [np.nan] * 3) for c in A["zip"]["county"]]); then = np.array(F["zip"]["rel"]) / 100 * mine; ok = (w > 0) & np.isfinite(then).all(1) & g.INTPTLAT.notna().values
la, lo = np.radians(g.INTPTLAT.values[ok].astype(float)), np.radians(g.INTPTLONG.values[ok].astype(float)); W, T = w[ok], then[ok]
def circle(lat, lon, miles, base):
    o = []
    for a, b, m, c in zip(np.radians(lat), np.radians(lon), miles, base):
        if m is None or not np.isfinite(a) or not np.isfinite(c).all(): o.append(None); continue
        d = 2 * 3959 * np.arcsin(np.sqrt(np.sin((la - a) / 2) ** 2 + np.cos(a) * np.cos(la) * np.sin((lo - b) / 2) ** 2)); i = d <= max(m, d.min() + .01); o.append([int(round(100 * v)) for v in np.average(T[i], axis=0, weights=W[i]) / c])
    return o
F["zip"]["near"] = circle(g.INTPTLAT.values.astype(float), g.INTPTLONG.values.astype(float), A["zip"]["miles"], mine)
cen = pd.read_csv(f"{src}/cenpop.txt", dtype=str, encoding="utf-8-sig"); cen.index = cen.STATEFP + cen.COUNTYFP + cen.TRACTCE; cen = cen[["LATITUDE", "LONGITUDE", "POPULATION"]].astype(float); where = load(f"{out}/chicago/areas.json")["tract_ca"]
t = cen.reindex(list(where)).assign(ca=list(where.values())); mid = t.groupby("ca")[["LATITUDE", "LONGITUDE"]].mean().reindex(A["ca"]["ids"]); tr = cen.reindex(A["tract"]["ids"])
F["ca"]["near"] = circle(mid.LATITUDE.values, mid.LONGITUDE.values, A["ca"]["miles"], [I["17031"]] * 77); F["tract_near"] = circle(tr.LATITUDE.values, tr.LONGITUDE.values, A["tract"]["miles"], [I["17031"]] * len(tr))
n = dict(zip(A["ca"]["ids"], F["ca"]["near"])); print("nearby, against Cook County: Logan Square", n["22"], "Austin", n["25"], "Chatham", n["44"], "| ZIP codes without:", sum(v is None for v in F["zip"]["near"]))
for lv in ("zip", "ca", "tract"): P.save(f"{out}/afford/{lv}.json", A[lv])
P.save(f"{out}/past/factors.json", F)
