"""Logins and privacy, with logins ON: each pharmacy sees only its own data, numbers are never readable in the
database files, the Vaido team's admin page needs the team password, and the backup round-trips through Storage."""
import json

import pytest
from fastapi.testclient import TestClient

from backend import main, privacy, vaido_api, vaido_auth, vaido_backup
from backend.vaido_db import VaidoDB


@pytest.fixture
def world(monkeypatch, tmp_path):
    monkeypatch.setenv("VAIDO_AUTH", "on")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "dawa.db"))
    monkeypatch.setenv("VAIDO_DATA_KEY", "test-key-not-secret")
    monkeypatch.setenv("VAIDO_ADMIN_PASSWORD", "team-pass-123")
    monkeypatch.delenv("VAIDO_SAMPLE_STORES")
    monkeypatch.setattr(vaido_api, "db", vaido_api.Tenants(VaidoDB(tmp_path / "dawa.db"), tmp_path / "tenants"))
    vaido_auth._fails.clear()
    return tmp_path


def pharmacy(name, mobile):
    c = TestClient(main.app)
    r = c.post("/api/auth/signup", json={"pharmacy_name": name, "owner_name": "Owner", "mobile": mobile,
                                         "password": "secret-1"})
    assert r.status_code == 200, r.text
    assert c.post("/api/stores", json={"town": "Gudur", "pharmacist_name": "Asha", "phone": ""}).status_code == 200
    return c


def enrol(c, mobile):
    sid = c.get("/api/pharmacy").json()["stores"][0]["id"]
    r = c.post("/api/patients", json={"store_id": sid, "name": "Test Patient", "phone": mobile, "language": "te",
                                      "family": {"name": "Son", "relation": "son", "phone": "9000000002"}})
    assert r.status_code == 200, r.text
    return r.json()


def test_everything_needs_a_sign_in(world):
    c = TestClient(main.app)
    assert c.get("/api/pharmacy").status_code == 401
    assert c.get("/api/auth/me").status_code == 401
    assert c.get("/api/health").status_code == 200 and c.get("/api/config").json()["logins"] is True


def test_two_pharmacies_never_see_each_others_patients(world):
    a, b = pharmacy("Sri Lakshmi Medicals", "9000000101"), pharmacy("Ganesh Medicals", "9000000202")
    enrol(a, "9000000301")
    assert a.get("/api/pharmacy").json()["name"] == "Sri Lakshmi Medicals"
    assert b.get("/api/pharmacy").json()["name"] == "Ganesh Medicals"
    sid_a = a.get("/api/pharmacy").json()["stores"][0]["id"]
    sid_b = b.get("/api/pharmacy").json()["stores"][0]["id"]
    rows_a = vaido_api.db.get("p1").all("SELECT * FROM patients")
    assert len(rows_a) == 1 and vaido_api.db.get("p2").all("SELECT * FROM patients") == []
    assert b.get(f"/api/patients?store_id={sid_b}").json()["patients"] == []
    assert (world / "tenants" / "p1" / "vaido.db").exists() and (world / "tenants" / "p2" / "vaido.db").exists()


def test_numbers_are_masked_and_encrypted_in_every_database_file(world):
    a = pharmacy("Sri Lakshmi Medicals", "9000000101")
    out = enrol(a, "9848012345")
    assert out["phone"] == "+91 ••••• •2345"
    row = vaido_api.db.get("p1").one("SELECT * FROM patients")
    assert row["phone"] == "+91 ••••• •2345" and privacy.real_phone(row) == "+919848012345"
    for f in world.rglob("*.db"):
        raw = f.read_bytes()
        for n in (b"9848012345", b"9000000002", b"9000000101"):
            assert n not in raw, f"{n} readable in {f.name}"


def test_sign_in_again_and_wrong_password(world):
    pharmacy("Sri Lakshmi Medicals", "9000000101")
    c = TestClient(main.app)
    assert c.post("/api/auth/login", json={"mobile": "90000 00101", "password": "nope"}).status_code == 401
    r = c.post("/api/auth/login", json={"mobile": "90000 00101", "password": "secret-1"})
    assert r.status_code == 200 and r.json()["role"] == "pharmacy" and r.json()["login"] == "+91 ••••• •0101"
    assert c.get("/api/pharmacy").json()["name"] == "Sri Lakshmi Medicals"
    assert TestClient(main.app).post("/api/auth/signup", json={"pharmacy_name": "Copy", "mobile": "9000000101",
                                                                "password": "secret-2"}).json()["error"] == "mobile_taken"
    c.post("/api/auth/logout")
    assert c.get("/api/pharmacy").status_code == 401


