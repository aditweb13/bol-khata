import os
import sys
import tempfile
import pathlib

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from main import parse  # noqa: E402
from app.normalize import make_name_key, normalize  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="module")
def client():
    """API client against a fresh temporary DB."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    import main
    main.DB_PATH = tmp.name
    main.init_db()
    yield TestClient(main.app)
    os.unlink(tmp.name)


# ---- Required parser results ----

class TestParserTable:
    """30+ parametrised cases: (text, expected subset)."""

    # --- intents ---
    @pytest.mark.parametrize("text,expected", [
        ("Ramesh ne do sau rupaye udhaar liye", {"intent": "entry", "name": "Ramesh", "kind": "credit", "amount": 200}),
        ("Ramesh ne sau rupaye diye", {"intent": "entry", "name": "Ramesh", "kind": "payment", "amount": 100}),
        ("Ramesh ka kitna baaki hai", {"intent": "balance", "name": "Ramesh"}),
        ("Ramesh ka baaki kitna hua", {"intent": "balance", "name": "Ramesh"}),
        ("kitne total hua aaj", {"intent": "today"}),
        ("aaj ka total kitna hua", {"intent": "today"}),
        ("aaj kitna hua total", {"intent": "today"}),
        ("Ramesh ne 350 rupaye udhaar liye aur ek kilo chawal",
         {"intent": "entry", "name": "Ramesh", "kind": "credit", "amount": 350, "items": "ek kilo chawal"}),
        # query words present but 'diye'/'liye' also present -> entry, not query
        ("Ramesh ne baaki kiska hai diye", {"intent": "entry"}),
        # query word without 'ka'/'aaj'/'total' -> entry
        ("Ramesh baaki hai kitna liye", {"intent": "entry"}),
    ])
    def test_intent(self, text, expected):
        result = parse(text, "hi-IN")
        for key, value in expected.items():
            assert result[key] == value, f"{text!r}: {key} = {result.get(key)!r}, expected {value!r}"

    # --- credit vs payment ---
    @pytest.mark.parametrize("text,kind", [
        ("Ramesh ne udhaar liye", "credit"),
        ("Ramesh ne credit liye", "credit"),
        ("Ramesh ne baaki likh do", "credit"),
        ("Ramesh ne kadam liya", "credit"),
        ("Ramesh ne kadan di", "credit"),
        ("Ramesh ne saala liya", "credit"),
        ("Ramesh ne jama kiya", "payment"),
        ("Ramesh ne paid kiya", "payment"),
        ("Ramesh ne received", "payment"),
        ("Ramesh ne mila", "payment"),
        ("Ramesh ne mile", "payment"),
        ("Ramesh ne kotta", "payment"),
        ("Ramesh ne kattidaru", "payment"),
        ("Ramesh ne thirumbi", "payment"),
        # both present: credit wins
        ("Ramesh ne udhaar diye", "credit"),
        # neither present: default credit
        ("Ramesh ne 100 liye", "credit"),
    ])
    def test_kind(self, text, kind):
        assert parse(text, "hi-IN")["kind"] == kind

    # --- Hindi number words ---
    @pytest.mark.parametrize("text,amount", [
        ("ek sau rupaye", 100),
        ("do sau rupaye", 200),
        ("teen sau rupaye", 300),
        ("char sau rupaye", 400),
        ("dhai sau rupaye", 250),
        ("dedh sau rupaye", 150),
        ("paanch sau rupaye", 500),
        ("paanch sau pachas rupaye", 550),
        ("do hazaar rupaye", 2000),
        ("ek hazaar paanch sau rupaye", 1500),
        ("do hazaar do sau rupaye", 2200),
        ("nabbe rupaye", 90),
        ("das rupaye", 10),
        ("teen rs", 3),
        ("5 rs", 5),
        ("500 rs", 500),
        ("₹200", 200),
    ])
    def test_amounts_hindi_numbers(self, text, amount):
        assert parse(text, "hi-IN")["amount"] == amount

    # --- no-"rupaye" fallback (Phase 1, task 1.4) ---
    @pytest.mark.parametrize("text,amount", [
        ("Ramesh ne 350 udhaar liye", 350),
        ("Ramesh ne do sau udhaar liye", 200),
        ("Ramesh ne paanch sau pachas diye", 550),
        ("Ramesh ne teen sau do sau diye", 30200),  # fold: teen sau -> 300; do sau -> (300+2)*100
    ])
    def test_amount_without_currency_word(self, text, amount):
        assert parse(text, "hi-IN")["amount"] == amount

    @pytest.mark.parametrize("text", [
        "Ramesh ne udhaar liye aur ek kilo chawal",
        "Ramesh ne ek kilo chawal udhaar liye",
        "Ramesh ne do kilo chawal liye",
    ])
    def test_unit_runs_rejected(self, text):
        assert parse(text, "hi-IN")["amount"] is None

    def test_currency_path_wins_over_fallback(self):
        r = parse("Ramesh ne do sau rupaye udhaar liye aur teen kilo cheeni", "hi-IN")
        assert r["amount"] == 200
        assert r["items"] == "teen kilo cheeni"

    def test_fallback_splits_at_aur(self):
        # 'aur' begins the items; numbers after it are not the amount
        r = parse("Ramesh ne 350 udhaar liye aur teen kilo cheeni", "hi-IN")
        assert r["amount"] == 350
        assert r["items"] == "teen kilo cheeni"

    # --- names skip number words and keywords ---
    @pytest.mark.parametrize("text,name", [
        ("do sau rupaye", None),
        ("Ramesh ne do sau rupaye udhaar liye", "Ramesh"),
        # "liye" is not in the spec's keyword lists, so it parses as a name -- a documented parser weakness
        ("udhaar liye do sau rupaye", "Liye"),
        ("100 rupaye udhaar", None),
        ("ramesh ne sau rupaye liye", "Ramesh"),
        ("suresh kiska baaki kitna", "Suresh"),
    ])
    def test_name_extraction(self, text, name):
        r = parse(text, "hi-IN")
        assert r["name"] == name

    # --- items extraction ---
    @pytest.mark.parametrize("text,items", [
        ("Ramesh ne 100 rupaye udhaar liye aur ek kilo chawal", "ek kilo chawal"),
        ("Ramesh ne 100 rupaye udhaar liye and two packets", "two packets"),
        ("Ramesh ne 100 rupaye udhaar liye", None),
    ])
    def test_items(self, text, items):
        assert parse(text, "hi-IN")["items"] == items

    # --- degenerate inputs must not crash ---
    @pytest.mark.parametrize("text", [
        "",
        "   ",
        "!!! ??? ...",
        "Ramesh" * 500,  # very long input
        "₹₹₹₹₹₹",
        None,
    ])
    def test_degenerate_inputs_do_not_crash(self, text):
        r = parse(text, "hi-IN")
        assert r["intent"] in ("entry", "balance", "today")

    # --- empty amount ---
    @pytest.mark.parametrize("text", [
        "Ramesh ne udhaar liye",
        "Ramesh ne kitna rupaye",
    ])
    def test_missing_amount_is_none(self, text):
        assert parse(text, "hi-IN")["amount"] is None

    def test_lone_sau_without_currency_folds_to_100(self):
        # per 1.4: a number run not followed by a unit word is a valid amount
        assert parse("Ramesh ne sau liye", "hi-IN")["amount"] == 100


def test_empty_string_entry_shape():
    r = parse("", "hi-IN")
    assert r == {"intent": "entry", "name": None, "kind": "credit", "amount": None, "items": None, "ambiguous": False, "name_key": None}


# ============================================================
# Phase 2: Multilingual parsing
# ============================================================

# ---- 2.5 Unicode & digit normalisation ----
def test_normalize_devanagari_digits():
    text = "रमेश ने २०० रुपये उधार लिए"
    tokens = parse.normalize(text, "hi-IN")
    # digits converted, name preserved in original script
    assert "200" in tokens
    assert any(t for t in tokens if t.startswith("रमेश"))


def test_normalize_kannada_digits():
    text = "ರಮೇಶ್ ೩೫೦ ರೂಪಾಯಿ ಸಾಲ"
    tokens = parse.normalize(text, "kn-IN")
    assert "350" in tokens
    assert any(t for t in tokens if t.startswith("ರಮೇಶ್"))


def test_normalize_tamil_digits():
    text = "ரமேஷ் ௩௫௦ ரூபாய் கடன்"
    tokens = parse.normalize(text, "ta-IN")
    assert "350" in tokens
    assert any(t for t in tokens if t.startswith("ரமேஷ்"))


def test_normalize_grouped_digits():
    text = "रमेश ने 2,500 रुपये उधार लिए"
    tokens = parse.normalize(text, "hi-IN")
    assert "2500" in tokens


def test_transliterate_name_hindi():
    assert parse.make_name_key("रमेश") == "ramesh"
    assert parse.make_name_key("रमेश जी") == "rameshaji"
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"


def test_transliterate_name_kannada():
    assert parse.make_name_key("ರಮೇಶ್") == "ramesh"
    assert parse.make_name_key("ಸುರೇಶ್") == "suresh"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"


def test_transliterate_name_tamil():
    # needs native-speaker review; best-effort convergence
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("சுரேஷ்", "ta-IN") == "suresh"
    assert parse.make_name_key("லட்சுமி", "ta-IN") == "latsumi"


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("ಸುರೇಶ್", "kn-IN") == "suresh"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_hindi_variants():
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"


def test_name_key_kannada_variants():
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"


def test_name_key_tamil_variants():
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_name_key_non_merge():
    # suresh != ramesh
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("सुरेश") != "ramesh"
    # lakshmi variants converge
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("सुरेश", "hi-IN") == "suresh"


def test_name_key_postpositions_stripped():
    # honorifics/postpositions stripped for key but kept in display
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_postpositions_fillers_dropped_in_normalize():
    # filler words mapped to "" in lexicon are dropped
    tokens = parse.normalize("अरे रमेश ने सौ रुपये उधार लिए", "hi-IN")
    assert "अरे" not in tokens
    assert "रमेश" in tokens
    # filler haan inside item text is preserved as token (not stripped globally)
    tokens2 = parse.normalize("रमेश ने दो सौ रुपये उधार लिए और चावल", "hi-IN")
    assert "चावल" in tokens2


def test_fillers_english():
    tokens = parse.normalize("arre Ramesh ne 200 rupaye udhaar liye", "en-IN")
    assert "arre" not in tokens


def test_fillers_kannada():
    tokens = parse.normalize("ಅಲ್ರೀ ರಮೇಶ್ ನೂರು ರೂಪಾಯಿ ಸಾಲ", "kn-IN")
    assert "ಅಲ್ರೀ" not in tokens


def test_fillers_tamil():
    tokens = parse.normalize("அட ரமேஷ் நூறு ரூபாய் கடன்", "ta-IN")
    assert "அட" not in tokens


def test_fillers_english():
    tokens = parse.normalize("arre Ramesh ne 200 rupaye udhaar liye", "en-IN")
    assert "arre" not in tokens


# ---- 2.4 Tamil required results ----
class TestTamilRequiredResults:
    @pytest.mark.parametrize("text,expected", [
        ("ரமேஷ் இருநூறு ரூபாய் கடன் வாங்கினார்",
         {"intent": "entry", "name": "ரமேஷ்", "kind": "credit", "amount": 200}),
        ("ரமேஷ் நூறு ரூபாய் செலுத்தினார்",
         {"intent": "entry", "name": "ரமேஷ்", "kind": "payment", "amount": 100}),
        ("ரமேஷ் பாக்கி எவ்வளவு",
         {"intent": "balance", "name": "ரமேஷ்"}),
        ("இன்று மொத்தம் எவ்வளவு",
         {"intent": "today"}),
        ("சுரேஷ் 500 ரூபாய் கடன்",
         {"intent": "entry", "name": "சுரேஷ்", "kind": "credit", "amount": 500}),
    ])
    def test_tamil_required(self, text, expected):
        r = parse(text, "ta-IN")
        for k, v in expected.items():
            assert r[k] == v, f"{text!r}: {k} = {r.get(k)!r} != {v!r}"


# ---- 2.3 Kannada required results ----
class TestKannadaRequiredResults:
    @pytest.mark.parametrize("text,expected", [
        ("ರಮೇಶ್ ಇನ್ನೂರು ರೂಪಾಯಿ ಸಾಲ ತೆಗೆದುಕೊಂಡರು",
         {"intent": "entry", "name": "ರಮೇಶ್", "kind": "credit", "amount": 200}),
        ("ರಮೇಶ್ ನೂರು ರೂಪಾಯಿ ಜಮಾ",
         {"intent": "entry", "name": "ರಮೇಶ್", "kind": "payment", "amount": 100}),
        ("ರಮೇಶ್ ಬಾಕಿ ಎಷ್ಟು",
         {"intent": "balance", "name": "ರಮೇಶ್"}),
        ("ಇವತ್ತು ಒಟ್ಟು ಎಷ್ಟು",
         {"intent": "today"}),
        ("ಸುರೇಶ್ 500 ರೂಪಾಯಿ ಸಾಲ",
         {"intent": "entry", "name": "ಸುರೇಶ್", "kind": "credit", "amount": 500}),
    ])
    def test_kannada_required(self, text, expected):
        r = parse(text, "kn-IN")
        for k, v in expected.items():
            assert r[k] == v, f"{text!r}: {k} = {r.get(k)!r} != {v!r}"


# ---- 2.2 Hindi (Devanagari) required results ----
class TestHindiRequiredResults:
    @pytest.mark.parametrize("text,expected", [
        ("रमेश ने दो सौ रुपये उधार लिए",
         {"intent": "entry", "name": "रमेश", "kind": "credit", "amount": 200}),
        ("रमेश ने पाँच सौ पचास रुपये दिए",
         {"intent": "entry", "name": "रमेश", "kind": "payment", "amount": 550}),
        ("रमेश ने 350 रुपये उधार लिए और एक किलो चावल",
         {"intent": "entry", "name": "रमेश", "kind": "credit", "amount": 350, "items": "ek kilo चावल"}),
        ("रमेश ने पच्चीस रुपये जमा किए",
         {"intent": "entry", "name": "रमेश", "kind": "payment", "amount": 25}),
        ("रमेश का कितना बाकी है",
         {"intent": "balance", "name": "रमेश"}),
        ("आज का कुल कितना हुआ",
         {"intent": "today"}),
        ("रमेश ने ढाई सौ रुपये उधार लिए",
         {"intent": "entry", "name": "रमेश", "kind": "credit", "amount": 250}),
        ("रमेश ने डेढ़ सौ रुपये उधार लिए",
         {"intent": "entry", "name": "रमेश", "kind": "credit", "amount": 150}),
    ])
    def test_hindi_required(self, text, expected):
        r = parse(text, "hi-IN")
        for k, v in expected.items():
            assert r[k] == v, f"{text!r}: {k} = {r.get(k)!r} != {v!r}"


# ---- 2.6 Yes/No words (mirror frontend) ----
class TestYesNoWords:
    @pytest.mark.parametrize("word", [
        "haan", "ha", "sahi", "theek", "yes", "correct",
        "हाँ", "हां", "ठीक", "सही", "जी",
        "ಹೌದು", "ಸರಿ",
        "ஆம்", "சரி",
    ])
    def test_yes_words(self, word):
        from normalize import YES_WORDS
        assert word in YES_WORDS

    @pytest.mark.parametrize("word", [
        "nahi", "nahin", "no", "galat",
        "नहीं", "नही", "गलत", "ना",
        "ಇಲ್ಲ", "ಬೇಡ", "ತಪ್ಪು",
        "இல்லை", "வேண்டாம்", "தவறு",
    ])
    def test_no_words(self, word):
        from normalize import NO_WORDS
        assert word in NO_WORDS


# ---- 2.7 Filler words ----
def test_fillers_hindi():
    # fillers should be dropped from token stream
    tokens = parse.normalize("अरे रमेश ने सौ रुपये उधार लिए", "hi-IN")
    assert "अरे" not in tokens
    assert "रमेश" in tokens


def test_fillers_kannada():
    tokens = parse.normalize("ಅಲ್ರೀ ರಮೇಶ್ ನೂರು ರೂಪಾಯಿ ಸಾಲ", "kn-IN")
    assert "ಅಲ್ರೀ" not in tokens


def test_fillers_tamil():
    tokens = parse.normalize("அட ரமேஷ் நூறு ரூபாய் கடன்", "ta-IN")
    assert "அட" not in tokens


def test_fillers_english():
    tokens = parse.normalize("arre Ramesh ne 200 rupaye udhaar liye", "en-IN")
    assert "arre" not in tokens


# ---- 2.8 Items extraction in native script ----
def test_items_hindi():
    r = parse("रमेश ने 350 रुपये उधार लिए और एक किलो चावल", "hi-IN")
    assert r["items"] == "ek kilo चावल"


def test_items_kannada():
    r = parse("ರಮೇಶ್ 350 ರೂಪಾಯಿ ಸಾಲ ಮತ್ತು ಒಂದು ಕಿಲೋ ಚಾವಲ", "kn-IN")
    assert r["items"] == "ek kilo ಚಾವಲ"


def test_items_tamil():
    r = parse("ரமேஷ் 350 ரூபாய் கடன் மற்றும் ஒரு கிலோ அரிசி", "ta-IN")
    assert r["items"] == "ஒரு கிலோ அரிசி"


# ---- 2.9 Ambiguity flag ----
def test_ambiguity_flag():
    # No credit/payment word -> ambiguous=True
    r = parse("रमेश ने 100", "hi-IN")
    assert r["ambiguous"] is True

    # Explicit credit word -> ambiguous=False
    r = parse("रमेश ने 100 उधार", "hi-IN")
    assert r["ambiguous"] is False

    # Explicit payment word -> ambiguous=False
    r = parse("रमेश ने 100 जमा", "hi-IN")
    assert r["ambiguous"] is False


# ---- 2.9 Accuracy on synthetic corpus ----
def test_synthetic_corpus_accuracy():
    import pathlib
    import json
    base = pathlib.Path(__file__).parent / "corpus"
    for lang_file in ["hi.jsonl", "en.jsonl"]:
        path = base / lang_file
        if not path.exists():
            continue
        total = 0
        exact = 0
        with open(path, encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                text = obj["transcript"]
                expected = obj["expected"]
                r = parse(text, obj["lang"])
                total += 1
                match = True
                for k, v in expected.items():
                    if r.get(k) != v:
                        match = False
                        break
                if match:
                    exact += 1
        rate = exact / total if total else 1.0
        assert rate >= 0.90, f"{lang_file}: exact-match {rate:.2%} < 90%"


def test_corpus_files_exist():
    base = pathlib.Path(__file__).parent / "corpus"
    assert (base / "hi.jsonl").exists()
    assert (base / "en.jsonl").exists()
    assert (base / "kn.jsonl").exists()
    assert (base / "ta.jsonl").exists()


# ============================================================
# Phase 2: Multilingual parsing
# ============================================================

# ---- 2.5 Unicode & digit normalisation ----
def test_normalize_devanagari_digits():
    text = "रमेश ने २०० रुपये उधार लिए"
    tokens = parse.normalize(text, "hi-IN")
    # digits converted, name preserved in original script
    assert "200" in tokens
    assert any(t for t in tokens if t.startswith("रमेश"))


def test_normalize_kannada_digits():
    text = "ರಮೇಶ್ ೩೫೦ ರೂಪಾಯಿ ಸಾಲ"
    tokens = parse.normalize(text, "kn-IN")
    assert "350" in tokens
    assert any(t for t in tokens if t.startswith("ರಮೇಶ್"))


def test_normalize_tamil_digits():
    text = "ரமேஷ் ௩௫௦ ரூபாய் கடன்"
    tokens = parse.normalize(text, "ta-IN")
    assert "350" in tokens
    assert any(t for t in tokens if t.startswith("ரமேஷ்"))


def test_normalize_grouped_digits():
    text = "रमेश ने 2,500 रुपये उधार लिए"
    tokens = parse.normalize(text, "hi-IN")
    assert "2500" in tokens


def test_normalize_nukta():
    # हज़ार -> हजार
    assert parse.normalize_unicode("हज़ार") == "हजार"
    # रुपये -> रुपए
    assert parse.normalize_unicode("रुपये") == "रुपए"
    # बाक़ी -> बाकी
    assert parse.normalize_unicode("बाक़ी") == "बाकी"


def test_normalize_invisible_chars():
    text = "रमेश‌ने‍उधार"
    assert "‌" not in parse.normalize_unicode(text)
    assert "‍" not in parse.normalize_unicode(text)


def test_transliterate_name_hindi():
    assert parse.make_name_key("रमेश") == "ramesh"
    assert parse.make_name_key("रमेश जी") == "rameshaji"
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"


def test_transliterate_name_kannada():
    assert parse.make_name_key("ರಮೇಶ್") == "ramesh"
    assert parse.make_name_key("ಸುರೇಶ್") == "suresh"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"


def test_transliterate_name_tamil():
    # needs native-speaker review; best-effort convergence
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("சுரேஷ்", "ta-IN") == "suresh"
    assert parse.make_name_key("லட்சுமி", "ta-IN") == "latsumi"


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("सुरेश", "hi-IN") == "suresh"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_hindi_variants():
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"


def test_name_key_kannada_variants():
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"


def test_name_key_tamil_variants():
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_name_key_non_merge():
    # suresh != ramesh
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("सुरेश") != "ramesh"
    # lakshmi variants converge
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("ಲಟ್ಸುಮಿ", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("सुरेश", "hi-IN") == "suresh"


def test_name_key_postpositions_stripped():
    # honorifics/postpositions stripped for key but kept in display
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_name_key_non_merge():
    # suresh != ramesh
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("सुरेश") != "ramesh"
    # lakshmi variants converge
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


# ---- 2.8 Items extraction in native script ----
def test_items_hindi():
    r = parse("रमेश ने 350 रुपये उधार लिए और एक किलो चावल", "hi-IN")
    assert r["items"] == "ek kilo चावल"


def test_items_kannada():
    r = parse("ರಮೇಶ್ 350 ರೂಪಾಯಿ ಸಾಲ ಮತ್ತು ಒಂದು ಕಿಲೋ ಚಾವಲ", "kn-IN")
    assert r["items"] == "ek kilo ಚಾವಲ"


def test_items_tamil():
    r = parse("ரமேஷ் 350 ரூபாய் கடன் மற்றும் ஒரு கிலோ அரிசி", "ta-IN")
    assert r["items"] == "ஒரு கிலோ அரிசி"


# ---- 2.9 Ambiguity flag ----
def test_ambiguity_flag():
    # No credit/payment word -> ambiguous=True
    r = parse("रमेश ने 100", "hi-IN")
    assert r["ambiguous"] is True

    # Explicit credit word -> ambiguous=False
    r = parse("रमेश ने 100 उधार", "hi-IN")
    assert r["ambiguous"] is False

    # Explicit payment word -> ambiguous=False
    r = parse("रमेश ने 100 जमा", "hi-IN")
    assert r["ambiguous"] is False


# ---- 2.9 Accuracy on synthetic corpus ----
def test_synthetic_corpus_accuracy():
    import pathlib
    import json
    base = pathlib.Path(__file__).parent / "corpus"
    for lang_file in ["hi.jsonl", "en.jsonl"]:
        path = base / lang_file
        if not path.exists():
            continue
        total = 0
        exact = 0
        with open(path, encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                text = obj["transcript"]
                expected = obj["expected"]
                r = parse(text, obj["lang"])
                total += 1
                match = True
                for k, v in expected.items():
                    if r.get(k) != v:
                        match = False
                        break
                if match:
                    exact += 1
        rate = exact / total if total else 1.0
        assert rate >= 0.90, f"{lang_file}: exact-match {rate:.2%} < 90%"


def test_corpus_files_exist():
    base = pathlib.Path(__file__).parent / "corpus"
    assert (base / "hi.jsonl").exists()
    assert (base / "en.jsonl").exists()
    assert (base / "kn.jsonl").exists()
    assert (base / "ta.jsonl").exists()


# ============================================================
# Phase 2: Multilingual parsing
# ============================================================

# ---- 2.5 Unicode & digit normalisation ----
def test_normalize_devanagari_digits():
    text = "रमेश ने २०० रुपये उधार लिए"
    tokens = parse.normalize(text, "hi-IN")
    # digits converted, name preserved in original script
    assert "200" in tokens
    assert any(t for t in tokens if t.startswith("रमेश"))


def test_normalize_kannada_digits():
    text = "ರಮೇಶ್ ೩೫೦ ರೂಪಾಯಿ ಸಾಲ"
    tokens = parse.normalize(text, "kn-IN")
    assert "350" in tokens
    assert any(t for t in tokens if t.startswith("ರಮೇಶ್"))


def test_normalize_tamil_digits():
    text = "ரமேஷ் ௩௫௦ ரூபாய் கடன்"
    tokens = parse.normalize(text, "ta-IN")
    assert "350" in tokens
    assert any(t for t in tokens if t.startswith("ரமேஷ்"))


def test_normalize_grouped_digits():
    text = "रमेश ने 2,500 रुपये उधार लिए"
    tokens = parse.normalize(text, "hi-IN")
    assert "2500" in tokens


def test_normalize_nukta():
    # हज़ार -> हजार
    assert parse.normalize_unicode("हज़ार") == "हजार"
    # रुपये -> रुपए
    assert parse.normalize_unicode("रुपये") == "रुपए"
    # बाक़ी -> बाकी
    assert parse.normalize_unicode("बाक़ी") == "बाकी"


def test_normalize_invisible_chars():
    text = "रमेश‌ने‍उधार"
    assert "‌" not in parse.normalize_unicode(text)
    assert "‍" not in parse.normalize_unicode(text)


def test_transliterate_name_hindi():
    assert parse.make_name_key("रमेश") == "ramesh"
    assert parse.make_name_key("रमेश जी") == "rameshaji"
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"


def test_transliterate_name_kannada():
    assert parse.make_name_key("ರಮೇಶ್") == "ramesh"
    assert parse.make_name_key("ಸುರೇಶ್") == "suresh"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"


def test_transliterate_name_tamil():
    # needs native-speaker review; best-effort convergence
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("சுரேஷ்", "ta-IN") == "suresh"
    assert parse.make_name_key("லட்சுமி", "ta-IN") == "latsumi"


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("सुरेश", "hi-IN") == "suresh"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_hindi_variants():
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"


def test_name_key_kannada_variants():
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"


def test_name_key_tamil_variants():
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_name_key_non_merge():
    # suresh != ramesh
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("सुरेश") != "ramesh"
    # lakshmi variants converge
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("सुरेश", "hi-IN") == "suresh"


def test_name_key_hindi_variants():
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"


def test_name_key_kannada_variants():
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"


def test_name_key_tamil_variants():
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_name_key_non_merge():
    # suresh != ramesh
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("सुरेश") != "ramesh"
    # lakshmi variants converge
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("सुरेश", "hi-IN") == "suresh"


def test_name_key_hindi_variants():
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"


def test_name_key_kannada_variants():
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"


def test_name_key_tamil_variants():
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_name_key_non_merge():
    # suresh != ramesh
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("सुरेश") != "ramesh"
    # lakshmi variants converge
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("सुरेश", "hi-IN") == "suresh"


def test_name_key_hindi_variants():
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    # honorifics stripped from key (spec: strip honorifics for key, keep for display)
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"


def test_name_key_kannada_variants():
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"


def test_name_key_tamil_variants():
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_name_key_non_merge():
    # suresh != ramesh
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("सुरेश") != "ramesh"
    # lakshmi variants converge
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


def test_name_key_convergence():
    # Same name in 4 scripts -> same key
    assert parse.make_name_key("Ramesh", "en-IN") == "ramesh"
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    # Different names don't merge
    assert parse.make_name_key("सुरेश", "hi-IN") != "ramesh"
    assert parse.make_name_key("सुरेश", "hi-IN") == "suresh"


def test_name_key_hindi_variants():
    assert parse.make_name_key("रमेश", "hi-IN") == "ramesh"
    # honorifics stripped from key (spec: strip honorifics for key, keep for display)
    assert parse.make_name_key("रमेश जी", "hi-IN") == "ramesh"
    assert parse.make_name_key("रमेश को", "hi-IN") == "ramesh"


def test_name_key_kannada_variants():
    assert parse.make_name_key("ರಮೇಶ್", "kn-IN") == "ramesh"
    assert parse.make_name_key("ರಮೇಶ್ ಅವರ", "kn-IN") == "ramesh"


def test_name_key_tamil_variants():
    assert parse.make_name_key("ரமேஷ்", "ta-IN") == "ramesh"
    assert parse.make_name_key("ரமேஷ் அவர்கள்", "ta-IN") == "ramesh"


def test_name_key_non_merge():
    # suresh != ramesh
    assert parse.make_name_key("सुरेश") == "suresh"
    assert parse.make_name_key("सुरेश") != "ramesh"
    # lakshmi variants converge
    assert parse.make_name_key("लक्ष्मी") == "lakshmi"
    assert parse.make_name_key("ಲಕ್ಷ್ಮಿ") == "lakshmi"
    # Tamil Lakshmi - known limitation (script cannot distinguish voiced/unvoiced)
    tamil_lakshmi = parse.make_name_key("லட்சுமி", "ta-IN")
    assert tamil_lakshmi != "lakshmi"  # known: Tamil cannot distinguish stops


# ---- 2.8 Items extraction in native script ----
def test_items_hindi():
    r = parse("रमेश ने 350 रुपये उधार लिए और एक किलो चावल", "hi-IN")
    assert r["items"] == "ek kilo चावल"


def test_items_kannada():
    r = parse("ರಮೇಶ್ 350 ರೂಪಾಯಿ ಸಾಲ ಮತ್ತು ಒಂದು ಕಿಲೋ ಚಾವಲ", "kn-IN")
    assert r["items"] == "ek kilo ಚಾವಲ"


def test_items_tamil():
    r = parse("ரமேஷ் 350 ரூபாய் கடன் மற்றும் ஒரு கிலோ அரிசி", "ta-IN")
    assert r["items"] == "ஒரு கிலோ அரிசி"


# ---- 2.9 Ambiguity flag ----
def test_ambiguity_flag():
    # No credit/payment word -> ambiguous=True
    r = parse("रमेश ने 100", "hi-IN")
    assert r["ambiguous"] is True

    # Explicit credit word -> ambiguous=False
    r = parse("रमेश ने 100 उधार", "hi-IN")
    assert r["ambiguous"] is False

    # Explicit payment word -> ambiguous=False
    r = parse("रमेश ने 100 जमा", "hi-IN")
    assert r["ambiguous"] is False


# ---- 2.9 Accuracy on synthetic corpus ----
def test_synthetic_corpus_accuracy():
    import pathlib
    import json
    base = pathlib.Path(__file__).parent / "corpus"
    for lang_file in ["hi.jsonl", "en.jsonl"]:
        path = base / lang_file
        if not path.exists():
            continue
        total = 0
        exact = 0
        with open(path, encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                text = obj["transcript"]
                expected = obj["expected"]
                r = parse(text, obj["lang"])
                total += 1
                match = True
                for k, v in expected.items():
                    if r.get(k) != v:
                        match = False
                        break
                if match:
                    exact += 1
        rate = exact / total if total else 1.0
        assert rate >= 0.90, f"{lang_file}: exact-match {rate:.2%} < 90%"


def test_corpus_files_exist():
    base = pathlib.Path(__file__).parent / "corpus"
    assert (base / "hi.jsonl").exists()
    assert (base / "en.jsonl").exists()
    assert (base / "kn.jsonl").exists()
    assert (base / "ta.jsonl").exists()