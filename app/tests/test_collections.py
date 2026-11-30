"""Phase 6C collections: ageing FIFO, summary, settings, reminders, promises."""
import os
import sys
import tempfile
import urllib.parse

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402

DAY = 86400.0


@pytest.fixture()
def client(tmp_db):
    yield TestClient(main.app)


@pytest.fixture()
def tmp_db(monkeypatch):
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    main.DB_PATH = tmp.name
    main.init_db()
    monkeypatch.delenv("SHOP_NAME", raising=False)
    monkeypatch.delenv("SHOP_UPI_ID", raising=False)
    monkeypatch.delenv("SHOP_REMINDER_LANG", raising=False)
    yield
    for extra in (tmp.name + "-wal", tmp.name + "-shm"):
        if os.path.exists(extra):
            os.unlink(extra)
    os.unlink(tmp.name)


def add(client, name, kind, amount, ts=None):
    body = {"name": name, "kind": kind, "amount": amount}
    if ts is not None:
        body["ts"] = ts
    r = client.post("/api/entries", json=body)
    assert r.status_code == 200, r.text


def test_ageing_fifo_keeps_original_credit_date(client):
    now = main.time.time()
    add(client, "Ramesh", "credit", 1000, now - 35 * DAY)
    add(client, "Ramesh", "payment", 400, now - 10 * DAY)
    r = client.get(f"/api/customers/{main._norm.make_name_key('Ramesh', 'en')}/ageing")
    assert r.status_code == 200
    a = r.json()
    assert a["total_paise"] == 60000
    assert a["lots"][0]["days_old"] == 35          # original credit date, not payment date
    assert sum(a["buckets"].values()) == a["total_paise"]


def test_ageing_advance_never_negative(client):
    now = main.time.time()
    add(client, "Sita", "credit", 500, now - 14 * DAY)
    add(client, "Sita", "payment", 700, now - 2 * DAY)
    nk = main._norm.make_name_key("Sita", "en")
    a = client.get(f"/api/customers/{nk}/ageing").json()
    assert a["total_paise"] == 0
    assert a["advance_paise"] == 20000


def test_collect_summary_buckets_and_counts(client):
    now = main.time.time()
    add(client, "Ramesh", "credit", 1000, now - 40 * DAY)
    add(client, "Sita", "credit", 200, now - 3 * DAY)
    s = client.get("/api/collect/summary").json()
    assert s["customer_count"] == 2
    assert s["outstanding_paise"] == 120000
    assert s["buckets"]["b31_plus"] == 100000
    assert s["buckets"]["b0_7"] == 20000
    assert s["promises_due_today"] == 0


def test_collect_customers_bucket_filter(client):
    now = main.time.time()
    add(client, "Ramesh", "credit", 1000, now - 40 * DAY)
    add(client, "Sita", "credit", 200, now - 3 * DAY)
    old = client.get("/api/collect/customers?bucket=b31_plus").json()["customers"]
    assert len(old) == 1 and old[0]["name_key"] == main._norm.make_name_key("Ramesh", "en")
    fresh = client.get("/api/collect/customers?bucket=b0_7").json()["customers"]
    assert len(fresh) == 1 and fresh[0]["name_key"] == main._norm.make_name_key("Sita", "en")
    bad = client.get("/api/collect/customers?bucket=xxx")
    assert bad.status_code == 422


def test_ageing_404_unknown_customer(client):
    assert client.get("/api/customers/zzz-unknown/ageing").status_code == 404


def test_settings_default_writable_and_validates(client):
    r = client.put("/api/settings/shop", json={"shop_name": "Gopal Kirana", "upi_id": "gopal@upi"})
    assert r.status_code == 200
    assert client.get("/api/settings/shop").json()["upi_id"]["value"] == "gopal@upi"
    assert client.put("/api/settings/shop", json={"upi_id": "not-a-vpa"}).status_code == 422
    assert client.put("/api/settings/shop", json={"reminder_lang": "xx"}).status_code == 422


def test_settings_read_only_when_env_set(client, monkeypatch):
    monkeypatch.setenv("SHOP_UPI_ID", "env@bank")
    main.init_db()
    r = client.put("/api/settings/shop", json={"upi_id": "user@bank"})
    assert r.status_code == 409
    assert client.get("/api/settings/shop").json()["upi_id"]["read_only"] is True


def test_reminder_link_has_upi_and_no_side_effects(client):
    add(client, "Ramesh", "credit", 400, main.time.time() - 40 * DAY)
    client.put("/api/settings/shop", json={"upi_id": "gopal@upi", "shop_name": "Gopal"})
    nk = main._norm.make_name_key("Ramesh", "en")
    before = client.get("/api/promises").json()
    r = client.post(f"/api/customers/{nk}/reminder-link", json={"lang": "hi"})
    assert r.status_code == 200
    d = r.json()
    assert d["upi_link"].startswith("upi://pay?")
    assert "UPI: gopal@upi" in d["message"]
    assert d["tone"] == "follow_up"   # 31+ day balance forces follow-up
    assert client.get("/api/promises").json() == before  # no side effects
    # no phone on record -> whatsapp_url null
    assert d["whatsapp_url"] is None
    assert client.post(f"/api/customers/{nk}/reminders").status_code == 200
    assert client.post("/api/customers/zzz/reminder-link", json={"lang": "hi"}).status_code == 404


