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

def series(name, col):
    return [(r["date"], float(r[col])) for r in rows(name) if r.get(col) is not None]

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
def signed(x): return f"{'+' if x > 0 else '−'}{abs(round(x, -3)):,.0f}"
def minus(t): return t.replace('-', '−')
def k(x): return f"{round(x * 1000):,}"


# ---------- context: how today's number compares with its own history ----------
def my(s): return f"{d_(s):%B %Y}"

def extreme(name, col, least=12):
    """'the highest since March 2023', if the latest value beats at least `least` observations before it; else ''."""
    o = series(name, col)
    v, before = o[-1][1], o[:-1][::-1]
    for word, beats in (("highest", lambda x: x < v), ("lowest", lambda x: x > v)):
        n = next((i for i, (_, x) in enumerate(before) if not beats(x)), len(before))
        if n == len(before):
            return f"the {word} in our data, which starts in {my(o[0][0])}"
        if n >= least:
            return f"the {word} since {my(before[n][0])}"
    return ""

def run(o, test):
    """How many observations in a row, ending with the latest, pass the test."""
    n = 0
    for x in reversed(o):
        if not test(x): break
        n += 1
    return n

def mean(xs): return sum(xs) / len(xs)
def year_avg(name, col, year): return mean([v for d, v in series(name, col) if d[:4] == str(year)])
def versus(v, base, word):
    """'12.3% below its 2019 average'"""
    c = (v / base - 1) * 100
    return f"about the same as {word}" if abs(c) < 0.5 else f"{pct(c)} {'above' if c > 0 else 'below'} {word}"
def gap(v, base): return f"{pct((v / base - 1) * 100)} {'above' if v >= base else 'below'}"
def payment(loan, rate, years=30):
    i, n = rate / 1200, years * 12
    return loan * i / (1 - (1 + i) ** -n)
def join(*parts): return " ".join(x for x in parts if x)


# ---------- release posts ----------
def chart(title, source, cols, fmt, legend, until, draw="line", period="month", years=0, caption="", zero=False):
    return dict(title=title, source=source, cols=cols, fmt=fmt, legend=legend, until=until, draw=draw,
                period=period, years=years, caption=caption, zero=zero)

def mortgage():
    a, b = Obs("rates", "mtg30", 52), Obs("rates", "mtg15", 52)
    s = Obs("rates", "spread", 52)
    return dict(title=f"Freddie Mac: 30-Year Mortgage Rate {pick(round(a.chg, 2), 'Increased', 'Decreased', 'Unchanged')} {'at' if round(a.chg, 2) == 0 else 'to'} {a.v:.2f}%",
        body=[f"Freddie Mac's weekly survey put the 30-year fixed rate at **{a.v:.2f}%** for the week of {day_name(d_(a.date))}, {moved(a.chg, pts)} the prior week. A year ago it averaged {a.ago:.2f}%.",
              f"The 15-year fixed rate averaged **{b.v:.2f}%**. The gap between the 30-year rate and the 10-year Treasury yield was {s.v:.2f} percentage points; it averaged {year_avg('rates', 'spread', 2019):.2f} in 2019. A wider gap means mortgage rates are high even compared with other long-term rates.",
              f"Here's what that means for a buyer: on a $300,000 loan, principal and interest at this week's rate come to **${payment(300000, a.v):,.0f} a month**. At the rate a year ago it was ${payment(300000, a.ago):,.0f}, a difference of ${abs(round(payment(300000, a.v)) - round(payment(300000, a.ago))):,} a month.",
              join(f"For the longer view, the 30-year rate has averaged {mean([v for _, v in series('rates', 'mtg30')]):.1f}% since 1971. It bottomed at {min(v for _, v in series('rates', 'mtg30')):.2f}% in {my(min(series('rates', 'mtg30'), key=lambda t: t[1])[0])}.",
                   f"This week's reading is {extreme('rates', 'mtg30', 26)}." if extreme('rates', 'mtg30', 26) else "")],
        chart=chart("30-Year Fixed Mortgage Rate", "rates", "mtg30", "pct2", ["30-year fixed"], a.date, period="week",
                    caption="This graph shows the Freddie Mac 30-year fixed rate since 1971. The dashed line is the current rate."),
        more=["#p-mtg", "all the mortgage rate graphs"], source="Freddie Mac Primary Mortgage Market Survey, via FRED")

