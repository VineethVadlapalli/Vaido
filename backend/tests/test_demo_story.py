"""Phase 8: demo data, the simulated pharmacy, and the 10-step finale story end to end."""
import json
from datetime import timedelta

from fastapi.testclient import TestClient

from backend import privacy, seed_demo, vaido_api, vaido_calls, vaido_owner
from backend.cache_demo_audio import run_story
from backend.main import app

client = TestClient(app)


def teardown_module():
    seed_demo.reset()  # the next test modules start from an empty pharmacy at real time


def test_seed_builds_a_believable_demo_pharmacy():
    out = client.post("/api/demo/seed").json()
    assert out["patients"] >= 120
    db = vaido_api.db
    assert db.one("SELECT COUNT(*) AS n FROM patients WHERE is_demo = 0")["n"] == 0  # all of it is demo data
    assert client.get("/api/pharmacy").json()["demo_data"] is True
    stores = {r["store_id"] for r in db.all("SELECT DISTINCT store_id FROM patients")}
    assert stores == {1, 2, 3}
    langs = {r["language"] for r in db.all("SELECT DISTINCT language FROM patients")}
    assert {"te", "kn", "hi"} <= langs
    m = client.get("/api/owner/summary").json()["metrics"]
    assert 70 <= m["answer_rate"] <= 95
    assert 75 <= m["consent_rate"] <= 100
    assert m["refills_kept"] > 50 and m["refills_lost"] > 0 and m["refills_kept_rs"] > m["refills_lost_rs"]
    assert m["courses"]["completion_pct"] and 60 <= m["courses"]["completion_pct"] <= 100
    assert 12 <= m["avg_enrol_seconds"] <= 30
    # simulated patients never have a call waiting to ring on the demo phone
    assert not db.one("SELECT COUNT(*) AS n FROM calls c JOIN patients p ON p.id = c.patient_id "
                      "WHERE p.is_demo = 2 AND c.status IN ('scheduled', 'ringing')")["n"]


def test_story_patients_and_bill_phones():
    client.post("/api/demo/seed")
    s = client.get("/api/demo/story").json()
    lak = s["lakshmamma"]
    assert lak["name"] == "Lakshmamma" and lak["language"] == "te" and not lak["enrolled"]
    assert lak["family"]["relation"].startswith("Son")
    db = vaido_api.db
    ramesh = db.one("SELECT * FROM patients WHERE id = ?", (s["ramesh_id"],))
    assert ramesh["language"] == "kn" and ramesh["has_smartphone"] == 1
    sunita = db.one("SELECT * FROM patients WHERE name LIKE 'Sunita%'")
    assert sunita["language"] == "hi"
    assert db.one("SELECT m.name FROM medicines m JOIN prescriptions r ON r.id = m.prescription_id "
                  "WHERE r.patient_id = ?", (sunita["id"],))["name"] == "Levothyroxine"
    for phone in ("+919440011223", "+919000012345"):  # sample bill lines match a real enrolled patient
        assert db.one("SELECT 1 AS x FROM patients WHERE phone_hash = ? AND enrolled_at IS NOT NULL",
                      (privacy.phone_hash(phone),))
    # Ramesh waits at Start: no call of his rings while earlier steps jump the clock
    assert not db.one("SELECT COUNT(*) AS n FROM calls WHERE patient_id = ? AND status = 'scheduled'",
                      (s["ramesh_id"],))["n"]


def test_simulated_pharmacy_keeps_living_when_the_clock_moves():
    client.post("/api/demo/seed")
    before = vaido_owner.metrics(None, vaido_api.clock_today())
    client.post("/api/clock", json={"action": "days", "days": 14})
    after = vaido_owner.metrics(None, vaido_api.clock_today())
    assert after["refills_kept"] > before["refills_kept"]
    assert after["calls_answered"] > before["calls_answered"]
    # and it is idempotent: ticking again at the same time writes nothing new
    n = vaido_api.db.one("SELECT COUNT(*) AS n FROM calls")["n"]
    vaido_calls.tick()
    vaido_calls.tick(vaido_api.clock_now() + timedelta(minutes=5))
    assert vaido_api.db.one("SELECT COUNT(*) AS n FROM calls")["n"] == n
    assert not vaido_api.db.one("SELECT COUNT(*) AS n FROM alerts a JOIN patients p ON p.id = a.patient_id "
                                "WHERE p.is_demo = 2 AND a.type = 'no_answer_twice'")["n"]


