"""Phase 10: Ask Vaido (missed call -> call-back helpline), the store's delivery switch, and the pharmacist's reply
translated into the patient's language.

Ask Vaido works on any phone. The patient gives the pharmacy a missed call; Vaido calls back within seconds and
offers: hear my medicines, keep my medicines ready, send them home (only if this store delivers), talk to the
pharmacist. She can press a key or just say it in her language.

What Vaido may say is fixed: her confirmed schedule, the refill templates, or "Your pharmacist will call you".
Words or a model only PICK one of those. Anything about symptoms, stopping, changing or combining medicines goes to
the pharmacist with her words attached; Vaido never answers it.

The pharmacist's reply is the pharmacist's own message. Vaido translates it (Sarvam), shows the pharmacist the
back-translation and flags numbers that changed, and delivers it only after the pharmacist presses Send.
"""
import re

from fastapi import APIRouter
from pydantic import BaseModel, Field

from . import i18n, limits, llm, sarvam_client, vaido_api, vaido_reply
from .vaido_api import clock_now, err, iso

router = APIRouter()

TYPES = ("callback", "pharmacist_message")
MAX_SECONDS = {"callback": 90, "pharmacist_message": 60}  # she asked for this call; outbound reminders stay at 45 s
CALLBACK_DELAY_S = 4
DECISIVE = {"callback": {"1", "2", "3", "4", "9"}, "pharmacist_message": {"1", "4", "9"}}


def db():
    return vaido_api.db


def calls():
    from . import vaido_calls
    return vaido_calls


def store_delivers(store_id: int) -> bool:
    row = db().one("SELECT delivers FROM stores WHERE id = ?", (store_id,))
    return bool(row and row["delivers"])


def message_for(call: dict) -> dict | None:
    return db().one("SELECT * FROM pharmacist_messages WHERE call_id = ?", (call["id"],))


# ------------------------------------------------------------------ what the calls say

def opening(patient: dict, call: dict) -> list[str]:
    lang = patient["language"]
    names = {"pharmacy": patient["pharmacy_name"], "pharmacist": patient["pharmacist_name"]}
    if call["type"] == "callback":
        return [i18n.v("callback_open", lang, **names)]
    msg = message_for(call)
    body = (msg["text"] if lang == "en" else msg["translated"]) if msg else ""
    return [i18n.v("pmsg_open", lang, **names), body]


def menu(call_type: str, lang: str, patient: dict | None) -> str:
    if call_type == "pharmacist_message":
        return i18n.v("menu_message", lang)
    delivers = store_delivers(patient["store_id"]) if patient else True
    return i18n.v("menu_helpline" if delivers else "menu_helpline_pickup", lang)


def refill_all(call: dict, patient: dict, delivery: bool) -> list[str]:
    """Keep every long-term medicine ready (or send it home). No long-term medicine on record -> the pharmacist."""
    from . import vaido_refills
    lang = patient["language"]
    meds = [m for m in calls().current_medicines(patient["id"]) if m.get("is_chronic")]
    if not meds:
        with db().conn() as c:
            calls().add_alert(c, patient, "refill_requested", call_id=call["id"])
        return [i18n.v("say_pharmacist_will_call", lang), i18n.v("say_goodbye", lang)]
    with db().conn() as c:
        for m in meds:
            vaido_refills.request_refill(c, patient, m, delivery=delivery)
    names = ", ".join(vaido_api.spoken_name(m) for m in meds)
    line = "say_refill_delivery" if delivery else "say_refill_kept"
    return [i18n.v(line, lang, medicine=names, pharmacy=patient["pharmacy_name"]), i18n.v("say_goodbye", lang)]


def to_pharmacist(call: dict, patient: dict, kind: str = "call_pharmacist", transcript: str | None = None) -> tuple[list[str], int]:
    with db().conn() as c:
        alert_id = calls().add_alert(c, patient, kind, transcript=transcript, call_id=call["id"])
    lang = patient["language"]
    return [i18n.v("say_pharmacist_will_call", lang), i18n.v("say_goodbye", lang)], alert_id


