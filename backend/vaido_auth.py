"""Logins. Each pharmacy signs up once (pharmacy name, owner, mobile, password) and gets its own private database:
no pharmacy can see another's stores, patients or calls. The Vaido team signs in as "admin" with VAIDO_ADMIN_PASSWORD
and sees the Admin page across all pharmacies (numbers masked). "Try the demo" opens a shared sandbox of made-up data.

Accounts live in accounts.db beside the pharmacy databases. Passwords are hashed with scrypt; the mobile number is
stored masked plus a keyed hash (privacy.py), like every other number. Sessions are random tokens in an HttpOnly
cookie; only their SHA-256 is stored. VAIDO_AUTH=off (the tests) turns logins off and uses one shared database.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import privacy, vaido_api

router = APIRouter()
IST = ZoneInfo("Asia/Kolkata")
COOKIE = "vaido_session"
SESSION_DAYS = 30
MAX_ACCOUNTS = 500
NAME_OK = vaido_api.NAME_OK

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL CHECK (role IN ('pharmacy', 'demo', 'admin')),
    tenant TEXT NOT NULL,
    login_hash TEXT NOT NULL UNIQUE,
    login_masked TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL DEFAULT '',
    pharmacy_name TEXT NOT NULL DEFAULT '',
    owner_name TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    last_login_at TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS care_access (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant TEXT NOT NULL DEFAULT '',
    patient_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('family', 'doctor')),
    name TEXT NOT NULL DEFAULT '',
    login_hash TEXT NOT NULL,
    login_masked TEXT NOT NULL DEFAULT '',
    code_hash TEXT NOT NULL,
    created_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    revoked_at TEXT,
    last_login_at TEXT
);
CREATE TABLE IF NOT EXISTS care_sessions (
    token_hash TEXT PRIMARY KEY,
    access_id INTEGER NOT NULL REFERENCES care_access(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    login_hash TEXT NOT NULL UNIQUE,
    login_masked TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    reg_no TEXT NOT NULL,
    council TEXT NOT NULL DEFAULT '',
    specialty TEXT NOT NULL DEFAULT '',
    clinic TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    verified_at TEXT,
    created_at TEXT NOT NULL,
    last_login_at TEXT
);
CREATE TABLE IF NOT EXISTS doctor_sessions (
    token_hash TEXT PRIMARY KEY,
    doctor_id INTEGER NOT NULL REFERENCES doctors(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    account_id INTEGER,
    action TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT ''
);
"""


def enabled() -> bool:
    return os.environ.get("VAIDO_AUTH", "on").lower() not in ("off", "0", "false")


def now() -> datetime:
    return datetime.now(IST).replace(microsecond=0)


def path() -> Path:
    return Path(os.environ.get("DB_PATH") or "data_store/dawa.db").resolve().parent / "accounts.db"


_schema_ready: set[str] = set()


@contextmanager
def conn():
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    try:
        if str(p) not in _schema_ready:
            c.executescript(SCHEMA)
            _schema_ready.add(str(p))
        yield c
        c.commit()
    finally:
        c.close()


def one(sql: str, args=()) -> dict | None:
    with conn() as c:
        r = c.execute(sql, args).fetchone()
    return dict(r) if r else None


def audit(account_id: int | None, action: str, detail: str = "") -> None:
    with conn() as c:
        c.execute("INSERT INTO audit(at, account_id, action, detail) VALUES (?, ?, ?, ?)",
                  (now().isoformat(), account_id, action, detail[:200]))


# ------------------------------------------------------------------ passwords and sessions

def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def check_password(pw: str, stored: str) -> bool:
    try:
        _, salt, want = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got.hex(), want)
    except (ValueError, TypeError):
        return False


def login_hash(login: str) -> str:
    login = (login or "").strip().lower()
    return "admin" if login == "admin" else "demo" if login == "demo" else privacy.phone_hash(login)


def start_session(account_id: int, request: Request, response: JSONResponse) -> JSONResponse:
    token = secrets.token_urlsafe(32)
    t = now()
    with conn() as c:
        c.execute("INSERT INTO sessions(token_hash, account_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                  (hashlib.sha256(token.encode()).hexdigest(), account_id, t.isoformat(),
                   (t + timedelta(days=SESSION_DAYS)).isoformat()))
        c.execute("UPDATE accounts SET last_login_at = ? WHERE id = ?", (t.isoformat(), account_id))
        c.execute("DELETE FROM sessions WHERE expires_at < ?", (t.isoformat(),))
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax", secure=https, path="/")
    return response


