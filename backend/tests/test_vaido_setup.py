"""Your pharmacy: a shop trying Vaido types its own name, places and pharmacists, and every call says them."""
import os

os.environ["SARVAM_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from backend import vaido_api  # noqa: E402
from backend.main import app  # noqa: E402
from backend.vaido_db import SEED_PHARMACY, SEED_STORES  # noqa: E402

client = TestClient(app)


def restore():
    assert client.post("/api/pharmacy/demo-names").status_code == 200
    with vaido_api.db.conn() as c:
        c.execute("DELETE FROM stores WHERE id > ?", (len(SEED_STORES),))


def test_renaming_the_pharmacy_changes_what_patients_hear():
    try:
        r = client.put("/api/pharmacy", json={"name": "  Apollo  Pharmacy ", "owner_name": "A. Reddy"})
        assert r.status_code == 200, r.text
        ph = r.json()
        assert ph["name"] == "Apollo Pharmacy" and ph["owner_name"] == "A. Reddy"
        assert [s["name"] for s in ph["stores"]][0] == "Apollo Pharmacy, Nellore"
        assert "Apollo Pharmacy" in ph["stores"][0]["call_open"]
        consent = client.get("/api/consent-line", params={"store_id": 1, "lang": "en"}).json()
        assert "Apollo Pharmacy" in consent["text"] and "Venkateswara" not in consent["text"]

        r = client.put("/api/stores/1", json={"town": "Jayanagar", "pharmacist_name": "Meena", "phone": "+91 98450 00000"})
        assert r.status_code == 200, r.text
        s1 = r.json()["stores"][0]
        assert (s1["town"], s1["pharmacist_name"], s1["name"]) == ("Jayanagar", "Meena", "Apollo Pharmacy, Jayanagar")
        assert "Meena" in s1["call_open"]
    finally:
        restore()
    ph = client.get("/api/pharmacy").json()
    assert ph["name"] == SEED_PHARMACY["name"] and ph["stores"][0]["town"] == SEED_STORES[0]["town"]


def test_names_in_indian_scripts_are_accepted_and_markup_is_not():
    try:
        assert client.put("/api/pharmacy", json={"name": "శ్రీ మెడికల్స్"}).status_code == 200
        assert client.put("/api/stores/2", json={"town": "ಹುಬ್ಬಳ್ಳಿ", "pharmacist_name": "राम"}).status_code == 200
        assert client.put("/api/pharmacy", json={"name": "<b>x</b>"}).status_code == 422
        assert client.put("/api/stores/2", json={"town": "Kavali", "pharmacist_name": "P", "phone": ""}).status_code == 422
        assert client.put("/api/stores/2", json={"town": "Kavali", "pharmacist_name": "Padma", "phone": "call me"}).status_code == 422
        assert client.put("/api/stores/99", json={"town": "Kavali", "pharmacist_name": "Padma"}).status_code == 404
    finally:
        restore()


def test_a_new_branch_can_be_added():
    try:
        r = client.post("/api/stores", json={"town": "Tirupati", "pharmacist_name": "Lakshmi"})
        assert r.status_code == 200, r.text
        ph = r.json()
        new = next(s for s in ph["stores"] if s["id"] == ph["new_store_id"])
        assert new["name"] == f"{SEED_PHARMACY['name']}, Tirupati" and new["patients"] == 0
    finally:
        restore()
    assert len(client.get("/api/pharmacy").json()["stores"]) == len(SEED_STORES)


SAVED = {"name": "Apollo Pharmacy", "owner_name": "", "stores": [
    {"town": "Jayanagar", "pharmacist_name": "Meena", "phone": ""},
    {"town": "Kavali", "pharmacist_name": "Padmavathi", "phone": "+91 90000 11002"},
    {"town": "Gudur", "pharmacist_name": "Suresh Babu", "phone": "+91 90000 11003"},
    {"town": "Tirupati", "pharmacist_name": "Lakshmi", "phone": ""}]}


def test_after_a_restart_the_saved_names_come_back_once():
    try:
        assert client.get("/api/pharmacy").json()["demo_names"] is True      # what a fresh restart looks like
        r = client.post("/api/pharmacy/restore", json=SAVED).json()
        assert r["restored"] is True and r["demo_names"] is False
        assert r["name"] == "Apollo Pharmacy" and [s["town"] for s in r["stores"]] == ["Jayanagar", "Kavali", "Gudur", "Tirupati"]
        assert r["stores"][0]["name"] == "Apollo Pharmacy, Jayanagar" and "Meena" in r["stores"][0]["call_open"]
        # a second tab, or another browser with other names, never overwrites a shop's names or adds the branch twice
        again = client.post("/api/pharmacy/restore", json={**SAVED, "name": "Other Medicals"}).json()
        assert again["restored"] is False and again["name"] == "Apollo Pharmacy" and len(again["stores"]) == 4
    finally:
        restore()
    assert client.get("/api/pharmacy").json()["demo_names"] is True


def test_restore_checks_names_like_a_save_does():
    bad = {**SAVED, "stores": [{"town": "<x>", "pharmacist_name": "Meena"}]}
    assert client.post("/api/pharmacy/restore", json=bad).status_code == 422
    assert client.post("/api/pharmacy/restore", json={**SAVED, "stores": []}).status_code == 422
    assert client.get("/api/pharmacy").json()["demo_names"] is True
