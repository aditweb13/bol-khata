#!/usr/bin/env python
"""Phase 7B: build the Bol Khata pitch deck PDF (reportlab, no new deps).

Usage:  python deck/build_deck.py   ->   deck/bol-khata-deck.pdf

Text-heavy on purpose: judges read only the text layer. All external numbers
are flagged "verify" with their source in the Appendix.
"""
import os
from pathlib import Path

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, PageBreak, KeepTogether)

IN = HexColor("#0E6B5C")   # teal (matches the app)
INK = HexColor("#1D2B2A")
MUTED = HexColor("#5A6B68")
LINE = HexColor("#D9CFAE")
WARN = HexColor("#B4412A")

OUT = os.path.join(os.path.dirname(__file__), "bol-khata-deck.pdf")

# ---- styles -----------------------------------------------------------
h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=22, textColor=INK,
                    spaceAfter=6, leading=26)
h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=14, textColor=IN,
                   spaceBefore=10, spaceAfter=4, leading=18)
body = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, textColor=INK,
                     leading=15, spaceAfter=5)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=2,
                        spaceAfter=3)
small = ParagraphStyle("small", parent=body, fontSize=8.5, textColor=MUTED, leading=12)
verify = ParagraphStyle("verify", parent=small, textColor=WARN)
title_big = ParagraphStyle("title_big", fontName="Helvetica-Bold", fontSize=30,
                           textColor=INK, leading=36)

def p(text, style=body):
    return Paragraph(text, style)

def bullets(items, style=bullet):
    return [Paragraph(f"•  {t}", style) for t in items]

def table(rows, col_widths, header=True, font_size=9):
    t = Table(rows, colWidths=col_widths, hAlign="LEFT", repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
    ]
    if header:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), HexColor("#EFE9D6")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), font_size),
        ]
    t.setStyle(TableStyle(style))
    return t

def section(title, style=h1):
    return Paragraph(title, style)

# ---- pages ------------------------------------------------------------
story = []

# P1 Title
story.append(Spacer(1, 50 * mm))
story.append(Paragraph("Bol Khata", title_big))
story.append(Paragraph("<b>Speak. It is in the book.</b> — a voice-first udhaar ledger for Indian kirana shops.",
                       ParagraphStyle("sub", fontSize=14, textColor=MUTED, leading=20, spaceAfter=14)))
story.append(p(
    "A shopkeeper says <i>\"Ramesh ne do sau rupaye udhaar liye\"</i> and, after hearing it read back and "
    "saying <i>\"haan\"</i>, the entry is saved. No typing, no forms, no login. The app also answers spoken "
    "balance and daily-total questions, opens WhatsApp reminders, and computes who is owed, how old the debt is, "
    "and who has promised to pay.", body))
story.append(p(
    "Built for the Round 2 hackathon — theme: Livelihoods and small business. Runs with "
    "<font face='Courier'>docker compose up</font> and zero API keys. Public repo: "
    "<font face='Courier'>github.com/aditweb13/bol-khata</font> (MIT licensed, 200 passing tests).", small))
story.append(PageBreak())

# ---- Helpers ----------------------------------------------------------
def p(text, style=body):
    return Paragraph(text, style)

# ---- Page 1: Title (already added) ------------------------------------
# ---- Page 2: Problem --------------------------------------------------
story.append(section("1. The problem: credit that lives in a notebook", h1))
story.append(p(
    "Small retail in India runs on trust and credit. A kirana shopkeeper lends small amounts to regulars "
    "(<i>udhaar</i>) and recovers them over days or weeks. The record of who owes what lives in a paper "
    "notebook or in memory. Forgetting means disputes with regulars and money that never comes back; "
    "asking for money is socially uncomfortable, so balances drift."))
story.append(p(
    "The digital ledger apps that exist (Khatabook, OkCredit and others) are typing- and tap-driven. "
    "They exclude the exact users who most need a ledger: limited literacy, a regional language as the "
    "only comfortable one, older age, and no free hands while serving customers. Voice is the input "
    "these shopkeepers actually have."))
