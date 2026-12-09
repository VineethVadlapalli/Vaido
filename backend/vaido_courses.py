"""Vaido antibiotic course guard (Phase 4).

- Every day of an antibiotic course has a dose-check call; the last two days get the special last-days call:
  "Take {medicine} exactly as your doctor prescribed, for N days. Tomorrow is your last day." Never
  "stop when you feel better", never a dose change.
- A day counts as MISSED when that day's call was not answered, or was answered and hung up without pressing 1.
  Pressing 2 (a problem) is not a missed day: it already raised an alert. Days the demo clock jumped past are
  unknown, not missed.
- 2+ missed days during a course -> one 'missed_doses' alert for the pharmacist (and the family hook).
- The day after the course ends it is marked completed (no missed day) or incomplete, and the patient gets a
  short course-end call. Incomplete always means "your pharmacist will call you", with an alert to match.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter

from . import vaido_api
from .vaido_api import clock_now, err, iso

router = APIRouter()

MISSED_ALERT_DAYS = 2
COURSE_END_CALL_TIME = "10:00"
DOSE_TYPES = ("dose_check", "antibiotic_last_days")


def db():
    return vaido_api.db


def antibiotic_courses(where: str, args: tuple) -> list[dict]:
    return db().all(f"""SELECT co.*, m.name, m.strength, m.duration_days, r.patient_id, p.store_id
                        FROM courses co JOIN medicines m ON m.id = co.medicine_id
                        JOIN prescriptions r ON r.id = m.prescription_id JOIN patients p ON p.id = r.patient_id
                        WHERE m.is_antibiotic = 1 AND {where} ORDER BY co.start_date, co.id""", args)


def day_outcomes(patient_id: int, start: str, end: str) -> dict[str, str]:
    """{date: taken | missed | problem | unknown | pending} from that day's dose-check call."""
    calls = db().all(f"""SELECT scheduled_at, status, keypress FROM calls
                         WHERE patient_id = ? AND type IN {DOSE_TYPES} AND substr(scheduled_at, 1, 10) BETWEEN ? AND ?
                         ORDER BY scheduled_at""", (patient_id, start, end))
    out: dict[str, str] = {}
    for c in calls:
        if c["keypress"] == "1":
            v = "taken"
        elif c["keypress"] == "2":
            v = "problem"
        elif c["status"] == "no_answer" or (c["status"] == "completed" and not c["keypress"]):
            v = "missed"
        elif c["status"] == "skipped":
            v = "unknown"
        else:
            v = "pending"
        out[c["scheduled_at"][:10]] = v
    return out


def missed_count(course: dict) -> int:
    return sum(1 for v in day_outcomes(course["patient_id"], course["start_date"], course["end_date"]).values()
               if v == "missed")


def raise_missed_alert(course: dict) -> int:
    """One alert per course. If the pharmacist already has an open 'no answer twice' alert for this patient
    (the same missed calls), that alert carries the course note instead of a second card."""
    from . import vaido_calls
    patient = vaido_calls.patient_ctx(course["patient_id"])
    note = f"{vaido_api.spoken_name(course)}: missed days on the course"
    with db().conn() as c:
        same = c.execute("SELECT id, transcript FROM alerts WHERE patient_id = ? AND type = 'no_answer_twice' "
                         "AND status != 'resolved' AND created_at >= ? ORDER BY id DESC LIMIT 1",
                         (course["patient_id"], course["start_date"])).fetchone()
        if same:
            c.execute("UPDATE alerts SET transcript = ? WHERE id = ?",
                      ("; ".join(x for x in (same["transcript"], note) if x), same["id"]))
            c.execute("UPDATE courses SET missed_alert_id = ? WHERE id = ?", (same["id"], course["id"]))
            return same["id"]
    with db().conn() as c:
        alert_id = vaido_calls.add_alert(c, patient, "missed_doses", transcript=note)
        c.execute("UPDATE courses SET missed_alert_id = ? WHERE id = ?", (alert_id, course["id"]))
    vaido_calls.family_hook(course["patient_id"], "missed_doses", key=f"course{course['id']}")
    return alert_id


def check_missed(patient_id: int) -> list[int]:
    """Re-count missed days on the patient's active antibiotic courses; alert once per course at 2+."""
    raised = []
    for co in antibiotic_courses("co.status = 'active' AND r.patient_id = ?", (patient_id,)):
        n = missed_count(co)
        with db().conn() as c:
            c.execute("UPDATE courses SET missed_days = ? WHERE id = ?", (n, co["id"]))
        if n >= MISSED_ALERT_DAYS and not co["missed_alert_id"]:
            raised.append(raise_missed_alert(co))
    return raised


