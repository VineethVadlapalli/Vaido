"""Demo data for the finale: one pharmacy, three stores, the three story patients and ~120 more.

Run:  python -m backend.seed_demo            (replaces all Vaido data with the demo pharmacy)
      python -m backend.seed_demo --count 60

Everything created here is DEMO DATA and is marked so (patients.is_demo, shown on screen):
  is_demo = 1  story patients the demo script drives live (Lakshmamma, Ramesh)
  is_demo = 2  simulated patients: their calls and refills are written by `simulate()`, which runs at seed
               time (30+ days of history) and again whenever the demo clock moves, so the pharmacy keeps
               living while the presenter jumps days. Simulated patients never get a 'scheduled' call, so they
               never ring the demo phone or flood the pharmacist's inbox.
Nothing here gives advice: doses are the usual prescription patterns a pharmacist would type at the counter.
Round 2 tables are not touched.
"""
import argparse
import json
import random
from datetime import date, datetime, timedelta

from fastapi import APIRouter

from . import privacy, vaido_api, vaido_meds
from .vaido_api import at, clock_now, days_per_pack, iso

router = APIRouter()

SEED = 2026
DEFAULT_COUNT = 120
SIM_STEP_MIN = 30           # re-simulate at most every 30 demo minutes (the phone polls every 2 s)
HISTORY_DAYS = (6, 80)        # simulated patients enrolled 6 to 80 days before today
CALL_ANSWER = 0.84            # share of simulated calls answered
COURSE_COMPLETERS = 0.82      # simulated antibiotic patients who answer (and take) every course day
PROBLEM_SHARE = 0.06          # answered dose checks where the patient pressed 2
REFILL_KEPT_IF_ANSWERED = 0.88
REFILL_KEPT_IF_MISSED = 0.45
VAIDO_TABLES = ("support_questions", "tickets", "billing_rows", "family_notices", "family_voice_notes", "pharmacist_messages", "alerts", "refill_orders", "calls",
                "courses", "medicines", "prescriptions", "consents", "family_contacts", "patients")

# Story patients. Phones match backend/data/sample_bill_export.csv where a bill line should match.
LAKSHMAMMA = {"name": "Lakshmamma", "phone": "+919848022338", "language": "te", "age_band": "60+",
              "has_smartphone": 0, "store": 1,
              "family": {"name": "Suresh", "relation": "Son, Bengaluru", "phone": "+919845012345", "language": "te"}}
# What the pharmacist types for her at the counter (the demo script fills the form with exactly this).
LAKSHMAMMA_RX = [
    {"name": "Metformin", "strength": "500 mg", "morning": 1, "afternoon": 0, "night": 1, "food_timing": "after",
     "is_chronic": True, "pack_size": 60, "unit_price": 2.0},
    {"name": "Amlodipine", "strength": "5 mg", "morning": 0, "afternoon": 0, "night": 1, "food_timing": "after",
     "is_chronic": True, "pack_size": 60, "unit_price": 2.0},
]
RAMESH = {"name": "Ramesh", "phone": "+919742055501", "language": "kn", "age_band": "under 40", "has_smartphone": 1,
          "store": 1}
RAMESH_RX = {"name": "Amoxicillin", "strength": "500 mg", "morning": 1, "afternoon": 1, "night": 1,
             "food_timing": "after", "duration_days": 5, "is_antibiotic": 1, "pack_size": 15, "unit_price": 7.0}
SUNITA = {"name": "Sunita Sharma", "phone": "+919849066602", "language": "hi", "age_band": "40-59", "has_smartphone": 1,
          "store": 1}
SUNITA_RX = {"name": "Levothyroxine", "strength": "50 mcg", "morning": 1, "food_timing": "before", "pack_size": 30,
             "unit_price": 1.8}
# Simulated patients whose phones are in the sample bill export, so "Import the sample" matches real refills.
BILL_PATIENTS = [
    ({"name": "Venkata Ramana", "phone": "+919440011223", "language": "te", "age_band": "60+", "store": 1},
     ("Telmisartan", 1, 0, 0)),
    ({"name": "Fathima Begum", "phone": "+919000012345", "language": "hi", "age_band": "40-59", "store": 1},
     ("Amlodipine", 0, 0, 1)),
]