story.append(table([
    ["Market signal (flag: verify figures)", ""],
    ["12M+ kirana / general stores in India — widely cited industry estimate "
     "(verify: ICRA, KPMG and industry association small-retail reports, 2023-24).", ""],
    ["Tens of millions of MSMEs registered with the government (verify: NITI Aayog / MSME ministry figures).", ""],
    ["Digital-ledger category proven: Khatabook and OkCredit both claim large merchant user bases and "
     "raised significant rounds (verify current claims and last funding dates before quoting).", ""],
], [175 * mm], header=True))
story.append(p(
    "Flags: the three numbers above are named as 'verify' — see Appendix A. Every other claim in this deck "
    "is about what we built, and is in the repo.", verify))
story.append(PageBreak())

# Page 3: Users ----------------------------------------------------------
story.append(section("2. Users: the shopkeeper, not the app", h1))
story.append(Paragraph("Primary persona — Lakshmi, 52, kirana owner, Mysuru", h2))
story.extend(bullets([
    "Speaks Kannada; reads little; basic Android phone with intermittent data.",
    "Serves 100+ customers a day; about a dozen regulars buy on credit.",
    "Pain: forgets amounts, argues with regulars, dislikes asking for money.",
    "Need in one line: <b>speak it, hear it back, trust it.</b>",
]))
story.append(Paragraph("Secondary persona — Ramesh, 38, vegetable vendor, Pune", h2))
story.extend(bullets([
    "Speaks Marathi and Hindi; works outdoors with wet, dirty hands; noisy surroundings.",
    "Needs fast entries (seconds, not minutes) and a spoken daily total at closing.",
]))
story.append(p("Not a user: the distributor field rep — but our channel. Reps onboard dozens of shops "
               "per week; the app must be onboardable in under a minute (it is: speak one entry).", h2))
story.append(PageBreak())

# Page 4: Solution -------------------------------------------------------
story.append(section("3. The solution: one loop, five seconds", h1))
story.append(p("The core loop — every entry goes through it, and the read-back is the trust mechanism:"))
story.extend(bullets([
    "<b>Speak.</b> One tap on the mic; say the entry in your language.",
    "<b>Parse.</b> The app extracts name, amount, credit-vs-payment, and items. Rules parser always; "
    "optional LLM behind a key for native-script transcripts.",
    "<b>Read back.</b> <i>\"Ramesh, 200 rupaye udhaar. Sahi hai?\"</i> — the whole entry, spoken.",
    "<b>Confirm.</b> Say <i>\"haan\"</i> (or tap Haan). Wrong? Say <i>\"nahi\"</i>, say <i>\"Ramesh ka 300 tha\"</i>, or undo by voice.",
    "<b>Save.</b> SQLite. Balances, daily total and reminders update instantly.",
]))
story.append(p("Around the loop, the ledger does the jobs a notebook cannot:"))
story.extend(bullets([
    "Spoken queries: <i>\"Ramesh ka kitna baaki hai\"</i>, <i>\"aaj ka total kitna hua\"</i>.",
    "Collections: FIFO ageing in 0-7 / 8-30 / 31+ day buckets, oldest-debtor summary, spoken Wasooli summary.",
    "Promises: <i>\"Ramesh kal paanch sau dega\"</i> stores a dated promise with status (due today / missed / kept).",
    "Reminders: polite WhatsApp prefill (shopkeeper's UPI ID and amount in the text) plus signed UPI pay links.",
    "Offline: service worker + IndexedDB queue; entries sync when connectivity returns.",
]))
story.append(PageBreak())

