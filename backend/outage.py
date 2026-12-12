"""A pretend Sarvam outage for demos ("Under the hood" screen): while it is on, Vaido behaves exactly as if Sarvam were
down (browser voice, rules only, no translation), so anyone can watch the fallbacks work. It switches itself off."""
import time

DEFAULT_MINUTES = 10
_state = {"until": 0.0}


def on() -> bool:
    return time.time() < _state["until"]


def remaining_s() -> int:
    return max(0, int(_state["until"] - time.time()))


def set_on(value: bool, minutes: int = DEFAULT_MINUTES) -> None:
    _state["until"] = time.time() + minutes * 60 if value else 0.0
