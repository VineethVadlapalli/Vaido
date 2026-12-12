"""Phase 2: simulated basic-phone calls, demo clock, keypresses, voice replies (routed, never answered), inbox."""
import os
import re
import sqlite3

os.environ["SARVAM_API_KEY"] = ""
os.environ.setdefault("DB_PATH", "/tmp/vaido_calls_test.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import i18n, vaido_api, vaido_calls, vaido_reply  # noqa: E402
from backend.main import app  # noqa: E402
from backend.vaido_db import VaidoDB  # noqa: E402

client = TestClient(app)
METFORMIN = {"name": "Metformin", "strength": "500 mg", "morning": 1, "night": 1, "food_timing": "after",
             "is_chronic": True, "confirmed": True}
AMOX = {"name": "Amoxicillin", "strength": "500 mg", "morning": 1, "afternoon": 1, "night": 1, "food_timing": "after",
        "duration_days": 5, "is_antibiotic": True, "confirmed": True}
DISEASE_WORDS = ["diabetes", "sugar", "bp", "blood pressure", "thyroid", "infection", "షుగర్", "బీపీ", "शुगर", "बीपी"]
_phone = [9100000000]


def teardown_module():
    client.post("/api/clock", json={"action": "now"})


def enrol(purposes=None, family=False, meds=(METFORMIN, AMOX), lang="te"):
    _phone[0] += 1
    body = {"store_id": 1, "name": "Lakshmamma", "phone": str(_phone[0]), "language": lang}
    if family:
        body["family"] = {"name": "Suresh", "relation": "son", "phone": "9123456780", "language": "en"}
    pid = client.post("/api/patients", json=body).json()["id"]
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    assert client.post(f"/api/prescriptions/{rx}/confirm",
                       json={"confirmed_by": "Ravi Kumar", "medicines": list(meds)}).status_code == 200
    client.post("/api/consents", json={"patient_id": pid, "recorded_by": "Ravi Kumar", "language": lang,
                                       "purposes": purposes or {"reminders": True, "refill_calls": True,
                                                                "family_alerts": family}})
    assert client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()["ok"]
    return pid


def ring_next(pid):
    """Jump the demo clock to this patient's next call and return the ringing call."""
    r = client.post("/api/clock", json={"action": "next_call", "patient_id": pid})
    assert r.status_code == 200, r.text
    call = client.get(f"/api/phone/{pid}").json()["call"]
    assert call and call["status"] == "ringing"
    return call


def answered_dose_check(pid):
    call = ring_next(pid)
    if call["type"] == "welcome":
        client.post(f"/api/calls/{call['id']}/end", json={"answered": False})
        call = ring_next(pid)
    assert call["type"] == "dose_check"
    client.post(f"/api/calls/{call['id']}/answer")
    return call


# ---------------------------------------------------------------- scripts: not fraud-like, short, no diagnosis

@pytest.mark.parametrize("lang", ["te", "kn", "hi", "en"])
def test_call_opening_names_pharmacy_and_pharmacist_and_no_disease(lang):
    pid = enrol(lang=lang)
    call = ring_next(pid)
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    first = a["say"][0]
    assert "Sri Venkateswara Medicals" in first and "Ravi Kumar" in first
    assert not any(w in first.lower() for w in DISEASE_WORDS)
    assert "automated" in a["english"]["say"][0]
    words = len(" ".join(a["english"]["say"] + [a["english"]["menu"]]).split())
    assert words / 2.3 < vaido_calls.MAX_CALL_SECONDS  # opening + menu fit well inside 45 s at a slow pace


def test_welcome_rings_first_and_clock_jump_skips_older_calls():
    pid = enrol()
    assert ring_next(pid)["type"] == "welcome"
    client.post("/api/clock", json={"action": "days", "days": 2})
    phone = client.get(f"/api/phone/{pid}").json()
    # the day's call: a plain dose check, or the antibiotic last-days call if the jump lands on the course's end
    assert phone["call"]["type"] in ("dose_check", "antibiotic_last_days")
    statuses = {r["status"] for r in vaido_api.db.all("SELECT status FROM calls WHERE patient_id = ? AND "
                                                       "scheduled_at < ?", (pid, phone["call"]["scheduled_at"]))}
    assert "skipped" in statuses or "no_answer" in statuses


# ---------------------------------------------------------------- keypresses

def test_press_1_thanks_and_logs():
    pid = enrol()
    call = answered_dose_check(pid)
    r = client.post(f"/api/calls/{call['id']}/key", json={"key": "1"}).json()
    assert r["say"] == [i18n.v("say_noted", "te")] and r["then"] == "reply"
    client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 21})
    row = vaido_api.db.one("SELECT * FROM calls WHERE id = ?", (call["id"],))
    assert (row["keypress"], row["status"], row["duration_s"]) == ("1", "completed", 21)


