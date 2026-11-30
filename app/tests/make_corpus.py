# -*- coding: utf-8 -*-
"""Generate the synthetic 50-line corpus seeds (run once; outputs tests/corpus/*.jsonl)."""
import json
import pathlib


def line(i, lang, source, transcript, intent, name, kind, amount, items, notes):
    return {
        "id": lang + "-" + str(i),
        "lang": lang, "source": source, "transcript": transcript,
        "expected": {"intent": intent, "name": name, "kind": kind,
                     "amount": amount, "items": items},
        "notes": notes,
    }


out = {}

# ---------------- Hindi (50) ----------------
hi = []
i = [0]

def hi_line(t, intent, name, kind, amount, items=None, notes=None):
    hi.append(line(i[0], "hi-IN", "synthetic", t, intent, name, kind, amount, items, notes))
    i[0] += 1

hi_line("रमेश ने दो सौ रुपये उधार लिए", "entry", "रमेश", "credit", 200)
hi_line("रमेश ने 350 रुपये उधार लिए और एक किलो चावल", "entry", "रमेश", "credit", 350, "ek kilo चावल")
hi_line("रमेश ने पाँच सौ पचास रुपये उधार लिए", "entry", "रमेश", "credit", 550)
hi_line("सुरेश ने एक हज़ार पाँच सौ रुपये उधार लिए", "entry", "सुरेश", "credit", 1500)
hi_line("कविता ने सौ रुपये उधार लिए", "entry", "कविता", "credit", 100)
hi_line("रमेश ने दस रुपये उधार लिए", "entry", "रमेश", "credit", 10)
hi_line("रमेश ने दश रुपये उधार लिए", "entry", "रमेश", "credit", 10)
hi_line("रमेश ने पच्चीस रुपये उधार लिए", "entry", "रमेश", "credit", 25)
hi_line("रमेश ने ढाई सौ रुपये उधार लिए", "entry", "रमेश", "credit", 250)
hi_line("रमेश ने डेढ़ सौ रुपये उधार लिए", "entry", "रमेश", "credit", 150)
hi_line("रमेश ने 250.5 रुपये उधार लिए", "entry", "रमेश", "credit", 250.5)
hi_line("रमेश ने २०० रुपये उधार लिए", "entry", "रमेश", "credit", 200, notes="devanagari digits")
hi_line("रमेश ने 2,500 रुपये उधार लिए", "entry", "रमेश", "credit", 2500, notes="grouped digits")
hi_line("रमेश ने ₹300 उधार लिए", "entry", "रमेश", "credit", 300, notes="rupee sign")
hi_line("अरे रमेश ने सौ रुपये उधार लिए", "entry", "रमेश", "credit", 100, notes="filler 'अरे'")
hi_line("रमेश जी ने सौ रुपये उधार लिए", "entry", "रमेश", "credit", 100, notes="honorific जी")
hi_line("रमेश ने दो किलो चावल उधार लिए", "entry", "रमेश", "credit", None, None, notes="quantity, no amount")
hi_line("रमेश ने सौ रुपये दिए", "entry", "रमेश", "payment", 100)
hi_line("रमेश ने पाँच सौ पचास रुपये दिए", "entry", "रमेश", "payment", 550)
hi_line("रमेश ने पच्चीस रुपये जमा किए", "entry", "रमेश", "payment", 25)
hi_line("सुरेश ने हज़ार रुपये जमा किए", "entry", "सुरेश", "payment", 1000)
hi_line("रमेश ने एक हज़ार पाँच सौ रुपये वापस किए", "entry", "रमेश", "payment", 1500)
hi_line("रमेश ने 500 रुपये चुकाए", "entry", "रमेश", "payment", 500)
hi_line("रमेश ने भरा सौ रुपये", "entry", "रमेश", "payment", 100)
hi_line("रमेश ने उधार दिया", "entry", "रमेश", "credit", None, notes="credit+payment: credit wins")
hi_line("रमेश ने सौ रुपये", "entry", "रमेश", "credit", 100, notes="ambiguous, default credit")
hi_line("रमेश का कितना बाकी है", "balance", "रमेश", None, None)
hi_line("रमेश बाकी कितना", "balance", "रमेश", None, None, notes="two query words")
hi_line("सुरेश का कितना बाकी है", "balance", "सुरेश", None, None)
hi_line("आज का कुल कितना हुआ", "today", None, None, None)
hi_line("आज का टोटल कितना", "today", None, None, None)
hi_line("आज कितने कुल हुए", "today", None, None, None, notes="word order variant")
hi_line("ramesh ने सौ रुपये उधार लिए", "entry", "Ramesh", "credit", 100, notes="latin name")
hi_line("रमेश ne 200 rupaye udhaar liye", "entry", "रमेश", "credit", 200, notes="hinglish")
# Hindi number-word tens (Roman-script hi-IN transcripts are common)
for w, v in [("bees", 20), ("tees", 30), ("chalis", 40), ("pachas", 50),
             ("saath", 60), ("sattar", 70), ("assi", 80), ("nabbe", 90)]:
    hi_line(f"रमेश ने {w} रुपये उधार लिए", "entry", "रमेश", "credit", v, notes=f"Roman number {w}")
