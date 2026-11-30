# Architecture

Version 0.2 · Describes the code as it exists, then what is planned.

## 1. Goals that shaped the design
1. `docker compose up` must work with no keys and show the main screen.
2. Every external service needs a local or browser fallback.
3. Fewest moving parts: one container, one file per tier, no build step.
4. A wrong silent save is the worst failure, so confirmation is mandatory.

## 2. System overview
```
┌───────────────────────── Browser (Chrome) ─────────────────────────┐
│  index.html                                                        │
│   mic button ─► SpeechRecognition (lang) ─► transcript text        │
│   transcript ─► POST /api/parse ─► intent JSON                     │
│   intent ─► speechSynthesis read-back + confirm card               │
│   "haan"/button ─► POST /api/entries ─► refresh GET /api/ledger    │
│   Remind ─► https://wa.me/?text=…                                  │
└───────────────────────────────┬────────────────────────────────────┘
                                │ HTTP + JSON
┌───────────────────────────────▼────────────────────────────────────┐
│  FastAPI app (app/main.py) in container "app", port 8000           │
│   /api/status  /api/parse  /api/entries  /api/ledger               │
│   parse(): rules parser                                            │
│   StaticFiles("/") ─► static/index.html                            │
└───────────────────────────────┬────────────────────────────────────┘
                                │ sqlite3
                   /data/khata.db   (Docker volume khata-data)
```

## 3. Deployment view
- `docker-compose.yml` defines one service, `app`, built from `./app`.
- Port mapping `8000:8000`.
- `env_file` points at `.env` with `required: false`, so a missing file is fine.
- Named volume `khata-data` mounted at `/data` keeps the SQLite file across restarts.
- Image: `python:3.12-slim`, installs `fastapi` and `uvicorn`, runs `uvicorn main:app --host 0.0.0.0 --port 8000`.

## 4. Frontend design
Single file, vanilla JavaScript, no framework or build.

| Function | Role |
|---|---|
| `listen()` | Wraps `SpeechRecognition` in a Promise; rejects on error or unsupported browser |
| `speak(text)` | Shows text in the "say" line and speaks it with `speechSynthesis` in the selected language |
| `api(path, opts)` | `fetch` wrapper returning JSON |
| mic `onclick` | Orchestrates: listen, parse, branch on intent, confirm |
| `save()` | Posts the pending entry, clears the card, speaks "Likh liya", refreshes |
| `cancel()` | Clears the pending entry, speaks "Cancel kiya" |
| `refresh()` | Loads the ledger and renders rows with WhatsApp links |

State is one variable, `pending`, holding the entry awaiting confirmation.

### Confirm logic
After the read-back, the app listens once more. A regex for yes words saves; a regex for no words cancels; anything else leaves the card up for the buttons. Buttons always work.

## 5. Backend design
### Data model
```sql
CREATE TABLE entries(
  id     INTEGER PRIMARY KEY,
  name   TEXT,      -- customer, Title Case
  kind   TEXT,      -- 'credit' | 'payment'
  amount REAL,      -- rupees
  items  TEXT,      -- free text, nullable
  ts     REAL       -- unix epoch seconds
);
```
Balance for a customer = sum(amount where kind='credit') minus sum(amount where kind='payment').
There is no customers table yet. Customers exist implicitly as distinct `name` values, which is why same-name customers merge.

### Endpoints
| Endpoint | Behaviour |
|---|---|
| `GET /api/status` | Reports `stt` and `parser` modes from environment variables |
| `POST /api/parse` | Runs `parse()`; adds `balance` for balance intent and `credit`/`paid` (last 86 400 s) for today intent |
| `POST /api/entries` | Inserts a row, returns the new balance |
| `DELETE /api/entries/last` | Deletes the highest id |
| `GET /api/ledger` | Group by name, non-zero balances, descending |

### Concurrency
A new SQLite connection per operation, WAL mode enabled and a 30 s busy timeout, so concurrent writers queue instead of raising "database is locked". Verified with a 50-thread write test. Use Postgres for multi-user scale.

## 6. The rules parser in detail
Input: transcript string. Output: dict with `intent` and fields.

**Tokenising:** lowercase, `₹` padded with spaces, regex `[\w₹.]+`.

**Intent decision**
```
if (kitna|kitne|total|baaki present)
   and (ka|aaj|total present)
   and not (diye|liye present):
       aaj or total present → intent "today"
       else                 → intent "balance", name = first non-stop token
else → intent "entry"
```

**Kind:** credit words {udhaar, udhar, credit, baaki, kadam, kadan, saala, sala}; payment words {diye, diya, jama, paid, received, mila, mile, kotta, kattidaru, thirumbi}; credit wins if both; default credit.

**Amount algorithm**
1. Find a currency token (rupaye, rupay, rupees, rupee, rs, ₹, rupaayi).
2. Walk backwards over number words or numeric tokens; fold left to right: `sau`/`nooru` sets `cur = (cur or 1) × 100`; `hazaar`/`saavira`/`aayiram` adds `(cur or 1) × 1000` to `total` and resets `cur`; any other value is added to `cur`.
3. Result is `total + cur`, or fall through to the **no-currency fallback** if no currency token is present.

