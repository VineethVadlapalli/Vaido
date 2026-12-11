"""Phase 3: run-out dates, the refill-due call (1 keep ready / 2 delivery / 3 pharmacist), pickup queue,
medicine-ready call, next cycle after collection, and lost refills."""
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend import i18n, vaido_api
from backend.main import app

client = TestClient(app)
# 1 morning + 1 night, 20 tablets -> 10 days of supply. ₹3 a tablet -> ₹60 a refill.
METFORMIN = {"name": "Metformin", "strength": "500 mg", "morning": 1, "night": 1, "food_timing": "after",
             "is_chronic": True, "pack_size": 20, "unit_price": 3, "confirmed": True}
AMOX = {"name": "Amoxicillin", "strength": "500 mg", "morning": 1, "afternoon": 1, "night": 1, "food_timing": "after",
        "duration_days": 5, "is_antibiotic": True, "confirmed": True}
DISEASE_WORDS = ["diabetes", "sugar", "bp", "blood pressure", "thyroid", "infection"]
_phone = [9300000000]


def teardown_module():
    client.post("/api/clock", json={"action": "now"})


def enrol(purposes=None, meds=(METFORMIN, AMOX), lang="en"):
    _phone[0] += 1
    pid = client.post("/api/patients", json={"store_id": 1, "name": "Ramaiah", "phone": str(_phone[0]),
                                             "language": lang}).json()["id"]
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    assert client.post(f"/api/prescriptions/{rx}/confirm",
                       json={"confirmed_by": "Ravi Kumar", "medicines": list(meds)}).status_code == 200
    client.post("/api/consents", json={"patient_id": pid, "recorded_by": "Ravi Kumar", "language": lang,
                                       "purposes": purposes or {"reminders": True, "refill_calls": True,
                                                                "family_alerts": False}})
    r = client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()
    assert r["ok"]
    return pid, r


def metformin(pid):
    return vaido_api.db.one("SELECT m.* FROM medicines m JOIN prescriptions r ON r.id = m.prescription_id "
                            "WHERE r.patient_id = ? AND m.name = 'Metformin'", (pid,))


def ring_refill(pid):
    r = client.post("/api/clock", json={"action": "next_call", "call_type": "refill_due", "patient_id": pid})
    assert r.status_code == 200, r.text
    call = client.get(f"/api/phone/{pid}").json()["call"]
    assert call and call["type"] == "refill_due" and call["status"] == "ringing"
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    return call, a


def orders(pid):
    return vaido_api.db.all("SELECT * FROM refill_orders WHERE patient_id = ? ORDER BY id", (pid,))


# ---------------------------------------------------------------- run-out date and the refill call

def test_run_out_date_is_pack_divided_by_daily_doses_and_call_is_3_days_before():
    pid, r = enrol()
    today = vaido_api.clock_today()
    med = metformin(pid)
    assert med["supply_until"] == (today + timedelta(days=10)).isoformat()
    call = vaido_api.db.one("SELECT * FROM calls WHERE patient_id = ? AND type = 'refill_due'", (pid,))
    assert call["medicine_id"] == med["id"]
    assert call["scheduled_at"] == f"{(today + timedelta(days=7)).isoformat()}T11:00:00"
    assert r["first_refill_call"] == call["scheduled_at"]
    assert [x["medicine"] for x in r["refills"]] == ["Metformin 500 mg"]  # antibiotics are a course, not a refill
    amox = vaido_api.db.one("SELECT supply_until FROM medicines WHERE name = 'Amoxicillin' AND prescription_id = "
                            "(SELECT prescription_id FROM medicines WHERE id = ?)", (med["id"],))
    assert amox["supply_until"] is None


def test_no_refill_call_without_refill_consent_but_run_out_is_still_tracked():
    pid, r = enrol(purposes={"reminders": True, "refill_calls": False, "family_alerts": False})
    assert metformin(pid)["supply_until"]
    assert not vaido_api.db.one("SELECT 1 AS x FROM calls WHERE patient_id = ? AND type = 'refill_due'", (pid,))
    assert r["first_refill_call"] is None


