"""Sure Thing heat map, past affordability: what the Affordability tab needs to show any month since 2000.

Two parts, both in <outdir>/map/past/:
  Prices, by month. <level>/<year>.json holds 12 months in the order of afford/<level>.json's ids, in thousands of dollars,
    so the map loads one small file per year. series/<level>-<key>.json holds each place's prices by quarter, for the
    chart. chi-ca.json and chi-tract.json hold Chicago's recorded sales: the median of the 12 months ending each month,
    its change from a year before, and each year's condo share. The daily job rewrites only this year and last (update() and chicago(), called by
    heatmap_market.py and heatmap_chicago.py); older months stay as they were at the last --build.
  factors.json: how income, tax rate and insurance in past years compare with the figures in afford/. Made by --build.

Usage, once a year after heatmap_afford.py:  python3 heatmap_past.py <outdir> --build <downloads dir>     (needs pandas)
Downloads, besides what heatmap_afford.py lists (same folder):
  hist/z/        Zillow's {State,Metro,County,Zip} home value files (zhvi, all homes, middle tier, smoothed)
  hist/saipe/    www2.census.gov/programs-surveys/saipe/datasets/<year>/<year>-state-and-county/est<yy>all.{dat,txt} as <year>.txt
  hist/sales/    Cook County Assessor parcel sales for Chicago, one <year>.csv per year (query in chicago_sales below)
  hist/cpi.csv   fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL
  hist/pins.csv  Cook County Assessor parcels in Chicago (heatmap_chicago.py's query on pabr-t5kh)
  hist/tract2000.txt, hist/tract2010.txt      www2.census.gov/geo/docs/reference/cenpop2000/tract/tract_pop.txt and
                 cenpop2010/tract/CenPop2010_Mean_TR17.txt
  hist/sf3/      Census 2000 Summary File 3: 0_National us{geo,00006,00060,00069}_uf3.zip and Illinois il{geo,00006}_uf3.zip
  hist/a12/      2008-2012 survey, 5_year_seq_by_state: sequences 0058, 0106, 0107 and geography files
  hist/p19/      2015-2019 survey, prototype table files: acsdt5y2019-{b19001,b19013,b25077,b25103}.dat as <table>.dat

Income: counties, metros, states and the US follow the Census Bureau's yearly estimates (SAIPE). ZIP codes and Chicago
neighborhoods follow their county's, adjusted for how the place compared with its county in the 2000 census and the
2008-2012, 2015-2019 and newest surveys; a tract follows its neighborhood. Tax rates come from the same four, for counties.
Insurance follows each state's typical mortgage escrow payment from 2014 (Keys and Mulder) and the national producer price
index otherwise. HOA fees follow consumer prices. The page interpolates between years.
"""
import csv, glob, io, json, os, re, sys, zipfile
import numpy as np, pandas as pd
ANCHORS = [1999, 2010, 2017]      # middle of each older source; the newest survey is the base
LEVELS = ("state", "metro", "county", "zip")
name = lambda ym: f"{ym // 12}-{ym % 12 + 1:02d}"
def load(p): return json.load(open(p))
def save(p, o):
    s = json.dumps(o, separators=(",", ":"))
    if os.path.exists(p) and open(p).read() == s: return
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(s)
def k(v):      # thousands, to the nearest $100 under $1 million so that a one-year change comes out right
    if not np.isfinite(v): return None
    v = round(float(v) / 1000, 1 if v < 1e6 else 0); return int(v) if v == int(v) else v
def key(level, i): return "" if level in ("state", "metro") else "-" + i[:2]

