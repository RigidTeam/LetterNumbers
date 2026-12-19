from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import User, get_db, list_calculations, list_words, find_words_by_number_or_word,search_words
from app.deps import get_current_user
from app.mocks import v1 as mocks_v1
from app.schemas import CalculationHistoryItem, WordHistoryItem, WordSearchRequest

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


@router.get("/words/find", response_model=list[WordHistoryItem])
def find_words(
    q: str = Query(..., min_length=1, description="Число (вес) или слово"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[WordHistoryItem]:
    """
    Найти все слова с таким же числовым весом.
    q=47 -> все слова весом 47.
    q=Саша -> все слова с весом слова «Саша».
    """
    if _use_mocks():
        # мок-реализация: просто фильтруем мок-список по весу
        all_mock = mocks_v1.mock_words(1000)
        if q.isdigit():
            target = int(q)
            return [w for w in all_mock if w.weight == target]
        return [w for w in all_mock if w.word == q.strip().lower()]

    rows = find_words_by_number_or_word(db, q)
    return [
        WordHistoryItem(
            id=r.id, word=r.word, weight=r.weight,
            length=r.length, count=r.count, created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/words/search", response_model=list[WordHistoryItem])
def search_words_endpoint(
    payload: WordSearchRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[WordHistoryItem]:
    """Гибкая выборка: фильтры по весу/длине, сортировка, пагинация."""
    if _use_mocks():
        items = mocks_v1.mock_words(1000)
        if payload.weight_from is not None:
            items = [w for w in items if w.weight >= payload.weight_from]
        if payload.weight_to is not None:
            items = [w for w in items if w.weight <= payload.weight_to]
        if payload.length_from is not None:
            items = [w for w in items if w.length >= payload.length_from]
        if payload.length_to is not None:
            items = [w for w in items if w.length <= payload.length_to]
        reverse = payload.order == "desc"
        if payload.sort_by == "word":
            items.sort(key=lambda w: w.word, reverse=reverse)
        elif payload.sort_by == "count":
            items.sort(key=lambda w: w.count, reverse=reverse)
        else:
            items.sort(key=lambda w: w.weight, reverse=reverse)
        return items[payload.offset : payload.offset + payload.limit]

    rows = search_words(
        db,
        weight_from=payload.weight_from,
        weight_to=payload.weight_to,
        length_from=payload.length_from,
        length_to=payload.length_to,
        sort_by=payload.sort_by,
        order=payload.order,
        limit=payload.limit,
        offset=payload.offset,
    )
    return [
        WordHistoryItem(
            id=r.id, word=r.word, weight=r.weight,
            length=r.length, count=r.count, created_at=r.created_at,
        )
        for r in rows
    ]