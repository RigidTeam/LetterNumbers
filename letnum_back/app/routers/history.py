from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import User, get_db, list_calculations, list_words
from app.deps import get_current_user
from app.mocks import v1 as mocks_v1
from app.schemas import CalculationHistoryItem, WordHistoryItem

router = APIRouter(prefix="/api/v1/history", tags=["history"])


def _use_mocks() -> bool:
    return os.getenv("USE_MOCKS", "").lower() in ("1", "true", "yes")


@router.get("/calculations", response_model=list[CalculationHistoryItem])
def get_calculations(
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[CalculationHistoryItem]:
    if _use_mocks():
        return mocks_v1.mock_calculations(limit)
    rows = list_calculations(db, limit=limit, user_id=user.id)
    return [
        CalculationHistoryItem(
            id=r.id,
            parent_id=r.parent_id,
            expression=r.expression,
            breakdown=r.breakdown,
            result=r.result_value,
            operation_type=r.operation_type,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/words", response_model=list[WordHistoryItem])
def get_words(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[WordHistoryItem]:
    if _use_mocks():
        return mocks_v1.mock_words(limit, offset=offset)
    rows = list_words(db, limit=limit, offset=offset)
    return [
        WordHistoryItem(
            id=r.id,
            word=r.word,
            weight=r.weight,
            length=r.length,
            count=r.count,
            created_at=r.created_at,
        )
        for r in rows
    ]
