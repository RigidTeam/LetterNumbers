from __future__ import annotations

import os
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import User, get_db
from app.security import decode_access_token

# auto_error=False: ответ 401 формируем сами, он одинаковый для всех случаев
bearer_scheme = HTTPBearer(auto_error=False)


def use_mocks() -> bool:
    return os.getenv("USE_MOCKS", "").lower() in ("1", "true", "yes")


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"}
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Пользователь по заголовку `Authorization: Bearer <токен>`; без него или с плохим токеном — 401."""
    if use_mocks():
        return User(id=1, username="mock", password_hash="", created_at=datetime.now(timezone.utc))

    if credentials is None:
        raise _unauthorized("Требуется вход в систему")
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise _unauthorized("Сессия недействительна или истекла, войдите снова")
    user = db.get(User, user_id)
    if user is None:
        raise _unauthorized("Пользователь не найден")
    return user
