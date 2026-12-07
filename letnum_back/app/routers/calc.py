from __future__ import annotations

from fastapi import APIRouter

from app.mocks import v1 as mocks_v1
from app.schemas import (
    AlphabetItem,
    ExpressionCalcRequest,
    ExpressionCalcResponse,
    NumberOpRequest,
    NumberOpResponse,
    WordCalcRequest,
    WordCalcResponse,
)

router = APIRouter(prefix="/api/v1", tags=["calc"])


@router.get("/alphabet", response_model=list[AlphabetItem])
def get_alphabet() -> list[AlphabetItem]:
    return mocks_v1.mock_alphabet()


@router.post("/calc/word", response_model=WordCalcResponse)
def calc_word(payload: WordCalcRequest) -> WordCalcResponse:
    return mocks_v1.mock_word_calc(payload.word)


@router.post("/calc/expression", response_model=ExpressionCalcResponse)
def calc_expression(payload: ExpressionCalcRequest) -> ExpressionCalcResponse:
    return mocks_v1.mock_expression_calc(payload.expression)


@router.post("/calc/number-op", response_model=NumberOpResponse)
def calc_number_op(payload: NumberOpRequest) -> NumberOpResponse:
    return mocks_v1.mock_number_op(payload)
