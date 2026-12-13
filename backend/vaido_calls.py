"""Vaido calls: provider interface, demo clock controls, the call engine, scripts and the alerts inbox.

Phone calls are SIMULATED for the demo: SimulatedCallProvider only marks a call as ringing and the
on-screen basic-phone widget picks it up. ExotelCallProvider is a stub for real telephony later.

Safety rules enforced here:
- no call rings without an active consent for that purpose (pressing 9 withdraws it)
- every call opens with the pharmacy and pharmacist name and says it is automated; no disease names
- scripts come from i18n templates and confirmed medicine rows only, never from a model
- a reported problem only ever gets "Your pharmacist will call you" and an alert for the pharmacist
"""
import json
import math
import os
import threading
from abc import ABC, abstractmethod
from datetime import datetime, timedelta

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from . import i18n, limits, llm, privacy, vaido_api, vaido_care, vaido_reply
from .vaido_api import clock_now, err, iso

router = APIRouter()

MAX_CALL_SECONDS = 45
DAY_JUMP_TIME = (21, 0)  # "+1 day" lands at 9 PM, after the evening dose-check calls
DECISIVE_KEYS = {"1", "2", "9"}


def db():
    return vaido_api.db


# ------------------------------------------------------------------ providers

class CallProvider(ABC):
    name = "base"

    @abstractmethod
    def ring(self, call: dict, patient: dict, store: dict) -> None:
        """Start the call. The provider later reports answer / keypresses / end through the /api/calls routes."""


class SimulatedCallProvider(CallProvider):
    """Rings the on-screen basic phone: the call row becomes 'ringing' and the widget polls for it."""
    name = "simulated"

    def ring(self, call: dict, patient: dict, store: dict) -> None:
        with db().conn() as c:
            c.execute("UPDATE calls SET status = 'ringing' WHERE id = ? AND status = 'scheduled'", (call["id"],))


class ExotelCallProvider(CallProvider):
    """Real telephony, NOT built. Nothing here calls Exotel.

    TODO (after the hackathon):
    - Register the pharmacy's caller ID and call templates on the DLT portal (TRAI) before any outbound call.
    - POST to Exotel's Calls/connect API with the patient number, caller ID and an ExoML flow URL.
    - ExoML flow: Play (pre-generated bulbul audio for the opening + menu) -> Gather (1 digit, 8 s timeout)
      -> callback to /api/calls/{id}/key; optional Record for the voice reply -> /api/calls/{id}/reply.
    - Status callback (completed / no-answer / busy, duration) -> /api/calls/{id}/end.
    - Enforce the 45 s cap with the flow's max duration; keep EXOTEL_SID / EXOTEL_TOKEN in .env only.
    """
    name = "exotel"

    def ring(self, call: dict, patient: dict, store: dict) -> None:
        raise NotImplementedError("Real telephony is not built: use CALL_PROVIDER=simulated")


def provider() -> CallProvider:
    name = os.environ.get("CALL_PROVIDER", "simulated")
    if name == "twilio":   # real calls, to allowlisted numbers only (see vaido_twilio)
        from .vaido_twilio import TwilioCallProvider
        return TwilioCallProvider()
    return {"exotel": ExotelCallProvider}.get(name, SimulatedCallProvider)()


# ------------------------------------------------------------------ data helpers

def patient_ctx(patient_id: int) -> dict | None:
    return db().one("""SELECT p.*, s.name AS store_name, s.town, s.pharmacist_name, s.phone AS store_phone,
                              ph.name AS pharmacy_name
                       FROM patients p JOIN stores s ON s.id = p.store_id JOIN pharmacies ph ON ph.id = s.pharmacy_id
                       WHERE p.id = ?""", (patient_id,))


def current_medicines(patient_id: int) -> list[dict]:
    rx = db().one("SELECT id FROM prescriptions WHERE patient_id = ? AND confirmed_by_pharmacist = 1 "
                  "ORDER BY id DESC LIMIT 1", (patient_id,))
    return db().all("SELECT * FROM medicines WHERE prescription_id = ? ORDER BY id", (rx["id"],)) if rx else []


def consent_allows(patient_id: int, call_type: str) -> bool:
    if call_type == "callback":
        return True   # she rang us: calling her back once is what she asked for (press 9 still works on it)
    c = vaido_api.active_consent(patient_id)
    if not c:
        return False
    p = c["purposes"]
    if call_type in ("dose_check", "antibiotic_last_days", "course_end"):
        return bool(p.get("reminders"))
    if call_type in ("refill_due", "refill_ready"):
        return bool(p.get("refill_calls"))
    if call_type == "family_alert":
        return bool(p.get("family_alerts"))
    return bool(p.get("reminders") or p.get("refill_calls"))


