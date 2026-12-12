"""The hands-free counter: what the pharmacist SAYS becomes draft form fields, commands, or a consent answer.

Input is whatever a speech engine typed: Sarvam (codemix), the browser, or Wispr Flow typing into the counter's
voice bar. People mix languages in one sentence ("Metformin 500 1-0-1 after food, రెండు వారాలు"), so every rule
accepts English, Telugu, Hindi and Kannada, in native script or in English letters.

Rules only, no AI: the result is a DRAFT. Vaido reads it back and the pharmacist confirms. Nothing here
recommends, calculates or changes a dose: it only moves the prescriber's own words into the form.
Non-English word lists: native speaker to verify.
"""
import re
import unicodedata

from . import i18n, intents, vaido_meds

# ------------------------------------------------------------------ numbers

EN_SMALL = {"zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
            "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
            "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
EN_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
           "ninety": 90}
# Native-script number words are unambiguous, so they become digits anywhere.
NATIVE_NUM = {
    # Telugu
    "సున్నా": 0, "ఒకటి": 1, "ఒక్కటి": 1, "ఒక": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "అయిదు": 5, "ఆరు": 6,
    "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10, "పదిహేను": 15, "ఇరవై": 20, "ముప్పై": 30, "అరవై": 60,
    # Hindi
    "शून्य": 0, "ज़ीरो": 0, "जीरो": 0, "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "पंद्रह": 15, "बीस": 20, "तीस": 30, "साठ": 60,
    # Kannada
    "ಸೊನ್ನೆ": 0, "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5, "ಆರು": 6, "ಏಳು": 7, "ಎಂಟು": 8, "ಒಂಬತ್ತು": 9,
    "ಹತ್ತು": 10, "ಹದಿನೈದು": 15, "ಇಪ್ಪತ್ತು": 20, "ಮೂವತ್ತು": 30, "ಅರವತ್ತು": 60,
}
# Romanised Indic number words collide with English ("do", "na"), so they count only next to a unit word.
ROMAN_NUM = {"okati": 1, "oka": 1, "rendu": 2, "moodu": 3, "mudu": 3, "naalugu": 4, "nalugu": 4, "aidu": 5,
             "ayidu": 5, "aaru": 6, "padi": 10, "padihenu": 15, "iravai": 20, "muppai": 30,
             "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "saat": 7, "das": 10,
             "pandrah": 15, "bees": 20, "tees": 30,
             "ondu": 1, "eradu": 2, "mooru": 3, "naalku": 4, "hattu": 10}

# ------------------------------------------------------------------ words for the form fields

UNITS = {
    "days": ["days", "day", "din", "dino", "dinon", "दिन", "రోజులు", "రోజుల", "రోజు", "rojulu", "roju",
             "ದಿನಗಳು", "ದಿನ", "dinagalu", "dina"],
    "weeks": ["weeks", "week", "hafte", "hafta", "हफ्ते", "हफ़्ते", "हफ्ता", "हफ़्ता", "सप्ताह", "వారాలు",
              "వారం", "vaaralu", "varalu", "vaaram", "ವಾರಗಳು", "ವಾರ", "vaara"],
    "months": ["months", "month", "mahine", "mahina", "महीने", "महीना", "నెలలు", "నెల", "nelalu", "nela",
               "ತಿಂಗಳು", "tingalu"],
}
DAYPART = {
    # meals count as times of day: 'after lunch' = afternoon, after food (field research, 12 Dec)
    "morning": ["morning", "breakfast", "tiffin", "nashta", "नाश्ता", "నాష్టా", "టిఫిన్", "ತಿಂಡಿ", "subah", "subha", "सुबह", "ఉదయం", "udayam", "పొద్దున్న", "పొద్దున", "podduna",
                "ಬೆಳಿಗ್ಗೆ", "beligge"],
    "afternoon": ["afternoon", "noon", "lunch time", "lunch", "dopahar", "दोपहर", "మధ్యాహ్నం", "madhyahnam",
                  "ಮಧ್ಯಾಹ್ನ", "madhyahna"],
    "night": ["night", "bedtime", "bed time", "evening", "dinner", "supper", "raat", "रात", "shaam", "शाम", "రాత్రి", "ratri",
              "raatri", "సాయంత్రం", "sayantram", "ರಾತ್ರಿ", "ಸಂಜೆ", "sanje"],
}
UNIT_MAX = {"days": 180, "weeks": 26, "months": 12}
TIMES_WORDS = ["times", "time", "saarlu", "sarlu", "సార్లు", "సారి", "baar", "बार", "ಸಲ", "sala", "ಬಾರಿ", "baari"]
FOOD = {
    "after": ["after food", "after meals", "after meal", "after eating", "after breakfast", "after lunch",
              "after dinner", "khane ke baad", "khana khane ke baad", "खाने के बाद", "भोजन के बाद",
              "భోజనం తర్వాత", "భోజనం తరువాత", "భోజనం తర్వాత", "అన్నం తిన్న తర్వాత", "తిన్న తర్వాత",
              "tinna tarvata", "bhojanam tarvata", "ಊಟದ ನಂತರ", "ಊಟ ಆದ ಮೇಲೆ", "oota aada mele",
              "ootada nantara"],
    "before": ["before food", "before meals", "before meal", "before eating", "before breakfast", "empty stomach",
               "khali pet", "खाली पेट", "खाने से पहले", "भोजन से पहले", "భోజనానికి ముందు", "భోజనం ముందు",
               "ఖాళీ కడుపుతో", "పరగడుపున", "tinadaniki mundu", "ಊಟಕ್ಕೆ ಮೊದಲು", "ootakke modalu",
               "ಖಾಲಿ ಹೊಟ್ಟೆ"],
}
REGULAR = ["regular", "regularly", "continue", "continuous", "long term", "long-term", "lifelong", "life long",
           "రెగ్యులర్", "రోజూ", "రెగులర్", "रेगुलर", "हमेशा", "लगातार", "ರೆಗ್ಯುಲರ್", "ಪ್ರತಿದಿನ"]
