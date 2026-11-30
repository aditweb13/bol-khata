# Project Memory

Version 0.9. Read this first if you are a new contributor or an AI assistant resuming work. Keep it current: update the state, decisions and changelog whenever they change.

## 1. One-paragraph summary
Bol Khata is a voice-first udhaar ledger for Indian kirana shops, built for a Round 2 hackathon (theme: Livelihoods and small business). A shopkeeper speaks an entry, the app parses it, reads it back, and saves it after a spoken or tapped confirmation. It also answers spoken balance and daily-total questions and opens WhatsApp reminders. Stack: FastAPI, SQLite, vanilla JS, Docker Compose, browser speech APIs.

## 2. Hackathon rules (from the brief)
- Voice must be the primary input. A working prototype, not a full product.
- Any stack; it must run with `docker compose up`.
- No keys required. The app must start and show its main screen without `.env`. `.env.example` lists every variable. Features needing a key may show "key not set".
- Submit: public GitHub repo (starts without secrets), YouTube demo (public or unlisted, max 3 minutes; Vimeo and Drive rejected), PDF deck (max 30 pages, 10 MB, only text is read), optional live link (public, same as repo, stays up during evaluation, self-hosted).
- Deck covers: problem and solution, addressable market, third-party dependencies with cost or availability risk, go-to-market.
- After Submit, links are checked within about a minute; failures return it to draft. Once verified it cannot change. Unsubmitted drafts auto-submit at the deadline.
- Repo stays public until Round 3 ends if shortlisted, otherwise until Round 2 results.
- The brief listed Wed 25 Nov. Confirm the real deadline on the portal.

## 3. Glossary
| Term | Meaning |
|---|---|
| Udhaar / udhar | Credit given to a customer |
| Baaki | Outstanding balance |
| Jama | Deposit or payment received |
| Kirana | Small neighbourhood grocery shop |
| Khata / bahi-khata | Ledger book |
| Haan / sahi | Yes / correct |
| Nahi / galat | No / wrong |
| Rupaye | Rupees |
| Sau, hazaar | Hundred, thousand |
| Dhai, dedh | 2.5, 1.5 |
| Hinglish | Hindi and English mixed |
| STT / TTS | Speech to text / text to speech |
| Sarvam | Indian-language speech and LLM provider (planned) |

## 4. Architecture in brief
Browser (mic, Web Speech, speechSynthesis; service worker + IndexedDB offline queue) → `POST /api/parse` (rules parser, LLM first when `LLM_API_KEY` set, 3 s fallback) → read-back and confirm → `POST /api/entries` → SQLite. Tables: `entries(id, name, name_key, kind, amount, items, ts)`, `customers(name_key PK, name, area, phone, preferred_lang, last_reminder_at)`, `promises`, `settings`, `entry_events`, `metrics_daily`. Balance = credit minus payments per `name_key`; collections use FIFO ageing (payments clear the oldest credits). Details: `ARCHITECTURE.md`, `COLLECTIONS.md`.

## 5. Decisions log
| # | Decision | Reason | Revisit when |
|---|---|---|---|
| D1 | Single FastAPI container serving static HTML | Fewest parts for `docker compose up` | Multi-shop or scale |
| D2 | SQLite | No extra container | Concurrent users |
| D3 | Browser Web Speech and speechSynthesis fallback | Works with zero keys | Sarvam is integrated |
| D4 | Rules parser first, LLM later | Must run without keys | LLM parser ships |
| D5 | Mandatory read-back and confirm | Recognition errors are the main risk | Never; keep |
| D6 | `wa.me` reminders | No WhatsApp Business approval | Bulk reminders needed |
| D7 | Vanilla JS, no build step | Speed, reliability | UI grows |
| D8 | No auth in prototype | Scope | Any public deployment with real data |
| D9 | Server-side parsing | One place to swap in an LLM | |
| D10 | "Today" is the IST calendar day (midnight to midnight) | Matches how a shopkeeper thinks of "aaj"; timezone via Asia/Kolkata | Multi-timezone deployment |

## 6. Current state (v0.9 code)
**Works:** one-tap mic, language picker, rules parser + optional LLM parser (`LLM_API_KEY`, `LLM_BASE_URL`/`LLM_MODEL` overrides, 3 s fallback), Sarvam STT/TTS proxy (`SARVAM_API_KEY`), spoken read-back, voice or button confirm, save, balances, calendar-day "aaj" (IST), top-debtors, voice undo + correction, customers table (area/phone/preferred_lang), WhatsApp reminders with UPI pay links, collections: FIFO ageing buckets (0-7 / 8-30 / 31+), Wasooli summary, signed pay links (HMAC, `PUBLIC_BASE_URL` + `PAY_LINK_SECRET`), promise create/reschedule/cancel/query, settings (env-locked 409), service worker + IndexedDB offline queue, event reporting, 200-case pytest suite incl. 50-thread concurrency and collections.
**Tested:** parser table, API and persistence tests via pytest; collections endpoints verified. Not tested: `docker compose up` on a judge's clean machine, a real phone / TalkBack (see PHONE_TEST.md), Kannada and Tamil native-script input in the rules path (LLM covers it when keyed).
**Not built (honest list):** authentication and per-shop data separation, WhatsApp Business API, Postgres, native-script keyword lists in the rules parser, paid tier.

