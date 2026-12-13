"""Doctors on Vaido: a central registry, not inside any one pharmacy.

A doctor joins with their medical registration number (the Vaido team verifies it before it is shown as verified).
A patient appears in a doctor's list only when her pharmacy shares her with that doctor's mobile number, after she
agreed (care_access, role 'doctor'). The doctor reads her history and writes notes back to the pharmacist."""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import privacy, vaido_api, vaido_auth

router = APIRouter()


def err(code: str, status: int) -> JSONResponse:
    return JSONResponse({"error": code}, status_code=status)


class DoctorSignup(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    mobile: str = Field(min_length=6, max_length=20)
    password: str = Field(min_length=6, max_length=100)
    reg_no: str = Field(min_length=3, max_length=30)
    council: str = Field(min_length=2, max_length=60)
    specialty: str = Field(default="", max_length=60)
    clinic: str = Field(default="", max_length=80)
    city: str = Field(default="", max_length=60)


class DoctorLogin(BaseModel):
    mobile: str = Field(min_length=6, max_length=20)
    password: str = Field(min_length=1, max_length=100)


def mobile_hash(mobile: str) -> str | None:
    m = vaido_api.norm_phone(mobile)
    return privacy.phone_hash(m) if m else None


@router.post("/api/auth/doctor-signup")
def doctor_signup(body: DoctorSignup, request: Request):
    m = vaido_api.norm_phone(body.mobile)
    if not m:
        return err("bad_phone", 422)
    lh = privacy.phone_hash(m)
    if vaido_auth.one("SELECT id FROM doctors WHERE login_hash = ?", (lh,)):
        return err("mobile_taken", 409)
    clean = lambda s: " ".join(s.split())
    with vaido_auth.conn() as c:
        did = c.execute("INSERT INTO doctors(name, login_hash, login_masked, password_hash, reg_no, council, specialty, "
                        "clinic, city, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (vaido_api.clean_name(body.name), lh, privacy.mask(m), vaido_auth.hash_password(body.password),
                         clean(body.reg_no).upper(), clean(body.council), clean(body.specialty), clean(body.clinic),
                         clean(body.city), vaido_auth.now().isoformat())).lastrowid
    vaido_auth.audit(None, "doctor_signup", f"doctor {did}")
    d = vaido_auth.one("SELECT * FROM doctors WHERE id = ?", (did,))
    return vaido_auth.start_doctor_session(did, request, JSONResponse(vaido_auth.doctor_view(d)))


@router.post("/api/auth/doctor-login")
def doctor_login(body: DoctorLogin, request: Request):
    lh = mobile_hash(body.mobile) or ""
    key, ip = "doc:" + lh, "ip:" + vaido_auth.client_ip(request)
    if vaido_auth.too_many(key, ip):
        return err("too_many_tries", 429)
    d = vaido_auth.one("SELECT * FROM doctors WHERE login_hash = ?", (lh,)) if lh else None
    if not d or not vaido_auth.check_password(body.password, d["password_hash"]):
        vaido_auth.failed(key, ip)
        return err("wrong_login", 401)
    vaido_auth.audit(None, "doctor_login", f"doctor {d['id']}")
    return vaido_auth.start_doctor_session(d["id"], request, JSONResponse(vaido_auth.doctor_view(d)))


@router.get("/api/doctor/patients")
def my_patients(request: Request):
    """Every patient any pharmacy shared with this doctor (with the patient's agreement), newest first."""
    from . import vaido_care
    d = request.state.doctor
    with vaido_auth.conn() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT id, tenant, patient_id, created_at FROM care_access WHERE login_hash = ? AND role = 'doctor' "
            "AND revoked_at IS NULL ORDER BY id DESC", (d["login_hash"],)).fetchall()]
    out = []
    for r in rows:
        token = vaido_api.TENANT.set(r["tenant"] or None)
        try:
            p = vaido_care.db().one(
                "SELECT p.name, p.language, s.town, ph.name AS pharmacy FROM patients p JOIN stores s ON s.id = p.store_id "
                "JOIN pharmacies ph ON ph.id = s.pharmacy_id WHERE p.id = ?", (r["patient_id"],))
            last = vaido_care.db().one("SELECT feeling, at FROM checkins WHERE patient_id = ? ORDER BY at DESC LIMIT 1",
                                       (r["patient_id"],))
            alerts = vaido_care.db().one("SELECT COUNT(*) AS n FROM alerts WHERE patient_id = ? AND status = 'open'",
                                         (r["patient_id"],))
        finally:
            vaido_api.TENANT.reset(token)
        if p:
            out.append({"access_id": r["id"], "name": p["name"], "language": p["language"], "pharmacy": p["pharmacy"],
                        "town": p["town"], "shared_at": r["created_at"], "feeling": last["feeling"] if last else None,
                        "feeling_at": last["at"] if last else None, "open_alerts": alerts["n"] if alerts else 0})
    return {"patients": out, "doctor": vaido_auth.doctor_view(d)}


@router.get("/api/admin/doctors")
def list_doctors():
    with vaido_auth.conn() as c:
        rows = c.execute("SELECT id, name, login_masked, reg_no, council, specialty, clinic, city, verified_at, created_at, "
                         "last_login_at FROM doctors ORDER BY id DESC LIMIT 200").fetchall()
    return {"doctors": [dict(r) for r in rows]}


@router.post("/api/admin/doctors/{doctor_id}/verify")
def verify_doctor(doctor_id: int, request: Request):
    """The team checked the registration number with the medical council's register."""
    with vaido_auth.conn() as c:
        n = c.execute("UPDATE doctors SET verified_at = ? WHERE id = ? AND verified_at IS NULL",
                      (vaido_auth.now().isoformat(), doctor_id)).rowcount
    vaido_auth.audit((getattr(request.state, "account", None) or {}).get("id"), "doctor_verified", f"doctor {doctor_id}")
    return {"ok": bool(n)}
