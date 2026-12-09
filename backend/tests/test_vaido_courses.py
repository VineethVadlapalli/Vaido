"""Phase 4: antibiotic course guard. Countdown, daily calls with "day k of n", last-two-days call, missed-day
alert at 2+, completed / incomplete at the end with a course-end call, owner completion %."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from backend import i18n, vaido_api
from backend.main import app

client = TestClient(app)
AMOX = {"name": "Amoxicillin", "strength": "500 mg", "morning": 1, "afternoon": 1, "night": 1, "food_timing": "after",
        "duration_days": 5, "is_antibiotic": True, "confirmed": True}
_phone = [9400000000]


def teardown_module():
    client.post("/api/clock", json={"action": "now"})


def enrol(lang="en"):
    _phone[0] += 1
    pid = client.post("/api/patients", json={"store_id": 2, "name": "Kamala", "phone": str(_phone[0]),
                                             "language": lang}).json()["id"]
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    assert client.post(f"/api/prescriptions/{rx}/confirm",
                       json={"confirmed_by": "Padmavathi", "medicines": [AMOX]}).status_code == 200
    client.post("/api/consents", json={"patient_id": pid, "recorded_by": "Padmavathi", "language": lang,
                                       "purposes": {"reminders": True, "refill_calls": True, "family_alerts": False}})
    assert client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()["ok"]
    return pid


def course(pid):
    return vaido_api.db.one("SELECT co.* FROM courses co JOIN medicines m ON m.id = co.medicine_id JOIN prescriptions r "
                            "ON r.id = m.prescription_id WHERE r.patient_id = ?", (pid,))


def day_call(pid, k):
    """Move the clock to day k of the course, just after that day's call, and answer it."""
    start = date.fromisoformat(course(pid)["start_date"])
    d = start + timedelta(days=k - 1)
    client.post("/api/clock", json={"action": "to", "to": f"{d}T20:31:00"})
    call = client.get(f"/api/phone/{pid}").json()["call"]
    assert call and call["status"] == "ringing" and call["scheduled_at"].startswith(str(d)), call
    return call


def answer(call, key=None, hang_up=True):
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    if key:
        client.post(f"/api/calls/{call['id']}/key", json={"key": key})
    if hang_up:
        client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 15})
    return a


def miss(call):
    client.post(f"/api/calls/{call['id']}/end", json={"answered": False})


def after_course(pid, hour="10:01"):
    end = date.fromisoformat(course(pid)["end_date"])
    client.post("/api/clock", json={"action": "to", "to": f"{end + timedelta(days=1)}T{hour}:00"})
    client.get(f"/api/phone/{pid}")          # tick: closes the course and plans the course-end call
    return client.get(f"/api/phone/{pid}").json()["call"]


def alerts(pid, kind=None):
    rows = vaido_api.db.all("SELECT * FROM alerts WHERE patient_id = ? ORDER BY id", (pid,))
    return [r for r in rows if not kind or r["type"] == kind]


# ---------------------------------------------------------------- calls during the course

def test_last_two_days_are_the_special_antibiotic_call():
    pid = enrol()
    c = course(pid)
    end = date.fromisoformat(c["end_date"])
    rows = vaido_api.db.all("SELECT type, scheduled_at, medicine_id FROM calls WHERE patient_id = ? AND type IN "
                            "('dose_check', 'antibiotic_last_days') ORDER BY scheduled_at", (pid,))
    last = [r for r in rows if r["type"] == "antibiotic_last_days"]
    assert [r["scheduled_at"][:10] for r in last] == [str(end - timedelta(days=1)), str(end)]
    assert all(r["medicine_id"] == c["medicine_id"] for r in last)
    assert all(r["type"] == "dose_check" for r in rows if r["scheduled_at"][:10] < str(end - timedelta(days=1)))


def test_day_2_call_says_day_2_of_5():
    pid = enrol()
    a = answer(day_call(pid, 2), "1")
    assert "Today is day 2 of 5 for your Amoxicillin." in a["english"]["say"][1]


def test_day_4_says_tomorrow_is_your_last_day_and_day_5_says_today():
    pid = enrol()
    a4 = answer(day_call(pid, 4), "1")
    assert a4["type"] == "antibiotic_last_days"
    assert a4["english"]["say"][1] == ("Take Amoxicillin exactly as your doctor prescribed, for 5 days. "
                                       "Tomorrow is your last day.")
    a5 = answer(day_call(pid, 5), "1")
    assert a5["english"]["say"][1].endswith("Today is your last day.")
    assert a5["english"]["menu"] == i18n.v("menu_dose", "en")  # still 1 took it / 2 problem / 3 hear again


