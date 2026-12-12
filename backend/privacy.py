"""Phone numbers never sit readable in the database.

Each patient's and family member's number is stored three ways:
  phone       the masked form everyone sees, e.g. "+91 ••••• •2338" (pharmacist screens, admin, exports)
  phone_enc   the full number, encrypted (Fernet: AES-128 + HMAC). Only the call dialler decrypts it.
  phone_hash  a keyed hash of the number, to find a returning patient without decrypting anything.

The key comes from VAIDO_DATA_KEY (any long random string; Render's "Generate" button makes one). Without it, a key is
made once and kept in a file beside the database, which is fine on a laptop. Changing the key makes old numbers unreadable.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

_keys: dict[str, tuple[Fernet, bytes]] = {}


def key_source() -> str:
    return "environment" if os.environ.get("VAIDO_DATA_KEY", "").strip() else "file"


def _secret() -> str:
    env = os.environ.get("VAIDO_DATA_KEY", "").strip()
    if env:
        return env
    folder = Path(os.environ.get("DB_PATH") or "data_store/vaido.db").resolve().parent
    path = folder / ".vaido_data_key"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_urlsafe(48))
        os.chmod(path, 0o600)
    return path.read_text().strip()


def _k() -> tuple[Fernet, bytes]:
    s = _secret()
    if s not in _keys:
        raw = hashlib.sha256(("vaido-enc:" + s).encode()).digest()
        _keys[s] = (Fernet(base64.urlsafe_b64encode(raw)), hashlib.sha256(("vaido-hash:" + s).encode()).digest())
    return _keys[s]


def digits10(phone: str) -> str:
    d = re.sub(r"\D", "", phone or "")
    return d[-10:] if len(d) >= 10 else d


def is_masked(phone: str) -> bool:
    return "•" in (phone or "")


def mask(phone: str) -> str:
    d = digits10(phone)
    return f"+91 ••••• •{d[-4:]}" if len(d) == 10 else ("•••" if d else "")


def phone_hash(phone: str) -> str:
    d = digits10(phone)
    return hmac.new(_k()[1], d.encode(), hashlib.sha256).hexdigest() if d else ""


def encrypt(phone: str) -> str:
    return _k()[0].encrypt((phone or "").encode()).decode() if phone else ""


def decrypt(token: str) -> str:
    if not token:
        return ""
    try:
        return _k()[0].decrypt(token.encode()).decode()
    except InvalidToken:
        return ""


def protect(phone: str) -> tuple[str, str, str]:
    """(masked, encrypted, hash) for a full number; a number that is already masked is left as it is."""
    if not phone or is_masked(phone):
        return phone or "", "", ""
    return mask(phone), encrypt(phone), phone_hash(phone)


def real_phone(row: dict | None) -> str:
    """The full number, for dialling. Rows written before this layer may still hold it in plain text."""
    if not row:
        return ""
    if row.get("phone_enc"):
        return decrypt(row["phone_enc"])
    p = row.get("phone") or ""
    return "" if is_masked(p) else p


def protect_rows(conn) -> int:
    """Encrypt and mask any number still in plain text (old databases, or a write path that forgot). Returns rows done."""
    done = 0
    for table in ("patients", "family_contacts"):
        rows = conn.execute(f"SELECT id, phone FROM {table} WHERE (phone_enc IS NULL OR phone_enc = '') "
                            "AND phone != '' AND phone NOT LIKE '%•%'").fetchall()
        for rid, phone in rows:
            conn.execute(f"UPDATE {table} SET phone = ?, phone_enc = ?, phone_hash = ? WHERE id = ?", (*protect(phone), rid))
            done += 1
    return done