def test_guessing_is_slowed_down(world):
    c = TestClient(main.app)
    for _ in range(8):
        c.post("/api/auth/login", json={"mobile": "9000000999", "password": "x"})
    assert c.post("/api/auth/login", json={"mobile": "9000000999", "password": "x"}).status_code == 429


def test_admin_needs_the_team_password_and_sees_every_pharmacy_masked(world):
    a = pharmacy("Sri Lakshmi Medicals", "9000000101")
    enrol(a, "9848012345")
    assert a.get("/api/admin/overview").status_code == 403                       # a pharmacy is not the team
    t = TestClient(main.app)
    assert t.post("/api/auth/login", json={"mobile": "admin", "password": "wrong"}).status_code == 401
    assert t.post("/api/auth/login", json={"mobile": "admin", "password": "team-pass-123"}).json()["role"] == "admin"
    d = t.get("/api/admin/overview")
    assert d.status_code == 200 and "9848012345" not in d.text and "9000000101" not in d.text
    names = [p["name"] for p in d.json()["pharmacies"]]
    assert "Sri Lakshmi Medicals" in names and d.json()["accounts"] == 1
    assert d.json()["platform"]["data_key"] == "environment"


def test_a_real_pharmacy_cannot_use_demo_tools(world):
    a = pharmacy("Sri Lakshmi Medicals", "9000000101")
    assert a.post("/api/demo/seed").status_code == 403
    assert a.post("/api/clock", json={"action": "days", "days": 1}).status_code == 403
    d = TestClient(main.app)
    assert d.post("/api/auth/demo").json()["role"] == "demo"                  # first visit loads the sample
    assert len(vaido_api.db.get("demo").all("SELECT id FROM patients")) > 50
    assert d.post("/api/demo/seed?count=10").status_code == 200
    assert len(d.get("/api/pharmacy").json()["stores"]) == 3          # the sandbox's sample chain
    assert a.get("/api/pharmacy").json()["name"] == "Sri Lakshmi Medicals" and len(a.get("/api/pharmacy").json()["stores"]) == 1


def test_twilio_codes_belong_to_one_pharmacy(world, monkeypatch):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    from backend import vaido_twilio
    code_p1 = vaido_api.in_tenant("p1", vaido_twilio.call_code, 5)
    code_p2 = vaido_api.in_tenant("p2", vaido_twilio.call_code, 5)
    assert code_p1 != code_p2
    assert vaido_api.in_tenant("p1", vaido_twilio.hook, 5, "answer").endswith(f"?t={code_p1}&p=p1")
    c = TestClient(main.app)
    assert c.post(f"/api/twilio/5/answer?t={code_p1}&p=p2").status_code == 403    # p1's code does not open p2's call
    assert c.post(f"/api/twilio/5/answer?t={code_p1}&p=p1").status_code == 200    # (no such call: it hangs up)


class FakeStorage:
    def __init__(self):
        self.objects = {}

    def __call__(self, method, url, headers, timeout, content=None, json=None):
        assert headers["apikey"] == "sb_secret_test"
        path = url.split("/storage/v1/", 1)[1]

        class R:
            def __init__(self, code, body=b""):
                self.status_code, self.content = code, body
                self.text = body.decode(errors="ignore") if isinstance(body, bytes) else str(body)

            def json(self):
                return __import__("json").loads(self.content)
        if path == "bucket":
            return R(200, b"{}")
        if method == "POST" and path.startswith("object/vaido-data/"):
            self.objects[path.split("object/vaido-data/", 1)[1]] = content
            return R(200, b"{}")
        if method == "GET" and path.startswith("object/authenticated/vaido-data/"):
            name = path.split("object/authenticated/vaido-data/", 1)[1]
            return R(200, self.objects[name]) if name in self.objects else R(400, b'{"error":"not_found","message":"Object not found"}')
        return R(404, b"")


