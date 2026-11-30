# Product Requirements Document: Bol Khata

Version 0.2 · Status: prototype · Owner: team Bol Khata

## 1. Executive summary
Bol Khata is a voice-first ledger that lets a small shopkeeper record and query customer credit (*udhaar*) entirely by speaking in their own language. It replaces the paper notebook and form-heavy apps for users who cannot, or will not, type. The prototype proves one end-to-end flow: speak, parse, read back, confirm, save, query, remind.

## 2. Background and opportunity
Small retail in India runs on trust and credit. Shopkeepers lend small amounts to regular customers and recover them later. The record lives in a notebook or in memory. Existing digital ledgers (for example Khatabook and OkCredit) prove the demand, but they are typing- and tap-driven. The unmet segment is shopkeepers with limited literacy, regional-language preference, older age, or simply no free hands during service. Voice assistants and speech models for Indian languages have improved enough to make this viable (confirm current model quality by testing).

Market sizing (to be filled with cited sources before the deck):
- Total: number of kirana stores and micro-merchants in India.
- Serviceable: regional-language shopkeepers with a smartphone, in 2 to 3 target states.
- Obtainable in 12 months: pilot geography, via distributor partners.

## 3. Goals and non-goals
**Goals**
- G1 Log a credit or payment entry by voice in under 10 seconds.
- G2 Make errors visible and fixable by voice (read-back and confirm).
- G3 Work with `docker compose up` and zero keys.
- G4 Support Hindi/Hinglish well; show Kannada and Tamil.

**Non-goals for the prototype**
GST and invoicing, inventory, UPI payments, credit scoring, multi-shop and staff accounts, login, analytics dashboards, real WhatsApp Business messaging.

## 4. Users and personas
### Primary: Lakshmi, 52, kirana owner, Mysuru
- Speaks Kannada; reads little; basic Android phone with intermittent data.
- Serves 100+ customers a day; about a dozen regulars buy on credit.
- Pain: forgets amounts, disputes, and dislikes asking for money.
- Needs: speak it, hear it back, trust it.

### Secondary: Ramesh, 38, vegetable vendor, Pune
Speaks Marathi and Hindi, works outdoors with wet and dirty hands, noisy surroundings. Needs fast entries and a daily total.

### Tertiary: Distributor field rep
Not a direct user, but a distribution channel who can onboard dozens of shops.

## 5. Jobs to be done
- When a customer takes goods on credit, I want to note it instantly so I do not forget.
- When a customer pays, I want to reduce their balance so records stay right.
- When someone asks "how much do I owe?", I want an instant answer.
- At day end, I want to know how much credit I gave and collected.
- When a payment is late, I want to remind without confrontation.

## 6. User stories and acceptance criteria
| ID | Story | Acceptance criteria |
|---|---|---|
| U1 | Say an entry in my language | Tapping the mic, speaking, and releasing yields a parsed card within ~3 s of the transcript |
| U2 | Hear it read back and confirm | Read-back includes name, amount, type, items; "haan" saves; "nahi" cancels; buttons work as alternative |
| U3 | Ask a customer's balance | "X ka kitna baaki hai" is answered aloud with the correct sum of credit minus payments |
| U4 | Ask today's total | Answer states credit given and payments received for the period |
| U5 | Send a reminder | Remind opens WhatsApp with a prefilled message containing name and amount |
| U6 | Cancel a wrong entry | Cancelling before save writes nothing; undo of the last saved entry is available via API (UI pending) |
| U7 | Understand failures | Unrecognised speech, denied mic, or unsupported browser give a plain next step |

## 7. Functional requirements
### Must (built)
| ID | Requirement |
|---|---|
| F1 | One-tap mic, language picker (hi-IN, kn-IN, ta-IN, en-IN) |
| F2 | Parse name, amount (digits or number words), credit or payment, items |
| F3 | Spoken read-back with voice or button confirm |
| F4 | Persist entries; list balances per customer |
| F5 | Voice queries: customer balance, daily total |
| F6 | WhatsApp reminder link |
| F7 | Status line with active providers and "key not set" |
| F8 | Start with no `.env` |

### Should (next)
| ID | Requirement |
|---|---|
| F9 | Parse native-script transcripts (Devanagari, Kannada, Tamil) |
| F10 | LLM parser with JSON schema and rules fallback |
| F11 | Sarvam STT and TTS |
| F12 | Voice correction ("Ramesh ka 300 tha") and visible undo |
| F13 | Ambiguous-name prompt ("Kaun sa Ramesh?") |
| F14 | Localised spoken prompts |
| F15 | Offline queue, service worker |

### Could
Per-customer history view, Hindi/Kannada number display, export to CSV, daily summary by voice at closing time, customer phone numbers for direct WhatsApp.

