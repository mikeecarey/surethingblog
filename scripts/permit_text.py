"""How many homes a Chicago building permit adds or removes, read from its description.

The city fills in its own count (residential_unit_change) about a quarter after a permit is issued, so these
cover the newest permits until then. Shared by heatmap_chicago.py and building.py. To check them against every
permit the city has counted since 2024:  python3 scripts/permit_text.py
"""
import re

WORDS = {w: i + 1 for i, w in enumerate("ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE THIRTEEN FOURTEEN FIFTEEN SIXTEEN SEVENTEEN EIGHTEEN NINETEEN".split())}
TENS = {w: (i + 2) * 10 for i, w in enumerate("TWENTY THIRTY FORTY FIFTY SIXTY SEVENTY EIGHTY NINETY".split())}
WORDS.update(TENS)
N = r"(?<![\d'$#.,])\(?(\d{1,3}|" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")\)?(?: ?\(\d+\))? ?"
num = lambda s: int(s) if s.isdigit() else WORDS[s]
OF = r"(?:NEW |TOTAL |RESIDENTIAL |RENTAL |CONDO\w* |AFFOR\w* |HOUSING |FAMILY |SENIOR |APARTMENT |STANDARD |MARKET RATE )*"
HOMES = OF + r"(?:DWEL+I?N?G|DWEELING|D\.? ?U\b|DUS\b|UNI?T|APARTMENT|RESIDENCES\b)"
PART = r"(?:CAISSON|FOUNDATION|EXCAVATION|SUB ?STRUCTURE|SUPER ?STRUCTURE|GRADE BEAM)S?\b"
SKIP = (r"REVISION TO|REVISE|AMENDMENT TO|REINSTATE|CHANGE OF CONTRACTOR|\bTENTS?\b|CANOP(?:Y|IES) ONLY|BUILD ?OUT OF|INITIAL (?:INTERIOR )?(?:TENANT )?(?:BUILD|RENO)|LANDLORD|"
        + PART + r".{0,45}\b(?:ONLY|PERMIT FOR|PERMIT THROUGH)|^.{0,40}INSTALL CAISSON|REMODEL OF EXIST|ALTERATIONS? TO (?:AN )?EXIST")

def tidy(text):
    t = re.sub(r"[\s\-–/&]+", " ", str(text).upper())
    t = re.sub(r"\bONE HUNDRED (?:AND )?(" + "|".join(WORDS) + r")\b", lambda m: str(100 + WORDS[m[1]]), t)
    t = re.sub(r"\b(" + "|".join(TENS) + r") (ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE)\b", lambda m: str(TENS[m[1]] + WORDS[m[2]]), t)
    # "caissons only permit under 101020328" points at an earlier permit; it doesn't make this one foundation-only
    t = re.sub(r"(?:\b(?:PRIOR|PERMIT|FOR|UPON|SEPARATE|AND|PREVIOUSLY|APPROVED) ){0,5}" + PART + r"[^.;]{0,60}?(?:UNDER|PERMIT|APPLICATION|#)[ #:A-Z]{0,30}\d{8,9}", " ", t)
    return re.sub(r"(?:EXISTING|CURRENT|EXIST\.?) (?:USE|OCC\w*)", " ", t)

def new_homes(text):
    """Homes in a new building. 0 = adds none, None = can't tell."""
    t = tidy(text)
    if re.search(SKIP, t): return 0
    coach = re.search(r"COACH HOUSE|\bA\.?D\.?U\b|(?:ADDITIONAL|ACCESSORY) DWELLING UNIT", t)
    if re.search(r"(?:GARAGE|PORCH|DECK|DEMOLITION).*\bEXIST", t[:400]) and not re.search(r"DWELLING UNITS? .{0,60}(?:BUILDING|RESIDENCE).*GARAGE|SINGLE FAM.*GARAGE|FULL BUILDING PERMIT|NEW CONSTRUCTION OF (?:A )?\d+ STORY", t):
        return 1 if coach and not re.search(r"EXIST\w*\.? (?:REAR )?COACH", t) else 0
    each = [num(a) for a in re.findall(N + r"(?:EFFICIENCY |AFFORDABLE |STANDARD )*(?:(?:EFFICIENCY|DWELLING|RESIDENTIAL|APARTMENT|TOTAL|D\.? ?U\b)|UNITS?\b)", t)]
    if "EFFICIENCY" in t and len(each) > 1:
        first = each[0]
        if re.search(r"\bINCL\w*\.? \(?\d+\)? EFFIC|UNITS? \(\d+ EFFIC\w*\)", t) or sum(each[1:]) == first or first in (each[1] + sum(each[2:3]),): return first
        return sum(each)
    for p in (N + HOMES, N + r"(?:NEW )?(?:\d STORY )?(?:TOWN ?HO|ROW ?HO)", N + r"(?:FLATS?\b|FAMILY)", r"\b(?:DU|UNITS) ?[:=] ?(\d+)"):
        m = re.search(p, t)
        if m: return num(m.group(1))
    if coach or re.search(r"SINGLE FAM|\bS\.?F\.?[RH]\b|SINGLE (?:UNIT )?RESIDENCE|FAMILY (?:RESIDENCE|HOME)|STORY.{0,40}(?<!UNIT )(?<!FAMILY )RESIDENCE\b", t): return 1
    return None if re.search(r"RESIDEN|DWELLING|APARTMENT|CONDO|MIXED USE", t) else 0

