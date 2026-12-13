"""Vaido data model (SQLite). Lives in the same database file as the Round 2 dose log.

Tables follow the finale spec. Migration is additive: CREATE TABLE IF NOT EXISTS, plus
`ensure_columns` for columns added later, so existing data is never dropped.
The Round 2 `alerts` table (single-patient family alerts) is renamed to `dose_alerts`
by store.Store before this schema runs, because Vaido needs `alerts` for the pharmacist inbox.
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS pharmacies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    owner_name TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS stores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pharmacy_id INTEGER NOT NULL REFERENCES pharmacies(id),
    name TEXT NOT NULL,
    town TEXT NOT NULL DEFAULT '',
    pharmacist_name TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL REFERENCES stores(id),
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'te',
    age_band TEXT NOT NULL DEFAULT '',
    has_smartphone INTEGER NOT NULL DEFAULT 0,
    enrolled_at TEXT,
    enrol_seconds REAL,
    is_demo INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS consents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    purposes TEXT NOT NULL DEFAULT '{}',
    method TEXT NOT NULL CHECK (method IN ('verbal_at_counter', 'keypress')),
    language TEXT NOT NULL DEFAULT 'te',
    recorded_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    withdrawn_at TEXT
);
CREATE TABLE IF NOT EXISTS prescriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    doctor_name TEXT NOT NULL DEFAULT '',
    photo_path TEXT,
    confirmed_by_pharmacist INTEGER NOT NULL DEFAULT 0,
    confirmed_at TEXT
);
CREATE TABLE IF NOT EXISTS medicines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prescription_id INTEGER NOT NULL REFERENCES prescriptions(id),
    name TEXT NOT NULL,
    strength TEXT NOT NULL DEFAULT '',
    morning INTEGER NOT NULL DEFAULT 0,
    afternoon INTEGER NOT NULL DEFAULT 0,
    night INTEGER NOT NULL DEFAULT 0,
    food_timing TEXT NOT NULL DEFAULT 'after' CHECK (food_timing IN ('before', 'after', 'any')),
    duration_days INTEGER,
    is_antibiotic INTEGER NOT NULL DEFAULT 0,
    is_chronic INTEGER NOT NULL DEFAULT 0,
    pack_size INTEGER,
    unit_price REAL,
    start_date TEXT
);
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id),
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'incomplete'))
);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    medicine_id INTEGER REFERENCES medicines(id),
    type TEXT NOT NULL CHECK (type IN ('welcome', 'dose_check', 'refill_due', 'antibiotic_last_days',
                                       'refill_ready', 'course_end', 'family_alert', 'callback',
                                       'pharmacist_message')),
    scheduled_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'scheduled'
        CHECK (status IN ('scheduled', 'ringing', 'answered', 'no_answer', 'completed', 'skipped')),
    keypress TEXT,
    duration_s REAL,
    transcript TEXT,
    category TEXT,
    family_contact_id INTEGER REFERENCES family_contacts(id),
    provider TEXT
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL REFERENCES stores(id),
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    type TEXT NOT NULL CHECK (type IN ('problem_reported', 'missed_doses', 'no_answer_twice', 'refill_requested',
                                       'question_for_pharmacist', 'call_pharmacist')),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'called', 'resolved')),
    transcript TEXT,
    call_id INTEGER REFERENCES calls(id),
    created_at TEXT NOT NULL,
    called_at TEXT,
    resolved_at TEXT,
    resolved_by TEXT
);
CREATE TABLE IF NOT EXISTS refill_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id INTEGER NOT NULL REFERENCES stores(id),
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    medicine_id INTEGER NOT NULL REFERENCES medicines(id),
    status TEXT NOT NULL DEFAULT 'requested' CHECK (status IN ('requested', 'ready', 'collected', 'lost')),
    delivery_requested INTEGER NOT NULL DEFAULT 0,
    value_rs REAL NOT NULL DEFAULT 0,
    run_out_date TEXT,
    created_at TEXT NOT NULL,
    ready_at TEXT,
    collected_at TEXT
);
-- Phase 10: the pharmacist's own words, translated into the patient's language and delivered by a call.
-- The pharmacist saw the back-translation before sending; Vaido adds nothing of its own.
CREATE TABLE IF NOT EXISTS pharmacist_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id INTEGER REFERENCES alerts(id),
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    call_id INTEGER REFERENCES calls(id),
    text TEXT NOT NULL,
    language TEXT NOT NULL,
    translated TEXT NOT NULL,
    back_translation TEXT NOT NULL DEFAULT '',
    sent_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    heard_at TEXT
);
CREATE TABLE IF NOT EXISTS family_contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    name TEXT NOT NULL,
    relation TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en'
);
-- Phase 11: a family member's short greeting, played on dose-check calls only after the pharmacist approves it
CREATE TABLE IF NOT EXISTS family_voice_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    family_contact_id INTEGER REFERENCES family_contacts(id),
    text TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en',
    audio_path TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'replaced', 'deleted')),
    flags TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    reviewed_by TEXT,
    reviewed_at TEXT,
    played_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS family_notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    family_contact_id INTEGER,
    reason TEXT NOT NULL,
    dedupe_key TEXT NOT NULL,
    call_id INTEGER,  -- no FK: a scheduled family call can be cancelled (press 9, consent withdrawn)
    created_at TEXT NOT NULL,
    UNIQUE (patient_id, dedupe_key)
);
CREATE TABLE IF NOT EXISTS billing_rows (
    hash TEXT PRIMARY KEY,
    store_id INTEGER,
    order_id INTEGER,
    bill_date TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL CHECK (channel IN ('pharmacist_chat', 'pharmacist_call', 'patient_helpline')),
    store_id INTEGER REFERENCES stores(id),
    patient_id INTEGER REFERENCES patients(id),
    asked_by TEXT NOT NULL DEFAULT '',
    question TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'resolved')),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS support_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    store_id INTEGER REFERENCES stores(id),
    patient_id INTEGER REFERENCES patients(id),
    text TEXT NOT NULL,
    article TEXT,
    answered INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'keywords',
    ticket_id INTEGER REFERENCES tickets(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS doctor_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    doctor TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checkins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    call_id INTEGER,
    feeling TEXT NOT NULL CHECK (feeling IN ('better', 'same', 'worse')),
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS number_reveals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id INTEGER,
    patient_id INTEGER,
    revealed_by TEXT NOT NULL DEFAULT '',
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS clock (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    offset_minutes INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_patients_store ON patients(store_id);
CREATE INDEX IF NOT EXISTS ix_calls_patient ON calls(patient_id, scheduled_at);
CREATE INDEX IF NOT EXISTS ix_calls_due ON calls(status, scheduled_at);
CREATE INDEX IF NOT EXISTS ix_alerts_store ON alerts(store_id, status);
CREATE INDEX IF NOT EXISTS ix_refills_store ON refill_orders(store_id, status);
"""