def account_for(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    r = one("SELECT a.* FROM sessions s JOIN accounts a ON a.id = s.account_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?", (hashlib.sha256(token.encode()).hexdigest(), now().isoformat()))
    if r and r["role"] == "admin" and not admin_password():
        return None          # the team password was removed: team sessions end
    return r


def admin_password() -> str:
    return os.environ.get("VAIDO_ADMIN_PASSWORD", "").strip()


def public_view(a: dict) -> dict:
    return {"role": a["role"], "pharmacy_name": a["pharmacy_name"], "owner_name": a["owner_name"],
            "login": a["login_masked"] or a["role"]}


# ------------------------------------------------------------------ guessing limits (per login and per address)

_fails: dict[str, list[float]] = {}
_flock = threading.Lock()
WINDOW_S, MAX_FAILS = 15 * 60, 8


def too_many(*keys: str) -> bool:
    t = time.time()
    with _flock:
        return any(len([x for x in _fails.get(k, []) if t - x < WINDOW_S]) >= MAX_FAILS for k in keys)


def failed(*keys: str) -> None:
    t = time.time()
    with _flock:
        for k in keys:
            _fails[k] = [x for x in _fails.get(k, []) if t - x < WINDOW_S] + [t]


def client_ip(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


def err(code: str, status: int = 422) -> JSONResponse:
    return JSONResponse({"error": code}, status_code=status)


# ------------------------------------------------------------------ routes

class SignupIn(BaseModel):
    pharmacy_name: str = Field(min_length=2, max_length=60)
    owner_name: str = Field("", max_length=60)
    mobile: str = Field(min_length=6, max_length=20)
    password: str = Field(min_length=6, max_length=100)


class LoginIn(BaseModel):
    mobile: str = Field(min_length=1, max_length=20)
    password: str = Field(min_length=1, max_length=100)


@router.post("/api/auth/signup")
def signup(body: SignupIn, request: Request):
    ip = "ip:" + client_ip(request)
    if too_many(ip + ":signup"):
        return err("too_many_tries", 429)
    name, owner = vaido_api.clean_name(body.pharmacy_name), vaido_api.clean_name(body.owner_name)
    if len(name) < 2 or not NAME_OK.match(name) or (owner and not NAME_OK.match(owner)):
        return err("bad_name")
    mobile = vaido_api.norm_phone(body.mobile)
    if not mobile:
        return err("bad_phone")
    with conn() as c:
        if c.execute("SELECT COUNT(*) FROM accounts WHERE role = 'pharmacy'").fetchone()[0] >= MAX_ACCOUNTS:
            return err("signups_full", 409)
        if c.execute("SELECT 1 FROM accounts WHERE login_hash = ?", (login_hash(mobile),)).fetchone():
            failed(ip + ":signup")
            return err("mobile_taken", 409)
        aid = c.execute("INSERT INTO accounts(role, tenant, login_hash, login_masked, password_hash, pharmacy_name, "
                        "owner_name, created_at) VALUES ('pharmacy', '', ?, ?, ?, ?, ?, ?)",
                        (login_hash(mobile), privacy.mask(mobile), hash_password(body.password), name, owner,
                         now().isoformat())).lastrowid
        c.execute("UPDATE accounts SET tenant = ? WHERE id = ?", (f"p{aid}", aid))
    tdb = vaido_api.db.get(f"p{aid}")            # the pharmacy's own database, named as it signed up
    with tdb.conn() as c:
        c.execute("UPDATE pharmacies SET name = ?, owner_name = ? WHERE id = (SELECT MIN(id) FROM pharmacies)",
                  (name, owner))
    audit(aid, "signup")
    a = one("SELECT * FROM accounts WHERE id = ?", (aid,))
    return start_session(aid, request, JSONResponse(public_view(a)))


@router.post("/api/auth/login")
def login(body: LoginIn, request: Request):
    who = body.mobile.strip().lower()
    key, ip = "login:" + login_hash(who), "ip:" + client_ip(request)
    if too_many(key, ip):
        return err("too_many_tries", 429)
    if who == "admin":
        pw = admin_password()
        if not pw or not hmac.compare_digest(body.password, pw):
            failed(key, ip)
            return err("wrong_login", 401)
        with conn() as c:
            row = c.execute("SELECT id FROM accounts WHERE login_hash = 'admin'").fetchone()
            aid = row[0] if row else c.execute(
                "INSERT INTO accounts(role, tenant, login_hash, pharmacy_name, created_at) "
                "VALUES ('admin', 'demo', 'admin', 'Vaido team', ?)", (now().isoformat(),)).lastrowid
    else:
        a = one("SELECT * FROM accounts WHERE login_hash = ? AND role = 'pharmacy'", (login_hash(who),))
        if not a or not check_password(body.password, a["password_hash"]):
            failed(key, ip)
            return err("wrong_login", 401)
        aid = a["id"]
    audit(aid, "login")
    return start_session(aid, request, JSONResponse(public_view(one("SELECT * FROM accounts WHERE id = ?", (aid,)))))


@router.post("/api/auth/demo")
def demo(request: Request):
    """The shared sandbox of made-up data, for mentors and judges. No real patient belongs here."""
    with conn() as c:
        row = c.execute("SELECT id FROM accounts WHERE login_hash = 'demo'").fetchone()
        aid = row[0] if row else c.execute(
            "INSERT INTO accounts(role, tenant, login_hash, pharmacy_name, created_at) "
            "VALUES ('demo', 'demo', 'demo', 'Demo pharmacy', ?)", (now().isoformat(),)).lastrowid
    tdb = vaido_api.db.get("demo")
    if not tdb.one("SELECT 1 AS x FROM patients LIMIT 1"):     # pressing "Try the demo" is asking for the made-up data
        from . import seed_demo
        vaido_api.in_tenant("demo", seed_demo.demo_seed)
    return start_session(aid, request, JSONResponse(public_view(one("SELECT * FROM accounts WHERE id = ?", (aid,)))))


@router.post("/api/auth/logout")
def logout(request: Request):
    token = request.cookies.get(COOKIE)
    if token:
        with conn() as c:
            c.execute("DELETE FROM sessions WHERE token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))
    care = request.cookies.get(CARE_COOKIE)
    if care:
        with conn() as c:
            c.execute("DELETE FROM care_sessions WHERE token_hash = ?", (hashlib.sha256(care.encode()).hexdigest(),))
    doc = request.cookies.get(DOC_COOKIE)
    if doc:
        with conn() as c:
            c.execute("DELETE FROM doctor_sessions WHERE token_hash = ?", (hashlib.sha256(doc.encode()).hexdigest(),))
    r = JSONResponse({"ok": True})
    r.delete_cookie(COOKIE, path="/")
    r.delete_cookie(CARE_COOKIE, path="/")
    r.delete_cookie(DOC_COOKIE, path="/")
    return r


@router.get("/api/auth/me")
def me(request: Request):
    if not enabled():
        return {"role": "open", "pharmacy_name": "", "owner_name": "", "login": "", "auth": False}
    a = account_for(request)
    if not a:
        c = care_account_for(request)
        if c:
            return care_view(c)
        d = doctor_for(request)
        if d:
            return doctor_view(d)
        return err("login_required", 401)
    return {**public_view(a), "auth": True}


# ------------------------------------------------------------------ family and doctor: one patient, by a pharmacist's code

CARE_COOKIE = "vaido_care"
CARE_DAYS = 30


def code_hash(login_h: str, code: str) -> str:
    return hashlib.sha256(f"{login_h}:{code}".encode()).hexdigest()


def care_account_for(request: Request) -> dict | None:
    token = request.cookies.get(CARE_COOKIE)
    if not token:
        return None
    return one("SELECT a.* FROM care_sessions s JOIN care_access a ON a.id = s.access_id WHERE s.token_hash = ? "
               "AND s.expires_at > ? AND a.revoked_at IS NULL",
               (hashlib.sha256(token.encode()).hexdigest(), now().isoformat()))


DOC_COOKIE = "vaido_doc"


def doctor_for(request: Request) -> dict | None:
    token = request.cookies.get(DOC_COOKIE)
    if not token:
        return None
    return one("SELECT d.* FROM doctor_sessions s JOIN doctors d ON d.id = s.doctor_id WHERE s.token_hash = ? "
               "AND s.expires_at > ?", (hashlib.sha256(token.encode()).hexdigest(), now().isoformat()))


def doctor_view(d: dict) -> dict:
    return {"role": "doctor", "doctor": True, "auth": True, "pharmacy_name": d["name"], "owner_name": "",
            "login": d["login_masked"], "reg_no": d["reg_no"], "council": d["council"], "specialty": d["specialty"],
            "clinic": d["clinic"], "city": d["city"], "verified": bool(d["verified_at"])}


def start_doctor_session(doctor_id: int, request: Request, response: JSONResponse) -> JSONResponse:
    token = secrets.token_urlsafe(32)
    t = now()
    with conn() as c:
        c.execute("INSERT INTO doctor_sessions(token_hash, doctor_id, expires_at) VALUES (?, ?, ?)",
                  (hashlib.sha256(token.encode()).hexdigest(), doctor_id, (t + timedelta(days=SESSION_DAYS)).isoformat()))
        c.execute("UPDATE doctors SET last_login_at = ? WHERE id = ?", (t.isoformat(), doctor_id))
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(DOC_COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax", secure=https, path="/")
    return response


def care_view(c: dict) -> dict:
    return {"role": c["role"], "pharmacy_name": c["name"], "owner_name": "", "login": c["login_masked"],
            "auth": True, "care": True}


class CareLoginIn(BaseModel):
    mobile: str = Field(min_length=6, max_length=20)
    code: str = Field(min_length=6, max_length=6)


@router.post("/api/auth/care-login")
def care_login(body: CareLoginIn, request: Request):
    lh = privacy.phone_hash(vaido_api.norm_phone(body.mobile) or "")
    key, ip = "care:" + lh, "ip:" + client_ip(request)
    if too_many(key, ip):
        return err("too_many_tries", 429)
    a = one("SELECT * FROM care_access WHERE login_hash = ? AND code_hash = ? AND revoked_at IS NULL "
            "ORDER BY id DESC LIMIT 1", (lh, code_hash(lh, body.code.strip())))
    if not lh or not a:
        failed(key, ip)
        return err("wrong_code", 401)
    token = secrets.token_urlsafe(32)
    t = now()
    with conn() as c:
        c.execute("INSERT INTO care_sessions(token_hash, access_id, expires_at) VALUES (?, ?, ?)",
                  (hashlib.sha256(token.encode()).hexdigest(), a["id"], (t + timedelta(days=CARE_DAYS)).isoformat()))
        c.execute("UPDATE care_access SET last_login_at = ? WHERE id = ?", (t.isoformat(), a["id"]))
    audit(None, f"care_login_{a['role']}", f"access {a['id']}")
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    r = JSONResponse(care_view(a))
    r.set_cookie(CARE_COOKIE, token, max_age=CARE_DAYS * 86400, httponly=True, samesite="lax", secure=https, path="/")
    return r


def reset_password(account_id: int, password: str) -> bool:
    """Admin sets a new password for a pharmacy that forgot theirs. Signs that pharmacy out everywhere."""
    with conn() as c:
        row = c.execute("SELECT login_hash FROM accounts WHERE id = ? AND role = 'pharmacy'", (account_id,)).fetchone()
        if not row:
            return False
        c.execute("UPDATE accounts SET password_hash = ? WHERE id = ?", (hash_password(password), account_id))
        c.execute("DELETE FROM sessions WHERE account_id = ?", (account_id,))
    with _flock:
        _fails.pop("login:" + row[0], None)            # the old wrong tries no longer lock them out
    audit(account_id, "password_reset_by_admin")
    return True


def pharmacy_accounts() -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT id, role, tenant, login_masked, pharmacy_name, owner_name, created_at, last_login_at "
            "FROM accounts WHERE role IN ('pharmacy', 'demo') ORDER BY id")]


# ------------------------------------------------------------------ the gate in front of every /api route

PUBLIC = ("/api/auth/", "/api/health", "/api/config", "/api/strings", "/api/twilio/")
DEMO_ONLY = ("/api/demo/", "/api/outage", "/api/depth/outage")          # sandbox tools a real pharmacy never needs


def gate(request: Request) -> tuple[JSONResponse | None, str | None]:
    """(refusal or None, tenant). Twilio's webhooks name their pharmacy in ?p= and prove it with the call's code."""
    p = request.url.path
    if not enabled() or not p.startswith("/api/"):
        return None, None
    if p.startswith("/api/twilio/"):
        t = request.query_params.get("p")
        return None, t if t and vaido_api.TENANT_ID.match(t) else None
    if p.startswith("/api/carelink/"):                 # a family member's or doctor's one patient, nothing else
        c = care_account_for(request)
        if not c:                                      # a signed-in doctor opens one patient shared with them
            d, a = doctor_for(request), request.query_params.get("a", "")
            if d and a.isdigit():
                c = one("SELECT * FROM care_access WHERE id = ? AND login_hash = ? AND role = 'doctor' "
                        "AND revoked_at IS NULL", (int(a), d["login_hash"]))
                if c:
                    c = {**c, "name": d["name"]}
        if not c:
            return err("login_required", 401), None
        request.state.care = c
        return None, c["tenant"] or None
    if p.startswith("/api/doctor/"):                   # a doctor's own list, across pharmacies
        d = doctor_for(request)
        if not d:
            return err("login_required", 401), None
        request.state.doctor = d
        return None, None
    if p.startswith(PUBLIC):
        return None, None
    a = account_for(request)
    if not a:
        return err("login_required", 401), None
    request.state.account = a
    if p.startswith("/api/admin/") and a["role"] != "admin":
        return err("team_only", 403), None
    if a["role"] == "pharmacy":
        if p.startswith(DEMO_ONLY) or (p == "/api/clock" and request.method != "GET"):
            return err("not_for_real_pharmacies", 403), None
    return None, a["tenant"]
