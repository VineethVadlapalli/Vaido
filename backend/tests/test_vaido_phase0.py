"""Phase 0: rename to Vaido, seeded pharmacy with 3 stores, medical-advice line, safe migration."""
import os
import sqlite3

os.environ["SARVAM_API_KEY"] = ""
os.environ.setdefault("DB_PATH", "/tmp/vaido_phase0_test.db")

from fastapi.testclient import TestClient  # noqa: E402

from backend import i18n  # noqa: E402
from backend.main import app  # noqa: E402
from backend.store import Store  # noqa: E402
from backend.vaido_db import VaidoDB  # noqa: E402

client = TestClient(app)
LINE = "Vaido does not give medical advice. It repeats what your doctor and pharmacist decided."


def test_health_names_vaido_and_runs_without_key():
    h = client.get("/api/health").json()
    assert h["ok"] and h["app"] == "vaido" and h["sarvam_status"] == "key_not_set"


def test_pharmacy_seeded_with_three_stores():
    p = client.get("/api/pharmacy").json()
    assert p["name"] == "Sri Venkateswara Medicals"
    assert [s["town"] for s in p["stores"]] == ["Nellore", "Kavali", "Gudur"]
    assert all(s["pharmacist_name"] and "patients" in s for s in p["stores"])


def test_medical_advice_line_on_every_page_and_in_four_languages():
    html = client.get("/").text
    assert LINE in html and "Dawa Saathi" not in html
    assert client.get("/api/config").json()["medical_advice_line"] == LINE
    for lang in ("en", "te", "hi", "kn"):
        assert i18n.strings(lang)["ui"]["no_advice"]
    assert i18n.strings("en")["ui"]["no_advice"] == LINE


def test_round2_alerts_table_is_renamed_not_dropped(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as c:  # the Round 2 schema, with one family alert in it
        c.execute("CREATE TABLE alerts (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, day TEXT NOT NULL,"
                  " slot TEXT NOT NULL DEFAULT '', medicine_id TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL,"
                  " params TEXT NOT NULL DEFAULT '{}', UNIQUE (kind, day, slot, medicine_id))")
        c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT)")
        c.execute("INSERT INTO settings VALUES ('first_run', date('now'))")
        c.execute("INSERT INTO alerts(created_at, day, kind) VALUES ('2026-11-30T20:00', '2026-11-30', 'many_missed')")
    store = Store(path)
    store.first_run  # noqa: B018 (opened fine)
    VaidoDB(path)
    with sqlite3.connect(path) as c:
        assert c.execute("SELECT kind FROM dose_alerts").fetchall() == [("many_missed",)]
        cols = {r[1] for r in c.execute("PRAGMA table_info(alerts)")}
    assert {"store_id", "patient_id", "type", "status"} <= cols  # the new Vaido alerts table


def test_schema_is_idempotent_and_seeds_once(tmp_path):
    path = tmp_path / "v.db"
    VaidoDB(path)
    db = VaidoDB(path)  # second start: no duplicate pharmacy, no error
    assert db.one("SELECT COUNT(*) AS n FROM pharmacies")["n"] == 1
    assert db.one("SELECT COUNT(*) AS n FROM stores")["n"] == 3