FIRST = {
    "te": ["Venkatamma", "Subbarao", "Lakshmi", "Narayana", "Padma", "Srinivasulu", "Ramanamma", "Koteswara Rao",
           "Saraswathi", "Chandrasekhar", "Anjamma", "Prasad", "Vijaya", "Sambasiva", "Kamala", "Ramaiah",
           "Bhagyamma", "Seshagiri", "Nagamani", "Mallikarjuna", "Sujatha", "Rajeswari", "Gopal", "Durga"],
    "hi": ["Rajesh", "Sunita", "Mohan", "Geeta", "Imran", "Kavita", "Anil", "Shabana", "Ramesh", "Pooja"],
    "kn": ["Manjunath", "Shobha", "Basavaraj", "Kaveri", "Nagaraj", "Shantamma"],
    "en": ["Joseph", "Mary", "David", "Grace", "Thomas", "Ruth"],
}
SURNAME = {"te": ["Reddy", "Naidu", "Chowdary", "Rao", "Shaik", "Setty", "Varma", "Goud", ""],
           "hi": ["Sharma", "Gupta", "Khan", "Verma", "Singh", ""],
           "kn": ["Gowda", "Hegde", "Shetty", ""], "en": ["D'Souza", "Thomas", "Fernandes", ""]}
# (generic, morning, afternoon, night) usual long-term patterns
CHRONIC = [("Metformin", 1, 0, 1), ("Metformin", 1, 1, 1), ("Glimepiride", 1, 0, 0), ("Amlodipine", 0, 0, 1),
           ("Telmisartan", 1, 0, 0), ("Losartan", 1, 0, 0), ("Atorvastatin", 0, 0, 1), ("Rosuvastatin", 0, 0, 1),
           ("Levothyroxine", 1, 0, 0), ("Metoprolol", 1, 0, 1), ("Clopidogrel", 0, 1, 0), ("Aspirin", 0, 1, 0),
           ("Vildagliptin", 1, 0, 1)]
ANTIBIOTIC = [("Amoxicillin", 1, 1, 1, 5), ("Azithromycin", 1, 0, 0, 3), ("Cefixime", 1, 0, 1, 7),
              ("Amoxicillin-Clavulanate", 1, 0, 1, 5), ("Doxycycline", 1, 0, 1, 7)]


def db():
    return vaido_api.db


def catalogue(generic: str) -> dict:
    hit = vaido_meds.lookup(generic)
    return {"name": hit["generic"], "strength": hit["strength"], "price": hit["price"]} if hit else \
        {"name": generic, "strength": "", "price": 5.0}


def real_now() -> datetime:
    return clock_now() - timedelta(minutes=vaido_api.clock_offset())


# ------------------------------------------------------------------ reset + seed

def reset() -> None:
    """Delete every Vaido patient record and put the demo clock back to real time. Stores are kept."""
    db().seed_base()
    with db().conn() as c:
        for t in VAIDO_TABLES:
            c.execute(f"DELETE FROM {t}")
        c.execute("DELETE FROM sqlite_sequence WHERE name IN (%s)" % ",".join("?" * len(VAIDO_TABLES)), VAIDO_TABLES)
        c.execute("INSERT INTO clock(id, offset_minutes) VALUES (1, 0) ON CONFLICT(id) DO UPDATE SET offset_minutes = 0")


def add_patient(c, p: dict, is_demo: int, enrolled: datetime | None, seconds: float | None) -> int:
    return c.execute("INSERT INTO patients(store_id, name, phone, phone_enc, phone_hash, language, age_band, "
                     "has_smartphone, enrolled_at, enrol_seconds, is_demo, sim_until) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (p["store"], p["name"], *privacy.protect(p["phone"]), p["language"], p.get("age_band", ""),
                      int(p.get("has_smartphone", 0)), iso(enrolled) if enrolled else None, seconds, is_demo,
                      iso(enrolled) if enrolled and is_demo == 2 else None)).lastrowid


