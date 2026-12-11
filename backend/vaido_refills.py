"""Vaido refills (Phase 3): run-out dates, the pickup queue, medicine-ready calls and lost refills.

The run-out date is plain arithmetic on what the pharmacist entered: pack size / doses per day, counted from
the day the patient got the pack. Vaido never changes a dose or suggests a different medicine or brand.

Order life cycle: requested (patient pressed 1 or 2 on the refill call) -> ready (pharmacist packed it; the
patient gets a short "your medicine is ready" call) -> collected. Anything not collected by run-out +
LOST_AFTER_DAYS becomes 'lost', including refills the patient never asked for: that is the number the owner
report needs.
"""
from datetime import date, timedelta

from fastapi import APIRouter

from . import vaido_api
from .vaido_api import LOST_AFTER_DAYS, clock_now, err, iso

router = APIRouter()

OPEN = ("requested", "ready")


def db():
    return vaido_api.db


def order_value(med: dict) -> float:
    return round((med["pack_size"] or 0) * (med["unit_price"] or 0), 2)


def request_refill(c, patient: dict, med: dict, delivery: bool) -> int:
    """One open order per medicine and supply cycle; pressing again only updates the delivery choice."""
    row = c.execute("SELECT id, delivery_requested FROM refill_orders WHERE medicine_id = ? AND status IN "
                    "('requested', 'ready') ORDER BY id DESC LIMIT 1", (med["id"],)).fetchone()
    if row:
        if delivery and not row["delivery_requested"]:
            c.execute("UPDATE refill_orders SET delivery_requested = 1 WHERE id = ?", (row["id"],))
        return row["id"]
    return c.execute("INSERT INTO refill_orders(store_id, patient_id, medicine_id, status, delivery_requested, value_rs, "
                     "run_out_date, created_at) VALUES (?, ?, ?, 'requested', ?, ?, ?, ?)",
                     (patient["store_id"], patient["id"], med["id"], int(delivery), order_value(med),
                      med.get("supply_until"), iso(clock_now()))).lastrowid


def current_chronic(where: str = "", args: tuple = ()) -> list[dict]:
    """Long-term medicines on each enrolled patient's latest confirmed prescription that have a run-out date."""
    return db().all(f"""SELECT m.*, p.id AS patient_id, p.store_id, p.name AS patient_name, p.phone
                        FROM medicines m JOIN prescriptions r ON r.id = m.prescription_id
                        JOIN patients p ON p.id = r.patient_id
                        WHERE m.supply_until IS NOT NULL AND p.enrolled_at IS NOT NULL
                          AND r.id = (SELECT MAX(id) FROM prescriptions WHERE patient_id = p.id
                                      AND confirmed_by_pharmacist = 1) {where}""", args)


def sweep_lost(today: date) -> int:
    """Mark refills lost once run-out + LOST_AFTER_DAYS has passed without collection."""
    cutoff = (today - timedelta(days=LOST_AFTER_DAYS + 1)).isoformat()  # run_out <= cutoff means 6+ days ago
    lost = 0
    with db().conn() as c:
        lost += c.execute("UPDATE refill_orders SET status = 'lost' WHERE status IN ('requested', 'ready') "
                          "AND run_out_date IS NOT NULL AND run_out_date <= ?", (cutoff,)).rowcount
    for m in current_chronic("AND m.supply_until <= ?", (cutoff,)):
        with db().conn() as c:
            seen = c.execute("SELECT 1 FROM refill_orders WHERE medicine_id = ? AND run_out_date = ?",
                             (m["id"], m["supply_until"])).fetchone()
            if not seen:  # never asked for, never collected: the patient did not come back
                c.execute("INSERT INTO refill_orders(store_id, patient_id, medicine_id, status, value_rs, run_out_date, "
                          "created_at) VALUES (?, ?, ?, 'lost', ?, ?, ?)",
                          (m["store_id"], m["patient_id"], m["id"], order_value(m), m["supply_until"],
                           iso(clock_now())))
                lost += 1
    return lost


def order_row(r: dict, today: date) -> dict:
    r["medicine"] = f"{r['med_name']} {r['strength']}".strip()
    if r.get("run_out_date"):
        r["days_left"] = (date.fromisoformat(r["run_out_date"]) - today).days
    return r


