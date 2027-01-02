"""Sure Thing heat map, Chicago layer: recorded sales and building permits by neighborhood, census tract and block group.

Usage: python3 heatmap_chicago.py <outdir> [--force]     (writes <outdir>/map/chicago/*.json; needs pandas)

Sources
  City of Chicago building permits (updated daily): homes added and removed by each permit, with its location.
  Cook County Assessor parcel sales and parcel list (updated about monthly): recorded sale prices, and how many
  houses, flats and condos each block group has. Downloaded only when the county has posted something newer.
  Realtor.com and Zillow by ZIP code, and Census vacancy, from the national layers built before this one.

Chicago score = 60% the score of the ZIP codes the homes are in + 40% a local signal: price change (40%),
vacant homes for sale or rent (40%, fewer is tighter) and how fast homes sell (20%), ranked within the city and
put on the same 0 to 100 scale as the ZIP scores. Price change comes from the tract, or from the neighborhood where
the tract had fewer than 20 sales in either year.
"""
import datetime as dt, io, json, math, os, re, subprocess, sys
import numpy as np, pandas as pd

MAP = os.path.join(sys.argv[1], "map"); OUT = os.path.join(MAP, "chicago"); os.makedirs(OUT, exist_ok=True)
CITY, COUNTY = "https://data.cityofchicago.org/", "https://datacatalog.cookcountyil.gov/"
SALES, PINS, PERMITS = "wvhk-k5uv", "pabr-t5kh", "ydr8-5enu"
R = 6371000.0
load = lambda p: json.load(open(os.path.join(MAP, p)))

def get(url, **q):
    args = ["curl", "-sS", "-m", "600", "--retry", "3", "--fail", "-G", url]
    for k, v in q.items(): args += ["--data-urlencode", f"${k}={v}"]
    return subprocess.run(args, capture_output=True, check=True).stdout

def table(url, **q):
    d = pd.read_csv(io.BytesIO(get(url, limit=3000000, **q)), dtype=str)
    if len(d) < 100: raise SystemExit(f"{url} returned only {len(d)} rows")
    return d

def write(name, obj):
    s = json.dumps(obj, separators=(",", ":"), ensure_ascii=False); p = os.path.join(OUT, name)
    if os.path.exists(p) and open(p, encoding="utf-8").read() == s: return
    open(p, "w", encoding="utf-8").write(s); print("chicago:", name, "updated")

def lst(s, nd):
    return [None if not np.isfinite(v) else (int(round(v)) if nd == 0 else round(float(v), nd)) for v in s.astype(float)]

where = load("chicago/areas.json")           # block group -> community area and ZIP, tract -> community area
KIND = lambda c: "condo" if c == "299" else ("flats" if c in ("211", "212") else "house")

# Sales: summarized to small areas and kept, so the daily run only redoes this when the county posts new sales
def county_stamp():
    return {i: json.loads(subprocess.run(["curl", "-sS", "-m", "60", "--retry", "3", "--fail", f"{COUNTY}api/views/{i}.json"], capture_output=True, check=True).stdout)["rowsUpdatedAt"] for i in (SALES, PINS)}

def change(now, before, keys):
    """Median price change with the mix of condos, flats and houses held still."""
    a, b = (x.groupby(keys + ["kind"]).price.agg(["median", "size"]) for x in (now, before))
    j = a.join(b, rsuffix="_b", how="inner"); j = j[(j["size"] >= 5) & (j["size_b"] >= 5)]
    j["l"] = np.log(j["median"] / j.median_b) * j["size"]
    g = j.groupby(level=0); n = g["size"].sum(); least = np.minimum(n, g["size_b"].sum())
    return ((np.exp(g.l.sum() / n) - 1) * 100).where(least >= 20)     # fewer than 20 sales in either year is mostly noise