def claims():
    a, m = Obs("claims", "initial", 52), Obs("claims", "initial_4wk", 52)
    return dict(title=f"Weekly Initial Unemployment Claims {pick(a.chg, 'Increase', 'Decrease', 'Unchanged')} {'at' if a.chg == 0 else 'to'} {a.v:,.0f}",
        body=[f"In the week ending {day_name(d_(a.date))}, seasonally adjusted initial claims were **{a.v:,.0f}**, {moved(a.chg, lambda x: f'{abs(x):,.0f}', 0)} the prior week's {a.prior:,.0f}.",
              f"The 4-week average, which smooths out the weekly noise, was **{m.v:,.0f}**, {moved(m.chg, lambda x: f'{abs(x):,.0f}', 0)} the week before.",
              join(f"Claims are the quickest read on layoffs. The 4-week average is {versus(m.v, year_avg('claims', 'initial_4wk', 2019), 'its 2019 average')} of {year_avg('claims', 'initial_4wk', 2019):,.0f}, when the job market was strong.",
                   f"It's {extreme('claims', 'initial_4wk', 26)}." if extreme('claims', 'initial_4wk', 26) else ""),
              f"People who lose a job early in a downturn show up here first. People who can't find a new one show up in continued claims, which were at {series('claims', 'continued')[-1][1]:,.0f} in the latest week available."],
        chart=chart("Initial Unemployment Claims, 4-Week Average", "claims", "initial_4wk", "int", ["4-week average"], a.date, period="week", years=5, zero=True,
                    caption="This graph shows the 4-week average of initial claims over the last five years. The dashed line is the current average."),
        more=["#p-claims", "the long-run claims graph"], source="Department of Labor, via FRED")

def case_shiller():
    n, c, t = Obs("prices", "cs_nat_yoy"), Obs("prices", "cs_chi_yoy"), Obs("prices", "cs_20_yoy")
    both = [(x["cs_chi_yoy"], x["cs_nat_yoy"]) for x in rows("prices") if x.get("cs_chi_yoy") is not None and x.get("cs_nat_yoy") is not None]
    ahead = run(both, lambda x: x[0] > x[1])
    slow = run(list(zip(series("prices", "cs_chi_yoy")[1:], series("prices", "cs_chi_yoy"))), lambda x: x[0][1] < x[1][1])
    return dict(title=f"Case-Shiller: Chicago Home Prices {Yoy(c.v)} Year-over-Year in {month(n.date)}; National Index {Yoy(n.v)}",
        body=[f"The Case-Shiller Chicago index was {yoy(c.v)} from a year earlier in {month(n.date)}, compared with a {pct(c.prior)} {pick(c.prior, 'gain', 'decline', 'change')} the month before. The national index was {yoy(n.v)}, and the 20-city composite was {yoy(t.v)}.",
              f"Case-Shiller is a 3-month average, so the {month(n.date)} report covers sales that closed over the three months through {month(n.date)}. It tells you where prices were, more than where they are today.",
              join(f"Chicago has now outpaced the national index for {ahead} months in a row." if ahead > 2 else "",
                   f"Chicago's annual gain has slowed for {slow} straight months." if slow > 2 else "",
                   f"The national gain is {extreme('prices', 'cs_nat_yoy')}." if extreme('prices', 'cs_nat_yoy') else "",
                   f"For comparison, Chicago prices rose {mean([v for d, v in series('prices', 'cs_chi_yoy') if '2015' <= d < '2020']):.1f}% a year on average from 2015 through 2019, and the national index rose {mean([v for d, v in series('prices', 'cs_nat_yoy') if '2015' <= d < '2020']):.1f}%.")],
        chart=chart("Case-Shiller House Price Indexes, Year-over-Year Change", "prices", "cs_nat_yoy,cs_chi_yoy", "pct", ["National", "Chicago"], n.date, zero=True,
                    caption="This graph shows the year-over-year change in the seasonally adjusted national and Chicago indexes."),
        more=["#p-cs", "real prices and the price-to-rent ratio"], source="S&P Cotality Case-Shiller, via FRED")

