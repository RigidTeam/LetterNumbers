from __future__ import annotations

from fastapi import APIRouter, Query

from app.mocks import v1 as mocks_v1
from app.schemas import CalculationHistoryItem, WordHistoryItem

router = APIRouter(prefix="/api/v1/history", tags=["history"])


@router.get("/calculations", response_model=list[CalculationHistoryItem])
def get_calculations(limit: int = Query(default=50, ge=1, le=500)) -> list[CalculationHistoryItem]:
    return mocks_v1.mock_calculations(limit)


@router.get("/words", response_model=list[WordHistoryItem])
def get_words(limit: int = Query(default=100, ge=1, le=1000)) -> list[WordHistoryItem]:
    return mocks_v1.mock_words(limit)