def sales():
    pins = table(f"{COUNTY}resource/{PINS}.csv", select="pin,class,census_block_geoid,chicago_community_area_num",
                 where="chicago_community_area_num is not null and starts_with(class,'2')")
    pins["pin"] = pins.pin.str.zfill(14); pins["bg"] = pins.census_block_geoid.str[:12]; pins["tract"] = pins.bg.str[:11]
    pins["ca"] = pins.chicago_community_area_num.astype(float).astype(int).astype(str)
    pins = pins[~pins["class"].isin(["200", "201", "241", "290"])].drop_duplicates("pin")   # not homes
    first = f"{dt.date.today().year - 3}-01-01"
    s = table(f"{COUNTY}resource/{SALES}.csv", select="pin,class,sale_date,sale_price,doc_no,num_parcels_sale,sale_filter_same_sale_within_365,sale_filter_deed_type",
              where=f"sale_date>='{first}' and starts_with(township_code,'7') and starts_with(class,'2') and sale_price>=30000")
    s["price"] = s.sale_price.astype(float); s["n"] = pd.to_numeric(s.num_parcels_sale, errors="coerce").fillna(1)
    # Arm's-length sales of one home; a condo sold with its parking space counts once
    s = s[(s.sale_filter_same_sale_within_365 != "true") & (s.sale_filter_deed_type != "true") & ((s.n <= 1) | ((s.n <= 3) & (s["class"] == "299")))]
    s["pin"] = s.pin.str.zfill(14)
    s = s.merge(pins[["pin", "bg", "tract", "ca"]], on="pin").drop_duplicates("doc_no")
    s["kind"] = s["class"].map(KIND)
    s["m"] = s.sale_date.str[:4].astype(int) * 12 + s.sale_date.str[5:7].astype(int) - 1
    # The newest months are still being recorded: end on the last one with at least 75% of the year-earlier count
    c = s.groupby("m").size(); end = max(m for m in c.index if m - 12 in c.index and c[m] >= .75 * c[m - 12])
    now, was = s[s.m.between(end - 11, end)], s[s.m.between(end - 23, end - 12)]
    out = {"through": f"{end // 12}-{end % 12 + 1:02d}", "city": {"sold": len(now), "sold_before": len(was), "median": int(now.price.median()), "homes": len(pins)}}
    allnow = now.assign(all="city"); out["city"]["yoy"] = round(float(change(allnow, was.assign(all="city"), ["all"])["city"]), 1)
    for lv in ("ca", "tract", "bg"):
        g = pd.DataFrame({"homes": pins.groupby(lv).size()})
        g["sold"] = now.groupby(lv).size(); g["sold"] = g.sold.fillna(0)
        g["price"] = now.groupby(lv).price.median().where(g.sold >= 5)
        g["condo"] = (now[now.kind == "condo"].groupby(lv).size().reindex(g.index).fillna(0) / g.sold * 100).where(g.sold >= 5)      # for HOA fees in the affordability measure
        if lv != "bg": g["yoy"] = change(now, was, [lv])
        else: g["yoy"] = out["tract_yoy"].reindex(g.index.str[:11]).values     # a block group is too small; use its tract's
        if lv == "tract": out["tract_yoy"] = g.yoy
        g["pace"] = (g.sold / g.homes * 100).where(g.homes >= 50)
        out[lv] = {"ids": g.index.tolist(), "homes": lst(g.homes, 0), "sold": lst(g.sold, 0), "price": lst(g.price, 0), "yoy": lst(g.yoy, 1), "pace": lst(g.pace, 1), "condo": lst(g.condo, 0)}
    del out["tract_yoy"]
    import heatmap_past; heatmap_past.chicago(MAP, s, end)      # the Affordability tab's past prices
    print("chicago: sales through", out["through"], out["city"])
    return out

LATE = None; path = os.path.join(OUT, "sales.json"); stamp = county_stamp()
old = json.load(open(path)) if os.path.exists(path) else {}
if old.get("stamp") != stamp or "condo" not in old["ca"] or "--force" in sys.argv:
    S = {"stamp": stamp, **sales()}
    try: import heatmap_resale; t = S["through"]; heatmap_resale.update(MAP, int(t[:4]) * 12 + int(t[5:]) - 1)      # the same-home price index
    except (Exception, SystemExit) as e: S["stamp"] = None; LATE = f"resale index not updated, will retry next run: {e!r}"      # the rest of the layer goes ahead
    write("sales.json", S)
else: S = old; print("chicago: county sales unchanged")

