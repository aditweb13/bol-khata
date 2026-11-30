# Bol Khata (बोल खाता)

**A voice-first udhaar (credit) ledger for kirana shops and street vendors in India.**
Say an entry, hear it read back, confirm by voice, done. No typing, no forms, no menus.

Round 2 voice-first prototype. Theme: *Livelihoods and small business*.

---

## Table of contents
1. [The problem](#1-the-problem)
2. [The solution](#2-the-solution)
3. [Why voice](#3-why-voice)
4. [The core flow](#4-the-core-flow)
5. [Quick start](#5-quick-start)
6. [Using the app](#6-using-the-app)
7. [Project structure](#7-project-structure)
8. [Tech stack](#8-tech-stack)
9. [API reference](#9-api-reference)
10. [Configuration](#10-configuration)
11. [How parsing works](#11-how-parsing-works)
12. [Fallback ladder and dependencies](#12-fallback-ladder-and-dependencies)
13. [Privacy and security](#13-privacy-and-security)
14. [Current status](#14-current-status)
15. [Known limitations](#15-known-limitations)
16. [Troubleshooting](#16-troubleshooting)
17. [Roadmap](#17-roadmap)
18. [Documentation map](#18-documentation-map)

---

## 1. The problem
India has well over a crore small shops and street vendors (verify the exact figure and source before quoting it). Many sell on credit (*udhaar*) to regular customers and track it in a paper notebook or from memory. That causes:

- **Lost money:** forgotten or disputed amounts, customers who drift away without paying.
- **No visibility:** the shopkeeper cannot quickly say who owes what, or what today's credit and collections were.
- **Awkward recovery:** asking a neighbour for money face to face is socially hard.

Digital ledger apps exist, but they assume the user can type names, fill amount fields and navigate menus. For a shopkeeper with limited literacy, a regional language, busy hands and a queue of customers, that is more friction than the notebook.

## 2. The solution
Bol Khata turns the sentence shopkeepers already say aloud ("Ramesh ka do sau likh do") into a structured, confirmed ledger entry. The shopkeeper only ever taps one big button and speaks. The app answers by voice.

## 3. Why voice
- **Literacy and language:** speaking is the one skill every shopkeeper has, in their own language, including code-mixed speech.
- **Hands and time:** an entry should take seconds while a customer waits.
- **Natural fit:** it captures an existing spoken habit instead of inventing a new one.
- **Trust:** reading the entry back aloud lets a person who cannot read the screen still catch errors.

## 4. The core flow
```
Tap mic → speak → speech-to-text → parse → spoken read-back
        → say "haan" / "nahi" (or tap) → save → balances update
```
Example: *"Ramesh ne do sau rupaye udhaar liye aur ek kilo chawal"* becomes Ramesh, ₹200, credit, items "ek kilo chawal". The app says *"Ramesh, 200 rupaye udhaar, ek kilo chawal. Sahi hai?"*

Voice queries: *"Ramesh ka kitna baaki hai?"* and *"Aaj ka total kitna hua?"* are answered aloud.

Reminders: each customer with a balance has a **Remind** button that opens WhatsApp with a prefilled polite message.

## 5. Quick start
Requirements: Docker with Compose, and Chrome (desktop or Android).

```bash
git clone <your-repo-url> bol-khata
cd bol-khata
cp .env.example .env        # optional, the app runs without it
docker compose up --build
```
Open **http://localhost:8000** in Chrome. The microphone only works on `localhost` or HTTPS.

The app starts and shows its main screen with no `.env` and no keys. The status line at the bottom shows which providers are active, with "key not set" for anything missing.

To reset the data: `docker compose down -v` (removes the volume).

## 6. Using the app
1. Choose a language in the top-right picker (हिन्दी, ಕನ್ನಡ, தமிழ், English). This sets the speech recognition and speech output language.
2. Tap the large mic button. It turns red while listening.
3. Speak one entry or one question.
4. For an entry, check the card, then say "haan" or tap **Haan** to save, or say "nahi" or tap **Nahi** to cancel.
5. Balances appear under **Baaki**. Tap **Remind** to open WhatsApp with the message.

### Phrases that work today (Roman-script transcripts)
| You say | Result |
|---|---|
| Ramesh ne do sau rupaye udhaar liye | Credit ₹200 for Ramesh |
| Ramesh ne 350 rupaye udhaar liye aur ek kilo chawal | Credit ₹350, items noted |
| Ramesh ne paanch sau pachas rupaye diye | Payment ₹550 |
| Ramesh ka kitna baaki hai | Spoken balance |
| Aaj ka total kitna hua | Credit given and payment received today (IST calendar day) |

An amount is read from a currency word ("rupaye", "rs", ₹) or, failing that, from a run of number words that is not immediately followed by a unit word (kilo, gram, packet…). See [Known limitations](#15-known-limitations).

## 7. Project structure
```
bol-khata/
├── docker-compose.yml      one service, port 8000, optional .env, data volume
├── .env.example            every variable, placeholder values
├── .gitignore
├── LICENSE                 MIT
├── README.md
├── PHONE_TEST.md           on-device mic checklist
├── app/
│   ├── Dockerfile          python:3.12-slim, uvicorn
│   ├── requirements.txt    fastapi, uvicorn, pytz, httpx
│   ├── main.py             API, rules + LLM parser, SQLite, collections
│   ├── normalize.py        Unicode/digit normalisation, name keys
│   ├── lexicon.py          word lists for hi/kn/ta/en
│   ├── metrics.py          daily metric counters
│   ├── seed_demo.py        demo data seeder
│   ├── static/index.html   the whole frontend, no build step
│   ├── static/sw.js        service worker + offline queue
│   └── tests/              pytest suites (parser, API, collections, corpus)
└── docs/
    ├── PRD.md              product requirements
    ├── ARCHITECTURE.md     system design
    ├── DESIGN.md           UI/UX specification
    ├── MEMORY.md           project context and decisions
    ├── TASK.md             task tracker and submission checklist
    └── COLLECTIONS.md      collections module design (ageing, UPI, promises)
```

## 8. Tech stack
| Layer | Used now | Later |
|---|---|---|
| Frontend | Plain HTML, CSS, JavaScript + service worker and IndexedDB offline queue | PWA install prompt |
| Backend | FastAPI on Python 3.12, uvicorn | |
| Database | SQLite on a Docker volume | Postgres if multi-shop |
| Speech to text | Browser Web Speech API; Sarvam STT proxy when `SARVAM_API_KEY` set | |
| Parsing | Rules parser + optional LLM (JSON schema) when `LLM_API_KEY` set | |
| Text to speech | Browser `speechSynthesis`; Sarvam TTS proxy when keyed | |
| Reminders | `wa.me` click-to-chat + UPI pay link | WhatsApp Business API |
| Packaging | Docker Compose | |

## 9. API reference
Base URL: `http://localhost:8000`

### `GET /api/status`
```json
{"stt": "browser (key not set)", "parser": "rules (key not set)"}
```

### `POST /api/parse`
Request: `{"text": "Ramesh ne do sau rupaye udhaar liye", "lang": "hi-IN"}`
Responses by intent:
```json
{"intent":"entry","name":"Ramesh","kind":"credit","amount":200,"items":null}
{"intent":"balance","name":"Ramesh","balance":850}
{"intent":"today","credit":1200,"paid":400}
```
`amount` and `name` can be `null` when not understood. `kind` is `credit` or `payment`.

### `POST /api/entries`
Request: `{"name":"Ramesh","kind":"credit","amount":200,"items":"ek kilo chawal"}`
Response: `{"ok":true,"balance":850}`. The name is stored in Title Case.

### `DELETE /api/entries/last`
Deletes the most recent entry. Response `{"ok":true}`. (No UI button yet.)

### `GET /api/ledger`
Customers with a non-zero balance, largest first: `[{"name":"Ramesh","balance":850.0}]`

## 10. Configuration
Copy `.env.example` to `.env`. All variables are optional; the app runs with no `.env`.

| Variable | Purpose | Default |
|---|---|---|
| `SARVAM_API_KEY` | Enables the Sarvam STT/TTS proxy (`/api/transcribe`, `/api/tts`) | unset → browser speech |
| `LLM_API_KEY` | Enables the LLM parser at `/api/parse` (strict JSON) | unset → rules parser |
| `LLM_BASE_URL`, `LLM_MODEL` | Point the LLM at any OpenAI-compatible endpoint | OpenAI, gpt-3.5-turbo |
| `DB_PATH` | SQLite file path | `/data/khata.db` |
| `OPS_ENABLED` | Serve `/ops` and `/api/metrics/summary` (no auth) | `0` |
| `RATE_LIMIT_PER_MIN` | Per-IP request limit; `0` disables | `60` |
| `TRUST_PROXY` | Read the client IP from `X-Forwarded-For` | `0` |
| `COLLECT_METRICS` | Write the daily metric counters | `1` |
| `PUBLIC_BASE_URL`, `PAY_LINK_SECRET` | Serve signed `/pay` links; `PAY_LINK_TTL_S` is the lifetime in seconds | blank → no pay links |
| `SHOP_NAME`, `SHOP_UPI_ID`, `SHOP_REMINDER_LANG` | Shop identity; when set the matching settings row is read-only (409 on edit) | unset → editable |

Never commit real keys.

## 11. How parsing works
The parser lowercases the transcript, splits it into tokens, then decides:

1. **Intent.** Query words (kitna, kitne, total, baaki) with "ka", "aaj" or "total" mean a query, unless "diye" or "liye" appears. "aaj" or "total" gives a daily total; otherwise a customer balance. Collection intents map to `collect_summary`, `remind` and `promise_query`.
2. **Kind.** Words like udhaar, udhar, credit, baaki mean credit. Words like diye, diya, jama, paid, received, mila, mile mean payment. Default is credit.
3. **Amount.** Starting at the word "rupaye", it walks backwards over digits and number words. "sau" multiplies the running value by 100, "hazaar" adds thousands. Supports Hindi words (ek…nabbe, dhai, dedh, sau, hazaar) and a few Kannada and Tamil words.
4. **Name.** The first token that is not a stop word, number or keyword, shown in Title Case.
5. **Items.** Everything after "aur" or "and".

With `LLM_API_KEY` set, the transcript is first sent to the LLM (3 s timeout); on any error or a missing key it falls back to the rules parser above. The full design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 12. Fallback ladder and dependencies
| Layer | Primary | Fallback | Risk |
|---|---|---|---|
| STT | Sarvam (keyed) | Browser Web Speech | Chrome sends audio to Google and needs internet; accuracy varies by accent |
| Parse | LLM (keyed) | Rules parser | LLM cost, latency, outage |
| TTS | Sarvam (keyed) | Browser speechSynthesis | Voice quality and availability differ by device |

Check current provider pricing and limits before putting numbers in the pitch deck.

## 13. Privacy and security
- Stored fields: name, amount, type, items, timestamp; customers add area, phone, preferred_lang. No auth in the prototype.
- Data stays in the container's volume; nothing is sent to a third party except the browser's own speech service and, when keyed, the LLM/Sarvam proxies.
- The prototype has **no authentication**. Run it locally or as a demo only.
- Entry text from speech is rendered with `textContent` (never `innerHTML`), so hostile names or items display as literal text.
- `/ops` and `/api/metrics/summary` are unauthenticated — keep `OPS_ENABLED=0` on anything public.

## 14. Current status
**Working:** one-tap mic capture (browser speech), Sarvam STT/TTS proxies, rules parser + optional LLM parser with fallback, read-back and voice/button confirm, voice undo and correction, calendar-day "aaj" (IST), top debtors, SQLite ledger, balance and daily-total queries, WhatsApp reminder links with UPI pay links, collections (FIFO ageing, Wasooli summary, promises), service worker + IndexedDB offline queue, settings, status line, Docker Compose setup.
**Verified:** 200 pytest cases across parser, API, collections and corpus (incl. 50-thread concurrency). **Not yet verified:** Docker build on a judge's clean machine, use on a real phone (see [PHONE_TEST.md](PHONE_TEST.md)).
**Not built (honest list):** authentication and per-shop data separation, WhatsApp Business API, Postgres, native-script keyword parsing (the LLM path covers it when keyed), TalkBack device pass, paid tier.

## 15. Known limitations
1. **Native-script transcripts are not parsed by the rules parser.** Chrome usually returns Hindi in Devanagari and Kannada in Kannada script. Without `LLM_API_KEY`, those transcripts fall back imperfectly. Set the key or use English (India) recognition.
2. The amount needs a currency word ("rupaye" or similar) **or** to be a plain run of number words not immediately followed by a unit word (kilo, gram, packet, …). "Ramesh ne 350 udhaar liye" works; "Ramesh ne ek kilo chawal udhaar liye" correctly does not read 1 as an amount.
3. Voice confirm recognises "haan/sahi/yes" and "nahi/no/galat", plus Kannada and Tamil yes/no words, but not Devanagari "हाँ" or "नहीं" in the rules path.
4. Names are positional guesses; two customers with the same name are merged.
5. Spoken prompts are Hinglish in every language.
6. Web Speech recognition is Chrome-centric and needs internet.
7. Reminder text templates are marked "needs native-speaker review" for Kannada and Tamil.

## 15a. Phone testing
The microphone only works on localhost or HTTPS, not on a plain LAN IP. See [PHONE_TEST.md](PHONE_TEST.md) for the two options (USB `adb reverse` or an HTTPS tunnel like cloudflared/ngrok) and the on-device checklist.

## 16. Troubleshooting
| Symptom | Fix |
|---|---|
| "Speech recognition not supported" | Use Chrome |
| Mic does nothing | Allow microphone permission; use localhost or HTTPS |
| "Naam ya rakam samajh nahi aayi" | Say the amount with "rupaye"; use a Roman-script language such as English (India) for now |
| Port 8000 busy | Change the left side of `ports` in `docker-compose.yml` |
| Data seems stale | `docker compose down -v` to reset the volume |

## 17. Roadmap
1. Native-script keyword support in the rules parser (the LLM path already covers it when keyed).
2. Authentication and per-shop data separation before real customer data.
3. WhatsApp Business API for confirmed delivery receipts and bulk reminders.
4. Postgres, paid tier, TalkBack accessibility pass on a real device.

## 18. Documentation map
| File | Read it for |
|---|---|
| [docs/PRD.md](docs/PRD.md) | Who it is for, requirements, metrics, business case |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How it is built and why |
| [docs/DESIGN.md](docs/DESIGN.md) | UI and UX specification |
| [docs/MEMORY.md](docs/MEMORY.md) | Context, decisions, glossary, state |
| [docs/TASK.md](docs/TASK.md) | What is done, what is next, submission checklist |
| [docs/COLLECTIONS.md](docs/COLLECTIONS.md) | Collections module: FIFO ageing, UPI pay links, promises |

## Licence
MIT — see [LICENSE](LICENSE).
