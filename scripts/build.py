"""Sure Thing: turn raw FRED CSVs (raw/<ID>.csv) into the site's JSON datasets (<outdir>/<name>.json).

Each output is {"rows": [...], "meta": [...]}: rows are one object per date, meta records this
script and the FRED series used, so every number on the page can be traced back.
Run fetch.sh first, then: python3 build.py <outdir>
"""
import csv, json, os, sys, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "data")
os.makedirs(OUT, exist_ok=True)
CODE = open(os.path.abspath(__file__)).read()


def load(sid):
    """FRED CSV -> {date_str: float}, skipping missing ('.' or empty)."""
    s = {}
    with open(os.path.join(RAW, sid + ".csv")) as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            if len(row) < 2 or row[1] in ("", "."):
                continue
            s[row[0]] = float(row[1])
    return s


def shift(d, months):
    y, m = int(d[:4]), int(d[5:7]) - 1 + months
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}-01"


def yoy(s, d, lag=12):
    p = s.get(shift(d, -lag))
    return None if p in (None, 0) or d not in s else round((s[d] / p - 1) * 100, 2)


def rnd(x, n=2):
    return None if x is None else round(x, n)


def write(name, rows, series, start=None):
    if start:
        rows = [r for r in rows if r["date"] >= start]
    rows = [r for r in rows if any(v is not None for k, v in r.items() if k != "date")]
    meta = [{"label": "build.py", "value": CODE, "type": "code", "lang": "python"},
            {"label": "Source", "value": "FRED (Federal Reserve Bank of St. Louis), series: " + ", ".join(series)},
            {"label": "Built", "value": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}]
    path = os.path.join(OUT, name + ".json")
    if os.path.exists(path) and json.load(open(path))["rows"] == rows:
        print(name, "unchanged")          # keep the old file, so a run with no new data commits nothing
        return rows
    with open(path, "w") as f:
        json.dump({"rows": rows, "meta": meta}, f, separators=(",", ":"))
    print(name, len(rows), rows[-1]["date"] if rows else "-")
    return rows


def monthly(spec, start, series):
    """spec: {col: fn(date)->value}. Dates = union of all series' dates from start."""
    S = {sid: load(sid) for sid in series}
    dates = sorted({d for s in S.values() for d in s if d >= start})
    return S, [dict(date=d, **{c: f(S, d) for c, f in spec.items()}) for d in dates]


# ---------- house prices ----------
ids = ["CSUSHPISA", "SPCS20RSA", "CHXRSA", "HPIPONM226S", "CPIAUCSL", "CUSR0000SEHC"]
S = {i: load(i) for i in ids}
base = "2000-01-01"
def real(sid, d):
    if d not in S[sid] or d not in S["CPIAUCSL"]:
        return None
    return round(S[sid][d] / S["CPIAUCSL"][d] / (S[sid][base] / S["CPIAUCSL"][base]) * 100, 1)
def p2r(d):
    if d not in S["CSUSHPISA"] or d not in S["CUSR0000SEHC"]:
        return None
    return round(S["CSUSHPISA"][d] / S["CUSR0000SEHC"][d] / (S["CSUSHPISA"][base] / S["CUSR0000SEHC"][base]) * 100, 1)
dates = sorted(set(S["CSUSHPISA"]) | set(S["HPIPONM226S"]))
prices = write("prices", [dict(
    date=d,
    cs_nat=rnd(S["CSUSHPISA"].get(d)), cs_20=rnd(S["SPCS20RSA"].get(d)), cs_chi=rnd(S["CHXRSA"].get(d)),
    fhfa=rnd(S["HPIPONM226S"].get(d)),
    cs_nat_yoy=yoy(S["CSUSHPISA"], d), cs_20_yoy=yoy(S["SPCS20RSA"], d), cs_chi_yoy=yoy(S["CHXRSA"], d),
    fhfa_yoy=yoy(S["HPIPONM226S"], d),
    real_nat=real("CSUSHPISA", d), real_chi=real("CHXRSA", d), price_rent=p2r(d)) for d in dates], ids)

# ---------- construction ----------
ids = ["HOUST", "HOUST1F", "HOUST5F", "PERMIT", "COMPUTSA", "UNDCONTSA"]
S, rows = monthly({"starts": lambda S, d: S["HOUST"].get(d), "starts_1f": lambda S, d: S["HOUST1F"].get(d),
                   "starts_5p": lambda S, d: S["HOUST5F"].get(d), "permits": lambda S, d: S["PERMIT"].get(d),
                   "completions": lambda S, d: S["COMPUTSA"].get(d), "under_constr": lambda S, d: S["UNDCONTSA"].get(d)},
                  "1960-01-01", ids)
construction = write("construction", rows, ids)

# ---------- new & existing home sales ----------
ids = ["HSN1F", "MSACSR", "MSPNHSUS", "HNFSEPUSSA", "EXHOSLUSM495S"]
S, rows = monthly({"new_sales": lambda S, d: S["HSN1F"].get(d), "months_supply": lambda S, d: S["MSACSR"].get(d),
                   "new_median_price": lambda S, d: S["MSPNHSUS"].get(d), "new_for_sale": lambda S, d: S["HNFSEPUSSA"].get(d),
                   "existing_sales": lambda S, d: rnd(S["EXHOSLUSM495S"][d] / 1e6) if d in S["EXHOSLUSM495S"] else None},
                  "1963-01-01", ids)
