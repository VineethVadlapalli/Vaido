"""Rate limits for Sarvam-backed endpoints: 200 requests/minute per IP and a daily cap of Sarvam calls overall (default 1000).
Per IP is generous on purpose: at an event everyone on the venue Wi-Fi shares one public IP. Both can be set in the host's
environment (RATE_PER_IP_PER_MIN, SARVAM_DAILY_CAP).
When exceeded the API answers 429 {"error": "rate_limited"} and the browser falls back to its own voice."""
import os
import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from zoneinfo import ZoneInfo

PER_IP_PER_MIN = int(os.environ.get("RATE_PER_IP_PER_MIN", "200"))
DAILY_CAP = int(os.environ.get("SARVAM_DAILY_CAP", "1000"))

_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)
_daily = {"day": None, "count": 0}


def client_ip(request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "unknown")


def check_ip(ip: str) -> bool:
    now = time.monotonic()
    with _lock:
        q = _hits[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= PER_IP_PER_MIN:
            return False
        q.append(now)
        return True


def take_daily() -> bool:
    """Count one real (uncached) Sarvam call; False once today's cap is used."""
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    with _lock:
        if _daily["day"] != today:
            _daily.update(day=today, count=0)
        if _daily["count"] >= DAILY_CAP:
            return False
        _daily["count"] += 1
        return True


def daily_used() -> dict:
    return {"used": _daily["count"], "cap": DAILY_CAP}
