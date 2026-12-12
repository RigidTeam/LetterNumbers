from __future__ import annotations

from datetime import datetime, timezone

from app.schemas import (
    AlphabetItem,
    CalculationHistoryItem,
    ExpressionCalcResponse,
    NumberOpRequest,
    NumberOpResponse,
    WordBreakdownItem,
    WordCalcResponse,
    WordHistoryItem,
)

MOCK_ALPHABET = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
_NOW = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)


def mock_alphabet() -> list[AlphabetItem]:
    return [AlphabetItem(letter=ch, value=i) for i, ch in enumerate(MOCK_ALPHABET, start=1)]


def mock_word_calc(word: str) -> WordCalcResponse:
    return WordCalcResponse(
        word=word.strip().lower() or "саша",
        letter_values=[19, 1, 26, 1],
        weight=47,
        breakdown="19 + 1 + 26 + 1 = 47",
    )


def mock_expression_calc(expression: str) -> ExpressionCalcResponse:
    return ExpressionCalcResponse(
        calculation_id=1,
        expression=expression.strip() or "Саша + Маша",
        breakdown="(19 + 1 + 26 + 1) + (14 + 1 + 26 + 1) = 47 + 42 = 89",
        result=89,
        words=[
            WordBreakdownItem(word="саша", raw="Саша", letter_values=[19, 1, 26, 1], weight=47, position=0),
            WordBreakdownItem(word="маша", raw="Маша", letter_values=[14, 1, 26, 1], weight=42, position=1),
        ],
        created_at=_NOW,
    )


def mock_number_op(payload: NumberOpRequest) -> NumberOpResponse:
    op = payload.operation
    return NumberOpResponse(
        calculation_id=2,
        parent_id=payload.parent_id or 1,
        expression=f"{payload.value} ({op})",
        breakdown=f"{payload.value} -> mock({op}) = 100",
        operation_type=op,
        result=100,
        created_at=_NOW,
    )


def mock_calculations(limit: int) -> list[CalculationHistoryItem]:
    items = [
        CalculationHistoryItem(
            id=1,
            parent_id=None,
            expression="Саша + Маша",
            breakdown="(19 + 1 + 26 + 1) + (14 + 1 + 26 + 1) = 47 + 42 = 89",
            result="89",
            operation_type="expression",
            created_at=_NOW,
        ),
    ]
    return items[:limit]


def mock_words(limit: int, offset: int = 0) -> list[WordHistoryItem]:
    items = [
        WordHistoryItem(id=1, word="саша", weight=47, length=4, count=1, created_at=_NOW),
        WordHistoryItem(id=2, word="маша", weight=42, length=4, count=1, created_at=_NOW),
    ]
    return items[offset : offset + limit]