@router.get("/api/refills")
def refills(store_id: int):
    """The pickup queue: to prepare, ready on the shelf, recently collected, lost; plus what is due soon."""
    from . import vaido_calls
    vaido_calls.tick()
    now = clock_now()
    today = now.date()
    rows = db().all("""SELECT o.*, p.name AS patient_name, p.phone, p.language, m.name AS med_name, m.strength,
                              m.pack_size
                       FROM refill_orders o JOIN patients p ON p.id = o.patient_id JOIN medicines m ON m.id = o.medicine_id
                       WHERE o.store_id = ? ORDER BY CASE o.status WHEN 'requested' THEN 0 WHEN 'ready' THEN 1
                             WHEN 'lost' THEN 2 ELSE 3 END, o.run_out_date, o.id""", (store_id,))
    orders = [order_row(r, today) for r in rows]
    open_meds = {o["medicine_id"] for o in orders if o["status"] in OPEN}
    week = (today + timedelta(days=7)).isoformat()
    due = []
    for m in current_chronic("AND p.store_id = ? AND m.supply_until <= ? AND m.supply_until >= ?",
                             (store_id, week, today.isoformat())):
        if m["id"] in open_meds:
            continue
        call = db().one("SELECT scheduled_at, status, keypress FROM calls WHERE medicine_id = ? AND type = 'refill_due' "
                        "ORDER BY scheduled_at DESC LIMIT 1", (m["id"],))
        due.append({"patient_id": m["patient_id"], "patient_name": m["patient_name"], "phone": m["phone"],
                    "medicine_id": m["id"], "medicine": vaido_api.spoken_name(m), "run_out_date": m["supply_until"],
                    "days_left": (date.fromisoformat(m["supply_until"]) - today).days, "value_rs": order_value(m),
                    "call": call})
    month = today.replace(day=1).isoformat()
    kept = [o for o in orders if o["status"] == "collected" and (o["collected_at"] or "") >= month]
    lost = [o for o in orders if o["status"] == "lost"]
    return {
        "orders": orders, "due_soon": sorted(due, key=lambda d: d["run_out_date"]),
        "counts": {s: sum(1 for o in orders if o["status"] == s) for s in ("requested", "ready", "collected", "lost")},
        "kept_this_month": {"count": len(kept), "value_rs": round(sum(o["value_rs"] for o in kept), 2)},
        "lost_total": {"count": len(lost), "value_rs": round(sum(o["value_rs"] for o in lost), 2)},
        "lost_after_days": LOST_AFTER_DAYS, "today": today.isoformat(),
    }


def get_order(order_id: int) -> dict | None:
    return db().one("SELECT * FROM refill_orders WHERE id = ?", (order_id,))


@router.post("/api/refills/{order_id}/ready")
def mark_ready(order_id: int):
    """Packed and on the shelf. The patient gets a short "your medicine is ready" call (if refill calls are allowed)."""
    o = get_order(order_id)
    if not o:
        return err("order_not_found", 404)
    if o["status"] != "requested":
        return err("order_not_requested", 409, status=o["status"])
    now = clock_now()
    with db().conn() as c:
        c.execute("UPDATE refill_orders SET status = 'ready', ready_at = ? WHERE id = ?", (iso(now), order_id))
        c.execute("DELETE FROM calls WHERE patient_id = ? AND type = 'refill_ready' AND status = 'scheduled'",
                  (o["patient_id"],))
        call_id = c.execute("INSERT INTO calls(patient_id, medicine_id, type, scheduled_at) "
                            "VALUES (?, ?, 'refill_ready', ?)", (o["patient_id"], o["medicine_id"], iso(now))).lastrowid
    return {"ok": True, "status": "ready", "ready_call_id": call_id}


@router.post("/api/refills/{order_id}/collected")
def mark_collected(order_id: int):
    o = get_order(order_id)
    if not o:
        return err("order_not_found", 404)
    return collect(o)


def collect(o: dict, value_rs: float | None = None) -> dict:
    """The patient has the new pack: the next run-out date starts from the later of today and the old run-out.
    value_rs: the billed amount, when it comes from the billing import."""
    if o["status"] == "collected":
        return {"ok": True, "status": "collected"}
    med = db().one("SELECT * FROM medicines WHERE id = ?", (o["medicine_id"],))
    now = clock_now()
    with db().conn() as c:
        c.execute("UPDATE refill_orders SET status = 'collected', collected_at = ?, value_rs = COALESCE(?, value_rs) "
                  "WHERE id = ?", (iso(now), value_rs, o["id"]))
        c.execute("UPDATE calls SET status = 'skipped' WHERE patient_id = ? AND type = 'refill_ready' "
                  "AND status = 'scheduled'", (o["patient_id"],))
        next_call = None
        days = vaido_api.days_per_pack(med)
        if days:
            base = max(date.fromisoformat(med["supply_until"]) if med["supply_until"] else now.date(), now.date())
            allowed = bool((vaido_api.active_consent(o["patient_id"]) or {}).get("purposes", {}).get("refill_calls"))
            next_call = vaido_api.plan_refill(c, o["patient_id"], med, base + timedelta(days=days), now, call=allowed)
    nxt = db().one("SELECT supply_until FROM medicines WHERE id = ?", (o["medicine_id"],))
    return {"ok": True, "status": "collected", "supply_until": nxt["supply_until"], "next_refill_call": next_call}


def refill_counts(store_id: int) -> dict:
    row = db().one("SELECT SUM(status = 'requested') AS requested, SUM(status = 'ready') AS ready "
                   "FROM refill_orders WHERE store_id = ?", (store_id,))
    return {k: v or 0 for k, v in row.items()}


@router.get("/api/refills/counts")
def counts(store_id: int):
    return refill_counts(store_id)