def test_refill_call_script_names_pharmacy_first_then_the_medicine_and_offers_1_2_3():
    pid, _ = enrol()
    call, a = ring_refill(pid)
    first, second = a["english"]["say"]
    assert "Sri Venkateswara Medicals" in first and "automated" in first
    assert not any(w in first.lower() for w in DISEASE_WORDS)
    assert "Metformin 500 mg" in second and "about 3 days" in second
    assert a["english"]["menu"] == i18n.v("menu_refill", "en")
    for key in ("1 and we will keep it ready", "2 if you need delivery", "3 to talk to the pharmacist"):
        assert key in a["english"]["menu"]


@pytest.mark.parametrize("key", ["call_purpose_refill", "call_purpose_refill_soon", "menu_refill", "say_refill_kept",
                                 "say_refill_delivery", "call_purpose_ready", "call_purpose_ready_delivery",
                                 "menu_ready"])
def test_refill_phrases_exist_in_all_four_languages(key):
    for lang in ("te", "kn", "hi", "en"):
        assert i18n.VAIDO[key][lang].strip()
    assert "stop" not in i18n.VAIDO[key]["en"].lower()


def test_press_1_keeps_it_ready():
    pid, _ = enrol()
    call, _ = ring_refill(pid)
    k = client.post(f"/api/calls/{call['id']}/key", json={"key": "1"}).json()
    assert k["then"] == "end" and "keep your Metformin 500 mg ready" in i18n.v(
        "say_refill_kept", "en", medicine="Metformin 500 mg", pharmacy="x")
    [o] = orders(pid)
    assert o["status"] == "requested" and o["delivery_requested"] == 0 and o["value_rs"] == 60
    assert o["run_out_date"] == metformin(pid)["supply_until"]
    assert vaido_api.db.one("SELECT keypress FROM calls WHERE id = ?", (call["id"],))["keypress"] == "1"


def test_press_2_asks_for_the_stores_own_delivery():
    pid, _ = enrol()
    call, _ = ring_refill(pid)
    client.post(f"/api/calls/{call['id']}/key", json={"key": "2"})
    [o] = orders(pid)
    assert o["status"] == "requested" and o["delivery_requested"] == 1


def test_press_3_creates_an_alert_not_an_order():
    pid, _ = enrol()
    call, _ = ring_refill(pid)
    k = client.post(f"/api/calls/{call['id']}/key", json={"key": "3"}).json()
    assert k["then"] == "end"
    assert not orders(pid)
    alert = vaido_api.db.one("SELECT * FROM alerts WHERE patient_id = ?", (pid,))
    assert alert["type"] == "refill_requested" and alert["call_id"] == call["id"]
    assert vaido_api.db.one("SELECT keypress FROM calls WHERE id = ?", (call["id"],))["keypress"] == "3"


def test_press_9_on_a_refill_call_still_withdraws_consent():
    pid, _ = enrol()
    call, _ = ring_refill(pid)
    assert client.post(f"/api/calls/{call['id']}/key", json={"key": "9"}).json()["then"] == "end"
    assert vaido_api.active_consent(pid) is None
    assert not orders(pid)


def test_pressing_1_twice_does_not_duplicate_the_order():
    pid, _ = enrol()
    call, _ = ring_refill(pid)
    client.post(f"/api/calls/{call['id']}/key", json={"key": "1"})
    client.post(f"/api/calls/{call['id']}/key", json={"key": "2"})
    [o] = orders(pid)
    assert o["delivery_requested"] == 1


# ---------------------------------------------------------------- pickup queue

