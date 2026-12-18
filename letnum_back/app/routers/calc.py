from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import User, get_db, save_expression_calculation, save_number_operation
from app.deps import get_current_user
from app.mocks import v1 as mocks_v1
from app.schemas import (
    AlphabetItem,
    ExpressionCalcRequest,
    ExpressionCalcResponse,
    NumberOpRequest,
    NumberOpResponse,
    WordBreakdownItem,
    WordCalcRequest,
    WordCalcResponse,
)
from app.services import core_service

router = APIRouter(prefix="/api/v1", tags=["calc"])


def _use_mocks() -> bool:
    return os.getenv("USE_MOCKS", "").lower() in ("1", "true", "yes")


@router.get("/alphabet", response_model=list[AlphabetItem])
def get_alphabet() -> list[AlphabetItem]:
    if _use_mocks():
        return mocks_v1.mock_alphabet()
    return [AlphabetItem(**item) for item in core_service.get_alphabet()]


@router.post("/calc/word", response_model=WordCalcResponse)
def calc_word(payload: WordCalcRequest) -> WordCalcResponse:
    if _use_mocks():
        return mocks_v1.mock_word_calc(payload.word)
    try:
        return WordCalcResponse(**core_service.word_to_breakdown(payload.word))
    except core_service.ExpressionError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err


@router.post("/calc/expression", response_model=ExpressionCalcResponse)
def calc_expression(
    payload: ExpressionCalcRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExpressionCalcResponse:
    if _use_mocks():
        return mocks_v1.mock_expression_calc(payload.expression)
    try:
        evaluated = core_service.evaluate_expression(payload.expression)
    except core_service.ExpressionError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err

    saved = save_expression_calculation(
        db,
        expression=evaluated["expression"],
        breakdown=evaluated["breakdown"],
        result=evaluated["result"],
        words=evaluated["words"],
        user_id=user.id,
    )
    return ExpressionCalcResponse(
        calculation_id=saved.id,
        expression=saved.expression,
        breakdown=saved.breakdown,
        result=evaluated["result"],
        words=[WordBreakdownItem(**w) for w in evaluated["words"]],
        created_at=saved.created_at,
    )


@router.post("/calc/number-op", response_model=NumberOpResponse)
def calc_number_op(
    payload: NumberOpRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> NumberOpResponse:
    if _use_mocks():
        return mocks_v1.mock_number_op(payload)
    try:
        evaluated = core_service.apply_number_operation(
            payload.value, payload.operation, payload.operand
        )
    except core_service.ExpressionError as err:
        raise HTTPException(status_code=422, detail=str(err)) from err

    saved = save_number_operation(
        db,
        parent_id=payload.parent_id,
        expression=evaluated["expression"],
        breakdown=evaluated["breakdown"],
        operation_type=evaluated["operation_type"],
        result=evaluated["result"],
        user_id=user.id,
    )
    return NumberOpResponse(
        calculation_id=saved.id,
        parent_id=saved.parent_id,
        expression=saved.expression,
        breakdown=saved.breakdown,
        operation_type=saved.operation_type,
        result=evaluated["result"],
        created_at=saved.created_at,
    )
