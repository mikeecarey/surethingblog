"""Data for site/squeezed-twice.html, the scrolling story about Chicago affordability since 2000.

Run by hand:  python3 scripts/story.py site/data          (standard library only)
Writes <outdir>/story.json and prints the figures the story's text quotes. The story is a dated piece, so this is NOT part
of the daily refresh: after running it again, check every number in the page's text against what it prints.

The math matches the Affordability measure in site/assets/map.js (factors(), cost() and pastOf()): a typical home bought at
that month's 12-month median sale price with 20% down and that month's average 30-year rate, plus property tax, insurance
and HOA fees, against median household income. If that changes, change this too.
"""
import json, os, sys
from statistics import median
OUT = sys.argv[1]
load = lambda p: json.load(open(os.path.join(OUT, p)))
mi = lambda m: int(m[:4]) * 12 + int(m[5:7]) - 1
im = lambda n: f"{n // 12}-{n % 12 + 1:02d}"
f, sales, own, county, ca = (load("map/" + p + ".json") for p in ("past/factors", "past/chi-ca", "afford/ca", "afford/county", "chicago/ca"))
cities = load("map/afford/zip.json")["cities"]; prem = load("insurance.json")["rows"]

def along(xs, ys, x):
    if x <= xs[0]: return ys[0]
    if x >= xs[-1]: return ys[-1]
    i = next(i for i in range(1, len(xs)) if xs[i] >= x)
    return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1])

weeks = {}
for r in load("rates.json")["rows"]:
    if r.get("mtg30") is not None: weeks.setdefault(r["date"][:7], []).append(r["mtg30"])
rate = lambda ym: sum(weeks[im(ym)]) / len(weeks[im(ym)])
px = {r["date"][:7]: r["index"] for r in prem}; total = sum(px[im((f["base"] - 1) * 12 + 6 + i)] for i in range(12))
P = lambda ym: px.get(im(ym), prem[-1]["index"]) * 12 / total
K = f["ins"]["years"]; k0, k1 = K[0] * 12 + 6, K[-1] * 12 + 6
t = lambda ym: ym / 12 - .5
inc = lambda v, ym: along(f["years"] + [f["base"]], v + [100], t(ym)) / 100
step = lambda v, ym: along(f["anchors"] + [f["now"]], v + [100], t(ym)) / 100
cpi = lambda ym: along(f["cpi"]["years"], f["cpi"]["index"], t(ym)) / 100
def ins(ym):
    v = f["ins"].get("17") or f["ins"]["us"]
    return P(ym) if ym >= k1 else P(k1) * along(K, v, t(ym)) / 100 if ym >= k0 else P(k1) * v[0] / 100 * P(ym) / P(k0)

C = county["ids"].index("17031"); first = mi(sales["from"]); N = len(sales["price"][0]); last = first + N - 1; CHI = "1714000"
city = lambda ym: cities[CHI][1] * inc(f["county"]["inc"][C], ym) * step(f["cities"][CHI], ym)

def place(k, ym, at=None, price=None):
    """One neighborhood's costs in a month; at and price hold the mortgage rate or the home price at another month's."""
    p, y = sales["price"][k][ym - first], ym // 12; pay = sales["condo"][k][sales["years"].index(y)]
    if price is not None: p = sales["price"][k][price - first]
    if p is None or pay is None: return None
    p *= 1000; i = rate(at or ym) / 1200
    cost = p * .8 * i / (1 - (1 + i) ** -360) + p * county["tax"][C] * step(f["county"]["tax"][C], ym) / 1200 + county["ins"][C] * ins(ym) / 12 + pay * own["fee"][k] * cpi(ym) / 100
    income = own["inc"][k] * inc(f["county"]["inc"][C], ym) * step(f["ca"]["rel"][k], ym)
    return {"price": p, "cost": cost, "inc": income, "share": cost * 1200 / income}

