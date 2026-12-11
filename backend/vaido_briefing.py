"""Phase 11: the owner's closing briefing and the payback card.

The briefing is templates plus numbers Vaido counted (call-backs waiting, refills to pack and to collect, medicines
running out tomorrow, rupees kept and lost this week), spoken in the owner's language. The payback card compares the
margin on refills Vaido brought back with the planned price. Price and margin are assumptions from
docs/icp_and_revenue.md (sections 6.2 and 6.6), shown as such until a pilot measures them."""
import math
from datetime import date, timedelta

from fastapi import APIRouter

from . import i18n, vaido_api, vaido_owner
from .vaido_api import clock_now, err

router = APIRouter()

PLAN_RS = 699                  # planned store plan, blended (Starter ₹499, Standard ₹899)
MARGIN = 0.20                  # chemist's margin on MRP, ~16-25 % in studies
MARGIN_PER_PATIENT_RS = 10.5   # base case: margin on refills brought back, per enrolled patient a month
BREAK_EVEN_PATIENTS = math.ceil(PLAN_RS / MARGIN_PER_PATIENT_RS)   # 67
ASSUMPTION = (f"Planned price ₹{PLAN_RS} a month per store and a {round(MARGIN * 100)} % margin are assumptions, "
              "not yet measured in a pilot.")


def db():
    return vaido_api.db


def numbers(store_id: int | None, today: date) -> dict:
    from .vaido_refills import current_chronic
    sw, sa = (" AND p.store_id = ?", (store_id,)) if store_id else ("", ())
    alerts = db().one(f"SELECT COUNT(*) AS n FROM alerts a JOIN patients p ON p.id = a.patient_id "
                      f"WHERE a.status = 'open'{sw}", sa)["n"]
    orders = db().one(f"""SELECT SUM(o.status = 'requested') AS requested, SUM(o.status = 'ready') AS ready
                          FROM refill_orders o JOIN patients p ON p.id = o.patient_id WHERE 1 = 1{sw}""", sa)
    tomorrow = (today + timedelta(days=1)).isoformat()
    due = {m["patient_id"] for m in current_chronic("AND m.supply_until = ?" + (" AND p.store_id = ?" if store_id else ""),
                                                   (tomorrow, *sa))}
    week = vaido_owner.weekly(store_id, today)[-1]
    return {"callbacks": alerts, "to_pack": orders["requested"] or 0, "to_collect": orders["ready"] or 0,
            "due_tomorrow": len(due), "kept_week_rs": round(week["kept_rs"]), "lost_week_rs": round(week["lost_rs"])}


def lines(n: dict, scope: str, lang: str) -> list[str]:
    rs = lambda x: f"{x:,}"
    out = [i18n.v("brief_open", lang, scope=scope),
           i18n.v("brief_callbacks", lang, n=n["callbacks"]),
           i18n.v("brief_to_pack", lang, n=n["to_pack"]),
           i18n.v("brief_to_collect", lang, n=n["to_collect"]),
           i18n.v("brief_due", lang, n=n["due_tomorrow"]),
           i18n.v("brief_kept", lang, rs=rs(n["kept_week_rs"]))]
    if n["lost_week_rs"]:
        out.append(i18n.v("brief_lost", lang, rs=rs(n["lost_week_rs"])))
    out.append(i18n.v("brief_close", lang))
    return out


def payback(store_id: int | None, metrics: dict, n_stores: int) -> dict:
    kept = metrics["refills_kept_month_rs"]
    margin = round(kept * MARGIN)
    plan = PLAN_RS * (1 if store_id else max(1, n_stores))
    return {"plan_rs": plan, "plan_per_store_rs": PLAN_RS, "stores": 1 if store_id else n_stores,
            "kept_month_rs": kept, "margin_pct": round(MARGIN * 100), "margin_rs": margin,
            "net_rs": margin - plan, "multiple": round(margin / plan, 1) if plan else None,
            "patients": metrics["patients"], "break_even_patients": BREAK_EVEN_PATIENTS * (1 if store_id else max(1, n_stores)),
            "assumption": ASSUMPTION}


@router.get("/api/owner/briefing")
def briefing(store_id: int | None = None, lang: str = "te"):
    from .vaido_calls import tick
    tick()
    if lang not in vaido_api.LANGS:
        return err("bad_language", 422)
    stores = vaido_owner.stores()
    store = next((s for s in stores if s["id"] == store_id), None) if store_id else None
    if store_id and not store:
        return err("store_not_found", 404)
    ph = db().one("SELECT * FROM pharmacies ORDER BY id LIMIT 1")
    scope = f"{ph['name']}, {store['town']}" if store else ph["name"]
    n = numbers(store_id, clock_now().date())
    return {"lang": lang, "lines": lines(n, scope, lang), "english": lines(n, scope, "en"), "numbers": n,
            "owner_name": ph["owner_name"]}
