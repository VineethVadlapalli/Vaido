"""The welcome call asks the patient's own consent first (1 agree, 2 hear again, 9 stop), then the standard menu:
1 tablets, 2 call times, 3 refills, 4 pharmacist, 0 repeat, 9 stop. Any other key: a polite list of the choices."""
import pytest
from fastapi.testclient import TestClient

from backend import i18n, vaido_api, vaido_calls
from backend.main import app
from backend.tests.test_vaido_calls import enrol, ring_next

client = TestClient(app)


def teardown_module():
    client.post("/api/clock", json={"action": "now"})


def welcome(lang="te"):
    pid = enrol(lang=lang)
    call = ring_next(pid)
    assert call["type"] == "welcome"
    r = client.post(f"/api/calls/{call['id']}/answer").json()
    return pid, call["id"], r


def key(cid, k):
    r = client.post(f"/api/calls/{cid}/key", json={"key": k})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("lang", ["te", "kn", "hi", "en"])
def test_welcome_asks_consent_before_anything_else(lang):
    pid, cid, r = welcome(lang)
    assert r["say"][1] == i18n.v("welcome_consent_ask", lang) and r["menu"] == i18n.v("menu_consent", lang)
    assert r["max_seconds"] == vaido_calls.WELCOME_MAX_SECONDS
    assert not vaido_calls.patient_confirmed(pid)


def test_before_consent_only_1_2_9_work_and_tablets_stay_unread():
    pid, cid, _ = welcome("en")
    r = key(cid, "5")
    assert r["say"] == [i18n.v("say_not_a_choice", "en")] and r["menu"] == i18n.v("menu_consent", "en")
    r = key(cid, "2")
    assert r["say"] == [i18n.v("welcome_consent_ask", "en")]
    r = key(cid, "3")                                  # not "refills" yet: nothing is explained before consent
    assert r["say"] == [i18n.v("say_not_a_choice", "en")]


def test_press_1_records_the_patients_own_consent_then_the_full_menu():
    pid, cid, _ = welcome("en")
    r = key(cid, "1")
    assert r["say"] == [i18n.v("say_consent_thanks", "en")] and r["menu"] == i18n.v("menu_welcome", "en")
    c = vaido_api.active_consent(pid)
    assert vaido_calls.patient_confirmed(pid) and c["method"] == "keypress" and c["purposes"]["reminders"] is True
    tablets = key(cid, "1")
    assert any("Metformin" in s for s in tablets["say"]) and tablets["then"] == "menu"
    assert "Every call comes from" in key(cid, "2")["say"][0]
    refill = key(cid, "3")["say"]
    assert any("Metformin" in s for s in refill) and refill[-1].startswith("When a medicine is about to finish")
    assert key(cid, "0") == {"key": "0", "say": [], "then": "menu", "lang": "en", "menu": i18n.v("menu_welcome", "en")}
    other = key(cid, "7")
    assert other["say"] == [i18n.v("say_invalid_key", "en")] and other["then"] == "menu"
    assert key(cid, "#")["say"] == [i18n.v("say_invalid_key", "en")]


def test_press_4_asks_the_pharmacist_to_call_and_takes_a_message():
    pid, cid, _ = welcome("en")
    key(cid, "1")
    r = key(cid, "4")
    assert r["say"] == [i18n.v("say_pharmacist_will_call", "en")] and r["then"] == "reply"
    key(cid, "4")                                      # pressed twice: still one alert
    alerts = vaido_api.db.all("SELECT * FROM alerts WHERE call_id = ?", (cid,))
    assert len(alerts) == 1 and alerts[0]["type"] == "question_for_pharmacist"


def test_press_9_on_the_welcome_call_stops_everything():
    pid, cid, _ = welcome("te")
    r = key(cid, "9")
    assert r["then"] == "end" and vaido_api.active_consent(pid) is None


def test_other_calls_also_answer_an_unknown_key_politely():
    from backend.tests.test_vaido_calls import answered_dose_check
    pid = enrol(lang="en")
    call = answered_dose_check(pid)
    r = key(call["id"], "6")
    assert r["say"] == [i18n.v("say_not_a_choice", "en")] and r["menu"] == i18n.v("menu_dose", "en")
