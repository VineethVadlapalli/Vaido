"""Vaido (formerly Dawa Saathi): FastAPI app: JSON API under /api, static frontend at /.

Works with no secrets: without SARVAM_API_KEY the voice endpoints answer 503
{"error": "key_not_set"} and the browser falls back to the Web Speech API.
"""
import asyncio
import os
import time
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import i18n, intents, limits, llm, outage, pharmacy, sarvam_client as sarvam, schedule, seed_demo, vaido_api, vaido_calls, vaido_courses, vaido_depth, vaido_family, vaido_helpline, vaido_briefing, vaido_owner, vaido_refills, vaido_support, vaido_admin, vaido_auth, vaido_care, vaido_doctors, vaido_backup, vaido_twilio, vaido_voicenote
from .store import Store, today

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"

app = FastAPI(title="Vaido", docs_url="/api/docs", openapi_url="/api/openapi.json")
vaido_backup.restore()            # the free host starts with an empty disk: bring the databases back first
store = Store()
vdb = vaido_api.init(store.path)
app.include_router(vaido_auth.router)


@app.middleware("http")
async def sign_in_gate(request: Request, call_next):
    """Every /api route needs a signed-in account (except sign-in itself, health, config and Twilio's webhooks),
    and works on that account's own pharmacy database."""
    refused, tenant = vaido_auth.gate(request)
    if refused is not None:
        return refused
    if (request.method in ("POST", "PUT", "DELETE") and not request.url.path.startswith("/api/twilio/")
            and await asyncio.to_thread(vaido_backup.superseded)):
        return JSONResponse({"error": "updating"}, status_code=503)   # a new version took over: save there
    token = vaido_api.TENANT.set(tenant)
    try:
        response = await call_next(request)
        if request.method in ("POST", "PUT", "DELETE") and tenant:
            vaido_api.db.protect_phones()     # safety net: no number stays readable, whatever wrote it
        return response
    finally:
        vaido_api.TENANT.reset(token)
app.include_router(vaido_api.router)
app.include_router(vaido_calls.router)
app.include_router(vaido_refills.router)
app.include_router(vaido_courses.router)
app.include_router(vaido_family.router)
app.include_router(vaido_owner.router)
app.include_router(seed_demo.router)
app.include_router(vaido_helpline.router)
app.include_router(vaido_voicenote.router)
app.include_router(vaido_support.router)
app.include_router(vaido_twilio.router)
app.include_router(vaido_admin.router)
app.include_router(vaido_care.router)
app.include_router(vaido_doctors.router)


@app.on_event("shutdown")
def last_backup() -> None:
    """The host stops the server (deploy, restart, idle sleep): upload the last changes first."""
    vaido_backup.backup()


@app.on_event("startup")
def autoseed_demo() -> None:
    """With real calls on (CALL_PROVIDER=twilio), start the scheduler that rings due calls.
    Sample data is opt-in: a new install starts blank. Only DEMO_AUTOSEED=sample loads the made-up pharmacy at start."""
    vaido_twilio.start_ticker()
    vaido_backup.start()
    if os.environ.get("DEMO_AUTOSEED") != "sample":
        return
    try:
        with vdb.conn() as c:
            empty = c.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0
        if empty:
            seed_demo.seed()
    except Exception as e:  # noqa: BLE001 - the app must still start; Start / reset demo seeds by hand
        print(f"autoseed skipped: {type(e).__name__}: {e}")
app.include_router(vaido_briefing.router)
app.include_router(vaido_depth.router)
print(f"[vaido] started: db={store.path} sarvam_key={'set' if os.environ.get('SARVAM_API_KEY', '').strip() else 'not set'}",
      flush=True)


def sarvam_enabled() -> bool:
    return bool(os.environ.get("SARVAM_API_KEY", "").strip())


from collections import deque  # noqa: E402

LAST_ERRORS: deque = deque(maxlen=25)  # recent Sarvam/browser voice failures, for debugging (no audio, no text)
SARVAM_STATE = {"status": "ok", "since": 0.0}  # "no_credits" / "invalid_key" after such an error
RECHECK_S = 300  # after 5 min, try Sarvam again (e.g. credits were added)


