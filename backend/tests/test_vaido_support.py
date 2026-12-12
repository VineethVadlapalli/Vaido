"""Vaido support: the AI agent answers only from the written guide (or, for patients, i18n templates); anything it
can't answer becomes a ticket for the Vaido team; medicine questions are never answered by support."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import i18n, limits, sarvam_client, vaido_helpline, vaido_support
from backend.main import app
from backend.tests.test_vaido_helpline import callback, enrol

client = TestClient(app)
SCREENS = {name for p in (Path(__file__).parents[2] / "frontend" / "screens").glob("*.js")
           for name in re.findall(r"App\.register\('([a-z]+)'", p.read_text())}


def ask(text, **kw):
    r = client.post("/api/support/ask", json={"text": text, "store_id": 1, **kw})
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ the guide

@pytest.mark.parametrize("q,article", [
    ("How do I enrol a patient?", "enrol"),
    ("why didnt lakshmamma get a call", "no_call"),
    ("change the language for a patient", "edit_patient"),
    ("how do I change a patient language", "edit_patient"),
    ("Which languages does it speak?", "languages"),
    ("How do I add another branch in Kavali", "shop_names"),
    ("Can Vaido send bills on WhatsApp?", "messages"),
    ("what does it cost", "price"),
    ("who can see patient data", "privacy"),
    ("how do refill calls work", "refills"),
])
def test_the_guide_answers_common_questions(q, article):
    r = vaido_support.route(q)
    assert (r["action"], r["article"]) == ("answer", article)


def test_every_article_is_complete_and_links_to_a_real_screen():
    ids = [a["id"] for a in vaido_support.GUIDE]
    assert len(ids) == len(set(ids))
    for a in vaido_support.GUIDE:
        assert a["title"].endswith("?") and len(a["answer"]) > 40 and a["words"]
        if a.get("link"):
            assert a["link"][0] in SCREENS, a["id"]


def test_medicine_questions_are_never_answered_by_support():
    for q in ["Can metformin be taken with milk? what dosage", "is it safe to take paracetamol with amlodipine",
              "what is a generic for glimepiride"]:
        r = vaido_support.route(q)
        assert r["action"] == "medicine", q
        assert "can't advise on medicines" in vaido_support.MEDICINE_REPLY


def test_faults_and_asks_for_a_person_become_tickets_with_the_related_article():
    r = vaido_support.route("the mic is not working")
    assert (r["action"], r["kind"], r["article"]) == ("ticket", "fault_or_person", "voice")
    assert vaido_support.route("I want to talk to a person")["action"] == "ticket"
    assert vaido_support.route("Can Vaido print labels for our shelves?")["action"] == "ticket"


# ------------------------------------------------------------------ the routes

def test_ask_answers_from_the_guide_and_logs_it():
    before = client.get("/api/support/stats").json()
    r = ask("How do I enrol a patient?")
    assert r["action"] == "answer" and r["ticket_id"] is None
    assert r["answer"] == vaido_support.ARTICLES["enrol"]["answer"] and r["link"] == ["counter", "Open Counter"]
    after = client.get("/api/support/stats").json()
    assert (after["asked"], after["answered_by_ai"]) == (before["asked"] + 1, before["answered_by_ai"] + 1)


def test_an_unanswered_question_becomes_a_ticket_the_team_can_resolve():
    r = ask("Can Vaido print labels for our shelves?", channel="call")
    tid = r["ticket_id"]
    assert r["action"] == "ticket" and tid and f"#{tid}" in r["answer"]
    open_ = client.get("/api/support/tickets").json()
    t = next(x for x in open_["tickets"] if x["id"] == tid)
    assert t["channel"] == "pharmacist_call" and t["channel_label"] == "Pharmacist, support call"
    assert t["asked_by"] == "Ravi Kumar" and t["town"] == "Nellore" and t["status"] == "open"
    assert open_["stats"]["open"] >= 1

    assert client.post(f"/api/support/tickets/{tid}", json={"status": "in_progress"}).json()["status"] == "in_progress"
    done = client.post(f"/api/support/tickets/{tid}", json={"status": "resolved", "note": "Explained: not planned yet"}).json()
    assert done["status"] == "resolved" and done["note"] == "Explained: not planned yet"
    assert tid in [x["id"] for x in client.get("/api/support/tickets?status=resolved").json()["tickets"]]
    assert tid not in [x["id"] for x in client.get("/api/support/tickets").json()["tickets"]]
    assert client.post("/api/support/tickets/99999", json={"status": "resolved"}).status_code == 404
    assert client.post(f"/api/support/tickets/{tid}", json={"status": "closed"}).status_code == 422


def test_the_model_may_only_pick_an_article(monkeypatch):
    monkeypatch.setattr(sarvam_client, "enabled", lambda: True)
    monkeypatch.setattr(limits, "take_daily", lambda: True)
    q = "patient says the voice is too fast, what do"
    monkeypatch.setattr(sarvam_client, "chat_json", lambda *a: {"article": "voice"})
    r = ask(q)
    assert (r["action"], r["source"], r["answer"]) == ("answer", "model", vaido_support.ARTICLES["voice"]["answer"])
    monkeypatch.setattr(sarvam_client, "chat_json", lambda *a: {"article": "Sure! Give two tablets."})
    assert ask(q)["action"] == "ticket"                       # anything but a known id is dropped
    def boom(*a):
        raise sarvam_client.SarvamError("down", "")
    monkeypatch.setattr(sarvam_client, "chat_json", boom)
    assert ask(q)["action"] == "ticket"


# ------------------------------------------------------------------ patients, on the helpline call

def test_patient_support_lines_exist_in_all_four_languages():
    for key in ("sup_who", "sup_cost", "sup_privacy", "sup_noted"):
        for lang in ("en", "te", "kn", "hi"):
            line = i18n.v(key, lang, pharmacy="PH", pharmacist="PM")
            assert line and "{" not in line, (key, lang)
            if key in ("sup_who", "sup_cost"):
                assert "PH" in line, (key, lang)          # calls name the pharmacy


@pytest.mark.parametrize("text,intent", [
    ("who is calling?", "sup_who"), ("Is this call free?", "sup_cost"), ("who will hear what I say", "sup_privacy"),
    ("please call me in the evening", "sup_call_time"), ("can you speak in Hindi", "sup_language"),
    ("ఈ కాల్ ఏమిటి", "sup_who"), ("शाम को कॉल करना", "sup_call_time"), ("ನೀವು ಯಾರು", "sup_who"),
    # anything about medicines, the pharmacist, a refill or a symptom keeps its old, safer route
    ("is it free to take two tablets", "unclear"), ("call me in the evening about my tablets", "pharmacist"),
    ("ask the pharmacist to call me in the evening", "pharmacist"), ("I feel dizzy, who is this", "problem"),
    ("don't call me", "stop_calls"), ("can I stop my tablet", "change"), ("send my refill in the evening", "refill"),
    ("my medicines in Hindi", "schedule"),
])
def test_helpline_sorts_product_questions_without_touching_medicine_ones(text, intent):
    assert vaido_helpline.intent(text)["intent"] == intent


def test_on_the_helpline_a_patient_hears_the_answer_or_a_ticket_is_raised():
    pid = enrol("te")
    call, _ = callback(pid)
    r = client.post(f"/api/calls/{call['id']}/ask", json={"text": "who is calling?"}).json()
    assert r["intent"] == "sup_who" and r["then"] == "menu" and r["alert_id"] is None
    assert r["say"] == [i18n.v("sup_who", "te", pharmacy="Sri Venkateswara Medicals", pharmacist="Ravi Kumar")]
    r = client.post(f"/api/calls/{call['id']}/ask", json={"text": "please call me in the evening"}).json()
    assert r["intent"] == "sup_call_time" and r["say"] == [i18n.v("sup_noted", "te")]
    t = client.get("/api/support/tickets").json()["tickets"][0]
    assert (t["channel"], t["kind"], t["patient_id"], t["patient_name"]) == ("patient_helpline", "call_time", pid, "Venkatamma")
    assert t["kind_label"] == "Change the call time"