def add_alert(c, patient: dict, kind: str, transcript: str | None = None, call_id: int | None = None) -> int:
    return c.execute("INSERT INTO alerts(store_id, patient_id, type, transcript, call_id, created_at) "
                     "VALUES (?, ?, ?, ?, ?, ?)",
                     (patient["store_id"], patient["id"], kind, transcript, call_id, iso(clock_now()))).lastrowid


def family_hook(patient_id: int, reason: str, key: str | None = None) -> dict | None:
    """Family alert (simulated call + on-screen notice), only if the patient agreed to family alerts."""
    from . import vaido_family
    return vaido_family.family_hook(patient_id, reason, key)


PATIENT_CALLS = "family_contact_id IS NULL"  # calls to the patient's own phone (family alerts ring elsewhere)


def check_no_answer_twice(patient_id: int) -> bool:
    last = db().all(f"SELECT status FROM calls WHERE patient_id = ? AND {PATIENT_CALLS} "
                    "AND status IN ('answered', 'completed', 'no_answer') "
                    "ORDER BY scheduled_at DESC, id DESC LIMIT 2", (patient_id,))
    if len(last) < 2 or any(r["status"] != "no_answer" for r in last):
        return False
    if db().one("SELECT 1 AS x FROM alerts WHERE patient_id = ? AND type = 'no_answer_twice' AND status != 'resolved'",
                (patient_id,)):
        return False
    with db().conn() as c:
        alert_id = add_alert(c, patient_ctx(patient_id), "no_answer_twice")
    family_hook(patient_id, "no_answer_twice", key=f"alert{alert_id}")
    return True


def mark_no_answer(call_id: int) -> None:
    from . import vaido_courses
    with db().conn() as c:
        c.execute("UPDATE calls SET status = 'no_answer', duration_s = 0 WHERE id = ?", (call_id,))
    call = db().one("SELECT patient_id, family_contact_id FROM calls WHERE id = ?", (call_id,))
    if call["family_contact_id"]:
        return
    pid = call["patient_id"]
    check_no_answer_twice(pid)
    vaido_courses.check_missed(pid)


# ------------------------------------------------------------------ the engine

_TICK_LOCK = threading.RLock()


def tick(now: datetime | None = None) -> list[int]:
    """One tick at a time: two phones polling together must not both ring, then 'miss', the same call."""
    with _TICK_LOCK:
        return _tick(now)


def _tick(now: datetime | None = None) -> list[int]:
    """Ring due calls. Per patient only the LATEST due call rings; older due calls the demo clock jumped
    past are 'skipped' (not counted as answered or missed). A call still ringing when a newer one is due
    was not answered."""
    now = now or clock_now()
    from . import seed_demo
    seed_demo.simulate(now)  # demo data only: simulated patients live on while the demo clock moves
    from . import vaido_refills
    vaido_refills.sweep_lost(now.date())
    from . import vaido_family
    vaido_family.sweep_refills(now.date())
    due = db().all("SELECT * FROM calls WHERE status = 'scheduled' AND scheduled_at <= ? ORDER BY patient_id, "
                   "scheduled_at, id", (iso(now),))
    # one line per phone: the patient's own phone, and the family member's phone
    by_patient: dict[tuple[int, bool], list[dict]] = {}
    for call in due:
        by_patient.setdefault((call["patient_id"], bool(call["family_contact_id"])), []).append(call)
    rang = []
    for (pid, fam), calls in by_patient.items():
        which = "family_contact_id IS NOT NULL" if fam else PATIENT_CALLS
        latest, older = calls[-1], calls[:-1]
        live = db().one(f"SELECT scheduled_at FROM calls WHERE patient_id = ? AND {which} "
                        "AND status IN ('ringing', 'answered') ORDER BY scheduled_at DESC LIMIT 1", (pid,))
        if live and live["scheduled_at"] >= latest["scheduled_at"]:
            # a newer call is already on the phone: these older ones were jumped past
            with db().conn() as c:
                c.executemany("UPDATE calls SET status = 'skipped' WHERE id = ?", [(x["id"],) for x in calls])
            continue
        with db().conn() as c:
            c.executemany("UPDATE calls SET status = 'skipped' WHERE id = ?", [(x["id"],) for x in older])
            c.execute(f"UPDATE calls SET status = 'completed' WHERE patient_id = ? AND {which} AND status = 'answered'",
                      (pid,))
        for stale in db().all(f"SELECT id FROM calls WHERE patient_id = ? AND {which} AND status = 'ringing'", (pid,)):
            mark_no_answer(stale["id"])
        if not consent_allows(pid, latest["type"]):
            with db().conn() as c:
                c.execute("UPDATE calls SET status = 'skipped' WHERE id = ?", (latest["id"],))
            continue
        patient = patient_ctx(pid)
        provider().ring(latest, patient, patient)
        rang.append(latest["id"])
    from . import vaido_courses
    vaido_courses.sweep_courses(now)  # close finished antibiotic courses; their course-end call rings next
    return rang


