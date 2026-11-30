# Collections Module Design

## Overview
The Collections module adds three features to Bol Khata:
1. UPI ID and pay links in reminders
2. Ageing of unpaid credit with spoken collection summary
3. Payment promises

All implemented without API keys, using browser APIs and local computation.

---

## Algorithms

### Ageing Algorithm (FIFO Matching)

**Core Principle**: Match payments to the oldest unpaid credit first (FIFO) using active entries ordered by `(occurred_at, id)`.

**Algorithm**:
1. Get all active entries for a customer, ordered by `(occurred_at, id)`
2. For each entry in order:
   - If credit: add to `unpaid_queue` as `{date: occurred_at, remaining: amount, original: amount}`
   - If payment: 
     - While payment > 0 and unpaid_queue not empty:
       - Apply to oldest unpaid lot
       - Reduce lot's `remaining` by min(payment, lot.remaining)
       - Reduce payment by same amount
       - If lot.remaining == 0, remove from queue
     - If payment > 0 after queue empty: this is an **advance** (store separately)
2. Unpaid lots keep their original credit date (`occurred_at`)
4. Payments exceeding credits become "advance", reported separately
5. Never store negative ageing; advance reported separately

**Bucketing** (by Asia/Kolkata calendar days from credit's `occurred_at` to today):
- Bucket 0-7 days
- Bucket 8-30 days  
- Bucket 31+ days

**Advance Handling**: Payments exceeding credits become "advance", reported separately, never as negative ageing.

### Promise Status Derivation

Status derived from:
- `promised_on` (IST date)
- `cancelled_at` 
- Customer's ACTIVE payments with `occurred_at` >= promise's `created_at`

Statuses:
- `upcoming`: `promised_on` > today
- `due_today`: `promised_on` == today
- `missed`: `promised_on` < today AND not kept
- `kept`: Paid in full by end of promised day (IST)
- `kept_late`: Paid in full after promised day
- `cancelled`: `cancelled_at` is set

Also return: `paid_paise` and `remaining_paise`.

A promise with no stated amount stores customer's balance at creation as snapshot (`amount_source='balance_snapshot'`).
One open promise per customer: creating new marks previous open one superseded (`superseded_by`).
Voiding a payment can flip a kept promise back.

### UPI Link Generation

```
upi://pay?pa={vpa}&pn={encoded_name}&am={amount:.2f}&cu=INR&tn={encoded_note}
```

- Percent-encoding of Unicode names
- Amount to two decimals
- Short note (truncate cleanly)
- Reject invalid VPAs and non-positive amounts

### Reminder Composition

Templates in hi, kn, ta, en as plain data (marked "needs native-speaker review").

Content:
- Greeting with customer's name
- Shop name
- Balance
- UPI ID and amount as plain text
- Pay link when available
- Follow-up tone: promise date when promise exists or was missed
- Soft tone default; follow-up tone when oldest unpaid lot is 31+ days or promise missed
- Polite, no threats, no shaming, under ~400 chars
- Language = customer.preferred_lang, else shop reminder_lang

---

## Schema

### New Tables

```sql
-- Promises table (keyed by customers.name_key; no integer FK needed in prototype)
CREATE TABLE promises (
    id INTEGER PRIMARY KEY,
    customer_name_key TEXT NOT NULL,
    promised_on TEXT NOT NULL,           -- ISO date YYYY-MM-DD (IST)
    amount_paise INTEGER NOT NULL CHECK(amount_paise > 0),
    amount_source TEXT NOT NULL CHECK(amount_source IN ('stated','balance_snapshot')),
    note TEXT,
    source TEXT NOT NULL DEFAULT 'voice' CHECK(source IN ('voice','manual')),
    created_at INTEGER NOT NULL,         -- unix epoch seconds
    cancelled_at INTEGER,                -- null if not cancelled
    superseded_by INTEGER REFERENCES promises(id)
);
```

### Settings Table
```sql
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT,
    read_only BOOLEAN DEFAULT 0
);
```

Keys: `shop_name`, `upi_id`, `reminder_lang`

---

## API Endpoints

### Settings
- `GET /api/settings/shop` - Get shop settings
- `PUT /api/settings/shop` - Update settings (409 if read-only)

### Ageing & Collection Summary
- `GET /api/collect/summary?asof=` - Total outstanding, bucket totals, top debtors, promises due
- `GET /api/collect/customers?bucket=&sort=oldest|amount&limit=&cursor=` - Paginated customer list with ageing
- `GET /api/customers/{id}/ageing` - Per-customer ageing details

### UPI Links & Reminders
- `GET /pay` - Pay page (only when PUBLIC_BASE_URL set)
- `POST /api/customers/{id}/reminder-link` - Returns reminder data (no side effects)
- `POST /api/customers/{id}/reminders` - Records reminder_sent event

### Promises
- `POST /api/promises` - Create promise (body: `name_key`, `promised_on`, optional `amount_paise` = balance snapshot)
- `GET /api/promises?name_key=&limit=&cursor=` - List promises (with derived status)
- `PATCH /api/promises/{id}` - Reschedule (update promised_on; 409 if cancelled)
- `POST /api/promises/{id}/cancel` - Cancel promise
- `POST /api/promises/parse` - 6.36 voice flow: extract date + amount from a spoken line

### Events
- `POST /api/events` - Client event reporting (fire-and-forget)

---

## Frontend Screens

### 6.29 `#collect` ("Wasooli")
- Summary cards: total, 0-7, 8-30, 31+
- Customers oldest first with age chip
- Promise badge (Aaj, Toota, Vaada: date)
- Remind and Vaada buttons

### 6.30 Reminder Preview Sheet
- Exact message, language/tone selectors
- "WhatsApp kholo" (logs event, opens URL)
- "Copy" button
- Note like "Pichhla reminder 2 din pehle"
- Confirm if warn_recent

### 6.31 Promise Sheet
- Chips: Aaj, Kal, Parso, Is hafte
- Date picker
- Amount defaulting to balance
- Voice button
- Confirm showing absolute date and amount

### 6.32 Customer Statement
- Ageing lots
- Open promise
- Promise record

### 6.33 Settings
- Shop name, UPI ID, reminder language
- Read-only when set by env
- Plain validation messages
- Warning when changing UPI ID

### 6.34 Voice Intents (Phase 2 lexicon)
- `collect_summary` ("kitna wasool karna hai")
- `promise_create` ("Ramesh Friday ko dega", "Ramesh kal paanch sau dega")
- `promise_query` ("aaj kaun dega", "kiska vaada toota")
- `remind` ("Ramesh ko yaad dilao")

### 6.35 Spoken Collection Summary
- At most 4 sentences
- Total owed and number of people
- Amount older than 30 days
- Oldest debtor with age
- Promises due today
- Localised table (hi/en complete; kn/ta marked for review)

### 6.36 Voice Promise Flow
- Read back with absolute date: "Ramesh, Shukravaar 12 December ko 500 rupaye dega. Sahi hai?"
- Save only after spoken/tapped confirm
- `remind` voice intent opens preview, never sends

### 6.37 DESIGN.md Compliance
- Tokens, 48px targets, aria-live, empty/error states, light/dark
- Mic screen stays primary

---

## Database Migration (6.9)

### entry_events Migration
SQLite cannot alter CHECK constraint. Rebuild in ONE transaction:
1. Create new table with expanded `action` list (add `promise_created`, `promise_rescheduled`, `promise_cancelled`, `settings_updated`)
2. Copy all rows with identical ids
3. Drop old table
4. Rename new table
5. Recreate indexes

Pre-migration backup first. Test twice-safe.

---

## Frontend Pages

### 6.29 `#collect` (Wasooli)
- Summary cards: total, 0-7, 8-30, 31+
- Customers oldest first with age chip
- Promise badge (Aaj, Toota, Vaada: date)
- Remind and Vaada buttons

### 6.30 Reminder Preview Sheet
- Exact message, language/tone selectors
- "WhatsApp kholo" (logs event, opens URL)
- "Copy" button
- Note: "Pichhla reminder 2 din pehle"
- Confirm if warn_recent

### 6.31 Promise Sheet
- Chips: Aaj, Kal, Parso, Is hafte
- Date picker
- Amount defaulting to balance
- Voice button
- Confirm showing absolute date and amount

### 6.32 Customer Statement
- Ageing lots
- Open promise
- Promise record

### 6.33 Settings
- Shop name, UPI ID, reminder language
- Read-only when set by env
- Plain validation messages
- Warning when changing UPI ID

---

## Voice Intents (Phase 2 Lexicon)
- `collect_summary` ("kitna wasool karna hai")
- `promise_create` ("Ramesh Friday ko dega", "Ramesh kal paanch sau dega")
- `promise_query` ("aaj kaun dega", "kiska vaada toota")
- `remind` ("Ramesh ko yaad dilao")

---

## UPI Link & Pay Page
- `build_upi_link(vpa, name, amount_paise, note)` → `upi://pay?pa=...&pn=...&am=850.00&cu=INR&tn=...`
- `GET /pay` page (only with PUBLIC_BASE_URL)
- HMAC-SHA256 signed (PAY_LINK_SECRET)
- Expiry support

## Reminders
- `compose_reminder(customer, lang, tone, ...)` - templates in hi/kn/ta/en
- `POST /api/customers/{id}/reminder-link` - no side effects
- `POST /api/customers/{id}/reminders` - records `reminder_sent` event
- Phone normalisation: strip spaces/dashes, add 91 to 10-digit, accept 91+10 and 0+10
- `reminder_sent` event means "WhatsApp was opened", not delivered

---

## Voice Intents (Phase 2 Lexicon)
- `collect_summary` ("kitna wasool karna hai")
- `promise_create` ("Ramesh Friday ko dega", "Ramesh kal paanch sau dega")
- `promise_query` ("aaj kaun dega", "kiska vaada toota")
- `remind` ("Ramesh ko yaad dilao")

---

## Tests Required
- Ageing: FIFO, partial payments, advance, backdated, voids/edits, IST boundaries, sum property
- Promise statuses, date parser table, UPI builder, signature tamper/expiry
- Migration tests (twice-safe, data preserved)
- API tests for all endpoints
- Env read-only settings
- Corpus accuracy (Hindi/English ≥90%, Kannada/Tamil reported)
- Performance: <100ms on seed data

---

## Documentation Updates
- COLLECTIONS.md (this file)
- ARCHITECTURE.md (observability, name_key, collections)
- PRD.md (requirements, metrics)
- DESIGN.md (new screens)
- README (env vars, UPI/WhatsApp behaviour)
- MEMORY.md (decisions, limits, changelog v0.9)
- TASK.md (tick verified items)
- .env.example (all variables)

---

## Known Limitations / Deviations
1. Native-script parsing not yet implemented (Phase 2 pending)
2. TalkBack pass on Android (5.7) needs real device
3. Per-customer history view (5.10) deferred
4. Phase 3 providers (LLM/Sarvam) not fully integrated
5. Phase 6.5 metrics store deferred to P2

---

## Audit Summary
Phase 6C backend shipped: FIFO ageing (compute_ageing), /api/collect/summary + /api/collect/customers,
per-customer ageing, settings GET/PUT (env read-only 409), reminder-link (no side effects) + reminders
(reminder_sent event), promises CRUD (supersede upcoming only; kept/kept_late/missed/cancelled statuses),
promise-parse voice flow. Frontend 6.29-6.33, 6.35, 6.36 wired (Wasooli, reminder sheet, promise sheet,
statement sheet, settings, spoken summary, voice promise). 193 tests pass incl. test_collections.py.
Remaining: 6.10 Pay page (needs PUBLIC_BASE_URL + PAY_LINK_SECRET), 6.18-6.23 upsert + warn_recent note,
6.37 TalkBack/device pass, 6.38 corpus accuracy + perf baseline.