"""Real phone calls through Twilio (CALL_PROVIDER=twilio): the same call engine as the on-screen phone.

A due call rings the patient's own phone only when ALL of these hold; otherwise it rings on screen only:
- the Twilio credentials and the app's public URL are set (env only, never in code)
- the number is on REAL_CALL_NUMBERS, the allowlist of people who agreed to be called
  (the made-up demo patients are never dialled)
- that number has had fewer than REAL_CALLS_PER_NUMBER_PER_DAY real calls today
- the patient has an active consent for that call (the engine checks this before it rings anything)

What the caller hears comes from the same functions as the on-screen phone: vaido_calls.answer / keypress /
record_reply. So the safety rules hold on a real line too: the call names the pharmacy, says it is automated,
a problem only ever gets "Your pharmacist will call you", and pressing 9 withdraws consent.

Twilio fetches the call steps (TwiML) from /api/twilio/*; every request must carry a valid X-Twilio-Signature.
Audio is Sarvam's voice (cached, shipped for the demo); if Sarvam is unavailable the line falls back to
Twilio's own <Say> voice.

Env: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER (+1...), REAL_CALL_NUMBERS (comma separated),
PUBLIC_BASE_URL (Render sets RENDER_EXTERNAL_URL itself), REAL_CALLS_PER_NUMBER_PER_DAY (default 10).
"""
import base64
import hashlib
import hmac
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from xml.sax.saxutils import escape, quoteattr
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import Response

from . import i18n, privacy, sarvam_client as sarvam, vaido_api, vaido_calls

router = APIRouter()

API = "https://api.twilio.com/2010-04-01"
RING_SECONDS = 25          # then Twilio reports no-answer
GATHER_SECONDS = 8         # time to press a key after the menu
RECORD_SECONDS = 10        # the patient's short voice message
TICK_EVERY_S = 5           # without a phone screen open, due calls still ring (within ~5 s of being due)
UNHEARD = "(voice message: could not be transcribed, please call back)"
# Fallback voices if Sarvam audio cannot be made (not the demo path; Google te/kn voices are untested here)
SAY_VOICES = {"hi": ("hi-IN", "Polly.Aditi"), "en": ("en-IN", "Polly.Aditi"),
              "te": ("te-IN", "Google.te-IN-Standard-A"), "kn": ("kn-IN", "Google.kn-IN-Standard-A")}

status = {"calls_placed": 0, "last_error": None, "last_error_at": None}
_quota: dict[str, list] = {}
_lock = threading.Lock()


def db():
    return vaido_api.db


# ------------------------------------------------------------------ settings

def creds() -> tuple[str, str, str]:
    """Pasted values are forgiven: spaces trimmed, and the From number written as +<digits> ("+1 555-010 0199" works)."""
    raw_from = os.environ.get("TWILIO_FROM_NUMBER", "").strip()
    digits = re.sub(r"\D", "", raw_from)
    return (os.environ.get("TWILIO_ACCOUNT_SID", "").strip(), os.environ.get("TWILIO_AUTH_TOKEN", "").strip(),
            "+" + digits if digits else "")


def masked(text: str) -> str:
    """Twilio's own error message for the presenter, with every phone number hidden (the status page is public)."""
    return re.sub(r"\+?\d[\d\s()-]{5,}\d", "<number>", text or "")[:180]


def call_code(call_id) -> str:
    """A per-call secret in each webhook address, made from the auth token, so only Twilio can know it.
    Twilio's trial does not sign its requests; then this code is what proves a request came from Twilio."""
    token = creds()[1]
    tenant = vaido_api.TENANT.get()        # the pharmacy is part of the code: one pharmacy's code opens no other's call
    msg = f"vaido-call-{call_id}" if not tenant else f"vaido-call-{tenant}-{call_id}"
    return hmac.new(token.encode(), msg.encode(), hashlib.sha256).hexdigest()[:32] if token else ""


def hook(call_id, step: str) -> str:
    tenant = vaido_api.TENANT.get()
    return f"{base_url()}/api/twilio/{call_id}/{step}?t={call_code(call_id)}" + (f"&p={tenant}" if tenant else "")


def base_url() -> str:
    return (os.environ.get("PUBLIC_BASE_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")


def enabled() -> bool:
    return all(creds()) and base_url().startswith("https://")


def last10(phone: str | None) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:] if len(digits) >= 10 else ""


def allowlist() -> set[str]:
    return {n for n in (last10(x) for x in os.environ.get("REAL_CALL_NUMBERS", "").split(",")) if n}


