"""
Normalization layer for Bol Khata multilingual parsing.

Flow: raw transcript → normalize() → list of canonical Roman tokens → parse()

Design note: Indian scripts are "conjunct" — a word is a run of consonants
glued together by dependent-vowel marks (matras, Unicode category Mn/Mc).
Python's `\\w` does NOT match those marks, so a naive `[\\w]+` tokeniser splits
"रमेश" into "रम" + "श". We therefore build a mark-aware token regex that keeps
consonants, matras, digits, ₹ and '.' together.
"""

import re
import unicodedata
from pathlib import Path

# Load lexicon.py next to this file (the app runs as top-level modules, not a
# package, so relative imports would fail under pytest/uvicorn).
import importlib.util
_spec = importlib.util.spec_from_file_location(
    "lexicon", str(Path(__file__).parent / "lexicon.py")
)
_lexicon = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_lexicon)

NUKTA_MAP = _lexicon.NUKTA_MAP
INVISIBLE_CHARS = _lexicon.INVISIBLE_CHARS
DEVANAGARI_DIGITS = _lexicon.DEVANAGARI_DIGITS
KANNADA_DIGITS = _lexicon.KANNADA_DIGITS
TAMIL_DIGITS = _lexicon.TAMIL_DIGITS
SCRIPT_RANGES = _lexicon.SCRIPT_RANGES
ALL_LEXICONS = _lexicon.ALL_LEXICONS


def _mark_class() -> str:
    """All nonspacing/spacing combining marks (Mn/Mc) in the scripts we care
    about, as a string usable inside a character class."""
    marks = set()
    for lo, hi in ((0x0900, 0x097F),  # Devanagari
                   (0x0C80, 0x0CFF),  # Kannada
                   (0x0B80, 0x0BFF)):  # Tamil
        for cp in range(lo, hi + 1):
            if unicodedata.category(chr(cp)) in ("Mn", "Mc"):
                marks.add(chr(cp))
    return "".join(sorted(marks))


_MARKS = _mark_class()
# A "word" = consonants/letters (\w) + matras (_MARKS) + ₹ + '.'
_TOKEN_RE = re.compile(r"[" + _MARKS + r"\w₹.]+")


def tokenize(text: str) -> list:
    """Mark-aware tokenisation. Punctuation (danda । etc.) is a separator."""
    text = text.replace("₹", " ₹ ")
    return _TOKEN_RE.findall(text)


def detect_script(ch: str):
    cp = ord(ch)
    for script, ranges in SCRIPT_RANGES.items():
        for lo, hi in ranges:
            if lo <= cp <= hi:
                return script
    return None


def normalize_unicode(text: str) -> str:
    """NFC normalise, strip invisible chars, apply nukta/variant map."""
    text = unicodedata.normalize("NFC", text)
    for ch in INVISIBLE_CHARS:
        text = text.replace(ch, "")
    for variant, canonical in sorted(NUKTA_MAP.items(), key=lambda x: -len(x[0])):
        text = text.replace(variant, canonical)
    return text


def normalize_digits(text: str) -> str:
    """Convert native digits to ASCII and drop grouping commas ("2,500" -> "2500")."""
    text = text.translate(DEVANAGARI_DIGITS)
    text = text.translate(KANNADA_DIGITS)
    text = text.translate(TAMIL_DIGITS)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    return text


def _build_reverse_lexicons() -> dict:
    if not hasattr(_build_reverse_lexicons, "_cache"):
        rev = {}
        for lang_code, lex in ALL_LEXICONS.items():
            for category, mapping in lex.items():
                if isinstance(mapping, dict):
                    for native, canon in mapping.items():
                        # Only string canonical tokens are real token mappings.
                        # (EN numbers map word -> int value, not a token; skip.)
                        if isinstance(canon, str):
                            rev.setdefault(lang_code, {})[native] = canon
        _build_reverse_lexicons._cache = rev
    return _build_reverse_lexicons._cache


def normalize_tokens(tokens: list, lang_hint: str = "en") -> list:
    """Map native tokens to canonical Roman tokens; unknowns (names) pass through.

    Filler words (lexicon entries whose canonical value is "") are dropped.
    A single 'haan' that survived into the token stream stays — the yes/no
    regex in the frontend does the confirm filtering.
    """
    rev = _build_reverse_lexicons()
    out = []
    for tok in tokens:
        if lang_hint in rev and tok in rev[lang_hint]:
            out.append(rev[lang_hint][tok])
            continue
        for mapping in rev.values():
            if tok in mapping:
                out.append(mapping[tok])
                break
        else:
            out.append(tok)
    return [t for t in out if t != ""]