def test_press_2_creates_problem_alert_and_pharmacist_will_call():
    pid = enrol()
    call = answered_dose_check(pid)
    r = client.post(f"/api/calls/{call['id']}/key", json={"key": "2"}).json()
    assert r["say"] == [i18n.v("say_pharmacist_will_call", "te")]
    inbox = client.get("/api/inbox?store_id=1").json()["alerts"]
    assert any(a["patient_id"] == pid and a["type"] == "problem_reported" for a in inbox)


def test_press_3_replays_schedule_then_menu():
    pid = enrol()
    call = answered_dose_check(pid)
    r = client.post(f"/api/calls/{call['id']}/key", json={"key": "3"}).json()
    assert r["then"] == "menu" and any("Metformin 500 mg" in s for s in r["say"])
    assert r["menu"] == i18n.v("menu_dose", "te")


def test_press_9_withdraws_consent_and_stops_calls():
    pid = enrol()
    call = answered_dose_check(pid)
    r = client.post(f"/api/calls/{call['id']}/key", json={"key": "9"}).json()
    assert r["then"] == "end" and "Sri Venkateswara Medicals" in r["say"][0]
    assert vaido_api.active_consent(pid) is None
    rows = vaido_api.db.all("SELECT * FROM consents WHERE patient_id = ? ORDER BY id", (pid,))
    assert rows[-1]["method"] == "keypress"
    assert vaido_api.db.one("SELECT COUNT(*) AS n FROM calls WHERE patient_id = ? AND status = 'scheduled'",
                            (pid,))["n"] == 0
    assert client.post("/api/clock", json={"action": "next_call", "patient_id": pid}).status_code == 404


def test_no_call_rings_without_consent():
    pid = enrol()
    with vaido_api.db.conn() as c:
        c.execute("UPDATE consents SET withdrawn_at = '2026-01-01T00:00:00' WHERE patient_id = ?", (pid,))
    client.post("/api/clock", json={"action": "next_call", "patient_id": pid})
    assert client.get(f"/api/phone/{pid}").json()["call"] is None


def test_no_answer_twice_creates_one_alert_and_calls_family_hook(monkeypatch):
    seen = []
    monkeypatch.setattr(vaido_calls, "family_hook", lambda pid, reason, key=None: seen.append((pid, reason)))
    pid = enrol(family=True)
    for _ in range(3):
        call = ring_next(pid)
        client.post(f"/api/calls/{call['id']}/end", json={"answered": False})
    alerts = [a for a in client.get("/api/inbox?store_id=1").json()["alerts"]
              if a["patient_id"] == pid and a["type"] == "no_answer_twice"]
    assert len(alerts) == 1 and [s for s in seen if s[0] == pid] == [(pid, "no_answer_twice")]


# ---------------------------------------------------------------- voice reply: routed, never answered

