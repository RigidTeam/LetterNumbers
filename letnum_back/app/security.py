"""Пароли и токены: хеширование паролей (PBKDF2, только стандартная библиотека) и JWT."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt

logger = logging.getLogger(__name__)

# --- пароли -----------------------------------------------------------------

_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 600_000  # рекомендация OWASP для PBKDF2-HMAC-SHA256


def hash_password(password: str) -> str:
    """Возвращает строку вида 'pbkdf2_sha256$<итерации>$<соль>$<хеш>'."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return "$".join(
        [
            _ALGORITHM,
            str(_ITERATIONS),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        ]
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = stored.split("$")
        if algorithm != _ALGORITHM:
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# Хеш-пустышка: если пользователя нет, мы всё равно тратим столько же времени
# на проверку, чтобы по скорости ответа нельзя было угадать существующие логины.
DUMMY_HASH = hash_password("dummy-password-for-timing")

# --- токены -----------------------------------------------------------------

_JWT_ALGORITHM = "HS256"


def _load_secret() -> str:
    secret = os.getenv("SECRET_KEY")
    if secret:
        return secret
    logger.warning(
        "SECRET_KEY не задан: сгенерирован временный ключ. "
        "После перезапуска сервера все пользователи будут разлогинены."
    )
    return secrets.token_urlsafe(32)


SECRET_KEY = _load_secret()


def _expire_minutes() -> int:
    try:
        return int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    except ValueError:
        return 60


def create_access_token(user_id: int) -> tuple[str, int]:
    """Возвращает (токен, срок жизни в секундах). В 'sub' строка: так требует спецификация JWT."""
    minutes = _expire_minutes()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=minutes),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=_JWT_ALGORITHM), minutes * 60


def decode_access_token(token: str) -> int | None:
    """id пользователя из токена или None, если токен неверный или просрочен."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[_JWT_ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None
