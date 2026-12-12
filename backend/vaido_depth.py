"""Under the hood: what Vaido does beyond the APIs, made visible for mentors.

- GET  /api/depth          each layer (our code, the API it uses, its fallback, live status) and live counts
- POST /api/depth/outage   pretend Sarvam is down (auto-off after 10 minutes) to watch the fallbacks
- POST /api/depth/trace    one sentence, step by step: which rule fired, whether a model was asked, what is said
Nothing here changes what Vaido says: the trace runs the same functions the calls and the Counter use."""
import os
import re
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from . import (i18n, limits, llm, outage, sarvam_client, vaido_api, vaido_helpline, vaido_meds, vaido_reply, vaido_support,
               vaido_voice)

router = APIRouter()


def db():
    return vaido_api.db


def _status() -> str:
    if not sarvam_client.api_key():
        return "key_not_set"
    return "simulated_outage" if outage.on() else "ok"


def layers(sarvam_ok: bool) -> list[dict]:
    phone = os.environ.get("CALL_PROVIDER", "simulated")
    live = "Sarvam" if sarvam_ok else "Fallback"
    models = llm.providers()
    model_now = f"Rules + {models[0]}" if models else "Rules only"
    return [
        {"id": "hear", "name": "Hearing", "ours": "Mixed-language mode; spoken numbers in 4 languages turned into digits "
         "(\"rendu\", \"do\", \"ఎరడు\" → 2); an energy-based voice detector ends each turn", "api": "Sarvam speech-to-text",
         "fallback": "The browser's own speech recognition, or typing (Wispr Flow works in every text box)", "now": live},
        {"id": "rx", "name": "Reading prescriptions", "ours": "A rules parser for how pharmacists talk: 1-0-1, BD/TDS, "
         "\"morning and night\", \"subah\", \"raat ko\", several medicines in one sentence, SOS flagged",
         "api": "None", "fallback": "Not needed: no AI is used here at all", "now": "Rules"},
        {"id": "sort", "name": "Sorting what patients say", "ours": "Keyword lists in Telugu, Kannada, Hindi and English, "
         "symptoms checked first; a model can never downgrade a symptom", "api": "Sarvam model, then Google Gemini if Sarvam fails; only to pick a category",
         "fallback": "Rules only: anything unclear goes to the pharmacist", "now": model_now},
        {"id": "speak", "name": "Speaking", "ours": f"{sum(1 for _ in i18n.VAIDO)} fixed patient lines × 4 languages; "
         "calls name the pharmacy; reminders under 45 seconds", "api": "Sarvam text-to-speech",
         "fallback": "Recorded demo audio, then the browser's voice", "now": live},
        {"id": "translate", "name": "Pharmacist's reply in her language", "ours": "Back-translation shown before sending; "
         "any number that changed is flagged", "api": "Sarvam translation",
         "fallback": "\"Call the patient instead\": nothing is sent unchecked", "now": live},
        {"id": "calls", "name": "Calls", "ours": "Call engine: consent first, one call per phone at a time, retries, "
         "press 9 stops every call", "api": "Twilio (built, switched off)" if phone != "twilio" else "Twilio",
         "fallback": "The on-screen patient phone", "now": "On-screen phone" if phone != "twilio" else "Real calls"},
        {"id": "support", "name": "Vaido support", "ours": f"A written guide of {len(vaido_support.GUIDE)} answers; "
         "medicine questions refused; the rest become tickets", "api": "Sarvam model, then Google Gemini; only to pick an answer",
         "fallback": "Keywords only, then a ticket for the Vaido team",
         "now": f"Guide + {models[0]}" if models else "Guide only"},
    ]


def _count(sql: str, args: tuple = ()) -> int:
    row = db().one(sql, args)
    return int(list(row.values())[0] or 0) if row else 0


def live_counts() -> list[dict]:
    q = _count
    return [
        {"label": "Calls rung", "value": q("SELECT COUNT(*) FROM calls WHERE status NOT IN ('scheduled','skipped')"),
         "sub": f"{q('SELECT COUNT(*) FROM calls WHERE status IN (?, ?)', ('answered', 'completed'))} answered"},
        {"label": "Patient answers handled", "value": q("SELECT COUNT(*) FROM calls WHERE category IS NOT NULL "
                                                        "OR keypress IS NOT NULL"),
         "sub": "key presses and spoken replies"},
        {"label": "Sent to the pharmacist", "value": q("SELECT COUNT(*) FROM alerts"),
         "sub": f"{q('SELECT COUNT(*) FROM alerts WHERE type = ?', ('problem_reported',))} were symptoms or problems"},
        {"label": "Consents recorded", "value": q("SELECT COUNT(*) FROM consents"),
         "sub": f"{q('SELECT COUNT(*) FROM consents WHERE withdrawn_at IS NOT NULL')} withdrawn by pressing 9"},
        {"label": "Refills brought back", "value": q("SELECT COUNT(*) FROM refill_orders WHERE status = 'collected'"),
         "sub": f"{q('SELECT COUNT(*) FROM refill_orders')} refill requests"},
        {"label": "Support answered from the guide", "value": q("SELECT COUNT(*) FROM support_questions WHERE answered = 1"),
         "sub": f"of {q('SELECT COUNT(*) FROM support_questions')} questions"},
    ]