# ------------------------------------------------------------------ scripts (templates + confirmed rows only)

def schedule_lines(patient: dict, lang: str) -> list[str]:
    meds = current_medicines(patient["id"])
    if not meds:
        return []
    full = vaido_api.schedule_text(meds, lang, patient["pharmacy_name"], calls=True)["lines"]
    return full[1:-1]  # medicine lines only: keeps the call short


def call_medicine(call: dict) -> dict | None:
    return db().one("SELECT * FROM medicines WHERE id = ?", (call["medicine_id"],)) if call.get("medicine_id") else None


def purpose_line(patient: dict, call: dict) -> str:
    """Sentence two of every call: why we are calling. Sentence one never names a medicine or disease."""
    lang, kind = patient["language"], call["type"]
    if kind == "refill_due":
        med = call_medicine(call)
        name = vaido_api.spoken_name(med) if med else ""
        days = (datetime.fromisoformat(med["supply_until"]).date() - clock_now().date()).days if med and med.get(
            "supply_until") else vaido_api.REFILL_LEAD_DAYS
        return (i18n.v("call_purpose_refill", lang, medicine=name, n=days) if days >= 2
                else i18n.v("call_purpose_refill_soon", lang, medicine=name))
    if kind == "refill_ready":
        delivery = db().one("SELECT delivery_requested FROM refill_orders WHERE patient_id = ? AND status = 'ready' "
                            "ORDER BY ready_at DESC, id DESC LIMIT 1", (patient["id"],))
        key = "call_purpose_ready_delivery" if delivery and delivery["delivery_requested"] else "call_purpose_ready"
        return i18n.v(key, lang, pharmacy=patient["pharmacy_name"])
    if kind in ("antibiotic_last_days", "course_end"):
        from . import vaido_courses
        med = call_medicine(call)
        course = vaido_courses.course_for_medicine(med["id"]) if med else None
        if med and course:
            k, n = vaido_courses.day_of(course, clock_now().date())
            if kind == "course_end":
                return (i18n.v("course_end_done", lang, medicine=med["name"], n=n) if course["status"] == "completed"
                        else i18n.v("course_end_check", lang, medicine=med["name"]))
            last = "last_day_today" if k >= n else "last_day_tomorrow"
            return f'{i18n.v("antibiotic_exact", lang, name=med["name"], n=n)} {i18n.v(last, lang)}'
    if kind == "dose_check" and vaido_care.is_checkin(call, patient):
        return i18n.v("call_purpose_checkin", lang)
    if kind == "welcome":       # consent first: the patient agrees on the call before hearing anything else
        return i18n.v("call_purpose_welcome" if patient_confirmed(patient["id"]) else "welcome_consent_ask", lang)
    line = i18n.v("call_purpose_dose", lang)
    from . import vaido_courses
    course = vaido_courses.active_course_today(patient["id"], clock_now().date())
    if course:
        k, n = vaido_courses.day_of(course, clock_now().date())
        line += " " + i18n.v("course_day", lang, k=k, n=n, medicine=course["name"])
    return line


def opening(patient: dict, call: dict) -> list[str]:
    from . import vaido_helpline
    if call["type"] in vaido_helpline.TYPES:
        return vaido_helpline.opening(patient, call)
    lang = patient["language"]
    return [i18n.v("call_open", lang, pharmacy=patient["pharmacy_name"], pharmacist=patient["pharmacist_name"]),
            purpose_line(patient, call)]


MENUS = {"welcome": "menu_welcome", "refill_due": "menu_refill", "refill_ready": "menu_ready",
         "course_end": "menu_course_end"}


