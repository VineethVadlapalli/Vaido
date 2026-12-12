"""Vaido admin: the company's own view of both sides of the platform, for the Vaido team only.

Pharmacy side: every pharmacy and store, how many patients each has enrolled, their open alerts and pickups.
Patient side: enrolment, consent (active or withdrawn), family plans, languages, and every call's outcome.
Phone numbers are masked and only first names are shown: the team sees how the service runs, not whose medicines.
"""
from __future__ import annotations

import re

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import llm, privacy, vaido_api, vaido_auth, vaido_backup, vaido_twilio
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
    """Every pharmacy's own database, added up. With logins off, the one shared database."""
    if not vaido_auth.enabled():
        return {**one_pharmacy(), **platform()}
    accounts = {a["tenant"]: a for a in vaido_auth.pharmacy_accounts()}
    parts = []
    for tenant in vaido_api.db.tenant_ids():
        part = vaido_api.in_tenant(tenant, one_pharmacy)
        a = accounts.get(tenant) or {}
        for ph in part["pharmacies"]:
            ph.update({"sample": tenant == "demo", "login": a.get("login_masked", ""), "signed_up": a.get("created_at"),
                       "last_login": a.get("last_login_at")})
        parts.append(part)
    logins = [{k: a[k] for k in ("id", "pharmacy_name", "owner_name", "login_masked", "created_at", "last_login_at")}
              for a in accounts.values() if a["role"] == "pharmacy"]
    return {**merge(parts), **platform(), "accounts": len(logins), "logins": logins}


class NewPassword(BaseModel):
    password: str = Field(min_length=6, max_length=100)


@router.post("/api/admin/accounts/{account_id}/password")
def set_password(account_id: int, body: NewPassword):
    """Only the Vaido team (the gate allows /api/admin/ to admin alone)."""
    if not vaido_auth.enabled() or not vaido_auth.reset_password(account_id, body.password):
        return JSONResponse({"error": "not_found"}, status_code=404)
    return {"ok": True}


def merge(parts: list[dict]) -> dict:
    out = {"now": iso(vaido_api.clock_now()), "pharmacies": [], "recent_calls": [], "open_alerts": {},
           "patients": {"enrolled": 0, "made_up": 0, "consent_active": 0, "consent_withdrawn": 0, "with_family": 0,
                        "languages": {}}, "calls": {}}
    for p in parts:
        out["pharmacies"] += p["pharmacies"]
        out["recent_calls"] += p["recent_calls"]
        for k, v in p["patients"].items():
            if k == "languages":
                for row in v:
                    out["patients"]["languages"][row["language"]] = out["patients"]["languages"].get(row["language"], 0) + row["n"]
            else:
                out["patients"][k] += v
        for k, v in p["calls"].items():
            out["calls"][k] = out["calls"].get(k, 0) + v
        for row in p["open_alerts"]:
            out["open_alerts"][row["type"]] = out["open_alerts"].get(row["type"], 0) + row["n"]
    out["patients"]["languages"] = [{"language": k, "n": v} for k, v in
                                    sorted(out["patients"]["languages"].items(), key=lambda x: -x[1])]
    out["open_alerts"] = [{"type": k, "n": v} for k, v in sorted(out["open_alerts"].items(), key=lambda x: -x[1])]
    out["recent_calls"] = sorted(out["recent_calls"], key=lambda r: r["at"], reverse=True)[:15]
    out["calls"].setdefault("upcoming", 0)
    out["calls"].setdefault("real_phone", 0)
    return out


def platform() -> dict:
    tw = vaido_twilio.tw_health()
    return {"platform": {"models": llm.providers(), "real_calls": tw["ready"], "real_calls_placed": tw["calls_placed"],
                         "real_call_error": tw["last_error"], "logins": vaido_auth.enabled(),
                         "backup": vaido_backup.public_status(), "data_key": privacy.key_source()}}


def one_pharmacy():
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
               "real_phone": r["provider"] == "twilio", "patient": first_name(r["name"]), "phone": r["phone"] if privacy.is_masked(r["phone"]) else masked(r["phone"]),
               "language": r["language"], "made_up": r["is_demo"] > 0, "store": r["town"], "pharmacy": r["pharmacy"]}
              for r in recent]
    alerts = db().all("SELECT type, COUNT(*) AS n FROM alerts WHERE status != 'resolved' GROUP BY type ORDER BY n DESC")
    return {"now": now, "pharmacies": pharmacies, "patients": patients, "calls": calls, "recent_calls": recent,
            "open_alerts": alerts}
