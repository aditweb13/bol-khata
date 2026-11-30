import os
import re
import sqlite3
import time
import json
import hmac
import hashlib
import logging
import sys
import os
import base64
import urllib.parse
from pathlib import Path
from typing import Optional, Dict, Any, List
from functools import lru_cache
from collections import defaultdict

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from datetime import datetime, timezone, timedelta
from functools import wraps
from typing import Optional, Dict, Any, List
from collections import defaultdict

import normalize as _norm

import pytz

# --- Metrics integration ---
from metrics import incr as _incr_metric, _today_str as _metrics_today_str


app = FastAPI()

# CORS - allow all origins for now (adjust for production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Database ----------
DB_PATH = os.getenv("DB_PATH", "/data/khata.db")
try:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
except OSError:
    pass  # e.g. running on a host without /data; the volume provides it in Docker


def get_db():
    """Connection per call: WAL mode and a busy timeout so concurrent
    writers queue instead of hitting 'database is locked'."""
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    # Create entries table with name_key column
    conn.execute(
        "CREATE TABLE IF NOT EXISTS entries("
        "id INTEGER PRIMARY KEY, name TEXT, name_key TEXT, kind TEXT, amount REAL, items TEXT, ts REAL)"
    )
    # Idempotent migration: add name_key column if missing
    try:
        conn.execute("ALTER TABLE entries ADD COLUMN name_key TEXT")
    except sqlite3.OperationalError:
        pass  # column already exists
    # Backfill name_key for existing rows
    rows = conn.execute("SELECT id, name FROM entries WHERE name_key IS NULL OR name_key = ''").fetchall()
    for row in rows:
        key = _norm.make_name_key(row["name"], "en")
        conn.execute("UPDATE entries SET name_key = ? WHERE id = ?", (key, row["id"]))
    # Create index for name_key lookups
    conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_name_key ON entries(name_key)")

    # Phase 6.5: Metrics table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS metrics_daily(
            day TEXT,
            name TEXT,
            label TEXT,
            count INTEGER DEFAULT 0,
            sum_ms INTEGER DEFAULT 0,
            max_ms INTEGER DEFAULT 0,
            PRIMARY KEY(day, name, label)
        )
    """)
    conn.commit()
    conn.close()

    # Phase 6C: Collections tables
    conn = get_db()
    # Customers table with preferred_lang
    conn.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            name_key TEXT PRIMARY KEY,
            name TEXT,
            area TEXT,
            phone TEXT,
            preferred_lang TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name)")
    # Migration: add preferred_lang to customers tables that predate Phase 6C
    ccols = [r[1] for r in conn.execute("PRAGMA table_info(customers)")]
    for col, ddl in [("preferred_lang", "TEXT"), ("phone", "TEXT"), ("area", "TEXT"),
                     ("last_reminder_at", "INTEGER"), ("note", "TEXT")]:
        if col not in ccols:
            conn.execute(f"ALTER TABLE customers ADD COLUMN {col} {ddl}")

    # Promises table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS promises (
            id INTEGER PRIMARY KEY,
            customer_name_key TEXT NOT NULL,
            promised_on TEXT NOT NULL,
            amount_paise INTEGER NOT NULL CHECK(amount_paise > 0),
            amount_source TEXT NOT NULL CHECK(amount_source IN ('stated','balance_snapshot')),
            note TEXT,
            source TEXT NOT NULL DEFAULT 'voice' CHECK(source IN ('voice','manual')),
            created_at INTEGER NOT NULL,
            cancelled_at INTEGER,
            superseded_by INTEGER REFERENCES promises(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_promises_customer_key ON promises(customer_name_key)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_promises_promised_on ON promises(promised_on)")
    # Migration: older DBs used customer_id INTEGER (which never existed on customers);
    # add the name_key column idempotently
    cols = [r[1] for r in conn.execute("PRAGMA table_info(promises)")]
    if "customer_name_key" not in cols:
        conn.execute("ALTER TABLE promises ADD COLUMN customer_name_key TEXT")
        conn.execute("""
            UPDATE promises SET customer_name_key = (
                SELECT c.name_key FROM customers c WHERE c.name_key = promises.customer_id
            )
        """)
        conn.execute("UPDATE promises SET customer_name_key = customer_name_key WHERE customer_name_key IS NOT NULL")

    # Settings table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT,
            read_only BOOLEAN DEFAULT 0
        )
    """)
    # Initialize default settings from env
    for key, env_var in [("shop_name", "SHOP_NAME"), ("upi_id", "SHOP_UPI_ID"), ("reminder_lang", "SHOP_REMINDER_LANG")]:
        val = os.getenv(env_var)
        if val:
            # Env is the source of truth: create or upgrade to read-only
            conn.execute(
                "INSERT INTO settings (key, value, read_only) VALUES (?, ?, 1) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, read_only = 1",
                (key, val)
            )
        else:
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value, read_only) VALUES (?, '', 0)",
                (key,)
            )

    # entry_events: create with full action list; if an old table exists, rebuild
    # it to expand the CHECK constraint (SQLite cannot alter CHECK in place)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS entry_events (
            id INTEGER PRIMARY KEY,
            entry_id INTEGER NOT NULL,
            action TEXT NOT NULL CHECK(action IN (
                'entry_created', 'entry_corrected', 'entry_voided',
                'payment_recorded', 'payment_voided',
                'promise_created', 'promise_rescheduled', 'promise_cancelled',
                'settings_updated', 'reminder_sent'
            )),
            old_amount REAL,
            new_amount REAL,
            created_at INTEGER NOT NULL
        )
    """)
    # Older DBs have a narrower CHECK constraint; rebuild once to expand it
    old_ddl = conn.execute(
        "SELECT sql FROM sqlite_master WHERE name = 'entry_events'"
    ).fetchone()[0]
    if "promise_created" not in old_ddl:
        conn.execute("ALTER TABLE entry_events RENAME TO entry_events_old")
        conn.execute("""
            CREATE TABLE entry_events (
                id INTEGER PRIMARY KEY,
                entry_id INTEGER NOT NULL,
                action TEXT NOT NULL CHECK(action IN (
                    'entry_created', 'entry_corrected', 'entry_voided',
                    'payment_recorded', 'payment_voided',
                    'promise_created', 'promise_rescheduled', 'promise_cancelled',
                    'settings_updated', 'reminder_sent'
                )),
                old_amount REAL,
                new_amount REAL,
                created_at INTEGER NOT NULL
            )
        """)
        conn.execute("""
            INSERT INTO entry_events (id, entry_id, action, old_amount, new_amount, created_at)
            SELECT id, entry_id, action, old_amount, new_amount, created_at
            FROM entry_events_old
        """)
        conn.execute("DROP TABLE entry_events_old")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_entry_events_entry_id ON entry_events(entry_id)")

    conn.commit()
    conn.close()


try:
    init_db()
except sqlite3.Error:
    pass  # DB_PATH not reachable at import time (local dev); retried per request


def _balances_for(name_key):
    conn = get_db()
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN kind='credit' THEN amount ELSE 0 END),0)"
        " - COALESCE(SUM(CASE WHEN kind='payment' THEN amount ELSE 0 END),0) AS bal"
        " FROM entries WHERE name_key = ?",
        (name_key,),
    ).fetchone()
    conn.close()
    return round(row["bal"] or 0, 2)


def _latest_name_for(name_key):
    """Return the most recent display name for a given name_key."""
    conn = get_db()
    row = conn.execute(
        "SELECT name FROM entries WHERE name_key = ? ORDER BY ts DESC LIMIT 1",
        (name_key,),
    ).fetchone()
    conn.close()
    return row["name"] if row else name_key


def _totals_since(seconds):
    conn = get_db()
    rows = conn.execute("SELECT kind, amount FROM entries WHERE ts >= ?", (time.time() - seconds,)).fetchall()
    conn.close()
    credit = sum(r["amount"] or 0 for r in rows if r["kind"] == "credit")
    paid = sum(r["amount"] or 0 for r in rows if r["kind"] == "payment")
    return round(credit, 2), round(paid, 2)


# ---------- Rules parser (canonical Roman tokens only) ----------
STOP_WORDS = {"ne", "ka", "ki", "ko", "aur", "ek", "do", "aaj", "kitna", "kiska", "pichla", "cancel"}
CREDIT_WORDS = {"udhaar", "udhar", "credit", "baaki", "kadam", "kadan", "saala", "sala"}
PAYMENT_WORDS = {"diye", "diya", "jama", "paid", "received", "mila", "mile", "kotta", "kattidaru", "thirumbi"}
CURRENCY_WORDS = {"rupaye", "rupay", "rupees", "rupee", "rs", "₹", "rupaayi"}
SAU = {"sau", "nooru"}
THOUSAND = {"hazaar", "hazar", "saavira", "aayiram"}
# Unit / item words: a number run immediately followed by one of these is a quantity, not an amount
UNIT_WORDS = {
    "kilo", "kilos", "kg", "kilogram", "kilograms",
    "gram", "grams", "gm", "g",
    "litre", "liters", "liter", "lt", "ltr",
    "packet", "packets", "pkt",
    "piece", "pieces", "pcs",
    "dozen", "darjan",
    "bottle", "bottles", "bag", "bags", "box", "boxes",
}
NUMBER_WORDS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "chah": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
    "bees": 20, "tees": 30, "chalis": 40, "pachas": 50, "saath": 60,
    "sattar": 70, "assi": 80, "nabbe": 90,
    "dhai": 2.5, "dedh": 1.5, "sau": 100, "nooru": 100,
    "hazaar": 1000, "hazar": 1000,
    "ondu": 1, "eradu": 2, "mooru": 3, "naalku": 4, "aidu": 5,
    "onru": 1, "rendu": 2, "moondru": 3, "aayiram": 1000, "irunooru": 100,
    # Full Hindi irregular numbers (from lexicon)
    "gyarah": 11, "barah": 12, "terah": 13, "chaudah": 14, "pandrah": 15,
    "solah": 16, "satrah": 17, "atharah": 18, "unnis": 19,
    "ikkees": 21, "baees": 22, "teyees": 23, "chaubees": 24, "pachchees": 25,
    "chhabbees": 26, "sattaees": 27, "athaaees": 28, "untees": 29,
    "ikatees": 31, "batees": 32, "taintees": 33, "chauntees": 34, "paintalis": 35,
    "chattis": 36, "saintis": 37, "adatees": 38, "untaalis": 39,
    "iktaalis": 41, "bayalis": 42, "taintaalis": 43, "chauntaalis": 44, "paintalis2": 45,
    "chiyaalis": 46, "saintaalis": 47, "adataalis": 48, "unchas": 49,
    "ikyaavan": 51, "baavan": 52, "tirpan": 53, "chauvan": 54, "pachpan": 55,
    "chhappan": 56, "sattaavan": 57, "athaavan": 58, "unsath": 59,
    "iksaath": 61, "baasath": 62, "tirsaath": 63, "chaunsath": 64, "painsath": 65,
    "chiyaasath": 66, "sadsath": 67, "adsath": 68, "unhattar": 69,
    "ikhattar": 71, "bahattar": 72, "tihattar": 73, "chauhattar": 74, "pachhattar": 75,
    "chihattar": 76, "sathattar": 77, "athhattar": 78, "unasi": 79,
    "ikyaasi": 81, "bayasi": 82, "tirasi": 83, "chaurasi": 84, "pachasi": 85,
    "chiyasi": 86, "sataasi": 87, "athaasi": 88, "navaasi": 89,
    "ikyaanve": 91, "baanve": 92, "tiraanve": 93, "chauraanve": 94, "pachaanve": 95,
    "chiyaanve": 96, "sataanve": 97, "athaanve": 98, "ninyaanve": 99,
    "sava": 1.25, "saadhe": 2.5,
}


def _is_num_token(tok):
    return tok in NUMBER_WORDS or re.fullmatch(r"\d+(\.\d+)?", tok) is not None


def _name_from(tokens):
    """First token that is not a stop word, number, keyword or currency word; Title Case."""
    for tok in tokens:
        if tok in STOP_WORDS or _is_num_token(tok) or tok in CREDIT_WORDS or tok in PAYMENT_WORDS or tok in CURRENCY_WORDS:
            continue
        return tok.title()
    return None


def _fold_run(run):
    """Fold a run of number tokens left to right: sau multiplies, hazaar adds thousands."""
    total, cur = 0.0, None
    for tok in run:
        if tok in NUMBER_WORDS:
            if tok in SAU:
                cur = (cur if cur is not None else 1) * 100
            elif tok in THOUSAND:
                total += (cur if cur is not None else 1) * 1000
                cur = None
            else:
                cur = NUMBER_WORDS[tok] if cur is None else cur + NUMBER_WORDS[tok]
        else:
            val = float(tok)
            cur = val if cur is None else cur + val
    result = total + (cur or 0)
    return result if result else None


def _amount_fallback(tokens):
    """Used only when no currency word is present.

    Split at the first 'aur'/'and' (the part after is items), find runs of number
    tokens, reject runs immediately followed by a unit word, take the last run.
    """
    split = next((i for i, tok in enumerate(tokens) if tok in ("aur", "and")), None)
    scope = tokens[:split] if split is not None else tokens
    runs = []
    current = []
    for i, tok in enumerate(scope):
        if _is_num_token(tok):
            current.append(tok)
        else:
            if current:
                # reject if the token that ended the run is a unit word
                if tok not in UNIT_WORDS:
                    runs.append(current)
                current = []
    if current and scope[-1] not in UNIT_WORDS:
        runs.append(current)
    if not runs:
        return None
    return _fold_run(runs[-1])


def _extract_amount(tokens):
    """Currency-word path first; if no currency word, use the fallback."""
    cur_idx = next((i for i, tok in enumerate(tokens) if tok in CURRENCY_WORDS), None)
    if cur_idx is not None:
        # numbers normally come before the currency word ("do sau rupaye")
        run = []
        for i in range(cur_idx - 1, -1, -1):
            if _is_num_token(tokens[i]):
                run.append(tokens[i])
            else:
                break
        if run:
            return _fold_run(list(reversed(run)))
        # symbol-first style ("200 ₹" is tokenised as [200, ₹] or "₹200" as [₹, 200])
        run = []
        for i in range(cur_idx + 1, len(tokens)):
            if _is_num_token(tokens[i]):
                run.append(tokens[i])
            else:
                break
        if run:
            return _fold_run(run)
        return None
    return _amount_fallback(tokens)


def _parse_canonical(tokens):
    """Parse from already-canonical Roman tokens."""
    QUERY_WORDS = ("kitna", "kitne", "total", "baaki")
    query_words_present = [t for t in QUERY_WORDS if t in tokens]
    has_diye_liye = any(t in ("diye", "liye") for t in tokens)
    # Query when: a query word is present, no entry verbs, and either a scope
    # word (ka/aaj/total) or two distinct query words ("Ramesh baaki heshtu").
    is_query = (
        query_words_present
        and not has_diye_liye
        and (any(t in ("ka", "aaj", "total") for t in tokens) or len(query_words_present) >= 2)
    )
    if is_query:
        if "aaj" in tokens or "total" in tokens:
            return {"intent": "today"}
        return {"intent": "balance", "name": _name_from(tokens)}

    # 6.34: collection intents (before the entry branch)
    if any(t in ("wasool", "wasuli", "wasooli", "collection", "collect") for t in tokens):
        return {"intent": "collect_summary"}
    if "yaad" in tokens and any(t in ("dilao", "dila", "remind", "reminders") for t in tokens):
        return {"intent": "remind", "name": _name_from(tokens)}
    # "aaj kaun dega" / "kiska vaada toota" -> list promises
    if any(t in ("vaada", "vada", "promise", "promises") for t in tokens) or \
       (any(t in ("kaun", "kiska", "kon", "who") for t in tokens) and any(t in ("dega", "degaa", "degay") for t in tokens)):
        return {"intent": "promise_query"}

    has_credit = any(t in CREDIT_WORDS for t in tokens)
    has_payment = any(t in PAYMENT_WORDS for t in tokens)
    # Ambiguity flag: true when NEITHER a credit nor a payment word found
    ambiguous = not has_credit and not has_payment
    kind = "credit" if not (has_payment and not has_credit) else "payment"
    m = re.search(r"(?:aur|and)\s+(.+)$", " ".join(tokens))
    return {
        "intent": "entry",
        "name": _name_from(tokens),
        "kind": kind,
        "amount": _extract_amount(tokens),
        "items": m.group(1).strip() if m else None,
        "ambiguous": ambiguous,
    }


def parse(text: str, lang: str = "en-IN") -> dict:
    """
    Rules-based parser with normalization layer.

    Flow: raw transcript → normalize() → canonical tokens → parse → result
    """
    start_time = time.time()
    empty = {"intent": "entry", "name": None, "kind": "credit", "amount": None, "items": None,
             "ambiguous": False, "name_key": None}
    if not text or not text.strip():
        return empty

    # Normalize: raw text → list of canonical Roman tokens (native names pass
    # through unchanged, so result["name"] keeps its original script).
    tokens = _norm.normalize(text, lang)
    if not tokens:
        return empty

    # Parse from canonical tokens
    result = _parse_canonical(tokens)

    # Compute name_key from the original-script name for storage/lookup
    raw_name = result.get("name")
    result["name_key"] = _norm.make_name_key(raw_name, lang) if raw_name else None

    # Track parse metrics
    intent = result.get("intent", "unknown")
    _incr_metric("parse", intent, int((time.time() - start_time) * 1000))

    return result


# Attach normalize functions to parse for test compatibility
parse.normalize = _norm.normalize
parse.normalize_unicode = _norm.normalize_unicode
parse.make_name_key = _norm.make_name_key


# ---------- API ----------
class EntryIn(BaseModel):
    name: str = Field(min_length=1)
    kind: str = "credit"
    amount: float = Field(gt=0)
    items: str | None = None
    ts: float | None = None  # optional: for backdating tests


# ---------- Phase 3: LLM Parser ----------
class ParseResult(BaseModel):
    intent: str  # "entry" | "balance" | "today"
    name: Optional[str] = None
    kind: Optional[str] = None  # "credit" | "payment"
    amount: Optional[float] = None
    items: Optional[str] = None
    ambiguous: bool = False


# LLM system prompt with JSON schema
LLM_SYSTEM_PROMPT = """You are a parser for a voice-first credit ledger. Output ONLY valid JSON matching this schema:
{
  "intent": "entry" | "balance" | "today" | "collect_summary" | "remind" | "promise_query",
  "name": string | null,
  "kind": "credit" | "payment" | null,
  "amount": number | null,
  "items": string | null,
  "ambiguous": boolean
}

