"""
Lexicon data for Bol Khata multilingual parsing.

Each lexicon maps native-script tokens to canonical Roman tokens that the
existing parser already understands. Reviewers can edit these dicts without
touching parser logic.

Mark every list "# needs native-speaker review" — I am not a native speaker
of all these languages and cannot fully verify spellings/variants.
"""

# ─────────────────────────────────────────────────────────────────────────────
# Unicode ranges for per-token script detection
# ─────────────────────────────────────────────────────────────────────────────
SCRIPT_RANGES = {
    "devanagari": [(0x0900, 0x097F)],
    "kannada":    [(0x0C80, 0x0CFF)],
    "tamil":      [(0x0B80, 0x0BFF)],
    "latin":      [(0x0041, 0x005A), (0x0061, 0x007A)],  # A-Z a-z
}

# ─────────────────────────────────────────────────────────────────────────────
# NFC + nukta / variant normalization (applied before tokenization)
# ─────────────────────────────────────────────────────────────────────────────
NUKTA_MAP = {
    # Devanagari: dotted variants -> canonical
    "हज़ार": "हजार", "हज़ारों": "हजार",
    "रुपये": "रुपए", "रूपये": "रुपए", "रूपए": "रुपए",
    "बाक़ी": "बाकी",
    "उधार": "उधार",  # already canonical
    # Kannada: nukta variants (rare but possible)
    # Tamil: no nukta
}

# Invisible characters to strip
INVISIBLE_CHARS = {
    "‌",  # ZWNJ
    "‍",  # ZWJ
    "﻿",  # BOM
}

# ─────────────────────────────────────────────────────────────────────────────
# Digits: native -> ASCII
# ─────────────────────────────────────────────────────────────────────────────
DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
KANNADA_DIGITS    = str.maketrans("೦೧೨೩೪೫೬೭೮೯", "0123456789")
TAMIL_DIGITS      = str.maketrans("௦௧௨௩௪௫௬௭௮௯", "0123456789")

# ─────────────────────────────────────────────────────────────────────────────
# Language lexicons: native token -> canonical Roman token
# Each dict covers: credit, payment, currency, query, stop, number, unit, yes, no
# Keys are in the script the recognizer returns; values are the Roman tokens
# the existing parser already handles.
# ─────────────────────────────────────────────────────────────────────────────

