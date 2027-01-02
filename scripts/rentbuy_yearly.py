"""Sure Thing rent or buy, yearly layer: what the same home sells for and rents for, and what owning costs besides the mortgage.

Usage: python3 rentbuy_yearly.py <outdir> <downloads dir>     (writes <outdir>/rentbuy/costs.json; needs pandas)

Run by hand once a year, after the Cook County tax bills come out (usually July or August) or when the Census posts
a new 5-year sample. Update the constants below, put these files in the downloads dir, run, and commit. Cook County
records download themselves and are kept there; delete county_*.csv to fetch them again.
  www2.census.gov/programs-surveys/acs/data/pums/<ACS5>/5-Year/csv_hil.zip      (unzip it: psam_h17.csv)
  www2.census.gov/geo/docs/maps-data/data/rel2020/2020_Census_Tract_to_2020_PUMA.txt
  www2.census.gov/programs-surveys/acs/summary_file/<ACS5>/table-based-SF/data/5YRData/acsdt5y<ACS5>-b25031.dat
  www2.census.gov/programs-surveys/ahs/<2019, 2021, 2023>/AHS <year> National PUF CSV.zip   (unzip household.csv into ahs19, ahs21, ahs23)

The same home on both sides
  Condos for sale are bigger and better finished than most apartments for rent, so matching on bedrooms alone makes
  buying look too expensive. Each side is moved to one standard home (SPEC): a set size and number of baths, no
  parking, with the finishes the average owner has.
  Price: a regression on recorded sales takes out size, baths, parking and building age, leaves out the top and bottom
  tenth of sales in each neighborhood, and gives the price of the standard home. It is stored as a ratio to Zillow's
  value for that many bedrooms, so Zillow's monthly updates move it.
  Rent: the sizes in SPEC for condos are what renters around Chicago have now, so size needs no change. Finishes do: a regression
  on American Housing Survey rents gives the premium for a dishwasher, a washer, a second bath and a building from
  2000 on. The survey doesn't say where in the metro a home is, so those premiums partly measure location; HOLD cuts
  them by what Census records show is left of the newer-building premium once location is held still.

Houses: one standard house, 2,500 square feet by the county's measure, which leaves out basements, even finished ones
  (one-story houses average about 1,030 square feet on a slab and 1,110 over a finished full basement).
  Four bedrooms and two and a half baths are what city houses that size usually have.
  Price: a regression on sales of 1,800 to 3,400 square foot houses, kept as a ratio to Zillow's 4-bedroom value.
  Rent: the Census and the housing survey have too few big rented houses to say. So house_rents.csv holds asking rents for
  4-bedroom homes of 2,000 to 3,200 square feet, moved to the standard house and less a parking space for houses, and the
  rent is the average of two estimates fitted to them: a multiple of the neighborhood's typical 3-bedroom rent, and a
  curve on the price of the standard house. Collect new asking rents each year (homes.com, redfin.com; some advertised
  sizes include a basement), and run rentbuy.py first so the 3-bedroom rents are from the same month.

Property tax = (price x assessment level x equalizer - homeowner exemption) x tax rate. The assessment level is what
the county actually put on homes that sold in each neighborhood in the last year, as a share of what they sold for.
HOA fees, insurance and the rent for each number of bedrooms come from Census survey records for the Census district
(about 100,000 people or more) each neighborhood sits in. Thin groups are pulled toward the citywide figure.
"""
import io, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
OUT, SRC = sys.argv[1], sys.argv[2]
ACS5 = 2024
TAXYEAR = 2025
EQUALIZER = 3.0300       # tax.illinois.gov, final 2025 Cook County multiplier
RATE = .06853152         # Cook County Clerk, 2025 general composite rate for the City of Chicago
EXEMPTION = 10000        # homeowner exemption, in equalized value
FEE_NOW = 439            # median monthly condo/HOA fee, Chicago owners with a mortgage: 2025 ACS 1-year, table B25143
# The standard home: county square feet, full baths
SPEC = {"condo": {1: (750, 1), 2: (1100, 2), 3: (1500, 2)}, "house": {4: (2500, 2.5)}}
ENOUGH = 15              # sales of big houses in two years; with fewer, or under FLOOR, a neighborhood is left out
FLOOR = 200000           # where a 2,500 square foot house sells for less than this, most need work and the rented ones are fixed up
SOLD = {1: 800, 2: 1250, 3: 1800}      # typical size of the condos behind the Census fees; fees follow size
# Monthly rent of a private parking space, by community area; 150 elsewhere. Middle of the ranges at
# tourwithagent.com/real-estate/parking-costs-by-neighborhood-chicago (January 2026)
SPACE_RENT = {"32": 300, "8": 300, "33": 300, "28": 250, "7": 215, "6": 215, "24": 190, "22": 165, "3": 165, "77": 165}
HOUSES = ["202", "203", "204", "205", "206", "207", "208", "209", "210", "234", "278", "295"]
COUNTY = "https://datacatalog.cookcountyil.gov/resource/"
where = json.load(open(f"{OUT}/map/chicago/areas.json"))
units = json.load(open(f"{OUT}/map/census/bg17031.json")); units = pd.Series(units["units"], units["ids"]).fillna(0)

