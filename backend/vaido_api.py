"""Vaido API: pharmacy counter, calls, refills, owner dashboard.

Mounted by main.py. Vaido never gives medical advice: every patient-facing sentence is built from
i18n templates plus the rows the pharmacist confirmed. Nothing here calculates or changes a dose.
All scheduling uses the demo clock (clock_now), never the wall clock directly.
"""
import json
import re
import sqlite3
import threading
import uuid
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

from . import i18n, privacy, vaido_meds, vaido_voice
from .vaido_db import SEED_PHARMACY, SEED_STORES, VaidoDB, loads

router = APIRouter()
db = None   # Tenants (see init)

IST = ZoneInfo("Asia/Kolkata")
MEDICAL_ADVICE_LINE = "Vaido does not give medical advice. It repeats what your doctor and pharmacist decided."
LANGS = ("te", "kn", "hi", "en")
PURPOSES = ("reminders", "refill_calls", "family_alerts")
CALL_PURPOSES = ("reminders", "refill_calls")
WELCOME_DELAY_S = 10        # the welcome call rings while she is still at the counter
CHRONIC_CHECK_WEEKS = 8
DOSE_CHECK_TIME = {"night": "20:30", "afternoon": "14:30", "morning": "09:30"}  # 30 min after the latest dose
REFILL_CALL_TIME = "11:00"
REFILL_LEAD_DAYS = 3      # the refill call rings 3 days before the supply runs out
LOST_AFTER_DAYS = 5       # not collected by run-out + 5 days: the refill is counted as lost
MAX_PHOTO_BYTES = 8 * 1024 * 1024
CONFIRMED_BY = "patient (pressed 1 on the welcome call)"   # the patient's own consent, given on the welcome call


# Each pharmacy has its own private database file. The signed-in account picks it for the request (vaido_auth);
# with no account (tests, logins off) the one shared database at DB_PATH is used, as before.
TENANT: ContextVar[str | None] = ContextVar("vaido_tenant", default=None)
TENANT_ID = re.compile(r"^(demo|p\d{1,9})$")


class Tenants:
    """Looks like a VaidoDB; every call goes to the current pharmacy's own database."""

    def __init__(self, default: VaidoDB, root: Path):
        self.default, self.root, self._open, self._lock = default, root, {}, threading.Lock()

    def get(self, tenant: str | None) -> VaidoDB:
        if not tenant:
            return self.default
        if not TENANT_ID.match(tenant):
            raise ValueError("bad tenant")
        with self._lock:
            if tenant not in self._open:
                folder = self.root / tenant
                folder.mkdir(parents=True, exist_ok=True)
                self._open[tenant] = VaidoDB(folder / "vaido.db")
            return self._open[tenant]

    def current(self) -> VaidoDB:
        return self.get(TENANT.get())

    def tenant_ids(self) -> list[str]:
        if not self.root.exists():
            return []
        return sorted(d.name for d in self.root.iterdir() if TENANT_ID.match(d.name) and (d / "vaido.db").exists())

    def __getattr__(self, name):
        return getattr(self.current(), name)


def init(path: str | Path) -> Tenants:
    global db
    path = Path(path)
    db = Tenants(VaidoDB(path), path.parent / "tenants")
    return db


def in_tenant(tenant: str | None, fn, *args, **kw):
    """Run fn with that pharmacy's database (for the call scheduler and the admin view, which see every pharmacy)."""
    token = TENANT.set(tenant)
    try:
        return fn(*args, **kw)
    finally:
        TENANT.reset(token)


def err(code: str, http_status: int = 422, /, **extra) -> JSONResponse:
    """An error body {"error": code, ...extra}. The HTTP status is positional so extra may carry a 'status' field."""
    return JSONResponse({"error": code, **extra}, status_code=http_status)


# ------------------------------------------------------------------ demo clock

def clock_offset() -> int:
    row = db.one("SELECT offset_minutes FROM clock WHERE id = 1")
    return row["offset_minutes"] if row else 0


def clock_now() -> datetime:
    """Demo time: real IST time plus the demo offset (Phase 2 adds the +1 day / +7 days controls)."""
    real = datetime.now(IST).replace(tzinfo=None, microsecond=0)
    return real + timedelta(minutes=clock_offset())


def clock_today() -> date:
    return clock_now().date()


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


@router.get("/api/clock")
def clock():
    now = clock_now()
    return {"now": iso(now), "today": now.date().isoformat(), "offset_minutes": clock_offset()}


# ------------------------------------------------------------------ basics

@router.get("/api/pharmacy")
def pharmacy():
    """The pharmacy (chain) and its stores, for the role switcher's store picker."""
    p = db.pharmacy()
    for s in p["stores"]:
        s["call_open"] = i18n.v("call_open", "en", pharmacy=p["name"], pharmacist=s["pharmacist_name"])
        s["patients"] = db.one("SELECT COUNT(*) AS n FROM patients WHERE store_id = ? AND enrolled_at IS NOT NULL",
                               (s["id"],))["n"]
    p["demo_data"] = db.one("SELECT COUNT(*) AS n FROM patients WHERE is_demo > 0")["n"] > 0
    p["blank"] = is_blank(p)
    p["demo_names"] = has_demo_names(p)
    return p


