"""Pre-generate the Sarvam audio for every sentence the finale demo speaks, so the demo runs with no internet.

    python -m backend.cache_demo_audio             # needs SARVAM_API_KEY; writes to TTS_CACHE_DIR
    python -m backend.cache_demo_audio --dry-run   # list the sentences, call nothing

It replays the Demo script story through the real API on a throwaway database (the live database is never
touched) and records what the counter and the phones would say: consent line, Telugu schedule, Lakshmamma's
calls, Ramesh's Kannada last-days call, the family alert to her son. Audio already cached costs nothing.
The same runner is the end-to-end test of the story (tests/test_demo_story.py).
"""
import argparse
import os
import sys
import tempfile
from pathlib import Path

DIZZY_TE = "బీపీ మాత్ర వేసుకున్న తర్వాత తల తిరుగుతోంది"  # "I feel dizzy after the BP tablet"
# Phase 9: what the pharmacist says at the counter in the Demo script (frontend/screens/demo.js COUNTER_SAYS)
COUNTER_SAYS = [
    "Metformin 500, 1-0-1, after food, regular. Amlodipine 5, రాత్రి ఒకటి, భోజనం తర్వాత, regular, 60 tablets.",
    "confirm",
    "Patient Lakshmamma, phone 98480 22338, Telugu, basic phone, 60 plus. Son Suresh, 98450 12345.",
]
PATIENT_SAYS = "అవును"
# Phase 10 (frontend/screens/demo.js ASK_TE and PHARMACIST_REPLY)
ASK_TE = "నా మందులు ఎప్పుడు వేసుకోవాలి?"  # "When should I take my medicines?" on her call-back
PHARMACIST_REPLY = "Please come to the shop tomorrow morning. I will check your BP. Bring your tablets with you."
# Phase 11 (frontend/screens/demo.js NOTE_TE): her son's voice note, typed in the demo
NOTE_TE = "అమ్మా, నేను సురేష్. మందులు సమయానికి వేసుకో. ఆదివారం ఫోన్ చేస్తాను."
# Vaido's fixed English replies on that path (frontend/screens/counter.js; tests check they still match)
COUNTER_FIXED = [
    "Confirmed 2 lines. Now the patient: name, mobile and language.",
    "Consent recorded.",
    "Schedule played in Telugu. Say enrol.",
    "Lakshmamma is enrolled. The welcome call is booked. Say next patient.",
]


def counter_replies(client, ok) -> tuple[list[str], dict]:
    """Vaido's spoken English replies to COUNTER_SAYS, through the same API the counter calls."""
    heard = [ok(client.post("/api/counter/voice", json={"text": t})) for t in COUNTER_SAYS]
    rows = heard[0]["rows"]
    rb_rows = ok(client.post("/api/counter/readback", json={"rows": rows, "first": 1}))["text"]
    p, f = heard[2]["patient"], heard[2]["family"]
    rb_patient = ok(client.post("/api/counter/readback", json={
        "patient": {"name": p["name"], "phone": p["phone"], "language": p["language"]},
        "family": {"name": f["name"], "relation": f["relation"], "phone": f["phone"],
                   "language": f.get("language") or p["language"]}}))["text"] + " Say tell the patient."
    consent = ok(client.post("/api/counter/voice", json={"text": PATIENT_SAYS, "expect": "consent"}))
    lines = [rb_rows, COUNTER_FIXED[0], rb_patient, *COUNTER_FIXED[1:]]
    return lines, {"rows": rows, "patient": p, "family": f, "command": heard[1].get("command"),
                   "consent": consent.get("answer")}


