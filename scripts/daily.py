"""Sure Thing daily posts: add dated posts to <outdir>/posts.json.

Run after build.py and extra.py:  python3 daily.py <outdir> [--now 2026-12-30T12:00]
Safe to run as often as you like: each post has an id and is only written once.

What gets posted (Chicago time), modeled on the rhythm of Calculated Risk and Weighing the Week Ahead:
  any day, when a series has a new observation   a short post on that release, with one graph
  Saturday                                       Schedule for Week of ...
  Sunday                                         Weighing the Week (what got better, what got worse)
  Friday evening                                 the week in mortgage rates and markets
  other evenings                                 tomorrow's releases, and where rates and markets stand
Every number is read from the data files or FRED; nothing here is estimated.
"""
import csv, datetime as dt, html, io, json, os, re, subprocess, sys
from zoneinfo import ZoneInfo

OUT = sys.argv[1]
CT = ZoneInfo("America/Chicago")
NOW = (dt.datetime.fromisoformat(sys.argv[sys.argv.index("--now") + 1]).replace(tzinfo=CT)
       if "--now" in sys.argv else dt.datetime.now(CT))
# The evening run can start late; before 5 AM it still belongs to the evening before.
DAY = (NOW - dt.timedelta(hours=5)).date()
EVENING = NOW.hour >= 17 or NOW.hour < 5
POSTS = os.path.join(OUT, "posts.json")


# ---------- reading data ----------
_cache = {}
def rows(name):
    if name not in _cache:
        with open(os.path.join(OUT, name + ".json")) as f:
            _cache[name] = json.load(f)["rows"]
    return _cache[name]

class Obs:
    """Latest observation of a column, the one before it, and the one a year earlier."""
    def __init__(self, name, col, year=12):
        o = [(r["date"], float(r[col])) for r in rows(name) if r.get(col) is not None]
        self.date, self.v = o[-1]
        self.prior = o[-2][1]
        self.ago = o[-1 - year][1] if len(o) > year else None
        self.chg = self.v - self.prior

def get(url):
    return subprocess.run(["curl", "-sS", "-m", "60", "--retry", "2", "--fail", url],
                          capture_output=True, check=True).stdout.decode()

