from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app import security
from auth_helpers import register_and_login


def test_register_normalizes_username_and_hides_password(client: TestClient):
    resp = client.post("/api/v1/auth/register", json={"username": "  Иван_Петров ", "password": "password123"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["username"] == "иван_петров"
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_username_is_case_insensitive(client: TestClient):
    register_and_login(client, "Ivan")
    resp = client.post("/api/v1/auth/register", json={"username": "IVAN", "password": "password123"})
    assert resp.status_code == 409


def test_register_validation(client: TestClient):
    assert client.post("/api/v1/auth/register", json={"username": "ab", "password": "password123"}).status_code == 422
    assert client.post("/api/v1/auth/register", json={"username": "ivan", "password": "short"}).status_code == 422
    assert client.post("/api/v1/auth/register", json={"username": "iv an!", "password": "password123"}).status_code == 422


def test_login_me_and_wrong_credentials(client: TestClient):
    headers = register_and_login(client, "ivan", "password123")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["username"] == "ivan"

    wrong_pass = client.post("/api/v1/auth/login", json={"username": "ivan", "password": "wrong-password"})
    unknown = client.post("/api/v1/auth/login", json={"username": "nobody", "password": "password123"})
    assert wrong_pass.status_code == unknown.status_code == 401
    assert wrong_pass.json()["detail"] == unknown.json()["detail"]  # нельзя понять, есть ли такой логин


def test_protected_endpoints_require_token(client: TestClient):
    checks = [
        ("post", "/api/v1/calc/expression", {"expression": "Саша + Маша"}),
        ("post", "/api/v1/calc/number-op", {"value": 89, "operation": "is_prime"}),
        ("get", "/api/v1/history/calculations", None),
        ("get", "/api/v1/history/words", None),
        ("post", "/api/v1/ingest/text", {"text": "привет"}),
        ("get", "/api/v1/auth/me", None),
    ]
    for method, url, body in checks:
        resp = client.request(method, url, json=body)
        assert resp.status_code == 401, (url, resp.status_code)


def test_garbage_and_expired_tokens_are_rejected(client: TestClient):
    register_and_login(client)
    garbage = {"Authorization": "Bearer not-a-token"}
    assert client.get("/api/v1/auth/me", headers=garbage).status_code == 401

    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        security.SECRET_KEY,
        algorithm="HS256",
    )
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_token_of_deleted_user_is_rejected(client: TestClient):
    token, _ = security.create_access_token(9999)  # пользователя с таким id нет
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_public_endpoints_work_without_token(client: TestClient):
    assert client.get("/api/v1/alphabet").status_code == 200
    assert client.post("/api/v1/calc/word", json={"word": "Саша"}).status_code == 200


def test_history_is_per_user(client: TestClient):
    alice = register_and_login(client, "alice", "password123")
    bob = register_and_login(client, "bob", "password123")

    calc = client.post("/api/v1/calc/expression", json={"expression": "Саша + Маша"}, headers=alice).json()
    client.post("/api/v1/calc/expression", json={"expression": "Мама * 2"}, headers=bob)

    alice_history = client.get("/api/v1/history/calculations", headers=alice).json()
    bob_history = client.get("/api/v1/history/calculations", headers=bob).json()
    assert [c["expression"] for c in alice_history] == ["Саша + Маша"]
    assert [c["expression"] for c in bob_history] == ["Мама * 2"]

    # чужое вычисление нельзя назначить родителем своей операции
    op = client.post(
        "/api/v1/calc/number-op",
        json={"parent_id": calc["calculation_id"], "value": 89, "operation": "is_prime"},
        headers=bob,
    )
    assert op.status_code == 200
    assert op.json()["parent_id"] is None