FREQ_PHRASES = [  # checked only when no 1-0-1 pattern and no time of day was said
    (("twice a day", "twice daily", "two times a day", "2 times a day", "2 times daily", "2 times"), "bd"),
    (("thrice", "three times", "3 times"), "tds"),
    (("once a day", "once daily", "daily once", "one time a day", "1 time a day", "once"), "od"),
]
# English words a speech engine may write in Telugu/Hindi/Kannada script ("ఆఫ్టర్ ఫుడ్").
LOANWORDS = {
    "after food": ["ఆఫ్టర్ ఫుడ్", "ఆఫ్టర్ ఫూడ్", "आफ्टर फूड", "आफ़्टर फ़ूड", "ಆಫ್ಟರ್ ಫುಡ್"],
    "before food": ["బిఫోర్ ఫుడ్", "बिफोर फूड", "बिफ़ोर फ़ूड", "ಬಿಫೋರ್ ಫುಡ್"],
    "morning": ["మార్నింగ్", "मॉर्निंग", "मार्निंग", "ಮಾರ್ನಿಂಗ್"],
    "night": ["నైట్", "नाइट", "ನೈಟ್"],
    "regular": ["रेग्युलर"],
    "days": ["డేస్", "डेज़", "डेज", "ಡೇಸ್"],
    "weeks": ["వీక్స్", "वीक्स", "ವೀಕ್ಸ್"],
    "tablet": ["టాబ్లెట్", "टैबलेट", "ಟ್ಯಾಬ್ಲೆಟ್"],
}
# Medicine names a speech engine may write in Indic script inside a Telugu/Hindi/Kannada sentence.
NATIVE_MED = {
    "metformin": ["మెట్ఫార్మిన్", "మెట్‌ఫార్మిన్", "మెట్ఫామిన్", "मेटफॉर्मिन", "मेटफार्मिन", "ಮೆಟ್ಫಾರ್ಮಿನ್"],
    "amlodipine": ["ఆమ్లోడిపిన్", "అమ్లోడిపిన్", "ఆమ్లోడిపైన్", "एम्लोडिपिन", "अम्लोडिपिन", "ಅಮ್ಲೋಡಿಪಿನ್"],
    "amoxicillin": ["అమోక్సిసిలిన్", "अमोक्सिसिलिन", "ಅಮೋಕ್ಸಿಸಿಲಿನ್"],
    "telmisartan": ["టెల్మిసార్టన్", "टेल्मिसर्टन", "ಟೆಲ್ಮಿಸಾರ್ಟನ್"],
    "levothyroxine": ["లెవోథైరాక్సిన్", "लेवोथायरोक्सिन", "ಲೆವೊಥೈರಾಕ್ಸಿನ್"],
    "paracetamol": ["పారాసిటమాల్", "पैरासिटामोल", "ಪ್ಯಾರಸಿಟಮಾಲ್"],
}

# ------------------------------------------------------------------ patient details

