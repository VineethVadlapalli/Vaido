"""Vaido Care: the layer between visits. Diet the doctor gave (recorded by the pharmacist, repeated to the patient),
a weekly "how are you feeling" check-in on the call, and one Patient 360 page with a summary for the treating doctor.

Rules kept: the pharmacist records what the doctor said; Vaido only repeats it. Diet items come from a fixed list with
translations, so the patient hears checked sentences. A free-text diet note is for staff and the doctor summary only.
"Worse" on a check-in goes to the pharmacist ("Your pharmacist will call you"); Vaido never judges a symptom.
"""
from __future__ import annotations

import json
from datetime import datetime

import secrets

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import i18n, privacy, vaido_api
from .vaido_api import clock_now, iso

router = APIRouter()

# item -> {lang: words}. Words, not advice: the pharmacist ticks what the doctor told the patient.
EAT = {
    "vegetables": {"en": "green vegetables", "te": "ఆకుకూరలు, కూరగాయలు", "hi": "हरी सब्ज़ियाँ", "kn": "ಸೊಪ್ಪು, ತರಕಾರಿಗಳು"},
    "millets": {"en": "millets and whole grains", "te": "చిరుధాన్యాలు", "hi": "मोटा अनाज", "kn": "ಸಿರಿಧಾನ್ಯಗಳು"},
    "dal": {"en": "dal and pulses", "te": "పప్పులు", "hi": "दाल", "kn": "ಬೇಳೆಕಾಳುಗಳು"},
    "fruits": {"en": "fruits", "te": "పండ్లు", "hi": "फल", "kn": "ಹಣ್ಣುಗಳು"},
    "water": {"en": "enough water", "te": "తగినంత నీళ్ళు", "hi": "पर्याप्त पानी", "kn": "ಸಾಕಷ್ಟು ನೀರು"},
    "small_meals": {"en": "small meals on time", "te": "సమయానికి కొద్దికొద్దిగా భోజనం", "hi": "समय पर थोड़ा-थोड़ा खाना",
                    "kn": "ಸಮಯಕ್ಕೆ ಸರಿಯಾಗಿ ಸ್ವಲ್ಪ ಸ್ವಲ್ಪ ಊಟ"},
}
AVOID = {
    "sugar": {"en": "sugar and sweets", "te": "చక్కెర, స్వీట్లు", "hi": "चीनी और मिठाई", "kn": "ಸಕ್ಕರೆ, ಸಿಹಿತಿಂಡಿ"},
    "salt": {"en": "extra salt", "te": "ఎక్కువ ఉప్పు", "hi": "ज़्यादा नमक", "kn": "ಹೆಚ್ಚು ಉಪ್ಪು"},
    "pickles": {"en": "pickles and papad", "te": "ఊరగాయలు, అప్పడాలు", "hi": "अचार और पापड़", "kn": "ಉಪ್ಪಿನಕಾಯಿ, ಹಪ್ಪಳ"},
    "fried": {"en": "fried and oily food", "te": "నూనె వేపుళ్ళు", "hi": "तला-भुना खाना", "kn": "ಎಣ್ಣೆಯಲ್ಲಿ ಕರಿದ ತಿಂಡಿ"},
    "sweet_drinks": {"en": "cold drinks and sweet juices", "te": "కూల్ డ్రింకులు, తీపి జ్యూస్‌లు", "hi": "कोल्ड ड्रिंक और मीठे जूस",
                     "kn": "ಕೂಲ್ ಡ್ರಿಂಕ್ಸ್, ಸಿಹಿ ಜ್ಯೂಸ್"},
    "alcohol": {"en": "alcohol", "te": "మద్యం", "hi": "शराब", "kn": "ಮದ್ಯ"},
    "tobacco": {"en": "smoking and tobacco", "te": "పొగ తాగడం, పొగాకు", "hi": "धूम्रपान और तंबाकू", "kn": "ಧೂಮಪಾನ, ತಂಬಾಕು"},
}

FEELING = {"1": "better", "2": "worse", "3": "same"}   # 2 means "a problem" on every Vaido call


def db():
    return vaido_api.db


def words(items: list[str], vocab: dict, lang: str) -> str:
    return ", ".join(vocab[i].get(lang) or vocab[i]["en"] for i in items if i in vocab)


def diet_of(patient_id: int) -> dict | None:
    rx = db().one("SELECT diet_eat, diet_avoid, diet_note FROM prescriptions WHERE patient_id = ? AND "
                  "confirmed_by_pharmacist = 1 ORDER BY id DESC LIMIT 1", (patient_id,)) or \
        db().one("SELECT diet_eat, diet_avoid, diet_note FROM prescriptions WHERE patient_id = ? ORDER BY id DESC LIMIT 1",
                 (patient_id,))
    if not rx:
        return None
    eat, avoid = json.loads(rx["diet_eat"] or "[]"), json.loads(rx["diet_avoid"] or "[]")
    if not (eat or avoid or rx["diet_note"]):
        return None
    return {"eat": eat, "avoid": avoid, "note": rx["diet_note"] or ""}


