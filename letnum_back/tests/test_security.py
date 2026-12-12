from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app import security


def test_password_hash_roundtrip():
    stored = security.hash_password("секретный пароль 123")
    assert stored.startswith("pbkdf2_sha256$")
    assert "секретный" not in stored
    assert security.verify_password("секретный пароль 123", stored)
    assert not security.verify_password("другой пароль", stored)


def test_same_password_gives_different_hashes():
    assert security.hash_password("password123") != security.hash_password("password123")


def test_verify_password_with_broken_hash_returns_false():
    assert not security.verify_password("x", "мусор")
    assert not security.verify_password("x", "md5$1$a$b")
    assert not security.verify_password("x", "pbkdf2_sha256$abc$!!$!!")


def test_token_roundtrip_and_expiry_seconds():
    token, expires_in = security.create_access_token(42)
    assert expires_in > 0
    assert security.decode_access_token(token) == 42


def test_invalid_tokens_return_none():
    assert security.decode_access_token("abc") is None
    assert security.decode_access_token("") is None

    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(seconds=5)},
        security.SECRET_KEY,
        algorithm="HS256",
    )
    foreign_key = jwt.encode({"sub": "1"}, "другой-ключ-подписи-длиной-32-байта", algorithm="HS256")
    without_sub = jwt.encode({"foo": "bar"}, security.SECRET_KEY, algorithm="HS256")
    unsigned = jwt.encode({"sub": "1"}, None, algorithm="none")
    for token in (expired, foreign_key, without_sub, unsigned):
        assert security.decode_access_token(token) is None