@pytest.mark.parametrize("text,cat", [
    ("I took them after dinner", "took_it"),
    ("వేసుకున్నాను", "took_it"),
    ("I forgot the night tablet", "missed_dose"),
    ("रात की गोली भूल गई", "missed_dose"),
    ("I feel dizzy after the tablet", "side_effect_or_problem"),
    ("మాత్ర వేసుకున్న తర్వాత కళ్ళు తిరుగుతున్నాయి", "side_effect_or_problem"),
    ("ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡ ಮೇಲೆ ತಲೆ ಸುತ್ತು ಬರುತ್ತಿದೆ", "side_effect_or_problem"),
    ("Can I take it with tea?", "question_for_pharmacist"),
    ("क्या मैं दो गोली ले सकती हूँ", "question_for_pharmacist"),
    ("my grandson is visiting", "other"),
])
def test_keyword_routing(text, cat):
    assert vaido_reply.classify(text, use_llm=False)["category"] == cat


def test_model_cannot_downgrade_a_problem_or_a_question(monkeypatch):
    monkeypatch.setattr(vaido_reply, "llm_category", lambda text: ("took_it", "sarvam"))
    assert vaido_reply.classify("I took it but my chest hurts", True)["category"] == "side_effect_or_problem"
    assert vaido_reply.classify("Can I stop the tablet now?", True)["category"] == "question_for_pharmacist"


def test_model_output_other_than_a_category_is_dropped(monkeypatch):
    from backend import sarvam_client
    monkeypatch.setattr(sarvam_client, "chat_json", lambda s, u, schema: {
        "category": "you can take two tablets", "answer": "Yes, take two tablets now."})
    assert vaido_reply.classify("hmm", True)["category"] == "other"


def test_reply_endpoint_never_returns_model_text(monkeypatch):
    from backend import limits, sarvam_client
    monkeypatch.setattr(sarvam_client, "enabled", lambda: True)
    monkeypatch.setattr(limits, "take_daily", lambda: True)
    monkeypatch.setattr(sarvam_client, "chat_json", lambda s, u, schema: {
        "category": "question_for_pharmacist", "answer": "Yes, you can double the dose."})
    pid = enrol()
    call = answered_dose_check(pid)
    client.post(f"/api/calls/{call['id']}/key", json={"key": "1"})
    r = client.post(f"/api/calls/{call['id']}/reply", json={"text": "Should I take two tablets tonight?"})
    body = r.text
    assert "double" not in body and "answer" not in r.json()
    assert r.json()["category"] == "question_for_pharmacist"
    assert r.json()["say"] == [i18n.v("say_pharmacist_will_call", "te"), i18n.v("say_goodbye", "te")]
    a = [x for x in client.get("/api/inbox?store_id=1").json()["alerts"] if x["call_id"] == call["id"]]
    assert a and a[0]["transcript"] == "Should I take two tablets tonight?"


def test_model_failure_falls_back_to_keywords(monkeypatch):
    from backend import sarvam_client

    def boom(*a):
        raise sarvam_client.SarvamError("no_credits")
    monkeypatch.setattr(sarvam_client, "enabled", lambda: True)
    monkeypatch.setattr(sarvam_client, "chat_json", boom)
    r = vaido_reply.classify("I have a rash", True)
    assert r["category"] == "side_effect_or_problem" and r["llm_error"] == "no_credits"


def test_took_it_reply_makes_no_alert_and_problem_reply_attaches_to_press_2_alert():
    pid = enrol()
    call = answered_dose_check(pid)
    client.post(f"/api/calls/{call['id']}/key", json={"key": "1"})
    r = client.post(f"/api/calls/{call['id']}/reply", json={"text": "I took them"}).json()
    assert r["category"] == "took_it" and r["alert_id"] is None
    pid2 = enrol()
    call2 = answered_dose_check(pid2)
    client.post(f"/api/calls/{call2['id']}/key", json={"key": "2"})
    r2 = client.post(f"/api/calls/{call2['id']}/reply", json={"text": "my legs are swelling"}).json()
    alerts = vaido_api.db.all("SELECT * FROM alerts WHERE call_id = ?", (call2["id"],))
    assert len(alerts) == 1 and alerts[0]["transcript"] == "my legs are swelling" and r2["alert_id"] == alerts[0]["id"]


# ---------------------------------------------------------------- inbox, providers, migration

