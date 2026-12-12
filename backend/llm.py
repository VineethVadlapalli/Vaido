"""The models behind Vaido's sorting: Sarvam first, Gemini if Sarvam fails, then rules only.

A model only ever PICKS from a fixed list (an enum in the JSON schema): a patient's category, or a guide article.
What a patient hears is always one of Vaido's written lines, whichever model answered, or none.
- GEMINI_API_KEY   a Google AI Studio key; without it Gemini is simply off
- GEMINI_MODEL     default gemini-3.5-flash-lite (fast; thinking set to minimal)"""
import json
import os

import httpx

from . import sarvam_client

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_S = float(os.environ.get("GEMINI_TIMEOUT_S", "8"))
stats = {"gemini_calls": 0, "gemini_errors": 0}


class ModelError(Exception):
    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


def gemini_model() -> str:
    return os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()


def gemini_key() -> str:
    return os.environ.get("GEMINI_API_KEY", "").strip()


def gemini_enabled() -> bool:
    return bool(gemini_key())


def providers() -> list[str]:
    """The models that can be asked right now, in the order they are tried."""
    return [name for name, ok in (("Sarvam", sarvam_client.enabled()), ("Gemini", gemini_enabled())) if ok]


def available() -> bool:
    return bool(providers())


def gemini_json(system: str, user: str, schema: dict) -> dict:
    stats["gemini_calls"] += 1
    config = {"temperature": 0.0, "maxOutputTokens": 200, "responseMimeType": "application/json",
              "responseJsonSchema": schema}
    if gemini_model().startswith("gemini-3"):
        config["thinkingConfig"] = {"thinkingLevel": "minimal"}   # a pick from a list needs no thinking
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}], "generationConfig": config}
    try:
        resp = httpx.post(GEMINI_URL.format(model=gemini_model()), headers={"x-goog-api-key": gemini_key()},
                          json=body, timeout=TIMEOUT_S)
    except httpx.HTTPError as e:
        stats["gemini_errors"] += 1
        raise ModelError("network", type(e).__name__) from e
    if resp.status_code >= 400:
        stats["gemini_errors"] += 1
        code = {429: "rate_limited", 403: "invalid_key", 401: "invalid_key"}.get(resp.status_code, f"http_{resp.status_code}")
        raise ModelError(code, resp.text[:200])
    try:
        parts = resp.json()["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return json.loads(text)
    except (KeyError, IndexError, ValueError) as e:
        stats["gemini_errors"] += 1
        raise ModelError("bad_json", resp.text[:120]) from e


def ask(system: str, user: str, schema: dict) -> tuple[dict, str]:
    """-> (the model's JSON, "sarvam" | "gemini"). Raises ModelError (code of the last failure) if no model answered."""
    errors = []
    if sarvam_client.enabled():
        try:
            return sarvam_client.chat_json(system, user, schema), "sarvam"
        except Exception as e:  # noqa: BLE001 - any Sarvam failure: try the next model
            errors.append(getattr(e, "code", type(e).__name__))
    if gemini_enabled():
        try:
            return gemini_json(system, user, schema), "gemini"
        except Exception as e:  # noqa: BLE001
            errors.append(getattr(e, "code", type(e).__name__))
    raise ModelError(errors[-1] if errors else "no_model")
