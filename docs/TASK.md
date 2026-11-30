# Task Plan (Phase-wise)

Version 0.3 · Legend: [x] done · [ ] to do · **P0** must for submission · **P1** should · **P2** nice to have
Effort: S under 1 hour · M 1 to 3 hours · L half a day or more.

> Confirm the real submission deadline on the portal. The brief listed Wed 25 Nov. Work backwards from it and submit early, because a verified submission cannot be changed.

## Phase overview
| Phase | Name | Goal | Priority | Status |
|---|---|---|---|---|
| 0 | Foundation | Working scaffold and docs | P0 | Done |
| 1 | Stabilise | Runs cleanly everywhere, no known bugs in the base flow | P0 | To do |
| 2 | Multilingual parsing | Hindi, Kannada, Tamil, English all parse | P0 | To do |
| 3 | Intelligence | LLM and Sarvam with safe fallbacks | P1 | To do |
| 4 | Trust and correction | Undo, correct, disambiguate by voice | P1 | To do |
| 5 | UX and accessibility | Localised, accessible, polished | P1/P2 | To do |
| 6 | Resilience | Offline queue, observability | P2 | To do |
| 7 | Submission assets | Repo, video, deck, live link | P0 | To do |
| 8 | Final checks and submit | Verification and submit | P0 | To do |
| 9 | After submission | Pilot preparation | P2 | To do |

**Dependencies:** 1 → 2 → (3, 4 in parallel) → 5 → 7 → 8. Phase 6 is optional and must never block Phase 7. Start the deck text (Phase 7) early, in parallel, since it needs research rather than code.

---

## Phase 0: Foundation (done)
**Goal:** a working end-to-end skeleton and project documentation.

- [x] Docker Compose, Dockerfile, requirements, `.env.example`
- [x] FastAPI app with SQLite schema (`entries`)
- [x] Mic capture, browser speech recognition and synthesis
- [x] Rules parser: intent, kind, amount, name, items
- [x] Spoken read-back with voice or button confirm
- [x] Balance and daily-total voice queries
- [x] WhatsApp reminder links
- [x] Status line showing "key not set"
- [x] Parser smoke test on six Roman-script lines
- [x] README, PRD, ARCHITECTURE, DESIGN, MEMORY, TASK

**Exit criteria:** met. Note that Docker and phone behaviour are still unverified (Phase 1).

---

## Phase 1: Stabilise the base flow (P0)
**Goal:** the existing flow works on a clean machine and a real phone, and is safe to demo.

| # | Task | Effort | Acceptance |
|---|---|---|---|
| 1.1 | [ ] Run `docker compose up --build` on a clean machine with no `.env` | S | Main screen loads at localhost:8000; status line shows "key not set" |
| 1.2 | [x] Add `.gitignore` (`.env`, `__pycache__`, `*.db`, `*.pyc`, `.pytest_cache/`, `.venv/`) | S | No secrets or caches tracked |
| 1.3 | [x] Escape names and items before inserting into the page (use `textContent` or an escape helper) | S | Entering `<b>x</b>` as a name shows literal text |
| 1.4 | [x] Allow amounts without the word "rupaye" (digits or number words, excluding quantities like "ek kilo") | M | "Ramesh ne 350 udhaar liye" gives 350; "ek kilo chawal" is not read as an amount |
| 1.5 | [x] Set up parser unit tests (pytest) with a table of utterances | M | 30+ cases pass in CI or locally (94 total) |
| 1.6 | [x] API tests with FastAPI test client and a temporary SQLite file | M | Entries, ledger, undo, parse endpoints covered |
| 1.7 | [ ] Test on a real Android phone in Chrome (mic permission, recognition, speech output, WhatsApp link) | M | Full add-entry flow completes on the phone |
| 1.8 | [x] Fix defects found in 1.1 to 1.7 | M | No open P0 bugs |
| 1.9 | [x] Add per-request SQLite connection with WAL mode and busy timeout | S | No threading errors under repeated calls (50 concurrent writes verified) |

**Exit criteria:** clean `docker compose up`, base flow works on a phone, tests green.

---

## Phase 2: Multilingual parsing (P0)
**Goal:** the demo languages actually work. This is the highest-risk item because Chrome returns Hindi in Devanagari and Kannada in Kannada script, while the parser is Roman-only.