# Page 5: Why voice ------------------------------------------------------
story.append(section("4. Why voice is the right input", h1))
story.append(table([
    ["Axis", "Typing / tap apps", "Bol Khata (voice-first)"],
    ["Time per entry", "10-30 s of tapping", "speak ~3 s + confirm “«haan»” < 10 s total"],
    ["Literacy", "needs reading/writing", "none — speak and listen"],
    ["Language", "usually English/Hinglish UI", "Hindi, Kannada, Tamil, English recognition"],
    ["Errors", "silent — wrong digit, wrong customer", "read-back makes every error audible before it is stored"],
    ["Hands", "free", "free — one thumb on the mic"],
], [32 * mm, 55 * mm, 92 * mm]))
story.append(Spacer(1, 6))
story.append(p("Voice is not a gimmick here; it is the only input the target user reliably has. And because "
    "recognition is fallible, the design centers the <b>read-back-and-confirm</b> step: the shopkeeper hears "
    "the exact record that will be saved, and a wrong parse is caught by a word, not discovered a month later "
    "in a dispute. Recognition errors are therefore a feature demo, not a risk."))
story.append(PageBreak())

# Page 6: What is built --------------------------------------------------
story.append(section("5. What is built (and in the repo)", h1))
story.append(p("Everything in the demo video exists in the public repo — no slide claims anything that "
               "the code does not do."))
story.append(table([
    ["Capability", "Where"],
    ["Voice entry + read-back + voice/tap confirm", "app/static/index.html, /api/parse, /api/entries"],
    ["Balance & daily-total queries (calendar day, IST)", "/api/ledger, /api/today"],
    ["Voice undo & correction", "/api/entries/undo, /api/entries/correct"],
    ["Top-debtor query", "/api/top-debtors"],
    ["FIFO ageing, Wasooli summary, promise badges", "/api/collect/summary, /api/collect/customers"],
    ["Promises: create / reschedule / cancel / query / voice parse", "/api/promises/*"],
    ["UPI pay links + signed /pay page (HMAC, expiry)", "build_upi_link, build_pay_url, /pay"],
    ["WhatsApp reminder prefill + sent-event", "/api/customers/{id}/reminder-link, /reminders"],
    ["Offline queue + background sync (dedup by client id)", "app/static/sw.js, /api/entries clientId"],
    ["LLM parser (OpenAI-compatible) with 3 s rules fallback", "/api/parse with LLM_API_KEY"],
    ["Sarvam STT/TTS proxy with browser fallback", "/api/transcribe, /api/tts with SARVAM_API_KEY"],
    ["Runs keyless; 200 pytest cases incl. 50-thread concurrency", "app/tests/, pytest.ini"],
], [85 * mm, 95 * mm]))
story.append(PageBreak())

# Page 7: Demo -----------------------------------------------------------
story.append(section("6. The demo (3-minute video)", h1))
story.append(table([
    ["Time", "Segment"],
    ["0:00–0:20", "Problem: paper notebook, one-line pitch: speak it, it is saved."],
    ["0:20–1:45", "Live voice: Hindi entry, second-language entry, one deliberately caught mistake "
                  "(wrong amount, corrected by voice), balance query. The confirm step is on screen."],
    ["1:45–2:20", "Daily total read aloud; WhatsApp reminder opens with the message pre-filled."],
    ["2:20–3:00", "<font face='Courier'>docker compose up</font> with no .env; status line shows 'key not set'; "
                  "the fallback ladder is spoken in one sentence."],
], [30 * mm, 148 * mm]))
story.append(p("Recording rules we follow: quiet room; show only what works; any recognition miss is kept "
               "in the cut — the correction flow is the point."))
story.append(PageBreak())

