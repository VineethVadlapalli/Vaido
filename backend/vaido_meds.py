"""Small local medicine list and the counter's quick-line parser.

Only SUGGESTIONS for the pharmacist: whether a name looks like an antibiotic or a long-term medicine,
and a typical strip size and price for the refill value. The pharmacist confirms every field.
Nothing here recommends, calculates or changes a dose: the parser only reads the doctor's own
notation (1-0-1, BD, 5 days) back into form fields.
Prices are approximate demo values, not a price list.
"""
import re

# name, aliases (generic + common Indian brands), typical strength, kind, units per strip, demo price per unit (Rs)
COMMON = [
    ("Amoxicillin", ["amoxicillin", "amoxycillin", "amox", "mox", "novamox"], "500 mg", "antibiotic", 10, 7.0),
    ("Amoxicillin-Clavulanate", ["amoxicillin-clavulanate", "amoxicillin clavulanate", "amoxyclav", "co-amoxiclav",
                                 "augmentin", "clavam", "moxikind-cv", "moxclav"], "625 mg", "antibiotic", 10, 20.0),
    ("Azithromycin", ["azithromycin", "azithro", "azithral", "azee", "azax"], "500 mg", "antibiotic", 3, 24.0),
    ("Cefixime", ["cefixime", "taxim-o", "zifi", "cefix"], "200 mg", "antibiotic", 10, 11.0),
    ("Ciprofloxacin", ["ciprofloxacin", "cipro", "ciplox", "cifran"], "500 mg", "antibiotic", 10, 5.0),
    ("Doxycycline", ["doxycycline", "doxy", "doxt", "doxy-1"], "100 mg", "antibiotic", 10, 6.0),
    ("Cefuroxime", ["cefuroxime", "ceftum", "zocef"], "500 mg", "antibiotic", 10, 30.0),
    ("Cefpodoxime", ["cefpodoxime", "cepodem", "monocef-o"], "200 mg", "antibiotic", 10, 18.0),
    ("Cephalexin", ["cephalexin", "cefalexin", "sporidex", "phexin"], "500 mg", "antibiotic", 10, 9.0),
    ("Levofloxacin", ["levofloxacin", "levoflox", "glevo", "levomac"], "500 mg", "antibiotic", 5, 10.0),
    ("Ofloxacin", ["ofloxacin", "oflox", "zanocin"], "200 mg", "antibiotic", 10, 6.0),
    ("Metronidazole", ["metronidazole", "metrogyl", "flagyl"], "400 mg", "antibiotic", 15, 2.0),
    ("Clarithromycin", ["clarithromycin", "claribid"], "500 mg", "antibiotic", 10, 35.0),
    ("Nitrofurantoin", ["nitrofurantoin", "niftran", "martifur"], "100 mg", "antibiotic", 10, 12.0),
    ("Linezolid", ["linezolid", "lizolid", "linospan"], "600 mg", "antibiotic", 10, 45.0),
    ("Norfloxacin", ["norfloxacin", "norflox"], "400 mg", "antibiotic", 10, 4.0),
    ("Metformin", ["metformin", "glycomet", "glyciphage", "gluformin"], "500 mg", "chronic", 15, 2.0),
    ("Glimepiride", ["glimepiride", "amaryl", "glimisave"], "1 mg", "chronic", 10, 5.0),
    ("Vildagliptin", ["vildagliptin", "galvus", "zomelis"], "50 mg", "chronic", 15, 12.0),
    ("Amlodipine", ["amlodipine", "amlong", "amlokind", "stamlo"], "5 mg", "chronic", 15, 2.0),
    ("Telmisartan", ["telmisartan", "telma", "telmikind", "telsartan"], "40 mg", "chronic", 15, 6.0),
    ("Losartan", ["losartan", "losar", "repace"], "50 mg", "chronic", 15, 4.0),
    ("Atorvastatin", ["atorvastatin", "atorva", "lipitor", "storvas"], "10 mg", "chronic", 15, 8.0),
    ("Rosuvastatin", ["rosuvastatin", "rosuvas", "rozavel"], "10 mg", "chronic", 15, 14.0),
    ("Levothyroxine", ["levothyroxine", "thyronorm", "eltroxin", "thyrox"], "50 mcg", "chronic", 30, 1.8),
    ("Metoprolol", ["metoprolol", "met xl", "metolar", "prolomet"], "25 mg", "chronic", 15, 5.0),
    ("Clopidogrel", ["clopidogrel", "clopilet", "plavix", "deplatt"], "75 mg", "chronic", 15, 6.0),
    ("Aspirin", ["aspirin", "ecosprin"], "75 mg", "chronic", 14, 0.5),
    ("Pantoprazole", ["pantoprazole", "pan", "pantocid", "pan-d"], "40 mg", "short", 15, 7.0),
    ("Paracetamol", ["paracetamol", "dolo", "calpol", "crocin"], "650 mg", "short", 15, 2.0),
    ("Cetirizine", ["cetirizine", "cetzine", "okacet"], "10 mg", "short", 10, 2.0),
]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower().replace("_", " ")).strip()