# ── Hindi (Devanagari) ──────────────────────────────────────────────────────
# needs native-speaker review
HI_LEXICON = {
    "credit": {
        "उधार": "udhaar", "उधारी": "udhaar", "उधर": "udhar",
        "क्रेडिट": "credit", "बाकी": "baaki", "बाक़ी": "baaki",
        "लिए": "liye", "लिये": "liye", "लिया": "liye",  # with a credit word
    },
    "payment": {
        "दिए": "diye", "दिये": "diye", "दिया": "diya",
        "जमा": "jama", "मिले": "mile", "मिला": "mila",
        "चुकाए": "paid", "चुकाया": "paid",
        "भरे": "paid", "भरा": "paid",
        "वापस": "received",
    },
    "currency": {
        "रुपये": "rupaye", "रुपए": "rupaye", "रूपये": "rupaye", "रूपए": "rupaye",
        "रुपया": "rupee", "रू": "rs", "₹": "₹",
    },
    "query": {
        "कितना": "kitna", "कितने": "kitne", "क्या": "what",
        "आज": "aaj", "कुल": "total", "टोटल": "total", "हिसाब": "total",
    },
    "stop": {
        "ने": "ne", "का": "ka", "की": "ki", "के": "ke", "को": "ko",
        "और": "aur", "तो": "to", "भी": "bhi", "है": "hai",
        "हैं": "hain", "हुआ": "hua", "हुए": "hue",
    },
    "numbers": {
        # 0-10
        "शून्य": "0", "एक": "ek", "दो": "do", "तीन": "teen", "चार": "char",
        "पांच": "paanch", "पाँच": "paanch", "छह": "chhe", "सात": "saat",
        "आठ": "aath", "नौ": "nau", "दस": "das", "दश": "das",
        # 11-19 (irregular)
        "ग्यारह": "gyarah", "बारह": "barah", "तेरह": "terah", "चौदह": "chaudah",
        "पंद्रह": "pandrah", "सोलह": "solah", "सत्रह": "satrah", "अठारह": "atharah",
        "उन्नीस": "unnis",
        # tens
        "बीस": "bees", "इक्कीस": "ikkees", "बाईस": "baees", "तेईस": "teyees",
        "चौबीस": "chaubees", "पच्चीस": "pachchees", "छब्बीस": "chhabbees",
        "सत्ताईस": "sattaees", "अट्ठाईस": "athaaees", "उनतीस": "untees",
        "तीस": "tees", "इकतीस": "ikatees", "बत्तीस": "batees", "तैंतीस": "taintees",
        "चौंतीस": "chauntees", "पैंतीस": "paintalis", "छत्तीस": "chattis",
        "सैंतीस": "saintis", "अड़तीस": "adatees", "उनतालीस": "untaalis",
        "चालीस": "chalis", "इकतालीस": "iktaalis", "बयालीस": "bayalis",
        "तैंतालीस": "taintaalis", "चौंतालीस": "chauntaalis", "पैंतालीस": "paintalis2",
        "छियालीस": "chiyaalis", "सैंतालीस": "saintaalis", "अड़तालीस": "adataalis",
        "उनचास": "unchas",
        "पचास": "pachas", "इक्यावन": "ikyaavan", "बावन": "baavan", "तिरपन": "tirpan",
        "चौवन": "chauvan", "पचपन": "pachpan", "छप्पन": "chhappan", "सत्तावन": "sattaavan",
        "अट्ठावन": "athaavan", "उनसठ": "unsath",
        "साठ": "saath", "इकसठ": "iksaath", "बासठ": "baasath", "तिरसठ": "tirsaath",
        "चौंसठ": "chaunsath", "पैंसठ": "painsath", "छियासठ": "chiyaasath",
        "सड़सठ": "sadsath", "अड़सठ": "adsath", "उनहत्तर": "unhattar",
        "सत्तर": "sattar", "इकहत्तर": "ikhattar", "बहत्तर": "bahattar", "तिहत्तर": "tihattar",
        "चौहत्तर": "chauhattar", "पचहत्तर": "pachhattar", "छिहत्तर": "chihattar",
        "सतहत्तर": "sathattar", "अठहत्तर": "athhattar", "उनासी": "unasi",
        "अस्सी": "assi", "इक्यासी": "ikyaasi", "बयासी": "bayasi", "तिरासी": "tirasi",
        "चौरासी": "chaurasi", "पचासी": "pachasi", "छियासी": "chiyasi",
        "सतासी": "sataasi", "अठासी": "athaasi", "नवासी": "navaasi",
        "नब्बे": "nabbe", "इक्यानवे": "ikyaanve", "बानवे": "baanve", "तिरानवे": "tiraanve",
        "चौरानवे": "chauraanve", "पचानवे": "pachaanve", "छियानवे": "chiyaanve",
        "सतानवे": "sataanve", "अठानवे": "athaanve", "निन्यानवे": "ninyaanve",
        # hundreds / thousands / fractions
        "सौ": "sau", "हज़ार": "hazaar", "हजार": "hazaar",
        "ढाई": "dhai", "डेढ़": "dedh", "सवा": "sava", "साढ़े": "saadhe",
    },
    "units": {
        "किलो": "kilo", "किलोग्राम": "kilogram", "ग्राम": "gram", "ग्राम्स": "grams",
        "लीटर": "litre", "लिटर": "liter", "पैकेट": "packet", "पैकेट्स": "packets",
        "दर्जन": "dozen", "बोतल": "bottle", "बोतलें": "bottles",
        "बोरी": "bag", "बोरियाँ": "bags", "पीस": "piece", "पीसेस": "pieces",
        "डिब्बा": "box", "डिब्बे": "boxes",
    },
    "yes": {"हाँ": "haan", "हां": "haan", "ठीक": "sahi", "सही": "sahi", "जी": "haan"},
    "no":  {"नहीं": "nahi", "नही": "nahi", "गलत": "galat", "ना": "no"},
    "fillers": {"अरे": "", "सुनो": "", "मुझे": "", "भाई": "", "जी": "", "अच्छा": "", "देखो": ""},
    # postpositions to strip for name_key (keep for display)
    "postpositions": {"जी", "का", "की", "के", "को", "से", "ने"},
}

