"""Sure Thing neighborhood reports: writes one page per Chicago neighborhood, the page that lists them, and sitemap.xml.

Usage: python3 neighborhood_pages.py <sitedir>     (no downloads; run after heatmap_chicago.py and neighborhoods.py)

Everything here comes from files the other scripts wrote in <sitedir>/data. The words are chosen by the numbers, so a page
never says more than its data does. The 77 community areas carry the same score as the map. The smaller neighborhoods
aren't on the map, so theirs is worked out the same way and placed on the community areas' scale.

Keep these pages to housing facts. They are published by a real estate broker, so nothing about who lives in a place,
schools, crime or who it would suit (fair housing rules).
"""
import html, json, math, os, re, shutil, sys
import datetime as dt
from bisect import bisect_right

SITE = sys.argv[1]; DATA = os.path.join(SITE, "data"); OUT = os.path.join(SITE, "neighborhoods"); URL = "https://surethingblog.com/"
load = lambda p: json.load(open(os.path.join(DATA, p), encoding="utf-8"))
esc = html.escape
CA, BG, H, META, AREAS, ZIP, PERMITS = (load("map/" + p) for p in ("chicago/ca.json", "chicago/bg.json", "chicago/hoods.json", "chicago/meta.json", "chicago/areas.json", "zip.json", "chicago/permits.json"))
RATE = next(r for r in load("latest.json")["rows"] if r["metric"] == "mtg30")
OUTLINE = load("map/geo/chi-nb.json")

# Names people use for a community area, where the official one is less familiar: page name, official name
KNOWN = {"30": ("Little Village", "South Lawndale"), "31": ("Pilsen", "Lower West Side"), "61": ("Back of the Yards", "New City"), "6": ("Lakeview", "Lake View")}
SUBS = {"andersonville": "Andersonville", "northalsted": "Northalsted (Boystown)", "bucktown": "Bucktown", "chinatown": "Chinatown", "east-village": "East Village", "galewood": "Galewood", "gold-coast": "Gold Coast",
        "little-italy": "Little Italy & University Village", "old-town": "Old Town", "printers-row": "Printers Row", "river-north": "River North", "sheffield-depaul": "Sheffield & DePaul", "streeterville": "Streeterville",
        "ukrainian-village": "Ukrainian Village", "west-loop": "West Loop", "wicker-park": "Wicker Park", "wrigleyville": "Wrigleyville"}
# Smaller areas inside a community area that have no page of their own; used for search and "also covers"
ALSO = {"2": "West Rogers Park", "3": "Buena Park, Sheridan Park, Margate Park", "4": "Ravenswood, Budlong Woods, Bowmanville", "5": "Roscoe Village, St. Ben's", "6": "Lakeview East", "7": "Park West, Ranch Triangle",
        "8": "Goose Island", "12": "Sauganash, Edgebrook", "13": "Hollywood Park, Peterson Park", "14": "Ravenswood Manor", "15": "Six Corners", "16": "Old Irving Park, Independence Park, The Villa", "17": "Schorsch Village",
        "22": "Palmer Square", "24": "Noble Square, River West", "28": "Fulton Market, Tri-Taylor, Greektown", "32": "New Eastside", "33": "South Loop, Prairie District", "35": "Bronzeville", "38": "Bronzeville",
        "43": "Jackson Park Highlands", "48": "Pill Hill", "51": "Jeffery Manor", "66": "Marquette Park", "69": "Park Manor", "77": "Edgewater Glen, Edgewater Beach"}
THE = {"Loop", "Near North Side", "Near South Side", "Near West Side", "East Side", "Gold Coast", "West Loop"}
KINDS = {"condo": ("condo", "Condos"), "flats": ("two- to six-flat", "Two- to six-flats"), "house": ("house", "Houses and townhouses")}

SHORT = {"condo": "Condo", "flats": "Flats", "house": "House"}