WORDS = {w: i + 1 for i, w in enumerate("ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE".split())}
N = r"(?<![\d'$#])\(?(\d{1,3}|" + "|".join(WORDS) + r")\)?(?: ?\(\d+\))? ?"
SKIP = r"REVISION|REVISE|AMENDMENT TO|REINSTATE|CHANGE OF CONTRACTOR|TENT|CANOP|BUILD ?OUT OF .{0,40}(?:TENANT|SPACE)|(?:CAISSON|FOUNDATION|EXCAVATION|SUPERSTRUCTURE|GRADE BEAM)S?\b.{0,45}\b(?:ONLY|PERMIT FOR|PERMIT THROUGH)|^.{0,40}INSTALL CAISSON"
def homes_in(text):
    """Homes in a new building, read from the permit's description. 0 = adds none, None = can't tell.
    The city fills in its own count about a quarter late, so this covers the newest permits. Checked against
    2,626 permits from 2025-26 that have the city's count: 93% matched exactly and the total was within 1%."""
    t = re.sub(r"[\s\-–/&]+", " ", str(text).upper())
    if re.search(SKIP, t) or re.search(r"(?:GARAGE|PORCH|DECK|DEMOLITION).*EXISTING", t): return 0
    n = lambda s: int(s) if s.isdigit() else WORDS[s]
    kinds = re.findall(N + r"(?:STANDARD|EFFICIENCY|AFFORDABLE) (?:DWELLING )?UNITS?|" + N + r"DWELLING UNITS?", t)
    if kinds and "EFFICIENCY" in t: return sum(n(a or b) for a, b in kinds)
    for p in (N + r"(?:NEW |TOTAL |RESIDENTIAL |RENTAL |CONDO\w* |AFFORDABLE |HOUSING |FAMILY )*(?:DWELL+ING|D\.? ?U\b|DUS\b|UNIT|APARTMENT|RESIDENCES\b)",
              N + r"(?:NEW )?(?:\d STORY )?(?:TOWN ?HO|ROW ?HO)", N + r"(?:FLATS?\b|FAMILY)", r"\b(?:DU|UNITS) ?[:=] ?(\d+)"):
        m = re.search(p, t)
        if m: return n(m.group(1))
    if re.search(r"SINGLE FAM|\bS\.?F\.?[RH]\b|SINGLE RESIDENCE|FAMILY (?:RESIDENCE|HOME)|COACH HOUSE|\bADU\b", t): return 1
    return None if re.search(r"RESIDEN|DWELLING|APARTMENT|CONDO|MIXED USE", t) else 0

# Permits: every run. A year of permits that add or remove homes
today = dt.date.today(); since = today - dt.timedelta(days=365)
p = table(f"{CITY}resource/{PERMITS}.csv", where=f"issue_date>='{today - dt.timedelta(days=500)}' and latitude is not null and (residential_unit_change != 0 or (residential_unit_change is null and permit_type='PERMIT - NEW CONSTRUCTION'))",
          select="id,permit_type,issue_date,residential_unit_change,latitude,longitude,street_number,street_direction,street_name,permit_status,work_description", order="issue_date,id")
p = p[~p.permit_status.fillna("").str.contains("REVOKED|CANCEL|SUSPEND", case=False)].reset_index(drop=True)
p["day"] = p.issue_date.str[:10]; newest = p.day.max()
counted = p.residential_unit_change.notna(); reported = p.day[counted].max()      # how far the city's own counts run
p["u"] = pd.to_numeric(p.residential_unit_change.where(counted, p.work_description.map(homes_in)), errors="coerce").fillna(0).astype(int)
p["est"] = ~counted
# Homes added: the last 365 days. Homes removed: the 365 days up to the city's last count, since demolition permits don't describe them
back = str(dt.date.fromisoformat(reported) - dt.timedelta(days=365))
p = p[((p.u > 0) & (p.day >= str(since))) | ((p.u < 0) & (p.day > back))].reset_index(drop=True)
p["lat"], p["lon"] = p.latitude.astype(float), p.longitude.astype(float)
p["x"] = R * np.cos(np.radians(p.lat)) * np.radians(p.lon + 87.7); p["y"] = R * np.radians(p.lat)

def inside(x, y, rings):
    hit = np.zeros(len(x), bool)
    for r in rings:
        r = np.asarray(r); x0, y0, x1, y1 = r[:-1, 0], r[:-1, 1], r[1:, 0], r[1:, 1]
        for i in range(len(x0)):
            m = (y0[i] > y) != (y1[i] > y)
            if m.any(): hit[m] ^= x[m] < (x1[i] - x0[i]) * (y[m] - y0[i]) / (y1[i] - y0[i]) + x0[i]
    return hit

def shapes(topo):
    k, t = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = [np.cumsum(np.array(a), axis=0) * k + t for a in topo["arcs"]]
    def ring(ix): return np.concatenate([(arcs[i] if i >= 0 else arcs[~i][::-1])[(1 if n else 0):] for n, i in enumerate(ix)])
    for g in topo["objects"]["bg"]["geometries"]:
        if g["type"] == "Polygon": yield g["id"], [ring(r) for r in g["arcs"]]
        elif g["type"] == "MultiPolygon": yield g["id"], [ring(r) for q in g["arcs"] for r in q]