def is_blank(p: dict) -> bool:
    """A new install: no name and no store yet. The pharmacy sets itself up on the Your pharmacy screen."""
    return not p["name"] and not p["stores"]


def has_demo_names(p: dict) -> bool:
    """True on a fresh start (the free host wipes its disk on every restart): blank, or the sample chain's names.
    Then a browser that saved this shop's names may put them back."""
    keys = ("name", "town", "pharmacist_name", "phone")
    return is_blank(p) or (p["name"], p["owner_name"]) == (SEED_PHARMACY["name"], SEED_PHARMACY["owner_name"]) and \
        [tuple(s[k] for k in keys) for s in p["stores"]] == [tuple(s[k] for k in keys) for s in SEED_STORES]


# ------------------------------------------------------------------ your pharmacy (names patients hear on every call)

# letters in any script (with Indic vowel signs and viramas), digits, spaces and simple punctuation
NAME_OK = re.compile(r"^[\w\u0900-\u097F\u0C00-\u0C7F\u0C80-\u0CFF\u200C\u200D .,&'()/-]+$")


def clean_name(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


class PharmacyIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    owner_name: str = Field("", max_length=60)

    @field_validator("name", "owner_name")
    @classmethod
    def plain(cls, v: str) -> str:
        v = clean_name(v)
        if v and not NAME_OK.match(v):
            raise ValueError("letters, numbers, spaces and . , & ' ( ) / - only")
        return v


class StoreIn(BaseModel):
    town: str = Field(min_length=2, max_length=40)
    pharmacist_name: str = Field(min_length=2, max_length=40)
    phone: str = Field("", max_length=20)
    address: str = Field("", max_length=200)

    @field_validator("address")
    @classmethod
    def address_ok(cls, v: str) -> str:
        v = " ".join((v or "").split())
        if re.search(r"[<>{}\[\]`$]", v):
            raise ValueError("letters, numbers and normal punctuation only")
        return v

    @field_validator("town", "pharmacist_name")
    @classmethod
    def plain(cls, v: str) -> str:
        v = clean_name(v)
        if len(v) < 2 or not NAME_OK.match(v):
            raise ValueError("letters, numbers, spaces and . , & ' ( ) / - only")
        return v

    @field_validator("phone")
    @classmethod
    def digits(cls, v: str) -> str:
        v = (v or "").strip()
        if v and not re.fullmatch(r"\+?[\d ]{6,18}", v):
            raise ValueError("digits only")
        return v


def rename_stores(c, pharmacy_id: int, name: str) -> None:
    c.execute("UPDATE stores SET name = ? || ', ' || town WHERE pharmacy_id = ?", (name, pharmacy_id))


# ------------------------------------------------------------------ "Your pharmacy" by voice (Wispr Flow dictation)
# The owner says it once: "Sri Lakshmi Medicals, owner Ravi, store in Jayanagar Bengaluru, pharmacist Asha,
# phone 98480 22338, address 12 Main Road, Jayanagar, Bengaluru 560041". Rules only: each keyword starts a field,
# the words before the first keyword are the pharmacy's name. Nothing is saved until the owner checks and saves.
SETUP_KEYS = [
    ("address", r"(?:shop |store |full )?address(?: is)?|pata"),
    ("owner_name", r"owner(?: name)?(?: is)?|owned by|proprietor|malik"),
    ("pharmacist_name", r"pharmacist(?: name)?(?: is)?|chemist(?: name)? is"),
    ("phone", r"(?:shop |store )?(?:phone|mobile|contact)(?: number)?(?: is)?|number is"),
    ("town", r"(?:store|shop|branch) (?:is )?(?:in|at)|located (?:in|at)|place(?: is)?|area(?: is)?"),
    ("name", r"(?:pharmacy|shop|store|medical(?:s)?)(?: name)?(?: is| called)|pharmacy name|name is"),
]
SETUP_RX = re.compile(r"\b(" + "|".join(f"(?P<{k}>{rx})" for k, rx in SETUP_KEYS) + r")\b[\s:,-]*", re.I)


class SetupTextIn(BaseModel):
    text: str = Field(min_length=2, max_length=600)


def parse_setup(text: str) -> dict:
    text = " ".join(text.split())
    marks = [(m.start(), m.end(), m.lastgroup if m.lastgroup in dict(SETUP_KEYS) else
              next(k for k, _ in SETUP_KEYS if m.group(k))) for m in SETUP_RX.finditer(text)]
    out: dict[str, str] = {}
    first = text[:marks[0][0]] if marks else text
    if first.strip(" ,.;"):
        out["name"] = first
    for i, (_, end, key) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        val = text[end:stop]
        if val.strip(" ,.;") and key not in out:
            out[key] = val
    clean = {k: v.strip(" ,.;:-") for k, v in out.items()}
    if "phone" in clean:
        digits = re.sub(r"[^\d+]", "", clean["phone"])
        clean["phone"] = digits if 6 <= len(digits.lstrip("+")) <= 15 else ""
    for k in ("name", "owner_name", "pharmacist_name", "town"):
        if k in clean:
            clean[k] = clean_name(re.sub(r"[^\w .,&'()/-]", " ", clean[k], flags=re.U))[:60 if k != "town" else 40]
    if "address" in clean:
        clean["address"] = clean["address"][:200]
        if "town" not in clean:                  # "…, Jayanagar, Bengaluru 560041" → place "Jayanagar, Bengaluru"
            parts = [p.strip() for p in re.sub(r"\b\d{6}\b", "", clean["address"]).split(",") if p.strip()]
            if len(parts) >= 2:
                clean["town"] = clean_name(", ".join(parts[-2:]))[:40]
    return {k: v for k, v in clean.items() if v}


@router.post("/api/pharmacy/parse")
def setup_from_voice(body: SetupTextIn):
    """Fill the 'Your pharmacy' boxes from one dictated sentence. Returns the fields it found; saves nothing."""
    return {"fields": parse_setup(body.text)}


@router.put("/api/pharmacy")
def update_pharmacy(body: PharmacyIn):
    """The pharmacy's own name and owner: every call, schedule and briefing says this name."""
    p = db.pharmacy()
    with db.conn() as c:
        c.execute("UPDATE pharmacies SET name = ?, owner_name = ? WHERE id = ?", (body.name, body.owner_name, p["id"]))
        rename_stores(c, p["id"], body.name)
    return pharmacy()


@router.put("/api/stores/{store_id}")
def update_store(store_id: int, body: StoreIn):
    s = store_or_none(store_id)
    if not s:
        return err("store_not_found", 404)
    with db.conn() as c:
        c.execute("UPDATE stores SET town = ?, pharmacist_name = ?, phone = ?, address = ?, name = ? WHERE id = ?",
                  (body.town, body.pharmacist_name, body.phone, body.address, f"{s['pharmacy_name']}, {body.town}", store_id))
    return pharmacy()


@router.post("/api/stores")
def add_store(body: StoreIn):
    p = db.pharmacy()
    if not p["name"]:
        return err("pharmacy_name_first", 409)
    if len(p["stores"]) >= 20:
        return err("too_many_stores", 409)
    with db.conn() as c:
        new_id = c.execute("INSERT INTO stores(pharmacy_id, name, town, pharmacist_name, phone, address) "
                           "VALUES (?, ?, ?, ?, ?, ?)", (p["id"], f"{p['name']}, {body.town}", body.town,
                                                         body.pharmacist_name, body.phone, body.address)).lastrowid
    return {**pharmacy(), "new_store_id": new_id}


@router.delete("/api/stores/{store_id}")
def delete_store(store_id: int):
    """Remove a store. Never one with patients: their records and calls belong to it."""
    if not store_or_none(store_id):
        return err("store_not_found", 404)
    n = db.one("SELECT COUNT(*) AS n FROM patients WHERE store_id = ?", (store_id,))["n"]
    if n:
        return err("store_has_patients", 409, patients=n)
    try:
        with db.conn() as c:
            c.execute("DELETE FROM billing_rows WHERE store_id = ?", (store_id,))
            c.execute("DELETE FROM support_questions WHERE store_id = ?", (store_id,))
            c.execute("DELETE FROM tickets WHERE store_id = ?", (store_id,))
            c.execute("DELETE FROM stores WHERE id = ?", (store_id,))
    except sqlite3.IntegrityError:
        return err("store_in_use", 409)
    return pharmacy()


class RestoreIn(PharmacyIn):
    stores: list[StoreIn] = Field(min_length=1, max_length=20)


restore_lock = threading.Lock()   # two open tabs restoring at once must not add a branch twice


@router.post("/api/pharmacy/restore")
def restore_names(body: RestoreIn):
    """After a restart, a browser that saved this shop's names puts them back. Only over the demo's names, so a
    shop's names are never overwritten by another browser's."""
    with restore_lock:
        p = db.pharmacy()
        if not has_demo_names(p):
            return {**pharmacy(), "restored": False}
        with db.conn() as c:
            c.execute("UPDATE pharmacies SET name = ?, owner_name = ? WHERE id = ?", (body.name, body.owner_name, p["id"]))
            for i, st in enumerate(body.stores):
                name = f"{body.name}, {st.town}"
                if i < len(p["stores"]):
                    c.execute("UPDATE stores SET name = ?, town = ?, pharmacist_name = ?, phone = ? WHERE id = ?",
                              (name, st.town, st.pharmacist_name, st.phone, p["stores"][i]["id"]))
                else:
                    c.execute("INSERT INTO stores(pharmacy_id, name, town, pharmacist_name, phone) VALUES (?, ?, ?, ?, ?)",
                              (p["id"], name, st.town, st.pharmacist_name, st.phone))
        return {**pharmacy(), "restored": True}


@router.post("/api/pharmacy/demo-names")
def demo_names():
    """Back to the demo pharmacy's names (the Demo script's recorded audio uses them)."""
    p = db.pharmacy()
    with db.conn() as c:
        c.execute("UPDATE pharmacies SET name = ?, owner_name = ? WHERE id = ?",
                  (SEED_PHARMACY["name"], SEED_PHARMACY["owner_name"], p["id"]))
        for store, seed in zip(p["stores"], SEED_STORES):
            c.execute("UPDATE stores SET name = ?, town = ?, pharmacist_name = ?, phone = ? WHERE id = ?",
                      (seed["name"], seed["town"], seed["pharmacist_name"], seed["phone"], store["id"]))
    return pharmacy()


def store_or_none(store_id: int) -> dict | None:
    return db.one("SELECT s.*, p.name AS pharmacy_name FROM stores s JOIN pharmacies p ON p.id = s.pharmacy_id "
                  "WHERE s.id = ?", (store_id,))


@router.get("/api/counter/options")
def counter_options():
    return {"medicines": vaido_meds.options(), "languages": [{"id": k, **i18n.LANGS[k]} for k in LANGS],
            "purposes": list(PURPOSES), "age_bands": ["under 40", "40-59", "60+"]}


class ParseIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


@router.post("/api/counter/parse")
def counter_parse(body: ParseIn):
    """Typed or dictated prescription lines -> draft rows (local rules, no AI). The pharmacist confirms each row.
    Each line goes through the same parser as the Counter mic (plain words, several medicines in one sentence);
    a line it can't read as a prescription falls back to the shorthand parser, so a bare name still becomes a row."""
    return {"rows": parse_counter_text(body.text)}


def parse_counter_text(text: str) -> list[dict]:
    rows = []
    for line in re.split(r"[\n;]+", text or ""):
        if not line.strip():
            continue
        spoken = vaido_voice.parse_spoken(vaido_voice.clean(line))
        rows += spoken or [r for r in [vaido_meds.parse_line(line)] if r]
    return rows


# ------------------------------------------------------------------ hands-free counter (Phase 9)

class VoiceIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    expect: Literal["any", "consent"] = "any"


@router.post("/api/counter/voice")
def counter_voice(body: VoiceIn):
    """What the pharmacist said (any speech engine, Wispr Flow included) -> draft fields, a command, or the
    patient's consent answer. Rules only; every row stays a draft until the pharmacist confirms it."""
    return vaido_voice.understand(body.text, body.expect)


class ReadbackIn(BaseModel):
    rows: list[dict] = Field(default_factory=list, max_length=15)
    patient: dict | None = None
    family: dict | None = None
    first: int = Field(1, ge=1, le=15)   # number of the first row, so 'line 3' matches the screen


@router.post("/api/counter/readback")
def counter_readback(body: ReadbackIn):
    """The English sentence Vaido says back to the pharmacist before anything is confirmed."""
    return vaido_voice.readback(body.rows, body.patient, body.family, body.first)


# ------------------------------------------------------------------ medicine rows + spoken schedule

class MedRow(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    strength: str = Field("", max_length=30)
    morning: int = Field(0, ge=0, le=4)
    afternoon: int = Field(0, ge=0, le=4)
    night: int = Field(0, ge=0, le=4)
    food_timing: Literal["before", "after", "any"] = "after"
    duration_days: int | None = Field(None, ge=1, le=365)
    is_antibiotic: bool = False
    is_chronic: bool = False
    pack_size: int | None = Field(None, ge=1, le=1000)
    unit_price: float | None = Field(None, ge=0, le=100000)
    confirmed: bool = False
    # read from the strip's QR (Phase 6): the label only, never a check of authenticity
    batch: str = Field("", max_length=40)
    expiry: str = Field("", max_length=20)
    manufacturer: str = Field("", max_length=80)


def row_problems(m: MedRow) -> list[str]:
    out = []
    if m.morning + m.afternoon + m.night == 0:
        out.append("no_dose_time")
    if m.is_antibiotic and not m.duration_days:
        out.append("antibiotic_needs_days")
    if not m.is_chronic and not m.duration_days:
        out.append("days_or_chronic")
    if m.is_antibiotic and m.is_chronic:
        out.append("antibiotic_and_chronic")
    return out


def spoken_name(m: dict) -> str:
    return f"{m['name']} {m['strength']}".strip()


def times_phrase(m: dict, lang: str) -> str:
    parts = []
    for part in ("morning", "afternoon", "night"):
        n = m[part]
        if n:
            word = i18n.v(f"part_{part}", lang)
            parts.append(word if n == 1 else i18n.v("part_count", lang, part=word, n=n))
    return i18n.join(parts, lang, article=False)


def schedule_text(meds: list[dict], lang: str, pharmacy_name: str, calls: bool) -> dict:
    """Everything the patient hears at the counter, assembled only from confirmed rows + templates."""
    lines = [i18n.v("sched_intro", lang, pharmacy=pharmacy_name)]
    for m in meds:
        duration = (i18n.v("for_days", lang, n=m["duration_days"]) if m.get("duration_days")
                    else i18n.v("every_day", lang))
        lines.append(i18n.v("sched_med", lang, name=spoken_name(m), times=times_phrase(m, lang),
                            food=i18n.food(m["food_timing"], lang), duration=duration))
        if m.get("is_antibiotic") and m.get("duration_days"):
            lines.append(i18n.v("antibiotic_exact", lang, name=m["name"], n=m["duration_days"]))
    lines.append(i18n.v("sched_outro_calls" if calls else "sched_outro_nocalls", lang))
    return {"lang": lang, "lines": lines, "text": " ".join(lines)}


class ScheduleIn(BaseModel):
    store_id: int
    language: Literal["te", "kn", "hi", "en"]
    medicines: list[MedRow] = Field(min_length=1, max_length=15)
    calls: bool = True


@router.post("/api/counter/schedule-text")
def counter_schedule_text(body: ScheduleIn):
    s = store_or_none(body.store_id)
    if not s:
        return err("store_not_found", 404)
    return schedule_text([m.model_dump() for m in body.medicines], body.language, s["pharmacy_name"], body.calls)


@router.get("/api/consent-line")
def consent_line(store_id: int, lang: str = "te"):
    s = store_or_none(store_id)
    if not s:
        return err("store_not_found", 404)
    lang = lang if lang in LANGS else "en"
    return {"lang": lang, "text": i18n.v("consent_line", lang, pharmacy=s["pharmacy_name"]),
            "english": i18n.v("consent_line", "en", pharmacy=s["pharmacy_name"])}


# ------------------------------------------------------------------ patients

def norm_phone(raw: str) -> str | None:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return f"+91{digits}" if re.fullmatch(r"[6-9]\d{9}", digits) else None


class FamilyIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    relation: str = Field("", max_length=30)
    phone: str
    language: Literal["te", "kn", "hi", "en"] = "en"


class PatientIn(BaseModel):
    store_id: int
    name: str = Field(min_length=1, max_length=60)
    phone: str
    language: Literal["te", "kn", "hi", "en"]
    age_band: str = Field("", max_length=20)
    has_smartphone: bool = False
    family: FamilyIn | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        return v.strip()


@router.post("/api/patients")
def create_patient(body: PatientIn):
    """Create the patient, or update them if this store already has the phone number (re-enrolment)."""
    if not store_or_none(body.store_id):
        return err("store_not_found", 404)
    phone = norm_phone(body.phone)
    if not phone:
        return err("bad_phone", field="phone")
    fam_phone = None
    if body.family:
        fam_phone = norm_phone(body.family.phone)
        if not fam_phone:
            return err("bad_phone", field="family.phone")
    existing = db.one("SELECT id FROM patients WHERE store_id = ? AND phone_hash = ?",
                      (body.store_id, privacy.phone_hash(phone)))
    with db.conn() as c:
        if existing:
            pid = existing["id"]
            c.execute("UPDATE patients SET name=?, language=?, age_band=?, has_smartphone=? WHERE id=?",
                      (body.name, body.language, body.age_band, int(body.has_smartphone), pid))
        else:
            pid = c.execute("INSERT INTO patients(store_id, name, phone, phone_enc, phone_hash, language, age_band, "
                            "has_smartphone) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (body.store_id, body.name, *privacy.protect(phone), body.language, body.age_band,
                             int(body.has_smartphone))).lastrowid
        if body.family:
            f = (body.family.name.strip(), body.family.relation, *privacy.protect(fam_phone), body.family.language)
            old = c.execute("SELECT id FROM family_contacts WHERE patient_id = ? ORDER BY id DESC LIMIT 1", (pid,)).fetchone()
            if old:  # keep the row: past family-alert calls point at it
                c.execute("UPDATE family_contacts SET name=?, relation=?, phone=?, phone_enc=?, phone_hash=?, language=? "
                          "WHERE id=?", (*f, old["id"]))
            else:
                c.execute("INSERT INTO family_contacts(patient_id, name, relation, phone, phone_enc, phone_hash, language) "
                          "VALUES (?, ?, ?, ?, ?, ?, ?)", (pid, *f))
    return {"id": pid, "phone": privacy.mask(phone), "existing": bool(existing)}


@router.delete("/api/patients/{patient_id}")
def erase_patient(patient_id: int):
    """Erase a patient and everything about her at this pharmacy (her right to be forgotten): consents, prescriptions,
    medicines, calls, alerts, check-ins, family contacts, doctor notes, and every family or doctor access to her record.
    Her mobile number then reads as a new patient at the Counter."""
    if not db.one("SELECT id FROM patients WHERE id = ?", (patient_id,)):
        return err("patient_not_found", 404)
    with db.conn() as c:
        c.execute("PRAGMA foreign_keys = OFF")   # erase in any order, then clear every row left pointing at her data
        tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()]
        cols = {t: {r[1] for r in c.execute(f"PRAGMA table_info({t})").fetchall()} for t in tables}
        rx = [r[0] for r in c.execute("SELECT id FROM prescriptions WHERE patient_id = ?", (patient_id,)).fetchall()]
        meds = [r[0] for r in c.execute(f"SELECT id FROM medicines WHERE prescription_id IN ({','.join('?' * len(rx)) or 'NULL'})", rx).fetchall()]
        calls = [r[0] for r in c.execute("SELECT id FROM calls WHERE patient_id = ?", (patient_id,)).fetchall()]
        def gone(t, col, ids):
            if ids and col in cols[t]:
                c.execute(f"DELETE FROM {t} WHERE {col} IN ({','.join('?' * len(ids))})", ids)
        for t in tables:
            if t in ("patients", "stores", "pharmacies", "clock"):
                continue
            if "patient_id" in cols[t]:
                c.execute(f"DELETE FROM {t} WHERE patient_id = ?", (patient_id,))
            gone(t, "call_id", calls)
            gone(t, "medicine_id", meds)
            gone(t, "prescription_id", rx)
        for t, ids in (("calls", calls), ("medicines", meds), ("prescriptions", rx)):
            gone(t, "id", ids)
        c.execute("DELETE FROM patients WHERE id = ?", (patient_id,))
        for _ in range(6):      # rows that pointed at what was just erased (messages on her alerts, notes on her tickets…)
            orphans = c.execute("PRAGMA foreign_key_check").fetchall()
            if not orphans:
                break
            for t, rowid, *_ in orphans:
                c.execute(f"DELETE FROM {t} WHERE rowid = ?", (rowid,))
        c.commit()
        c.execute("PRAGMA foreign_keys = ON")
    from . import vaido_auth
    tenant = TENANT.get() or ""
    with vaido_auth.conn() as a:
        ids = [r[0] for r in a.execute("SELECT id FROM care_access WHERE tenant = ? AND patient_id = ?", (tenant, patient_id)).fetchall()]
        for i in ids:
            a.execute("DELETE FROM care_sessions WHERE access_id = ?", (i,))
        a.execute("DELETE FROM care_access WHERE tenant = ? AND patient_id = ?", (tenant, patient_id))
    vaido_auth.audit(None, "patient_erased", f"{tenant}:{patient_id}")
    return {"ok": True}