def converted_homes(text):
    """Homes gained (or lost, below 0) by altering an existing building."""
    t = tidy(text)
    if re.search(r"REVISION TO|REINSTATE|CHANGE OF CONTRACTOR", t): return 0
    unit = r"(?:EXISTING |RESIDENTIAL |RENTAL |LEGAL |DWELLING )*(?:UNITS?\b|D\.? ?U\b\.?S?|DUS\b|FLATS?\b|DWELLINGS?\b|FAMILY|APARTMENTS?\b|RESIDENTIAL\b)"
    gone = re.search(r"DE ?CONVERT|DE ?CONVERSION", t)
    m = re.search(r"(?:FROM|CONVER\w+|CHANGE|INCREASE)\b[^.]{0,60}?" + N + unit + r"?[^.\d]{0,60}?\b(?:IN ?TO|TO)\b (?:A |AN )?" + N + unit, t)
    if m:
        d = num(m[2]) - num(m[1])
        return d if abs(d) <= 60 else 0
    if re.search(r"\b(?:IN ?TO|TO|BACK TO)\b (?:A |AN )?(?:NEW )?(?:SINGLE FAM|S\.?F\.?[RH]\b|SINGLE RESID)", t) and (gone or re.search(r"CONVER|CHANGE", t)):
        m = re.search(N + unit, t)
        return 1 - num(m[1]) if m and 1 < num(m[1]) < 10 else -1
    if gone: return -1
    if re.search(r"CONVER|REUSE|CHANGE (?:OF|IN) (?:USE|OCC)|CHANGE OCC|ESTABLISH|STORY ADDITION|TO CREATE", t) and not re.search(r"NO WORK TO|NO CHANGE|NO ADDITIONAL|TO (?:A )?HOTEL|DEMOLITION FOR", t):
        kinds = re.search(N + r"DWELLING UNITS? (?:AND )?" + N + r"EFFICIENCY", t)
        if kinds: return num(kinds[1]) + num(kinds[2])
        m = re.search(N + r"(?:NEW |TOTAL )*" + HOMES, t)
        if m and not re.search(r"\bEXIST\w*\.? [^.]{0,45}$", t[:m.start()]) and (num(m[1]) <= 20 or re.search(r"\bDDS\b|DIRECT DEV", t)) and (num(m[1]) > 3 or re.search(r"OFFICE|SCHOOL|COMMERCIAL|RETAIL|STORE|WAREHOUSE|BUSINESS|CHURCH|ASSEMBLY", t)): return num(m[1])
    m = re.search(r"(?:ADD\w*|ADDITION OF|CREATE|LEGALIZE|LEGALIZING|PROPOSED|NEW)\b (?:OF )?" + N + r"(?:NEW |BASEMENT |ADDITIONAL |GARDEN )*(?:DWELLING |RESIDENTIAL |APARTMENT )?(?:A\.?D\.?U|D\.? ?U\b|UNIT)", t) or re.search(N + r"(?:NEW |ADDITIONAL )(?:BASEMENT |GARDEN )*(?:A\.?D\.?U|D\.? ?U\b|DWELLING UNIT)", t)
    if m: return num(m[1]) if num(m[1]) <= 20 else 0
    return 1 if re.search(r"\bA\.?D\.?U\b|(?:NEW|ADD\w*|ADDITIONAL|ACCESSORY) (?:BASEMENT |GARDEN )?(?:DWELLING )?UNIT\b", t) else 0

def torn_down(text):
    """Homes in a building being demolished. Permits since October 2026 state it; older wording is read by building type."""
    t = tidy(text)
    m = re.search(r"(\d+) RESIDENTIAL UNIT", t)
    if m: return int(m[1])
    s = re.search(r"\b([2-9]|TWO|THREE|FOUR|FIVE|SIX)(?: AND \w+)? STOR", t); s = num(s[1]) if s else 1
    if "MULTI" in t: return max(2, s)
    return 1 if re.search(r"RESIDEN|COACH|HOUSE|MIXED", t) and not re.search(r"^[^.]*(?:WRECK|REMOVE)[^.]{0,30}GARAGE$", t) else 0

READ = {"PERMIT - NEW CONSTRUCTION": new_homes, "PERMIT - RENOVATION/ALTERATION": converted_homes, "PERMIT - WRECKING/DEMOLITION": lambda t: -torn_down(t)}

if __name__ == "__main__":
    import csv, io, subprocess
    for kind, read in (("NEW CONSTRUCTION", new_homes), ("RENOVATION/ALTERATION", converted_homes), ("WRECKING/DEMOLITION", torn_down)):
        q = ["curl", "-sS", "--fail", "-G", "https://data.cityofchicago.org/resource/ydr8-5enu.csv", "--data-urlencode", "$limit=500000", "--data-urlencode", "$select=issue_date,residential_unit_change,work_description",
             "--data-urlencode", f"$where=issue_date>='2024-01-01' and residential_unit_change is not null and permit_type='PERMIT - {kind}'"]
        rows = [(int(float(r["residential_unit_change"])), read(r["work_description"]) or 0, r) for r in csv.DictReader(io.StringIO(subprocess.run(q, capture_output=True, check=True, text=True).stdout))]
        if read is torn_down: rows = [(a, -b, r) for a, b, r in rows]
        up = lambda f, i: sum(max(f * r[i], 0) for r in rows)
        print(f"{kind}: {len(rows)} permits, {sum(a == b for a, b, _ in rows) / len(rows):.1%} read exactly; homes added: city {up(1, 0)}, read {up(1, 1)}; homes removed: city {up(-1, 0)}, read {up(-1, 1)}")
