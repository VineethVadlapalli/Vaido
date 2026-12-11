"""Phase 11: the family voice note (approved by the pharmacist, played on dose-check calls only), the owner's spoken
closing briefing, and the payback card."""
import pytest
from fastapi.testclient import TestClient

from backend import i18n, sarvam_client, vaido_api, vaido_briefing, vaido_voicenote
from backend.main import app

client = TestClient(app)
METFORMIN = {"name": "Metformin", "strength": "500 mg", "morning": 1, "night": 1, "food_timing": "after",
             "is_chronic": True, "pack_size": 60, "unit_price": 2, "confirmed": True}
NOTE_TE = "అమ్మా, నేను సురేష్. మందులు సమయానికి వేసుకో. ఆదివారం ఫోన్ చేస్తాను."
_phone = [9600000000]


def teardown_module():
    client.post("/api/clock", json={"action": "now"})


def enrol(lang="te", family=True, agree=True, relation="son"):
    _phone[0] += 1
    body = {"store_id": 1, "name": "Lakshmamma", "phone": str(_phone[0]), "language": lang}
    if family:
        body["family"] = {"name": "Suresh", "relation": relation, "phone": "9123456780", "language": "te"}
    pid = client.post("/api/patients", json=body).json()["id"]
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    client.post(f"/api/prescriptions/{rx}/confirm", json={"confirmed_by": "Ravi Kumar", "medicines": [METFORMIN]})
    client.post("/api/consents", json={"patient_id": pid, "recorded_by": "Ravi Kumar", "language": lang,
                                       "purposes": {"reminders": True, "refill_calls": True, "family_alerts": agree}})
    assert client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()["ok"]
    return pid


def send_note(pid, text=NOTE_TE, audio=None):
    files = {"audio": ("note.webm", audio, "audio/webm")} if audio else None
    return client.post(f"/api/family/{pid}/voice-note", data={"text": text}, files=files)


def approve(pid, ok=True):
    note = next(n for n in client.get("/api/voice-notes?store_id=1").json()["notes"] if n["patient_id"] == pid)
    return client.post(f"/api/voice-notes/{note['id']}/review", json={"approve": ok, "reviewed_by": "Ravi Kumar"}).json()


def answer(pid, call_type):
    assert client.post("/api/clock", json={"action": "next_call", "call_type": call_type, "patient_id": pid}).status_code == 200
    call = client.get(f"/api/phone/{pid}").json()["call"]
    return call, client.post(f"/api/calls/{call['id']}/answer").json()


# ---------------------------------------------------------------- family voice note

def test_a_note_plays_only_after_the_pharmacist_approves_it():
    pid = enrol()
    r = send_note(pid).json()
    assert r["latest"]["status"] == "pending" and r["playing"] is None
    _, a = answer(pid, "dose_check")
    assert NOTE_TE not in a["say"] and a["voice_note"] is None      # pending: nothing plays
    client.post("/api/clock", json={"action": "now"})
    assert approve(pid)["status"] == "approved"
    call, a = answer(pid, "dose_check")
    assert a["say"][0].startswith("నమస్కారం") and "Sri Venkateswara Medicals" in a["say"][0]   # pharmacy named first
    assert a["say"][1] == "మీ కొడుకు Suresh నుండి ఒక సందేశం:" and a["say"][2] == NOTE_TE
    assert a["english"]["say"][1] == "A message from your son Suresh:"
    assert a["voice_note"]["index"] == 2 and a["voice_note"]["audio_url"] is None
    assert client.get(f"/api/family/{pid}/voice-note").json()["playing"]["text"] == NOTE_TE
    client.post("/api/clock", json={"action": "now"})


@pytest.mark.parametrize("call_type", ["refill_due", "welcome"])
def test_it_never_plays_on_other_calls(call_type):
    pid = enrol()
    send_note(pid)
    approve(pid)
    _, a = answer(pid, call_type)
    assert a["voice_note"] is None and NOTE_TE not in a["say"]
    client.post("/api/clock", json={"action": "now"})


def test_no_note_without_the_patients_agreement_to_share_with_family():
    assert send_note(enrol(agree=False)).status_code == 409
    assert send_note(enrol(family=False)).status_code == 404


def test_rejected_or_deleted_notes_do_not_play():
    pid = enrol()
    send_note(pid)
    assert approve(pid, ok=False)["status"] == "rejected"
    assert client.get(f"/api/family/{pid}/voice-note").json()["playing"] is None
    send_note(pid, "Amma, happy birthday. See you on Sunday.")
    approve(pid)
    assert client.get(f"/api/family/{pid}/voice-note").json()["playing"]["text"].startswith("Amma, happy")
    r = client.delete(f"/api/family/{pid}/voice-note").json()
    assert r["playing"] is None and r["latest"]["status"] == "deleted"


def test_a_new_approved_note_replaces_the_old_one():
    pid = enrol()
    send_note(pid, "First note from Suresh.")
    approve(pid)
    send_note(pid, "Second note from Suresh.")
    assert client.get(f"/api/family/{pid}/voice-note").json()["playing"]["text"] == "First note from Suresh."
    approve(pid)
    assert client.get(f"/api/family/{pid}/voice-note").json()["playing"]["text"] == "Second note from Suresh."