PATIENT_WORDS = ["patient name", "patient", "name", "naam", "नाम", "మరీజ్", "పేరు", "ಹೆಸರು", "मरीज़", "मरीज"]
PHONE_WORDS = ["phone number", "mobile number", "phone", "mobile", "number", "nambar", "నంబర్", "ఫోన్",
               "नंबर", "फ़ोन", "फोन", "ನಂಬರ್", "ಫೋನ್"]
RELATIONS = {"son": ["son", "కొడుకు", "koduku", "బేటా", "beta", "बेटा", "ಮಗ", "maga"],
             "daughter": ["daughter", "కూతురు", "kuthuru", "beti", "बेटी", "ಮಗಳು", "magalu"],
             "wife": ["wife", "భార్య", "patni", "पत्नी", "ಹೆಂಡತಿ"],
             "husband": ["husband", "భర్త", "pati", "पति", "ಗಂಡ"],
             "brother": ["brother", "అన్న", "తమ్ముడు", "bhai", "भाई", "ಅಣ್ಣ"],
             "sister": ["sister", "అక్క", "చెల్లి", "behen", "बहन", "ಅಕ್ಕ"],
             "grandson": ["grandson", "మనవడు", "pota", "पोता"],
             "granddaughter": ["granddaughter", "మనవరాలు", "poti", "पोती"]}
FAMILY_WORDS = ["family", "కుటుంబం", "परिवार", "ಕುಟುಂಬ"]
BASIC_PHONE = ["basic phone", "keypad phone", "button phone", "feature phone", "no smartphone", "not smartphone",
               "simple phone", "సాధారణ ఫోన్", "साधारण फ़ोन", "साधारण फोन", "ಸಾಮಾನ್ಯ ಫೋನ್"]
SMARTPHONE = ["smartphone", "smart phone", "android", "whatsapp", "iphone", "స్మార్ట్ ఫోన్", "स्मार्टफोन"]
DOCTOR = re.compile(r"(?:^|prescribed by\s+)(?:doctor|dr)\.?\s+([a-z][a-z.]*(?:\s+[a-z][a-z.]*)?)", re.I)

# ------------------------------------------------------------------ commands (short utterances only)

COMMANDS = [  # first match wins
    ("next_patient", ["next patient", "new patient", "start over", "clear all", "తదుపరి పేషెంట్", "अगला मरीज़",
                      "अगला मरीज", "ಮುಂದಿನ ರೋಗಿ"]),
    ("stop_listening", ["stop listening", "pause listening", "mic off", "stop the mic"]),
    ("undo", ["undo"]),
    ("remove", ["remove", "delete", "cancel line", "drop line", "తీసేయ్", "తీసెయ్", "हटाओ", "हटा दो", "ತೆಗೆ"]),
    ("readback", ["read back", "read it back", "read again", "read out", "repeat", "say again", "check lines",
                  "మళ్ళీ చదువు", "फिर से पढ़ो"]),
    ("confirm", ["confirm all", "confirm", "confirmed", "all correct", "that's correct", "thats correct",
                 "correct", "కన్ఫర్మ్", "కన్ఫమ్", "సరైనది", "कन्फर्म", "सब सही", "सही है", "ಕನ್ಫರ್ಮ್", "ಸರಿಯಾಗಿದೆ"]),
    ("enrol", ["enrol", "enroll", "enrolment", "register", "save patient", "save", "finish", "నమోదు చేయి",
               "నమోదు", "दर्ज करो", "रजिस्टर", "ನೋಂದಣಿ"]),
    ("tell_patient", ["tell the patient", "tell patient", "tell her", "tell him", "play in", "play schedule",
                      "play it", "play", "say it to", "speak to the patient", "patient ki cheppu", "cheppu",
                      "చెప్పు", "చెప్పండి", "बता दो", "बताओ", "सुनाओ", "ಹೇಳಿ"]),
]
MAX_COMMAND_WORDS = 7
ORDINAL_WORDS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "last": -1}


# ------------------------------------------------------------------ helpers

def clean(text: str) -> str:
    """NFC, lower case, digits in any script -> ASCII, no zero-width joiners, simple punctuation -> spaces."""
    text = unicodedata.normalize("NFC", text or "").replace("‌", "").replace("‍", "")
    text = "".join(str(unicodedata.digit(ch)) if ch.isdigit() and not ch.isascii() else ch for ch in text)
    text = text.lower().replace("–", "-").replace("—", "-")
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)                  # one-zero-one, long-term
    text = re.sub(r"(\d)\s*/\s*(\d)\s*/\s*(\d)", r"\1-\2-\3", text)   # 1/0/1
    text = re.sub(r"[?!,।:\"“”‘’()]+", " ", text)
    text = re.sub(r"(?<!\d)\.(?!\d)", " ", text)                       # full stops, not 0.5
    return " ".join(text.split())