@router.get("/api/patients/known")
def known_patient(store_id: int, phone: str):
    """Is this mobile number already a patient at this store? The Counter flags a returning patient and her consent
    instead of treating her as new (enrolling again updates the same record)."""
    m = norm_phone(phone)
    p = db.one("SELECT id, name, language, enrolled_at FROM patients WHERE store_id = ? AND phone_hash = ?",
               (store_id, privacy.phone_hash(m))) if m else None
    if not p:
        return {"found": False}
    last = db.one("SELECT * FROM consents WHERE patient_id = ? ORDER BY id DESC LIMIT 1", (p["id"],))
    return {"found": True, "name": p["name"], "language": p["language"], "enrolled_at": p["enrolled_at"],
            "consent": None if not last else {
                "given": not last["withdrawn_at"], "since": last["created_at"], "withdrawn_at": last["withdrawn_at"],
                "on_call": last["recorded_by"] == CONFIRMED_BY, "purposes": loads(last["purposes"], {})}}


def active_consent(patient_id: int) -> dict | None:
    c = db.one("SELECT * FROM consents WHERE patient_id = ? ORDER BY id DESC LIMIT 1", (patient_id,))
    if not c or c["withdrawn_at"]:
        return None
    c["purposes"] = loads(c["purposes"], {})
    return c


