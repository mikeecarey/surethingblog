"""Sure Thing heat map: income level of every US census tract, by the definition bank regulators use.

Usage: python3 heatmap_income.py <outdir> <downloads dir>     (writes <outdir>/map/income/*.json; needs pandas, openpyxl, xlrd)

A tract is low income when its median family income is under 50% of its area's, and moderate income from 50% to under
80%. The area is the metropolitan division, or the metro area where there are no divisions, or all of the state's
counties outside metro areas. This follows the FFIEC's published method (ffiec.gov/data/census/data-dictionary):
  tract and area medians come from Census table B19113; where the 2023 metro boundaries differ from the survey's, a
  single county's own median is used, or several counties' incomes (B19101) are added up and the median interpolated.
The FFIEC holds these figures for five years: files for 2022 through 2026 use the 2016-2020 survey. Run by hand when it
moves to a newer one (expected with its 2027 file, in summer 2027), and replace KNOWN with rows from the new reports.
  www2.census.gov/programs-surveys/acs/summary_file/2020/prototype/5YRData/acsdt5y2020-{b19113,b19101}.dat
  www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/{2020/delineation-files/list1_2020.xls,2023/delineation-files/list1_2023.xlsx}
"""
import glob, json, os, sys
import numpy as np, pandas as pd
MAP, SRC = os.path.join(sys.argv[1], "map"), sys.argv[2]; OUT = os.path.join(MAP, "income"); os.makedirs(OUT, exist_ok=True)
YEARS = "2016 to 2020"
# Rows from FFIEC census reports that banks have published (2025 and 2026 reports): tract, % of area median
KNOWN = """17031010100 85.40 17031010201 54.73 17031020301 77.23 17031020901 46.68 17031670800 30.23 17031681100 20.24 17031030703 -
31109000100 69.94 31109000202 48.24 31109000500 - 46033965100 108.37 46093020401 80.67 46007941000 62.60 31013951100 88.27 31067965000 79.53
31047968400 69.96 31157953300 67.59 46081966102 77.81 46121940100 25.80 13067030104 87.16 13067030109 78.95 13067030112 65.06
13085970103 80.86 13085970205 78.92 13089020100 288.02 13089020600 95.86 13117130105 79.54 13121000100 246.81 13121000601 125.72
13051000601 48.37 13051002100 72.21 45013000100 65.30 45013000200 78.42 45013000400 - 29510101100 71.06 29510101500 29.29 29510102100 84.93
06029000102 81.32 06009000121 124.56 06109001200 110.16 06007000102 104.46 06025010102 76.82 06019000200 72.69 06031000100 151.32 06037101110 102.49""".split()

def table(t):
    d = pd.read_csv(f"{SRC}/acsdt5y2020-{t}.dat", sep="|", dtype={"GEO_ID": str}).set_index("GEO_ID")
    d = d[[c for c in d.columns if "_E" in c]].apply(pd.to_numeric, errors="coerce"); return d.where(d >= 0)
med = table("b19113").B19113_E001; fam = table("b19101").iloc[:, 1:]
EDGE = np.array([0, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 100, 125, 150, 200]) * 1000.0

def pareto(rows):
    n = fam.reindex(rows).sum().values; above = n[::-1].cumsum()[::-1] / n.sum(); k = np.flatnonzero(above >= .5)[-1]; a, b = EDGE[k], EDGE[k + 1]
    return a * (b / a) ** (np.log(above[k] / .5) / np.log(above[k] / above[k + 1]))

def areas(path):
    """Each metro county's area (division if there is one), and each area's counties."""
    d = pd.read_excel(path, skiprows=2, dtype=str); d = d[d["Metropolitan/Micropolitan Statistical Area"].eq("Metropolitan Statistical Area")]
    c = d["FIPS State Code"].str.zfill(2) + d["FIPS County Code"].str.zfill(3); div = [x for x in d.columns if x.startswith("Metropolitan Division C")][0]
    a = d["CBSA Code"] + d[div].fillna("").radd("/").replace("/", ""); a.index = c; return a
old, new = areas(f"{SRC}/list1_2020.xls"), areas(f"{SRC}/list1_2023.xlsx")
sets = lambda a: {k: frozenset(v.index) for k, v in a.groupby(a)}
was = {v: k for k, v in sets(old).items()}

T = pd.concat([pd.DataFrame({"id": json.load(open(f))["ids"]}) for f in sorted(glob.glob(f"{MAP}/census/tract/*.json"))]).id
ct = {i[9 + 5:]: i for i in med.index if i.startswith("1400000US09")}      # Connecticut's tracts were renumbered when planning regions replaced counties
src = {i: ct.get(i[5:]) if i[:2] == "09" else "1400000US" + i for i in T}
county = T.str[:5]; allc = sorted(set(county)); geo = lambda c: "0500000US" + c
def median_of(counties, same):
    if same is not None and same in med.index and med[same] > 0: return float(med[same]), "as surveyed"
    if any(c[:2] == "09" for c in counties): return pareto([src[i] for i in T[county.isin(counties)] if src[i]]), "interpolated"
    if len(counties) == 1: return float(med[geo(counties[0])]), "one county"
    return pareto([geo(c) for c in counties]), "interpolated"
base, how = {}, {}
for a, cs in sets(new).items():
    w = was.get(cs); g = None if w is None else f"314M600US{w.replace('/', '')}" if "/" in w else f"310M600US{w}"
    m, how[a] = median_of(sorted(cs), g)
    base.update({c: m for c in cs})
for st in sorted({c[:2] for c in allc}):
    out = [c for c in allc if c[:2] == st and c not in new.index]; before = [i[9:] for i in med.index if i.startswith("0500000US" + st) and i[9:] not in old.index]
    if out: m, how["rural " + st] = median_of(out, f"04000H0US{st}" if sorted(before) == out else None); base.update({c: m for c in out})
print("areas:", pd.Series(how).value_counts().to_dict())

inc = pd.Series([med.get(src[i], np.nan) if src[i] else np.nan for i in T], T.values); b = pd.Series([base.get(c, np.nan) for c in county], T.values)
pct = np.floor(inc.where(inc > 0) * 10000 / b.round()) / 100       # the FFIEC cuts to two decimals, it doesn't round
bad = 0
for t, v in zip(KNOWN[::2], KNOWN[1::2]):
    got = pct.get(t); ok = pd.isna(got) if v == "-" else abs(got - float(v)) < .006
    if not ok: bad += 1; print(f"  tract {t}: worked out {got}, FFIEC says {v}; area median {b.get(t)}", how.get(new.get(t[:5]), how.get("rural " + t[:2])))
print(len(KNOWN) // 2, "published rows checked,", bad, "differ")
lmi = pct < 80; n = {"n": int(lmi.sum()), "low": int((pct < 50).sum()), "of": len(pct), "unknown": int(pct.isna().sum())}
write = lambda p, o: json.dump({"years": YEARS, **o}, open(f"{OUT}/{p}.json", "w"), separators=(",", ":"))
for st, g in pct.groupby(pct.index.str[:2]): write(st, {"ids": g.index.tolist(), "pct": [None if pd.isna(v) else round(v, 2) for v in g]})
c = lmi.groupby(pct.index.str[:5]).agg(["sum", "size"]); write("us", {**n, "county": {i: [int(r["sum"]), int(r["size"])] for i, r in c.iterrows()}}); print(n)
near = pct[(pct > 79.5) & (pct < 80.5)]; print(len(near), "tracts within half a point of 80%; of them in interpolated areas:", sum(how.get(new.get(i[:5]), how.get("rural " + i[:2])) == "interpolated" for i in near.index))