def sarvam_status() -> str:
    if not sarvam_enabled():
        return "key_not_set"
    if outage.on():
        return "simulated_outage"
    if SARVAM_STATE["status"] != "ok" and time.time() - SARVAM_STATE["since"] > RECHECK_S:
        SARVAM_STATE["status"] = "ok"
    return SARVAM_STATE["status"]


def note_error(source: str, where: str, code: str, detail: str = "", **extra) -> None:
    LAST_ERRORS.append({"at": time.strftime("%H:%M:%S"), "source": source, "where": where, "code": code,
                        "detail": detail[:200], **extra})
    print(f"[voice-error] {source} {where} {code} {detail[:200]} {extra}", flush=True)


def sarvam_error(e: "sarvam.SarvamError", where: str = "", **extra) -> JSONResponse:
    note_error("server", where, e.code, str(e), status=e.status, **extra)
    if e.code in ("no_credits", "invalid_key"):
        SARVAM_STATE.update(status=e.code, since=time.time())
    return JSONResponse({"error": e.code, "message": str(e)}, status_code=503 if e.status >= 500 else 502)


def limited(request: Request) -> JSONResponse | None:
    """Per-IP rate limit (limits.PER_IP_PER_MIN). Returns a 429 response if over the limit."""
    if not limits.check_ip(limits.client_ip(request)):
        return JSONResponse({"error": "rate_limited", "message": "Too many requests: using browser voice"},
                            status_code=429)
    return None


def simulated_outage() -> JSONResponse:
    return JSONResponse({"error": "simulated_outage", "message": "Sarvam outage (simulated): using the fallback"},
                        status_code=503)


def daily_cap_reached() -> JSONResponse:
    return JSONResponse({"error": "daily_cap", "message": "Daily Sarvam limit reached: using browser voice"},
                        status_code=429)


def key_not_set() -> JSONResponse:
    return JSONResponse({"error": "key_not_set", "message": "Sarvam key not set: using browser voice"},
                        status_code=503)


# ---------------------------------------------------------------- models

class UnderstandIn(BaseModel):
    text: str = ""
    lang: str = "te"
    context: dict = Field(default_factory=dict)  # {expect: yes_no|navigation|question|choose_medicine, candidates: [...]}


class AnswerIn(BaseModel):
    intent: str
    lang: str = "te"
    medicine_id: str | None = None
    candidates: list[str] | None = None
    slot: str | None = None
    time: str | None = None


class DoseLogIn(BaseModel):
    medicine_ids: list[str]
    status: Literal["taken", "missed"]
    time: str  # "20:00"


class ParseIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class DraftIn(BaseModel):
    draft: dict
    lang: str = "te"


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    lang: str = "te"


# ---------------------------------------------------------------- basics

@app.get("/api/health")
def health():
    return {"ok": True, "app": "vaido", "sarvam": sarvam_enabled(), "sarvam_status": sarvam_status(),
            "models": llm.providers(), "version": os.environ.get("RENDER_GIT_COMMIT", "local")[:7],
            "logins": vaido_auth.enabled(), "backup": vaido_backup.public_status()}


@app.get("/api/config")
def config():
    return {
        "sarvam_enabled": sarvam_enabled(),
        "sarvam_status": sarvam_status(),
        "languages": [{"id": k, **v} for k, v in i18n.LANGS.items()],
        "default_lang": i18n.DEFAULT_LANG,
        "slots": schedule.all_slots(),
        "patient": schedule.load()["patient"],
        "medical_advice_line": vaido_api.MEDICAL_ADVICE_LINE,
        "public_demo": os.environ.get("PUBLIC_DEMO") == "1",
        "logins": vaido_auth.enabled(),
    }


@app.get("/api/strings")
def strings(lang: str = "te"):
    lang = i18n.norm_lang(lang)
    data = i18n.strings(lang)
    data["phrases"]["welcome"] = data["phrases"]["welcome"].format(patient=schedule.patient_name(lang))
    data["slot_labels"] = {s: i18n.time_phrase(s, lang, "is") for s in schedule.all_slots()}
    return data