def table(i, **q):
    args = ["curl", "-sS", "-m", "600", "--retry", "3", "--fail", "-G", COUNTY + i + ".csv"]
    for k, v in q.items(): args += ["--data-urlencode", f"${k}={v}"]
    return pd.read_csv(io.BytesIO(subprocess.run(args, capture_output=True, check=True).stdout), dtype=str)

def wmed(d, c):
    d = d[d[c].notna()].sort_values(c); w = d.WGTP.cumsum() - d.WGTP / 2
    return float(np.interp(.5 * d.WGTP.sum(), w, d[c])) if len(d) else np.nan

# Assessment level by neighborhood
cache = f"{SRC}/levels.csv"
if not os.path.exists(cache):
    through = json.load(open(f"{OUT}/map/chicago/meta.json"))["sales_through"]
    end = pd.Period(through, "M"); first, last = (end - 11).start_time.date(), end.end_time.date()
    s = table("wvhk-k5uv", limit=500000, select="pin,class,sale_price,doc_no,num_parcels_sale,sale_filter_same_sale_within_365,sale_filter_deed_type",
              where=f"sale_date>='{first}' and sale_date<='{last}T23:59:59' and starts_with(township_code,'7') and starts_with(class,'2') and sale_price>=30000")
    s = s[(s.sale_filter_same_sale_within_365 != "true") & (s.sale_filter_deed_type != "true") & (s.num_parcels_sale.astype(float) <= 1)]
    town = lambda t: table("uzyt-m557", limit=500000, select="pin,certified_tot,board_tot", where=f"year={TAXYEAR} and township_code='{t}' and starts_with(class,'2')")
    with ThreadPoolExecutor(4) as ex: a = pd.concat(ex.map(town, range(70, 78)))
    p = table("pabr-t5kh", limit=3000000, select="pin,chicago_community_area_num", where="chicago_community_area_num is not null and starts_with(class,'2')")
    for d in (s, a, p): d["pin"] = d.pin.str.zfill(14)
    s = s.drop_duplicates("doc_no").merge(a.drop_duplicates("pin"), on="pin").merge(p.drop_duplicates("pin"), on="pin")
    s["level"] = s.board_tot.fillna(s.certified_tot).astype(float) / s.sale_price.astype(float)
    s["ca"] = s.chicago_community_area_num.astype(float).astype(int).astype(str)
    s[["ca", "level", "sale_price"]].to_csv(cache, index=False)
s = pd.read_csv(cache, dtype={"ca": str}); s = s[s.level.between(.01, .3)]
g = s.groupby("ca")["level"].agg(["median", "size"]); city = s["level"].median()
level = (g["median"] * g["size"] + city * 30) / (g["size"] + 30)
print("assessment level, city", round(city, 4), "sales", len(s))

