"""Thin Sarvam AI client: text-to-speech, speech-to-text, chat.

- The key stays on the server (env SARVAM_API_KEY); the browser never sees it.
- 10 s timeout, one retry on network errors / 429 / 5xx, then a clean SarvamError.
- TTS audio is cached in memory (and on disk for fixed phrases) so repeats cost nothing.
Docs checked 2026-11-27: saaras:v4 STT, bulbul:v4-flash TTS, sarvam-105b-conversations chat.
"""
import base64
import hashlib
import json
import os
import time
from collections import OrderedDict
from pathlib import Path

import httpx

BASE_URL = "https://api.sarvam.ai"
TIMEOUT_S = 10.0
TTS_MODEL = os.environ.get("SARVAM_TTS_MODEL", "bulbul:v4-flash")
STT_MODEL = os.environ.get("SARVAM_STT_MODEL", "saaras:v4")
CHAT_MODEL = os.environ.get("SARVAM_CHAT_MODEL", "sarvam-105b-conversations")
TTS_PACE = float(os.environ.get("SARVAM_TTS_PACE", "0.9"))
SAMPLE_RATE = 24000
TTS_CODEC = os.environ.get("SARVAM_TTS_CODEC", "mp3")  # mp3 is ~10x smaller than wav: faster on mobile data

# Native-language voices (bulbul:v4-flash), picked by listening tests on 2026-11-27.
# Telugu: kavitha_te_narration (woman, calm) — alternative tarun_te_narration (man): set SARVAM_VOICE_TE.
VOICES = {
    "te": os.environ.get("SARVAM_VOICE_TE", "kavitha_te_narration"),
    "hi": os.environ.get("SARVAM_VOICE_HI", "roopa_hi_companion"),
    "en": os.environ.get("SARVAM_VOICE_EN", "shalini_en_companion"),
    "kn": os.environ.get("SARVAM_VOICE_KN", "chaitra_kn_conversation"),
}
LANG_CODES = {"te": "te-IN", "hi": "hi-IN", "en": "en-IN", "kn": "kn-IN"}

# Pre-recorded fixed phrases shipped in the repo (scripts/prebuild_tts.py), so free-tier restarts don't re-spend credits.
PREBUILT_DIR = Path(__file__).resolve().parent / "tts_prebuilt"
CACHE_DIR = Path(os.environ.get("TTS_CACHE_DIR", "/data/tts_cache" if Path("/data").exists() else
                                Path(__file__).resolve().parent.parent / "data_store" / "tts_cache"))


class SarvamError(Exception):
    def __init__(self, code: str, message: str = "", status: int = 503):
        super().__init__(message or code)
        self.code, self.status = code, status


def api_key() -> str:
    return os.environ.get("SARVAM_API_KEY", "").strip()


def enabled() -> bool:
    from . import outage
    return bool(api_key()) and not outage.on()


def _error_from(resp: httpx.Response) -> SarvamError:
    try:
        err = resp.json().get("error", {})
    except ValueError:
        err = {}
    code = err.get("code") or f"http_{resp.status_code}"
    if resp.status_code == 402:
        code = "no_credits"
    elif resp.status_code == 403:
        code = "invalid_key"
    elif resp.status_code == 429:
        code = "rate_limited"
    return SarvamError(code, err.get("message", ""), resp.status_code)


def _request(method: str, path: str, **kw) -> dict:
    """One call with a single retry for transient failures."""
    if not enabled():
        raise SarvamError("key_not_set", "Sarvam key not set", 503)
    headers = kw.pop("headers", {})
    headers["api-subscription-key"] = api_key()
    last: SarvamError | None = None
    for attempt in range(2):
        try:
            resp = httpx.request(method, BASE_URL + path, headers=headers, timeout=TIMEOUT_S, **kw)
        except httpx.HTTPError as e:
            last = SarvamError("network", type(e).__name__)
        else:
            if resp.status_code < 400:
                return resp.json()
            last = _error_from(resp)
            if resp.status_code not in (429, 500, 502, 503, 504):
                raise last  # 4xx (bad key, no credits, bad input): retrying won't help
        if attempt == 0:
            time.sleep(0.6)
    raise last