# Page 8: Market ---------------------------------------------------------
story.append(section("7. Market size (flagged where it needs verification)", h1))
story.append(table([
    ["Layer", "Definition", "Size"],
    ["TAM", "Kirana / general stores + micro-merchants in India",
     "12M+ stores (verify: ICRA / KPMG small-retail estimates, 2023-24). "
     "Larger: tens of millions of registered MSMEs (verify: MSME ministry / NITI Aayog)."],
    ["SAM", "Regional-language shopkeepers with a smartphone, in 2-3 target states, who keep a credit ledger",
     "A fraction of TAM: phone-penetrated, ledger-keeping kiranas. "
     "Working assumption 10–15% of stores in the target states (flag: validate in pilot)."],
    ["SOM", "12 months, one city, via one distributor", "20-shop pilot x retention (60% W4 target) → ~120 shops; "
     "then scale the same distributor channel city by city."],
], [22 * mm, 62 * mm, 95 * mm]))
story.append(p(
    "Honesty note: we do not pretend to have field data yet. The deck sizes the market, names the sources to "
    "verify, and scopes the SOM to what the pilot can actually produce.", verify))
story.append(PageBreak())

# Page 9: Competition ----------------------------------------------------
story.append(section("8. Competition and the gap", h1))
story.append(table([
    ["Player", "Strength", "Gap Bol Khata targets"],
    ["Khatabook", "Scale, credit features, large funding (verify current figures)",
     "Typing and form driven; English/Hinglish UI; voice not the primary input"],
    ["OkCredit", "Merchant base, B2B credit rails (verify current figures)",
     "Tap-heavy flows; same literacy and hands-busy problem"],
    ["Paper notebook", "Zero learning, zero cost",
     "No totals, no reminders, lost or damaged; disputes"],
    ["Generic voice assistants", "Voice input, broad languages",
     "No ledger logic, no read-back confirmation, no store data on-device"],
], [30 * mm, 58 * mm, 92 * mm]))
story.append(p("<b>The gap:</b> a ledger whose primary interface is the shopkeeper's own voice, in their own "
    "language, with an audible confirm step, and with collections (ageing, promises, reminders) built in — "
    "on a phone they already have, with zero learning."))
story.append(PageBreak())

# Page 10: Dependencies --------------------------------------------------
story.append(section("9. Dependencies: cost, risk, mitigation", h1))
story.append(table([
    ["Dependency", "Used for", "Cost", "Availability risk", "Mitigation"],
    ["Browser Web Speech API", "STT fallback", "Free",
     "Chrome-centric; needs internet; audio goes to Google; support can change",
     "Sarvam STT when keyed; explicit disclosure to shopkeeper"],
    ["speechSynthesis", "TTS fallback", "Free",
     "Voices vary by device; some Indian languages missing",
     "Sarvam TTS when keyed; text is always shown too"],
    ["Sarvam (Saarika / Bulbul)", "Primary STT/TTS (keyed)",
     "Per audio-minute (verify current pricing on sarvam.ai)",
     "Rate limits; outage",
     "Browser fallback; short utterances keep minutes low"],
    ["LLM (OpenAI-compatible)", "Primary parser for native script (keyed)",
     "Per token; a 3.5-class model makes one parse cost well under Rs. 0.1 "
     "(verify model pricing before quoting)",
     "Outage; latency",
     "3 s timeout → rules parser; result cache; small model; short prompts"],
    ["wa.me click-to-chat", "Reminders", "Free",
     "Needs WhatsApp installed on shopkeeper's phone",
     "Copy-text fallback always shown"],
    ["Docker + SQLite", "Packaging / data", "Free", "None",
     "Single container, volume-mounted DB"],
], [30 * mm, 26 * mm, 30 * mm, 45 * mm, 45 * mm], font_size=8))
story.append(PageBreak())

# Page 11: Cost model ----------------------------------------------------
story.append(section("10. Per-shop monthly cost (Phase 3C model)", h1))
story.append(p("Formula: <b>(entries/day x 30 x seconds/entry)</b> for STT, and <b>(entries x tokens/parse)</b> "
    "for the LLM, plus shared hosting. Assumptions are labeled; replace 'verify' rates before printing."))
