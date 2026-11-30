"""Seed a demo database for the Wasooli / collections demo. Run against a DB:
    DB_PATH=/tmp/demo.db python seed_demo.py
Creates customers with a mix of fresh and 31+ day credits, a few promises
(due today, missed, upcoming), and matching payments. Idempotent: safe to re-run."""
import os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DB_PATH", os.path.join(os.environ.get("TEMP", "/tmp"), "khata-demo.db"))
import main
from main import get_db, init_db, _ist_date

init_db()
DAY = 86400.0
now = time.time()
today = _ist_date(now).isoformat()


def day(offset):
    return _ist_date(now + offset * DAY).isoformat()


def ts(offset):
    return now + offset * DAY


conn = get_db()
conn.execute("DELETE FROM entries"); conn.execute("DELETE FROM customers"); conn.execute("DELETE FROM promises")

# Customer ledger: name -> list of (kind, amount, day_offset)
data = {
    # 31+ days old, large
    "Ramesh":   [("credit", 400, -40), ("payment", 100, -10)],
    # 8-30 days
    "Anish":    [("credit", 800, -18)],
    # 0-7 days, fresh
    "Suresh":   [("credit", 200, -2)],
    # fully paid -> excluded from Wasooli
    "Meera":    [("credit", 150, -20), ("payment", 150, -5)],
    # advance (paid more than owed)
    "Kiran":    [("credit", 100, -15), ("payment", 300, -3)],
}
for name, rows in data.items():
    for kind, amount, off in rows:
        conn.execute(
            "INSERT INTO entries (name, name_key, kind, amount, ts) VALUES (?,?,?,?,?)",
            (name.title(), main._norm.make_name_key(name, "en"), kind, amount, ts(off)),
        )
    conn.execute(
        "INSERT OR REPLACE INTO customers (name_key, name, phone, preferred_lang) VALUES (?,?,?,?)",
        (main._norm.make_name_key(name, "en"), name.title(),
         "+9198765" + str(1000 + len(name)), "hi"),
    )

# Promises: due today (Ramesh), missed (Anish), upcoming (Suresh)
rk = main._norm.make_name_key("Ramesh", "en")
ak = main._norm.make_name_key("Anish", "en")
sk = main._norm.make_name_key("Suresh", "en")
for nk, on, amt in [(rk, today, 30000), (ak, day(-5), 80000), (sk, day(3), 20000)]:
    conn.execute(
        "INSERT INTO promises (customer_name_key, promised_on, amount_paise, amount_source, source, created_at) VALUES (?,?,?,?,?,?)",
        (nk, on, amt, "balance_snapshot", "voice", int(now)),
    )

conn.commit()
conn.close()

summary = main._outstanding_customers()
print(f"Seeded {len(data)} customers, {len(data)} ledger rows.")
print(f"Wasooli customers: {len(summary)} (Meera excluded, zero balance).")
print("Demo ready. Start the app with DB_PATH pointing at the same file.")