R = range(len(own["ids"])); months = range(first, last + 1); LOW, LOGAN = mi("2020-12"), ca["names"].index("Logan Square")
share = [[(x := place(k, m)) and round(x["share"], 2) for m in months] for k in R]
def typical(ym, key="share", **kw): return median(x[key] for k in R if (x := place(k, ym, **kw)))

# Outlines: each neighborhood's largest ring, as x,y pairs in units of 10 meters, y pointing down
g = load("map/geo/chi-ca.json"); (sx, sy), (tx, ty) = g["transform"]["scale"], g["transform"]["translate"]; arcs = []
for a in g["arcs"]:
    x = y = 0; pts = []
    for dx, dy in a: x += dx; y += dy; pts.append((round((x * sx + tx) / 10), round(-(y * sy + ty) / 10)))
    arcs.append(pts)
def ring(ids):
    out = []
    for i in ids: out += (arcs[i] if i >= 0 else arcs[~i][::-1])[1 if out else 0:]
    return out[:-1]
area = lambda r: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])))
shape = {}
for o in g["objects"]["ca"]["geometries"]:
    shape[o["id"]] = max((ring(p[0]) for p in ([o["arcs"]] if o["type"] == "Polygon" else o["arcs"])), key=area)
x0 = min(p[0] for r in shape.values() for p in r); y0 = min(p[1] for r in shape.values() for p in r)

out = {"from": im(first), "to": im(last), "names": ca["names"], "sold": ca["sold"], "share": share,
       "typical": [round(typical(m), 2) for m in months], "rate": [round(rate(m), 2) for m in months],
       "what_from": im(LOW), "same_rate": [round(typical(m, at=LOW), 2) for m in range(LOW, last + 1)], "same_price": [round(typical(m, price=LOW), 2) for m in range(LOW, last + 1)],
       "logan": LOGAN, "logan_city": [round(place(LOGAN, m)["cost"] * 1200 / city(m), 2) for m in months],
       "shapes": [[v - o for p in shape[i] for v, o in zip(p, (x0, y0))] for i in own["ids"]]}
json.dump(out, open(os.path.join(OUT, "story.json"), "w"), separators=(",", ":"))

top = max(months, key=typical); bottom = min(months, key=typical)
print("Peak", im(top), " low", im(bottom), " latest", im(last))
for m in (first, top, bottom, LOW, mi("2021-12"), mi("2022-12"), last):
    v = [s[m - first] for s in share if s[m - first] is not None]; L = place(LOGAN, m)
    print(f"{im(m)}: typical {typical(m):.1f}%, price {typical(m, 'price'):,.0f}, income {typical(m, 'inc'):,.0f}, rate {rate(m):.2f}, over 30%: {sum(x > 30 for x in v)} of {len(v)} | Logan Square {L['share']:.1f}%, of city income {L['cost'] * 1200 / city(m):.1f}%, price {L['price']:,.0f}, cost {L['cost']:,.0f}, incomes {L['inc']:,.0f} and {city(m):,.0f}")
print(f"Latest at {im(LOW)}'s rate: {typical(last, at=LOW):.1f}%; at its prices: {typical(last, price=LOW):.1f}%")
a, b = top - first, N - 1; print("Above their", im(top), "share now:", [(ca["names"][k], share[k][a], share[k][b], ca["sold"][k]) for k in R if share[k][a] and share[k][b] > share[k][a]])
OAK = ca["names"].index("Oakland"); o = place(OAK, last); print(f"Oakland: price {o['price']:,.0f}, {o['cost'] * 1200 / city(last):.1f}% of city income, {ca['sold'][OAK]} sales. (Households that rent, quoted in the text: Census table B25118 by tract, not in this repo.)")
print("Lowest since January 2023:", round(min(typical(m) for m in range(mi("2023-01"), last + 1)), 1))
print("Range now:", sorted((share[k][b], ca["names"][k], ca["sold"][k]) for k in R)[:4], sorted((share[k][b], ca["names"][k], ca["sold"][k]) for k in R)[-4:])
