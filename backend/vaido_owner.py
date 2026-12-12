"""Phase 6: owner dashboard (chain view, 1-30 stores), stock forecast, billing import and the strip QR reader.

Owner numbers are plain counts from the app's own records:
- refills kept  = refill orders marked collected (by the pharmacist, or matched from the billing export), with value
- refills lost  = refill orders marked lost (run-out + 5 days without collection)
- answer rate   = calls to the patient's own phone that were answered / (answered + not answered); skipped calls
                  (the demo clock jumped past them) are not counted either way
The QR reader only reads what is printed in the code (name, batch, expiry, manufacturer). It does not check
whether a medicine is genuine.
"""
import csv
import hashlib
import io
import re
from datetime import date, datetime, timedelta

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field

from . import privacy, vaido_api, vaido_meds
from .vaido_api import clock_now, err, iso

router = APIRouter()
FORECAST_DAYS = 7
WEEKS = 8
MAX_CSV_BYTES = 2_000_000
QR_NOTE = "Reads the label only. It does not check whether the medicine is genuine."


def db():
    return vaido_api.db


def stores() -> list[dict]:
    return db().all("SELECT s.*, ph.name AS pharmacy_name FROM stores s JOIN pharmacies ph ON ph.id = s.pharmacy_id "
                    "ORDER BY s.id")


def pct(num: int, den: int) -> int | None:
    return round(100 * num / den) if den else None


# ------------------------------------------------------------------ the numbers

def metrics(store_id: int | None, today: date) -> dict:
    from . import vaido_courses
    sw, sa = (" AND p.store_id = ?", (store_id,)) if store_id else ("", ())
    month = today.strftime("%Y-%m")
    pats = db().all(f"SELECT p.id, p.enrol_seconds FROM patients p WHERE p.enrolled_at IS NOT NULL{sw}", sa)
    consented = sum(1 for p in pats if any((vaido_api.active_consent(p["id"]) or {}).get("purposes", {}).values()))
    timed = [p["enrol_seconds"] for p in pats if p["enrol_seconds"] is not None]
    calls = db().one(f"""SELECT SUM(c.status = 'completed') AS answered, SUM(c.status = 'no_answer') AS missed
                         FROM calls c JOIN patients p ON p.id = c.patient_id
                         WHERE c.family_contact_id IS NULL{sw}""", sa)
    answered, missed = calls["answered"] or 0, calls["missed"] or 0
    al = db().one(f"""SELECT SUM(a.status = 'open') AS open, SUM(a.status = 'called') AS called,
                             SUM(a.status = 'resolved') AS resolved FROM alerts a JOIN patients p ON p.id = a.patient_id
                      WHERE 1 = 1{sw}""", sa)
    ref = db().one(f"""SELECT SUM(o.status = 'collected') AS kept, SUM(CASE WHEN o.status = 'collected' THEN o.value_rs END) AS kept_rs,
                              SUM(o.status = 'collected' AND substr(o.collected_at, 1, 7) = ?) AS kept_month,
                              SUM(CASE WHEN o.status = 'collected' AND substr(o.collected_at, 1, 7) = ? THEN o.value_rs END)
                                AS kept_month_rs,
                              SUM(o.status = 'lost') AS lost, SUM(CASE WHEN o.status = 'lost' THEN o.value_rs END) AS lost_rs
                       FROM refill_orders o JOIN patients p ON p.id = o.patient_id WHERE 1 = 1{sw}""",
                    (month, month, *sa))
    return {
        "patients": len(pats),
        "consent_rate": pct(consented, len(pats)),
        "answer_rate": pct(answered, answered + missed), "calls_answered": answered, "calls_missed": missed,
        "alerts": {k: al[k] or 0 for k in ("open", "called", "resolved")},
        "refills_kept": ref["kept"] or 0, "refills_kept_rs": round(ref["kept_rs"] or 0),
        "refills_kept_month": ref["kept_month"] or 0, "refills_kept_month_rs": round(ref["kept_month_rs"] or 0),
        "refills_lost": ref["lost"] or 0, "refills_lost_rs": round(ref["lost_rs"] or 0),
        "courses": vaido_courses.completion(store_id),
        "avg_enrol_seconds": round(sum(timed) / len(timed)) if timed else None,
    }


