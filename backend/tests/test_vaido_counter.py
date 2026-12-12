"""Phase 1: counter enrolment. Pharmacist confirms rows, consent comes first, schedule built from templates."""
import os
from datetime import datetime

os.environ["SARVAM_API_KEY"] = ""
os.environ.setdefault("DB_PATH", "/tmp/vaido_counter_test.db")

from fastapi.testclient import TestClient  # noqa: E402

from backend import vaido_api, vaido_meds  # noqa: E402
from backend.main import app  # noqa: E402

client = TestClient(app)

METFORMIN = {"name": "Metformin", "strength": "500 mg", "morning": 1, "afternoon": 0, "night": 1,
             "food_timing": "after", "duration_days": None, "is_chronic": True, "confirmed": True}
AMOX = {"name": "Amoxicillin", "strength": "500 mg", "morning": 1, "afternoon": 1, "night": 1,
        "food_timing": "after", "duration_days": 5, "is_antibiotic": True, "confirmed": True}
ALL_PURPOSES = {"reminders": True, "refill_calls": True, "family_alerts": True}


def new_patient(phone="9876543210", **extra):
    body = {"store_id": 1, "name": "Lakshmamma", "phone": phone, "language": "te", "age_band": "60+",
            "has_smartphone": False, **extra}
    r = client.post("/api/patients", json=body)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def confirmed_rx(pid, meds=(METFORMIN, AMOX)):
    rx = client.post("/api/prescriptions", data={"patient_id": pid, "doctor_name": "Dr. Reddy"}).json()["id"]
    r = client.post(f"/api/prescriptions/{rx}/confirm", json={"confirmed_by": "Ravi Kumar", "medicines": list(meds)})
    assert r.status_code == 200, r.text
    return rx


def consent(pid, purposes=ALL_PURPOSES):
    return client.post("/api/consents", json={"patient_id": pid, "purposes": purposes, "recorded_by": "Ravi Kumar",
                                              "language": "te"})


# ---------------------------------------------------------------- parser (doctor's notation only)

def test_parser_reads_common_indian_notation():
    r = vaido_meds.parse_line("Tab. Metformin 500mg 1-0-1 after food")
    assert (r["name"], r["strength"], r["morning"], r["afternoon"], r["night"], r["food_timing"]) == \
           ("Metformin", "500 mg", 1, 0, 1, "after")
    assert r["is_chronic"] and not r["is_antibiotic"]
    r = vaido_meds.parse_line("Amox 500 TDS x5d")
    assert (r["strength"], r["morning"], r["afternoon"], r["night"], r["duration_days"]) == ("500 mg", 1, 1, 1, 5)
    assert r["is_antibiotic"]
    assert vaido_meds.parse_line("Thyronorm 50mcg OD before food")["food_timing"] == "before"


def test_parser_leaves_unstated_fields_empty():
    r = vaido_meds.parse_line("Telma 40")
    assert r["food_timing"] is None and r["duration_days"] is None
    assert r["morning"] + r["afternoon"] + r["night"] == 0


def test_antibiotic_suggestion_from_local_list():
    for name in ("amoxicillin", "Azithral", "cefixime", "Ciplox", "doxycycline", "Augmentin", "amoxicillin-clavulanate"):
        assert vaido_meds.suggest_flags(name)["is_antibiotic"], name
    assert not vaido_meds.suggest_flags("Metformin")["is_antibiotic"]


def test_parse_endpoint_splits_lines():
    rows = client.post("/api/counter/parse", json={"text": "Metformin 500 1-0-1 AF\nAmox 500 1-1-1 5 days"}).json()["rows"]
    assert [r["name"] for r in rows] == ["Metformin", "Amox"]


# ---------------------------------------------------------------- what the patient hears

def test_schedule_text_in_four_languages_with_antibiotic_wording():
    for lang in ("te", "kn", "hi", "en"):
        r = client.post("/api/counter/schedule-text",
                        json={"store_id": 1, "language": lang, "medicines": [METFORMIN, AMOX]}).json()
        assert "Sri Venkateswara Medicals" in r["lines"][0] and "Metformin 500 mg" in r["text"]
    en = client.post("/api/counter/schedule-text",
                     json={"store_id": 1, "language": "en", "medicines": [METFORMIN, AMOX]}).json()["text"]
    assert "Take Amoxicillin exactly as your doctor prescribed, for 5 days." in en
    assert "morning and night, after food, every day" in en
    assert "feel better" not in en.lower() and "stop" not in en.lower()


def test_consent_line_in_patient_language():
    r = client.get("/api/consent-line?store_id=1&lang=kn").json()
    assert r["lang"] == "kn" and "Sri Venkateswara Medicals" in r["text"] and "9" in r["text"]
    assert "pressing 9" in r["english"]


# ---------------------------------------------------------------- confirm guards

