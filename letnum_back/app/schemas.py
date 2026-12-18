from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NumberOpType = Literal[
    "add",
    "sub",
    "mul",
    "div",
    "pow",
    "mod",
    "digit_sum",
    "is_even",
    "is_prime",
]


class AlphabetItem(BaseModel):
    letter: str
    value: int


class WordBreakdownItem(BaseModel):
    word: str
    raw: str
    letter_values: list[int]
    weight: int
    position: int


class WordCalcRequest(BaseModel):
    word: str = Field(..., min_length=1, examples=["Саша"])


class WordCalcResponse(BaseModel):
    word: str
    letter_values: list[int]
    weight: int
    breakdown: str


class ExpressionCalcRequest(BaseModel):
    expression: str = Field(..., min_length=1, examples=["Саша + Маша"])


class ExpressionCalcResponse(BaseModel):
    calculation_id: int
    expression: str
    breakdown: str
    result: int | float
    words: list[WordBreakdownItem]
    created_at: datetime


class NumberOpRequest(BaseModel):
    parent_id: int | None = None
    value: int | float = Field(..., examples=[89])
    operation: NumberOpType = Field(..., examples=["add"])
    operand: int | float | None = Field(default=None, examples=[11])


class NumberOpResponse(BaseModel):
    calculation_id: int
    parent_id: int | None
    expression: str
    breakdown: str
    operation_type: str
    result: int | float | bool
    created_at: datetime


class CalculationHistoryItem(BaseModel):
    id: int
    parent_id: int | None
    expression: str
    breakdown: str
    result: str
    operation_type: str
    created_at: datetime


class WordHistoryItem(BaseModel):
    id: int
    word: str
    weight: int
    length: int
    count: int
    created_at: datetime


# --- аутентификация ---------------------------------------------------------

class Credentials(BaseModel):
    username: str = Field(..., min_length=3, max_length=32, examples=["ivan"])
    password: str = Field(..., min_length=8, max_length=128, examples=["пароль-не-короче-8"])


class UserPublic(BaseModel):
    id: int
    username: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(..., description="Срок жизни токена в секундах")


# --- загрузка данных --------------------------------------------------------

class IngestRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2_000_000)


class IngestResponse(BaseModel):
    total_words: int = Field(..., description="Русских слов обработано (с повторами)")
    new_words: int = Field(..., description="Уникальных слов, добавленных в базу впервые")
    skipped_tokens: int = Field(..., description="Отброшено при очистке: латиница, числа, мусор")

class WordSearchRequest(BaseModel):
    weight_from: int | None = Field(default=None, ge=1)
    weight_to: int | None = Field(default=None, ge=1)
    length_from: int | None = Field(default=None, ge=1)
    length_to: int | None = Field(default=None, ge=1)
    sort_by: Literal["word", "weight", "count"] = "weight"
    order: Literal["asc", "desc"] = "desc"
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)