def _alts(words) -> str:
    out = []
    for w in sorted(set(words), key=len, reverse=True):
        w = clean(w)
        out.append(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])" if w.isascii() else re.escape(w))
    return "|".join(out)


def _word_numbers(text: str) -> str:
    """English number words -> digits. 'five hundred' -> 500, 'two fifty' -> 250, 'one zero one' -> 1-0-1,
    'nine eight four ...' -> 984..., 'double two' -> 22."""
    tokens = text.split(" ")
    out, i = [], 0
    while i < len(tokens):
        run = []
        while i < len(tokens) and (tokens[i] in EN_SMALL or tokens[i] in EN_TENS or tokens[i] in
                                   ("hundred", "thousand", "double", "triple")):
            run.append(tokens[i])
            i += 1
        if not run:
            out.append(tokens[i])
            i += 1
            continue
        out += [_run_value(r) for r in _split_run(run)]
    return " ".join(out)


def _split_run(run: list[str]) -> list[list[str]]:
    """'five hundred one zero one' -> ['five hundred'], ['one zero one'] (a strength, then a 1-0-1)."""
    big = [k for k, w in enumerate(run) if w in EN_TENS or w in ("hundred", "thousand")]
    if big:
        tail = run[big[-1] + 1:]
        if len(tail) >= 3 and all(w in EN_SMALL and EN_SMALL[w] < 10 for w in tail):
            return [run[:big[-1] + 1], tail]
    return [run]


def _run_value(run: list[str]) -> str:
    if all(w in EN_SMALL and EN_SMALL[w] < 10 or w in ("double", "triple") for w in run) and len(run) >= 2:
        digits, k = [], 0
        while k < len(run):
            w = run[k]
            if w in ("double", "triple") and k + 1 < len(run):
                digits += [str(EN_SMALL[run[k + 1]])] * (2 if w == "double" else 3)
                k += 2
                continue
            if w in EN_SMALL:
                digits.append(str(EN_SMALL[w]))
            k += 1
        if len(digits) == 3 and all(int(d) <= 3 for d in digits):
            return "-".join(digits)                       # one zero one -> 1-0-1
        return "".join(digits)                            # phone digits
    total, current = 0, 0
    for k, w in enumerate(run):
        if w in EN_SMALL:
            current += EN_SMALL[w]
        elif w in EN_TENS:
            # 'two fifty' = 250, 'six fifty' = 650 (strengths said the Indian way)
            if 0 < current < 10 and k > 0 and run[k - 1] in EN_SMALL:
                current = current * 100 + EN_TENS[w]
            else:
                current += EN_TENS[w]
        elif w == "hundred":
            current = max(current, 1) * 100
        elif w == "thousand":
            total += max(current, 1) * 1000
            current = 0
    return str(total + current)


DEVANAGARI = r"\u0900-\u097F"


def _native_numbers(t: str) -> str:
    for word in sorted(NATIVE_NUM, key=len, reverse=True):
        w = clean(word)
        pat = rf"(?<![{DEVANAGARI}]){re.escape(w)}(?![{DEVANAGARI}])" if re.search(rf"[{DEVANAGARI}]", w) \
            else re.escape(w)
        t = re.sub(pat, f" {NATIVE_NUM[word]} ", t)
    return " ".join(t.split())