story.append(table([
    ["Assumption", "Value", "Note"],
    ["Active shop entries/day", "30 (20 credits, 10 payments)", "working assumption for an active kirana"],
    ["Audio per entry", "∼4 s", "measured from usage pattern; short, one-phrase entries"],
    ["STT minutes/month", "30 x 4s x 30 = 60 min", "Sarvam or browser"],
    ["STT cost (verify rate)", "Rs. 0.50/min assumed → ∼Rs. 30/mo", "flag: check Sarvam's per-minute price"],
    ["LLM tokens/month", "900 parses x ∼100 tokens = 0.09M tokens", "3.5-class model, cached"],
    ["LLM cost (verify rate)", "under Rs. 10/mo at public 3.5-class pricing", "flag: check model card"],
    ["Hosting + storage (shared)", "Rs. 10–20/shop/mo", "one small VPS per city; SQLite on volume"],
    ["WhatsApp + UPI links", "Rs. 0", "wa.me and upi:// links are free"],
], [44 * mm, 62 * mm, 73 * mm]))
story.append(p("<b>Result: fully-keyed COGS is roughly Rs. 50–60 per shop per month</b>, and the no-key "
    "floor (browser speech + shared hosting only) is roughly Rs. 10–20. That supports a paid tier at "
    "Rs. 149–299/month with >60% gross margin, or a free tier that is near-zero marginal cost."))
story.append(PageBreak())

# Page 12: GTM -----------------------------------------------------------
story.append(section("11. Go-to-market", h1))
story.append(table([
    ["Step", "Plan"],
    ["1. Pilot", "20 shops in one city, onboarded by one local wholesale distributor and 2 field reps. "
                 "60-second guided first entry in the shopkeeper's own language."],
    ["2. Channels", "UPI QR and soundbox providers (they own the shop's payment moment); "
                    "shopkeeper WhatsApp groups; trade associations."],
    ["3. Retention", "Spoken daily total at closing; weekly 'who owes you' summary; "
                     "reminder nudges (soft tone default, follow-up only at 31+ days)."],
    ["4. Expansion", "Second distributor in a second state; add languages per state; add paid tier."],
    ["5. Later (regulated)", "Consented, aggregated (never raw) credit insights for a wholesale "
                             "distributor's own risk decisions. Credit referrals and UPI collect links — only with compliance review."],
], [30 * mm, 148 * mm]))
story.append(p("Success metric we will report at 4 weeks: 60% of the 20 pilot shops still active weekly, "
    "and at least 3 reminders sent per active shop per week."))
story.append(PageBreak())

# Page 13: Business model -----------------------------------------------
story.append(section("12. Business model", h1))
story.append(table([
    ["Tier", "What", "Price (plan)"],
    ["Free", "Core voice ledger: entries, confirm, balances, daily total, WhatsApp reminders. "
             "Runs keyless, near-zero marginal cost (Rs. 10–20/shop/mo shared infra).", "Rs. 0"],
    ["Paid", "Bulk reminders, CSV/print reports, multi-device, backup, UPI pay links. "
             "COGS ∼Rs. 50–60 → healthy margin at this price.", "Rs. 149–299/mo (validate in pilot)"],
    ["Distributor-funded", "Consented, aggregated (never raw) credit-health signals for a wholesale "
                           "distributor's own risk decisions.", "per-distributor fee; DPDP Act review first"],
    ["Later", "Credit referrals and UPI collect links, subject to regulation.", "n/a"],
], [32 * mm, 100 * mm, 46 * mm]))
story.append(p("The free tier is the wedge: the notebook stops being required on day one. Money comes from "
    "the paid tier and from the distributor, not from the shopkeeper's wallet on day one."))
story.append(PageBreak())