@router.get("/api/patients")
def list_patients(store_id: int):
    rows = db.all("""
        SELECT p.*, (SELECT COUNT(*) FROM family_contacts f WHERE f.patient_id = p.id) AS family_count,
               (SELECT MAX(at) FROM doctor_notes n WHERE n.patient_id = p.id) AS doctor_note_at,
               (SELECT n.ask_visit FROM doctor_notes n WHERE n.patient_id = p.id ORDER BY n.at DESC LIMIT 1) AS doctor_ask_visit,
               (SELECT COUNT(*) FROM medicines m JOIN prescriptions r ON r.id = m.prescription_id
                 WHERE r.patient_id = p.id AND r.id = (SELECT MAX(id) FROM prescriptions WHERE patient_id = p.id
                                                       AND confirmed_by_pharmacist = 1)) AS medicine_count
        FROM patients p WHERE p.store_id = ? AND p.enrolled_at IS NOT NULL
        ORDER BY p.enrolled_at DESC, p.id DESC LIMIT 200""", (store_id,))
    for r in rows:
        c = active_consent(r["id"])
        r["consent"] = c["purposes"] if c else None
        r["agreed_on_call"] = bool(c) and c["recorded_by"] == CONFIRMED_BY
    return {"patients": rows}


# ------------------------------------------------------------------ prescriptions