def menu_for(call: dict, patient: dict, lang: str) -> str:
    return menu("checkin" if vaido_care.is_checkin(call, patient) else call["type"], lang, patient)


def menu(call_type: str, lang: str, patient: dict | None = None) -> str:
    from . import vaido_helpline
    if call_type in vaido_helpline.TYPES:
        return vaido_helpline.menu(call_type, lang, patient)
    if call_type == "refill_due" and patient and not vaido_helpline.store_delivers(patient["store_id"]):
        return i18n.v("menu_refill_pickup", lang)
    if call_type == "welcome" and patient and not patient_confirmed(patient["id"]):
        return i18n.v("menu_consent", lang)
    if call_type == "checkin":
        return i18n.v("menu_checkin", lang)
    return i18n.v(MENUS.get(call_type, "menu_dose"), lang)


WELCOME_MAX_SECONDS = 180   # the welcome call asks for consent and offers the full menu; reminders stay at 45 s


def max_seconds(call_type: str) -> int:
    from . import vaido_helpline
    if call_type == "welcome":
        return WELCOME_MAX_SECONDS
    return vaido_helpline.MAX_SECONDS.get(call_type, MAX_CALL_SECONDS)


# ------------------------------------------------------------------ the welcome call: consent, then the standard menu

CONFIRMED_BY = vaido_api.CONFIRMED_BY


def patient_confirmed(patient_id: int) -> bool:
    """Did the patient themself agree, on the welcome call, after the pharmacist recorded consent at the counter?"""
    c = vaido_api.active_consent(patient_id)
    return bool(c) and c["recorded_by"] == CONFIRMED_BY


def confirm_consent(patient: dict) -> None:
    c = vaido_api.active_consent(patient["id"])
    purposes = c["purposes"] if c else {p: True for p in vaido_api.CALL_PURPOSES}
    with db().conn() as conn:
        conn.execute("INSERT INTO consents(patient_id, purposes, method, language, recorded_by, created_at) "
                     "VALUES (?, ?, 'keypress', ?, ?, ?)",
                     (patient["id"], json.dumps(purposes), patient["language"], CONFIRMED_BY, iso(clock_now())))


def refill_lines(patient: dict, lang: str) -> list[str]:
    out = []
    for m in current_medicines(patient["id"]):
        if m.get("supply_until"):
            days = (datetime.fromisoformat(m["supply_until"]).date() - clock_now().date()).days
            if days >= 0:
                out.append(i18n.v("call_purpose_refill", lang, medicine=vaido_api.spoken_name(m), n=max(days, 1)))
    return out[:3]


def welcome_reply(call: dict, patient: dict, key: str) -> tuple[list[str], str]:
    """Before consent: 1 agree, 2 hear again, 9 stop. After: 1 tablets, 2 call times, 3 refills, 4 pharmacist,
    0 repeat, 9 stop. Any other key: a polite list of what this call offers. Templates only, no advice."""
    lang, ph = patient["language"], patient["pharmacy_name"]
    if not patient_confirmed(patient["id"]):
        if key == "1":
            confirm_consent(patient)
            return [i18n.v("say_consent_thanks", lang)], "menu"
        if key == "2":
            return [i18n.v("welcome_consent_ask", lang)], "menu"
        return [i18n.v("say_not_a_choice", lang)], "menu"
    if key == "1":
        return schedule_lines(patient, lang) or [i18n.v("say_no_medicines", lang)], "menu"
    if key == "2":
        return [i18n.v("say_call_times", lang, pharmacy=ph)], "menu"
    if key == "3":
        return [*refill_lines(patient, lang), i18n.v("say_refill_info", lang, pharmacy=ph)], "menu"
    if key == "4":
        with db().conn() as c:
            if not c.execute("SELECT 1 FROM alerts WHERE call_id = ?", (call["id"],)).fetchone():
                add_alert(c, patient, "question_for_pharmacist", call_id=call["id"])
        return [i18n.v("say_pharmacist_will_call", lang)], "reply"
    if key == "5":
        return vaido_care.diet_lines(patient["id"], lang) or [i18n.v("say_no_diet", lang)], "menu"
    if key == "0":
        return [], "menu"
    return [i18n.v("say_invalid_key", lang)], "menu"


def listener(call: dict, patient: dict) -> dict | None:
    """The family member, for a family-alert call; None for a call to the patient."""
    if not call.get("family_contact_id"):
        return None
    return db().one("SELECT * FROM family_contacts WHERE id = ?", (call["family_contact_id"],))