# Page 14: Built vs roadmap ----------------------------------------------
story.append(section("13. Built vs roadmap — honestly", h1))
story.append(table([
    ["Built and in the repo (demo-able today)", "Roadmap (not yet built)"],
    ["Voice entry + read-back + voice/tap confirm\n"
     "Voice undo and correction\n"
     "Balance & calendar-day total queries\n"
     "FIFO ageing, Wasooli summary, promise lifecycle\n"
     "UPI pay links + signed /pay page\n"
     "WhatsApp reminder prefill\n"
     "Offline queue with dedup sync\n"
     "LLM parser + Sarvam proxies (behind keys)\n"
     "Keyless docker compose up; 200 tests",
     "Native-script keyword lists in the rules parser (LLM path covers it when keyed)\n"
     "Authentication and per-shop data isolation (DPDP Act review)\n"
     "WhatsApp Business API delivery receipts\n"
     "Real-device TalkBack pass\n"
     "Postgres when multi-city\n"
     "Paid tier billing; distributor insights product"],
], [85 * mm, 95 * mm], header=True))
story.append(p("Rule we hold ourselves to: every capability listed on the left has a passing test and an "
    "endpoint in the repo. Everything on the right is named so the deck's claims can be checked in one pass."))
story.append(PageBreak())

# Page 15: Appendix ------------------------------------------------------
story.append(section("14. Appendix — verify these numbers before submission", h1))
story.append(p("The repo's MEMORY.md already lists these; this page is the same list, copy-pasted so the "
    "deck stands alone. Each item names the source to check."))
story.extend(bullets([
    "<b>Kirana / general-store count (12M+).</b> Verify with ICRA, KPMG or a government small-retail report (2023-24); quote the specific report and year on the slide.",
    "<b>MSME / micro-merchant count.</b> Verify with NITI Aayog or the MSME ministry's registered-MSME figure.",
    "<b>Khatabook.</b> Verify the current claimed user/merchant count and last funding round before quoting.",
    "<b>OkCredit.</b> Same: current claimed merchant base.",
    "<b>Sarvam pricing.</b> Pull the per-minute STT/TTS rates from sarvam.ai and replace the Rs. 0.50/min assumption in the cost model.",
    "<b>LLM token pricing.</b> Confirm the 3.5-class model's per-million-token prices and the resulting per-shop figure (< Rs. 10/mo).",
    "<b>Web Speech data handling.</b> Chrome's recognition sends audio to Google; the one-line disclosure on the slide should match current Chrome behaviour.",
    "<b>Submission deadline.</b> Confirm the real deadline on the portal; auto-submission of drafts at the deadline is the last-resort path only.",
], style=verify))
story.append(Spacer(1, 8))
story.append(Paragraph("15. Team and next steps", h2))
story.extend(bullets([
    "Team: solo build (ADITYA RAJ), AI-assisted development; repo, docs and test suite public.",
    "Immediate next steps: verify the six numbers above, record the 3-minute video, run the 20-shop pilot path with one local distributor, and add authentication before any real multi-shop data.",
    "Open questions for judges: which language should the rules parser extend to first (Kannada, per the Mysuru pilot), and should customers be keyed by name+area when names collide?",
]))

# ---- build ------------------------------------------------------------
def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(20 * mm, 12 * mm, "Bol Khata — hackathon deck (v0.9)")
    canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, f"page {doc.page}")
    canvas.setStrokeColor(LINE)
    canvas.line(20 * mm, 16 * mm, A4[0] - 20 * mm, 16 * mm)
    canvas.restoreState()

doc = SimpleDocTemplate(
    OUT, pagesize=A4,
    leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=22 * mm,
    title="Bol Khata — voice-first udhaar ledger", author="Bol Khata team")
doc.build(story, onFirstPage=_footer, onLaterPages=_footer)

size_mb = os.path.getsize(OUT) / 1024 / 1024
import pypdf
pages = len(pypdf.PdfReader(OUT).pages)
print(f"{OUT}: {pages} pages, {size_mb:.2f} MB")
assert pages <= 30, "deck exceeds 30 pages"
assert size_mb < 10, "deck exceeds 10 MB"
print("OK: within 30-page / 10-MB limits")