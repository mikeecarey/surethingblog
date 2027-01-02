"""Sure Thing heat map, affordability layer: typical property tax rate, home insurance, HOA fees and household income by place.

Usage: python3 heatmap_afford.py <outdir> <downloads dir>     (writes <outdir>/map/afford/*.json; needs pandas)

Run by hand once a year, after heatmap_yearly.py, when the Census posts a new 5-year survey (usually December or January).
Set ACS5 and ACS1 below, put these files in the downloads dir, run, and commit. It is not part of the daily job.
  www2.census.gov/programs-surveys/acs/summary_file/<ACS5>/table-based-SF/data/5YRData/acsdt5y<ACS5>-{b01003,b19001,b19013,b25077,b25103,b25141}.dat
  www2.census.gov/programs-surveys/acs/summary_file/<ACS1>/table-based-SF/data/1YRData/acsdt1y<ACS1>-{b19013,b25077,b25103,b25141,b25142,b25143}.dat
  the same b25142 and b25143 files for the year before ACS1
  www2.census.gov/programs-surveys/acs/data/pums/<ACS5>/5-Year/csv_hus.zip      (1 GB; leave it zipped)
  www2.census.gov/geo/docs/reference/cenpop2020/tract/CenPop2020_Mean_TR.txt      (save as cenpop.txt: where people live in each tract)
  www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_zcta_national.zip      (save as gaz.zip)
  raw.githubusercontent.com/benkeys/insurance_data/main/data/{All-county,All-state}.csv      (Keys and Mulder, NBER 32579)
  www2.census.gov/geo/docs/maps-data/data/rel2020/2020_Census_Tract_to_2020_PUMA.txt

The page does the monthly math, so it always uses the newest home values and Freddie Mac's latest 30-year rate:
  all-in cost = mortgage payment (20% down, 30 years) + home value x county tax rate / 12 + county insurance / 12 + HOA fees
  affordability = all-in cost x 12 / median household income
Tax rate = median property tax bill / median home value. Insurance = median yearly premium of owners with a mortgage.
Each figure covers five years, so it is moved up to ACS1 by how much its state's figure changed between the two surveys.
Insurance then gets three more steps, because premiums have jumped unevenly. (1) Where over 20% of owners pay $4,000 or
more, the county's figure also moves by how much faster or slower premiums rose there than in its state, from mortgage
escrow payments through 2024 (Keys and Mulder). Only the change is used: escrow levels run about 30% higher, since they
leave out condos and can include flood insurance. (2) Counties of 65,000 or more have their own ACS1 median, averaged in by
how many homes stand behind it. (3) The page moves it from ACS1 to now with the producer price index for home insurance.
Florida is the exception: its regulator publishes what insurers actually charge by county, so that replaces the survey.
scripts/florida_insurance.csv holds the average yearly premium on policies in force, for houses and for condos, from the
table by county in the newest Property Insurance Stability Report (floir.gov, every January 1 and July 1; update it and
FLORIDA below together). Houses and condos are mixed by each county's condo share, and the average is turned into a median
with the county's ratio of the two in the escrow records.
HOA fees = share of homes that pay an HOA or condo fee x the typical fee among those that do, so it is an average over
all homes. The survey asked about condo fees only until 2024, when it added HOA fees, so older years are not used for the
share. Large places have their own published figures (two years pooled). Others, and ZIP codes, use the survey records for
their Census district (about 100,000 people or more). In Chicago the share is the condo share of recorded sales, added by
heatmap_chicago.py, since those same sales set the price; only the typical fee comes from here.
Income is the place's own. The side panel also shows two wider ones for ZIP codes, neighborhoods and tracts: the median
in a circle around the place, widened until it holds 500,000 people or reaches 30 miles, and the metro area's. Taxes and insurance are the county's for ZIP codes, neighborhoods and tracts.
"""
import glob, json, os, sys, zipfile
import numpy as np, pandas as pd
ACS5, ACS1 = 2024, 2025
FLORIDA = "2026-03-01"      # month of the premiums in florida_insurance.csv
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

# HOA and condo fees. pay: percent of homes with a fee; fee: median monthly fee among them
def published(y):
    c, m = table(y, 1, "b25142"), table(y, 1, "b25143").B25143_E001
    return pd.DataFrame({"n": c.B25142_E001, "k": c.B25142_E002}).join(m.rename("fee"))