def reply_for_key(call: dict, patient: dict, key: str) -> tuple[list[str], str]:
    lang = patient["language"]
    if call["type"] == "pharmacist_message":
        msg = message_for(call)
        if key == "1":
            if msg:
                with db().conn() as c:
                    c.execute("UPDATE pharmacist_messages SET heard_at = ? WHERE id = ?", (iso(clock_now()), msg["id"]))
            return [i18n.v("say_noted", lang), i18n.v("say_goodbye", lang)], "end"
        if key == "3" and msg:
            return [msg["text"] if lang == "en" else msg["translated"]], "menu"
        if key == "4":
            return to_pharmacist(call, patient)[0], "end"
        return [], "menu"
    # callback helpline
    if key == "1":
        lines = calls().schedule_lines(patient, lang)
        return (lines, "menu") if lines else (to_pharmacist(call, patient, "question_for_pharmacist")[0], "end")
    if key == "2":
        return refill_all(call, patient, delivery=False), "end"
    if key == "3" and store_delivers(patient["store_id"]):
        return refill_all(call, patient, delivery=True), "end"
    if key == "4":
        return to_pharmacist(call, patient)[0], "end"
    return [], "menu"


# ------------------------------------------------------------------ Ask Vaido: what did she ask for?
# Checked in this order; the first that matches wins. Problems and treatment changes always go to the pharmacist.
INTENT_WORDS = {
    "stop_calls": ["stop calls", "stop the calls", "stop these calls", "don't call", "do not call", "no more calls",
                   "కాల్ చేయకండి", "కాల్స్ ఆపండి", "కాల్స్ వద్దు", "call mat karo", "कॉल मत", "कॉल बंद", "ಕರೆ ಮಾಡಬೇಡಿ",
                   "ಕರೆ ನಿಲ್ಲಿಸಿ", "call cheyakandi", "calls aapandi", "calls apandi", "call band karo",
                   "call mat karna", "kare madabedi"],
    # matched as substrings of ' text ', so a word that could sit inside another word carries its own spaces
    "change": [" stop ", "overdose", "too many", "stop taking", "stop the tablet", "stop the medicine", "can i stop", "skip", "change", "double", "extra",
               "half", "instead", "alcohol", "drink", "pregnan", "together with", "along with", "with milk",
               "ఆపేయ", "మానేయ", "మార్చ", "సగం", "రెండు సార్లు వేసుకో", "మందు తాగ",
               "बंद कर दूँ", "बंद कर दू", "छोड़ दूँ", "छोड़", "बदल", "डबल", "आधी", "शराब", "band kar", "chhod",
               "ನಿಲ್ಲಿಸಲಾ", "ನಿಲ್ಲಿಸಬಹುದಾ", "ಬದಲಾಯಿಸ", "ಅರ್ಧ"],
    "pharmacist": ["pharmacist", "doctor", "talk to", "speak to", "call me", "మాట్లాడ", "ఫార్మసిస్ట్", "డాక్టర్",
                   "बात करनी", "बात कर", "फ़ार्मासिस्ट", "फार्मासिस्ट", "डॉक्टर", "baat", "ಮಾತನಾಡ", "ಫಾರ್ಮಸಿಸ್ಟ್", "ಡಾಕ್ಟರ್"],
    "delivery": [" home ", "deliver", "send it", "send the", "ఇంటికి", "పంపండి", "పంపిస్తారా", "intiki", "ghar",
                 "घर", "भेज", "डिलीवरी", "ಮನೆಗೆ", "ಕಳುಹಿಸ", "ತಲುಪಿಸ"],
    "refill": ["refill", "finished", "running out", "run out", " over ", "more tablets", "keep ready", "keep it ready",
               "అయిపోయ", "అయిపోతున్న", "అయిపోవ", "సిద్ధంగా ఉంచ", "ayipoyindi", "ख़त्म", "खत्म", "khatam",
               "तैयार रख", "ಮುಗಿದ", "ಮುಗಿಯ", "ಸಿದ್ಧವಾಗಿ ಇಡ", "aipoyindi", "ayipoindi", "aipothunnayi",
               "mugidide", "mugiyuttide"],
    "schedule": ["my medicines", "my tablets", "which tablet", "which medicine", "when do i", "when should i take my",
                 "what time", "timing", "schedule", "how many tablets", "repeat",
                 "నా మందులు", "నా మాత్రలు", "ఏ మాత్ర", "ఏ మందు", "ఎప్పుడు వేసుకో", "ఎన్ని మాత్ర", "మందుల వివరాలు",
                 "meri dawai", "मेरी दवा", "कौन सी", "कब लेनी", "कब लेना", "कितनी गोली", "कब खानी",
                 "ನನ್ನ ಮಾತ್ರೆ", "ಯಾವ ಮಾತ್ರೆ", "ಯಾವಾಗ ತೆಗೆದುಕೊಳ್ಳ", "ಎಷ್ಟು ಮಾತ್ರೆ",
                 # typed or heard in English letters
                 "naa mandulu", "naaku mandulu", "na mandulu", "naa matralu", "mandulu eppudu", "eppudu vesukovali",
                 "eppudu veskovali", "meri dawa", "dawai kab", "dawa kab", "kab leni", "kab lena", "goli kab",
                 "nanna maatre", "nanna mathre", "maatre yaavaga", "yavaga tegedukolli"],
}
INTENT_ORDER = ["stop_calls", "change", "pharmacist", "delivery", "refill", "schedule"]
# Reading her schedule is the only answer the helpline gives, so it must be a plain "when do I take my medicines".
# Anything about amount, a mistake, forgetting, mixing with another medicine or food, or "what if" goes to the
# pharmacist instead (found by our own probe on 12 Dec: "can I take two of my tablets?" was read her schedule).
NOT_JUST_SCHEDULE = [
    " more ", " two ", " 2 ", "twice", "double", " half", "extra", "mistake", "forgot", "forget", "missed", " miss ",
    " with ", "together", " along", "another", " other ", "dolo", "paracetamol", "crocin", " skip", " if ", "instead",
    "ఎక్కువ", "రెండు", "సగం", "మర్చిపో", "పొరపాటు", "తో ", "కలిపి", "ఇంకో", "వేరే", "అయితే", "ఏమవుతుంది", "బదులు",
    "ज़्यादा", "ज्यादा", " दो ", "दोबारा", "दुबारा", "भूल", "गलती", "ग़लती", "साथ", "दूसरी", "अगर", "बजाय",
    "zyada", "jyada", "saath", "bhool", "rendu", "ekkuva", "marchipo", "porapatu", "kalipi", "inko", "veru ",
    "do goli", "dobara", "galti", "aadhi", "jaasti", "eradu", "maretu",
    "ಜಾಸ್ತಿ", "ಹೆಚ್ಚು", "ಎರಡು", "ಮರೆತ", "ಜೊತೆ", "ಬೇರೆ", "ತಪ್ಪಾಗಿ", "ಬದಲು",
]
# Product questions the support agent answers on the helpline (vaido_support). Checked after a symptom and after
# "stop the calls", and only when nothing in the sentence is about medicines, the pharmacist, a refill or delivery:
# then the old order decides, which sends anything unclear to the pharmacist.
SUPPORT_WORDS = {
    "sup_who": ["who is calling", "who is this", "who are you", "what is this call", "why are you calling",
                "why do you call", "is this real", "fraud", "fake call", "scam",
                "ఎవరు మాట్లాడుతున్నారు", "ఎవరు ఫోన్ చేస్తున్నారు", "మీరు ఎవరు", "ఈ కాల్ ఏమిటి", "ఎందుకు కాల్ చేస్తున్నారు", "మోసం",
                "कौन बोल रहा", "कौन बोल रही", "आप कौन", "ये कॉल क्या", "यह कॉल क्या", "क्यों कॉल", "फ्रॉड", "फ़्रॉड",
                "धोखा", "kaun bol", "aap kaun",
                "ಯಾರು ಮಾತನಾಡುತ್ತಿದ್ದೀರಿ", "ನೀವು ಯಾರು", "ಈ ಕರೆ ಏನು", "ಯಾಕೆ ಕರೆ ಮಾಡುತ್ತಿದ್ದೀರಿ", "ಮೋಸ"],
    "sup_cost": ["is this free", "is it free", "free call", "call free", "calls free", "free of charge", "for free", "do i have to pay", "do i pay", "will you charge",
                 "charge me", "cost of the call", "cost of these calls",
                 "ఉచితమా", "ఉచితం", "డబ్బులు కట్టాలా", "డబ్బులు కట్టాలి", "ఛార్జ్",
                 "पैसे लगेंगे", "पैसे लगते", "फ्री है", "फ़्री है", "मुफ्त", "मुफ़्त", "चार्ज", "paise lagenge", "free hai",
                 "ಉಚಿತ", "ಹಣ ಕೊಡಬೇಕಾ", "ಹಣ ಕಟ್ಟಬೇಕಾ", "ಚಾರ್ಜ್"],
    "sup_privacy": ["who will hear", "who can hear", "who will know", "will you tell", "my information", "my details",
                    "private", "secret",
                    "ఎవరికి చెబుతారు", "ఎవరు వింటారు", "రహస్యం", "నా వివరాలు",
                    "किसको बताओगे", "किसे बताएँगे", "कौन सुनेगा", "मेरी जानकारी", "kisko bataoge",
                    "ಯಾರಿಗೆ ಹೇಳುತ್ತೀರಿ", "ಯಾರು ಕೇಳುತ್ತಾರೆ", "ನನ್ನ ಮಾಹಿತಿ", "ರಹಸ್ಯ"],
    "sup_call_time": ["call me in the morning", "call me in the evening", "call me at night", "call me later",
                      "call me after", "call in the evening", "call in the morning", "call at night", "different time",
                      "another time", "call time", "time of the call", "evening call", "morning call",
                      "సాయంత్రం కాల్", "ఉదయం కాల్", "రాత్రి కాల్", "తర్వాత కాల్", "కాల్ సమయం", "వేరే సమయం",
                      "शाम को कॉल", "सुबह कॉल", "रात को कॉल", "बाद में कॉल", "कॉल का समय", "दूसरे समय",
                      "sham ko call", "baad mein call",
                      "ಸಂಜೆ ಕರೆ", "ಬೆಳಿಗ್ಗೆ ಕರೆ", "ರಾತ್ರಿ ಕರೆ", "ನಂತರ ಕರೆ", "ಕರೆ ಸಮಯ", "ಬೇರೆ ಸಮಯ"],
    "sup_language": ["in hindi", "in telugu", "in kannada", "in english", "other language", "another language",
                     "different language", "language",
                     "తెలుగులో", "హిందీలో", "కన్నడలో", "ఇంగ్లీష్‌లో", "ఇంగ్లీషులో", "భాష",
                     "हिंदी में", "हिन्दी में", "तेलुगु में", "कन्नड़ में", "अंग्रेज़ी में", "अंग्रेजी में", "इंग्लिश में",
                     "भाषा", "hindi mein", "bhasha",
                     "ಕನ್ನಡದಲ್ಲಿ", "ಹಿಂದಿಯಲ್ಲಿ", "ತೆಲುಗಿನಲ್ಲಿ", "ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ", "ಭಾಷೆ"],
}
SUPPORT_ORDER = ["sup_call_time", "sup_language", "sup_who", "sup_cost", "sup_privacy"]
SUPPORT_TICKETS = {"sup_call_time": "call_time", "sup_language": "call_language"}
MEDICINE_WORDS = ["tablet", "medicine", "medicin", " dose", "pill", "capsule", "syrup", "injection", "insulin", " take ",
                  "taking", "మాత్ర", "మందు", "ఇంజెక్షన్", "టాబ్లెట్", "टैबलेट", "गोली", "दवा", "दवाई", "इंजेक्शन",
                  "dawai", "dawa", "goli", "ಮಾತ್ರೆ", "ಔಷಧ", "ಇಂಜೆಕ್ಷನ್"]
