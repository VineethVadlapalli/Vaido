"""Phase 11: a family voice note. A family member records (or types) a short greeting for the patient. The pharmacist
approves it from its transcript. Only then does it play on her dose-check calls, after Vaido has named the pharmacy.

A note is a greeting, never an instruction: Vaido flags anything that sounds like a dose, stopping, changing or a
symptom, and the pharmacist rejects it. The doctor's and pharmacist's words stay the only instructions on a call."""
import json
import re
from pathlib import Path

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import i18n, sarvam_client, vaido_api, vaido_family, vaido_helpline, vaido_reply
from .vaido_api import clock_now, err, iso

router = APIRouter()

MAX_CHARS = 140              # about 8 seconds spoken: the call stays under 45 s
MAX_AUDIO_BYTES = 400_000    # about 10 s of compressed speech
PLAYS_ON = ("dose_check",)   # the shortest call; never on refill, course or helpline calls
DOSE = re.compile(r"\d+\s*(mg|ml|mcg|g)\b|\b(one|two|three|half|1|2|3)\s+(tablet|tablets|pill|pills|capsule|spoon)s?\b",
                  re.I)
FLAG_TEXT = {"instruction": "Sounds like a medicine instruction (dose, stopping or changing).",
             "symptom": "Mentions a symptom: the pharmacist should call the patient instead.",
             "long": f"Longer than {MAX_CHARS} characters: it will be cut."}


def db():
    return vaido_api.db


def audio_dir() -> Path:
    d = db().path.parent / "voice_notes"
    d.mkdir(parents=True, exist_ok=True)
    return d


def flags(text: str) -> list[str]:
    t = vaido_helpline._norm(text)
    out = []
    if DOSE.search(text) or any(w in t for w in vaido_helpline.INTENT_WORDS["change"]):
        out.append("instruction")
    if vaido_reply.keyword_category(text) == "side_effect_or_problem":
        out.append("symptom")
    if len(text) > MAX_CHARS:
        out.append("long")
    return out


def view(n: dict | None) -> dict | None:
    if not n:
        return None
    f = json.loads(n["flags"] or "[]")
    return {"id": n["id"], "patient_id": n["patient_id"], "text": n["text"], "language": n["language"],
            "status": n["status"], "has_audio": bool(n["audio_path"]),
            "audio_url": f"/api/voice-notes/{n['id']}/audio" if n["audio_path"] else None,
            "flags": f, "warnings": [FLAG_TEXT[x] for x in f], "created_at": n["created_at"],
            "reviewed_by": n["reviewed_by"], "reviewed_at": n["reviewed_at"]}


def approved_for(patient_id: int) -> dict | None:
    """The note that plays now: the newest approved one, only while she still shares with family."""
    if vaido_family.sharing(patient_id) != "shared":
        return None
    return db().one("SELECT * FROM family_voice_notes WHERE patient_id = ? AND status = 'approved' "
                    "ORDER BY id DESC LIMIT 1", (patient_id,))


def for_call(call: dict, patient: dict) -> dict | None:
    """What a dose-check call adds after its first sentence: 'A message from your son Suresh:' and the note."""
    if call["type"] not in PLAYS_ON or call.get("family_contact_id"):
        return None
    n = approved_for(patient["id"])
    if not n:
        return None
    contact = vaido_family.contact_for(patient["id"]) or {}
    who = (contact.get("name") or "").strip() or "your family"
    rel = (contact.get("relation") or "").strip().lower()
    def intro(lang):
        if rel in RELATIONS:
            return i18n.v("vnote_intro", lang, who=who, relation=i18n.v("rel_" + rel, lang))
        return i18n.v("vnote_intro_plain", lang, who=who)
    with db().conn() as c:
        c.execute("UPDATE family_voice_notes SET played_count = played_count + 1 WHERE id = ?", (n["id"],))
    return {"id": n["id"], "text": n["text"], "language": n["language"], "from": who, "relation": rel,
            "audio_url": f"/api/voice-notes/{n['id']}/audio" if n["audio_path"] else None,
            "intro": intro(patient["language"]), "intro_en": intro("en")}


RELATIONS = ("son", "daughter", "wife", "husband", "brother", "sister", "grandson", "granddaughter")


# ------------------------------------------------------------------ the family member records it