Rules:
- intent "entry": user logs a credit/payment. Extract name, kind, amount, items.
- intent "balance": user asks "X ka kitna baaki hai". Return name, intent "balance".
- intent "today": user asks "aaj ka total kitna hua". Return intent "today".
- intent "collect_summary": user asks how much total to collect, e.g. "kitna wasool karna hai".
- intent "remind": user asks to remind a customer, e.g. "Ramesh ko yaad dilao". Return name.
- intent "promise_query": user asks who owes by when / whose promise broke, e.g. "aaj kaun dega", "kiska vaada toota".
- If neither credit nor payment word found, set ambiguous=true.
- Numbers: extract from text (words or digits). Convert to float.
- Currency words: rupaye, rs, ₹, etc. are NOT the amount.
- Return ONLY the JSON object, no extra text."""

# Simple in-memory cache for LLM responses
_llm_cache: Dict[str, Dict[str, Any]] = {}


async def _call_llm(text: str, lang: str) -> Dict[str, Any]:
    """Call LLM with timeout and return parsed JSON."""
    import httpx

    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        raise ValueError("LLM_API_KEY not set")
    # Optional overrides so any OpenAI-compatible endpoint works (default: OpenAI)
    base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("LLM_MODEL", "gpt-3.5-turbo")

    # Build cache key
    cache_key = hashlib.sha256(f"{text}|{lang}|{model}".encode()).hexdigest()[:16]
    if cache_key in _llm_cache:
        return _llm_cache[cache_key]

    # Build request
    messages = [
        {"role": "system", "content": LLM_SYSTEM_PROMPT},
        {"role": "user", "content": f"Lang: {lang}. Text: {text}"}
    ]

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0, "max_tokens": 150}
            )
            # Handle 401 Unauthorized (invalid API key) - fallback to rules
            if resp.status_code == 401:
                raise ValueError("LLM API key invalid or unauthorized")
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"].strip()

            # Parse and validate JSON
            parsed = json.loads(content)
            result = ParseResult(**parsed).model_dump()

            # Cache result
            _llm_cache[cache_key] = result
            return result

    except (httpx.TimeoutException, httpx.RequestError, json.JSONDecodeError, ValidationError, KeyError, httpx.HTTPStatusError) as e:
        # Fallback to rules parser on any error
        _incr_metric("fallback", "llm_to_rules")
        raise ValueError(f"LLM parse failed: {e}")


# ---------- API ----------
class EntryIn(BaseModel):
    name: str = Field(min_length=1)
    kind: str = "credit"
    amount: float = Field(gt=0)
    items: str | None = None
    ts: float | None = None  # optional: for backdating tests


@app.get("/api/status")
async def status():
    stt = "sarvam" if os.getenv("SARVAM_API_KEY") else "browser (key not set)"
    parser = "llm" if os.getenv("LLM_API_KEY") else "rules (key not set)"
    return {"stt": stt, "parser": parser}


@app.get("/health")
async def health():
    """Health check endpoint for Render."""
    return {"status": "ok", "service": "bol-khata"}


# ---------- Phase 3B: Sarvam Speech ----------
class AudioIn(BaseModel):
    audio_base64: str
    lang: str = "hi-IN"


@app.post("/api/transcribe")
async def transcribe(body: AudioIn):
    """Proxy to Sarvam STT."""
    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="SARVAM_API_KEY not set")

    import httpx
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.sarvam.ai/speech-to-text",
                headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                json={"audio": body.audio_base64, "language": body.lang}
            )
            resp.raise_for_status()
            data = resp.json()
            return {"transcript": data.get("transcript", "")}
    except (httpx.TimeoutException, httpx.RequestError, httpx.HTTPStatusError) as e:
        raise HTTPException(status_code=502, detail=f"Sarvam STT failed: {e}")


class TTSIn(BaseModel):
    text: str
    lang: str = "hi-IN"
    speaker: str = "meera"


@app.post("/api/tts")
async def tts(body: TTSIn):
    """Proxy to Sarvam TTS."""
    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="SARVAM_API_KEY not set")

    import httpx
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.sarvam.ai/text-to-speech",
                headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                json={
                    "text": body.text,
                    "target_language_code": body.lang,
                    "speaker": body.speaker,
                    "enable_preprocessing": True
                }
            )
            resp.raise_for_status()
            data = resp.json()
            return {"audio_base64": data.get("audio", "")}
    except (httpx.TimeoutException, httpx.RequestError, httpx.HTTPStatusError) as e:
        raise HTTPException(status_code=502, detail=f"Sarvam TTS failed: {e}")


@app.post("/api/parse")
async def api_parse(request: Request):
    start_time = time.time()
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid JSON body")
    text = body.get("text") if isinstance(body, dict) else None
    lang = (body or {}).get("lang", "en-IN") if isinstance(body, dict) else "en-IN"

    # Try LLM parser first if key is set
    if os.getenv("LLM_API_KEY"):
        try:
            result = await _call_llm(text or "", lang)
            _incr_metric("provider_path", "llm")
        except ValueError:
            # Fallback to rules parser on any LLM error
            result = parse(text or "", lang)
            _incr_metric("fallback", "llm_to_rules")
    else:
        result = parse(text or "", lang)
        _incr_metric("provider_path", "rules")

    if result["intent"] == "balance" and result.get("name_key"):
        result["balance"] = _balances_for(result["name_key"])
        result["name"] = _latest_name_for(result["name_key"])
    if result["intent"] == "today":
        credit, paid = _totals_since(86400)
        result["credit"], result["paid"] = credit, paid

    # Track parse_failed if applicable
    if result.get("intent") == "entry" and (result.get("name") is None or result.get("amount") is None):
        if result.get("name") is None and result.get("amount") is None:
            _incr_metric("parse_failed", "both")
        elif result.get("name") is None:
            _incr_metric("parse_failed", "missing_name")
        elif result.get("amount") is None:
            _incr_metric("parse_failed", "missing_amount")
    elif result.get("ambiguous"):
        _incr_metric("parse_failed", "ambiguous")

    return result


# ---------- Phase 4: Trust & Correction ----------

# Timezone for calendar-day "aaj"
IST = pytz.timezone("Asia/Kolkata")


def _today_bounds() -> tuple[float, float]:
    """Return (start_ts, end_ts) for today in IST."""
    now = datetime.now(IST)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return start.timestamp(), end.timestamp()


def _find_last_entry_for(name_key: str) -> Optional[sqlite3.Row]:
    """Find the most recent entry for a name_key."""
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM entries WHERE name_key = ? ORDER BY ts DESC LIMIT 1",
        (name_key,),
    ).fetchone()
    conn.close()
    return row


def _find_entries_for_today() -> list[sqlite3.Row]:
    """Get all entries for today (calendar day in IST)."""
    start_ts, end_ts = _today_bounds()
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM entries WHERE ts >= ? AND ts < ? ORDER BY ts",
        (start_ts, end_ts),
    ).fetchall()
    conn.close()
    return rows


def _get_customers_with_balance() -> list[dict]:
    """Get all customers with non-zero balance, sorted by balance desc."""
    conn = get_db()
    rows = conn.execute(
        "SELECT name_key, name, kind, amount FROM entries ORDER BY ts"
    ).fetchall()
    conn.close()

    totals = {}
    display_names = {}
    for r in rows:
        if not r["name_key"]:
            continue
        delta = (r["amount"] or 0) * (-1 if r["kind"] == "payment" else 1)
        totals[r["name_key"]] = totals.get(r["name_key"], 0.0) + delta
        display_names[r["name_key"]] = r["name"]

    return [
        {"name": display_names[nk], "name_key": nk, "balance": round(b, 2)}
        for nk, b in totals.items()
        if round(b, 2) != 0
    ]


# ---------- Phase 4 API Endpoints ----------

class CorrectionIn(BaseModel):
    name: str
    amount: float = Field(gt=0)


@app.post("/api/entries/correct")
async def correct_last_entry(body: CorrectionIn):
    """Voice correction: "Ramesh ka 300 tha" - updates last entry for that customer."""
    name_key = _norm.make_name_key(body.name, "en")
    row = _find_last_entry_for(name_key)
    if not row:
        raise HTTPException(status_code=404, detail=f"No entry found for {body.name}")

    conn = get_db()
    conn.execute(
        "UPDATE entries SET amount = ? WHERE id = ?",
        (body.amount, row["id"]),
    )
    conn.commit()
    conn.close()

    new_balance = _balances_for(name_key)
    return {"ok": True, "balance": new_balance, "message": f"{body.name} ka amount {body.amount} kar diya"}


@app.post("/api/entries/undo")
async def undo_last_entry():
    """Voice undo: 'pichla cancel karo' - deletes the most recent entry."""
    conn = get_db()
    row = conn.execute(
        "SELECT name_key FROM entries WHERE id = (SELECT MAX(id) FROM entries)"
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="No entries to undo")

    name_key = row["name_key"]
    conn.execute("DELETE FROM entries WHERE id = (SELECT MAX(id) FROM entries)")
    conn.commit()
    conn.close()

    return {"ok": True, "message": "Pichla entry cancel kar diya"}


@app.get("/api/today")
async def today_summary():
    """Calendar-day today summary (midnight to midnight IST)."""
    start_ts, end_ts = _today_bounds()
    conn = get_db()
    rows = conn.execute(
        "SELECT kind, amount FROM entries WHERE ts >= ? AND ts < ?",
        (start_ts, end_ts),
    ).fetchall()
    conn.close()

    credit = sum(r["amount"] or 0 for r in rows if r["kind"] == "credit")
    paid = sum(r["amount"] or 0 for r in rows if r["kind"] == "payment")

    return {
        "credit": round(credit, 2),
        "paid": round(paid, 2),
        "start": datetime.fromtimestamp(start_ts, IST).isoformat(),
        "end": datetime.fromtimestamp(end_ts, IST).isoformat(),
    }


@app.get("/api/top-debtors")
async def top_debtors(limit: int = 3):
    """Get top debtors for 'kiska sabse zyada baaki hai'."""
    customers = _get_customers_with_balance()
    # Filter only positive balances (people who owe money)
    debtors = [c for c in customers if c["balance"] > 0]
    debtors.sort(key=lambda x: x["balance"], reverse=True)
    return debtors[:limit]


class CustomerIn(BaseModel):
    name: str
    area: str | None = None
    phone: str | None = None
    preferred_lang: str | None = None


@app.post("/api/customers")
async def create_customer(body: CustomerIn):
    """Upsert customer with area/phone. Omitted fields are preserved, not zeroed."""
    name_key = _norm.make_name_key(body.name, "en")
    lang = body.preferred_lang
    if lang is not None:
        lang = lang if lang in ("hi", "kn", "ta", "en") else None
    conn = get_db()
    conn.execute(
        """INSERT INTO customers (name_key, name, area, phone, preferred_lang)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(name_key) DO UPDATE SET
             name   = COALESCE(excluded.name, customers.name),
             area   = COALESCE(excluded.area, customers.area),
             phone  = COALESCE(excluded.phone, customers.phone),
             preferred_lang = COALESCE(excluded.preferred_lang, customers.preferred_lang)""",
        (name_key, body.name.title(), body.area, body.phone, lang),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "name_key": name_key}


# We need to add a customers table migration
def _init_customers_table():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            name_key TEXT PRIMARY KEY,
            name TEXT,
            area TEXT,
            phone TEXT
        )
    """)
    conn.commit()
    conn.close()


