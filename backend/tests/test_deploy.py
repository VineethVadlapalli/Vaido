"""A fresh public deploy must work on the first visit: the demo pharmacy seeds itself (DEMO_AUTOSEED=1),
and the Demo screen can tell visitors it is a shared demo (PUBLIC_DEMO=1)."""
import contextlib

from fastapi.testclient import TestClient

from backend import main


class FakeConn:
    def __init__(self, n):
        self.n = n

    def execute(self, *_):
        return self

    def fetchone(self):
        return (self.n,)


def run_autoseed(monkeypatch, env, patients, value="sample"):
    calls = []
    monkeypatch.setattr(main.seed_demo, "seed", lambda: calls.append(1))
    monkeypatch.setattr(main.vdb, "conn", lambda: contextlib.nullcontext(FakeConn(patients)))
    if env:
        monkeypatch.setenv("DEMO_AUTOSEED", value)
    else:
        monkeypatch.delenv("DEMO_AUTOSEED", raising=False)
    main.autoseed_demo()
    return calls


def test_autoseed_runs_only_when_asked_and_the_database_is_empty(monkeypatch):
    assert run_autoseed(monkeypatch, env=True, patients=0) == [1]
    assert run_autoseed(monkeypatch, env=True, patients=5) == []      # never wipes a running demo
    assert run_autoseed(monkeypatch, env=False, patients=0) == []     # tests and local runs are untouched
    # sample data is opt-in: the old DEMO_AUTOSEED=1 on the host no longer fills a new install with made-up patients
    assert run_autoseed(monkeypatch, env=True, patients=0, value="1") == []


def test_public_demo_flag_reaches_the_browser(monkeypatch):
    client = TestClient(main.app)
    monkeypatch.delenv("PUBLIC_DEMO", raising=False)
    assert client.get("/api/config").json()["public_demo"] is False
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    assert client.get("/api/config").json()["public_demo"] is True