def starts():
    a, s, p = (Obs("construction", c) for c in ("starts", "starts_1f", "permits"))
    return dict(title=f"Housing Starts {pick(a.chg, 'Increased', 'Decreased', 'Unchanged')} {'at' if a.chg == 0 else 'to'} {a.v / 1000:.3f} Million Annual Rate in {month(a.date)}",
        body=[f"Total housing starts were at a seasonally adjusted annual rate of **{k(a.v)}** in {month(a.date)}, {yoy((a.v / a.prior - 1) * 100)} from the prior month and {yoy((a.v / a.ago - 1) * 100)} from a year earlier.",
              f"Single-family starts were at a {k(s.v)} rate, and building permits at a {k(p.v)} rate.",
              join(f"Starts swing a lot from month to month, so the comparison with a normal year helps: total starts are {versus(a.v, year_avg('construction', 'starts', 2019), 'their 2019 average')}, and single-family starts are {versus(s.v, year_avg('construction', 'starts_1f', 2019), 'theirs')}.",
                   f"Single-family starts are {extreme('construction', 'starts_1f')}." if extreme('construction', 'starts_1f') else ""),
              f"Permits come before starts, and starts come before finished homes, so this is an early look at future supply. There were {Obs('construction', 'under_constr').v * 1000:,.0f} homes under construction, {yoy((Obs('construction', 'under_constr').v / Obs('construction', 'under_constr').ago - 1) * 100)} from a year ago."],
        chart=chart("Single-Family and Multifamily Housing Starts", "construction", "starts_1f,starts_5p", "k", ["Single-family", "5+ units"], a.date, zero=True,
                    caption="This graph shows single-family starts and starts in buildings with five or more units, in thousands at an annual rate."),
        more=["#p-starts", "permits and units under construction"], source="Census Bureau, via FRED")

def new_sales():
    a, m, p = (Obs("sales", c) for c in ("new_sales", "months_supply", "new_median_price"))
    return dict(title=f"New Home Sales {pick(a.chg, 'Increase', 'Decrease', 'Unchanged')} {'at' if a.chg == 0 else 'to'} {k(a.v)} Annual Rate in {month(a.date)}",
        body=[f"New home sales were at a seasonally adjusted annual rate of **{k(a.v)}** in {month(a.date)}, compared with {k(a.prior)} the month before and {k(a.ago)} a year earlier.",
              f"There were **{m.v:.1f} months** of supply at that pace, and the median price of a new home sold was ${p.v:,.0f}, {yoy((p.v / p.ago - 1) * 100)} from a year earlier.",
              join(f"About six months of supply is usually considered normal, so {m.v:.1f} months is {pick(m.v - 6.5, 'a lot of homes for the current pace of sales', 'on the lean side', 'close to normal') if not 5.5 <= m.v <= 6.5 else 'close to normal'}.",
                   f"It's {extreme('sales', 'months_supply')}." if extreme('sales', 'months_supply') else ""),
              join(f"The sales pace is {versus(a.v, year_avg('sales', 'new_sales', 2019), 'its 2019 average')}, and it peaked at {k(max(v for _, v in series('sales', 'new_sales')))} in {my(max(series('sales', 'new_sales'), key=lambda t: t[1])[0])}.",
                   "New home sales have often fallen before recessions, which is why this graph is worth watching. Monthly numbers are noisy and often revised.")],
        chart=chart("New Home Sales vs. Recessions", "sales", "new_sales", "k", ["New home sales, annual rate"], a.date, zero=True,
                    caption="This graph shows new home sales since 1963. The dashed line is the current sales rate."),
        more=["#p-nhs", "the months of supply graph"], source="Census Bureau, via FRED")

def existing_sales():
    a = Obs("sales", "existing_sales", 11)
    return dict(title=f"NAR: Existing-Home Sales {pick(a.chg, 'Increased', 'Decreased', 'Unchanged')} {'at' if a.chg == 0 else 'to'} {a.v:.2f} Million Annual Rate in {month(a.date)}",
        body=[f"Existing-home sales were at a seasonally adjusted annual rate of **{a.v:.2f} million** in {month(a.date)}, compared with {a.prior:.2f} million the month before.",
              join("Sales are counted at closing, so this month's number mostly reflects contracts signed a month or two earlier, at the mortgage rates of that time.",
                   f"It's the {'lowest' if a.v == min(v for _, v in series('sales', 'existing_sales')) else 'highest'} of the {len(series('sales', 'existing_sales'))} months FRED publishes." if a.v in (min(v for _, v in series('sales', 'existing_sales')), max(v for _, v in series('sales', 'existing_sales'))) else "")],
        chart=chart("Existing-Home Sales", "sales", "existing_sales", "m", ["Existing-home sales, annual rate"], a.date,
                    caption="NAR lets FRED publish only the latest 13 months or so. The y-axis doesn't start at zero."),
        more=["#p-ehs", "the existing-home sales post"], source="National Association of Realtors, via FRED")