def call_view(call: dict) -> dict:
    patient = patient_ctx(call["patient_id"])
    fam = listener(call, patient)
    return {"id": call["id"], "type": call["type"], "status": call["status"], "scheduled_at": call["scheduled_at"],
            "caller": patient["pharmacy_name"], "caller_town": patient["town"],
            "lang": fam["language"] if fam else patient["language"],
            "max_seconds": max_seconds(call["type"]), "real_phone": call.get("provider") == "twilio"}


# ------------------------------------------------------------------ routes: demo clock

class ClockIn(BaseModel):
    action: str = Field(pattern="^(now|days|next_call|to)$")
    days: int = Field(1, ge=1, le=60)
    to: str | None = None
    patient_id: int | None = None
    call_type: str | None = Field(None, pattern="^(welcome|dose_check|refill_due|refill_ready)$")


def set_clock(target: datetime) -> None:
    real = vaido_api.clock_now() - timedelta(minutes=vaido_api.clock_offset())
    minutes = max(0, math.ceil((target - real).total_seconds() / 60))
    with db().conn() as c:
        c.execute("INSERT INTO clock(id, offset_minutes) VALUES (1, ?) "
                  "ON CONFLICT(id) DO UPDATE SET offset_minutes = excluded.offset_minutes", (minutes,))


@router.post("/api/clock")
def move_clock(body: ClockIn):
    """Demo clock: Now / +N days (lands at 9 PM) / jump to the next scheduled call / a given time. Never backwards
    past real time."""
    now = clock_now()
    if body.action == "now":
        set_clock(now - timedelta(minutes=vaido_api.clock_offset()))
    elif body.action == "days":
        day = now.date() + timedelta(days=body.days)
        set_clock(datetime.combine(day, datetime.min.time()).replace(hour=DAY_JUMP_TIME[0], minute=DAY_JUMP_TIME[1]))
    elif body.action == "next_call":
        sql, args = "SELECT scheduled_at FROM calls WHERE status = 'scheduled' AND scheduled_at > ?", [iso(now)]
        if body.patient_id:
            sql += f" AND patient_id = ? AND {PATIENT_CALLS}"
            args.append(body.patient_id)
        if body.call_type:
            sql += " AND type = ?"
            args.append(body.call_type)
        nxt = db().one(sql + " ORDER BY scheduled_at LIMIT 1", tuple(args))
        if not nxt:
            return err("no_scheduled_call", 404)
        set_clock(datetime.fromisoformat(nxt["scheduled_at"]))
    else:
        try:
            set_clock(datetime.fromisoformat(body.to or ""))
        except ValueError:
            return err("bad_time")
    rang = tick()
    return {**vaido_api.clock(), "rang": rang}


# ------------------------------------------------------------------ routes: the patient's phone

@router.get("/api/phone/{patient_id}")
def phone(patient_id: int):
    """What the patient's basic phone shows right now (runs the scheduler first)."""
    patient = patient_ctx(patient_id)
    if not patient:
        return err("patient_not_found", 404)
    tick()
    call = db().one(f"SELECT * FROM calls WHERE patient_id = ? AND {PATIENT_CALLS} AND status IN ('ringing', 'answered') "
                    "ORDER BY scheduled_at DESC LIMIT 1", (patient_id,))
    nxt = db().one(f"SELECT type, scheduled_at FROM calls WHERE patient_id = ? AND {PATIENT_CALLS} "
                   "AND status = 'scheduled' ORDER BY scheduled_at LIMIT 1", (patient_id,))
    return {"patient": {k: patient[k] for k in ("id", "name", "phone", "language", "store_id", "pharmacy_name",
                                                "pharmacist_name", "town")},
            "consent_active": vaido_api.active_consent(patient_id) is not None,
            "call": call_view(call) if call else None, "next_call": nxt, "clock": vaido_api.clock()}


def get_call(call_id: int) -> tuple[dict | None, dict | None]:
    call = db().one("SELECT * FROM calls WHERE id = ?", (call_id,))
    return (call, patient_ctx(call["patient_id"])) if call else (None, None)