def test_backup_uploads_changes_and_restores_them_on_a_wiped_disk(world, monkeypatch):
    store = FakeStorage()
    monkeypatch.setattr(vaido_backup.httpx, "request", store)
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_test")
    monkeypatch.setenv("RENDER", "true")
    vaido_backup._last.clear()
    assert vaido_backup.restore() == 0                                   # first run: nothing there yet
    a = pharmacy("Sri Lakshmi Medicals", "9000000101")
    enrol(a, "9848012345")
    assert vaido_backup.backup() >= 2 and vaido_backup.backup() == 0      # only what changed is sent again
    files = json.loads(store.objects["manifest.json"])["files"]
    assert "accounts.db" in files and "tenants/p1/vaido.db" in files
    for f in list(world.rglob("*.db")):                                  # the host wipes its disk
        f.unlink()
    vaido_backup._last.clear()
    assert vaido_backup.restore() == len(files)
    vaido_api.db = vaido_api.Tenants(VaidoDB(world / "dawa.db"), world / "tenants")
    c = TestClient(main.app)
    assert c.post("/api/auth/login", json={"mobile": "9000000101", "password": "secret-1"}).status_code == 200
    assert vaido_api.db.get("p1").one("SELECT phone FROM patients")["phone"] == "+91 ••••• •2345"
    assert vaido_backup.public_status()["last_error"] is None


def test_calling_back_reveals_the_number_and_logs_it(world):
    a = pharmacy("Sri Lakshmi Medicals", "9000000101")
    pid = enrol(a, "9848012345")["id"]
    t = vaido_api.db.get("p1")
    with t.conn() as c:
        sid = c.execute("SELECT store_id FROM patients WHERE id = ?", (pid,)).fetchone()[0]
        aid = c.execute("INSERT INTO alerts(store_id, patient_id, type, created_at) VALUES (?, ?, 'call_pharmacist', "
                        "'2026-12-12T10:00:00+05:30')", (sid, pid)).lastrowid
    r = a.post(f"/api/alerts/{aid}/numbers").json()
    assert r["patient"] == "+919848012345" and r["family"] == "+919000000002"
    log = t.one("SELECT * FROM number_reveals")
    assert log["alert_id"] == aid and log["revealed_by"] == "+91 ••••• •0101"
    assert pharmacy("Ganesh Medicals", "9000000202").post(f"/api/alerts/{aid}/numbers").status_code == 404


def test_a_deploy_hands_over_without_losing_a_sign_up(world, monkeypatch):
    """Render runs the old server until the new one is up. A sign-up on the old server in that minute must survive."""
    store = FakeStorage()
    monkeypatch.setattr(vaido_backup.httpx, "request", store)
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_test")
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setattr(vaido_backup, "CHECK_EVERY_S", 0)
    vaido_backup._last.clear()
    vaido_backup._owner.update(superseded=False, checked=0.0)
    old = vaido_backup.BOOT
    vaido_backup.restore()
    pharmacy("Sri Lakshmi Medicals", "9000000101")
    vaido_backup.backup()                                                 # the old server's last regular save
    pharmacy("Ganesh Medicals", "9000000202")                             # signs up after it: not uploaded yet

    # the new server starts: claims the backup and waits. Meanwhile the old one notices, refuses writes, hands over.
    new = "newserver0000000"
    m = json.loads(store.objects["manifest.json"])
    store.objects["manifest.json"] = json.dumps({**m, "boot": new, "waiting": True, "at": 0}).encode()
    c = TestClient(main.app)
    assert c.post("/api/auth/signup", json={"pharmacy_name": "Late Medicals", "owner_name": "R",
                                            "mobile": "9000000303", "password": "secret-1"}).json()["error"] == "updating"
    h = json.loads(store.objects["manifest.json"])
    assert h["boot"] == new and h["handed_over"] == old
    assert vaido_backup.backup() == 0                                     # never uploads again after the hand-over

    for f in list(world.rglob("*.db")):                                   # the new server's empty disk
        f.unlink()
    vaido_backup._last.clear()
    vaido_backup._owner.update(superseded=False, checked=0.0)
    monkeypatch.setattr(vaido_backup, "BOOT", new)
    store.objects["manifest.json"] = json.dumps({**h, "handed_over": None, "waiting": False, "at": 0}).encode()
    vaido_backup.restore()
    vaido_api.db = vaido_api.Tenants(VaidoDB(world / "dawa.db"), world / "tenants")
    assert c.post("/api/auth/login", json={"mobile": "9000000202", "password": "secret-1"}).status_code == 200