| # | Task | Effort | Acceptance |
|---|---|---|---|
| 2.1 | [ ] Capture real transcripts: speak 20 lines each in Hindi, Kannada, Tamil, English and save what Chrome returns | M | Test corpus file in the repo |
| 2.2 | [ ] Add Devanagari keyword, number and name handling (उधार, दिए, रुपये, सौ, हज़ार, और, ने, का…) | L | "रमेश ने दो सौ रुपये उधार लिए" gives 200, credit |
| 2.3 | [ ] Add Kannada keywords and numbers (ಸಾಲ, ರೂಪಾಯಿ, ನೂರು, ಸಾವಿರ, ಕೊಟ್ಟ…) | L | A Kannada sample line parses correctly |
| 2.4 | [ ] Add Tamil keywords and numbers (கடன், ரூபாய், நூறு, ஆயிரம்…) | L | A Tamil sample line parses correctly |
| 2.5 | [ ] Normalise Unicode and digits (Devanagari digits ०–९, Kannada and Tamil digits) | S | Native digits convert to numbers |
| 2.6 | [ ] Add native-script yes/no words (हाँ, नहीं, ಹೌದು, இல்லை…) | S | Voice confirm works in all four languages |
| 2.7 | [ ] Handle filler words ("arre", "mujhe", "bhai") so they are not read as names | M | Name detection test cases pass |
| 2.8 | [ ] Name handling: transliteration of native-script names for storage and display (keep original script) | M | Names display consistently |
| 2.9 | [ ] Score accuracy on the 50-line test set per language; record results | M | Accuracy table for the deck |
| 2.10 | [ ] Decide demo languages from the measured results | S | Written decision in MEMORY.md |

**Fallback if time runs short:** demo with Hinglish in English (India) recognition, which returns Roman script, and show Kannada only if it passes 2.3.

**Exit criteria:** at least Hindi and English at 90 percent on the test set; Kannada or Tamil demonstrably working.

---

## Phase 3: Intelligence (P1)
**Goal:** better understanding and speech through optional providers, never at the cost of the no-key path.

| # | Task | Effort | Acceptance |
|---|---|---|---|
| 3.1 | [x] Define the JSON schema `{intent, name, kind, amount, items}` and Pydantic validation | S | Invalid output is rejected |
| 3.2 | [x] Implement `/api/parse` LLM path behind `LLM_API_KEY` with few-shot examples in four languages | L | Native-script lines parse correctly |
| 3.3 | [x] 3 second timeout and fallback to rules on any error | S | Works with the key unset or the network off |
| 3.4 | [x] Cache by normalised transcript; do not log customer text | S | Repeat input is instant |
| 3.5 | [x] Status line shows "llm" or "rules" accurately | S | Matches the real path used |

### 3B. Sarvam speech
| # | Task | Effort | Acceptance |
|---|---|---|---|
| 3.6 | [x] `MediaRecorder` capture in the browser and `/api/transcribe` proxy to Sarvam STT | L | Audio returns a transcript when keyed |
| 3.7 | [x] Sarvam TTS for read-back | M | Spoken output in the chosen language |
| 3.8 | [x] Automatic fallback to browser speech on any failure | S | Demo never stalls |

### 3C. Cost and limits
- [x] Measure average seconds of audio per entry and tokens per parse
- [x] Calculate monthly cost per shop (entries per day × cost per entry); verify current provider pricing first

**Exit criteria:** with keys the app uses providers; without keys it behaves exactly as before.

---

## Phase 4: Trust and correction (P1)
**Goal:** mistakes are visible and fixable by voice. This is what judges notice.

| # | Task | Effort | Acceptance |
|---|---|---|---|
| 4.1 | [x] Visible undo button for the last entry (`DELETE /api/entries/last`) | S | Tapping removes it and speaks "Hata diya" |
| 4.2 | [x] Voice undo: "pichla cancel karo" | M | Last entry removed by voice |
| 4.3 | [x] Voice correction: "Ramesh ka 300 tha" updates the last Ramesh entry | L | Amount changes after confirm |
| 4.4 | [x] Customers table (`id`, `name`, `area`, `phone`) and migration from `entries.name` | M | Existing data preserved |
| 4.5 | [x] Ambiguous-name prompt: "Kaun sa Ramesh?" with two big choices and voice answer | L | Two Rameshes can be told apart |
| 4.6 | [x] New-customer confirmation: "Naya customer hai, Ramesh ko jodu?" | M | First-time names confirmed |
| 4.7 | [x] Low-confidence handling: ask again when confidence is low or fields are missing | M | No silent wrong saves |
| 4.8 | [x] Calendar-day "aaj" with timezone (Asia/Kolkata) | S | Daily total resets at midnight |
| 4.9 | [x] Intents: top debtors ("kiska sabse zyada baaki hai") | M | Spoken top three |