## 7. Known issues, ranked
1. **Native-script transcripts fail in the rules parser.** Chrome returns hi-IN as Devanagari and kn-IN as Kannada script; keyword and number lists are Roman only. The LLM parser (`LLM_API_KEY`) handles them; otherwise use English (India) recognition or add native lists.
2. Amount without a currency word is only read when it is the last number run not followed by a unit word; quantities like "do kilo" are rejected, but "Ramesh ne sau liye" folds the lone "sau" to 100.
3. Yes/no detection lacks Devanagari "हाँ" and "नहीं" in the rules path.
4. Same-name customers merge (mitigated by `name_key` postposition stripping, not eliminated).
5. Prompts are Hinglish for all languages.
6. Chrome speech recognition needs internet and sends audio to Google.
7. Reminder templates for Kannada/Tamil are marked "needs native-speaker review".

## 8. Conventions
- Never commit real keys; configuration only via environment variables.
- The app must always start with no keys; show "key not set" rather than failing.
- Do not claim unbuilt features in the deck, video or README.
- `kind` is `credit` or `payment`; `amount` is rupees as a number; names stored Title Case.
- Spoken confirmations use "Likh liya" and "Cancel kiya".
- Keep the frontend one file until it needs splitting.
- Update `TASK.md` and this file with every meaningful change.

## 9. Demo script (3 minutes)
| Time | Content |
|---|---|
| 0:00–0:20 | Problem: paper notebook, shopkeeper, one-line pitch |
| 0:20–1:45 | Live voice: Hindi udhaar entry; Kannada or English entry; deliberately trigger a wrong parse and cancel by voice; balance query |
| 1:45–2:20 | Daily total; WhatsApp reminder |
| 2:20–3:00 | `docker compose up` with no `.env`, status line "key not set", fallback ladder |
Rehearse with the languages that actually parse. Record in Chrome with a quiet room first, then a noisy one if time allows.

## 10. Deck outline (text is what is read)
1. Problem and users (Lakshmi persona, cited numbers).
2. Solution and why voice.
3. Addressable market (total, serviceable, obtainable) with sources.
4. Dependencies and risks: table of Web Speech, speechSynthesis, Sarvam, LLM, WhatsApp with cost model, availability risk, mitigation.
5. Go-to-market: distributors, UPI QR partners, WhatsApp groups; pilot plan.
6. Business model.
7. What is built versus roadmap, honestly.
8. Team and next steps.

## 11. Facts to verify before quoting
- Number of kirana stores and micro-merchants, and the source.
- Khatabook and OkCredit user counts and features.
- Sarvam and LLM pricing and rate limits.
- Web Speech API language support and data handling.
- DPDP Act obligations for the pilot.
- The submission deadline.

## 12. Useful commands
```bash
docker compose up --build        # run
docker compose down -v           # stop and wipe data
curl localhost:8000/api/status   # check providers
curl -X POST localhost:8000/api/parse -H 'Content-Type: application/json' \
     -d '{"text":"Ramesh ne do sau rupaye udhaar liye","lang":"hi-IN"}'
curl localhost:8000/api/ledger
```

## 13. Changelog
- **v0.1** Scaffold, rules parser, voice confirm flow, ledger, WhatsApp reminder, first docs.
- **v0.2** Docs rewritten in depth; limitations (native-script transcripts, "rupaye" requirement, innerHTML) documented.
- **v0.3** TASK.md reorganised into phases 0 to 9 with risk register and schedule.
- **v0.4** Phase 0 code built: Docker Compose, FastAPI + SQLite, rules parser, single-file frontend, pytest suite; Phase 0 checkboxes marked done in TASK.md.
- **v0.5** Phase 1 (Stabilise): fixed `.gitignore`, implemented no-currency amount fallback with unit rejection, 94-case parametrised parser tests + API tests + 50-thread concurrency test, Pydantic 422 validation, float printing, WAL+busy-timeout, XSS safety confirmed, PHONE_TEST.md added, docs updated.
- **v0.6** Phase 2 (Multilingual): lexicon module for hi/kn/ta/en, transliteration of native-script names, Unicode + native-digit normalisation, native yes/no words, filler handling; `make_corpus.py` + 4-language test corpus; parser table grows to 178+ cases.
- **v0.7** Phases 3–4 (Intelligence + Trust): LLM parser behind `LLM_API_KEY` (OpenAI-compatible, `LLM_BASE_URL`/`LLM_MODEL` overrides, 3 s fallback, result cache); Sarvam STT/TTS proxy behind `SARVAM_API_KEY` with browser fallback; voice undo (`/api/entries/undo`), voice correction (`/api/entries/correct`), calendar-day "aaj" in IST, top-debtors; customers table with area/phone/preferred_lang.
- **v0.8** Phase 6A–B (Resilience): service worker + IndexedDB offline queue with client-id dedup, sync on reconnect, offline banner; request-id middleware, structured logging, rate limiting, body-size limit, global error handler; ops/metrics (`/ops`, `/api/metrics/summary`, `metrics_daily`) gated by `OPS_ENABLED`.
- **v0.9** Phase 6C (Collections): FIFO ageing with advance handling and 0-7/8-30/31+ buckets, `/api/collect/summary` + `/api/collect/customers` (promise badges), per-customer `/ageing`; settings GET/PUT with env-locked 409; reminder-link (UPI pay links, WhatsApp, `warn_recent`, `last_reminder_at`) and reminder event; promises CRUD (one open promise, kept/kept_late/missed/cancelled statuses, supersede-upcoming-only) + `/api/promises/query` and voice `/api/promises/parse`; signed `/pay` page (HMAC + expiry via `PUBLIC_BASE_URL` + `PAY_LINK_SECRET`); frontend Wasooli, reminder/promise/statement sheets, spoken summary, settings; 200 pytest cases incl. collections; `.env.example` complete (13 vars); docs restructured under `docs/`.