# Census survey records. The Chicago districts are the ones Chicago's block groups sit in
t = pd.read_csv(f"{SRC}/2020_Census_Tract_to_2020_PUMA.txt", dtype=str, encoding="utf-8-sig")
puma = pd.Series(t.PUMA5CE.values, t.STATEFP + t.COUNTYFP + t.TRACTCE)
bg = pd.DataFrame({"ca": pd.Series(where["bg_ca"])}); bg["puma"] = puma.reindex(bg.index.str[:11]).values; bg["w"] = units.reindex(bg.index).fillna(0) + .01
mix = bg.groupby(["ca", "puma"]).w.sum(); mix = mix / mix.groupby(level=0).transform("sum")
big = bg.groupby("puma").w.sum(); keep = big[big > 5000].index
h = pd.read_csv(f"{SRC}/psam_h17.csv", dtype={"PUMA": str}, usecols=["PUMA", "ADJHSG", "WGTP", "BDSP", "CONP", "INSP", "RNTP", "TEN", "MV", "YRBLT", "BLD", "RMSP"])
h["PUMA"] = h.PUMA.str.zfill(5); h = h[h.PUMA.isin(keep)]
for c in ("CONP", "INSP", "RNTP"): h[c] = h[c] * h.ADJHSG / 1e6
own, rent = h[h.TEN.isin([1, 2])], h[(h.TEN == 3) & h.MV.isin([1, 2, 3]) & (h.RNTP > 0)]     # renters who moved in within five years
paid = own[(own.TEN == 1) & (own.CONP > 0)]; lift = FEE_NOW / wmed(paid, "CONP")
print("fee, city", wmed(paid, "CONP"), "lifted by", round(lift, 3), "| districts", len(keep))

def shrink(v, n, base, k=40): return base if not np.isfinite(v) else (v * n + base * k) / (n + k)
rows = {}
for b in (1, 2, 3):
    o, f, r = own[own.BDSP == b], own[(own.BDSP == b) & (own.CONP > 0)], rent[rent.BDSP == b]
    cf, ci, cs = wmed(f, "CONP"), wmed(o, "INSP"), f.WGTP.sum() / o.WGTP.sum()
    cr = wmed(r, "RNTP") / wmed(rent, "RNTP")
    for q in keep:
        oq, fq, rq, aq = o[o.PUMA == q], f[f.PUMA == q], r[r.PUMA == q], rent[rent.PUMA == q]
        rows[b, q] = dict(fee=shrink(wmed(fq, "CONP"), len(fq), cf) * lift, ins=shrink(wmed(oq, "INSP"), len(oq), ci) / 12,
                          share=shrink(fq.WGTP.sum() / max(oq.WGTP.sum(), 1), len(oq), cs), rent=shrink(wmed(rq, "RNTP") / wmed(aq, "RNTP"), len(rq), cr, 10), n=len(rq))
P = pd.DataFrame(rows).T
out = {"tax_year": TAXYEAR, "tax_rate": RATE, "equalizer": EQUALIZER, "exemption": EXEMPTION, "census": f"{ACS5-4} to {ACS5}", "fee_city": FEE_NOW, "zip_rent": {}, "areas": {}}
for ca in sorted(where["ca_names"], key=int):
    m = mix[ca]; m = m[m.index.isin(keep)]; m = m / m.sum()
    e = {"level": round(float(level.get(ca, city)), 4), "level_sales": int(g["size"].get(ca, 0))}
    for b in (1, 2, 3):
        v = P.loc[b].reindex(m.index).mul(m, axis=0).sum()
        e[str(b)] = [round(v.fee * (SPEC["condo"][b][0] / SOLD[b])), round(v.share, 2), round(v.ins), round(v.rent, 3), round(v.n)]      # fee, share of homes that pay one, insurance, rent against all rentals, rentals sampled
    out["areas"][ca] = e
# ---------- price of the standard home, as a ratio to Zillow's value
def cached(name, make):
    f = f"{SRC}/county_{name}.csv"
    if not os.path.exists(f): make().to_csv(f, index=False)
    return pd.read_csv(f, dtype={"pin": str, "class": str}, low_memory=False)
