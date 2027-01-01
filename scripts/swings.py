"""Sure Thing "After the swings" page: how affordable homes were each month since 1975, and what prices did next.

Usage: python3 swings.py <outdir>     (writes <outdir>/swings.json; standard library only; run after heatmap_market.py)

payment share = mortgage payment on a typical home (20% down, 30 years, that month's average Freddie Mac rate) x 12
                / median household income
The page sorts months into thirds by that share and works out the price changes, so this file only holds the monthly series.

Home prices: Case-Shiller (US, Chicago) from 1987. Before that, the FHFA all-transactions index (quarterly, spread over
the months between), joined at January 1987. The index is set so its newest month equals Zillow's typical home value.
Income: Census median household income, yearly, placed at midyear. Before 1984 it isn't published for households, so it
moves with median family income. Chicago uses Illinois, which goes back further than any Chicago figure: Illinois' ratio
to the US, averaged over three years because the state survey is small, times the metro area's income relative to the
state (the map's Census figures). Before 1984 the ratio moves with income per person in Illinois relative to the US.
Check on that stretch: it puts 1979 about 6% under the 1980 Census figure for Illinois, and the US about 1% under.
After the newest Census year, income moves with US personal income per person.
Inflation: CPI, all items, US, for both places.
"""
import csv, io, json, os, subprocess, sys
OUT = os.path.join(sys.argv[1], "swings.json"); MAP = os.path.join(sys.argv[1], "map")
CHI = "16980"

def fred(sid):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    txt = subprocess.run(["curl", "-sS", "-m", "120", "--retry", "3", "--fail", url], capture_output=True, check=True).stdout.decode()
    s = {r[0]: float(r[1]) for r in list(csv.reader(io.StringIO(txt)))[1:] if len(r) > 1 and r[1] not in ("", ".")}
    if not s: raise SystemExit(f"FRED series {sid} came back empty")
    return s

mon = lambda d: int(d[:4]) * 12 + int(d[5:7]) - 1          # months counted from year 0
iso = lambda m: f"{m // 12}-{m % 12 + 1:02d}"
def fill(points):
    """Steady growth between known months; nothing past the last one."""
    k = sorted(points); out = {k[-1]: points[k[-1]]}
    for a, b in zip(k, k[1:]):
        for m in range(a, b): out[m] = points[a] * (points[b] / points[a]) ** ((m - a) / (b - a))
    return out
yearly = lambda s: {int(d[:4]): v for d, v in s.items()}
load = lambda p: json.load(open(os.path.join(MAP, p)))
def pick(t, col, i): return t[col][t["ids"].index(i)]

weeks = fred("MORTGAGE30US"); rate = {}
for d, v in weeks.items(): rate.setdefault(mon(d), []).append(v)
rate = {m: sum(v) / len(v) for m, v in rate.items()}
newest = max(weeks)
cpi = fill({mon(d): v for d, v in fred("CPIAUCSL").items()})

# ---------- income
house, family, ill, ill_pc = (yearly(fred(s)) for s in ("MEHOINUSA646N", "MEFAINUSA646N", "MEHOINUSILA646N", "ILPCPI"))
pc = {mon(d) + 1: v for d, v in fred("A792RC0Q052SBEA").items()}      # middle month of each quarter
pc_year = {}
for m, v in pc.items(): pc_year.setdefault(m // 12, []).append(v)
pc_year = {y: sum(v) / len(v) for y, v in pc_year.items()}
last = max(pc); grow = (pc[last] / pc[last - 12]) ** (1 / 12)
pc = fill(pc)
for m in range(last + 1, last + 13): pc[m] = pc[m - 1] * grow
first = min(house)
us = dict(house)
for y in range(1973, first): us[y] = house[first] * family[y] / family[first]
ratio = {y: ill[y] / house[y] for y in ill if y in house}
smooth = {y: sum(ratio[t] for t in (y - 1, y, y + 1) if t in ratio) / sum(t in ratio for t in (y - 1, y, y + 1)) for y in ratio}
rel = lambda y: ill_pc[y] / pc_year[y]
for y in range(1973, first): smooth[y] = smooth[first] * rel(y) / rel(first)
metro = pick(load("afford/metro.json"), "inc", CHI) / pick(load("afford/state.json"), "inc", "17")
chi = {y: us[y] * smooth[y] * metro for y in us if y in smooth}

def monthly(inc):
    s = fill({y * 12 + 6: v for y, v in inc.items()}); e = max(s)
    for m in range(e + 1, max(pc) + 1): s[m] = s[e] * pc[m] / pc[e]
    return s

# ---------- prices and the payment
def payment(price, r):
    r /= 1200; return .8 * price * r / (1 - (1 + r) ** -360)
def place(name, cs, fhfa, inc, value):
    p = {mon(d): v for d, v in fred(cs).items()}; old = fill({mon(d) + 1: v for d, v in fred(fhfa).items()}); j = min(p)
    p.update({m: v * p[j] / old[j] for m, v in old.items() if m < j})
    end = min(max(p), max(cpi)); ms = range(min(p), end + 1)
    if any(m not in p for m in ms): raise SystemExit(f"{name}: a month of prices is missing")
    price = {m: p[m] * value / p[end] for m in ms}; inc = monthly(inc)
    share = lambda m, r: round(payment(price[m], r) * 1200 / inc[m], 2)
    return {"name": name, "start": iso(min(ms)), "end": iso(end), "value": round(value), "income": round(inc[end]),
            "share": [share(m, rate[m]) for m in ms], "price": [round(price[m]) for m in ms],
            "real": [round(price[m] * cpi[end] / cpi[m]) for m in ms], "share_now": share(end, weeks[newest])}

out = {"rate_now": weeks[newest], "rate_date": newest, "income_year": max(house),
       "us": place("US", "CSUSHPISA", "USSTHPI", us, load("us.json")["hv"][0]),
       "chi": place("Chicago area", "CHXRSA", "ATNHPIUS16984Q", chi, pick(load("metro.json"), "hv", CHI))}
if os.path.exists(OUT):
    old = json.load(open(OUT))
    if old["us"]["end"] > out["us"]["end"] or old["chi"]["end"] > out["chi"]["end"]: raise SystemExit("FRED returned older prices than we have")
    if old == out: print("swings unchanged"); sys.exit()
json.dump(out, open(OUT, "w"), separators=(",", ":"))
for k in ("us", "chi"): print(k, out[k]["start"], out[k]["end"], out[k]["value"], out[k]["income"], out[k]["share"][-1], out[k]["share_now"])