SUPPORT_GUARD = (MEDICINE_WORDS + NOT_JUST_SCHEDULE + INTENT_WORDS["refill"] + INTENT_WORDS["delivery"]
                 + [w for w in INTENT_WORDS["change"] if w not in (" stop ", "change")]
                 + ["pharmacist", "doctor", "ఫార్మసిస్ట్", "డాక్టర్", "फ़ार्मासिस्ट", "फार्मासिस्ट", "डॉक्टर", "ಫಾರ್ಮಸಿಸ್ಟ್",
                    "ಡಾಕ್ಟರ್"])


def support_intent(t: str) -> str | None:
    """t is _norm(text). A product question, or None (then the usual order decides)."""
    if any(w in t for w in SUPPORT_GUARD):
        return None
    for name in SUPPORT_ORDER:
        if any(w in t for w in SUPPORT_WORDS[name]):
            return name
    return None


INTENT_LABELS = {"sup_who": "who is calling: answered", "sup_cost": "are the calls free: answered",
                 "sup_privacy": "who hears this: answered",
                 "sup_call_time": "change the call time: ticket for the Vaido team",
                 "sup_language": "change the call language: ticket for the Vaido team",
                 "problem": "a problem or symptom: sent to the pharmacist", "stop_calls": "stop the calls: told to press 9",
                 "change": "a question about changing medicines: sent to the pharmacist",
                 "pharmacist": "talk to the pharmacist", "delivery": "send the medicines home",
                 "refill": "keep the medicines ready", "schedule": "hear my medicines",
                 "question": "a question: sent to the pharmacist", "unclear": "not clear: sent to the pharmacist"}