def normalize_spoken(text: str) -> str:
    """Mixed-language speech -> the notation the counter's line parser already reads (1-0-1, after food, 5 days)."""
    t = clean(text)
    for latin, natives in NATIVE_MED.items():
        for n in natives:
            t = t.replace(clean(n), " " + latin + " ")
    for latin, natives in LOANWORDS.items():
        for n in natives:
            t = t.replace(clean(n), " " + latin + " ")
    t = re.sub(r"\bmilli\s*grams?\b|\bmgs\b", "mg", t)
    t = re.sub(r"\bmicro\s*grams?\b", "mcg", t)
    t = _word_numbers(" ".join(t.split()))
    t = _native_numbers(t)
    # speech engines run '500, one zero one' together: 500101 -> 500 1-0-1 (a tail of 000 is a real number: 1000)
    t = re.sub(r"(?<![\d.])(\d{1,4}?)([0-3])([0-3])([0-3])(?![\d.])",
               lambda m: m.group(0) if len(m.group(0)) < 4 or m.group(2) + m.group(3) + m.group(4) == "000"
               else f"{m.group(1)} {m.group(2)}-{m.group(3)}-{m.group(4)}", t)
    unit_alt = _alts([w for ws in UNITS.values() for w in ws] + TIMES_WORDS)
    for word, n in ROMAN_NUM.items():
        t = re.sub(rf"(?<![a-z0-9]){word}(?=\s+(?:{unit_alt}))", str(n), t)
    for unit, words in UNITS.items():
        # '5 din' = 5 days, but 'Amox 500 din mein teen baar' = 500 mg, three times a day
        t = re.sub(rf"(\d+)\s*(?:{_alts(words)})",
                   lambda m, u=unit: f"{m.group(1)} @{u}@ " if int(m.group(1)) <= UNIT_MAX[u] else f"{m.group(1)} daily ",
                   t)
    # an Indic day-word with no number is 'per day' ('din mein', 'roju'); English 'a day' is read by FREQ_PHRASES
    t = re.sub(_alts([w for w in UNITS["days"] if w not in ("days", "day")]), "daily", t)
    t = re.sub(r"@(days|weeks|months)@", r"\1", t)
    t = re.sub(r"\b(?:a|one)\s+(week|month)\b", r"1 \1", t)
    meal_part = {"breakfast": "morning", "lunch": "afternoon", "dinner": "night"}
    for rel, words in FOOD.items():
        # 'after lunch' is both a food rule and a time of day: keep the time ('after food afternoon')
        t = re.sub(_alts(words), lambda m, r=rel: f" {r} food " + next(
            (part for meal, part in meal_part.items() if meal in m.group(0)), "") + " ", t)
    t = re.sub(r"(?<![\d.-])([0-3])\s+([0-3])\s+([0-3])(?![\d.]|\s*-?\s*(?:mg|mcg|ml|g|iu)\b)", r"\1-\2-\3", t)
    return " ".join(t.split())


def _dose_from_words(seg: str) -> tuple[int, int, int] | None:
    """Times of day said in words ('morning and night', 'రాత్రి ఒకటి') -> tablets per part. None if none said."""
    hits = []
    for part, words in DAYPART.items():
        for m in re.finditer(_alts(words), seg):
            hits.append((m.start(), m.end(), part))
    if not hits:
        return None
    dose = {"morning": 0, "afternoon": 0, "night": 0}
    for start, end, part in sorted(hits):
        after = re.match(r"\s*(?:-\s*)?([1-4])(?!\s*(?:-|mg|mcg|ml|days|weeks|months|\d))", seg[end:])
        before = re.search(r"([1-4])\s*(?:tablets?|tabs?|pills?|goli|maatra|మాత్ర\S*)\s*(?:at|in the|in)?\s*$",
                           seg[:start])
        dose[part] = int(after.group(1)) if after else int(before.group(1)) if before else max(dose[part], 1)
    return dose["morning"], dose["afternoon"], dose["night"]


def _freq_from_words(seg: str) -> tuple[int, int, int] | None:
    m = re.search(rf"\b([1-3])\s*(?:{_alts(TIMES_WORDS)})", seg)
    if m:
        return vaido_meds.FREQ[{"1": "od", "2": "bd", "3": "tds"}[m.group(1)]]
    for phrases, code in FREQ_PHRASES:
        if re.search(_alts(phrases), seg):
            return vaido_meds.FREQ[code]
    return None


def _med_spans(t: str) -> list[tuple[int, int]]:
    """Where each known medicine name starts (longest alias wins, no overlaps)."""
    aliases = sorted({a for _g, al, *_ in vaido_meds.COMMON for a in al}, key=len, reverse=True)
    spans: list[tuple[int, int]] = []
    for a in aliases:
        for m in re.finditer(r"(?<![a-z0-9-])" + re.escape(a) + r"(?![a-z0-9])", t):
            if not any(s <= m.start() < e or m.start() <= s < m.end() for s, e in spans):
                spans.append((m.start(), m.end()))
    return sorted(spans)


def split_medicines(t: str) -> list[str]:
    """One utterance -> one segment per medicine. Splits at ';', new lines, and before every known name."""
    segs = []
    for part in re.split(r"[;\n]+|\bnext medicine\b|\bthen\b", t):
        spans = _med_spans(part)
        if len(spans) <= 1:
            if part.strip():
                segs.append(part.strip())
            continue
        cuts = [s for s, _ in spans[1:]]
        prev = 0
        for c in cuts:
            segs.append(part[prev:c].strip())
            prev = c
        segs.append(part[prev:].strip())
    return [s for s in segs if s]


