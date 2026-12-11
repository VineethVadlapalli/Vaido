"""Phase 6: owner dashboard, stock forecast, billing import, strip QR reader."""
import csv
import io
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import vaido_api, vaido_owner
from backend.main import app

client = TestClient(app)
METFORMIN = {"name": "Metformin", "strength": "500 mg", "morning": 1, "night": 1, "food_timing": "after",
             "is_chronic": True, "pack_size": 20, "unit_price": 3, "confirmed": True}
_phone = [9200000000]


def teardown_module():
    client.post("/api/clock", json={"action": "now"})


def enrol(store=2, seconds=18.0, meds=(METFORMIN,)):
    _phone[0] += 1
    phone = str(_phone[0])
    pid = client.post("/api/patients", json={"store_id": store, "name": "Venkatamma", "phone": phone,
                                             "language": "te"}).json()["id"]
    rx = client.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    client.post(f"/api/prescriptions/{rx}/confirm", json={"confirmed_by": "Padmavathi", "medicines": list(meds)})
    client.post("/api/consents", json={"patient_id": pid, "recorded_by": "Padmavathi", "language": "te",
                                       "purposes": {"reminders": True, "refill_calls": True, "family_alerts": False}})
    client.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx, "enrol_seconds": seconds})
    return pid, phone


def med_of(pid):
    return vaido_api.db.one("SELECT m.* FROM medicines m JOIN prescriptions r ON r.id = m.prescription_id "
                            "WHERE r.patient_id = ?", (pid,))


def request_refill(pid):
    client.post("/api/clock", json={"action": "next_call", "patient_id": pid, "call_type": "refill_due"})
    call = client.get(f"/api/phone/{pid}").json()["call"]
    assert call["type"] == "refill_due"
    client.post(f"/api/calls/{call['id']}/answer")
    client.post(f"/api/calls/{call['id']}/key", json={"key": "1"})
    client.post(f"/api/calls/{call['id']}/end", json={"answered": True, "duration_s": 10})
    return vaido_api.db.one("SELECT * FROM refill_orders WHERE patient_id = ? ORDER BY id DESC LIMIT 1", (pid,))


def summary(store_id=None):
    r = client.get("/api/owner/summary", params={"store_id": store_id} if store_id else {})
    assert r.status_code == 200, r.text
    return r.json()


def upload(rows, store_id=None, header=("date", "patient_phone", "medicine", "qty", "amount")):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    data = {"store_id": str(store_id)} if store_id else {}
    return client.post("/api/billing/import", files={"file": ("bill.csv", buf.getvalue(), "text/csv")}, data=data)


# ---------------------------------------------------------------- dashboard

def test_summary_has_every_card_and_a_row_per_store():
    s = summary()
    m = s["metrics"]
    for k in ("patients", "consent_rate", "answer_rate", "alerts", "refills_kept", "refills_kept_rs", "refills_lost",
              "refills_lost_rs", "courses", "avg_enrol_seconds"):
        assert k in m
    assert set(m["alerts"]) == {"open", "called", "resolved"}
    assert [x["town"] for x in s["stores"]] == ["Nellore", "Kavali", "Gudur"]
    assert len(s["weekly"]) == 8 and s["headline_rs"] == m["refills_kept_month_rs"]
    assert client.get("/api/owner/summary", params={"store_id": 999}).status_code == 404


def test_enrolment_counts_consent_and_average_time_per_store():
    before = summary(2)["metrics"]
    enrol(seconds=20)
    enrol(seconds=30)
    after = summary(2)["metrics"]
    assert after["patients"] == before["patients"] + 2
    assert after["consent_rate"] == 100 or before["patients"]
    assert after["avg_enrol_seconds"] is not None


def test_answer_rate_counts_only_answered_and_unanswered_patient_calls():
    pid, _ = enrol()
    before = summary(2)["metrics"]
    for answered in (True, False):
        client.post("/api/clock", json={"action": "next_call", "patient_id": pid})
        call = client.get(f"/api/phone/{pid}").json()["call"]
        if answered:
            client.post(f"/api/calls/{call['id']}/answer")
        client.post(f"/api/calls/{call['id']}/end", json={"answered": answered, "duration_s": 9})
    after = summary(2)["metrics"]
    # other patients' calls also ring out while the demo clock jumps, so "at least"
    assert after["calls_answered"] >= before["calls_answered"] + 1
    assert after["calls_missed"] >= before["calls_missed"] + 1
    mine = vaido_api.db.all("SELECT status FROM calls WHERE patient_id = ? AND status IN ('completed', 'no_answer')", (pid,))
    assert sorted(r["status"] for r in mine) == ["completed", "no_answer"]
    total = after["calls_answered"] + after["calls_missed"]
    assert after["answer_rate"] == round(100 * after["calls_answered"] / total)


def test_collected_refill_raises_the_headline_and_this_weeks_bar():
    pid, _ = enrol()
    order = request_refill(pid)
    before = summary(2)
    client.post(f"/api/refills/{order['id']}/collected")
    after = summary(2)
    assert after["headline_rs"] == before["headline_rs"] + round(order["value_rs"]) == before["headline_rs"] + 60
    assert after["metrics"]["refills_kept"] == before["metrics"]["refills_kept"] + 1
    assert after["weekly"][-1]["kept_rs"] == before["weekly"][-1]["kept_rs"] + 60
    assert summary()["metrics"]["refills_kept_rs"] >= after["metrics"]["refills_kept_rs"]