def _norm(text: str) -> str:
    return " " + " ".join(re.sub(r"[?!,.।]", " ", (text or "").lower()).split()) + " "


def intent(text: str, use_llm: bool = False) -> dict:
    """-> {"intent", "source"}. A symptom anywhere wins (the reply router's keywords, which a model can't downgrade)."""
    t = _norm(text)
    if vaido_reply.keyword_category(text) == "side_effect_or_problem":
        return {"intent": "problem", "source": "keywords"}
    if any(w in t for w in INTENT_WORDS["stop_calls"]):
        return {"intent": "stop_calls", "source": "keywords"}
    sup = support_intent(t)
    if sup:
        return {"intent": sup, "source": "keywords"}
    for name in INTENT_ORDER:
        if any(w in t for w in INTENT_WORDS[name]):
            if name == "schedule" and any(w in t for w in NOT_JUST_SCHEDULE):
                return {"intent": "change", "source": "keywords"}   # when in doubt, the pharmacist
            return {"intent": name, "source": "keywords"}
    if use_llm:   # the model only sorts; whatever it says, Vaido's answer is still a template or the pharmacist
        r = vaido_reply.classify(text, True)
        cat = r["category"]
        out = {"intent": "problem" if cat == "side_effect_or_problem" else
               "refill" if cat == "missed_dose" else "question", "source": "model",
               "model": r["source"].split("+")[-1] if r["source"].split("+")[-1] in ("sarvam", "gemini") else None}
        if r.get("llm_error"):
            out["llm_error"] = r["llm_error"]
        return out
    return {"intent": "unclear", "source": "keywords"}