def _looks_like_rx(seg: str) -> bool:
    """A known medicine name, or an unknown name WITH prescription notation. 'Telugu' or 'doctor Rao' is not a line."""
    if _med_spans(seg):
        return True
    has_number = re.search(r"\d", seg)
    notation = (re.search(r"[0-3]\s*-\s*[0-3]\s*-\s*[0-3]|\b(?:mg|mcg|ml|days|weeks|months)\b", seg)
                or any(re.search(rf"\b{k}\b", seg) for k in vaido_meds.FREQ) or re.search(r"\b(?:before|after) food\b", seg)
                or _dose_from_words(seg) or _freq_from_words(seg))
    return bool(has_number and notation)


def parse_spoken(text: str) -> list[dict]:
    """Spoken prescription lines -> draft rows (the same shape as vaido_meds.parse_line)."""
    rows = []
    for seg in split_medicines(normalize_spoken(text)):
        seg = re.sub(r"^(?:and|also|aur|mariyu|matthu)\s+", "", seg)
        # '500 101' after the strength is a 1-0-1 said without pauses
        seg = re.sub(r"(\d{2,4}\s*(?:mg|mcg|ml)?\s+)([0-3])([0-3])([0-3])(?!\d)", r"\1\2-\3-\4", seg)
        if not _looks_like_rx(seg):
            continue
        row = vaido_meds.parse_line(seg)
        if not row:
            continue
        if not re.search(r"(?<![\d.])[0-3]\s*-\s*[0-3]\s*-\s*[0-3]", seg) and not any(
                re.search(rf"\b{k}\b", seg) for k in vaido_meds.FREQ):
            dose = _dose_from_words(seg) or _freq_from_words(seg)
            if dose:
                row["morning"], row["afternoon"], row["night"] = dose
        hit = vaido_meds.lookup(row["name"])
        if not row["strength"] and hit:
            m = re.match(re.escape(row["name"].lower()) + r"\s+(\d+(?:\.\d+)?)(?![\d.]|\s*-)", seg)
            if m:
                row["strength"] = f"{m.group(1)} {hit['strength'].split(' ')[-1]}"
        # quantity given: '60 tablets' (5 or more, so '2 tablets at night' stays a dose)
        q = re.search(r"(?:qty|quantity)\s*(\d{1,3})|(\d{1,3})\s*(?:tablets?|tabs?|capsules?|caps?|goli|gol[ie]yan|"
                      r"మాత్రలు|గోలీలు|गोलियां|गोलियाँ|गोली|ಮಾತ್ರೆಗಳು)", seg)
        if q and int(q.group(1) or q.group(2)) >= 5:
            row["pack_size"] = int(q.group(1) or q.group(2))
        if re.search(_alts(REGULAR), seg) and not row["is_antibiotic"]:
            row["is_chronic"] = True
        if hit and row["name"].lower() == hit["generic"].lower():
            row["name"] = hit["generic"]
        elif row["name"].isascii():
            row["name"] = row["name"].title()
        rows.append(row)
    return rows


# ------------------------------------------------------------------ patient

def _phones(t: str) -> list[tuple[int, str]]:
    found = []
    for m in re.finditer(r"(?:\+?91[\s-]*)?((?:\d[\s-]*){10})(?!\d)", t):
        digits = re.sub(r"\D", "", m.group(1))
        if re.fullmatch(r"[6-9]\d{9}", digits):
            found.append((m.start(), digits))
    return found


def _language(t: str) -> str | None:
    for lang, words in intents.LANGUAGE_WORDS.items():
        if re.search(_alts(words), t):
            return lang
    return None


def _age_band(t: str) -> str | None:
    if re.search(r"\b60\s*(?:\+|plus|above)|above 60|over 60|senior|\bsixty plus", t):
        return "60+"
    m = re.search(r"(?:age\s*|aged\s*)(\d{2})|(\d{2})\s*(?:years|yrs|year old|saal|ఏళ్ళు|ఏళ్లు|वर्ष|ವರ್ಷ)", t)
    if m:
        n = int(m.group(1) or m.group(2))
        return "60+" if n >= 60 else "40-59" if n >= 40 else "under 40"
    if re.search(r"under 40|below 40", t):
        return "under 40"
    return None