def allowed(phone: str | None) -> bool:
    n = last10(phone)
    return bool(n) and n in allowlist()


def per_day() -> int:
    return int(os.environ.get("REAL_CALLS_PER_NUMBER_PER_DAY", "10"))


def take_quota(phone: str) -> bool:
    """At most per_day() real calls to one number per day (IST), whatever the demo clock does."""
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    n = last10(phone)
    with _lock:
        day, count = _quota.get(n, [today, 0])
        if day != today:
            day, count = today, 0
        if count >= per_day():
            return False
        _quota[n] = [day, count + 1]
        return True


def note_error(code: str) -> None:
    status.update(last_error=code, last_error_at=datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"))
    print(f"[vaido] real call: {code}")


# ------------------------------------------------------------------ placing the call

class TwilioError(Exception):
    pass


class TwilioCallProvider(vaido_calls.CallProvider):
    name = "twilio"

    def ring(self, call: dict, patient: dict, store: dict) -> None:
        vaido_calls.SimulatedCallProvider().ring(call, patient, store)   # the row is 'ringing' either way
        fam = vaido_calls.listener(call, patient)
        number = privacy.real_phone(fam or patient)                     # decrypted only here, to dial
        if not enabled() or not allowed(number):
            return                                                       # on screen only
        if not take_quota(number):
            note_error("daily_limit_for_number")
            return
        with db().conn() as c:   # mark it first, so the on-screen phone never offers to answer a real call
            c.execute("UPDATE calls SET provider = 'twilio' WHERE id = ?", (call["id"],))
        try:
            place(call, number)
        except (TwilioError, httpx.HTTPError) as e:
            note_error(f"twilio_{e}" if isinstance(e, TwilioError) else f"network_{type(e).__name__}")
            with db().conn() as c:
                c.execute("UPDATE calls SET provider = NULL WHERE id = ?", (call["id"],))
            return
        status["calls_placed"] += 1


def place(call: dict, number: str) -> None:
    sid, token, from_number = creds()
    base, cid = base_url(), call["id"]
    data = {"To": "+91" + last10(number), "From": from_number,
            "Url": hook(cid, "answer"), "Method": "POST",
            "StatusCallback": hook(cid, "status"), "StatusCallbackMethod": "POST",
            "Timeout": str(RING_SECONDS), "TimeLimit": str(vaido_calls.max_seconds(call["type"]))}
    # A trial account refuses some optional parameters ("trial accounts have limited parameter access"). Then retry
    # with fewer: every call script ends in <Hangup/> anyway, so calls stay short without Twilio's own time limit.
    # Last resort: no Url at all, but a one-line script that fetches the real one (same signed webhooks).
    redirect = f'<Response><Redirect method="POST">{escape(data["Url"])}</Redirect></Response>'
    attempts = [("full", data),
                ("no time limits", {k: v for k, v in data.items() if k not in ("TimeLimit", "Timeout")}),
                ("no status updates", {k: data[k] for k in ("To", "From", "Url", "Method")}),
                ("url only", {k: data[k] for k in ("To", "From", "Url")}),
                ("inline script", {"To": data["To"], "From": data["From"], "Twiml": redirect})]
    for label, sent in attempts:
        r = httpx.post(f"{API}/Accounts/{sid}/Calls.json", data=sent, auth=(sid, token), timeout=10)
        if r.status_code < 300:
            status["call_mode"] = label
            return
        try:
            body = r.json()
        except ValueError:
            body = {}
        code, message = body.get("code"), masked(body.get("message") or getattr(r, "text", "")[:180])
        print(f"[vaido] Twilio refused the call ({label}): {r.status_code} {code} {message}")
        if "limited parameter access" not in message:
            break
    head = f"{r.status_code}_{code}" if code else str(r.status_code)
    raise TwilioError(f"{head}: {message}" if message else head)


# ------------------------------------------------------------------ webhooks

def signature_ok(request: Request, params: dict) -> bool:
    """Twilio signs every webhook: HMAC-SHA1 over the public URL plus the sorted POST fields, keyed by the auth token."""
    token = creds()[1]
    got = request.headers.get("x-twilio-signature", "")
    if not token or not got:
        return False
    url = base_url() + request.url.path + (f"?{request.url.query}" if request.url.query else "")
    payload = url + "".join(k + str(params[k]) for k in sorted(params))
    want = base64.b64encode(hmac.new(token.encode(), payload.encode(), hashlib.sha1).digest()).decode()
    return hmac.compare_digest(want, got)


async def verified_form(request: Request) -> dict | None:
    params = {k: str(v) for k, v in (await request.form()).items()} if request.method == "POST" else {}
    signed = bool(request.headers.get("x-twilio-signature"))
    cid = request.path_params.get("call_id")
    code = request.query_params.get("t", "")
    ok = (signature_ok(request, params) if signed
          else bool(cid and code) and hmac.compare_digest(code, call_code(cid)))
    # For the presenter: did Twilio reach us at all, and did its signature check out? (no numbers, no secrets)
    status["last_webhook"] = {"at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"),
                              "step": request.url.path.rsplit("/", 1)[-1], "method": request.method, "signed_ok": ok,
                              "has_signature": bool(request.headers.get("x-twilio-signature"))}
    return params if ok else None