def test_reminder_rejects_zero_balance(client):
    add(client, "Ramesh", "credit", 500)
    add(client, "Ramesh", "payment", 500)
    nk = main._norm.make_name_key("Ramesh", "en")
    assert client.post(f"/api/customers/{nk}/reminder-link", json={"lang": "hi"}).status_code == 422


def test_promise_lifecycle_supersede_cancel_reschedule(client):
    now = main.time.time()
    add(client, "Ramesh", "credit", 600, now - 20 * DAY)
    nk = main._norm.make_name_key("Ramesh", "en")
    today = main._ist_date(now).isoformat()
    p1 = client.post("/api/promises", json={"name_key": nk, "promised_on": today})
    assert p1.status_code == 200 and p1.json()["amount_source"] == "balance_snapshot"
    p2 = client.post("/api/promises", json={"name_key": nk, "promised_on": today, "amount_paise": 500, "source": "voice"})
    assert p2.status_code == 200 and p2.json()["amount_source"] == "stated"
    # newest first; new one is due_today, first was superseded
    lst = client.get(f"/api/promises?name_key={nk}").json()["promises"]
    assert len(lst) == 2
    assert lst[0]["status"] == "due_today" and lst[0]["id"] == p2.json()["id"]
    assert lst[0]["remaining_paise"] == 500
    # cancel, then reschedule must 409
    assert client.post(f"/api/promises/{p2.json()['id']}/cancel").status_code == 200
    assert client.patch(f"/api/promises/{p2.json()['id']}", json={"promised_on": "2027-01-01"}).status_code == 409
    assert client.post("/api/promises/99999/cancel").status_code == 404


def test_promise_kept_by_payment(client):
    now = main.time.time()
    add(client, "Ramesh", "credit", 100, now - 10 * DAY)
    nk = main._norm.make_name_key("Ramesh", "en")
    p = client.post("/api/promises", json={"name_key": nk, "promised_on": main._ist_date(now).isoformat()}).json()
    add(client, "Ramesh", "payment", 100)  # full payment after promise created
    lst = client.get(f"/api/promises?name_key={nk}").json()["promises"]
    assert lst[0]["status"] == "kept" and lst[0]["paid_paise"] == 10000


def test_promise_unknown_customer_404(client):
    assert client.post("/api/promises", json={"name_key": "zzz", "promised_on": "2026-12-01"}).status_code == 404


def test_promise_nothing_owed_422(client):
    add(client, "Ramesh", "credit", 100)
    add(client, "Ramesh", "payment", 100)
    nk = main._norm.make_name_key("Ramesh", "en")
    r = client.post("/api/promises", json={"name_key": nk, "promised_on": "2026-12-01"})
    assert r.status_code == 422


def test_promise_parse_voice_flow(client):
    add(client, "Ramesh", "credit", 500)
    nk = main._norm.make_name_key("Ramesh", "en")
    r = client.post("/api/promises/parse", json={"name": "Ramesh", "text": "kal paanch sau dega", "lang": "hi-IN"})
    assert r.status_code == 200
    d = r.json()
    assert "date" in d and d["amount_paise"] == 50000
    assert client.post("/api/promises/parse", json={"name": "Ramesh", "text": "koi idea nahi", "lang": "hi-IN"}).json()["needs_clarification"] is True


def test_promise_counts_in_summary(client):
    now = main.time.time()
    # Separate customers so the "one open promise" rule doesn't supersede the due one
    add(client, "Ramesh", "credit", 300, now - 5 * DAY)
    add(client, "Sita", "credit", 200, now - 5 * DAY)
    rk = main._norm.make_name_key("Ramesh", "en")
    sk = main._norm.make_name_key("Sita", "en")
    today = main._ist_date(now).isoformat()
    client.post("/api/promises", json={"name_key": rk, "promised_on": today})
    client.post("/api/promises", json={"name_key": sk, "promised_on": main._ist_date(now - DAY).isoformat()})
    s = client.get("/api/collect/summary").json()
    assert s["promises_due_today"] == 1
    assert s["promises_missed"] == 1


# ---- 6.10 Pay page / signed links ----

def test_pay_url_none_without_config(client, monkeypatch):
    monkeypatch.delenv("PUBLIC_BASE_URL", raising=False)
    monkeypatch.delenv("PAY_LINK_SECRET", raising=False)
    add(client, "Ramesh", "credit", 400)
    nk = main._norm.make_name_key("Ramesh", "en")
    d = client.post(f"/api/customers/{nk}/reminder-link", json={"lang": "hi"}).json()
    assert d["pay_url"] is None
    assert client.get("/pay").status_code == 404


