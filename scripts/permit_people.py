"""Names on Chicago building permits: telling companies from private people, tidying capitals, and matching spellings.
Shared by heatmap_chicago.py (the map's permit panel) and building.py (The Builders)."""
import re

COMPANY = re.compile(r"\b(LLC|L3C|L\.? ?L\.? ?C|LLP|INC|INCORPORATED|CORP\w*|LP|LTD|TRUST\w*|TR|COMPANY|CO|HOMES?|CITY|CHICAGO|DEVELOP\w*|DEV|GROUP|PROPERT\w*|HOUSING|CONSTRUCT\w*|CONST|BUILD\w*|INVEST\w*|HOLDINGS?|CAPITAL|PARTNERS\w*|VENTURES?|REAL|REALTY|ESTATES?|MANAGEMENT|MGMT|ENTERPRISES?|SERVICES?|CHURCH|UNIVERSITY|FOUNDATION|ASSOC\w*|BANK|FUND|SERIES|LAND|DESIGN\w*|ARCHITECT\w*|STUDIO|CONTRACT\w*|CENTER|AUTHORITY|COUNTY|DEPARTMENT|DEPT|HABITAT)\b|\d", re.I)
KEEP = {"LLC", "L3C", "LLP", "LP", "II", "III", "IV", "JR", "SR", "N", "S", "E", "W", "NW", "SW", "NE", "SE", "USA", "US", "DBA", "IL", "LLLP"} | set("ABI ACF AG ANM AP APMW BMA CMY EP EZMB FCCI FGAC HVAC IW MPI NMA RCI TBI UK URG VAM VIP".split())      # initials seen on permits
SMALL = {"OF": "of", "AND": "and", "FOR": "for", "THE": "the", "LTD": "Ltd", "LTD.": "Ltd.", "ST": "St", "PL": "Pl"}
def name(s):
    s = re.sub(r"\s+", " ", str(s)).strip(" ,").upper(); m = re.fullmatch(r"([^,]+), ([^,]+?)(,? (?:JR|SR|II|III)\.?)?", s)
    if m and not COMPANY.search(s): s = f"{m[2]} {m[1]}{(m[3] or '').replace(',', '')}"      # KURDZIEL, ZENON
    def word(i, w):
        if w in SMALL and (i or w in ("LTD", "LTD.")): return SMALL[w]
        if re.fullmatch(r"\d+(ST|ND|RD|TH),?", w): return w.lower()
        if w.strip(".,") in KEEP or "." in w[:-1] or not re.search("[AEIOUY]", w): return w
        w = re.sub(r"[A-Z]+", lambda x: x[0] if len(x[0]) == 1 else x[0].capitalize(), w).replace("'S", "'s")
        return re.sub(r"^Mc([a-z])(?=[a-z]{2})", lambda x: "Mc" + x[1].upper(), w)
    return " ".join(word(i, w) for i, w in enumerate(s.split()))
plain = lambda s: re.sub(r"\W", "", s).upper()      # the same company can be listed twice with different commas

# The same company misspelled on some permits, checked by hand (2027-01): same role, same kind of project
SAME = {"KEOSREALITY": "KEOSREALTY", "FIMLACONSTUCTION": "FIMLACONSTRUCTION", "TULAMOREDEVELOPMENT": "TULLAMOREDEVELOPMENT", "BERTCOCONSTRUCTIONS": "BERTCOCONSTRUCTION", "HABITATFORHUMANITY": "HABITATFORHUMANITYCHICAGO", "ILLINOISELECTRICIANSGROUPIN": "ILLINOISELECTRICIANSGROUP", "KNIGHTSBRIDGEDEVELOPMENTS": "KNIGHTSBRIDGEDEVELOPMENT", "VISIONARYREHABBINGREALEST": "VISIONARYREHABBINGREALESTATE"}
LEGAL = r"(?:LLC|L L C|L3C|LLP|INC|INCORPORATED|CORP|CORPORATION|COMPANY|CO|LTD|LIMITED|LP|LLLP)"
def company(s):
    """A company name as filed, once: 'MK CONSTRUCTION, INC MK CONSTRUCTION, INC' and a person's name after the LLC are dropped."""
    s = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)?", " ", str(s).upper())).strip(" ,"); n = len(s)
    if n > 8 and s[:n // 2].strip(" ,") == s[n - n // 2:].strip(" ,"): s = s[:n // 2].strip(" ,")
    return re.sub(r"(\b(?:LLC|L\.L\.C\.?|INC)\b\.?)(?:, ?| ).*$", r"\1", re.sub(r" / .*$", "", s))
def misspelled(s): return key(s, {}) in SAME
def key(s, same=SAME):
    """Two names match when they are the same apart from punctuation, a leading THE and the legal ending (LLC, INC...)."""
    s = re.sub(r"\bAND\b", "&", re.sub(r"[.']", "", company(s))); s = re.sub(r"[^A-Z0-9&]+", " ", s).strip()
    s = re.sub(r"^THE ", "", s)
    while True:
        t = re.sub(rf" {LEGAL}$", "", s)
        if t == s: s = re.sub(r"[ &]", "", s); return same.get(s, s)
        s = t
