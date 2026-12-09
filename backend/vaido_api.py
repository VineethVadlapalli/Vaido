"""Vaido API: pharmacy counter, calls, refills, owner dashboard.

Mounted by main.py. Vaido never gives medical advice: every patient-facing sentence is built from
templates plus what the doctor and pharmacist confirmed. Nothing here calculates or changes a dose.
"""
from pathlib import Path

from fastapi import APIRouter

from .vaido_db import VaidoDB

router = APIRouter()
db: VaidoDB | None = None

MEDICAL_ADVICE_LINE = "Vaido does not give medical advice. It repeats what your doctor and pharmacist decided."


def init(path: str | Path) -> VaidoDB:
    global db
    db = VaidoDB(path)
    return db


@router.get("/api/pharmacy")
def pharmacy():
    """The pharmacy (chain) and its stores, for the role switcher's store picker."""
    p = db.pharmacy()
    for s in p["stores"]:
        s["patients"] = db.one("SELECT COUNT(*) AS n FROM patients WHERE store_id = ?", (s["id"],))["n"]
    return p