p["bg"] = None
for i, rings in shapes(json.load(open(os.path.join(MAP, "geo", "chi-bg.json")))):
    b = np.concatenate(rings); lo, hi = b.min(0), b.max(0)
    m = p.bg.isna().values & p.x.between(lo[0], hi[0]).values & p.y.between(lo[1], hi[1]).values
    if m.any():
        w = np.flatnonzero(m); p.iloc[w[inside(p.x.values[w], p.y.values[w], rings)], p.columns.get_loc("bg")] = i
p = p[p.bg.notna()]
p["tract"] = p.bg.str[:11]; p["ca"] = p.bg.map(where["bg_ca"])

Z = load("zip.json"); zi = pd.DataFrame({k: Z[k] for k in ("score", "mos", "dom", "cut", "rent_yoy", "hv_yoy", "act")}, index=Z["ids"]).astype(float)
V = load("census/bg17031.json"); vb = pd.DataFrame({k: V[k] for k in ("units", "vac", "rent")}, index=V["ids"]).astype(float)
base = pd.DataFrame({"zip": pd.Series(where["bg_zip"]), "ca": pd.Series(where["bg_ca"])}); base["tract"] = base.index.str[:11]; base["bg"] = base.index
base = base.join(vb).join(zi, on="zip")
names = where["ca_names"]
wavg = lambda d, key, c, w: (d[c] * d[w]).groupby(d[key]).sum(min_count=1) / d[w].where(d[c].notna()).groupby(d[key]).sum()

meta = {"permits_through": newest, "since": str(since), "counted_through": reported, "sales_through": S["through"], "listings": Z["month"], "city": S["city"],
        "added": int(p.u[p.u > 0].sum()), "removed": int(-p.u[p.u < 0].sum())}
for lv in ("ca", "tract", "bg"):
    s = pd.DataFrame({k: v for k, v in S[lv].items() if k != "ids"}, index=S[lv]["ids"]).astype(float)
    ids = sorted(base[lv].dropna().unique(), key=lambda i: (len(i), i))
    d = pd.DataFrame(index=ids).join(s)
    b = base.assign(w=base.units.fillna(0) + .01)
    d["units"] = b.groupby(lv).units.sum(); d["vac"] = wavg(b, lv, "vac", "w").where(d.units >= 100)
    for c in ("score", "mos", "dom", "cut", "rent_yoy"): d[c] = wavg(b, lv, c, "w")
    d["rent"] = wavg(b, lv, "rent", "w")
    d["zipscore"] = d.score
    up, dn = p[p.u > 0].groupby(lv).u.sum(), -p[p.u < 0].groupby(lv).u.sum()
    d["added"] = up; d["removed"] = dn; d[["added", "removed"]] = d[["added", "removed"]].fillna(0)
    d["build"] = (d.added / d.units * 1000).where(d.units >= 100)
    if lv == "ca": ca_yoy = d.yoy
    up_yoy = d.yoy.fillna(pd.Series({i: ca_yoy.get(where["bg_ca" if lv == "bg" else "tract_ca"].get(i)) for i in ids}, dtype=float)) if lv != "ca" else d.yoy
    sig = pd.DataFrame({"yoy": up_yoy.rank(pct=True), "vac": 1 - d.vac.rank(pct=True), "pace": d.pace.rank(pct=True)}); w = np.array([.4, .4, .2])
    have = sig.notna().values * w
    loc = pd.Series(np.where(have.sum(1) >= .55, np.nansum(sig.values * w, axis=1) / np.where(have.sum(1) > 0, have.sum(1), 1), np.nan), d.index)
    ok = loc.notna() & d.zipscore.notna()
    q = np.quantile(d.zipscore[ok], loc[ok].rank(pct=True))
    d["local"] = pd.Series(q, d.index[ok]).reindex(d.index)
    d["score"] = np.where(d.local.notna(), .6 * d.zipscore + .4 * d.local, d.zipscore)
    d.loc[d.units < 50, "score"] = np.nan      # parks, airports, rail yards
    cols = {"score": 0, "zipscore": 0, "local": 0, "price": 0, "yoy": 1, "mos": 1, "dom": 0, "cut": 1, "sold": 0, "pace": 1, "condo": 0, "vac": 1, "rent": 0, "rent_yoy": 1, "added": 0, "removed": 0, "build": 1, "units": 0}
    o = {"ids": ids, "ca": [i if lv == "ca" else (where["bg_ca"] if lv == "bg" else where["tract_ca"]).get(i) for i in ids]}
    if lv == "ca": o["names"] = [names[i] for i in ids]
    for c, nd in cols.items(): o[c] = lst(d[c], nd)
    write(f"{lv}.json", o)