new, old = published(ACS1), published(ACS1 - 1)
US = "0100000US"; lift = new.fee[US] / old.fee[US]; grew = (new.k[US] / new.n[US]) / (old.k[US] / old.n[US])
both = pd.DataFrame({"pay": (new.k.add(old.k, fill_value=0)) / (new.n.add(old.n, fill_value=0)) * 100, "fee": pd.concat([new.fee, old.fee * lift], axis=1).mean(axis=1)})
both.loc[US] = [new.k[US] / new.n[US] * 100, new.fee[US]]

def records():
    z = zipfile.ZipFile(f"{SRC}/csv_hus.zip"); out = []
    for f in z.namelist():
        if not f.endswith(".csv"): continue
        for d in pd.read_csv(z.open(f), usecols=["SERIALNO", "STATE", "PUMA", "ADJHSG", "WGTP", "CONP", "TEN"], dtype={"SERIALNO": str, "STATE": str, "PUMA": str}, chunksize=500000):
            d = d[d.TEN.isin([1, 2])]; out.append(pd.DataFrame({"y": d.SERIALNO.str[:4].astype(int), "st": d.STATE, "q": d.STATE + d.PUMA.str.zfill(5), "w": d.WGTP, "fee": d.CONP * d.ADJHSG / 1e6}))
    return pd.concat(out)
def wmed(d):
    d = d.sort_values("fee"); return float(np.interp(.5 * d.w.sum(), d.w.cumsum() - d.w / 2, d.fee)) if len(d) else np.nan
R = records(); last = R[R.y == ACS5]; paid = last[last.fee > 0]
st = pd.DataFrame({"fee": paid.groupby("st")[["fee", "w"]].apply(wmed)})
D = pd.DataFrame({"n": last.groupby("q").w.sum(), "k": paid.groupby("q").w.sum(), "asked": paid.groupby("q").size(), "fee": paid.groupby("q")[["fee", "w"]].apply(wmed)}).fillna({"k": 0, "asked": 0})
base_fee = st.fee.reindex(D.index.str[:2]).values      # few homes with a fee: lean on the state's typical fee
D["fee"] = (D.fee.fillna(0) * D.asked + base_fee * 20) / (D.asked + 20) * lift; D["pay"] = (D.k / D.n * 100 * grew).clip(upper=100)
x = pd.read_csv(f"{SRC}/2020_Census_Tract_to_2020_PUMA.txt", dtype=str, encoding="utf-8-sig")
# Connecticut renumbered its counties after 2020; its tract numbers are unique in the state, so match on those
key = lambda i: "09" + i[5:] if i[:2] == "09" else i
puma = pd.Series((x.STATEFP + x.PUMA5CE).values, (x.STATEFP + x.COUNTYFP + x.TRACTCE).map(key)); puma = puma[~puma.index.duplicated()]
T = level(table(ACS5, 5, "b25141")[["B25141_E001"]], "1400000US").rename(columns={"B25141_E001": "own"}); T["q"] = puma.reindex(T.index.map(key)).values; T["own"] = T.own.fillna(0) + .01
print("tracts without a district:", T[T.q.isna()].index.str[:2].value_counts().to_dict(), "| districts without records:", sorted(set(T.q.dropna()) - set(D.index))[:9])
def blend(group):
    """A place's share and fee from its districts, weighted by where its homeowners live."""
    d = pd.DataFrame({"g": group, "w": T.own, "pay": D.pay.reindex(T.q).values, "fee": D.fee.reindex(T.q).values}, T.index).dropna()
    d["k"] = d.w * d.pay; d["f"] = d.k * d.fee; s = d.groupby("g")[["w", "k", "f"]].sum()
    return pd.DataFrame({"pay": s.k / s.w, "fee": s.f / s.k})
def fees(prefix, ids, near):
    o = level(both, prefix); o = o[o.notna().all(axis=1)].reindex(ids); far = near.reindex(ids); e = (o.pay * o.fee / 100 - far.pay * far.fee / 100).dropna()
    print(f"  check, {prefix}: {int(o.pay.notna().sum())} of {len(ids)} published; district estimate is typically ${e.abs().median():.0f} a month off, leaning ${-e.median():+.0f}; missing {int(o.fillna(far).pay.isna().sum())}")
    return o.pay.where(o.fee.notna()).fillna(far.pay), o.fee.fillna(far.fee)