def add_consent(c, pid: int, lang: str, when: datetime, purposes: dict, by: str) -> None:
    c.execute("INSERT INTO consents(patient_id, purposes, method, language, recorded_by, created_at) "
              "VALUES (?, ?, 'verbal_at_counter', ?, ?, ?)", (pid, json.dumps(purposes), lang, by, iso(when)))


def add_rx(c, pid: int, when: datetime, meds: list[dict], by_doctor: str = "") -> list[int]:
    rx = c.execute("INSERT INTO prescriptions(patient_id, doctor_name, confirmed_by_pharmacist, confirmed_at) "
                   "VALUES (?, ?, 1, ?)", (pid, by_doctor, iso(when))).lastrowid
    ids = []
    for m in meds:
        ids.append(c.execute(
            "INSERT INTO medicines(prescription_id, name, strength, morning, afternoon, night, food_timing, duration_days, "
            "is_antibiotic, is_chronic, pack_size, unit_price, start_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (rx, m["name"], m.get("strength", ""), m.get("morning", 0), m.get("afternoon", 0), m.get("night", 0),
             m.get("food_timing", "after"), m.get("duration_days"), int(m.get("is_antibiotic", 0)),
             int(m.get("is_chronic", 0)), m.get("pack_size"), m.get("unit_price"), when.date().isoformat())).lastrowid)
    return ids


def chronic_row(generic: str, mo: int, af: int, ni: int, days: int = 30) -> dict:
    hit = catalogue(generic)
    return {"name": hit["name"], "strength": hit["strength"], "morning": mo, "afternoon": af, "night": ni,
            "food_timing": "before" if generic == "Levothyroxine" else "after", "is_chronic": 1,
            "pack_size": (mo + af + ni) * days, "unit_price": hit["price"]}


def phone_for(rng: random.Random, used: set[str]) -> str:
    while True:
        p = f"+91{rng.choice('6789')}{rng.randrange(10 ** 8, 10 ** 9)}"
        if p not in used:
            used.add(p)
            return p