def test_admin_resets_a_forgotten_password(world):
    ph = pharmacy("Sri Lakshmi Medicals", "9000000101")
    team = TestClient(main.app)
    assert team.post("/api/auth/login", json={"mobile": "admin", "password": "team-pass-123"}).status_code == 200
    logins = team.get("/api/admin/overview").json()["logins"]
    aid = next(a["id"] for a in logins if a["pharmacy_name"] == "Sri Lakshmi Medicals")
    assert "password_hash" not in logins[0] and logins[0]["login_masked"] == "+91 ••••• •0101"
    other = pharmacy("Ganesh Medicals", "9000000202")                     # a pharmacy can never reset anyone's password
    assert other.post(f"/api/admin/accounts/{aid}/password", json={"password": "hacked-1"}).status_code == 403
    assert team.post(f"/api/admin/accounts/{aid}/password", json={"password": "abc"}).status_code == 422
    assert team.post(f"/api/admin/accounts/{aid}/password", json={"password": "new-pass-7"}).json()["ok"]
    assert ph.get("/api/auth/me").status_code == 401                      # signed out everywhere
    c = TestClient(main.app)
    assert c.post("/api/auth/login", json={"mobile": "9000000101", "password": "secret-1"}).status_code == 401
    assert c.post("/api/auth/login", json={"mobile": "9000000101", "password": "new-pass-7"}).status_code == 200
    assert team.post("/api/admin/accounts/99999/password", json={"password": "new-pass-7"}).status_code == 404


def enrolled(c, mobile):
    pid = enrol(c, mobile)["id"]
    rx = c.post("/api/prescriptions", data={"patient_id": pid}).json()["id"]
    c.post(f"/api/prescriptions/{rx}/confirm", json={"confirmed_by": "Asha", "medicines": [{"name": "Metformin",
           "strength": "500 mg", "morning": 1, "night": 1, "food_timing": "after", "is_chronic": True, "confirmed": True}]})
    c.post(f"/api/prescriptions/{rx}/diet", json={"avoid": ["sugar"]})
    c.post("/api/consents", json={"patient_id": pid, "recorded_by": "Asha", "language": "te",
                                  "purposes": {"reminders": True, "refill_calls": True}})
    assert c.post("/api/enrol", json={"patient_id": pid, "prescription_id": rx}).json()["ok"]
    return pid


def test_family_and_doctor_see_only_their_patient_and_the_doctor_writes_back(world):
    ph = pharmacy("Sri Lakshmi Medicals", "9000000101")
    pid = enrolled(ph, "9848012345")
    other = enrolled(ph, "9848054321")
    give = lambda role, name, mobile, agreed=True: ph.post("/api/care/access", json={
        "patient_id": pid, "role": role, "name": name, "mobile": mobile, "patient_agreed": agreed})
    assert give("family", "Suresh", "9000000555", agreed=False).status_code == 422          # the patient must agree
    fam_code = give("family", "Suresh", "9000000555").json()["code"]
    doc_code = give("doctor", "Dr. Rao", "9000000666").json()["code"]
    assert len(fam_code) == 6 and [a["role"] for a in ph.get(f"/api/care/access?patient_id={pid}").json()["access"]] == ["doctor", "family"]

    fam = TestClient(main.app)
    assert fam.post("/api/auth/care-login", json={"mobile": "9000000555", "code": "000000" if fam_code != "000000" else "111111"}).status_code == 401
    assert fam.post("/api/auth/care-login", json={"mobile": "9000000555", "code": fam_code}).json()["role"] == "family"
    v = fam.get("/api/carelink/view").json()
    assert v["patient"]["id"] == pid and v["diet"]["avoid"] == ["sugar and sweets"] and "•" in v["patient"]["phone"]
    assert fam.get("/api/pharmacy").status_code == 401 and fam.get(f"/api/patients/{other}/care").status_code == 401
    assert fam.post("/api/carelink/note", json={"text": "hello doctor"}).status_code == 403

    doc = TestClient(main.app)
    assert doc.post("/api/auth/care-login", json={"mobile": "9000000666", "code": doc_code}).json()["role"] == "doctor"
    assert doc.post("/api/carelink/note", json={"text": "Continue same dose. Review in 4 weeks."}).json()["ok"]
    notes = ph.get(f"/api/patients/{pid}/care").json()["doctor_notes"]
    assert notes[0]["doctor"] == "Dr. Rao" and notes[0]["text"].startswith("Continue")

    aid = next(a["id"] for a in ph.get(f"/api/care/access?patient_id={pid}").json()["access"] if a["role"] == "family")
    assert ph.delete(f"/api/care/access/{aid}").json()["ok"]
    assert fam.get("/api/carelink/view").status_code == 401                                   # access taken back
    assert pharmacy("Ganesh Medicals", "9000000202").delete(f"/api/care/access/{aid}").json()["ok"] is False