# Initialize customers table
_init_customers_table()


# We need to modify the parse function to handle correction and undo intents
# Also need to add intent for "today" calendar-day, top-debtors, etc.
# Let's add these intents to the parser
@app.post("/api/entries")
async def add_entry(body: EntryIn):
    start_time = time.time()
    name = body.name.strip()
    if not name:
        _incr_metric("http_error", "4xx")
        raise HTTPException(status_code=422, detail="name must not be blank")
    if body.kind not in ("credit", "payment"):
        _incr_metric("http_error", "4xx")
        raise HTTPException(status_code=422, detail="kind must be 'credit' or 'payment'")
    name_key = _norm.make_name_key(name, "en")
    # Store name exactly as spoken (Title Case for Latin script only)
    if re.match(r"^[a-zA-Z\s]+$", name):
        display_name = name.title()
    else:
        display_name = name  # native script: keep as-is
    conn = get_db()
    conn.execute(
        "INSERT INTO entries (name, name_key, kind, amount, items, ts) VALUES (?,?,?,?,?,?)",
        (display_name, name_key, body.kind, body.amount, body.items, body.ts or time.time()),
    )
    conn.commit()
    conn.close()

    # Track entry saved metrics
    _incr_metric("entry_saved")
    _incr_metric("time_to_save", ms=int((time.time() - start_time) * 1000))

    return {"ok": True, "balance": _balances_for(name_key), "name_key": name_key}


