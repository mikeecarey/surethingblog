"""Sure Thing, "What's getting built": Chicago permits that add or remove homes.

Usage: python3 building.py <outdir>     (writes <outdir>/building.json and <outdir>/builders.json)

Source: City of Chicago building permits (updated daily). Four kinds count: new buildings, conversions and added
units, demolitions, and buildings combined into fewer homes. The number of homes is the city's own; until the city
fills it in, about a quarter after the permit, it is read from the permit's description (see permit_text.py).

The Builders: owners, general contractors and architects named on two or more of these permits since January 2024, with
the permits still open. Names are matched only when they are the same apart from punctuation and the legal ending
(permit_people.py). Private people listed as owners are never named.
"""
import csv, datetime as dt, io, json, math, os, re, subprocess, sys
from permit_text import READ, tidy
from permit_people import COMPANY, company, key, misspelled, name

OUT = sys.argv[1]; START = "2024-01"          # the city's counts begin in January 2024
NEW, CONV, DOWN, FEWER = range(4)
names = json.load(open(os.path.join(OUT, "map/chicago/areas.json")))["ca_names"]

q = {"limit": "500000", "order": "issue_date,id",
     "select": "permit_,permit_status,permit_type,issue_date,residential_unit_change,latitude,longitude,street_number,street_direction,street_name,work_description,community_area,permit_milestone," + ",".join(f"contact_{i}_{k}" for i in range(1, 16) for k in ("type", "name")),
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

rows, seen, filed = [], set(), []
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
    if u > 0: filed.append((rows[-1], r))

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
def write(f, obj):
    s = json.dumps(obj, separators=(",", ":"), ensure_ascii=False); p = os.path.join(OUT, f)
    if not os.path.exists(p) or open(p, encoding="utf-8").read() != s: open(p, "w", encoding="utf-8").write(s)
write("building.json", out)
print("building: through", newest, "| city's count through", counted, "| year", out["year"], "| year before", out["year_before"], "|", len(out["rows"]), "permits,", sum(r[3] for r in rows), "read from descriptions")

# The Builders
OWNER, BUILDER = 1, 2
TRADE = re.compile(r"MECHANICAL|HEATING|COOLING|HVAC|THERMO|ROOF|ELECTRIC|PLUMB|MASONRY|EXCAVAT|SEWER|DEMOLITION", re.I)
def named(r):
    """{key: (name as filed, role)} for companies, then for architects."""
    firms, archs = {}, {}
    for i in range(1, 16):
        t, n = r[f"contact_{i}_type"] or "", re.sub(r"\s+", " ", r[f"contact_{i}_name"] or "").strip()
        if not n: continue
        if "ARCHITECT" in t and not t.startswith("OWNER"): archs[re.sub(r"[^A-Z]", "", n.upper())] = (n, 0)
        role = (OWNER if t.startswith("OWNER") else 0) | (BUILDER if "GENERAL CONTRACTOR" in t else 0)
        if role and re.search(r"\b(TRUST|TR)\b", n, re.I) and not re.match(r"\d|.*\bLAND TRUST", n, re.I): continue      # a household's trust
        # Owners are named only when they are companies. Contractors hold a city license, so they always are
        if role and re.search("[A-Z]{2}", key(n)) and (COMPANY.search(n) or t == "CONTRACTOR-GENERAL CONTRACTOR"):
            firms[key(n)] = (company(n), role | firms.get(key(n), ("", 0))[1])
    # Some permits list a heating or excavating company as a second general contractor: keep only the main one
    gcs = [k for k, (n, role) in firms.items() if role & BUILDER]; trades = [k for k in gcs if TRADE.search(firms[k][0])]
    if len(trades) < len(gcs):
        for k in trades:
            if firms[k][1] == BUILDER: del firms[k]
    return firms, archs

permits, groups = [], ({}, {})
for row, r in reversed(filed):
    stage = f"{r['permit_milestone']} {r['permit_status']}".upper()
    if "EXPIRED" in stage or "STOP WORK" in stage: continue
    done = "OCCUPANCY ISSUED" in stage or re.search(r"(?<!IN)\bCOMPLETE\b", stage) is not None
    firms, archs = named(r); i = len(permits)
    who = lambda d, role: [n for n, (_, k) in d.items() if not role or k & role]
    permits.append([row[0], row[8], row[2], row[3], row[4], row[5], row[9], who(firms, OWNER), who(firms, BUILDER), who(archs, 0)])
    for g, found in zip(groups, (firms, archs)):
        for k, (n, role) in found.items():
            e = g.setdefault(k, {"names": {}, "role": 0, "open": [], "done": [0, 0]}); e["names"][n] = e["names"].get(n, 0) + 1; e["role"] |= role
            if done: e["done"][0] += 1; e["done"][1] += row[2]
            else: e["open"].append(i)
shown = [{k: name(max(e["names"], key=lambda n: (not misspelled(n), e["names"][n]))) for k, e in g.items()} for g in groups]      # the usual spelling
for p in permits: p[7:] = [[shown[j][k] for k in p[i]] for i, j in ((7, 0), (8, 0), (9, 1))]
lists, used = [], {}
for g, label_of in zip(groups, shown):
    lists.append([[label_of[k], e["role"], e["open"], *e["done"]] for k, e in g.items() if e["open"] and len(e["open"]) + e["done"][0] >= 2])
for i in sorted({i for l in lists for e in l for i in e[2]}): used[i] = len(used)
for l in lists:
    for e in l: e[2] = [used[i] for i in e[2]]
    l.sort(key=lambda e: (-len(e[2]), e[0]))
write("builders.json", {"since": START, "through": newest, "permits": [permits[i] for i in used], "firms": lists[0], "architects": lists[1]})
print("builders:", len(lists[0]), "companies and", len(lists[1]), "architects on two or more permits;", len(used), "open permits")