def test_pay_link_sign_verify_roundtrip(client, monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://khata.example.com")
    monkeypatch.setenv("PAY_LINK_SECRET", "test-secret")
    add(client, "Ramesh", "credit", 400)
    nk = main._norm.make_name_key("Ramesh", "en")
    d = client.post(f"/api/customers/{nk}/reminder-link", json={"lang": "hi"}).json()
    assert d["pay_url"] and d["pay_url"].startswith("https://khata.example.com/pay?")
    # /pay renders the amount (UPI is unset here -> the "UPI not set" note path)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(d["pay_url"]).query))
    page = client.get("/pay", params=q)
    assert page.status_code == 200 and "₹400" in page.text
    # Tampered signature rejected
    bad = client.get("/pay", params={"d": "aaa", "s": "0000000000000000"})
    assert "Invalid or expired" in bad.text


# ---- 6.18-6.23 warn_recent / customer upsert ----

def test_reminder_warn_recent(client):
    add(client, "Ramesh", "credit", 400)
    nk = main._norm.make_name_key("Ramesh", "en")
    d1 = client.post(f"/api/customers/{nk}/reminder-link", json={"lang": "hi"}).json()
    assert d1["warn_recent"] is False and d1["last_reminder_at"] is None
    client.post(f"/api/customers/{nk}/reminders")
    d2 = client.post(f"/api/customers/{nk}/reminder-link", json={"lang": "hi"}).json()
    assert d2["warn_recent"] is True
    assert d2["last_reminder_at"] is not None
    assert "dinpeli" in d2["recent_note"] or "din pehle" in d2["recent_note"]


def test_customer_upsert_preserves_omitted_fields(client):
    add(client, "Ramesh", "credit", 400)
    nk = main._norm.make_name_key("Ramesh", "en")
    client.post("/api/customers", json={"name": "Ramesh", "phone": "+919876543210"})
    # Phone now present -> reminder builds a wa.me URL
    d = client.post(f"/api/customers/{nk}/reminder-link", json={"lang": "hi"}).json()
    assert d["whatsapp_url"] and "wa.me/919876543210" in d["whatsapp_url"]
    # Update area only: phone must survive (the old INSERT OR REPLACE zeroed it)
    client.post("/api/customers", json={"name": "Ramesh", "area": "Colony Road"})
    d2 = client.post(f"/api/customers/{nk}/reminder-link", json={"lang": "hi"}).json()
    assert "wa.me/919876543210" in d2["whatsapp_url"]


def test_promise_query_due_and_missed(client):
    now = main.time.time()
    today = main._ist_date(now).isoformat()
    add(client, "Ramesh", "credit", 300, now - 5 * DAY)
    add(client, "Sita", "credit", 200, now - 5 * DAY)
    rk = main._norm.make_name_key("Ramesh", "en")
    sk = main._norm.make_name_key("Sita", "en")
    # Ramesh due today, Sita missed (yesterday)
    client.post("/api/promises", json={"name_key": rk, "promised_on": today})
    client.post("/api/promises", json={"name_key": sk, "promised_on": main._ist_date(now - DAY).isoformat()})
    due = client.get("/api/promises/query?when=due").json()
    assert due["count"] == 1 and due["promises"][0]["name_key"] == rk
    assert due["promises"][0]["status"] == "due_today"
    missed = client.get("/api/promises/query?when=missed").json()
    assert missed["count"] == 1 and missed["promises"][0]["name_key"] == sk
    assert "Sita" in missed["spoken"]  # the missed one is named in the spoken line
    assert client.get("/api/promises/query?when=xx").status_code == 422


def test_promise_query_parser_intent(client):
    # rules parser: "kiska vaada toota" -> promise_query
    r = main.parse("kiska vaada toota", "hi-IN")
    assert r["intent"] == "promise_query", r
    r2 = main.parse("aaj kaun dega", "hi-IN")
    assert r2["intent"] == "promise_query", r2


# ---- 6.38 performance: summary under 100ms on seed data ----

def test_collect_summary_under_100ms(client):
    now = main.time.time()
    # Seed scale: a dozen customers, a couple of entries each
    for i in range(12):
        add(client, f"Cust{i}", "credit", 100 + i, now - (i % 5) * DAY)
        add(client, f"Cust{i}", "payment", 20, now - (i % 5) * DAY + 1000)
    t0 = main.time.perf_counter()
    s = client.get("/api/collect/summary").json()
    elapsed_ms = (main.time.perf_counter() - t0) * 1000
    assert s["customer_count"] >= 12
    assert elapsed_ms < 100, f"summary took {elapsed_ms:.1f}ms"