def write(name, d, extra={}):
    o = {"years": f"{ACS5-4} to {ACS5}", "moved": ACS1, "ids": d.index.tolist(), "inc": [None if pd.isna(v) else int(round(v, -2)) for v in d.inc]}
    if "tax" in d: o["tax"] = [None if pd.isna(v) else round(float(v), 2) for v in d.tax]; o["ins"] = [None if pd.isna(v) else int(round(min(v, TOP), -1)) for v in d.ins]
    if "pay" in d: o["pay"] = [None if pd.isna(v) else round(float(v), 1) for v in d.pay]
    if "fee" in d: o["fee"] = [None if pd.isna(v) else int(round(v)) for v in d.fee]
    json.dump({**o, **extra}, open(f"{OUT}/{name}.json", "w"), separators=(",", ":"))
    print(name, len(d), "places;", d.describe().loc[["count", "min", "50%", "max"]].round(2).to_string().replace("\n", "\n   "))

five, one = figures(ACS5, 5), figures(ACS1, 1)
move = level(one, "0400000US") / level(five, "0400000US"); us = level(one, "0100000US") / level(five, "0100000US")
print("moved up by, US:", us.round(3).to_dict("records"), "\nstates:", move.describe().loc[["min", "50%", "max"]].round(3).to_string())

county = level(five, "0500000US"); county = county[county.index.str[:2] < "57"]
county = county * move.reindex(county.index.str[:2]).values
real = level(one, "0500000US").reindex(county.index)      # large counties have their own newer figures: how close did this get?
for c in county: e = (county[c] / real[c] - 1).dropna() * 100; print(f"  check on {len(e)} large counties, {c}: typically off {e.abs().median():.1f}%, leaning {e.median():+.1f}%")
county["pay"], county["fee"] = fees("0500000US", county.index, blend(T.index.str[:5]))
K, KS = (pd.read_csv(f"{SRC}/All-{x}.csv", dtype={"county_FIPS": str, "state_FIPS": str}) for x in ("county", "state"))
def rise(d, c):      # newest year against the survey's five-year average
    p = d.drop_duplicates([c, "year"]).pivot_table(index=c, columns="year", values="median_premium"); p = p[[y for y in range(ACS5 - 4, ACS5 + 1) if y in p]].dropna()
    return p[p.columns[-1]] / p.mean(axis=1)
K["county_FIPS"] = K.county_FIPS.str.zfill(5); kc, ks = rise(K, "county_FIPS"), rise(KS, "state_FIPS")
faster = (kc / ks.reindex(kc.index.str[:2]).values).reindex(county.index)
i5, i1 = (level(table(y, n, "b25141"), "0500000US").reindex(county.index) for y, n in ((ACS5, 5), (ACS1, 1)))
steep = (i5.B25141_E014 / i5.B25141_E002 > .2) & faster.notna(); was = county.ins.copy()
county["ins"] = county.ins * faster.where(steep, 1)
def settle(est, own, homes):      # about 1% of homes are surveyed a year; the estimate alone is typically 6% off
    w = (.06 ** 2 / (.06 ** 2 + .88 ** 2 / (homes * .01))).where(own.notna(), 0).fillna(0)
    return np.exp(np.log(est) * (1 - w) + np.log(own.fillna(est)) * w), w
county["ins"], w = settle(county.ins, real.ins, i1.B25141_E002)
county.loc[was.isna(), "ins"] = real.ins
print(f"  insurance: {int(steep.sum())} counties moved by local escrow growth, {int((w > 0).sum())} by their own newer survey (weight {w[w > 0].median():.2f})")
# Florida: premiums charged, stepped back to the survey's year because the page moves every figure from there to now
px = pd.DataFrame(json.load(open(os.path.join(sys.argv[1], "insurance.json")))["rows"]).set_index("date")["index"]
back = px[(px.index >= f"{ACS1 - 1}-07") & (px.index < f"{ACS1}-07")].mean() / px[FLORIDA]
fl = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "florida_insurance.csv"), dtype={"county": str}).set_index("county")
early = R[R.y < 2024]; cs = early[early.fee > 0].groupby("q").w.sum() / early.groupby("q").w.sum()      # until 2024 the survey asked about condo fees only
q = pd.DataFrame({"g": T.index.str[:5], "w": T.own, "c": cs.reindex(T.q).fillna(0).values}, T.index); q = q[q.g.str[:2] == "12"]; cs = (q.w * q.c).groupby(q.g).sum() / q.w.groupby(q.g).sum()
last_k = K[K.year == K.year.max()].drop_duplicates("county_FIPS").set_index("county_FIPS"); mid_avg = (last_k.median_premium / last_k.mean_premium).reindex(fl.index); mid_avg = mid_avg.fillna(mid_avg.median())
fl["share"] = cs.reindex(fl.index); fl["typical"] = (fl.homeowners * (1 - fl.share) + fl.condo.fillna(fl.homeowners * .4) * fl.share) * mid_avg
was = county.ins.reindex(fl.index); county.loc[fl.index, "ins"] = fl.typical * back; e = (fl.typical * back / was - 1) * 100
print(f"  Florida: {len(fl)} counties on the regulator's premiums, typically {e.median():+.0f}% against the survey ({e.min():+.0f}% to {e.max():+.0f}%)\n", fl.assign(was=was / back).loc[["12086", "12011", "12099", "12057", "12095", "12001", "12021", "12087"]].round(2).to_string())
owners = T.own.groupby(T.index.str[:5]).sum()
def florida(cs): w = owners.reindex(cs); return float((county.ins.reindex(cs) * w).sum() / w.sum())
write("county", county)
state = level(one, "0400000US"); state["pay"], state["fee"] = fees("0400000US", state.index, blend(T.index.str[:2])); state.loc["12", "ins"] = florida(fl.index); write("state", state[state.index < "57"], {"us": {"inc": int(round(one.inc["0100000US"], -2)), "tax": round(float(one.tax["0100000US"]), 2), "ins": int(round(one.ins["0100000US"], -1)), "pay": round(float(both.pay[US]), 1), "fee": int(both.fee[US])}})

