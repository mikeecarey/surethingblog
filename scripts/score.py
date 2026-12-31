"""Sure Thing or not?: settle Michael's predictions from the site's data.

Usage: python3 score.py <outdir> [--calls predictions/calls.json] [--today 2027-07-01]
Run after build.py and extra.py. How a call is written, and the rules, are in predictions/README.md.
"""
import datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

OUT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
CALLS = arg("--calls", os.path.join(HERE, "..", "predictions", "calls.json"))
TODAY = arg("--today", dt.datetime.now(ZoneInfo("America/Chicago")).date().isoformat())
PATH = os.path.join(OUT, "predictions.json")
LOCKED = ("question", "call", "confidence", "made", "due", "test")
OPS = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, ">=": lambda a, b: a >= b}


def series(test):
    with open(os.path.join(OUT, test["data"] + ".json")) as f:
        rows = json.load(f)["rows"]
    obs = sorted((r["date"], float(r[test["col"]])) for r in rows if r.get(test["col"]) is not None)
    if not obs:
        raise ValueError(f"no readings for {test['data']}.{test['col']}")
    return obs


def check(c):
    if c["call"] not in ("yes", "no") or not 50 <= c["confidence"] <= 99:
        raise ValueError("call must be yes or no, with a confidence from 50 to 99")
    for k in ("made", "due"):
        dt.date.fromisoformat(c[k])
    t = c.get("test")
    if t and (t["op"] not in OPS or t["when"] not in ("any", "at") or (t["when"] == "any" and t["from"] > t["to"])):
        raise ValueError("test is not valid")


def answer(test, obs):
    """(answer, the reading that decided it), or None while it's open."""
    passes = lambda v: OPS[test["op"]](v, test["value"])
    if test["when"] == "at":
        hit = [o for o in obs if o[0] == test["to"]]
        if not hit and obs[-1][0] > test["to"]:
            raise ValueError(f"the {test['to']} reading was never published; settle this one by hand")
        return ("yes" if passes(hit[0][1]) else "no", hit[0]) if hit else None
    window = [o for o in obs if test["from"] <= o[0] <= test["to"]]
    for o in window:
        if passes(o[1]):
            return "yes", o
    # All in: the series has reached the end of the window, and the window has passed
    if window and obs[-1][0] >= test["to"] and TODAY > test["to"]:
        return "no", (min if test["op"][0] == "<" else max)(window, key=lambda o: o[1])
    return None


def score(c, old):
    if old:
        changed = [k for k in LOCKED if old.get(k) != c.get(k)]
        if changed:
            raise ValueError("already published, so it can't change: " + ", ".join(changed))
        if old.get("answer"):
            return old
    check(c)
    row = dict(c)
    if c.get("test"):
        obs = series(c["test"])
        keep = (dt.date.fromisoformat(c["made"]) - dt.timedelta(days=730)).isoformat()
        row["history"] = [list(o) for o in obs if o[0] >= keep]
        done = answer(c["test"], obs)
        if done:
            row.update(answer=done[0], reading=list(done[1]), settled=TODAY)
    if row.get("answer"):
        row["right"] = row["answer"] == c["call"]
    return row


def main():
    with open(CALLS) as f:
        calls = json.load(f)
    before = json.load(open(PATH))["rows"] if os.path.exists(PATH) else []
    old = {r["id"]: r for r in before}
    rows, failed = [], []
    ids = [c["id"] for c in calls]
    if len(set(ids)) != len(ids):
        raise SystemExit("two calls share an id")
    for gone in [i for i in old if i not in ids]:
        failed.append(f"{gone}: already published, so it can't be removed")
        rows.append(old[gone])
    for c in calls:
        try:
            rows.append(score(c, old.get(c["id"])))
        except Exception as e:  # one bad call must not hold up the others
            failed.append(f"{c.get('id')}: {e}")
            if c["id"] in old:
                rows.append(old[c["id"]])
    if rows != before or not os.path.exists(PATH):
        with open(PATH, "w") as f:
            json.dump({"rows": rows}, f, separators=(",", ":"), ensure_ascii=False)
    print(f"predictions: {len(rows)} calls, {sum('right' in r for r in rows)} settled")
    if failed:
        raise SystemExit("problem with: " + "; ".join(failed))

main()