def normalize(text: str, lang_hint: str = "en-IN") -> list:
    """Full pipeline. Returns a list of canonical Roman tokens."""
    if not text:
        return []
    text = normalize_unicode(text)
    text = normalize_digits(text)
    text = text.lower()
    tokens = tokenize(text)
    lang_code = lang_hint.split("-")[0] if "-" in lang_hint else lang_hint
    return normalize_tokens(tokens, lang_code)


# ---- Name transliteration (pure Python, no dependency) ----
# 2.6 Yes/No word lists (mirror of frontend index.html)
YES_WORDS = {"haan", "ha", "sahi", "theek", "yes", "correct",
             "हाँ", "हां", "ठीक", "सही", "जी",
             "ಹೌದು", "ಸರಿ",
             "ஆம்", "சரி"}
NO_WORDS = {"nahi", "nahin", "no", "galat",
            "नहीं", "नही", "गलत", "ना",
            "ಇಲ್ಲ", "ಬೇಡ", "ತಪ್ಪು",
            "இல்லை", "வேண்டாம்", "தவறு"}

_DEV_MAP = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ii", "उ": "u", "ऊ": "uu", "ऋ": "ri",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h",
    "ा": "a", "ि": "i", "ी": "ii", "ु": "u", "ू": "uu", "ृ": "ri",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ं": "m", "ः": "h", "्": "", "ड़": "r", "ढ़": "rh",
}
_KN_MAP = {
    "ಅ": "a", "ಆ": "aa", "ಇ": "i", "ಈ": "ii", "ಉ": "u", "ಊ": "uu", "ಋ": "ri",
    "ಎ": "e", "ಏ": "ee", "ಐ": "ai", "ಒ": "o", "ಓ": "oo", "ಔ": "au",
    "ಕ": "k", "ಖ": "kh", "ಗ": "g", "ಘ": "gh", "ಙ": "ng",
    "ಚ": "ch", "ಛ": "chh", "ಜ": "j", "ಝ": "jh", "ಞ": "ny",
    "ಟ": "t", "ಠ": "th", "ಡ": "d", "ಢ": "dh", "ಣ": "n",
    "ತ": "t", "ಥ": "th", "ದ": "d", "ಧ": "dh", "ನ": "n",
    "ಪ": "p", "ಫ": "ph", "ಬ": "b", "ಭ": "bh", "ಮ": "m",
    "ಯ": "y", "ರ": "r", "ಲ": "l", "ವ": "v", "ಶ": "sh", "ಷ": "sh", "ಸ": "s", "ಹ": "h",
    "ಳ": "l",
    "ಾ": "a", "ಿ": "i", "ೀ": "ii", "ು": "u", "ೂ": "uu", "ೃ": "ri",
    "ೆ": "e", "ೇ": "ee", "ೈ": "ai", "ೊ": "o", "ೋ": "oo", "ೌ": "au",
    "ಂ": "m", "ಃ": "h", "್": "",
}
_TA_MAP = {
    "அ": "a", "ஆ": "aa", "இ": "i", "ஈ": "ii", "உ": "u", "ஊ": "uu",
    "எ": "e", "ஏ": "ee", "ஐ": "ai", "ஒ": "o", "ஓ": "oo", "ஔ": "au",
    "க": "k", "ங": "ng", "ச": "s", "ஞ": "ny", "ட": "t", "ண": "n",
    "த": "t", "ந": "n", "ப": "p", "ம": "m", "ய": "y", "ர": "r",
    "ல": "l", "வ": "v", "ழ": "l", "ற": "r", "ன": "n",
    "ஷ": "sh", "ஸ": "s", "ஹ": "h",
    "ா": "a", "ி": "i", "ீ": "ii", "ு": "u", "ூ": "uu",
    "ெ": "e", "ே": "ee", "ை": "ai", "ொ": "o", "ோ": "oo", "ௌ": "au",
    "்": "",
}


# Matra (dependent-vowel) maps: sign -> vowel. In the name key we also collapse
# length distinctions (ee/ii/uu/oo -> e/i/u/o) so cross-script spellings of the
# same name converge ("Ramesh" in all four scripts -> "ramesh").
_DEV_MATRA = {"ी": "i", "े": "e", "ि": "i", "ो": "o", "ु": "u", "ू": "u",
               "ै": "ai", "ा": "a", "ौ": "au", "ृ": "ri", "ॅ": "e"}