class AskIn(BaseModel):
    text: str = Field("", max_length=500)


@router.post("/api/calls/{call_id}/ask")
def ask(call_id: int, body: AskIn):
    """What the patient said on the call-back (already transcribed). Picks one action; never answers in its own words."""
    call, patient = calls().get_call(call_id)
    if not call:
        return err("call_not_found", 404)
    if call["type"] != "callback" or call["status"] != "answered":
        return err("not_a_helpline_call", 409)
    lang, text = patient["language"], body.text.strip()
    if not text:
        return {"intent": None, "say": [], "then": "menu", "menu": menu("callback", lang, patient), "lang": lang}
    use_llm = llm.available() and limits.take_daily()
    it = intent(text, use_llm)
    name, alert_id, then = it["intent"], None, "end"
    if name == "schedule":
        say = calls().schedule_lines(patient, lang)
        then = "menu" if say else "end"
        if not say:
            say, alert_id = to_pharmacist(call, patient, "question_for_pharmacist", text)
    elif name == "stop_calls":
        say, then = [i18n.v("say_stop_by_key", lang)], "menu"
    elif name in SUPPORT_WORDS:
        from . import vaido_support
        then = "menu"
        with db().conn() as c:
            if name in SUPPORT_TICKETS:
                tid = vaido_support.raise_ticket(c, "patient_helpline", text, SUPPORT_TICKETS[name], patient["store_id"],
                                                 patient["id"], patient["name"])
                vaido_support.log_question(c, "patient_helpline", text, name, False, "keywords", patient["store_id"],
                                           patient["id"], tid)
                say = [i18n.v("sup_noted", lang)]
            else:
                vaido_support.log_question(c, "patient_helpline", text, name, True, "keywords", patient["store_id"],
                                           patient["id"])
                say = [i18n.v(name, lang, pharmacy=patient["pharmacy_name"], pharmacist=patient["pharmacist_name"])]
    elif name == "refill":
        say = refill_all(call, patient, delivery=False)
    elif name == "delivery":
        if store_delivers(patient["store_id"]):
            say = refill_all(call, patient, delivery=True)
        else:
            say = [i18n.v("say_no_delivery", lang, pharmacy=patient["pharmacy_name"])] + refill_all(call, patient, False)
    else:
        kind = {"problem": "problem_reported", "change": "question_for_pharmacist",
                "question": "question_for_pharmacist"}.get(name, "call_pharmacist")
        say, alert_id = to_pharmacist(call, patient, kind, text)
    with db().conn() as c:
        c.execute("UPDATE calls SET transcript = ?, category = ?, keypress = COALESCE(keypress, 'voice') WHERE id = ?",
                  (text, name, call_id))
    out = {"intent": name, "label": INTENT_LABELS.get(name, name), "source": it["source"], "alert_id": alert_id,
           "say": say, "then": then, "lang": lang}
    if then == "menu":
        out["menu"] = menu("callback", lang, patient)
    return out