def twiml(*parts: str) -> Response:
    return Response('<?xml version="1.0" encoding="UTF-8"?><Response>' + "".join(parts) + "</Response>",
                    media_type="application/xml")


def forbidden() -> Response:
    return Response("forbidden", status_code=403)


def audio_for(text: str, lang: str) -> str | None:
    """The key of Sarvam audio for this sentence, making it if needed; None if it cannot be made."""
    if not sarvam.is_cached(text, lang) and not sarvam.enabled():
        return None
    try:
        sarvam.tts(text, lang)
    except sarvam.SarvamError:
        return None
    return sarvam.audio_key(text, lang)


def speak(lines: list[tuple[str, str]]) -> str:
    """[(sentence, lang)] -> <Play> of Sarvam audio, or <Say> when the audio cannot be made."""
    lines = [(t, lang) for t, lang in lines if t and t.strip()]
    with ThreadPoolExecutor(max_workers=4) as pool:   # uncached sentences are made in parallel
        keys = list(pool.map(lambda x: audio_for(*x), lines))
    ext = "mp3" if sarvam.TTS_CODEC == "mp3" else "wav"
    out = []
    for (text, lang), key in zip(lines, keys):
        if key:
            out.append(f"<Play>{escape(f'{base_url()}/api/twilio/audio/{key}.{ext}')}</Play>")
        else:
            code, voice = SAY_VOICES.get(lang, SAY_VOICES["en"])
            out.append(f"<Say language={quoteattr(code)} voice={quoteattr(voice)}>{escape(text)}</Say>")
    return "".join(out)


def gather(call_id: int, lines: list[tuple[str, str]]) -> str:
    action = quoteattr(hook(call_id, "key"))
    return (f'<Gather input="dtmf" numDigits="1" timeout="{GATHER_SECONDS}" action={action} method="POST">'
            + speak(lines) + "</Gather>")


def goodbye(lang: str) -> str:
    return speak([(i18n.v("say_goodbye", lang), lang)]) + "<Hangup/>"


@router.api_route("/api/twilio/{call_id}/answer", methods=["GET", "POST"])
async def tw_answer(call_id: int, request: Request):
    started = time.time()
    if await verified_form(request) is None:
        return forbidden()
    try:
        return _answer(call_id)
    finally:
        status["last_answer_ms"] = int((time.time() - started) * 1000)   # Twilio gives up after about 15 s


def _answer(call_id: int) -> Response:
    r = vaido_calls.answer(call_id)
    if not isinstance(r, dict):                       # this call was already closed (e.g. a newer one is due)
        return twiml("<Hangup/>")
    lang = r["lang"]
    lines = [(t, lang) for t in r["say"]]
    note = r.get("voice_note")
    if note and note.get("index") is not None and note["index"] < len(lines):
        lines[note["index"]] = (note["text"], note.get("language") or lang)   # the family's words, in their language
    return twiml(gather(call_id, lines + [(r["menu"], lang)]), goodbye(lang))


@router.post("/api/twilio/{call_id}/key")
async def tw_key(call_id: int, request: Request):
    params = await verified_form(request)
    if params is None:
        return forbidden()
    digit = params.get("Digits", "")[:1]
    if not re.fullmatch(r"[0-9*#]", digit):
        return twiml("<Hangup/>")
    r = vaido_calls.keypress(call_id, vaido_calls.KeyIn(key=digit))
    if not isinstance(r, dict):
        return twiml("<Hangup/>")
    lang, then = r["lang"], r["then"]
    say = [(t, lang) for t in r["say"]]
    if then == "menu":
        return twiml(gather(call_id, say + [(r["menu"], lang)]), goodbye(lang))
    if then == "reply":
        action = quoteattr(hook(call_id, "recorded"))
        return twiml(speak(say + [(r["prompt"], lang)]),
                     f'<Record maxLength="{RECORD_SECONDS}" timeout="3" playBeep="true" trim="trim-silence" '
                     f'action={action} method="POST"/>', goodbye(lang))
    return twiml(speak(say), "<Hangup/>")