def seed(count: int = DEFAULT_COUNT) -> dict:
    reset()
    db().load_sample_pharmacy()   # sample data is opt-in: it brings its own made-up chain of three stores
    rng = random.Random(SEED)
    now = real_now()
    stores = {s["id"]: s for s in db().pharmacy()["stores"]}
    used = {LAKSHMAMMA["phone"], RAMESH["phone"], SUNITA["phone"], *(p["phone"] for p, _ in BILL_PATIENTS)}
    with db().conn() as c:
        # Lakshmamma arrives at the counter today: a known customer (phone + son on file), not enrolled yet.
        lid = add_patient(c, LAKSHMAMMA, 1, None, None)
        f = LAKSHMAMMA["family"]
        c.execute("INSERT INTO family_contacts(patient_id, name, relation, phone, phone_enc, phone_hash, language) "
                  "VALUES (?, ?, ?, ?, ?, ?, ?)", (lid, f["name"], f["relation"], *privacy.protect(f["phone"]), f["language"]))
        # Ramesh: enrolled 3 days ago on a 5-day course (the script re-bases him to the demo clock at step 6).
        rid = add_patient(c, RAMESH, 1, now - timedelta(days=3), 17.0)
        add_consent(c, rid, "kn", now - timedelta(days=3), {"reminders": True, "refill_calls": True,
                                                            "family_alerts": False}, stores[1]["pharmacist_name"])
        # Sunita and the simulated crowd
        crowd = [(SUNITA, [chronic_row("Levothyroxine", 1, 0, 0)], 21)]
        crowd += [(p, [chronic_row(g, mo, af, ni)], rng.randint(12, 40)) for p, (g, mo, af, ni) in BILL_PATIENTS]
        towns = [1] * 5 + [2] * 3 + [3] * 2
        for _ in range(max(0, count - len(crowd))):
            lang = rng.choices(["te", "hi", "kn", "en"], [76, 12, 6, 6])[0]
            name = f"{rng.choice(FIRST[lang])} {rng.choice(SURNAME[lang])}".strip()
            meds = [chronic_row(*x) for x in rng.sample(CHRONIC, rng.choices([1, 2, 3], [45, 40, 15])[0])]
            if rng.random() < 0.15:
                meds = meds[:1] if rng.random() < 0.5 else []
                g, mo, af, ni, d = rng.choice(ANTIBIOTIC)
                hit = catalogue(g)
                meds.append({"name": hit["name"], "strength": hit["strength"], "morning": mo, "afternoon": af,
                             "night": ni, "food_timing": "after", "duration_days": d, "is_antibiotic": 1,
                             "pack_size": (mo + af + ni) * d, "unit_price": hit["price"]})
            p = {"name": name, "phone": phone_for(rng, used), "language": lang,
                 "age_band": rng.choices(["60+", "40-59", "under 40"], [55, 35, 10])[0],
                 "has_smartphone": rng.random() < 0.35, "store": rng.choice(towns)}
            crowd.append((p, meds, rng.randint(*HISTORY_DAYS)))
        for p, meds, ago in crowd:
            when = (now - timedelta(days=ago)).replace(hour=rng.randint(9, 20), minute=rng.choice([5, 20, 35, 50]),
                                                       second=0)
            pid = add_patient(c, p, 2, when, round(rng.uniform(13, 29), 1))
            calls_ok = rng.random() > 0.05
            add_consent(c, pid, p["language"], when, {"reminders": calls_ok, "refill_calls": calls_ok,
                                                      "family_alerts": False},
                        stores[p["store"]]["pharmacist_name"])
            for mid, m in zip(add_rx(c, pid, when, meds), meds):
                if m.get("duration_days"):
                    c.execute("INSERT INTO courses(medicine_id, start_date, end_date) VALUES (?, ?, ?)",
                              (mid, when.date().isoformat(),
                               (when.date() + timedelta(days=m["duration_days"] - 1)).isoformat()))
                elif m.get("is_chronic"):
                    days = m["pack_size"] // (m["morning"] + m["afternoon"] + m["night"])
                    c.execute("UPDATE medicines SET supply_until = ? WHERE id = ?",
                              ((when.date() + timedelta(days=days)).isoformat(), mid))
    rebase_ramesh(now)
    simulate(now)
    n = db().one("SELECT COUNT(*) AS n FROM patients WHERE enrolled_at IS NOT NULL")["n"]
    return {"ok": True, "patients": n, "lakshmamma_id": lid, "ramesh_id": rid, "now": iso(now)}


# ------------------------------------------------------------------ the simulated pharmacy

def _rng(*key) -> random.Random:
    return random.Random("|".join(map(str, (SEED, *key))))


def _call(c, pid: int, kind: str, t: datetime, answered: bool, key: str | None, mid: int | None = None) -> int:
    return c.execute("INSERT INTO calls(patient_id, medicine_id, type, scheduled_at, status, keypress, duration_s) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (pid, mid, kind, iso(t), "completed" if answered else "no_answer", key,
                      _rng(pid, kind, t).randint(14, 38) if answered else 0)).lastrowid


def _alert(c, p: dict, kind: str, t: datetime, now: datetime, call_id: int | None) -> None:
    age = (now - t).total_seconds() / 86400
    status = "resolved" if age > 2 else "called" if age > 1 else "open"
    c.execute("INSERT INTO alerts(store_id, patient_id, type, status, call_id, created_at, called_at, resolved_at, "
              "resolved_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
              (p["store_id"], p["id"], kind, status, call_id, iso(t),
               iso(t + timedelta(hours=3)) if status != "open" else None,
               iso(t + timedelta(days=1)) if status == "resolved" else None,
               p["pharmacist_name"] if status == "resolved" else None))