def photo_dir() -> Path:
    d = db.path.parent / "rx_photos"
    d.mkdir(parents=True, exist_ok=True)
    return d


@router.post("/api/prescriptions")
async def create_prescription(patient_id: int = Form(...), doctor_name: str = Form(""),
                              photo: UploadFile | None = File(None)):
    if not db.one("SELECT id FROM patients WHERE id = ?", (patient_id,)):
        return err("patient_not_found", 404)
    photo_path = None
    if photo is not None and photo.filename:
        if not (photo.content_type or "").startswith("image/"):
            return err("photo_not_image")
        data = await photo.read()
        if len(data) > MAX_PHOTO_BYTES:
            return err("photo_too_large")
        ext = {"image/png": ".png", "image/webp": ".webp"}.get(photo.content_type, ".jpg")
        name = f"{uuid.uuid4().hex}{ext}"
        (photo_dir() / name).write_bytes(data)
        photo_path = name
    with db.conn() as c:
        rid = c.execute("INSERT INTO prescriptions(patient_id, doctor_name, photo_path) VALUES (?, ?, ?)",
                        (patient_id, doctor_name.strip()[:80], photo_path)).lastrowid
    return {"id": rid, "photo": bool(photo_path)}


@router.get("/api/prescriptions/{rx_id}/photo")
def prescription_photo(rx_id: int):
    r = db.one("SELECT photo_path FROM prescriptions WHERE id = ?", (rx_id,))
    if not r or not r["photo_path"]:
        return err("no_photo", 404)
    return FileResponse(photo_dir() / Path(r["photo_path"]).name)