def fred_daily(sid):
    r = csv.reader(io.StringIO(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}")))
    next(r)
    return [(x[0], float(x[1])) for x in r if len(x) > 1 and x[1] not in ("", ".")]


# ---------- words ----------
def d_(s): return dt.date.fromisoformat(s)
def day_name(d): return f"{d:%B} {d.day}"
def month(s): return f"{d_(s):%B}"
def quarter(s): return f"Q{(d_(s).month - 1) // 3 + 1}"
def pick(x, up, down, flat, eps=1e-9): return up if x > eps else down if x < -eps else flat
def pct(x, n=1): return f"{abs(x):.{n}f}%"
def pts(x, n=2):
    return f"{abs(round(x, n)):.{n}f} percentage points"
def moved(x, unit, n=2):
    """'up 0.06 percentage points from', or 'unchanged from' when it rounds to zero."""
    r = round(x, n)
    return "unchanged from" if r == 0 else f"{'up' if r > 0 else 'down'} {unit(x)} from"
def yoy(x):
    return "unchanged" if round(x, 1) == 0 else f"{'up' if x > 0 else 'down'} {pct(x)}"
def Yoy(x): return yoy(x).capitalize()
def minus(t): return t.replace('-', '−')
def k(x): return f"{round(x * 1000):,}"


# ---------- release posts ----------
def chart(title, source, cols, fmt, legend, until, draw="line", period="month", years=0, caption="", zero=False):
    return dict(title=title, source=source, cols=cols, fmt=fmt, legend=legend, until=until, draw=draw,
                period=period, years=years, caption=caption, zero=zero)

def mortgage():
    a, b = Obs("rates", "mtg30", 52), Obs("rates", "mtg15", 52)
    s = Obs("rates", "spread", 52)
    return dict(title=f"Freddie Mac: 30-Year Mortgage Rate {pick(round(a.chg, 2), 'Increased', 'Decreased', 'Unchanged')} {'at' if round(a.chg, 2) == 0 else 'to'} {a.v:.2f}%",
        body=[f"Freddie Mac's weekly survey put the 30-year fixed rate at **{a.v:.2f}%** for the week of {day_name(d_(a.date))}, {moved(a.chg, pts)} the prior week. A year ago it averaged {a.ago:.2f}%.",
              f"The 15-year fixed rate averaged **{b.v:.2f}%**. The gap between the 30-year rate and the 10-year Treasury yield was {s.v:.2f} percentage points."],
        chart=chart("30-Year Fixed Mortgage Rate", "rates", "mtg30", "pct2", ["30-year fixed"], a.date, period="week",
                    caption="This graph shows the Freddie Mac 30-year fixed rate since 1971. The dashed line is the current rate."),
        more=["#p-mtg", "all the mortgage rate graphs"], source="Freddie Mac Primary Mortgage Market Survey, via FRED")

def claims():
    a, m = Obs("claims", "initial", 52), Obs("claims", "initial_4wk", 52)
    return dict(title=f"Weekly Initial Unemployment Claims {pick(a.chg, 'Increase', 'Decrease', 'Unchanged')} {'at' if a.chg == 0 else 'to'} {a.v:,.0f}",
        body=[f"In the week ending {day_name(d_(a.date))}, seasonally adjusted initial claims were **{a.v:,.0f}**, {moved(a.chg, lambda x: f'{abs(x):,.0f}', 0)} the prior week's {a.prior:,.0f}.",
              f"The 4-week average, which smooths out the weekly noise, was **{m.v:,.0f}**, {moved(m.chg, lambda x: f'{abs(x):,.0f}', 0)} the week before."],
        chart=chart("Initial Unemployment Claims, 4-Week Average", "claims", "initial_4wk", "int", ["4-week average"], a.date, period="week", years=5, zero=True,
                    caption="This graph shows the 4-week average of initial claims over the last five years. The dashed line is the current average."),
        more=["#p-claims", "the long-run claims graph"], source="Department of Labor, via FRED")

def case_shiller():
    n, c, t = Obs("prices", "cs_nat_yoy"), Obs("prices", "cs_chi_yoy"), Obs("prices", "cs_20_yoy")
    return dict(title=f"Case-Shiller: Chicago Home Prices {Yoy(c.v)} Year-over-Year in {month(n.date)}; National Index {Yoy(n.v)}",
        body=[f"The Case-Shiller Chicago index was {yoy(c.v)} from a year earlier in {month(n.date)}, compared with a {pct(c.prior)} {pick(c.prior, 'gain', 'decline', 'change')} the month before. The national index was {yoy(n.v)}, and the 20-city composite was {yoy(t.v)}.",
              f"Case-Shiller is a 3-month average, so the {month(n.date)} report covers sales that closed over the three months through {month(n.date)}."],
        chart=chart("Case-Shiller House Price Indexes, Year-over-Year Change", "prices", "cs_nat_yoy,cs_chi_yoy", "pct", ["National", "Chicago"], n.date, zero=True,
                    caption="This graph shows the year-over-year change in the seasonally adjusted national and Chicago indexes."),
        more=["#p-cs", "real prices and the price-to-rent ratio"], source="S&P Cotality Case-Shiller, via FRED")

def starts():
    a, s, p = (Obs("construction", c) for c in ("starts", "starts_1f", "permits"))
    return dict(title=f"Housing Starts {pick(a.chg, 'Increased', 'Decreased', 'Unchanged')} {'at' if a.chg == 0 else 'to'} {a.v / 1000:.3f} Million Annual Rate in {month(a.date)}",
        body=[f"Total housing starts were at a seasonally adjusted annual rate of **{k(a.v)}** in {month(a.date)}, {yoy((a.v / a.prior - 1) * 100)} from the prior month and {yoy((a.v / a.ago - 1) * 100)} from a year earlier.",
              f"Single-family starts were at a {k(s.v)} rate, and building permits at a {k(p.v)} rate."],
        chart=chart("Single-Family and Multifamily Housing Starts", "construction", "starts_1f,starts_5p", "k", ["Single-family", "5+ units"], a.date, zero=True,
                    caption="This graph shows single-family starts and starts in buildings with five or more units, in thousands at an annual rate."),
        more=["#p-starts", "permits and units under construction"], source="Census Bureau, via FRED")

def new_sales():
    a, m, p = (Obs("sales", c) for c in ("new_sales", "months_supply", "new_median_price"))
    return dict(title=f"New Home Sales {pick(a.chg, 'Increase', 'Decrease', 'Unchanged')} {'at' if a.chg == 0 else 'to'} {k(a.v)} Annual Rate in {month(a.date)}",
        body=[f"New home sales were at a seasonally adjusted annual rate of **{k(a.v)}** in {month(a.date)}, compared with {k(a.prior)} the month before and {k(a.ago)} a year earlier.",
              f"There were **{m.v:.1f} months** of supply at that pace, and the median price of a new home sold was ${p.v:,.0f}."],
        chart=chart("New Home Sales vs. Recessions", "sales", "new_sales", "k", ["New home sales, annual rate"], a.date, zero=True,
                    caption="This graph shows new home sales since 1963. The dashed line is the current sales rate."),
        more=["#p-nhs", "the months of supply graph"], source="Census Bureau, via FRED")

def existing_sales():
    a = Obs("sales", "existing_sales", 11)
    return dict(title=f"NAR: Existing-Home Sales {pick(a.chg, 'Increased', 'Decreased', 'Unchanged')} {'at' if a.chg == 0 else 'to'} {a.v:.2f} Million Annual Rate in {month(a.date)}",
        body=[f"Existing-home sales were at a seasonally adjusted annual rate of **{a.v:.2f} million** in {month(a.date)}, compared with {a.prior:.2f} million the month before."],
        chart=chart("Existing-Home Sales", "sales", "existing_sales", "m", ["Existing-home sales, annual rate"], a.date,
                    caption="NAR lets FRED publish only the latest 13 months or so. The y-axis doesn't start at zero."),
        more=["#p-ehs", "the existing-home sales post"], source="National Association of Realtors, via FRED")

def jobs():
    p, u, f, e = (Obs("labor", c) for c in ("payroll_chg", "unrate", "lfpr", "prime_epop"))
    n = round(p.v * 1000)
    return dict(title=f"{month(p.date)} Employment Report: {'+' if n > 0 else '−' if n < 0 else ''}{abs(n):,} Jobs, {u.v:.1f}% Unemployment Rate",
        body=[f"Payrolls {pick(n, 'rose', 'fell', 'were unchanged')}{f' by **{abs(n):,}**' if n else ''} in {month(p.date)}. The prior month now shows a {pick(p.prior, 'gain', 'loss', 'change')} of {abs(round(p.prior * 1000)):,}. The unemployment rate was **{u.v:.1f}%**, compared with {u.prior:.1f}% the month before.",
              f"The labor force participation rate was {f.v:.1f}%, and {e.v:.1f}% of people aged 25 to 54 had a job."],
        chart=chart("Monthly Change in Payroll Jobs", "labor", "payroll_chg", "k", ["Jobs added or lost, thousands"], p.date, draw="bar", years=3,
                    caption="This graph shows the jobs added or lost each month over the last three years."),
        more=["#p-jobs", "the unemployment and participation graphs"], source="Bureau of Labor Statistics, via FRED")

def cpi():
    a, c, s, r = (Obs("inflation", x) for x in ("cpi_yoy", "core_cpi_yoy", "shelter_yoy", "rent_yoy"))
    return dict(title=f"CPI {Yoy(a.v)} Year-over-Year in {month(a.date)}; Core CPI {Yoy(c.v)}",
        body=[f"Consumer prices were {yoy(a.v)} from a year earlier in {month(a.date)}, compared with {pct(a.prior)} the month before. Core CPI, which leaves out food and energy, was {yoy(c.v)}.",
              f"Shelter was {yoy(s.v)} and rent was {yoy(r.v)} from a year earlier."],
        chart=chart("Consumer Prices, Year-over-Year Change", "inflation", "cpi_yoy,core_cpi_yoy", "pct", ["CPI", "Core CPI"], a.date, zero=True,
                    caption="This graph shows the year-over-year change in CPI and core CPI since 1960."),
        more=["#p-cpi", "the rent and shelter graph"], source="Bureau of Labor Statistics, via FRED")

def pce():
    a, c = Obs("inflation", "pce_yoy"), Obs("inflation", "core_pce_yoy")
    return dict(title=f"PCE Prices {Yoy(a.v)} Year-over-Year in {month(a.date)}; Core PCE {Yoy(c.v)}",
        body=[f"The PCE price index was {yoy(a.v)} from a year earlier in {month(a.date)}, compared with {pct(a.prior)} the month before. Core PCE was {yoy(c.v)}, compared with {pct(c.prior)}. The Fed's inflation target is 2% on the PCE index."],
        chart=chart("PCE Prices, Year-over-Year Change", "inflation", "pce_yoy,core_pce_yoy", "pct", ["PCE", "Core PCE"], a.date, zero=True,
                    caption="This graph shows the year-over-year change in the PCE price index and its core measure."),
        more=["#p-cpi", "the CPI graphs"], source="Bureau of Economic Analysis, via FRED")

def retail():
    a, v = Obs("activity", "retail_yoy"), None
    return dict(title=f"Retail Sales {Yoy(a.v)} Year-over-Year in {month(a.date)}",
        body=[f"Retail and food service sales were {yoy(a.v)} from a year earlier in {month(a.date)}, compared with {pct(a.prior)} the month before. The figures aren't adjusted for inflation."],
        chart=chart("Retail Sales, Year-over-Year Change", "activity", "retail_yoy", "pct", ["Retail and food services"], a.date, zero=True,
                    caption="This graph shows the year-over-year change in retail and food service sales."),
        more=["#p-retail", "the vehicle sales graph"], source="Census Bureau, via FRED")

def gdp():
    a = Obs("quarterly", "gdp_growth", 4)
    return dict(title=f"{quarter(a.date)} GDP: Real Growth {'at' if a.v >= 0 else 'at −'}{' ' if a.v >= 0 else ''}{pct(a.v)} Annual Rate",
        body=[f"Real GDP {pick(a.v, 'grew', 'shrank', 'was flat')} at a **{pct(a.v)}** annual rate in {quarter(a.date)} {a.date[:4]}, after {pick(a.prior, 'growing', 'shrinking', 'holding')} at a {pct(a.prior)} rate the quarter before."],
        chart=chart("Real GDP Growth, Annualized", "quarterly", "gdp_growth", "pct", ["Quarterly growth, annual rate"], a.date, draw="bar", period="quarter", years=10,
                    caption="This graph shows real GDP growth each quarter over the last ten years."),
        more=["#p-gdp", "residential investment and delinquencies"], source="Bureau of Economic Analysis, via FRED")

def listings():
    a, ay, u, p, dm = (Obs("inventory", c) for c in ("chi_active", "chi_active_yoy", "us_active_yoy", "chi_list_price", "chi_dom"))
    return dict(title=f"Realtor.com: Chicago Active Listings {Yoy(ay.v)} Year-over-Year in {month(a.date)}",
        body=[f"There were **{a.v:,.0f}** active listings in the Chicago metro area in {month(a.date)}, {yoy(ay.v)} from a year earlier. Nationally, active listings were {yoy(u.v)}.",
              f"The median Chicago list price was ${p.v:,.0f}, compared with ${p.ago:,.0f} a year ago. The typical listing had been on the market for {dm.v:.0f} days, compared with {dm.ago:.0f}."],
        chart=chart("Chicago Active Listings by Year", "inventory", "chi_active", "int", [], a.date, draw="season",
                    caption="Each line is one calendar year. Inventory normally peaks in the second half of the year and falls in the winter."),
        more=["#p-inv", "list prices and days on market"], source="Realtor.com, via FRED")

def hoods():
    r = [x for x in rows("hoods_latest") if x.get("active_yoy") is not None]
    up, dn = max(r, key=lambda x: x["active_yoy"]), min(r, key=lambda x: x["active_yoy"])
    fast = min((x for x in r if x.get("dom") is not None), key=lambda x: x["dom"])
    date = r[0]["date"]
    n = sum(1 for x in r if x["active_yoy"] > 0)
    return dict(title=f"Chicago Neighborhoods: Listings Up in {n} of {len(r)} Areas in {month(date)}",
        body=[f"Active listings were up from a year earlier in {n} of the {len(r)} neighborhoods we track. {up['hood']} ({up['zip']}) was {yoy(up['active_yoy'])}, the highest, and {dn['hood']} ({dn['zip']}) was {yoy(dn['active_yoy'])}, the lowest.",
              f"Homes were moving fastest in {fast['hood']}, with a median of {fast['dom']:.0f} days on the market. These are small areas, so the numbers jump around from month to month."],
        more=["#p-hoods", "the full neighborhood table"], source="Realtor.com, by ZIP code")

# id, dataset, column whose newest date marks a new release, writer
RELEASES = [("jobs", "labor", "payroll_chg", jobs), ("cpi", "inflation", "cpi_yoy", cpi), ("pce", "inflation", "core_pce_yoy", pce),
            ("gdp", "quarterly", "gdp_growth", gdp), ("starts", "construction", "starts", starts), ("retail", "activity", "retail_yoy", retail),
            ("claims", "claims", "initial", claims), ("cs", "prices", "cs_nat_yoy", case_shiller), ("nhs", "sales", "new_sales", new_sales),
            ("ehs", "sales", "existing_sales", existing_sales), ("listings", "inventory", "chi_active", listings),
            ("hoods", "hoods_latest", "active", hoods), ("mortgage", "rates", "mtg30", mortgage)]


# ---------- calendar ----------
# FRED release id -> the name used here. Only releases this site's readers would care about.
WATCH = {180: "Weekly unemployment claims", 190: "Freddie Mac mortgage rates", 50: "Employment report", 10: "Consumer Price Index",
         54: "Personal income and PCE prices", 53: "GDP", 27: "Housing starts and permits", 97: "New home sales", 291: "Existing-home sales",
         199: "Case-Shiller house prices", 171: "FHFA house prices", 192: "Job openings (JOLTS)", 9: "Retail sales", 13: "Industrial production",
         46: "Producer prices", 194: "ADP private payrolls", 229: "Construction spending", 462: "Realtor.com inventory", 52: "Household net worth (Flow of Funds)"}
SHORT = {180: "Unemployment Claims", 190: "Mortgage Rates", 50: "Employment Report", 10: "CPI", 54: "Personal Income, PCE Prices", 27: "Housing Starts",
         97: "New Home Sales", 291: "Existing-Home Sales", 199: "Case-Shiller House Prices", 171: "FHFA House Prices", 192: "Job Openings", 9: "Retail Sales",
         13: "Industrial Production", 46: "Producer Prices", 194: "ADP Payrolls", 229: "Construction Spending", 462: "Realtor.com Inventory", 52: "Flow of Funds"}
IMPORTANT = [50, 10, 53, 54, 199, 291, 97, 27, 9, 180, 190, 192, 462, 171, 13, 46, 194, 229, 52]
# Second (decision) day of each meeting: federalreserve.gov/monetarypolicy/fomccalendars.htm. Add 2028 when it is confirmed.
FOMC = {"2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15", "2027-10-27", "2027-11-17"}

# bls.gov/schedule: FRED's calendar lists these only a little ahead of time
JOBS = {"2027-01-08", "2027-02-05", "2027-03-05", "2027-04-02", "2027-05-07", "2027-06-04", "2027-07-02", "2027-08-06", "2027-09-03", "2027-10-08", "2027-11-05", "2027-12-03"}
CPI = {"2027-01-13", "2027-02-11", "2027-03-10", "2027-04-13", "2027-05-12", "2027-06-10", "2027-07-14", "2027-08-11", "2027-09-14", "2027-10-14", "2027-11-10", "2027-12-10"}

def events(day):
    """[(minutes, time label, release id, name)] for one date, Chicago time, from FRED's release calendar."""
    page = get(f"https://fred.stlouisfed.org/releases/calendar?vs={day}&ve={day}")
    if 'id="release-dates-pager"' not in page:
        raise RuntimeError("FRED's release calendar page has changed")
    out, t = {}, None
    for m in re.finditer(r"\b(\d{1,2}:\d\d [ap]m)\b|/release\?rid=(\d+)\"", page):
        if m[1]:
            t = m[1]
        elif t and int(m[2]) in WATCH and int(m[2]) not in out:
            x = dt.datetime.strptime(t.upper(), "%I:%M %p")
            out[int(m[2])] = (x.hour * 60 + x.minute, t.upper(), int(m[2]), WATCH[int(m[2])])
    for rid, dates in ((50, JOBS), (10, CPI)):
        if day.isoformat() in dates and rid not in out:
            out[rid] = (450, "7:30 AM", rid, WATCH[rid])
    ev = list(out.values())
    if day.isoformat() in FOMC:
        ev.append((13 * 60, "1:00 PM", 0, "Fed interest rate decision"))
    return sorted(ev)

def tidy(t): return t.replace(":00 ", " ")

CAL_NOTE = "Times are Central and come from the FRED, BLS and Federal Reserve calendars, which can add or move dates."

def schedule():
    mon = DAY + dt.timedelta(days=2)
    items = []
    for i in range(5):
        d = mon + dt.timedelta(days=i)
        ev = events(d)
        items.append(f"**{d:%A}, {day_name(d)}:** " + ("; ".join(f"{e[3]} ({tidy(e[1])})" for e in ev) if ev else "nothing major scheduled yet") + ".")
    sun = DAY + dt.timedelta(days=1)
    return dict(title=f"Schedule for Week of {day_name(sun)}, {sun.year}", body=["Here are the housing and economic releases to watch this week."],
                list=items, note=CAL_NOTE, source="FRED, Bureau of Labor Statistics and Federal Reserve release calendars")


# ---------- evenings ----------
def markets(back):
    """Sentences on rates and markets; `back` is how many observations earlier to compare with."""
    out, word = [], "from the prior trading day" if back == 1 else "over the week"
    t10, t2, sp, vix = (fred_daily(s) for s in ("DGS10", "DGS2", "SP500", "VIXCLS"))
    m = Obs("rates", "mtg30", 52)
    def cmp(s, days):
        if days == 1: return s[-2][1]
        cut = (d_(s[-1][0]) - dt.timedelta(days=7)).isoformat()
        return [v for d, v in s if d <= cut][-1]
    c = t10[-1][1] - cmp(t10, back)
    out.append(f"The 10-year Treasury yield was **{t10[-1][1]:.2f}%** on {day_name(d_(t10[-1][0]))}, " +
               ("unchanged " if round(c, 2) == 0 else f"{'up' if c > 0 else 'down'} {pts(c)} ") + f"{word}. The 2-year was {t2[-1][1]:.2f}%. Freddie Mac's 30-year mortgage rate was last at {m.v:.2f}%.")
    s = (sp[-1][1] / cmp(sp, back) - 1) * 100
    out.append(f"The S&P 500 closed at **{sp[-1][1]:,.0f}** on {day_name(d_(sp[-1][0]))}, " +
               ("little changed " if abs(s) < 0.05 else f"{'up' if s > 0 else 'down'} {pct(s)} ") + f"{word}, and the VIX was at {vix[-1][1]:.1f}.")
    return out

def tomorrow():
    d = DAY + dt.timedelta(days=1)
    ev = events(d)
    top = sorted((e for e in ev), key=lambda e: -1 if e[2] == 0 else IMPORTANT.index(e[2]))[:3]
    names = ", ".join("Fed Decision" if e[2] == 0 else SHORT.get(e[2], e[3]) for e in top)
    return dict(title=f"{d:%A}: {names or 'No Major Releases'}", body=markets(1) + ([f"On the calendar for {d:%A}:"] if ev else [f"No major housing or economic releases are on the calendar for {d:%A}."]),
                list=[f"**{tidy(e[1])}:** {e[3]}" for e in ev], note=CAL_NOTE if ev else "",
                source="Federal Reserve, Freddie Mac, S&P and Cboe, via FRED")

def friday():
    m = Obs("rates", "mtg30", 52)
    return dict(title="The Week in Mortgage Rates and Markets", body=markets(5),
                chart=chart("Mortgage Rates and the 10-Year Treasury", "rates", "mtg30,t10", "pct", ["30-year fixed mortgage", "10-year Treasury"], m.date, period="week", years=5,
                            caption="This graph shows Freddie Mac's 30-year fixed rate and the 10-year Treasury yield over the last five years. The y-axis doesn't start at zero."),
                more=["#p-mtg", "the long-run mortgage rate graphs"], source="Federal Reserve, Freddie Mac, S&P and Cboe, via FRED")


# ---------- Sunday ----------
# Same indicators, directions and smallest moves that count as the page's own good/bad list (dash.draw('goodbad')).
INDICATORS = [("risk_weekly", "stlfsi", "Financial stress (St. Louis Fed)", -1, "{:.2f}", .05), ("risk_weekly", "nfci", "Financial conditions index (Chicago Fed)", -1, "{:.2f}", .02),
              ("risk_weekly", "vix", "The VIX", -1, "{:.1f}", 1), ("risk_weekly", "hy_spread", "The high-yield spread", -1, "{:.2f} points", .05),
              ("risk_weekly", "t10y2y", "The 10-year minus 2-year curve", 1, "{:.2f} points", .05), ("risk_weekly", "t10y3m", "The 10-year minus 3-month curve", 1, "{:.2f} points", .05),
              ("risk_weekly", "wei", "The Weekly Economic Index", 1, "{:.2f}", .1), ("risk_weekly", "sp500", "The S&P 500", 1, "{:,.0f}", None),
              ("claims", "initial_4wk", "Initial jobless claims (4-week average)", -1, "{:,.0f}", 2000), ("rates", "mtg30", "The 30-year mortgage rate", -1, "{:.2f}%", .05)]

def weighing():
    good, bad = [], []
    for ds, col, name, sign, f, least in INDICATORS:
        o = Obs(ds, col, 52)
        # Leave out anything that hasn't been updated in the last two weeks
        if (DAY - d_(o.date)).days > 14 or (abs(o.chg / o.prior) < .01 if least is None else abs(o.chg) < least):
            continue
        (good if o.chg * sign > 0 else bad).append(f"{name} {'rose' if o.chg > 0 else 'fell'} to **{minus(f.format(o.v))}** from {minus(f.format(o.prior))}.")
    s = Obs("risk_monthly", "sahm")
    lead = pick(len(good) - len(bad), "More indicators got better than worse this week.", "More indicators got worse than better this week.", "The week's indicators were evenly split.") if good or bad else "None of the indicators we follow moved much this week."
    return dict(title="Weighing the Week: The Good and the Bad",
        body=[lead, f"The Sahm rule recession indicator was at {minus(f'{s.v:.2f}')} points in {month(s.date)}. A reading of 0.50 or more has marked the start of past recessions."],
        good=good or ["Nothing this week."], bad=bad or ["Nothing this week."],
        chart=chart("Financial Stress Index", "risk_weekly", "stlfsi", "n2", ["St. Louis Fed stress index"], Obs("risk_weekly", "stlfsi", 52).date, period="week", years=20, zero=True,
                    caption="Zero is normal, and higher means more stress. The dashed line is the current reading."),
        more=["#p-week", "the full indicator snapshot"], note="Small moves are left out as noise.",
        source="Federal Reserve Banks of St. Louis, Chicago and New York, Treasury, Cboe, Freddie Mac and Department of Labor, via FRED")


# ---------- run ----------
def main():
    book = json.load(open(POSTS)) if os.path.exists(POSTS) else {"rows": [], "seen": {}}
    have = {p["id"] for p in book["rows"]}
    new, failed = [], []

    def add(kind, write):
        pid = f"{DAY.isoformat()}-{kind}"
        if pid in have:
            return True
        try:
            p = write()
        except Exception as e:  # one broken post must not stop the others
            failed.append(f"{pid}: {e!r}")
            return False
        have.add(pid)
        new.append({"id": pid, "day": DAY.isoformat(), "time": NOW.strftime("%-I:%M %p") if NOW.date() == DAY else "11:59 PM", **p})
        return True

    for kind, ds, col, write in RELEASES:
        newest = max(r["date"] for r in rows(ds) if r.get(col) is not None)
        if kind not in book["seen"]:
            book["seen"][kind] = newest          # first run: nothing to compare with
        elif newest > book["seen"][kind] and add(kind, write):
            book["seen"][kind] = newest
    if DAY.weekday() == 5:
        add("schedule", schedule)
    if DAY.weekday() == 6:
        add("weighing", weighing)
    if EVENING and DAY.weekday() == 4:
        add("friday", friday)
    elif EVENING and DAY.weekday() != 5:
        add("tomorrow", tomorrow)

    book["rows"] = new[::-1] + book["rows"]
    if new or not os.path.exists(POSTS):
        with open(POSTS, "w") as f:
            json.dump(book, f, separators=(",", ":"), ensure_ascii=False)
    for p in new:
        print("posted:", p["title"])
    if not new:
        print("no new posts")
    if failed:
        raise SystemExit("could not write: " + "; ".join(failed))

main()