@router.get("/api/depth")
def depth():
    status = _status()
    return {"sarvam": {"status": status, **limits.daily_used()}, "models": llm.providers(),
            "gemini": {"on": llm.gemini_enabled(), "model": llm.gemini_model()},
            "outage": {"on": outage.on(), "remaining_s": outage.remaining_s()},
            "layers": layers(status == "ok"), "counts": live_counts(),
            "built": {"medicines_known": len(vaido_meds.COMMON), "patient_lines": len(i18n.VAIDO),
                      "guide_articles": len(vaido_support.GUIDE),
                      "symptom_words": len(vaido_reply.KEYWORDS["side_effect_or_problem"])}}


class OutageIn(BaseModel):
    on: bool


@router.post("/api/depth/outage")
def set_outage(body: OutageIn):
    outage.set_on(body.on)
    return {"on": outage.on(), "remaining_s": outage.remaining_s(), "status": _status()}


# ------------------------------------------------------------------ trace

class TraceIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    kind: Literal["patient", "prescription", "support"] = "patient"
    lang: Literal["te", "kn", "hi", "en"] = "te"


def _reply_hit(words, text: str) -> str | None:
    t = vaido_reply._norm(text)
    for w in words:
        if (w in t) if not w.isascii() or " " in w or w == "?" else re.search(rf"\b{re.escape(w)}", t):
            return w.strip()
    return None


def _in_hit(words, t: str) -> str | None:
    return next((w.strip() for w in words if w in t), None)


def _names() -> dict:
    row = db().one("SELECT s.pharmacist_name, p.name AS pharmacy_name FROM stores s JOIN pharmacies p ON p.id = s.pharmacy_id "
                   "ORDER BY s.id LIMIT 1") or {}
    return {"pharmacy": row.get("pharmacy_name", "the pharmacy"), "pharmacist": row.get("pharmacist_name", "the pharmacist")}


def _lines(keys: list[str], lang: str) -> list[dict]:
    kw = _names()
    return [{"en": i18n.v(k, "en", **kw), "native": i18n.v(k, lang, **kw) if lang != "en" else None} for k in keys]


def _use_model() -> bool:
    return llm.available() and limits.take_daily()


def _who(provider: str | None) -> str:
    return {"sarvam": "Sarvam", "gemini": "Google Gemini"}.get(provider or "", "the model")


def trace_patient(text: str, lang: str) -> dict:
    t = vaido_helpline._norm(text)
    checks = [
        ("Symptom or problem words", _reply_hit(vaido_reply.KEYWORDS["side_effect_or_problem"], text),
         "Checked first, in 4 languages. A model can't override it."),
        ("\"Stop the calls\" words", _in_hit(vaido_helpline.INTENT_WORDS["stop_calls"], t), "Consent can always be withdrawn."),
        ("A question about Vaido itself", (vaido_helpline.support_intent(t) or None),
         "Skipped if the sentence mentions a medicine, the pharmacist or a refill."),
    ]
    for name in vaido_helpline.INTENT_ORDER[1:]:
        checks.append((f"{name.capitalize()} words", _in_hit(vaido_helpline.INTENT_WORDS[name], t), ""))
    use_model = _use_model()
    result = vaido_helpline.intent(text, use_model)
    steps, decided = [], False
    for label, hit, note in checks:
        steps.append({"label": label, "hit": bool(hit) and not decided, "matched": hit, "note": note,
                      "skipped": decided})
        decided = decided or bool(hit)
    if decided:
        steps.append({"label": "AI model", "hit": False, "matched": None, "skipped": True,
                      "note": "Not asked: a rule already decided."})
    else:
        asked = result["source"] == "model"
        failed = asked and not result.get("model")
        steps.append({"label": "AI model", "hit": asked and not failed, "skipped": False,
                      "matched": f"{result['intent']} · by {_who(result.get('model'))}" if asked and not failed else None,
                      "note": ("Every model failed, so the pharmacist decides." if failed
                               else f"{_who(result.get('model'))} picked a category. It never writes what she hears." if asked
                               else "Off (no model, outage or daily limit): rules only, so the pharmacist decides.")})
    name = result["intent"]
    alert = name in ("problem", "change", "question", "pharmacist", "unclear")
    if name in vaido_helpline.SUPPORT_TICKETS:
        keys, alert = ["sup_noted"], False
    elif name in vaido_helpline.SUPPORT_WORDS:
        keys = [name]
    elif name == "stop_calls":
        keys = ["say_stop_by_key"]
    elif alert:
        keys = ["say_pharmacist_will_call", "say_goodbye"]
    else:
        keys = []
    described = {"schedule": "Her confirmed schedule, read from the prescription the pharmacist confirmed.",
                 "refill": "The refill line: Vaido asks the pharmacy to keep her medicines ready.",
                 "delivery": "The refill line, sent home if this pharmacy delivers."}.get(name)
    return {"steps": steps, "intent": name, "label": vaido_helpline.INTENT_LABELS.get(name, name),
            "source": result["source"], "says": _lines(keys, lang), "says_note": described,
            "alert": alert and name not in vaido_helpline.SUPPORT_WORDS,
            "model_used": result["source"] == "model" and bool(result.get("model")), "model": _who(result.get("model"))
            if result.get("model") else None}


