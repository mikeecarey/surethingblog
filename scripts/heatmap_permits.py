"""Sure Thing heat map, building permits: new homes permitted in the last 12 months, by state, metro and county.

Usage: python3 heatmap_permits.py <outdir>     (writes <outdir>/map/permits.json)
Source: Census Bureau Building Permits Survey, monthly. Last 12 months = this year to date + all of last year
- last year to the same month.
"""
import csv, datetime as dt, io, json, os, subprocess, sys
BASE = "https://www2.census.gov/econ/bps/"
OUT = os.path.join(sys.argv[1], "map", "permits.json")

def get(path):
    r = subprocess.run(["curl", "-sSL", "-m", "120", "--retry", "3", "--fail", BASE + path], capture_output=True, text=True, encoding="latin-1")
    if r.returncode == 22: return None    # not posted
    r.check_returncode()
    return r.stdout

def units(text, county):
    out = {}
    for r in csv.reader(io.StringIO(text)):
        if not r or not r[0].strip().isdigit(): continue
        key = r[1].strip() + (r[2].strip() if county else "")
        first = 6 if county else 5
        try: out[key] = sum(int(r[first + 1 + 3 * i]) for i in range(4))    # units in 1, 2, 3-4 and 5+ unit buildings
        except (IndexError, ValueError): pass
    return out

def rolling(kind, y, m):
    ask = lambda yy, mm: get(f"{kind}/{'co' if kind == 'County' else 'st'}{yy % 100:02d}{mm:02d}y.txt")
    parts = [ask(y, m)] + ([ask(y - 1, 12), ask(y - 1, m)] if m < 12 else [])
    if any(p is None for p in parts): return None
    u = [units(p, kind == "County") for p in parts]
    if m == 12: return u[0]
    return {k: u[0][k] + u[1].get(k, 0) - u[2].get(k, 0) for k in u[0] if k in u[1] or k not in u[2]}

d = dt.date.today()
for back in range(1, 7):
    y, m = divmod(d.year * 12 + d.month - 1 - back, 12); m += 1
    month = f"{y}-{m:02d}"
    if os.path.exists(OUT) and json.load(open(OUT))["month"] == month:
        print("permits: newest month is still", month); raise SystemExit(0)
    st, co = rolling("State", y, m), rolling("County", y, m)
    if st and co: break
else: raise SystemExit("No building permits file found")
if len(st) < 51 or len(co) < 2500: raise SystemExit(f"Permits file looks short: {len(st)} states, {len(co)} counties")
st = {k: v for k, v in st.items() if k < "57"}; co = {k: v for k, v in co.items() if k < "57"}
json.dump({"month": month, "state": st, "county": co}, open(OUT, "w"), separators=(",", ":"))
print("permits", month, len(st), "states", len(co), "counties", sum(st.values()), "homes")