def simulate(now: datetime | None = None) -> int:
    """Write what happened to the simulated patients between their last simulated time and `now`:
    dose-check calls, antibiotic course days, refill calls, refills collected or lost, pharmacist alerts."""
    now = now or clock_now()
    pats = db().all("""SELECT p.*, s.pharmacist_name FROM patients p JOIN stores s ON s.id = p.store_id
                       WHERE p.is_demo = 2 AND p.enrolled_at IS NOT NULL AND (p.sim_until IS NULL OR p.sim_until < ?)""",
                    (iso(now - timedelta(minutes=SIM_STEP_MIN)),))
    events = 0
    for p in pats:
        start = datetime.fromisoformat(p["sim_until"] or p["enrolled_at"])
        enrolled = datetime.fromisoformat(p["enrolled_at"])
        consent = vaido_api.active_consent(p["id"]) or {"purposes": {}}
        calls_ok = bool(consent["purposes"].get("reminders"))
        meds = db().all("SELECT m.* FROM medicines m JOIN prescriptions r ON r.id = m.prescription_id "
                        "WHERE r.patient_id = ? ORDER BY m.id", (p["id"],))
        with db().conn() as c:
            # dose checks: daily on antibiotic days, the day after enrolment and weekly for long-term medicines
            days, course_days = set(), set()
            for m in meds:
                if m["is_antibiotic"] and m["duration_days"]:
                    course_days.update(enrolled.date() + timedelta(days=i) for i in range(m["duration_days"]))
            days |= course_days
            # most patients answer every course day; some miss one or two (those courses end incomplete)
            completer = _rng(p["id"], "course").random() < COURSE_COMPLETERS
            for m in meds:
                if m["is_chronic"]:
                    days.add(enrolled.date() + timedelta(days=1))
                    d = enrolled.date() + timedelta(days=7)
                    while d <= now.date():
                        days.add(d)
                        d += timedelta(days=7)
            hhmm = vaido_api.dose_check_time(meds)
            for d in sorted(days):
                t = at(d, hhmm)
                if not (start < t <= now) or not calls_ok:
                    continue
                r = _rng(p["id"], "dose", d)
                answered = r.random() < (CALL_ANSWER if d not in course_days else 0.97 if completer else 0.6)
                key = ("2" if r.random() < PROBLEM_SHARE else "1") if answered else None
                cid = _call(c, p["id"], "dose_check", t, answered, key)
                if key == "2":
                    _alert(c, p, "problem_reported", t, now, cid)
                events += 1
            # antibiotic courses close once their last day is over
            for co in c.execute("""SELECT co.* FROM courses co JOIN medicines m ON m.id = co.medicine_id
                                   JOIN prescriptions r ON r.id = m.prescription_id
                                   WHERE r.patient_id = ? AND co.status = 'active' AND co.end_date < ?""",
                                (p["id"], now.date().isoformat())).fetchall():
                missed = c.execute("""SELECT COUNT(*) FROM calls WHERE patient_id = ? AND type = 'dose_check'
                                      AND status = 'no_answer' AND substr(scheduled_at, 1, 10) BETWEEN ? AND ?""",
                                   (p["id"], co["start_date"], co["end_date"])).fetchone()[0]
                c.execute("UPDATE courses SET status = ?, missed_days = ?, evaluated_at = ? WHERE id = ?",
                          ("completed" if missed == 0 else "incomplete", missed, iso(now), co["id"]))
            # refills: a call 3 days before the run-out, then the patient collects (or does not come back)
            for m in meds:
                per_pack = days_per_pack(m)
                if not per_pack:
                    continue
                run_out = date.fromisoformat(m["supply_until"])
                while True:
                    call_t = at(run_out - timedelta(days=vaido_api.REFILL_LEAD_DAYS), vaido_api.REFILL_CALL_TIME)
                    if call_t > now:
                        break
                    r = _rng(m["id"], run_out)
                    answered = calls_ok and r.random() < CALL_ANSWER
                    kept = r.random() < (REFILL_KEPT_IF_ANSWERED if answered else REFILL_KEPT_IF_MISSED)
                    delivery = answered and r.random() < 0.15
                    if calls_ok and start < call_t:
                        _call(c, p["id"], "refill_due", call_t, answered, ("2" if delivery else "1") if answered
                              else None, m["id"])
                        events += 1
                    value = round(m["pack_size"] * m["unit_price"], 2)
                    if kept:
                        got = call_t + timedelta(days=r.randint(0, 4), hours=r.randint(-1, 8))
                        if got > now:
                            if answered and not c.execute("SELECT 1 FROM refill_orders WHERE medicine_id = ? AND "
                                                          "run_out_date = ?", (m["id"], run_out.isoformat())).fetchone():
                                c.execute("INSERT INTO refill_orders(store_id, patient_id, medicine_id, status, "
                                          "delivery_requested, value_rs, run_out_date, created_at) "
                                          "VALUES (?, ?, ?, 'requested', ?, ?, ?, ?)",
                                          (p["store_id"], p["id"], m["id"], int(delivery), value, run_out.isoformat(),
                                           iso(call_t)))
                            break
                        c.execute("DELETE FROM refill_orders WHERE medicine_id = ? AND run_out_date = ? "
                                  "AND status = 'requested'", (m["id"], run_out.isoformat()))
                        c.execute("INSERT INTO refill_orders(store_id, patient_id, medicine_id, status, delivery_requested, "
                                  "value_rs, run_out_date, created_at, ready_at, collected_at, source) "
                                  "VALUES (?, ?, ?, 'collected', ?, ?, ?, ?, ?, ?, ?)",
                                  (p["store_id"], p["id"], m["id"], int(delivery), value, run_out.isoformat(),
                                   iso(call_t), iso(call_t + timedelta(hours=2)), iso(got),
                                   "call" if answered else "walk_in"))
                        run_out = max(run_out, got.date()) + timedelta(days=per_pack)
                    else:
                        lost_on = run_out + timedelta(days=vaido_api.LOST_AFTER_DAYS + 1)
                        if at(lost_on, "09:00") > now:
                            break
                        c.execute("INSERT INTO refill_orders(store_id, patient_id, medicine_id, status, value_rs, "
                                  "run_out_date, created_at) VALUES (?, ?, ?, 'lost', ?, ?, ?)",
                                  (p["store_id"], p["id"], m["id"], value, run_out.isoformat(), iso(at(lost_on, "09:00"))))
                        run_out = lost_on + timedelta(days=per_pack)  # bought elsewhere; back on our books later
                    events += 1
                c.execute("UPDATE medicines SET supply_until = ? WHERE id = ?", (run_out.isoformat(), m["id"]))
            c.execute("UPDATE patients SET sim_until = ? WHERE id = ?", (iso(now), p["id"]))
    return events


