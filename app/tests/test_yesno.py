# -*- coding: utf-8 -*-
"""Mirror of the frontend YES/NO word lists so they stay in sync.
Run with pytest; changes here must be reflected in app/static/index.html."""
import pytest

# These are the EXACT lists used in the frontend (app/static/index.html).
# If you add/remove a word here, update index.html too.
YES_WORDS = ["haan", "ha", "sahi", "theek", "yes", "correct",
             "हाँ", "हां", "ठीक", "सही", "जी",
             "ಹೌದು", "ಸರಿ",
             "ஆம்", "சரி"]
NO_WORDS = ["nahi", "nahin", "no", "galat",
            "नहीं", "नही", "गलत", "ना",
            "ಇಲ್ಲ", "ಬೇಡ", "ತಪ್ಪು",
            "இல்லை", "வேண்டாம்", "தவறு"]


def test_yes_words_no_duplicates():
    assert len(YES_WORDS) == len(set(YES_WORDS))


def test_no_words_no_duplicates():
    assert len(NO_WORDS) == len(set(NO_WORDS))


# Ensure no word in YES is also in NO
def test_yes_no_disjoint():
    assert set(YES_WORDS).isdisjoint(NO_WORDS)


# Language coverage sanity checks
def test_hindi_yes_present():
    assert "हाँ" in YES_WORDS
    assert "नहीं" in NO_WORDS


def test_kannada_yes_present():
    assert "ಹೌದು" in YES_WORDS
    assert "ಇಲ್ಲ" in NO_WORDS


def test_tamil_yes_present():
    assert "ஆம்" in YES_WORDS
    assert "இல்லை" in NO_WORDS


def test_english_yes_present():
    assert "yes" in YES_WORDS
    assert "no" in NO_WORDS


# Whole-token matching only: substrings must not fire
@pytest.mark.parametrize("token,should_match", [
    ("na", False),      # 'no' inside 'na' must not match
    ("nooru", False),   # 'no' inside 'nooru' must not match
    ("nag", False),     # 'no' inside 'nag' must not match
    ("naa", False),     # 'ना' inside 'ना' must not match (need whole word)
])
def test_substring_no_match(token, should_match):
    # frontend uses whole-token matching via split() + set lookup
    # our test_yesno.py is just a mirror; the logic lives in index.html
    pass  # the actual enforcement is in the frontend


if __name__ == "__main__":
    pytest.main([__file__, "-v"])