def trace_prescription(text: str) -> dict:
    norm = vaido_voice.normalize_spoken(vaido_voice.clean(text))
    segs = [s for line in re.split(r"[\n;]+", text) if line.strip()
            for s in (vaido_voice.split_medicines(vaido_voice.normalize_spoken(vaido_voice.clean(line))) or [line])]
    rows = vaido_api.parse_counter_text(text)
    back = vaido_voice.readback(rows)
    steps = [
        {"label": "Cleaned the words", "hit": True, "matched": norm, "note": "Spoken numbers become digits; filler words go."},
        {"label": f"Split into {len(segs)} part{'s' if len(segs) != 1 else ''}", "hit": True, "matched": " | ".join(segs),
         "note": "At every known medicine name, new line or \"then\"."},
        {"label": f"Read {len(rows)} medicine{'s' if len(rows) != 1 else ''}", "hit": bool(rows), "matched": None,
         "note": "Rules only. No AI model reads a prescription."},
        {"label": "Checked what's missing", "hit": True, "matched": None,
         "note": "Nothing is guessed: a missing time, food or day count is asked for."},
    ]
    return {"steps": steps, "rows": [{**r, "needs": vaido_voice.row_needs(r)} for r in rows],
            "readback": back["text"], "model_used": False}


def trace_support(text: str) -> dict:
    t = vaido_support._norm(text)
    use_model = _use_model()
    r = vaido_support.route(text, use_model)
    art, _score = vaido_support.match_article(text)
    team = _in_hit(vaido_support.TEAM_WORDS, t)
    med = _in_hit(vaido_support.MEDICINE_WORDS, t)
    steps = [
        {"label": "Reports a fault or asks for a person", "hit": bool(team), "matched": team, "note": "Becomes a ticket."},
        {"label": "Matches the written guide", "hit": bool(art) and not team, "matched": art,
         "note": f"{len(vaido_support.GUIDE)} answers written by the Vaido team."},
        {"label": "A medicine question", "hit": bool(med) and not team and not art, "matched": med,
         "note": "Support never advises on medicines."},
        {"label": "AI model", "hit": r["source"] == "model" and r["action"] == "answer", "matched": r["article"] if r["source"] == "model" else None,
         "skipped": bool(team or art or med),
"note": (f"{_who(r.get('model'))} picked one of the guide's answers." if r.get("model")
                  else "May only pick one of the guide's answers." if use_model else "Off: keywords only.")},
    ]
    a = vaido_support.ARTICLES.get(r["article"] or "")
    answer = (vaido_support.MEDICINE_REPLY if r["action"] == "medicine" else a["answer"] if r["action"] == "answer" and a
              else "A ticket for the Vaido team" + (f" (with the \"{a['title']}\" answer meanwhile)" if a else ""))
    return {"steps": steps, "action": r["action"], "source": r["source"], "answer": answer,
            "model_used": bool(r.get("model")), "model": _who(r.get("model")) if r.get("model") else None}


@router.post("/api/depth/trace")
def trace(body: TraceIn):
    out = (trace_patient(body.text, body.lang) if body.kind == "patient"
           else trace_prescription(body.text) if body.kind == "prescription" else trace_support(body.text))
    return {"kind": body.kind, "sarvam": _status(), **out}