sales = write("sales", rows, ids)

# ---------- inventory (Realtor.com) ----------
ids = ["ACTLISCOUUS", "ACTLISCOU16980", "MEDLISPRIUS", "MEDLISPRI16980", "MEDDAYONMARUS", "MEDDAYONMAR16980"]
S, rows = monthly({"us_active": lambda S, d: S["ACTLISCOUUS"].get(d), "chi_active": lambda S, d: S["ACTLISCOU16980"].get(d),
                   "us_active_yoy": lambda S, d: yoy(S["ACTLISCOUUS"], d), "chi_active_yoy": lambda S, d: yoy(S["ACTLISCOU16980"], d),
                   "us_list_price": lambda S, d: S["MEDLISPRIUS"].get(d), "chi_list_price": lambda S, d: S["MEDLISPRI16980"].get(d),
                   "us_dom": lambda S, d: S["MEDDAYONMARUS"].get(d), "chi_dom": lambda S, d: S["MEDDAYONMAR16980"].get(d)},
                  "2016-07-01", ids)
inventory = write("inventory", rows, ids)

# ---------- mortgage rates (weekly) ----------
ids = ["MORTGAGE30US", "MORTGAGE15US", "DGS10"]
m30, m15, t10 = (load(i) for i in ids)
t10d = sorted(t10)
rows, j = [], 0
for d in sorted(m30):
    while j + 1 < len(t10d) and t10d[j + 1] <= d:
        j += 1
    t = t10[t10d[j]] if t10d and t10d[j] <= d else None
    rows.append(dict(date=d, mtg30=m30[d], mtg15=m15.get(d), t10=t,
                     spread=rnd(m30[d] - t) if t is not None else None))
rates = write("rates", rows, ids)

# ---------- what insurers charge for home insurance (monthly producer price index): brings the map's premiums up to date ----------
ids = ["PCU9241269241262"]
write("insurance", [dict(date=d, index=v) for d, v in sorted(load(ids[0]).items())], ids, start="2018-01-01")

# ---------- quarterly housing finance & tenure ----------
ids = ["DRSFRMACBS", "RHORUSQ156N", "RRVRUSQ156N", "PRFI", "GDP", "HHMSDODNS", "TNWBSHNO", "A191RL1Q225SBEA"]
S = {i: load(i) for i in ids}
dates = sorted(d for d in set().union(*S.values()) if d >= "1960-01-01")
quarterly = write("quarterly", [dict(
    date=d, delinq=S["DRSFRMACBS"].get(d), homeown=S["RHORUSQ156N"].get(d), rent_vacancy=S["RRVRUSQ156N"].get(d),
    resinv_gdp=rnd(S["PRFI"][d] / S["GDP"][d] * 100) if d in S["PRFI"] and d in S["GDP"] else None,
    mtg_debt_t=rnd(S["HHMSDODNS"][d] / 1e6) if d in S["HHMSDODNS"] else None,
    net_worth_t=rnd(S["TNWBSHNO"][d] / 1e6, 1) if d in S["TNWBSHNO"] else None,
    gdp_growth=S["A191RL1Q225SBEA"].get(d)) for d in dates], ids)

# ---------- inflation & policy rate ----------
ids = ["CPIAUCSL", "CPILFESL", "PCEPI", "PCEPILFE", "CUSR0000SAH1", "CUSR0000SEHA", "CUSR0000SEHC", "FEDFUNDS"]
S, rows = monthly({"cpi_yoy": lambda S, d: yoy(S["CPIAUCSL"], d), "core_cpi_yoy": lambda S, d: yoy(S["CPILFESL"], d),
                   "pce_yoy": lambda S, d: yoy(S["PCEPI"], d), "core_pce_yoy": lambda S, d: yoy(S["PCEPILFE"], d),
                   "shelter_yoy": lambda S, d: yoy(S["CUSR0000SAH1"], d), "rent_yoy": lambda S, d: yoy(S["CUSR0000SEHA"], d),
                   "oer_yoy": lambda S, d: yoy(S["CUSR0000SEHC"], d), "fed_funds": lambda S, d: S["FEDFUNDS"].get(d)},
                  "1960-01-01", ids)
inflation = write("inflation", rows, ids)

# ---------- labor (monthly) ----------
ids = ["PAYEMS", "UNRATE", "CIVPART", "LNS12300060", "USCONS", "JTSJOL", "CHIC917URN"]
S, rows = monthly({"payroll_chg": lambda S, d: rnd(S["PAYEMS"][d] - S["PAYEMS"][shift(d, -1)], 0)
                   if d in S["PAYEMS"] and shift(d, -1) in S["PAYEMS"] else None,
                   "unrate": lambda S, d: S["UNRATE"].get(d), "chi_unrate": lambda S, d: S["CHIC917URN"].get(d),
                   "lfpr": lambda S, d: S["CIVPART"].get(d), "prime_epop": lambda S, d: S["LNS12300060"].get(d),
                   "constr_emp": lambda S, d: S["USCONS"].get(d), "openings": lambda S, d: S["JTSJOL"].get(d)},
                  "1960-01-01", ids)