def lookup(name: str) -> dict | None:
    """Best match for a typed name: exact alias first, then an alias the name starts with."""
    n = _norm(name)
    if not n:
        return None
    first = n.split(" ")[0]
    for exact in (True, False):
        for generic, aliases, strength, kind, pack, price in COMMON:
            for a in aliases:
                if (exact and (n == a or first == a)) or (not exact and len(first) >= 4 and a.startswith(first)):
                    return {"generic": generic, "strength": strength, "kind": kind, "pack": pack, "price": price}
    return None


def suggest_flags(name: str) -> dict:
    hit = lookup(name)
    return {"is_antibiotic": bool(hit and hit["kind"] == "antibiotic"),
            "is_chronic": bool(hit and hit["kind"] == "chronic"),
            "match": hit["generic"] if hit else None}


def options() -> list[dict]:
    """For the counter's name autocomplete."""
    return [{"name": g, "aliases": a, "strength": s, "kind": k, "pack": p, "price": pr}
            for g, a, s, k, p, pr in COMMON]


# ------------------------------------------------------------------ quick line: "Metformin 500 1-0-1 AF 30 days"

FREQ = {"od": (1, 0, 0), "qd": (1, 0, 0), "bd": (1, 0, 1), "bid": (1, 0, 1), "tds": (1, 1, 1), "tid": (1, 1, 1),
        "hs": (0, 0, 1), "qhs": (0, 0, 1)}
_MAN = re.compile(r"(?<![\d.])([0-3])\s*-\s*([0-3])\s*-\s*([0-3])(?![\d.])")
_DAYS = re.compile(r"(?:x\s*)?(\d{1,3})\s*(?:d\b|days?\b|dys?\b|din\b)", re.I)
_WEEKS = re.compile(r"(\d{1,2})\s*(?:w\b|wks?\b|weeks?\b)", re.I)
_MONTHS = re.compile(r"(\d{1,2})\s*(?:m\b|months?\b)", re.I)
_STRENGTH = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|µg|g|ml|iu)\b", re.I)
_BARE_NUM = re.compile(r"^\s*([a-zA-Z][a-zA-Z\- ]*?)\s+(\d{2,4})(?=\s|$)")
# "SOS" / "when needed": no fixed times, so Vaido sets no reminder for it. Flagged for the pharmacist, never guessed.
AS_NEEDED = re.compile(r"\b(?:s\.?o\.?s|prn|as needed|as and when|when needed|if needed|only when needed|"
                       r"when required|if required|as required|zaroorat|zarurat|jarurat)\b|ज़रूरत|जरूरत|ಅಗತ್ಯವಿದ್ದಾಗ|అవసరమైతే", re.I)


def parse_line(line: str) -> dict | None:
    """One prescription line -> a DRAFT row. Fields the line does not state are left empty for the pharmacist."""
    text = re.sub(r"^\s*(tab|tablet|cap|capsule|syp|syrup)\.?\s+", "", line or "", flags=re.I).strip()
    if not text:
        return None
    low = text.lower()
    row = {"name": "", "strength": "", "morning": 0, "afternoon": 0, "night": 0, "food_timing": None,
           "duration_days": None, "is_antibiotic": False, "is_chronic": False, "pack_size": None, "unit_price": None}
    m = _MAN.search(low)
    if m:
        row["morning"], row["afternoon"], row["night"] = (int(x) for x in m.groups())
    else:
        for word, pattern in FREQ.items():
            if re.search(rf"\b{word}\b", low):
                row["morning"], row["afternoon"], row["night"] = pattern
                break
    if re.search(r"\b(before|bf|ac|empty stomach|khali pet)\b", low):
        row["food_timing"] = "before"
    elif re.search(r"\b(after|af|pc)\b", low):
        row["food_timing"] = "after"
    if (d := _DAYS.search(low)):
        row["duration_days"] = int(d.group(1))
    elif (w := _WEEKS.search(low)):
        row["duration_days"] = int(w.group(1)) * 7
    elif (mo := _MONTHS.search(low)):
        row["duration_days"] = int(mo.group(1)) * 30
    s = _STRENGTH.search(text)
    name_end = len(text)
    if s:
        row["strength"] = f"{s.group(1)} {s.group(2).lower().replace('µg', 'mcg')}"
        name_end = s.start()
    elif (b := _BARE_NUM.match(text)):
        row["strength"] = b.group(2)  # "Amox 500": unit not stated, the pharmacist completes it
        name_end = b.start(2)
    if AS_NEEDED.search(text):
        row["as_needed"] = True
    name = re.split(r"\d|\b(?:od|bd|tds|tid|hs|after|before|x|sos|prn)\b", text[:name_end], maxsplit=1, flags=re.I)[0]
    row["name"] = name.strip(" .,:-")
    hit = lookup(row["name"])
    if hit:
        row["is_antibiotic"] = hit["kind"] == "antibiotic"
        row["is_chronic"] = hit["kind"] == "chronic"
        row["unit_price"] = hit["price"]
        if row["strength"].isdigit():
            unit = hit["strength"].split(" ")[-1]
            row["strength"] = f"{row['strength']} {unit}"
        row["suggested_from"] = hit["generic"]
    return row if row["name"] else None


def parse_text(text: str) -> list[dict]:
    lines = [x for x in re.split(r"[\n;]+", text or "") if x.strip()]
    return [r for r in (parse_line(x) for x in lines) if r]
