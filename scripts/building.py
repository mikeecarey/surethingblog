"""Sure Thing, "What's getting built": Chicago permits that add or remove homes.

Usage: python3 building.py <outdir>     (writes <outdir>/building.json)

Source: City of Chicago building permits (updated daily). Four kinds count: new buildings, conversions and added
units, demolitions, and buildings combined into fewer homes. The number of homes is the city's own; until the city
fills it in, about a quarter after the permit, it is read from the permit's description (see permit_text.py).
"""
import csv, datetime as dt, io, json, math, os, re, subprocess, sys
from permit_text import READ, tidy

OUT = sys.argv[1]; START = "2024-01"          # the city's counts begin in January 2024
NEW, CONV, DOWN, FEWER = range(4)
names = json.load(open(os.path.join(OUT, "map/chicago/areas.json")))["ca_names"]

q = {"limit": "500000", "order": "issue_date,id",
     "select": "permit_,permit_status,permit_type,issue_date,residential_unit_change,latitude,longitude,street_number,street_direction,street_name,work_description,community_area",
     "where": f"issue_date>='{START}-01' and permit_type in({','.join(repr(k) for k in READ)}) and (residential_unit_change is null or residential_unit_change != 0)"}
args = ["curl", "-sS", "-m", "600", "--retry", "3", "--fail", "-G", "https://data.cityofchicago.org/resource/ydr8-5enu.csv"]
for k, v in q.items(): args += ["--data-urlencode", f"${k}={v}"]
raw = list(csv.DictReader(io.StringIO(subprocess.run(args, capture_output=True, check=True).stdout.decode("utf-8"))))
if len(raw) < 3000: raise SystemExit(f"the city's permit file returned only {len(raw)} rows")

def label(kind, u, text):
    t = tidy(text); s = re.search(r"\b(\d{1,3}|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN)(?: 1 2)? ?STOR(?:Y|IES)\b", t)
    s = s and {"TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5, "SIX": 6, "SEVEN": 7, "EIGHT": 8, "NINE": 9, "TEN": 10}.get(s[1], s[1])
    tall = f"{s}-story " if s else ""
    if kind == NEW:
        if u <= 2 and re.search(r"COACH HOUSE|\bA\.?D\.?U\b|(?:ADDITIONAL|ACCESSORY) DWELLING", t) and "GARAGE" in t: return "Coach house or garage apartment"
        if re.search(r"TOWN ?HO|ROW ?HO", t): return "Townhomes" if u > 1 else "Townhome"
        return f"New {tall}" + ("house" if u == 1 else "building")
    if kind == CONV:
        if not re.search(r"NO WORK TO", t):
            for w, say in (("OFFICE", "Offices"), ("SCHOOL", "School"), ("HOTEL|MOTEL|HOSTEL", "Hotel"), ("CHURCH|RELIGIOUS|CONVENT|RECTORY", "Church building"), ("WAREHOUSE|INDUSTRIAL|FACTORY|FOUNDRY", "Industrial building"), ("THEATRE|THEATER", "Theater"), ("STORAGE", "Storage building"), ("RETAIL|COMMERCIAL|STORE ?FRONT", "Commercial space")):
                if re.search(rf"(?:CONVER\w+|FROM|FORMER|EXISTING|REUSE)\b[^.]{{0,50}}\b(?:{w})", t) and re.search(r"CONVER|REUSE|CHANGE", t): return f"{say} to homes"
        if re.search(r"BASEMENT|GARDEN|\bA\.?D\.?U\b|ADDITIONAL DWELLING", t) and u <= 3: return "Apartment added to a building" if u == 1 else "Apartments added to a building"
        return "Existing building, more homes"
    if kind == DOWN: return ("Emergency demolition, " if "EMERGENCY" in t else "Demolition, ") + (tall or "") + "building"
    return "Made into a single-family house" if re.search(r"SINGLE FAM|\bS\.?F\.?[RH]\b", t) else "Existing building, fewer homes"

rows, seen = [], set()
newest = max(r["issue_date"][:10] for r in raw)
counted = max(r["issue_date"][:10] for r in raw if r["residential_unit_change"])
for r in raw:
    if re.search("REVOKED|CANCEL|SUSPEND", r["permit_status"] or "", re.I): continue
    est = not r["residential_unit_change"]
    u = READ[r["permit_type"]](r["work_description"]) or 0 if est else int(float(r["residential_unit_change"]))
    if not u: continue
    kind = DOWN if "WRECK" in r["permit_type"] and u < 0 else FEWER if u < 0 else NEW if "NEW" in r["permit_type"] else CONV
    where = " ".join(w for w in (r["street_number"], r["street_direction"], " ".join(w if w[0].isdigit() else w.capitalize() for w in r["street_name"].split())) if w)
    where = re.sub(r"\b(\d+)(St|Nd|Rd|Th)\b", lambda m: m[1] + m[2].lower(), re.sub(r"\d+(?:ST|ND|RD|TH)\b", lambda m: m[0].lower(), where)).replace("Dr Martin L King Jr Dr", "Dr. Martin Luther King Jr. Dr")
    # Large buildings can get a foundation permit and then a full one; count a building read from its description once
    if est and u >= 4 and (where, u) in seen: continue
    seen.add((where, u))
    ca = str(int(float(r["community_area"]))) if r["community_area"] else ""
    x = y = None
    if r["latitude"]:
        la, lo = float(r["latitude"]), float(r["longitude"]); R = 6371000.0      # same flat projection as geo/chi-*.json
        x, y = int(R * math.cos(math.radians(la)) * math.radians(lo + 87.7)), int(R * math.radians(la))
    rows.append((r["issue_date"][:10], kind, u, int(est), where, ca if ca in names else "", x, y, label(kind, u, r["work_description"]), r["permit_"]))

months = []; m = START
while m <= newest[:7]:
    months.append(m); a, b = int(m[:4]), int(m[5:]); m = f"{a + b // 12}-{b % 12 + 1:02d}"
by = {(m, k): 0 for m in months for k in range(4)}
for r in rows: by[r[0][:7], r[1]] += abs(r[2])
end = dt.date.fromisoformat(newest); day = lambda n: str(end - dt.timedelta(days=n))
span = lambda lo, hi: [sum(abs(r[2]) for r in rows if lo < r[0] <= hi and r[1] == k) for k in range(4)]
out = {"through": newest, "counted_through": counted, "since": day(364), "months": months, "monthly": [[by[m, k] for m in months] for k in range(4)],
       "year": span(day(365), newest), "year_before": span(day(730), day(365)), "areas": names,
       "rows": [list(r) for r in reversed(rows) if r[0] > day(365)]}
s = json.dumps(out, separators=(",", ":"), ensure_ascii=False); p = os.path.join(OUT, "building.json")
if not os.path.exists(p) or open(p, encoding="utf-8").read() != s: open(p, "w", encoding="utf-8").write(s)
print("building: through", newest, "| city's count through", counted, "| year", out["year"], "| year before", out["year_before"], "|", len(out["rows"]), "permits,", sum(r[3] for r in rows), "read from descriptions")