def towns(i, **q):
    with ThreadPoolExecutor(4) as ex: return pd.concat(ex.map(lambda t: table(i, limit=300000, select=q["select"], where=q["where"] + f" and township_code='{t}'"), range(70, 78)))
end = pd.Period(json.load(open(f"{OUT}/map/chicago/meta.json"))["sales_through"], "M"); first = (end - 23).start_time.date()
sold = cached("sales", lambda: table("wvhk-k5uv", limit=500000, select="pin,class,sale_date,sale_price,doc_no,num_parcels_sale,sale_filter_same_sale_within_365,sale_filter_deed_type",
              where=f"sale_date>='{first}' and starts_with(township_code,'7') and starts_with(class,'2') and sale_price>=3000"))
unit = cached("condos", lambda: towns("3r7i-mrz4", where=f"year={TAXYEAR + 1}", select="pin,char_yrblt,char_unit_sf,char_bedrooms,char_full_baths,char_half_baths,is_parking_space"))
hse = cached("houses", lambda: towns("x54s-btds", where=f"year={TAXYEAR}", select="pin,char_yrblt,char_bldg_sf,char_beds,char_fbath,char_hbath,char_gar1_size"))
pins = cached("pins", lambda: table("pabr-t5kh", limit=3000000, select="pin,chicago_community_area_num", where="chicago_community_area_num is not null and starts_with(class,'2')"))
for d in (sold, unit, hse, pins): d["pin"] = d.pin.str.zfill(14)
ca_of = pins.drop_duplicates("pin").set_index("pin").chicago_community_area_num.astype(float).astype(int).astype(str)
yes = lambda c: c.astype(str).str.lower().eq("true")
sold = sold[~yes(sold.sale_filter_same_sale_within_365) & ~yes(sold.sale_filter_deed_type) & (sold.num_parcels_sale <= 4)].copy()
sold["ca"] = sold.pin.map(ca_of); sold["t"] = (pd.to_datetime(sold.sale_date) - end.end_time).dt.days / 365
c = sold[sold["class"] == "299"].merge(unit.drop_duplicates("pin"), on="pin"); c["space"] = yes(c.is_parking_space)
n = c.groupby("doc_no").space.agg(lambda v: (~v).sum()); k = c.groupby("doc_no").space.sum()
spaces = c[c.space & (c.num_parcels_sale == 1) & c.sale_price.between(3000, 80000)]      # a parking space sold on its own
c = c[~c.space & c.doc_no.map(n).eq(1) & (c.sale_price >= 30000)].drop_duplicates("doc_no")
condo_sales = c.groupby("ca").size()
c = pd.DataFrame({"ca": c.ca, "p": c.sale_price, "t": c.t, "yr": c.char_yrblt, "sf": c.char_unit_sf, "bed": c.char_bedrooms, "bath": c.char_full_baths, "half": c.char_half_baths > 0, "park": c.doc_no.map(k) > 0})
v = sold[sold["class"].isin(HOUSES) & (sold.num_parcels_sale <= 1) & (sold.sale_price >= 30000)].drop_duplicates("doc_no").merge(hse.drop_duplicates("pin"), on="pin")
v = v[v.ca.notna() & v.char_bldg_sf.between(1800, 3400) & v.char_beds.between(2, 7)]
v = pd.DataFrame({"ca": v.ca, "p": v.sale_price, "t": v.t, "yr": v.char_yrblt, "sf": v.char_bldg_sf, "bed": v.char_beds, "bath": v.char_fbath, "half": v.char_hbath > 0, "park": v.char_gar1_size != "0 cars"})