def jobs():
    p, u, f, e = (Obs("labor", c) for c in ("payroll_chg", "unrate", "lfpr", "prime_epop"))
    n = round(p.v * 1000)
    return dict(title=f"{month(p.date)} Employment Report: {'+' if n > 0 else '−' if n < 0 else ''}{abs(n):,} Jobs, {u.v:.1f}% Unemployment Rate",
        body=[f"Payrolls {pick(n, 'rose', 'fell', 'were unchanged')}{f' by **{abs(n):,}**' if n else ''} in {month(p.date)}. The prior month now shows a {pick(p.prior, 'gain', 'loss', 'change')} of {abs(round(p.prior * 1000)):,}. The unemployment rate was **{u.v:.1f}%**, compared with {u.prior:.1f}% the month before.",
              f"The labor force participation rate was {f.v:.1f}%, and {e.v:.1f}% of people aged 25 to 54 had a job. That last number leaves out most students and retirees, so it's a cleaner read on the job market than the headline rate. It averaged {year_avg('labor', 'prime_epop', 2019):.1f}% in 2019.",
              f"One month of payrolls is noisy. Over the last three months the average was {signed(mean([v for _, v in series('labor', 'payroll_chg')[-3:]]) * 1000)} a month, and over the last twelve it was {signed(mean([v for _, v in series('labor', 'payroll_chg')[-12:]]) * 1000)}. The unemployment rate was {u.ago:.1f}% a year ago." if u.ago else ""],
        chart=chart("Monthly Change in Payroll Jobs", "labor", "payroll_chg", "k", ["Jobs added or lost, thousands"], p.date, draw="bar", years=3,
                    caption="This graph shows the jobs added or lost each month over the last three years."),
        more=["#p-jobs", "the unemployment and participation graphs"], source="Bureau of Labor Statistics, via FRED")

def cpi():
    a, c, s, r = (Obs("inflation", x) for x in ("cpi_yoy", "core_cpi_yoy", "shelter_yoy", "rent_yoy"))
    return dict(title=f"CPI {Yoy(a.v)} Year-over-Year in {month(a.date)}; Core CPI {Yoy(c.v)}",
        body=[f"Consumer prices were {yoy(a.v)} from a year earlier in {month(a.date)}, compared with {pct(a.prior)} the month before. Core CPI, which leaves out food and energy, was {yoy(c.v)}.",
              f"Shelter was {yoy(s.v)} and rent was {yoy(r.v)} from a year earlier. Shelter is the biggest piece of the CPI, and it trails the rents landlords are asking today because most leases reset once a year.",
              join(f"Core CPI is {extreme('inflation', 'core_cpi_yoy')}." if extreme('inflation', 'core_cpi_yoy') else "",
                   f"Before the pandemic, CPI inflation averaged {mean([v for d, v in series('inflation', 'cpi_yoy') if '2015' <= d < '2020']):.1f}% from 2015 through 2019.",
                   "It matters for housing because inflation feeds into long-term rates, and mortgage rates follow those.")],
        chart=chart("Consumer Prices, Year-over-Year Change", "inflation", "cpi_yoy,core_cpi_yoy", "pct", ["CPI", "Core CPI"], a.date, zero=True,
                    caption="This graph shows the year-over-year change in CPI and core CPI since 1960."),
        more=["#p-cpi", "the rent and shelter graph"], source="Bureau of Labor Statistics, via FRED")

