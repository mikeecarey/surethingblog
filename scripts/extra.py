"""Sure Thing extra datasets: risk_weekly, risk_monthly, fed_target (FRED) and hoods, hoods_latest (Realtor.com ZIP data).
Usage: python3 extra.py <outdir>   (needs network access to fred.stlouisfed.org and econdata.s3-us-west-2.amazonaws.com)"""
import csv, io, json, os, re, subprocess, sys, datetime as dt
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
CODE = open(os.path.abspath(__file__)).read()
BUILT = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")

def get(url):
    return subprocess.run(["curl", "-sS", "-m", "300", "--fail", url], capture_output=True, check=True).stdout.decode()

def fred(sid):
    s = {}
    r = csv.reader(io.StringIO(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}")))
    next(r)
    for row in r:
        if len(row) >= 2 and row[1] not in ("", "."):
            s[row[0]] = float(row[1])
    if not s:
        raise SystemExit(f"FRED series {sid} came back empty")
    return s

def write(name, rows, source):
    meta = [{"label": "extra.py", "value": CODE, "type": "code", "lang": "python"},
            {"label": "Source", "value": source}, {"label": "Built", "value": BUILT}]
    path = os.path.join(OUT, name + ".json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    # Keep the old file when nothing changed, so a run with no new data commits nothing
    if old.get("rows") == rows and [m for m in old["meta"] if m["label"] == "Source"] == [m for m in meta if m["label"] == "Source"]:
        print(name, "unchanged")
        return
    json.dump({"rows": rows, "meta": meta}, open(path, "w"), separators=(",", ":"))
    print(name, len(rows), rows[0]["date"] if rows else "-", rows[-1]["date"] if rows else "-")

WEEKLY = {"stlfsi": "STLFSI4", "nfci": "NFCI", "t10y2y": "T10Y2Y", "t10y3m": "T10Y3M", "vix": "VIXCLS", "breakeven5": "T5YIE", "breakeven10": "T10YIE",
          "hy_spread": "BAMLH0A0HYM2", "sp500": "SP500", "wei": "WEI", "t2": "DGS2", "fed_upper": "DFEDTARU", "fed_lower": "DFEDTARL"}
MONTHLY = {"sahm": "SAHMREALTIME", "rec_prob": "RECPROUSM156N", "cfnai": "CFNAI", "usrec": "USREC", "sentiment": "UMCSENT"}
ids = sorted(set(WEEKLY.values()) | set(MONTHLY.values()))
with ThreadPoolExecutor(6) as ex:
    S = dict(zip(ids, ex.map(fred, ids)))

def friday(d):
    x = dt.date.fromisoformat(d)
    return (x + dt.timedelta(days=(4 - x.weekday()) % 7)).isoformat()

W = {}
for col, sid in WEEKLY.items():
    for d in sorted(S[sid]):
        if d >= "2000-01-01":
            W.setdefault(friday(d), {"date": friday(d)})[col] = S[sid][d]
write("risk_weekly", [W[k] for k in sorted(W)], "FRED, series: " + ", ".join(WEEKLY.values()) + " (each week keyed to its Friday; last observation in the week)")
M = {}
for col, sid in MONTHLY.items():
    for d in sorted(S[sid]):
        if d >= "1960-01-01":
            M.setdefault(d, {"date": d})[col] = S[sid][d]
write("risk_monthly", [M[k] for k in sorted(M)], "FRED, series: " + ", ".join(MONTHLY.values()))

# Fed funds target range: one row per change (the day it took effect), newest first
lo, up = S["DFEDTARL"], S["DFEDTARU"]
changes, prev = [], None
for d in sorted(set(lo) & set(up)):
    cur = (lo[d], up[d])
    if cur != prev:
        changes.append({"date": d, "lower": lo[d], "upper": up[d]})
        prev = cur
write("fed_target", changes[::-1], "FRED, series: DFEDTARL, DFEDTARU (federal funds target range, changes only, newest first)")

# Neighborhoods: Realtor.com ZIP-level inventory (large file, streamed and filtered)
HOODS = [("Old Town & Near North", "60610"), ("Bucktown", "60647"), ("Humboldt Park", "60651"), ("Avondale", "60618"),
         ("Irving Park", "60641"), ("Uptown", "60640"), ("Edgewater", "60660"), ("Rogers Park", "60626"),
         ("Lincoln Square", "60625"), ("Budlong Woods & Peterson Park", "60659")]
NAME = {z: h for h, z in HOODS}
order = {h: i for i, (h, _) in enumerate(HOODS)}
def num(x, scale=1, nd=2):
    try: return round(float(x) * scale, nd)
    except (TypeError, ValueError): return None
URL = "https://econdata.s3-us-west-2.amazonaws.com/Reports/Core/RDC_Inventory_Core_Metrics_Zip_History.csv"
# The file is about 850 MB and changes once a month: skip it unless it is newer than our copy
head = subprocess.run(["curl", "-sSI", "-m", "60", "--fail", URL], capture_output=True, check=True, text=True).stdout
modified = parsedate_to_datetime(re.findall(r"(?im)^last-modified: *(.+?)\s*$", head)[-1]).strftime("%Y-%m-%dT%H:%MZ")
have = os.path.join(OUT, "hoods.json")
if os.path.exists(have) and "--hoods" not in sys.argv:
    built = next(m["value"] for m in json.load(open(have))["meta"] if m["label"] == "Built")
    if built > modified:
        print("hoods: Realtor.com file unchanged since", modified)
        raise SystemExit(0)
p = subprocess.Popen(["curl", "-sS", "--fail", URL], stdout=subprocess.PIPE, text=True)
rows = []
for r in csv.DictReader(p.stdout):
    z = r["postal_code"]
    if z not in NAME: continue
    m = r["month_date_yyyymm"]
    rows.append(dict(date=f"{m[:4]}-{m[4:]}-01", hood=NAME[z], zip=z,
        list_price=num(r["median_listing_price"], nd=0), list_price_yoy=num(r["median_listing_price_yy"], 100, 1),
        ppsf=num(r["median_listing_price_per_square_foot"], nd=0), active=num(r["active_listing_count"], nd=0),
        active_yoy=num(r["active_listing_count_yy"], 100, 1), new_listings=num(r["new_listing_count"], nd=0),
        dom=num(r["median_days_on_market"], nd=0), dom_yoy=num(r["median_days_on_market_yy"], 100, 1),
        reduced_share=num(r["price_reduced_share"], 100, 1), pending_ratio=num(r["pending_ratio"], nd=2)))
if p.wait() != 0 or not rows:
    raise SystemExit("Realtor.com ZIP download failed")
rows.sort(key=lambda r: (r["date"], order[r["hood"]]))
src = "Realtor.com Residential Data, ZIP-level inventory core metrics; each neighborhood is the ZIP code that covers most of it"
write("hoods", rows, src)
last = max(r["date"] for r in rows)
write("hoods_latest", [r for r in rows if r["date"] == last], src)