def value(d, label):
    """log price of a standard home in each neighborhood, after size, baths, age, parking and date"""
    d = d[d.ca.notna() & d.sf.between(350, 5000) & d.bed.between(1, 4) & d.bath.between(1, 4)].copy(); d["lp"] = np.log(d.p)
    F = lambda d: pd.DataFrame({"size": np.log(d.sf), "b1": d.bed == 1, "b3": d.bed == 3, "b4": d.bed == 4, "bath2": d.bath >= 2, "half": d.half, "park": d.park,
                                "pre40": d.yr < 1940, "mid": d.yr.between(1940, 1979), "new": d.yr.between(2000, 2014), "newest": d.yr >= 2015, "t": d.t}).astype(float)
    for _ in range(2):      # the second pass is without the top and bottom tenth of each neighborhood
        X, A = F(d), pd.get_dummies(d.ca, dtype=float)
        b = pd.Series(np.linalg.lstsq(np.hstack([A, X]), d.lp, rcond=None)[0], list(A) + list(X)); r = d.lp - np.hstack([A, X]) @ b.values
        full, rank = d, r.groupby(d.ca).rank(pct=True); d = d[rank.between(.1, .9)]
    d = full; X = F(d); beta = b[list(X)]
    print(label, "sales", len(d), beta.round(3).to_dict())
    base = d.lp - X[["size", "b1", "b3", "b4", "bath2", "half", "park", "t"]] @ beta[["size", "b1", "b3", "b4", "bath2", "half", "park", "t"]]      # age stays what it is there
    g = base.groupby(d.ca).agg(["median", "size"]); out = {}
    own = (base - base.groupby(d.ca).transform("median")).groupby([d.ca, d.bed]).agg(["median", "size"]); own = own["median"] * own["size"] / (own["size"] + 15)     # homes with that many bedrooms there
    for b_, (sf, bath) in SPEC[label].items():
        out[b_] = np.exp(g["median"] + beta["size"] * np.log(sf) + (beta["b1"] if b_ == 1 else beta["b3"] if b_ == 3 else 0) + (beta["bath2"] if bath == 2 else 0)
                         + own.xs(float(b_), level=1).reindex(g.index).fillna(0))
    return pd.DataFrame(out), g["size"], beta, (d.yr >= 2000).groupby([d.ca, d.bed]).agg(["sum", "size"])
C, Cn, Cb, Cnew = value(c, "condo")

def house_value(d):
    """price of the standard house in each neighborhood; building age stays what it is there"""
    F = lambda d: pd.DataFrame({"size": np.log(d.sf / SPEC["house"][4][0]), "b3": d.bed <= 3, "b5": d.bed >= 5, "bath1": d.bath == 1, "bath3": d.bath >= 3, "nohalf": ~d.half, "park": d.park, "t": d.t,
                                "pre40": d.yr < 1940, "new": d.yr.between(2000, 2014), "newest": d.yr >= 2015}).astype(float)
    full = d
    for _ in range(2):
        X, A = F(d), pd.get_dummies(d.ca, dtype=float); M = np.hstack([A, X]); b = np.linalg.lstsq(M, np.log(d.p), rcond=None)[0]
        d = d[(np.log(d.p) - M @ b).groupby(d.ca).rank(pct=True).between(.1, .9)]
    b = pd.Series(b[-X.shape[1]:], X.columns); print("big houses, sales", len(full), b.round(3).to_dict()); k = list(b.index[:8])
    return np.exp((np.log(full.p) - F(full)[k] @ b[k]).groupby(full.ca).median()), full.groupby("ca").size(), b
H, Hn, Hb = house_value(v)

# Zillow's value for the month sales run to
def zillow(b):
    z = pd.read_csv(f"{SRC}/Zip_zhvi_bdrmcnt_{b}_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv", dtype={"RegionName": str}); z.index = z.RegionName.str.zfill(5)
    return z[str(end.end_time.date())]
w = pd.DataFrame({"ca": pd.Series(where["bg_ca"]), "zip": pd.Series(where["bg_zip"])}).dropna(); w["n"] = units.reindex(w.index).fillna(0) + .01
w = w.groupby(["ca", "zip"]).n.sum().reset_index()
def by_area(z):
    x = w.assign(v=w.zip.map(z)); x = x[x.v.notna()]; return (x.v * x.n).groupby(x.ca).sum() / x.n.groupby(x.ca).sum()