def pce():
    a, c = Obs("inflation", "pce_yoy"), Obs("inflation", "core_pce_yoy")
    return dict(title=f"PCE Prices {Yoy(a.v)} Year-over-Year in {month(a.date)}; Core PCE {Yoy(c.v)}",
        body=[f"The PCE price index was {yoy(a.v)} from a year earlier in {month(a.date)}, compared with {pct(a.prior)} the month before. Core PCE was {yoy(c.v)}, compared with {pct(c.prior)}. The Fed's inflation target is 2% on the PCE index.",
              f"PCE inflation has been above 2% for {run(series('inflation', 'pce_yoy'), lambda t: t[1] > 2)} months in a row, going back to {my(series('inflation', 'pce_yoy')[-run(series('inflation', 'pce_yoy'), lambda t: t[1] > 2)][0])}. The Fed watches core most closely because food and energy prices jump around." if run(series('inflation', 'pce_yoy'), lambda t: t[1] > 2) > 2 else "The Fed watches core most closely because food and energy prices jump around."],
        chart=chart("PCE Prices, Year-over-Year Change", "inflation", "pce_yoy,core_pce_yoy", "pct", ["PCE", "Core PCE"], a.date, zero=True,
                    caption="This graph shows the year-over-year change in the PCE price index and its core measure."),
        more=["#p-cpi", "the CPI graphs"], source="Bureau of Economic Analysis, via FRED")

def retail():
    a, v = Obs("activity", "retail_yoy"), None
    return dict(title=f"Retail Sales {Yoy(a.v)} Year-over-Year in {month(a.date)}",
        body=[f"Retail and food service sales were {yoy(a.v)} from a year earlier in {month(a.date)}, compared with {pct(a.prior)} the month before. The figures aren't adjusted for inflation.",
              retail_real(a)],
        chart=chart("Retail Sales, Year-over-Year Change", "activity", "retail_yoy", "pct", ["Retail and food services"], a.date, zero=True,
                    caption="This graph shows the year-over-year change in retail and food service sales."),
        more=["#p-retail", "the vehicle sales graph"], source="Census Bureau, via FRED")

def retail_real(a):
    c = dict(series("inflation", "cpi_yoy")).get(a.date)
    if c is None: return "Some of any increase is higher prices, not more goods."
    return (f"Consumer prices were {yoy(c)} over the same period, so higher prices explain about {abs(c):.1f} points of the increase, and people buying more explains the other {a.v - c:.1f}." if a.v > c > 0
            else f"Consumer prices were {yoy(c)} over the same period, so after inflation people bought less than a year ago." if a.v < c else "")

def gdp():
    a = Obs("quarterly", "gdp_growth", 4)
    return dict(title=f"{quarter(a.date)} GDP: Real Growth {'at' if a.v >= 0 else 'at −'}{' ' if a.v >= 0 else ''}{pct(a.v)} Annual Rate",
        body=[f"Real GDP {pick(a.v, 'grew', 'shrank', 'was flat')} at a **{pct(a.v)}** annual rate in {quarter(a.date)} {a.date[:4]}, after {pick(a.prior, 'growing', 'shrinking', 'holding')} at a {pct(a.prior)} rate the quarter before.",
              f"Quarterly growth jumps around, so the average of the last four quarters, {minus(f'{mean([v for _, v in series("quarterly", "gdp_growth")[-4:]]):.1f}')}%, is a steadier guide. It was {year_avg('quarterly', 'gdp_growth', 2019):.1f}% in 2019.",
              f"Home building and other residential investment made up {Obs('quarterly', 'resinv_gdp', 4).v:.1f}% of the economy. It has averaged {mean([v for _, v in series('quarterly', 'resinv_gdp')]):.1f}% since {series('quarterly', 'resinv_gdp')[0][0][:4]}. Housing is a small share, but it has usually turned down before the rest of the economy."],
        chart=chart("Real GDP Growth, Annualized", "quarterly", "gdp_growth", "pct", ["Quarterly growth, annual rate"], a.date, draw="bar", period="quarter", years=10,
                    caption="This graph shows real GDP growth each quarter over the last ten years."),
        more=["#p-gdp", "residential investment and delinquencies"], source="Bureau of Economic Analysis, via FRED")

