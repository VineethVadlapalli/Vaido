"""Keeps Vaido's data when the free host wipes its disk (every restart, deploy, or sleep after ~15 minutes idle).

Every 30 seconds, each database that changed (accounts, every pharmacy's own database, the shared demo database) is
copied with SQLite's own snapshot (consistent even mid-write) and uploaded to a PRIVATE Supabase Storage bucket, with
prescription photos. On start, before any database opens, the latest copies are downloaded back. A shutdown also
uploads. At most ~30 s of changes can be lost if the server dies without warning.

Deploys overlap: Render starts the new server while the old one still answers. So the new server first writes its
own id into the manifest ("I took over"), then downloads. The old server checks the manifest every few seconds: once
it sees another id it stops uploading (it would overwrite newer data) and refuses new writes with "updating, try
again" instead of accepting data the new server would never see.

Needs SUPABASE_URL and SUPABASE_SECRET_KEY (the project's secret key: server only, never in the browser).
Without them Vaido runs as before, on the local disk only. Phone numbers inside are already masked and encrypted.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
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
BOOT = secrets.token_hex(8)         # this server's id, written into the manifest when it takes over
CHECK_EVERY_S = float(os.environ.get("BACKUP_CHECK_EVERY_S", "4"))
_owner = {"superseded": False, "checked": 0.0}
ALIVE_S = float(os.environ.get("BACKUP_ALIVE_S", "75"))           # a manifest newer than this: an old server is running
HANDOVER_WAIT_S = float(os.environ.get("BACKUP_HANDOVER_WAIT_S", "25"))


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


def read_manifest() -> dict | None:
    r = request("GET", f"object/authenticated/{bucket()}/{MANIFEST}")
    if r.status_code == 404 or (r.status_code == 400 and "not found" in r.text.lower()):
        return None
    if r.status_code >= 300:
        raise RuntimeError(f"manifest_{r.status_code}: {r.text[:120]}")
    return r.json()


def write_manifest(names: list[str], boot: str | None = None, **extra) -> None:
    body = json.dumps({"files": names, "boot": boot or BOOT, "at": time.time(), **extra}).encode()
    r = request("POST", f"object/{bucket()}/{MANIFEST}", content=body,
                extra={"x-upsert": "true", "content-type": "application/json"})
    if r.status_code >= 300:
        raise RuntimeError(f"manifest_{r.status_code}")
    _last[MANIFEST] = hashlib.sha256(body).hexdigest()


def upload_changed() -> tuple[int, list[str]]:
    """Upload every file that changed since its last upload. -> (files sent, every file name)."""
    d, sent, names = data_dir(), 0, []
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
    return sent, names


def stamp() -> None:
    status["last_backup_at"] = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")


def hand_over(new_boot: str, old_files: list[str]) -> None:
    """A newer server took over. Writes are already refused here; upload what this server still holds, then tell the
    new server it may download."""
    with _lock:
        try:
            sent, names = upload_changed()
            status["uploads"] += sent
            write_manifest(sorted(set(names) | set(old_files)), boot=new_boot, handed_over=BOOT)
            stamp()
            note(f"handed over to the new server ({sent} last files saved); this one stopped saving")
        except Exception as e:  # noqa: BLE001
            note(f"hand-over failed, {type(e).__name__}: {str(e)[:120]}")


def superseded() -> bool:
    """True once a newer server has taken over the backup: then this one accepts no new data and uploads nothing more.
    Checked at most every few seconds; a failed check never blocks the app."""
    if not enabled() or _owner["superseded"]:
        return _owner["superseded"]
    if time.monotonic() - _owner["checked"] < CHECK_EVERY_S:
        return False
    _owner["checked"] = time.monotonic()
    try:
        m = read_manifest()
    except Exception:  # noqa: BLE001
        return False
    if m and m.get("boot") and m["boot"] != BOOT:
        _owner["superseded"] = True                    # first: refuse new writes
        if m.get("waiting") and not m.get("handed_over"):
            hand_over(m["boot"], m.get("files", []))   # then: save the last changes while the new server waits
    return _owner["superseded"]


def backup() -> int:
    """Upload what changed. Returns the number of files uploaded."""
    if not enabled():
        return 0
    _owner["checked"] = 0.0
    if superseded():
        return 0
    with _lock:
        try:
            sent, names = upload_changed()
            write_manifest(names)                      # also says "this server is alive"
            status["uploads"] += sent
            stamp()
            note(None)
            return sent
        except Exception as e:  # noqa: BLE001 - the app keeps running; the next round tries again
            note(f"{type(e).__name__}: {str(e)[:160]}")
            return 0


def restore() -> int:
    """Before any database opens: take over from any older server, wait for its last changes, download everything."""
    if not enabled():
        return 0
    try:
        ensure_bucket()
        m = read_manifest()
        if not m:
            write_manifest([])
            print("[vaido] backup: nothing to restore yet (first run)", flush=True)
            return 0
        old_alive = m.get("boot") and not m.get("handed_over") and time.time() - float(m.get("at") or 0) < ALIVE_S
        write_manifest(m.get("files", []), waiting=bool(old_alive))   # take over: the old server stops taking data
        if old_alive:                                  # a deploy: the old server is still answering. Wait for it.
            give_up = time.monotonic() + HANDOVER_WAIT_S
            while time.monotonic() < give_up:
                time.sleep(1)
                m2 = read_manifest() or {}
                if m2.get("handed_over") and m2.get("boot") == BOOT:
                    m = m2
                    break
                if m2.get("boot") != BOOT:             # the old server saved over the claim just before seeing it
                    write_manifest(sorted(set(m.get("files", [])) | set(m2.get("files", []))), waiting=True)
            write_manifest(m.get("files", []))         # no longer waiting: a late hand-over must not overwrite
        d = data_dir()
        n = 0
        for rel in m.get("files", []):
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
        last = time.monotonic()
        while not _owner["superseded"]:
            time.sleep(CHECK_EVERY_S)
            if superseded():
                break
            if time.monotonic() - last >= EVERY_S:
                backup()
                last = time.monotonic()

    threading.Thread(target=loop, daemon=True, name="vaido-backup").start()


def public_status() -> dict:
    """For health and admin: on or off, when, and the last problem. Never the key or the URL."""
    return {"on": enabled(), "every_s": EVERY_S, **status}