class ConfirmIn(BaseModel):
    confirmed_by: str = Field(min_length=1, max_length=60)
    medicines: list[MedRow] = Field(min_length=1, max_length=15)


def default_pack(m: MedRow) -> int:
    per_day = m.morning + m.afternoon + m.night
    return per_day * (m.duration_days or 30)


@router.post("/api/prescriptions/{rx_id}/confirm")
def confirm_prescription(rx_id: int, body: ConfirmIn):
    """The pharmacist confirms every row. Unconfirmed or incomplete rows are rejected, nothing is guessed."""
    rx = db.one("SELECT * FROM prescriptions WHERE id = ?", (rx_id,))
    if not rx:
        return err("prescription_not_found", 404)
    unconfirmed = [i for i, m in enumerate(body.medicines) if not m.confirmed]
    if unconfirmed:
        return err("row_not_confirmed", rows=unconfirmed)
    problems = {i: p for i, m in enumerate(body.medicines) if (p := row_problems(m))}
    if problems:
        return err("row_incomplete", rows=problems)
    with db.conn() as c:
        c.execute("DELETE FROM medicines WHERE prescription_id = ?", (rx_id,))
        for m in body.medicines:
            c.execute("INSERT INTO medicines(prescription_id, name, strength, morning, afternoon, night, food_timing, "
                      "duration_days, is_antibiotic, is_chronic, pack_size, unit_price, batch, expiry, manufacturer) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (rx_id, m.name.strip(), m.strength.strip(), m.morning, m.afternoon, m.night, m.food_timing,
                       m.duration_days, int(m.is_antibiotic), int(m.is_chronic), m.pack_size or default_pack(m),
                       m.unit_price, m.batch.strip() or None, m.expiry.strip() or None,
                       m.manufacturer.strip() or None))
        c.execute("UPDATE prescriptions SET confirmed_by_pharmacist = 1, confirmed_at = ? WHERE id = ?",
                  (iso(clock_now()), rx_id))
    return {"ok": True, "id": rx_id, "medicines": len(body.medicines), "confirmed_by": body.confirmed_by}


