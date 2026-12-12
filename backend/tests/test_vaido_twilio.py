"""Real phone calls (CALL_PROVIDER=twilio): only allowlisted numbers are dialled, every webhook must be signed by
Twilio, and the real line runs the same safety rules as the on-screen phone. Twilio itself is faked here."""
import base64
import hashlib
import hmac

import pytest
from fastapi.testclient import TestClient

from backend import i18n, vaido_api, vaido_twilio
from backend.main import app

client = TestClient(app)
BASE = "https://vaido.test"
TOKEN = "test-token"
METFORMIN = {"name": "Metformin", "strength": "500 mg", "morning": 1, "night": 1, "food_timing": "after",
             "is_chronic": True, "pack_size": 60, "unit_price": 2, "confirmed": True}
_phone = [9811100000]


def teardown_module():
    client.post("/api/clock", json={"action": "now"})


class FakeResp:
    def __init__(self, code=201, body=None):
        self.status_code, self.body = code, body or {}

    def json(self):
        return self.body


@pytest.fixture
def line(monkeypatch):
    """A configured Twilio line; returns the list of calls placed through the (fake) Twilio REST API."""
    for k, v in {"CALL_PROVIDER": "twilio", "TWILIO_ACCOUNT_SID": "ACtest", "TWILIO_AUTH_TOKEN": TOKEN,
                 "TWILIO_FROM_NUMBER": "+15550001111", "PUBLIC_BASE_URL": BASE}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(vaido_twilio.sarvam, "enabled", lambda: False)
    vaido_twilio._quota.clear()
    placed = []

    def fake_post(url, data=None, auth=None, timeout=None):
        placed.append({"url": url, "data": data, "auth": auth})
        return FakeResp(201, {"sid": "CA123"})
    monkeypatch.setattr(vaido_twilio.httpx, "post", fake_post)
    return placed


def enrol(monkeypatch, allow=True, lang="te"):
    _phone[0] += 1
    phone = str(_phone[0])
    monkeypatch.setenv("REAL_CALL_NUMBERS", f"+91 {phone}" if allow else "9999999999")
    pid = client.post("/api/patients", json={"store_id": 1, "name": "Tester", "phone": phone, "language": lang}).json()["id"]
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    client.post(f"/api/prescriptions/{rx}/confirm", json={"confirmed_by": "Ravi Kumar", "medicines": [METFORMIN]})
    client.post("/api/consents", json={"patient_id": pid, "recorded_by": "Ravi Kumar", "language": lang,
                                       "purposes": {"reminders": True, "refill_calls": True, "family_alerts": False}})
    assert client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()["ok"]
    return pid, phone


def ring(pid, call_type="dose_check"):
    assert client.post("/api/clock", json={"action": "next_call", "call_type": call_type, "patient_id": pid}).status_code == 200
    return client.get(f"/api/phone/{pid}").json()["call"]


def signed(path, data, token=TOKEN):
    payload = BASE + path + "".join(k + data[k] for k in sorted(data))
    sig = base64.b64encode(hmac.new(token.encode(), payload.encode(), hashlib.sha1).digest()).decode()
    return client.post(path, data=data, headers={"X-Twilio-Signature": sig})


def alert_for(call_id):
    return vaido_api.db.one("SELECT type, transcript FROM alerts WHERE call_id = ?", (call_id,))


# ---------------------------------------------------------------- who gets dialled

def test_a_number_not_on_the_allowlist_is_never_dialled(line, monkeypatch):
    pid, _ = enrol(monkeypatch, allow=False)
    call = ring(pid)
    assert line == [] and call["real_phone"] is False and call["status"] == "ringing"   # on screen only