def home(ids):      # a metro's state: the one its name lists first
    FIPS = dict(zip("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(), state.index.sort_values()))
    return FIPS
M = load("metro.json"); first = {i: home(0).get(n.split(", ")[-1].split("-")[0]) for i, n in zip(M["ids"], M["names"])}
metro = level(five, "310"); metro = metro[metro.index.isin(list(first))]
metro = metro * move.reindex([first[i] for i in metro.index]).values
inside = {c: m for m, cs in load("geo/metro_counties.json").items() for c in cs}
metro["pay"], metro["fee"] = fees("310", metro.index, blend(T.index.str[:5].map(inside)))
metro["ins"], w = settle(metro.ins, level(one, "310").ins.reindex(metro.index), level(table(ACS1, 1, "b25141"), "310").B25141_E002.reindex(metro.index))
for i, cs in load("geo/metro_counties.json").items():
    if i in metro.index and all(c[:2] == "12" for c in cs): metro.loc[i, "ins"] = florida(cs)
write("metro", metro)

# Income nearby: pool the counts of households by income in every tract whose people are, on average, inside the circle
PEOPLE, FAR = 500000, 30
EDGES = [e * 1000 for e in (0, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 100, 125, 150, 200)]
by_inc = level(table(ACS5, 5, "b19001"), "1400000US")[[f"B19001_E{i:03d}" for i in range(2, 18)]].fillna(0)
g = pd.read_csv(f"{SRC}/cenpop.txt", dtype=str, encoding="utf-8-sig"); g.index = (g.STATEFP + g.COUNTYFP + g.TRACTCE).map(key); g = g[~g.index.duplicated()]
spot = g[["LATITUDE", "LONGITUDE"]].astype(float).set_axis(["lat", "lon"], axis=1).reindex(by_inc.index.map(key)).set_axis(by_inc.index)
pop = level(table(ACS5, 5, "b01003"), "1400000US").B01003_E001.reindex(by_inc.index).fillna(0); ok = spot.lat.notna() & (pop > 0) & (by_inc.index.str[:2] < "57")
print("people in tracts without a location:", int(pop[spot.lat.isna()].sum()))
TR = {"lat": np.radians(spot.lat[ok].values), "lon": np.radians(spot.lon[ok].values), "pop": pop[ok].values, "n": by_inc[ok].values}
up_st = move.inc.reindex(by_inc.index[ok].str[:2]).values; minc = metro.inc; mname = dict(zip(M["ids"], M["names"]))
def nearby(c, counties):
    rows, mile, up = [], [], []
    for la, lo in np.radians(c[["lat", "lon"]].values.astype(float)):
        near = np.flatnonzero(abs(TR["lat"] - la) < FAR / 3959 * 1.05)
        d = 2 * 3959 * np.arcsin(np.sqrt(np.sin((TR["lat"][near] - la) / 2) ** 2 + np.cos(la) * np.cos(TR["lat"][near]) * np.sin((TR["lon"][near] - lo) / 2) ** 2))
        o = np.argsort(d); o = o[d[o] <= FAR]
        if not len(o): rows.append(np.zeros(16)); mile.append(np.nan); up.append(np.nan); continue
        people = TR["pop"][near[o]].cumsum(); full = people[-1] >= PEOPLE; k = min(np.searchsorted(people, PEOPLE), len(o) - 1); i = near[o[:k + 1]]
        rows.append(TR["n"][i].sum(0)); mile.append(max(d[o[k]], 1) if full else FAR); up.append(np.average(up_st[i], weights=TR["pop"][i]))
    near = median(pd.DataFrame(rows, c.index), EDGES, 100) * up; m = [i if i in minc.index and pd.notna(minc[i]) else None for i in (inside.get(x) for x in counties)]
    return {"near": [None if pd.isna(v) else int(round(v, -2)) for v in near], "miles": [None if pd.isna(v) else int(round(v)) for v in mile], "metro": m,
            "metros": {i: [mname[i], int(round(minc[i], -2))] for i in sorted(set(m) - {None})}}

# ZIP codes: own income, and the county most of their homes are in
t = pd.concat([pd.DataFrame({k: d[k] for k in ("ids", "zip", "units")}) for d in (json.load(open(f)) for f in sorted(glob.glob(f"{MAP}/census/tract/*.json")))])
t["county"] = t.ids.str[:5]; owner = t.dropna(subset=["zip"]).groupby(["zip", "county"]).units.sum().reset_index().sort_values("units").drop_duplicates("zip", keep="last").set_index("zip").county
z = level(five, "860")[["inc"]]; z = z[z.index.isin(load("zip.json")["ids"])]; z["county"] = owner.reindex(z.index)
zs = z.index.to_series().map(dict(zip(load("zip.json")["ids"], load("zip.json")["names"]))).str[-2:].map(home(0))      # a few ZIP codes hold no tract's largest part
z["inc"] *= move.inc.reindex(z.county.str[:2].fillna(zs)).values
zf = blend(t.drop_duplicates("ids").set_index("ids").zip.reindex(T.index)).reindex(z.index)
for c in ("pay", "fee"): z[c] = zf[c].fillna(county[c].reindex(z.county).set_axis(z.index)).fillna(state[c].reindex(zs).set_axis(z.index))
gz = pd.read_csv(f"{SRC}/gaz.zip", sep="\t", dtype={"GEOID": str}).rename(columns=str.strip).set_index("GEOID").reindex(z.index)
write("zip", z[["inc", "pay", "fee"]], {"county": [None if pd.isna(c) else c for c in z.county], **nearby(gz[["INTPTLAT", "INTPTLONG"]].set_axis(["lat", "lon"], axis=1), z.county)})

# Chicago: tracts as surveyed; neighborhoods from their tracts' counts of households by income
A = load("chicago/areas.json"); up = move.inc["17"]; ids = load("chicago/tract.json")["ids"]; i5 = five.inc.reindex(["1400000US" + i for i in ids])
# Chicago's fees are nearly all condo fees, which the survey asked about every year, so all five years count
C = R[(R.fee > 0) & R.q.isin(T.q.reindex(ids).dropna())].copy(); city = published(ACS1).fee["1600000US1714000"]; C["fee"] *= city / wmed(C)
cf = C.groupby("q")[["fee", "w"]].apply(wmed); cn = C.groupby("q").size(); cf = (cf * cn + city * 20) / (cn + 20); print("  Chicago typical fee by district:", cf.round(0).to_dict(), cn.min())
tf = pd.Series(cf.reindex(T.q.reindex(ids)).values, ids)
write("tract", pd.DataFrame({"inc": i5.values * up, "fee": tf}).reindex(ids), nearby(spot.reindex(ids), ["17031"] * len(ids)))
b = table(ACS5, 5, "b19001"); b = b.reindex(["1400000US" + i for i in A["tract_ca"]])[[f"B19001_E{i:03d}" for i in range(2, 18)]].fillna(0); edges = [0, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 100, 125, 150, 200]
m = lambda d: median(d, [e * 1000 for e in edges], 100)
ca = m(b.groupby(list(A["tract_ca"].values())).sum()); print("  check, Chicago city median from the same counts:", m(b.sum().to_frame().T).round(0).tolist(), "survey says", five.inc["1600000US1714000"])
pw = pop.reindex(ids) + .01; part = pd.Series(A["tract_ca"]).reindex(ids); mid = spot.reindex(ids).mul(pw, axis=0).groupby(part).sum().div(pw.groupby(part).sum(), axis=0)
ow = T.own.reindex(ids); cg = pd.Series(A["tract_ca"]).reindex(ids); ok = tf.notna()
write("ca", pd.DataFrame({"inc": ca * up, "fee": (tf * ow)[ok].groupby(cg[ok]).sum() / ow[ok].groupby(cg[ok]).sum()}).reindex(load("chicago/ca.json")["ids"]), nearby(mid.reindex(load("chicago/ca.json")["ids"]), ["17031"] * 77))