def test_doctor_joins_and_sees_only_patients_shared_with_them_across_pharmacies(world):
    a, b = pharmacy("Sri Lakshmi Medicals", "9000000101"), pharmacy("Ganesh Medicals", "9000000202")
    pa, pb = enrolled(a, "9848012345"), enrolled(b, "9848054321")
    doc = TestClient(main.app)
    join = {"name": "Dr. Rao", "mobile": "9000000666", "password": "secret-1", "reg_no": "ap 12345", "council": "AP Medical Council",
            "specialty": "General medicine", "clinic": "Rao Clinic", "city": "Nellore"}
    me = doc.post("/api/auth/doctor-signup", json=join).json()
    assert me["doctor"] and me["reg_no"] == "AP 12345" and me["verified"] is False
    assert TestClient(main.app).post("/api/auth/doctor-signup", json=join).status_code == 409
    assert doc.get("/api/doctor/patients").json()["patients"] == []                       # nothing shared yet
    assert doc.get("/api/pharmacy").status_code == 401 and doc.get(f"/api/patients/{pa}/care").status_code == 401

    share = lambda ph, pid: ph.post("/api/care/access", json={"patient_id": pid, "role": "doctor", "name": "Dr. Rao",
                                                              "mobile": "9000000666", "patient_agreed": True}).json()
    assert share(a, pa)["doctor_account"] is True
    share(b, pb)
    mine = doc.get("/api/doctor/patients").json()["patients"]
    assert {p["pharmacy"] for p in mine} == {"Sri Lakshmi Medicals", "Ganesh Medicals"}
    first = next(p for p in mine if p["pharmacy"] == "Sri Lakshmi Medicals")
    v = doc.get(f"/api/carelink/view?a={first['access_id']}").json()
    assert v["patient"]["id"] == pa and v["role"] == "doctor" and v["viewer"] == "Dr. Rao"
    assert doc.post(f"/api/carelink/note?a={first['access_id']}", json={"text": "Review in 4 weeks."}).json()["ok"]
    assert a.get(f"/api/patients/{pa}/care").json()["doctor_notes"][0]["text"] == "Review in 4 weeks."

    other = TestClient(main.app)                                                           # another doctor: nothing
    other.post("/api/auth/doctor-signup", json={**join, "mobile": "9000000777", "name": "Dr. Other"})
    assert other.get(f"/api/carelink/view?a={first['access_id']}").status_code == 401
    assert other.get("/api/doctor/patients").json()["patients"] == []
    doc.post("/api/auth/logout")
    assert doc.get("/api/doctor/patients").status_code == 401
    relog = TestClient(main.app)
    assert relog.post("/api/auth/doctor-login", json={"mobile": "9000000666", "password": "wrong"}).status_code == 401
    assert relog.post("/api/auth/doctor-login", json={"mobile": "9000000666", "password": "secret-1"}).json()["doctor"]


def test_your_pharmacy_by_voice_fills_fields_and_saves_the_address(world):
    ph = pharmacy("Sri Lakshmi Medicals", "9000000101")
    f = ph.post("/api/pharmacy/parse", json={"text": "Ganesh Medicals, owner Suresh, pharmacist Anil, phone 90000 12345, "
                                                      "address Shop 4, MG Road, Gudur, Nellore 524101"}).json()["fields"]
    assert f == {"name": "Ganesh Medicals", "owner_name": "Suresh", "pharmacist_name": "Anil", "phone": "9000012345",
                 "address": "Shop 4, MG Road, Gudur, Nellore 524101", "town": "Gudur, Nellore"}
    sid = ph.get("/api/pharmacy").json()["stores"][0]["id"]
    r = ph.put(f"/api/stores/{sid}", json={"town": f["town"], "pharmacist_name": f["pharmacist_name"], "phone": f["phone"],
                                           "address": f["address"]})
    assert r.status_code == 200 and r.json()["stores"][0]["address"] == "Shop 4, MG Road, Gudur, Nellore 524101"
    assert ph.put(f"/api/stores/{sid}", json={"town": "Gudur", "pharmacist_name": "Anil", "address": "<script>"}).status_code == 422


