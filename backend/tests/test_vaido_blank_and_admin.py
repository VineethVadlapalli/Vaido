"""A new install starts blank (sample data is opt-in), stores can be deleted when empty, and the admin view sees
both sides of the platform with numbers masked."""
from fastapi.testclient import TestClient

from backend import main, seed_demo, vaido_api
from backend.vaido_db import VaidoDB

client = TestClient(main.app)


def test_a_new_install_has_no_sample_stores(monkeypatch, tmp_path):
    monkeypatch.delenv("VAIDO_SAMPLE_STORES")
    p = VaidoDB(tmp_path / "new.db").pharmacy()
    assert p["name"] == "" and p["stores"] == []
    monkeypatch.setenv("VAIDO_SAMPLE_STORES", "1")
    assert len(VaidoDB(tmp_path / "tests.db").pharmacy()["stores"]) == 3


def test_blank_pharmacy_sets_itself_up_then_deletes_an_empty_store(monkeypatch, tmp_path):
    monkeypatch.delenv("VAIDO_SAMPLE_STORES")
    monkeypatch.setattr(vaido_api, "db", VaidoDB(tmp_path / "blank.db"))
    p = client.get("/api/pharmacy").json()
    assert p["blank"] is True and p["demo_names"] is True and p["stores"] == []
    body = {"town": "Gudur", "pharmacist_name": "Asha", "phone": ""}
    assert client.post("/api/stores", json=body).json()["error"] == "pharmacy_name_first"
    client.put("/api/pharmacy", json={"name": "Sri Lakshmi Medicals", "owner_name": ""})
    one = client.post("/api/stores", json=body).json()
    two = client.post("/api/stores", json={**body, "town": "Kavali"}).json()
    assert one["blank"] is False and [s["town"] for s in two["stores"]] == ["Gudur", "Kavali"]
    left = client.delete(f"/api/stores/{two['new_store_id']}").json()
    assert [s["town"] for s in left["stores"]] == ["Gudur"]
    assert client.delete("/api/stores/999").status_code == 404


def test_a_store_with_patients_cannot_be_deleted():
    seed_demo.seed(12)
    r = client.delete("/api/stores/1")
    assert r.status_code == 409 and r.json()["error"] == "store_has_patients" and r.json()["patients"] > 0


def test_loading_sample_data_replaces_the_stores_with_the_sample_chain():
    client.post("/api/stores", json={"town": "Extra town", "pharmacist_name": "Asha", "phone": ""})
    seed_demo.seed(12)
    p = client.get("/api/pharmacy").json()
    assert [s["id"] for s in p["stores"]] == [1, 2, 3] and p["demo_names"] is True


def test_admin_sees_both_sides_with_numbers_masked():
    seed_demo.seed(30)
    d = client.get("/api/admin/overview").json()
    assert d["pharmacies"][0]["stores"][0]["patients"] > 0
    pt = d["patients"]
    assert pt["enrolled"] > 0 and pt["consent_active"] + pt["consent_withdrawn"] > 0 and pt["with_family"] >= 1
    assert {"upcoming", "real_phone"} <= set(d["calls"]) and "models" in d["platform"]
    for c in d["recent_calls"]:
        assert c["phone"].startswith("•") and " " not in c["patient"]
    raw = client.get("/api/admin/overview").text
    assert "9848022338" not in raw and "+919" not in raw