# ── Kannada ───────────────────────────────────────────────────────────────────
# needs native-speaker review
KN_LEXICON = {
    "credit": {
        "ಸಾಲ": "sala", "ಉದರಿ": "udhaar", "ಕ್ರೆಡಿಟ್": "credit",
    },
    "payment": {
        "ಜಮಾ": "jama", "ಪಾವತಿ": "paid", "ಕಟ್ಟಿದರು": "paid", "ಕಟ್ಟಿದ": "paid",
        "ವಾಪಸ್": "received", "ಕೊಟ್ಟರು": "paid", "ಕೊಟ್ಟ": "paid",
    },
    "currency": {
        "ರೂಪಾಯಿ": "rupaye", "ರೂಪಾಯಿಗಳು": "rupaye", "ರೂ": "rs", "₹": "₹",
    },
    "query": {
        "ಬಾಕಿ": "baaki", "ಎಷ್ಟು": "kitna", "ಇವತ್ತು": "aaj", "ಇಂದು": "aaj",
        "ಒಟ್ಟು": "total", "ಲೆಕ್ಕ": "total",
    },
    "stop": {
        "ಗೆ": "ko", "ಅವರು": "", "ಅವರಿಗೆ": "", "ಇಂದ": "ne", "ನ": "ne",
        "ಅವರ": "", "ಒಂದು": "ek", "ಎರಡು": "eradu", "ಮತ್ತು": "aur", "ಆದರೆ": "",
        "ಔರು": "aur",
    },
    "numbers": {
        "ಶೂನ್ಯ": "0", "ಒಂದು": "ek", "ಎರಡು": "do", "ಮೂರು": "teen", "ನಾಲ್ಕು": "char",
        "ಐದು": "paanch", "ಆರು": "chhe", "ಏಳು": "saat", "ಎಂಟು": "aath",
        "ಒಂಬತ್ತು": "nau", "ಹತ್ತು": "das",
        # tens
        "ಇಪ್ಪತ್ತು": "bees", "ಮೂವತ್ತು": "tees", "ನಲವತ್ತು": "chalis", "ಐವತ್ತು": "pachas",
        "ಅರವತ್ತು": "saath", "ಎಪ್ಪತ್ತು": "sattar", "ಎಂಬತ್ತು": "assi", "ತೊಂಬತ್ತು": "nabbe",
        # fused hundreds (spec 2.3; needs native-speaker review)
        "ಇನ್ನೂರು": "200", "ಮುನ್ನೂರು": "300", "ನಾನೂರು": "400", "ಐನೂರು": "500",
        "ಆರುನೂರು": "600", "ಏಳುನೂರು": "700", "ಎಂಟುನೂರು": "800", "ಒಂಬೈನೂರು": "900",
        # sandhi forms
        "ನೂರಾ": "sau", "ಸಾವಿರದ": "hazaar",
        "ನೂರು": "sau", "ಸಾವಿರ": "hazaar",
    },
    "units": {
        "ಕೆಜಿ": "kg", "ಕಿಲೋ": "kilo", "ಲೀಟರ್": "litre", "ಪ್ಯಾಕೆಟ್": "packet",
        "ಗ್ರಾಂ": "gram", "ಗ್ರಾಂಗಳು": "grams",
    },
    "yes": {"ಹೌದು": "haan", "ಸರಿ": "sahi"},
    "no":  {"ಇಲ್ಲ": "nahi", "ಬೇಡ": "no", "ತಪ್ಪು": "galat"},
    "fillers": {"ಅಲ್ರೀ": "", "ನೋಡಿ": "", "ಸ್ವಲ್ಪ": ""},
    "postpositions": {"ಗೆ", "ಅವರು", "ಅವರಿಗೆ", "ಅವರ", "ಇಂದ", "ನ", "ಅವರಁ", "ಅವರನ್ನು", "ಅವರಿಗೆ", "ಅವರಿನ", "ಅವರ ದಿಂದ", "ಅವರ ಜೊತೆ", "ಅವರೇ", "ಅವರಾದರೆ"},
}

# ── Tamil ─────────────────────────────────────────────────────────────────────
# needs native-speaker review
TA_LEXICON = {
    "credit": {
        "கடன்": "kadan", "கடன்": "kadan",  # single token
    },
    "payment": {
        "ஜமா": "jama", "செலுத்தினார்": "paid", "செலுத்தினார்": "paid",
        "கட்டினார்": "paid", "திருப்பி": "received",
    },
    "currency": {
        "ரூபாய்": "rupee", "ரூ": "rs", "₹": "₹",
    },
    "query": {
        "பாக்கி": "baaki", "எவ்வளவு": "kitna", "இன்று": "aaj", "இன்னைக்கு": "aaj",
        "மொத்தம்": "total", "கணக்கு": "total",
    },
    "stop": {
        "க்கு": "ko", "இடம்": "", "இடமிருந்து": "", "அவர்": "", "ஆல்": "ne",
        "ஒன்று": "ek", "இரண்டு": "eradu", "மற்றும்": "aur",
    },
    "numbers": {
        "பூஜ்ஜியம்": "0", "ஒன்று": "ek", "இரண்டு": "do", "மூன்று": "teen",
        "நான்கு": "char", "ஐந்து": "paanch", "ஆறு": "chhe", "ஏழு": "saat",
        "எட்டு": "aath", "ஒன்பது": "nau", "பத்து": "das",
        # tens
        "இருபது": "bees", "முப்பது": "tees", "நாற்பது": "chalis", "ஐம்பது": "pachas",
        "அறுபது": "saath", "எழுபது": "sattar", "எண்பது": "assi", "தொண்ணூறு": "nabbe",
        # fused hundreds (single tokens)
        "இருநூறு": "200", "முன்னூறு": "300", "நானூறு": "400",
        "ஐந்நூறு": "500", "ஐநூறு": "500", "அறுநூறு": "600",
        "எழுநூறு": "700", "எண்ணூறு": "800", "தொள்ளாயிரம்": "900",
        "நூறு": "sau", "ஆயிரம்": "hazaar",
    },
    "units": {
        "கிலோ": "கிலோ", "கிராம்": "கிராம்", "லிட்டர்": "லிட்டர்", "பாக்கெட்": "பாக்கெட்",
    },
    "yes": {"ஆம்": "haan", "சரி": "sahi"},
    "no":  {"இல்லை": "nahi", "வேண்டாம்": "no", "தவறு": "galat"},
    "fillers": {"அட": "", "பாருங்க": "", "ஒரு நிமிஷம்": ""},
    "postpositions": {"க்கு", "இடம்", "இடமிருந்து", "அவர்", "அவர்களை", "ஆல்", "அவரை", "அவரைக்", "அவருக்காக", "அவருடைய", "அவரின்", "அவர்கள்", "அவரை", "அவரைத்", "அவரோடு", "அவர்கள்", "அவர்கள்", "அவர்கள்", "அவர்கள்", "அவர்களின்", "அவர்களை", "அவர்களிடம்", "அவர்களை", "அவர்கள்", "அவர்கள்", "அவர்கள்", "அவர்கள்", "அவர்கள்", "அவர்கள்", "அவர்களைப்", "அவர்களை", "அவர்கள்", "அவர்கள்", "அவர்களை", "அவர்கள்", "அவர்கள்", "அவர்கள்", "அவர்கள்", "அவர்கள்"},
}

