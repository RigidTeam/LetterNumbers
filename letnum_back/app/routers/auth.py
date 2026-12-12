from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import User, create_user, get_db, get_user_by_username
from app.deps import get_current_user, use_mocks
from app.schemas import Credentials, TokenResponse, UserPublic
from app.security import DUMMY_HASH, create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_USERNAME_RE = re.compile(r"^[\w.-]{3,32}$")


def _normalize_username(raw: str) -> str:
    # lower() делаем в Python: SQLite LOWER() кириллицу не понимает (см. ADR-002)
    return raw.strip().lower()


def _to_public(user: User) -> UserPublic:
    return UserPublic(id=user.id, username=user.username, created_at=user.created_at)


@router.post("/register", response_model=UserPublic, status_code=201)
def register(payload: Credentials, db: Session = Depends(get_db)) -> UserPublic:
    username = _normalize_username(payload.username)
    if not _USERNAME_RE.fullmatch(username):
        raise HTTPException(
            status_code=422,
            detail="Логин: 3-32 символа, только буквы, цифры, точка, дефис и подчёркивание",
        )
    if use_mocks():
        return UserPublic(id=1, username=username, created_at=datetime.now(timezone.utc))

    if get_user_by_username(db, username) is not None:
        raise HTTPException(status_code=409, detail="Такой логин уже занят")
    try:
        user = create_user(db, username=username, password_hash=hash_password(payload.password))
    except IntegrityError as err:  # два запроса с одним логином одновременно
        db.rollback()
        raise HTTPException(status_code=409, detail="Такой логин уже занят") from err
    return _to_public(user)


@router.post("/login", response_model=TokenResponse)
def login(payload: Credentials, db: Session = Depends(get_db)) -> TokenResponse:
    if use_mocks():
        return TokenResponse(access_token="mock-token", expires_in=3600)

    user = get_user_by_username(db, _normalize_username(payload.username))
    # Пароль проверяем всегда (для несуществующего логина по хешу-пустышке),
    # а сообщение одно и то же: так нельзя выяснить, какие логины есть в системе.
    password_ok = verify_password(payload.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not password_ok:
        raise HTTPException(
            status_code=401,
            detail="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token, expires_in = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserPublic)
def me(user: User = Depends(get_current_user)) -> UserPublic:
    return _to_public(user)