def diet_lines(patient_id: int, lang: str) -> list[str]:
    """What the patient hears: only ticked items from the fixed list, in their language."""
    d = diet_of(patient_id)
    out = []
    if d and d["eat"]:
        out.append(i18n.v("diet_eat", lang, items=words(d["eat"], EAT, lang)))
    if d and d["avoid"]:
        out.append(i18n.v("diet_avoid", lang, items=words(d["avoid"], AVOID, lang)))
    return out


class DietIn(BaseModel):
    eat: list[str] = Field(default_factory=list, max_length=len(EAT))
    avoid: list[str] = Field(default_factory=list, max_length=len(AVOID))
    note: str = Field("", max_length=300)


@router.get("/api/diet/options")
def diet_options():
    return {"eat": [{"id": k, "label": v["en"]} for k, v in EAT.items()],
            "avoid": [{"id": k, "label": v["en"]} for k, v in AVOID.items()]}


@router.post("/api/prescriptions/{rx_id}/diet")
def set_diet(rx_id: int, body: DietIn):
    if not db().one("SELECT id FROM prescriptions WHERE id = ?", (rx_id,)):
        return JSONResponse({"error": "prescription_not_found"}, status_code=404)
    bad = [i for i in body.eat if i not in EAT] + [i for i in body.avoid if i not in AVOID]
    if bad:
        return JSONResponse({"error": "unknown_item", "items": bad}, status_code=422)
    with db().conn() as c:
        c.execute("UPDATE prescriptions SET diet_eat = ?, diet_avoid = ?, diet_note = ? WHERE id = ?",
                  (json.dumps(body.eat), json.dumps(body.avoid), vaido_api.clean_name(body.note)[:300] if body.note else "",
                   rx_id))
    return {"ok": True}


# ------------------------------------------------------------------ weekly check-in (on the weekly long-term call)

def is_checkin(call: dict, patient: dict) -> bool:
    """The weekly calls for long-term medicines (a week or more after enrolment, no antibiotic course running that
    day) ask how the patient feels instead of only 'did you take today's tablets'."""
    if call["type"] != "dose_check" or not patient.get("enrolled_at"):
        return False
    when = datetime.fromisoformat(call["scheduled_at"])
    if (when.date() - datetime.fromisoformat(patient["enrolled_at"]).date()).days < 7:
        return False
    running = db().one("SELECT 1 AS x FROM courses c JOIN medicines m ON m.id = c.medicine_id JOIN prescriptions r "
                       "ON r.id = m.prescription_id WHERE r.patient_id = ? AND c.status = 'active' AND c.start_date <= ? "
                       "AND c.end_date >= ?", (patient["id"], when.date().isoformat(), when.date().isoformat()))
    return not running


def checkin_reply(call: dict, patient: dict, key: str) -> tuple[list[str], str] | None:
    """1 better, 2 worse (pharmacist alerted, then a short message), 3 same, 4 tablets and diet. None: not a check-in key."""
    lang = patient["language"]
    if key == "4":
        from . import vaido_calls
        return [*vaido_calls.schedule_lines(patient, lang), *diet_lines(patient["id"], lang)], "menu"
    feeling = FEELING.get(key)
    if not feeling:
        return None
    with db().conn() as c:
        c.execute("DELETE FROM checkins WHERE call_id = ?", (call["id"],))     # pressed again: the last answer counts
        c.execute("INSERT INTO checkins(patient_id, call_id, feeling, at) VALUES (?, ?, ?, ?)",
                  (patient["id"], call["id"], feeling, iso(clock_now())))
        if feeling == "worse" and not c.execute("SELECT 1 FROM alerts WHERE call_id = ?", (call["id"],)).fetchone():
            from . import vaido_calls
            vaido_calls.add_alert(c, patient, "problem_reported", transcript="Weekly check-in: feeling worse",
                                  call_id=call["id"])
    if feeling == "worse":
        return [i18n.v("say_pharmacist_will_call", lang)], "reply"
    return [i18n.v("say_checkin_noted", lang), i18n.v("say_goodbye", lang)], "end"


# ------------------------------------------------------------------ Patient 360

def dose_words(m: dict) -> str:
    parts = [p for p in ("morning", "afternoon", "night") if m.get(p)]
    return " + ".join(f"{m[p]} {p}" for p in parts) or "as directed"