def test_an_allowlisted_number_rings_the_real_phone(line, monkeypatch):
    pid, phone = enrol(monkeypatch)
    call = ring(pid)
    assert len(line) == 1 and call["real_phone"] is True
    sent = line[0]["data"]
    assert sent["To"] == "+91" + phone and sent["From"] == "+15550001111"
    assert sent["Url"] == f"{BASE}/api/twilio/{call['id']}/answer?t={vaido_twilio.call_code(call['id'])}"
    assert sent["StatusCallback"] == f"{BASE}/api/twilio/{call['id']}/status?t={vaido_twilio.call_code(call['id'])}"
    assert sent["TimeLimit"] == "45"                                  # a reminder call ends within 45 s
    assert line[0]["auth"] == ("ACtest", TOKEN)


def test_without_credentials_nothing_is_dialled(line, monkeypatch):
    monkeypatch.delenv("TWILIO_AUTH_TOKEN")
    pid, _ = enrol(monkeypatch)
    assert ring(pid)["real_phone"] is False and line == []


def test_one_number_gets_a_limited_number_of_real_calls_a_day(monkeypatch):
    monkeypatch.setenv("REAL_CALLS_PER_NUMBER_PER_DAY", "2")
    vaido_twilio._quota.clear()
    assert [vaido_twilio.take_quota("+91 98111 00999") for _ in range(3)] == [True, True, False]


def test_a_twilio_error_leaves_the_call_on_screen(line, monkeypatch):
    monkeypatch.setattr(vaido_twilio.httpx, "post", lambda *a, **k: FakeResp(400, {"code": 21215}))
    pid, _ = enrol(monkeypatch)
    call = ring(pid)
    assert call["real_phone"] is False and call["status"] == "ringing"
    assert vaido_twilio.status["last_error"] == "twilio_400_21215"


# ---------------------------------------------------------------- webhooks

def test_webhooks_without_a_valid_twilio_signature_are_refused(line, monkeypatch):
    pid, _ = enrol(monkeypatch)
    call = ring(pid)
    path = f"/api/twilio/{call['id']}/answer"
    assert client.post(path, data={"CallStatus": "in-progress"}).status_code == 403
    assert signed(path, {"CallStatus": "in-progress"}, token="wrong").status_code == 403
    assert signed(f"/api/twilio/{call['id']}/key", {"Digits": "2"}, token="wrong").status_code == 403
    assert vaido_api.db.one("SELECT status FROM calls WHERE id = ?", (call["id"],))["status"] == "ringing"