def _name_after(t: str, start: int) -> str:
    stop = _alts(PHONE_WORDS + [w for ws in intents.LANGUAGE_WORDS.values() for w in ws] + BASIC_PHONE + SMARTPHONE
                 + ["age", "aged", "years", "doctor", "dr", "family"] + [w for ws in RELATIONS.values() for w in ws])
    rest = t[start:]
    m = re.search(rf"\d|{stop}", rest)
    name = rest[:m.start()] if m else rest
    name = re.sub(r"^(?:is|-|:)\s*", "", name.strip())
    words = name.split()[:3]
    return " ".join(w.capitalize() if w.isascii() else w for w in words)


def parse_patient(text: str) -> dict:
    """'Patient Lakshmamma, phone 98480 22338, Telugu, basic phone, 60 plus, son Suresh 98450 12345'."""
    t = _native_numbers(_word_numbers(clean(text)))
    out: dict = {}
    rel_hit = None
    for rel, words in RELATIONS.items():
        m = re.search(_alts(words), t)
        if m and (rel_hit is None or m.start() < rel_hit[0]):
            rel_hit = (m.start(), m.end(), rel)
    fam_at = rel_hit[0] if rel_hit else (re.search(_alts(FAMILY_WORDS), t).start()
                                         if re.search(_alts(FAMILY_WORDS), t) else len(t))
    own, fam = t[:fam_at], t[fam_at:]
    m = re.search(_alts(PATIENT_WORDS), own)
    if m:
        name = _name_after(own, m.end())
        if name:
            out["name"] = name
    phones = _phones(own)
    if phones:
        out["phone"] = phones[0][1]
    lang = _language(own)
    if lang:
        out["language"] = lang
    if re.search(_alts(BASIC_PHONE), own):
        out["has_smartphone"] = False
    elif re.search(_alts(SMARTPHONE), own):
        out["has_smartphone"] = True
    age = _age_band(own)
    if age:
        out["age_band"] = age
    if rel_hit and fam.strip():
        f = {"relation": rel_hit[2].capitalize(), "name": _name_after(t, rel_hit[1])}
        fphones = _phones(fam)
        if fphones:
            f["phone"] = fphones[0][1]
        flang = _language(fam)
        if flang:
            f["language"] = flang
        out["family"] = f
    return out


# ------------------------------------------------------------------ the one entry point

def _command(t: str) -> dict | None:
    words = t.split()
    if not words or len(words) > MAX_COMMAND_WORDS:
        return None
    for name, phrases in COMMANDS:
        if re.search(_alts(phrases), t):
            cmd = {"name": name}
            if name == "remove":
                m = re.search(r"(?:line|number|no)\s*(\d)|\b(\d)\b", t)
                o = re.search(_alts(ORDINAL_WORDS), t)
                if o:   # 'the last one' is the last line, not line 1
                    cmd["line"] = ORDINAL_WORDS[o.group(0)]
                elif m:
                    cmd["line"] = int(m.group(1) or m.group(2))
                else:
                    spans = _med_spans(normalize_spoken(t))
                    if spans:
                        s, e = spans[0]
                        cmd["medicine"] = normalize_spoken(t)[s:e]
            if name == "tell_patient":
                lang = _language(t)
                if lang:
                    cmd["language"] = lang
            return cmd
    return None


def understand(text: str, expect: str = "any") -> dict:
    """What the pharmacist (or, when expect='consent', the patient) just said -> what the counter should do.

    kind: command | medicines | patient | mixed | consent | doctor | unknown
    """
    heard = (text or "").strip()
    t = clean(heard)
    if expect == "consent":
        return {"kind": "consent", "heard": heard, "answer": intents.detect_yes_no(intents.normalize(heard))}
    if not t:
        return {"kind": "unknown", "heard": heard}
    cmd = _command(_word_numbers(t))
    if cmd and not _med_spans(normalize_spoken(t)) or cmd and cmd["name"] == "remove":
        return {"kind": "command", "heard": heard, "command": cmd}
    out: dict = {"heard": heard}
    pm = re.search(_alts(PATIENT_WORDS), t)
    numbered = _word_numbers(t)
    if pm:
        med_text, pat_text = t[:pm.start()], t[pm.start():]
    elif _phones(numbered) and not _med_spans(normalize_spoken(t)):
        med_text, pat_text = "", t
    else:
        med_text, pat_text = t, ""
    rows = parse_spoken(med_text) if med_text.strip() else []
    patient = parse_patient(pat_text) if pat_text else ({} if rows else parse_patient(t))
    doctor = DOCTOR.search(clean(heard))
    if rows:
        out["rows"] = rows
    if patient:
        out["patient"] = {k: v for k, v in patient.items() if k != "family"}
        if "family" in patient:
            out["family"] = patient["family"]
        if not out["patient"]:
            del out["patient"]
    if doctor and not rows:
        out["doctor"] = "Dr. " + " ".join(w.capitalize() for w in doctor.group(1).split())
    has_p = "patient" in out or "family" in out
    out["kind"] = ("mixed" if rows and has_p else "medicines" if rows else "patient" if has_p
                   else "doctor" if "doctor" in out else "unknown")
    return out