def run_story(client) -> dict:
    """Drive the 13 Demo-script steps through the API. -> {"spoken": [(text, lang)], "checks": {...}}."""
    spoken: list[tuple[str, str]] = []
    checks: dict = {}

    def ok(r):
        assert r.status_code < 400, (r.request.url, r.status_code, r.text)
        return r.json()

    def say(lines, lang):
        spoken.extend((t, lang) for t in lines if t)

    def ring(path: str) -> dict:
        d = ok(client.get(path))
        assert d["call"] and d["call"]["status"] == "ringing", (path, d)
        return d["call"]

    def call_flow(call: dict, lang: str, keys: list[str], reply: str | None = None) -> list[dict]:
        a = ok(client.post(f"/api/calls/{call['id']}/answer"))
        say([*a["say"], a["menu"]], lang)
        outs = []
        for k in keys:
            r = ok(client.post(f"/api/calls/{call['id']}/key", json={"key": k}))
            say(r["say"], lang)
            if r["then"] == "menu":
                say([r["menu"]], lang)
            if r["then"] == "reply":
                say([r["prompt"]], lang)
                if reply:
                    rr = ok(client.post(f"/api/calls/{call['id']}/reply", json={"text": reply}))
                    say(rr["say"], lang)
                    outs.append(rr)
            outs.append(r)
        ok(client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 25}))
        return outs

    def miss(call: dict):
        ok(client.post(f"/api/calls/{call['id']}/end", json={"answered": False, "duration_s": 0}))

    seeded = ok(client.post("/api/demo/seed"))
    story = ok(client.get("/api/demo/story"))
    lak, rid = story["lakshmamma"], story["ramesh_id"]
    store_id = lak["store_id"]
    store = next(s for s in ok(client.get("/api/pharmacy"))["stores"] if s["id"] == store_id)

    # 1. the pharmacist speaks (hands-free): Vaido fills the form and reads it back in English
    replies, heard = counter_replies(client, ok)
    say(replies, "en")
    checks["voice_rows"] = [(r["name"], r["strength"], r["morning"], r["afternoon"], r["night"], r["food_timing"],
                             r["is_chronic"], r["pack_size"]) for r in heard["rows"]]
    checks["voice_patient"] = heard["patient"]
    checks["voice_command"] = heard["command"]
    checks["voice_consent"] = heard["consent"]
    # 2. "tell the patient": consent line and schedule, read aloud in Telugu; then the enrolment the counter posts
    say([ok(client.get(f"/api/consent-line?store_id={store_id}&lang=te"))["text"]], "te")
    p = ok(client.post("/api/patients", json={"store_id": store_id, "name": lak["name"], "phone": lak["phone"],
                                              "language": "te", "age_band": lak["age_band"], "has_smartphone": False,
                                              "family": lak["family"]}))
    rx = ok(client.post("/api/prescriptions", data={"patient_id": p["id"], "doctor_name": ""}))
    meds = [{**m, "confirmed": True} for m in story["lakshmamma_rx"]]
    ok(client.post(f"/api/prescriptions/{rx['id']}/confirm", json={"confirmed_by": store["pharmacist_name"],
                                                                   "medicines": meds}))
    purposes = {"reminders": True, "refill_calls": True, "family_alerts": True}
    sched = ok(client.post("/api/counter/schedule-text", json={"store_id": store_id, "language": "te",
                                                                "medicines": meds, "calls": True}))
    say([sched["text"]], "te")
    ok(client.post("/api/consents", json={"patient_id": p["id"], "purposes": purposes, "recorded_by": store["pharmacist_name"],
                                          "language": "te"}))
    enrol = ok(client.post("/api/enrol", json={"patient_id": p["id"], "prescription_id": rx["id"], "enrol_seconds": 19}))
    checks["enrolled"] = enrol["ok"] and p["id"] == lak["id"]
    pid = p["id"]

    # 3. she forgets: a missed call, Vaido calls back, she asks in Telugu and hears only her confirmed schedule
    ok(client.post(f"/api/phone/{pid}/missed-call", json={"delay_s": 0}))
    cb = ring(f"/api/phone/{pid}")
    checks["ask_type"] = cb["type"]
    a = ok(client.post(f"/api/calls/{cb['id']}/answer"))
    say([*a["say"], a["menu"]], "te")
    asked = ok(client.post(f"/api/calls/{cb['id']}/ask", json={"text": ASK_TE}))
    say([*asked["say"], asked.get("menu")], "te")
    checks["ask_intent"] = asked["intent"]
    ok(client.post(f"/api/calls/{cb['id']}/end", json={"answered": True, "duration_s": 30}))

    # 4. her son sends a voice note; the pharmacist approves it
    ok(client.post(f"/api/family/{pid}/voice-note", data={"text": NOTE_TE}))
    note = next(n for n in ok(client.get(f"/api/voice-notes?store_id={store_id}"))["notes"] if n["patient_id"] == pid)
    checks["note_flags"] = note["flags"]
    checks["note_status"] = ok(client.post(f"/api/voice-notes/{note['id']}/review",
                                           json={"approve": True, "reviewed_by": "Ravi Kumar"}))["status"]

    # 5. +1 day: the day-after dose check plays his note after naming the pharmacy, she presses 1
    ok(client.post("/api/clock", json={"action": "days", "days": 1}))
    c3 = ring(f"/api/phone/{pid}")
    checks["step3_type"] = c3["type"]
    call_flow(c3, "te", ["1"])
    checks["note_played"] = (NOTE_TE, "te") in spoken

    # 5. +6 days: weekly dose check, she presses 2 and says she feels dizzy -> pharmacist alert
    ok(client.post("/api/clock", json={"action": "days", "days": 6}))
    c4 = ring(f"/api/phone/{pid}")
    outs = call_flow(c4, "te", ["2"], reply=DIZZY_TE)
    inbox = ok(client.get(f"/api/inbox?store_id={store_id}"))["alerts"]
    checks["step4_alert"] = any(a["patient_id"] == pid for a in inbox)
    checks["step4_category"] = outs[0].get("category")

    # 6. the pharmacist replies in English; she hears it in Telugu (translation shipped for the demo message)
    alert = next(x for x in inbox if x["patient_id"] == pid)
    pv = ok(client.post(f"/api/inbox/{alert['id']}/reply/preview", json={"text": PHARMACIST_REPLY}))
    ok(client.post(f"/api/inbox/{alert['id']}/reply/send", json={"text": PHARMACIST_REPLY, "translated": pv["translated"],
                                                                  "back": pv["back"], "sent_by": store["pharmacist_name"]}))
    cm = ring(f"/api/phone/{pid}")
    checks["reply_type"] = cm["type"]
    checks["reply_translated"] = pv["translated"]
    checks["reply_back"] = pv["back"]
    call_flow(cm, "te", ["1"])

    # 7. jump to the refill date: refill call, she presses 1 -> pickup queue
    ok(client.post("/api/clock", json={"action": "next_call", "patient_id": pid, "call_type": "refill_due"}))
    c5 = ring(f"/api/phone/{pid}")
    call_flow(c5, "te", ["1"])
    orders = [o for o in ok(client.get(f"/api/refills?store_id={store_id}"))["orders"] if o["patient_id"] == pid]
    checks["step5_order"] = bool(orders)
    order = orders[0]

    # 8. pharmacist packs it: "your medicine is ready" call, she presses 1
    ok(client.post(f"/api/refills/{order['id']}/ready"))
    c6 = ring(f"/api/phone/{pid}")
    checks["step6_type"] = c6["type"]
    call_flow(c6, "te", ["1"])

    # 9. she collects it
    checks["step7"] = ok(client.post(f"/api/refills/{order['id']}/collected"))["status"]

    # 10. Ramesh, day 4 of 5: antibiotic last-days call in Kannada
    ok(client.post("/api/demo/ramesh"))
    c8 = ring(f"/api/phone/{rid}")
    checks["step8_type"] = c8["type"]
    call_flow(c8, "kn", ["1"])

    # 11. Lakshmamma does not answer twice -> family alert to her son
    for _ in range(2):
        ok(client.post("/api/clock", json={"action": "next_call", "patient_id": pid}))
        miss(ring(f"/api/phone/{pid}"))
    fam_call = ok(client.get(f"/api/family/phone/{pid}"))["call"]
    checks["step9_family"] = bool(fam_call and fam_call["status"] == "ringing")
    if fam_call:
        call_flow(fam_call, lak["family"]["language"], ["2"])

    # 13. owner dashboard: the closing briefing in Telugu and the payback card
    owner = ok(client.get("/api/owner/summary"))
    brief = ok(client.get("/api/owner/briefing?lang=te"))
    say(brief["lines"], "te")
    checks["briefing"] = brief["lines"]
    checks["payback"] = owner["payback"]
    checks["step10_headline"] = owner["headline_rs"]
    checks["patients"] = seeded["patients"]
    seen, uniq = set(), []
    for t in spoken:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return {"spoken": uniq, "checks": checks}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="list the sentences, call nothing")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DB_PATH"] = str(Path(tmp) / "story.db")  # never the live database
        from fastapi.testclient import TestClient
        from . import sarvam_client as sarvam
        from .main import app
        result = run_story(TestClient(app))
    spoken = result["spoken"]
    todo = [(t, lang) for t, lang in spoken if not sarvam.is_cached(t, lang)]
    print(f"{len(spoken)} sentences in the demo story, {len(spoken) - len(todo)} already cached, {len(todo)} to fetch.")
    if args.dry_run:
        for t, lang in spoken:
            print(f"  [{lang}] {t}")
        return
    if todo and not sarvam.enabled():
        sys.exit("SARVAM_API_KEY is not set: cannot fetch audio. The demo will use the browser's voice.")
    failed = 0
    for i, (t, lang) in enumerate(todo, 1):
        try:
            sarvam.tts(t, lang)
            print(f"  {i}/{len(todo)} [{lang}] cached")
        except sarvam.SarvamError as e:
            failed += 1
            print(f"  {i}/{len(todo)} [{lang}] FAILED: {e.code}")
    print(f"Done. Audio cache: {sarvam.CACHE_DIR}" + (f" ({failed} failed)" if failed else ""))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
