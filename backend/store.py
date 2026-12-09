"""SQLite storage for the Round 2 single-patient app: dose log, family alerts, settings. Created automatically on startup.

On first run it seeds 6 days of sample history (mostly taken, two misses) so the
week view and family alerts have something to show in a demo.
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import schedule

IST = ZoneInfo("Asia/Kolkata")
DEFAULT_DB = Path(__file__).resolve().parent.parent / "data_store" / "dawa.db"
STALE_DEMO_DAYS = 2  # reseed sample history if the demo was set up long ago

SCHEMA = """
CREATE TABLE IF NOT EXISTS dose_log (
    day TEXT NOT NULL,
    slot TEXT NOT NULL,
    medicine_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('taken', 'missed')),
    logged_at TEXT NOT NULL,
    PRIMARY KEY (day, slot, medicine_id)
);
CREATE TABLE IF NOT EXISTS dose_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    day TEXT NOT NULL,
    slot TEXT NOT NULL DEFAULT '',
    medicine_id TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL,
    params TEXT NOT NULL DEFAULT '{}',
    UNIQUE (kind, day, slot, medicine_id)
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""

# (days before first run, slot, medicine) -> missed. Everything else in the past week was taken.
SEED_MISSES = {(-3, "14:00", "amoxicillin"), (-1, "20:00", "amlodipine")}


def migrate_round2_alerts(c: sqlite3.Connection) -> None:
    """Round 2 kept single-patient family alerts in `alerts`. Vaido needs that name for the pharmacist
    inbox, so the old table (recognised by its `kind` column) is renamed to `dose_alerts`, rows kept."""
    cols = {r[1] for r in c.execute("PRAGMA table_info(alerts)")}
    has_new = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dose_alerts'").fetchone()
    if "kind" in cols and not has_new:
        c.execute("ALTER TABLE alerts RENAME TO dose_alerts")


def today() -> date:
    return datetime.now(IST).date()