## 8. Non-functional requirements
| Area | Requirement |
|---|---|
| Startup | `docker compose up` works without `.env` |
| Performance | API responses under 200 ms locally; end-to-end entry under 10 s |
| Usability | One-handed, readable outdoors, large targets (48 px+) |
| Accessibility | Visible focus, reduced motion, voice plus visual feedback, dark mode |
| Reliability | Clear messages on failure; no silent wrong saves |
| Privacy | Minimal data, no third-party sharing beyond browser speech service |
| Portability | Any machine with Docker; Chrome client |

## 9. Edge cases
| Case | Expected behaviour | Status |
|---|---|---|
| Two customers share a name | Ask which one | Not built |
| New customer | Confirm creation | Entries create names implicitly |
| Payment vs credit confusion | Read-back states direction clearly | Built |
| Low-confidence transcript | Ask again | Partially: asks again when name or amount missing |
| Noisy shop | Read-back as safety net | Built |
| No internet | Queue and sync | Not built |
| Mic denied | Message with next step | Basic message |
| Amount without "rupaye" | Should still parse | Gap (see limitations) |
| Native-script transcript | Should parse | Gap |
| Correction after save | Edit by voice | Not built |

## 10. Success metrics
| Metric | Target |
|---|---|
| Time to log an entry | under 10 s |
| Parse accuracy on 50-line spoken test set (Hindi) | 90 percent |
| Wrong-parse catch rate at confirm | track; aim above 80 percent |
| Pilot weekly active shops after 4 weeks | 60 percent of 20 |
| Reminders sent per active shop per week | at least 3 |

## 11. Dependencies, cost and availability risk
| Dependency | Used for | Cost model | Availability risk | Mitigation |
|---|---|---|---|---|
| Browser Web Speech API | STT fallback | Free | Chrome-centric; needs internet; audio goes to Google; may change | Sarvam STT when keyed; explicit disclosure |
| speechSynthesis | TTS fallback | Free | Voices vary by device; some Indian languages missing | Sarvam TTS; show text too |
| Sarvam AI | Primary STT/TTS (planned) | Per audio minute (verify) | Rate limits, outage | Fallback ladder; short utterances |
| LLM API | Primary parser (planned) | Per token (verify) | Outage, latency | Rules fallback; small model; caching |
| wa.me links | Reminders | Free | Depends on WhatsApp installed | Copy-text fallback |
| Docker | Packaging | Free | None | |

Compute a per-shop monthly cost (entries per day × seconds per entry × price per minute) and put the result in the deck.

## 12. Privacy, compliance and trust
Customer names and balances are personal financial data. Prototype stores the minimum, no phone numbers, no analytics. For a pilot: consent text, India DPDP Act review, per-shop data isolation, authentication, HTTPS, deletion on request. Voice audio is not stored by the app.

## 13. Business model
- **Free:** core ledger by voice.
- **Paid (small monthly fee):** reminders in bulk, reports, multi-device, backup.
- **Distributor-funded:** consented, aggregated credit insights.
- **Later:** credit referrals and UPI collect links, subject to regulation.

## 14. Go-to-market
1. **Pilot:** 20 shops in one city via a local wholesale distributor and field reps.
2. **Channels:** UPI QR and soundbox providers; shopkeeper WhatsApp groups; trade associations.
3. **Onboarding:** 60-second guided first entry in the shopkeeper's language, by a rep.
4. **Retention:** daily total reminder, weekly "who owes you" summary.
5. **Expansion:** add languages and states; add paid tier.

## 15. Competitive landscape
| Product | Strength | Gap Bol Khata targets |
|---|---|---|
| Khatabook, OkCredit | Large user base, features | Typing and form driven |
| Paper notebook | Zero learning | No totals, no reminders, easy to lose |
| Generic voice assistants | Voice | No ledger logic or confirmation |
Verify current features of competitors before claiming gaps in the deck.

## 16. Milestones
| Milestone | Scope |
|---|---|
| M0 Prototype | Current build and docs |
| M1 Hardening | Native-script parsing, tests, Docker verified, phone tested |
| M2 Intelligence | LLM parser, Sarvam, voice correction, ambiguity |
| M3 Submission | Deck, demo video, public repo, optional live link |
| M4 Pilot | 20 shops, auth, offline, feedback loop |

## 17. Open questions
- Which languages first for the pilot?
- Do shopkeepers prefer full voice replies or screen plus short voice?
- Should customers be identified by name only or name plus area?
- What reminder wording is socially acceptable in each language?

## 18. Out of scope reminder
Do not claim in the deck or video anything not built: Sarvam, LLM parsing, offline sync, voice correction.