# ── English (Roman) — the existing parser already handles these ───────────────
EN_LEXICON = {
    "credit": {"credit", "udhaar", "udhar", "baaki", "kadam", "kadan", "saala", "sala"},
    "payment": {"paid", "jama", "received", "diye", "diya", "mila", "mile",
                "kotta", "kattidaru", "thirumbi"},
    "currency": {"rupaye", "rupay", "rupees", "rupee", "rs", "₹", "rupaayi"},
    "query": {"kitna", "kitne", "total", "baaki", "aaj"},
    "stop": {"ne", "ka", "ki", "ko", "aur", "ek", "do", "aaj", "kitna", "kiska", "pichla", "cancel"},
    "numbers": {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
        "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
        "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
        "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
        "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
        "hundred": 100, "thousand": 1000,
    },
    "units": {"kilo", "kilos", "kg", "kilogram", "kilograms",
              "gram", "grams", "gm", "g", "litre", "liters", "liter", "lt", "ltr",
              "packet", "packets", "pkt", "piece", "pieces", "pcs",
              "dozen", "darjan", "bottle", "bottles", "bag", "bags", "box", "boxes"},
    "yes": {"haan", "ha", "sahi", "yes", "theek", "correct"},
    "no":  {"nahi", "nahin", "no", "galat", "illa"},
    "fillers": {"arre": "", "are": "", "suno": "", "sunno": "", "mujhe": "", "bhai": "", "bhaiya": "", "anna": "", "akka": "", "sir": "", "madam": "", "ji": "", "accha": "", "dekho": "", "chalo": ""},
    "postpositions": set(),
}

# Master map: language code -> lexicon
ALL_LEXICONS = {
    "hi": HI_LEXICON,
    "kn": KN_LEXICON,
    "ta": TA_LEXICON,
    "en": EN_LEXICON,
}

# Canonical Roman sets (what the parser currently uses) — kept for reference
CANONICAL = {
    "credit": {"udhaar", "udhar", "credit", "baaki", "kadam", "kadan", "saala", "sala"},
    "payment": {"diye", "diya", "jama", "paid", "received", "mila", "mile", "kotta", "kattidaru", "thirumbi"},
    "currency": {"rupaye", "rupay", "rupees", "rupee", "rs", "₹", "rupaayi"},
    "query": {"kitna", "kitne", "total", "baaki", "aaj"},
    "stop": {"ne", "ka", "ki", "ko", "aur", "ek", "do", "aaj", "kitna", "kiska", "pichla", "cancel"},
    "number_words": {
        "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5,
        "chhe": 6, "chah": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
        "bees": 20, "tees": 30, "chalis": 40, "pachas": 50, "saath": 60,
        "sattar": 70, "assi": 80, "nabbe": 90,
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
        "dhai": 2.5, "dedh": 1.5, "sava": 1.25, "saadhe": 2.5,
        "sau": 100, "hazaar": 1000, "nooru": 100, "saavira": 1000, "aayiram": 1000,
        "ondu": 1, "eradu": 2, "mooru": 3, "naalku": 4, "aidu": 5,
        "onru": 1, "rendu": 2, "moondru": 3, "irunooru": 100,
    },
}