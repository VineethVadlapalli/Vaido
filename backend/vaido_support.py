"""Vaido support: an AI agent that answers pharmacists' and patients' questions about the product, and raises a
ticket for the Vaido team when it cannot.

Safety by construction, like the rest of Vaido: every answer is a written guide article below (or, for patients, a
template in i18n), never words a model made up. A model may only pick WHICH article fits; it cannot write the answer.
Questions about medicines, doses or symptoms are never answered here: pharmacists are told support can't advise on
medicines, and patients' questions keep going to their pharmacist through the helpline (vaido_helpline).
"""
from __future__ import annotations

import json
import re
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from . import limits, llm, vaido_api

router = APIRouter()
err = vaido_api.err


def db():
    return vaido_api.db

# ------------------------------------------------------------------ the guide (pharmacy staff, English)
# words: matched as substrings of the lower-cased question, padded with spaces (a word that could sit inside
# another word carries its own spaces). The article with the most matching words wins.
GUIDE = [
    {"id": "enrol", "title": "How do I enrol a patient?",
     "words": ["enrol", "enroll", "register", "add a patient", "new patient", "sign up a patient", "onboard"],
     "answer": "Open Counter. Say or type the prescription (tap the mic, or dictate with Wispr Flow), check each "
               "medicine line and say or tap Confirm. Choose the patient's language and play the schedule aloud. "
               "Record their consent, then tap Enrol patient. The welcome call rings about 15 seconds later, while the patient is still at the counter.",
     "link": ["counter", "Open Counter"]},
    {"id": "consent", "title": "How does consent work?",
     "words": ["consent", "permission", "agree", "opt in", "opt-in"],
     "answer": "Consent comes first. At the Counter, play the consent line in the patient's language and tap Record "
               "consent with what they agreed to: reminder calls, refill calls, family alerts. Vaido only makes the "
               "calls they agreed to, and they can stop all calls by pressing 9 on any call.",
     "link": ["counter", "Open Counter"]},
    {"id": "no_call", "title": "Why didn't my patient get a call?",
     "words": ["didn't get a call", "did not get a call", "didnt get a call", "no call", "not getting call",
               "not ringing", "didn't ring", "did not ring", "never rang", "call didn't", "call did not",
               "not received", "didn't receive", "did not receive", "no calls", "get a call", "got a call",
               "getting a call", "receive a call", "receive the call", "get the call", "get any call"],
     "answer": "Check three things. 1) The patient was enrolled and agreed to calls. 2) The call is due yet: the "
               "welcome call rings about 15 seconds after enrolment, check-in calls 30 minutes after their last dose "
               "time, refill calls at 11 AM three days before the tablets run out. 3) In this demo, calls ring on the "
               "on-screen Patient phone; real phone calls are switched on per pharmacy after setup.",
     "link": ["vphone", "Open Patient phone"]},
    {"id": "call_schedule", "title": "When does Vaido call patients?",
     "words": ["when does vaido call", "when will vaido call", "when do calls", "how often", "call timing",
               "calls timing", "what time does", "which time", "schedule of calls", "call schedule"],
     "answer": "Welcome call about 15 seconds after enrolment. Check-in calls 30 minutes after the patient's last dose "
               "time of the day: every day during an antibiotic course; for long-term medicines the next day, then "
               "weekly for 8 weeks. Refill calls at 11 AM, three days before the tablets run out. Reminder calls stay "
               "under 45 seconds."},
    {"id": "edit_patient", "title": "How do I change a patient's language or prescription?",
     "words": ["change language", "change the language", "change their language", "wrong language", "edit patient",
               "patient language", "patient's language", "patients language", "change a patient", "change patient",
               "language of a patient", "language of the patient", "update their",
               "edit a patient", "update patient", "update a patient", "update the prescription", "new prescription",
               "change prescription", "change the prescription", "re-enrol", "reenrol", "wrong name", " edit "],
     "answer": "Enrol them again at the Counter with the same phone number. Vaido updates their name and language and "
               "replaces their future calls with the new prescription; past calls stay in their history.",
     "link": ["counter", "Open Counter"]},
    {"id": "stop_calls", "title": "How does a patient stop the calls?",
     "words": ["stop calls", "stop the calls", "stop calling", "opt out", "opt-out", "unsubscribe", "withdraw",
               "no more calls", "press 9"],
     "answer": "The patient presses 9 on any call. Vaido stops calling them and records it. To start again, enrol them "
               "at the Counter and record their consent again."},
    {"id": "alerts", "title": "What do I do with an alert?",
     "words": ["alert", "inbox", "pressed 2", "call back a patient", "call the patient back", "reply to a patient",
               "patient's message", "patient message", "reply to the patient"],
     "answer": "Alerts lists patients who pressed 2, left a message, or missed two calls in a row. Call them back from "
               "the counter phone and tap Called, then Resolve when it's sorted. You can also reply in any language "
               "(type, tap the mic, or dictate with Wispr Flow): Vaido shows the translation back to you before the "
               "patient hears it on a short call.",
     "link": ["inbox", "Open Alerts"]},
    {"id": "refills", "title": "How do refill calls and Pickups work?",
     "words": ["refill", "pickup", "pick up", "pick-up", "keep ready", "collected", "pack the order", "orders"],
     "answer": "Three days before a long-term medicine runs out, Vaido calls the patient. If they press 1, the order "
               "appears in Pickups. Pack it and tap Ready: Vaido calls to say it's ready. Tap Collected when they "
               "pick it up, and the Shop owner screen counts it as a refill kept, in rupees.",
     "link": ["pickups", "Open Pickups"]},
    {"id": "delivery", "title": "Can patients ask for home delivery?",
     "words": ["deliver", "delivery", "home delivery", "send home"],
     "answer": "Only if you switch on We deliver on the Pickups screen. Then refill calls and the patient helpline "
               "offer home delivery; otherwise they offer pickup only.",
     "link": ["pickups", "Open Pickups"]},
    {"id": "family", "title": "How do family alerts work?",
     "words": ["family", " son ", "daughter", "caregiver", "relative", "voice note"],
     "answer": "If the patient agreed to family alerts, Vaido calls their family member after the patient misses two "
               "calls in a row. The family hears only what the patient agreed to share, never what the patient said "
               "on a call. A family member can also record a short voice note, which you approve before it plays on "
               "the patient's calls.",
     "link": ["family", "Open Family"]},
    {"id": "helpline", "title": "Can patients call Vaido themselves?",
     "words": ["missed call", "helpline", "call in", "call vaido", "patients call us", "patient call us", "call the pharmacy",
               "call us back"],
     "answer": "Yes. The patient gives a missed call to the pharmacy's Vaido number and Vaido calls them back within "
               "seconds. They can hear their medicines, ask for a refill or delivery, or ask for you. Anything about "
               "symptoms or changing medicines comes to you as an alert. In this demo, use Give a missed call to the "
               "pharmacy on the Patient phone.",
     "link": ["vphone", "Open Patient phone"]},
    {"id": "shop_names", "title": "How do I change our shop's name or add a branch?",
     "words": ["shop name", "pharmacy name", "store name", "our name", "rename", "branch", "add store", "add a store",
               "another store", "change the name", "pharmacist name", "our place", "location"],
     "answer": "Open Your pharmacy. Type the shop's name, each store's place and pharmacist, and tap Save; Add store adds "
               "a branch. Every call, consent line and briefing then says your names.",
     "link": ["setup", "Open Your pharmacy"]},
    {"id": "owner", "title": "What does the Shop owner screen show?",
     "words": ["owner", "dashboard", "revenue", "rupees", "report", "briefing", "how much money", "earn", "profit",
               "pay for itself"],
     "answer": "Refills Vaido brought back, in rupees, and refills lost; consent and call-answer rates; problem alerts "
               "per store; and a closing briefing read aloud in Telugu, Kannada, Hindi or English, with numbers only "
               "and no patient names.",
     "link": ["owner", "Open Shop owner"]},
    {"id": "messages", "title": "Can Vaido send WhatsApp or SMS messages?",
     "words": ["whatsapp", "sms", "text message", "send a message", "send messages", "message patients"],
     "answer": "Not yet. Vaido reaches patients by short voice calls, which work on any phone, including basic "
               "phones without internet. WhatsApp and SMS are not built yet."},
    {"id": "billing", "title": "Can Vaido read our billing software?",
     "words": ["billing", "csv", "import", "software", "marg", "export", "excel"],
     "answer": "Yes, as a file. Export your bills as CSV and import them on the Shop owner screen (try Import the "
               "sample). Vaido matches bill lines to patients by phone number to count refills that came back.",
     "link": ["owner", "Open Shop owner"]},
    {"id": "languages", "title": "Which languages does Vaido speak?",
     "words": ["language", "telugu", "kannada", "hindi", "tamil", "malayalam", "marathi", "bengali"],
     "answer": "Telugu, Kannada, Hindi and English for patients. You can type or speak in any of them, mixed with "
               "English. More Indian languages are planned."},
    {"id": "price", "title": "What does Vaido cost?",
     "words": ["price", "pricing", "cost", "subscription", " fee", "charges", " plan ", "how much is vaido",
               "how much does vaido"],
     "answer": "The planned price is ₹699 a month per store (Starter ₹499 for up to 100 patients, Standard ₹899 for up "
               "to 250). Calls are free for patients. These prices are planned, not final, until a pilot."},
    {"id": "medical", "title": "Does Vaido give medical advice?",
     "words": ["medical advice", "give advice", "diagnos", "does vaido advise", "does it advise"],
     "answer": "No. Vaido only repeats what the doctor and pharmacist decided. Any symptom, side effect, or question "
               "about changing a medicine comes to you as an alert, and the patient hears \"Your pharmacist will "
               "call you.\"",
     "link": ["intended", "Open Intended use"]},
    {"id": "privacy", "title": "Who can see patient information?",
     "words": ["privacy", "private", "patient data", "secure", "security", "confidential", "who can see",
               "who sees", "share data", "sharing"],
     "answer": "Patient records are for your pharmacy's staff. Family members hear only what the patient agreed to "
               "share, never what the patient said on a call. Everything in this demo is made up.",
     "link": ["intended", "Open Intended use"]},
    {"id": "real_calls", "title": "Does Vaido call real phones?",
     "words": ["real call", "real phone", "actual call", "actual phone", "phone number", "caller id", " sim ",
               "twilio", "exotel"],
     "answer": "In this demo the patient's phone is on screen. Real calls are built and are switched on per pharmacy "
               "after setup, only to patients who agreed to calls."},
    {"id": "login", "title": "How do I log in or add staff?",
     "words": ["login", "log in", "logout", "log out", "password", "account", "staff", "sign in", "username"],
     "answer": "Separate logins for each pharmacy and its staff are coming next. Today this demo link is shared and "
               "holds made-up patients only."},
    {"id": "voice", "title": "Can I speak instead of typing?",
     "words": ["dictate", "wispr", " mic", "microphone", "voice typing", "speak instead", "talk instead"],
     "answer": "Yes. Tap the mic, or dictate with Wispr Flow into any text box. At the Counter, Vaido reads the "
               "prescription back and you say confirm."},
    {"id": "qr", "title": "What does the strip QR reader do?",
     "words": [" qr", "scan", "strip", "barcode"],
     "answer": "At the Counter, the QR reader reads the label printed on a medicine strip (name, batch, expiry, maker) "
               "to fill the line faster. It does not check whether a medicine is genuine.",
     "link": ["counter", "Open Counter"]},
    {"id": "time_bar", "title": "What is the time bar at the bottom?",
     "words": ["time bar", "clock", "next call", "+1 day", "+7 days", "refill date", "jump"],
     "answer": "It moves the demo's clock so calls that are days away ring now. Next call jumps to the next scheduled "
               "call, Refill date to the next refill call, +1 day and +7 days move ahead, and ↺ goes back to now."},
]
ARTICLES = {a["id"]: a for a in GUIDE}