# ------------------------------------------------------------------ read-back (English, for the pharmacist)

def _spoken_strength(s: str) -> str:
    return re.sub(r"\bmcg\b", "micrograms", re.sub(r"\bmg\b", "milligrams", s or ""))


def _parts_phrase(r: dict) -> str:
    parts = []
    for part, label in (("morning", "morning"), ("afternoon", "afternoon"), ("night", "night")):
        n = int(r.get(part) or 0)
        if n:
            parts.append(label if n == 1 else f"{n} in the {label}" if part != "night" else f"{n} at night")
    if not parts:
        return ""
    if parts == ["night"]:
        return "at night"
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


AS_NEEDED_NOTE = ("only when needed (SOS). Vaido calls only about regular doses, so tell the patient about this one "
                  "yourself, or remove it")


def row_needs(r: dict) -> list[str]:
    need = []
    if r.get("as_needed") and not sum(int(r.get(p) or 0) for p in ("morning", "afternoon", "night")):
        return need     # said in the read-back as its own sentence
    if not (r.get("name") or "").strip():
        need.append("a medicine name")
    if not sum(int(r.get(p) or 0) for p in ("morning", "afternoon", "night")):
        need.append("when to take it")
    if not r.get("food_timing"):
        need.append("before or after food")
    if r.get("is_antibiotic") and not r.get("duration_days"):
        need.append("the number of days")
    elif not r.get("is_chronic") and not r.get("duration_days"):
        need.append("days, or long-term")
    return need


def digits_spoken(phone: str) -> str:
    d = re.sub(r"\D", "", phone or "")[-10:]
    return " ".join(d[:5]) + ", " + " ".join(d[5:]) if len(d) == 10 else " ".join(d)


def readback(rows: list[dict], patient: dict | None = None, family: dict | None = None, first: int = 1) -> dict:
    """What Vaido says back to the pharmacist before anything is confirmed. Built only from the draft fields."""
    lines = []
    if rows:
        lines.append(f"{len(rows)} medicine{'s' if len(rows) > 1 else ''}.")
    all_ok, sos_lines, other_gaps = True, [], False
    for i, r in enumerate(rows, first):
        bits = [_parts_phrase(r)]
        food = {"before": "before food", "after": "after food", "any": "any time"}.get(r.get("food_timing") or "")
        bits.append(food)
        if r.get("duration_days"):
            bits.append(f"for {r['duration_days']} days")
        elif r.get("is_chronic"):
            bits.append("long-term")
        if r.get("pack_size"):
            bits.append(f"{r['pack_size']} tablets")
        head = f"Line {i}: {r.get('name', '')} {_spoken_strength(r.get('strength', ''))}".strip()
        need = row_needs(r)
        all_ok = all_ok and not need
        text = head + ", " + ", ".join(b for b in bits if b) if any(bits) else head
        if r.get("as_needed") and not sum(int(r.get(p) or 0) for p in ("morning", "afternoon", "night")):
            all_ok = False
            sos_lines.append(str(i))
            lines.append(f"{head}, {AS_NEEDED_NOTE}.")
            continue
        other_gaps = other_gaps or bool(need)
        lines.append(text + "." + (f" Needs {' and '.join(need)}." if need else ""))
    if patient:
        p = []
        if patient.get("name"):
            p.append(f"Patient {patient['name']}")
        if patient.get("phone"):
            p.append(f"mobile {digits_spoken(patient['phone'])}")
        if patient.get("language"):
            p.append(i18n.LANGS[patient["language"]]["english"])
        if p:
            lines.append(", ".join(p) + ".")
    if family and family.get("name"):
        f = f"Family: {family['name']}" + (f", {family['relation'].lower()}" if family.get("relation") else "")
        if family.get("phone"):
            f += f", {digits_spoken(family['phone'])}"
        lines.append(f + ".")
    if rows:
        if all_ok:
            lines.append("Say confirm, or say remove and the line number.")
        elif sos_lines and not other_gaps:
            lines.append(f"Say remove line {' and '.join(sos_lines)}, or tap it to set regular times.")
        else:
            lines.append("Say the missing part, or tap the line to fix it.")
    return {"lines": lines, "text": " ".join(lines), "complete": bool(rows) and all_ok}
