"""Keeps Vaido's data when the free host wipes its disk (every restart, deploy, or sleep after ~15 minutes idle).

Every 30 seconds, each database that changed (accounts, every pharmacy's own database, the shared demo database) is
copied with SQLite's own snapshot (consistent even mid-write) and uploaded to a PRIVATE Supabase Storage bucket, with
prescription photos. On start, before any database opens, the latest copies are downloaded back. A shutdown also
uploads. At most ~30 s of changes can be lost if the server dies without warning.

Needs SUPABASE_URL and SUPABASE_SECRET_KEY (the project's secret key: server only, never in the browser).
Without them Vaido runs as before, on the local disk only. Phone numbers inside are already masked and encrypted.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

EVERY_S = int(os.environ.get("BACKUP_EVERY_S", "30"))
MANIFEST = "manifest.json"
status = {"restored_files": 0, "last_backup_at": None, "uploads": 0, "last_error": None}
_last: dict[str, str] = {}          # path -> sha256 of the last uploaded copy
_lock = threading.Lock()


def url() -> str:
    return os.environ.get("SUPABASE_URL", "").strip().rstrip("/")


def key() -> str:
    return (os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()


def bucket() -> str:
    return os.environ.get("SUPABASE_BUCKET", "vaido-data").strip()


def enabled() -> bool:
    """Only the hosted server backs up (Render sets RENDER). A laptop run never overwrites the online copy."""
    here = bool(os.environ.get("RENDER")) or os.environ.get("BACKUP_ANYWHERE") == "1"
    return here and url().startswith("https://") and bool(key())


def data_dir() -> Path:
    return Path(os.environ.get("DB_PATH") or "data_store/dawa.db").resolve().parent


def headers(bearer: bool = False) -> dict:
    h = {"apikey": key()}
    if bearer or key().startswith("eyJ"):            # legacy service_role keys are JWTs and go in Authorization too
        h["Authorization"] = f"Bearer {key()}"
    return h


def request(method: str, path: str, **kw) -> httpx.Response:
    """A Storage call; if the key is refused in the apikey header alone, try it as a Bearer token as well."""
    r = httpx.request(method, f"{url()}/storage/v1/{path}", headers={**headers(), **kw.pop("extra", {})}, timeout=30, **kw)
    if r.status_code in (400, 401, 403) and "Authorization" not in headers() and "not found" not in r.text.lower():
        r = httpx.request(method, f"{url()}/storage/v1/{path}", headers={**headers(True), **kw.get("extra", {})},
                          timeout=30, **kw)
    return r


def note(error: str | None) -> None:
    status["last_error"] = error
    if error:
        print(f"[vaido] backup: {error}", flush=True)


def ensure_bucket() -> None:
    r = request("POST", "bucket", json={"id": bucket(), "name": bucket(), "public": False})
    if r.status_code >= 300 and "exist" not in r.text.lower() and "duplicate" not in r.text.lower():
        raise RuntimeError(f"bucket_{r.status_code}")


def files() -> list[Path]:
    """Every file worth keeping: databases and prescription photos. Not the speech cache (it remakes itself)."""
    d = data_dir()
    if not d.exists():
        return []
    out = []
    for p in d.rglob("*"):
        if not p.is_file() or "tts_cache" in p.parts or p.name.endswith(("-journal", "-wal", "-shm", ".tmp")):
            continue
        if p.suffix == ".db" or "rx_photos" in p.parts or p.name == ".vaido_data_key":
            if p.name == ".vaido_data_key" and os.environ.get("VAIDO_DATA_KEY", "").strip():
                continue                               # the key lives in the environment: never upload a copy
            out.append(p)
    return sorted(out)


def snapshot_bytes(p: Path) -> bytes:
    if p.suffix != ".db":
        return p.read_bytes()
    src = sqlite3.connect(p)
    try:
        return src.serialize()                         # a consistent copy, even while another request writes
    finally:
        src.close()


def backup() -> int:
    """Upload what changed. Returns the number of files uploaded."""
    if not enabled():
        return 0
    with _lock:
        sent = 0
        try:
            d = data_dir()
            names = []
            for p in files():
                rel = p.relative_to(d).as_posix()
                names.append(rel)
                data = snapshot_bytes(p)
                digest = hashlib.sha256(data).hexdigest()
                if _last.get(rel) == digest:
                    continue
                r = request("POST", f"object/{bucket()}/{rel}", content=data,
                            extra={"x-upsert": "true", "content-type": "application/octet-stream"})
                if r.status_code >= 300:
                    raise RuntimeError(f"upload_{r.status_code}: {r.text[:120]}")
                _last[rel] = digest
                sent += 1
            manifest = json.dumps({"files": names}).encode()
            if sent or _last.get(MANIFEST) != hashlib.sha256(manifest).hexdigest():
                r = request("POST", f"object/{bucket()}/{MANIFEST}", content=manifest,
                            extra={"x-upsert": "true", "content-type": "application/json"})
                if r.status_code >= 300:
                    raise RuntimeError(f"manifest_{r.status_code}")
                _last[MANIFEST] = hashlib.sha256(manifest).hexdigest()
            status["uploads"] += sent
            status["last_backup_at"] = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
            note(None)
        except Exception as e:  # noqa: BLE001 - the app keeps running; the next round tries again
            note(f"{type(e).__name__}: {str(e)[:160]}")
        return sent


def restore() -> int:
    """Before any database opens: download the latest copies. Never overwrites a newer local file set."""
    if not enabled():
        return 0
    try:
        ensure_bucket()
        r = request("GET", f"object/authenticated/{bucket()}/{MANIFEST}")
        if r.status_code == 404 or (r.status_code == 400 and "not found" in r.text.lower()):
            print("[vaido] backup: nothing to restore yet (first run)", flush=True)
            return 0
        if r.status_code >= 300:
            raise RuntimeError(f"manifest_{r.status_code}: {r.text[:120]}")
        d = data_dir()
        n = 0
        for rel in r.json().get("files", []):
            target = (d / rel).resolve()
            if d not in target.parents:              # a name that tries to leave the data folder is ignored
                continue
            f = request("GET", f"object/authenticated/{bucket()}/{rel}")
            if f.status_code >= 300:
                raise RuntimeError(f"download_{f.status_code}: {rel}")
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(target.suffix + ".tmp")
            tmp.write_bytes(f.content)
            tmp.replace(target)
            _last[rel] = hashlib.sha256(f.content).hexdigest()
            n += 1
        status["restored_files"] = n
        print(f"[vaido] backup: restored {n} files from Supabase", flush=True)
        note(None)
        return n
    except Exception as e:  # noqa: BLE001 - start anyway, but say so loudly: new data would not be kept safe
        note(f"restore failed, {type(e).__name__}: {str(e)[:160]}")
        return 0


_started = False


def start() -> None:
    global _started
    if not enabled() or _started:
        return
    _started = True

    def loop():
        while True:
            time.sleep(EVERY_S)
            backup()

    threading.Thread(target=loop, daemon=True, name="vaido-backup").start()


def public_status() -> dict:
    """For health and admin: on or off, when, and the last problem. Never the key or the URL."""
    return {"on": enabled(), "every_s": EVERY_S, **status}