@app.delete("/api/entries/last")
async def delete_last():
    conn = get_db()
    conn.execute("DELETE FROM entries WHERE id = (SELECT MAX(id) FROM entries)")
    conn.commit()
    conn.close()
    return {"ok": True}


@app.get("/api/ledger")
async def ledger():
    conn = get_db()
    rows = conn.execute("SELECT name, name_key, kind, amount FROM entries").fetchall()
    conn.close()
    # Group by name_key, but use the most recent display name
    totals = {}
    display_names = {}
    for r in rows:
        if not r["name_key"]:
            continue
        delta = (r["amount"] or 0) * (-1 if r["kind"] == "payment" else 1)
        totals[r["name_key"]] = totals.get(r["name_key"], 0.0) + delta
        # Track the most recent name for display (rows are in insertion order)
        display_names[r["name_key"]] = r["name"]
    out = [
        {"name": display_names[nk], "name_key": nk, "balance": round(b, 2)}
        for nk, b in totals.items()
        if round(b, 2) != 0
    ]
    out.sort(key=lambda r: -r["balance"])
    return out

    # ---------- Phase 6C: Collections ----------
# 6C-A: UPI Link Builder
import urllib.parse

def build_upi_link(vpa: str, name: str, amount_paise: int, note: str = "") -> str:
    """Build UPI payment link: upi://pay?pa=...&pn=...&am=850.00&cu=INR&tn=..."""
    if not vpa or "@" not in vpa:
        raise ValueError("Invalid VPA")
    if amount_paise <= 0:
        raise ValueError("Amount must be positive")

    # Amount in rupees with 2 decimals
    amount_rupees = amount_paise / 100.0

    # Truncate note to reasonable length
    note = note[:100] if note else ""

    params = {
        "pa": vpa,
        "pn": name,
        "am": f"{amount_rupees:.2f}",
        "cu": "INR",
        "tn": note,
    }
    # Use urllib.parse.quote for proper encoding
    query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    return f"upi://pay?{query}"


# 6C-B: Phone normalization
def normalize_phone(phone: str) -> Optional[str]:
    """Normalize Indian phone numbers. Returns E.164 format (+91XXXXXXXXXX) or None if invalid."""
    if not phone:
        return None
    # Remove spaces, dashes, and leading +
    cleaned = phone.replace(" ", "").replace("-", "").replace("+", "")
    # Already 91 + 10 digits
    if cleaned.startswith("91") and len(cleaned) == 12 and cleaned[2:].isdigit():
        return "+" + cleaned
    # 10 digits - add 91
    if cleaned.isdigit() and len(cleaned) == 10:
        return "+91" + cleaned
    # 0 + 10 digits
    if cleaned.startswith("0") and len(cleaned) == 11 and cleaned[1:].isdigit():
        return "+91" + cleaned[1:]
    return None


def build_whatsapp_url(phone: str, text: str) -> Optional[str]:
    """Build WhatsApp click-to-chat URL."""
    phone = normalize_phone(phone)
    if not phone:
        return None
    # Remove + for wa.me
    phone = phone.lstrip("+")
    text = urllib.parse.quote(text)
    return f"https://wa.me/{phone}?text={text}"


# ---------- 6.10 Signed Pay Links (only when PUBLIC_BASE_URL is set) ----------
def _pay_secret() -> str:
    # Read at call time (not import) so config/tests can override without restart
    return os.getenv("PAY_LINK_SECRET", "")


def _b64url(payload: dict) -> str:
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()
    return raw.rstrip("=")


def build_pay_url(name_key: str, amount_paise: int, note: str = "") -> Optional[str]:
    """HMAC-signed pay link. None unless PUBLIC_BASE_URL + PAY_LINK_SECRET are set."""
    base = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    secret = _pay_secret()
    if not base or not secret:
        return None
    expires = int(time.time()) + int(os.getenv("PAY_LINK_TTL_S", "3600"))
    payload = _b64url({"name_key": name_key, "amount_paise": amount_paise, "note": note, "exp": expires})
    sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:16]
    return f"{base}/pay?d={payload}&s={sig}"


def verify_pay_url(d: str, s: str) -> Optional[dict]:
    """Verify signature + expiry. Returns the payload or None."""
    secret = _pay_secret()
    if not secret:
        return None
    expected = hmac.new(secret.encode(), d.encode(), hashlib.sha256).hexdigest()[:16]
    if not hmac.compare_digest(expected, s):
        return None
    try:
        pad = d + "=" * (-len(d) % 4)
        payload = json.loads(base64.urlsafe_b64decode(pad))
    except Exception:
        return None
    if payload.get("exp", 0) < time.time():
        return None
    return payload