# ------------------------------------------------------------------ Ramesh: day 4 of 5, whatever the demo clock says

def rebase_ramesh(now: datetime | None = None) -> dict | None:
    """Put Ramesh on day 4 of his 5-day amoxicillin course at the current demo time: days 1-3 answered,
    tonight's call is the antibiotic last-days call. Returns the call to ring."""
    now = now or clock_now()
    p = db().one("SELECT * FROM patients WHERE phone_hash = ? AND is_demo = 1", (privacy.phone_hash(RAMESH["phone"]),))
    if not p:
        return None
    day4 = now.date() if at(now.date(), "20:30") > now else now.date() + timedelta(days=1)
    start = day4 - timedelta(days=3)
    with db().conn() as c:
        c.execute("DELETE FROM alerts WHERE patient_id = ?", (p["id"],))
        c.execute("DELETE FROM family_notices WHERE patient_id = ?", (p["id"],))
        c.execute("DELETE FROM calls WHERE patient_id = ?", (p["id"],))
        c.execute("DELETE FROM courses WHERE medicine_id IN (SELECT m.id FROM medicines m JOIN prescriptions r "
                  "ON r.id = m.prescription_id WHERE r.patient_id = ?)", (p["id"],))
        c.execute("DELETE FROM medicines WHERE prescription_id IN (SELECT id FROM prescriptions WHERE patient_id = ?)",
                  (p["id"],))
        c.execute("DELETE FROM prescriptions WHERE patient_id = ?", (p["id"],))
        when = at(start, "18:40")
        (mid,) = add_rx(c, p["id"], when, [RAMESH_RX], "Dr. Hegde")
        c.execute("INSERT INTO courses(medicine_id, start_date, end_date) VALUES (?, ?, ?)",
                  (mid, start.isoformat(), (start + timedelta(days=4)).isoformat()))
        c.execute("UPDATE patients SET enrolled_at = ? WHERE id = ?", (iso(when), p["id"]))
        c.execute("INSERT INTO calls(patient_id, type, scheduled_at, status, keypress, duration_s) "
                  "VALUES (?, 'welcome', ?, 'completed', '1', 21)", (p["id"], iso(when + timedelta(minutes=2))))
        for i in range(3):
            c.execute("INSERT INTO calls(patient_id, type, scheduled_at, status, keypress, duration_s) "
                      "VALUES (?, 'dose_check', ?, 'completed', '1', 18)", (p["id"], iso(at(start + timedelta(days=i), "20:30"))))
        ids = [c.execute("INSERT INTO calls(patient_id, medicine_id, type, scheduled_at) VALUES (?, ?, "
                         "'antibiotic_last_days', ?)", (p["id"], mid, iso(at(d, "20:30")))).lastrowid
               for d in (day4, day4 + timedelta(days=1))]
    return {"patient_id": p["id"], "call_id": ids[0], "at": iso(at(day4, "20:30"))}


