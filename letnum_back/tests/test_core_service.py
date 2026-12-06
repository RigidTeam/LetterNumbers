from __future__ import annotations

import pytest

from app.services.core_service import (
    ALPHABET,
    LETTER_VALUE,
    ExpressionError,
    apply_number_operation,
    evaluate_expression,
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


def test_example_from_assignment_and_breakdown():
    r = evaluate_expression("Саша + Маша")
    assert r["result"] == 89
    assert r["breakdown"] == "(19 + 1 + 26 + 1) + (14 + 1 + 26 + 1) = 47 + 42 = 89"
    assert [w["word"] for w in r["words"]] == ["саша", "маша"]
    assert [w["position"] for w in r["words"]] == [0, 1]


def test_operations_priority_and_repeated_words():
    assert evaluate_expression("Саша * 2 + 1")["result"] == 95
    assert evaluate_expression("(Саша + Маша) / 89")["result"] == 1
    assert evaluate_expression("-Саша + 50")["result"] == 3
    assert evaluate_expression("+Саша")["result"] == 47
    assert evaluate_expression("Саша / 2")["result"] == 23.5

    dup = evaluate_expression("Саша + саша")
    assert dup["result"] == 94
    assert len(dup["words"]) == 2
    assert [w["position"] for w in dup["words"]] == [0, 1]


@pytest.mark.parametrize("bad", ["", "   ", "Саша +", "Саша / 0", "(Саша", "Саша $ 1", "hello", "Саша Маша"])
def test_invalid_expressions_raise(bad):
    with pytest.raises(ExpressionError):
        evaluate_expression(bad)


def test_number_operations():
    assert apply_number_operation(89, "add", 11)["result"] == 100
    assert apply_number_operation(89, "sub", 9)["result"] == 80
    assert apply_number_operation(89, "mul", 2)["result"] == 178
    assert apply_number_operation(89, "div", 2)["result"] == 44.5
    assert apply_number_operation(3, "pow", 4)["result"] == 81
    assert apply_number_operation(89, "mod", 10)["result"] == 9
    assert apply_number_operation(89, "digit_sum")["result"] == 17
    assert apply_number_operation(89, "is_even")["result"] is False
    assert apply_number_operation(88, "is_even")["result"] is True
    assert apply_number_operation(89, "is_prime")["result"] is True
    assert apply_number_operation(90, "is_prime")["result"] is False


@pytest.mark.parametrize(
    ("val", "op", "operand"),
    [
        (89, "div", 0),
        (89, "mod", 0),
        (89, "add", None),
        (2.5, "is_prime", None),
        (2.5, "digit_sum", None),
        (2, "pow", 200),
    ],
)
def test_number_operation_errors(val, op, operand):
    with pytest.raises(ExpressionError):
        apply_number_operation(val, op, operand)
