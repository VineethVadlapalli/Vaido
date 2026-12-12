"""Phase 5: family alerts.

A family member gets an alert only if the patient agreed to "Alerts to family" at the counter and a family contact
exists. Triggers:
- no answer twice in a row (with the pharmacist's no_answer_twice alert)
- 2+ missed days on an antibiotic course (with the pharmacist's missed_doses alert)
- a long-term medicine's refill not collected 2 days after it ran out

Each alert is an on-screen notice on the Family screen plus a short simulated call to the family member, in the
family member's language. The call names the pharmacy and says it is automated; it never names a medicine or a
disease and gives no advice: it says what happened and that the pharmacist will call. At most one family call per
patient every FAMILY_CALL_GAP_HOURS; later triggers in that window are notices only. Pressing 9 on a family call
stops family alerts (the patient's own reminder and refill calls continue).

The Family screen shows only what the patient agreed to share: doses taken or missed this week, refill status, and
open alerts by reason (never the transcript).
"""
import json
from datetime import date, timedelta

from fastapi import APIRouter

from . import i18n, privacy, vaido_api
from .vaido_api import clock_now, err, iso

router = APIRouter()
REFILL_FAMILY_AFTER_DAYS = 2
FAMILY_CALL_GAP_HOURS = 12
REASONS = ("no_answer_twice", "missed_doses", "refill_not_collected")


def db():
    return vaido_api.db


# ------------------------------------------------------------------ who may hear what

def contact_for(patient_id: int) -> dict | None:
    return db().one("SELECT * FROM family_contacts WHERE patient_id = ? ORDER BY id DESC LIMIT 1", (patient_id,))


def sharing(patient_id: int) -> str:
    """'shared' | 'no_contact' | 'not_agreed' | 'withdrawn'."""
    if not contact_for(patient_id):
        return "no_contact"
    last = db().one("SELECT * FROM consents WHERE patient_id = ? ORDER BY id DESC LIMIT 1", (patient_id,))
    if not last:
        return "not_agreed"
    if last["withdrawn_at"]:
        return "withdrawn"
    return "shared" if json.loads(last["purposes"] or "{}").get("family_alerts") else "not_agreed"


# ------------------------------------------------------------------ the hook

class WhatsAppStub:
    """Later: send the same notice on WhatsApp (Business API template). Not wired: nothing leaves the app."""

    def send(self, phone: str, text: str) -> dict:
        return {"sent": False, "channel": "whatsapp", "reason": "not_configured"}


whatsapp = WhatsAppStub()