pt = p[(p.permit_type == "PERMIT - NEW CONSTRUCTION") & (p.u > 0)]
case = lambda s: " ".join(w if re.match(r"\d", w) else w.capitalize() for w in str(s).split())
write("permits.json", {"since": str(since), "through": newest, "rows": [[int(r.x), int(r.y), r.u, r.day, int(r.est), f"{r.street_number} {r.street_direction} {case(r.street_name)}".replace("nan ", "")] for r in pt.itertuples()]})
write("meta.json", meta)

# Who is building each one, and the rest of the city's record, in the same order as permits.json. Shown when a dot is clicked
COMPANY = re.compile(r"\b(LLC|L\.? ?L\.? ?C|LLP|INC|CORP\w*|LP|LTD|TRUST\w*|TR|COMPANY|CO|HOMES?|CITY|CHICAGO|DEVELOP\w*|DEV|GROUP|PROPERT\w*|HOUSING|CONSTRUCT\w*|CONST|BUILD\w*|INVEST\w*|HOLDINGS?|CAPITAL|PARTNERS\w*|VENTURES?|REAL|REALTY|ESTATES?|MANAGEMENT|MGMT|ENTERPRISES?|SERVICES?|CHURCH|UNIVERSITY|FOUNDATION|ASSOC\w*|BANK|FUND|SERIES|LAND|DESIGN\w*|ARCHITECT\w*|STUDIO|CONTRACT\w*|CENTER|PARK|AUTHORITY|COUNTY|DEPARTMENT|DEPT|HABITAT)\b|\d|&", re.I)
KEEP = {"LLC", "LLP", "LP", "II", "III", "IV", "JR", "SR", "N", "S", "E", "W", "NW", "SW", "NE", "SE", "USA", "US", "DBA"}
def name(s):
    s = re.sub(r"\s+", " ", str(s)).strip(" ,"); m = re.fullmatch(r"([^,]+), ([^,]+)", s)
    if m and not COMPANY.search(s): s = f"{m[2]} {m[1]}"      # KURDZIEL, ZENON
    return " ".join(w if w.strip(".,") in KEEP or "." in w[:-1] or not re.search("[AEIOUY]", w) else re.sub(r"[A-Z]+", lambda x: x[0] if len(x[0]) == 1 else x[0].capitalize(), w).replace("'S", "'s") for w in s.upper().split())
plain = lambda s: re.sub(r"\W", "", s).upper()      # the same company can be listed twice with different commas
def people():
    c = table(f"{CITY}resource/{PERMITS}.csv", where=f"issue_date>='{since}' and permit_type='PERMIT - NEW CONSTRUCTION'",
              select="id,permit_,permit_status,permit_milestone,application_start_date,reported_cost,pin_list,ward,work_description," + ",".join(f"contact_{i}_{k}" for i in range(1, 16) for k in ("type", "name"))).fillna("").drop_duplicates("id").set_index("id")
    for i in pt.id:
        if i not in c.index: yield None; continue
        r = c.loc[i]; who = {"o": [], "b": [], "a": []}
        for k in range(1, 16):
            t, n = r[f"contact_{k}_type"], r[f"contact_{k}_name"]
            if not n: continue
            # People building a home to live in aren't named
            shown = "Owner-occupant (a private person)" if t == "OWNER OCCUPIED" and not COMPANY.search(n) else name(n)
            for key, ok in (("o", t.startswith("OWNER")), ("b", "GENERAL CONTRACTOR" in t), ("a", "ARCHITECT" in t)):
                if ok and plain(shown) not in map(plain, who[key]): who[key].append(shown)
        cost = float(r.reported_cost or 0)
        yield [r.permit_, who["o"], who["b"], who["a"], int(cost) if cost >= 1000 else None, r.application_start_date[:10], (r.permit_milestone or r.permit_status).capitalize(), r.ward,
               [re.sub(r"\D", "", q) for q in re.split(r"[|,; ]+", r.pin_list) if len(re.sub(r"\D", "", q)) in (10, 14)][:3], re.sub(r"\s+", " ", r.work_description).strip()]
write("permit_info.json", {"rows": list(people())})
if LATE: raise SystemExit(LATE)