def listings():
    a, ay, u, p, dm = (Obs("inventory", c) for c in ("chi_active", "chi_active_yoy", "us_active_yoy", "chi_list_price", "chi_dom"))
    return dict(title=f"Realtor.com: Chicago Active Listings {Yoy(ay.v)} Year-over-Year in {month(a.date)}",
        body=[f"There were **{a.v:,.0f}** active listings in the Chicago metro area in {month(a.date)}, {yoy(ay.v)} from a year earlier. Nationally, active listings were {yoy(u.v)}.",
              f"The median Chicago list price was ${p.v:,.0f}, compared with ${p.ago:,.0f} a year ago. The typical listing had been on the market for {dm.v:.0f} days, compared with {dm.ago:.0f}.",
              versus_2019(a)],
        chart=chart("Chicago Active Listings by Year", "inventory", "chi_active", "int", [], a.date, draw="season",
                    caption="Each line is one calendar year. Inventory normally peaks in the second half of the year and falls in the winter."),
        more=["#p-inv", "list prices and days on market"], source="Realtor.com, via FRED")

def versus_2019(a):
    c, u = dict(series("inventory", "chi_active")), dict(series("inventory", "us_active"))
    d = "2019" + a.date[4:]
    return (f"The better comparison is with a normal year. In {my(d)} the Chicago area had {c[d]:,.0f} active listings, so today's inventory is **{gap(a.v, c[d])}** that level. Nationally, inventory is {gap(u[a.date], u[d])} {my(d)}. "
            f"{'When fewer homes are for sale, buyers compete harder and prices tend to hold up, which helps explain why Chicago prices have been stronger than the national average.' if a.v / c[d] < u[a.date] / u[d] and Obs('prices', 'cs_chi_yoy').v > Obs('prices', 'cs_nat_yoy').v else 'Inventory usually tells you where prices are headed before the price reports do.'}")

def real_prices():
    o = {c: series("prices", c) for c in ("real_nat", "real_chi", "price_rent", "cs_nat", "cs_chi")}
    now = o["real_nat"][-1][0]
    peak = {c: max(o[c], key=lambda t: t[1]) for c in o}
    n, c, pr = (o[x][-1][1] for x in ("real_nat", "real_chi", "price_rent"))
    bubble = max((t for t in o["real_nat"] if t[0] < "2010"), key=lambda t: t[1])
    low = min((t for t in o["real_chi"] if t[0] > "2008"), key=lambda t: t[1])
    months = lambda a, b: (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])
    def ago(d):
        y, m = divmod(months(d, now), 12)
        return " and ".join(x for x in (f"{y} year{'s' * (y != 1)}" if y else "", f"{m} month{'s' * (m != 1)}" if m else "") if x) or "this month"
    # CPI growth since Chicago's peak, recovered from the nominal and real indexes
    nom = dict(o["cs_chi"])
    cp = peak["real_chi"][0]
    cpi = (nom[now] / nom[cp]) / (c / dict(o["real_chi"])[cp])
    recent = extreme("prices", "real_chi", 24) or (lambda t: f"just under their recent high in {my(t[0])}" if c / t[1] > .98 else "")(max((t for t in o["real_chi"] if t[0] > "2012"), key=lambda t: t[1]))
    def vs_peak(col, v):
        return "At a Record High" if v >= peak[col][1] else f"{pct((v / peak[col][1] - 1) * 100)} Below {peak[col][0][:4]} Peak"
    return dict(title=f"Real House Prices: National {vs_peak('real_nat', n)}; Chicago {vs_peak('real_chi', c)}",
        body=[f"The usual house price charts show prices near record highs. Take out inflation and the picture changes, especially in Chicago. After inflation, national prices in {month(now)} were **{gap(n, peak['real_nat'][1])}** their {my(peak['real_nat'][0])} peak, and Chicago prices were **{gap(c, peak['real_chi'][1])}** theirs, which was in {my(cp)}.",
              chart("Real House Prices", "prices", "real_nat,real_chi", "idx", ["National", "Chicago"], now,
                    caption="This graph shows the Case-Shiller national and Chicago indexes divided by the Consumer Price Index, with January 2000 set to 100. Both are seasonally adjusted."),
              f"Here's why inflation matters. Consumer prices are up {pct((cpi - 1) * 100, 0)} since Chicago's peak. A Chicago home worth $300,000 in {my(cp)} would need to be worth about **${round(300000 * cpi, -3):,.0f}** today just to keep up. If it followed the Chicago index, it's worth about ${round(300000 * nom[now] / nom[cp], -3):,.0f}.",
              join(f"Nationally, real prices are {gap(n, bubble[1])} the top of the housing bubble in {my(bubble[0])}. Chicago never got back there.",
                   f"But Chicago has been catching up: real prices here are up {pct((c / low[1] - 1) * 100, 0)} from their low in {my(low[0])}" + (f", and they're {recent}." if recent else ".")) if c < peak["real_chi"][1] else f"Nationally, real prices are {gap(n, bubble[1])} the top of the housing bubble in {my(bubble[0])}.",
              f"After a big run-up, real prices have taken a long time to reach a new high. It has been {ago(peak['real_nat'][0])} since the national peak and {ago(cp)} since Chicago's. Prices don't have to fall for that to happen. They only have to rise more slowly than everything else." if n < peak["real_nat"][1] else "",
              chart("House Prices, Not Adjusted for Inflation", "prices", "cs_nat,cs_chi", "idx", ["National", "Chicago"], now,
                    caption="These are the same two indexes as reported, before taking out inflation. January 2000 is 100."),
              f"Another way to check is to compare prices with rents. The national price-to-rent ratio was {gap(pr, peak['price_rent'][1])} its {my(peak['price_rent'][0])} peak, and {gap(pr, mean([v for d, v in o['price_rent'] if '2015' <= d < '2020']))} its average from 2015 through 2019. " + ("Rents have been catching up with prices, but buying is still expensive relative to renting by that measure." if pr < peak["price_rent"][1] and pr > mean([v for d, v in o["price_rent"] if "2015" <= d < "2020"]) else ""),
              chart("Price-to-Rent Ratio", "prices", "price_rent", "idx", ["National"], now,
                    caption="This graph shows the national Case-Shiller index divided by owners' equivalent rent, with January 2000 set to 100.")],
        more=["#p-cs", "all the Case-Shiller graphs"], source="S&P Cotality Case-Shiller and Bureau of Labor Statistics, via FRED")