@pytest.mark.parametrize("key", ["course_day", "last_day_tomorrow", "last_day_today", "course_end_done",
                                 "course_end_check", "menu_course_end", "antibiotic_exact"])
def test_course_phrases_in_four_languages_and_never_say_stop(key):
    for lang in ("te", "kn", "hi", "en"):
        assert i18n.VAIDO[key][lang].strip()
    en = i18n.VAIDO[key]["en"].lower()
    assert "stop" not in en and "feel better" not in en and "more" not in en


# ---------------------------------------------------------------- countdown

def test_countdown_card_day_k_of_n_with_each_days_outcome():
    pid = enrol()
    answer(day_call(pid, 2), "1")
    answer(day_call(pid, 3), "2")    # a problem: an alert, but not a missed day
    view = client.get(f"/api/patients/{pid}/courses").json()["courses"][0]
    assert (view["day"], view["of"], view["medicine"]) == (3, 5, "Amoxicillin 500 mg")
    states = {d["day"]: d["state"] for d in view["days"]}
    assert states[2] == "taken" and states[3] == "problem" and states[5] == "pending"
    assert view["missed_days"] == 0 and view["days_left"] == 2
    assert client.get("/api/patients/999999/courses").status_code == 404


# ---------------------------------------------------------------- missed days

def test_two_missed_days_raise_one_missed_doses_alert():
    pid = enrol()
    answer(day_call(pid, 2))          # answered, hung up without pressing 1: missed
    assert not alerts(pid, "missed_doses")
    answer(day_call(pid, 3))
    [a] = alerts(pid, "missed_doses")
    assert "Amoxicillin" in a["transcript"]
    answer(day_call(pid, 4))          # a third missed day does not add a second alert
    assert len(alerts(pid, "missed_doses")) == 1
    assert course(pid)["missed_days"] == 3


def test_no_answer_twice_and_missed_days_share_one_alert():
    pid = enrol()
    miss(day_call(pid, 2))
    miss(day_call(pid, 3))
    kinds = [a["type"] for a in alerts(pid)]
    assert kinds == ["no_answer_twice"]
    assert "missed days on the course" in alerts(pid)[0]["transcript"]
    assert course(pid)["missed_alert_id"] == alerts(pid)[0]["id"]


# ---------------------------------------------------------------- end of course

def test_all_days_confirmed_is_completed_with_a_thank_you_call():
    pid = enrol()
    for k in range(2, 6):
        answer(day_call(pid, k), "1")
    call = after_course(pid)
    assert course(pid)["status"] == "completed"
    assert call["type"] == "course_end" and call["status"] == "ringing"
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    assert a["english"]["say"][1] == "Your 5-day Amoxicillin course has ended. Thank you for confirming your doses every day."
    assert client.post(f"/api/calls/{call['id']}/key", json={"key": "3"}).json()["then"] == "menu"
    assert client.post(f"/api/calls/{call['id']}/key", json={"key": "1"}).json()["then"] == "end"
    assert not alerts(pid)


def test_a_missed_day_makes_it_incomplete_and_the_pharmacist_calls():
    pid = enrol()
    answer(day_call(pid, 2), "1")
    answer(day_call(pid, 3))          # missed
    answer(day_call(pid, 4), "1")
    answer(day_call(pid, 5), "1")
    call = after_course(pid)
    assert course(pid)["status"] == "incomplete"
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    assert a["english"]["say"][1] == "Your pharmacist will call you about your Amoxicillin."
    [al] = alerts(pid, "missed_doses")
    assert al["status"] == "open"


def test_completion_percent_for_the_owner():
    s = client.get("/api/courses/summary", params={"store_id": 2}).json()
    assert s["completed"] >= 1 and s["incomplete"] >= 1
    assert s["completion_pct"] == round(100 * s["completed"] / (s["completed"] + s["incomplete"]))
    assert "completion_pct" in client.get("/api/courses/summary").json()


def test_last_day_call_left_ringing_counts_as_missed_when_the_course_closes():
    pid = enrol()
    for k in (2, 3, 4):
        answer(day_call(pid, k), "1")
    day_call(pid, 5)                  # rings, nobody answers, then the day ends
    after_course(pid)
    co = course(pid)
    assert co["status"] == "incomplete" and co["missed_days"] == 1
    assert alerts(pid, "missed_doses")