Zv = {b: by_area(zillow(b)) for b in (1, 2, 3, 4)}
def ratios(P, n, beta, label, anchor):
    """Where few sales have their size on record, lean on Zillow's value for the anchor size times the citywide step to the
    other sizes. Zillow's own downtown 3-bedrooms are mostly penthouses."""
    R = pd.DataFrame({b: P[b] / Zv[b] for b in P}); R = R.reindex(Zv[anchor].index); m = n.reindex(R.index).fillna(0); ok = R[anchor].notna()
    city = np.exp(np.average(np.log(R[anchor][ok]), weights=m[ok])); (sa, ba), step = SPEC[label][anchor], {1: beta["b1"], 2: 0, 3: beta["b3"]}
    T = pd.DataFrame({b: city * Zv[anchor] * np.exp(beta["size"] * np.log(sf / sa) + step[b] - step[anchor] + beta["bath2"] * ((bath == 2) - (ba == 2))) / Zv[b] for b, (sf, bath) in SPEC[label].items()})
    print(label, "ratio to Zillow at", anchor, "bedrooms, city", round(city, 2))
    return pd.DataFrame({b: np.exp((np.log(R[b].fillna(T[b])) * m + np.log(T[b]) * 15) / (m + 15)) for b in R})
known = (Cn / condo_sales).fillna(0); n_c = Cn.where(known >= .08, 0)        # mostly towers with no size on record: lean on Zillow
RC = ratios(C, n_c, Cb, "condo", 2)
x = (H / Zv[4]).dropna(); m = Hn[x.index]; RH = np.exp((np.log(x) * m + np.average(np.log(x), weights=m) * 5) / (m + 5)); Hp = RH * Zv[4]     # a light pull toward the city where sales are few
sp = spaces.groupby("ca").sale_price.agg(["median", "size"]); sp_city = spaces.sale_price.median()
space = lambda ca: float((sp["median"].get(ca, sp_city) * sp["size"].get(ca, 0) + sp_city * 15) / (sp["size"].get(ca, 0) + 15))

# ---------- rent of the standard home, against the typical rental with as many bedrooms
q = []
for y in (19, 21, 23):
    d = pd.read_csv(f"{SRC}/ahs{y}/household.csv", usecols=["OMB13CBSA", "CONTROL", "WEIGHT", "TENURE", "CONDO", "UNITSIZE", "BEDROOMS", "BATHROOMS", "YRBUILT", "BLD", "RENT", "DISHWASH", "WASHER", "HUDSUB", "RENTSUB", "HHMOVE"])
    d = d[d.OMB13CBSA.astype(str).str.strip("'") == "16980"].map(lambda x: str(x).strip("'")).apply(pd.to_numeric, errors="coerce"); q.append(d.assign(y=y))
q = pd.concat(q); q = q[q.BEDROOMS.between(1, 3) & (q.BLD >= 2)]
f = pd.DataFrame({"dish": q.DISHWASH == 1, "bath2": q.BATHROOMS >= 3, "washer": q.WASHER == 1, "new": q.YRBUILT >= 2000}).astype(float)
renters = (q.TENURE == 2) & (q.RENT > 400) & (q.HUDSUB == 3) & ~q.RENTSUB.between(1, 6) & (q.UNITSIZE > 0)        # no housing subsidy
size = q.UNITSIZE.map({1: 400, 2: 625, 3: 875, 4: 1250, 5: 1750, 6: 2250, 7: 2750, 8: 3500, 9: 4500})
X = f.assign(one=1, size=np.log(size.fillna(1000)), b1=q.BEDROOMS == 1, b3=q.BEDROOMS == 3, recent=q.HHMOVE >= 2000 + q.y - 3, pre40=q.YRBUILT < 1940, late=q.YRBUILT.between(1980, 1999),
             house=q.BLD <= 3, big=q.BLD == 9, mid=q.BLD == 8, y21=q.y == 21, y23=q.y == 23).astype(float)