# ------------------------------------------------------------------ consent

class Purposes(BaseModel):
    reminders: bool = False
    refill_calls: bool = False
    family_alerts: bool = False


class ConsentIn(BaseModel):
    patient_id: int
    purposes: Purposes
    method: Literal["verbal_at_counter", "keypress"] = "verbal_at_counter"
    recorded_by: str = Field(min_length=1, max_length=60)
    language: Literal["te", "kn", "hi", "en"]
    via: Literal["tap", "voice"] = "tap"
    heard: str = Field("", max_length=300)   # the patient's own words, when Vaido heard the answer


@router.post("/api/consents")
def record_consent(body: ConsentIn):
    """Who agreed, when, to which purposes, in which language. Family alerts need a family contact."""
    if not db.one("SELECT id FROM patients WHERE id = ?", (body.patient_id,)):
        return err("patient_not_found", 404)
    purposes = body.purposes.model_dump()
    has_family = db.one("SELECT 1 AS x FROM family_contacts WHERE patient_id = ?", (body.patient_id,))
    note = None
    if purposes["family_alerts"] and not has_family:
        purposes["family_alerts"] = False
        note = "family_alerts_ignored_no_contact"
    now = iso(clock_now())
    with db.conn() as c:
        evidence = json.dumps({"via": body.via, "heard": body.heard.strip()}, ensure_ascii=False)
        cid = c.execute("INSERT INTO consents(patient_id, purposes, method, language, recorded_by, created_at, evidence) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (body.patient_id, json.dumps(purposes), body.method, body.language, body.recorded_by, now,
                         evidence)).lastrowid
    return {"id": cid, "purposes": purposes, "created_at": now, "note": note, "via": body.via}


# ------------------------------------------------------------------ enrol: courses + call schedule

class EnrolIn(BaseModel):
    patient_id: int
    prescription_id: int
    enrol_seconds: float | None = Field(None, ge=0, le=3600)


