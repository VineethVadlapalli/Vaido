"""Phase 5: family alerts. Only with the patient's consent; a simulated call to the family member in their language
plus an on-screen notice; the Family screen shows only what was agreed (never the transcript)."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from backend import i18n, privacy, vaido_api
from backend.main import app

client = TestClient(app)
METFORMIN = {"name": "Metformin", "strength": "500 mg", "morning": 1, "afternoon": 0, "night": 1, "food_timing": "after",
             "is_chronic": True, "pack_size": 20, "unit_price": 3, "confirmed": True}
AMOX = {"name": "Amoxicillin", "strength": "500 mg", "morning": 1, "afternoon": 1, "night": 1, "food_timing": "after",
        "duration_days": 5, "is_antibiotic": True, "confirmed": True}
_phone = [9300000000]


def teardown_module():
    client.post("/api/clock", json={"action": "now"})


def enrol(family=True, agree=True, meds=(METFORMIN,), fam_lang="te"):
    _phone[0] += 1
    body = {"store_id": 3, "name": "Lakshmamma", "phone": str(_phone[0]), "language": "en"}
    if family:
        body["family"] = {"name": "Suresh", "relation": "son", "phone": "9123456780", "language": fam_lang}
    pid = client.post("/api/patients", json=body).json()["id"]
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    assert client.post(f"/api/prescriptions/{rx}/confirm",
                       json={"confirmed_by": "Suresh Babu", "medicines": list(meds)}).status_code == 200
    client.post("/api/consents", json={"patient_id": pid, "recorded_by": "Suresh Babu", "language": "en",
                                       "purposes": {"reminders": True, "refill_calls": True, "family_alerts": agree}})
    assert client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()["ok"]
    return pid


def miss_two_calls(pid):
    for _ in range(2):
        assert client.post("/api/clock", json={"action": "next_call", "patient_id": pid}).status_code == 200
        call = client.get(f"/api/phone/{pid}").json()["call"]
        client.post(f"/api/calls/{call['id']}/end", json={"answered": False})


def family_call(pid):
    return client.get(f"/api/family/phone/{pid}").json()["call"]


def notices(pid):
    return vaido_api.db.all("SELECT * FROM family_notices WHERE patient_id = ? ORDER BY id", (pid,))


def family_calls(pid):
    return vaido_api.db.all("SELECT * FROM calls WHERE patient_id = ? AND type = 'family_alert'", (pid,))


# ---------------------------------------------------------------- consent first

@pytest.mark.parametrize("family,agree", [(False, False), (True, False)])
def test_no_family_alert_without_a_contact_and_consent(family, agree):
    pid = enrol(family=family, agree=agree)
    miss_two_calls(pid)
    assert vaido_api.db.one("SELECT 1 AS x FROM alerts WHERE patient_id = ? AND type = 'no_answer_twice'", (pid,))
    assert not notices(pid) and not family_calls(pid)


# ---------------------------------------------------------------- trigger: no answer twice

def test_no_answer_twice_rings_the_family_phone_not_the_patients():
    pid = enrol()
    miss_two_calls(pid)
    [n] = notices(pid)
    assert n["reason"] == "no_answer_twice" and n["call_id"]
    call = family_call(pid)
    assert call and call["type"] == "family_alert" and call["status"] == "ringing" and call["lang"] == "te"
    mine = client.get(f"/api/phone/{pid}").json()
    assert not mine["call"] or mine["call"]["type"] != "family_alert"
    assert not mine["next_call"] or mine["next_call"]["type"] != "family_alert"


def test_family_call_script_in_family_language_no_medicine_no_advice():
    pid = enrol(fam_lang="hi")
    miss_two_calls(pid)
    call = family_call(pid)
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    en = " ".join(a["english"]["say"])
    assert a["english"]["say"][0] == ("Namaskaram, this is an automated call from Sri Venkateswara Medicals, "
                                      "for the family of Lakshmamma.")
    assert "did not answer the last two medicine reminder calls" in en and "Pharmacist Suresh Babu will call" in en
    assert "Metformin" not in en and "diabetes" not in en.lower() and "Metformin" not in " ".join(a["say"])
    assert a["say"][0] == i18n.v("family_call_open", "hi", pharmacy="Sri Venkateswara Medicals", patient="Lakshmamma")
    assert a["menu"] == i18n.v("menu_family", "hi")


def test_family_keys_repeat_ask_for_a_call_and_stop_family_alerts():
    pid = enrol(fam_lang="en")
    miss_two_calls(pid)
    call = family_call(pid)
    client.post(f"/api/calls/{call['id']}/answer")
    r1 = client.post(f"/api/calls/{call['id']}/key", json={"key": "1"}).json()
    assert r1["then"] == "menu" and "did not answer" in r1["say"][0]
    r2 = client.post(f"/api/calls/{call['id']}/key", json={"key": "2"}).json()
    assert r2["say"][0] == "Pharmacist Suresh Babu will call you." and r2["then"] == "end"
    al = vaido_api.db.one("SELECT * FROM alerts WHERE patient_id = ? AND type = 'call_pharmacist'", (pid,))
    assert "Suresh (son)" in al["transcript"] and "•6780" in al["transcript"] and "9123456780" not in al["transcript"]


def test_family_member_pressing_9_stops_only_family_alerts():
    pid = enrol(fam_lang="en")
    miss_two_calls(pid)
    call = family_call(pid)
    client.post(f"/api/calls/{call['id']}/answer")
    r = client.post(f"/api/calls/{call['id']}/key", json={"key": "9"}).json()
    assert r["say"] == ["You will not get family calls from Sri Venkateswara Medicals any more. Thank you."]
    consent = vaido_api.active_consent(pid)
    assert consent["purposes"] == {"reminders": True, "refill_calls": True, "family_alerts": False}
    assert "family" in consent["recorded_by"]
    view = client.get(f"/api/family/patients/{pid}").json()
    assert view["sharing"] == "not_agreed" and "week" not in view


def test_family_call_not_answered_does_not_count_against_the_patient():
    pid = enrol()
    miss_two_calls(pid)
    call = family_call(pid)
    client.post(f"/api/calls/{call['id']}/end", json={"answered": False})
    kinds = [a["type"] for a in vaido_api.db.all("SELECT type FROM alerts WHERE patient_id = ?", (pid,))]
    assert kinds == ["no_answer_twice"]


# ---------------------------------------------------------------- trigger: refill not collected

def test_refill_not_collected_two_days_after_run_out():
    pid = enrol()
    med = vaido_api.db.one("SELECT m.* FROM medicines m JOIN prescriptions r ON r.id = m.prescription_id "
                           "WHERE r.patient_id = ?", (pid,))
    run_out = date.fromisoformat(med["supply_until"])
    client.post("/api/clock", json={"action": "to", "to": f"{run_out + timedelta(days=1)}T08:00:00"})
    client.get(f"/api/family/phone/{pid}")
    assert not [n for n in notices(pid) if n["reason"] == "refill_not_collected"]
    client.post("/api/clock", json={"action": "to", "to": f"{run_out + timedelta(days=2)}T08:00:00"})
    client.get(f"/api/family/phone/{pid}")
    client.get(f"/api/family/phone/{pid}")
    refill = [n for n in notices(pid) if n["reason"] == "refill_not_collected"]
    assert len(refill) == 1
    view = client.get(f"/api/family/patients/{pid}", params={"lang": "en"}).json()
    assert view["refills"][0]["state"] in ("overdue", "requested", "ready")
    assert any("refill has not been collected" in n["english"] for n in view["notices"])


# ---------------------------------------------------------------- trigger: missed antibiotic days

def test_missed_days_on_a_course_send_one_family_notice():
    pid = enrol(meds=(AMOX,))
    start = date.fromisoformat(vaido_api.db.one(
        "SELECT co.start_date FROM courses co JOIN medicines m ON m.id = co.medicine_id JOIN prescriptions r "
        "ON r.id = m.prescription_id WHERE r.patient_id = ?", (pid,))["start_date"])
    for k in (2, 3, 4):  # answered, hung up without pressing 1: missed days, not "no answer"
        client.post("/api/clock", json={"action": "to", "to": f"{start + timedelta(days=k - 1)}T20:31:00"})
        call = client.get(f"/api/phone/{pid}").json()["call"]
        client.post(f"/api/calls/{call['id']}/answer")
        client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 8})
    assert [n["reason"] for n in notices(pid)] == ["missed_doses"]
    assert len(family_calls(pid)) == 1


def test_second_trigger_within_12_hours_is_a_notice_without_a_second_call():
    from backend import vaido_family
    pid = enrol()
    miss_two_calls(pid)
    assert vaido_family.family_hook(pid, "missed_doses", key="x")["call_id"] is None
    assert vaido_family.family_hook(pid, "missed_doses", key="x") is None  # same event: once
    assert len(notices(pid)) == 2 and len(family_calls(pid)) == 1


# ---------------------------------------------------------------- the Family screen

def test_family_view_shares_week_refills_and_alert_reasons_never_the_transcript():
    pid = enrol(fam_lang="kn", meds=(METFORMIN, AMOX))
    client.post("/api/clock", json={"action": "next_call", "patient_id": pid, "call_type": "dose_check"})
    call = client.get(f"/api/phone/{pid}").json()["call"]
    assert call["type"] == "dose_check", call
    client.post(f"/api/calls/{call['id']}/answer")
    client.post(f"/api/calls/{call['id']}/key", json={"key": "2"})
    client.post(f"/api/calls/{call['id']}/reply", json={"text": "I feel dizzy after the tablet"})
    view = client.get(f"/api/family/patients/{pid}").json()
    assert view["lang"] == "kn" and view["sharing"] == "shared" and view["family_plan"]
    assert len(view["week"]) == 7 and any(d["state"] == "problem" for d in view["week"])
    assert [r["medicine"] for r in view["refills"]] == ["Metformin 500 mg"]  # the antibiotic course has no refill
    [a] = view["alerts"]
    assert a["text"] == i18n.fam("alert_problem_reported", "kn")
    assert "dizzy" not in str(view)
    assert view["labels"]["title"] == i18n.fam("title", "kn", patient="Lakshmamma")


def test_family_view_without_consent_shows_nothing_but_the_note():
    pid = enrol(agree=False)
    view = client.get(f"/api/family/patients/{pid}", params={"lang": "en"}).json()
    assert view["sharing"] == "not_agreed"
    assert not {"week", "refills", "alerts", "notices"} & set(view)
    assert view["labels"]["not_shared"] == "Lakshmamma has not agreed to share with family."
    assert client.get(f"/api/family/patients/{enrol(family=False)}").status_code == 404


def test_family_picker_lists_patients_with_a_family_contact():
    pid = enrol()
    rows = client.get("/api/family/patients", params={"store_id": 3}).json()["patients"]
    me = next(r for r in rows if r["id"] == pid)
    assert me["family_name"] == "Suresh" and me["sharing"] == "shared"


def test_reenrol_keeps_the_family_contact_row():
    pid = enrol()
    miss_two_calls(pid)
    phone = privacy.real_phone(vaido_api.db.one("SELECT * FROM patients WHERE id = ?", (pid,)))   # the number she gives again
    r = client.post("/api/patients", json={"store_id": 3, "name": "Lakshmamma", "phone": phone, "language": "en",
                                           "family": {"name": "Ravi", "relation": "grandson", "phone": "9123400000"}})
    assert r.status_code == 200 and r.json()["existing"]
    assert vaido_api.db.one("SELECT name FROM family_contacts WHERE patient_id = ?", (pid,))["name"] == "Ravi"


def test_whatsapp_is_a_stub_that_sends_nothing():
    from backend import vaido_family
    assert vaido_family.whatsapp.send("9123456780", "hello") == {"sent": False, "channel": "whatsapp",
                                                                 "reason": "not_configured"}


@pytest.mark.parametrize("key", ["family_call_open", "family_reason_no_answer_twice", "family_reason_missed_doses",
                                 "family_reason_refill_not_collected", "family_pharmacist_note", "menu_family",
                                 "family_say_will_call", "family_say_stopped"])
def test_family_phrases_in_four_languages_no_advice(key):
    for lang in ("te", "kn", "hi", "en"):
        assert i18n.VAIDO[key][lang].strip()
    en = i18n.VAIDO[key]["en"].lower()
    assert not any(w in en for w in ("take more", "stop taking", "double", "should take", "dose of"))


def test_family_labels_in_four_languages():
    for key, langs in i18n.FAMILY_UI.items():
        assert set(langs) == {"te", "kn", "hi", "en"}, key