def sweep_courses(now: datetime | None = None) -> list[int]:
    """Close courses whose last day has passed: completed / incomplete, then plan the course-end call."""
    now = now or clock_now()
    today = now.date().isoformat()
    closed = []
    for co in db().all("""SELECT co.*, m.is_antibiotic, r.patient_id FROM courses co
                          JOIN medicines m ON m.id = co.medicine_id JOIN prescriptions r ON r.id = m.prescription_id
                          WHERE co.status = 'active' AND co.end_date < ?""", (today,)):
        from . import vaido_calls
        # a course call still ringing after its day is over was not answered: settle it before judging the course
        for stale in db().all(f"SELECT id FROM calls WHERE patient_id = ? AND type IN {DOSE_TYPES} AND status = 'ringing' "
                              "AND substr(scheduled_at, 1, 10) <= ?", (co["patient_id"], co["end_date"])):
            vaido_calls.mark_no_answer(stale["id"])
        co = {**co, **db().one("SELECT missed_alert_id FROM courses WHERE id = ?", (co["id"],))}
        missed = missed_count(co)
        status = "completed" if missed == 0 else "incomplete"
        with db().conn() as c:
            c.execute("UPDATE courses SET status = ?, missed_days = ?, evaluated_at = ? WHERE id = ?",
                      (status, missed, iso(now), co["id"]))
        if not co["is_antibiotic"]:
            continue
        full = antibiotic_courses("co.id = ?", (co["id"],))[0]
        if status == "incomplete" and not full["missed_alert_id"]:
            raise_missed_alert(full)
        t = vaido_api.at(date.fromisoformat(co["end_date"]) + timedelta(days=1), COURSE_END_CALL_TIME)
        with db().conn() as c:
            c.execute("INSERT INTO calls(patient_id, medicine_id, type, scheduled_at) VALUES (?, ?, 'course_end', ?)",
                      (co["patient_id"], co["medicine_id"], iso(t)))  # a later call (clock jump) wins
        closed.append(co["id"])
    return closed


def course_for_medicine(medicine_id: int) -> dict | None:
    return db().one("SELECT * FROM courses WHERE medicine_id = ? ORDER BY id DESC LIMIT 1", (medicine_id,))


def active_course_today(patient_id: int, today: date) -> dict | None:
    rows = antibiotic_courses("r.patient_id = ? AND co.start_date <= ? AND co.end_date >= ?",
                              (patient_id, today.isoformat(), today.isoformat()))
    return min(rows, key=lambda r: r["end_date"]) if rows else None


def day_of(course: dict, today: date) -> tuple[int, int]:
    start, end = date.fromisoformat(course["start_date"]), date.fromisoformat(course["end_date"])
    n = (end - start).days + 1
    return min(max((today - start).days + 1, 1), n), n


def course_view(co: dict, today: date) -> dict:
    k, n = day_of(co, today)
    outcomes = day_outcomes(co["patient_id"], co["start_date"], co["end_date"])
    start = date.fromisoformat(co["start_date"])
    days = []
    for i in range(n):
        d = start + timedelta(days=i)
        state = outcomes.get(d.isoformat(), "pending" if d >= today else "unknown")
        days.append({"date": d.isoformat(), "day": i + 1, "state": state, "today": d == today})
    return {"id": co["id"], "medicine": vaido_api.spoken_name(co), "start_date": co["start_date"],
            "end_date": co["end_date"], "status": co["status"], "day": k, "of": n,
            "days_left": max((date.fromisoformat(co["end_date"]) - today).days, 0),
            "missed_days": sum(1 for x in days if x["state"] == "missed"),
            "taken_days": sum(1 for x in days if x["state"] == "taken"),
            "missed_alert": bool(co["missed_alert_id"]), "days": days}


@router.get("/api/patients/{patient_id}/courses")
def patient_courses(patient_id: int):
    """The antibiotic countdown: "Day 3 of 5", with each day's outcome from the calls."""
    if not db().one("SELECT id FROM patients WHERE id = ?", (patient_id,)):
        return err("patient_not_found", 404)
    today = clock_now().date()
    rows = antibiotic_courses("r.patient_id = ?", (patient_id,))
    return {"today": today.isoformat(), "courses": [course_view(c, today) for c in reversed(rows)]}


def completion(store_id: int | None = None) -> dict:
    where, args = ("co.status IN ('completed', 'incomplete')", ())
    if store_id:
        where, args = where + " AND p.store_id = ?", (store_id,)
    rows = antibiotic_courses(where, args)
    done = sum(1 for r in rows if r["status"] == "completed")
    active = len(antibiotic_courses("co.status = 'active'" + (" AND p.store_id = ?" if store_id else ""),
                                    (store_id,) if store_id else ()))
    return {"completed": done, "incomplete": len(rows) - done, "active": active,
            "completion_pct": round(100 * done / len(rows)) if rows else None}


@router.get("/api/courses/summary")
def courses_summary(store_id: int | None = None):
    """Owner metric: antibiotic courses completed %."""
    from . import vaido_calls
    vaido_calls.tick()
    return completion(store_id)