_KN_MATRA = {"ಿ": "i", "ೀ": "i", "ು": "u", "ೂ": "u", "ೆ": "e", "ೇ": "e",
             "ೈ": "ai", "ೊ": "o", "ೋ": "o", "ೌ": "au", "ೃ": "ri"}
_TA_MATRA = {"ி": "i", "ீ": "i", "ு": "u", "ூ": "u", "ெ": "e", "ே": "e",
             "ை": "ai", "ொ": "o", "ோ": "o", "ௌ": "au", "ா": "a"}

# Devanagari independent vowels: fold long forms
_DEV_VOWEL = {**_DEV_MAP, **{"आ": "a", "ई": "i", "ऊ": "u", "ओ": "o", "औ": "au"}}
_KN_VOWEL = {**_KN_MAP, **{"ಆ": "a", "ಈ": "i", "ಊ": "u", "ಓ": "o", "ಔ": "au"}}
_TA_VOWEL = {**_TA_MAP, **{"ஆ": "a", "ஈ": "i", "ஊ": "u", "ஓ": "o", "ஔ": "au"}}

_DEV_SCRIPT_CHARS = dict(_DEV_VOWEL, **_DEV_MATRA, **{"ं": "m", "ः": "h", "्": "", "ड़": "r", "ढ़": "rh"})
_KN_SCRIPT_CHARS = dict(_KN_VOWEL, **_KN_MATRA, **{"ಂ": "m", "ಃ": "h", "್": ""})
_TA_SCRIPT_CHARS = dict(_TA_VOWEL, **_TA_MATRA, **{"்": ""})


def transliterate_name(name: str) -> str:
    """Devanagari/Kannada/Tamil -> lowercase Roman name key.

    Inherent-'a' model: a bare consonant C is pronounced C+'a'. A following
    matra replaces that 'a' with its vowel ("म" + "ी" -> "mi"); a virama drops
    it ("म" + "्" -> "m"); a word-final consonant drops the inherent 'a'
    ("रमेश" -> "ramesh"). Vowel length is collapsed (ee -> e) so the same name
    spelled in different scripts converges. Approximate, deterministic, pure
    Python.
    """
    if not name:
        return ""
    elements = []   # resolved roman strings
    pending = None  # consonant base awaiting its vowel

    def resolve(vowel):
        nonlocal pending
        if pending is not None:
            elements.append(pending + (vowel or ""))
            pending = None

    for ch in name:
        s = detect_script(ch)
        if s == "devanagari":
            if ch == "्":
                resolve("")
            elif ch in _DEV_MATRA:
                resolve(_DEV_MATRA[ch])
            elif ch in _DEV_MAP:
                resolve("a")
                pending = _DEV_MAP[ch]
            else:
                resolve("a")
                elements.append(ch.lower())
        elif s == "kannada":
            if ch == "್":
                resolve("")
            elif ch in _KN_MATRA:
                resolve(_KN_MATRA[ch])
            elif ch in _KN_MAP:
                resolve("a")
                pending = _KN_MAP[ch]
            else:
                resolve("a")
                elements.append(ch.lower())
        elif s == "tamil":
            if ch == "்":
                resolve("")
            elif ch in _TA_MATRA:
                resolve(_TA_MATRA[ch])
            elif ch in _TA_MAP:
                resolve("a")
                pending = _TA_MAP[ch]
            else:
                resolve("a")
                elements.append(ch.lower())
        else:
            # Latin letters / digits: pass through (pending consonant keeps 'a')
            resolve("a")
            elements.append(ch.lower())

    if pending is not None:  # word-final consonant drops its inherent 'a'
        elements.append(pending)

    return re.sub(r"[^a-z0-9]", "", "".join(elements))


def strip_name_postpositions(name: str, lang_hint: str = "en") -> str:
    """Remove honorifics/postpositions for the name key (display keeps them)."""
    if not name:
        return ""
    tokens = name.split()
    if not tokens:
        return ""
    lang_code = lang_hint.split("-")[0] if "-" in lang_hint else lang_hint
    lex = ALL_LEXICONS.get(lang_code, {})
    post = lex.get("postpositions")
    post_tokens = set(post.keys()) if isinstance(post, dict) else set(post or ())
    filtered = [t for t in tokens if t not in post_tokens]
    return " ".join(filtered) if filtered else tokens[0]


def make_name_key(name: str, lang_hint: str = "en") -> str:
    """Canonical lowercase name key: strip postpositions, transliterate to Roman."""
    stripped = strip_name_postpositions(name, lang_hint)
    return transliterate_name(stripped).strip()