@router.post("/api/calls/{call_id}/answer")
def answer(call_id: int):
    call, patient = get_call(call_id)
    if not call:
        return err("call_not_found", 404)
    if call["status"] not in ("ringing", "answered"):
        return err("call_not_ringing", 409, status=call["status"])
    with db().conn() as c:
        c.execute("UPDATE calls SET status = 'answered' WHERE id = ?", (call_id,))
    fam = listener(call, patient)
    if fam:
        from . import vaido_family
        return {**call_view({**call, "status": "answered"}), "say": vaido_family.opening(patient, call, fam["language"]),
                "menu": i18n.v("menu_family", fam["language"]),
                "english": {"say": vaido_family.opening(patient, call, "en"), "menu": i18n.v("menu_family", "en")}}
    say = opening(patient, call)
    english = opening({**patient, "language": "en"}, call)
    from . import vaido_voicenote
    note = vaido_voicenote.for_call(call, patient)
    if note:   # after Vaido has named the pharmacy: "A message from your son Suresh:" and his words
        say = [say[0], note["intro"], note["text"], *say[1:]]
        english = [english[0], note["intro_en"], note["text"], *english[1:]]
        note = {**note, "index": 2}
    return {**call_view({**call, "status": "answered"}), "say": say,
            "menu": menu_for(call, patient, patient["language"]),
            "voice_note": note,
            "english": {"say": english, "menu": menu_for(call, patient, "en")}}


class KeyIn(BaseModel):
    key: str = Field(pattern=r"^[0-9*#]$")


def withdraw(patient: dict, call_id: int) -> None:
    now = iso(clock_now())
    with db().conn() as c:
        c.execute("UPDATE consents SET withdrawn_at = ? WHERE patient_id = ? AND withdrawn_at IS NULL",
                  (now, patient["id"]))
        c.execute("INSERT INTO consents(patient_id, purposes, method, language, recorded_by, created_at, withdrawn_at) "
                  "VALUES (?, ?, 'keypress', ?, 'patient (pressed 9)', ?, ?)",
                  (patient["id"], json.dumps({p: False for p in vaido_api.PURPOSES}), patient["language"], now, now))
        c.execute("DELETE FROM calls WHERE patient_id = ? AND status = 'scheduled'", (patient["id"],))


def refill_reply(call: dict, patient: dict, key: str) -> tuple[list[str], str]:
    """1 keep it ready, 2 deliver it (the store's own delivery), 3 talk to the pharmacist."""
    from . import vaido_refills
    lang, med = patient["language"], call_medicine(call)
    name = vaido_api.spoken_name(med) if med else ""
    if key == "2":
        from . import vaido_helpline
        if not vaido_helpline.store_delivers(patient["store_id"]):
            return [], "menu"   # this store does not deliver: 2 is not on its menu
    if key in ("1", "2") and med:
        with db().conn() as c:
            vaido_refills.request_refill(c, patient, med, delivery=key == "2")
        line = "say_refill_kept" if key == "1" else "say_refill_delivery"
        return [i18n.v(line, lang, medicine=name, pharmacy=patient["pharmacy_name"]), i18n.v("say_goodbye", lang)], "end"
    if key == "3":
        with db().conn() as c:
            add_alert(c, patient, "refill_requested", call_id=call["id"])
        return [i18n.v("say_pharmacist_will_call", lang), i18n.v("say_goodbye", lang)], "end"
    return [], "menu"


def reply_for_key(call: dict, patient: dict, key: str) -> tuple[list[str], str]:
    """-> (sentences to say, what next: menu | reply | end). Templates only. A key that is not on this call's menu
    gets a polite "not one of the choices", then the choices again; 0 repeats them."""
    say, then = _reply_for_key(call, patient, key)
    if then == "menu" and not say and key != "0":
        say = [i18n.v("say_not_a_choice", patient["language"])]
    return say, then


def _reply_for_key(call: dict, patient: dict, key: str) -> tuple[list[str], str]:
    lang = patient["language"]
    if key == "9":
        withdraw(patient, call["id"])
        return [i18n.v("say_withdrawn", lang, pharmacy=patient["pharmacy_name"])], "end"
    if call["type"] == "welcome":
        return welcome_reply(call, patient, key)
    if vaido_care.is_checkin(call, patient):
        r = vaido_care.checkin_reply(call, patient, key)
        return r if r else ([], "menu")
    if call["type"] == "refill_due":
        return refill_reply(call, patient, key)
    from . import vaido_helpline
    if call["type"] in vaido_helpline.TYPES:
        return vaido_helpline.reply_for_key(call, patient, key)
    if call["type"] == "course_end":
        if key == "3":
            return [purpose_line(patient, call)], "menu"
        return [i18n.v("say_goodbye", lang)], "end"
    if call["type"] == "refill_ready":
        if key == "3":
            return [purpose_line(patient, call)], "menu"
        return ([i18n.v("say_noted", lang), i18n.v("say_goodbye", lang)], "end") if key == "1" else ([], "menu")
    if key == "3":
        return schedule_lines(patient, lang), "menu"
    if key == "1":
        return [i18n.v("say_noted", lang)], "reply"
    if key == "2":
        with db().conn() as c:
            add_alert(c, patient, "problem_reported", call_id=call["id"])
        return [i18n.v("say_pharmacist_will_call", lang)], "reply"
    return [], "menu"


