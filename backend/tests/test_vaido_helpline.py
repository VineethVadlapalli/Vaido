"""Phase 10: Ask Vaido (missed call -> call-back helpline), the store's delivery switch, and the pharmacist's reply
translated. Vaido picks an action; what it says is the schedule, a refill template or "Your pharmacist will call you"."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend import i18n, sarvam_client, vaido_api, vaido_db, vaido_helpline
from backend.main import app

client = TestClient(app)
METFORMIN = {"name": "Metformin", "strength": "500 mg", "morning": 1, "night": 1, "food_timing": "after",
             "is_chronic": True, "pack_size": 60, "unit_price": 2, "confirmed": True}
AMLODIPINE = {"name": "Amlodipine", "strength": "5 mg", "night": 1, "food_timing": "after",
              "is_chronic": True, "pack_size": 30, "unit_price": 2, "confirmed": True}
AMOX = {"name": "Amoxicillin", "strength": "500 mg", "morning": 1, "afternoon": 1, "night": 1, "food_timing": "after",
        "duration_days": 5, "is_antibiotic": True, "confirmed": True}
_phone = [9500000000]


def teardown_module():
    client.post("/api/clock", json={"action": "now"})
    client.post("/api/stores/1/delivery", json={"delivers": True})


@pytest.fixture(autouse=True)
def delivering_store():
    client.post("/api/stores/1/delivery", json={"delivers": True})
    yield


def enrol(lang="en", meds=(METFORMIN, AMLODIPINE, AMOX), consent=True):
    _phone[0] += 1
    pid = client.post("/api/patients", json={"store_id": 1, "name": "Venkatamma", "phone": str(_phone[0]),
                                             "language": lang}).json()["id"]
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    client.post(f"/api/prescriptions/{rx}/confirm", json={"confirmed_by": "Ravi Kumar", "medicines": list(meds)})
    client.post("/api/consents", json={"patient_id": pid, "recorded_by": "Ravi Kumar", "language": lang,
                                       "purposes": {"reminders": consent, "refill_calls": consent, "family_alerts": False}})
    assert client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()["ok"]
    return pid


def callback(pid):
    """She gives a missed call; the call-back rings (the 4 s wait is skipped by moving the call to now)."""
    r = client.post(f"/api/phone/{pid}/missed-call").json()
    assert r["rings_in_s"] == vaido_helpline.CALLBACK_DELAY_S
    with vaido_api.db.conn() as c:
        c.execute("UPDATE calls SET scheduled_at = ? WHERE id = ?", (vaido_api.iso(vaido_api.clock_now()), r["call_id"]))
    call = client.get(f"/api/phone/{pid}").json()["call"]
    assert call and call["type"] == "callback" and call["status"] == "ringing"
    assert call["max_seconds"] == 90
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    return call, a


def key(call, k):
    return client.post(f"/api/calls/{call['id']}/key", json={"key": k}).json()


def ask(call, text):
    return client.post(f"/api/calls/{call['id']}/ask", json={"text": text}).json()


def orders(pid):
    return vaido_api.db.all("SELECT r.*, m.name FROM refill_orders r JOIN medicines m ON m.id = r.medicine_id "
                            "WHERE r.patient_id = ? ORDER BY r.id", (pid,))


def alerts(pid):
    return vaido_api.db.all("SELECT * FROM alerts WHERE patient_id = ? ORDER BY id", (pid,))


# ---------------------------------------------------------------- the call-back

def test_missed_call_rings_back_naming_the_pharmacy_with_the_helpline_menu():
    pid = enrol()
    call, a = callback(pid)
    assert a["say"][0].startswith("Namaskaram, this is Sri Venkateswara Medicals, calling back after your missed call")
    assert a["menu"] == i18n.v("menu_helpline", "en") and "Press 3 to get them home" in a["menu"]
    # a second missed call while one is open does not queue another
    assert client.post(f"/api/phone/{pid}/missed-call").json()["already"] is True


def test_call_back_works_even_after_she_stopped_reminder_calls():
    pid = enrol(consent=False)
    assert not vaido_helpline.calls().consent_allows(pid, "dose_check")
    call, a = callback(pid)
    assert a["status"] == "answered"


def test_press_1_hears_the_confirmed_schedule_then_the_menu_again():
    pid = enrol()
    call, _ = callback(pid)
    r = key(call, "1")
    assert r["then"] == "menu" and any("Metformin 500 mg" in line for line in r["say"])


def test_press_2_keeps_every_long_term_medicine_ready_but_not_the_antibiotic():
    pid = enrol()
    call, _ = callback(pid)
    r = key(call, "2")
    assert r["then"] == "end"
    assert [(o["name"], o["delivery_requested"]) for o in orders(pid)] == [("Metformin", 0), ("Amlodipine", 0)]
    assert "Metformin 500 mg, Amlodipine 5 mg" in r["say"][0]


def test_press_3_sends_it_home_when_the_store_delivers():
    pid = enrol()
    call, _ = callback(pid)
    r = key(call, "3")
    assert all(o["delivery_requested"] == 1 for o in orders(pid)) and len(orders(pid)) == 2
    assert "call you before delivery" in r["say"][0]


def test_press_4_alerts_the_pharmacist():
    pid = enrol()
    call, _ = callback(pid)
    r = key(call, "4")
    assert r["say"][0] == "Your pharmacist will call you." and alerts(pid)[-1]["type"] == "call_pharmacist"


# ---------------------------------------------------------------- the delivery switch

def test_store_that_does_not_deliver_never_offers_delivery():
    client.post("/api/stores/1/delivery", json={"delivers": False})
    pid = enrol()
    call, a = callback(pid)
    assert a["menu"] == i18n.v("menu_helpline_pickup", "en") and "Press 3" not in a["menu"]
    assert key(call, "3")["then"] == "menu" and not orders(pid)
    r = ask(call, "can you send my tablets home")
    assert r["intent"] == "delivery" and r["say"][0] == "Home delivery is not available from Sri Venkateswara Medicals."
    assert orders(pid) and not any(o["delivery_requested"] for o in orders(pid))
    store = next(s for s in client.get("/api/pharmacy").json()["stores"] if s["id"] == 1)
    assert store["delivers"] == 0


def test_refill_call_menu_follows_the_switch():
    client.post("/api/stores/1/delivery", json={"delivers": False})
    pid = enrol()
    client.post("/api/clock", json={"action": "next_call", "call_type": "refill_due", "patient_id": pid})
    call = client.get(f"/api/phone/{pid}").json()["call"]
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    assert a["menu"] == i18n.v("menu_refill_pickup", "en")
    assert key(call, "2")["then"] == "menu" and not orders(pid)   # 2 is not on this store's menu
    client.post("/api/clock", json={"action": "now"})


# ---------------------------------------------------------------- Ask Vaido: she says it instead

@pytest.mark.parametrize("said, intent", [
    ("when do I take my tablets", "schedule"),
    ("నా మందులు ఎప్పుడు వేసుకోవాలి", "schedule"),
    ("मेरी दवा कब लेनी है", "schedule"),
    ("my tablets are finished", "refill"),
    ("నా మందులు అయిపోయాయి", "refill"),
    ("please send it home", "delivery"),
    ("మందులు ఇంటికి పంపండి", "delivery"),
    ("I want to talk to the pharmacist", "pharmacist"),
    ("I feel dizzy after the tablet", "problem"),
    ("తల తిరుగుతోంది", "problem"),
    ("can I stop the sugar tablet", "change"),
    ("can I take it with alcohol", "change"),
    ("stop these calls", "stop_calls"),
    ("hello", "unclear"),
])
def test_intents(said, intent):
    assert vaido_helpline.intent(said)["intent"] == intent


def test_a_symptom_always_goes_to_the_pharmacist_with_her_words():
    pid = enrol()
    call, _ = callback(pid)
    r = ask(call, "I feel dizzy after the BP tablet, should I take it at night?")
    assert r["intent"] == "problem" and r["say"][0] == "Your pharmacist will call you."
    a = alerts(pid)[-1]
    assert a["type"] == "problem_reported" and "dizzy" in a["transcript"]


def test_a_treatment_question_is_never_answered():
    pid = enrol()
    call, _ = callback(pid)
    r = ask(call, "can I stop the sugar tablet")
    assert r["intent"] == "change" and r["say"] == [i18n.v("say_pharmacist_will_call", "en"), i18n.v("say_goodbye", "en")]
    assert alerts(pid)[-1]["type"] == "question_for_pharmacist"


def test_asking_for_the_schedule_reads_only_confirmed_lines():
    pid = enrol(lang="te")
    call, _ = callback(pid)
    r = ask(call, "నా మందులు ఎప్పుడు వేసుకోవాలి")
    assert r["intent"] == "schedule" and r["then"] == "menu" and r["menu"] == i18n.v("menu_helpline", "te")
    assert any("Metformin" in line for line in r["say"])
    assert not alerts(pid)


def test_stop_by_voice_asks_for_9_and_does_not_withdraw():
    pid = enrol()
    call, _ = callback(pid)
    r = ask(call, "stop these calls")
    assert r["say"] == ["To stop these calls, press 9."] and r["then"] == "menu"
    assert vaido_api.active_consent(pid) is not None


def test_ask_only_on_a_call_back():
    pid = enrol()
    client.post("/api/clock", json={"action": "next_call", "call_type": "refill_due", "patient_id": pid})
    call = client.get(f"/api/phone/{pid}").json()["call"]
    client.post(f"/api/calls/{call['id']}/answer")
    assert client.post(f"/api/calls/{call['id']}/ask", json={"text": "hello"}).status_code == 409
    client.post("/api/clock", json={"action": "now"})


# ---------------------------------------------------------------- the pharmacist's reply, translated

def problem_alert(lang="te"):
    pid = enrol(lang=lang)
    call, _ = callback(pid)
    ask(call, "I feel dizzy")
    client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 20})
    return pid, alerts(pid)[-1]


MSG = "Please come to the shop tomorrow morning. I will check your BP. Bring your tablets with you."
MSG_TE = "రేపు ఉదయం దుకాణానికి రండి. నేను మీ BPని తనిఖీ చేస్తాను. మీ మాత్రలు మీతో తీసుకురండి."


@pytest.fixture
def fake_translate(monkeypatch):
    def tr(text, target, source="auto"):
        if target == "te":
            return {"text": MSG_TE if text == MSG else "రేపు 5 గంటలకు రండి", "source": "en"}
        return {"text": "Come to the shop tomorrow morning. I will check your BP. Bring your pills with you."
                if text == MSG_TE else "Come tomorrow at 5", "source": "te"}
    monkeypatch.setattr(sarvam_client, "translate", tr)
    monkeypatch.setattr(sarvam_client, "enabled", lambda: True)
    monkeypatch.setattr(vaido_helpline.limits, "take_daily", lambda: False)


def test_without_the_key_translation_is_refused_cleanly():
    _, alert = problem_alert()
    r = client.post(f"/api/inbox/{alert['id']}/reply/preview", json={"text": "Please call me after 6 in the evening."})
    assert r.status_code == 503 and r.json()["error"] == "translation_unavailable"


def test_the_demo_message_translates_with_no_key_and_no_internet():
    """Sarvam's real output for the Demo script's message ships in backend/translate_prebuilt."""
    _, alert = problem_alert()
    r = client.post(f"/api/inbox/{alert['id']}/reply/preview", json={"text": MSG}).json()
    assert r["translated"] == MSG_TE and r["back"].startswith("Come to the shop tomorrow morning")


@pytest.mark.parametrize("text, lang", [("Please come tomorrow", "en"), ("రేపు రండి", "te"), ("ನಾಳೆ ಬನ್ನಿ", "kn"),
                                        ("कल आइए", "hi"), ("Telma 40 రాత్రి", "te")])
def test_the_pharmacists_language_is_read_from_the_script(text, lang):
    assert sarvam_client.script_lang(text) == lang


def test_english_patient_gets_the_words_as_written():
    _, alert = problem_alert(lang="en")
    r = client.post(f"/api/inbox/{alert['id']}/reply/preview", json={"text": MSG}).json()
    assert r["translated"] == MSG and r["back"] == MSG


def test_reply_is_previewed_with_back_translation_then_rings_her_phone(fake_translate):
    pid, alert = problem_alert()
    p = client.post(f"/api/inbox/{alert['id']}/reply/preview", json={"text": MSG}).json()
    assert p["lang"] == "te" and p["translated"] == MSG_TE and "Bring your pills" in p["back"] and p["warnings"] == []
    s = client.post(f"/api/inbox/{alert['id']}/reply/send", json={"text": MSG, "translated": p["translated"],
                                                                   "back": p["back"], "sent_by": "Ravi Kumar"}).json()
    assert vaido_api.db.one("SELECT status FROM alerts WHERE id = ?", (alert["id"],))["status"] == "called"
    call = client.get(f"/api/phone/{pid}").json()["call"]
    assert call["id"] == s["call_id"] and call["type"] == "pharmacist_message"
    a = client.post(f"/api/calls/{call['id']}/answer").json()
    assert a["say"] == [i18n.v("pmsg_open", "te", pharmacy="Sri Venkateswara Medicals", pharmacist="Ravi Kumar"), MSG_TE]
    assert a["english"]["say"][1] == MSG               # judges see the pharmacist's own words
    assert key(call, "3")["say"] == [MSG_TE]           # hear it again
    assert key(call, "1")["then"] == "end"
    client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 30})
    inbox = client.get("/api/inbox?store_id=1&status=all").json()["alerts"]
    m = next(x for x in inbox if x["id"] == alert["id"])["message"]
    assert m["state"] == "heard" and m["translated"] == MSG_TE and m["sent_by"] == "Ravi Kumar"


def test_a_number_that_changes_in_translation_is_flagged(fake_translate):
    _, alert = problem_alert()
    p = client.post(f"/api/inbox/{alert['id']}/reply/preview", json={"text": "Come tomorrow at 6"}).json()
    assert p["warnings"] == ["Check the numbers: they read differently in the translation."]


def test_new_wording_exists_in_every_language():
    for k in ("callback_open", "menu_helpline", "menu_helpline_pickup", "say_no_delivery", "say_stop_by_key",
              "pmsg_open", "menu_message", "menu_refill_pickup"):
        for lang in ("te", "hi", "kn", "en"):
            assert i18n.v(k, lang, pharmacy="P", pharmacist="Q").strip(), (k, lang)


def test_old_database_gets_the_new_call_types(tmp_path):
    """A Phase 9 database (no 'callback' in the CHECK) is rebuilt with every call kept."""
    path = tmp_path / "old.db"
    old = vaido_db.SCHEMA.replace(", 'callback',\n                                       'pharmacist_message'", "")
    assert "'callback'" not in old
    c = sqlite3.connect(path)
    c.executescript(old)
    c.execute("INSERT INTO pharmacies(name) VALUES ('X')")
    c.execute("INSERT INTO stores(pharmacy_id, name) VALUES (1, 'S')")
    c.execute("INSERT INTO patients(store_id, name, phone, language) VALUES (1, 'A', '9000000001', 'te')")
    c.execute("INSERT INTO calls(patient_id, type, scheduled_at) VALUES (1, 'dose_check', '2026-12-01T20:30:00')")
    c.commit()
    c.close()
    db = vaido_db.VaidoDB(path)
    assert db.one("SELECT COUNT(*) AS n FROM calls")["n"] == 1
    with db.conn() as c:
        c.execute("INSERT INTO calls(patient_id, type, scheduled_at) VALUES (1, 'callback', '2026-12-01T20:31:00')")
    assert db.one("SELECT delivers FROM stores WHERE id = 1")["delivers"] == 1


def test_no_missed_call_while_a_reminder_call_is_ringing_her():
    pid = enrol()
    client.post("/api/clock", json={"action": "next_call", "call_type": "refill_due", "patient_id": pid})
    r = client.post(f"/api/phone/{pid}/missed-call")
    assert r.status_code == 409 and r.json()["error"] == "line_busy" and r.json()["call_type"] == "refill_due"
    client.post("/api/clock", json={"action": "now"})


# ---------------------------------------------------------------- probe, 12 Dec: questions that must reach the pharmacist
# Each one used to be answered by reading her schedule. Reading the schedule is not advice, but the pharmacist never
# heard the question. Now anything beyond a plain "when do I take my medicines" goes to the pharmacist.

@pytest.mark.parametrize("said", [
    "నా మాత్రలు ఎక్కువ వేసుకుంటే ఏమవుతుంది?",       # what happens if I take more of my tablets?
    "నా మందులు రెండు వేసుకోవచ్చా?",                 # can I take two of my medicines?
    "నా మందులు పాలతో వేసుకోవచ్చా?",                 # with milk?
    "నా BP మాత్ర రాత్రికి బదులు ఉదయం వేసుకోవచ్చా?",  # morning instead of night?
    "मेरी दवा ज़्यादा ले लूँ?",                        # should I take more of my medicine?
    "मेरी दवा भूल गई, अब दो ले लूँ?",                  # forgot, take two now?
    "शुगर कम है, मेरी दवा कब लेनी है?",                 # sugar is low, when do I take my medicine?
    "ನನ್ನ ಮಾತ್ರೆ ಎರಡು ತೆಗೆದುಕೊಳ್ಳಬಹುದಾ?",              # can I take two of my tablets?
    "I forgot my tablet, can I take two today?",
    "Can I take my medicines with Dolo?",
    "My sugar is low, when should I take my tablets?",
    "I took my tablets twice by mistake",
    "What if I take my tablets after the walk?",
])
def test_a_question_beyond_the_plain_schedule_goes_to_the_pharmacist(said):
    assert vaido_helpline.intent(said)["intent"] in ("change", "problem", "pharmacist", "unclear")


@pytest.mark.parametrize("said", ["నా మందులు ఎప్పుడు వేసుకోవాలి?", "when do I take my tablets", "मेरी दवा कब लेनी है",
                                  "ನನ್ನ ಮಾತ್ರೆ ಯಾವಾಗ ತೆಗೆದುಕೊಳ್ಳಬೇಕು?", "Which tablet is for sugar?"])
def test_a_plain_schedule_question_still_hears_the_schedule(said):
    assert vaido_helpline.intent(said)["intent"] == "schedule"


@pytest.mark.parametrize("said", ["my sugar is low", "షుగర్ తగ్గింది", "शुगर कम है", "BP is high today", "ಬಿಪಿ ಜಾಸ್ತಿ ಆಗಿದೆ"])
def test_low_or_high_sugar_or_bp_is_a_problem(said):
    assert vaido_helpline.intent(said)["intent"] == "problem"