def premium(m):
    sw = np.sqrt(q.WEIGHT[m]); return pd.Series(np.linalg.lstsq(X[m].mul(sw, axis=0), np.log(q.RENT[m]) * sw, rcond=None)[0], X.columns)
prem = premium(renters)
# How much of the newer-building premium is left once the Census district is held still
h["new"] = h.YRBLT >= 2000
def newer(fixed):
    d = h[(h.TEN == 3) & (h.RNTP > 400) & h.MV.isin([1, 2, 3]) & h.BDSP.between(1, 3)]
    Y = pd.DataFrame({"new": d.new, "b1": d.BDSP == 1, "b3": d.BDSP == 3, "pre40": d.YRBLT < 1940, "late": d.YRBLT.between(1980, 1999), "house": d.BLD.isin([2, 3]), "mid": d.BLD == 8, "big": d.BLD == 9}).astype(float)
    Y = pd.concat([Y, pd.get_dummies(d.PUMA, dtype=float)], axis=1) if fixed else Y.assign(one=1.)
    sw = np.sqrt(d.WGTP); return np.linalg.lstsq(Y.mul(sw, axis=0), np.log(d.RNTP) * sw, rcond=None)[0][0]
HOLD = newer(True) / newer(False)
avg = lambda m: f[m].mul(q.WEIGHT[m], axis=0).sum() / q.WEIGHT[m].sum()
def lift_of(kind, b, pr):
    mine = (q.TENURE == 1) & ((q.CONDO == 1) & (q.BLD >= 4) if kind == "condo" else (q.CONDO != 1) & (q.BLD <= 3)) & (q.BEDROOMS == b)
    gap = avg(mine) - avg(renters & (q.BEDROOMS == b)); gap["bath2"] = (SPEC[kind][b][1] == 2) - avg(renters & (q.BEDROOMS == b))["bath2"]
    return float((gap * pr.reindex(gap.index))[["dish", "bath2", "washer"]].sum() * HOLD)
print("rent premiums", prem[["dish", "bath2", "washer", "new", "size"]].round(3).to_dict(), "kept after location", round(HOLD, 2))
FIN = {("condo", b): lift_of("condo", b, prem) for b in SPEC["condo"]}
rng, homes = np.random.default_rng(1), q.CONTROL.unique(); spread = []
groups = {i: g for i, g in pd.Series(np.arange(len(q)), q.CONTROL.values).groupby(level=0)}
q0, f0, X0, r0 = q, f, X, renters
for _ in range(60):
    ix = np.concatenate([groups[i].values for i in rng.choice(homes, len(homes))])
    q, f, X, renters = (z.iloc[ix].reset_index(drop=True) for z in (q0, f0, X0, r0)); p_ = premium(renters); spread.append([lift_of(k, b, p_) for k, b in FIN])
q, f, X, renters = q0, f0, X0, r0
print("finish premium", {k: (round(v, 3), "+/-", round(s, 3)) for (k, v), s in zip(FIN.items(), np.std(spread, axis=0))})
rn = h[(h.TEN == 3) & h.MV.isin([1, 2, 3]) & (h.RNTP > 0)]
def age_gap(ca, b, S, m):
    """share built since 2000: homes sold there against homes rented there"""
    s_, n_ = S.groupby(level=1).sum().loc[float(b)] if (ca, float(b)) not in S.index else S.loc[(ca, float(b))]
    cs, cn = S.groupby(level=1).sum().loc[float(b)]; mine = (s_ + 15 * cs / cn) / (n_ + 15)
    r_ = sum(share * np.average(rn.new[(rn.PUMA == p_) & (rn.BDSP == b)], weights=rn.WGTP[(rn.PUMA == p_) & (rn.BDSP == b)]) for p_, share in m.items())
    return mine - r_
# ---------- rent of the standard house
three = pd.Series({a["id"]: a.get("typical3") for a in json.load(open(f"{OUT}/rentbuy.json"))["areas"]}).astype(float)
L = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "house_rents.csv"), dtype={"zip": str})
def by_zip(s):
    x = w.assign(v=w.ca.map(s)); x = x[x.v.notna()]; return L.zip.map((x.v * x.n).groupby(x.zip).sum() / x.n.groupby(x.zip).sum())
