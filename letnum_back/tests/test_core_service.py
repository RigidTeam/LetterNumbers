from __future__ import annotations

import pytest

from app.services.core_service import (
    ALPHABET,
    LETTER_VALUE,
    ExpressionError,
    word_to_breakdown,
    word_to_letter_values,
    word_to_number,
)


def test_alphabet_has_33_letters_with_yo():
    assert len(ALPHABET) == 33
    assert LETTER_VALUE["А"] == 1
    assert LETTER_VALUE["Ё"] == 7
    assert LETTER_VALUE["М"] == 14
    assert LETTER_VALUE["С"] == 19
    assert LETTER_VALUE["Ш"] == 26
    assert LETTER_VALUE["Я"] == 33


def test_word_examples_and_case_insensitivity():
    assert word_to_number("Саша") == 47
    assert word_to_number("саша") == 47
    assert word_to_number("САША") == 47
    assert word_to_number("Маша") == 42
    assert word_to_letter_values("Саша") == [19, 1, 26, 1]
    assert word_to_number("ёж") == 7 + 8

    res = word_to_breakdown("Саша")
    assert res == {
        "word": "саша",
        "letter_values": [19, 1, 26, 1],
        "weight": 47,
        "breakdown": "19 + 1 + 26 + 1 = 47",
    }


@pytest.mark.parametrize("bad", ["", "   ", "hello", "Саша123", "Саша!", "Саша Маша"])
def test_invalid_word_raises(bad):
    with pytest.raises(ExpressionError):
        word_to_number(bad)