# Reported faults and asks for a person go to the Vaido team even when an article is related.
TEAM_WORDS = ["not working", "doesn't work", "does not work", "isn't working", "is not working", "error", "broken",
              "crash", " bug", "stuck", "failed", "fails",
              "talk to a person", "talk to someone", "speak to someone", "human", "support team", "complaint",
              "call me back", "refund"]
# Questions about medicines themselves: support never answers these.
MEDICINE_WORDS = ["interaction", "dosage", " dose of", "side effect", "safe to take", "take with", "together with",
                  "overdose", "pregnan", "contraindic", "can i give", "should i give", "how many mg", " mg ",
                  "substitute", "generic for", "instead of"]

MEDICINE_REPLY = ("Vaido support helps with using Vaido only. It can't advise on medicines, doses or interactions: "
                  "please check with the prescribing doctor.")


def _norm(text: str) -> str:
    return " " + " ".join(re.sub(r"[?!,.।:;\"]", " ", (text or "").lower()).split()) + " "


def match_article(text: str) -> tuple[str | None, int]:
    t = _norm(text)
    best, score = None, 0
    for a in GUIDE:
        s = sum(1 for w in a["words"] if w in t)
        if s > score:
            best, score = a["id"], s
    return best, score


def model_article(text: str) -> tuple[str | None, str | None]:
    """The model only picks an article id (or none). Whatever it returns, the answer is the article's own text."""
    ids = [a["id"] for a in GUIDE]
    system = ("You route questions from pharmacy staff to the help article of a pharmacy calling product called Vaido. "
              "Pick the ONE article whose title answers the question, or \"none\" if none clearly does. Questions about "
              "medicines, doses, interactions or symptoms are always \"none\". Return only JSON.")
    user = json.dumps({"question": text, "articles": [{"id": a["id"], "title": a["title"]} for a in GUIDE]},
                      ensure_ascii=False)
    schema = {"type": "object", "properties": {"article": {"type": "string", "enum": ids + ["none"]}},
              "required": ["article"], "additionalProperties": False}
    try:
        out, provider = llm.ask(system, user, schema)
    except Exception:   # noqa: BLE001 - any model failure falls back to a ticket, never to a guess
        return None, None
    pick = out.get("article") if isinstance(out, dict) else None
    return (pick if pick in ARTICLES else None), provider