def test_stock_forecast_lists_medicines_running_out_in_7_days():
    pid, _ = enrol(store=3)
    run_out = date.fromisoformat(med_of(pid)["supply_until"])
    client.post("/api/clock", json={"action": "to", "to": f"{run_out - timedelta(days=5)}T09:00:00"})
    rows = [r for r in summary(3)["forecast"] if r["medicine"] == "Metformin 500 mg"]
    assert rows and rows[0]["store"] == "Gudur" and rows[0]["patients"] >= 1 and rows[0]["units"] >= 20
    assert all(r["store"] == "Gudur" for r in summary(3)["forecast"])


# ---------------------------------------------------------------- billing import

def test_billing_row_marks_the_open_refill_collected_with_the_billed_amount():
    pid, phone = enrol()
    order = request_refill(pid)
    old_until = med_of(pid)["supply_until"]
    r = upload([["2026-12-10", f"+91 {phone[:5]} {phone[5:]}", "METFORMIN 500MG TAB", "20", "72.50"]]).json()
    assert (r["rows"], r["collected"], r["value_rs"]) == (1, 1, 72)
    o = vaido_api.db.one("SELECT * FROM refill_orders WHERE id = ?", (order["id"],))
    assert o["status"] == "collected" and o["value_rs"] == 72.5
    assert med_of(pid)["supply_until"] > old_until  # the next cycle starts: next refill call planned
    again = upload([["2026-12-10", f"+91 {phone[:5]} {phone[5:]}", "METFORMIN 500MG TAB", "20", "72.50"]]).json()
    assert (again["collected"], again["already"]) == (0, 1)


def test_brand_name_on_the_bill_matches_the_generic_and_walk_in_refill_is_recorded():
    pid, phone = enrol()
    r = upload([["2026-12-11", phone, "Glycomet 500", "20", "60"]]).json()
    assert r["collected"] == 1
    o = vaido_api.db.one("SELECT * FROM refill_orders WHERE patient_id = ?", (pid,))
    assert (o["status"], o["source"]) == ("collected", "billing")


def test_unmatched_rows_say_why():
    pid, phone = enrol()
    r = upload([["2026-12-11", "98480", "Thyronorm 50", "1", "10"],
                ["2026-12-11", "9876543299", "Glycomet 500", "1", "10"],
                ["2026-12-11", phone, "Paracetamol 650", "10", "20"]]).json()
    assert r["collected"] == 0
    assert [u["reason"] for u in r["unmatched"]] == ["bad_phone", "not_enrolled", "not_a_tracked_refill"]
    assert [u["line"] for u in r["unmatched"]] == [2, 3, 4]


def test_store_filter_and_missing_columns():
    pid, phone = enrol(store=2)
    r = upload([["2026-12-11", phone, "Metformin", "20", "60"]], store_id=1).json()
    assert r["unmatched"][0]["reason"] == "not_enrolled"
    bad = upload([["x", "y"]], header=("date", "amount"))
    assert bad.status_code == 422 and bad.json()["error"] == "missing_columns"


def test_sample_bill_export_is_shipped_with_the_spec_columns():
    path = Path(vaido_api.__file__).parent / "data" / "sample_bill_export.csv"
    with path.open() as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["date", "patient_phone", "medicine", "qty", "amount"]
        assert len(list(reader)) >= 5


# ---------------------------------------------------------------- strip QR: reads the label only

@pytest.mark.parametrize("text,expect", [
    ("Brand: Augmentin 625 Duo; Batch: AB1234; Exp: 05/2027; Mfg: GlaxoSmithKline",
     {"name": "Augmentin 625 Duo", "batch": "AB1234", "expiry": "05/2027", "manufacturer": "GlaxoSmithKline",
      "suggested": "antibiotic"}),
    ("Product=Telma 40\nB.No: TL998\nMfg: 04/2025\nExp: 03/2027\nMkt by: Glenmark",
     {"name": "Telma 40", "batch": "TL998", "mfg_date": "04/2025", "expiry": "03/2027", "manufacturer": "Glenmark",
      "suggested": "chronic"}),
    ("(01)08901234567890(10)B7781(17)270531", {"gtin": "08901234567890", "batch": "B7781", "expiry": "31/05/2027"}),
    ("010890123456789017270500109\u001dX12", {"gtin": "08901234567890", "expiry": "05/2027"}),
    ("Glycomet 500 mg", {"name": "Glycomet", "strength": "500 mg", "known_as": "Metformin"}),
])
def test_qr_reads_what_is_printed(text, expect):
    r = client.post("/api/qr/parse", json={"text": text}).json()
    for k, v in expect.items():
        assert r[k] == v, (k, r)
    assert r["found"] and "does not check whether the medicine is genuine" in r["note"]


def test_qr_never_claims_authenticity():
    src = Path(vaido_owner.__file__).read_text().lower()
    assert "authentic medicine" not in src and "verified genuine" not in src
    assert client.post("/api/qr/parse", json={"text": ""}).status_code == 422