labor = write("labor", rows, ids)

# ---------- weekly claims ----------
ids = ["ICSA", "CCSA"]
ic, cc = load("ICSA"), load("CCSA")
d_ic = sorted(ic)
rows = []
for i, d in enumerate(d_ic):
    if d < "1990-01-01":
        continue
    w = [ic[x] for x in d_ic[max(0, i - 3):i + 1]]
    rows.append(dict(date=d, initial=ic[d], initial_4wk=round(sum(w) / len(w)), continued=cc.get(d)))
claims = write("claims", rows, ids)

# ---------- activity (monthly) ----------
ids = ["RSAFS", "INDPRO", "TOTALSA"]
S, rows = monthly({"retail_yoy": lambda S, d: yoy(S["RSAFS"], d), "indpro_yoy": lambda S, d: yoy(S["INDPRO"], d),
                   "vehicle_sales": lambda S, d: S["TOTALSA"].get(d)}, "1970-01-01", ids)
activity = write("activity", rows, ids)


# ---------- latest readings (one row per headline metric) ----------
def last(rows, col, back=1):
    """Latest non-null value of col, plus the value `back` non-null observations earlier."""
    obs = [(r["date"], r[col]) for r in rows if r.get(col) is not None]
    (d, v), p = obs[-1], obs[-1 - back][1] if len(obs) > back else None
    return d, v, p

latest_spec = [  # metric, rows, column, observations back for the comparison, comparison label
    ("mtg30", rates, "mtg30", 1, "vs prior week"),
    ("mtg30_yr", rates, "mtg30", 52, "vs a year ago"),
    ("cs_nat_yoy", prices, "cs_nat_yoy", 1, "vs prior month"),
    ("cs_chi_yoy", prices, "cs_chi_yoy", 1, "vs prior month"),
    ("cs_20_yoy", prices, "cs_20_yoy", 1, "vs prior month"),
    ("fhfa_yoy", prices, "fhfa_yoy", 1, "vs prior month"),
    ("starts", construction, "starts", 1, "vs prior month"),
    ("starts_1f", construction, "starts_1f", 1, "vs prior month"),
    ("new_sales", sales, "new_sales", 1, "vs prior month"),
    ("months_supply", sales, "months_supply", 1, "vs prior month"),
    ("existing_sales", sales, "existing_sales", 1, "vs prior month"),
    ("us_active_yoy", inventory, "us_active_yoy", 1, "vs prior month"),
    ("chi_active_yoy", inventory, "chi_active_yoy", 1, "vs prior month"),
    ("chi_active", inventory, "chi_active", 12, "vs a year ago"),
    ("chi_list_price", inventory, "chi_list_price", 12, "vs a year ago"),
    ("chi_dom", inventory, "chi_dom", 12, "vs a year ago"),
    ("unrate", labor, "unrate", 1, "vs prior month"),
    ("chi_unrate", labor, "chi_unrate", 12, "vs a year ago"),
    ("payroll_chg", labor, "payroll_chg", 1, "vs prior month"),
    ("cpi_yoy", inflation, "cpi_yoy", 1, "vs prior month"),
    ("core_pce_yoy", inflation, "core_pce_yoy", 1, "vs prior month"),
    ("fed_funds", inflation, "fed_funds", 1, "vs prior month"),
    ("delinq", quarterly, "delinq", 1, "vs prior quarter"),
    ("gdp_growth", quarterly, "gdp_growth", 1, "vs prior quarter"),
]
latest = []
for metric, rows, col, back, cmp in latest_spec:
    d, v, p = last(rows, col, back)
    latest.append(dict(metric=metric, date=d, value=v, prior=p,
                       change=rnd(v - p, 3) if p is not None else None, compare=cmp))
write("latest", [dict(r) for r in latest], ["all of the above, latest observation of each"])

# Consumer prices for the charts website's "after inflation" view (index-site/data/cpi.json): CPIAUCSL by month since December 1999,
# the same series behind the blog's real house prices. A month the government never published is filled from its neighbors.
to = os.path.join(HERE, "..", "index-site", "data")
if os.path.isdir(to):
    S = load("CPIAUCSL")
    d, last_month, cpi = "1999-12-01", max(S), []
    while d <= last_month:
        a, b = d, d
        while a not in S: a = shift(a, -1)
        while b not in S: b = shift(b, 1)
        span = lambda p, q: (int(q[:4]) - int(p[:4])) * 12 + int(q[5:7]) - int(p[5:7])
        cpi.append(round(S[a] + (S[b] - S[a]) * (span(a, d) / (span(a, b) or 1)), 3))
        d = shift(d, 1)
    with open(os.path.join(to, "cpi.json"), "w") as f:
        json.dump({"from": "1999-12", "cpi": cpi}, f, separators=(",", ":"))
        f.write("\n")
    print("index-site cpi", len(cpi), last_month)