def weekly(store_id: int | None, today: date) -> list[dict]:
    """Refills kept and lost (Rs) per week, the last WEEKS weeks (Monday to Sunday)."""
    sw, sa = (" AND store_id = ?", (store_id,)) if store_id else ("", ())
    start = today - timedelta(days=today.weekday() + 7 * (WEEKS - 1))
    weeks = [{"start": (start + timedelta(weeks=i)).isoformat(), "kept_rs": 0.0, "lost_rs": 0.0, "kept": 0, "lost": 0}
             for i in range(WEEKS)]

    def slot(day: str | None) -> dict | None:
        if not day:
            return None
        i = (date.fromisoformat(day[:10]) - start).days // 7
        return weeks[i] if 0 <= i < WEEKS else None

    for o in db().all(f"SELECT status, value_rs, collected_at, run_out_date FROM refill_orders "
                      f"WHERE status IN ('collected', 'lost'){sw}", sa):
        # a lost refill counts in the week it became lost: run-out + LOST_AFTER_DAYS
        day = o["collected_at"] if o["status"] == "collected" else (
            (date.fromisoformat(o["run_out_date"]) + timedelta(days=vaido_api.LOST_AFTER_DAYS + 1)).isoformat()
            if o["run_out_date"] else None)
        w = slot(day)
        if w:
            k = "kept" if o["status"] == "collected" else "lost"
            w[k] += 1
            w[k + "_rs"] = round(w[k + "_rs"] + (o["value_rs"] or 0))
    return weeks


def forecast(store_id: int | None, today: date) -> list[dict]:
    """Long-term medicines whose supply runs out in the next 7 days, grouped by store and medicine."""
    from .vaido_refills import current_chronic
    where = "AND m.supply_until BETWEEN ? AND ?" + (" AND p.store_id = ?" if store_id else "")
    args = (today.isoformat(), (today + timedelta(days=FORECAST_DAYS)).isoformat()) + ((store_id,) if store_id else ())
    town = {s["id"]: s["town"] for s in stores()}
    groups: dict[tuple, dict] = {}
    for m in current_chronic(where, args):
        key = (m["store_id"], vaido_meds.lookup(m["name"])["generic"] if vaido_meds.lookup(m["name"]) else m["name"].strip().title(),
               m["strength"])
        g = groups.setdefault(key, {"store_id": m["store_id"], "store": town.get(m["store_id"], ""), "medicine":
                                    f"{key[1]} {m['strength']}".strip(), "patients": set(), "units": 0, "value_rs": 0.0,
                                    "first_run_out": m["supply_until"]})
        g["patients"].add(m["patient_id"])
        g["units"] += m["pack_size"] or 0
        g["value_rs"] += (m["pack_size"] or 0) * (m["unit_price"] or 0)
        g["first_run_out"] = min(g["first_run_out"], m["supply_until"])
    rows = [{**g, "patients": len(g["patients"]), "value_rs": round(g["value_rs"])} for g in groups.values()]
    return sorted(rows, key=lambda r: (r["store"], r["first_run_out"], r["medicine"]))


@router.get("/api/owner/summary")
def owner_summary(store_id: int | None = None):
    from .vaido_calls import tick
    from . import vaido_briefing
    tick()
    if store_id and not db().one("SELECT 1 AS x FROM stores WHERE id = ?", (store_id,)):
        return err("store_not_found", 404)
    today = clock_now().date()
    m = metrics(store_id, today)
    ph = db().one("SELECT * FROM pharmacies ORDER BY id LIMIT 1")
    return {
        "pharmacy": {"name": ph["name"], "owner_name": ph["owner_name"]},
        "store_id": store_id, "month": today.strftime("%B %Y"), "today": today.isoformat(),
        "headline_rs": m["refills_kept_month_rs"],
        "metrics": m,
        "stores": [{"id": s["id"], "town": s["town"], "pharmacist_name": s["pharmacist_name"], **metrics(s["id"], today)}
                   for s in stores()],
        "weekly": weekly(store_id, today),
        "forecast": forecast(store_id, today),
        "payback": vaido_briefing.payback(store_id, m, len(stores())),
    }


# ------------------------------------------------------------------ billing import

HEADERS = {"date": ("date", "bill_date", "billdate", "invoice_date"),
           "patient_phone": ("patient_phone", "phone", "mobile", "mobile_no", "customer_mobile", "contact"),
           "medicine": ("medicine", "item", "item_name", "product", "product_name", "description"),
           "qty": ("qty", "quantity", "units"),
           "amount": ("amount", "net_amount", "value", "total", "net")}


def _col(row: dict, field: str) -> str:
    for k in HEADERS[field]:
        if k in row and row[k] is not None:
            return str(row[k]).strip()
    return ""