@router.post("/api/calls/{call_id}/key")
def keypress(call_id: int, body: KeyIn):
    call, patient = get_call(call_id)
    if not call:
        return err("call_not_found", 404)
    if call["status"] != "answered":
        return err("call_not_answered", 409, status=call["status"])
    fam = listener(call, patient)
    if fam:
        from . import vaido_family
        say, then = vaido_family.reply_for_key(call, patient, fam, body.key)
        if body.key in ("2", "9") and not call["keypress"]:
            with db().conn() as c:
                c.execute("UPDATE calls SET keypress = ? WHERE id = ?", (body.key, call_id))
        out = {"key": body.key, "say": say, "then": then, "lang": fam["language"]}
        if then == "menu":
            out["menu"] = i18n.v("menu_family", fam["language"])
        return out
    say, then = reply_for_key(call, patient, body.key)
    from . import vaido_helpline
    decisive = vaido_helpline.DECISIVE.get(call["type"]) or (DECISIVE_KEYS | ({"3"} if call["type"] == "refill_due"
                                                                             else set()))
    if body.key in decisive and not call["keypress"]:
        with db().conn() as c:
            c.execute("UPDATE calls SET keypress = ? WHERE id = ?", (body.key, call_id))
    out = {"key": body.key, "say": say, "then": then, "lang": patient["language"]}
    if then == "menu":
        out["menu"] = menu_for(call, patient, patient["language"])
    if then == "reply":
        out["prompt"] = i18n.v("say_reply_prompt", patient["language"])
    return out


class ReplyIn(BaseModel):
    text: str = Field("", max_length=500)


@router.post("/api/calls/{call_id}/reply")
def voice_reply(call_id: int, body: ReplyIn):
    """The patient's short spoken message (already transcribed by Sarvam STT or the browser).
    Routed to a category; anything but took_it becomes an alert with the transcript. Never answered."""
    return record_reply(call_id, body.text)


def record_reply(call_id: int, text: str, allow_llm: bool = True):
    """allow_llm=False on a real phone line: keywords only, so the caller is never kept waiting (when in doubt,
    the keywords send it to the pharmacist)."""
    call, patient = get_call(call_id)
    if not call:
        return err("call_not_found", 404)
    text = (text or "").strip()[:500]
    use_llm = allow_llm and bool(text) and llm.available() and limits.take_daily()
    result = vaido_reply.classify(text, use_llm)
    cat = result["category"]
    lang = patient["language"]
    with db().conn() as c:
        c.execute("UPDATE calls SET transcript = ?, category = ? WHERE id = ?", (text or None, cat, call_id))
        alert_id = None
        if text and cat != "took_it":
            existing = c.execute("SELECT id FROM alerts WHERE call_id = ?", (call_id,)).fetchone()
            if existing:  # pressed 2 earlier: attach what they said to that alert
                alert_id = existing["id"]
                c.execute("UPDATE alerts SET transcript = ? WHERE id = ?", (text, alert_id))
            else:
                alert_id = add_alert(c, patient, vaido_reply.ALERT_TYPE[cat], transcript=text, call_id=call_id)
    say = ([i18n.v("say_goodbye", lang)] if cat == "took_it" or not text
           else [i18n.v("say_pharmacist_will_call", lang), i18n.v("say_goodbye", lang)])
    return {"category": cat, "source": result["source"], "alert_id": alert_id, "say": say, "then": "end", "lang": lang}


class EndIn(BaseModel):
    answered: bool
    duration_s: float = Field(0, ge=0, le=600)


@router.post("/api/calls/{call_id}/end")
def end_call(call_id: int, body: EndIn):
    call, _ = get_call(call_id)
    if not call:
        return err("call_not_found", 404)
    if call["status"] in ("completed", "no_answer", "skipped"):
        return {"ok": True, "status": call["status"]}
    if not body.answered and call["status"] == "answered":
        # another screen showing the same phone timed out while this call was answered elsewhere: not a missed call
        return {"ok": True, "status": "answered"}
    if body.answered and call["status"] == "answered":
        with db().conn() as c:
            c.execute("UPDATE calls SET status = 'completed', duration_s = ? WHERE id = ?",
                      (min(body.duration_s, max_seconds(call["type"])), call_id))
        if not call["family_contact_id"]:
            from . import vaido_courses
            vaido_courses.check_missed(call["patient_id"])
        return {"ok": True, "status": "completed"}
    mark_no_answer(call_id)
    return {"ok": True, "status": "no_answer"}