# ---------- formats
num = lambda v: f"{round(v):,}"
usd = lambda v: "–" if v is None else f"${v / 1e6:.2f}M" if v >= 999500 else f"${round(v, -3) / 1e3:.0f}K" if v >= 1e4 else f"${v:,.0f}"
full = lambda v: f"${round(v / 100) * 100 if v < 1e6 else round(v, -3):,.0f}"
pct = lambda v: "–" if v is None else f"{v:.1f}%"
sg = lambda v, nd=1: "–" if v is None else ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.{nd}f}%"
month = lambda m: dt.date(int(m[:4]), int(m[5:7]), 1).strftime("%B %Y")
day = lambda d: (lambda x: f"{x:%B} {x.day}, {x.year}")(dt.date.fromisoformat(d))
plural = lambda n, one, many=None: f"{num(n)} {one if n == 1 else many or one + 's'}"
def nth(n): return f"{n}" + ("th" if 10 < n % 100 < 14 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower().replace("'", "")).strip("-")
VERDICT = ["Strongly demand-constrained", "Demand-constrained", "Balanced", "Supply-constrained", "Strongly supply-constrained"]
verdict = lambda s: VERDICT[min(4, int(s // 20))]

# ---------- shapes
def topo(path):
    t = load("map/geo/" + path); k, o = t["transform"]["scale"], t["transform"]["translate"]; arcs = []
    for a in t["arcs"]:
        x = y = 0; pts = []
        for p in a: x += p[0]; y += p[1]; pts.append((x * k[0] + o[0], y * k[1] + o[1]))
        arcs.append(pts)
    line = lambda ix: [q for n, i in enumerate(ix) for q in (arcs[i] if i >= 0 else arcs[~i][::-1])[(1 if n else 0):]]
    return {n: [(g.get("id"), g.get("properties", {}), [line(r) for r in g["arcs"]] if g["type"] in ("Polygon", "MultiLineString") else [line(g["arcs"])] if g["type"] == "LineString" else [line(r) for q in g["arcs"] for r in q])
                for g in o["geometries"] if g.get("arcs")] for n, o in t["objects"].items()}
def box(rings): xs, ys = zip(*[p for r in rings for p in r]); return min(xs), min(ys), max(xs), max(ys)
def inside(x, y, rings):
    hit = False
    for r in rings:
        for (x0, y0), (x1, y1) in zip(r, r[1:]):
            if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0: hit = not hit
    return hit
blocks = [(i, r, box(r)) for i, _, r in topo("chi-bg.json")["bg"]]
cas = {i: r for i, _, r in topo("chi-ca.json")["ca"]}
streets = topo("chi-lines.json")["streets"]
rings_of = {**cas, **OUTLINE}

# ---------- permits: which block group and which smaller neighborhood each new building is in
bi = {i: n for n, i in enumerate(BG["ids"])}
new = []
for x, y, u, d, est, at in PERMITS["rows"]:
    bg = next((i for i, r, b in blocks if b[0] <= x <= b[2] and b[1] <= y <= b[3] and inside(x, y, r)), None)
    new.append({"x": x, "y": y, "u": u, "day": d, "est": est, "at": at, "bg": bg, "ca": AREAS["bg_ca"].get(bg), "sub": next((i for i, r in OUTLINE.items() if inside(x, y, r)), None)})
built = {}
for p in new: built[p["bg"]] = built.get(p["bg"], 0) + p["u"]

# ---------- readings
zi = {z: n for n, z in enumerate(ZIP["ids"])}
def average(weights, value):
    """Average weighted by homes, over the block groups that have the reading."""
    v = [(w * (BG["units"][bi[b]] or 0), value(b)) for b, w in weights.items() if b in bi]; v = [(w, x) for w, x in v if x is not None and w > 0]
    n = sum(w for w, _ in v); return sum(w * x for w, x in v) / n if n else None
def byzip(col): return lambda b: (lambda n: None if n is None else ZIP[col][n])(zi.get(AREAS["bg_zip"].get(b)))
def bybg(col): return lambda b: BG[col][bi[b]]
inca = {}
for b, c in AREAS["bg_ca"].items(): inca.setdefault(c, {})[b] = 1
def rank(v, vals): vals = sorted(x for x in vals if x is not None); return bisect_right(vals, v) / len(vals)
def quantile(q, vals): vals = sorted(x for x in vals if x is not None); k = q * (len(vals) - 1); i = min(int(k), len(vals) - 2); return vals[i] + (vals[i + 1] - vals[i]) * (k - i)

def readings(i):
    s = H["places"][i]; r = {"id": i, **s}
    if i in CA["ids"]:
        n = CA["ids"].index(i); w = inca[i]; r.update({k: CA[k][n] for k in ("score", "zipscore", "local", "mos", "dom", "rent", "rent_yoy", "vac", "units", "added", "removed", "build", "pace")})
        r["name"], r["official"] = KNOWN.get(i, (CA["names"][n].replace("The Loop", "Loop"), None)); r["parent"] = None; r["cut"] = average(w, byzip("cut"))
    else:
        w = H["bgs"][i]; r["name"], r["official"], r["parent"] = SUBS[i], None, s["ca"]
        for k in ("mos", "dom", "cut", "rent_yoy", "score"): r[k] = average(w, byzip(k))
        r["zipscore"] = r["score"]; r["vac"], r["rent"] = average(w, bybg("vac")), average(w, bybg("rent"))
        r["units"] = sum(v * (BG["units"][bi[b]] or 0) for b, v in w.items() if b in bi); r["pace"] = s["sold"] / s["homes"] * 100
        most = [b for b, v in w.items() if v >= .5 and b in bi]     # conversions and demolitions come by block group
        r["added"] = sum(p["u"] for p in new if p["sub"] == i) + sum(max(0, BG["added"][bi[b]] - built.get(b, 0)) for b in most)
        r["removed"] = sum(BG["removed"][bi[b]] for b in most); r["build"] = r["added"] / r["units"] * 1000
        sig = [(a, b) for a, b in ((.4, r["yoy"] is not None and rank(r["yoy"], CA["yoy"])), (.4, r["vac"] is not None and 1 - rank(r["vac"], CA["vac"])), (.2, rank(r["pace"], CA["pace"]))) if b is not False]
        loc = sum(a * b for a, b in sig) / sum(a for a, _ in sig)
        r["local"] = quantile(rank(loc, LOCAL), CA["zipscore"]); r["score"] = round(.6 * r["zipscore"] + .4 * r["local"])
    r["inv"], r["act_yoy"] = average(w, byzip("inv")), average(w, byzip("act_yoy"))
    r["zips"] = sorted({AREAS["bg_zip"][b] for b, v in w.items() if v >= .5 and b in AREAS["bg_zip"]})
    r["permits"] = sorted((p for p in new if p["sub" if r["parent"] else "ca"] == i), key=lambda p: (-p["u"], p["day"]))
    r["slug"] = slug(r["name"]); b = box(rings_of[i]); r["mid"] = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    return r
def localmix(n):
    v = [(w, rank(CA[k][n], CA[k])) for w, k in ((.4, "yoy"), (.4, "vac"), (.2, "pace")) if CA[k][n] is not None]
    return sum(w * (1 - q if k else q) for (w, q), k in zip(v, [CA_k == "vac" for CA_k in ("yoy", "vac", "pace") if CA[CA_k][n] is not None])) / sum(w for w, _ in v)
LOCAL = [localmix(n) for n in range(len(CA["ids"]))]
places = [readings(i) for i in CA["ids"]] + [readings(i) for i in SUBS]
by = {p["id"]: p for p in places}; areas = [p for p in places if not p["parent"]]
everywhere = {b: 1 for b in BG["ids"]}
city = {**H["places"]["city"], **{k: average(everywhere, byzip(k)) for k in ("mos", "dom", "cut", "rent_yoy", "inv", "act_yoy")}, "vac": average(everywhere, bybg("vac")), "rent": average(everywhere, bybg("rent")),
        "added": META["added"], "removed": META["removed"], "units": sum(u or 0 for u in BG["units"])}
city["score"] = round(sum(p["score"] * p["units"] for p in areas) / sum(p["units"] for p in areas)); city["build"] = city["added"] / city["units"] * 1000; city["pace"] = city["sold"] / city["homes"] * 100
THROUGH, LISTED = month(H["through"]), month(META["listings"]); YEARS = H["years"]

# ---------- the written read
def called(p, start=False): n = p["name"]; return (("The " if start else "the ") + n) if n in THE else n
def about(a, b): return "about the same as" if abs(a - b) < .5 else "more than" if a > b else "less than"

def market(p):
    s, r = p["score"], sorted((a["score"] for a in areas), reverse=True)
    t = f"{called(p, True)} scores <b>{s} out of 100</b> on Sure Thing's supply and demand scale, where 50 is a typical American market for the time of year. "
    t += {4: "There are far too few homes for the buyers looking.", 3: "Homes are scarce relative to buyers.", 2: "Buyers and homes are roughly in line.", 1: "Homes outnumber the buyers for them.", 0: "There are far too few buyers for the homes on offer."}[min(4, s // 20)]
    if p["parent"]: t += f" The city as a whole scores {city['score']}."
    else:
        n = sum(x > s for x in r) + 1; tie = r.count(s) > 1; low = len(r) - n - r.count(s) + 2
        t += f" That {'ties for' if tie else 'is'} the {nth(n) + ' ' if n > 1 else ''}highest of Chicago's 77 community areas." if n <= 25 else f" That {'ties for' if tie else 'is'} the {nth(low) + ' ' if low > 1 else ''}lowest of Chicago's 77 community areas." if low <= 25 else f" That is in the middle of the pack for Chicago, which scores {city['score']} overall."
    d, c = round(p["dom"]), round(city["dom"])
    t += f"</p><p>A typical listing lasts <b>{d} days</b>, " + ("the same as" if d == c else f"{plural(abs(d - c), 'day')} {'less' if d < c else 'more'} than") + f" the city, and there {'is' if p['mos'] < 1.05 else 'are'} about {p['mos']:.1f} months of homes for sale at the current pace."
    if p["inv"] is not None and abs(p["inv"]) >= 5:
        t += f" The number of homes for sale is {abs(p['inv']):.0f}% {'below' if p['inv'] < 0 else 'above'} the same months of 2017–19"
        a = p["act_yoy"]; t += "." if a is None or abs(a) < 2 else f" and {'still falling: it is' if a < 0 and p['inv'] < 0 else 'has started to recover: it is' if p['inv'] < 0 else 'falling: it is' if a < 0 else 'still growing: it is'} {'down' if a < 0 else 'up'} {abs(a):.0f}% from a year ago."
    return t

def prices(p):
    if p["price"] is None: return f"Only {plural(p['sold'], 'home')} sold in the 12 months through {THROUGH}, too few to give a typical price."
    t = f"The median home sold for <b>{full(p['price'])}</b> in the 12 months through {THROUGH}, based on {plural(p['sold'], 'recorded sale')}. "
    y, c = p["yoy"], city["yoy"]
    if y is None: t += "There weren't enough sales in both years to measure a price change."
    elif abs(y) < .75: t += f"With the mix of condos, flats and houses held steady, prices were about flat from the year before, while the city's rose {c:.1f}%." if c > .75 else "Prices were about flat from the year before."
    else:
        t += f"With the mix of condos, flats and houses held steady, prices {'rose' if y > 0 else 'fell'} <b>{abs(y):.1f}%</b> from the year before"
        t += (f", {'about in line with' if abs(y - c) < 1 else 'faster than' if y > c else 'slower than'} the city's {c:.1f}%." if y > 0 else f", while the city's {'rose' if c > 0 else 'fell'} {abs(c):.1f}%.")
        if p["sold"] < 100 and abs(y) >= 5: t += f" With so few sales, that figure can swing a lot from year to year."
    k = max((k for k in KINDS if p["kinds"][k]["price"]), key=lambda k: p["kinds"][k]["sold"], default=None)
    if k:
        v = p["kinds"][k]; h = dict(zip(YEARS, v["hist"])); now = v["price"]; one = KINDS[k][0]; share = v["sold"] / p["sold"]
        lead = f"</p><p>{'Nearly all' if share > .9 else 'Most' if share > .5 else 'The largest share of'} sales here are {KINDS[k][1].lower()}. The median {one} went for {full(now)}"
        then = h.get(2019); peak = max(((h[y], y) for y in (2006, 2007, 2008) if h.get(y)), default=None); more = []
        if then: g = (now / then - 1) * 100; more.append(f"about the same as in 2019" if abs(g) < 2 else f"{abs(g):.0f}% {'above' if g > 0 else 'below'} 2019")
        if peak:
            g = (now / peak[0] - 1) * 100
            more.append(f"still {abs(g):.0f}% below its {peak[1]} level, before the housing crash" if g < -2 else f"back to about where it was before the housing crash" if g <= 2 else f"{g:.0f}% above its pre-crash high")
        if more: t += lead + ", " + " and ".join(more) + "." + (" Those comparisons don't adjust for inflation." if peak else "")
        elif share < .9: t += lead + "."
    return t

def building(p):
    a, r, u, c = p["added"], p["removed"], p["build"], city["build"]; big = p["permits"][0] if p["permits"] else None
    if not a: t = f"No new homes were permitted here in the 12 months through {day(META['permits_through'])}."
    else:
        t = f"The city permitted <b>{plural(a, 'new home')}</b> here in the 12 months through {day(META['permits_through'])}"
        t += f". That is {u:.1f} for every 1,000 homes already standing, " + (f"about the same as the city's {c:.1f}." if abs(u - c) < .4 else f"against {c:.1f} citywide.") if p["units"] >= 1000 else "."
        if big and big["u"] >= 5: t += f" The largest project is {big['u']} homes at {esc(big['at'])}."
        if sum(q["u"] for q in p["permits"]) < a / 2: t += " Most come from converting or adding to existing buildings, not from new ones."
    if r and not a: t += f" {plural(r, 'home was', 'homes were')} lost to demolition or conversion."
    elif r: t += f" Another {plural(r, 'home was', 'homes were')} lost to demolition or conversion." if r < a else f" More were lost than added: {plural(r, 'home')} went to demolition or conversion."
    if p["score"] >= 60 and u < 2: t += " With homes this scarce, construction is doing little to close the gap."
    elif p["score"] >= 60 and u >= 8: t += " Builders are responding to the shortage."
    elif p["score"] < 45 and u >= 6: t += " Those will add to a market that already has more homes than buyers."
    return t

def meaning(p):
    s, d, cut = p["score"], round(p["dom"]), p["cut"]
    buy = (f"Expect competition. Good listings don't sit, so have your financing settled before you tour." if s >= 80 else "Well-priced homes still move, so be ready to act, but there is some room to compare." if s >= 60 else
           "There is room to compare homes and to negotiate." if s >= 40 else "You have leverage. Homes are waiting for buyers, so take your time and negotiate.")
    if p["price"]:
        m = RATE["value"] / 1200; pay = p["price"] * .8 * m / (1 - (1 + m) ** -360)
        buy += f" At this week's {RATE['value']:.2f}% average mortgage rate, the median home with 20% down costs about {full(pay)} a month in principal and interest, before taxes, insurance and any assessments."
    sell = "Scarcity is on your side" if s >= 60 else "You are competing with other sellers"
    sell += (", but" if s >= 60 else ", and") + f" {cut:.0f}% of listings {'still ' if s >= 60 else ''}cut their price{f' (it is {city_cut}% citywide)' if abs(cut - city_cut) >= 3 else ''}, so the first asking price matters."
    return buy, sell
city_cut = round(city["cut"])

# ---------- drawings
def bins(s): return "x" if s is None else str(min(9, int(s // 10)))
def drawing(p):
    rings = rings_of[p["id"]]; x0, y0, x1, y1 = box(rings); W = 640; pad = max(x1 - x0, y1 - y0) * .07 + 60
    x0 -= pad; y0 -= pad; x1 += pad; y1 += pad; w, h = x1 - x0, y1 - y0
    if h < w * .62: y0 -= (w * .62 - h) / 2; h = w * .62
    if w < h * .92: x0 -= (h * .92 - w) / 2; w = h * .92
    k = W / w; HH = round(h * k); X = lambda x: round((x - x0) * k); Y = lambda y: round(HH - (y - y0) * k)
    def d(rs, close=True):
        o = ""
        for r in rs:
            q = []
            for a, b in r:
                c = (X(a), Y(b))
                if not q or q[-1] != c: q.append(c)
            if len(q) > (2 if close else 1): o += "M" + "L".join(f"{a} {b}" for a, b in q) + ("Z" if close else "")
        return o
    paths = {}
    for i, r, b in blocks:
        if b[2] < x0 or b[0] > x0 + w or b[3] < y0 or b[1] > y0 + h: continue
        paths.setdefault("b" + bins(BG["score"][bi[i]] if i in bi else None), []).append(d(r))
    o = [f'<path class="{c}" d="{"".join(v)}"/>' for c, v in sorted(paths.items(), reverse=True)]; lab = []; used = {"h": [], "v": []}
    for _, pr, r in streets:
        b = box(r)
        if b[2] < x0 or b[0] > x0 + w or b[3] < y0 or b[1] > y0 + h: continue
        o.append(f'<path class="st{" hw" if pr["k"] == "1" else ""}" d="{d(r, False)}"/>')
        if pr["k"] == "1" or re.search(r"OB|IB|EXT|LINE", pr["name"]): continue
        flat = b[2] - b[0] > b[3] - b[1]; at = x0 + 6 / k if flat else y0 + h - 6 / k; ax = 0 if flat else 1
        hit = next((a[1 - ax] + (c[1 - ax] - a[1 - ax]) * (at - a[ax]) / (c[ax] - a[ax]) for q in r for a, c in zip(q, q[1:]) if (a[ax] <= at) != (c[ax] <= at)), None)
        if hit is None: continue
        z = Y(hit) if flat else X(hit); side = used["h" if flat else "v"]
        if any(abs(z - v) < 20 for v in side) or not 70 < z < (HH if flat else W) - 14: continue
        side.append(z); n = esc(re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda m: m[1] + m[2].lower(), pr["name"].title()))
        lab.append(f'<text x="6" y="{z - 3}">{n}</text>' if flat else f'<text transform="translate({z - 3} 6) rotate(-90)" text-anchor="end">{n}</text>')
    o.append(f'<path class="out" fill-rule="evenodd" d="M0 0H{W}V{HH}H0Z{d(rings)}"/><path class="edge" d="{d(rings)}"/>')
    dots = [f'<circle cx="{X(q["x"])}" cy="{Y(q["y"])}" r="{min(20, 3.5 + math.sqrt(q["u"]) * .95):.1f}" data-t="{esc(q["at"])}|{plural(q["u"], "new home")}|Permitted {day(q["day"])}"/>' for q in p["permits"]]
    return f'<svg viewBox="0 0 {W} {HH}" role="img" aria-label="Map of {esc(called(p))} by block group, colored by supply and demand score, with new buildings marked">{"".join(o)}<g class="labels">{"".join(lab)}</g><g class="dots">{"".join(dots)}</g></svg>'

def chart(p):
    kinds = [k for k in KINDS if p["kinds"][k]["price"] and sum(v is not None for v in p["kinds"][k]["hist"]) >= 5]
    if not kinds: return ""
    data = {k: p["kinds"][k]["hist"] + [p["kinds"][k]["price"]] for k in kinds}; xs = YEARS + ["now"]
    top = max(v for a in data.values() for v in a if v); step = next(s for s in (25e3, 50e3, 1e5, 2e5, 2.5e5, 5e5, 1e6, 2e6) if top / s <= 5); top = math.ceil(top / step) * step
    svgs = ""
    for cls, W, HH, L, R, T, B in (("wide", 640, 300, 56, 104, 12, 28), ("slim", 350, 250, 52, 98, 12, 26)):
        X = lambda i: round(L + i * (W - L - R) / (len(xs) - 1), 1); Y = lambda v: round(HH - B - v / top * (HH - B - T), 1); o = []; ends = []
        for i in range(int(top / step) + 1):
            y = Y(i * step); o.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y}" y2="{y}"/><text x="{L - 8}" y="{y + 4}" text-anchor="end">{usd(i * step) if i else "$0"}</text>')
        for i, y in enumerate(YEARS):
            if y % (4 if W > 400 else 6) == (2 if W > 400 else 0) and i < len(YEARS) - (2 if W > 400 else 5): o.append(f'<text x="{X(i)}" y="{HH - 8}" text-anchor="middle">{y}</text>')
        o.append(f'<text x="{X(len(xs) - 1)}" y="{HH - 8}" text-anchor="middle">Last 12 mo.</text>')
        for k in kinds:
            d, pen = "", "M"
            for i, v in enumerate(data[k]):
                if v is None: pen = "M"; continue
                d += f"{pen}{X(i)} {Y(v)}"; pen = "L"
            ends.append([Y(data[k][-1]), k]); o.append(f'<path class="ln {k}" d="{d}"/><circle class="pt {k}" cx="{X(len(xs) - 1)}" cy="{Y(data[k][-1])}" r="4"/>')
        ends.sort()
        for a, b in zip(ends, ends[1:]): b[0] = max(b[0], a[0] + 15)
        o += [f'<text class="end" x="{W - R + 9}" y="{y + 4:.1f}">{SHORT[k]} {usd(data[k][-1])}</text>' for y, k in ends]
        geo = json.dumps([L, W - R, W, HH, T, B])
        svgs += f'<svg class="{cls}" data-g="{geo}" viewBox="0 0 {W} {HH}" role="img" aria-label="Line chart of median sale prices since {YEARS[0]}; the figures are in the table below">{"".join(o)}</svg>'
    name = lambda x: "Last 12 months" if x == "now" else str(x)
    rows = "".join(f"<tr><th scope=row>{name(x)}</th>" + "".join(f"<td>{full(data[k][i]) if data[k][i] else '–'}</td>" for k in kinds) + "</tr>" for i, x in reversed(list(enumerate(xs))))
    spec = esc(json.dumps({"x": [name(x) for x in xs], "s": [[k, KINDS[k][1], data[k]] for k in kinds]}, separators=(",", ":")))
    legend = "".join(f'<span><i class="{k}"></i>{KINDS[k][1]}</span>' for k in kinds)
    return f'''<figure class="chart"><h2>Median sale price by type of home</h2><p class="keys">{legend}</p>
<div class="plot" data-chart="{spec}">{svgs}</div>
<figcaption>Recorded sales, not adjusted for inflation or for size and condition. Years with fewer than 10 sales of a type are left out. The last point covers the 12 months through {THROUGH}.</figcaption>
<details><summary>See the numbers</summary><table class="nums"><thead><tr><th scope=col>Year</th>{"".join(f"<th scope=col>{KINDS[k][1]}</th>" for k in kinds)}</tr></thead><tbody>{rows}</tbody></table></details></figure>'''

# ---------- pages
ICON = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%231f3a5f'/%3E%3Cpath d='M7 22l6-7 5 4 7-9' stroke='white' stroke-width='3' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E"
def page(up, path, title, desc, body, here=False):
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | Sure Thing</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{URL}{path}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{URL}{path}">
<link rel="icon" href="{ICON}">
<link rel="stylesheet" href="{up}assets/map.css">
<link rel="stylesheet" href="{up}assets/neighborhoods.css">
</head>
<body>
<div class="wrap hood">
<header>
  <p class="brand"><a href="{up}index.html">Sure Thing</a></p>
  <nav class="tabs" aria-label="Site">
    <a href="{up}index.html#posts">Posts</a>
    <a href="{up}index.html#dashboard">Dashboard</a>
    <a href="{up}map.html">Map</a>
    <a href="{up}neighborhoods/"{' aria-current="page"' if here else ' aria-current="true"'}>Neighborhoods</a>
  </nav>
  <script src="{up}assets/more.js"></script>
{body}
</div>
<script src="{up}assets/neighborhoods.js"></script>
</body>
</html>
'''
SOURCES = "Sources: Cook County Assessor parcel sales; City of Chicago building permits and neighborhood boundaries; Realtor.com residential listings data; Zillow Research rent index; US Census Bureau American Community Survey; Freddie Mac mortgage rates via FRED. Realtor.com and Zillow data are used with attribution, and neither company is affiliated with this page."
def chip(s): return f'<span class="chip b{bins(s)}"></span>{s}'
def near(p):
    d = lambda q: math.dist(p["mid"], q["mid"])
    kids = [q for q in places if q["parent"] == p["id"]]; first = [by[p["parent"]]] if p["parent"] else sorted(kids, key=lambda q: q["name"])
    rest = sorted((q for q in places if q is not p and q not in first and (p["parent"] or not q["parent"])), key=d)
    return first + rest[:max(3, 7 - len(first))]

def report(p):
    n, N = called(p), called(p, True); s = p["score"]; buy, sell = meaning(p)
    where = f'Part of <a href="../{by[p["parent"]]["slug"]}/">{esc(called(by[p["parent"]]))}</a>' if p["parent"] else ("Officially " + p["official"] + ", c" if p["official"] and p["official"] != "Lake View" else "C") + f"ommunity area {p['id']}"
    also = "" if p["parent"] or p["id"] not in ALSO else f". Also covers {esc(ALSO[p['id']])}"
    row = lambda label, k, f, note="": f'<tr><th scope="row">{label}{f"<small>{note}</small>" if note else ""}</th><td>{f(p[k]) if p.get(k) is not None else "–"}</td><td>{f(city[k]) if city.get(k) is not None else "–"}</td></tr>'
    kinds = "".join(f'<tr><th scope="row">{KINDS[k][1]}<small>{plural(p["kinds"][k]["sold"], "sale")}</small></th><td>{usd(p["kinds"][k]["price"])}</td><td>{usd(city["kinds"][k]["price"])}</td></tr>' for k in KINDS if p["kinds"][k]["sold"])
    big = [q for q in p["permits"] if q["u"] >= 2][:8]
    lst = "".join(f'<tr><th scope="row">{esc(q["at"])}</th><td>{q["u"]}{"*" if q["est"] else ""}</td><td>{day(q["day"])}</td></tr>' for q in big)
    lst = f'<h3>Largest new buildings</h3><table class="nums"><thead><tr><th scope="col">Address</th><th scope="col">Homes</th><th scope="col">Permitted</th></tr></thead><tbody>{lst}</tbody></table>' + ('<p class="fine">* Read from the permit\'s description. The city adds its own count about a quarter later.</p>' if any(q["est"] for q in big) else "") if big else ""
    links = "".join(f'<li><a href="../{q["slug"]}/">{esc(q["name"])}</a><span>{chip(q["score"])}</span></li>' for q in near(p))
    maplink = f"../../map.html#chicago/ca/score/{p['parent'] or p['id']}"
    legend = "".join(f'<i class="b{i}"></i>' for i in range(10))
    body = f'''  <p class="crumb"><a href="../">Chicago neighborhoods</a></p>
  <h1>{esc(N)} housing market report</h1>
  <p class="where">{where}{also}. Updated with sales through {THROUGH} and permits through {day(META["permits_through"])}.</p>
</header>
<div class="report">
<main>
  <div class="scorerow"><span class="big">{s}</span><span class="verdict">{verdict(s)}</span></div>
  <div class="scale" aria-hidden="true">{legend}<u style="left:{s}%"></u></div>
  <p class="ends" aria-hidden="true"><span>Too few buyers</span><span>Balanced</span><span>Too few homes</span></p>
  <section class="read">
    <p>{market(p)}</p>
    <h2>Prices</h2>
    <p>{prices(p)}</p>
  </section>
  {chart(p)}
  <section class="read">
    <h2>New building</h2>
    <p>{building(p)}</p>
  </section>
  <figure class="area"><div class="plot">{drawing(p)}</div>
    <figcaption>Each block group is colored by its score: red where homes are scarce, blue where buyers are. {"Dots are new buildings permitted in the last year; bigger dots hold more homes. " if p["permits"] else ""}<a href="{maplink}">Open the full map</a></figcaption></figure>
  <section class="read">
    {lst}
    <h2>What it means</h2>
    <p><b>If you're buying:</b> {buy}</p>
    <p><b>If you're selling:</b> {sell}</p>
  </section>
</main>
<aside>
  <h2>By the numbers</h2>
  <table class="nums side"><thead><tr><th></th><th scope="col">Here</th><th scope="col">City</th></tr></thead><tbody>
  <tr class="grp"><th colspan="3">Sales, 12 months through {THROUGH}</th></tr>
  {row("Median sale price", "price", usd)}{kinds}{row("Price change", "yoy", sg, "from a year earlier")}{row("Homes sold", "sold", num)}{row("Sold per 100 homes", "pace", lambda v: f"{v:.1f}")}
  <tr class="grp"><th colspan="3">Listings, {LISTED}</th></tr>
  {row("Months of supply", "mos", lambda v: f"{v:.1f}", "estimate")}{row("Days on the market", "dom", num)}{row("Listings with a price cut", "cut", lambda v: f"{v:.0f}%")}{row("Homes for sale", "act_yoy", lambda v: sg(v, 0), "from a year ago")}{row("Homes for sale", "inv", lambda v: sg(v, 0), "vs. 2017–19")}
  <tr class="grp"><th colspan="3">Rentals and vacancy</th></tr>
  {row("Median rent", "rent", lambda v: f"${v:,.0f}", "Census, 5-year average")}{row("Asking rent change", "rent_yoy", sg, "from a year ago")}{row("Vacant, for sale or rent", "vac", pct)}
  <tr class="grp"><th colspan="3">Building, last 12 months</th></tr>
  {row("New homes permitted", "added", num)}{row("Per 1,000 homes", "build", lambda v: f"{v:.1f}")}{row("Homes lost", "removed", num, "demolition or conversion, to " + day(META["counted_through"]))}{row("Homes standing", "units", num, "Census")}
  </tbody></table>
  <div class="card"><b>Buying or selling in {esc(n)}?</b><p>Mike Carey is a real estate broker with Fulton Grace Realty and the DG Advisors Group in Chicago.</p><p><a href="mailto:mike@dgadvisorsgroup.com?subject={esc(p["name"]).replace("&amp;", "and").replace(" ", "%20")}">mike@dgadvisorsgroup.com</a><br><a href="tel:+18123613749">812-361-3749</a></p></div>
  <h2>{"Nearby" if p["parent"] or not any(q["parent"] == p["id"] for q in places) else "Within and nearby"}</h2>
  <ul class="near">{links}</ul>
</aside>
</div>
<section class="method">
  <h2>About these numbers</h2>
  <p>The score compares {esc(n)} with every US county since 2018, in the same month of the year. It is 60% the listing data of the ZIP codes the homes are in ({", ".join(p["zips"])}) and 40% local: price change, vacant homes and how often homes sell. It measures how tight the market is, not where prices are headed. Months of supply, days on the market, price cuts, homes for sale and asking rents are ZIP code readings, so they reach past the neighborhood's edges. {"This neighborhood's outline is the city's own; people draw it differently. " if p["parent"] else ""}<a href="../../map.html#chicago/ca/score">More on the map and the method</a>.</p>
  <p class="src">{SOURCES}</p>
  <p class="src">By <a href="../../index.html#contact">Mike Carey</a>, Chicago real estate broker at Fulton Grace Realty. General information, not an appraisal or advice about a particular home.</p>
</section>'''
    price = f"Median sale price {full(p['price'])}" + (f", {'up' if p['yoy'] > 0 else 'down'} {abs(p['yoy']):.1f}% in a year" if p["yoy"] and p["sold"] >= 100 else "") + ". " if p["price"] else ""
    desc = f"{price}{esc(N)} is {verdict(s).lower()}: about {p['mos']:.1f} months of supply and {round(p['dom'])} days on the market. Prices since {YEARS[0]}, new buildings and a map."
    return page("../../", f"neighborhoods/{p['slug']}/", f"{p['name']}{f' ({p['official']})' if p['official'] and p['official'] != 'Lake View' else ''} housing market report", html.unescape(desc), body)

def listing():
    rows = ""
    for p in sorted(places, key=lambda p: p["name"]):
        find = " ".join([p["name"], p["official"] or "", ALSO.get(p["id"], "")]).lower()
        sub = f"in {called(by[p['parent']])}" if p["parent"] else ", ".join(x for x in ((p["official"] if p["official"] != "Lake View" else ""), ALSO.get(p["id"], "")) if x)
        v = lambda x: "" if x is None else x
        rows += f'<tr data-find="{esc(find)}"><th scope="row"><a href="{p["slug"]}/">{esc(p["name"])}</a>{f"<small>{esc(sub)}</small>" if sub else ""}</th><td data-v="{p["score"]}">{chip(p["score"])}</td><td data-v="{v(p["price"])}">{usd(p["price"])}</td><td data-v="{v(p["yoy"])}">{sg(p["yoy"])}</td><td data-v="{p["dom"]}">{round(p["dom"])}</td><td data-v="{p["added"]}">{num(p["added"])}</td></tr>\n'
    heads = "".join(f'<th scope="col"{" aria-sort=ascending" if not i else ""}><button type="button">{h}</button></th>' for i, h in enumerate(("Neighborhood", "Score", "Median price", "1-year change", "Days on market", "New homes")))
    tight, loose = max(areas, key=lambda p: p["score"]), min(areas, key=lambda p: p["score"])
    body = f'''  <h1>Chicago housing, neighborhood by neighborhood</h1>
  <p class="lede">A market report for each of the city's 77 community areas and {len(SUBS)} smaller neighborhoods: prices, how fast homes sell, what's being built and what it means if you're buying or selling. A high score means too few homes for the buyers looking. {called(tight, True)} is the tightest at {tight["score"]}, and {called(loose)} the loosest at {loose["score"]}.</p>
</header>
<main>
  <div class="find"><input id="hq" type="search" placeholder="Find a neighborhood" aria-label="Find a neighborhood" autocomplete="off"></div>
  <div class="scroll"><table class="all" id="all"><thead><tr>{heads}</tr></thead><tbody>
{rows}</tbody></table></div>
  <p id="none" hidden>No neighborhood by that name. Try a bigger area nearby, or <a href="../map.html#chicago/ca/score">find it on the map</a>.</p>
  <p class="fine">Prices are recorded sales in the 12 months through {THROUGH}; the change holds the mix of condos, flats and houses steady. Days on market are for {LISTED}, by ZIP code. New homes are those permitted in the 12 months through {day(META["permits_through"])}. Where fewer than 100 homes sold, the change can swing a lot. A dash means too few sales.</p>
  <p class="src">{SOURCES}</p>
  <p class="src">By <a href="../index.html#contact">Mike Carey</a>, Chicago real estate broker at Fulton Grace Realty.</p>
</main>'''
    return page("../", "neighborhoods/", "Chicago neighborhood housing market reports", f"Home prices, supply and demand, and new construction for {len(places)} Chicago neighborhoods, from public records. Checked for new data every day.", body, True)

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path) and open(path, encoding="utf-8").read() == text: return 0
    open(path, "w", encoding="utf-8").write(text); return 1

slugs = {p["slug"] for p in places}; assert len(slugs) == len(places), "two neighborhoods share an address"
n = write(os.path.join(OUT, "index.html"), listing()) + sum(write(os.path.join(OUT, p["slug"], "index.html"), report(p)) for p in places)
for old in set(os.listdir(OUT)) - slugs - {"index.html"}: shutil.rmtree(os.path.join(OUT, old))
pages = [""] + sorted(f for f in os.listdir(SITE) if f.endswith(".html") and f != "index.html") + ["neighborhoods/"] + [f"neighborhoods/{s}/" for s in sorted(slugs)]
write(os.path.join(SITE, "sitemap.xml"), '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{URL}{p}</loc></url>\n" for p in pages) + "</urlset>\n")
print(f"neighborhoods: {n} of {len(places) + 1} pages updated")
