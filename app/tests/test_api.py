import os
import sqlite3
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402


@pytest.fixture(scope="module")
def client(tmp_db):
    yield TestClient(main.app)


@pytest.fixture(scope="module")
def tmp_db():
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    main.DB_PATH = tmp.name
    main.init_db()
    yield tmp.name
    # close any WAL side files
    for extra in (tmp.name + "-wal", tmp.name + "-shm"):
        if os.path.exists(extra):
            os.unlink(extra)
    os.unlink(tmp.name)


# ---- status ----

def test_status_keys_not_set(client, monkeypatch):
    for key in ("SARVAM_API_KEY", "LLM_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    assert client.get("/api/status").json() == {
        "stt": "browser (key not set)", "parser": "rules (key not set)"}

def test_status_with_keys(client, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    assert client.get("/api/status").json() == {"stt": "sarvam", "parser": "llm"}


# ---- parse ----

def test_parse_entry(client):
    r = client.post("/api/parse", json={"text": "Ramesh ne do sau rupaye udhaar liye", "lang": "hi-IN"}).json()
    assert r == {"intent": "entry", "name": "Ramesh", "kind": "credit", "amount": 200.0, "items": None, "ambiguous": False, "name_key": "ramesh"}

def test_parse_balance_includes_balance_value(client):
    client.post("/api/entries", json={"name": "Asha", "kind": "credit", "amount": 500})
    client.post("/api/entries", json={"name": "Asha", "kind": "payment", "amount": 200})
    r = client.post("/api/parse", json={"text": "Asha ka kitna baaki hai", "lang": "hi-IN"}).json()
    assert r["intent"] == "balance" and r["name"] == "Asha" and r["balance"] == 300

def test_parse_today_includes_totals(client):
    r = client.post("/api/parse", json={"text": "aaj ka total kitna hua", "lang": "hi-IN"}).json()
    assert r["intent"] == "today"
    assert "credit" in r and "paid" in r
    # Asha's entries are within the last 24h
    assert r["credit"] >= 500 and r["paid"] >= 200

def test_parse_missing_text_does_not_crash(client):
    r = client.post("/api/parse", json={"lang": "hi-IN"}).json()
    assert r["intent"] == "entry" and r["name"] is None and r["amount"] is None

def test_parse_empty_text_does_not_crash(client):
    r = client.post("/api/parse", json={"text": "", "lang": "hi-IN"}).json()
    assert r["intent"] == "entry"

def test_parse_invalid_json_body(client):
    resp = client.post("/api/parse", content=b"not json", headers={"Content-Type": "application/json"})
    assert resp.status_code == 422


# ---- entries validation (1.8) ----

@pytest.mark.parametrize("body,why", [
    ({"name": "Ramesh", "kind": "credit", "amount": 0}, "zero amount"),
    ({"name": "Ramesh", "kind": "credit", "amount": -50}, "negative amount"),
    ({}, "missing fields"),
    ({"kind": "credit", "amount": 100}, "missing name"),
    ({"name": "   ", "kind": "credit", "amount": 100}, "whitespace name"),
    ({"name": "", "kind": "credit", "amount": 100}, "empty name"),
    ({"name": "Ramesh", "kind": "weird", "amount": 100}, "invalid kind"),
    ({"name": "Ramesh", "kind": "credit", "amount": "not a number"}, "string amount"),
])
def test_entries_rejects_invalid_body(client, body, why):
    resp = client.post("/api/entries", json=body)
    assert resp.status_code == 422, f"{why}: expected 422, got {resp.status_code}"


# ---- entries + ledger ----

def test_add_entry_returns_new_balance(client):
    r = client.post("/api/entries", json={"name": "ravi", "kind": "credit", "amount": 150}).json()
    assert r == {"ok": True, "balance": 150, "name_key": "ravi"}

def test_names_stored_title_case(client):
    client.post("/api/entries", json={"name": "vicky", "kind": "credit", "amount": 100})
    conn = sqlite3.connect(main.DB_PATH)
    row = conn.execute("SELECT name FROM entries WHERE name = 'Vicky'").fetchone()
    conn.close()
    assert row is not None

def test_ledger_credit_plus_payment(client):
    client.post("/api/entries", json={"name": "Kiran", "kind": "credit", "amount": 400})
    client.post("/api/entries", json={"name": "Kiran", "kind": "payment", "amount": 150})
    rows = {r["name"]: r["balance"] for r in client.get("/api/ledger").json()}
    assert rows["Kiran"] == 250

def test_ledger_largest_first_and_zero_excluded(client):
    # zero out every current customer, then add a known set
    for name, bal in {r["name"]: r["balance"] for r in client.get("/api/ledger").json()}.items():
        client.post("/api/entries", json={"name": name, "kind": "payment", "amount": bal})
    assert client.get("/api/ledger").json() == []
    client.post("/api/entries", json={"name": "Zainab", "kind": "credit", "amount": 100})
    client.post("/api/entries", json={"name": "yusuf", "kind": "credit", "amount": 900})
    client.post("/api/entries", json={"name": "Meera", "kind": "credit", "amount": 500})
    ledger = client.get("/api/ledger").json()
    assert [r["name"] for r in ledger] == ["Yusuf", "Meera", "Zainab"]
    assert [r["balance"] for r in ledger] == [900, 500, 100]


# ---- undo ----

def test_undo_removes_only_latest(client):
    client.post("/api/entries", json={"name": "Undox", "kind": "credit", "amount": 111})
    client.post("/api/entries", json={"name": "Undoy", "kind": "credit", "amount": 222})
    assert client.delete("/api/entries/last").json() == {"ok": True}
    rows = {r["name"]: r["balance"] for r in client.get("/api/ledger").json()}
    assert rows.get("Undoy", 0) == 0  # Undoy's only entry removed; zero balance excluded
    assert rows["Undox"] == 111       # older entry untouched


# ---- persistence across restart (1.6) ----

def test_persistence_across_restart(client):
    client.post("/api/entries", json={"name": "Persistent", "kind": "credit", "amount": 42})
    # simulate restart: brand-new connection to the same file
    conn = sqlite3.connect(main.DB_PATH)
    row = conn.execute("SELECT name, amount, kind FROM entries WHERE name = 'Persistent'").fetchone()
    conn.close()
    assert row == ("Persistent", 42.0, "credit")
    # and through a fresh client too
    client2 = TestClient(main.app)
    assert any(r["name"] == "Persistent" for r in client2.get("/api/ledger").json())


# ---- concurrency (1.9) ----

def test_50_concurrent_writes(tmp_db):
    """50 parallel writes must all land, with no 'database is locked' errors."""
    n = 50

    def write(i):
        c = TestClient(main.app)  # one client per thread; each request opens its own DB connection
        r = c.post("/api/entries", json={"name": "Load", "kind": "credit", "amount": 1})
        assert r.status_code == 200, r.text

    with ThreadPoolExecutor(max_workers=n) as pool:
        list(pool.map(write, range(n)))

    conn = sqlite3.connect(main.DB_PATH, timeout=30)
    total = conn.execute("SELECT COALESCE(SUM(amount),0) FROM entries WHERE name = 'Load' AND kind = 'credit'").fetchone()[0]
    conn.close()
    assert total == n  # no lost writes