def now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: str | os.PathLike | None = None):
        self.path = Path(path or os.environ.get("DB_PATH") or DEFAULT_DB)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as c:
            migrate_round2_alerts(c)
            c.executescript(SCHEMA)
        first = self.get_setting("first_run")
        if first is None or (today() - date.fromisoformat(first)).days > STALE_DEMO_DAYS:
            self.reset()
        saved = self.get_setting("prescription")
        schedule.set_medicines(json.loads(saved) if saved else None)

    @contextmanager
    def conn(self):
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        try:
            yield c
            c.commit()
        finally:
            c.close()

    # ---- settings
    def get_setting(self, key: str) -> str | None:
        with self.conn() as c:
            row = c.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_setting(self, key: str, value: str) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO settings(key, value) VALUES(?, ?) "
                      "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))

    @property
    def first_run(self) -> date:
        return date.fromisoformat(self.get_setting("first_run") or today().isoformat())

    def reset(self, start: date | None = None) -> None:
        """Wipe everything and reseed the sample week relative to `start` (default today)."""
        start = start or today()
        schedule.set_medicines(None)  # back to the sample prescription
        with self.conn() as c:
            c.execute("DELETE FROM dose_log")
            c.execute("DELETE FROM dose_alerts")
            c.execute("DELETE FROM settings")
        self.set_setting("first_run", start.isoformat())
        rows = []
        for offset in range(-6, 0):
            day = start + timedelta(days=offset)
            for slot, mid in schedule.expected_doses(day, start):
                status = "missed" if (offset, slot, mid) in SEED_MISSES else "taken"
                rows.append((day.isoformat(), slot, mid, status, f"{day.isoformat()}T{slot}:00+05:30"))
        with self.conn() as c:
            c.executemany("INSERT INTO dose_log VALUES (?, ?, ?, ?, ?)", rows)

    # ---- prescription (pharmacist-confirmed)
    def save_medicines(self, meds: list[dict]) -> None:
        self.set_setting("prescription", json.dumps(meds, ensure_ascii=False))
        schedule.set_medicines(meds)

    # ---- dose log
    def log_doses(self, day: date, slot: str, medicine_ids: list[str], status: str) -> list[dict]:
        """Upsert dose status; returns any new family alerts."""
        with self.conn() as c:
            for mid in medicine_ids:
                c.execute("INSERT INTO dose_log VALUES (?, ?, ?, ?, ?) "
                          "ON CONFLICT(day, slot, medicine_id) DO UPDATE SET status = excluded.status, "
                          "logged_at = excluded.logged_at",
                          (day.isoformat(), slot, mid, status, now_iso()))
        return self.check_alerts(day, slot, medicine_ids) if status == "missed" else []

    def log_between(self, start: date, end: date) -> list[dict]:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM dose_log WHERE day BETWEEN ? AND ? ORDER BY day, slot",
                             (start.isoformat(), end.isoformat())).fetchall()
        return [dict(r) for r in rows]

    def status_of(self, day: date, slot: str, mid: str) -> str | None:
        with self.conn() as c:
            row = c.execute("SELECT status FROM dose_log WHERE day=? AND slot=? AND medicine_id=?",
                            (day.isoformat(), slot, mid)).fetchone()
        return row["status"] if row else None

    # ---- alerts
    def _add_alert(self, day: date, kind: str, slot: str = "", mid: str = "", **params) -> dict | None:
        with self.conn() as c:
            cur = c.execute("INSERT OR IGNORE INTO dose_alerts(created_at, day, slot, medicine_id, kind, params) "
                            "VALUES (?, ?, ?, ?, ?, ?)",
                            (now_iso(), day.isoformat(), slot, mid, kind, json.dumps(params)))
            if cur.rowcount == 0:
                return None
        return {"kind": kind, "day": day.isoformat(), "slot": slot, "medicine_id": mid, **params}

    def check_alerts(self, day: date, slot: str, medicine_ids: list[str]) -> list[dict]:
        """Rules: same scheduled dose missed twice in a row, or 3+ doses missed in 2 days."""
        new = []
        prev = day - timedelta(days=1)
        for mid in medicine_ids:
            if self.status_of(prev, slot, mid) == "missed":
                a = self._add_alert(day, "repeat_miss", slot, mid)
                if a:
                    new.append(a)
        missed = [r for r in self.log_between(prev, day) if r["status"] == "missed"]
        if len(missed) >= 3:
            a = self._add_alert(day, "many_missed", count=len(missed))
            if a:
                new.append(a)
            else:  # keep the count current
                with self.conn() as c:
                    c.execute("UPDATE dose_alerts SET params=? WHERE kind='many_missed' AND day=?",
                              (json.dumps({"count": len(missed)}), day.isoformat()))
        return new

    def alerts(self, limit: int = 20) -> list[dict]:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM dose_alerts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d.update(json.loads(d.pop("params") or "{}"))
            out.append(d)
        return out

    # ---- summaries
    def week(self, end: date | None = None) -> list[dict]:
        """Last 7 days: expected / taken / missed per day."""
        end = end or today()
        start = end - timedelta(days=6)
        logs = self.log_between(start, end)
        days = []
        for i in range(7):
            day = start + timedelta(days=i)
            expected = schedule.expected_doses(day, self.first_run)
            entries = [r for r in logs if r["day"] == day.isoformat()]
            taken = sum(r["status"] == "taken" for r in entries)
            missed = sum(r["status"] == "missed" for r in entries)
            if missed:
                status = "missed"
            elif expected and taken >= len(expected):
                status = "all"
            elif day == end:
                status = "today"
            else:
                status = "none"
            days.append({"day": day.isoformat(), "weekday": day.weekday(), "expected": len(expected),
                         "taken": taken, "missed": missed, "status": status, "is_today": day == end})
        return days

    def day_doses(self, day: date | None = None) -> list[dict]:
        """Every scheduled dose for a day with its status (for the family panel)."""
        day = day or today()
        return [{"slot": s, "medicine_id": m, "status": self.status_of(day, s, m) or "pending"}
                for s, m in sorted(schedule.expected_doses(day, self.first_run))]