# 11-19
for w, v in [("gyarah", 11), ("barah", 12), ("terah", 13), ("chaudah", 14),
             ("pandrah", 15), ("solah", 16), ("satrah", 17), ("atharah", 18), ("unnis", 19)]:
    hi_line(f"रमेश ने {w} रुपये उधार लिए", "entry", "रमेश", "credit", v, notes=f"irregular {w}")
out["hi"] = hi[:50]

# ---------------- Kannada (50) ----------------
kn = []
i = [0]

def kn_line(t, intent, name, kind, amount, items=None, notes=None):
    kn.append(line(i[0], "kn-IN", "synthetic", t, intent, name, kind, amount, items, notes))
    i[0] += 1

kn_line("ರಮೇಶ್ ಇನ್ನೂರು ರೂಪಾಯಿ ಸಾಲ ತೆಗೆದುಕೊಂಡರು", "entry", "ರಮೇಶ್", "credit", 200, notes="fused 200")
kn_line("ರಮೇಶ್ ಮುನ್ನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 300, notes="fused 300")
kn_line("ರಮೇಶ್ ನಾನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 400, notes="fused 400")
kn_line("ರಮೇಶ್ ಐನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 500, notes="fused 500")
kn_line("ರಮೇಶ್ ಆರುನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 600)
kn_line("ರಮೇಶ್ ಏಳುನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 700)
kn_line("ರಮೇಶ್ ಎಂಟುನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 800)
kn_line("ರಮೇಶ್ ಒಂಬೈನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 900)
kn_line("ರಮೇಶ್ ಸಾವಿರ ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 1000)
kn_line("ರಮೇಶ್ ಎರಡು ನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 200, notes="compound")
kn_line("ರಮೇಶ್ ನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 100)
kn_line("ರಮೇಶ್ 350 ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 350)
kn_line("ರಮೇಶ್ ೩೫೦ ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 350, notes="kannada digits")
kn_line("ರಮೇಶ್ ನೂರು ರೂಪಾಯಿ ಜಮಾ", "entry", "ರಮೇಶ್", "payment", 100)
kn_line("ರಮೇಶ್ ಎರಡು ನೂರು ರೂಪಾಯಿ ಪಾವತಿ", "entry", "ರಮೇಶ್", "payment", 200)
kn_line("ರಮೇಶ್ ನೂರು ರೂಪಾಯಿ ಕಟ್ಟಿದರು", "entry", "ರಮೇಶ್", "payment", 100)
kn_line("ರಮೇಶ್ ವಾಪಸ್ ನೂರು ರೂಪಾಯಿ", "entry", "ರಮೇಶ್", "payment", 100)
kn_line("ಸುರೇಶ್ ಮೂರು ನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ಸುರೇಶ್", "credit", 300)
kn_line("ಲಕ್ಷ್ಮಿ 500 ರೂಪಾಯಿ ಸಾಲ", "entry", "ಲಕ್ಷ್ಮಿ", "credit", 500)
kn_line("ರಮೇಶ್ ಬಾಕಿ ಎಷ್ಟು", "balance", "ರಮೇಶ್", None, None)
kn_line("ರಮೇಶ್ ಎಷ್ಟು ಬಾಕಿ", "balance", "ರಮೇಶ್", None, None, notes="word order")
kn_line("ಸುರೇಶ್ ಬಾಕಿ ಎಷ್ಟು", "balance", "ಸುರೇಶ್", None, None)
kn_line("ಇವತ್ತು ಒಟ್ಟು ಎಷ್ಟು", "today", None, None, None)
kn_line("ಇಂದು ಒಟ್ಟು ಎಷ್ಟು", "today", None, None, None)
kn_line("ಅಲ್ರೀ ರಮೇಶ್ ನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 100, notes="filler")
kn_line("ರಮೇಶ್ ಅವರು ನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 100, notes="postposition 'ಅವರು'")
for n_word, n_val in [("ಒಂದು", 1), ("ಎರಡು", 2), ("ಮೂರು", 3), ("ನಾಲ್ಕು", 4), ("ಐದು", 5),
                     ("ಆರು", 6), ("ಏಳು", 7), ("ಎಂಟು", 8), ("ಒಂಬತ್ತು", 9), ("ಹತ್ತು", 10)]:
    kn_line(f"ರಮೇಶ್ {n_word} ನೂರು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", n_val * 100)
for n_word, n_val in [("ಇಪ್ಪತ್ತು", 20), ("ಮೂವತ್ತು", 30), ("ನಲವತ್ತು", 40), ("ಐವತ್ತು", 50),
                     ("ಅರವತ್ತು", 60), ("ಎಪ್ಪತ್ತು", 70), ("ಎಂಬತ್ತು", 80), ("ತೊಂಬತ್ತು", 90)]:
    kn_line(f"ರಮೇಶ್ {n_word} ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", n_val)
kn_line("ರಮೇಶ್ ಒಂದು ಕೆಜಿ ಸಂಬಾರಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", None, None, notes="quantity")
kn_line("ramesh 100 ರೂಪಾಯಿ ಸಾಲ", "entry", "Ramesh", "credit", 100, notes="latin name")
kn_line("ರಮೇಶ್ ಒಂಬತ್ತು ನೂರು ರೂಪಾಯಿ ಪಾವತಿ", "entry", "ರಮೇಶ್", "payment", 900)
kn_line("ರಮೇಶ್ ಹತ್ತು ರೂಪಾಯಿ ಸಾಲ", "entry", "ರಮೇಶ್", "credit", 10)
kn_line("ಸುರೇಶ್ ಜಮಾ ಎರಡು ನೂರು ರೂಪಾಯಿ", "entry", "ಸುರೇಶ್", "payment", 200, notes="verb-first order")
kn_line("ರಮೇಶ್ ಲೆಕ್ಕ ಒಟ್ಟು ಇವತ್ತು", "today", None, None, None, notes="keyword variant")
out["kn"] = kn[:50]

# ---------------- Tamil (50) ----------------
ta = []
i = [0]

def ta_line(t, intent, name, kind, amount, items=None, notes=None):
    ta.append(line(i[0], "ta-IN", "synthetic", t, intent, name, kind, amount, items, notes))
    i[0] += 1

ta_line("ரமேஷ் இருநூறு ரூபாய் கடன் வாங்கினார்", "entry", "ரமேஷ்", "credit", 200, notes="fused 200")
ta_line("ரமேஷ் முன்னூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 300)
ta_line("ரமேஷ் நானூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 400)
ta_line("ரமேஷ் ஐந்நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 500, notes="fused 500")
ta_line("ரமேஷ் அறுநூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 600)
ta_line("ரமேஷ் எழுநூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 700)
ta_line("ரமேஷ் எண்ணூறு ரூபாய் கடன்", "entry", "ரமேஷ்்", "credit", 800)
ta_line("ரமேஷ் நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 100)
ta_line("ரமேஷ் 350 ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 350)
ta_line("ரமேஷ் ௩௫௦ ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 350, notes="tamil digits")
ta_line("ரமேஷ் நூறு ரூபாய் ஜமா", "entry", "ரமேஷ்", "payment", 100)
ta_line("ரமேஷ் நூறு ரூபாய் செலுத்தினார்", "entry", "ரமேஷ்", "payment", 100)
ta_line("ரமேஷ் நூறு ரூபாய் கட்டினார்", "entry", "ரமேஷ்", "payment", 100)
ta_line("ரமேஷ் திருப்பி நூறு ரூபாய்", "entry", "ரமேஷ்", "payment", 100)
ta_line("சுரேஷ் 500 ரூபாய் கடன்", "entry", "சுரேஷ்", "credit", 500)
ta_line("ரமேஷ் பாக்கி எவ்வளவு", "balance", "ரமேஷ்", None, None)
ta_line("ரமேஷ் எவ்வளவு பாக்கி", "balance", "ரமேஷ்", None, None, notes="word order")
ta_line("இன்று மொத்தம் எவ்வளவு", "today", None, None, None)
ta_line("இன்னைக்கு மொத்தம் எவ்வளவு", "today", None, None, None)
for n_word, n_val in [("ஒன்று", 1), ("இரண்டு", 2), ("மூன்று", 3), ("நான்கு", 4), ("ஐந்து", 5),
                     ("ஆறு", 6), ("ஏழு", 7), ("எட்டு", 8), ("ஒன்பது", 9), ("பத்து", 10)]:
    ta_line(f"ரமேஷ் {n_word} நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", n_val * 100)
for n_word, n_val in [("இருபது", 20), ("முப்பது", 30), ("நாற்பது", 40), ("ஐம்பது", 50),
                     ("அறுபது", 60), ("எழுபது", 70), ("எண்பது", 80), ("தொண்ணூறு", 90)]:
    ta_line(f"ரமேஷ் {n_word} ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", n_val)
ta_line("ரமேஷ் ஆயிரம் ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 1000)
ta_line("அட ரமேஷ் நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 100, notes="filler")
ta_line("ramesh 100 ரூபாய் கடன்", "entry", "Ramesh", "credit", 100, notes="latin name")
ta_line("ரமேஷ் ஒரு கிலோ மல் கடன்", "entry", "ரமேஷ்", "credit", None, None, notes="quantity")
ta_line("ரமேஷ் நூறு ரூபாய் செலுத்தினார்", "entry", "ரமேஷ்", "payment", 100, notes="payment repeat variant")
ta_line("சுரேஷ் பாக்கி எவ்வளவு", "balance", "சுரேஷ்", None, None)
ta_line("ரமேஷ் இரண்டு நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 200, notes="two hundred (unfused)")
ta_line("ரமேஷ் மூன்று நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 300, notes="three hundred (unfused)")
ta_line("ரமேஷ் நான்கு நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 400, notes="four hundred (unfused)")
ta_line("ரமேஷ் ஐந்து நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 500, notes="five hundred (unfused)")
ta_line("ரமேஷ் ஆறு நூறு ரூபாய் கடன்", "entry", "ரமேஷ்", "credit", 600, notes="six hundred (unfused)")
ta_line("ரமேஷ் கணக்கு மொத்தம்", "today", None, None, None, notes="keyword variant")
out["ta"] = ta[:50]

# ---------------- English / Roman (50) ----------------
en = []
i = [0]

def en_line(t, intent, name, kind, amount, items=None, notes=None):
    en.append(line(i[0], "en-IN", "synthetic", t, intent, name, kind, amount, items, notes))
    i[0] += 1

en_line("Ramesh ne do sau rupaye udhaar liye", "entry", "Ramesh", "credit", 200)
en_line("Ramesh ne sau rupaye diye", "entry", "Ramesh", "payment", 100)
en_line("Ramesh ne 350 rupaye udhaar liye aur ek kilo chawal", "entry", "Ramesh", "credit", 350, "ek kilo chawal")
en_line("Ramesh ne paanch sau pachas rupaye udhaar liye", "entry", "Ramesh", "credit", 550)
en_line("Suresh ne ek hazaar paanch sau rupaye udhaar liye", "entry", "Suresh", "credit", 1500)
en_line("Ramesh ne dhai sau rupaye udhaar liye", "entry", "Ramesh", "credit", 250)
en_line("Ramesh ne dedh sau rupaye udhaar liye", "entry", "Ramesh", "credit", 150)
en_line("Ramesh ne 350 udhaar liye", "entry", "Ramesh", "credit", 350, notes="no currency word")
en_line("Ramesh ne do sau udhaar liye", "entry", "Ramesh", "credit", 200, notes="no currency word")
en_line("Ramesh ne paanch sau pachas diye", "entry", "Ramesh", "payment", 550, notes="no currency word")
en_line("Ramesh ne udhaar liye aur ek kilo chawal", "entry", "Ramesh", "credit", None, "ek kilo chawal")
en_line("Ramesh ne ek kilo chawal udhaar liye", "entry", "Ramesh", "credit", None, None, notes="quantity")
en_line("Ramesh ne do kilo chawal liye", "entry", "Ramesh", "credit", None, None, notes="quantity")
en_line("Ramesh ne 350 udhaar liye aur teen kilo cheeni", "entry", "Ramesh", "credit", 350, "teen kilo cheeni")
en_line("Ramesh ne udhaar diye", "entry", "Ramesh", "credit", None, notes="both words: credit wins")
en_line("Ramesh ne 100 liye", "entry", "Ramesh", "credit", 100, notes="ambiguous")
en_line("Ramesh ka kitna baaki hai", "balance", "Ramesh", None, None)
en_line("Ramesh ka baaki kitna hua", "balance", "Ramesh", None, None)
en_line("Suresh ka kitna baaki hai", "balance", "Suresh", None, None)
en_line("aaj ka total kitna hua", "today", None, None, None)
en_line("aaj kitna hua total", "today", None, None, None)
en_line("kitne total hua aaj", "today", None, None, None)
en_line("arre Ramesh ne 200 rupaye udhaar liye", "entry", "Ramesh", "credit", 200, notes="filler")
en_line("mujhe Ramesh ne 100 rupaye udhaar liye", "entry", "Ramesh", "credit", 100, notes="filler")
en_line("Kiran ne 500 rupaye udhaar liye", "entry", "Kiran", "credit", 500)
en_line("Kiran ne 200 rupaye jama kiye", "entry", "Kiran", "payment", 200)
en_line("Kiran ne 300 rupaye paid", "entry", "Kiran", "payment", 300)
en_line("Meera ne 100 rupaye received", "entry", "Meera", "payment", 100)
en_line("Meera ne 50 rs udhaar liye", "entry", "Meera", "credit", 50)
for w, v in [("ek", 1), ("do", 2), ("teen", 3), ("char", 4), ("paanch", 5),
             ("chhe", 6), ("saat", 7), ("aath", 8), ("nau", 9), ("das", 10)]:
    en_line(f"Ramesh ne {w} sau rupaye udhaar liye", "entry", "Ramesh", "credit", v * 100)
for w, v in [("gyarah", 11), ("barah", 12), ("terah", 13), ("chaudah", 14), ("pandrah", 15),
             ("solah", 16), ("satrah", 17), ("atharah", 18), ("unnis", 19)]:
    en_line(f"Ramesh ne {w} rupaye udhaar liye", "entry", "Ramesh", "credit", v)
en_line("Pooja ne do sau rupaye udhaar liye aur teen kilo cheeni", "entry", "Pooja", "credit", 200, "teen kilo cheeni")
en_line("Pooja ka baaki kitna hai", "balance", "Pooja", None, None)
out["en"] = en[:50]

base = pathlib.Path(__file__).parent / "corpus"
for lang, lines in out.items():
    path = base / (lang[:2] + ".jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for l in lines:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    print(lang, len(lines), "lines ->", path.name)