@pytest.mark.parametrize("text, flag", [
    ("Amma, take two tablets tonight", "instruction"),
    ("Amma, you can stop the sugar tablet", "instruction"),
    ("Amma, take 500 mg extra", "instruction"),
    ("అమ్మా, మాత్ర సగం వేసుకో", "instruction"),
    ("Amma, are you feeling dizzy?", "symptom"),
])
def test_instructions_and_symptoms_are_flagged_for_the_pharmacist(text, flag):
    pid = enrol()
    note = send_note(pid, text).json()["latest"]
    assert flag in note["flags"] and note["warnings"]


def test_a_greeting_is_not_flagged():
    pid = enrol()
    assert send_note(pid).json()["latest"]["flags"] == []


def test_a_recording_without_the_key_needs_the_words_typed():
    pid = enrol()
    r = send_note(pid, text="", audio=b"x" * 3000)
    assert r.status_code == 422 and r.json()["error"] == "transcript_needed"


def test_a_recording_is_kept_served_and_deleted(monkeypatch):
    monkeypatch.setattr(sarvam_client, "enabled", lambda: True)
    monkeypatch.setattr(sarvam_client, "stt", lambda *a, **k: {"transcript": NOTE_TE, "language_code": "te-IN"})
    pid = enrol()
    note = send_note(pid, text="", audio=b"webm" * 1000).json()["latest"]
    assert note["text"] == NOTE_TE and note["has_audio"]
    approve(pid)
    assert client.get(note["audio_url"]).content == b"webm" * 1000
    _, a = answer(pid, "dose_check")
    assert a["voice_note"]["audio_url"] == note["audio_url"]
    client.post("/api/clock", json={"action": "now"})
    client.delete(f"/api/family/{pid}/voice-note")
    assert client.get(note["audio_url"]).status_code == 404
    assert not list(vaido_voicenote.audio_dir().glob(f"{note['id']}.*"))


def test_too_long_a_recording_is_refused():
    pid = enrol()
    r = send_note(pid, audio=b"x" * (vaido_voicenote.MAX_AUDIO_BYTES + 1))
    assert r.status_code == 413


def test_the_dose_check_call_with_a_note_stays_within_the_limit():
    assert vaido_voicenote.MAX_CHARS <= 140 and vaido_voicenote.PLAYS_ON == ("dose_check",)


# ---------------------------------------------------------------- owner's closing briefing and payback card

def test_briefing_counts_what_is_waiting_in_the_owners_language():
    pid = enrol(family=False)
    client.post("/api/clock", json={"action": "next_call", "call_type": "dose_check", "patient_id": pid})
    call = client.get(f"/api/phone/{pid}").json()["call"]
    client.post(f"/api/calls/{call['id']}/answer")
    client.post(f"/api/calls/{call['id']}/key", json={"key": "2"})   # a problem: one call-back waiting
    b = client.get("/api/owner/briefing?store_id=1&lang=te").json()
    n = b["numbers"]
    assert n["callbacks"] >= 1
    assert b["lines"][0] == "శుభ సాయంత్రం. Sri Venkateswara Medicals, Nellore కోసం ఈ రోజు Vaido సమాచారం."
    assert b["lines"][1] == f"మీ కాల్ కోసం ఎదురుచూస్తున్న రోగులు: {n['callbacks']}."
    assert b["english"][-1] == "That is all for today. Good night."
    assert not any("Lakshmamma" in line for line in b["lines"] + b["english"])    # numbers only, no patient names
    assert client.get("/api/owner/briefing?lang=xx").status_code == 422
    client.post("/api/clock", json={"action": "now"})


@pytest.mark.parametrize("lang", ["te", "kn", "hi", "en"])
def test_briefing_in_every_language(lang):
    b = client.get(f"/api/owner/briefing?lang={lang}").json()
    assert len(b["lines"]) >= 7 and all(line.strip() for line in b["lines"])


def test_payback_card_uses_the_stated_assumptions():
    s = client.get("/api/owner/summary?store_id=1").json()
    p = s["payback"]
    assert p["plan_rs"] == 699 and p["margin_pct"] == 20 and p["break_even_patients"] == 67
    assert p["margin_rs"] == round(s["metrics"]["refills_kept_month_rs"] * 0.2)
    assert p["net_rs"] == p["margin_rs"] - 699 and "assumptions" in p["assumption"]
    all_stores = client.get("/api/owner/summary").json()["payback"]
    assert all_stores["plan_rs"] == 699 * all_stores["stores"]


def test_new_wording_exists_in_every_language():
    for k in ("brief_open", "brief_callbacks", "brief_to_pack", "brief_to_collect", "brief_due", "brief_kept",
              "brief_lost", "brief_close", "vnote_intro", "vnote_intro_plain", "rel_son", "rel_daughter"):
        for lang in ("te", "hi", "kn", "en"):
            assert i18n.VAIDO[k].get(lang), (k, lang)
    for k in ("vnote_title", "vnote_hint", "vnote_record", "vnote_send", "vnote_pending", "vnote_approved",
              "vnote_rejected", "vnote_delete"):
        for lang in ("te", "hi", "kn", "en"):
            assert i18n.FAMILY_UI[k].get(lang), (k, lang)
    assert vaido_briefing.BREAK_EVEN_PATIENTS == 67