# ---------------------------------------------------------------- prescription & schedule

@app.get("/api/prescription")
def prescription(lang: str = "te"):
    lang = i18n.norm_lang(lang)
    day = today()
    meds = [schedule.med_view(m, lang, day, store.first_run) for m in schedule.medicines()]
    return {
        "lang": lang,
        "confirmed_by": schedule.load()["confirmed_by"],
        "medicines": [m for m in meds if m["active"]],
        "listen_intro": i18n.t("listen_intro", lang, n=sum(m["active"] for m in meds)),
        "listen_done": i18n.t("listen_done", lang),
    }


@app.get("/api/schedule/now")
def schedule_now(time: str = Query("20:00", pattern=r"^\d{1,2}:\d{2}$"), lang: str = "te"):
    lang = i18n.norm_lang(lang)
    slot = schedule.slot_for(time)
    if not slot:
        return {"time": time, "slot": None, "doses": [],
                "text": i18n.t("ans_none_at_time", lang, time=i18n.time_phrase(time, lang))}
    out = schedule.reminder(slot, lang, today(), store.first_run)
    out["time"] = time
    out["statuses"] = {d["id"]: store.status_of(today(), slot, d["id"]) for d in out["doses"]}
    rel = out["food"] or "after"
    out["followups"] = {
        "confirm_taken": i18n.t("confirm_taken", lang),
        "confirm_missed": i18n.t("confirm_missed", lang),
        "reask": i18n.t("reask", lang),
        "logged_taken": i18n.t("logged_taken", lang),
        "logged_missed": i18n.t("logged_missed", lang, food=i18n.food(rel, lang)),
    }
    return out


# ---------------------------------------------------------------- understanding & answers

@app.post("/api/understand")
def understand(body: UnderstandIn, request: Request):
    lang = i18n.norm_lang(body.lang)
    expect = body.context.get("expect", "question")
    candidates = body.context.get("candidates") or None
    if expect == "language":
        picked = intents.detect_language(body.text)
        return {"intent": "choose_language" if picked else ("empty" if not body.text.strip() else "unclear"),
                "value": picked, "confidence": 0.9 if picked else 0.0, "source": "keywords", "text": body.text}
    result = intents.keyword_understand(body.text, expect, candidates)
    use_llm = (sarvam_status() == "ok" and body.text.strip()
               and (expect == "question" or result["intent"] == "unclear")
               and result["intent"] != "out_of_scope")  # safety answer is fixed: don't spend a call
    if use_llm:
        if limited(request) is None and limits.take_daily():
            try:
                result = intents.merge_llm(result, intents.llm_understand(body.text, expect, candidates))
            except sarvam.SarvamError as e:
                sarvam_error(e, "understand")
                result["llm_error"] = e.code
        else:
            result["llm_error"] = "rate_limited"
    if result["intent"] not in ("unclear", "empty") and result["confidence"] < intents.MIN_CONFIDENCE:
        result["intent"] = "unclear"
    result["lang"] = lang
    return result


def week_summary(lang: str) -> dict:
    days = store.week()
    past = [d for d in days if not d["is_today"]] + [d for d in days if d["is_today"] and (d["taken"] or d["missed"])]
    taken = sum(d["taken"] for d in past)
    missed = sum(d["missed"] for d in past)
    total = taken + missed
    text = i18n.t("week_summary", lang, taken=taken, total=total) + " " + (
        i18n.t("week_missed", lang, missed=missed) if missed else i18n.t("week_perfect", lang))
    return {"days": days, "taken": taken, "missed": missed, "total": total, "text": text}


@app.post("/api/answer")
def answer(body: AnswerIn):
    lang = i18n.norm_lang(body.lang)
    if body.intent == "week_summary":
        return {"text": week_summary(lang)["text"], "intent": body.intent}
    slot = body.slot or schedule.slot_for(body.time)
    out = schedule.answer(body.intent, lang, today(), store.first_run, body.medicine_id, body.candidates, slot)
    out["intent"] = body.intent
    if out.get("clarify"):
        out["options"] = [schedule.med_view(schedule.med_by_id(m), lang, today(), store.first_run)
                          for m in out["clarify"]]
    return out