# ------------------------------------------------------------------ translation (Phase 10)
# The pharmacist's own message, into the patient's language, plus a back-translation the pharmacist checks before
# sending. sarvam-translate:v1 keeps the respectful forms older patients expect ("తీసుకురండి", not "తీసుకొచ్చు").
TRANSLATE_MODEL = os.environ.get("SARVAM_TRANSLATE_MODEL", "sarvam-translate:v1")


def _tr_key(text: str, source: str, target: str) -> str:
    return hashlib.sha256(f"{TRANSLATE_MODEL}|{source}|{target}|{text}".encode()).hexdigest()[:32]


# Real Sarvam output for the Demo script's message, shipped so the demo translates with no key and no internet
TRANSLATE_PREBUILT_DIR = Path(__file__).resolve().parent / "translate_prebuilt"


def _tr_file(key: str) -> Path:
    shipped = TRANSLATE_PREBUILT_DIR / f"{key}.json"
    return shipped if shipped.exists() else CACHE_DIR / "translate" / f"{key}.json"


SCRIPTS = (("te", "\u0c00", "\u0c7f"), ("kn", "\u0c80", "\u0cff"), ("hi", "\u0900", "\u097f"))


def script_lang(text: str) -> str:
    """The language a message is written in, from its script (sarvam-translate:v1 needs a named source).
    Romanised Telugu/Hindi reads as English; the back-translation shows the pharmacist if that went wrong."""
    counts = {lang: sum(lo <= ch <= hi for ch in text) for lang, lo, hi in SCRIPTS}
    best = max(counts, key=counts.get)
    return best if counts[best] else "en"


def translation_cached(text: str, target: str, source: str = "auto") -> bool:
    text = text.strip()
    source = script_lang(text) if source == "auto" else source
    return source == target or _tr_file(_tr_key(text, source, target)).exists()


def translate(text: str, target: str, source: str = "auto") -> dict:
    """-> {"text", "source"}. target/source are app language ids (te, hi, kn, en) or 'auto' for the source.
    Cached on disk, so a rehearsed demo message translates with no internet."""
    text = text.strip()
    if source == "auto":
        source = script_lang(text)
    if source == target:
        return {"text": text, "source": source}
    key = _tr_key(text, source, target)
    f = _tr_file(key)
    if f.exists():
        return json.loads(f.read_text())
    body = {"input": text, "source_language_code": LANG_CODES.get(source, "en-IN"),
            "target_language_code": LANG_CODES.get(target, "en-IN"), "model": TRANSLATE_MODEL}
    stats["translate_calls"] = stats.get("translate_calls", 0) + 1
    data = _request("POST", "/translate", json=body)
    out = {"text": data.get("translated_text", "").strip(),
           "source": (data.get("source_language_code") or "").split("-")[0] or source}
    if not out["text"]:
        raise SarvamError("empty_translation", "Sarvam returned no translation", 502)
    try:
        f = CACHE_DIR / "translate" / f"{key}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(out, ensure_ascii=False))
    except OSError:
        pass
    return out


# ------------------------------------------------------------------ text to speech

class _LRU(OrderedDict):
    def __init__(self, size: int):
        super().__init__()
        self.size = size

    def get_(self, k):
        if k in self:
            self.move_to_end(k)
            return self[k]
        return None

    def put(self, k, v):
        self[k] = v
        self.move_to_end(k)
        while len(self) > self.size:
            self.popitem(last=False)


_tts_mem = _LRU(300)
stats = {"tts_calls": 0, "tts_cache_hits": 0, "stt_calls": 0, "chat_calls": 0}


def _tts_key(text: str, lang: str, voice: str) -> str:
    raw = f"{TTS_MODEL}|{voice}|{TTS_PACE}|{TTS_CODEC}|{lang}|{text}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def audio_key(text: str, lang: str, voice: str | None = None) -> str:
    return _tts_key(text, lang, voice or VOICES.get(lang, VOICES["en"]))


def audio_by_key(key: str) -> str | None:
    """Base64 audio already made for this key (memory, shipped demo audio, or the disk cache); never calls Sarvam."""
    hit = _tts_mem.get_(key)
    if hit is None:
        for d in (PREBUILT_DIR, CACHE_DIR):
            f = d / f"{key}.b64"
            if f.exists():
                return f.read_text()
    return hit