def update(out, tables, everything=False):
    """Write monthly prices from {level: table of id by month number}: this year and last, or every year."""
    P = f"{out}/past"
    for level, t in tables.items():
        if level == "us" or not os.path.exists(f"{out}/afford/{level}.json"): continue
        ids = load(f"{out}/afford/{level}.json")["ids"]; t = t.reindex(ids); end = max(t.columns); first = min(t.columns)
        start = first if everything else max(first, (end // 12 - 1) * 12)
        for y in range(start // 12, end // 12 + 1):
            save(f"{P}/{level}/{y}.json", {"price": [[k(v) for v in t[m]] if m in t else None for m in range(y * 12, y * 12 + 12)]})
        q = [m for m in range(start, end + 1) if m % 3 == 2]      # March, June, September, December
        groups = {}
        for i in ids: groups.setdefault(key(level, i), []).append(i)
        for g, members in groups.items():
            p = f"{P}/series/{level}{g}.json"; old = load(p) if os.path.exists(p) and not everything else {"from": name(q[0]), "price": {}}
            a = int(old["from"][:4]) * 12 + int(old["from"][5:]) - 1; n = (q[0] - a) // 3; new = t.loc[members, q].values
            rows = {i: (old["price"].get(i) or [None] * n)[:n] + [k(v) for v in row] for i, row in zip(members, new)}
            save(p, {"from": old["from"], "price": {i: r for i, r in rows.items() if any(v is not None for v in r)}})
    if "us" in tables:
        t = tables["us"].iloc[0]; old = load(f"{P}/us.json") if os.path.exists(f"{P}/us.json") and not everything else {"from": name(min(t.index)), "price": []}
        a = int(old["from"][:4]) * 12 + int(old["from"][5:]) - 1; start = a if everything else max(a, (max(t.index) // 12 - 1) * 12)
        save(f"{P}/us.json", {"from": old["from"], "price": old["price"][:start - a] + [k(t[m]) for m in range(start, max(t.index) + 1)]})

def change(now, before, keys):
    """Median price change with the mix of condos, flats and houses held still."""
    a, b = (x.groupby(keys + ["kind"]).price.agg(["median", "size"]) for x in (now, before))
    j = a.join(b, rsuffix="_b", how="inner"); j = j[(j["size"] >= 5) & (j["size_b"] >= 5)]
    j["l"] = np.log(j["median"] / j.median_b) * j["size"]
    g = j.groupby(level=0); n = g["size"].sum(); least = np.minimum(n, g["size_b"].sum())
    return ((np.exp(g.l.sum() / n) - 1) * 100).where(least >= 20)     # fewer than 20 sales in either year is mostly noise

def chicago(out, s, end, start=None):
    """Chicago's medians and one-year changes: s has m (month number), price, kind, ca, tract. Rewrites from start (the last 24 months by default)."""
    for lv in ("ca", "tract"):
        p = f"{out}/past/chi-{lv}.json"; ids = load(f"{out}/afford/{lv}.json")["ids"]; whole = start is not None
        if not whole and not os.path.exists(p): continue
        old = {"from": name(start), "years": [], "price": [[] for _ in ids], "condo": [[] for _ in ids], "yoy": [[] for _ in ids]} if whole else load(p)
        a = int(old["from"][:4]) * 12 + int(old["from"][5:]) - 1; begin = start if whole else max(a, end - 23, s.m.min() + 11); cols, share, yoy = [], {}, []
        for m in range(begin, end + 1):
            w = s[s.m.between(m - 11, m)]; g = w.groupby(lv); n = g.size().reindex(ids).fillna(0); cols.append(g.price.median().reindex(ids).where(n >= 10).values)
            yoy.append(change(w, s[s.m.between(m - 23, m - 12)], [lv]).reindex(ids).values if m - 23 >= s.m.min() else np.full(len(ids), np.nan))
            if m % 12 == 11 or m == end: share[m // 12] = (w[w.kind == "condo"].groupby(lv).size().reindex(ids).fillna(0) / n * 100).where(n >= 10).values
        C = np.array(cols).T; ys = [y for y in old["years"] if y not in share]; keep = len(ys); ys += sorted(share)
        save(p, {"from": old["from"], "years": ys, "price": [o[:begin - a] + [k(v) for v in r] for o, r in zip(old["price"], C)],
                 "yoy": [o[:begin - a] + [None if not np.isfinite(v) else round(float(v), 1) for v in r] for o, r in zip(old["yoy"], np.array(yoy).T)],
                 "condo": [o[:keep] + [None if not np.isfinite(share[y][j]) else int(round(share[y][j])) for y in sorted(share)] for j, o in enumerate(old["condo"])]})

# ---------- --build: everything below runs by hand once a year
def zhvi(level, path, out):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ["HEATMAP_CACHE"] = path
    import heatmap_market as M
    titles = {} if level in ("zip", "county") else dict(zip(*(load(f"{out}/{level}.json")[c] for c in ("ids", "names"))))
    if level == "state": titles = {FIPS[i]: n for i, n in titles.items()} if not next(iter(titles)).isdigit() else titles
    M.zillow(level, M.ZHVI, titles); return M.PAST[level]
FIPS = dict(zip("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(),
                "01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56".split()))

def sf3(folder, st, segs, levels=("040", "050", "860", "140")):
    """Census 2000 Summary File 3. segs: {segment: {name: column}} -> table with level, id and names."""
    z = zipfile.ZipFile(f"{folder}/{st}geo.zip"); rows = []
    for b in z.open(z.namelist()[0]):
        if b[11:13] != b"00": continue      # the whole place, not its urban or rural part
        lv = b[8:11].decode()
        if lv in levels: rows.append((b[18:25].decode(), lv, b[29:31].decode(), b[31:34].decode(), b[55:61].decode(), b[160:165].decode(), b[45:50].decode()))
    g = pd.DataFrame(rows, columns="rec lv st co tract zcta place".split()).set_index("rec")
    for seg, cols in segs.items():
        z = zipfile.ZipFile(f"{folder}/{st}{seg}.zip"); use = {c + 5: n for n, c in cols.items()}
        d = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[4] + list(use), dtype={4: str}, encoding="latin1").rename(columns={4: "rec", **use}).set_index("rec"); g = g.join(d)
    return g

def acs12(folder, files, tables, levels=("040", "050", "860", "140")):
    out = []
    for f in files:
        st = re.search(r"g20125(\w\w)\.csv", f); st = st.group(1) if st else re.search(r"(us|il)g\.csv", f).group(1)
        g = pd.DataFrame([(r[4], r[48]) for r in csv.reader(open(f, encoding="latin1")) if r[3] == "00"], columns=["rec", "id"]).set_index("rec"); g = g[g.id.str[:3].isin(levels)]
        for seq, cols in tables.items():
            p = next(q for q in (f"{os.path.dirname(f)}/20125{st}{seq}000.zip", f"{os.path.dirname(f)}/{st}{seq}.zip") if os.path.exists(q)); z = zipfile.ZipFile(p); use = {c - 1: n for n, c in cols.items()}
            d = pd.read_csv(z.open(next(n for n in z.namelist() if n[0] == "e")), header=None, usecols=[5] + list(use), dtype={5: str}, na_values=["."]).rename(columns={5: "rec", **use}).set_index("rec"); g = g.join(d)
        out.append(g)
    d = pd.concat(out).set_index("id"); return d[~d.index.duplicated()]

def build(root, src):
    out = f"{root}/map"; H = f"{src}/hist"; A = {lv: load(f"{out}/afford/{lv}.json") for lv in LEVELS + ("ca", "tract")}; year = A["county"]["moved"]
    update(out, {"us": zhvi("us", f"{H}/z", out), **{lv: zhvi(lv, f"{H}/z", out) for lv in LEVELS}}, True)
    # SAIPE: median household income, every county and year
    S = {}
    for f in sorted(glob.glob(f"{H}/saipe/*.txt")):
        d = {}
        for l in open(f, encoding="latin1"):
            w = l.split()
            if len(w) > 22 and w[20].replace(",", "").isdigit(): d["us" if w[0] == "00" else w[0].zfill(2) + ("" if w[1] == "0" else w[1].zfill(3))] = float(w[20].replace(",", ""))
        S[int(os.path.basename(f)[:4])] = d
    S = pd.DataFrame(S).sort_index(axis=1); last = S.columns[-1]
    tab = lambda p: pd.read_csv(p, sep="|", dtype={"GEO_ID": str}).set_index("GEO_ID").apply(pd.to_numeric, errors="coerce").pipe(lambda d: d.where(d > 0))
    one = {y: tab(f"{src}/acsdt1y{y}-b19013.dat").B19013_E001 for y in (last, year)} if last < year else None
    grew = {("us" if g[:3] == "010" else g[9:]): (one[year] / one[last])[g] for g in one[year].index if g[:9] in ("0400000US", "0100000US")} if one else {}
    idx = S.div(S[last], axis=0); idx = idx.div([grew.get(i[:2], 1) for i in idx.index], axis=0); ys = list(idx.columns)
    def income(i): r = idx.loc[i] if i in idx.index and idx.loc[i].notna().all() else idx.loc[i[:2]]; return r
    pct = lambda r: [int(round(v * 100)) for v in r]
    # County tax rates and ZIP incomes in each older source
    c00 = sf3(f"{H}/sf3", "us", {"00006": {"inc": 82}, "00060": {"val": 188}, "00069": {"tax": 136}})
    c00["id"] = np.where(c00.lv == "860", "860" + c00.zcta, np.where(c00.lv == "050", "050" + c00.st + c00.co, c00.lv + c00.st)); c00 = c00[c00.lv != "140"].drop_duplicates("id").set_index("id")
    seqs = {"0058": {"inc": 177}, "0106": {"val": 33}, "0107": {"tax": 102}}
    a12 = acs12(H, [f"{H}/a12/usg.csv"] + sorted(glob.glob(f"{H}/a12/st/g20125*.csv")), seqs); a12.index = [i[:3] + i.split("US")[1] for i in a12.index]
    def table(p): d = pd.DataFrame({"inc": tab(p("b19013")).B19013_E001, "val": tab(p("b25077")).B25077_E001, "tax": tab(p("b25103")).B25103_E001}); d = d[d.index.str[3:9].isin(["0000US", "Z200US"]) & d.index.str[:3].isin(["040", "050", "860"])]; d.index = [i[:3] + i.split("US")[1] for i in d.index]; return d
    a19 = table(lambda t: f"{H}/p19/{t}.dat"); a24 = table(lambda t: f"{src}/acsdt5y{year - 1}-{t}.dat"); src4 = [d[~d.index.duplicated()].where(lambda x: x > 0) if d is not c00 else d[["inc", "val", "tax"]].where(lambda x: x > 0) for d in (c00, a12[["inc", "val", "tax"]], a19, a24)]
    rate = pd.DataFrame({j: d.tax / d.val for j, d in enumerate(src4)}); rel = rate.div(rate[3], axis=0)
    def tax(i):
        r = rel.loc["050" + i] if "050" + i in rel.index else None; s = rel.loc["040" + i[:2]]
        return [int(round(100 * float(np.clip(r[j] if r is not None and np.isfinite(r[j]) else s[j], .4, 2.5)))) for j in range(3)]
    F = {"base": year, "years": ys, "anchors": ANCHORS, "now": year - 3}
    own = pd.read_csv(f"{src}/acsdt5y{year - 1}-b25141.dat", sep="|", dtype={"GEO_ID": str}).set_index("GEO_ID").B25141_E001; hh = own[own.index.str.startswith("0500000US")]; hh.index = hh.index.str[9:]
    ci = A["county"]["ids"]; CI = {i: income(i) for i in ci}; CT = {i: tax(i) for i in ci}
    F["county"] = {"inc": [pct(CI[i]) for i in ci], "tax": [CT[i] for i in ci]}
    F["state"] = {"inc": [pct(income(i)) for i in A["state"]["ids"]], "tax": [[int(round(100 * rel.loc["040" + i][j])) for j in range(3)] for i in A["state"]["ids"]]}
    F["us"] = {"inc": pct(idx.loc["us"]), "tax": [int(round(100 * np.average([rel.loc["040" + i][j] for i in A["state"]["ids"]], weights=[own["0400000US" + i] for i in A["state"]["ids"]]))) for j in range(3)]}
    mc = load(f"{out}/geo/metro_counties.json"); F["metro"] = {"inc": [], "tax": []}
    for i in A["metro"]["ids"]:
        cs = [c for c in mc.get(i, []) if c in CI]; w = [hh.get(c, 1) for c in cs]
        F["metro"]["inc"].append(pct(np.average([CI[c] for c in cs], axis=0, weights=w)) if cs else None); F["metro"]["tax"].append([int(round(v)) for v in np.average([CT[c] for c in cs], axis=0, weights=w)] if cs else None)
    inc = [d.inc for d in src4]; rows = []; miss = [0] * 3
    for i, c in zip(A["zip"]["ids"], A["zip"]["county"]):
        p = "050" + c if c and all("050" + c in d.index and np.isfinite(d["050" + c]) for d in inc) else None; r = []
        for d in inc: par = d[p] if p else (d.get("040" + c[:2], np.nan) if c else np.nan); r.append(d.get("860" + i, np.nan) / par)
        r = np.array(r, float) / r[3]; miss = [m + (not np.isfinite(v)) for m, v in zip(miss, r)]; r = np.clip(r, .5, 2)
        for j in (2, 1, 0): r[j] = r[j] if np.isfinite(r[j]) else (r[j + 1] if np.isfinite(r[j + 1]) else 1)
        rows.append([int(round(v * 100)) for v in r[:3]])
    F["zip"] = {"rel": rows}; print("ZIP codes without an income in 2000, 2008-12, 2015-19:", miss, "of", len(rows))
    # Chicago neighborhoods: old tracts go to the neighborhood whose current tract is nearest
    where = load(f"{out}/chicago/areas.json")["tract_ca"]; cen = pd.read_csv(f"{src}/cenpop.txt", dtype=str, encoding="utf-8-sig"); cen.index = cen.STATEFP + cen.COUNTYFP + cen.TRACTCE
    near = cen.reindex(list(where)).dropna(); xy = near[["LATITUDE", "LONGITUDE"]].astype(float).values
    allc = cen[cen.index.str[:5] == "17031"]; axy = allc[["LATITUDE", "LONGITUDE"]].astype(float).values; inchi = allc.index.isin(list(where))
    def ca_of(pts):      # {tract id: (lat, lon)} -> neighborhood, for tracts nearest a tract in the city
        o = {}
        for t, (la, lo) in pts.items():
            j = int(np.argmin((axy[:, 0] - la) ** 2 + ((axy[:, 1] - lo) * .745) ** 2)); o[t] = where[allc.index[j]] if inchi[j] else None
        return o
    def points(f, cols): d = pd.read_csv(f, dtype=str, encoding="utf-8-sig", header=None if cols else 0, names=cols); d.columns = ["st", "co", "tr", "pop", "lat", "lon"]; d = d[(d.st == "17") & (d.co == "031")]; return {"17031" + t.strip().ljust(6, "0"): (float(a), float(b)) for t, a, b in zip(d.tr, d.lat, d.lon) if len(a) > 3}
    p00, p10 = ca_of(points(f"{H}/tract2000.txt", list("abcdef"))), ca_of(points(f"{H}/tract2010.txt", None))
    sys.argv = ["x", root, src]; E = [e * 1000 for e in (0, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 100, 125, 150, 200)]
    def median(n, edges=E):
        c = np.concatenate([[0], np.cumsum(n)]); h = c[-1] / 2; j = min(int(np.searchsorted(c, h) - 1), len(edges) - 1); return np.nan if c[-1] < 100 else (edges[j] + (h - c[j]) / n[j] * (edges[j + 1] - edges[j]) if j < len(edges) - 1 else edges[-1] * 1.1)
    il = sf3(f"{H}/sf3", "il", {"00006": {f"n{j}": 66 + j for j in range(16)}}); il = il[(il.lv == "140") & (il.co == "031")]; il.index = "17031" + il.tract.str.strip().str.ljust(6, "0")
    b12 = acs12(H, [f"{H}/a12/ilg.csv"], {"0058": {f"n{j}": 8 + j for j in range(16)}}); b12 = b12[b12.index.str.startswith("14000US17031")]; b12.index = b12.index.str[7:]
    def b19(p): d = tab(p); d = d[d.index.str.startswith("1400000US17031")]; d.index = d.index.str[9:]; return d[[f"B19001_E{j:03d}" for j in range(2, 18)]].fillna(0)
    meds = []
    for d, m in ((il[[f"n{j}" for j in range(16)]], p00), (b12[[f"n{j}" for j in range(16)]], p10), (b19(f"{H}/p19/b19001.dat"), p10), (b19(f"{src}/acsdt5y{year - 1}-b19001.dat"), where)):
        g = d.astype(float).fillna(0).groupby(pd.Series({t: m.get(t) for t in d.index})).sum(); meds.append((g.apply(lambda r: median(r.values), axis=1), median(d.astype(float).fillna(0).sum().values), median(g.sum().values)))
    print("Cook County and Chicago medians from the counts:", [(round(c), round(z)) for _, c, z in meds], "published county:", [round(float(d["05017031"])) for d in inc])
    R = pd.DataFrame({j: m / c for j, (m, c, _) in enumerate(meds)}).reindex(A["ca"]["ids"]); R = R.div(R[3], axis=0).fillna(1); F["ca"] = {"rel": [[int(round(v * 100)) for v in r[:3]] for r in R.values]}
    F["tract_ca"] = [A["ca"]["ids"].index(where[i]) for i in A["tract"]["ids"]]
    # Insurance: each state's typical escrow payment against its newest year
    K = pd.read_csv(f"{src}/All-state.csv", dtype={"state_FIPS": str}).drop_duplicates(["state_FIPS", "year"]).pivot(index="state_FIPS", columns="year", values="median_premium"); K = K.div(K[K.columns[-1]], axis=0)
    w = pd.Series({i: own["0400000US" + i] for i in A["state"]["ids"]}); us = (K.reindex(w.index).mul(w, axis=0)).sum() / w.sum()
    F["ins"] = {"years": [int(y) for y in K.columns], "us": pct(us), **{i: pct(K.loc[i].fillna(us)) for i in A["state"]["ids"]}}
    cpi = pd.read_csv(f"{H}/cpi.csv", index_col=0).iloc[:, 0].dropna(); cpi = cpi.groupby(cpi.index.str[:4].astype(int)).mean(); cpi = cpi[(cpi.index >= 1999) & (cpi.index <= year)] / cpi[year]
    F["cpi"] = {"years": [int(y) for y in cpi.index], "index": pct(cpi)}
    save(f"{out}/past/factors.json", F)
    s = chicago_sales(out, H); end = int(load(f"{out}/chicago/sales.json")["through"].replace("-", "")); chicago(out, s, end // 100 * 12 + end % 100 - 1, 2000 * 12 + 11)

def chicago_sales(out, H):
    """Arm's-length home sales since 2000, as heatmap_chicago.py counts them. resource/wvhk-k5uv.csv: pin, class, sale_date, sale_price, doc_no,
    num_parcels_sale and the two sale_filter columns, where township_code starts with 7, class starts with 2 and sale_price >= 10000."""
    where = load(f"{out}/chicago/areas.json"); T = lambda p: pd.read_csv(p, dtype=str)
    s = pd.concat([T(f) for f in sorted(glob.glob(f"{H}/sales/[12]*.csv"))]); s["price"] = s.sale_price.astype(float); n = pd.to_numeric(s.num_parcels_sale, errors="coerce").fillna(1)
    s = s[(s.price >= 30000) & (s.sale_filter_same_sale_within_365 != "true") & (s.sale_filter_deed_type != "true") & ((n <= 1) | ((n <= 3) & (s["class"] == "299"))) & ~s["class"].isin(["200", "201", "241", "290"])]
    import heatmap_resale; total = s.doc_no.nunique(); s = heatmap_resale.place(s, T(f"{H}/pins.csv"), where["tract_ca"]); print("sales placed:", round(len(s) / total * 100, 1), "%")
    s["kind"] = np.where(s["class"] == "299", "condo", np.where(s["class"].isin(["211", "212"]), "flats", "house")); s["m"] = s.sale_date.str[:4].astype(int) * 12 + s.sale_date.str[5:7].astype(int) - 1
    print("sales a year:", s.groupby(s.m // 12).size().to_dict()); return s

if __name__ == "__main__": build(sys.argv[1], sys.argv[sys.argv.index("--build") + 1])