def family_hook(patient_id: int, reason: str, key: str | None = None) -> dict | None:
    """Raise a family alert once per (reason, key). Returns the notice, or None if not allowed / already sent."""
    if reason not in REASONS or sharing(patient_id) != "shared":
        return None
    contact = contact_for(patient_id)
    now = clock_now()
    key = f"{reason}:{key or now.date().isoformat()}"
    with db().conn() as c:
        if c.execute("SELECT 1 FROM family_notices WHERE patient_id = ? AND dedupe_key = ?", (patient_id, key)).fetchone():
            return None
        recent = c.execute("SELECT 1 FROM calls WHERE patient_id = ? AND type = 'family_alert' AND scheduled_at >= ?",
                           (patient_id, iso(now - timedelta(hours=FAMILY_CALL_GAP_HOURS)))).fetchone()
        call_id = None
        if not recent:
            call_id = c.execute("INSERT INTO calls(patient_id, type, scheduled_at, category, family_contact_id) "
                                "VALUES (?, 'family_alert', ?, ?, ?)",
                                (patient_id, iso(now), reason, contact["id"])).lastrowid
        nid = c.execute("INSERT INTO family_notices(patient_id, family_contact_id, reason, dedupe_key, call_id, "
                        "created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (patient_id, contact["id"], reason, key, call_id, iso(now))).lastrowid
    from .vaido_calls import patient_ctx
    whatsapp.send(privacy.real_phone(contact), notice_text(patient_ctx(patient_id), reason, contact["language"]))
    return {"id": nid, "reason": reason, "call_id": call_id}


def sweep_refills(today: date) -> int:
    """Family alert for a long-term medicine still not collected 2 days after it ran out."""
    from .vaido_refills import current_chronic
    cutoff = (today - timedelta(days=REFILL_FAMILY_AFTER_DAYS)).isoformat()
    sent = 0
    for m in current_chronic("AND m.supply_until <= ? AND EXISTS (SELECT 1 FROM family_contacts f "
                             "WHERE f.patient_id = p.id)", (cutoff,)):
        if family_hook(m["patient_id"], "refill_not_collected", key=f"{m['id']}:{m['supply_until']}"):
            sent += 1
    return sent


# ------------------------------------------------------------------ what is said

def notice_text(patient: dict, reason: str, lang: str) -> str:
    return (f'{i18n.v("family_reason_" + reason, lang, patient=patient["name"], pharmacy=patient["pharmacy_name"])} '
            f'{i18n.v("family_pharmacist_note", lang, pharmacist=patient["pharmacist_name"], patient=patient["name"])}')


def opening(patient: dict, call: dict, lang: str) -> list[str]:
    return [i18n.v("family_call_open", lang, pharmacy=patient["pharmacy_name"], patient=patient["name"]),
            notice_text(patient, call["category"] or "no_answer_twice", lang)]


def stop_family_alerts(patient: dict, contact: dict) -> None:
    """The family member pressed 9: family alerts off, everything else the patient agreed to stays."""
    now = iso(clock_now())
    last = vaido_api.active_consent(patient["id"])
    if not last:
        return
    purposes = {**last["purposes"], "family_alerts": False}
    with db().conn() as c:
        c.execute("UPDATE consents SET withdrawn_at = ? WHERE id = ?", (now, last["id"]))
        c.execute("INSERT INTO consents(patient_id, purposes, method, language, recorded_by, created_at) "
                  "VALUES (?, ?, 'keypress', ?, ?, ?)",
                  (patient["id"], json.dumps(purposes), contact["language"],
                   f"family: {contact['name']} (pressed 9)", now))
        c.execute("DELETE FROM calls WHERE patient_id = ? AND type = 'family_alert' AND status = 'scheduled'",
                  (patient["id"],))


def reply_for_key(call: dict, patient: dict, contact: dict, key: str) -> tuple[list[str], str]:
    lang = contact["language"]
    if key == "1":
        return [notice_text(patient, call["category"], lang)], "menu"
    if key == "2":
        from .vaido_calls import add_alert
        with db().conn() as c:
            add_alert(c, patient, "call_pharmacist", call_id=call["id"],
                      transcript=f"Family member {contact['name']}"
                                 f"{' (' + contact['relation'] + ')' if contact['relation'] else ''} "
                                 f"asked for a call on {contact['phone']}")
        return [i18n.v("family_say_will_call", lang, pharmacist=patient["pharmacist_name"]),
                i18n.v("say_goodbye", lang)], "end"
    if key == "9":
        stop_family_alerts(patient, contact)
        return [i18n.v("family_say_stopped", lang, pharmacy=patient["pharmacy_name"])], "end"
    return [], "menu"


# ------------------------------------------------------------------ the Family screen

DAY_STATES = ("taken", "missed", "problem")


def week_view(patient_id: int, today: date, lang: str) -> list[dict]:
    from .vaido_courses import DOSE_TYPES
    start = today - timedelta(days=6)
    rows = db().all(f"""SELECT scheduled_at, status, keypress FROM calls WHERE patient_id = ? AND type IN {DOSE_TYPES}
                        AND substr(scheduled_at, 1, 10) BETWEEN ? AND ?""",
                    (patient_id, start.isoformat(), today.isoformat()))
    by_day: dict[str, str] = {}
    rank = {"none": 0, "taken": 1, "missed": 2, "problem": 3}
    for r in rows:
        v = ("taken" if r["keypress"] == "1" else "problem" if r["keypress"] == "2"
             else "missed" if r["status"] == "no_answer" or (r["status"] == "completed" and not r["keypress"])
             else "none")
        d = r["scheduled_at"][:10]
        if rank[v] > rank[by_day.get(d, "none")]:
            by_day[d] = v
    out = []
    for i in range(7):
        d = start + timedelta(days=i)
        state = by_day.get(d.isoformat(), "none")
        out.append({"date": d.isoformat(), "state": state, "today": d == today,
                    "label": i18n.fam(state if state in DAY_STATES else "no_call", lang)})
    return out


def refills_view(patient_id: int, today: date, lang: str) -> list[dict]:
    from .vaido_refills import current_chronic
    out = []
    for m in current_chronic("AND p.id = ?", (patient_id,)):
        order = db().one("SELECT status FROM refill_orders WHERE medicine_id = ? AND status IN ('requested', 'ready') "
                         "ORDER BY id DESC LIMIT 1", (m["id"],))
        run_out = date.fromisoformat(m["supply_until"])
        shown = run_out.strftime("%d %b")
        if order:
            state = order["status"]
            text = i18n.fam("refill_" + state, lang)
        elif run_out < today:
            state, text = "overdue", i18n.fam("refill_overdue", lang, date=shown)
        elif (run_out - today).days <= vaido_api.REFILL_LEAD_DAYS:
            state, text = "due", i18n.fam("refill_due", lang, date=shown)
        else:
            state, text = "ok", i18n.fam("refill_ok", lang, date=shown)
        out.append({"medicine": f"{m['name']} {m['strength']}".strip(), "run_out": m["supply_until"],
                    "state": state, "text": text})
    return out


@router.get("/api/family/patients")
def family_patients(store_id: int):
    """Patients at this store with a family contact (the picker on the Family screen)."""
    rows = db().all("""SELECT p.id, p.name, p.phone, f.name AS family_name, f.relation, f.language AS family_language
                       FROM patients p JOIN family_contacts f ON f.patient_id = p.id
                       WHERE p.store_id = ? AND p.enrolled_at IS NOT NULL ORDER BY p.enrolled_at DESC, p.id DESC""",
                    (store_id,))
    for r in rows:
        r["sharing"] = sharing(r["id"])
    return {"patients": rows}


@router.get("/api/family/patients/{patient_id}")
def family_view(patient_id: int, lang: str | None = None):
    from .vaido_calls import ALERT_LABELS, patient_ctx, tick
    patient = patient_ctx(patient_id)
    if not patient:
        return err("patient_not_found", 404)
    contact = contact_for(patient_id)
    if not contact:
        return err("no_family_contact", 404)
    tick()
    lang = lang if lang in vaido_api.LANGS else contact["language"]
    state = sharing(patient_id)
    base = {"patient": {"id": patient["id"], "name": patient["name"], "pharmacy_name": patient["pharmacy_name"],
                        "pharmacist_name": patient["pharmacist_name"], "town": patient["town"]},
            "contact": {k: contact[k] for k in ("name", "relation", "phone", "language")},
            "family_plan": True, "sharing": state, "lang": lang,
            "labels": {k: i18n.fam(k, lang, patient=patient["name"]) for k in
                       ("title", "shared_note", "not_shared", "week", "refills", "alerts", "notices", "none",
                        "vnote_title", "vnote_hint", "vnote_record", "vnote_stop", "vnote_type", "vnote_send",
                        "vnote_pending", "vnote_approved", "vnote_rejected", "vnote_delete")}}
    if state != "shared":
        return base  # nothing else: the family sees only what the patient agreed to share
    today = clock_now().date()
    alerts = db().all("SELECT id, type, created_at, status FROM alerts WHERE patient_id = ? AND status != 'resolved' "
                      "ORDER BY created_at DESC, id DESC", (patient_id,))
    notices = db().all("""SELECT n.*, c.status AS call_status FROM family_notices n LEFT JOIN calls c ON c.id = n.call_id
                          WHERE n.patient_id = ? ORDER BY n.created_at DESC, n.id DESC LIMIT 20""", (patient_id,))
    return {**base,
            "week": week_view(patient_id, today, lang),
            "refills": refills_view(patient_id, today, lang),
            # reason only, never the transcript
            "alerts": [{"id": a["id"], "type": a["type"], "created_at": a["created_at"],
                        "text": i18n.fam("alert_" + a["type"], lang), "english": ALERT_LABELS.get(a["type"], a["type"]),
                        "note": i18n.fam("pharmacist_will_call", lang, patient=patient["name"])} for a in alerts],
            "notices": [{"id": n["id"], "reason": n["reason"], "created_at": n["created_at"],
                         "text": notice_text(patient, n["reason"], lang),
                         "english": notice_text(patient, n["reason"], "en"),
                         "call": n["call_status"] or "notice only"} for n in notices]}


@router.get("/api/family/phone/{patient_id}")
def family_phone(patient_id: int):
    """The family member's basic phone: only family-alert calls ring here."""
    from .vaido_calls import call_view, patient_ctx, tick
    patient, contact = patient_ctx(patient_id), contact_for(patient_id)
    if not patient or not contact:
        return err("no_family_contact", 404)
    tick()
    call = db().one("SELECT * FROM calls WHERE patient_id = ? AND type = 'family_alert' AND status IN "
                    "('ringing', 'answered') ORDER BY scheduled_at DESC LIMIT 1", (patient_id,))
    return {"patient": {"id": patient_id, "name": contact["name"], "phone": contact["phone"],
                        "language": contact["language"], "pharmacy_name": patient["pharmacy_name"]},
            "consent_active": sharing(patient_id) == "shared",
            "call": call_view(call) if call else None, "next_call": None, "clock": vaido_api.clock()}
