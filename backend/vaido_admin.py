"""Vaido admin: the company's own view of both sides of the platform, for the Vaido team only.

Pharmacy side: every pharmacy and store, how many patients each has enrolled, their open alerts and pickups.
Patient side: enrolment, consent (active or withdrawn), family plans, languages, and every call's outcome.
Phone numbers are masked and only first names are shown: the team sees how the service runs, not whose medicines.
"""
from __future__ import annotations

import re

from fastapi import APIRouter

from . import llm, vaido_api, vaido_twilio
from .vaido_api import iso

router = APIRouter()


def db():
    return vaido_api.db


def masked(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return f"••••• •••{digits[-2:]}" if len(digits) >= 4 else "•••"


def first_name(name: str) -> str:
    return (name or "").strip().split(" ")[0] or "Patient"


@router.get("/api/admin/overview")
def overview():
    now = iso(vaido_api.clock_now())
    pharmacies = db().all("SELECT id, name, owner_name FROM pharmacies ORDER BY id")
    for ph in pharmacies:
        ph["stores"] = db().all("""
            SELECT s.id, s.town, s.pharmacist_name,
              (SELECT COUNT(*) FROM patients p WHERE p.store_id = s.id AND p.enrolled_at IS NOT NULL) AS patients,
              (SELECT COUNT(*) FROM alerts a WHERE a.store_id = s.id AND a.status != 'resolved') AS open_alerts,
              (SELECT COUNT(*) FROM refill_orders r WHERE r.store_id = s.id AND r.status IN ('requested', 'ready'))
                AS pickups,
              (SELECT COUNT(*) FROM calls c JOIN patients p ON p.id = c.patient_id
                WHERE p.store_id = s.id AND c.status IN ('answered', 'completed')) AS calls_answered,
              (SELECT COUNT(*) FROM calls c JOIN patients p ON p.id = c.patient_id
                WHERE p.store_id = s.id AND c.status = 'no_answer') AS calls_missed
            FROM stores s WHERE s.pharmacy_id = ? ORDER BY s.id""", (ph["id"],))

    enrolled = "p.enrolled_at IS NOT NULL"
    latest = "c.id = (SELECT MAX(id) FROM consents WHERE patient_id = c.patient_id)"
    one = lambda sql, args=(): db().one(sql, args)["n"]  # noqa: E731
    patients = {
        "enrolled": one(f"SELECT COUNT(*) AS n FROM patients p WHERE {enrolled}"),
        "made_up": one(f"SELECT COUNT(*) AS n FROM patients p WHERE {enrolled} AND p.is_demo > 0"),
        "consent_active": one(f"SELECT COUNT(*) AS n FROM consents c WHERE {latest} AND c.withdrawn_at IS NULL"),
        "consent_withdrawn": one(f"SELECT COUNT(*) AS n FROM consents c WHERE {latest} AND c.withdrawn_at IS NOT NULL"),
        "with_family": one("SELECT COUNT(DISTINCT patient_id) AS n FROM family_contacts"),
        "languages": db().all(f"SELECT p.language, COUNT(*) AS n FROM patients p WHERE {enrolled} "
                              "GROUP BY p.language ORDER BY n DESC"),
    }
    calls = {r["status"]: r["n"] for r in db().all("SELECT status, COUNT(*) AS n FROM calls GROUP BY status")}
    calls["upcoming"] = one("SELECT COUNT(*) AS n FROM calls WHERE status = 'scheduled' AND scheduled_at >= ?", (now,))
    calls["real_phone"] = one("SELECT COUNT(*) AS n FROM calls WHERE provider = 'twilio'")
    recent = db().all("""
        SELECT c.id, c.type, c.status, c.scheduled_at, c.keypress, c.provider, p.name, p.phone, p.language,
               p.is_demo, s.town, ph.name AS pharmacy
        FROM calls c JOIN patients p ON p.id = c.patient_id JOIN stores s ON s.id = p.store_id
        JOIN pharmacies ph ON ph.id = s.pharmacy_id
        WHERE c.status != 'scheduled' AND c.scheduled_at <= ? ORDER BY c.scheduled_at DESC, c.id DESC LIMIT 15""",
        (now,))
    recent = [{"id": r["id"], "type": r["type"], "status": r["status"], "at": r["scheduled_at"], "key": r["keypress"],
               "real_phone": r["provider"] == "twilio", "patient": first_name(r["name"]), "phone": masked(r["phone"]),
               "language": r["language"], "made_up": r["is_demo"] > 0, "store": r["town"], "pharmacy": r["pharmacy"]}
              for r in recent]
    alerts = db().all("SELECT type, COUNT(*) AS n FROM alerts WHERE status != 'resolved' GROUP BY type ORDER BY n DESC")
    tw = vaido_twilio.tw_health()
    return {"now": now, "pharmacies": pharmacies, "patients": patients, "calls": calls, "recent_calls": recent,
            "open_alerts": alerts,
            "platform": {"models": llm.providers(), "real_calls": tw["ready"], "real_calls_placed": tw["calls_placed"],
                         "real_call_error": tw["last_error"]}}