def test_the_whole_finale_story_runs_end_to_end():
    out = run_story(client)
    c = out["checks"]
    assert c["enrolled"]
    # Phase 10: Ask Vaido on her call-back, and the pharmacist's reply in Telugu
    assert c["ask_type"] == "callback" and c["ask_intent"] == "schedule"
    assert c["reply_type"] == "pharmacist_message"
    assert "రేపు ఉదయం" in c["reply_translated"] and "tomorrow morning" in c["reply_back"]
    # Phase 11: her son's note, approved, plays on the dose-check call; the owner hears the closing briefing
    assert c["note_flags"] == [] and c["note_status"] == "approved" and c["note_played"]
    assert len(c["briefing"]) >= 7 and c["briefing"][-1] == "ఈ రోజుకు ఇంతే. శుభ రాత్రి."
    assert c["payback"]["plan_per_store_rs"] == 699 and c["payback"]["margin_rs"] == round(c["payback"]["kept_month_rs"] * 0.2)
    assert c["step3_type"] == "dose_check"            # +1 day: the day-after check
    assert c["step4_alert"] and c["step4_category"] == "side_effect_or_problem"
    assert c["step5_order"]
    assert c["step6_type"] == "refill_ready"
    assert c["step7"] == "collected"
    assert c["step8_type"] == "antibiotic_last_days"
    assert c["step9_family"]
    assert c["step10_headline"] > 0
    # Phase 9: the counter is driven by voice; what the pharmacist says becomes the same prescription as the story
    assert c["voice_rows"] == [("Metformin", "500 mg", 1, 0, 1, "after", True, None),
                               ("Amlodipine", "5 mg", 0, 0, 1, "after", True, 60)]
    assert c["voice_patient"] == {"name": "Lakshmamma", "phone": "9848022338", "language": "te",
                                  "has_smartphone": False, "age_band": "60+"}
    assert c["voice_command"] == {"name": "confirm"} and c["voice_consent"] == "yes"
    langs = {lang for _, lang in out["spoken"]}
    assert langs == {"te", "kn", "en"}   # English: Vaido talking to the pharmacist
    text = " ".join(t for t, _ in out["spoken"])
    assert "Ravi Kumar" in text and "Sri Venkateswara Medicals" in text
    # the medical-advice rules hold in everything the story says
    for banned in ("stop taking", "take more", "double", "interaction", "you have diabetes"):
        assert banned not in text.lower()


def test_chronic_patients_get_a_check_the_day_after_enrolment():
    from datetime import date
    meds = [{"morning": 1, "afternoon": 0, "night": 1, "is_antibiotic": 0, "is_chronic": 1, "duration_days": None}]
    start = date(2027, 1, 4)
    times = vaido_api.plan_dose_checks(meds, start, vaido_api.at(start, "12:00"))
    assert times[0].date() == start + timedelta(days=1)
    assert times[1].date() == start + timedelta(days=7)


def test_seed_cli_and_cache_command_exist():
    import backend.cache_demo_audio as cache
    import backend.seed_demo as seed
    assert callable(seed.main) and callable(cache.main)
    assert "--dry-run" in open(cache.__file__).read()
    assert json.dumps(seed.LAKSHMAMMA_RX)  # the counter form is filled from this, it must be plain data


def test_demo_lines_match_the_screens():
    """The cache script pre-records Vaido's replies; they must be the sentences the screens actually say."""
    from pathlib import Path
    from backend import cache_demo_audio as cda
    root = Path(__file__).resolve().parents[2] / "frontend" / "screens"
    demo, counter = (root / "demo.js").read_text(), (root / "counter.js").read_text()
    for line in cda.COUNTER_SAYS:
        assert f"'{line}'" in demo, line
    assert f"PATIENT_SAYS = '{cda.PATIENT_SAYS}'" in demo
    assert f"ASK_TE = '{cda.ASK_TE}'" in demo and f"PHARMACIST_REPLY = '{cda.PHARMACIST_REPLY}'" in demo
    assert f"NOTE_TE = '{cda.NOTE_TE}'" in demo
    for frag in ("Now the patient: name, mobile and language.", "'Consent recorded.'", "Say enrol.",
                 "The welcome call is booked", "Say next patient.", "Say tell the patient.",
                 "Confirmed ${ready.length} line${ready.length > 1 ? 's' : ''}. "):
        assert frag in counter, frag