def transcribe(recording_url: str, lang: str) -> str | None:
    """Download the patient's message from Twilio and transcribe it with Sarvam; None if either step fails."""
    if not recording_url.startswith("https://api.twilio.com/") or not sarvam.enabled():
        return None
    sid, token, _ = creds()
    audio = None
    for _ in range(4):                                # the file can lag the webhook by a moment
        try:
            r = httpx.get(recording_url + ".mp3", auth=(sid, token), timeout=5)
        except httpx.HTTPError:
            r = None
        if r is not None and r.status_code == 200 and r.content:
            audio = r.content
            break
        time.sleep(0.75)
    if audio is None:
        note_error("recording_download_failed")
        return None
    try:
        return sarvam.stt(audio, "reply.mp3", "audio/mpeg", lang)["transcript"] or None
    except sarvam.SarvamError as e:
        note_error(f"stt_{e.code}")
        return None


@router.post("/api/twilio/{call_id}/recorded")
async def tw_recorded(call_id: int, request: Request):
    params = await verified_form(request)
    if params is None:
        return forbidden()
    call, patient = vaido_calls.get_call(call_id)
    if not call:
        return twiml("<Hangup/>")
    lang = patient["language"]
    spoke = float(params.get("RecordingDuration") or 0) > 0
    text = transcribe(params.get("RecordingUrl", ""), lang) if spoke else None
    if spoke and not text:
        text = UNHEARD                                 # they said something we could not read: the pharmacist calls
    r = vaido_calls.record_reply(call_id, text or "", allow_llm=False)
    if not isinstance(r, dict):
        return twiml("<Hangup/>")
    return twiml(speak([(t, lang) for t in r["say"]]), "<Hangup/>")


@router.post("/api/twilio/{call_id}/status")
async def tw_status(call_id: int, request: Request):
    params = await verified_form(request)
    if params is None:
        return forbidden()
    call, _ = vaido_calls.get_call(call_id)
    if not call:
        return {"ok": True}
    answered = params.get("CallStatus") == "completed" and call["status"] == "answered"
    duration = min(float(params.get("CallDuration") or 0), 600)
    vaido_calls.end_call(call_id, vaido_calls.EndIn(answered=answered, duration_s=duration))
    if params.get("CallStatus") in ("failed",):
        note_error(f"call_failed_{params.get('ErrorCode', '')}".rstrip("_"))
    return {"ok": True}


@router.get("/api/twilio/audio/{name}")
def tw_audio(name: str):
    """Sarvam audio for <Play>. Keys are 128-bit hashes of the sentence, so they cannot be guessed."""
    m = re.fullmatch(r"([0-9a-f]{32})\.(mp3|wav)", name)
    audio = sarvam.audio_by_key(m.group(1)) if m else None
    if not audio:
        return Response(status_code=404)
    return Response(sarvam.decode_wav(audio), media_type="audio/mpeg" if m.group(2) == "mp3" else "audio/wav")


@router.get("/api/twilio/status")
def tw_health():
    """For the presenter: is the real line ready? Never shows numbers or secrets."""
    sid, token, from_number = creds()
    return {"provider": os.environ.get("CALL_PROVIDER", "simulated"), "ready": enabled(),
            "credentials_set": bool(sid and token), "from_number_set": bool(from_number),
            "public_url_set": base_url().startswith("https://"), "allowlisted_numbers": len(allowlist()),
            "per_number_per_day": per_day(), **status}


# ------------------------------------------------------------------ the scheduler

_ticker_started = False


def start_ticker() -> None:
    """With real calls on, due calls ring even when no phone screen is open."""
    global _ticker_started
    if os.environ.get("CALL_PROVIDER") != "twilio" or _ticker_started:
        return
    _ticker_started = True

    def loop():
        while True:
            time.sleep(TICK_EVERY_S)
            try:
                from . import vaido_backup
                if vaido_backup.superseded():
                    continue                                   # the new server places the calls now
                for tenant in [None, *vaido_api.db.tenant_ids()]:   # every pharmacy's own due calls
                    vaido_api.in_tenant(tenant, vaido_calls.tick)
            except Exception as e:  # noqa: BLE001 - keep ticking; the next tick retries
                note_error(f"tick_{type(e).__name__}")

    threading.Thread(target=loop, daemon=True, name="vaido-ticker").start()