@router.post("/api/family/{patient_id}/voice-note")
async def record(patient_id: int, text: str = Form(""), audio: UploadFile | None = File(None)):
    contact = vaido_family.contact_for(patient_id)
    if not contact:
        return err("no_family_contact", 404)
    if vaido_family.sharing(patient_id) != "shared":
        return err("not_shared", 409)   # the patient has not agreed to family involvement
    lang = contact["language"] or "te"
    data = await audio.read() if audio else b""
    if len(data) > MAX_AUDIO_BYTES:
        return err("audio_too_long", 413, max_seconds=10)
    text = (text or "").strip()
    if data and not text:
        if not sarvam_client.enabled():
            return err("transcript_needed", 422, message="Type what you said: the pharmacist approves the words.")
        try:
            text = sarvam_client.stt(data, audio.filename or "note.webm", audio.content_type or "audio/webm",
                                     lang)["transcript"]
        except Exception:  # noqa: BLE001 - any speech failure: ask for the words instead
            text = ""
        if not text:
            return err("transcript_needed", 422, message="Could not hear the words. Type what you said.")
    if len(text) < 2:
        return err("empty_note", 422)
    now = iso(clock_now())
    with db().conn() as c:
        c.execute("UPDATE family_voice_notes SET status = 'replaced' WHERE patient_id = ? AND status = 'pending'",
                  (patient_id,))
        nid = c.execute("INSERT INTO family_voice_notes(patient_id, family_contact_id, text, language, flags, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?)", (patient_id, contact["id"], text[:MAX_CHARS + 60], lang,
                                                      json.dumps(flags(text)), now)).lastrowid
        if data:
            ext = "webm" if "webm" in (audio.content_type or "webm") else "wav" if "wav" in audio.content_type else "mp3"
            path = audio_dir() / f"{nid}.{ext}"
            path.write_bytes(data)
            c.execute("UPDATE family_voice_notes SET audio_path = ? WHERE id = ?", (path.name, nid))
    return note_state(patient_id)


@router.get("/api/family/{patient_id}/voice-note")
def note_state(patient_id: int):
    latest = db().one("SELECT * FROM family_voice_notes WHERE patient_id = ? AND status != 'replaced' "
                      "ORDER BY id DESC LIMIT 1", (patient_id,))
    playing = approved_for(patient_id)
    return {"latest": view(latest), "playing": view(playing), "max_chars": MAX_CHARS}


@router.delete("/api/family/{patient_id}/voice-note")
def delete_notes(patient_id: int):
    """The family member takes it back: nothing plays any more, and the recordings are deleted."""
    rows = db().all("SELECT id, audio_path FROM family_voice_notes WHERE patient_id = ? AND status != 'deleted'",
                    (patient_id,))
    for r in rows:
        if r["audio_path"]:
            (audio_dir() / r["audio_path"]).unlink(missing_ok=True)
    with db().conn() as c:
        c.execute("UPDATE family_voice_notes SET status = 'deleted', audio_path = NULL WHERE patient_id = ?",
                  (patient_id,))
    return note_state(patient_id)


# ------------------------------------------------------------------ the pharmacist approves it

@router.get("/api/voice-notes")
def pending(store_id: int):
    rows = db().all("""SELECT n.*, p.name AS patient_name, p.language AS patient_language, f.name AS family_name,
                              f.relation AS relation FROM family_voice_notes n
                       JOIN patients p ON p.id = n.patient_id LEFT JOIN family_contacts f ON f.id = n.family_contact_id
                       WHERE n.status = 'pending' AND p.store_id = ? ORDER BY n.id""", (store_id,))
    return {"notes": [{**view(r), "patient_name": r["patient_name"], "family_name": r["family_name"],
                       "relation": r["relation"]} for r in rows]}


class ReviewIn(BaseModel):
    approve: bool
    reviewed_by: str = ""


@router.post("/api/voice-notes/{note_id}/review")
def review(note_id: int, body: ReviewIn):
    n = db().one("SELECT * FROM family_voice_notes WHERE id = ?", (note_id,))
    if not n:
        return err("note_not_found", 404)
    if n["status"] != "pending":
        return err("not_pending", 409, status=n["status"])
    now = iso(clock_now())
    with db().conn() as c:
        if body.approve:   # the new note replaces the one playing now
            c.execute("UPDATE family_voice_notes SET status = 'replaced' WHERE patient_id = ? AND status = 'approved'",
                      (n["patient_id"],))
        c.execute("UPDATE family_voice_notes SET status = ?, reviewed_by = ?, reviewed_at = ? WHERE id = ?",
                  ("approved" if body.approve else "rejected", body.reviewed_by.strip()[:80], now, note_id))
    return view(db().one("SELECT * FROM family_voice_notes WHERE id = ?", (note_id,)))


@router.get("/api/voice-notes/{note_id}/audio")
def audio(note_id: int):
    n = db().one("SELECT audio_path, status FROM family_voice_notes WHERE id = ?", (note_id,))
    if not n or not n["audio_path"] or n["status"] in ("deleted", "replaced"):
        return err("no_audio", 404)
    path = audio_dir() / n["audio_path"]
    if not path.exists():
        return err("no_audio", 404)
    return FileResponse(path, media_type="audio/webm" if path.suffix == ".webm" else "audio/mpeg")
