"""Phase 9: the hands-free counter. Mixed-language speech -> draft rows, patient details, commands, consent.

Everything stays a draft: these tests check what lands in the form, never that anything is auto-confirmed.
"""
import os

os.environ["SARVAM_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import vaido_voice as v  # noqa: E402
from backend.main import app  # noqa: E402

client = TestClient(app)


def one(text):
    rows = v.parse_spoken(text)
    assert len(rows) == 1, rows
    r = rows[0]
    return r["name"], r["strength"], f'{r["morning"]}-{r["afternoon"]}-{r["night"]}', r["food_timing"], r["duration_days"]


@pytest.mark.parametrize("text, want", [
    # how prescriptions are written, typed or dictated
    ("Metformin 500 1-0-1 after food", ("Metformin", "500 mg", "1-0-1", "after", None)),
    # English number words, as the browser or Wispr Flow may type them
    ("Metformin five hundred one zero one after food", ("Metformin", "500 mg", "1-0-1", "after", None)),
    ("Dolo six fifty thrice a day after food three days", ("Dolo", "650 mg", "1-1-1", "after", 3)),
    ("Cefixime 200 twice a day after food 7 days", ("Cefixime", "200 mg", "1-0-1", "after", 7)),
    # Telugu mixed in, Telugu script (Sarvam codemix / Wispr Flow)
    ("Metformin 500 1-0-1 after food, రెండు వారాలు", ("Metformin", "500 mg", "1-0-1", "after", 14)),
    ("Amlodipine 5 రాత్రి ఒకటి భోజనం తర్వాత", ("Amlodipine", "5 mg", "0-0-1", "after", None)),
    ("మెట్ఫార్మిన్ 500 ఒకటి సున్నా ఒకటి ఆఫ్టర్ ఫుడ్ 2 వారాలు", ("Metformin", "500 mg", "1-0-1", "after", 14)),
    # Telugu in English letters
    ("Amoxicillin 500 roju moodu saarlu tinna tarvata aidu rojulu", ("Amoxicillin", "500 mg", "1-1-1", "after", 5)),
    # Hindi: romanised and Devanagari ('दो' inside 'दोपहर' must not become a 2)
    ("Amox 500 din mein teen baar khane ke baad paanch din", ("Amox", "500 mg", "1-1-1", "after", 5)),
    ("मेटफॉर्मिन 500 सुबह शाम खाने के बाद", ("Metformin", "500 mg", "1-0-1", "after", None)),
    ("Glimepiride 1 दोपहर खाने से पहले एक महीना", ("Glimepiride", "1 mg", "0-1-0", "before", 30)),
    # Kannada
    ("Telma 40 ಬೆಳಿಗ್ಗೆ ಊಟದ ನಂತರ", ("Telma", "40 mg", "1-0-0", "after", None)),
    # speech engines run the strength and the dose together
    ("Metformin 500101 after food", ("Metformin", "500 mg", "1-0-1", "after", None)),
    ("Metformin 1000 1-0-1 after food", ("Metformin", "1000 mg", "1-0-1", "after", None)),
    # field research: hyphenated number words, meals as times of day
    ("Glycomet 500 one-zero-one after food", ("Glycomet", "500 mg", "1-0-1", "after", None)),
    ("Ecosprin 75 after lunch", ("Ecosprin", "75 mg", "0-1-0", "after", None)),
    ("Thyronorm 50 mcg before breakfast", ("Thyronorm", "50 mcg", "1-0-0", "before", None)),
    ("Atorva 10 after dinner", ("Atorva", "10 mg", "0-0-1", "after", None)),
    # a medicine Vaido doesn't know is still a line when it has prescription notation
    ("Rabeprazole 20 1-0-0 before food 30 days", ("Rabeprazole", "20", "1-0-0", "before", 30)),
])
def test_spoken_lines(text, want):
    assert one(text) == want


def test_one_breath_two_medicines():
    rows = v.parse_spoken("Metformin 500 1-0-1 after food regular Amlodipine 5 night after food regular")
    assert [(r["name"], r["morning"], r["night"], r["is_chronic"]) for r in rows] == [
        ("Metformin", 1, 1, True), ("Amlodipine", 0, 1, True)]


def test_quantity_given_is_kept_but_a_dose_count_is_not():
    rows = v.parse_spoken("Metformin 500 1-0-1 after food regular 60 tablets. Amlodipine 5 2 tablets at night after food")
    assert rows[0]["pack_size"] == 60
    assert rows[1]["pack_size"] is None and rows[1]["night"] == 2


def test_regular_marks_long_term_but_never_an_antibiotic():
    assert v.parse_spoken("Amlodipine 5 0-0-1 after food regular")[0]["is_chronic"] is True
    amox = v.parse_spoken("Amoxicillin 500 1-1-1 after food regular")[0]
    assert amox["is_antibiotic"] and not amox["is_chronic"]   # antibiotics need days, set by the pharmacist


def test_strength_number_is_not_a_duration():
    """'Amox 500 din mein...' is 500 mg three times a day, not 500 days."""
    assert v.parse_spoken("Amox 500 din mein teen baar")[0]["duration_days"] is None


def test_words_that_are_not_medicines_make_no_lines():
    for text in ("Telugu", "doctor Rao", "how many tablets should she take", "hello"):
        assert v.parse_spoken(text) == []


def test_patient_details_with_family():
    r = v.understand("Patient Lakshmamma, phone 98480 22338, Telugu, basic phone, 60 plus, son Suresh 98450 12345")
    assert r["kind"] == "patient"
    assert r["patient"] == {"name": "Lakshmamma", "phone": "9848022338", "language": "te",
                            "has_smartphone": False, "age_band": "60+"}
    assert r["family"] == {"relation": "Son", "name": "Suresh", "phone": "9845012345"}


def test_phone_said_digit_by_digit():
    r = v.understand("patient name is Lakshmamma phone nine eight four eight zero double two three three eight telugu")
    assert r["patient"]["phone"] == "9848022338" and r["patient"]["name"] == "Lakshmamma"


def test_patient_in_telugu_script():
    r = v.understand("పేరు లక్ష్మమ్మ ఫోన్ 98480 22338 తెలుగు")
    assert r["patient"] == {"name": "లక్ష్మమ్మ", "phone": "9848022338", "language": "te"}


def test_medicines_and_patient_in_one_breath():
    r = v.understand("Metformin 500 1-0-1 after food regular patient Ramesh 97420 55501 Kannada")
    assert r["kind"] == "mixed"
    assert r["rows"][0]["name"] == "Metformin"
    assert r["patient"] == {"name": "Ramesh", "phone": "9742055501", "language": "kn"}


def test_language_alone_and_doctor():
    assert v.understand("Telugu")["patient"] == {"language": "te"}
    assert v.understand("doctor Rao")["doctor"] == "Dr. Rao"


@pytest.mark.parametrize("text, cmd", [
    ("confirm", {"name": "confirm"}),
    ("all correct", {"name": "confirm"}),
    ("play in Telugu", {"name": "tell_patient", "language": "te"}),
    ("tell the patient", {"name": "tell_patient"}),
    ("enrol", {"name": "enrol"}),
    ("next patient", {"name": "next_patient"}),
    ("remove line two", {"name": "remove", "line": 2}),
    ("remove the last one", {"name": "remove", "line": -1}),
    ("remove amlodipine", {"name": "remove", "medicine": "amlodipine"}),
    ("read it back", {"name": "readback"}),
    ("stop listening", {"name": "stop_listening"}),
])
def test_commands(text, cmd):
    r = v.understand(text)
    assert r["kind"] == "command" and r["command"] == cmd


def test_a_medicine_line_is_never_mistaken_for_a_command():
    """'play' or 'correct' inside a prescription must not fire a command."""
    assert v.understand("Metformin 500 1-0-1 after food")["kind"] == "medicines"


def test_unknown_is_unknown_not_advice():
    r = v.understand("how many tablets should she take")
    assert r["kind"] == "unknown" and "rows" not in r


@pytest.mark.parametrize("said, answer", [
    ("అవును", "yes"), ("సరే", "yes"), ("haan theek hai", "yes"), ("yes", "yes"), ("ಹೌದು", "yes"),
    ("వద్దు", "no"), ("nahi", "no"), ("no", "no"), ("hmm", None),
])
def test_consent_answer(said, answer):
    r = v.understand(said, "consent")
    assert r["kind"] == "consent" and r["answer"] == answer


def test_readback_is_built_from_the_draft_only():
    rows = v.parse_spoken("Metformin 500 1-0-1 after food regular. Amlodipine 5 రాత్రి ఒకటి regular")
    rb = v.readback(rows, {"name": "Lakshmamma", "phone": "9848022338", "language": "te"},
                    {"name": "Suresh", "relation": "Son", "phone": "9845012345"})
    assert "Line 1: Metformin 500 milligrams, morning and night, after food, long-term." in rb["text"]
    assert "Line 2: Amlodipine 5 milligrams, at night, long-term. Needs before or after food." in rb["text"]
    assert "mobile 9 8 4 8 0, 2 2 3 3 8" in rb["text"] and "Telugu" in rb["text"]
    assert rb["complete"] is False and "Say the missing part" in rb["text"]
    ok = v.readback(v.parse_spoken("Amlodipine 5 0-0-1 after food regular"))
    assert ok["complete"] is True and ok["text"].endswith("Say confirm, or say remove and the line number.")


def test_api_voice_and_readback():
    r = client.post("/api/counter/voice", json={"text": "Metformin 500 1-0-1 after food, రెండు వారాలు"}).json()
    assert r["kind"] == "medicines" and r["rows"][0]["duration_days"] == 14
    c = client.post("/api/counter/voice", json={"text": "అవును", "expect": "consent"}).json()
    assert c == {"kind": "consent", "heard": "అవును", "answer": "yes"}
    rb = client.post("/api/counter/readback", json={"rows": r["rows"]}).json()
    assert rb["complete"] is True and rb["lines"][0] == "1 medicine."


def test_consent_by_voice_keeps_the_patients_words():
    p = client.post("/api/patients", json={"store_id": 1, "name": "Voice Test", "phone": "9000011122",
                                           "language": "te", "age_band": "60+", "has_smartphone": False}).json()
    r = client.post("/api/consents", json={"patient_id": p["id"], "language": "te", "recorded_by": "Ravi",
                                           "purposes": {"reminders": True, "refill_calls": True},
                                           "via": "voice", "heard": "అవును"}).json()
    assert r["via"] == "voice"
    from backend import vaido_api
    row = vaido_api.db.one("SELECT method, evidence FROM consents WHERE id = ?", (r["id"],))
    assert row["method"] == "verbal_at_counter" and '"heard": "అవును"' in row["evidence"]


def test_field_check_counts_fields_said():
    from backend import field_check
    c = field_check.check("Glycomet 500 one-zero-one after food, regular => Glycomet 500 mg 1-0-1 after")
    assert c["kind"] == "medicines" and (c["got"], c["of"]) == (5, 5) and c["want"].startswith("Glycomet")
    c = field_check.check("Amox 500 three times a day 5 days")
    assert (c["got"], c["of"]) == (4, 5)   # food was not said
    assert field_check.check("what is the price")["kind"] == "unknown"