class MissedCallIn(BaseModel):
    delay_s: int = Field(CALLBACK_DELAY_S, ge=0, le=30)


@router.post("/api/phone/{patient_id}/missed-call")
def missed_call(patient_id: int, body: MissedCallIn | None = None):
    """She rings the pharmacy and cuts it: Vaido calls her back in a few seconds (simulated phone)."""
    from datetime import timedelta
    patient = calls().patient_ctx(patient_id)
    if not patient:
        return err("patient_not_found", 404)
    open_cb = db().one("SELECT id FROM calls WHERE patient_id = ? AND type = 'callback' "
                       "AND status IN ('scheduled', 'ringing', 'answered')", (patient_id,))
    if open_cb:
        return {"call_id": open_cb["id"], "rings_in_s": 0, "already": True}
    # a reminder call due now rings first; her missed call only counts when her line is free
    calls().tick()
    busy = db().one(f"SELECT id, type FROM calls WHERE patient_id = ? AND {calls().PATIENT_CALLS} "
                    "AND status IN ('ringing', 'answered')", (patient_id,))
    if busy:
        return err("line_busy", 409, call_id=busy["id"], call_type=busy["type"])
    delay = body.delay_s if body else CALLBACK_DELAY_S
    when = clock_now() + timedelta(seconds=delay)
    with db().conn() as c:
        cid = c.execute("INSERT INTO calls(patient_id, type, scheduled_at) VALUES (?, 'callback', ?)",
                        (patient_id, iso(when))).lastrowid
    return {"call_id": cid, "rings_in_s": delay, "already": False}


# ------------------------------------------------------------------ the store's delivery switch

class DeliveryIn(BaseModel):
    delivers: bool