# ------------------------------------------------------------------ routes: pharmacist alerts inbox

ALERT_LABELS = {
    "problem_reported": "Reported a problem", "missed_doses": "Missed doses", "no_answer_twice": "No answer twice",
    "refill_requested": "Wants to talk about refill", "question_for_pharmacist": "Has a question",
    "call_pharmacist": "Left a message",
}


@router.get("/api/inbox")
def inbox(store_id: int, status: str = "open"):
    tick()
    where = "a.store_id = ?" + ("" if status == "all" else " AND a.status != 'resolved'")
    rows = db().all(f"""SELECT a.*, p.name AS patient_name, p.phone, p.language, c.type AS call_type, c.keypress,
                               (SELECT COUNT(*) FROM family_contacts f WHERE f.patient_id = p.id) AS family_count
                        FROM alerts a JOIN patients p ON p.id = a.patient_id LEFT JOIN calls c ON c.id = a.call_id
                        WHERE {where} ORDER BY a.status = 'resolved', a.created_at DESC, a.id DESC LIMIT 200""",
                    (store_id,))
    for r in rows:
        r["from_family"] = r["call_type"] == "family_alert"
        r["label"] = "Family asked for a call" if r["from_family"] else ALERT_LABELS.get(r["type"], r["type"])
        from . import vaido_helpline
        r["message"] = vaido_helpline.latest_message(r["id"])
        r["family_told"] = r["type"] in ("no_answer_twice", "missed_doses") and bool(db().one(
            "SELECT 1 AS x FROM family_notices WHERE patient_id = ? AND reason = ? AND created_at >= ?",
            (r["patient_id"], r["type"], r["created_at"])))
    counts = db().one("SELECT SUM(status = 'open') AS open, SUM(status = 'called') AS called, "
                      "SUM(status = 'resolved') AS resolved FROM alerts WHERE store_id = ?", (store_id,))
    return {"alerts": rows, "counts": {k: v or 0 for k, v in counts.items()}}


class ResolveIn(BaseModel):
    resolved_by: str = Field("", max_length=60)


@router.post("/api/inbox/{alert_id}/called")
def alert_called(alert_id: int):
    with db().conn() as c:
        n = c.execute("UPDATE alerts SET status = 'called', called_at = ? WHERE id = ? AND status = 'open'",
                      (iso(clock_now()), alert_id)).rowcount
    return {"ok": True, "changed": bool(n)}


@router.post("/api/inbox/{alert_id}/resolve")
def alert_resolve(alert_id: int, body: ResolveIn):
    with db().conn() as c:
        n = c.execute("UPDATE alerts SET status = 'resolved', resolved_at = ?, resolved_by = ? WHERE id = ?",
                      (iso(clock_now()), body.resolved_by or "pharmacist", alert_id)).rowcount
    return {"ok": True} if n else err("alert_not_found", 404)


@router.post("/api/alerts/{alert_id}/numbers")
def reveal_numbers(alert_id: int, request: Request):
    """Numbers are masked everywhere. To call a patient back, the pharmacist asks for this alert's numbers;
    every time is logged (who, which alert, when) in the pharmacy's own database."""
    a = db().one("SELECT * FROM alerts WHERE id = ?", (alert_id,))
    if not a:
        return err("alert_not_found", 404)
    p = db().one("SELECT * FROM patients WHERE id = ?", (a["patient_id"],))
    f = db().one("SELECT * FROM family_contacts WHERE patient_id = ? ORDER BY id DESC LIMIT 1", (a["patient_id"],))
    acct = getattr(request.state, "account", None) or {}
    with db().conn() as c:
        c.execute("INSERT INTO number_reveals(alert_id, patient_id, revealed_by, at) VALUES (?, ?, ?, ?)",
                  (alert_id, a["patient_id"], acct.get("login_masked") or acct.get("role") or "", iso(clock_now())))
    return {"patient": privacy.real_phone(p), "family": privacy.real_phone(f) if f else None,
            "family_name": f["name"] if f else None}