def hold_story_calls() -> None:
    """Start of the scripted demo: Ramesh's future calls wait until his step, so clock jumps before it do not
    ring (and miss) them."""
    p = db().one("SELECT id FROM patients WHERE phone_hash = ? AND is_demo = 1", (privacy.phone_hash(RAMESH["phone"]),))
    if p:
        with db().conn() as c:
            c.execute("UPDATE calls SET status = 'skipped' WHERE patient_id = ? AND status IN ('scheduled', 'ringing')",
                      (p["id"],))


# ------------------------------------------------------------------ routes for the Demo script

@router.post("/api/demo/seed")
def demo_seed(count: int = DEFAULT_COUNT):
    """Replace all Vaido data with the demo pharmacy (the Demo script's Start button)."""
    out = seed(max(10, min(count, 400)))
    hold_story_calls()
    return out


@router.get("/api/demo/story")
def demo_story():
    """What the Demo script needs: who Lakshmamma is and what the pharmacist types for her."""
    lak = db().one("SELECT * FROM patients WHERE phone_hash = ? AND is_demo = 1", (privacy.phone_hash(LAKSHMAMMA["phone"]),))
    ram = db().one("SELECT id FROM patients WHERE phone_hash = ? AND is_demo = 1", (privacy.phone_hash(RAMESH["phone"]),))
    fam = db().one("SELECT * FROM family_contacts WHERE patient_id = ?", (lak["id"],)) if lak else None
    return {"seeded": bool(lak), "lakshmamma": {**{k: lak[k] for k in ("id", "name", "language", "age_band", "store_id")},
                                                "phone": LAKSHMAMMA["phone"][3:], "enrolled": bool(lak["enrolled_at"]),
                                                "family": fam and {k: fam[k] for k in ("name", "relation", "language")}
                                                | {"phone": LAKSHMAMMA["family"]["phone"][3:]}} if lak else None,
            "lakshmamma_rx": LAKSHMAMMA_RX, "ramesh_id": ram["id"] if ram else None}


@router.post("/api/demo/ramesh")
def demo_ramesh():
    from .vaido_calls import set_clock, tick
    r = rebase_ramesh()
    if not r:
        return vaido_api.err("not_seeded", 404)
    set_clock(datetime.fromisoformat(r["at"]))
    tick()
    return {**r, "clock": vaido_api.clock()}


def main() -> None:
    ap = argparse.ArgumentParser(description="Replace all Vaido data with the demo pharmacy.")
    ap.add_argument("--count", type=int, default=DEFAULT_COUNT, help="patients in total (default 120)")
    args = ap.parse_args()
    from .store import Store
    store = Store()
    vaido_api.init(store.path)
    out = seed(args.count)
    print(f"Demo pharmacy ready: {out['patients']} enrolled patients across 3 stores, "
          f"Lakshmamma waiting at the Nellore counter. DB: {store.path}")


if __name__ == "__main__":
    main()