L["three"], L["price"], L["space"] = by_zip(three), by_zip(Hp), by_zip(pd.Series({ca: SPACE_RENT.get(ca, 150) for ca in out["areas"]}))
sf, bath = SPEC["house"][4]; L["adj"] = np.log(L.rent - L.house * L.space) + .3 * np.log(sf / L.sqft) + .07 * (bath - L.baths)       # size and bath steps: Census rooms and housing survey rents
L = L.dropna(); times = (L.adj - np.log(L.three)).mean(); slope, flat = np.polyfit(np.log(L.price), L.adj, 1)
guess = lambda t, p: np.exp((times + np.log(t) + flat + slope * np.log(p)) / 2)
miss = (np.exp(L.adj) / guess(L.three, L.price) - 1).abs()
print("house rents:", len(L), "asking rents,", round(float(np.exp(times)), 2), "times a 3-bedroom; price slope", round(slope, 2), "; typical miss", round(miss.median(), 2), "; off by over 30%", round((miss > .3).mean(), 2))
asked = set(w[w.zip.isin(L.zip) & (w.n / w.groupby("ca").n.transform("sum") >= .25)].ca)      # neighborhoods with an asking rent in one of their main ZIP codes
for ca, e in out["areas"].items():
    m = mix[ca]; m = m[m.index.isin(keep)]; m = m / m.sum(); e["space"] = round(space(ca), -2); e["space_rent"] = SPACE_RENT.get(ca, 150)
    for kind, R, n, S in (("condo", RC, condo_sales, Cnew),):
        if n.get(ca, 0) < 40: continue        # too few sold in two years to call it a market
        e[kind] = {str(b): [round(float(R[b][ca]), 3), round(float(np.exp(FIN[kind, b] + prem["new"] * HOLD * age_gap(ca, b, S, m))), 3)] for b in SPEC[kind] if np.isfinite(R[b][ca])}
    if Hn.get(ca, 0) >= ENOUGH and ca in RH and Hp[ca] >= FLOOR and three.get(ca, 0) > 0:
        # A house policy covers the whole building, so it costs more than a condo's. Big houses: 4 or more bedrooms, 8 or more rooms
        hq = own[(own.BDSP >= 4) & (own.RMSP >= 8) & own.BLD.isin([2, 3]) & ~(own.CONP > 0)]; base_ = wmed(hq, "INSP")
        ins = sum(share * shrink(wmed(hq[hq.PUMA == p_], "INSP"), (hq.PUMA == p_).sum(), base_) for p_, share in m.items()) / 12
        # price against Zillow's 4-bedroom value, rent against the typical 3-bedroom, insurance, 1 where no asking rent was found nearby
        e["house"] = {"4": [round(float(RH[ca]), 3), round(float(guess(three[ca], Hp[ca]) / three[ca]), 3), round(ins), int(ca not in asked)]}
out["spec"] = {k: {str(b): x for b, x in v.items()} for k, v in SPEC.items()}
out["asks"] = len(L); out["garage"] = round(float(np.exp(Hb["park"]) - 1), 3)
# Census median rent by ZIP code: all rentals, then 1, 2 and 3 bedrooms. 3,501 means "3,500 or more", so it is left out
z = pd.read_csv(f"{SRC}/acsdt5y{ACS5}-b25031.dat", sep="|", dtype={"GEO_ID": str}, usecols=["GEO_ID"] + [f"B25031_E00{i}" for i in (1, 3, 4, 5)]).set_index("GEO_ID")
for i in sorted(set(where["bg_zip"].values())):
    out["zip_rent"][i] = [int(v) if 0 < v < 3501 else None for v in z.loc["860Z200US" + i]]
os.makedirs(f"{OUT}/rentbuy", exist_ok=True)
json.dump(out, open(f"{OUT}/rentbuy/costs.json", "w"), separators=(",", ":"))