@router.get("/api/patients/{patient_id}/care")
def patient_360(patient_id: int):
    p = db().one("SELECT p.*, s.town, s.pharmacist_name FROM patients p JOIN stores s ON s.id = p.store_id "
                 "WHERE p.id = ?", (patient_id,))
    if not p:
        return JSONResponse({"error": "patient_not_found"}, status_code=404)
    consent = vaido_api.active_consent(patient_id)
    rx = db().one("SELECT * FROM prescriptions WHERE patient_id = ? AND confirmed_by_pharmacist = 1 ORDER BY id DESC "
                  "LIMIT 1", (patient_id,))
    meds = db().all("SELECT * FROM medicines WHERE prescription_id = ? ORDER BY id", (rx["id"],)) if rx else []
    fam = db().all("SELECT name, relation FROM family_contacts WHERE patient_id = ?", (patient_id,))
    checkins = db().all("SELECT feeling, at FROM checkins WHERE patient_id = ? ORDER BY at DESC LIMIT 20", (patient_id,))
    calls = db().all("SELECT id, type, scheduled_at, status, keypress FROM calls WHERE patient_id = ? "
                     "AND family_contact_id IS NULL ORDER BY scheduled_at DESC LIMIT 40", (patient_id,))
    alerts = db().all("SELECT type, status, created_at FROM alerts WHERE patient_id = ? ORDER BY created_at DESC LIMIT 20",
                      (patient_id,))
    now = clock_now()
    diet = diet_of(patient_id)
    return {
        "patient": {"id": p["id"], "name": p["name"], "phone": p["phone"] if privacy.is_masked(p["phone"]) else privacy.mask(p["phone"]),
                    "language": p["language"], "age_band": p.get("age_band"), "enrolled_at": p.get("enrolled_at"),
                    "store": p["town"], "pharmacist": p["pharmacist_name"]},
        "consent": {"purposes": consent["purposes"] if consent else None,
                    "agreed_on_call": bool(consent) and consent["recorded_by"] == vaido_api.CONFIRMED_BY,
                    "since": consent["created_at"] if consent else None},
        "doctor": (rx or {}).get("doctor_name") or "",
        "medicines": [{"name": vaido_api.spoken_name(m), "dose": dose_words(m), "food": m.get("food_timing") or "",
                       "long_term": bool(m["is_chronic"]), "antibiotic": bool(m["is_antibiotic"]),
                       "days": m.get("duration_days"), "runs_out": m.get("supply_until"),
                       "slots": {"morning": m["morning"], "afternoon": m["afternoon"], "night": m["night"]}} for m in meds],
        "diet": diet and {"eat": [EAT[i]["en"] for i in diet["eat"] if i in EAT],
                          "avoid": [AVOID[i]["en"] for i in diet["avoid"] if i in AVOID], "note": diet["note"]},
        "family": [{"name": f["name"], "relation": f["relation"]} for f in fam],
        "checkins": checkins,
        "calls": calls,
        "adherence": {"answered": sum(1 for c in calls if c["status"] in ("answered", "completed")),
                      "missed": sum(1 for c in calls if c["status"] == "no_answer"),
                      "upcoming": sum(1 for c in calls if c["status"] == "scheduled" and c["scheduled_at"] > iso(now))},
        "alerts": alerts,
        "doctors_with_access": doctors_with_access(patient_id),
        "doctor_notes": db().all("SELECT doctor, text, at, ask_visit FROM doctor_notes WHERE patient_id = ? ORDER BY at DESC LIMIT 20",
                                 (patient_id,)),
    }


def doctors_with_access(patient_id: int) -> list[dict]:
    """Doctors this patient is shared with (names only), so the pharmacist and family know who sees her record."""
    from . import vaido_auth
    with vaido_auth.conn() as c:
        rows = c.execute("SELECT a.name, a.last_login_at, d.name AS registered, d.verified_at FROM care_access a "
                         "LEFT JOIN doctors d ON d.login_hash = a.login_hash WHERE a.tenant = ? AND a.patient_id = ? "
                         "AND a.role = 'doctor' AND a.revoked_at IS NULL ORDER BY a.id DESC",
                         (vaido_api.TENANT.get() or "", patient_id)).fetchall()
    return [{"name": r["registered"] or r["name"], "on_vaido": bool(r["registered"]), "verified": bool(r["verified_at"]),
             "last_opened": r["last_login_at"]} for r in rows]


# ------------------------------------------------------------------ family and doctor access (pharmacist gives a code)

class AccessIn(BaseModel):
    patient_id: int
    role: str = Field(pattern="^(family|doctor)$")
    name: str = Field(min_length=2, max_length=60)
    mobile: str = Field(min_length=6, max_length=20)
    patient_agreed: bool