# The SAMPLE pharmacy (made up). A new install starts blank: the pharmacy types its own name and stores.
# The sample chain is loaded only on request (Demo mode's Start button), or for the tests (VAIDO_SAMPLE_STORES=1).
SEED_PHARMACY = {"name": "Sri Venkateswara Medicals", "owner_name": "K. Srinivasa Rao"}
SEED_STORES = [
    {"name": "Sri Venkateswara Medicals, Nellore", "town": "Nellore", "pharmacist_name": "Ravi Kumar",
     "phone": "+91 90000 11001"},
    {"name": "Sri Venkateswara Medicals, Kavali", "town": "Kavali", "pharmacist_name": "Padmavathi",
     "phone": "+91 90000 11002"},
    {"name": "Sri Venkateswara Medicals, Gudur", "town": "Gudur", "pharmacist_name": "Suresh Babu",
     "phone": "+91 90000 11003"},
]


class VaidoDB:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.migrate_calls_status()
        with self.conn() as c:
            c.executescript(SCHEMA)
        # Phase 3: the date the patient's current supply of a long-term medicine runs out
        self.ensure_columns("medicines", {"supply_until": "TEXT"})
        # Phase 4: antibiotic course guard
        self.ensure_columns("courses", {"missed_days": "INTEGER NOT NULL DEFAULT 0", "missed_alert_id": "INTEGER",
                                        "evaluated_at": "TEXT"})
        # Phase 6: what the strip's QR label said; billing-import rows already applied
        self.ensure_columns("medicines", {"batch": "TEXT", "expiry": "TEXT", "manufacturer": "TEXT"})
        self.ensure_columns("refill_orders", {"source": "TEXT NOT NULL DEFAULT 'call'"})
        # Phase 8: demo data. Simulated patients remember how far their history has been written.
        self.ensure_columns("patients", {"sim_until": "TEXT"})
        # Phase 9: how consent was given ('voice' or 'tap') and the patient's own words when Vaido heard them
        self.ensure_columns("consents", {"evidence": "TEXT"})
        # Phase 10: does this store deliver? The calls offer delivery only when it does.
        self.ensure_columns("stores", {"delivers": "INTEGER NOT NULL DEFAULT 1"})
        # Real calls: 'twilio' when this call rang the patient's own phone (an allowlisted number)
        self.ensure_columns("calls", {"provider": "TEXT"})
        # Privacy: numbers are stored masked; the full number only encrypted, plus a keyed hash for lookups
        self.ensure_columns("patients", {"phone_enc": "TEXT", "phone_hash": "TEXT"})
        self.ensure_columns("prescriptions", {"diet_eat": "TEXT", "diet_avoid": "TEXT", "diet_note": "TEXT"})
        self.ensure_columns("stores", {"address": "TEXT NOT NULL DEFAULT ''"})
        self.ensure_columns("doctor_notes", {"ask_visit": "INTEGER NOT NULL DEFAULT 0"})
        self.ensure_columns("family_contacts", {"phone_enc": "TEXT", "phone_hash": "TEXT"})
        with self.conn() as c:
            c.execute("CREATE INDEX IF NOT EXISTS ix_patients_phone_hash ON patients(phone_hash)")
        self.protect_phones()
        self.seed_base()

    def protect_phones(self) -> int:
        from .privacy import protect_rows
        with self.conn() as c:
            return protect_rows(c)

    @contextmanager
    def conn(self):
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        c.execute("PRAGMA secure_delete = ON")   # overwritten or deleted rows leave no readable copy in the file
        try:
            yield c
            c.commit()
        finally:
            c.close()

    def migrate_calls_status(self) -> None:
        """Phase 2 added the 'skipped' call status (calls the demo clock jumped past); Phase 10 added the 'callback'
        and 'pharmacist_message' call types. SQLite cannot change a CHECK constraint in place, so an older calls
        table is rebuilt with every row copied across."""
        c = sqlite3.connect(self.path)
        try:
            row = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='calls'").fetchone()
            if not row or ("'skipped'" in row[0] and "'pharmacist_message'" in row[0]):
                return
            c.execute("PRAGMA foreign_keys = OFF")
            c.execute("PRAGMA legacy_alter_table = ON")  # keep alerts.call_id pointing at 'calls'
            c.execute("ALTER TABLE calls RENAME TO calls_old")
            create = SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS calls ("):]
            c.executescript(create[:create.index(");") + 2])
            now_has = {r[1] for r in c.execute("PRAGMA table_info(calls)")}
            cols = ", ".join(r[1] for r in c.execute("PRAGMA table_info(calls_old)") if r[1] in now_has)
            c.execute(f"INSERT INTO calls ({cols}) SELECT {cols} FROM calls_old")
            c.execute("DROP TABLE calls_old")
            c.commit()
        finally:
            c.close()

    def ensure_columns(self, table: str, columns: dict[str, str]) -> None:
        """Add columns that a later version introduced. Never drops anything."""
        with self.conn() as c:
            have = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
            for name, ddl in columns.items():
                if name not in have:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")

    def seed_base(self) -> None:
        with self.conn() as c:
            if c.execute("SELECT COUNT(*) FROM pharmacies").fetchone()[0]:
                return
            c.execute("INSERT INTO pharmacies(name, owner_name) VALUES ('', '')")
        if os.environ.get("VAIDO_SAMPLE_STORES") == "1":
            self.load_sample_pharmacy()

    def load_sample_pharmacy(self) -> None:
        """Replace the stores with the sample chain (ids 1-3, which the demo story uses). Call on an empty patient list."""
        with self.conn() as c:
            pid = c.execute("SELECT id FROM pharmacies ORDER BY id LIMIT 1").fetchone()[0]
            c.execute("UPDATE pharmacies SET name = ?, owner_name = ? WHERE id = ?",
                      (SEED_PHARMACY["name"], SEED_PHARMACY["owner_name"], pid))
            c.execute("DELETE FROM stores")
            c.execute("DELETE FROM sqlite_sequence WHERE name = 'stores'")
            c.executemany("INSERT INTO stores(id, pharmacy_id, name, town, pharmacist_name, phone) "
                          "VALUES (:id, :pid, :name, :town, :pharmacist_name, :phone)",
                          [{"id": i, "pid": pid, **s} for i, s in enumerate(SEED_STORES, 1)])

    # ---- small query helpers
    def all(self, sql: str, args: tuple | dict = ()) -> list[dict]:
        with self.conn() as c:
            return [dict(r) for r in c.execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple | dict = ()) -> dict | None:
        with self.conn() as c:
            r = c.execute(sql, args).fetchone()
        return dict(r) if r else None

    def pharmacy(self) -> dict:
        p = self.one("SELECT * FROM pharmacies ORDER BY id LIMIT 1")
        p["stores"] = self.all("SELECT * FROM stores WHERE pharmacy_id = ? ORDER BY id", (p["id"],))
        return p


def loads(value: str | None, default=None):
    try:
        return json.loads(value) if value else default
    except ValueError:
        return default