def all_hoods(date, n):
    def total(d):
        v = [x["active"] for x in rows("hoods") if x["date"] == d and x.get("active") is not None]
        return sum(v) if len(v) == n else None
    now, ago, y19 = (total(f"{y}{date[4:]}") for y in (int(date[:4]), int(date[:4]) - 1, 2019))
    if not (now and ago): return ""
    return (f"Added together, the {n} areas had **{now:,.0f}** active listings, compared with {ago:,.0f} a year earlier" +
            (f" and {y19:,.0f} in {my('2019' + date[4:])}. That's {gap(now, y19)} the level before the pandemic, so buyers in these neighborhoods have {'far fewer' if now < y19 * .7 else 'fewer' if now < y19 else 'more'} homes to choose from." if y19 else "."))

def hoods():
    r = [x for x in rows("hoods_latest") if x.get("active_yoy") is not None]
    up, dn = max(r, key=lambda x: x["active_yoy"]), min(r, key=lambda x: x["active_yoy"])
    fast = min((x for x in r if x.get("dom") is not None), key=lambda x: x["dom"])
    date = r[0]["date"]
    n = sum(1 for x in r if x["active_yoy"] > 0)
    return dict(title=f"Chicago Neighborhoods: Listings Up in {n} of {len(r)} Areas in {month(date)}",
        body=[f"Active listings were up from a year earlier in {n} of the {len(r)} neighborhoods we track. {up['hood']} ({up['zip']}) was {yoy(up['active_yoy'])}, the highest, and {dn['hood']} ({dn['zip']}) was {yoy(dn['active_yoy'])}, the lowest.",
              f"Homes were moving fastest in {fast['hood']}, with a median of {fast['dom']:.0f} days on the market. These are small areas, so the numbers jump around from month to month.",
              all_hoods(date, len(r))],
        more=["#p-hoods", "the full neighborhood table"], source="Realtor.com, by ZIP code")

# id, dataset, column whose newest date marks a new release, writer
RELEASES = [("jobs", "labor", "payroll_chg", jobs), ("cpi", "inflation", "cpi_yoy", cpi), ("pce", "inflation", "core_pce_yoy", pce),
            ("gdp", "quarterly", "gdp_growth", gdp), ("starts", "construction", "starts", starts), ("retail", "activity", "retail_yoy", retail),
            ("claims", "claims", "initial", claims), ("real", "prices", "real_nat", real_prices), ("cs", "prices", "cs_nat_yoy", case_shiller), ("nhs", "sales", "new_sales", new_sales),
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
        p["body"] = [x for x in p["body"] if x]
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