def route(text: str, use_llm: bool = False) -> dict:
    """-> {"action": "answer" | "medicine" | "ticket", "article": id|None, "source"}"""
    t = _norm(text)
    art, score = match_article(text)
    if any(w in t for w in TEAM_WORDS):
        return {"action": "ticket", "article": art, "source": "keywords", "kind": "fault_or_person"}
    if art:
        return {"action": "answer", "article": art, "source": "keywords"}
    if any(w in t for w in MEDICINE_WORDS):
        return {"action": "medicine", "article": None, "source": "keywords"}
    if use_llm:
        pick, provider = model_article(text)
        if pick:
            return {"action": "answer", "article": pick, "source": "model", "model": provider}
    return {"action": "ticket", "article": None, "source": "model" if use_llm else "keywords", "kind": "not_in_guide"}


# ------------------------------------------------------------------ storage

def now_iso() -> str:
    return vaido_api.iso(vaido_api.clock_now())


def raise_ticket(c, channel: str, question: str, kind: str, store_id: int | None = None,
                 patient_id: int | None = None, asked_by: str = "") -> int:
    t = now_iso()
    return c.execute("INSERT INTO tickets(channel, store_id, patient_id, asked_by, question, kind, created_at, updated_at) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (channel, store_id, patient_id, asked_by, question.strip()[:500], kind, t, t)).lastrowid


def log_question(c, channel: str, text: str, article: str | None, answered: bool, source: str,
                 store_id: int | None = None, patient_id: int | None = None, ticket_id: int | None = None) -> None:
    c.execute("INSERT INTO support_questions(channel, store_id, patient_id, text, article, answered, source, ticket_id, "
              "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
              (channel, store_id, patient_id, text.strip()[:500], article, int(answered), source, ticket_id, now_iso()))


# ------------------------------------------------------------------ routes: pharmacy staff

class SupportAskIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    store_id: int | None = None
    channel: Literal["chat", "call"] = "chat"
    asked_by: str = Field("", max_length=60)


@router.get("/api/support/guide")
def guide():
    """Starter questions for the Help screen."""
    return {"articles": [{"id": a["id"], "title": a["title"]} for a in GUIDE]}


@router.post("/api/support/ask")
def ask(body: SupportAskIn):
    text = body.text.strip()
    store = vaido_api.store_or_none(body.store_id) if body.store_id else None
    store_id = store["id"] if store else None
    asked_by = body.asked_by.strip() or (store["pharmacist_name"] if store else "")
    channel = "pharmacist_call" if body.channel == "call" else "pharmacist_chat"
    use_llm = llm.available() and limits.take_daily()
    r = route(text, use_llm)
    art = ARTICLES.get(r["article"]) if r["article"] else None
    out = {"action": r["action"], "source": r["source"], "article": r["article"], "ticket_id": None,
           "title": art["title"] if art else None, "link": art.get("link") if art else None}
    with db().conn() as c:
        if r["action"] == "answer":
            out["answer"] = art["answer"]
            log_question(c, channel, text, art["id"], True, r["source"], store_id)
        elif r["action"] == "medicine":
            out["answer"] = MEDICINE_REPLY
            log_question(c, channel, text, None, True, r["source"], store_id)
        else:
            tid = raise_ticket(c, channel, text, r.get("kind", "not_in_guide"), store_id, None, asked_by)
            log_question(c, channel, text, r["article"], False, r["source"], store_id, ticket_id=tid)
            out["ticket_id"] = tid
            lead = ("I've raised this with the Vaido team" if r.get("kind") == "fault_or_person"
                    else "I couldn't answer that from Vaido's guide, so I've raised it with the Vaido team")
            out["answer"] = f"{lead}: ticket #{tid}. They'll get back to you."
            if art:
                out["related"] = {"title": art["title"], "answer": art["answer"]}
    return out


# ------------------------------------------------------------------ routes: the Vaido team's support desk

CHANNEL_LABELS = {"pharmacist_chat": "Pharmacist, Help chat", "pharmacist_call": "Pharmacist, support call",
                  "patient_helpline": "Patient, helpline call"}
KIND_LABELS = {"not_in_guide": "Not in the guide", "fault_or_person": "Fault or asked for a person",
               "call_time": "Change the call time", "call_language": "Change the call language"}


@router.get("/api/support/tickets")
def tickets(status: str = "open"):
    where = "" if status == "all" else "WHERE t.status = ?"
    args = () if status == "all" else (status,)
    rows = db().all(f"""SELECT t.*, s.town, s.pharmacist_name, ph.name AS pharmacy_name, p.name AS patient_name,
                             p.language AS patient_language
                      FROM tickets t LEFT JOIN stores s ON s.id = t.store_id
                      LEFT JOIN pharmacies ph ON ph.id = s.pharmacy_id LEFT JOIN patients p ON p.id = t.patient_id
                      {where} ORDER BY t.id DESC LIMIT 200""", args)
    for r in rows:
        r["channel_label"] = CHANNEL_LABELS.get(r["channel"], r["channel"])
        r["kind_label"] = KIND_LABELS.get(r["kind"], r["kind"])
    return {"tickets": rows, "stats": stats()}


@router.get("/api/support/stats")
def stats():
    q = db().one("SELECT COUNT(*) AS asked, COALESCE(SUM(answered), 0) AS answered FROM support_questions")
    t = {r["status"]: r["n"] for r in db().all("SELECT status, COUNT(*) AS n FROM tickets GROUP BY status")}
    return {"asked": q["asked"], "answered_by_ai": q["answered"], "open": t.get("open", 0),
            "in_progress": t.get("in_progress", 0), "resolved": t.get("resolved", 0)}


class TicketIn(BaseModel):
    status: Literal["open", "in_progress", "resolved"]
    note: str = Field("", max_length=500)


@router.post("/api/support/tickets/{ticket_id}")
def update_ticket(ticket_id: int, body: TicketIn):
    if not db().one("SELECT id FROM tickets WHERE id = ?", (ticket_id,)):
        return err("ticket_not_found", 404)
    with db().conn() as c:
        c.execute("UPDATE tickets SET status = ?, note = CASE WHEN ? = '' THEN note ELSE ? END, updated_at = ? WHERE id = ?",
                  (body.status, body.note.strip(), body.note.strip(), now_iso(), ticket_id))
    return db().one("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