def tenant() -> str:
    return vaido_api.TENANT.get() or ""


@router.post("/api/care/access")
def give_access(body: AccessIn, request: Request):
    """The pharmacist shares ONE patient with a family member or the treating doctor, after the patient agreed.
    Returns a 6-digit code once; only its hash is kept."""
    from . import vaido_auth
    if not body.patient_agreed:
        return JSONResponse({"error": "patient_consent_needed"}, status_code=422)
    if not db().one("SELECT id FROM patients WHERE id = ? AND enrolled_at IS NOT NULL", (body.patient_id,)):
        return JSONResponse({"error": "patient_not_found"}, status_code=404)
    mobile = vaido_api.norm_phone(body.mobile)
    if not mobile:
        return JSONResponse({"error": "bad_phone"}, status_code=422)
    lh = privacy.phone_hash(mobile)
    code = f"{secrets.randbelow(10 ** 6):06d}"
    staff = getattr(request.state, "account", None) or {}
    with vaido_auth.conn() as c:
        c.execute("UPDATE care_access SET revoked_at = ? WHERE tenant = ? AND patient_id = ? AND login_hash = ? "
                  "AND role = ? AND revoked_at IS NULL", (iso(clock_now()), tenant(), body.patient_id, lh, body.role))
        aid = c.execute("INSERT INTO care_access(tenant, patient_id, role, name, login_hash, login_masked, code_hash, "
                        "created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (tenant(), body.patient_id, body.role, vaido_api.clean_name(body.name), lh, privacy.mask(mobile),
                         vaido_auth.code_hash(lh, code), staff.get("login_masked", ""), iso(clock_now()))).lastrowid
    vaido_auth.audit(staff.get("id"), f"care_access_{body.role}", f"patient {body.patient_id}, access {aid}")
    has_account = body.role == "doctor" and bool(vaido_auth.one("SELECT id FROM doctors WHERE login_hash = ?", (lh,)))
    return {"ok": True, "id": aid, "code": code, "mobile": privacy.mask(mobile), "doctor_account": has_account}


@router.get("/api/care/access")
def list_access(patient_id: int):
    from . import vaido_auth
    with vaido_auth.conn() as c:
        rows = c.execute("SELECT id, role, name, login_masked, created_at, last_login_at FROM care_access WHERE tenant = ? "
                         "AND patient_id = ? AND revoked_at IS NULL ORDER BY id DESC", (tenant(), patient_id)).fetchall()
    return {"access": [dict(r) for r in rows]}


@router.delete("/api/care/access/{access_id}")
def revoke_access(access_id: int):
    from . import vaido_auth
    with vaido_auth.conn() as c:
        n = c.execute("UPDATE care_access SET revoked_at = ? WHERE id = ? AND tenant = ? AND revoked_at IS NULL",
                      (iso(clock_now()), access_id, tenant())).rowcount
        c.execute("DELETE FROM care_sessions WHERE access_id = ?", (access_id,))
    return {"ok": bool(n)}


@router.get("/api/carelink/view")
def carelink_view(request: Request):
    a = request.state.care
    d = patient_360(a["patient_id"])
    if not isinstance(d, dict):
        return JSONResponse({"error": "patient_not_found"}, status_code=404)
    pharmacy = db().one("SELECT ph.name, s.phone FROM patients p JOIN stores s ON s.id = p.store_id JOIN pharmacies ph "
                        "ON ph.id = s.pharmacy_id WHERE p.id = ?", (a["patient_id"],))
    if a["role"] == "family":       # the family sees that the doctor reviewed her record, not the clinical note
        d["doctor_notes"] = [{"doctor": n["doctor"], "at": n["at"], "ask_visit": n["ask_visit"]} for n in d["doctor_notes"]]
    return {**d, "role": a["role"], "viewer": a["name"], "pharmacy": pharmacy["name"] if pharmacy else "",
            "pharmacy_phone": pharmacy["phone"] if pharmacy else "", "now": iso(clock_now())}


class NoteIn(BaseModel):
    text: str = Field(min_length=2, max_length=500)
    ask_visit: bool = False


@router.post("/api/carelink/note")
def doctor_note(body: NoteIn, request: Request):
    """The treating doctor writes back to the pharmacist. Shown on the pharmacist's Vaido Care page; never played to
    the patient automatically."""
    a = request.state.care
    if a["role"] != "doctor":
        return JSONResponse({"error": "doctor_only"}, status_code=403)
    with db().conn() as c:
        c.execute("INSERT INTO doctor_notes(patient_id, doctor, text, at, ask_visit) VALUES (?, ?, ?, ?, ?)",
                  (a["patient_id"], a["name"], body.text.strip(), iso(clock_now()), int(body.ask_visit)))
    return {"ok": True}
