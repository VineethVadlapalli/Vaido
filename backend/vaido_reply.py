"""Route a patient's short spoken reply on a call. It ROUTES, it never answers.

Output is only a category. What the patient hears next is a fixed template ("Thank you" or
"Your pharmacist will call you"), never text from a model. Keywords and the model are combined
by taking the MORE cautious category, so a model can never downgrade a reported problem.
"""
import json
import re

CATEGORIES = ["took_it", "missed_dose", "side_effect_or_problem", "question_for_pharmacist", "other"]
SEVERITY = {"took_it": 0, "other": 1, "missed_dose": 2, "question_for_pharmacist": 3, "side_effect_or_problem": 4}
ALERT_TYPE = {"missed_dose": "missed_doses", "side_effect_or_problem": "problem_reported",
              "question_for_pharmacist": "question_for_pharmacist", "other": "call_pharmacist"}

KEYWORDS = {
    "side_effect_or_problem": [
        "pain", "dizzy", "dizziness", "giddy", "vomit", "nausea", "rash", "itch", "swelling", "swollen", "breath",
        "chest", "fever", "bleed", "headache", "problem", "sick", "unwell", "weak", "loose motion", "diarrh",
        "stomach", "allerg", "side effect", "faint", "sugar low", "low sugar",
        "sleepy", "drowsy", "drowsi", "tired", "blurr", "palpitat", "heartbeat", "cough", "neend aa",
        "sugar is low", "sugar is high", "sugar high", "high sugar", "sugar down", "bp is high", "bp high", "high bp",
        "bp is low", "bp low", "low bp", "shivering", "sweating",
        "షుగర్ తగ్గ", "షుగర్ పెరిగ", "షుగర్ ఎక్కువ", "బీపీ పెరిగ", "బీపీ తగ్గ", "బీపీ ఎక్కువ", "చెమట", "వణుకు",
        "शुगर कम", "शुगर बढ़", "शुगर ज़्यादा", "शुगर ज्यादा", "बीपी बढ़", "बीपी कम", "बीपी हाई", "पसीना", "कंपकंपी",
        "sugar kam", "sugar badh", "bp badh",
        "ಶುಗರ್ ಕಡಿಮೆ", "ಶುಗರ್ ಜಾಸ್ತಿ", "ಬಿಪಿ ಜಾಸ್ತಿ", "ಬಿಪಿ ಕಡಿಮೆ", "ಬೆವರು",
        "నొప్పి", "కళ్ళు తిరుగ", "తల తిరుగ", "వాంతి", "దద్దుర్లు", "దురద", "వాపు", "జ్వరం", "సమస్య", "బాగాలేదు",
        "నీరసం", "విరేచనాలు", "noppi", "vanti", "jvaram", "neerasam",
        "दर्द", "चक्कर", "उल्टी", "खुजली", "सूजन", "बुखार", "परेशानी", "तकलीफ", "तकलीफ़", "कमजोरी", "कमज़ोरी", "दस्त",
        "घबराहट", "dard", "chakkar", "ulti", "takleef", "pareshani",
        "ನೋವು", "ತಲೆ ಸುತ್ತು", "ವಾಂತಿ", "ತುರಿಕೆ", "ಊತ", "ಜ್ವರ", "ತೊಂದರೆ", "ಸುಸ್ತು", "novu",
    ],
    "question_for_pharmacist": [
        "?", "can i", "should i", "is it ok", "is it okay", "what", "why", "how", "when", "which", "doubt",
        "ఎందుకు", "ఏమి", "ఎలా", "ఎప్పుడు", "చెయ్యొచ్చా", "వేసుకోవచ్చా", "తినొచ్చా", "సందేహం",
        "क्या", "क्यों", "कैसे", "कब", "सकता", "सकती", "शक",
        "ಯಾಕೆ", "ಏನು", "ಹೇಗೆ", "ಯಾವಾಗ", "ಬಹುದಾ", "ಸಂದೇಹ",
    ],
    "missed_dose": [
        "forgot", "forget", "missed", "miss ", "didn't take", "did not take", "not taken", "haven't taken",
        "skipped", "ran out", "finished", "over",
        "మర్చిపో", "వేసుకోలేదు", "మిస్", "అయిపోయ", "marchipo",
        "भूल", "नहीं ली", "नहीं लिया", "छूट", "ख़त्म", "खत्म", "bhool",
        "ಮರೆತ", "ತೆಗೆದುಕೊಂಡಿಲ್ಲ", "ಮುಗಿದ",
    ],
    "took_it": [
        "took", "taken", "had it", "done", "yes", "already",
        "వేసుకున్నా", "వేసుకున్నాను", "తీసుకున్నా", "అవును", "vesukunna",
        "ले ली", "ले लिया", "लिया", "ली है", "हाँ", "haan", "le li",
        "ತೆಗೆದುಕೊಂಡೆ", "ತಗೊಂಡೆ", "ಹೌದು",
    ],
}

SYSTEM = """You sort a short message an elderly patient in India left on an automated pharmacy reminder call.
They may speak Telugu, Hindi, Kannada or English, mixed, native script or romanised.
You ONLY choose a category. You NEVER answer, advise, reassure or explain anything to the patient.
A pharmacist will read the message and call back.

category:
- took_it: they say they took today's medicines and mention nothing else
- missed_dose: they missed, forgot, skipped or ran out of a dose
- side_effect_or_problem: any symptom, side effect, feeling unwell, or any problem with the medicine
- question_for_pharmacist: any question or doubt
- other: anything else, or you cannot tell
If more than one fits, pick the one later in this list order: side_effect_or_problem, then question_for_pharmacist,
then missed_dose. Return ONLY JSON."""

SCHEMA = {
    "type": "object",
    "properties": {"category": {"type": "string", "enum": CATEGORIES}},
    "required": ["category"],
    "additionalProperties": False,
}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip() + " "


def keyword_category(text: str) -> str | None:
    t = _norm(text)
    for cat in ("side_effect_or_problem", "question_for_pharmacist", "missed_dose", "took_it"):
        for w in KEYWORDS[cat]:
            if (w in t) if not w.isascii() or " " in w or w == "?" else re.search(rf"\b{re.escape(w)}", t):
                return cat
    return None


def llm_category(text: str) -> tuple[str | None, str]:
    """-> (category or None, which model answered). Sarvam first, Gemini if Sarvam fails."""
    from . import llm
    out, provider = llm.ask(SYSTEM, json.dumps({"patient_message": text}, ensure_ascii=False), SCHEMA)
    cat = out.get("category") if isinstance(out, dict) else None
    return (cat if cat in CATEGORIES else None), provider  # anything else the model wrote is dropped


def more_cautious(a: str | None, b: str | None) -> str | None:
    if a is None:
        return b
    if b is None:
        return a
    return a if SEVERITY[a] >= SEVERITY[b] else b


def classify(text: str, use_llm: bool) -> dict:
    """-> {category, source}. Never returns any text meant for the patient."""
    text = (text or "").strip()
    if not text:
        return {"category": "other", "source": "empty"}
    kw = keyword_category(text)
    llm, source, error = None, "keywords", None
    if use_llm:
        try:
            llm, provider = llm_category(text)
            source = f"keywords+{provider}" if kw else provider
        except Exception as e:  # noqa: BLE001 - any failure falls back to keywords
            error = getattr(e, "code", type(e).__name__)
    cat = more_cautious(kw, llm) or "other"
    out = {"category": cat, "source": source}
    if error:
        out["llm_error"] = error
    return out