# ---------------------------------------------------------------- dose log, week, alerts

def alert_text(a: dict, lang: str) -> str:
    patient = schedule.patient_name(lang)
    if a["kind"] == "repeat_miss":
        med = schedule.med_by_id(a["medicine_id"])
        return i18n.t("alert_repeat_miss", lang, patient=patient, med=med["label"][lang] if med else a["medicine_id"],
                      time=i18n.time_phrase(a["slot"], lang, "is"))
    return i18n.t("alert_many_missed", lang, patient=patient, count=a.get("count", 3))


@app.post("/api/dose-log")
def dose_log(body: DoseLogIn, lang: str = "te"):
    slot = schedule.slot_for(body.time)
    if not slot:
        return JSONResponse({"error": "no_dose_at_time"}, status_code=400)
    valid = {m["id"] for m in schedule.medicines()}
    ids = [m for m in body.medicine_ids if m in valid]
    new_alerts = store.log_doses(today(), slot, ids, body.status)
    return {"ok": True, "slot": slot, "logged": ids, "status": body.status,
            "alerts": [{**a, "text": alert_text(a, i18n.norm_lang(lang))} for a in new_alerts]}


@app.get("/api/week")
def week(lang: str = "te"):
    return week_summary(i18n.norm_lang(lang))


@app.get("/api/alerts")
def alerts(lang: str = "en"):
    lang = i18n.norm_lang(lang)
    return {"alerts": [{**a, "text": alert_text(a, lang)} for a in store.alerts()]}


@app.get("/api/family")
def family(lang: str = "en"):
    """Caregiver view: today's doses + alerts."""
    lang = i18n.norm_lang(lang)
    doses = []
    for d in store.day_doses():
        med = schedule.med_by_id(d["medicine_id"])
        doses.append({**d, "label": med["label"][lang], "name": med["name"], "pill": med["pill"],
                      "time_label": i18n.time_phrase(d["slot"], lang, "is")})
    return {"patient": schedule.patient_name(lang), "today": today().isoformat(), "doses": doses,
            "alerts": alerts(lang)["alerts"], "week": week_summary(lang)}


@app.post("/api/demo/reset")
def demo_reset():
    store.reset()
    return {"ok": True, "first_run": store.first_run.isoformat()}


# ---------------------------------------------------------------- pharmacist (voice entry -> review -> confirm)

@app.get("/api/pharmacist/options")
def pharmacist_options():
    return {**pharmacy.options(), "sarvam_enabled": sarvam_status() == "ok"}


@app.get("/api/pharmacist/medicines")
def pharmacist_medicines():
    meds = schedule.medicines()
    return {"medicines": [{**m, "time_labels": [i18n.time_phrase(t, "en", "is") for t in m["times"]]} for m in meds],
            "is_sample": schedule._current is None}


@app.post("/api/pharmacist/parse")
def pharmacist_parse(body: ParseIn, request: Request):
    """Spoken/typed line -> draft. The model only fills fields; the pharmacist reviews everything."""
    if not sarvam_enabled():
        return key_not_set()
    if (r := limited(request)):
        return r
    if not limits.take_daily():
        return daily_cap_reached()
    try:
        draft = pharmacy.parse_line(body.text)
    except sarvam.SarvamError as e:
        return sarvam_error(e, "pharmacist_parse")
    return {"draft": draft, "missing": pharmacy.missing(draft), "source": "sarvam"}


def _complete_draft(raw: dict) -> tuple[dict | None, JSONResponse | None]:
    draft = pharmacy.normalise(raw)
    if (miss := pharmacy.missing(draft)):
        return None, JSONResponse({"error": "incomplete", "missing": miss}, status_code=422)
    return draft, None


@app.post("/api/pharmacist/preview")
def pharmacist_preview(body: DraftIn):
    """Exactly what the patient will see and hear, before anything is saved."""
    draft, err = _complete_draft(body.draft)
    if err:
        return err
    day = today()
    med = pharmacy.build_medicine(draft, (day - store.first_run).days)
    return schedule.med_view(med, i18n.norm_lang(body.lang), day, store.first_run)


