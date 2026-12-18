from __future__ import annotations

import csv
import io
from collections.abc import Iterable

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import User, get_db, list_calculations, list_words
from app.deps import get_current_user, use_mocks
from app.mocks import v1 as mocks_v1

router = APIRouter(
    prefix="/api/v1/export",
    tags=["export"],
    dependencies=[Depends(get_current_user)],
)


def _csv_response(headers: list[str], rows: Iterable[list[object]], filename: str) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)
    payload = buf.getvalue().encode("utf-8-sig")
    return Response(
        content=payload,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/calculations.csv")
def export_calculations_csv(
    limit: int = Query(default=500, ge=1, le=5000),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    if use_mocks():
        items = mocks_v1.mock_calculations(limit)
        rows = [
            [i.id, i.parent_id or "", i.expression, i.breakdown, i.result, i.operation_type, i.created_at.isoformat()]
            for i in items
        ]
    else:
        db_rows = list_calculations(db, limit=limit, user_id=user.id)
        rows = [
            [r.id, r.parent_id or "", r.expression, r.breakdown, r.result_value, r.operation_type, r.created_at.isoformat()]
            for r in db_rows
        ]
    return _csv_response(
        ["ID", "Родитель", "Выражение", "Расшифровка", "Результат", "Тип", "Дата и время"],
        rows,
        "calculations.csv",
    )


@router.get("/words.csv")
def export_words_csv(
    min_weight: int | None = Query(default=None, ge=0),
    max_weight: int | None = Query(default=None, ge=0),
    min_length: int | None = Query(default=None, ge=1),
    max_length: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> Response:
    if use_mocks():
        items = mocks_v1.mock_words(100)
        rows = [
            [i.id, i.word, i.weight, i.length, i.count, i.created_at.isoformat()]
            for i in items
        ]
    else:
        db_rows = list_words(
            db,
            limit=None,
            min_weight=min_weight,
            max_weight=max_weight,
            min_length=min_length,
            max_length=max_length,
        )
        rows = [
            [r.id, r.word, r.weight, r.length, r.count, r.created_at.isoformat()]
            for r in db_rows
        ]
    return _csv_response(
        ["ID", "Слово", "Вес", "Длина", "Встречаемость", "Добавлено"],
        rows,
        "words.csv",
    )