def is_cached(text: str, lang: str, voice: str | None = None) -> bool:
    key = _tts_key(text, lang, voice or VOICES.get(lang, VOICES["en"]))
    return key in _tts_mem or any((d / f"{key}.b64").exists() for d in (PREBUILT_DIR, CACHE_DIR))


def tts(text: str, lang: str, voice: str | None = None) -> tuple[str, bool]:
    """Returns (base64 wav, from_cache)."""
    voice = voice or VOICES.get(lang, VOICES["en"])
    key = _tts_key(text, lang, voice)
    hit = _tts_mem.get_(key)
    if hit is None:
        for d in (PREBUILT_DIR, CACHE_DIR):
            f = d / f"{key}.b64"
            if f.exists():
                hit = f.read_text()
                _tts_mem.put(key, hit)
                break
    if hit is not None:
        stats["tts_cache_hits"] += 1
        return hit, True
    data = _request("POST", "/text-to-speech", json={
        "text": text, "language_code": LANG_CODES.get(lang, "en-IN"), "model": TTS_MODEL,
        "speaker": voice, "pace": TTS_PACE, "speech_sample_rate": SAMPLE_RATE,
        "output_audio_codec": TTS_CODEC,
    })
    audio = "".join(data.get("audios") or [])
    if not audio:
        raise SarvamError("empty_audio")
    stats["tts_calls"] += 1
    _tts_mem.put(key, audio)
    try:  # disk cache survives restarts (Docker volume), so demos don't re-spend credits
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (CACHE_DIR / f"{key}.b64").write_text(audio)
    except OSError:
        pass
    return audio, False


# ------------------------------------------------------------------ speech to text

# Sarvam accepts only bare MIME types (checked 2026-11-30). Browsers send "audio/webm;codecs=opus" -> 400.
STT_TYPES = {"audio/mpeg", "audio/mp3", "audio/mpeg3", "audio/x-mpeg-3", "audio/x-mp3", "audio/wav", "audio/x-wav",
             "audio/wave", "audio/pcm_s16le", "audio/l16", "audio/raw", "application/octet-stream", "audio/aac",
             "audio/x-aac", "audio/aiff", "audio/x-aiff", "audio/ogg", "audio/opus", "audio/flac", "audio/x-flac",
             "audio/mp4", "audio/x-m4a", "audio/amr", "audio/x-ms-wma", "audio/webm", "video/webm"}


def stt_content_type(content_type: str | None) -> str:
    """'audio/webm;codecs=opus' -> 'audio/webm'; unknown types -> octet-stream (Sarvam auto-detects the codec)."""
    base = (content_type or "").split(";")[0].strip().lower()
    return base if base in STT_TYPES else "application/octet-stream"


STT_MODES = ("transcribe", "codemix")


def stt(audio: bytes, filename: str, content_type: str, lang: str | None, mode: str = "transcribe") -> dict:
    """lang None/'unknown' -> auto-detect (used on the language screen).
    mode 'codemix': English words stay in English, Indian-language words in their own script
    ("Metformin 500 after food, రెండు వారాలు"), which is how pharmacists talk at the counter."""
    stats["stt_calls"] += 1
    form = {"model": STT_MODEL, "mode": mode if mode in STT_MODES else "transcribe",
            "language_code": LANG_CODES.get(lang or "", "unknown")}
    data = _request("POST", "/speech-to-text", data=form,
                    files={"file": (filename, audio, stt_content_type(content_type))})
    return {"transcript": (data.get("transcript") or "").strip(), "language_code": data.get("language_code")}


# ------------------------------------------------------------------ chat (intent only)

def chat_json(system: str, user: str, schema: dict) -> dict:
    stats["chat_calls"] += 1
    data = _request("POST", "/v1/chat/completions", json={
        "model": CHAT_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.0,
        "max_tokens": 200,
        "response_format": {"type": "json_schema", "json_schema": {"name": "intent", "schema": schema, "strict": True}},
    }, headers={"Authorization": f"Bearer {api_key()}"})
    content = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
    content = content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        raise SarvamError("bad_json", content[:120]) from e


def decode_wav(b64: str) -> bytes:
    return base64.b64decode(b64)