def _num(s: str) -> float | None:
    s = re.sub(r"[^\d.]", "", s or "")
    try:
        return float(s) if s else None
    except ValueError:
        return None


def _same_medicine(billed: str, med: dict) -> bool:
    a, b = vaido_meds.lookup(billed), vaido_meds.lookup(med["name"])
    if a and b:
        return a["generic"] == b["generic"]
    fa = vaido_meds._norm(billed).split(" ")[0]
    fb = vaido_meds._norm(med["name"]).split(" ")[0]
    return bool(fa) and fa == fb


def import_rows(rows: list[dict], store_id: int | None) -> dict:
    from .vaido_calls import patient_ctx
    from .vaido_refills import collect, current_chronic, order_value
    out = {"rows": 0, "collected": 0, "value_rs": 0, "already": 0, "unmatched": []}
    now = iso(clock_now())
    for n, raw in enumerate(rows, start=2):  # line 1 is the header
        row = {(k or "").strip().lower().replace(" ", "_"): v for k, v in raw.items()}
        if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
            continue
        out["rows"] += 1
        phone_raw, billed, amount = _col(row, "patient_phone"), _col(row, "medicine"), _num(_col(row, "amount"))
        key = hashlib.sha256("|".join([_col(row, "date"), phone_raw, billed, _col(row, "qty"), _col(row, "amount")])
                             .lower().encode()).hexdigest()
        if db().one("SELECT 1 AS x FROM billing_rows WHERE hash = ?", (key,)):
            out["already"] += 1
            continue

        def miss(reason: str):
            out["unmatched"].append({"line": n, "phone": phone_raw, "medicine": billed, "reason": reason})

        phone = vaido_api.norm_phone(phone_raw)
        if not phone:
            miss("bad_phone")
            continue
        sql, args = "SELECT id FROM patients WHERE phone_hash = ? AND enrolled_at IS NOT NULL", [privacy.phone_hash(phone)]
        if store_id:
            sql += " AND store_id = ?"
            args.append(store_id)
        p = db().one(sql + " ORDER BY enrolled_at DESC LIMIT 1", tuple(args))
        if not p:
            miss("not_enrolled")
            continue
        meds = [m for m in current_chronic("AND p.id = ?", (p["id"],)) if _same_medicine(billed, m)]
        if not meds:
            miss("not_a_tracked_refill")
            continue
        med = meds[0]
        order = db().one("SELECT * FROM refill_orders WHERE medicine_id = ? AND status IN ('requested', 'ready') "
                         "ORDER BY id DESC LIMIT 1", (med["id"],)) or db().one(
            "SELECT * FROM refill_orders WHERE medicine_id = ? AND status = 'lost' AND run_out_date = ? "
            "ORDER BY id DESC LIMIT 1", (med["id"], med["supply_until"]))
        if not order:  # bought without a call order: still the refill coming back
            patient = patient_ctx(p["id"])
            with db().conn() as c:
                oid = c.execute("INSERT INTO refill_orders(store_id, patient_id, medicine_id, status, value_rs, "
                                "run_out_date, created_at, source) VALUES (?, ?, ?, 'requested', ?, ?, ?, 'billing')",
                                (patient["store_id"], p["id"], med["id"], order_value(med), med["supply_until"], now)
                                ).lastrowid
            order = db().one("SELECT * FROM refill_orders WHERE id = ?", (oid,))
        collect(order, value_rs=amount)
        with db().conn() as c:
            c.execute("INSERT INTO billing_rows(hash, store_id, order_id, bill_date, created_at) VALUES (?, ?, ?, ?, ?)",
                      (key, store_id, order["id"], _col(row, "date"), now))
        out["collected"] += 1
        out["value_rs"] += round(amount if amount is not None else (order["value_rs"] or 0))
    return out


@router.post("/api/billing/import")
async def billing_import(file: UploadFile = File(...), store_id: int | None = Form(None)):
    """CSV exported from billing software (date, patient_phone, medicine, qty, amount). Matching rows mark the
    patient's refill as collected. Rows already imported are skipped."""
    data = await file.read()
    if len(data) > MAX_CSV_BYTES:
        return err("file_too_large")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    reader = csv.DictReader(io.StringIO(text))
    cols = {(h or "").strip().lower().replace(" ", "_") for h in (reader.fieldnames or [])}
    missing = [f for f in ("patient_phone", "medicine") if not cols & set(HEADERS[f])]
    if missing:
        return err("missing_columns", columns=missing)
    return {"ok": True, **import_rows(list(reader), store_id)}