def at(day: date, hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    return datetime.combine(day, datetime.min.time()).replace(hour=int(h), minute=int(m))


def dose_check_time(meds: list[dict]) -> str:
    for part in ("night", "afternoon", "morning"):
        if any(m[part] for m in meds):
            return DOSE_CHECK_TIME[part]
    return DOSE_CHECK_TIME["night"]


def days_per_pack(m: dict) -> int | None:
    """How many days the pack the pharmacist entered lasts at the prescribed doses (arithmetic, not advice)."""
    per_day = m["morning"] + m["afternoon"] + m["night"]
    if not (m["is_chronic"] and m["pack_size"] and per_day):
        return None
    return max(1, m["pack_size"] // per_day)


def refill_call_time(run_out: date, now: datetime) -> datetime | None:
    """3 days before the supply runs out, at 11 AM. A short supply still gets one call, soon."""
    t = at(run_out - timedelta(days=REFILL_LEAD_DAYS), REFILL_CALL_TIME)
    if t > now:
        return t
    return now + timedelta(minutes=5) if run_out >= now.date() else None


def plan_refill(c, patient_id: int, med: dict, supply_until: date, now: datetime, call: bool) -> str | None:
    """Store the run-out date and (with refill-call consent) schedule the refill call. -> call time or None."""
    c.execute("UPDATE medicines SET supply_until = ? WHERE id = ?", (supply_until.isoformat(), med["id"]))
    c.execute("DELETE FROM calls WHERE medicine_id = ? AND type = 'refill_due' AND status = 'scheduled'", (med["id"],))
    t = refill_call_time(supply_until, now) if call else None
    if t:
        c.execute("INSERT INTO calls(patient_id, medicine_id, type, scheduled_at) VALUES (?, ?, 'refill_due', ?)",
                  (patient_id, med["id"], iso(t)))
    return iso(t) if t else None


def plan_dose_checks(meds: list[dict], start: date, now: datetime) -> list[datetime]:
    """Daily during antibiotic courses; for long-term medicines the day after enrolment (did the first day go
    well?), then weekly. One call covers all medicines."""
    hhmm = dose_check_time(meds)
    days: set[date] = set()
    for m in meds:
        if m["is_antibiotic"] and m["duration_days"]:
            days.update(start + timedelta(days=i) for i in range(m["duration_days"]))
        if m["is_chronic"]:
            days.add(start + timedelta(days=1))
            days.update(start + timedelta(days=7 * w) for w in range(1, CHRONIC_CHECK_WEEKS + 1))
    return sorted(t for t in (at(d, hhmm) for d in days) if t > now)


def last_days_antibiotic(meds: list[dict], start: date, day: date) -> dict | None:
    """The antibiotic whose course ends today or tomorrow: that day's call is the special last-days call."""
    ending = [m for m in meds if m["is_antibiotic"] and m["duration_days"]
              and 0 <= (start + timedelta(days=m["duration_days"] - 1) - day).days <= 1]
    return min(ending, key=lambda m: m["duration_days"]) if ending else None


@router.post("/api/enrol")
def enrol(body: EnrolIn):
    patient = db.one("SELECT * FROM patients WHERE id = ?", (body.patient_id,))
    if not patient:
        return err("patient_not_found", 404)
    rx = db.one("SELECT * FROM prescriptions WHERE id = ? AND patient_id = ?", (body.prescription_id, body.patient_id))
    if not rx:
        return err("prescription_not_found", 404)
    if not rx["confirmed_by_pharmacist"]:
        return err("prescription_not_confirmed", 409)
    consent = active_consent(body.patient_id)
    if not consent:
        return err("consent_required", 409)
    meds = db.all("SELECT * FROM medicines WHERE prescription_id = ? ORDER BY id", (rx["id"],))
    now = clock_now()
    today = now.date()
    purposes = consent["purposes"]
    may_call = any(purposes.get(p) for p in CALL_PURPOSES)
    calls: list[tuple] = []   # (type, time, medicine_id)
    if may_call:
        calls.append(("welcome", now + timedelta(seconds=WELCOME_DELAY_S), None))
    if purposes.get("reminders"):
        for t in plan_dose_checks(meds, today, now):
            last = last_days_antibiotic(meds, today, t.date())
            calls.append(("antibiotic_last_days", t, last["id"]) if last else ("dose_check", t, None))
    with db.conn() as c:
        # re-enrolment replaces the future plan; history (answered calls) stays
        c.execute("DELETE FROM calls WHERE patient_id = ? AND status = 'scheduled'", (body.patient_id,))
        for m in meds:
            c.execute("UPDATE medicines SET start_date = ? WHERE id = ?", (today.isoformat(), m["id"]))
            c.execute("DELETE FROM courses WHERE medicine_id = ? AND status = 'active'", (m["id"],))
            if m["duration_days"]:
                c.execute("INSERT INTO courses(medicine_id, start_date, end_date) VALUES (?, ?, ?)",
                          (m["id"], today.isoformat(), (today + timedelta(days=m["duration_days"] - 1)).isoformat()))
        c.executemany("INSERT INTO calls(patient_id, type, scheduled_at, medicine_id) VALUES (?, ?, ?, ?)",
                      [(body.patient_id, kind, iso(t), mid) for kind, t, mid in calls])
        refills = []
        for m in meds:
            days = days_per_pack(m)
            if days:
                when = plan_refill(c, body.patient_id, m, today + timedelta(days=days), now,
                                   call=bool(purposes.get("refill_calls")))
                refills.append({"medicine": spoken_name(m), "run_out": (today + timedelta(days=days)).isoformat(),
                                "call_at": when})
        c.execute("UPDATE patients SET enrolled_at = ?, enrol_seconds = ? WHERE id = ?",
                  (iso(now), body.enrol_seconds, body.patient_id))
    dose_checks = [t for k, t, _ in calls if k in ("dose_check", "antibiotic_last_days")]
    return {
        "ok": True, "patient_id": body.patient_id, "enrolled_at": iso(now), "enrol_seconds": body.enrol_seconds,
        "calls_scheduled": len(calls) + sum(1 for r in refills if r["call_at"]), "welcome_at": iso(calls[0][1]) if may_call else None,
        "dose_checks": len(dose_checks), "first_dose_check": iso(dose_checks[0]) if dose_checks else None,
        "courses": sum(1 for m in meds if m["duration_days"]),
        "refills": refills,
        "first_refill_call": min((r["call_at"] for r in refills if r["call_at"]), default=None),
        "no_calls_reason": None if may_call else "no_call_consent",
    }