@router.post("/api/stores/{store_id}/delivery")
def set_delivery(store_id: int, body: DeliveryIn):
    if not vaido_api.store_or_none(store_id):
        return err("store_not_found", 404)
    with db().conn() as c:
        c.execute("UPDATE stores SET delivers = ? WHERE id = ?", (int(body.delivers), store_id))
    return {"store_id": store_id, "delivers": body.delivers}


# ------------------------------------------------------------------ the pharmacist's reply, translated

class ReplyDraftIn(BaseModel):
    text: str = Field(min_length=2, max_length=300)


def _numbers(text: str) -> list[str]:
    import unicodedata
    digits = "".join(str(unicodedata.digit(ch)) if ch.isdigit() else ch for ch in text)
    return sorted(re.findall(r"\d+(?:\.\d+)?", digits))


def _alert_patient(alert_id: int) -> tuple[dict | None, dict | None]:
    alert = db().one("SELECT * FROM alerts WHERE id = ?", (alert_id,))
    return (alert, calls().patient_ctx(alert["patient_id"])) if alert else (None, None)


@router.post("/api/inbox/{alert_id}/reply/preview")
def reply_preview(alert_id: int, body: ReplyDraftIn):
    """Translate the pharmacist's message into the patient's language and back, for the pharmacist to check."""
    alert, patient = _alert_patient(alert_id)
    if not alert:
        return err("alert_not_found", 404)
    lang, text = patient["language"], body.text.strip()
    if lang == "en":
        return {"lang": lang, "translated": text, "back": text, "warnings": []}
    if not sarvam_client.enabled() and not sarvam_client.translation_cached(text, lang):
        return err("translation_unavailable", 503,
                   message="Translation needs the Sarvam key. Call the patient instead.")
    try:
        fwd = sarvam_client.translate(text, lang, "auto")
        back = sarvam_client.translate(fwd["text"], "en", lang)
    except sarvam_client.SarvamError as e:
        return err("translation_failed", 502, code_detail=e.code,
                   message="Could not translate just now. Try again, or call the patient.")
    warnings = []
    if _numbers(text) != _numbers(fwd["text"]) and _numbers(text) != _numbers(back["text"]):
        warnings.append("Check the numbers: they read differently in the translation.")
    return {"lang": lang, "translated": fwd["text"], "back": back["text"], "warnings": warnings}


class ReplySendIn(BaseModel):
    text: str = Field(min_length=2, max_length=300)
    translated: str = Field(min_length=1, max_length=600)
    back: str = Field("", max_length=600)
    sent_by: str = Field(min_length=1, max_length=60)


@router.post("/api/inbox/{alert_id}/reply/send")
def reply_send(alert_id: int, body: ReplySendIn):
    """The pharmacist approved the translation: her phone rings with the message (simulated call)."""
    alert, patient = _alert_patient(alert_id)
    if not alert:
        return err("alert_not_found", 404)
    now = iso(clock_now())
    with db().conn() as c:
        cid = c.execute("INSERT INTO calls(patient_id, type, scheduled_at) VALUES (?, 'pharmacist_message', ?)",
                        (patient["id"], now)).lastrowid
        mid = c.execute("INSERT INTO pharmacist_messages(alert_id, patient_id, call_id, text, language, translated, "
                        "back_translation, sent_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (alert_id, patient["id"], cid, body.text.strip(), patient["language"], body.translated.strip(),
                         body.back.strip(), body.sent_by, now)).lastrowid
        if alert["status"] == "open":
            c.execute("UPDATE alerts SET status = 'called', called_at = ? WHERE id = ?", (now, alert_id))
    return {"message_id": mid, "call_id": cid, "patient_id": patient["id"]}


def latest_message(alert_id: int) -> dict | None:
    m = db().one("SELECT m.*, c.status AS call_status FROM pharmacist_messages m LEFT JOIN calls c ON c.id = m.call_id "
                 "WHERE m.alert_id = ? ORDER BY m.id DESC LIMIT 1", (alert_id,))
    if m:
        m["state"] = ("heard" if m["heard_at"] else "answered" if m["call_status"] == "completed"
                      else "not_answered" if m["call_status"] in ("no_answer", "skipped") else "calling")
    return m
