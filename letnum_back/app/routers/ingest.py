from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import add_word_batch, get_db
from app.deps import get_current_user, use_mocks
from app.schemas import IngestRequest, IngestResponse
from app.services import ingest_service

router = APIRouter(
    prefix="/api/v1/ingest",
    tags=["ingest"],
    dependencies=[Depends(get_current_user)],
)


@router.post("/text", response_model=IngestResponse)
def ingest_text(payload: IngestRequest, db: Session = Depends(get_db)) -> IngestResponse:
    """
    Очищает текст, считает вес каждого русского слова и пакетно пишет слова в `words`.
    Повторы не создают дубликатов, а увеличивают `count`. Большие файлы клиент
    отправляет частями: каждая часть обрабатывается этим же методом.
    """
    if use_mocks():
        return IngestResponse(total_words=3, new_words=2, skipped_tokens=1)
    result = ingest_service.ingest_text(payload.text, lambda items: add_word_batch(db, items))
    return IngestResponse(**asdict(result))