# ------------------------------------------------------------------ strip QR: read the label

class QrIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


KEYS = [("name", r"brand|brand name|product|product name|medicine|drug|name"),
        ("generic", r"generic|generic name|composition|salt"),
        ("strength", r"strength|dose|dosage"),
        ("batch", r"batch|batch no|batch number|b\.? ?no|lot|lot no"),
        ("expiry", r"exp|expiry|expiry date|exp\.? date|use before|best before"),
        ("mfg_date", r"mfg date|mfd|mfg\.? dt|manufacturing date|mfd on"),
        ("manufacturer", r"mfg|mfr|mfd by|mfg by|manufacturer|manufactured by|marketed by|mkt by|company"),
        ("gtin", r"gtin")]
GS1 = {"01": "gtin", "10": "batch", "17": "expiry", "11": "mfg_date", "21": "serial"}
GS1_FIXED = {"01": 14, "17": 6, "11": 6}


def _gs1_date(v: str) -> str:
    if re.fullmatch(r"\d{6}", v):
        yy, mm, dd = v[:2], v[2:4], v[4:]
        return f"{mm}/20{yy}" if dd == "00" else f"{dd}/{mm}/20{yy}"
    return v


def parse_gs1(text: str) -> dict:
    out: dict = {}
    t = text.strip()
    if t.startswith("("):
        for ai, v in re.findall(r"\((\d{2,4})\)([^(]*)", t):
            if ai in GS1:
                out[GS1[ai]] = v.strip()
    elif re.fullmatch(r"(?:\]d2|\]C1)?01\d{14}[\s\S]*", t):
        t = re.sub(r"^\](d2|C1)", "", t)
        while len(t) >= 2:
            ai = t[:2]
            if ai not in GS1:
                break
            if ai in GS1_FIXED:
                v, t = t[2:2 + GS1_FIXED[ai]], t[2 + GS1_FIXED[ai]:]
            else:
                v, _, t = t[2:].partition("\x1d")
            out[GS1[ai]] = v
    for k in ("expiry", "mfg_date"):
        if k in out:
            out[k] = _gs1_date(out[k])
    return out


def parse_label(text: str) -> dict:
    """Pull whatever is printed: brand, strength, batch, expiry, manufacturer. Unknown text stays in raw."""
    out = parse_gs1(text)
    if not out:
        for part in re.split(r"[\n;|]+|,(?=\s*[A-Za-z .]+\s*[:=])", text):
            m = re.match(r"\s*([A-Za-z][A-Za-z .]*?)\s*[:=#-]\s*(.+?)\s*$", part)
            if not m:
                continue
            label, value = m.group(1).strip().lower().rstrip("."), m.group(2).strip()
            for field, pat in KEYS:
                if re.fullmatch(pat, label):
                    if field == "manufacturer" and re.fullmatch(r"[\d/.\- ]+", value):
                        field = "mfg_date"  # "Mfg: 04/2025" is a date, not a company
                    out.setdefault(field, value)
                    break
        if not out and len(text) <= 80:  # a bare name printed in the code
            out["name"] = text.strip()
    name = out.get("name") or out.get("generic") or ""
    sm = re.search(r"(\d+(?:\.\d+)?\s?(?:mg|mcg|g|ml|iu))\b", name, re.I)
    if sm and not out.get("strength"):
        out["strength"] = sm.group(1).replace(" ", " ")
        name = (name[:sm.start()] + name[sm.end():]).strip(" -,")
    hit = vaido_meds.lookup(name) if name else None
    return {"name": name, "strength": out.get("strength", ""), "batch": out.get("batch", ""),
            "expiry": out.get("expiry", ""), "manufacturer": out.get("manufacturer", ""),
            "mfg_date": out.get("mfg_date", ""), "gtin": out.get("gtin", ""), "generic": out.get("generic", ""),
            "suggested": hit["kind"] if hit else None, "known_as": hit["generic"] if hit else None,
            "found": bool(name or out.get("batch") or out.get("gtin")), "note": QR_NOTE}


@router.post("/api/qr/parse")
def qr_parse(body: QrIn):
    return parse_label(body.text)


@router.get("/api/billing/sample")
def billing_sample():
    """The sample export (Marg-style columns) so a judge can try the import."""
    from fastapi.responses import FileResponse
    from pathlib import Path
    return FileResponse(Path(__file__).parent / "data" / "sample_bill_export.csv", media_type="text/csv",
                        filename="sample_bill_export.csv")