def test_inbox_call_back_and_resolve():
    pid = enrol()
    call = answered_dose_check(pid)
    client.post(f"/api/calls/{call['id']}/key", json={"key": "2"})
    a = next(x for x in client.get("/api/inbox?store_id=1").json()["alerts"] if x["call_id"] == call["id"])
    assert a["label"] == "Reported a problem" and a["status"] == "open"
    client.post(f"/api/inbox/{a['id']}/called")
    client.post(f"/api/inbox/{a['id']}/resolve", json={"resolved_by": "Ravi Kumar"})
    assert all(x["id"] != a["id"] for x in client.get("/api/inbox?store_id=1").json()["alerts"])
    done = next(x for x in client.get("/api/inbox?store_id=1&status=all").json()["alerts"] if x["id"] == a["id"])
    assert done["status"] == "resolved" and done["resolved_by"] == "Ravi Kumar" and done["called_at"]


def test_simulated_provider_by_default_and_exotel_is_a_stub(monkeypatch):
    assert vaido_calls.provider().name == "simulated"
    monkeypatch.setenv("CALL_PROVIDER", "exotel")
    with pytest.raises(NotImplementedError):
        vaido_calls.provider().ring({}, {}, {})


def test_demo_clock_days_jump_lands_at_9pm():
    r = client.post("/api/clock", json={"action": "days", "days": 1}).json()
    assert r["now"][11:16] in ("21:00", "21:01")


def test_old_calls_table_is_rebuilt_with_rows_kept(tmp_path):
    path = tmp_path / "old.db"
    VaidoDB(path)
    with sqlite3.connect(path) as c:  # recreate calls as Phase 1 had it (no 'skipped' status)
        sql = c.execute("SELECT sql FROM sqlite_master WHERE name='calls'").fetchone()[0]
        c.execute("DROP TABLE calls")
        c.execute(re.sub(r",\s*'skipped'", "", sql))
        c.execute("INSERT INTO patients(store_id, name, phone) VALUES (1, 'A', '+919000000000')")
        c.execute("INSERT INTO calls(patient_id, type, scheduled_at) VALUES (1, 'welcome', '2026-12-10T10:00:00')")
    VaidoDB(path)
    with sqlite3.connect(path) as c:
        assert "'skipped'" in c.execute("SELECT sql FROM sqlite_master WHERE name='calls'").fetchone()[0]
        assert c.execute("SELECT type FROM calls").fetchall() == [("welcome",)]
        c.execute("UPDATE calls SET status = 'skipped'")


def test_two_phones_polling_at_once_ring_a_call_only_once():
    """Phase 9 fix: concurrent ticks used to mark the call one tick had just rung as 'no answer'."""
    import threading
    from backend import vaido_calls
    calls = []
    real = vaido_calls._tick

    def slow_tick(now=None):
        calls.append(threading.get_ident())
        inside.append(1)
        assert len(inside) == 1, "two ticks ran at the same time"
        try:
            return real(now)
        finally:
            inside.pop()
    inside: list = []
    vaido_calls._tick = slow_tick
    try:
        ts = [threading.Thread(target=vaido_calls.tick) for _ in range(6)]
        [t.start() for t in ts]
        [t.join() for t in ts]
    finally:
        vaido_calls._tick = real
    assert len(calls) == 6


def test_a_second_screen_timing_out_does_not_end_a_call_answered_on_the_first():
    """Two devices show the same patient's phone (a laptop and a tester's mobile). One answers; the other's
    30-second ring timer then reports 'not answered'. That must not cut off the live call."""
    c = client
    call = ring_next(enrol())
    assert c.post(f"/api/calls/{call['id']}/answer").status_code == 200          # screen A answers
    r = c.post(f"/api/calls/{call['id']}/end", json={"answered": False}).json()   # screen B times out
    assert r["status"] == "answered"
    assert c.post(f"/api/calls/{call['id']}/key", json={"key": "1"}).status_code == 200   # A carries on
    assert c.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 20}).json()["status"] == "completed"