def test_queue_ready_call_collected_and_next_cycle():
    pid, _ = enrol()
    call, _ = ring_refill(pid)
    client.post(f"/api/calls/{call['id']}/key", json={"key": "1"})
    client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 20})
    q = client.get("/api/refills", params={"store_id": 1}).json()
    [o] = [x for x in q["orders"] if x["patient_id"] == pid]
    assert o["status"] == "requested" and o["medicine"] == "Metformin 500 mg" and o["days_left"] == 3

    r = client.post(f"/api/refills/{o['id']}/ready").json()
    assert r["status"] == "ready"
    assert client.post(f"/api/refills/{o['id']}/ready").status_code == 409
    ring = client.get(f"/api/phone/{pid}").json()["call"]
    assert ring["type"] == "refill_ready" and ring["status"] == "ringing"
    a = client.post(f"/api/calls/{ring['id']}/answer").json()
    assert a["english"]["say"][1] == "Your medicine is ready at Sri Venkateswara Medicals."
    assert client.post(f"/api/calls/{ring['id']}/key", json={"key": "3"}).json()["then"] == "menu"
    assert client.post(f"/api/calls/{ring['id']}/key", json={"key": "1"}).json()["then"] == "end"

    old_run_out = date.fromisoformat(metformin(pid)["supply_until"])
    c = client.post(f"/api/refills/{o['id']}/collected").json()
    assert c["status"] == "collected"
    assert c["supply_until"] == (old_run_out + timedelta(days=10)).isoformat()  # collected early: no gap, no overlap
    assert c["next_refill_call"] == f"{(old_run_out + timedelta(days=7)).isoformat()}T11:00:00"
    q = client.get("/api/refills", params={"store_id": 1}).json()
    assert q["kept_this_month"]["count"] >= 1 or vaido_api.clock_today().day == 1


def test_delivery_order_gets_the_delivery_wording_on_the_ready_call():
    pid, _ = enrol()
    call, _ = ring_refill(pid)
    client.post(f"/api/calls/{call['id']}/key", json={"key": "2"})
    client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 20})
    [o] = orders(pid)
    client.post(f"/api/refills/{o['id']}/ready")
    ring = client.get(f"/api/phone/{pid}").json()["call"]
    a = client.post(f"/api/calls/{ring['id']}/answer").json()
    assert "call you before delivery" in a["english"]["say"][1]


def test_due_soon_lists_refills_nobody_has_asked_for_yet():
    pid, _ = enrol()
    client.post("/api/clock", json={"action": "next_call", "call_type": "refill_due", "patient_id": pid})
    q = client.get("/api/refills", params={"store_id": 1}).json()
    assert pid in [d["patient_id"] for d in q["due_soon"]]


# ---------------------------------------------------------------- lost refills

def test_not_collected_by_run_out_plus_5_days_is_lost():
    asked, _ = enrol()
    ignored, _ = enrol()
    call, _ = ring_refill(asked)
    client.post(f"/api/calls/{call['id']}/key", json={"key": "1"})
    client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 20})
    run_out = date.fromisoformat(metformin(ignored)["supply_until"])

    client.post("/api/clock", json={"action": "to", "to": f"{run_out + timedelta(days=5)}T12:00:00"})
    client.get("/api/refills", params={"store_id": 1})
    assert orders(asked)[0]["status"] == "requested"  # run-out + 5 days: still not lost
    assert not orders(ignored)

    client.post("/api/clock", json={"action": "to", "to": f"{run_out + timedelta(days=6)}T12:00:00"})
    q = client.get("/api/refills", params={"store_id": 1}).json()
    assert orders(asked)[0]["status"] == "lost"
    [lost] = orders(ignored)
    assert lost["status"] == "lost" and lost["value_rs"] == 60
    assert q["lost_total"]["count"] >= 2
    # sweeping again never double-counts
    client.get("/api/refills", params={"store_id": 1})
    assert len(orders(ignored)) == 1

    # a lost refill that the patient comes back for can still be marked collected
    assert client.post(f"/api/refills/{lost['id']}/collected").json()["status"] == "collected"


def test_refill_date_clock_button_only_jumps_to_refill_calls():
    pid, _ = enrol()
    r = client.post("/api/clock", json={"action": "next_call", "call_type": "refill_due", "patient_id": pid})
    assert r.status_code == 200
    now = datetime.fromisoformat(r.json()["now"]) if "now" in r.json() else None
    call = client.get(f"/api/phone/{pid}").json()["call"]
    assert call["type"] == "refill_due"
    assert now is None or now.strftime("%H:%M") == "11:00"
    assert client.post("/api/clock", json={"action": "next_call", "call_type": "bogus"}).status_code == 422


def test_answering_a_call_that_is_not_ringing_is_a_clean_409():
    pid, _ = enrol()
    call, _ = ring_refill(pid)
    client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 5})
    r = client.post(f"/api/calls/{call['id']}/answer")
    assert r.status_code == 409 and r.json() == {"error": "call_not_ringing", "status": "completed"}