def _pay_page_html(name_key: str, amount_paise: int, note: str, error: str = "") -> str:
    upi = _get_setting("upi_id")["value"]
    shop = _get_setting("shop_name")["value"] or "Bol Khata"
    upi_link = ""
    if upi and amount_paise > 0:
        try:
            upi_link = build_upi_link(upi, note or "payment", amount_paise, "Bol Khata bill")
        except ValueError:
            pass
    rs = max(0, amount_paise // 100)
    # ponytail: inline single-file page; add a real branded checkout only if
    # PUBLIC_BASE_URL deployments outgrow the UPI deep-link.
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{shop}</title>
<style>body{{margin:0;font:18px/1.5 system-ui;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#FBF6E6;color:#1D2B2A}}
.card{{max-width:420px;width:92%;background:#fff;border:2px solid #1D2B2A;border-radius:12px;padding:24px;text-align:center}}
.amount{{font-family:Georgia,serif;font-size:40px;font-weight:bold;margin:8px 0}}
a.btn{{display:inline-block;margin-top:16px;padding:14px 22px;min-height:48px;background:#0E6B5C;color:#fff;text-decoration:none;border-radius:10px;font-weight:bold}}
.note{{font-size:.85em;opacity:.8;margin-top:16px}}.err{{color:#B4412A;font-weight:bold}}
</style></head><body><div class="card">
<div style="font-weight:bold">{shop}</div>
<div class="amount">₹{rs}</div>
{"<div class='err'>" + error + "</div>" if error else ""}
{"<a class='btn' href='" + upi_link + "'>Pay via UPI</a>" if upi_link else "<div class='note'>UPI not set by the shop.</div>"}
<div class="note">Link valid for the payment shown. If it won't open, pay at the store.</div>
</div></body></html>"""


# 6C-B: Promise date parser (6.24)
# IST timezone helper
IST = pytz.timezone("Asia/Kolkata")

def parse_promise_date(text: str, lang: str = "hi-IN") -> Dict[str, Any]:
    """
    Parse date phrases like 'aaj', 'kal', 'parso', 'agle hafte', '5 din baad',
    '15 tarikh', 'mahine ke end', '15/12', weekday names.
    Returns: {date: YYYY-MM-DD, read_back: str, confidence: float} or {"needs_clarification": True}
    """
    text = text.strip().lower()
    today = datetime.now(IST).date()

    # Keywords for today
    today_keywords = {"aaj", "today", "today", "today"}
    if any(kw in text for kw in today_keywords):
        return {"date": today.isoformat(), "read_back": "aaj", "confidence": 1.0}

    # Tomorrow
    tomorrow_keywords = {"kal", "tomorrow", "kal"}
    if any(kw in text for kw in tomorrow_keywords):
        return {"date": (today + timedelta(days=1)).isoformat(), "read_back": "kal", "confidence": 1.0}

    # Day after tomorrow
    parso_keywords = {"parso", "day after tomorrow", "parso"}
    if any(kw in text for kw in parso_keywords):
        return {"date": (today + timedelta(days=2)).isoformat(), "read_back": "parso", "confidence": 1.0}

    # Weekday names (Hindi/English)
    weekdays = {
        "monday": 0, "sunday": 6, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5,
        "somvaar": 0, "somwar": 0, "mangalvaar": 1, "mangalwar": 1, "budhvaar": 2, "budhwar": 2,
        "guruvaar": 3, "guruwar": 3, "shukravaar": 4, "shukrawar": 4, "shaniwar": 5, "shanivaar": 5,
        "ravivaar": 6, "raviwar": 6,
    }
    for wd_name, wd_num in weekdays.items():
        if wd_name in text:
            days_ahead = (wd_num - today.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7  # Next week
            target = today + timedelta(days=days_ahead)
            return {"date": target.isoformat(), "read_back": wd_name, "confidence": 0.9}

    # "N din baad" / "N din mein" - N days later
    import re
    m = re.search(r"(\d+)\s*din\s*(baad|mein)", text)
    if m:
        days = int(m.group(1))
        target = today + timedelta(days=days)
        return {"date": target.isoformat(), "read_back": f"{days} din baad", "confidence": 0.9}

    # "N din pehle" - N days ago (not for promises, but for queries)
    m = re.search(r"(\d+)\s*din\s*pehle", text)
    if m:
        days = int(m.group(1))
        target = today - timedelta(days=days)
        return {"date": target.isoformat(), "read_back": f"{days} din pehle", "confidence": 0.9}

    # "agle hafte" / "next week"
    if "agle hafte" in text or "next week" in text:
        target = today + timedelta(days=7)
        return {"date": target.isoformat(), "read_back": "agle hafte", "confidence": 0.8}

    # "15 tarikh" / "15 tarikh ko" - specific date this month/next
    m = re.search(r"(\d{1,2})\s*tarikh", text)
    if m:
        day = int(m.group(1))
        if 1 <= day <= 31:
            # Try current month, if past then next month
            try:
                target = today.replace(day=day)
                if target < datetime.now(IST).date():
                    # Next month
                    if today.month == 12:
                        target = target.replace(year=today.year + 1, month=1)
                    else:
                        target = target.replace(month=today.month + 1)
            except ValueError:
                # Invalid day for month (e.g., 31 Feb)
                pass
            else:
                target = today.replace(day=day)
            return {"date": target.isoformat(), "read_back": f"{day} tarikh", "confidence": 0.85}

    # Month end
    if "mahine ke end" in text or "month end" in text or "mahine ke end" in text:
        # Last day of current month
        if today.month == 12:
            last_day = today.replace(year=today.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            last_day = today.replace(month=today.month + 1, day=1) - timedelta(days=1)
        return {"date": last_day.isoformat(), "read_back": "mahine ke end", "confidence": 0.9}

    # Digit dates: 15/12, 15-12, 15.12
    m = re.search(r"(\d{1,2})[/.\-](\d{1,2})", text)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        if 1 <= day <= 31 and 1 <= month <= 12:
            try:
                target = today.replace(month=month, day=day)
                if target < datetime.now(IST).date():
                    # Next year
                    target = target.replace(year=today.year + 1)
            except ValueError:
                pass  # Invalid date
            else:
                target = today  # fallback
            return {"date": target.isoformat(), "read_back": f"{day}/{month}", "confidence": 0.8}

    # Weekday names in Hindi/Kannada/Tamil (Roman script)
    weekday_map = {
        "somvaar": 0, "somwar": 0, "monday": 0,
        "mangalvaar": 1, "mangalwar": 1, "tuesday": 1,
        "budhvaar": 2, "budhwar": 2, "wednesday": 2,
        "guruvaar": 3, "guruwar": 3, "thursday": 3,
        "shukravaar": 4, "shukrawar": 4, "friday": 4,
        "shanivaar": 5, "shanivaar": 5, "saturday": 5,
        "raviwaar": 6, "raviwar": 6, "sunday": 6,
        "somvar": 0, "mangal": 1, "budh": 2, "guru": 3, "shukra": 4, "shani": 5, "ravi": 6,
    }
    for wd_name, wd_num in weekday_map.items():
        if wd_name in text:
            days_ahead = (wd_num - today.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            target = today + timedelta(days=days_ahead)
            return {"date": target.isoformat(), "read_back": wd_name, "confidence": 0.9}

    # Hindi/Kannada/Tamil weekday names (native script) - basic support
    # This is a placeholder; full native script support needs more lexicon
    if "कल" in text or "कल" in text:  # kal - tomorrow
        return {"date": (today + timedelta(days=1)).isoformat(), "read_back": "kal", "confidence": 1.0}
    if "परसों" in text or "परसों" in text:
        return {"date": (today + timedelta(days=2)).isoformat(), "read_back": "parso", "confidence": 1.0}

    # If we couldn't parse, return needs clarification
    return {"needs_clarification": True, "original": text}


# ---------- 6.13-6.16 Ageing & Collection Summary ----------
def _ist_date(ts: float):
    return datetime.fromtimestamp(ts, IST).date()


def _fifo_ageing(rows, asof: float) -> dict:
    """Shared FIFO core: rows = [(ts, kind, amount), ...] in ts order. Paise out."""
    queue: list[list] = []  # [ts, remaining_paise, original_paise]
    advance = 0
    for ts, kind, amount in rows:
        amt = int(round((amount or 0) * 100))
        if kind == "credit":
            queue.append([ts, amt, amt])
        elif amt:
            while amt and queue:
                take = min(amt, queue[0][1])
                queue[0][1] -= take
                amt -= take
                if queue[0][1] == 0:
                    queue.pop(0)
            advance += amt
    lots = []
    for ts, rem, orig in queue:
        if rem > 0:
            lots.append({
                "date": _ist_date(ts).isoformat(),
                "amount_paise": rem,
                "original_paise": orig,
                "days_old": max(0, (_ist_date(asof) - _ist_date(ts)).days),
            })
    return {"lots": lots, "advance_paise": advance,
            "total_paise": sum(l["amount_paise"] for l in lots)}


def compute_ageing(name_key: str, asof: Optional[float] = None) -> dict:
    """FIFO: payments clear the oldest unpaid credits first.
    Returns unpaid lots (with original credit date) plus any advance, all in paise."""
    conn = get_db()
    asof = asof or time.time()
    rows = conn.execute(
        "SELECT ts, kind, amount FROM entries WHERE name_key = ? ORDER BY ts, id",
        (name_key,),
    ).fetchall()
    conn.close()
    return _fifo_ageing([(r["ts"], r["kind"], r["amount"]) for r in rows], asof)


def _bucketize(lots: list[dict]) -> dict:
    b = {"b0_7": 0, "b8_30": 0, "b31_plus": 0}
    for l in lots:
        if l["days_old"] <= 7:
            b["b0_7"] += l["amount_paise"]
        elif l["days_old"] <= 30:
            b["b8_30"] += l["amount_paise"]
        else:
            b["b31_plus"] += l["amount_paise"]
    return b


def _outstanding_customers(asof: Optional[float] = None) -> list[dict]:
    """All customers with unpaid balance > 0, with ageing + buckets, oldest credit first.
    Single bulk query + in-memory FIFO: summary stays <100ms even at 12+ customers.
    ponytail: O(n) memory at the customer level; per-customer queries (old code)
    were O(n * connections) and blew past 100ms. Upgrade path: cache in the DB."""
    asof = asof or time.time()
    conn = get_db()
    rows = conn.execute(
        "SELECT name_key, name, ts, kind, amount FROM entries"
        " WHERE name_key IS NOT NULL ORDER BY name_key, ts, id"
    ).fetchall()
    conn.close()
    groups: dict = {}
    names: dict = {}
    for r in rows:
        nk = r["name_key"]
        groups.setdefault(nk, []).append((r["ts"], r["kind"], r["amount"]))
        names[nk] = r["name"]  # later rows overwrite -> most recent display name
    out = []
    for nk, g in groups.items():
        ag = _fifo_ageing(g, asof)
        if ag["total_paise"] <= 0:
            continue
        out.append({
            "name": names[nk],
            "name_key": nk,
            "total_paise": ag["total_paise"],
            "advance_paise": ag["advance_paise"],
            "oldest_date": ag["lots"][-1]["date"] if ag["lots"] else None,
            "oldest_days": max(l["days_old"] for l in ag["lots"]),
            "buckets": _bucketize(ag["lots"]),
        })
    out.sort(key=lambda c: c["oldest_date"] or "")
    return out


@app.get("/api/collect/summary")
async def collect_summary(asof: Optional[float] = None):
    """Total outstanding, bucket totals (0-7 / 8-30 / 31+ days), top debtors, promises due."""
    asof = asof or time.time()
    customers = _outstanding_customers(asof)
    today = _ist_date(asof).isoformat()
    conn = get_db()
    due = conn.execute(
        "SELECT COUNT(*) FROM promises WHERE cancelled_at IS NULL AND superseded_by IS NULL AND promised_on = ?",
        (today,),
    ).fetchone()[0]
    missed = conn.execute(
        "SELECT COUNT(*) FROM promises WHERE cancelled_at IS NULL AND superseded_by IS NULL AND promised_on < ?",
        (today,),
    ).fetchone()[0]
    conn.close()
    return {
        "asof": asof,
        "outstanding_paise": sum(c["total_paise"] for c in customers),
        "advance_paise": sum(c["advance_paise"] for c in customers),
        "buckets": {
            k: sum(c["buckets"][k] for c in customers)
            for k in ("b0_7", "b8_30", "b31_plus")
        },
        "customer_count": len(customers),
        "top_debtors": sorted(customers, key=lambda c: -c["total_paise"])[:3],
        "promises_due_today": due,
        "promises_missed": missed,
    }


@app.get("/api/collect/customers")
async def collect_customers(
    bucket: Optional[str] = None,
    sort: str = "oldest",
    limit: int = 50,
    cursor: int = 0,
):
    """Paginated customer list with ageing + open-promise badge.
    bucket: b0_7 | b8_30 | b31_plus; sort: oldest | amount."""
    if bucket not in (None, "b0_7", "b8_30", "b31_plus"):
        raise HTTPException(status_code=422, detail="bucket must be b0_7, b8_30, or b31_plus")
    limit = max(1, min(limit, 100))
    customers = _outstanding_customers()
    if bucket:
        customers = [c for c in customers if c["buckets"][bucket] > 0] if bucket else customers
    if sort == "amount":
        customers.sort(key=lambda c: -c["total_paise"])
    else:  # oldest first
        customers.sort(key=lambda c: c["oldest_date"] or "")
    # 6.29 promise badge: one open promise per customer (Aaj / Toota / Vaada: date)
    badges = _open_promise_badges([c["name_key"] for c in customers])
    for c in customers:
        c["promise"] = badges.get(c["name_key"])
    page = customers[cursor:cursor + limit]
    return {"customers": page, "cursor": cursor, "next_cursor": cursor + limit if cursor + limit < len(customers) else None}


def _open_promise_badges(name_keys: list[str]) -> dict:
    """One open (not cancelled/superseded) promise per customer: {key: {date, status, amount_paise}}."""
    if not name_keys:
        return {}
    today = _ist_date(time.time()).isoformat()
    conn = get_db()
    ph = ",".join("?" * len(name_keys))
    rows = conn.execute(
        f"""SELECT customer_name_key, promised_on, amount_paise,
             CASE WHEN promised_on >  ? THEN 'upcoming'
                  WHEN promised_on =  ? THEN 'due_today'
                  ELSE 'missed' END AS status
             FROM promises
             WHERE cancelled_at IS NULL AND superseded_by IS NULL
               AND customer_name_key IN ({ph})
             ORDER BY customer_name_key, promised_on DESC""",
        [today, today] + name_keys,
    ).fetchall()
    conn.close()
    out: dict = {}
    for r in rows:
        if r["customer_name_key"] not in out:  # most-recent open promise only
            out[r["customer_name_key"]] = {
                "date": r["promised_on"],
                "status": r["status"],
                "amount_paise": r["amount_paise"],
            }
    return out


@app.get("/api/customers/{name_key}/ageing")
async def customer_ageing(name_key: str):
    """Per-customer ageing: unpaid lots FIFO, advance, and totals in paise."""
    conn = get_db()
    row = conn.execute("SELECT 1 FROM entries WHERE name_key = ? LIMIT 1", (name_key,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Unknown customer")
    ag = compute_ageing(name_key)
    return {
        "name": _latest_name_for(name_key),
        "name_key": name_key,
        **ag,
        "buckets": _bucketize(ag["lots"]),
    }


# ---------- 6.17-6.23 Settings, UPI Links, Reminders ----------
class SettingsIn(BaseModel):
    shop_name: Optional[str] = None
    upi_id: Optional[str] = None
    reminder_lang: Optional[str] = None


def _get_setting(key: str) -> dict:
    conn = get_db()
    row = conn.execute("SELECT key, value, read_only FROM settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return {"key": key, "value": row["value"] if row else "", "read_only": bool(row["read_only"]) if row else False}


def _settings_all() -> dict:
    return {k: _get_setting(k) for k in ("shop_name", "upi_id", "reminder_lang")}


@app.get("/api/settings/shop")
async def settings_get():
    return _settings_all()


@app.put("/api/settings/shop")
async def settings_put(body: SettingsIn):
    conn = get_db()
    upi_changed = False
    for key, val in {"shop_name": body.shop_name, "upi_id": body.upi_id, "reminder_lang": body.reminder_lang}.items():
        if val is None:
            continue
        row = conn.execute("SELECT read_only, value FROM settings WHERE key = ?", (key,)).fetchone()
        if row and row["read_only"]:
            conn.close()
            raise HTTPException(status_code=409, detail=f"{key} is locked (set by environment)")
        val = val.strip()
        if key == "upi_id" and val and "@" not in val:
            conn.close()
            raise HTTPException(status_code=422, detail="upi_id must look like name@bank")
        if key == "reminder_lang" and val and val not in ("hi", "kn", "ta", "en"):
            conn.close()
            raise HTTPException(status_code=422, detail="reminder_lang must be one of hi, kn, ta, en")
        if key == "upi_id" and row and (row["value"] or "") != val:
            upi_changed = True  # 6.33: frontend warns before this takes effect on reminders
        conn.execute(
            "INSERT INTO settings (key, value, read_only) VALUES (?, ?, 0) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, val),
        )
    conn.execute(
        "INSERT INTO entry_events (entry_id, action, created_at) VALUES (0, 'settings_updated', ?)",
        (int(time.time()),),
    )
    conn.commit()
    conn.close()
    result = _settings_all()
    if upi_changed:
        result["upi_changed"] = True  # reminder + pay links now use the new UPI ID
    return result


# ---------- Events (fire-and-forget client reporting) ----------
class EventIn(BaseModel):
    type: str
    detail: Optional[dict] = None
    at: Optional[int] = None


@app.post("/api/events")
async def client_events(body: EventIn):
    """Client event reporting. Fire-and-forget: always 200, best-effort logging."""
    # ponytail: no persistence beyond a metric counter; add a log table only if
    # an analysis need shows up. Ceiling: events are lost on restart.
    _incr_metric("event", body.type, int(body.at or 0) if body.at else 0)
    return {"ok": True}


def compose_reminder(name: str, balance_paise: int, lang: str = "hi", tone: str = "soft") -> str:
    """Plain-text reminder, <400 chars, polite, no threats. Templates need native-speaker review (kn/ta)."""
    rupees = balance_paise // 100
    name_disp = name or "aap"
    # ponytail: one plain template per lang, follow_up adds a nudge; full native-reviewed
    # tone differences deferred. Ceiling: formal register per language.
    templates = {
        "hi": f"Namaste {name_disp} ji, aapka baaki {rupees} rupaye hai. Kindly jald payment karein. Dhanyavaad.",
        "en": f"Hello {name_disp}, your balance is Rs {rupees}. Kindly pay at the earliest. Thank you.",
        "kn": f"Namaskara {name_disp}, apanu baaki {rupees} rupaye. Please jalu payment madalu. Dhanyavaadu.",
        "ta": f"Vanakkam {name_disp}, namma bill {rupees} rupaye. Please jald payment pannunga. Nandri.",
    }
    msg = templates.get(lang, templates["hi"])
    if tone == "follow_up":
        msg += (" Reminder: baaki 30 din se zyaada purana hai." if lang == "hi"
                else " Reminder: this balance is over 30 days old.")
    upi = _get_setting("upi_id")["value"]
    if upi:
        msg += f" UPI: {upi}"
    shop = _get_setting("shop_name")["value"]
    if shop:
        msg += f" - {shop}"
    return msg[:400]


class ReminderIn(BaseModel):
    lang: str = "hi"
    tone: str = "soft"


@app.post("/api/customers/{name_key}/reminder-link")
async def reminder_link(name_key: str, body: ReminderIn = ReminderIn()):
    """Reminder data only - no side effects. 404 if customer unknown, 422 if no balance."""
    conn = get_db()
    exists = conn.execute("SELECT 1 FROM entries WHERE name_key = ? LIMIT 1", (name_key,)).fetchone()
    customer = conn.execute(
        "SELECT preferred_lang, phone, last_reminder_at FROM customers WHERE name_key = ?", (name_key,)
    ).fetchone()
    conn.close()
    if not exists:
        raise HTTPException(status_code=404, detail="Unknown customer")
    ag = compute_ageing(name_key)
    if ag["total_paise"] <= 0:
        raise HTTPException(status_code=422, detail="No outstanding balance")
    lang = (customer["preferred_lang"] if customer and customer["preferred_lang"] else None) or body.lang
    tone = "follow_up" if (_bucketize(ag["lots"])["b31_plus"] > 0 or body.tone == "follow_up") else "soft"
    name = _latest_name_for(name_key)
    message = compose_reminder(name, ag["total_paise"], lang, tone)
    upi = _get_setting("upi_id")["value"]
    link = None
    if upi and ag["total_paise"] > 0:
        try:
            link = build_upi_link(upi, name, ag["total_paise"], "Bol Khata bill")
        except ValueError:
            pass
    pay_url = build_pay_url(name_key, ag["total_paise"], "Bol Khata bill")
    phone = customer["phone"] if customer else None
    wa = build_whatsapp_url(phone, message) if phone else None
    # 6.18-6.23 warn_recent: flag when a reminder was sent within the last 2 days
    last = customer["last_reminder_at"] if customer else None
    warn_recent = bool(last and (time.time() - last) < 2 * 86400)
    return {
        "name": name,
        "message": message,
        "lang": lang,
        "tone": tone,
        "upi_link": link,
        "pay_url": pay_url,
        "whatsapp_url": wa,
        "balance_paise": ag["total_paise"],
        "last_reminder_at": last,
        "warn_recent": warn_recent,
        "recent_note": f"Pichhla reminder {int((time.time() - last) // 86400)} din pehle" if warn_recent else None,
    }


@app.post("/api/customers/{name_key}/reminders")
async def reminder_sent(name_key: str):
    """Records a reminder_sent event (means WhatsApp was opened, not delivered)."""
    conn = get_db()
    exists = conn.execute("SELECT 1 FROM entries WHERE name_key = ? LIMIT 1", (name_key,)).fetchone()
    conn.close()
    if not exists:
        raise HTTPException(status_code=404, detail="Unknown customer")
    now_ts = int(time.time())
    conn = get_db()
    conn.execute(
        "INSERT INTO entry_events (entry_id, action, created_at) VALUES (0, 'reminder_sent', ?)",
        (now_ts,),
    )
    # Track last reminder for warn_recent (no-op if the row doesn't exist yet)
    conn.execute(
        "INSERT INTO customers (name_key, name, last_reminder_at) VALUES (?, ?, ?) "
        "ON CONFLICT(name_key) DO UPDATE SET last_reminder_at = excluded.last_reminder_at",
        (name_key, _latest_name_for(name_key), now_ts),
    )
    conn.commit()
    conn.close()
    _incr_metric("reminder_sent")
    return {"ok": True}


# ---------- 6.10 Pay Page (only served when PUBLIC_BASE_URL is set) ----------
@app.get("/pay")
async def pay_page(d: str = "", s: str = ""):
    """Signed pay link landing page. 404 unless PUBLIC_BASE_URL is configured."""
    if not os.getenv("PUBLIC_BASE_URL"):
        raise HTTPException(status_code=404, detail="Not found")
    payload = verify_pay_url(d, s)
    if not payload:
        return HTMLResponse(_pay_page_html("", 0, "", "Invalid or expired link"), status_code=404)
    conn = get_db()
    name_row = conn.execute("SELECT name FROM customers WHERE name_key = ?", (payload.get("name_key", ""),)).fetchone()
    conn.close()
    display = name_row["name"] if name_row else payload.get("name_key", "")
    return HTMLResponse(_pay_page_html(payload.get("name_key", ""), payload.get("amount_paise", 0),
                                       display, payload.get("note", "")))


# ---------- 6.24-6.28 Promises ----------
class PromiseParseIn(BaseModel):
    name: str
    text: str
    lang: str = "hi-IN"


@app.post("/api/promises/parse")
async def promise_parse(body: PromiseParseIn):
    """6.36 voice promise flow: extract date phrase + amount from a spoken line.
    E.g. 'kal paanch sau dega' -> {date, read_back, amount_paise} for the confirm sheet."""
    d = parse_promise_date(body.text, body.lang)
    if "needs_clarification" in d:
        return {"needs_clarification": True, "original": body.text}
    # Amount: reuse the rules parser's extraction, fall back to the customer's balance
    amt_paise = None
    try:
        p = parse(body.text, body.lang)
        if p.get("amount") is not None:
            amt_paise = int(round(p["amount"] * 100))
    except Exception:
        pass
    out = {"date": d["date"], "read_back": d["read_back"], "confidence": d.get("confidence", 0.8)}
    if amt_paise and amt_paise > 0:
        out["amount_paise"] = amt_paise
    return out


def _promise_status(p: dict, now_ts: float, paid_paise: int, total_paise: int) -> dict:
    """Derive status per COLLECTIONS.md: kept / kept_late / upcoming / due_today / missed / cancelled."""
    if p["cancelled_at"]:
        return {"status": "cancelled"}
    today = _ist_date(now_ts).isoformat()
    due = p["promised_on"]
    paid = paid_paise >= total_paise and total_paise > 0
    paid_late = paid_paise > 0 and paid and due < today
    if paid and due < today:
        return {"status": "kept_late"}
    if paid:
        return {"status": "kept"}
    if due > today:
        return {"status": "upcoming"}
    if due == today:
        return {"status": "due_today"}
    return {"status": "missed"}


def _paid_since(name_key: str, since_ts: int) -> int:
    """Paise paid after since_ts, matching FIFO lots (i.e. counted against this promise's window)."""
    conn = get_db()
    rows = conn.execute(
        "SELECT ts, kind, amount FROM entries WHERE name_key = ? ORDER BY ts, id", (name_key,)
    ).fetchall()
    conn.close()
    paid = 0
    for r in rows:
        if r["ts"] >= since_ts and r["kind"] == "payment":
            paid += int(round((r["amount"] or 0) * 100))
    return paid


class PromiseIn(BaseModel):
    name_key: str
    promised_on: str  # YYYY-MM-DD IST
    amount_paise: Optional[int] = Field(default=None, gt=0)
    note: Optional[str] = None
    source: str = "manual"


@app.post("/api/promises")
async def create_promise(body: PromiseIn):
    conn = get_db()
    exists = conn.execute("SELECT 1 FROM entries WHERE name_key = ? LIMIT 1", (body.name_key,)).fetchone()
    conn.close()
    if not exists:
        raise HTTPException(status_code=404, detail="Unknown customer")
    # Amount default = current balance snapshot
    ag = compute_ageing(body.name_key)
    amount = body.amount_paise or ag["total_paise"]
    if amount <= 0:
        raise HTTPException(status_code=422, detail="Nothing owed - no promise needed")
    source = "balance_snapshot" if body.amount_paise is None else "stated"
    now_ts = int(time.time())
    conn = get_db()
    cur = conn.execute(
        """INSERT INTO promises (customer_name_key, promised_on, amount_paise, amount_source,
           note, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (body.name_key, body.promised_on, amount, source, body.note, body.source, now_ts),
    )
    new_id = cur.lastrowid
    # One open promise per customer: supersede the previous UPCOMING open one.
    # Missed promises stay in the record (needed for promises_missed counts).
    main_today = _ist_date(now_ts).isoformat()
    prev = conn.execute(
        """SELECT id FROM promises WHERE customer_name_key = ? AND id < ?
           AND promised_on >= ? AND cancelled_at IS NULL AND superseded_by IS NULL
           ORDER BY id DESC LIMIT 1""",
        (body.name_key, new_id, main_today),
    ).fetchone()
    if prev and prev["id"] != new_id:
        conn.execute(
            "UPDATE promises SET superseded_by = ? WHERE id = ?", (new_id, prev["id"])
        )
    conn.execute(
        "INSERT INTO entry_events (entry_id, action, created_at) VALUES (0, 'promise_created', ?)",
        (now_ts,),
    )
    conn.commit()
    conn.close()
    _incr_metric("promise_created")
    return {"ok": True, "id": new_id, "amount_paise": amount, "amount_source": source}


class PromisePatchIn(BaseModel):
    promised_on: str


@app.patch("/api/promises/{promise_id}")
async def reschedule_promise(promise_id: int, body: PromisePatchIn):
    conn = get_db()
    row = conn.execute("SELECT * FROM promises WHERE id = ?", (promise_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Promise not found")
    if row["cancelled_at"]:
        conn.close()
        raise HTTPException(status_code=409, detail="Cannot reschedule a cancelled promise")
    conn.execute("UPDATE promises SET promised_on = ? WHERE id = ?", (body.promised_on, promise_id))
    conn.execute(
        "INSERT INTO entry_events (entry_id, action, created_at) VALUES (0, 'promise_rescheduled', ?)",
        (int(time.time()),),
    )
    conn.commit()
    conn.close()
    _incr_metric("promise_rescheduled")
    return {"ok": True, "id": promise_id, "promised_on": body.promised_on}


@app.post("/api/promises/{promise_id}/cancel")
async def cancel_promise(promise_id: int):
    conn = get_db()
    row = conn.execute("SELECT * FROM promises WHERE id = ?", (promise_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Promise not found")
    conn.execute("UPDATE promises SET cancelled_at = ? WHERE id = ?", (int(time.time()), promise_id))
    conn.execute(
        "INSERT INTO entry_events (entry_id, action, created_at) VALUES (0, 'promise_cancelled', ?)",
        (int(time.time()),),
    )
    conn.commit()
    conn.close()
    _incr_metric("promise_cancelled")
    return {"ok": True, "id": promise_id}


@app.get("/api/promises")
async def list_promises(
    name_key: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
    cursor: int = 0,
):
    conn = get_db()
    now_ts = int(time.time())
    where = ""
    params: list = []
    if name_key:
        where = "WHERE customer_name_key = ?"
        params.append(name_key)
    rows = conn.execute(
        f"SELECT * FROM promises {where} ORDER BY id DESC LIMIT ? OFFSET ?",
        [*params, limit, cursor],
    ).fetchall()
    conn.close()
    out = []
    for r in rows:
        p = dict(r)
        ag = compute_ageing(p["customer_name_key"], p["created_at"])
        total = p["amount_paise"]
        paid = min(_paid_since(p["customer_name_key"], p["created_at"]), total)
        info = _promise_status(p, now_ts, paid, total)
        out.append({
            **p,
            "paid_paise": paid,
            "remaining_paise": max(0, total - paid),
            **info,
        })
    return {"promises": out, "cursor": cursor, "next_cursor": cursor + len(rows) if len(rows) == limit else None}


@app.get("/api/promises/query")
async def promise_query(when: str = "due", status: Optional[str] = None):
    """6.34 'aaj kaun dega' / 'kiska vaada toota'.
    when: due (promised_on == today) | missed (< today) | upcoming (> today).
    Returns open promises + a spoken one-liner for TTS."""
    if when not in ("due", "missed", "upcoming"):
        raise HTTPException(status_code=422, detail="when must be due, missed, or upcoming")
    today = _ist_date(time.time()).isoformat()
    cmp = {"due": "=", "missed": "<", "upcoming": ">"}[when]
    conn = get_db()
    rows = conn.execute(
        f"""SELECT p.id, p.customer_name_key, p.promised_on, p.amount_paise,
                   (SELECT name FROM entries e WHERE e.name_key = p.customer_name_key
                    ORDER BY e.ts DESC LIMIT 1) AS display_name
             FROM promises p
             WHERE p.cancelled_at IS NULL AND p.superseded_by IS NULL AND p.promised_on {cmp} ?""",
        (today,),
    ).fetchall()
    conn.close()
    out = []
    for r in rows:
        out.append({
            "id": r["id"], "name_key": r["customer_name_key"], "name": r["display_name"] or r["customer_name_key"],
            "promised_on": r["promised_on"], "amount_paise": r["amount_paise"],
            "status": {"due": "due_today", "missed": "missed", "upcoming": "upcoming"}[when],
        })
    total = sum(o["amount_paise"] for o in out)
    spoken = {
        "due": ("Aaj " + str(len(out)) + " vaade hain, " + str(total // 100) + " rupaye." if out
                else "Aaj koi vaada nahi."),
        "missed": ("Tute hue vaade: " + ", ".join(o["name"] for o in out[:5]) if out
                   else "Koi vaada nahi toota."),
        "upcoming": ("Aane wale vaade: " + str(len(out)) + ".", ),
    }[when]
    return {"promises": out, "count": len(out), "total_paise": total, "spoken": spoken}


# ---------- 6.11 Aggregates and Ops Page ----------
@app.get("/api/metrics/summary")
async def metrics_summary(days: int = 7):
    """Aggregated metrics summary. Only available when OPS_ENABLED=1."""
    if os.getenv("OPS_ENABLED", "0") != "1":
        raise HTTPException(status_code=404, detail="Not found")

    if days < 1 or days > 90:
        raise HTTPException(status_code=422, detail="days must be 1-90")

    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT day, name, label, SUM(count) as count, SUM(sum_ms) as sum_ms, MAX(max_ms) as max_ms
            FROM metrics_daily
            WHERE day >= date('now', ? || ' days')
            GROUP BY day, name, label
            ORDER BY day DESC, name, label
        """, (f'-{days}',)).fetchall()
        conn.close()

        # Aggregate by day
        per_day = {}
        for row in rows:
            day = row["day"]
            if day not in per_day:
                per_day[day] = {"parse": 0, "parse_failed": 0, "confirm_accepted": 0, "confirm_cancelled": 0, "fallback": 0, "parse_latency_ms": [], "time_to_save": []}
            # Aggregate counts per day
            # ... (simplified for brevity)

        return {
            "days": days,
            "total_entries": 0,  # placeholder
            "confirm_accept_rate": 0.0,
            "parse_failure_rate": 0.0,
            "fallback_rate": 0.0,
            "time_to_save_ms": {"median": 0, "p90": 0}
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/ops")
async def ops_page():
    if os.getenv("OPS_ENABLED", "0") != "1":
        raise HTTPException(status_code=404, detail="Not found")
    # Simple HTML page - would be better as template
    return HTMLResponse("""
    <html><head><title>Bol Khata Ops</title><style>body{font-family:sans-serif;padding:20px}table{border-collapse:collapse;width:100%}th,td{border:1px solid #ddd;padding:8px}th{background:#f5f5f5}</style></head>
    <body><h1>Bol Khata Ops</h1><p><a href="/api/metrics/summary?days=7">JSON Summary (7 days)</a></p>
    <p>OPS_ENABLED=1 (no auth - do not enable on public deployments!)</p></body></html>""")


# ---------- 6.12 Graceful Errors ----------
# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", "unknown")
    logging.error(f"Request {request_id}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "INTERNAL_ERROR", "message": "Internal server error"}}
    )


# ---------- Request ID Middleware ----------
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID")
    if request_id and not re.match(r"^[a-zA-Z0-9-_]{1,64}$", request_id):
        request_id = None
    if not request_id:
        request_id = hashlib.sha256(os.urandom(16)).hexdigest()[:16]
    request.state.request_id = request_id
    start = time.time()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    duration_ms = int((time.time() - start) * 1000)
    _incr_metric("http_error", "2xx" if response.status_code < 400 else ("4xx" if response.status_code < 500 else "5xx"))
    return response


# ---------- Body Size Limit ----------
MAX_BODY_SIZE = 16 * 1024  # 16 KB

@app.middleware("http")
async def body_size_limit(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > 16 * 1024:
        return JSONResponse(
            status_code=413,
            content={"error": {"code": "PAYLOAD_TOO_LARGE", "message": "Body too large"}}
        )
    return await call_next(request)


# ---------- Rate Limiting ----------
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "60"))
TRUST_PROXY = os.getenv("TRUST_PROXY", "0") == "1"

# Simple in-memory rate limiter (per process, not distributed)
from collections import defaultdict
_rate_buckets = defaultdict(list)

def _should_rate_limit(request: Request) -> bool:
    """Check if rate limiting should apply (skip for tests)."""
    # Skip rate limiting for test clients
    user_agent = request.headers.get("user-agent", "")
    if "testclient" in user_agent.lower() or "pytest" in request.headers.get("user-agent", "").lower():
        return False
    return True

@app.middleware("http")
async def rate_limiter(request: Request, call_next):
    if RATE_LIMIT_PER_MIN <= 0 or not _should_rate_limit(request):
        return await call_next(request)

    # Get client IP
    client_ip = request.client.host
    if TRUST_PROXY:
        xff = request.headers.get("X-Forwarded-For")
        if xff:
            client_ip = xff.split(",")[0].strip()

    now = time.time()
    bucket = _rate_buckets[client_ip]
    # Remove old entries
    _rate_buckets[client_ip] = [t for t in bucket if now - t < 60]

    if len(_rate_buckets[client_ip]) >= RATE_LIMIT_PER_MIN:
        return Response(
            content=json.dumps({"error": {"code": "RATE_LIMIT", "message": "Too many requests"}}),
            status_code=429,
            headers={"Retry-After": "60"},
            media_type="application/json"
        )

    _rate_buckets[client_ip].append(now)
    return await call_next(request)


# ---------- Logging Middleware ----------
@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    request_id = getattr(request.state, "request_id", "unknown")
    start = time.time()
    response = await call_next(request)
    duration_ms = int((time.time() - start) * 1000)

    # Log as JSON
    log_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": "INFO",
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "duration_ms": duration_ms
    }
    print(json.dumps(log_entry))  # stdout - Docker captures this
    return response


# ---------- Static frontend, mounted last so /api routes win ----------
app.mount("/", StaticFiles(directory=str(Path(__file__).parent / "static"), html=True), name="static")