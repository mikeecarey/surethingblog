"""Sure Thing rent or buy, yearly layer: what owning costs besides the mortgage, and how rent changes with bedrooms.

Usage: python3 rentbuy_yearly.py <outdir> <downloads dir>     (writes <outdir>/rentbuy/costs.json; needs pandas)

Run by hand once a year, after the Cook County tax bills come out (usually July or August) or when the Census posts
a new 5-year sample. Update the constants below, put these files in the downloads dir, run, and commit.
  www2.census.gov/programs-surveys/acs/data/pums/<ACS5>/5-Year/csv_hil.zip      (unzip it: psam_h17.csv)
  www2.census.gov/geo/docs/maps-data/data/rel2020/2020_Census_Tract_to_2020_PUMA.txt
  www2.census.gov/programs-surveys/acs/summary_file/<ACS5>/table-based-SF/data/5YRData/acsdt5y<ACS5>-b25031.dat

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
h = pd.read_csv(f"{SRC}/psam_h17.csv", dtype={"PUMA": str}, usecols=["PUMA", "ADJHSG", "WGTP", "BDSP", "CONP", "INSP", "RNTP", "TEN", "MV"])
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
        e[str(b)] = [round(v.fee), round(v.share, 2), round(v.ins), round(v.rent, 3), round(v.n)]      # fee, share of homes that pay one, insurance, rent against all rentals, rentals sampled
    out["areas"][ca] = e
# Census median rent by ZIP code: all rentals, then 1, 2 and 3 bedrooms. 3,501 means "3,500 or more", so it is left out
z = pd.read_csv(f"{SRC}/acsdt5y{ACS5}-b25031.dat", sep="|", dtype={"GEO_ID": str}, usecols=["GEO_ID"] + [f"B25031_E00{i}" for i in (1, 3, 4, 5)]).set_index("GEO_ID")
for i in sorted(set(where["bg_zip"].values())):
    out["zip_rent"][i] = [int(v) if 0 < v < 3501 else None for v in z.loc["860Z200US" + i]]
os.makedirs(f"{OUT}/rentbuy", exist_ok=True)
json.dump(out, open(f"{OUT}/rentbuy/costs.json", "w"), separators=(",", ":"))