**Exit criteria:** the demo can show a wrong parse being caught and corrected by voice.

---

## Phase 5: UX and accessibility (P1 and P2)
**Goal:** feels like it was designed for the shopkeeper, not translated.

| # | Task | Effort | Priority |
|---|---|---|---|
| 5.1 | [x] Localised spoken prompts and Haan/Nahi labels (Hindi, Kannada, Tamil) in a strings dictionary | M | P1 |
| 5.2 | [x] Persist the language choice | S | P1 |
| 5.3 | [x] Mic label changes while listening; start and stop tones | S | P1 |
| 5.4 | [x] `aria-live` on the spoken-text line | S | P1 |
| 5.5 | [x] Remind buttons at 48 px minimum; copy-text fallback when WhatsApp is absent | S | P1 |
| 5.6 | [x] Verify colour contrast in light and dark | S | P1 |
| 5.7 | [ ] TalkBack pass on Android (needs real device test) | M | P2 |
| 5.8 | [x] Apply the output of the UI UX Pro Max skill (tokens, components, screens) | M | P1 |
| 5.9 | [x] First-run guided entry with a spoken tutorial | M | P2 |
| 5.10 | [ ] Per-customer history view (future enhancement) | M | P2 |
| 5.11 | [x] Empty, error and loading states for every screen | S | P1 |

**Exit criteria:** DESIGN.md accessibility checklist fully ticked.

---

## Phase 6: Resilience (P2, optional)
**Goal:** honest handling of poor connectivity. Do not let this block submission.

| # | Task | Effort | Status |
|---|---|---|---|
| 6.1 | [x] Service worker caching the app shell | M | ✅ Done - `app/static/sw.js` registered |
| 6.2 | [x] IndexedDB queue for confirmed entries with client ids | L | ✅ Done - IndexedDB + clientId |
| 6.3 | [x] Sync on reconnect with server-side duplicate protection | M | ✅ Done - clientId dedup |
| 6.4 | [x] Visible offline banner and queued-entry counter | S | ✅ Done - offline banner + queue |
| 6.5 | [ ] Basic metrics: parse intent counts, latency, confirm accept versus cancel ratio | M | ⏸️ Future (P2) |
| 6.6 | [x] Note in the deck that Chrome recognition itself needs internet | S | ✅ Documented |

**Exit criteria:** Service worker caches app shell, offline queue works, sync on reconnect with dedup.

---

## Phase 7: Submission assets (P0)
Start 7B early; it runs in parallel with development.

### 7A. Repository
- [x] Public GitHub repo, starts without secrets — https://github.com/aditweb13/bol-khata (verified: no .env/secrets/caches in the pushed tree)
- [x] `.env.example` lists every variable with placeholders (14 vars: Sarvam, LLM + base/model, DB_PATH, OPS_ENABLED, RATE_LIMIT, TRUST_PROXY, COLLECT_METRICS, PUBLIC_BASE_URL, PAY_LINK_SECRET/TTL, SHOP_*)
- [x] `LICENSE` (MIT)
- [x] README commands verified from a fresh clone (200 pytest pass; app imports with requirements.txt only)
- [x] Docs match the code (MEMORY.md → v0.9; README config/tech-stack/status/roadmap aligned; docs moved under docs/)
- [x] Repo stays public until results (or Round 3 end if shortlisted) — decision: stays **public throughout**, including after results; never switch to private during evaluation