def test_confirm_rejects_unconfirmed_rows():
    pid = new_patient("9000000001")
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    r = client.post(f"/api/prescriptions/{rx}/confirm",
                    json={"confirmed_by": "Ravi", "medicines": [METFORMIN, {**AMOX, "confirmed": False}]})
    assert r.status_code == 422 and r.json() == {"error": "row_not_confirmed", "rows": [1]}


def test_confirm_rejects_antibiotic_without_days_and_rows_without_dose_time():
    pid = new_patient("9000000002")
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    bad = [{**AMOX, "duration_days": None}, {**METFORMIN, "morning": 0, "night": 0}]
    r = client.post(f"/api/prescriptions/{rx}/confirm", json={"confirmed_by": "Ravi", "medicines": bad})
    assert r.status_code == 422
    rows = r.json()["rows"]
    assert "antibiotic_needs_days" in rows["0"] and "no_dose_time" in rows["1"]


def test_bad_phone_rejected_and_phone_normalised():
    r = client.post("/api/patients", json={"store_id": 1, "name": "X", "phone": "12345", "language": "te"})
    assert r.status_code == 422 and r.json()["error"] == "bad_phone"
    r = client.post("/api/patients", json={"store_id": 1, "name": "X", "phone": "+91 98480 22338", "language": "te"})
    assert r.json()["phone"] == "+91 ••••• •2338"   # stored and shown masked; the full number only encrypted


def test_photo_upload_saved_with_prescription():
    pid = new_patient("9000000003")
    rx = client.post("/api/prescriptions", data={"patient_id": pid},
                     files={"photo": ("rx.jpg", b"\xff\xd8\xff fake jpeg", "image/jpeg")}).json()
    assert rx["photo"]
    assert client.get(f"/api/prescriptions/{rx['id']}/photo").content.startswith(b"\xff\xd8")


# ---------------------------------------------------------------- consent first, then enrol

def test_enrol_requires_consent():
    pid = new_patient("9000000004")
    rx = confirmed_rx(pid)
    r = client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx})
    assert r.status_code == 409 and r.json()["error"] == "consent_required"


def test_enrol_requires_confirmed_prescription():
    pid = new_patient("9000000005")
    consent(pid)
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    r = client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx})
    assert r.status_code == 409 and r.json()["error"] == "prescription_not_confirmed"


def test_family_alerts_need_a_family_contact():
    pid = new_patient("9000000006")
    r = consent(pid).json()
    assert r["purposes"]["family_alerts"] is False and r["note"] == "family_alerts_ignored_no_contact"
    pid2 = new_patient("9000000007", family={"name": "Suresh", "relation": "son", "phone": "9123456780",
                                             "language": "en"})
    assert consent(pid2).json()["purposes"]["family_alerts"] is True


def test_enrol_creates_welcome_call_daily_antibiotic_and_weekly_chronic_checks():
    pid = new_patient("9000000008")
    rx = confirmed_rx(pid)
    consent(pid)
    r = client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx, "enrol_seconds": 18.4}).json()
    assert r["ok"] and r["enrol_seconds"] == 18.4 and r["courses"] == 1
    calls = vaido_api.db.all("SELECT type, scheduled_at FROM calls WHERE patient_id = ? ORDER BY scheduled_at", (pid,))
    assert calls[0]["type"] == "welcome"
    # Phase 4: the last two days of an antibiotic course get the special last-days call instead
    checks = [datetime.fromisoformat(c["scheduled_at"]) for c in calls
              if c["type"] in ("dose_check", "antibiotic_last_days")]
    assert all(t.strftime("%H:%M") == "20:30" for t in checks)  # night dose -> call after it
    days = sorted({t.date() for t in checks})
    enrolled = datetime.fromisoformat(r["enrolled_at"]).date()
    offsets = {(d - enrolled).days for d in days}
    assert {1, 2, 3, 4} <= offsets  # daily during the 5-day course
    assert {7, 14, 21, 56} <= offsets  # weekly for the chronic medicine
    assert len(checks) == len(days)  # one call per day, covering all medicines
    p = client.get("/api/patients?store_id=1").json()["patients"]
    assert any(x["id"] == pid and x["medicine_count"] == 2 and x["consent"]["reminders"] for x in p)


def test_no_call_consent_means_no_calls():
    pid = new_patient("9000000009")
    rx = confirmed_rx(pid)
    consent(pid, {"reminders": False, "refill_calls": False, "family_alerts": False})
    r = client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()
    assert r["calls_scheduled"] == 0 and r["no_calls_reason"] == "no_call_consent"


def test_reenrol_same_phone_replaces_future_calls():
    pid = new_patient("9000000010")
    rx = confirmed_rx(pid)
    consent(pid)
    client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx})
    again = new_patient("9000000010")
    assert again == pid
    rx2 = confirmed_rx(pid, (METFORMIN,))
    r = client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx2}).json()
    n = vaido_api.db.one("SELECT COUNT(*) AS n FROM calls WHERE patient_id = ? AND status = 'scheduled'", (pid,))["n"]
    assert n == r["calls_scheduled"]