@app.post("/api/pharmacist/confirm")
def pharmacist_confirm(body: DraftIn):
    draft, err = _complete_draft(body.draft)
    if err:
        return err
    med = pharmacy.build_medicine(draft, (today() - store.first_run).days)
    meds = [m for m in schedule.medicines() if m["id"] != med["id"]] + [med]  # same name replaces
    store.save_medicines(meds)
    return {"ok": True, "medicine": med, "count": len(meds)}


@app.delete("/api/pharmacist/medicine/{med_id}")
def pharmacist_remove(med_id: str):
    meds = [m for m in schedule.medicines() if m["id"] != med_id]
    if len(meds) == len(schedule.medicines()):
        return JSONResponse({"error": "not_found"}, status_code=404)
    store.save_medicines(meds)
    return {"ok": True, "count": len(meds)}


# ---------------------------------------------------------------- voice (Sarvam)

@app.post("/api/tts")
def tts(body: TtsIn, request: Request):
    if not sarvam_enabled():
        return key_not_set()
    lang = i18n.norm_lang(body.lang)
    if outage.on() and not sarvam.is_cached(body.text, lang):   # recorded audio is local, so it still plays
        return simulated_outage()
    try:
        # Cached/pre-recorded audio costs nothing, so only real Sarvam calls count toward the limits.
        if not sarvam.is_cached(body.text, lang):
            if (r := limited(request)):
                return r
            if not limits.take_daily():
                return daily_cap_reached()
        audio, cached = sarvam.tts(body.text, lang)
    except sarvam.SarvamError as e:
        return sarvam_error(e, "tts")
    SARVAM_STATE["status"] = "ok"
    return {"audio_base64": audio, "format": sarvam.TTS_CODEC, "cached": cached}


@app.post("/api/stt")
async def stt(request: Request, audio: UploadFile = File(...), lang: str = Form("te"), mode: str = Form("transcribe")):
    if not sarvam_enabled():
        return key_not_set()
    if outage.on():
        return simulated_outage()
    if (r := limited(request)):
        return r
    if not limits.take_daily():
        return daily_cap_reached()
    data = await audio.read()
    if len(data) < 1200:  # ~nothing recorded
        return {"transcript": "", "language_code": None}
    t0 = time.time()
    try:
        out = sarvam.stt(data, audio.filename or "speech.webm", audio.content_type,
                         None if lang == "auto" else i18n.norm_lang(lang), mode)
    except sarvam.SarvamError as e:
        return sarvam_error(e, "stt", bytes=len(data), type=audio.content_type, ms=int((time.time() - t0) * 1000))
    out["ms"] = int((time.time() - t0) * 1000)
    if out.get("language_code"):
        out["lang"] = i18n.norm_lang(out["language_code"])
    return out


class ClientLogIn(BaseModel):
    where: str = Field(max_length=40)
    code: str = Field(max_length=60)
    detail: str = Field("", max_length=200)


@app.post("/api/client-log")
def client_log(body: ClientLogIn, request: Request):
    """The browser reports voice failures it handled (timeouts, mic errors) so they can be diagnosed."""
    if limits.check_ip("log:" + limits.client_ip(request)):
        note_error("browser", body.where, body.code, body.detail,
                   ua=(request.headers.get("user-agent") or "")[:80])
    return {"ok": True}


@app.get("/api/sarvam/stats")
def sarvam_stats():
    return {**sarvam.stats, **limits.daily_used(), "status": SARVAM_STATE["status"], "last_errors": list(LAST_ERRORS)}


@app.middleware("http")
async def frontend_cache_headers(request, call_next):
    """Browsers must revalidate the app's HTML/JS/CSS on every load (ETag makes that a cheap 304),
    so a redeploy is never hidden behind a stale cached screen. Fonts never change: cache them for a year."""
    response = await call_next(request)
    path = request.url.path
    if not path.startswith("/api/"):
        response.headers["Cache-Control"] = ("public, max-age=31536000, immutable" if path.startswith("/fonts/")
                                             else "no-cache")
    return response


# Static frontend last, so /api routes win.
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