**No-currency fallback** (added in Phase 1, task 1.4) — used only when no currency word appears:
1. Split the token list at the first "aur"/"and"; only the part before it is searched (the rest is items).
2. Find runs of number tokens (digits or number words).
3. Reject any run immediately followed by a unit or item word (kilo, kg, gram, g, litre, ltr, packet, pkt, piece, pcs, dozen, darjan, bottle, bag, box, plus common spellings).
4. If several runs remain, use the **last** one; if none, the amount is `None`.

Worked examples:
| Utterance (Roman) | Result |
|---|---|
| do sau rupaye | 200 |
| paanch sau pachas rupaye | 550 |
| dhai sau rupaye | 250 |
| ek hazaar paanch sau rupaye | 1500 |
| 350 rupaye | 350 |
| Ramesh ne 350 udhaar liye (no currency word) | 350 |
| Ramesh ne ek kilo chawal udhaar liye | amount None (unit run rejected) |

**Name:** first token not in stop words {ne, ka, ki, ko, aur, ek, do, aaj, kitna, kiska, pichla, cancel}, not a number word or digit, not a credit or payment keyword. Title-cased.

**Items:** regex `(?:aur|and)\s+(.+)$` on the lowercase text.

### Known parser weaknesses
- **Script:** keyword and number lists are Roman script. Chrome typically returns hi-IN speech in Devanagari and kn-IN in Kannada script, so those transcripts are not recognised. Highest-priority fix.
- Without a currency word, only the last number run not followed by a unit word is read as an amount; quantities like "do kilo" are rejected, but "Ramesh ne sau liye" folds the lone "sau" to 100.
- Compound number words in Kannada and Tamil are mostly missing.
- A leading filler word ("mujhe", "arre") would be taken as the name.
- No fuzzy matching of names (Ramesh vs Ramesh bhai).

## 7. Fallback ladder
| Layer | Selected when | Implementation |
|---|---|---|
| STT | No `SARVAM_API_KEY` | Browser `SpeechRecognition` |
| STT | Key present | **Planned**: `/api/transcribe` proxy to Sarvam; today only the status line changes |
| Parse | No `LLM_API_KEY` | Rules parser |
| Parse | Key present | **Planned**: LLM call with a JSON schema, validate, fall back to rules on any error |
| TTS | No key | Browser `speechSynthesis` |
| TTS | Key present | **Planned** |

## 8. Planned LLM parser design
- Prompt: system message with the JSON schema `{intent, name, kind, amount, items}`, examples in Hindi, Kannada, Tamil, and Hinglish.
- Output validated with Pydantic; reject if amount is not positive or kind not in the enum.
- Timeout 3 s; on timeout, error, or invalid JSON use the rules parser.
- Log only the intent and latency, not customer text.
- Cache by normalised transcript.

## 9. Planned voice correction and ambiguity
- Intents `correct` ("Ramesh ka 300 tha") and `undo` ("pichla cancel karo").
- Customers table with `id`, `name`, `area`, `phone`; lookup returns candidates; if more than one, ask "Kaun sa Ramesh, Gandhi Nagar wala ya Market wala?".

## 10. Planned offline mode
Service worker caches the shell. Confirmed entries are written to IndexedDB with a client id and synced when online; the server ignores duplicate client ids. Recognition itself needs internet in Chrome, so truly offline use requires an on-device model (future).

## 11. Security and privacy
| Concern | Current | Planned |
|---|---|---|
| Authentication | None | Phone OTP or PIN per shop |
| Data separation | Single shop | `shop_id` on every row |
| Transport | HTTP on localhost | HTTPS in any deployment |
| Secrets | Environment variables only | Same |
| Output escaping | Names and items are inserted with `innerHTML` | Escape or use `textContent` |
| Audio | Not stored by the app | Same |
| Third parties | Browser speech service | Sarvam, LLM provider (disclose) |

## 12. Observability
Currently none beyond uvicorn logs. Planned: request latency, parse intent counts, confirm accept/cancel ratio (the key quality metric), error rates.

## 13. Testing strategy
- Unit tests for `parse()` with a table of utterances and expected output (Roman and native script).
- API tests with FastAPI's test client against a temporary SQLite file.
- Manual voice tests on a real Android phone in a noisy room.
- A 50-line spoken test set per language, scored for transcript and parse accuracy.

## 14. Deployment options for the live link
Build the same image and run on Render, Railway or Fly.io with a persistent volume and HTTPS. The page must match the repo.

## 15. Design decisions and trade-offs
| Decision | Alternative | Reason |
|---|---|---|
| One container | Separate frontend and API | Simpler to run and demo |
| SQLite | Postgres | No extra service |
| Vanilla JS | React | No build, fewer failure points |
| Rules first | LLM first | Must work with no keys |
| Server-side parse | Client-side | One place to swap in an LLM |
| `wa.me` | WhatsApp Business API | No approval needed |