def test_a_problem_on_the_real_line_reaches_the_pharmacist(line, monkeypatch):
    monkeypatch.setattr(vaido_twilio, "audio_for", lambda text, lang: "a" * 32)
    monkeypatch.setattr(vaido_twilio, "transcribe", lambda url, lang: "బీపీ మాత్ర వేసుకున్న తర్వాత తల తిరుగుతోంది")
    pid, _ = enrol(monkeypatch)
    cid = ring(pid)["id"]
    r = signed(f"/api/twilio/{cid}/answer", {"CallStatus": "in-progress"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    assert f'action="{BASE}/api/twilio/{cid}/key?t={vaido_twilio.call_code(cid)}"' in r.text and f"<Play>{BASE}/api/twilio/audio/{'a' * 32}.mp3</Play>" in r.text
    r = signed(f"/api/twilio/{cid}/key", {"Digits": "2"})
    assert "<Record" in r.text and f'action="{BASE}/api/twilio/{cid}/recorded?t={vaido_twilio.call_code(cid)}"' in r.text
    assert alert_for(cid)["type"] == "problem_reported"
    r = signed(f"/api/twilio/{cid}/recorded", {"RecordingUrl": "https://api.twilio.com/x/Recordings/RE1",
                                               "RecordingDuration": "4"})
    assert r.status_code == 200 and "<Hangup/>" in r.text
    assert "తల తిరుగుతోంది" in alert_for(cid)["transcript"]
    signed(f"/api/twilio/{cid}/status", {"CallStatus": "completed", "CallDuration": "38"})
    row = vaido_api.db.one("SELECT status, duration_s FROM calls WHERE id = ?", (cid,))
    assert row["status"] == "completed" and row["duration_s"] == 38


def test_a_message_we_could_not_hear_still_goes_to_the_pharmacist(line, monkeypatch):
    monkeypatch.setattr(vaido_twilio, "transcribe", lambda url, lang: None)
    pid, _ = enrol(monkeypatch)
    cid = ring(pid)["id"]
    signed(f"/api/twilio/{cid}/answer", {})
    signed(f"/api/twilio/{cid}/key", {"Digits": "1"})                 # "I took it", then a voice message
    r = signed(f"/api/twilio/{cid}/recorded", {"RecordingUrl": "https://api.twilio.com/x/Recordings/RE2",
                                               "RecordingDuration": "5"})
    assert alert_for(cid)["transcript"] == vaido_twilio.UNHEARD
    line_te = i18n.v("say_pharmacist_will_call", "te")
    assert vaido_twilio.sarvam.audio_key(line_te, "te") in r.text or line_te in r.text   # Sarvam audio, or Say


def test_pressing_9_on_the_real_line_withdraws_consent(line, monkeypatch):
    pid, _ = enrol(monkeypatch)
    cid = ring(pid)["id"]
    signed(f"/api/twilio/{cid}/answer", {})
    r = signed(f"/api/twilio/{cid}/key", {"Digits": "9"})
    assert "<Hangup/>" in r.text and "<Gather" not in r.text
    assert vaido_api.active_consent(pid) is None


def test_no_answer_on_the_real_phone_is_recorded(line, monkeypatch):
    pid, _ = enrol(monkeypatch)
    cid = ring(pid)["id"]
    signed(f"/api/twilio/{cid}/status", {"CallStatus": "no-answer", "CallDuration": "0"})
    assert vaido_api.db.one("SELECT status FROM calls WHERE id = ?", (cid,))["status"] == "no_answer"


def test_a_closed_call_answered_late_just_hangs_up(line, monkeypatch):
    pid, _ = enrol(monkeypatch)
    cid = ring(pid)["id"]
    signed(f"/api/twilio/{cid}/status", {"CallStatus": "no-answer"})
    r = signed(f"/api/twilio/{cid}/answer", {})
    assert r.status_code == 200 and "<Hangup/>" in r.text and "<Gather" not in r.text


# ---------------------------------------------------------------- audio and status

def test_audio_is_served_only_for_a_valid_key(monkeypatch):
    monkeypatch.setattr(vaido_twilio.sarvam, "audio_by_key", lambda k: base64.b64encode(b"ID3-audio").decode())
    r = client.get(f"/api/twilio/audio/{'b' * 32}.mp3")
    assert r.status_code == 200 and r.content == b"ID3-audio" and r.headers["content-type"] == "audio/mpeg"
    assert client.get("/api/twilio/audio/..%2F..%2Fetc.mp3").status_code == 404
    assert client.get("/api/twilio/audio/notahash.mp3").status_code == 404


def test_the_status_check_never_shows_numbers_or_secrets(line, monkeypatch):
    monkeypatch.setenv("REAL_CALL_NUMBERS", "+91 98111 22222, 9811133333")
    r = client.get("/api/twilio/status")
    body = r.json()
    assert body["ready"] is True and body["allowlisted_numbers"] == 2
    assert "98111" not in r.text and TOKEN not in r.text and "ACtest" not in r.text


def test_pasted_settings_are_forgiven_and_twilio_errors_are_explained_without_numbers(monkeypatch):
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", " ACtest ")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok\n")
    monkeypatch.setenv("TWILIO_FROM_NUMBER", "1 (555) 010-0199")
    assert vaido_twilio.creds() == ("ACtest", "tok", "+15550100199")
    msg = "The number +91 98480 22338 is unverified. Trial accounts cannot send messages to unverified numbers"
    assert vaido_twilio.masked(msg).startswith("The number <number> is unverified")

    class R:
        status_code, text = 400, ""

        def json(self):
            return {"code": 21219, "message": msg}
    monkeypatch.setattr(vaido_twilio.httpx, "post", lambda *a, **k: R())
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://example.test")
    with pytest.raises(vaido_twilio.TwilioError) as e:
        vaido_twilio.place({"id": 1, "type": "welcome"}, "9848022338")
    assert str(e.value).startswith("400_21219: The number <number> is unverified") and "98480" not in str(e.value)


def test_a_trial_account_that_refuses_options_gets_a_simpler_call(monkeypatch):
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("TWILIO_FROM_NUMBER", "+15550100199")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://example.test")
    sent = []

    def post(url, data, auth, timeout):
        sent.append(dict(data))
        if "TimeLimit" in data:
            return FakeResp(400, {"message": "Invalid or disallowed parameters provided - trial accounts have "
                                             "limited parameter access, upgrade your account"})
        return FakeResp(201, {"sid": "CA1"})
    monkeypatch.setattr(vaido_twilio.httpx, "post", post)
    vaido_twilio.place({"id": 7, "type": "welcome"}, "9000000001")
    assert len(sent) == 2 and "TimeLimit" not in sent[1] and sent[1]["Url"].startswith("https://example.test/api/twilio/7/answer?t=")
    assert vaido_twilio.status["call_mode"] == "no time limits"

    # any other refusal is not retried
    sent.clear()
    monkeypatch.setattr(vaido_twilio.httpx, "post", lambda url, data, auth, timeout: (sent.append(1), FakeResp(400, {"code": 21219, "message": "unverified"}))[1])
    with pytest.raises(vaido_twilio.TwilioError):
        vaido_twilio.place({"id": 8, "type": "welcome"}, "9000000001")
    assert len(sent) == 1


def test_a_trial_that_refuses_every_url_option_gets_an_inline_script_that_fetches_vaidos(monkeypatch):
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("TWILIO_FROM_NUMBER", "+15550100199")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://example.test")
    sent = []

    def post(url, data, auth, timeout):
        sent.append(dict(data))
        if "Url" in data:
            return FakeResp(400, {"message": "Invalid or disallowed parameters provided - trial accounts have "
                                             "limited parameter access"})
        return FakeResp(201, {"sid": "CA1"})
    monkeypatch.setattr(vaido_twilio.httpx, "post", post)
    vaido_twilio.place({"id": 9, "type": "welcome"}, "9000000001")
    last = sent[-1]
    assert len(sent) == 5 and set(last) == {"To", "From", "Twiml"}
    assert last["Twiml"] == ('<Response><Redirect method="POST">https://example.test/api/twilio/9/answer?t='
                            f'{vaido_twilio.call_code(9)}</Redirect></Response>')
    assert vaido_twilio.status["call_mode"] == "inline script"


def test_an_unsigned_webhook_passes_only_with_that_calls_secret_code(monkeypatch):
    """Twilio's trial does not sign its requests: the per-call code in the address is checked instead."""
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    good = vaido_twilio.call_code(123)
    assert len(good) == 32 and good != vaido_twilio.call_code(124)
    assert vaido_twilio.hook(123, "answer").endswith(f"/api/twilio/123/answer?t={good}")
    assert client.post("/api/twilio/123/answer").status_code == 403                    # no signature, no code
    assert client.post("/api/twilio/123/answer?t=" + "0" * 32).status_code == 403      # wrong code
    assert client.post(f"/api/twilio/124/answer?t={good}").status_code == 403          # another call's code
    r = client.post(f"/api/twilio/123/answer?t={good}")
    assert r.status_code == 200 and "<Hangup/>" in r.text                               # accepted (no such call: hang up)
    assert vaido_twilio.status["last_webhook"]["signed_ok"] is True