def test_doctor_asks_to_see_her_and_pharmacist_and_family_see_it(world):
    ph = pharmacy("Sri Lakshmi Medicals", "9000000101")
    pid = enrolled(ph, "9848012345")
    doc = TestClient(main.app)
    doc.post("/api/auth/doctor-signup", json={"name": "Dr. Rao", "mobile": "9000000666", "password": "secret-1",
                                              "reg_no": "TS 1", "council": "TSMC"})
    ph.post("/api/care/access", json={"patient_id": pid, "role": "doctor", "name": "Dr. Rao", "mobile": "9000000666", "patient_agreed": True})
    code = ph.post("/api/care/access", json={"patient_id": pid, "role": "family", "name": "Suresh", "mobile": "9000000555",
                                             "patient_agreed": True}).json()["code"]
    aid = doc.get("/api/doctor/patients").json()["patients"][0]["access_id"]
    assert doc.post(f"/api/carelink/note?a={aid}", json={"text": "Sugar is high; bring her in.", "ask_visit": True}).json()["ok"]
    care = ph.get(f"/api/patients/{pid}/care").json()
    assert care["doctor_notes"][0]["ask_visit"] == 1 and care["doctors_with_access"][0] == {
        "name": "Dr. Rao", "on_vaido": True, "verified": False, "last_opened": care["doctors_with_access"][0]["last_opened"]}
    sid = ph.get("/api/pharmacy").json()["stores"][0]["id"]
    row = ph.get(f"/api/patients?store_id={sid}").json()["patients"][0]
    assert row["doctor_ask_visit"] == 1 and row["doctor_note_at"]
    fam = TestClient(main.app)
    fam.post("/api/auth/care-login", json={"mobile": "9000000555", "code": code})
    v = fam.get("/api/carelink/view").json()
    assert v["doctor_notes"][0]["ask_visit"] == 1 and "text" not in v["doctor_notes"][0]       # no clinical text to family
    assert v["doctors_with_access"][0]["name"] == "Dr. Rao"


def test_counter_flags_a_returning_patient_and_her_consent(world):
    ph = pharmacy("Sri Lakshmi Medicals", "9000000101")
    sid = ph.get("/api/pharmacy").json()["stores"][0]["id"]
    assert ph.get(f"/api/patients/known?store_id={sid}&phone=9848012345").json() == {"found": False}
    pid = enrolled(ph, "9848012345")
    k = ph.get(f"/api/patients/known?store_id={sid}&phone=98480 12345").json()
    assert k["found"] and k["name"] == "Test Patient" and k["consent"]["given"] is True and k["consent"]["purposes"]["reminders"]
    again = ph.post("/api/patients", json={"store_id": sid, "name": "Test Patient", "phone": "9848012345", "language": "te"}).json()
    assert again["id"] == pid and again["existing"] is True                                  # same record, not a new patient


def test_pharmacist_erases_a_patient_and_her_number_reads_as_new(world):
    ph = pharmacy("Sri Lakshmi Medicals", "9000000101")
    sid = ph.get("/api/pharmacy").json()["stores"][0]["id"]
    pid = enrolled(ph, "9848012345")
    code = ph.post("/api/care/access", json={"patient_id": pid, "role": "family", "name": "Suresh", "mobile": "9000000555",
                                             "patient_agreed": True}).json()["code"]
    fam = TestClient(main.app)
    assert fam.post("/api/auth/care-login", json={"mobile": "9000000555", "code": code}).status_code == 200
    assert ph.delete(f"/api/patients/{pid}").json()["ok"]
    assert ph.get(f"/api/patients/known?store_id={sid}&phone=9848012345").json() == {"found": False}
    assert ph.get(f"/api/patients?store_id={sid}").json()["patients"] == []
    assert fam.get("/api/carelink/view").status_code in (401, 403)              # family access ends with her record
    assert ph.delete(f"/api/patients/{pid}").status_code == 404
    other = pharmacy("Other Medicals", "9000000202")                           # another pharmacy cannot erase her
    pid2 = enrolled(ph, "9848012399")
    assert other.delete(f"/api/patients/{pid2}").status_code == 404
