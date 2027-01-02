"""Sure Thing rent or buy: what the same home sells for and rents for in each Chicago neighborhood, and today's mortgage rate.

Usage: python3 rentbuy.py <outdir> [--force]     (writes <outdir>/rentbuy.json; needs pandas; run after build.py)

Sources: Zillow Research home values by bedroom and rents, by ZIP code, monthly; Freddie Mac's 30-year rate from
rates.json; everything else about the cost of owning from rentbuy/costs.json (see rentbuy_yearly.py).
Neighborhoods are averages of their ZIP codes, weighted by where the neighborhood's homes are. The page does the
monthly math itself, because readers can change the down payment and the rate.

Rent for each number of bedrooms is the average of two estimates, because each has a weak spot:
  1. Zillow's rent for the ZIP code, which covers every size of rental, times the Census ratio of that size to all
     rentals. Runs high where most listed rentals are houses.
  2. The Census median for that size in the ZIP code, raised by how far Zillow's rents stand above the Census ones
     across the city. Runs low where many apartments are subsidized.
Where one is missing, the other is used alone.

Price and rent are then moved to the same standard home, a condo or a house of a set size, with the ratios in
costs.json. rentbuy_yearly.py explains how those are worked out.
"""
import io, json, os, re, subprocess, sys
import pandas as pd
OUT = sys.argv[1]; PATH = os.path.join(OUT, "rentbuy.json")
Z = "https://files.zillowstatic.com/research/public_csvs/"
FILES = {str(n): f"zhvi/Zip_zhvi_bdrmcnt_{n}_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv" for n in (1, 2, 3, 4)}
FILES["rent"] = "zori/Zip_zori_uc_sfrcondomfr_sm_month.csv"
ENOUGH = .5     # share of a neighborhood's homes that must be in ZIP codes Zillow covers
load = lambda p: json.load(open(os.path.join(OUT, p)))

def curl(*a): return subprocess.run(["curl", "-sS", "-m", "600", "--retry", "3", "--fail", *a], capture_output=True, check=True).stdout
def stamp(p): return re.findall(r"(?im)^last-modified: *(.+?)\s*$", curl("-I", Z + p).decode())[-1]

def latest(path, zips):
    d = pd.read_csv(io.BytesIO(curl("--compressed", Z + path)), dtype={"RegionName": str}); d.index = d.RegionName.str.zfill(5)
    m = [c for c in d.columns if re.fullmatch(r"\d{4}-\d\d-\d\d", c)][-1]
    v = d[m].reindex(zips)
    if v.notna().sum() < 30: raise SystemExit(f"{path}: only {v.notna().sum()} Chicago ZIP codes have a value for {m}")
    return v, m[:7]

def neighborhoods():
    a, c, b = load("map/chicago/areas.json"), load("rentbuy/costs.json"), load("map/census/bg17031.json")
    w = pd.DataFrame({"ca": pd.Series(a["bg_ca"]), "zip": pd.Series(a["bg_zip"])}).dropna(); w["n"] = pd.Series(b["units"], b["ids"]).reindex(w.index).fillna(0) + .01
    w = w.groupby(["ca", "zip"]).n.sum().reset_index(); w["n"] /= w.groupby("ca").n.transform("sum")
    zips = sorted(w.zip.unique()); got = {k: latest(p, zips) for k, p in FILES.items()}
    Q = pd.DataFrame(c["zip_rent"], index=["all", "1", "2", "3"]).T.astype(float).reindex(zips)
    lift = (got["rent"][0] / Q["all"]).median()       # Zillow's asking rents against what Census says renters pay
    print("rent or buy: Zillow rents are", round(lift, 2), "times the Census ones")
    def area(ca, s):
        x = w[w.ca == ca]; v = x.zip.map(s); n = x.n.where(v.notna())
        return float((v * n).sum() / n.sum()) if n.sum() >= ENOUGH else None
    rows = []
    for ca in sorted(a["ca_names"], key=int):
        e = c["areas"][ca]; asking = area(ca, got["rent"][0])
        r = {"id": ca, "name": a["ca_names"][ca], "level": e["level"], "space": e["space"], "space_rent": e["space_rent"]}
        for n in "123":
            fee, share, ins, ratio, sample = e[n]; zillow = area(ca, got[n][0]); census = area(ca, Q[n] * lift)
            two = [v for v in (asking and asking * ratio, census) if v]; rent = sum(two) / len(two) if two else None
            m = e.get("condo", {}).get(n)
            if m and zillow and rent:
                x = {"price": int(round(zillow * m[0], -3)), "rent": int(round(rent * m[1], -1)), "typical": int(round(rent, -1)), "ins": ins, "fee": fee}
                if sample < 60: x["thin"] = 1      # too few rentals this size surveyed nearby to be sure of the rent
                r.setdefault("condo", {})[n] = x
        if rent: r["typical3"] = int(round(rent, -1))
        m = e.get("house", {}).get("4"); zillow = area(ca, got["4"][0])       # the standard house, against Zillow's 4-bedroom value and the typical 3-bedroom rent
        if m and zillow and rent:
            r["house"] = {"4": {"price": int(round(zillow * m[0], -3)), "rent": int(round(rent * m[1], -1)), "ins": m[2], **({"thin": 1} if m[3] else {})}}
        rows.append(r)
    return {"values": got["2"][1], "rents": got["rent"][1], "tax": {k: c[k] for k in ("tax_year", "tax_rate", "equalizer", "exemption")}, "census": c["census"], "spec": c["spec"], "garage": c["garage"], "asks": c.get("asks"), "areas": rows}

def main():
    old = load("rentbuy.json") if os.path.exists(PATH) else {}
    now = {p: stamp(p) for p in FILES.values()}
    now["costs"] = subprocess.run(["git", "hash-object", os.path.join(OUT, "rentbuy/costs.json")], capture_output=True, text=True, check=True).stdout.strip()
    if old.get("stamp") == now and "--force" not in sys.argv: new = {k: v for k, v in old.items() if k not in ("rate", "rate_date")}
    else: new = {"stamp": now, **neighborhoods()}
    r = [x for x in load("rates.json")["rows"] if x.get("mtg30") is not None][-1]
    new = {"rate": r["mtg30"], "rate_date": r["date"], **new}
    if new == old: print("rent or buy: unchanged"); return
    json.dump(new, open(PATH, "w"), separators=(",", ":")); print("rent or buy: updated,", new["rate"], new["rate_date"], new["values"], new["rents"])

if __name__ == "__main__": main()
