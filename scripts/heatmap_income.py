"""Sure Thing heat map: income level of each Chicago census tract, by the definition bank regulators use.

Usage: python3 heatmap_income.py <outdir> <acsdt5y2020-b19113.dat>     (writes <outdir>/map/chicago/income.json)

A tract is low income when its median family income is under 50% of the metropolitan division's, and moderate income
from 50% to under 80% (FFIEC census data dictionary; 12 CFR 228.12). The FFIEC holds these figures for five years: files
for 2022 through 2026 use the 2016-2020 American Community Survey, table B19113, so this reads the same table:
  www2.census.gov/programs-surveys/acs/summary_file/2020/prototype/5YRData/acsdt5y2020-b19113.dat
Run by hand when the FFIEC moves to a newer survey (expected with its 2027 file, in summer 2027), and check the area code.
"""
import csv, json, os, sys
YEARS, AREA, NAME = "2016 to 2020", "314M600US1698016984", "Chicago-Naperville-Schaumburg"     # Cook, DuPage, Grundy, McHenry, Will

out = os.path.join(sys.argv[1], "map", "chicago")
inc = {r["GEO_ID"]: int(r["B19113_E001"]) for r in csv.DictReader(open(sys.argv[2]), delimiter="|") if r["GEO_ID"] == AREA or r["GEO_ID"].startswith("1400000US17031")}
ids = json.load(open(os.path.join(out, "tract.json")))["ids"]; base = inc[AREA]
pct = [inc["1400000US" + i] * 10000 // base / 100 if inc.get("1400000US" + i, 0) > 0 else None for i in ids]     # None: too few families to say. The FFIEC cuts to two decimals, it doesn't round

# Rows from the FFIEC's own published 2025 report for Cook County
known = {"010100": 85.40, "010201": 54.73, "020301": 77.23, "020302": 128.54, "020901": 46.68, "020902": 46.70, "030400": 81.27, "030603": 43.79, "030703": None, "670800": 30.23, "671500": 56.77, "681100": 20.24, "690300": 34.46}
for t, v in known.items():
    got = pct[ids.index("17031" + t)]
    if got != v: raise SystemExit(f"tract {t}: worked out {got}, FFIEC says {v}")
json.dump({"years": YEARS, "area": NAME, "median": base, "ids": ids, "pct": pct}, open(os.path.join(out, "income.json"), "w"), separators=(",", ":"))
n = lambda f: sum(1 for p in pct if p is not None and f(p))
print(len(ids), "tracts:", n(lambda p: p < 50), "low,", n(lambda p: 50 <= p < 80), "moderate,", n(lambda p: p >= 80), "middle or upper,", pct.count(None), "unknown; nearest to 80:", sorted((p for p in pct if p), key=lambda p: abs(p - 80))[:3])