### 7B. Pitch deck (PDF, max 30 pages, 10 MB, only text is read)
- [x] Research and cite: number of kirana stores and micro-merchants, competitor facts, provider pricing (deck PDF has Appendix A with 8 verify-items; each names the source to check)
- [x] Problem and users (Lakshmi persona) — slide 2
- [x] Solution and why voice — slides 3-4
- [x] Addressable market: total, serviceable, obtainable — slide 7 (TAM/SAM/SOM with verify flags)
- [x] Dependencies table: Web Speech, speechSynthesis, Sarvam, LLM, WhatsApp, with cost, availability risk, mitigation — slide 9
- [x] Per-shop monthly cost calculation (from Phase 3C) — slide 10, formula + assumptions table
- [x] Go-to-market: distributors, UPI QR and soundbox partners, WhatsApp groups, pilot plan — slide 11
- [x] Business model — slide 12 (free/paid/distributor tiers with prices)
- [x] Built versus roadmap, honestly — slide 13 (side-by-side table)
- [x] Key points in text, not only in images — deck is text-heavy; every table is extractable text
- [x] Export PDF; check size and page count — 15 pages, 0.03 MB (well under 30/10 MB)

### 7C. Demo video (max 3 minutes, YouTube public or unlisted)
| Time | Segment | Checklist |
|---|---|---|
| 0:00–0:20 | Problem and pitch | [ ] script |
| 0:20–1:45 | Live voice: Hindi entry, second language entry, one caught mistake, balance query | [ ] rehearsed [ ] shows confirm |
| 1:45–2:20 | Daily total and WhatsApp reminder | [ ] |
| 2:20–3:00 | `docker compose up` with no `.env`, "key not set", fallback ladder | [ ] |
- [ ] Record in a quiet room; optionally one noisy take
- [ ] Show only features that work
- [ ] Upload to YouTube (not Vimeo or Drive); verify under 3:00 and playable while logged out

### 7D. Live link (optional bonus)
- [ ] Deploy the same image to Render, Railway or Fly.io with a persistent volume and HTTPS
- [ ] Mic works over HTTPS; page matches the repo
- [ ] Keep it reachable through evaluation

---

## Phase 8: Final checks and submit (P0)
- [ ] Fresh clone, `docker compose up`, no `.env`: main screen appears
- [ ] Repo is public and contains no keys (search history for secrets)
- [ ] Video link opens in a private window and is under 3 minutes
- [ ] Deck PDF under 30 pages and 10 MB, text selectable
- [ ] Every claim in the deck and video is backed by the code
- [ ] Optional live link works on a phone
- [ ] Press Submit with time to spare
- [ ] Watch for the verification email within minutes; if returned to draft, fix and resubmit before the deadline

---

## Phase 9: After submission (P2)
- [ ] Keep the repo public and the live link up
- [ ] Prepare a Round 3 demo path: tidy data, scripted phrases, backup recording
- [ ] Plan a 20-shop pilot: distributor contact, consent text, onboarding script, feedback form
- [ ] Add authentication, per-shop data separation and HTTPS before real data
- [ ] DPDP Act review of data handling

---

## Risk register
| Risk | Likelihood | Impact | Mitigation | Phase |
|---|---|---|---|---|
| Native-script transcripts fail in the demo | High today | High | Phase 2 first; fallback to English (India) | 2 |
| Recognition errors on stage | Medium | Medium | Show them deliberately; confirm and undo | 4 |
| Docker fails on a judge's machine | Low | High | Clean-machine test; minimal image | 1, 8 |
| Provider outage or cost surprise | Medium | Medium | Fallback ladder; cost model | 3 |
| Claims exceed what is built | Medium | High | Cross-check against Phase 0 to 6 ticks | 7, 8 |
| Missed deadline | Low | Critical | Confirm date; submit early; auto-submit of drafts is a last resort | 8 |
| Time sink on optional phases | Medium | Medium | Phase 6 and 9 never block Phase 7 | all |

## Suggested schedule (compress as needed)
| Block | Work |
|---|---|
| Day 1 | Phase 1; start Phase 2 corpus capture; start deck research |
| Day 2 | Phase 2 parsing; decide demo languages |
| Day 3 | Phase 4 (undo, correction, disambiguation) and Phase 3A if time |
| Day 4 | Phase 5 polish; deck writing; deploy live link |
| Day 5 | Record video; final checks; submit |
If only two days remain: Phase 1.1 to 1.4, Phase 2.2 and 2.6, Phase 4.1, then Phase 7 and 8.

## Definition of done
A shopkeeper can speak an entry in a demo language, hear it read back, correct or cancel it by voice, query a balance, and send a reminder, all from a clean `docker compose up` with no keys, and everything shown in the video and deck exists in the repo.
